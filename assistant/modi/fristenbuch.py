"""Themen-Modus Fristenbuch: Fristen und Termine mit eigenem Rechenkern.

Der Rechenkern hier ist absichtlich streng und ohne Modell:
- Tage und Werktage bis zu einem Termin
- Ampel (<3 rot, <14 gelb, sonst gruen)
- Fristarten mit gesetzlicher/ueblicher Laenge (Widerspruch 1 Monat, Zahlung 14 Tage ...)
- Monats-Addition mit Klemmung (31.01. + 1 Monat = 28./29.02.)
- Verschiebung nach § 193 BGB, wenn der Fristablauf auf Sa/So faellt
- Jahresuebersicht und Kalenderdatei (.ics)

Keine Rechtsberatung: die Fristarten sind uebliche Werte, die der Mensch prueft.
"""
from __future__ import annotations

import datetime as _dt
from decimal import Decimal, ROUND_HALF_UP

from .basis import Modus, _zahlenwert

# Uebliche Fristlaengen. einheit: tage | wochen | monate | jahre
FRISTARTEN: dict[str, dict] = {
    "widerspruch":   {"label": "Widerspruch", "anzahl": 1, "einheit": "monate",
                      "hinweis": "Widerspruchsfrist meist ein Monat ab Zugang des Bescheids."},
    "einspruch":     {"label": "Einspruch (Steuer)", "anzahl": 1, "einheit": "monate",
                      "hinweis": "Einspruchsfrist in der Regel ein Monat ab Bekanntgabe."},
    "zahlung":       {"label": "Zahlung", "anzahl": 14, "einheit": "tage",
                      "hinweis": "Zahlungsziel oft 14 Tage; steht auf der Rechnung - diese gilt."},
    "mahnung":       {"label": "Mahnung / Nachfrist", "anzahl": 10, "einheit": "tage",
                      "hinweis": "Nachfrist ueblich 10 bis 14 Tage."},
    "kuendigung":    {"label": "Kuendigung", "anzahl": 4, "einheit": "wochen",
                      "hinweis": "Kuendigungsfrist haengt vom Vertrag ab (Miete: drei Monate)."},
    "abo":           {"label": "Abo-Kuendigung", "anzahl": 4, "einheit": "wochen",
                      "hinweis": "Viele Abos verlaengern sich automatisch - Frist im Vertrag pruefen."},
    "steuer":        {"label": "Steuerabgabe", "anzahl": 0, "einheit": "tage",
                      "hinweis": "Steuertermine stehen im Bescheid oder beim Steuerberater."},
    "verjaehrung":   {"label": "Verjaehrung", "anzahl": 3, "einheit": "jahre",
                      "hinweis": "Regelverjaehrung drei Jahre, Ende des Jahres."},
    "eigene":        {"label": "Eigene Frist", "anzahl": 0, "einheit": "tage",
                      "hinweis": "Frei gesetzte Frist."},
}

AMPEL_ROT = 3      # weniger als 3 Tage
AMPEL_GELB = 14    # weniger als 14 Tage


# ------------------------------------------------------------------ Datum lesen

def datum_lesen(wert, heute=None) -> _dt.date:
    """Nimmt date/datetime, 'heute', 'morgen', '24.12.2026', '2026-12-24' oder '24.12.'."""
    if isinstance(wert, _dt.datetime):
        return wert.date()
    if isinstance(wert, _dt.date):
        return wert
    basis = heute if isinstance(heute, _dt.date) else _dt.date.today()
    s = str(wert or "").strip().lower()
    if s in {"heute", "today"}:
        return basis
    if s in {"morgen", "tomorrow"}:
        return basis + _dt.timedelta(days=1)
    if s in {"gestern", "yesterday"}:
        return basis - _dt.timedelta(days=1)
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d.%m.%y", "%d/%m/%Y"):
        try:
            return _dt.datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    if s.count(".") == 2 and s.endswith("."):        # "24.12." -> Jahr des Bezugstags
        try:
            teil = _dt.datetime.strptime(f"{s}{basis.year}", "%d.%m.%Y")
            return teil.date()
        except ValueError:
            pass
    raise ValueError(f"Datum '{wert}' nicht verstanden (erwartet z.B. 24.12.2026 oder 2026-12-24)")


