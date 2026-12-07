"""Rechnungen lesen (best effort): aus dem Text einer Rechnung die wichtigen Felder ziehen.

NUR lesen - dieses Modul zahlt NICHTS und stoesst keine Zahlung an. Es hilft dem Menschen nur, eine
Rechnung schnell zu erfassen (Betrag, faellig am, IBAN, Verwendungszweck ...); eine Ueberweisung macht
und bestaetigt der Mensch selbst (Owner-Wunsch: jede Zahlung einzeln bestaetigt, keine Auto-Zahlungen).

Reine Logik auf Text - keine Seiteneffekte, kein Netz, leicht testbar. Den Text liefert der Aufrufer
(z.B. aus einem PDF gelesen oder per Bilderkennung 'sehen' aus einem Foto).
"""
from __future__ import annotations

import re

# Zahl: deutsch 1.234,56 / 1 234,56 ; englisch 1,234.56 ; einfach 1234,56 oder 99.99
_NUM = r"\d{1,3}(?:[.\s]\d{3})+,\d{2}|\d{1,3}(?:,\d{3})+\.\d{2}|\d+,\d{2}|\d+\.\d{2}"
_CUR = r"EUR|USD|CHF|GBP|\$|" + chr(0x20ac) + "|" + chr(0xa3)   # ...|$|EUR-Zeichen|Pfund-Zeichen
_CUR_NAME = {"EUR": "EUR", chr(0x20ac): "EUR", "USD": "USD", "$": "USD", "CHF": "CHF",
             "GBP": "GBP", chr(0xa3): "GBP"}
_DATUM = r"\d{4}-\d{2}-\d{2}|\d{1,2}[./-]\d{1,2}[./-]\d{2,4}"
# Woerter, die auf den Gesamtbetrag hindeuten (ASCII; \w faengt Umlaute mit ab)
_TOTAL = r"gesamt|summe|zu zahlen|zahlbetrag|rechnungsbetrag|endbetrag|total|amount due|balance due|brutto"

_IBAN_ROH = re.compile(r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Za-z0-9]){11,30}\b")


def _zahl(roh: str):
    """'1.234,56' / '1 234,56' / '1,234.56' / '99.99' -> float mit Punkt als Dezimaltrenner."""
    s = roh.strip().replace(" ", "")
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")   # deutsch: 1.234,56
        else:
            s = s.replace(",", "")                       # englisch: 1,234.56
    elif "," in s:
        s = s.replace(".", "").replace(",", ".")         # 1234,56 / 1.234,56
    try:
        return round(float(s), 2)
    except ValueError:
        return None


def _waehrung(roh: str) -> str:
    r = (roh or "").strip().upper()
    return _CUR_NAME.get(r, r)


def _betraege(text: str) -> list:
    """Alle (Wert, Waehrung, Originaltext, Position) mit Waehrung direkt davor oder dahinter."""
    muster = re.compile(r"(?:(" + _CUR + r")\s*(" + _NUM + r"))|(?:(" + _NUM + r")\s*(" + _CUR + r"))",
                        re.IGNORECASE)
    aus = []
    for m in muster.finditer(text):
        cur, zahl = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
        wert = _zahl(zahl)
        if wert is not None:
            aus.append((wert, _waehrung(cur), m.group(0).strip(), m.start()))
    return aus


def _finde_betrag(text: str):
    betraege = _betraege(text)
    if not betraege:
        return None
    nieder = text.lower()
    total_pat = re.compile(_TOTAL, re.IGNORECASE)
    beschriftet = [(w, c, r) for (w, c, r, pos) in betraege if total_pat.search(nieder[max(0, pos - 40): pos])]
    kandidaten = beschriftet or [(w, c, r) for (w, c, r, _pos) in betraege]
    wert, cur, roh = max(kandidaten, key=lambda t: t[0])   # groesster = i.d.R. die Gesamtsumme
    return wert, cur, roh


