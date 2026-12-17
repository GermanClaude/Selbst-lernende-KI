"""Nova auf dem USB-Stick (Owner-Wunsch 17.12.2026): "Nova einfach auf einen USB-Stick laden ... die sich dann selber
vernetzt, auch mit anderen Nova-Agenten im WLAN".

Was auf den Stick kommt (Ordner X:\\Nova):
  programm\\          - die installierte Nova (dieselbe Version wie hier, ~500 MB)
  daten\\             - eigener, leerer Datenordner (nichts Persoenliches) mit config\\settings.toml:
                       [netz] sichtbar = true, art = "usb"  -> sie sucht gleich andere Novas im WLAN (Kopplung per Code)
                       [update] modus = "aus"               -> ein Stick aktualisiert sich nicht von selbst
  Nova starten.cmd   - startet sie an jedem Windows-PC (Daten bleiben auf dem Stick)
  LIESMICH.txt
Schluessel (.env) kommen nur mit, wenn der Mensch es ausdruecklich will (verloren = weg). Ohne Schluessel kann die
Stick-Nova trotzdem koppeln, das Gedaechtnis teilen und Auftraege an gekoppelte Novas geben.
Nur echte Wechsellaufwerke; geht nur in der installierten Nova (aus dem Quellcode gibt es kein fertiges Programm).
"""
from __future__ import annotations

import shutil
import sys
import threading
import time
from pathlib import Path
from typing import Callable

from .logging_setup import get_logger

logger = get_logger()

ORDNER = "Nova"
_stand: dict = {"laeuft": False, "prozent": 0, "text": "", "fehler": "", "fertig": False}
_lock = threading.Lock()

START_CMD = """@echo off
rem Nova vom USB-Stick starten - die Daten bleiben auf dem Stick.
set "NOVA_DATEN=%~dp0daten"
start "" "%~dp0programm\\KI-App.exe" --app
"""

LIESMICH = """Nova auf dem USB-Stick
======================

Starten: Doppelklick auf "Nova starten.cmd" (an jedem Windows-PC).
Deine Daten (Gedaechtnis, Auftraege, Einstellungen) bleiben im Ordner "daten" auf dem Stick.

Diese Nova ist im WLAN sichtbar: Andere Novas im selben Netz erscheinen im Fenster "Nova-Netz".
Zum Koppeln zeigt die eine Nova einen 6-stelligen Code, den du bei der anderen eintippst.
Danach teilen sie das Gedaechtnis und koennen sich Auftraege schicken.

Sie aktualisiert sich nicht von selbst. Fuer eine neue Version: in deiner Nova am PC
"Nova auf USB-Stick" erneut ausfuehren (die Daten auf dem Stick bleiben erhalten).
"""
# Kein NOVA_STARTER: sonst hielte Nova die .cmd fuer ihren Starter (Autostart/Neustart wuerden eine Batch-Datei
# starten). Ohne ihn startet ein Neustart die KI-App.exe auf dem Stick - NOVA_DATEN erbt der neue Prozess.


def programm_quelle() -> Path | None:
    """Der Ordner der laufenden, installierten Nova (mit KI-App.exe) - None aus dem Quellcode."""
    if not getattr(sys, "frozen", False):
        return None
    ordner = Path(sys.executable).resolve().parent
    return ordner if (ordner / "KI-App.exe").is_file() and (ordner / "_internal").is_dir() else None


def laufwerke() -> list[dict]:
    """Wechsellaufwerke (USB-Sticks) mit Name und freiem Platz."""
    if sys.platform != "win32":
        return []
    import ctypes

    k = ctypes.windll.kernel32
    aus = []
    maske = k.GetLogicalDrives()
    for i in range(26):
        if not maske & (1 << i):
            continue
        wurzel = f"{chr(65 + i)}:\\"
        if k.GetDriveTypeW(ctypes.c_wchar_p(wurzel)) != 2:      # DRIVE_REMOVABLE
            continue
        frei = ctypes.c_ulonglong(0)
        gesamt = ctypes.c_ulonglong(0)
        if not k.GetDiskFreeSpaceExW(ctypes.c_wchar_p(wurzel), None, ctypes.byref(gesamt), ctypes.byref(frei)):
            continue
        name = ctypes.create_unicode_buffer(261)
        k.GetVolumeInformationW(ctypes.c_wchar_p(wurzel), name, 261, None, None, None, None, 0)
        aus.append({"laufwerk": wurzel[:2], "name": name.value or "USB-Stick", "frei": frei.value,
                    "gesamt": gesamt.value, "hat_nova": Path(wurzel, ORDNER, "programm", "KI-App.exe").is_file()})
    return aus


