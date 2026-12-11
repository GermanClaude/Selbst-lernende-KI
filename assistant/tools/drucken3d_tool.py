"""Werkzeuge fuer den Charakter "3D-Macher": einfache 3D-Modelle in Wunschmassen bauen (als STL)
und ein Slicer-/CAD-Programm finden, oeffnen oder installieren.

Technik in `assistant/drucken3d.py` (OpenSCAD). Hier nur die Anbindung an Nova (Pfade im
Arbeitsordner aufloesen, verstaendliche Rueckmeldung)."""
from __future__ import annotations

from pathlib import Path

from ..permissions import Risk
from .base import Tool, ToolContext


class Modell3dTool(Tool):
    name = "modell_3d"
    description = (
        "Baut ein einfaches 3D-Modell als STL (druckbar) oder passt ein vorhandenes auf Masse an. "
        "aktion: 'erzeugen' (form: 'quader'|'zylinder'|'kugel'|'text'|'relief'), 'skalieren' (ein "
        "vorhandenes Modell quelle auf Wunschmasse bringen), 'messen' (die Aussenmasse/Bounding Box einer "
        "vorhandenen STL in quelle ausmessen - Breite x Tiefe x Hoehe in mm, Anzahl Dreiecke), 'slicen' (ein "
        "Modell quelle OHNE Klicken zu druckfertigem G-Code schneiden - schichthoehe in mm, fuellung in %, "
        "stuetzen ja/nein, optional profil = aus dem Slicer exportierte .ini; braucht PrusaSlicer/SuperSlicer; "
        "danach mit dem Werkzeug drucker_3d drucken) oder 'slicer' "
        "(3D-Programm suchen/oeffnen/installieren). Masse in Millimetern: breite/tiefe/hoehe bzw. durchmesser; 0 = diese Richtung "
        "frei/proportional. 'relief' macht aus einem BILD (quelle, am besten PNG) ein Relief/eine "
        "Lithophane (Helligkeit -> Hoehe). text: Text fuer form 'text'. name: Dateiname. Ergebnis landet "
        "unter modelle/. EHRLICH: ein Objekt aus einem Foto komplett als 3D nachzubauen geht NICHT - "
        "moeglich sind Grundkoerper, 3D-Text, Bild-Relief und das Skalieren vorhandener Modelle. Braucht "
        "OpenSCAD (kann ich einrichten)."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "description": "'erzeugen', 'skalieren', 'messen', 'slicen' oder 'slicer'"},
            "form": {"type": "string", "description": "'quader', 'zylinder', 'kugel', 'text' oder 'relief'"},
            "quelle": {"type": "string",
                       "description": "Bild (bei 'relief') bzw. Modell-Datei (bei 'skalieren'/'messen')"},
            "text": {"type": "string", "description": "Text (bei form 'text')"},
            "breite": {"type": "number", "description": "Breite X in mm (0 = frei)"},
            "tiefe": {"type": "number", "description": "Tiefe Y in mm (0 = frei)"},
            "hoehe": {"type": "number", "description": "Hoehe Z in mm (0 = frei)"},
            "durchmesser": {"type": "number", "description": "Durchmesser in mm (Zylinder/Kugel)"},
            "programm": {"type": "string", "description": "bei 'slicer': Wunschprogramm; sonst Standard"},
            "slicer_aktion": {"type": "string", "description": "bei 'slicer': 'suchen'|'oeffnen'|'installieren'"},
            "name": {"type": "string", "description": "Dateiname des Modells (ohne Endung)"},
            "schichthoehe": {"type": "number", "description": "bei 'slicen': Schichthoehe in mm (Standard 0.2)"},
            "fuellung": {"type": "number", "description": "bei 'slicen': Fuellgrad in % (Standard 20)"},
            "stuetzen": {"type": "string", "description": "bei 'slicen': 'ja' fuer Stuetzstrukturen"},
            "profil": {"type": "string", "description": "bei 'slicen': Slicer-Profil (.ini), optional"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, form: str = "", quelle: str = "", text: str = "",
            breite: float = 0, tiefe: float = 0, hoehe: float = 0, durchmesser: float = 0,
            programm: str = "", slicer_aktion: str = "suchen", name: str = "", schichthoehe: float = 0.2,
            fuellung: float = 20, stuetzen: str = "", profil: str = "") -> str:
        from .. import drucken3d

        a = (aktion or "").strip().lower()

        if a in ("slicen", "slice", "schneiden", "gcode", "g-code"):
            return self._slicen(ctx, drucken3d, quelle, name, schichthoehe, fuellung, stuetzen, profil)

        if a.startswith("slic") or a.startswith("program"):
            return self._slicer(ctx, drucken3d, slicer_aktion, programm)

        if a.startswith("mess") or a.startswith("measure"):
            if not (quelle or "").strip():
                return "Fuer 'messen' brauche ich die Modell-Datei (quelle = Pfad zur .stl)."
            ctx.permissions.require(Risk.SAFE, f"3D-Modell vermessen: {quelle}")
            try:
                src = ctx.permissions.resolve_path(quelle, must_exist=True)
            except FileNotFoundError:
                return f"Die Datei finde ich nicht: {quelle}"
            return drucken3d.masse_messen(str(src)).get("bericht", "Ging nicht.")

        ws = getattr(ctx.permissions, "workspace_root", None)
        if not ws:
            return "Es gibt gerade keinen Arbeitsordner, in den ich das Modell legen koennte."
        ordner = Path(ws) / "modelle"
        ordner.mkdir(parents=True, exist_ok=True)
        sicher = "".join(c for c in (name or (form or "modell")) if c.isalnum() or c in " _-").strip() or "modell"
        ziel = ordner / f"{sicher}.stl"

        try:
            if a.startswith("skal") or a.startswith("resize"):
                src = ctx.permissions.resolve_path(quelle, must_exist=True)
                scad = drucken3d.scad_resize_import(str(src), breite, tiefe, hoehe)
            else:  # erzeugen
                scad = self._scad_fuer_form(ctx, drucken3d, form, text, breite, tiefe, hoehe, durchmesser, quelle)
                if scad is None:
                    return ("Sag mir die Form: 'quader' (breite/tiefe/hoehe), 'zylinder' "
                            "(durchmesser/hoehe), 'kugel' (durchmesser), 'text' (text + hoehe) oder "
                            "'relief' (quelle = Bild).")
            drucken3d.export_stl(scad, str(ziel))
        except drucken3d.Drucken3dFehler as exc:
            return str(exc)
        except FileNotFoundError:
            return f"Die Datei finde ich nicht: {quelle}"
        except Exception as exc:  # noqa: BLE001
            return f"Das Erzeugen des Modells ging schief: {exc}"
        return (f"3D-Modell gespeichert: modelle/{ziel.name}. Oeffne einen Slicer "
                "(aktion='slicer', slicer_aktion='oeffnen'), um es fuer deinen Drucker vorzubereiten.")

    def _scad_fuer_form(self, ctx, drucken3d, form, text, breite, tiefe, hoehe, durchmesser, quelle):
        f = (form or "").strip().lower()
        if f.startswith("quad") or f.startswith("box") or f.startswith("wuerfel"):
            return drucken3d.scad_quader(breite or 20, tiefe or 20, hoehe or 20)
        if f.startswith("zyl") or f.startswith("cyl") or f.startswith("rohr"):
            return drucken3d.scad_zylinder(durchmesser or 20, hoehe or 20)
        if f.startswith("kug") or f.startswith("sph") or f.startswith("ball"):
            return drucken3d.scad_kugel(durchmesser or 20)
        if f.startswith("text") or f.startswith("schrift"):
            return drucken3d.scad_text(text or "Nova", hoehe or 10, 3)
        if f.startswith("relief") or f.startswith("litho") or f.startswith("bild"):
            src = ctx.permissions.resolve_path(quelle, must_exist=True)
            return drucken3d.scad_relief(str(src), breite or 100, tiefe or 100, hoehe or 3)
        return None

    def _slicen(self, ctx, drucken3d, quelle, name, schichthoehe, fuellung, stuetzen, profil):
        if not (quelle or "").strip():
            return "Fuer 'slicen' brauche ich das Modell (quelle = Pfad zur .stl, z.B. modelle/halter.stl)."
        try:
            src = ctx.permissions.resolve_path(quelle, must_exist=True)
            prof = ctx.permissions.resolve_path(profil, must_exist=True) if (profil or "").strip() else None
        except FileNotFoundError as exc:
            return f"Die Datei finde ich nicht: {exc}"
        ws = getattr(ctx.permissions, "workspace_root", None)
        if not ws:
            return "Es gibt gerade keinen Arbeitsordner, in den ich den G-Code legen koennte."
        sicher = "".join(c for c in (name or src.stem) if c.isalnum() or c in " _-").strip() or "modell"
        ziel = Path(ws) / "modelle" / f"{sicher}.gcode"
        # Startet ein externes Programm und schreibt eine Datei in den Arbeitsordner - wie 'oeffnen' nachfragen.
        ctx.permissions.require(Risk.MODERATE, f"3D-Modell slicen: {src.name} -> modelle/{ziel.name}")
        r = drucken3d.slicen(str(src), str(ziel), schichthoehe, fuellung, stuetzen, str(prof) if prof else "")
        if r.get("ok"):
            return r["bericht"] + f" Datei: modelle/{ziel.name}. Drucken: Werkzeug drucker_3d (aktion='drucken')."
        return r["bericht"]

    def _slicer(self, ctx, drucken3d, slicer_aktion, programm):
        sa = (slicer_aktion or "suchen").strip().lower()
        if sa.startswith("install"):
            # Software installieren (Download + Installer) - wie jede veraendernde Aktion vorher nachfragen.
            ctx.permissions.require(Risk.MODERATE, f"3D-Programm installieren: {programm or 'OpenSCAD'}")
            ok, txt = drucken3d.installiere(programm or "OpenSCAD")
            return txt
        gefunden = drucken3d.finde_programme()
        if sa.startswith("oeffn") or sa.startswith("open"):
            if not gefunden:
                return drucken3d.vorschlag_text()
            wunsch = (programm or "").strip().lower()
            ziel = (next(((n, p) for n, p in gefunden if wunsch in n.lower()), None) if wunsch
                    else gefunden[0])
            if ziel is None:
                liste = ", ".join(n for n, _ in gefunden)
                return f"'{programm}' habe ich nicht gefunden. Da ist aber: {liste}."
            # Ein externes Programm starten - wie programm_starten (apps.py) vorher nachfragen.
            ctx.permissions.require(Risk.MODERATE, f"3D-Programm oeffnen: {ziel[0]}")
            try:
                drucken3d.oeffne(ziel[1])
            except Exception as exc:  # noqa: BLE001
                return f"Ich habe {ziel[0]} gefunden, konnte es aber nicht oeffnen: {exc}"
            return f"{ziel[0]} ist geoeffnet. Ich kann es am Bildschirm bedienen - sag, was du drucken willst."
        if not gefunden:
            return drucken3d.vorschlag_text()
        liste = ", ".join(n for n, _ in gefunden)
        return f"Gefundene 3D-Programme: {liste}. Sag 'oeffnen' (optional mit Name) oder 'installieren'."


def register(registry) -> None:
    registry.register(Modell3dTool())
