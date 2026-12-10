"""Werkzeug 'erfahrungsstufe': Nova zeigt die Stufe oder stellt sie um - nur, wenn ihr Mensch es will."""
from __future__ import annotations

from pathlib import Path

from .. import erfahrung
from .base import Tool, ToolContext


class ErfahrungsstufeTool(Tool):
    name = "erfahrungsstufe"
    description = (
        "Erfahrungsstufe deines Menschen: aktion 'zeigen' oder 'setzen' (stufe: anfaenger, fortgeschritten, "
        "experte oder auto). Die Stufe steuert nur, wie du erklaerst und wie viel die App zeigt - nie Rechte. "
        "Setze sie NUR, wenn dein Mensch es ausdruecklich will (z.B. nachdem er deinem Vorschlag, eine Stufe "
        "hoeher zu gehen, zugestimmt hat).")
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["zeigen", "setzen"]},
            "stufe": {"type": "string", "enum": list(erfahrung.STUFEN)},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, stufe: str = "") -> str:
        config = ctx.extra.get("config")
        if config is None:
            return "Die Einstellungen sind hier nicht erreichbar."
        jetzt = erfahrung.normalisiere(getattr(config.conversation, "stufe", erfahrung.STANDARD))
        if aktion != "setzen":
            weiter = erfahrung.naechste(jetzt)
            return (f"Erfahrungsstufe: {erfahrung.label(jetzt)}."
                    + (f" Naechste Stufe waere {erfahrung.label(weiter)}." if weiter else ""))
        from .. import einstellungen
        root = Path(getattr(config, "project_root", None) or ".")
        r = einstellungen.schreiben(root, config, "conversation", "stufe", stufe)
        if not r.get("ok"):
            return r.get("error") or "Ging nicht."
        melde = ctx.extra.get("on_state")
        if callable(melde):
            try:
                melde()
            except Exception:  # noqa: BLE001
                pass
        return f"Erfahrungsstufe ist jetzt: {erfahrung.label(r['wert'])}. Die App zeigt es oben an."


def register(registry) -> None:
    registry.register(ErfahrungsstufeTool())
