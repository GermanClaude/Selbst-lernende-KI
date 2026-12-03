"""Kraftstufe: ein Schalter fuer "sparsam <-> volle Kraft".

Reine Logik ohne Seiteneffekte, damit leicht testbar und von ueberall nutzbar.

WICHTIG (Korrektur 03.12.2026): Die Kraftstufe steuert NUR das WIE - Denk-Tiefe und
Antwortlaenge - ueber einen System-Prompt-Block. Sie begrenzt NICHT die Zahl der
Werkzeugaufrufe. Es gibt kein Werkzeug-Budget mehr: Nova darf so viele Werkzeuge nutzen,
wie die Aufgabe braucht (siehe assistant/sackgasse.py fuer die einzige, zahllose Bremse -
die Sackgassen-Erkennung).

Drei Stufen:
* Sparflamme      - schnell + knapp (denkt knapp, antwortet kurz)
* Normalbetrieb   - ausgewogen (Standard, kein Zusatz)
* Volle Kraft     - sehr gruendlich + ausfuehrlich
"""
from __future__ import annotations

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

# Reihenfolge = Anzeige-Reihenfolge (sparsam -> stark). stufe_nr 1..3 fuer die kleine Skala.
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
}

_ALIASE = {
    "spar": "sparflamme", "sparsam": "sparflamme",
    "normalbetrieb": "normal", "mittel": "normal", "standard": "normal",
    "voll": "volle_kraft", "vollekraft": "volle_kraft", "vollkraft": "volle_kraft",
    "maximal": "volle_kraft",
}


def normalisiere_stufe(stufe) -> str:
    """Freundlich auf eine bekannte Stufe abbilden; unbekannt -> Standard (normal)."""
    s = str(stufe or "").strip().lower().replace(" ", "_").replace("-", "_")
    s = _ALIASE.get(s, s)
    return s if s in STUFEN else STANDARD


def label(stufe) -> str:
    return STUFEN[normalisiere_stufe(stufe)]["label"]


def stufe_nr(stufe) -> int:
    """Platz der Stufe auf der Skala: 1 (Sparflamme) .. 3 (Volle Kraft)."""
    return int(STUFEN[normalisiere_stufe(stufe)]["stufe_nr"])


def prompt_block(stufe) -> str:
    """System-Prompt-Zusatz fuer die Stufe (normal = leer)."""
    return STUFEN[normalisiere_stufe(stufe)]["prompt"]


def skala(stufe) -> dict:
    """Kleine Skala fuer die Statuszeile (nicht als Modellname): welche Stufe von 3."""
    s = normalisiere_stufe(stufe)
    return {"stufe": s, "label": label(s), "nr": stufe_nr(s), "von": len(STUFEN)}


def skala_text(stufe) -> str:
    """Dieselbe Skala als kurzer Text fuers Terminal, z.B. 'Kraft: Normalbetrieb (2/3)'."""
    s = skala(stufe)
    return f"Kraft: {s['label']} ({s['nr']}/{s['von']})"


def anzeige(benutzt: int) -> str:
    """Kleine Werkzeug-Anzeige fuer die Statuszeile - NUR ein Zaehler, keine Obergrenze mehr."""
    return f"Werkzeuge {int(benutzt)}"
