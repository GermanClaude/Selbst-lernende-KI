"""Werkzeug: beschaedigte Dateien best effort reparieren (schreibt eine Kopie, Original bleibt)."""
from __future__ import annotations

from ..permissions import Risk
from .base import Tool, ToolContext


class DateiReparaturTool(Tool):
    name = "datei_reparieren"
    description = (
        "Repariert eine beschaedigte Datei so gut es geht (best effort) und schreibt eine reparierte KOPIE "
        "daneben ('<name>.repariert<endung>') - das Original wird NIE veraendert. Kann: Text (txt/log/csv/md/"
        "xml/html ...) mit kaputter Kodierung nach UTF-8 umsetzen und NUL-/Steuerzeichen entfernen; JSON von "
        "haengenden Kommas/Muell befreien (nur wenn es danach gueltig ist); ZIP-Pakete (zip/docx/xlsx/pptx/odt/"
        "jar ...) retten, indem heile Eintraege in eine neue ZIP kopiert werden; Bilder (png/jpg/gif/bmp/webp) "
        "best effort neu aufbauen. aktion='reparieren', pfad=die Datei, ziel (optional) = Zielpfad der Kopie. "
        "Ehrlich: nicht jede Beschaedigung laesst sich automatisch beheben - dann sagt das Werkzeug das."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "description": "reparieren"},
            "pfad": {"type": "string", "description": "Pfad der beschaedigten Datei"},
            "ziel": {"type": "string", "description": "optional: Zielpfad der reparierten Kopie"},
        },
        "required": ["aktion", "pfad"],
    }

    def run(self, ctx: ToolContext, aktion: str = "reparieren", pfad: str = "", ziel: str = "") -> str:
        from .. import dateireparatur

        if (aktion or "reparieren").strip().lower() != "reparieren":
            return "Unbekannte Aktion. Moeglich: reparieren."
        if not (pfad or "").strip():
            return "Bitte den Pfad der beschaedigten Datei angeben (pfad=...)."
        # Schreibt eine neue Datei -> nachfragen (ausser 'alles erlaubt').
        ctx.permissions.require(Risk.MODERATE, f"Beschaedigte Datei best effort reparieren (Kopie): {pfad}")
        r = dateireparatur.reparieren(pfad, ziel.strip() or None)
        return r.get("bericht", "Ging nicht.")


def register(registry) -> None:
    registry.register(DateiReparaturTool())
