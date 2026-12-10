"""Werkzeug 'ki_team': mehrere Gehirne gleichzeitig als Team an einer Aufgabe arbeiten lassen.

Das aktive Gehirn ist Lead, zerlegt die Aufgabe und verteilt sie auf alle verfuegbaren
Gehirne (das aktive plus jedes mit hinterlegtem Schluessel). Sie arbeiten parallel; das
Ergebnis kommt gebuendelt je Gehirn zurueck. Die eigentliche Logik steht in assistant/team.py.
"""
from __future__ import annotations

from .. import team
from ..permissions import Risk
from .base import Tool, ToolContext

_ECC_HINWEIS = ("Das Entwickler-Team mit ECC-Rollen gehoert zu Premium Max (auch Allrounder/Entwickler/Owner). "
                "Ohne Max geht das normale KI-Team (ecc weglassen).")


def _ecc_installieren(ctx: ToolContext) -> str:
    """Laedt die ECC-Rollen nach Rueckfrage (feste, gepruefte Fassung). Gibt eine Meldung zurueck."""
    from .. import ecc, ecc_pruefliste

    kb = sum(g for _n, g, _s in ecc_pruefliste.ROLLEN) // 1024
    ctx.permissions.require(Risk.MODERATE,
                            f"Die {len(ecc_pruefliste.ROLLEN)} Experten-Rollen fuer das Entwickler-Team laden: "
                            f"Textdateien aus dem offiziellen ECC-Repo auf GitHub (ca. {kb} KB, MIT-Lizenz, "
                            "feste gepruefte Fassung - jede Datei wird per Pruefsumme kontrolliert)")
    emit = ctx.extra.get("on_text")
    info = ecc.herunterladen(melde=(lambda t: emit(f"  [ECC] {t}\n")) if callable(emit) else None)
    return (f"{info['anzahl']} ECC-Rollen geladen und geprueft (Fassung {info['commit'][:7]}, MIT-Lizenz liegt "
            f"daneben in {ecc.ordner()}).")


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
        "schreiben - aus Sicherheit NACHEINANDER und mit den normalen Berechtigungs-Rueckfragen). "
        "ecc=true = ENTWICKLER-TEAM (Premium Max) fuer Programmier-Aufgaben: der Lead stellt aus 72 "
        "Experten-Rollen (ECC: planner, architect, code-reviewer, security-reviewer, tdd-guide, python-/"
        "typescript-/rust-/go-reviewer, build-error-resolver ...) das passende Team zusammen - bis zu 60 "
        "Teilaufgaben ('teilaufgaben', Standard 8), mehrere je Gehirn; Phase 1 plant/baut, Phase 2 prueft die "
        "Ergebnisse. Laeuft mit jedem Gehirn. Die Rollen laedt Nova beim ersten Mal (fragt vorher)."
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
            "ecc": {
                "type": "boolean",
                "description": "Optional: Entwickler-Team mit ECC-Experten-Rollen (Premium Max).",
            },
            "teilaufgaben": {
                "type": "integer",
                "description": "Optional bei ecc: hoechstens so viele Teilaufgaben/Rollen (Standard 8, 1..60).",
            },
        },
        "required": ["aufgabe"],
    }
    # Der Bericht ist schon verdichtet - der Sparmodus soll ihn nicht abschneiden.
    sparmodus_kuerzen = False

    def run(self, ctx: ToolContext, aufgabe: str, gehirne=None, runden: int = 12,
            routing: bool = False, werkzeuge: str = "aus", ecc: bool = False, teilaufgaben: int = 8) -> str:
        config = ctx.extra.get("config")
        if config is None:
            return "Der Team-Modus ist hier nicht verfuegbar (keine Konfiguration)."

        rollen = None
        vorweg = ""
        if ecc:
            from .. import ecc as ecc_mod

            if not ecc_mod.darf(config.project_root):
                return _ECC_HINWEIS
            if not ecc_mod.ist_geladen():
                vorweg = _ecc_installieren(ctx) + "\n\n"
            rollen = ecc_mod.rollen_laden()
            if not rollen:
                return ("Die ECC-Rollen sind nicht brauchbar (Dateien veraendert oder unvollstaendig). Mit "
                        "ecc_rollen aktion='installieren' lade ich sie frisch.")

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

        try:
            teile = max(1, min(int(teilaufgaben or 8), 60))
        except (TypeError, ValueError):
            teile = 8

        lauf = team.team_ausfuehren(
            config, registry, ctx, aufgabe,
            mitglieder=mitglieder,
            agent_runden=runden,
            routing=bool(routing),
            werkzeug_modus=modus,
            cancel_event=ctx.extra.get("cancel_event"),
            on_event=melde,
            rollen=rollen,
            max_teilaufgaben=teile if rollen else None,
            on_nutzung=ctx.extra.get("nutzung_dazu"),
        )
        return vorweg + lauf.text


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


