"""Werkzeug 'live_fenster': Nova oeffnet ein Fenster, das LIVE zeigt, was sie gerade schreibt/aendert.

Baut auf dem vorhandenen Live-Coding-Fenster auf (assistant/live_coding.py), das von den Datei-
Werkzeugen gespeist wird. Dieses Werkzeug gibt dem Modell die Moeglichkeit, es auf Zuruf zu oeffnen/
schliessen ("mach ein Live-Fenster", "zeig mir live, was du codest"). Nur Anzeige - es veraendert nichts
an Novas Arbeit. Premium-Funktion (wie der Befehl /livecode).
"""
from __future__ import annotations

from .base import Tool, ToolContext


class LiveFensterTool(Tool):
    name = "live_fenster"
    description = (
        "Oeffnet (oder schliesst) ein kleines Fenster, das LIVE und sichtbar zeigt, was Nova gerade in "
        "Dateien schreibt oder aendert - der Mensch kann beim Programmieren direkt zusehen. Nutze es, "
        "wenn der Mensch sagt: 'mach/erstelle ein Live-Fenster', 'zeig mir live, was du tust/codest', "
        "'ich will zusehen'. aktion: 'an' (Fenster oeffnen), 'aus' (schliessen), 'status'. Nur Anzeige - "
        "veraendert nichts an der Arbeit. (Premium-Funktion.)"
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["an", "aus", "status"]},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str = "an") -> str:
        from .. import live_coding

        aktion = (aktion or "an").strip().lower()
        if aktion in ("status", "zustand"):
            return ("Live-Fenster ist offen - du siehst gerade mit, was ich schreibe." if live_coding.aktiv()
                    else "Kein Live-Fenster offen. Mit aktion='an' oeffne ich eins.")
        if aktion in ("aus", "zu", "stop", "schliessen"):
            live_coding.stoppen()
            return "Live-Fenster geschlossen."
        if aktion in ("an", "ein", "auf", "oeffnen", "start"):
            root = getattr(ctx.extra.get("config"), "project_root", None) or ctx.extra.get("app_root")
            if not self._erlaubt(root):
                return ("Das Live-Fenster (sichtbar zeigen, was ich schreibe) gibt es nur in Premium. "
                        "Mit /novaaiupdate schaltest du Premium frei.")
            if live_coding.starten():
                return ("Live-Fenster geoeffnet - du siehst jetzt live, was ich schreibe und aendere. "
                        "Schliessen mit aktion='aus'.")
            return "Ich konnte kein Fenster oeffnen (laeuft hier keine grafische Oberflaeche?)."
        return "Unbekannte Aktion. Moeglich: an, aus, status."

    @staticmethod
    def _erlaubt(root) -> bool:
        if root is None:
            return False
        try:
            from .. import premium as PM

            st = PM.stufe(root)
            feats = PM.features(root)
            return bool(st) and (feats is None or "live_coding" in feats)
        except Exception:  # noqa: BLE001
            return False


def register(registry) -> None:
    registry.register(LiveFensterTool())
