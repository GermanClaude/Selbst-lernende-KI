"""Ordner-Installation (ab 2.71): Nova liegt EINMAL entpackt in einem Programmordner statt als Einzeldatei.

Warum: Die Einzeldatei-exe (PyInstaller "onefile") packte sich bei JEDEM Start ~330 MB neu aus - das kostete
rund 6 Sekunden. Jetzt:
  * Desktop/Download: eine kleine KI-App.exe bzw. KI.exe = der STARTER (assistant/starter.py, wenige MB).
  * Programm: %LOCALAPPDATA%\\Nova\\programm\\<Version>\\ mit KI-App.exe, KI.exe und _internal\\ - einmal entpackt.
  * Daten (config/, data/, workspace/, .env) bleiben neben dem Starter - genau wie frueher neben der exe.
Der Starter startet das Programm mit NOVA_DATEN (Datenordner) und NOVA_STARTER (sein eigener Pfad).

Regel: Dauerhaft gespeicherte Pfade (Autostart, Verknuepfungen, Wachwort-Skript) zeigen IMMER auf den Starter
(starter_exe()), nie auf den versionierten Programmordner - der wechselt mit jedem Update.

Updates: das Programm kommt als signiertes Zip (Nova-Programm.zip + programm.sig, gleicher Schluessel wie
update.sig). Welche Version laeuft, steht in <Daten>/data/programm.json (auch fuer /zurueck).

Nur Standardbibliothek: dieses Modul steckt auch im Starter, und der muss klein bleiben.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import io
import json
import os
import re
import shutil
import sys
import time
import zipfile
from pathlib import Path

ZIP_NAME = "Nova-Programm.zip"
SIG_NAME = "programm.sig"
MARKER = ".nova-fertig"           # liegt im fertig entpackten Versionsordner
ZEIGER = "programm.json"          # <Daten>/data/programm.json: welche Version laufen soll
APP_EXE = "KI-App.exe"
TERMINAL_EXE = "KI.exe"
ENV_DATEN = "NOVA_DATEN"
ENV_STARTER = "NOVA_STARTER"
ENV_WURZEL = "NOVA_PROGRAMM_ORDNER"   # nur fuer Tests/Pruefungen: anderer Programmordner
MAX_ENTPACKT = 3 * 1024 ** 3      # Schutz vor Zip-Bomben (entpackt hoechstens 3 GB)
SIG_FORMAT = 1

# Oeffentlicher Schluessel des Entwicklers (derselbe wie in assistant/premium.py; ein Test prueft das).
OEFFENTLICH_N = int(
    "c43005df09dd2dcdb5a70ad53c6b21cc1a58307beaf5828c0c41577e0ddf1178e6b9d137e54889865772074f24afd3eb"
    "2cd26edf18af9ae194f00ff00a2bbeeab7ec87317c579875bcb97a7e4a6bade350d677fe19d0b23890a243793ffcdcec"
    "c98f3c88f1d785e7ae8697462d00b83844481683f9af1e43bed16c0b132aa425ead55d625161ae70ecda9ea2d906827d"
    "92b2ddaee22465cf121dc45ca057905f9e80be8e98bafa8f87369195a1a1df649c27c983e0e05f5df5d306cfdb29cf9d"
    "1d2f85f184631a4af14041ff81573b8eda001c3a9128564105c39ab7181ba495d2836aa46a42d6f574e5bb1476420041"
    "aba1bbd871dd837e310a7b7686dd216489e5f162b6282d5676498700f09adc55fad9c36e2f88250c7c49f343311a3bbb"
    "7dc413fb37f07c43ce86b3fbeecc9ba1687098aed777ea0e09c197584ef8b53bf171bac4c7e97ada3518ed87bf544895"
    "9dfb92c9ba9cb5b4f275142ca035a1a3b98a12d0a8de22c231683e6c40469264b58c13f59f22da92cf5e672f46aa3e0d", 16)
OEFFENTLICH_E = 65537
_SHA256_INFO = bytes.fromhex("3031300d060960864801650304020105000420")


# -- Versionen ------------------------------------------------------------------------------------
def parse_version(text: str) -> tuple[int, ...]:
    """'1.171.0' -> (1, 171, 0). Alles nach '-' oder '+' zaehlt nicht (wie im Updater)."""
    core = re.split(r"[-+ ]", str(text).strip().lstrip("vV"), maxsplit=1)[0]
    return tuple(int(n) for n in re.findall(r"\d+", core)) or (0,)


def _ist_versionsname(name: str) -> bool:
    return re.fullmatch(r"\d+(\.\d+){1,3}", name or "") is not None


# -- Orte -----------------------------------------------------------------------------------------
def programm_wurzel() -> Path:
    """Wo die entpackten Programmversionen liegen."""
    ueber = os.environ.get(ENV_WURZEL, "").strip()
    if ueber:
        return Path(ueber)
    basis = os.environ.get("LOCALAPPDATA", "").strip() or str(Path.home() / "AppData" / "Local")
    return Path(basis) / "Nova" / "programm"


def daten_ordner_fuer(exe_dir: Path) -> Path:
    """Der Datenordner zu einer gepackten exe (dieselbe Regel wie frueher in config.find_app_root):
    der Ordner der exe - ausser sie liegt im 'dist'-Ordner eines Projekts, dessen .env/settings dann gelten."""
    exe_dir = Path(exe_dir)
    parent = exe_dir.parent
    if (parent / "config").is_dir() and not (exe_dir / ".env").is_file():
        if (parent / ".env").is_file():
            return parent
        if (parent / "config" / "settings.toml").is_file() and not (exe_dir / "config" / "settings.toml").is_file():
            return parent
    return exe_dir


def starter_exe() -> Path:
    """Der DAUERHAFTE Pfad, mit dem man Nova startet: der Starter (Ordner-Installation) - sonst die laufende
    exe bzw. der Python-Interpreter. Fuer Autostart, Verknuepfungen, Neustart nach Updates."""
    s = os.environ.get(ENV_STARTER, "").strip()
    if s and Path(s).is_file():
        return Path(s)
    return Path(sys.executable)


def laeuft_als_programm() -> bool:
    """True = diese gepackte Nova laeuft aus einem Programmordner der Ordner-Installation (vom Starter)."""
    if not getattr(sys, "frozen", False):
        return False
    s = os.environ.get(ENV_STARTER, "").strip()
    return bool(s) and Path(s).is_file() and (Path(sys.executable).resolve().parent / MARKER).is_file()


# -- exe-Art (App/Terminal) -------------------------------------------------------------------------
def exe_art(pfad) -> str:
    """'app' (Windows-Programm ohne Konsole) oder 'terminal' - aus dem Programmkopf, sonst aus dem Namen
    ('KI-App (1).exe' zaehlt als App)."""
    try:
        with open(pfad, "rb") as fh:
            kopf = fh.read(4096)
        pe = int.from_bytes(kopf[0x3C:0x40], "little")
        if kopf[pe:pe + 4] == b"PE\0\0":
            subsystem = int.from_bytes(kopf[pe + 0x5C:pe + 0x5E], "little")
            if subsystem in (2, 3):
                return "app" if subsystem == 2 else "terminal"
    except (OSError, ValueError):
        pass
    stamm = re.sub(r"\s*\(\d+\)$", "", Path(str(pfad)).stem).strip().lower()
    return "app" if stamm.endswith("app") else "terminal"


def exe_name(art: str) -> str:
    return APP_EXE if art == "app" else TERMINAL_EXE


# -- Installierte Versionen + Zeiger ------------------------------------------------------------
def ist_fertig(ordner: Path) -> bool:
    ordner = Path(ordner)
    return (ordner / MARKER).is_file() and (ordner / APP_EXE).is_file() and (ordner / TERMINAL_EXE).is_file()


def installierte(wurzel: Path | None = None) -> list[str]:
    """Fertig entpackte Versionen, neueste zuerst."""
    wurzel = Path(wurzel) if wurzel is not None else programm_wurzel()
    try:
        namen = [p.name for p in wurzel.iterdir() if p.is_dir() and _ist_versionsname(p.name) and ist_fertig(p)]
    except OSError:
        return []
    return sorted(namen, key=parse_version, reverse=True)


def zeiger_pfad(daten: Path) -> Path:
    return Path(daten) / "data" / ZEIGER


def zeiger_lesen(daten: Path) -> str | None:
    try:
        wert = json.loads(zeiger_pfad(daten).read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError, AttributeError):
        return None
    wert = str(wert or "").strip()
    return wert if _ist_versionsname(wert) else None


def zeiger_setzen(daten: Path, version: str) -> None:
    if not _ist_versionsname(version):
        raise ValueError(f"keine Versionsnummer: {version!r}")
    ziel = zeiger_pfad(daten)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    tmp = ziel.with_name(ziel.name + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps({"version": version, "gesetzt": time.strftime("%Y-%m-%d %H:%M:%S")}),
                   encoding="utf-8")
    os.replace(tmp, ziel)


def waehlen(daten: Path, eigene: str, wurzel: Path | None = None) -> str | None:
    """Welche installierte Version soll starten? Zuerst die im Zeiger (Update, /zurueck), dann die des
    Starters, sonst die neueste vorhandene. None = noch keine da (der Starter richtet dann ein)."""
    vorhanden = installierte(wurzel)
    zeiger = zeiger_lesen(daten)
    if zeiger in vorhanden:
        return zeiger
    if eigene in vorhanden:
        return eigene
    return vorhanden[0] if vorhanden else None


def programm_exe(version: str, art: str, wurzel: Path | None = None) -> Path:
    wurzel = Path(wurzel) if wurzel is not None else programm_wurzel()
    return wurzel / version / exe_name(art)


def programm_umgebung(basis: dict, daten: Path, starter: Path) -> dict:
    """Umgebung fuer das Programm: Datenordner + Starter-Pfad mitgeben, PyInstaller-Reste des Starters weg
    (sonst haelt das Programm sich fuer einen Unterprozess des Starters)."""
    env = {k: v for k, v in basis.items() if not k.startswith("_PYI_") and not k.startswith("_MEI")}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    env[ENV_DATEN] = str(daten)
    env[ENV_STARTER] = str(starter)
    return env


# -- Signatur (wie updater.sig_pruefen, ohne Zusatz-Bibliothek) -----------------------------------
def signatur_ok(daten: bytes, signatur: bytes, n: int | None = None, e: int = OEFFENTLICH_E) -> bool:
    n = n or OEFFENTLICH_N           # erst beim Aufruf lesen (Tests setzen einen Testschluessel ein)
    k = (n.bit_length() + 7) // 8
    if len(signatur) != k:
        return False
    em = pow(int.from_bytes(signatur, "big"), e, n).to_bytes(k, "big")
    t = _SHA256_INFO + hashlib.sha256(daten).digest()
    erwartet = b"\x00\x01" + b"\xff" * (k - len(t) - 3) + b"\x00" + t
    return hmac.compare_digest(em, erwartet)


def sha256_datei(quelle) -> str:
    """SHA-256 von Bytes oder einer Datei (stueckweise - das Zip ist gross)."""
    h = hashlib.sha256()
    if isinstance(quelle, (bytes, bytearray)):
        h.update(quelle)
    else:
        with open(quelle, "rb") as fh:
            for stueck in iter(lambda: fh.read(1 << 20), b""):
                h.update(stueck)
    return h.hexdigest()


def sig_pruefen(quelle, huelle, version: str | None = None, n: int | None = None) -> tuple[bool, str]:
    """Prueft das Programm-Zip (Bytes oder Datei) gegen programm.sig. (ok, Grund)."""
    try:
        if isinstance(huelle, (bytes, bytearray)):
            huelle = json.loads(bytes(huelle).decode("utf-8", "replace"))
        elif isinstance(huelle, str):
            huelle = json.loads(huelle)
    except (ValueError, UnicodeDecodeError):
        return False, "Signaturdatei ist unlesbar"
    if not isinstance(huelle, dict):
        return False, "Signaturdatei hat ein unbekanntes Format"
    if int(huelle.get("format") or SIG_FORMAT) != SIG_FORMAT:
        return False, "Signaturdatei hat eine neuere Format-Version"
    erwartet = str(huelle.get("sha256") or "").strip().lower()
    if len(erwartet) != 64:
        return False, "Signaturdatei enthaelt keinen gueltigen SHA-256"
    if version and str(huelle.get("version") or "").strip() not in ("", str(version)):
        return False, f"Signatur gilt fuer Version {huelle.get('version')}, nicht fuer {version}"
    try:
        sig = base64.b64decode(str(huelle.get("sig") or ""), validate=False)
    except (ValueError, TypeError):
        return False, "Signatur ist kein gueltiges Base64"
    if not signatur_ok(erwartet.encode("ascii"), sig, n=n):
        return False, "Signatur ist nicht vom Entwickler (oder die Datei wurde veraendert)"
    if sha256_datei(quelle) != erwartet:
        return False, "Die Datei passt nicht zur Signatur (Download beschaedigt?)"
    return True, ""


# -- Entpacken ------------------------------------------------------------------------------------
def _sicherer_name(name: str) -> bool:
    teile = name.replace("\\", "/").split("/")
    return not (name.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", name) or ".." in teile)


def entpacken(quelle, version: str, wurzel: Path | None = None, fortschritt=None) -> Path:
    """Entpackt das Programm-Zip (Bytes oder Datei) als <wurzel>/<version>/ und setzt die Fertig-Marke.
    Erst in einen Nebenordner, dann umbenennen - ein halb entpackter Ordner gilt nie als fertig.
    fortschritt(fertig_bytes, gesamt_bytes): fuer den Update-Ladebildschirm (optional)."""
    if not _ist_versionsname(version):
        raise ValueError(f"keine Versionsnummer: {version!r}")
    wurzel = Path(wurzel) if wurzel is not None else programm_wurzel()
    wurzel.mkdir(parents=True, exist_ok=True)
    tmp = wurzel / f"{version}.neu-{os.getpid()}"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    try:
        datei = io.BytesIO(bytes(quelle)) if isinstance(quelle, (bytes, bytearray)) else open(quelle, "rb")
        with datei, zipfile.ZipFile(datei) as zf:
            eintraege = zf.infolist()
            summe = sum(max(0, e.file_size) for e in eintraege)
            if summe > MAX_ENTPACKT:
                raise ValueError("Das Programm-Paket ist unplausibel gross - abgebrochen.")
            basis = tmp.resolve()
            fertig = 0
            for e in eintraege:
                if not _sicherer_name(e.filename):
                    raise ValueError(f"Unsicherer Pfad im Programm-Paket: {e.filename}")
                ziel = (tmp / e.filename).resolve()
                if ziel != basis and basis not in ziel.parents:
                    raise ValueError(f"Unsicherer Pfad im Programm-Paket: {e.filename}")
                if e.is_dir():
                    ziel.mkdir(parents=True, exist_ok=True)
                    continue
                ziel.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(e) as src, open(ziel, "wb") as dst:
                    shutil.copyfileobj(src, dst, 1 << 20)
                fertig += max(0, e.file_size)
                if fortschritt is not None:
                    try:
                        fortschritt(fertig, summe)
                    except Exception:  # noqa: BLE001 - die Anzeige darf das Entpacken nie stoeren
                        pass
        inhalt = tmp
        kinder = [p for p in tmp.iterdir()]
        if len(kinder) == 1 and kinder[0].is_dir() and (kinder[0] / APP_EXE).is_file():
            inhalt = kinder[0]            # Zip mit einem obersten Ordner (z.B. "Nova-Programm/")
        return fertig_machen(inhalt, version, wurzel)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def fertig_machen(inhalt: Path, version: str, wurzel: Path | None = None) -> Path:
    """Einen fertig gefuellten Nebenordner zur Programmversion <wurzel>/<version> machen: Fertig-Marke setzen und
    umbenennen. Gemeinsam fuer das Entpacken des ganzen Zips und das Teil-Update (programm_delta)."""
    if not _ist_versionsname(version):
        raise ValueError(f"keine Versionsnummer: {version!r}")
    wurzel = Path(wurzel) if wurzel is not None else programm_wurzel()
    inhalt = Path(inhalt)
    if not ((inhalt / APP_EXE).is_file() and (inhalt / TERMINAL_EXE).is_file()):
        raise ValueError("Im Programm-Paket fehlen KI-App.exe/KI.exe.")
    (inhalt / MARKER).write_text(json.dumps({"version": version, "entpackt": time.strftime("%Y-%m-%d %H:%M:%S")}),
                                 encoding="utf-8")
    ziel = wurzel / version
    if ziel.exists():                 # unvollstaendiger/alter Rest: beiseite und weg
        alt = wurzel / f"{version}.alt-{os.getpid()}"
        os.replace(ziel, alt)
        shutil.rmtree(alt, ignore_errors=True)
    os.replace(inhalt, ziel)
    return ziel


def aufraeumen(daten: Path | None, behalten: int = 1, wurzel: Path | None = None,
               laufend: str | None = None) -> list[str]:
    """Alte Programmversionen loeschen: es bleiben die im Zeiger, die laufende, die neueste und 'behalten'
    weitere (fuer /zurueck). Reste abgebrochener Entpackungen kommen weg. Gibt die geloeschten zurueck."""
    wurzel = Path(wurzel) if wurzel is not None else programm_wurzel()
    vorhanden = installierte(wurzel)
    schonen = set(vorhanden[: 1 + max(0, int(behalten))])
    if daten is not None and zeiger_lesen(daten):
        schonen.add(zeiger_lesen(daten))
    if laufend:
        schonen.add(laufend)
    weg: list[str] = []
    for v in vorhanden:
        if v not in schonen:
            shutil.rmtree(wurzel / v, ignore_errors=True)
            if not (wurzel / v).exists():
                weg.append(v)
    try:
        for rest in wurzel.iterdir():
            if re.search(r"\.(neu|alt)-\d+$", rest.name) or rest.name.endswith(".download"):
                if rest.is_dir():
                    shutil.rmtree(rest, ignore_errors=True)
                else:
                    try:
                        rest.unlink()
                    except OSError:
                        pass
    except OSError:
        pass
    return weg
