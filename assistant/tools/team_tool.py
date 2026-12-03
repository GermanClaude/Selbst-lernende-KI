"""Werkzeug 'ki_team': mehrere Gehirne gleichzeitig als Team an einer Aufgabe arbeiten lassen.

Das aktive Gehirn ist Lead, zerlegt die Aufgabe und verteilt sie auf alle verfuegbaren
Gehirne (das aktive plus jedes mit hinterlegtem Schluessel). Sie arbeiten parallel; das
Ergebnis kommt gebuendelt je Gehirn zurueck. Die eigentliche Logik steht in assistant/team.py.
"""
from __future__ import annotations

from .. import team
from .base import Tool, ToolContext


class KiTeamTool(Tool):
    name = "ki_team"
    description = (
        "Laesst MEHRERE KI-Gehirne GLEICHZEITIG als Team an einer Aufgabe arbeiten: das aktive "
        "Gehirn plus alle mit hinterlegtem Schluessel (z.B. Claude, DeepSeek, Gemini, ChatGPT, "
        "Grok; lokal Ollama). Die Aufgabe wird in Teilaufgaben zerlegt, parallel bearbeitet und "
        "zu einem Bericht je Gehirn zusammengefuehrt. Gut, wenn verschiedene Blickwinkel oder "
        "mehr Tempo durch Parallelarbeit helfen (Brainstorming, Entwuerfe, Vergleiche, Pruefen). "
        "Die Mitglieder arbeiten OHNE Werkzeuge (reines Denken) - das Umsetzen am PC machst du "
        "danach selbst."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aufgabe": {
                "type": "string",
                "description": "Was das Team bearbeiten soll - alles Noetige hineinschreiben.",
            },
            "gehirne": {
                "type": "array",
                "items": {"type": "string"},
                "description": ("Optional: nur diese Gehirne einsetzen (Schluessel, z.B. "
                                "['claude','deepseek']). Leer = alle verfuegbaren."),
            },
            "runden": {
                "type": "integer",
                "description": "Optional: Denk-Schritte je Gehirn (Standard 12, 1..40).",
            },
        },
        "required": ["aufgabe"],
    }
    # Der Bericht ist schon verdichtet - der Sparmodus soll ihn nicht abschneiden.
    sparmodus_kuerzen = False

    def run(self, ctx: ToolContext, aufgabe: str, gehirne=None, runden: int = 12) -> str:
        config = ctx.extra.get("config")
        if config is None:
            return "Der Team-Modus ist hier nicht verfuegbar (keine Konfiguration)."

        registry = ctx.extra.get("registry")
        if registry is None:
            from . import build_registry

            registry = build_registry(include_computer=False, include_agents=False)

        verfuegbar = team.verfuegbare_gehirne(config)
        if not verfuegbar:
            return "Es ist kein Gehirn verfuegbar."

        mitglieder = None
        if gehirne:
            gewuenscht = [str(g).strip().lower() for g in gehirne if str(g).strip()]
            mitglieder = [g for g in gewuenscht if g in verfuegbar]
            if not mitglieder:
                labels = ", ".join(team.gehirn_label(g) for g in verfuegbar)
                return f"Keins der gewuenschten Gehirne ist verfuegbar. Verfuegbar: {labels}."

        try:
            runden = max(1, min(int(runden or team.STANDARD_RUNDEN), 40))
        except (TypeError, ValueError):
            runden = team.STANDARD_RUNDEN

        emit = ctx.extra.get("on_text")

        def melde(text: str) -> None:
            if callable(emit):
                emit(f"  [Team] {text}\n")

        lauf = team.team_ausfuehren(
            config, registry, ctx, aufgabe,
            mitglieder=mitglieder,
            agent_runden=runden,
            cancel_event=ctx.extra.get("cancel_event"),
            on_event=melde,
        )
        return lauf.text


def register(registry) -> None:
    registry.register(KiTeamTool())
