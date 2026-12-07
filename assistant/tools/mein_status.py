"""Werkzeug: Novas eigene Eckdaten auf einen Blick (Geraete-Kennung, Premium-Stufe, Version).

Damit Nova NICHT in ihrem eigenen Code oder in Dateien nach ihrem Rang/ihrer Kennung suchen muss
(das ist ihr geschuetzter Bereich) - sie fragt stattdessen dieses Nur-Lese-Werkzeug.
"""
from __future__ import annotations

from .base import Tool, ToolContext


class MeinStatusTool(Tool):
    name = "mein_status"
    description = (
        "Deine eigenen Eckdaten auf einen Blick: Geraete-Kennung, Premium-/Entwickler-Stufe samt Laufzeit "
        "und deine Version. Nutze IMMER dieses Werkzeug, wenn dein Mensch nach deiner Geraete-Kennung, "
        "deinem Premium-Status, deiner Stufe/deinem Rang oder deiner Version fragt - und such NICHT in "
        "deinem Code oder in Dateien danach. Nur-Lesen, aendert nichts."
    )
    input_schema = {"type": "object", "properties": {}}

    def run(self, ctx: ToolContext) -> str:
        from .. import __version__, premium
        from ..version_anzeige import anzeige as _va

        version = f"{_va(__version__)} (Build {__version__})"   # Anzeige-Nummer + technische Nummer
        config = ctx.extra.get("config")
        root = getattr(config, "project_root", None)
        if root is None:
            return f"Version: {version}. (Geraete-Kennung/Premium hier gerade nicht abrufbar.)"
        try:
            kennung = premium.kennung(root)
        except Exception:  # noqa: BLE001
            kennung = "unbekannt"
        try:
            status = premium.status_text(root)
        except Exception:  # noqa: BLE001
            status = "unbekannt"
        return (f"Geraete-Kennung: {kennung}\n"
                f"Stufe/Premium: {status}\n"
                f"Version: {version}\n"
                "(Freischalten/aendern nur ueber /novaaiupdate durch deinen Menschen.)")


def register(registry) -> None:
    registry.register(MeinStatusTool())
