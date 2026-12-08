"""Werkzeug 'entscheidung' (Berater): bei einer Wahl zwischen Optionen helfen - gewichtete Nutzwertanalyse.

Vergleicht Optionen anhand gewichteter Kriterien und schlaegt die beste vor (Punktzahl 0-100 + kurze
Begruendung). NUR eine Rechenhilfe: die Kriterien und Gewichte gibst du vor, entschieden wird nicht fuer
dich. Kein Netzzugriff, kein Kauf.
"""
from __future__ import annotations

from typing import Any

from .base import Tool, ToolContext


class EntscheidungTool(Tool):
    name = "entscheidung"
    description = (
        "Entscheidungshilfe (Berater): mehrere Optionen anhand gewichteter Kriterien vergleichen und die "
        "beste vorschlagen (Nutzwertanalyse, Punkte 0-100 + Begruendung). Gib 'optionen' (je {name, werte}, "
        "werte = Liste aus {kriterium, wert}) und optional 'kriterien' (je {name, gewicht, niedrig_besser}). "
        "'niedrig_besser' true, wo wenig besser ist (z.B. Preis). Ohne 'kriterien' zaehlen alle gleich und "
        "'hoch = besser'. NUR eine Rechenhilfe - die Entscheidung triffst du selbst."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "optionen": {
                "type": "array",
                "description": "Die Optionen, zwischen denen du waehlst.",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "werte": {
                            "type": "array",
                            "description": "Je Kriterium ein Wert.",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "kriterium": {"type": "string"},
                                    "wert": {"type": "number"},
                                },
                                "required": ["kriterium", "wert"],
                            },
                        },
                    },
                    "required": ["name", "werte"],
                },
            },
            "kriterien": {
                "type": "array",
                "description": "Optional: Kriterien mit Gewicht; ohne Angabe gleich gewichtet, hoch = besser.",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "gewicht": {"type": "number"},
                        "niedrig_besser": {"type": "boolean"},
                    },
                    "required": ["name"],
                },
            },
        },
        "required": ["optionen"],
    }

    def run(self, ctx: ToolContext, optionen: list[dict[str, Any]] | None = None,
            kriterien: list[dict[str, Any]] | None = None) -> str:
        from .. import berater

        r = berater.entscheiden(optionen or [], kriterien or None)
        if not r["ergebnis"]:
            return r["begruendung"]
        zeilen = []
        for e in r["ergebnis"]:
            stern = " ← Vorschlag" if e.get("empfehlung") else ""
            zeilen.append(f"- {e['name']}: {e['punkte']:.0f}/100{stern}")
        return ("Entscheidungshilfe (gewichtet, 0-100):\n" + "\n".join(zeilen)
                + f"\n\n{r['begruendung']}\nNur eine Rechenhilfe anhand deiner Kriterien/Gewichte - "
                  "entscheiden tust du selbst.")


def register(registry) -> None:
    registry.register(EntscheidungTool())