def iban_gueltig(iban: str) -> bool:
    """Formal gueltige IBAN? (Laenge + Pruefziffer nach ISO 7064 / mod 97)."""
    iban = (iban or "").replace(" ", "").upper()
    if not (15 <= len(iban) <= 34) or not iban[:2].isalpha() or not iban[2:4].isdigit():
        return False
    zahl = ""
    for c in iban[4:] + iban[:4]:
        if c.isdigit():
            zahl += c
        elif "A" <= c <= "Z":
            zahl += str(ord(c) - 55)
        else:
            return False
    return int(zahl) % 97 == 1


def _finde_iban(text: str):
    for m in _IBAN_ROH.finditer(text):
        kompakt = m.group(0).replace(" ", "").upper()
        if iban_gueltig(kompakt):
            return kompakt
    return None


def _nach_label(text: str, label: str, wert_pat: str, fenster: int = 40):
    """Den ersten Wert (wert_pat) suchen, der KURZ (bis 'fenster' Zeichen) nach einem Label kommt."""
    for lm in re.finditer(label, text, re.IGNORECASE):
        wm = re.search(wert_pat, text[lm.end(): lm.end() + fenster])
        if wm:
            return wm.group(0).strip(" :\t")
    return None


def _zeile_nach_label(text: str, label: str):
    for lm in re.finditer(label, text, re.IGNORECASE):
        zeilen = text[lm.end():].splitlines()
        zeile = (zeilen[0] if zeilen else "").lstrip(" :\t-").strip()
        if zeile:
            return zeile[:120]
    return None


def lesen(text: str) -> dict:
    """Die wichtigen Felder einer Rechnung aus ihrem Text ziehen (fehlt eins -> None)."""
    text = text or ""
    daten = {"betrag": None, "waehrung": None, "betrag_text": None, "faellig_am": None,
             "rechnungsdatum": None, "rechnungsnummer": None, "iban": None, "bic": None,
             "verwendungszweck": None, "glaeubiger_id": None}
    b = _finde_betrag(text)
    if b:
        daten["betrag"], daten["waehrung"], daten["betrag_text"] = b
    daten["iban"] = _finde_iban(text)
    daten["bic"] = _nach_label(text, r"\bBIC\b|\bSWIFT\b", r"[A-Z]{6}[A-Z0-9]{2}(?:[A-Z0-9]{3})?")
    daten["faellig_am"] = _nach_label(text, r"f\w*llig|zahlbar|due date|zu zahlen bis|payable", _DATUM)
    daten["rechnungsdatum"] = _nach_label(text, r"rechnungsdatum|invoice date|belegdatum", _DATUM)
    daten["rechnungsnummer"] = _nach_label(
        text, r"rechnungs?-?\s*(?:nummer|nr)\.?|invoice\s*(?:no|number)\.?|re-?nr\.?",
        r"[A-Za-z0-9][A-Za-z0-9./-]{1,30}")
    daten["glaeubiger_id"] = _nach_label(
        text, r"gl\w*ubiger-?\s*id|creditor\s*id|mandatsref\w*", r"[A-Za-z0-9][A-Za-z0-9./-]{3,40}")
    daten["verwendungszweck"] = _zeile_nach_label(
        text, r"verwendungszweck|betreff|payment reference|reference")
    return daten


def zusammenfassung(daten: dict) -> str:
    """Lesbare Kurzfassung - mit deutlichem Hinweis, dass NICHTS automatisch gezahlt wird."""
    z = []
    if daten.get("betrag") is not None:
        z.append(f"Betrag: {daten['betrag']:.2f} {daten.get('waehrung') or ''}".strip())
    else:
        z.append("Betrag: nicht gefunden")
    for feld, titel in (("faellig_am", "Faellig am"), ("rechnungsnummer", "Rechnungsnummer"),
                        ("rechnungsdatum", "Rechnungsdatum"), ("iban", "IBAN"), ("bic", "BIC"),
                        ("glaeubiger_id", "Glaeubiger-ID"), ("verwendungszweck", "Verwendungszweck")):
        if daten.get(feld):
            z.append(f"{titel}: {daten[feld]}")
    z.append("")
    z.append("Hinweis: nur gelesen - ich zahle NICHTS automatisch. Eine Ueberweisung machst und "
             "bestaetigst du selbst.")
    return "\n".join(z)


