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
import struct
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
        return subprocess.run(args, capture_output=True, text=True, errors="replace")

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
        r = subprocess.run(args, capture_output=True, text=True, errors="replace")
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


# -- STL vermessen -----------------------------------------------------------
def _stl_eckpunkte(roh: bytes) -> list[tuple[float, float, float]]:
    """Alle Dreiecks-Eckpunkte aus binaerem ODER ASCII-STL (reine Logik, gut testbar)."""
    # Binaer? 80-Byte-Kopf + uint32-Anzahl + Anzahl*50 Byte passt GENAU zur Dateilaenge.
    if len(roh) >= 84:
        (anzahl,) = struct.unpack_from("<I", roh, 80)
        if 0 < anzahl and 84 + anzahl * 50 == len(roh):
            punkte: list[tuple[float, float, float]] = []
            pos = 84
            for _ in range(anzahl):
                w = struct.unpack_from("<12f", roh, pos)   # Normale(3) + 3 Eckpunkte(je 3)
                punkte.append((w[3], w[4], w[5]))
                punkte.append((w[6], w[7], w[8]))
                punkte.append((w[9], w[10], w[11]))
                pos += 50
            return punkte
    # ASCII: jede 'vertex x y z'-Zeile ist ein Eckpunkt.
    punkte = []
    for zeile in roh.decode("latin-1", errors="replace").splitlines():
        teile = zeile.split()
        if len(teile) == 4 and teile[0].lower() == "vertex":
            try:
                punkte.append((float(teile[1]), float(teile[2]), float(teile[3])))
            except ValueError:
                pass
    return punkte


def masse_messen(stl_pfad: str) -> dict:
    """Misst die Aussenmasse (Bounding Box) eines STL-Modells.
    -> {ok, dreiecke, breite, tiefe, hoehe, bericht}. STL ist einheitenlos; ueblich sind Millimeter."""
    p = Path(str(stl_pfad).strip().strip('"'))
    if not p.exists():
        return {"ok": False, "bericht": f"Die Datei gibt es nicht: {p}"}
    if p.suffix.lower() != ".stl":
        return {"ok": False, "bericht": "Messen kann ich nur STL-Dateien (.stl). Anderes Format bitte erst als STL."}
    try:
        roh = p.read_bytes()
    except OSError as exc:
        return {"ok": False, "bericht": f"Datei nicht lesbar: {exc}"}
    punkte = _stl_eckpunkte(roh)
    if not punkte:
        return {"ok": False, "bericht": "Keine Dreiecke in der STL gefunden (leer oder beschaedigt)."}
    xs = [v[0] for v in punkte]
    ys = [v[1] for v in punkte]
    zs = [v[2] for v in punkte]
    breite = round(max(xs) - min(xs), 2)
    tiefe = round(max(ys) - min(ys), 2)
    hoehe = round(max(zs) - min(zs), 2)
    dreiecke = len(punkte) // 3
    bericht = (f"STL-Masse (Bounding Box): Breite {breite} x Tiefe {tiefe} x Hoehe {hoehe} mm (X/Y/Z), "
               f"{dreiecke} Dreiecke. Hinweis: STL hat keine Einheit gespeichert - ueblicherweise sind es "
               "Millimeter.")
    return {"ok": True, "dreiecke": dreiecke, "breite": breite, "tiefe": tiefe, "hoehe": hoehe, "bericht": bericht}


# -- Slicen (STL -> G-Code) ohne Klicken -----------------------------------------
# Nur Slicer mit verlaesslicher Befehlszeile: PrusaSlicer und SuperSlicer (gleiche Optionen). Cura,
# OrcaSlicer und Bambu Studio brauchen fuer die Befehlszeile komplette Drucker-/Material-Profile als
# Dateien - die bedient Nova weiter ueber die Oberflaeche (aktion='slicer', slicer_aktion='oeffnen').
SLICER_CLI = [
    ("PrusaSlicer", ["prusa-slicer-console", "prusa-slicer"],
     [r"{pf}\Prusa3D\PrusaSlicer\prusa-slicer-console.exe", r"{pf}\Prusa3D\PrusaSlicer\prusa-slicer.exe"]),
    ("SuperSlicer", ["superslicer_console", "superslicer"],
     [r"{pf}\SuperSlicer\superslicer_console.exe", r"{pf}\SuperSlicer\superslicer.exe"]),
]
SLICE_ZEITLIMIT = 900          # Sekunden; grosse Modelle brauchen eine Weile
_STUETZEN_JA = ("ja", "an", "true", "1", "yes", "auto")


def finde_slicer_cli(sucher=None, which=None) -> tuple[str, str] | None:
    """(Name, Pfad) des ersten Slicers mit Befehlszeile - PATH zuerst, dann die Installationsorte."""
    which = which or shutil.which
    sucher = sucher or (lambda muster: sorted(_glob.glob(muster)))
    basen = _basen()
    for name, befehle, muster_liste in SLICER_CLI:
        for befehl in befehle:
            p = which(befehl)
            if p:
                return name, p
        for muster in muster_liste:
            treffer = sucher(muster.format(**basen))
            if treffer:
                return name, treffer[0]
    return None


