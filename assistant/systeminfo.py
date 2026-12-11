"""Ausfuehrliche System-Details fuer Fehlerberichte: aus welchen BAUTEILEN der PC besteht und
welche PROGRAMME installiert sind. Gedacht fuers Feedback/Bug-Melden - damit der Entwickler einen
Fehler besser nachstellen kann als nur mit "Windows-Version + Nova-Version".

Grundsaetze:
* Nur auf ausdrueckliche Zustimmung mitsenden (eigene Haken im Feedback-Fenster).
* Bewusst OHNE Seriennummern, Geraete-IDs oder Benutzernamen - nur die Art der Bauteile und die
  Namen der Programme. Der zusammengebaute Text wird zusaetzlich anonymisiert (diagnose.anonymisieren:
  Benutzerpfade -> ~, E-Mail/Telefon/Geheimnisse geschwaerzt).
* Alles degradiert freundlich: laesst sich etwas nicht ermitteln, fehlt die Zeile - nie ein Absturz.

Windows: Hardware per CIM/PowerShell (ein Aufruf), Software aus den Registry-Uninstall-Schluesseln.
Andere Systeme: grobe Angaben ueber die Standardbibliothek (kein Absturz, nur weniger Details).
"""
from __future__ import annotations

import json
import platform
import subprocess
import sys
from typing import Callable

MAX_SOFTWARE = 250          # so viele Programme hoechstens auflisten
MAX_HARDWARE_ZEICHEN = 2000
MAX_SOFTWARE_ZEICHEN = 9000
MAX_GESAMT_ZEICHEN = 12000  # passt mit dem Nutzertext zusammen unter feedback.MAX_TEXT (20000)

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)   # unter Windows kein Konsolenfenster aufblitzen

_PS_SYSTEM = (
    "$ErrorActionPreference='SilentlyContinue';"
    "$o=[ordered]@{"
    "cpu=@(Get-CimInstance Win32_Processor|Select-Object Name,NumberOfCores,NumberOfLogicalProcessors);"
    "board=@(Get-CimInstance Win32_BaseBoard|Select-Object Manufacturer,Product);"
    "ram=@(Get-CimInstance Win32_PhysicalMemory|Select-Object Capacity,Speed,Manufacturer);"
    "gpu=@(Get-CimInstance Win32_VideoController|Select-Object Name,DriverVersion);"
    "disks=@(Get-CimInstance Win32_DiskDrive|Select-Object Model,Size,MediaType)"
    "};$o|ConvertTo-Json -Depth 4 -Compress"
)


def _run(cmd: list[str], timeout: float = 20.0) -> str:
    """Ein Hilfsprogramm aufrufen und die Ausgabe holen; bei jedem Problem leer."""
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout,
                             creationflags=_NO_WINDOW)
        return out.stdout or ""
    except Exception:  # noqa: BLE001 - Programm fehlt / Timeout / kein Windows
        return ""


# -- kleine Helfer -----------------------------------------------------------------
def _zahl(wert) -> float | None:
    if isinstance(wert, bool) or wert is None:
        return None
    try:
        z = float(wert)
    except (TypeError, ValueError):
        return None
    return z if z > 0 else None


def _gb(bytes_wert) -> str:
    z = _zahl(bytes_wert)
    return f"{z / (1024 ** 3):.0f} GB" if z else ""


def _text(wert) -> str:
    return " ".join(str(wert if wert is not None else "").split())


def _als_liste(wert) -> list:
    if wert is None:
        return []
    return wert if isinstance(wert, list) else [wert]


