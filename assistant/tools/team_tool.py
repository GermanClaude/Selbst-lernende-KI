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
        "Laesst MEHRERE KI-Gehirne GLEICHZEITIG als Team an einer Aufgabe arbeiten (allgemeiner "
        "Coding-Modus): das aktive Gehirn plus alle mit hinterlegtem Schluessel (z.B. Claude, DeepSeek, "
        "Gemini, ChatGPT, Grok; lokal Ollama). Die Aufgabe wird in Teilaufgaben zerlegt, parallel "
        "bearbeitet und zu einem Bericht je Gehirn zusammengefuehrt. Gut fuer Tempo durch Parallelarbeit, "
        "verschiedene Blickwinkel und grosse Projekte. "
        "routing=true teilt jede Teilaufgabe dem dafuer STAERKSTEN Gehirn zu (bestes Modell je Aufgabe). "
        "werkzeuge: 'aus' (Standard: reines Denken, parallel - Nova setzt den Code danach selbst um), "
        "'lesen' (nur-lesende Werkzeuge, parallel) oder 'voll' (die Mitglieder duerfen selbst auf den PC "
        "schreiben - aus Sicherheit NACHEINANDER und mit den normalen Berechtigungs-Rueckfragen)."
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
            "routing": {
                "type": "boolean",
                "description": "Optional: Teilaufgaben dem jeweils staerksten Gehirn zuteilen (Standard aus).",
            },
            "werkzeuge": {
                "type": "string",
                "description": "Optional: 'aus' (Standard), 'lesen' oder 'voll' (Mitglieder duerfen auf den PC schreiben, nacheinander).",
            },
            "runden": {
                "type": "integer",
                "description": "Optional: Denk-/Werkzeug-Schritte je Gehirn (Standard 12, 1..40).",
            },
        },
        "required": ["aufgabe"],
    }
    # Der Bericht ist schon verdichtet - der Sparmodus soll ihn nicht abschneiden.
    sparmodus_kuerzen = False

    def run(self, ctx: ToolContext, aufgabe: str, gehirne=None, runden: int = 12,
            routing: bool = False, werkzeuge: str = "aus") -> str:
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

        modus = (werkzeuge or "aus").strip().lower()
        if modus not in team.WERKZEUG_MODI:
            modus = "aus"

        lauf = team.team_ausfuehren(
            config, registry, ctx, aufgabe,
            mitglieder=mitglieder,
            agent_runden=runden,
            routing=bool(routing),
            werkzeug_modus=modus,
            cancel_event=ctx.extra.get("cancel_event"),
            on_event=melde,
        )
        return lauf.text


class KiDiensteTool(Tool):
    name = "ki_dienste"
    description = (
        "Verwaltet zusaetzliche KI-Helfer, die du angemeldet hast: lokale KI-Apps (art 'app', ziel = "
        "Programmpfad) und Web-KI-Dienste (art 'web', ziel = URL). aktion: 'liste' (anzeigen), "
        "'hinzufuegen' (name + art + ziel), 'entfernen' (name) oder 'oeffnen' (name). EHRLICH: Diese "
        "Helfer werden NICHT automatisch ferngesteuert - Nova oeffnet sie nur (dein eigener Login "
        "bleibt), das Bedienen laeuft ueber die PC-/Browser-Steuerung. Zugangsdaten fasst Nova nie an. "
        "Nutze es, um 'alle deine KI-Apps/Seiten' zu sammeln und bei Bedarf zu oeffnen."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "description": "'liste', 'hinzufuegen', 'entfernen' oder 'oeffnen'"},
            "art": {"type": "string", "description": "'app' (Programm) oder 'web' (Webseite) - beim Hinzufuegen"},
            "name": {"type": "string", "description": "Name des Helfers"},
            "ziel": {"type": "string", "description": "Programmpfad ('app') oder URL ('web') - beim Hinzufuegen"},
        },
        "required": [],
    }

    def run(self, ctx: ToolContext, aktion: str = "liste", art: str = "", name: str = "", ziel: str = "") -> str:
        from .. import ki_dienste

        config = ctx.extra.get("config")
        root = getattr(config, "project_root", None) or ctx.extra.get("app_root")
        if not root:
            return "Ich finde gerade keinen Programmordner, um die Liste zu speichern."
        a = (aktion or "liste").strip().lower()

        def zeige(eintraege):
            if not eintraege:
                return ("Noch keine KI-Helfer angemeldet. Fuege welche hinzu, z.B. aktion='hinzufuegen', "
                        "art='web', name='Poe', ziel='https://poe.com'.")
            zeilen = [f"  - {e['name']} ({e['art']}): {e['ziel']}" for e in eintraege]
            return "Angemeldete KI-Helfer:\n" + "\n".join(zeilen)

        if a.startswith("hinzu") or a.startswith("add"):
            try:
                eintraege = ki_dienste.hinzufuegen(root, art, name, ziel)
            except ValueError as exc:
                return str(exc)
            return f"'{name}' angemeldet.\n" + zeige(eintraege)
        if a.startswith("entfern") or a.startswith("remov") or a.startswith("loesch"):
            if not name.strip():
                return "Sag mir den Namen des Helfers, den ich entfernen soll."
            eintraege = ki_dienste.entfernen(root, name)
            return f"'{name}' entfernt.\n" + zeige(eintraege)
        if a.startswith("oeffn") or a.startswith("open"):
            eintrag = ki_dienste.finde(root, name)
            if not eintrag:
                return f"'{name}' ist nicht angemeldet.\n" + zeige(ki_dienste.liste(root))
            try:
                ki_dienste.oeffne(eintrag)
            except Exception as exc:  # noqa: BLE001
                return f"Ich konnte '{name}' nicht oeffnen: {exc}"
            return (f"'{name}' ist geoeffnet. Melde dich dort mit deinem eigenen Zugang an; auf Wunsch "
                    "bediene ich es am Bildschirm.")
        return zeige(ki_dienste.liste(root))


def register(registry) -> None:
    registry.register(KiTeamTool())
    registry.register(KiDiensteTool())
