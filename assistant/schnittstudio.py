"""Ein Video-Schnittprogramm auf dem PC finden, oeffnen oder (kostenlos) installieren - fuer den
Charakter "Filmemacher".

Der Filmemacher schneidet das Zuverlaessige per ffmpeg (medien.py); fuer feinere, sichtbare Arbeit
oeffnet er ein echtes Schnittprogramm und bedient es am Bildschirm. Dieses Modul sucht bekannte
Programme, oeffnet eins und kann ein kostenloses per winget nachinstallieren.

Reine Logik: `glob_muster`, `finde_editoren` (Sucher injizierbar), `installiere` (Runner injizierbar),
`vorschlag_text`. IO: `oeffne`.
"""
from __future__ import annotations

import glob as _glob
import os
import shutil
import subprocess
import sys

# Name -> Liste von Pfadmustern (Platzhalter *). Kostenlose zuerst: Shotcut, Kdenlive, OpenShot,
# DaVinci Resolve (Gratis-Version), Avidemux.
EDITOREN = [
    ("Shotcut", [r"{pf}\Shotcut\shotcut.exe", r"{pf86}\Shotcut\shotcut.exe"]),
    ("Kdenlive", [r"{pf}\kdenlive\bin\kdenlive.exe", r"{pf}\Kdenlive\bin\kdenlive.exe"]),
    ("OpenShot", [r"{pf}\OpenShot Video Editor\openshot-qt.exe",
                  r"{pf86}\OpenShot Video Editor\openshot-qt.exe"]),
    ("DaVinci Resolve", [r"{pf}\Blackmagic Design\DaVinci Resolve\Resolve.exe"]),
    ("Avidemux", [r"{pf}\Avidemux *\avidemux.exe", r"{pf86}\Avidemux *\avidemux.exe"]),
    ("VSDC", [r"{pf86}\VSDC Free Video Editor\vsdc.exe", r"{pf}\VSDC Free Video Editor\vsdc.exe"]),
    ("HitFilm", [r"{pf}\FXhome\HitFilm*\HitFilm*.exe"]),
    ("Adobe Premiere Pro", [r"{pf}\Adobe\Adobe Premiere Pro *\Adobe Premiere Pro.exe"]),
]

# winget-IDs fuer das Nachinstallieren (nur kostenlose).
WINGET_IDS = {
    "Shotcut": "Meltytech.Shotcut",
    "Kdenlive": "KDE.Kdenlive",
    "OpenShot": "OpenShot.OpenShot",
    "DaVinci Resolve": "BlackmagicDesign.DaVinciResolve",
    "Avidemux": "Avidemux.Avidemux",
}

# Kostenlose zum Vorschlagen, wenn gar nichts da ist.
KOSTENLOS = [
    ("Shotcut", "https://shotcut.org/download/"),
    ("Kdenlive", "https://kdenlive.org/de/download/"),
    ("OpenShot", "https://www.openshot.org/de/download/"),
    ("DaVinci Resolve (Gratis-Version)", "https://www.blackmagicdesign.com/products/davinciresolve"),
]


def _basen() -> dict:
    return {
        "pf": os.environ.get("ProgramFiles", r"C:\Program Files"),
        "pf86": os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
    }


def glob_muster() -> list[tuple[str, list[str]]]:
    """Alle Editoren mit aufgeloesten Pfadmustern (Program-Files-Platzhalter eingesetzt)."""
    basen = _basen()
    return [(name, [m.format(**basen) for m in muster]) for name, muster in EDITOREN]


def finde_editoren(sucher=None) -> list[tuple[str, str]]:
    """Gefundene Editoren als [(name, pfad), ...]. `sucher(muster)->Treffer` injizierbar (Standard: glob)."""
    sucher = sucher or (lambda muster: sorted(_glob.glob(muster)))
    gefunden = []
    for name, muster_liste in glob_muster():
        for muster in muster_liste:
            treffer = sucher(muster)
            if treffer:
                gefunden.append((name, treffer[0]))
                break
    return gefunden


def oeffne(pfad: str) -> None:
    """Ein Programm oeffnen (plattformabhaengig)."""
    if sys.platform == "win32":
        os.startfile(pfad)  # noqa: S606 - bewusst: Programm starten
    elif sys.platform == "darwin":
        subprocess.Popen(["open", pfad])
    else:
        subprocess.Popen(["xdg-open", pfad])


def installiere(name: str = "Shotcut", run=None) -> tuple[bool, str]:
    """Installiert ein kostenloses Schnittprogramm per winget. `run(args)->CompletedProcess`
    ist injizierbar (Tests); Standard ruft wirklich winget auf. Gibt (ok, Text) zurueck."""
    wahl = None
    wunsch = (name or "").strip().lower()
    for n in WINGET_IDS:
        if wunsch and wunsch in n.lower():
            wahl = n
            break
    if wahl is None:
        wahl = "Shotcut"   # Standard: klein, kostenlos, einfach zu bedienen
    wid = WINGET_IDS[wahl]

    def standard(args):
        return subprocess.run(args, capture_output=True, text=True, errors="replace")

    runner = run or standard
    if run is None and sys.platform == "win32" and not shutil.which("winget"):
        return False, ("Zum automatischen Installieren brauche ich 'winget' (Windows-Paketmanager). "
                       "Lade stattdessen manuell: " + next((u for n, u in KOSTENLOS if n.startswith(wahl)), ""))
    r = runner(["winget", "install", "-e", "--id", wid, "--accept-package-agreements",
                "--accept-source-agreements"])
    ok = getattr(r, "returncode", 1) == 0
    if ok:
        return True, f"{wahl} ist installiert. Ich kann es jetzt oeffnen und am Bildschirm bedienen."
    text = (getattr(r, "stderr", "") or getattr(r, "stdout", "") or "").strip()
    return False, (f"Das Installieren von {wahl} ging schief (winget). Du kannst es manuell laden: "
                   + next((u for n, u in KOSTENLOS if n.startswith(wahl)), "") + "\n" + text[-400:])


def vorschlag_text() -> str:
    """Text mit kostenlosen Schnittprogrammen zum Nachinstallieren."""
    zeilen = [f"  - {name}: {url}" for name, url in KOSTENLOS]
    return ("Ich habe kein Schnittprogramm auf dem PC gefunden. Kostenlose, die ich bedienen kann:\n"
            + "\n".join(zeilen) +
            "\nSag mir, welches ich installieren soll - oder ich nehme Shotcut (kostenlos, einfach).")
