"""Werkzeug 'neben_nova': die Haupt-Nova teilt sich auf (assistant/neben_novas.py, Owner-Wunsch 16.12.2026).

Startet parallele Neben-Novas (eigene Spur, eigenes Gehirn, eigener Verlauf), schickt ihnen Auftraege, wartet auf sie
und holt ihre Ergebnisse - wie ein Team-Leiter. Alle erscheinen im eigenen Fenster "Nova-Team" (ausserhalb der App).
Nur die Haupt-Nova hat die Steuerung (Neben-Novas starten keine weiteren).
"""
from __future__ import annotations

from ..permissions import Risk
from .base import Tool, ToolContext

_ERGEBNIS_MAX = 6000


class NebenNovaTool(Tool):
    name = "neben_nova"
    description = (
        "Teile dich auf: parallele Neben-Novas, die gleichzeitig an Teilaufgaben arbeiten (jede mit eigenem Gehirn, "
        "eigenem Verlauf; dein Mensch sieht alle im Fenster 'Nova-Team' und kann ihnen selbst schreiben). Nur bei "
        "MEHREREN unabhaengigen, groesseren Aufgaben - und vorher EINMAL fragen 'Soll ich das parallel erledigen?' "
        "(ausser er hat es schon gesagt oder du bist im AFK-Modus). aktion 'starten' (auftrag, optional name - sonst "
        "gibst du ihr einen Namen) | 'nachricht' (name, text) | 'warten' (name leer = auf alle; sekunden) | "
        "'ergebnis' (name) | 'status' | 'schliessen' (name) | 'fenster' (Nova-Team-Fenster zeigen). Schreib jeden "
        "Auftrag vollstaendig (sie kennen euer Gespraech nicht), warte dann und fuege die Ergebnisse zusammen.")
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string",
                       "enum": ["starten", "nachricht", "warten", "ergebnis", "status", "schliessen", "fenster"]},
            "auftrag": {"type": "string"},
            "name": {"type": "string"},
            "text": {"type": "string"},
            "sekunden": {"type": "integer", "description": "warten: hoechstens so lange (Standard 300, max 1800)"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, auftrag: str = "", name: str = "", text: str = "",
            sekunden: int = 300) -> str:
        team = ctx.extra.get("neben_novas")
        if team is None:
            return ("Neben-Novas gehen nur in der Haupt-Nova der App (nicht im Terminal und nicht in einer Neben-Nova). "
                    "Erledige es selbst.")
        cfg = ctx.extra.get("config")
        if str(getattr(getattr(cfg, "conversation", None), "parallel_arbeiten", "fragen")) == "aus" and aktion == "starten":
            return "Parallel arbeiten ist in den Einstellungen ausgeschaltet - erledige die Aufgaben nacheinander selbst."
        oeffnen = ctx.extra.get("team_fenster")
        if aktion == "fenster":
            ctx.permissions.require(Risk.SAFE, "Nova-Team-Fenster zeigen")
            r = oeffnen() if callable(oeffnen) else {"fenster": "browser"}
            return "Das Fenster Nova-Team ist offen." if r.get("fenster") == "nativ" else \
                "Hier gibt es kein eigenes Fenster - die Neben-Novas laufen trotzdem."
        if aktion == "status":
            ctx.permissions.require(Risk.SAFE, "Neben-Novas ansehen")
            liste = team.liste(mit_verlauf=False)
            if not liste:
                return "Es laeuft keine Neben-Nova."
            return "\n".join(f"- {n['name']}: {'arbeitet noch' if n['busy'] else 'fertig/bereit'}" for n in liste)
        if aktion == "starten":
            auftrag = (auftrag or text).strip()
            if not auftrag:
                return "Welchen Auftrag soll sie bekommen? (auftrag fehlt)"
            ctx.permissions.require(Risk.SAFE, f"Neben-Nova starten: {auftrag[:80]}")
            r = team.starten(auftrag, name)
            if not r.get("ok"):
                return r.get("error") or "Ging nicht."
            if callable(oeffnen):
                try:
                    oeffnen()
                except Exception:  # noqa: BLE001 - ohne Fenster laeuft sie trotzdem
                    pass
            return (f"Neben-Nova {r['name']} arbeitet jetzt an: {auftrag[:160]}. Starte bei Bedarf weitere, dann "
                    f"neben_nova aktion 'warten' und 'ergebnis'.")
        if not name and aktion != "warten":
            return "Welche Neben-Nova? (name fehlt - aktion 'status' zeigt alle)"
        if aktion == "nachricht":
            ctx.permissions.require(Risk.SAFE, f"Nachricht an Neben-Nova {name}")
            r = team.senden(name, text or auftrag)
            return f"An {name} geschickt." if r.get("ok") else (r.get("error") or "Ging nicht.")
        if aktion == "warten":
            ctx.permissions.require(Risk.SAFE, "Auf Neben-Novas warten")
            abbruch = ctx.extra.get("cancel_event")
            fertig = team.warten(name, sekunden or 300, abbruch=abbruch)
            wer = name or "alle Neben-Novas"
            return (f"{wer}: fertig. Hol dir jetzt mit aktion 'ergebnis' die Antworten." if fertig else
                    f"{wer}: noch nicht fertig (Zeit um oder angehalten). Du kannst weiter warten oder 'status' ansehen.")
        if aktion == "ergebnis":
            ctx.permissions.require(Risk.SAFE, f"Ergebnis von Neben-Nova {name} holen")
            _spur, ctl = team.finde(name)
            if ctl is None:
                return f"Keine Neben-Nova '{name}'."
            antwort = team.letzte_antwort(ctl)
            zustand = " (arbeitet noch - das ist ein Zwischenstand)" if getattr(ctl, "busy", False) else ""
            if not antwort:
                return f"{name} hat noch nichts geantwortet{zustand}."
            if len(antwort) > _ERGEBNIS_MAX:
                antwort = antwort[:_ERGEBNIS_MAX] + "\n... (gekuerzt)"
            return f"Ergebnis von {name}{zustand}:\n{antwort}"
        if aktion == "schliessen":
            ctx.permissions.require(Risk.SAFE, f"Neben-Nova {name} schliessen")
            r = team.schliessen(name)
            return f"{name} ist geschlossen." if r.get("ok") else (r.get("error") or "Ging nicht.")
        return f"Unbekannte aktion '{aktion}'."


def register(registry) -> None:
    registry.register(NebenNovaTool())
