"""Hardware-Erkennung (vor allem Windows) fuer das Strata-Leistungs-Profil: GPU-Name, VRAM, RAM, physische
Kerne. Die Werte werden gecacht (config/hardware.json); 'neu messen' erzwingt eine frische Messung. Alles
degradiert freundlich: laesst sich etwas nicht ermitteln, steht dort None/null, nichts stuerzt ab.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

HARDWARE_JSON = "hardware.json"
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)   # unter Windows kein Konsolenfenster aufblitzen


def _run(cmd: list[str], timeout: float = 8.0) -> str:
    """Ein Hilfsprogramm aufrufen und die Ausgabe holen; bei jedem Problem leer."""
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout,
                             creationflags=_NO_WINDOW)
        return out.stdout or ""
    except Exception:  # noqa: BLE001 - Programm fehlt / Timeout / kein Windows
        return ""


def _nvidia() -> tuple[str | None, float | None]:
    """(Name, VRAM in GB) der NVIDIA-GPU via nvidia-smi - die zuverlaessigste Quelle, wenn vorhanden."""
    out = _run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"])
    for line in out.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 2 and parts[1].replace(".", "", 1).isdigit():
            return parts[0] or None, round(float(parts[1]) / 1024, 1)   # MiB -> GB
    return None, None


def _gpu_windows() -> tuple[str | None, float | None]:
    """GPU-Name + VRAM (GB) ueber Windows (CIM/PowerShell), falls kein nvidia-smi. AdapterRAM ist bei
    >4 GB oft zu klein (alter 32-Bit-Wert) - dann ist VRAM eben unbekannt (None)."""
    ps = ("Get-CimInstance Win32_VideoController | Sort-Object AdapterRAM -Descending | "
          "Select-Object -First 1 Name,AdapterRAM | ConvertTo-Json -Compress")
    out = _run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps])
    name, vram = None, None
    try:
        d = json.loads(out) if out.strip() else {}
        if isinstance(d, list):
            d = d[0] if d else {}
        name = (str(d.get("Name") or "")).strip() or None
        ram = d.get("AdapterRAM")
        if isinstance(ram, (int, float)) and ram > 0:
            gb = ram / (1024 ** 3)
            if 0.3 <= gb <= 4.05:   # ueber ~4 GB ist der 32-Bit-Wert unglaubwuerdig -> lieber unbekannt
                vram = round(gb, 1)
    except Exception:  # noqa: BLE001
        pass
    return name, vram


def _ram_gb() -> float | None:
    try:
        import psutil

        return round(psutil.virtual_memory().total / (1024 ** 3), 1)
    except Exception:  # noqa: BLE001
        return None


def _physische_kerne() -> int | None:
    try:
        import psutil

        kerne = psutil.cpu_count(logical=False)
        if kerne:
            return int(kerne)
    except Exception:  # noqa: BLE001
        pass
    log = os.cpu_count()
    return max(1, log // 2) if log else None   # grobe Schaetzung ohne psutil (meist 2 Threads/Kern)


def messen() -> dict:
    """Frisch messen (ohne Cache). Gibt {gpu, vram_gb, ram_gb, kerne, zeit}; Unbekanntes = None."""
    name, vram = _nvidia()
    if not name:
        wname, wvram = _gpu_windows()
        name = name or wname
        vram = vram if vram is not None else wvram
    return {"gpu": name, "vram_gb": vram, "ram_gb": _ram_gb(),
            "kerne": _physische_kerne(), "zeit": time.time()}


def _pfad(root: str | Path) -> Path:
    return Path(root) / "config" / HARDWARE_JSON


def laden(root: str | Path, neu: bool = False) -> dict:
    """Gecachte Hardware-Infos lesen; neu=True misst frisch und speichert (fuer den Knopf 'neu messen').
    Fehlt die Datei, wird einmal gemessen und gespeichert."""
    pfad = _pfad(root)
    if not neu:
        try:
            daten = json.loads(pfad.read_text(encoding="utf-8"))
            if isinstance(daten, dict) and (daten.get("gpu") is not None or daten.get("ram_gb")):
                return daten
        except Exception:  # noqa: BLE001
            pass
    hw = messen()
    try:
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_text(json.dumps(hw, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return hw


# ------------------------------------------------------------------------------------------------------------
# Ausfuehrlicher Steckbrief (Owner-Wunsch 16.12.2026): bei Fehlern sofort sehen, auf welcher Technik Nova lief -
# Prozessor, Grafik + Treiber, RAM, Mainboard, Geraete-/Gehaeusetyp, Datentraeger, Bildschirme, Netzwerk-Adapter,
# Windows-Ausgabe und welcher Virenschutz aktiv ist (blockiert der etwas?). BEWUSST NIE: Seriennummern,
# MAC-Adressen, WLAN-Namen, IP-Adressen, Rechner- oder Benutzernamen. Nur lesen (CIM), einmal pro Woche im
# Hintergrund, nie im Test und nie im Ping selbst.
STECKBRIEF_ALTER_TAGE = 7

_STECKBRIEF_PS = r"""
$ErrorActionPreference = 'SilentlyContinue'
function T($s, $n = 80) { if ($null -eq $s) { return $null }; $t = "$s".Trim(); if ($t.Length -gt $n) { $t.Substring(0, $n) } else { $t } }
$r = [ordered]@{}
$cs = Get-CimInstance Win32_ComputerSystem
$r.geraet = [ordered]@{ hersteller = T $cs.Manufacturer; modell = T $cs.Model; pc_typ = $cs.PCSystemType }
$enc = Get-CimInstance Win32_SystemEnclosure | Select-Object -First 1
$r.gehaeuse = @($enc.ChassisTypes)
$bb = Get-CimInstance Win32_BaseBoard | Select-Object -First 1
$r.mainboard = [ordered]@{ hersteller = T $bb.Manufacturer; modell = T $bb.Product }
$bios = Get-CimInstance Win32_BIOS | Select-Object -First 1
$r.bios = [ordered]@{ hersteller = T $bios.Manufacturer; version = T $bios.SMBIOSBIOSVersion 40 }
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$r.cpu = [ordered]@{ name = T $cpu.Name; kerne = $cpu.NumberOfCores; threads = $cpu.NumberOfLogicalProcessors; mhz = $cpu.MaxClockSpeed }
$r.gpus = @(Get-CimInstance Win32_VideoController | Select-Object -First 4 | ForEach-Object { [ordered]@{ name = T $_.Name; treiber = T $_.DriverVersion 30; aufloesung = "$($_.CurrentHorizontalResolution)x$($_.CurrentVerticalResolution)"; hz = $_.CurrentRefreshRate } })
$mem = @(Get-CimInstance Win32_PhysicalMemory)
$r.ram = [ordered]@{ gb = [math]::Round((($mem | Measure-Object Capacity -Sum).Sum) / 1GB, 1); riegel = $mem.Count; mhz = ($mem | Select-Object -First 1).ConfiguredClockSpeed }
$r.datentraeger = @(Get-PhysicalDisk | Select-Object -First 8 | ForEach-Object { [ordered]@{ modell = T $_.FriendlyName; gb = [math]::Round($_.Size / 1GB); art = "$($_.MediaType)"; bus = "$($_.BusType)" } })
$r.bildschirme = @(Get-CimInstance -Namespace root\wmi WmiMonitorID | Select-Object -First 6 | ForEach-Object { $n = (@($_.UserFriendlyName) | Where-Object { $_ -ne 0 } | ForEach-Object { [char]$_ }) -join ''; $h = (@($_.ManufacturerName) | Where-Object { $_ -ne 0 } | ForEach-Object { [char]$_ }) -join ''; [ordered]@{ name = T $n 40; hersteller = T $h 10 } })
$r.netzwerk = @(Get-CimInstance Win32_NetworkAdapter -Filter 'PhysicalAdapter=True' | Select-Object -First 8 | ForEach-Object { [ordered]@{ name = T $_.Name; verbunden = ($_.NetConnectionStatus -eq 2) } })
$os = Get-CimInstance Win32_OperatingSystem
$dv = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion').DisplayVersion
$r.system = [ordered]@{ name = T $os.Caption; version = T $os.Version 20; build = T $os.BuildNumber 10; ausgabe = T $dv 10; bit = T $os.OSArchitecture 10 }
$r.virenschutz = @(Get-CimInstance -Namespace root/SecurityCenter2 AntiVirusProduct | Select-Object -First 5 | ForEach-Object { $s = [int]$_.productState; [ordered]@{ name = T $_.displayName 50; aktiv = ((($s -shr 12) -band 0xF) -eq 1); aktuell = ((($s -shr 4) -band 0xF) -eq 0) } })
$r.firewall = @(Get-CimInstance -Namespace root/SecurityCenter2 FirewallProduct | Select-Object -First 5 | ForEach-Object { T $_.displayName 50 })
$r | ConvertTo-Json -Depth 5 -Compress
"""

_GEHAEUSE = {3: "Desktop", 4: "Desktop (flach)", 5: "Pizza-Box", 6: "Mini-Tower", 7: "Tower", 8: "Tragbar",
             9: "Laptop", 10: "Notebook", 11: "Handheld", 13: "All-in-One", 14: "Sub-Notebook", 15: "Platzsparend",
             23: "Rack-Server", 24: "Gehaeuse (Einschub)", 30: "Tablet", 31: "Convertible", 32: "Detachable",
             35: "Mini-PC", 36: "Stick-PC"}
_VERBOTEN = ("serial", "seriennummer", "mac", "ssid", "ipaddress", "ip_adresse", "hostname", "username")


def _gekuerzt(wert, tiefe: int = 0):
    """Begrenzen (Laenge, Anzahl, Tiefe) und alles entfernen, was nach Kennung aussieht (Sicherheitsnetz)."""
    if tiefe > 4:
        return None
    if isinstance(wert, dict):
        return {str(k)[:30]: _gekuerzt(v, tiefe + 1) for k, v in list(wert.items())[:20]
                if not any(b in str(k).lower() for b in _VERBOTEN)}
    if isinstance(wert, list):
        return [_gekuerzt(v, tiefe + 1) for v in wert[:10]]
    if isinstance(wert, str):
        return wert[:80]
    if isinstance(wert, (int, float, bool)) or wert is None:
        return wert
    return str(wert)[:80]


def _cpu_mathe() -> list[str]:
    """CPU-Mathe-/Beschleunigungs-Befehlssaetze (SIMD) - wichtig dafuer, ob Novas lokale KI (ONNX, ctranslate2,
    Sprachmodelle) schnell laeuft. Aus numpy gelesen (Nova bundelt es ohnehin), ganz ohne Zusatzmessung.
    Gibt die gaengigen aktiven zurueck, z.B. ['SSE2', 'SSE4.2', 'AVX', 'FMA', 'AVX2', 'AVX-512']."""
    try:
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                from numpy._core._multiarray_umath import __cpu_features__ as cf   # numpy >= 2
            except Exception:  # noqa: BLE001
                from numpy.core._multiarray_umath import __cpu_features__ as cf    # numpy < 2
    except Exception:  # noqa: BLE001 - ohne numpy einfach leer
        return []
    kandidaten = (("SSE2", "SSE2"), ("SSE42", "SSE4.2"), ("AVX", "AVX"), ("FMA3", "FMA"),
                  ("AVX2", "AVX2"), ("AVX512F", "AVX-512"), ("NEON", "NEON"), ("ASIMD", "ASIMD"))
    return [name for schluessel, name in kandidaten if cf.get(schluessel)]


def _steckbrief_linux() -> dict:
    import platform

    sb: dict = {"system": {"name": f"{platform.system()} {platform.release()}"[:60]}}
    try:
        modelle = [z.split(":", 1)[1].strip() for z in Path("/proc/cpuinfo").read_text(errors="replace").splitlines()
                   if z.lower().startswith("model name")]
        sb["cpu"] = {"name": (modelle[0] if modelle else "")[:80], "threads": len(modelle) or os.cpu_count()}
    except OSError:
        sb["cpu"] = {"threads": os.cpu_count()}
    mathe = _cpu_mathe()
    if mathe:
        sb["cpu"]["mathe"] = mathe
    try:
        for z in Path("/proc/meminfo").read_text().splitlines():
            if z.startswith("MemTotal:"):
                sb["ram"] = {"gb": round(int(z.split()[1]) / 1024 / 1024, 1)}
    except (OSError, ValueError, IndexError):
        pass
    if Path("/.dockerenv").exists() or os.environ.get("NOVA_CLOUD") == "1":
        sb["geraet"] = {"typ": "Container/Cloud"}
    return sb


def steckbrief() -> dict:
    """Frisch messen (dauert ein paar Sekunden). Unbekanntes fehlt einfach. Nie eine Ausnahme."""
    import sys as _sys

    if _sys.platform != "win32":
        return _gekuerzt(_steckbrief_linux())
    import base64 as _b64

    kodiert = _b64.b64encode(_STECKBRIEF_PS.encode("utf-16-le")).decode("ascii")
    roh = _run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", kodiert],
               timeout=45.0).strip()
    try:
        daten = json.loads(roh.splitlines()[-1]) if roh else {}
    except (ValueError, IndexError):
        daten = {}
    if not isinstance(daten, dict):
        daten = {}
    typen = [t for t in (daten.get("gehaeuse") or []) if isinstance(t, int)]
    daten["gehaeuse"] = ", ".join(dict.fromkeys(_GEHAEUSE.get(t, f"Typ {t}") for t in typen)) or None
    mathe = _cpu_mathe()
    if mathe:
        daten.setdefault("cpu", {})
        if isinstance(daten["cpu"], dict):
            daten["cpu"]["mathe"] = mathe        # Befehlssaetze (AVX usw.) - "Mathe-Support"
    return _gekuerzt(daten)


def steckbrief_auffrischen(root: str | Path, max_alter_tage: float = STECKBRIEF_ALTER_TAGE, messen_fn=None) -> bool:
    """Steckbrief in config/hardware.json erneuern, wenn er fehlt oder aelter als max_alter_tage ist.
    Im Testlauf nie (keine echte Systemabfrage). True, wenn neu gemessen wurde."""
    from .feedback import testlauf_ohne_netz

    if messen_fn is None and testlauf_ohne_netz():
        return False
    pfad = _pfad(root)
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
        if not isinstance(daten, dict):
            daten = {}
    except (OSError, ValueError):
        daten = {}
    alter = time.time() - float(daten.get("steckbrief_zeit") or 0)
    if daten.get("steckbrief") and alter < max_alter_tage * 86400:
        return False
    sb = (messen_fn or steckbrief)()
    if not sb:
        return False
    daten["steckbrief"] = sb
    daten["steckbrief_zeit"] = time.time()
    try:
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_text(json.dumps(daten, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError:
        return False
    return True
