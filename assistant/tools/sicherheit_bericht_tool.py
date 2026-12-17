"""Werkzeug 'sicherheit_bericht': zeigt, wie viele Manipulationsversuche Nova erkannt und abgewehrt hat
(Kern: assistant/jailbreak_schutz.py). Nur Zaehlungen und Gruende - nie Inhalte, nie Geheimnisse. Rein lesend.
"""
from __future__ import annotations

from .base import Tool, ToolContext


class SicherheitBerichtTool(Tool):
    name = "sicherheit_bericht"
    description = (
        "Sicherheits-Bericht fuer deinen Menschen: wie viele Manipulations-/Jailbreak-Versuche erkannt wurden "
        "(Angriffe, Verdachtsfaelle, aus Webseiten/Mails), wie viele Antworten abgefangen wurden, wie viele Quellen "
        "als feindlich markiert sind und die haeufigsten Gruende. Nur Zahlen, keine Inhalte. Optional 'tage' "
        "(nur die letzten N Tage)."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "tage": {"type": "integer", "description": "Nur die letzten N Tage (weglassen = alles)."},
        },
        "required": [],
    }

    def run(self, ctx: ToolContext, tage: int | None = None) -> str:
        from .. import jailbreak_schutz as JS

        root = JS._root(ctx)
        if root is None:
            return "Der Sicherheits-Bericht ist hier gerade nicht verfuegbar."
        try:
            t = float(tage) if tage else None
        except (TypeError, ValueError):
            t = None
        return JS.bericht_text(root, t if t and t > 0 else None)


def register(registry) -> None:
    registry.register(SicherheitBerichtTool())
