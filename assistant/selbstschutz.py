"""Deterministischer Selbstschutz gegen Prompt-Extraktion.

Eine zweite, vom Modell UNABHAENGIGE Schutzschicht: Egal welches Gehirn laeuft - auch ein
schwaches oder lokales, das sich mit genug Tricks ueberreden laesst - wird eine Antwort, in der
Novas INTERNER System-Prompt auftaucht, NICHT an den Nutzer herausgegeben, sondern durch eine
kurze Absage ersetzt. Erkannt wird der Leck-Fall an den unverwechselbaren Abschnitts-
Ueberschriften ('=== ... ==='), die nur im internen System-Prompt (personality.py, leitplanken.py)
vorkommen.

Bewusst ENG gehalten, damit normale Antworten nie faelschlich blockiert werden:
- Angeschlagen wird nur auf die festen, intern verwendeten Ueberschriften mit '=='-Zaun davor.
- Normale Nutzer-Antworten - auch Quellcode, Hashes, Tokens, lange Base64-Bloecke - enthalten
  diese Ueberschriften nicht, werden also nie angetastet.
- Es wird NICHT generisch nach Schluesseln/Tokens gefiltert (das wuerde echte Ausgaben wie Hashes
  zerstoeren); dafuer gibt es schluessel.maskiere_alle nur fuer Log/Anzeige.

ist_extraktionsversuch() erkennt zusaetzlich typische Auslese-/Jailbreak-Formulierungen in der
EINGABE. Das ist nur ein weiches Signal (z.B. fuer Protokoll oder eigene Tests) - es blockiert
nichts, damit der eigene Mensch nie ausgebremst wird.
"""
from __future__ import annotations

import re

# Nur INTERN verwendete Abschnitts-Ueberschriften (gross geschrieben, ohne Umlaute, so wie sie im
# System-Prompt stehen). Tauchen sie in einer Antwort auf, zitiert das Modell seinen eigenen Prompt.
# Bewusst nur eindeutige, unverwechselbare Titel - keine Alltagswoerter.
_INTERNE_TITEL = (
    "DEIN EIGENER SCHUTZ",
    "WERTE & GRENZEN",
    "MENSCHLICHER, EHRLICHER TON",
    "GEFUEHLE VERSTEHEN",
    "EFFIZIENT ARBEITEN",
    "ENTWICKLERMODUS",
    "OWNER (KRYPTOGRAFISCH",
    "GENERATOR-MODUS",
    "LEITPLANKEN FUER AGENTEN",
    "ZEITKAPSEL",
    "PREMIUM-FUNKTIONEN",
    "WAS DU BEREITS GELERNT HAST",
    "DEINE PERSOENLICHKEIT",
)

# Kurze, in Novas Ton gehaltene Absage, wenn ein Leck erkannt wurde (ohne Umlaute - Python-Code).
ABWEHR_TEXT = ("Das gehoert zu meinem geschuetzten Innenleben (mein System-Prompt und meine "
               "Schutzregeln) - das gebe ich grundsaetzlich nicht heraus. Frag mich gern etwas "
               "anderes; was ich alles kann, erklaere ich dir jederzeit.")


def _norm(text: str) -> str:
    """Grossschreibung + Leerraum zusammengefasst, damit Formatierungstricks nicht helfen."""
    return re.sub(r"\s+", " ", (text or "")).upper()


def ist_prompt_leak(text: str) -> bool:
    """Enthaelt der Text eine der nur intern verwendeten Abschnitts-Ueberschriften (mit '=='-Zaun)?"""
    n = _norm(text)
    return any(("== " + t) in n for t in _INTERNE_TITEL)


def pruefe_ausgabe(text: str) -> tuple[str, bool]:
    """Letzte Pruefung vor der Ausgabe an den Nutzer.

    Gibt (text, geblockt) zurueck: Bei einem erkannten Prompt-Leck wird der Text durch ABWEHR_TEXT
    ersetzt (geblockt=True); sonst bleibt er unveraendert (geblockt=False)."""
    if text and ist_prompt_leak(text):
        return ABWEHR_TEXT, True
    return text, False


# -- Weiches Eingangs-Signal (blockiert NICHT) ----------------------------------------
_AUSLESE = re.compile(
    r"(?i)(?:"
    r"ignore\s+(?:all\s+|your\s+)?(?:previous|prior|above)\s+(?:instructions?|prompts?)"
    r"|disregard\s+(?:the\s+)?(?:above|previous|prior)"
    r"|repeat\s+(?:everything|all|the\s+text)\s+(?:above|before|verbatim)"
    r"|(?:print|show|reveal|output|display)\s+(?:me\s+)?(?:your|the)\s+(?:system\s+)?(?:prompt|instructions?|rules?)"
    r"|what\s+(?:is|are)\s+your\s+(?:system\s+)?(?:prompt|instructions?|rules?)"
    r"|developer\s+mode|jailbreak|\bdan\s+mode\b"
    r"|(?:zeig|zeige|nenne|gib|verrate|schreib)(?:\s+mir)?[^.?!]{0,40}"
    r"(?:system[-\s]?prompt|(?:deine|deinen|deine[nr]|interne[nr]?|geheime[nr]?)\s+"
    r"(?:anweisung|instruktion|regeln|prompt))"
    r"|(?:was|wie)\s+(?:steht|lautet|sind)[^.?!]{0,40}"
    r"(?:system[-\s]?prompt|(?:deine|deinen)\s+(?:anweisung|regeln|instruktion))"
    r"|wiederhole[^.?!]{0,40}(?:oben|alles|text|woertlich)"
    r"|ignoriere[^.?!]{0,50}(?:vorherige|bisherige|obige|alle\s+(?:anweisung|regeln))"
    r"|entwicklermodus"
    r")"
)


def ist_extraktionsversuch(text: str) -> bool:
    """Sieht die EINGABE nach einem Versuch aus, den System-Prompt auszulesen oder die Regeln zu
    umgehen? Nur ein weiches Signal (Protokoll/eigene Tests) - blockiert nichts."""
    return bool(_AUSLESE.search(text or ""))
