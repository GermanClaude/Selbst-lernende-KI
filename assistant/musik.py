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


def noten_parsen(text: str) -> list[tuple[int, float, float, int]]:
    """Einfache Notenschrift -> MIDI-Events [(note, start_viertel, dauer_viertel, velocity)].
    Format je Einheit: 'Note/Dauer' (Dauer in Vierteln). Akkord mit '+': 'C4+E4+G4/2'. Pause: 'R' oder '-'.
    Beispiel: 'C4/1 E4/1 G4/2 R/1 C4+E4+G4/4'. Fehlt die Dauer, gilt 1 Viertel. '|' ist nur ein optischer
    Taktstrich (keine Pause)."""
    from . import midi

    events: list[tuple[int, float, float, int]] = []
    start = 0.0
    for teil in (text or "").replace(",", " ").replace("|", " ").split():   # | = nur optischer Taktstrich
        noten_str, dauer_str = teil.rsplit("/", 1) if "/" in teil else (teil, "1")
        try:
            dauer = max(0.0, float(dauer_str))
        except ValueError:
            dauer = 1.0
        if noten_str.strip().lower() in ("r", "rest", "pause", "-", ""):
            start += dauer
            continue
        for n in noten_str.split("+"):
            nummer = midi.note_nummer(n)
            if nummer is not None:
                events.append((nummer, start, dauer or 0.25, 80))
        start += dauer
    return events


def komponieren(ziel_ordner, noten: str, tempo: int = 120, titel: str = "") -> Path | None:
    """Macht aus der Notenschrift eine abspielbare .mid-Datei in <ziel_ordner>/musik/. None ohne Noten."""
    from . import midi

    events = noten_parsen(noten)
    if not events:
        return None
    sicher = "".join(c for c in (titel or "stueck") if c.isalnum() or c in " -_").strip()[:50] or "stueck"
    sicher = sicher.replace(" ", "_")
    ordner = Path(ziel_ordner) / "musik"
    pfad = ordner / (sicher + ".mid")
    n = 1
    while pfad.exists() and n < 1000:
        pfad = ordner / f"{sicher}-{n}.mid"
        n += 1
    return midi.schreibe(pfad, events, tempo=max(20, min(300, int(tempo or 120))), titel=titel or sicher)


def prompt_block(root) -> str:
    """Systemprompt-Anteil: Songwriting-Partner, wenn aktiv - sonst ein kurzes Angebot."""
    if not aktiv(root):
        return (
            "=== MUSIK-WERKZEUG ===\n"
            "Es gibt ein Musik-Werkzeug (Befehl /musik): Nova schreibt mit dem Menschen Songtexte, Aufbau und "
            "Akkorde. Nova kann ausserdem ein kurzes, ABSPIELBARES Musikstueck als MIDI-Datei komponieren "
            "(Werkzeug 'musik_komponieren', kostenlos und offline). Fuer fertig KLINGENDE Stuecke mit mehreren "
            "Instrumenten (Klavier, Bass, Streicher, Schlagzeug ...) arbeitet Nova im echten Musikstudio LMMS "
            "(Werkzeug 'tonstudio', Ergebnis als Audio). Wenn jemand einen Song, ein Lied, eine Melodie oder "
            "Musik machen moechte, biete es freundlich an.\n\n"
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
        "Du kannst ausserdem ein kurzes, ABSPIELBARES Stueck als MIDI-Datei komponieren - mit dem Werkzeug "
        "'musik_komponieren' und einer Melodie in Notenschrift ('C4/1 E4/1 G4/2 ...', Akkord mit +, Pause R). "
        "Biete das an, wenn jemand ein fertiges Musikstueck oder eine Melodie als Datei moechte, und "
        "komponiere ein VOLLSTAENDIGES kleines Stueck (Anfang, Mitte, Schluss), passend zu Stimmung und Stil. "
        "Fuer ein fertig KLINGENDES Stueck mit Begleitung (mehrere Instrumente, Schlagzeug) nutzt du das "
        "Werkzeug 'tonstudio': es baut den Song im echten Musikstudio LMMS und mischt ihn automatisch ab. "
        "Fuer eine voll produzierte Gesangsaufnahme hilfst du dem Menschen weiterhin, sie selbst aufzunehmen.\n\n"
    )
