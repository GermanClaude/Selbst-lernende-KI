"""3D-Druck-Grundgeruest: einfache 3D-Modelle in Wunschmassen bauen und ein Slicer-/CAD-Programm
finden, oeffnen oder installieren - fuer den Charakter "3D-Macher".

EHRLICH ueber Grenzen: Ein beliebiges Objekt aus einem FOTO automatisch als 3D-Modell
nachzubauen (echte 3D-Rekonstruktion) ist nicht eingebaut - das ist schwere KI/Photogrammetrie.
Was hier GEHT (ueber OpenSCAD, falls installiert):
  * Grundkoerper in exakten mm: Quader, Zylinder, Kugel, 3D-Text.
  * Aus einem BILD ein Relief/eine Lithophane (Helligkeit -> Hoehe) in Wunschmassen.
  * Ein vorhandenes Modell (STL/OBJ ...) auf exakte Masse bringen (resize), 0 = Masse frei/proportional.
Ausgegeben wird eine STL-Datei (per OpenSCAD). Slicen/Drucken macht dann der echte Slicer.

Reine Logik (SCAD-Erzeugung, Finder-Muster) ist von den Nebenwirkungen getrennt und testbar;
OpenSCAD-Aufruf und Finder-Suche sind einspeisbar.
"""
from __future__ import annotations

import glob as _glob
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


class Drucken3dFehler(Exception):
    """3D-Modell/Programm-Aktion fehlgeschlagen - mit verstaendlicher Meldung."""


INSTALL_HINWEIS = ("Dafuer brauche ich OpenSCAD (kostenlos). Ich kann es einrichten "
                   "(aktion='installieren', programm='OpenSCAD') oder du holst es von https://openscad.org/downloads.html.")

# Slicer (schneiden fuers Drucken) + CAD/Mesh (modellieren). Name -> Pfadmuster (Platzhalter *).
PROGRAMME = [
    ("OpenSCAD", [r"{pf}\OpenSCAD\openscad.exe", r"{pf86}\OpenSCAD\openscad.exe"]),
    ("PrusaSlicer", [r"{pf}\Prusa3D\PrusaSlicer\prusa-slicer.exe"]),
    ("UltiMaker Cura", [r"{pf}\UltiMaker Cura *\UltiMaker-Cura.exe", r"{pf}\Ultimaker Cura *\Cura.exe"]),
    ("Bambu Studio", [r"{pf}\Bambu Studio\bambu-studio.exe"]),
    ("OrcaSlicer", [r"{pf}\OrcaSlicer\orca-slicer.exe", r"{pf}\OrcaSlicer\OrcaSlicer.exe"]),
    ("Blender", [r"{pf}\Blender Foundation\Blender *\blender.exe"]),
    ("FreeCAD", [r"{pf}\FreeCAD *\bin\FreeCAD.exe", r"{pf}\FreeCAD\bin\FreeCAD.exe"]),
]

# winget-IDs fuer das Nachinstallieren (kostenlose).
WINGET_IDS = {
    "OpenSCAD": "OpenSCAD.OpenSCAD",
    "PrusaSlicer": "Prusa3D.PrusaSlicer",
    "UltiMaker Cura": "Ultimaker.Cura",
    "Bambu Studio": "Bambulab.Bambustudio",
    "OrcaSlicer": "SoftFever.OrcaSlicer",
    "Blender": "BlenderFoundation.Blender",
    "FreeCAD": "FreeCAD.FreeCAD",
}

KOSTENLOS = [
    ("OpenSCAD (Modell aus Code - Nova nutzt es)", "https://openscad.org/downloads.html"),
    ("PrusaSlicer (Slicer)", "https://www.prusa3d.com/de/page/prusaslicer_424/"),
    ("UltiMaker Cura (Slicer)", "https://ultimaker.com/software/ultimaker-cura/"),
    ("OrcaSlicer (Slicer)", "https://github.com/SoftFever/OrcaSlicer/releases"),
]


def _basen() -> dict:
    return {
        "pf": os.environ.get("ProgramFiles", r"C:\Program Files"),
        "pf86": os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
    }


def glob_muster() -> list[tuple[str, list[str]]]:
    basen = _basen()
    return [(name, [m.format(**basen) for m in muster]) for name, muster in PROGRAMME]


def finde_programme(sucher=None) -> list[tuple[str, str]]:
    """Gefundene 3D-Programme als [(name, pfad), ...]. `sucher(muster)->Treffer` injizierbar (glob)."""
    sucher = sucher or (lambda muster: sorted(_glob.glob(muster)))
    gefunden = []
    for name, muster_liste in glob_muster():
        for muster in muster_liste:
            treffer = sucher(muster)
            if treffer:
                gefunden.append((name, treffer[0]))
                break
    return gefunden


def finde_openscad(sucher=None) -> str | None:
    """Pfad zu OpenSCAD: PATH zuerst, sonst die bekannten Installationsorte."""
    p = shutil.which("openscad")
    if p:
        return p
    for name, pfad in finde_programme(sucher=sucher):
        if name == "OpenSCAD":
            return pfad
    return None


def oeffne(pfad: str) -> None:
    if sys.platform == "win32":
        os.startfile(pfad)  # noqa: S606 - bewusst: Programm starten
    elif sys.platform == "darwin":
        subprocess.Popen(["open", pfad])
    else:
        subprocess.Popen(["xdg-open", pfad])


