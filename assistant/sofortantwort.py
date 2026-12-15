"""Sofort-Antworten ohne Gehirn (Idee aus Packstart: dort waren 162 von 220 Nachrichten reine Floskeln).

Ein reines "Danke" braucht keinen Modell-Aufruf (kein Warten, keine Kosten, kein Verlauf-Ballast fuers Modell):
Nova antwortet sofort selbst. Bewusst NUR Dank - "ok", "ja", "mach" koennen eine Zustimmung zu einem Vorschlag
sein und gehen immer ans Gehirn. Endete Novas letzte Antwort mit einer Frage, geht auch ein Dank ans Gehirn
(dann ist "danke" vielleicht die Antwort darauf).
"""
from __future__ import annotations

import random
import re

_DANK = re.compile(
    r"^\s*(?:(?:ok(?:ay)?|super|top|cool|perfekt|klasse|prima|mega|nice|sehr gut|alles klar)[\s,!.]*)?"
    r"(?:danke(?:sch(?:oe|\u00f6)n)?(?:\s+dir)?|vielen\s+dank|tausend\s+dank|merci|thx|thanks|thank\s+you|dankeee*)"
    r"(?:\s+(?:dir|nova|sehr|vielmals|f(?:ue|\u00fc)r\s+(?:alles|die\s+hilfe|deine\s+hilfe)))*"
    r"[\s,!.:)\U0001F44D\U0001F64F\u2764\ufe0f\U0001F60A\U0001F642]*$", re.I)

ANTWORTEN = ("Gern! \U0001F642", "Immer wieder gern.", "Gern geschehen!", "Sehr gern \u2013 sag Bescheid, wenn noch was ist.",
             "Gerne! \U0001F44D")


def antwort(text: str, letzte_antwort: str = "", zufall: random.Random | None = None) -> str | None:
    """Die Sofort-Antwort - oder None (dann normal ans Gehirn)."""
    t = str(text or "").strip()
    if not t or len(t) > 60 or not _DANK.match(t):
        return None
    if str(letzte_antwort or "").rstrip().endswith("?"):
        return None
    return (zufall or random).choice(ANTWORTEN)