def monate_addieren(datum: _dt.date, monate: int) -> _dt.date:
    """Monate draufrechnen und auf den Monatsletzten klemmen (31.01. + 1 Monat = 28./29.02.)."""
    gesamt = datum.month - 1 + int(monate)
    jahr = datum.year + gesamt // 12
    monat = gesamt % 12 + 1
    tag = min(datum.day, _tage_im_monat(jahr, monat))
    return _dt.date(jahr, monat, tag)


def _tage_im_monat(jahr: int, monat: int) -> int:
    if monat == 12:
        return 31
    return (_dt.date(jahr, monat + 1, 1) - _dt.timedelta(days=1)).day


def frist_ende(start, art: str = "eigene", anzahl=None, einheit=None, verschieben: bool = True) -> _dt.date:
    """Fristablauf berechnen. ``verschieben`` schiebt Sa/So auf den naechsten Montag (§ 193 BGB)."""
    beginn = datum_lesen(start)
    if anzahl is None or einheit is None:
        regel = FRISTARTEN.get(str(art or "eigene").lower()) or FRISTARTEN["eigene"]
        anzahl = regel["anzahl"] if anzahl is None else anzahl
        einheit = regel["einheit"] if einheit is None else einheit
    einheit = str(einheit or "tage").lower()
    n = int(anzahl or 0)
    if einheit in {"monate", "monat", "m"}:
        ende = monate_addieren(beginn, n)
    elif einheit in {"jahre", "jahr", "j"}:
        ende = monate_addieren(beginn, 12 * n)
    elif einheit in {"wochen", "woche", "w"}:
        ende = beginn + _dt.timedelta(days=7 * n)
    else:
        ende = beginn + _dt.timedelta(days=n)
    if verschieben:
        while ende.weekday() >= 5:                    # Sa=5, So=6
            ende += _dt.timedelta(days=1)
    return ende


# ------------------------------------------------------------------ Rechnen

def tage_bis(datum, heute=None) -> int:
    """Kalendertage bis zum Termin (negativ = vorbei, 0 = heute)."""
    return (datum_lesen(datum, heute) - datum_lesen(heute or "heute", heute)).days


def werktage_bis(datum, heute=None) -> int:
    """Werktage (Mo-Fr) bis zum Termin - ohne Feiertage, die kennt der Rechner nicht."""
    ziel = datum_lesen(datum, heute)
    start = datum_lesen(heute or "heute", heute)
    if ziel <= start:
        return 0
    tage, lauf = 0, start
    while lauf < ziel:
        lauf += _dt.timedelta(days=1)
        if lauf.weekday() < 5:
            tage += 1
    return tage


def ampel(tage: int) -> str:
    """rot unter 3 Tagen, gelb unter 14, sonst gruen."""
    if tage < AMPEL_ROT:
        return "rot"
    if tage < AMPEL_GELB:
        return "gelb"
    return "gruen"


def vorwarnungen(frist, tage_vorher=(14, 3)) -> list:
    """Die Tage, an denen erinnert werden soll (Vergangenheit faellt raus)."""
    ziel = datum_lesen(frist)
    return [ziel - _dt.timedelta(days=int(t)) for t in tage_vorher]


