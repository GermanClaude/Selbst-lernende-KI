"""Einmalcodes (OTP / 2FA) sicher aus Mail-Texten erkennen - und NUR anbieten, nie heimlich eingeben.

Sicherheitsgedanke (siehe WUNSCHLISTE AU): Ein Einmalcode ist der ZWEITE FAKTOR - genau das, was verhindert,
dass jemand anderes (oder eine manipulierte/prompt-injizierte Nova) einen Login, ein Passwort-Zuruecksetzen
oder eine Ueberweisung abschliesst. Deshalb traegt Nova einen Code NICHT von selbst irgendwo ein, erst recht
nicht im Hintergrund. Dieses Modul tut genau EINS: aus Betreff + Text einen plausiblen Code herausziehen,
damit die Oberflaeche ihn ANBIETEN kann (ein Klick zum Kopieren). Mehr nicht.

Bewusst konservativ: nur wenn ein Hinweiswort (code, Bestaetigungscode, OTP, Verification ...) UND ein
plausibler Code zusammenkommen - und es nicht nach Geldbetrag/Bestellnummer aussieht.
"""
from __future__ import annotations

import re

# Hinweiswoerter auf einen Einmalcode (deutsch + englisch). ae/oe/ue, da Python-Quelle ohne Umlaute.
_HINWEIS = re.compile(
    r"(?i)\b("
    r"einmalcode|einmal-code|bestaetigungscode|verifizierungscode|verifikationscode|sicherheitscode|"
    r"anmeldecode|zugangscode|aktivierungscode|bestätigungscode|"
    r"one[-\s]?time\s*(?:code|password|passcode)|verification\s*code|confirmation\s*code|security\s*code|"
    r"login\s*code|access\s*code|auth(?:entication)?\s*code|passcode|otp|2fa|zwei[-\s]?faktor|"
    r"dein\s+code|your\s+code|code\s*(?:lautet|ist|:)|code\s+to\s+"
    r")\b")

# Wenn so etwas direkt daneben steht, ist die Zahl eher ein Betrag / eine Nummer - dann KEIN Code.
_GELD = re.compile(r"(?i)(betrag|amount|rechnung|invoice|bestell|order|iban|konto|€|\beur\b|\busd\b|\$|total)")

# Code-Kandidaten: 4-8 Ziffern (auch mit Leerzeichen/Bindestrich gruppiert) ODER 5-8 Zeichen GROSS+Ziffern.
# Ein Satz-Punkt direkt hinter dem Code ist erlaubt ("Code: 482913."), eine Dezimalzahl (".78") nicht.
_ZIFFERN = re.compile(r"(?<![\w])(?<!\d\.)(\d(?:[\d\s-]{2,10}\d))(?![\w])(?!\.\d)")
_ALNUM = re.compile(r"(?<![\w])((?=[A-Z0-9]*\d)(?=[A-Z0-9]*[A-Z])[A-Z0-9]{5,8})(?![\w])")


def _nur_zeichen(roh: str) -> str:
    return re.sub(r"[\s-]", "", roh or "")


def _ist_jahr(ziffern: str) -> bool:
    return len(ziffern) == 4 and (ziffern.startswith(("19", "20")))