class EccRollenTool(Tool):
    name = "ecc_rollen"
    description = (
        "Verwaltet die Experten-Rollen fuer das Entwickler-Team (ECC, Premium Max; benutzt wird es mit "
        "ki_team ecc=true). Aktionen: 'status' (geladen? welche Fassung?), 'liste' (Rollen mit Kurzbeschreibung, "
        "optional 'suche'), 'installieren' (laedt die 72 Rollen-Textdateien einmal vom offiziellen GitHub-Repo, "
        "feste gepruefte Fassung, fragt vorher), 'entfernen' (loescht die geladenen Rollen wieder), 'lizenz' "
        "(MIT-Lizenztext von ECC)."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["status", "liste", "installieren", "entfernen", "lizenz"]},
            "suche": {"type": "string", "description": "Bei 'liste': nur Rollen mit diesem Wort"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str = "status", suche: str = "") -> str:
        from .. import ecc, ecc_pruefliste

        config = ctx.extra.get("config")
        root = getattr(config, "project_root", None)
        aktion = (aktion or "status").strip().lower()
        if aktion != "status" and not ecc.darf(root):
            return _ECC_HINWEIS
        if aktion == "installieren":
            return _ecc_installieren(ctx)
        if aktion == "entfernen":
            if not ecc.ist_geladen():
                return "Es sind keine ECC-Rollen geladen."
            ctx.permissions.require(Risk.MODERATE, f"Die geladenen ECC-Rollen loeschen ({ecc.ordner()})")
            ecc.entfernen()
            return "Die ECC-Rollen sind entfernt. Mit aktion='installieren' kommen sie wieder."
        if aktion == "lizenz":
            text = ecc.lizenz_text()
            return text.strip() or "Noch nicht geladen - die Lizenz kommt mit aktion='installieren'."
        rollen = ecc.rollen_laden() if ecc.ist_geladen() else []
        if aktion == "liste":
            if not rollen:
                return "Noch keine Rollen geladen - mit aktion='installieren' lade ich sie (fragt vorher)."
            s = (suche or "").strip().lower()
            treffer = [r for r in rollen if not s or s in r.name or s in r.beschreibung.lower()]
            if not treffer:
                return f"Keine Rolle passt zu '{suche}'. Es gibt {len(rollen)} Rollen."
            return f"{len(treffer)} ECC-Rollen:\n" + ecc.katalog_text(treffer, 140)
        # status
        freigabe = "freigeschaltet" if ecc.darf(root) else "nicht freigeschaltet (braucht Premium Max)"
        if not ecc.ist_geladen():
            return (f"Entwickler-Team: {freigabe}. Die Rollen sind noch nicht geladen "
                    f"({len(ecc_pruefliste.ROLLEN)} Stueck, mit aktion='installieren').")
        st = ecc.stand()
        return (f"Entwickler-Team: {freigabe}. {len(rollen)} von {len(ecc_pruefliste.ROLLEN)} Rollen geladen und "
                f"geprueft (ECC-Fassung {str(st.get('commit', ''))[:7]}, MIT-Lizenz). Benutzen: ki_team mit ecc=true.")


def register(registry) -> None:
    registry.register(KiTeamTool())
    registry.register(KiDiensteTool())
    registry.register(EccRollenTool())
