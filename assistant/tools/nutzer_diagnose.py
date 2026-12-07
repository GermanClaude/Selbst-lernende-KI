"""Werkzeug: Owner-Diagnose fuer die Alle-Nutzer-Liste (Pflicht-Telemetrie).

Schickt SOFORT einmal Novas Pflicht-Eckdaten ans Feedback-Skript und meldet, ob sie angenommen
wurden. Das trennt die Fehlersuche sauber: nimmt das Skript den Ping an, liegt eine leere
Nutzer-Liste NICHT an Nova und NICHT am Skript, sondern am Code-Generator (Signatur / Schluessel /
Entschluesselung). Nur-Diagnose - gesendet werden ausschliesslich die Daten, die Nova ohnehin
regelmaessig schickt; es wird nichts geaendert, nichts installiert, keine Einstellung angefasst.

Nur fuer Owner/Entwickler sinnvoll (es geht um die Nutzer-Uebersicht im Code-Generator).
"""
from __future__ import annotations

from .base import Tool, ToolContext

# Oeffentlicher Schluessel des Entwicklers (RSA-3072): dasselbe Modul nutzen Skript (Signaturpruefung)
# UND Clients (Verschluesselung). Nur Anfang/Ende - zum Abgleich mit dem Generator-Schluessel.
_SCHLUESSEL_HINWEIS = "c43005df... ...a3e0d"


def _wurzel(ctx: ToolContext):
    config = ctx.extra.get("config")
    root = getattr(config, "project_root", None) if config is not None else None
    if root is None:
        root = ctx.extra.get("app_root") or getattr(ctx.permissions, "app_root", None) \
            or getattr(ctx.permissions, "workspace_root", None)
    return config, root


def _deutung(ergebnis: dict) -> str:
    """Macht aus dem Selbsttest-Ergebnis eine verstaendliche Diagnose fuer den Owner."""
    if ergebnis.get("ok"):
        return (
            "Nutzerlisten-Selbsttest: ANGENOMMEN.\n"
            "Das Feedback-Skript hat den Pflicht-Ping gespeichert (Antwort ok). Deine Eckdaten sind damit "
            "nachweislich im Google-Blatt 'Nutzer' gelandet.\n\n"
            "Heisst: Eine leere Alle-Nutzer-Liste liegt NICHT an Nova und NICHT am Skript, sondern am "
            "Code-Generator. Dort der Reihe nach pruefen:\n"
            "1. Signatur des 'nutzer'-Abrufs: unterschrieben werden muss EXAKT 'nutzer||<zeit>' (leere ID, "
            "doppelter Trennstrich!), 'zeit' in Millisekunden und hoechstens 10 Minuten von der Serveruhr "
            "entfernt. Sonst antwortet das Skript 'nicht_erlaubt' und der Generator sieht nichts.\n"
            f"2. Schluesselpaar: der private Schluessel im Generator muss das Gegenstueck zu dem Modul sein, "
            f"das Skript und Clients verwenden ({_SCHLUESSEL_HINWEIS}). Wurde der Schluessel gewechselt, muss "
            "er an drei Stellen gleich sein: 'PUB_N' im Skript, 'OEFFENTLICH_N' in premium.py und der private "
            "Schluessel im Generator.\n"
            "3. Entschluesselung: kommen Zeilen zurueck ('ok:true, roh:[...]'), bleiben aber leer, "
            "entschluesselt der Generator mit dem falschen privaten Schluessel.\n\n"
            "Pruefhilfe: Schau dir im Generator die rohe JSON-Antwort des 'nutzer'-Abrufs an - "
            "'nicht_erlaubt' = Signatur/Schluessel (Punkt 1/2), 'ok:true' mit Zeilen = Entschluesselung "
            "(Punkt 3), 'ok:true' mit leerer Liste = Blatt noch leer (mehr Pings abwarten)."
        )
    grund = str(ergebnis.get("grund") or "")
    antwort = ergebnis.get("antwort") if isinstance(ergebnis.get("antwort"), dict) else {}
    fehler = str(antwort.get("fehler") or "")
    if grund:
        zusatz = ""
        if "Feedback-URL" in grund:
            zusatz = ("\nOhne Feedback-Adresse kann Nova nichts melden - sie muss in config/.env "
                      "(FEEDBACK_URL) oder in feedback-endpoint.txt stehen.")
        return f"Nutzerlisten-Selbsttest: NICHT GESENDET.\nGrund: {grund}{zusatz}"
    if fehler == "limit":
        return ("Nutzerlisten-Selbsttest: Das Skript hat gerade sein Stundenlimit erreicht ('limit'). "
                "Die Verbindung steht also - einfach spaeter noch einmal ausloesen.")
    if fehler == "ungueltig":
        return ("Nutzerlisten-Selbsttest: Das Skript hat den Ping als 'ungueltig' abgelehnt - der "
                "verschluesselte Block kam nicht korrekt an. Das ist unerwartet; bitte die Feedback-Adresse "
                "und premium.verschluesseln pruefen.")
    return (f"Nutzerlisten-Selbsttest: Das Skript hat NICHT mit 'ok' geantwortet. Antwort: {antwort or '(leer)'}. "
            "Die Daten sind also noch nicht im Blatt - Feedback-Adresse und Skript-Veroeffentlichung pruefen.")


class NutzerDiagnoseTool(Tool):
    name = "nutzerliste_diagnose"
    description = (
        "Owner-Diagnose: findet heraus, warum die Alle-Nutzer-Liste (Pflicht-Telemetrie) im Code-Generator "
        "leer bleibt oder der eigene Eintrag fehlt. Schickt SOFORT einmal deine Pflicht-Eckdaten ans "
        "Feedback-Skript und meldet, ob sie angenommen wurden - nimmt das Skript sie an, liegt die leere "
        "Liste am Code-Generator (Signatur/Schluessel/Entschluesselung), nicht an Nova. Nutze das, wenn dein "
        "Mensch (Owner/Entwickler) fragt, warum die Nutzer-Liste leer ist oder sein Eintrag nicht auftaucht. "
        "Nur-Diagnose: sendet ausschliesslich die Daten, die Nova ohnehin regelmaessig schickt, und aendert "
        "nichts."
    )
    input_schema = {"type": "object", "properties": {}}
    sparmodus_kuerzen = False   # die Diagnose mit Checkliste nicht zusaetzlich kappen

    def run(self, ctx: ToolContext) -> str:
        from .. import premium, telemetrie

        config, root = _wurzel(ctx)
        if root is None:
            return "Kein Programmordner bekannt - Diagnose nicht moeglich."
        try:
            st = premium.stufe(root)
        except Exception:  # noqa: BLE001
            st = None
        if st not in ("owner", "dev"):
            return ("Diese Diagnose ist nur fuer den Owner/Entwickler gedacht - sie betrifft die "
                    "Nutzer-Uebersicht im Code-Generator, die normale Nutzer nicht haben.")
        try:
            ergebnis = telemetrie.selbsttest(root, config)
        except Exception as exc:  # noqa: BLE001
            return f"Nutzerlisten-Selbsttest fehlgeschlagen: {type(exc).__name__}."
        return _deutung(ergebnis if isinstance(ergebnis, dict) else {})


def register(registry) -> None:
    registry.register(NutzerDiagnoseTool())
