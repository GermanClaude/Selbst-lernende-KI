"""Werkzeug: Nova prueft ihren eigenen Programmcode (Code-Selbsttest, Auftrag 9, Schritt 4).

Faehrt die mitgelieferte Testsammlung (pytest) in einem eigenen Prozess mit Zeitlimit und liefert
eine kurze Zusammenfassung. Nur im Repo/Programm-Ordner und in temporaeren Ordnern - nie Nutzerdaten,
kein Installieren, kein Netz, keine Aenderung an Einstellungen. Der Sicherheits-Selbsttest
(sicherheits_check) bleibt davon unberuehrt.
"""
from __future__ import annotations

from pathlib import Path

from .. import selbsttest as _selbsttest
from ..permissions import Risk
from .base import Tool, ToolContext


class SelbsttestTool(Tool):
    name = "selbsttest"
    description = (
        "Prueft Novas EIGENEN Programmcode, indem die mitgelieferte Testsammlung (pytest) laeuft, und "
        "meldet kurz, wie viele Tests bestanden/fehlgeschlagen sind. Nutze das, wenn dein Mensch wissen "
        "will, ob mit dem Programm alles in Ordnung ist, oder nach groesseren Code-Aenderungen. 'bereich' "
        "grenzt ein (z.B. 'tests/test_app.py' oder '-k sicherheit'). Laeuft nur im Programmordner, aendert "
        "nichts, hat ein Zeitlimit und ist abbrechbar. (Der Sicherheits-Selbsttest ist 'sicherheits_check'.)"
    )
    input_schema = {
        "type": "object",
        "properties": {
            "bereich": {"type": "string",
                        "description": "Optional: Test-Datei/-Filter, z.B. 'tests/test_app.py' oder '-k name'."},
        },
    }
    sparmodus_kuerzen = False     # die Zusammenfassung ist schon kurz - nicht zusaetzlich kappen

    def run(self, ctx: ToolContext, bereich: str = "") -> str:
        root = ctx.extra.get("app_root") or getattr(ctx.permissions, "app_root", None) \
            or getattr(ctx.permissions, "workspace_root", None)
        if not root:
            return "Kein Programmordner bekannt - Selbsttest nicht moeglich."
        ctx.permissions.require(Risk.MODERATE, "Eigenen Code testen (pytest)")
        cancel = ctx.extra.get("cancel_event")
        ergebnis = _selbsttest.laufen(Path(root), bereich=bereich or "", cancel=cancel)
        return _selbsttest.zusammenfassung(ergebnis)


def register(registry) -> None:
    registry.register(SelbsttestTool())
