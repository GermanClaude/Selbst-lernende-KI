"""Werkzeug 'pc_gesundheit': kurzer Gesundheits-Check des PCs (CPU/RAM/Akku/Laufzeit) + Tipps.

NUR melden - greift nicht selbst ein (keine automatischen Optimierungen; das entscheidet der Mensch).
"""
from __future__ import annotations

from .base import Tool, ToolContext


def _p(x) -> str:
    return f"{x:.0f}%" if isinstance(x, (int, float)) else "-"


class PcGesundheitTool(Tool):
    name = "pc_gesundheit"
    description = (
        "Prueft die Gesundheit/Auslastung des PCs (CPU, Arbeitsspeicher, Akku, Laufzeit) und gibt in Klartext "
        "ein Urteil (gut/achtung/kritisch) samt Tipps gegen Ueberlastung. Greift NICHT selbst ein - es meldet "
        "nur. Keine Angaben noetig; nimmt die aktuelle Messung."
    )
    input_schema = {"type": "object", "properties": {}, "required": []}

    def run(self, ctx: ToolContext) -> str:
        from .. import geraetegesundheit as G
        from .. import systemstatus

        try:
            m = systemstatus.messen()
        except Exception:  # noqa: BLE001 - Messen kann auf manchen Systemen scheitern
            return "Konnte die PC-Werte gerade nicht messen."
        u = G.urteil(m)
        kopf = f"CPU {_p(m.get('cpu'))}, RAM {_p(m.get('ram'))}"
        if m.get("akku") is not None:
            kopf += f", Akku {_p(m.get('akku'))}" + (" (am Netz)" if m.get("am_netz") else "")
        return f"[{u['stufe'].upper()}] {kopf}. {u['text']}"


def register(registry) -> None:
    registry.register(PcGesundheitTool())