def _zahl(wert, standard: float, unten: float, oben: float) -> float:
    try:
        z = float(str(wert).replace(",", ".").strip().rstrip("%"))
    except (TypeError, ValueError):
        return standard
    return standard if z != z else max(unten, min(oben, z))   # NaN -> Standard


def slice_befehl(exe: str, stl: str, ziel_gcode: str, schichthoehe=0.2, fuellung=20, stuetzen="",
                 profil: str = "") -> list[str]:
    """Befehlszeile fuer PrusaSlicer/SuperSlicer (reine Logik). Werte werden auf vernuenftige Grenzen
    gebracht; ein Profil (aus dem Slicer exportierte .ini) hat Vorrang, die Einzelwerte ueberschreiben es."""
    args = [exe, "--export-gcode", "--output", str(ziel_gcode)]
    if profil:
        args += ["--load", str(profil)]
    args += ["--layer-height", f"{_zahl(schichthoehe, 0.2, 0.05, 1.0):g}",
             "--fill-density", f"{_zahl(fuellung, 20, 0, 100):g}%"]
    if str(stuetzen or "").strip().lower() in _STUETZEN_JA:
        args.append("--support-material")
    args.append(str(stl))
    return args


def gcode_infos(gcode_pfad: str) -> dict:
    """Druckzeit und Filament aus den Kommentaren am Ende einer G-Code-Datei (PrusaSlicer-Format)."""
    infos: dict = {}
    try:
        with open(gcode_pfad, "rb") as f:
            f.seek(0, os.SEEK_END)
            groesse = f.tell()
            f.seek(max(0, groesse - 96_000))
            ende = f.read().decode("utf-8", errors="replace")
    except OSError:
        return infos
    for zeile in ende.splitlines():
        z = zeile.strip()
        if not z.startswith(";") or "=" not in z:
            continue
        schluessel, _, wert = z[1:].partition("=")
        schluessel, wert = schluessel.strip().lower(), wert.strip()
        if schluessel.startswith("estimated printing time") and "normal" in schluessel:
            infos["druckzeit"] = wert
        elif schluessel == "filament used [g]":
            infos["filament_g"] = wert
        elif schluessel == "filament used [m]":
            infos["filament_m"] = wert
    return infos


def slicen(stl: str, ziel_gcode: str, schichthoehe=0.2, fuellung=20, stuetzen="", profil: str = "",
           slicer: tuple[str, str] | None = None, lauf=None) -> dict:
    """Schneidet ein Modell zu druckfertigem G-Code. -> {ok, bericht, gcode?, druckzeit?, filament_g?}.
    `slicer` (Name, Pfad) und `lauf(args)` sind injizierbar (Tests)."""
    quelle = Path(stl)
    if not quelle.exists():
        return {"ok": False, "bericht": f"Die Modell-Datei gibt es nicht: {quelle}"}
    if quelle.suffix.lower() not in (".stl", ".obj", ".3mf", ".amf", ".step", ".stp"):
        return {"ok": False, "bericht": "Slicen kann ich STL, OBJ, 3MF, AMF und STEP."}
    slicer = slicer or finde_slicer_cli()
    if not slicer:
        return {"ok": False, "bericht": ("Zum Slicen ohne Klicken brauche ich PrusaSlicer oder SuperSlicer (kostenlos). "
                                         "Ich kann PrusaSlicer einrichten (aktion='slicer', slicer_aktion='installieren', "
                                         "programm='PrusaSlicer'). Andere Slicer bediene ich ueber ihre Oberflaeche.")}
    name, exe = slicer
    Path(ziel_gcode).parent.mkdir(parents=True, exist_ok=True)
    args = slice_befehl(exe, str(quelle), str(ziel_gcode), schichthoehe, fuellung, stuetzen, profil)

    def standard(a):
        return subprocess.run(a, capture_output=True, text=True, errors="replace", timeout=SLICE_ZEITLIMIT)

    try:
        r = (lauf or standard)(args)
    except subprocess.TimeoutExpired:
        return {"ok": False, "bericht": f"{name} hat nach {SLICE_ZEITLIMIT // 60} Minuten nicht fertig geslict - abgebrochen."}
    except OSError as exc:
        return {"ok": False, "bericht": f"{name} liess sich nicht starten: {exc}"}
    if getattr(r, "returncode", 1) != 0 or not Path(ziel_gcode).exists():
        text = (getattr(r, "stderr", "") or getattr(r, "stdout", "") or "").strip()
        return {"ok": False, "bericht": f"{name} konnte das Modell nicht slicen.\n{text[-500:]}"}
    infos = gcode_infos(str(ziel_gcode))
    teile = [f"G-Code fertig ({name}): {Path(ziel_gcode).name}"]
    if infos.get("druckzeit"):
        teile.append(f"Druckzeit ca. {infos['druckzeit']}")
    if infos.get("filament_g"):
        teile.append(f"Filament ca. {infos['filament_g']} g")
    hinweis = ("" if profil else " Ohne eigenes Profil nutzt der Slicer Standardwerte (Duese 0,4 mm, Bett ca. 20x20 cm) - "
               "fuer deinen Drucker am besten ein Profil aus dem Slicer exportieren (Datei > Export > Konfiguration) "
               "und als 'profil' angeben.")
    return {"ok": True, "gcode": str(ziel_gcode), **infos, "bericht": ". ".join(teile) + "." + hinweis}
