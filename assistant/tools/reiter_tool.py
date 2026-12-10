"""Werkzeug 'reiter': Nova legt Reiter oben in der App an (mit eigenem Namen und Symbol) oder entfernt sie."""
from __future__ import annotations

from pathlib import Path

from .. import reiter
from .base import Tool, ToolContext


def _root(ctx: ToolContext) -> Path:
    return Path(getattr(ctx.extra.get("config"), "project_root", None) or ctx.extra.get("app_root")
                or getattr(ctx.permissions, "app_root", None) or ".")


class ReiterTool(Tool):
    name = "reiter"
    description = (
        "Reiter oben in der App (neben 'Chat'), wie Tabs: aktion 'liste'; 'anlegen' (name, symbol, ziel) - ziel "
        "'chat' = eigener paralleler Chat oder 'modus:<anwendung>' (z.B. modus:kirat, modus:entwicklerteam, "
        "modus:musik), symbol z.B. bot, code, scale, music, globe, shield, star; 'entfernen' (id); 'aendern' "
        "(id, name, symbol). Leg Reiter nur an, wenn dein Mensch es moechte oder sie ihm klar helfen.")
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["liste", "anlegen", "entfernen", "aendern"]},
            "name": {"type": "string"},
            "symbol": {"type": "string", "enum": list(reiter.SYMBOLE)},
            "ziel": {"type": "string", "description": "'chat' oder 'modus:<anwendung>'"},
            "id": {"type": "string"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, name: str = "", symbol: str = "", ziel: str = "chat",
            id: str = "") -> str:  # noqa: A002
        root = _root(ctx)
        try:
            if aktion == "anlegen":
                r = reiter.anlegen(root, name, symbol, ziel or "chat", von="nova")
                text = f"Reiter '{r['name']}' (Symbol {r['symbol']}, {r['ziel']}) angelegt - id {r['id']}."
            elif aktion == "entfernen":
                text = "Reiter entfernt." if reiter.entfernen(root, id) else "Diesen Reiter gibt es nicht."
            elif aktion == "aendern":
                r = reiter.aendern(root, id, name or None, symbol or None)
                text = f"Reiter geaendert: {r['name']} ({r['symbol']})."
            else:
                liste = reiter.laden(root)
                return ("Eigene Reiter:\n" + "\n".join(f"- {r['name']} (id {r['id']}, {r['symbol']}, {r['ziel']})"
                                                       for r in liste)) if liste else "Noch keine eigenen Reiter."
        except reiter.ReiterFehler as exc:
            return str(exc)
        melde = ctx.extra.get("on_reiter")
        if callable(melde):
            try:
                melde()
            except Exception:  # noqa: BLE001
                pass
        return text


def register(registry) -> None:
    registry.register(ReiterTool())
