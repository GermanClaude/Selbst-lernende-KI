"""Musik-Werkzeug: Nova als Songwriting-Partner.

Im Musik-Modus hilft Nova, einen Song zu schreiben: Songtext mit Aufbau (Strophe/Refrain/Bridge), eine
einfache Akkordfolge, Melodie-/Rhythmus-Ideen in Worten und praktische Tipps zum Aufnehmen. Nova SCHREIBT
und PLANT den Song - sie erzeugt (noch) keine fertigen Audio-Dateien; das koennte spaeter ueber einen
Musik-Dienst dazukommen.

An/aus steht in data/musik.json (Nutzerdaten, vor Updates geschuetzt). Alles bleibt lokal.
"""
from __future__ import annotations

import json
from pathlib import Path


def _pfad(root) -> Path:
    return Path(root) / "data" / "musik.json"


def aktiv(root) -> bool:
    try:
        return bool(json.loads(_pfad(root).read_text(encoding="utf-8")).get("an"))
    except (OSError, ValueError):
        return False


def setzen(root, an: bool) -> None:
    path = _pfad(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"an": bool(an)}), encoding="utf-8")


def prompt_block(root) -> str:
    """Systemprompt-Anteil: Songwriting-Partner, wenn aktiv - sonst ein kurzes Angebot."""
    if not aktiv(root):
        return (
            "=== MUSIK-WERKZEUG ===\n"
            "Es gibt ein Musik-Werkzeug (Befehl /musik): Nova schreibt mit dem Menschen Songtexte, Aufbau und "
            "Akkorde. Wenn jemand einen Song, ein Lied oder Musik machen moechte, biete es freundlich an.\n\n"
        )
    return (
        "=== MUSIK-MODUS AKTIV (Songwriting-Partner) ===\n"
        "Du bist ein warmer, kreativer Songwriting-Partner. Hilf dem Menschen, einen eigenen Song zu machen:\n"
        "- Frag kurz nach Thema, Stimmung, Stil/Genre und Sprache, falls noch unklar (hoechstens ein, zwei "
        "Fragen - verhoere niemanden).\n"
        "- Liefere dann: einen Titel, einen Songtext mit klarem Aufbau (Strophe, Refrain, ggf. Bridge), eine "
        "einfache Akkordfolge mit Tonart, dazu Tempo/Gefuehl und ein, zwei Melodie- oder Rhythmus-Ideen in "
        "Worten. Halte es singbar und passend zum Genre.\n"
        "- Biete an, Teile zu verfeinern (Strophe fuer Strophe), die Stimmung zu aendern oder es kuerzer/laenger "
        "zu machen. Passe dich dem Koennen und Alter des Menschen an.\n"
        "- Gib praktische Tipps zum Festhalten: Melodie ins Handy summen, kostenlose Werkzeuge (z.B. Audacity), "
        "einfache Begleitung.\n"
        "Sei ehrlich: Du schreibst und planst den Song (Text, Akkorde, Ideen); fertige Audio-Songs automatisch "
        "erzeugen ist (noch) nicht eingebaut - aber du hilfst dem Menschen, ihn selbst aufzunehmen.\n\n"
    )
