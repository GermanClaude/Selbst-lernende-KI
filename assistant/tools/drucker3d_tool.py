"""Werkzeug: 3D-Drucker im Heimnetz (OctoPrint / Klipper-Moonraker) - Status, hochladen, drucken.

Technik in `assistant/drucker3d.py`. Einrichten macht nur der Mensch (=drucker <adresse> [schluessel]);
ein Druck startet nie ohne ausdrueckliche Rueckfrage."""
from __future__ import annotations

from ..permissions import Risk
from .base import Tool, ToolContext


class Drucker3dTool(Tool):
    name = "drucker_3d"
    description = (
        "Spricht den 3D-Drucker deines Menschen im Heimnetz an (OctoPrint oder Klipper/Moonraker). aktion: "
        "'status' (was druckt er, wie weit, Temperaturen), 'hochladen' (datei = .gcode auf den Drucker legen, "
        "ohne zu starten) oder 'drucken' (datei = .gcode hochladen UND starten - fragt deinen Menschen immer "
        "vorher; vorher sagen, dass das Druckbett frei sein muss). G-Code bekommst du mit modell_3d "
        "aktion='slicen'. Eingerichtet wird der Drucker NUR von deinem Menschen mit '=drucker <adresse> "
        "[schluessel]' - frag nie nach dem Schluessel im Chat."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "description": "'status', 'hochladen' oder 'drucken'"},
            "datei": {"type": "string", "description": "G-Code-Datei (bei hochladen/drucken), z.B. modelle/halter.gcode"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str = "status", datei: str = "") -> str:
        from .. import drucker3d

        e = drucker3d.einstellung()
        if not e["url"]:
            return ("Es ist noch kein 3D-Drucker eingerichtet. Dein Mensch richtet ihn selbst ein mit "
                    "'=drucker <adresse> <schluessel>' (z.B. =drucker http://octopi.local ABC123; bei Klipper/"
                    "Moonraker reicht meist die Adresse).")
        a = (aktion or "status").strip().lower()
        try:
            if a.startswith("stat"):
                ctx.permissions.require(Risk.SAFE, "3D-Drucker: Status abfragen")
                return drucker3d.status(e["url"], e["key"], e["art"])
            if a.startswith("hoch") or a.startswith("upload") or a.startswith("druck") or a.startswith("print"):
                if not (datei or "").strip():
                    return "Welche Datei? datei = Pfad zur .gcode (z.B. modelle/halter.gcode)."
                pfad = ctx.permissions.resolve_path(datei, must_exist=True)
                drucken = a.startswith("druck") or a.startswith("print")
                if drucken:
                    ctx.permissions.require(Risk.DANGEROUS, (
                        f"3D-Drucker: '{pfad.name}' hochladen und den Druck STARTEN. Der Drucker heizt auf und "
                        "bewegt sich - ist das Druckbett frei und steht niemand im Weg?"))
                else:
                    ctx.permissions.require(Risk.MODERATE, f"3D-Drucker: '{pfad.name}' hochladen (ohne Start)")
                return drucker3d.hochladen(e["url"], str(pfad), e["key"], e["art"], drucken=drucken)
        except FileNotFoundError:
            return f"Die Datei finde ich nicht: {datei}"
        except drucker3d.DruckerFehler as exc:
            return str(exc)
        return "Unbekannte Aktion. Moeglich: status, hochladen, drucken."


def register(registry) -> None:
    registry.register(Drucker3dTool())
