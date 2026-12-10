"""Werkzeug 'zusatz_charakter': kombinierbare Fach-Rollen (Sicherheitsbeauftragter, Berater, Lehrer ...)
auf Wunsch ein- oder ausschalten. Die Rollen kommen ZUSAETZLICH zur Grund-Persoenlichkeit und geben keine
neuen Rechte. Gilt ab dem naechsten Gespraech (der System-Prompt wird dann neu gebaut).
"""
from __future__ import annotations

from .base import Tool, ToolContext


def _root(ctx: ToolContext):
    return getattr(ctx.extra.get("config"), "project_root", None) or ctx.extra.get("app_root")


class ZusatzCharakterTool(Tool):
    name = "zusatz_charakter"
    description = (
        "Kombinierbare Zusatz-Charaktere (Fach-Rollen zusaetzlich zur Persoenlichkeit): sicherheit "
        "(Sicherheitsbeauftragter), modifizierer, berater, lehrer, botbauer (Bot-Ersteller), geraete "
        "(Geraetemanager), einkaeufer. aktion 'liste' zeigt alle mit Stand, 'an'/'aus' schaltet eine Rolle "
        "(rolle=Schluessel). Bis zu 4 gleichzeitig. NUR auf Wunsch deines Menschen schalten; gilt ab dem "
        "naechsten Gespraech. Die Rollen geben keine zusaetzlichen Rechte."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["liste", "an", "aus"]},
            "rolle": {"type": "string", "description": "Schluessel der Rolle, z.B. 'sicherheit' oder 'lehrer'."},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str = "liste", rolle: str = "") -> str:
        from .. import zusatzrollen

        root = _root(ctx)
        if not root:
            return "Kein Projektordner bekannt - Zusatz-Charaktere gehen hier nicht."
        aktion = (aktion or "liste").strip().lower()
        try:
            if aktion == "an":
                an = zusatzrollen.einschalten(root, rolle)
            elif aktion == "aus":
                an = zusatzrollen.ausschalten(root, rolle)
            elif aktion == "liste":
                zeilen = [f"- {z['id']}: {z['name']} - {z['beschreibung']}" + ("  [AN]" if z["aktiv"] else "")
                          for z in zusatzrollen.liste(root)]
                return ("Zusatz-Charaktere (bis zu %d gleichzeitig):\n" % zusatzrollen.MAX_AKTIV
                        + "\n".join(zeilen))
            else:
                return "Unbekannte aktion - moeglich: liste, an, aus."
        except ValueError as exc:
            return str(exc)
        namen = [zusatzrollen.rolle(k).name for k in an]
        stand = ", ".join(namen) if namen else "keiner"
        return (f"Gespeichert. Aktive Zusatz-Charaktere: {stand}. Das gilt ab dem naechsten Gespraech "
                "(/neu) - sag deinem Menschen das kurz.")


def register(registry) -> None:
    registry.register(ZusatzCharakterTool())