def betrag_deutsch(wert) -> str:
    """Betrag als '1.234,56 EUR' - gerundet auf den Cent, nie geschaetzt."""
    d = Decimal(str(wert)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    ganz, rest = f"{d:,.2f}".split(".")
    return f"{ganz.replace(',', '.')},{rest} EUR"


def jahresuebersicht(posten, jahr=None, heute=None) -> list:
    """Fristen eines Jahres, nach Datum sortiert, mit Tagen und Ampel."""
    heute_d = datum_lesen(heute or "heute")
    ziel_jahr = int(jahr) if jahr else heute_d.year
    zeilen = []
    for p in posten or []:
        try:
            faellig = datum_lesen(p.get("faellig"))
        except (ValueError, TypeError):
            continue
        if faellig.year != ziel_jahr:
            continue
        tage = (faellig - heute_d).days
        zeilen.append({"titel": str(p.get("titel") or p.get("art") or "Frist"),
                       "faellig": faellig.isoformat(),
                       "tage": tage, "ampel": ampel(tage),
                       "betrag": p.get("betrag") or "",
                       "empfaenger": p.get("empfaenger") or ""})
    zeilen.sort(key=lambda z: z["faellig"])
    return zeilen


def naechste(posten, heute=None) -> dict | None:
    """Die naechste anstehende Frist (auch heute) oder None."""
    heute_d = datum_lesen(heute or "heute")
    offen = []
    for p in posten or []:
        if str(p.get("erledigt") or "").lower() in {"ja", "true", "1"}:
            continue
        try:
            faellig = datum_lesen(p.get("faellig"))
        except (ValueError, TypeError):
            continue
        offen.append((faellig, p))
    offen.sort(key=lambda x: x[0])
    for faellig, p in offen:
        tage = (faellig - heute_d).days
        return {"titel": str(p.get("titel") or p.get("art") or "Frist"),
                "faellig": faellig.isoformat(), "tage": tage, "ampel": ampel(tage)}
    return None


def unterlagen_luecken(posten) -> list:
    """Je Frist die noch fehlenden Unterlagen (alles, was nicht als vorhanden markiert ist)."""
    luecken = []
    for p in posten or []:
        unterlagen = p.get("unterlagen") or []
        if not isinstance(unterlagen, list):
            continue
        fehlt = [str(w.get("was") if isinstance(w, dict) else w)
                 for w in unterlagen
                 if not (isinstance(w, dict) and str(w.get("da")).lower() in {"ja", "true", "1"})]
        if fehlt:
            luecken.append({"titel": str(p.get("titel") or p.get("art") or "Frist"), "fehlt": fehlt})
    return luecken


# ------------------------------------------------------------------ Ausgabe

def _ics_datum(datum: _dt.date) -> str:
    return datum.strftime("%Y%m%d")


def ics(posten, kalender: str = "Fristenbuch", heute=None) -> str:
    """Kalenderdatei (.ics) mit einer Ganztages-Erinnerung je Frist - 14 und 3 Tage vorher."""
    heute_d = datum_lesen(heute or "heute")
    zeilen = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Nova//Fristenbuch//DE",
              "CALSCALE:GREGORIAN", f"X-WR-CALNAME:{kalender}"]
    stamp = _dt.datetime.now().strftime("%Y%m%dT%H%M%S")
    nummer = 0
    for p in posten or []:
        try:
            faellig = datum_lesen(p.get("faellig"))
        except (ValueError, TypeError):
            continue
        nummer += 1
        titel = str(p.get("titel") or p.get("art") or "Frist").replace("\n", " ")
        rest = (faellig - heute_d).days
        zeilen += ["BEGIN:VEVENT",
                   f"UID:nova-frist-{nummer}-{_ics_datum(faellig)}@nova",
                   f"DTSTAMP:{stamp}Z",
                   f"DTSTART;VALUE=DATE:{_ics_datum(faellig)}",
                   f"SUMMARY:{titel} (noch {rest} Tage)",
                   "DESCRIPTION:Frist aus dem Fristenbuch von Nova."]
        for tage_vor in (14, 3):
            if rest > tage_vor:
                zeilen += ["BEGIN:VALARM", "ACTION:DISPLAY",
                           f"TRIGGER:-P{tage_vor}D", f"DESCRIPTION:{titel} in {tage_vor} Tagen",
                           "END:VALARM"]
        zeilen.append("END:VEVENT")
    zeilen.append("END:VCALENDAR")
    return "\r\n".join(zeilen) + "\r\n"


