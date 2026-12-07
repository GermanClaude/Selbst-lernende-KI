"""Werkzeug 'plattform': auf welchem Betriebssystem laeuft Nova - und laeuft sie auf OS X ueberhaupt?

Ohne Angabe: ehrlicher Bericht zum AKTUELLEN System (was geht hier, was ist aus). Mit 'system':
ehrliches Kompatibilitaets-Urteil fuer ein BELIEBIG benanntes OS (auch exotische/unbekannte) - von
"voll" bis "hier nicht direkt, besser woanders laufen lassen".
"""
from __future__ import annotations

from .base import Tool, ToolContext


class PlattformTool(Tool):
    name = "plattform"
    description = (
        "Sagt, auf welchem Betriebssystem Nova gerade laeuft und WIE gut sie dort unterstuetzt ist "
        "(was geht, was ist aus). Mit 'system' (z.B. 'Haiku', 'iOS', 'Ubuntu', 'ThinOS', 'FreeBSD') gibt "
        "sie ein ehrliches Urteil fuer dieses OS zurueck - Nova ist ein Python-Programm und laeuft auf "
        "sehr vielen Systemen (Windows/macOS/Linux/BSD/Android-Termux ...), aber abgeschottete Appliance-/ "
        "Embedded-Systeme und iOS koennen kein frei laufendes Python - das sagt sie dann ehrlich."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "system": {"type": "string",
                       "description": "optional: Name eines OS, dessen Kompatibilitaet beurteilt werden soll"},
        },
        "required": [],
    }

    def run(self, ctx: ToolContext, system: str = "") -> str:
        from .. import plattform as P

        system = (system or "").strip()
        if not system:
            return P.bericht(name="Nova")
        u = P.urteil_fuer(system)
        return f"{u['name']}: {u['text']}\n{u['notiz']}"


def register(registry) -> None:
    registry.register(PlattformTool())