# -- Hardware ----------------------------------------------------------------------
def _system_json(lauf: Callable[..., str]) -> dict:
    """Ein PowerShell-Aufruf -> {cpu, board, ram, gpu, disks} (oder leer)."""
    out = lauf(["powershell", "-NoProfile", "-NonInteractive", "-Command", _PS_SYSTEM])
    try:
        d = json.loads(out) if out and out.strip() else {}
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def hardware_bericht(daten: dict | None = None, lauf: Callable[..., str] | None = None) -> str:
    """Mehrzeiliger Text zu den Bauteilen (CPU, Mainboard, RAM-Riegel, Grafik, Festplatten).

    daten: bereits geholtes {cpu,board,ram,gpu,disks} (fuer Tests); sonst wird unter Windows per
    PowerShell gemessen. Ohne Windows nur grobe Angaben ueber die Standardbibliothek."""
    if daten is None and sys.platform != "win32":
        teile = [f"System: {platform.platform()}"]
        prozessor = _text(platform.processor() or platform.machine())
        if prozessor:
            teile.append(f"Prozessor: {prozessor}")
        import os as _os
        if _os.cpu_count():
            teile.append(f"Kerne (logisch): {_os.cpu_count()}")
        return "\n".join(teile)[:MAX_HARDWARE_ZEICHEN]

    d = daten if isinstance(daten, dict) else _system_json(lauf or _run)
    zeilen: list[str] = []

    for cpu in _als_liste(d.get("cpu")):
        if not isinstance(cpu, dict):
            continue
        name = _text(cpu.get("Name"))
        kerne, logisch = cpu.get("NumberOfCores"), cpu.get("NumberOfLogicalProcessors")
        zusatz = ", ".join(t for t in (f"{kerne} Kerne" if kerne else "",
                                       f"{logisch} Threads" if logisch else "") if t)
        if name or zusatz:
            zeilen.append("Prozessor: " + " - ".join(t for t in (name, zusatz) if t))

    for board in _als_liste(d.get("board")):
        if isinstance(board, dict):
            marke, modell = _text(board.get("Manufacturer")), _text(board.get("Product"))
            if marke or modell:
                zeilen.append("Mainboard: " + " ".join(t for t in (marke, modell) if t))
            break

    riegel = [r for r in _als_liste(d.get("ram")) if isinstance(r, dict)]
    if riegel:
        gesamt = sum(_zahl(r.get("Capacity")) or 0 for r in riegel)
        details = []
        for r in riegel:
            groesse = _gb(r.get("Capacity"))
            tempo = f"{r.get('Speed')} MHz" if _zahl(r.get("Speed")) else ""
            marke = _text(r.get("Manufacturer"))
            stueck = " ".join(t for t in (groesse, tempo, marke) if t)
            if stueck:
                details.append(stueck)
        kopf = f"Arbeitsspeicher: {gesamt / (1024 ** 3):.0f} GB" if gesamt else "Arbeitsspeicher:"
        kopf += f" ({len(riegel)} Riegel)" if len(riegel) > 1 else ""
        zeilen.append(kopf + ((" - " + "; ".join(details)) if details else ""))

    for gpu in _als_liste(d.get("gpu")):
        if isinstance(gpu, dict):
            name, treiber = _text(gpu.get("Name")), _text(gpu.get("DriverVersion"))
            if name:
                zeilen.append("Grafik: " + name + (f" (Treiber {treiber})" if treiber else ""))

    for disk in _als_liste(d.get("disks")):
        if isinstance(disk, dict):
            modell, groesse = _text(disk.get("Model")), _gb(disk.get("Size"))
            art = _text(disk.get("MediaType"))
            stueck = " ".join(t for t in (modell, groesse, art) if t)
            if stueck:
                zeilen.append("Datentraeger: " + stueck)

    return "\n".join(zeilen)[:MAX_HARDWARE_ZEICHEN]


