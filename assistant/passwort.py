"""Passwort-Kern: die Staerke eines Passworts einschaetzen und starke Passwoerter erzeugen.

Reine, netzfreie Logik. 'erzeugen' nutzt den kryptografisch sicheren Zufall (secrets - nicht random).
Die Staerke-Einschaetzung ist eine Heuristik (Laenge, Zeichenarten, bekannte Muster) - KEINE Garantie.
Ein erzeugtes Passwort gehoert danach in den Tresor (Werkzeug 'zugang'), nicht dauerhaft in den Chat.
"""
from __future__ import annotations

import math
import re
import secrets
import string

# Kleine Liste sehr haeufiger/geleakter Passwoerter (deutsch + englisch, Kleinschreibung).
_HAEUFIG = {
    "123456", "123456789", "12345678", "12345", "1234567", "1234567890", "password", "passwort",
    "qwertz", "qwerty", "qwertz123", "111111", "000000", "abc123", "iloveyou", "admin", "letmein",
    "welcome", "monkey", "dragon", "sonnenschein", "hallo", "hallo123", "schatz", "passwort1",
    "password1", "geheim", "master", "login", "secret", "sommer", "winter", "fussball", "arschloch",
    "ficken", "superman", "batman", "test", "test123", "willkommen", "internet", "computer", "liverpool",
}
# Folgen, die ein Passwort schwaechen (Tastaturreihen + Alphabet + Ziffern), vorwaerts & rueckwaerts.
_FOLGEN = ["abcdefghijklmnopqrstuvwxyz", "0123456789", "qwertzuiop", "asdfghjkl", "yxcvbnm",
           "qwertyuiop", "1234567890"]


def _hat_folge(s: str) -> bool:
    s = s.lower()
    for basis in _FOLGEN:
        for b in (basis, basis[::-1]):
            for i in range(len(b) - 2):
                if b[i:i + 3] in s:
                    return True
    return False


def staerke(passwort: str) -> dict:
    """Die Staerke eines Passworts grob einschaetzen.

    Rueckgabe: {stufe: 'schwach'|'mittel'|'stark'|'sehr_stark', score (0-100), bits (geschaetzte
    Entropie), gruende: [...], tipps: [...]}. Nur eine Einschaetzung, KEINE Garantie.
    """
    pw = str(passwort or "")
    laenge = len(pw)
    if laenge == 0:
        return {"stufe": "schwach", "score": 0, "bits": 0, "gruende": ["Kein Passwort angegeben."],
                "tipps": ["Nimm mindestens 12-16 Zeichen, gemischt - oder lass dir eines erzeugen."]}

    pool = 0
    klassen = 0
    if re.search(r"[a-z]", pw):
        klassen += 1
        pool += 26
    if re.search(r"[A-Z]", pw):
        klassen += 1
        pool += 26
    if re.search(r"\d", pw):
        klassen += 1
        pool += 10
    if re.search(r"[^a-zA-Z0-9]", pw):
        klassen += 1
        pool += 33
    bits = round(laenge * math.log2(pool)) if pool else 0

    gruende: list[str] = []
    tipps: list[str] = []
    strafe = 0
    low = pw.lower()
    if low in _HAEUFIG:
        gruende.append("Steht auf Listen der haeufigsten/geleakten Passwoerter.")
        strafe += 70
    elif any(h in low for h in _HAEUFIG if len(h) >= 5):
        gruende.append("Enthaelt ein sehr haeufiges Wort/Muster.")
        strafe += 25
    if laenge < 8:
        gruende.append("Sehr kurz (unter 8 Zeichen).")
        strafe += 25
        tipps.append("Laenger machen: mindestens 12-16 Zeichen.")
    elif laenge < 12:
        tipps.append("Besser 12-16 Zeichen oder mehr.")
    if klassen <= 1:
        gruende.append("Nur eine Zeichenart.")
        strafe += 15
        tipps.append("Gross- und Kleinbuchstaben, Zahlen und Sonderzeichen mischen.")
    elif klassen == 2:
        tipps.append("Mehr Vielfalt (z.B. Sonderzeichen) macht es staerker.")
    if re.search(r"(.)\1\1", pw):
        gruende.append("Zeichen wiederholen sich (z.B. 'aaaa').")
        strafe += 10
    if _hat_folge(low):
        gruende.append("Enthaelt eine Folge (abc / 123 / qwertz).")
        strafe += 10
    if re.search(r"(19|20)\d\d", pw):
        gruende.append("Enthaelt eine Jahreszahl - leicht zu raten.")
        strafe += 8

    score = max(0, min(100, round(bits / 80 * 100) - strafe))
    if score >= 80 and bits >= 60:
        stufe = "sehr_stark"
    elif score >= 60:
        stufe = "stark"
    elif score >= 35:
        stufe = "mittel"
    else:
        stufe = "schwach"
    if not gruende:
        gruende.append("Keine offensichtlichen Schwaechen gefunden.")
    if stufe in ("schwach", "mittel"):
        tipps.append("Am sichersten: ein zufaellig erzeugtes Passwort (erzeugen) und ab in den Tresor.")
    return {"stufe": stufe, "score": score, "bits": bits, "gruende": gruende, "tipps": tipps}


# Sonderzeichen ohne allzu exotische/problematische (gut tippbar, kein Leerzeichen/Anfuehrungszeichen).
_SYMBOLE = "!@#$%&*?-_=+.:/"


def erzeugen(laenge: int = 20, sonderzeichen: bool = True, zahlen: bool = True,
             grossbuchstaben: bool = True, anzahl: int = 1) -> list[str]:
    """Ein (oder mehrere) starke Passwoerter erzeugen - mit kryptografisch sicherem Zufall (secrets).
    Jede gewaehlte Zeichenart kommt garantiert mindestens einmal vor."""
    laenge = max(8, min(int(laenge or 20), 128))
    anzahl = max(1, min(int(anzahl or 1), 10))
    klassen = [string.ascii_lowercase]
    if grossbuchstaben:
        klassen.append(string.ascii_uppercase)
    if zahlen:
        klassen.append(string.digits)
    if sonderzeichen:
        klassen.append(_SYMBOLE)
    pool = "".join(klassen)

    aus: list[str] = []
    for _ in range(anzahl):
        # Mindestens ein Zeichen je gewaehlter Klasse, Rest aus dem Gesamtpool - dann mischen.
        zeichen = [secrets.choice(k) for k in klassen]
        zeichen += [secrets.choice(pool) for _ in range(laenge - len(zeichen))]
        # sicher mischen (Fisher-Yates mit secrets, nicht random.shuffle)
        for i in range(len(zeichen) - 1, 0, -1):
            j = secrets.randbelow(i + 1)
            zeichen[i], zeichen[j] = zeichen[j], zeichen[i]
        aus.append("".join(zeichen))
    return aus