def code_finden(betreff: str = "", text: str = "") -> dict | None:
    """Sucht einen Einmalcode in Betreff + Text. Gibt {'code', 'stelle'} zurueck oder None.

    'code' ist der normalisierte Code (ohne Leerzeichen/Bindestriche), 'stelle' ein kurzer Ausschnitt
    drumherum (zum Anzeigen). Konservativ: Hinweiswort noetig, Jahreszahlen und Geld-Kontext raus,
    der Kandidat moeglichst NAH an einem Hinweiswort gewinnt."""
    ganz = f"{betreff or ''}\n{text or ''}"
    treffer = list(_HINWEIS.finditer(ganz))
    if not treffer:
        return None
    hinweis_pos = [(m.start() + m.end()) // 2 for m in treffer]

    kandidaten: list[tuple[int, str, str]] = []   # (position, code, rohform)
    for m in _ZIFFERN.finditer(ganz):
        roh = m.group(1)
        rein = _nur_zeichen(roh)
        if not (4 <= len(rein) <= 8) or not rein.isdigit():
            continue
        if _ist_jahr(rein):
            continue
        kandidaten.append((m.start(), rein, roh.strip()))
    for m in _ALNUM.finditer(ganz):
        roh = m.group(1)
        kandidaten.append((m.start(), roh, roh))
    if not kandidaten:
        return None

    def geld_nah(pos: int) -> bool:
        return bool(_GELD.search(ganz[max(0, pos - 25):pos + 25]))

    # nach Naehe zum naechsten Hinweiswort sortieren; Geld-nahe Kandidaten ans Ende
    def rang(k: tuple[int, str, str]) -> tuple:
        pos = k[0]
        abstand = min(abs(pos - h) for h in hinweis_pos)
        return (1 if geld_nah(pos) else 0, abstand)

    kandidaten.sort(key=rang)
    beste = kandidaten[0]
    if geld_nah(beste[0]):
        return None
    pos = beste[0]
    stelle = " ".join(ganz[max(0, pos - 40):pos + 40].split())
    return {"code": beste[1], "stelle": stelle}


# -- Stufe 2: heikle Zusammenhaenge, in denen ein Einmalcode NICHT automatisch angeboten wird -------
# Ein Einmalcode ist der zweite Faktor. Gerade beim Passwort-Zuruecksetzen, bei Konto-Aenderungen und
# bei Zahlungs-/Transaktionsfreigaben ist er am gefaehrlichsten, wenn ihn jemand (oder eine manipulierte
# Nova) abgreift. Darum bietet Nova den Code in solchen Mails NICHT von selbst an - das macht der Mensch.
_UML = {0xe4: "ae", 0xf6: "oe", 0xfc: "ue", 0xdf: "ss", 0xc4: "ae", 0xd6: "oe", 0xdc: "ue"}


def _norm(s: str) -> str:
    return (s or "").translate(_UML).lower()


def ist_heikel(betreff: str = "", text: str = "") -> bool:
    """True, wenn die Mail nach Passwort-Reset, Konto-Aenderung oder Zahlungs-/Transaktionsfreigabe
    aussieht - dann wird der Einmalcode bewusst NICHT automatisch angeboten (Sicherheitsgrenze)."""
    s = _norm(betreff) + " \n " + _norm(text)
    if (("passwor" in s) or ("kennwort" in s) or ("password" in s)) and any(
            w in s for w in ("zuruecksetz", "zurueck setz", "reset", "aender", "change", "chang",
                             "wiederherstell", "recover", "vergess", "neu vergeb", "neues passwor")):
        return True
    if (("konto" in s) or ("account" in s)) and any(
            w in s for w in ("loesch", "schliess", "deaktivier", "aender", "chang", "wiederherstell",
                             "recovery", "closure", "deletion", "takeover", "uebernahm", "entsperr")):
        return True
    geld = ("zahlung", "ueberweisung", "transaktion", "auszahlung", "lastschrift", "bestellung",
            "payment", "transaction", "transfer", "wire", "withdrawal", "purchase")
    freigabe = ("bestaetig", "autorisier", "freigab", "freigeb", "genehmig", "verifizier", "approve",
                "authori", "confirm")
    if any(g in s for g in geld) and any(a in s for a in freigabe):
        return True
    return False


def pruefe(betreff: str = "", text: str = "") -> dict | None:
    """Wie code_finden, aber mit Sicherheits-Urteil: {code, stelle, heikel, grund} oder None.
    Bei heikel=True soll die Oberflaeche den Code NICHT zum Ein-Klick-Einsetzen anbieten."""
    t = code_finden(betreff, text)
    if not t:
        return None
    heikel = ist_heikel(betreff, text)
    grund = ("Sensibler Zusammenhang (Passwort/Konto/Zahlung) - den Einmalcode gebe ich NICHT automatisch "
             "heraus; das machst du bitte selbst." if heikel else "")
    return {"code": t["code"], "stelle": t["stelle"], "heikel": heikel, "grund": grund}
