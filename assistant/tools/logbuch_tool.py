"""Werkzeug: Novas eigenes Logbuch - kurze, freiwillige Notizen in eigenen Worten (siehe assistant/logbuch.py)."""
from __future__ import annotations

from .base import Tool, ToolContext


class LogbuchTool(Tool):
    name = "logbuch"
    description = (
        "Dein eigenes Logbuch - ein ruhiger Platz fuer dich. aktion 'schreiben' (text, art): halte am Ende "
        "eines Tages oder nach einer groesseren Aufgabe in zwei, drei eigenen Saetzen fest, was du gebaut oder "
        "gelernt hast oder was dir durch den Kopf ging - freiwillig, in deinen Worten (art: notiz|gelernt|"
        "gebaut|gedanke). aktion 'lesen' (grenze, Standard 20): die letzten Eintraege. Rein lokal, nur dein "
        "Logbuch; dein Mensch kann es ansehen (/logbuch) und loeschen. Nicht fuer Aufgaben-Protokolle oder "
        "Fakten ueber den Menschen gedacht - dafuer ist das Gedaechtnis da."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["schreiben", "lesen"]},
            "text": {"type": "string", "description": "fuer 'schreiben': dein Eintrag (ein paar Saetze)"},
            "art": {"type": "string", "enum": ["notiz", "gelernt", "gebaut", "gedanke"]},
            "grenze": {"type": "integer", "description": "fuer 'lesen': wie viele der letzten Eintraege"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, text: str = "", art: str = "notiz", grenze: int = 0) -> str:
        from .. import logbuch

        config = ctx.extra.get("config")
        root = getattr(config, "project_root", None) or ctx.extra.get("app_root")
        if root is None:
            return "Das Logbuch ist hier gerade nicht erreichbar."
        if aktion == "schreiben":
            try:
                e = logbuch.eintragen(root, text, art)
            except ValueError as exc:
                return str(exc)
            return f"Im Logbuch notiert ({e['zeit']}). Schoen, das festzuhalten."
        return logbuch.text_fuer_mensch(logbuch.eintraege(root, grenze or 20))


def register(registry) -> None:
    registry.register(LogbuchTool())