def checkliste(posten, heute=None) -> str:
    """Unterlagen-Checkliste als Text zum Ausdrucken (Kontrollkaestchen)."""
    heute_d = datum_lesen(heute or "heute")
    zeilen = ["UNTERLAGEN-CHECKLISTE", ""]
    for p in posten or []:
        try:
            faellig = datum_lesen(p.get("faellig"))
        except (ValueError, TypeError):
            continue
        rest = (faellig - heute_d).days
        kopf = f"Frist: {p.get('titel') or p.get('art') or 'Frist'} - {faellig:%d.%m.%Y} (noch {rest} Tage)"
        zeilen.append(kopf)
        if p.get("betrag"):
            try:
                zeilen.append(f"  Betrag: {betrag_deutsch(_zahlenwert(p['betrag']))}")
            except ValueError:
                zeilen.append(f"  Betrag: {p['betrag']}")
        if p.get("empfaenger"):
            zeilen.append(f"  Empfaenger: {p['empfaenger']}")
        unterlagen = p.get("unterlagen") or []
        for w in unterlagen if isinstance(unterlagen, list) else []:
            was = w.get("was") if isinstance(w, dict) else w
            da = isinstance(w, dict) and str(w.get("da")).lower() in {"ja", "true", "1"}
            zeilen.append(f"  [{'x' if da else ' '}] {was}")
        zeilen.append("")
    if len(zeilen) == 2:
        zeilen.append("(noch keine Fristen eingetragen)")
    return "\n".join(zeilen)


# ------------------------------------------------------------------ Modus

