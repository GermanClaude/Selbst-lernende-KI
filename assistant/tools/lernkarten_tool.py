"""Werkzeug 'lernkarten' (Lehrer): Lernstoff als Karten ueben, mit Wiederholung (Leitner-System).

Die KI liefert die Frage/Antwort-Paare (z.B. aus eingescanntem Lernstoff per 'sehen'). Das Werkzeug
verwaltet die Stapel, fragt FAELLIGE Karten ab und plant die Wiederholung. Nur lokal, kein Netz;
Loeschen eines Stapels nur nach Bestaetigung.
"""
from __future__ import annotations

from typing import Any

from .base import Tool, ToolContext


def _geaendert(ctx: ToolContext) -> None:
    """Dem Lernen-Reiter Bescheid geben (laedt dann neu) - ohne App passiert nichts."""
    melden = (ctx.extra or {}).get("lernen_geaendert")
    if callable(melden):
        try:
            melden()
        except Exception:  # noqa: BLE001 - die Anzeige darf das Werkzeug nie stoeren
            pass


class LernkartenTool(Tool):
    name = "lernkarten"
    description = (
        "Lehrer: Lernstoff als Karten ueben (Frage/Antwort) mit Wiederholung (Leitner). aktion: 'anlegen' "
        "('name' + 'karten' = Liste aus {frage, antwort}; existiert der Stapel, werden die Karten ergaenzt), "
        "'abfragen' (naechste faellige Karte eines 'stapel' - stell dem Menschen die Frage, zeig die Antwort "
        "erst danach), 'antwort' (verbuchen: 'stapel', 'nr', 'richtig' true/false - plant die Wiederholung), "
        "'stand' (Lernfortschritt eines 'stapel'), 'stapel' (alle Stapel auflisten), 'loeschen' (einen "
        "'stapel' loeschen - nur nach Bestaetigung). Die Frage/Antwort-Paare lieferst du; es rechnet nur. "
        "Halte Antworten kurz (ein Wort bis ein Satz) - dein Mensch kann die Stapel im Reiter 'Lernen' auch "
        "als Spiel ueben (Multiple Choice, Eintippen, Paare finden, Blitzrunde)."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string",
                       "enum": ["anlegen", "abfragen", "antwort", "stand", "stapel", "loeschen"]},
            "name": {"type": "string", "description": "Bei 'anlegen': Name des Stapels (z.B. 'Vokabeln Spanisch')."},
            "stapel": {"type": "string", "description": "Bei abfragen/antwort/stand/loeschen: welcher Stapel."},
            "nr": {"type": "integer", "description": "Bei 'antwort': die Kartennummer (aus 'abfragen')."},
            "richtig": {"type": "boolean", "description": "Bei 'antwort': war die Antwort richtig?"},
            "karten": {
                "type": "array",
                "description": "Bei 'anlegen': die Karten.",
                "items": {
                    "type": "object",
                    "properties": {
                        "frage": {"type": "string"},
                        "antwort": {"type": "string"},
                    },
                    "required": ["frage", "antwort"],
                },
            },
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, name: str = "", stapel: str = "", nr: int = 0,
            richtig: bool = False, karten: list[dict[str, Any]] | None = None) -> str:
        extra = ctx.extra or {}
        root = getattr(extra.get("config"), "project_root", None) or extra.get("app_root")
        if root is None:
            return "Hier ist kein Datenordner verfuegbar - die Lernkarten gehen so nicht."
        from .. import lernkarten as L

        if aktion == "anlegen":
            r = L.stapel_anlegen(root, name, karten or [])
            if not r.get("ok"):
                return r.get("error", "Konnte den Stapel nicht anlegen.")
            _geaendert(ctx)
            return (f"Stapel '{r['name']}' bereit: {r['neu']} Karte(n) hinzugefuegt "
                    f"(gesamt {r['karten_gesamt']}). Ueben mit aktion='abfragen', stapel='{r['id']}'.")

        if aktion == "stapel":
            liste = L.stapel_liste(root)
            if not liste:
                return "Noch keine Lernstapel. Leg einen an: aktion='anlegen' mit name + karten."
            zeilen = [f"- {s['name']} (id: {s['id']}): {s['gesamt']} Karten, heute faellig {s['faellig']}, "
                      f"gelernt {s['gelernt']}" for s in liste]
            return "Deine Lernstapel:\n" + "\n".join(zeilen)

        if aktion == "abfragen":
            k = L.naechste_karte(root, stapel)
            if k is None:
                return (f"In '{stapel}' ist heute nichts faellig (oder der Stapel ist leer/unbekannt). "
                        "Gut gemacht - oder schau mit aktion='stand' nach.")
            return (f"Karte Nr {k['nr']} (Box {k['box']}):\nFrage: {k['frage']}\n"
                    f"[Loesung: {k['antwort']}]\nStell die Frage, dann verbuche mit aktion='antwort', "
                    f"stapel='{stapel}', nr={k['nr']}, richtig=true/false.")

        if aktion == "antwort":
            r = L.antwort_werten(root, stapel, int(nr or 0), bool(richtig))
            if not r.get("ok"):
                return r.get("error", "Konnte die Antwort nicht verbuchen.")
            _geaendert(ctx)
            wie = "richtig" if r["richtig"] else "falsch"
            ende = " - gelernt! (hoechste Box)" if r.get("gelernt") else ""
            return (f"Karte {r['nr']} als {wie} verbucht (Box {r['box']}), naechste Wiederholung: "
                    f"{r['naechste_faellig']}{ende}.")

        if aktion == "stand":
            r = L.stand(root, stapel)
            if not r.get("ok"):
                return r.get("error", "Stapel nicht gefunden.")
            boxen = ", ".join(f"Box {b}: {n}" for b, n in r["boxen"].items() if n)
            return (f"'{r['name']}': {r['gesamt']} Karten, heute faellig {r['faellig']}, "
                    f"gelernt {r['gelernt']}.\nVerteilung: {boxen or 'leer'}.")

        if aktion == "loeschen":
            if not (stapel or "").strip():
                return "Welchen Stapel loeschen? Gib 'stapel' an (siehst du mit aktion='stapel')."
            if ctx.permissions is not None:
                from ..permissions import Risk
                ctx.permissions.require(Risk.MODERATE, f"Lernstapel '{stapel}' loeschen", zerstoerend=True)
            r = L.stapel_loeschen(root, stapel)
            if r.get("ok"):
                _geaendert(ctx)
            return f"Stapel '{stapel}' geloescht." if r.get("ok") else r.get("error", "Ging nicht.")

        return "Unbekannte Aktion (anlegen, abfragen, antwort, stand, stapel, loeschen)."


def register(registry) -> None:
    registry.register(LernkartenTool())
