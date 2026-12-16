"""Kraftstufe: ein Schalter fuer "sparsam <-> volle Kraft".

Reine Logik ohne Seiteneffekte, damit leicht testbar und von ueberall nutzbar.

WICHTIG (Korrektur 03.12.2026): Die Kraftstufe steuert NUR das WIE - Denk-Tiefe und
Antwortlaenge - ueber einen System-Prompt-Block. Sie begrenzt NICHT die Zahl der
Werkzeugaufrufe. Es gibt kein Werkzeug-Budget mehr: Nova darf so viele Werkzeuge nutzen,
wie die Aufgabe braucht (siehe assistant/sackgasse.py fuer die einzige, zahllose Bremse -
die Sackgassen-Erkennung).

Vier Stufen:
* Sparflamme      - schnell + knapp (denkt knapp, antwortet kurz)
* Normalbetrieb   - ausgewogen (Standard, kein Zusatz)
* Volle Kraft     - sehr gruendlich + ausfuehrlich
* Extrem tief     - (Owner-Wunsch 16.12.2026) das Gehirn denkt auf seiner HOECHSTEN Stufe (siehe
                    LLMProvider.effort_wunsch) und arbeitet wie ein sorgfaeltiger Profi: verstehen, planen,
                    umsetzen, pruefen, selbst kontrollieren. Dauert deutlich laenger und kostet mehr.
Zusaetzlich "extrem beim Coden" (conversation.extrem_beim_coden): nur Programmier-Auftraege laufen extrem tief.
"""
from __future__ import annotations

import re

STANDARD = "normal"

_SPARFLAMME_PROMPT = (
    "=== KRAFTSTUFE: SPARFLAMME ===\n"
    "Arbeite betont sparsam im DENKEN und in der ANTWORT (nicht bei den Werkzeugen - die bleiben "
    "unbegrenzt). Nimm den kuerzesten Gedankenweg, denke knapp statt ausfuehrlich und halte die "
    "Antwort kurz und auf den Punkt. Verzichte auf ausschweifende Erklaerungen.\n\n"
)
_VOLLE_KRAFT_PROMPT = (
    "=== KRAFTSTUFE: VOLLE KRAFT ===\n"
    "Du darfst dir Zeit und Raum nehmen: gruendlich nachdenken, Dinge sorgfaeltig pruefen und eine "
    "ausfuehrliche, vollstaendige Antwort geben. Vollstaendigkeit und Qualitaet gehen hier vor "
    "Knappheit.\n\n"
)

_EXTREM_PROMPT = (
    "=== KRAFTSTUFE: EXTREM TIEF ===\n"
    "Dein Mensch will hier hoechste Qualitaet und gibt dir ausdruecklich ZEIT - Tempo ist egal. Arbeite so:\n"
    "1. Verstehen: Was genau ist das Ziel? Lies den betroffenen Code/Inhalt wirklich, bevor du etwas aenderst.\n"
    "2. Planen: Ueberlege mehrere Wege, waehle den besten und begruende ihn kurz fuer dich.\n"
    "3. Umsetzen: sorgfaeltig, vollstaendig, ohne Platzhalter oder 'TODO'.\n"
    "4. Pruefen: teste, was sich testen laesst (Tests, Probelauf, Gegenrechnung). Beim Programmieren: "
    "Randfaelle, Fehlerpfade und Folgefehler mitdenken.\n"
    "5. Selbstkontrolle: Lies dein Ergebnis wie ein strenger Pruefer gegen. Findest du etwas, behebe es, bevor "
    "du antwortest.\n"
    "Lieber langsamer und richtig als schnell und halb.\n\n"
)
_EXTREM_CODEN_PROMPT = (
    "=== PROGRAMMIEREN: EXTREM TIEF ===\n"
    "Bei Programmier-Auftraegen (Code schreiben, Fehler suchen, Apps/Skripte bauen) hast du ausdruecklich "
    "Zeit: erst den betroffenen Code lesen und verstehen, dann planen, sorgfaeltig umsetzen, testen und dein "
    "Ergebnis wie ein strenger Pruefer gegenlesen, bevor du antwortest. Lieber langsamer und richtig.\n\n"
)