# -- Bruecke zum Zeitplan: an die Faelligkeit erinnern (nur Vorschlag - zahlt nichts) ---------------
def _datum_teile(s: str) -> tuple[int, int, int] | None:
    """Ein erkanntes Datum ('2026-12-20' oder '20.12.2026' / '20/12/26') -> (jahr, monat, tag) oder
    None, wenn es keins oder ein unmoegliches ist (z.B. 31.02.)."""
    from datetime import date

    s = (s or "").strip()
    m = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})$", s)
    if m:
        jahr, monat, tag = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        m = re.match(r"(\d{1,2})[./-](\d{1,2})[./-](\d{2,4})$", s)
        if not m:
            return None
        tag, monat, jahr = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if jahr < 100:
            jahr += 2000
    try:
        date(jahr, monat, tag)   # echte Gueltigkeit pruefen
    except ValueError:
        return None
    return (jahr, monat, tag)


def _uhrzeit_teile(uhrzeit: str) -> tuple[int, int]:
    """'09:00' / '9' / '8.30' -> (stunde, minute); unbrauchbar -> 09:00."""
    m = re.match(r"\s*(\d{1,2})(?:[:.](\d{2}))?\s*$", uhrzeit or "")
    if not m:
        return (9, 0)
    return (min(23, int(m.group(1))), min(59, int(m.group(2) or 0)))


def erinnerung_vorschlag(daten: dict, *, tage_vorher: int = 0, uhrzeit: str = "09:00") -> dict | None:
    """Aus gelesenen Rechnungs-Daten einen Erinnerungs-Vorschlag bauen: {wann, auftrag, faellig_am}
    oder None, wenn kein (gueltiges) Faelligkeitsdatum erkannt wurde.

    'wann' ist ein ISO-String 'YYYY-MM-DD HH:MM', den zeitplan.zeit_verstehen versteht; 'tage_vorher'
    (>=0) erinnert ein paar Tage VOR der Faelligkeit. Baut NUR den Vorschlag - legt nichts an und
    zahlt nichts (das Anlegen bestaetigt der Mensch, die Ueberweisung macht er ohnehin selbst)."""
    from datetime import date, timedelta

    teile = _datum_teile((daten or {}).get("faellig_am") or "")
    if not teile:
        return None
    try:
        tage_vorher = max(0, int(tage_vorher))
    except (TypeError, ValueError):
        tage_vorher = 0
    hh, mm = _uhrzeit_teile(uhrzeit)
    tag = date(teile[0], teile[1], teile[2]) - timedelta(days=tage_vorher)
    wann = f"{tag.isoformat()} {hh:02d}:{mm:02d}"

    stuecke: list[str] = []
    if (daten or {}).get("betrag") is not None:
        stuecke.append(f"{daten['betrag']:.2f} {daten.get('waehrung') or ''}".strip())
    if (daten or {}).get("rechnungsnummer"):
        stuecke.append("Rechnung " + str(daten["rechnungsnummer"]))
    if (daten or {}).get("verwendungszweck"):
        stuecke.append("Verwendungszweck: " + str(daten["verwendungszweck"])[:60])
    kern = "; ".join(stuecke) or "eine Rechnung"
    faellig_am = f"{teile[2]:02d}.{teile[1]:02d}.{teile[0]}"
    auftrag = (f"Erinnere deinen Menschen: {kern} ist am {faellig_am} faellig. Die Ueberweisung macht "
               "und bestaetigt er selbst - zahle NICHTS automatisch.")
    return {"wann": wann, "auftrag": auftrag, "faellig_am": daten.get("faellig_am")}
