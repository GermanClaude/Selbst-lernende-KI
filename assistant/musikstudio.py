"""Ein Musikstudio (DAW) auf dem PC finden und oeffnen - fuer den Charakter "Musikmacher".

Der Musikmacher komponiert ganze Stuecke, indem er ein echtes Studio sichtbar am Bildschirm
bedient (ueber Novas PC-Steuerung). Dieses Modul sucht bekannte Programme und oeffnet eins;
ist keins da, nennt es kostenlose zum Nachinstallieren.

Reine Logik: `bekannte_studios`, `glob_muster`, `finde_studios` (Sucher injizierbar - testbar).
IO: `oeffne`."""
from __future__ import annotations

import glob as _glob
import os
import subprocess
import sys
from pathlib import Path


# Name -> Liste von Pfadmustern (Platzhalter *). Reihenfolge = Vorzug (kostenlos/leicht zuerst reicht nicht,
# aber bekannte zuerst). Kostenlose: LMMS, Reaper (Testzeit), MuseScore, Audacity, Cakewalk, BandLab.
STUDIOS = [
    ("LMMS", [r"{pf}\LMMS\lmms.exe", r"{pf86}\LMMS\lmms.exe"]),
    ("REAPER", [r"{pf}\REAPER (x64)\reaper.exe", r"{pf}\REAPER\reaper.exe", r"{pf86}\REAPER\reaper.exe"]),
    ("Cakewalk", [r"{pf}\Cakewalk\Cakewalk Core\Cakewalk.exe"]),
    ("MuseScore", [r"{pf}\MuseScore 4\bin\MuseScore4.exe", r"{pf}\MuseScore 3\bin\MuseScore3.exe"]),
    ("Audacity", [r"{pf}\Audacity\Audacity.exe", r"{pf86}\Audacity\Audacity.exe"]),
    ("FL Studio", [r"{pf}\Image-Line\FL Studio *\FL64.exe", r"{pf}\Image-Line\FL Studio *\FL.exe"]),
    ("Ableton Live", [r"{pf}\Ableton\Live *\Program\Ableton Live *.exe"]),
    ("Studio One", [r"{pf}\PreSonus\Studio One *\Studio One.exe"]),
    ("Cubase", [r"{pf}\Steinberg\Cubase *\Cubase*.exe"]),
    ("Bitwig Studio", [r"{pf}\Bitwig Studio\Bitwig Studio.exe"]),
]

# Kostenlose zum Vorschlagen, wenn gar nichts da ist.
KOSTENLOS = [
    ("LMMS", "https://lmms.io/download"),
    ("Cakewalk by BandLab", "https://www.bandlab.com/products/cakewalk"),
    ("MuseScore", "https://musescore.org/de/download"),
    ("REAPER (Testphase)", "https://www.reaper.fm/download.php"),
]


def _basen() -> dict:
    return {
        "pf": os.environ.get("ProgramFiles", r"C:\Program Files"),
        "pf86": os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
    }


def glob_muster() -> list[tuple[str, list[str]]]:
    """Alle Studios mit aufgeloesten Pfadmustern (Platzhalter fuer Program Files eingesetzt)."""
    basen = _basen()
    out = []
    for name, muster in STUDIOS:
        out.append((name, [m.format(**basen) for m in muster]))
    return out


def finde_studios(sucher=None) -> list[tuple[str, str]]:
    """Gefundene Studios als [(name, pfad), ...]. `sucher(muster)->Liste von Treffern` ist injizierbar
    (Standard: glob). Pro Programm wird der erste Treffer genommen."""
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


def vorschlag_text() -> str:
    """Text mit kostenlosen Studios zum Nachinstallieren."""
    zeilen = [f"  - {name}: {url}" for name, url in KOSTENLOS]
    return ("Ich habe kein Musikstudio auf dem PC gefunden. Kostenlose, die ich bedienen kann:\n"
            + "\n".join(zeilen) +
            "\nSag mir, welches ich installieren soll - oder ich nehme LMMS (kostenlos, einfach).")