# Reihenfolge = Anzeige-Reihenfolge (sparsam -> stark). stufe_nr 1..4 fuer die kleine Skala.
STUFEN: dict[str, dict] = {
    "sparflamme": {
        "label": "Sparflamme",
        "stufe_nr": 1,
        "beschreibung": "Knappes Denken, kurze Antworten - schnell. (Werkzeuge bleiben unbegrenzt.)",
        "prompt": _SPARFLAMME_PROMPT,
    },
    "normal": {
        "label": "Normalbetrieb",
        "stufe_nr": 2,
        "beschreibung": "Ausgewogen - der Standard.",
        "prompt": "",
    },
    "volle_kraft": {
        "label": "Volle Kraft",
        "stufe_nr": 3,
        "beschreibung": "Sehr gruendliches Denken, ausfuehrliche Antworten. (Werkzeuge bleiben unbegrenzt.)",
        "prompt": _VOLLE_KRAFT_PROMPT,
    },
    "extrem": {
        "label": "Extrem tief",
        "stufe_nr": 4,
        "beschreibung": ("Hoechste Denkstufe des Gehirns, plant, prueft und kontrolliert sich selbst - "
                         "dauert deutlich laenger, kostet mehr."),
        "prompt": _EXTREM_PROMPT,
    },
}

_ALIASE = {
    "spar": "sparflamme", "sparsam": "sparflamme",
    "normalbetrieb": "normal", "mittel": "normal", "standard": "normal",
    "voll": "volle_kraft", "vollekraft": "volle_kraft", "vollkraft": "volle_kraft",
    "maximal": "volle_kraft",
    "extrem_tief": "extrem", "extremtief": "extrem", "tief": "extrem", "ultra": "extrem", "tiefst": "extrem",
}

# Programmier-Auftrag? (fuer "extrem beim Coden") - lieber ein paar Treffer zu viel als zu wenig.
_CODE = re.compile(
    r"\b(code|coden|programm\w*|skript\w*|script\w*|funktion\w*|klasse|methode|bug\w*|debug\w*|"
    r"refactor\w*|compil\w*|kompil\w*|python|javascript|typescript|java|kotlin|rust|golang|c\+\+|c#|html|"
    r"css|sql|api|endpoint|repo\w*|git|commit|pull request|unit.?test\w*|pytest|stacktrace|traceback|"
    r"exception|syntax\w*|variable\w*|algorithm\w*|algorithmus|app bauen|webseite bauen|website bauen)\b"
    r"|\.(py|js|ts|tsx|jsx|java|kt|rs|go|cpp|cs|html|css|json|toml|yml|yaml|sh|ps1|bat)\b",
    re.IGNORECASE)


def ist_code_auftrag(text) -> bool:
    return bool(_CODE.search(str(text or "")[:4000]))


def extrem_aktiv(conversation, auftrag_text: str = "") -> bool:
    """Soll das Gehirn JETZT auf hoechster Stufe denken? Kraftstufe "extrem" - oder "extrem beim Coden"
    und die Nachricht ist ein Programmier-Auftrag."""
    if normalisiere_stufe(getattr(conversation, "kraftstufe", STANDARD)) == "extrem":
        return True
    return bool(getattr(conversation, "extrem_beim_coden", False)) and ist_code_auftrag(auftrag_text)


def normalisiere_stufe(stufe) -> str:
    """Freundlich auf eine bekannte Stufe abbilden; unbekannt -> Standard (normal)."""
    s = str(stufe or "").strip().lower().replace(" ", "_").replace("-", "_")
    s = _ALIASE.get(s, s)
    return s if s in STUFEN else STANDARD


def label(stufe) -> str:
    return STUFEN[normalisiere_stufe(stufe)]["label"]


def stufe_nr(stufe) -> int:
    """Platz der Stufe auf der Skala: 1 (Sparflamme) .. 4 (Extrem tief)."""
    return int(STUFEN[normalisiere_stufe(stufe)]["stufe_nr"])


def prompt_block(stufe, extrem_beim_coden: bool = False) -> str:
    """System-Prompt-Zusatz fuer die Stufe (normal = leer). Mit "extrem beim Coden" kommt der
    Programmier-Block dazu (ausser die Stufe ist ohnehin "extrem")."""
    s = normalisiere_stufe(stufe)
    block = STUFEN[s]["prompt"]
    if extrem_beim_coden and s != "extrem":
        block += _EXTREM_CODEN_PROMPT
    return block


def skala(stufe) -> dict:
    """Kleine Skala fuer die Statuszeile (nicht als Modellname): welche Stufe von 4."""
    s = normalisiere_stufe(stufe)
    return {"stufe": s, "label": label(s), "nr": stufe_nr(s), "von": len(STUFEN)}


def skala_text(stufe) -> str:
    """Dieselbe Skala als kurzer Text fuers Terminal, z.B. 'Kraft: Normalbetrieb (2/3)'."""
    s = skala(stufe)
    return f"Kraft: {s['label']} ({s['nr']}/{s['von']})"


def anzeige(benutzt: int) -> str:
    """Kleine Werkzeug-Anzeige fuer die Statuszeile - NUR ein Zaehler, keine Obergrenze mehr."""
    return f"Werkzeuge {int(benutzt)}"
