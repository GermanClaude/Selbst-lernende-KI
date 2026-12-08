"""Werkzeug 'live_fenster': Nova oeffnet ein Fenster, das LIVE zeigt, was sie gerade tut.

Bevorzugt ein eigenes, modernes Web-Fenster (zwei Modi) ueber den App-Haken
`live_fenster_oeffnen` - auf den zweiten Bildschirm ziehbar:
  - Modus 'ruhe': ruhiger, IMMER aktueller Stand (nie eingefroren) - stoert nicht.
  - Modus 'kino': Ghostwriting (Code erscheint wie von Hand getippt) + echter Gedanken-/
    Werkzeug-Strom als Analyse, cooleres Aussehen.
Laeuft keine App-Oberflaeche (z.B. Terminal), faellt es auf das vorhandene Tkinter-Fenster
(assistant/live_coding.py) zurueck. Nur Anzeige - es veraendert nichts an Novas Arbeit.
Premium-Funktion (wie der Befehl /livecode).
"""
from __future__ import annotations

from .base import Tool, ToolContext


class LiveFensterTool(Tool):
    name = "live_fenster"
    description = (
        "Oeffnet (oder schliesst) ein Fenster, das LIVE und sichtbar zeigt, was Nova gerade tut - der "
        "Mensch kann direkt zusehen und es auf einen zweiten Bildschirm ziehen. Nutze es, wenn der "
        "Mensch sagt: 'mach/erstelle ein Live-Fenster', 'zeig mir live, was du tust/codest', 'ich will "
        "zusehen'. aktion: 'an' (oeffnen), 'aus' (schliessen), 'status'. modus (optional): 'ruhe' = "
        "ruhiger, immer aktueller Stand (stoert nicht); 'kino' = Ghostwriting + Analyse, cooler. Nur "
        "Anzeige - veraendert nichts an der Arbeit. (Premium-Funktion.)"
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["an", "aus", "status"]},
            "modus": {"type": "string", "enum": ["ruhe", "kino"],
                      "description": "Nur bei aktion='an': 'ruhe' (ruhig, immer aktuell) oder 'kino' "
                                     "(Ghostwriting + Analyse). Weggelassen = der Mensch waehlt im Fenster."},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str = "an", modus: str = "") -> str:
        from .. import live_coding

        aktion = (aktion or "an").strip().lower()
        modus = (modus or "").strip().lower()
        if aktion in ("status", "zustand"):
            return ("Live-Fenster ist offen - du siehst gerade mit, was ich tue." if live_coding.aktiv()
                    else "Kein Live-Fenster offen. Mit aktion='an' oeffne ich eins.")
        if aktion in ("aus", "zu", "stop", "schliessen"):
            live_coding.stoppen()
            live_coding.melder_setzen(None)
            return ("Live-Fenster geschlossen. (Ein eigenes Programmfenster schliesst du notfalls ueber "
                    "sein Fensterkreuz.)")
        if aktion in ("an", "ein", "auf", "oeffnen", "start"):
            root = getattr(ctx.extra.get("config"), "project_root", None) or ctx.extra.get("app_root")
            if not self._erlaubt(root):
                return ("Das Live-Fenster (sichtbar zeigen, was ich tue) gibt es nur in Premium. "
                        "Mit /novaaiupdate schaltest du Premium frei.")
            # Bevorzugt das moderne Web-Fenster (eigenes Programmfenster, zwei Modi).
            oeffnen = ctx.extra.get("live_fenster_oeffnen") if isinstance(ctx.extra, dict) else None
            if callable(oeffnen):
                try:
                    r = oeffnen(modus) or {}
                except Exception:  # noqa: BLE001 - dann der Tkinter-Rueckfall unten
                    r = {}
                if r.get("ok") and r.get("fenster") == "nativ":
                    wie = {"ruhe": " im Ruhe-Modus (ruhig, immer aktuell)",
                           "kino": " im Kino-Modus (Ghostwriting + Analyse)"}.get(r.get("modus") or "", "")
                    return ("Live-Fenster geoeffnet" + wie + " - ein eigenes Fenster, das du auf einen "
                            "zweiten Bildschirm ziehen kannst. Oben im Fenster wechselst du zwischen "
                            "Ruhe und Kino. Schliessen ueber das Fensterkreuz oder aktion='aus'.")
                if r.get("ok") and r.get("fenster") == "browser":
                    return ("Live-Fenster bereit - oeffne es ueber den Knopf in der App (dieser Aufbau "
                            "hat kein eigenes Programmfenster, nur einen Browser-Tab).")
            # Rueckfall: das vorhandene Tkinter-Fenster (z.B. Terminal-Betrieb).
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