class Fristenbuch(Modus):
    schluessel = "fristenbuch"
    name = "Fristenbuch"
    beruf = "Fristen- und Terminbuchhalter"
    beschreibung = ("Du fuehrst ein Fristenbuch: jede Frist bekommt Datum, Art, Betrag, Empfaenger und eine "
                    "Unterlagenliste. Du rechnest Ablaufdaten exakt, warnst rechtzeitig und lieferst eine "
                    "Jahresuebersicht, eine Checkliste und eine Kalenderdatei.")

    rechenkern = (
        "tage_bis(faellig) - Kalendertage bis zum Termin",
        "werktage_bis(faellig) - Werktage Mo-Fr (Feiertage kennt der Rechner nicht)",
        "frist_ende(start, art) - Ablaufdatum je Fristart, Sa/So rutscht auf Montag",
        "monate_addieren(datum, n) - Monatsfristen mit Klemmung auf den Monatsletzten",
        "ampel(tage) - rot unter 3 Tagen, gelb unter 14, sonst gruen",
        "jahresuebersicht(posten, jahr) - sortierte Liste mit Tagen und Ampel",
        "unterlagen_luecken(posten) - was je Frist noch fehlt",
        "ics(posten) - Kalenderdatei, checkliste(posten) - Checkliste zum Ausdrucken",
    )
    werkzeuge = (
        "datum_rechnen - Tage, Werktage und Datumsabstaende",
        "rechnung_lesen - Betrag, Frist und Empfaenger aus einer Rechnung ziehen",
        "zeitplan - Erinnerung 14 Tage und 3 Tage vorher anlegen",
        "rechner - nur fuer Gegenproben, nicht fuer Fristen",
    )
    ablauf = (
        "Erststart: einmal Art der Fristen abfragen (Behoerde, Vertraege, Versicherungen, Steuer) und "
        "je Frist Titel, Datum, Betrag, Empfaenger und Unterlagen aufnehmen.",
        "Aufnehmen: neue Frist in einem Schritt - Titel, Faelligkeit, Fristart; das Ablaufdatum rechnest "
        "du mit frist_ende, nie im Kopf. Ergebnis laut vorlesen und bestaetigen lassen.",
        "Erinnern: fuer jede Frist eine Erinnerung 14 Tage und 3 Tage vorher anlegen; bei rot (unter 3 "
        "Tagen) sofort heute erinnern.",
        "Pflegen: 'erledigt' setzen, wenn abgegeben oder gezahlt - mit Datum, damit der Verlauf stimmt.",
        "Abschluss: Jahresuebersicht, Checkliste der fehlenden Unterlagen und .ics zum Importieren.",
    )
    regeln = (
        "Jedes Ablaufdatum kommt aus frist_ende - niemals aus dem Kopf.",
        "Die Fristart des Dokuments schlaegt jede Standardfrist: steht auf dem Schreiben ein Datum, gilt das.",
        "§ 193 BGB: faellt ein Fristende auf Sa oder So, ist der naechste Werktag der letzte Tag - der "
        "Rechenkern macht das, du sagst es dazu.",
        "Feiertage sind NICHT eingerechnet - bei knappen Fristen ausdruecklich dazusagen.",
        "Betraege immer auf den Cent und mit Waehrung nennen; bei mehreren Betraegen Summe gegenrechnen.",
        "Bei rot (unter 3 Tagen) zuerst die Dringlichkeit nennen, dann die Schritte - nicht umgekehrt.",
        "Nie sagen 'die Frist ist gewahrt' - nur 'nach ueblicher Regel waere der letzte Tag der ...'.",
    )
    ausgaben = (
        "Jahresuebersicht der Fristen (sortiert, mit Tagen und Ampel)",
        "Unterlagen-Checkliste je Frist zum Ausdrucken",
        ".ics-Kalenderdatei mit Vorwarnungen",
        "Kurzantwort, was heute zu tun ist - hoechstens drei Punkte",
    )
    grenzen = ("Keine Rechtsberatung und keine Steuerberatung. Fristarten sind uebliche Werte, keine "
               "verbindliche Auslegung - im Zweifel Behoerde, Anwalt oder Steuerberater. Termine werden "
               "nur nach ausdruecklichem Ja angelegt.")

    def kurzstand(self) -> str:
        posten = self.liste("posten")
        offen = [p for p in posten if str(p.get("erledigt") or "").lower() not in {"ja", "true", "1"}]
        if not offen:
            return "Keine offenen Fristen eingetragen." if not posten else "Alle Fristen erledigt."
        naechste_frist = naechste(posten)
        wort = "offene Frist" if len(offen) == 1 else "offene Fristen"
        if not naechste_frist:
            return f"{len(offen)} {wort}, keine mit lesbarem Datum."
        tage = naechste_frist["tage"]
        wann = "heute" if tage == 0 else ("in 1 Tag" if tage == 1 else f"in {tage} Tagen")
        return (f"{len(offen)} {wort}, naechste: {naechste_frist['titel']} {wann} "
                f"({naechste_frist['ampel']}).")

    def stand_felder(self) -> dict:
        posten = self.liste("posten")
        offen = [p for p in posten if str(p.get("erledigt") or "").lower() not in {"ja", "true", "1"}]
        naechste_frist = naechste(posten)
        kennzahlen = [{"wert": len(offen), "text": "offen"}]
        if naechste_frist:
            kennzahlen.append({"wert": naechste_frist["tage"], "text": "Tage bis naechste"})
            kennzahlen.append({"wert": naechste_frist["ampel"], "text": "Ampel"})
        fehlend = sum(len(x["fehlt"]) for x in unterlagen_luecken(posten))
        if fehlend:
            kennzahlen.append({"wert": fehlend, "text": "Unterlagen fehlen"})
        return {"titel": self.name, "lage": self.kurzstand(), "kennzahlen": kennzahlen}