# -- Software ----------------------------------------------------------------------
def _software_eintraege() -> list[tuple[str, str]]:
    """(Name, Version) der installierten Programme aus den Windows-Uninstall-Schluesseln.
    Ohne Windows leer. Ueberspringt System-Komponenten und Updates ohne Namen."""
    if sys.platform != "win32":
        return []
    try:
        import winreg
    except ImportError:
        return []

    aeste = [(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
              winreg.KEY_WOW64_64KEY),
             (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
              winreg.KEY_WOW64_32KEY),
             (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", 0)]
    gefunden: list[tuple[str, str]] = []
    for hive, pfad, flag in aeste:
        try:
            schluessel = winreg.OpenKey(hive, pfad, 0, winreg.KEY_READ | flag)
        except OSError:
            continue
        try:
            anzahl = winreg.QueryInfoKey(schluessel)[0]
            for i in range(anzahl):
                try:
                    untername = winreg.EnumKey(schluessel, i)
                    unter = winreg.OpenKey(schluessel, untername, 0, winreg.KEY_READ | flag)
                except OSError:
                    continue
                try:
                    gefunden.append(_eintrag_lesen(winreg, unter))
                finally:
                    winreg.CloseKey(unter)
        finally:
            winreg.CloseKey(schluessel)
    return [e for e in gefunden if e]


def _eintrag_lesen(winreg, unter) -> tuple[str, str] | None:
    def wert(name):
        try:
            return winreg.QueryValueEx(unter, name)[0]
        except OSError:
            return None

    name = _text(wert("DisplayName"))
    if not name:
        return None
    if wert("SystemComponent") in (1, "1") or wert("ParentKeyName"):     # Komponenten/Teil-Updates auslassen
        return None
    if wert("ReleaseType") in ("Security Update", "Update", "Hotfix"):
        return None
    return name, _text(wert("DisplayVersion"))


def software_bericht(eintraege: list[tuple[str, str]] | None = None) -> str:
    """Alphabetische Liste "Name (Version)", doppelte zusammengefasst, Anzahl begrenzt."""
    roh = _software_eintraege() if eintraege is None else list(eintraege)
    gesehen: dict[str, tuple[str, str]] = {}   # Schluessel ohne Gross/Klein -> (Anzeigename, Version)
    for name, version in roh:
        name = _text(name)
        if name and name.casefold() not in gesehen:
            gesehen[name.casefold()] = (name, _text(version))
    sortiert = sorted(gesehen.values(), key=lambda nv: nv[0].casefold())
    zeilen = [f"- {n}" + (f" ({v})" if v else "") for n, v in sortiert[:MAX_SOFTWARE]]
    if len(sortiert) > MAX_SOFTWARE:
        zeilen.append(f"... und {len(sortiert) - MAX_SOFTWARE} weitere")
    kopf = f"{len(sortiert)} installierte Programme gefunden." if sortiert else "Keine Programmliste gefunden."
    return (kopf + ("\n" + "\n".join(zeilen) if zeilen else ""))[:MAX_SOFTWARE_ZEICHEN]


# -- Zusammenbau fuer das Feedback -------------------------------------------------
def zusatz_text(hardware: bool = False, software: bool = False, *,
                hw_fn: Callable[[], str] | None = None, sw_fn: Callable[[], str] | None = None) -> str:
    """Den an den Feedback-Text angehaengten, anonymisierten Block bauen (leer, wenn nichts gewollt
    ist oder nichts ermittelt wurde). hw_fn/sw_fn erlauben das Einspeisen in Tests."""
    teile: list[str] = []
    if hardware:
        hw = (hw_fn or hardware_bericht)()
        if hw and hw.strip():
            teile.append("Hardware (Bauteile):\n" + hw.strip())
    if software:
        sw = (sw_fn or software_bericht)()
        if sw and sw.strip():
            teile.append("Installierte Software:\n" + sw.strip())
    if not teile:
        return ""
    block = "=== SYSTEM-DETAILS (vom Nutzer freiwillig mitgesendet) ===\n" + "\n\n".join(teile)
    try:
        from .diagnose import anonymisieren
        block = anonymisieren(block)
    except Exception:  # noqa: BLE001 - Anonymisierung darf nie am Senden hindern
        pass
    return block[:MAX_GESAMT_ZEICHEN]