def installiere(name: str = "OpenSCAD", run=None) -> tuple[bool, str]:
    """Installiert ein kostenloses 3D-Programm per winget. `run(args)` injizierbar (Tests)."""
    wunsch = (name or "").strip().lower()
    wahl = next((n for n in WINGET_IDS if wunsch and wunsch in n.lower()), None) or "OpenSCAD"
    wid = WINGET_IDS[wahl]

    def standard(args):
        return subprocess.run(args, capture_output=True, text=True)

    runner = run or standard
    if run is None and sys.platform == "win32" and not shutil.which("winget"):
        url = next((u for n, u in KOSTENLOS if n.startswith(wahl)), "https://openscad.org/downloads.html")
        return False, f"Zum automatischen Installieren brauche ich 'winget'. Lade {wahl} sonst hier: {url}"
    r = runner(["winget", "install", "-e", "--id", wid, "--accept-package-agreements",
                "--accept-source-agreements"])
    ok = getattr(r, "returncode", 1) == 0
    if ok:
        return True, f"{wahl} ist installiert."
    text = (getattr(r, "stderr", "") or getattr(r, "stdout", "") or "").strip()
    return False, f"Das Installieren von {wahl} ging schief (winget).\n{text[-400:]}"


def vorschlag_text() -> str:
    zeilen = [f"  - {name}: {url}" for name, url in KOSTENLOS]
    return ("Ich habe kein 3D-Programm auf dem PC gefunden. Kostenlose zum Nachinstallieren:\n"
            + "\n".join(zeilen) + "\nFuer das Erzeugen von Modellen nehme ich OpenSCAD.")


# -- SCAD-Erzeugung (reine Logik) --------------------------------------------

def _z(wert) -> str:
    """Zahl sauber als SCAD-Literal (keine ',' , kein Unsinn)."""
    try:
        f = float(wert)
    except (TypeError, ValueError):
        f = 0.0
    return f"{f:g}"


def scad_quader(breite: float, tiefe: float, hoehe: float) -> str:
    return f"cube([{_z(breite)}, {_z(tiefe)}, {_z(hoehe)}], center=true);\n"


def scad_zylinder(durchmesser: float, hoehe: float) -> str:
    r = (float(durchmesser or 0) / 2.0)
    return f"cylinder(h={_z(hoehe)}, r={_z(r)}, center=true, $fn=96);\n"


def scad_kugel(durchmesser: float) -> str:
    r = (float(durchmesser or 0) / 2.0)
    return f"sphere(r={_z(r)}, $fn=96);\n"


def scad_text(text: str, hoehe: float = 10.0, dicke: float = 3.0) -> str:
    sicher = (text or "").replace("\\", "\\\\").replace('"', '\\"')
    return (f'linear_extrude(height={_z(dicke)}) '
            f'text("{sicher}", size={_z(hoehe)}, halign="center", valign="center");\n')


def scad_relief(bildpfad: str, breite: float, tiefe: float, max_hoehe: float = 3.0,
                basis: float = 0.6, invertiert: bool = True) -> str:
    """Relief/Lithophane aus einem Bild (Helligkeit -> Hoehe), auf Wunschmasse gebracht.
    0 bei einer Masse = diese Richtung frei/proportional."""
    sicher = str(bildpfad).replace("\\", "/").replace('"', '\\"')
    inv = "true" if invertiert else "false"
    return (f'resize([{_z(breite)}, {_z(tiefe)}, {_z(max_hoehe)}]) '
            f'surface(file="{sicher}", center=true, invert={inv});\n'
            f'// Basisplatte {_z(basis)} mm liegt unter dem Relief (Druckboden)\n'
            f'translate([0,0,{_z(-basis)}]) resize([{_z(breite)}, {_z(tiefe)}, {_z(basis)}]) '
            f'cube([{_z(breite or 100)}, {_z(tiefe or 100)}, 1], center=true);\n')


def scad_resize_import(modellpfad: str, breite: float = 0, tiefe: float = 0, hoehe: float = 0) -> str:
    """Ein vorhandenes Modell importieren und auf Masse bringen (0 = frei/proportional)."""
    sicher = str(modellpfad).replace("\\", "/").replace('"', '\\"')
    return f'resize([{_z(breite)}, {_z(tiefe)}, {_z(hoehe)}]) import("{sicher}");\n'


# -- STL ausgeben ------------------------------------------------------------

def _lauf(args: list[str]) -> None:
    try:
        r = subprocess.run(args, capture_output=True, text=True)
    except FileNotFoundError:
        raise Drucken3dFehler("Ich finde OpenSCAD nicht. " + INSTALL_HINWEIS)
    if r.returncode != 0:
        raise Drucken3dFehler("OpenSCAD-Fehler:\n" + (r.stderr or r.stdout or "").strip()[-400:])


def export_stl(scad_text: str, ziel_stl: str, openscad: str | None = None,
               lauf=None, arbeitsordner: str | None = None) -> str:
    """Schreibt SCAD-Code in eine Datei und laesst OpenSCAD daraus eine STL rendern. `lauf` injizierbar."""
    openscad = openscad or finde_openscad()
    if not openscad:
        raise Drucken3dFehler(INSTALL_HINWEIS)
    ordner = Path(arbeitsordner) if arbeitsordner else Path(tempfile.mkdtemp(prefix="nova-3d-"))
    ordner.mkdir(parents=True, exist_ok=True)
    scad_datei = ordner / "modell.scad"
    scad_datei.write_text(scad_text, encoding="utf-8")
    Path(ziel_stl).parent.mkdir(parents=True, exist_ok=True)
    run = lauf or _lauf
    run([openscad, "-o", str(ziel_stl), str(scad_datei)])
    return str(ziel_stl)