def _groesse(ordner: Path) -> int:
    return sum(p.stat().st_size for p in ordner.rglob("*") if p.is_file())


def zustand() -> dict:
    with _lock:
        stand = dict(_stand)
    q = programm_quelle()
    return {"moeglich": q is not None, "grund": "" if q else "Geht nur in der installierten Nova.",
            "laufwerke": laufwerke(), "stand": stand}


def _setzen(melde: Callable | None, **kw) -> None:
    with _lock:
        _stand.update(kw)
        stand = dict(_stand)
    if melde is not None:
        try:
            melde({"type": "usb", **stand})
        except Exception:  # noqa: BLE001
            pass


def anlegen_starten(laufwerk: str, root, *, schluessel: bool = False, melde: Callable | None = None,
                    quelle: Path | None = None, laufwerke_fn: Callable = laufwerke, im_thread: bool = True) -> dict:
    quelle = quelle or programm_quelle()
    if quelle is None:
        return {"ok": False, "error": "Nova auf USB-Stick geht nur in der installierten Nova."}
    gueltig = {lw["laufwerk"].upper(): lw for lw in laufwerke_fn()}
    lw = gueltig.get(str(laufwerk or "").upper()[:2])
    if lw is None:
        return {"ok": False, "error": "Das ist kein angeschlossener USB-Stick."}
    with _lock:
        if _stand["laeuft"]:
            return {"ok": False, "error": "Es wird schon ein Stick beschrieben."}
    bedarf = _groesse(quelle) + 20 * 1024 * 1024
    if lw["frei"] < bedarf and not lw.get("hat_nova"):
        return {"ok": False, "error": f"Zu wenig Platz: gebraucht ~{bedarf // 1048576} MB, frei {lw['frei'] // 1048576} MB."}
    ziel = Path(lw["laufwerk"] + "\\") / ORDNER
    _setzen(melde, laeuft=True, prozent=0, text="Starte \u2026", fehler="", fertig=False)
    arbeit = (lambda: _anlegen(quelle, ziel, Path(root) if root else None, schluessel, melde, bedarf))
    if im_thread:
        threading.Thread(target=arbeit, name="usb-nova", daemon=True).start()
    else:
        arbeit()
    return {"ok": True, "ziel": str(ziel)}


def _anlegen(quelle: Path, ziel: Path, root: Path | None, schluessel: bool, melde, bedarf: int) -> None:
    try:
        programm = ziel / "programm"
        neu = programm.with_name("programm.neu")
        if neu.exists():
            shutil.rmtree(neu, ignore_errors=True)
        geschrieben, zuletzt = 0, 0.0
        dateien = [p for p in quelle.rglob("*") if p.is_file()]
        for p in dateien:
            rel = p.relative_to(quelle)
            z = neu / rel
            z.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, z)
            geschrieben += p.stat().st_size
            if time.monotonic() - zuletzt > 0.4:
                zuletzt = time.monotonic()
                _setzen(melde, prozent=min(98, int(geschrieben * 100 / max(1, bedarf))),
                        text=f"Kopiere Nova \u2026 {geschrieben // 1048576} MB")
        if programm.exists():                      # alte Fassung erst ersetzen, wenn die neue komplett ist
            shutil.rmtree(programm, ignore_errors=True)
        neu.rename(programm)
        daten = ziel / "daten"
        (daten / "config").mkdir(parents=True, exist_ok=True)
        einst = daten / "config" / "settings.toml"
        if not einst.exists():
            einst.write_text('# Nova vom USB-Stick\n[netz]\nsichtbar = true\nart = "usb"\nname = "USB-Nova"\n\n'
                             '[update]\nmodus = "aus"\n', encoding="utf-8")
        if schluessel and root is not None and (root / ".env").is_file():
            shutil.copy2(root / ".env", daten / ".env")
        (ziel / "Nova starten.cmd").write_bytes(START_CMD.replace("\n", "\r\n").encode("ascii"))
        (ziel / "LIESMICH.txt").write_bytes(LIESMICH.replace("\n", "\r\n").encode("utf-8"))
        _setzen(melde, laeuft=False, prozent=100, fertig=True,
                text=f"Fertig: {ziel} \u2013 am anderen PC \u201eNova starten.cmd\u201c doppelklicken.")
    except OSError as exc:
        logger.info("USB-Nova ging nicht: %s", exc)
        _setzen(melde, laeuft=False, fehler=f"Ging nicht: {exc}"[:300])
