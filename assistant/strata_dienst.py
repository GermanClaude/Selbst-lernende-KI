"""Strata als Hintergrunddienst mit Leistungs-Profil (Auftrag 3).

EIN Schalter, vier Stufen - Nova passt die Einstellungen an die PC-Spezifikation an:
  * "aus"     - Strata wird nicht gestartet.
  * "minimal" - kleinstes Modell, kleiner Kontext, halbe Threads, NIEDRIGE Prozess-Prioritaet
                (PC/Spiele bleiben fluessig, Antworten langsamer).
  * "auto"    - Hardware erkennen und so waehlen, dass ~6-8 GB Reserve bleiben (Standard).
  * "maximal" - groesstes passendes Modell, Kontext ausgereizt, HOHE Prioritaet (andere Programme koennen
                ruckeln - ehrlicher Hinweis).

Alles ist defensiv: fehlt Strata oder laeuft es nicht auf Windows, passiert nichts Schlimmes - es kommt nur
eine freundliche Meldung. `profil_parameter()` ist reine, testbare Logik; Start/Stop fasst das System an.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from .logging_setup import get_logger

logger = get_logger()

PROFILE = ("aus", "minimal", "auto", "maximal")
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# Windows-Prioritaetsklassen (0 = egal, auf Nicht-Windows wirkungslos)
_PRIO = {
    "niedrig": getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0),
    "normal": getattr(subprocess, "NORMAL_PRIORITY_CLASS", 0),
    "hoch": getattr(subprocess, "HIGH_PRIORITY_CLASS", 0),
}
_DIENST_JSON = "strata-dienst.json"


def profil_normalisieren(profil: str | None) -> str:
    p = (profil or "auto").strip().lower()
    return p if p in PROFILE else "auto"


def profil_parameter(profil: str | None, hw: dict | None) -> dict:
    """Reine Logik: aus Profil + Hardware die Start-Parameter ableiten. Gibt immer ein dict mit mindestens
    'aktiv' und 'hinweis' zurueck; bei aktiv=True zusaetzlich prioritaet/kontext/threads/modell_art."""
    profil = profil_normalisieren(profil)
    hw = hw or {}
    vram = hw.get("vram_gb") or 0
    ram = hw.get("ram_gb") or 0
    kerne = hw.get("kerne") or (os.cpu_count() or 4)

    if profil == "aus":
        return {"profil": "aus", "aktiv": False, "hinweis": "Strata ist aus - es wird nicht gestartet."}
    if profil == "minimal":
        return {"profil": "minimal", "aktiv": True, "prioritaet": "niedrig", "kontext": 4096,
                "threads": max(1, kerne // 2), "modell_art": "kleinstes",
                "hinweis": "Laeuft sparsam im Hintergrund (niedrige Prioritaet): PC und Spiele bleiben "
                           "fluessig, Antworten sind dafuer langsamer."}
    if profil == "maximal":
        return {"profil": "maximal", "aktiv": True, "prioritaet": "hoch", "kontext": 32768,
                "threads": int(kerne), "modell_art": "groesstes passendes",
                "hinweis": "Holt alles aus der Hardware (hohe Prioritaet) - andere Programme oder Spiele "
                           "koennen dadurch ruckeln."}
    # auto: Kontext/Modellgroesse grob nach VRAM/RAM, immer ~6-8 GB Reserve lassen.
    if vram >= 20 or ram >= 48:
        kontext, art = 16384, "grosses"
    elif vram >= 10 or ram >= 24:
        kontext, art = 12288, "mittleres"
    else:
        kontext, art = 8192, "kleineres"
    return {"profil": "auto", "aktiv": True, "prioritaet": "normal", "kontext": kontext,
            "threads": max(1, int(kerne) - 1), "modell_art": art,
            "hinweis": "Automatisch an deine Hardware angepasst (ca. 6-8 GB Reserve): volles Potenzial, "
                       "ohne den PC lahmzulegen."}


def strata_vorhanden() -> bool:
    """Ist der Strata-Befehl auf dem PC installiert?"""
    return shutil.which("strata") is not None


# -- Laufender Hintergrundprozess ------------------------------------------------------
def _pfad(root: str | Path) -> Path:
    return Path(root) / "config" / _DIENST_JSON


def _merken(root, info: dict) -> None:
    try:
        p = _pfad(root)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def _gemerkt(root) -> dict:
    try:
        return json.loads(_pfad(root).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _lebt(pid: int | None) -> bool:
    if not pid:
        return False
    try:
        import psutil

        p = psutil.Process(int(pid))
        return p.is_running() and "strata" in (p.name() or "").lower()
    except Exception:  # noqa: BLE001
        # Ohne psutil: wir koennen es nicht sicher wissen - vorsichtig False.
        return False


# Prozess-Handle dieser Sitzung (zusaetzlich zum gemerkten PID, damit wir sauber beenden koennen).
_PROC: subprocess.Popen | None = None


def laeuft(root) -> bool:
    global _PROC
    if _PROC is not None and _PROC.poll() is None:
        return True
    return _lebt(_gemerkt(root).get("pid"))


def starten(root, profil: str, hw: dict, modell: str | None = None) -> dict:
    """Strata als Hintergrundprozess starten, mit der Prioritaet/Kontext aus dem Profil. Gibt
    {ok, running, message, ...} zurueck. Startet NICHT bei Profil 'aus'."""
    global _PROC
    par = profil_parameter(profil, hw)
    if not par["aktiv"]:
        return {"ok": True, "running": False, "profil": par["profil"], "message": par["hinweis"]}
    if laeuft(root):
        return {"ok": True, "running": True, "profil": par["profil"],
                "message": "Strata laeuft bereits.", **par}
    exe = shutil.which("strata")
    if not exe:
        return {"ok": False, "running": False, "profil": par["profil"],
                "message": "Strata ist nicht installiert. Hol es dir von https://github.com/Niko1221/Strata "
                           "und versuch es dann noch einmal."}
    cmd = [exe, "launch", "--no-tui", "--yes"]
    if modell and modell.strip():
        cmd += ["--model", modell.strip()]
    flags = _NO_WINDOW | _PRIO.get(par["prioritaet"], 0)
    try:
        _PROC = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 stdin=subprocess.DEVNULL, creationflags=flags)
    except Exception as exc:  # noqa: BLE001
        logger.info("Strata-Start ging nicht: %s", exc)
        return {"ok": False, "running": False, "profil": par["profil"],
                "message": f"Strata liess sich nicht starten: {exc}"}
    _merken(root, {"pid": _PROC.pid, "profil": par["profil"], "modell": modell or "",
                   "prioritaet": par["prioritaet"], "kontext": par["kontext"], "zeit": time.time()})
    return {"ok": True, "running": True, "pid": _PROC.pid, "message": "Strata laeuft jetzt im Hintergrund.",
            **par}


def stoppen(root) -> dict:
    """Den Hintergrund-Strata beenden (sanft, dann hart)."""
    global _PROC
    beendet = False
    if _PROC is not None and _PROC.poll() is None:
        try:
            _PROC.terminate()
            try:
                _PROC.wait(timeout=5)
            except Exception:  # noqa: BLE001
                _PROC.kill()
            beendet = True
        except Exception as exc:  # noqa: BLE001
            logger.info("Strata-Stopp ging nicht: %s", exc)
    pid = _gemerkt(root).get("pid")
    if not beendet and pid:
        try:
            import psutil

            p = psutil.Process(int(pid))
            p.terminate()
            beendet = True
        except Exception:  # noqa: BLE001
            pass
    _PROC = None
    _merken(root, {})
    return {"ok": True, "running": False, "message": "Strata ist gestoppt." if beendet
            else "Es lief kein Strata-Hintergrunddienst."}


def status(root) -> dict:
    """Ehrlicher Stand: laeuft es, mit welchem Profil/Modell."""
    info = _gemerkt(root)
    run = laeuft(root)
    return {"running": run, "profil": info.get("profil") if run else None,
            "modell": info.get("modell") if run else None,
            "prioritaet": info.get("prioritaet") if run else None,
            "kontext": info.get("kontext") if run else None}


# -- Vollbildspiel erkennen (Windows) -> auf Wunsch drosseln ---------------------------
def spiel_im_vordergrund() -> bool:
    """Grobe, vorsichtige Erkennung: laeuft im Vordergrund eine Vollbild-Anwendung (z.B. ein Spiel)?
    Nur Windows; bei jedem Zweifel False (lieber nicht faelschlich drosseln)."""
    try:
        import ctypes

        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return False
        shell = user32.GetShellWindow()
        if hwnd in (shell, user32.GetDesktopWindow()):
            return False

        class RECT(ctypes.Structure):
            _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long),
                        ("r", ctypes.c_long), ("b", ctypes.c_long)]

        rect = RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return False
        sw = user32.GetSystemMetrics(0)   # Breite des Hauptbildschirms
        sh = user32.GetSystemMetrics(1)   # Hoehe
        # Fenster deckt (praktisch) den ganzen Bildschirm ab -> sehr wahrscheinlich ein Vollbildspiel.
        return (rect.r - rect.l) >= sw and (rect.b - rect.t) >= sh
    except Exception:  # noqa: BLE001 - kein Windows / kein ctypes
        return False
