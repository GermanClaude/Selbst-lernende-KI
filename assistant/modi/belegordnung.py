"""Themen-Modus Belegordnung: Belege gegen Zahlungen abgleichen, Luecken finden, Abo-Fristen im Blick.

Der Rechenkern beantwortet die Fragen, bei denen ein fehlender Beleg oder eine verpasste Kuendigungsfrist
Geld kostet:
- Abgleich Beleg <-> Zahlung: gleicher Betrag (+/- 1 Cent) und Datum nahe beieinander (+/- 3 Tage)
- welche Zahlungen ohne Beleg dastehen und welche Belege ohne Zahlung
- Abos mit naechster Kuendigungsfrist, Ampel und Jahreslast
- Monatssumme der Belege (doppelt gerechnet)

Keine Steuer- oder Rechtsberatung.
"""
from __future__ import annotations

import datetime as _dt
from decimal import Decimal, ROUND_HALF_UP

from .basis import Modus, _zahlenwert
from .fristenbuch import datum_lesen

CENT = Decimal("0.01")
BETRAG_TOLERANZ = Decimal("0.01")     # 1 Cent Rundung
TAGE_TOLERANZ = 3                     # Zahlung darf bis 3 Tage vom Belegdatum abweichen


def betrag(wert) -> Decimal:
    return Decimal(str(_zahlenwert(wert))).quantize(CENT, rounding=ROUND_HALF_UP)


def betrag_deutsch(wert) -> str:
    ganz, rest = f"{betrag(wert):,.2f}".split(".")
    return f"{ganz.replace(',', '.')},{rest} EUR"


def summe(werte) -> Decimal:
    """Summe doppelt gerechnet (vorwaerts und rueckwaerts) - Abweichung ist ein Fehler."""
    zahlen = [betrag(w) for w in werte or []]
    if not zahlen:
        return Decimal("0.00")
    vorwaerts = sum(zahlen, Decimal("0"))
    rueckwaerts = sum(reversed(zahlen), Decimal("0"))
    if vorwaerts != rueckwaerts:
        raise ValueError("Summe stimmt nicht - Zahlendreher")
    return vorwaerts


def _datum(wert, standard: str = "heute") -> _dt.date:
    return datum_lesen(wert or standard)


def passt(beleg: dict, zahlung: dict) -> bool:
    """Gehoeren Beleg und Zahlung zusammen? Betrag +/- 1 Cent UND Datum +/- 3 Tage."""
    try:
        if abs(betrag(beleg.get("betrag")) - betrag(zahlung.get("betrag"))) > BETRAG_TOLERANZ:
            return False
        d1 = _datum(beleg.get("datum"))
        d2 = _datum(zahlung.get("datum"))
    except (ValueError, TypeError):
        return False
    return abs((d1 - d2).days) <= TAGE_TOLERANZ


def abgleichen(belege, zahlungen) -> dict:
    """Ordnet Belege und Zahlungen zu. Jeder Eintrag wird hoechstens einmal verwendet.

    Rueckgabe: zugeordnet (Paare), ohne_beleg (Zahlungen ohne Beleg), ohne_zahlung (Belege ohne Zahlung),
    Summen. Zuerst wird die beste Paarung gesucht (kleinster Datumsabstand), damit nicht eine
    zufaellige Reihenfolge das Ergebnis bestimmt.
    """
    belege = [b for b in (belege or []) if isinstance(b, dict)]
    zahlungen = [z for z in (zahlungen or []) if isinstance(z, dict)]
    kandidaten = []
    for i, b in enumerate(belege):
        for j, z in enumerate(zahlungen):
            if passt(b, z):
                try:
                    abstand = abs((_datum(b.get("datum")) - _datum(z.get("datum"))).days)
                except (ValueError, TypeError):
                    abstand = TAGE_TOLERANZ
                kandidaten.append((abstand, i, j))
    kandidaten.sort()
    belegt, bezahlt = set(), set()
    zugeordnet = []
    for abstand, i, j in kandidaten:
        if i in belegt or j in bezahlt:
            continue
        belegt.add(i)
        bezahlt.add(j)
        zugeordnet.append({"beleg": belege[i], "zahlung": zahlungen[j], "tage_abstand": abstand})
    ohne_beleg = [z for j, z in enumerate(zahlungen) if j not in bezahlt]
    ohne_zahlung = [b for i, b in enumerate(belege) if i not in belegt]
    return {
        "zugeordnet": zugeordnet,
        "ohne_beleg": ohne_beleg,
        "ohne_zahlung": ohne_zahlung,
        "summe_ohne_beleg": str(summe([z.get("betrag") for z in ohne_beleg])),
        "summe_ohne_zahlung": str(summe([b.get("betrag") for b in ohne_zahlung])),
        "anzahl_belege": len(belege),
        "anzahl_zahlungen": len(zahlungen),
    }


def kuendigungsfrist(abo: dict, heute=None) -> dict:
    """Naechste Kuendigungsfrist eines Abos.

    ``verlaengert_am`` = Datum, an dem sich das Abo verlaengert. ``frist_tage`` = Kuendigungsfrist davor.
    Rueckgabe: Fristdatum, Tage bis dahin, Ampel (rot < 7, gelb < 30, gruen sonst), Jahreslast.
    """
    heute_d = _datum(heute or "heute")
    verlaengert = _datum(abo.get("verlaengert_am"))
    frist_tage = int(_zahlenwert(abo.get("frist_tage") or 0))
    frist = verlaengert - _dt.timedelta(days=frist_tage)
    tage = (frist - heute_d).days
    if tage < 0:
        ampel = "vorbei"
    elif tage < 7:
        ampel = "rot"
    elif tage < 30:
        ampel = "gelb"
    else:
        ampel = "gruen"
    monate = int(_zahlenwert(abo.get("zahlung_monate") or 1)) or 1
    # Jahreslast = Betrag je Zahlung x Zahlungen pro Jahr (Decimal, damit nichts in Float rutscht).
    jahreslast = (betrag(abo.get("betrag") or 0) * Decimal(12) / Decimal(monate)).quantize(
        CENT, rounding=ROUND_HALF_UP)
    return {"name": str(abo.get("name") or ""), "frist": frist.isoformat(), "tage_bis_frist": tage,
            "ampel": ampel, "verlaengert_am": verlaengert.isoformat(),
            "jahreslast": str(jahreslast)}


def abo_liste(abos, heute=None) -> dict:
    """Alle Abos nach Dringlichkeit sortiert, mit Jahreslast gesamt (doppelt gerechnet)."""
    zeilen = [kuendigungsfrist(a, heute) for a in (abos or []) if isinstance(a, dict)]
    zeilen.sort(key=lambda z: z["tage_bis_frist"])
    gesamt = summe([z["jahreslast"] for z in zeilen])
    return {"abos": zeilen, "anzahl": len(zeilen), "jahreslast_gesamt": str(gesamt),
            "bald_faellig": sum(1 for z in zeilen if z["ampel"] in ("rot", "gelb"))}


def monatssumme(belege, monat: str | None = None) -> dict:
    """Summe der Belege in einem Monat (JJJJ-MM, Standard: laufender Monat)."""
    monat = monat or _dt.date.today().strftime("%Y-%m")
    treffer = []
    for b in belege or []:
        if not isinstance(b, dict):
            continue
        try:
            d = _datum(b.get("datum"))
        except (ValueError, TypeError):
            continue
        if d.strftime("%Y-%m") == monat:
            treffer.append(b.get("betrag"))
    return {"monat": monat, "anzahl": len(treffer), "summe": str(summe(treffer))}


class Belegordnung(Modus):
    schluessel = "belegordnung"
    name = "Belegordnung"
    beruf = "Beleg- und Abo-Buchhalter"
    beschreibung = ("Du gleicht Belege (Rechnungen, Quittungen) gegen die tatsaechlichen Zahlungen ab, findest "
                    "fehlende Belege und Belege ohne Zahlung und behaeltst Abo-Kuendigungsfristen im Blick. "
                    "Jede Zahl kommt aus dem Rechenkern, nie aus dem Kopf.")
    rechenkern = (
        "passt(beleg, zahlung) -> Betrag +/- 1 Cent und Datum +/- 3 Tage",
        "abgleichen(belege, zahlungen) -> Paare, Zahlungen ohne Beleg, Belege ohne Zahlung, Summen",
        "kuendigungsfrist(abo) -> Fristdatum, Tage bis dahin, Ampel, Jahreslast",
        "abo_liste(abos) -> Abos nach Dringlichkeit, Jahreslast gesamt",
        "monatssumme(belege, monat) -> Summe der Belege eines Monats (doppelt gerechnet)",
    )
    werkzeuge = ("rechnung_lesen", "datum_rechnen")
    ablauf = (
        "Belege und Zahlungen einsammeln (Betrag, Datum, Empfaenger) - aus Rechnungen per rechnung_lesen.",
        "Abgleichen (abgleichen) und die Luecken nennen: Zahlung ohne Beleg, Beleg ohne Zahlung.",
        "Fuer fehlende Belege sagen, wo man sie herbekommt (Haendler, Kontoauszug, Mail).",
        "Abos erfassen und die naechste Kuendigungsfrist rechnen (abo_liste), Ampel zeigen.",
        "Monatssumme bilden und den Stand speichern.",
    )
    ausgaben = ("Liste fehlender Belege", "Belege ohne Zahlung", "Abo-Liste mit Frist und Jahreslast")
    regeln = (
        "Betraege und Summen immer aus dem Rechenkern - niemals im Kopf.",
        "Beleg und Zahlung gelten nur bei Betrag +/- 1 Cent UND Datum +/- 3 Tagen als zugeordnet.",
        "Jeder Beleg und jede Zahlung wird hoechstens einmal zugeordnet.",
        "Fristen aus dem echten Datum rechnen und die Ampel mitliefern.",
    )
    grenzen = ("Keine Steuerberatung und keine Rechtsberatung. Keine Buchung in einem echten Programm. "
               "Keine Zahlungen ausloesen.")

    def kurzstand(self) -> str:
        belege = self.liste("belege")
        abos = self.liste("abos")
        if not belege and not abos:
            return "Belegordnung: noch keine Belege oder Abos erfasst."
        teile = [f"{len(belege)} Beleg(e)"]
        if abos:
            liste = abo_liste(abos)
            teile.append(f"{liste['anzahl']} Abo(s), {liste['bald_faellig']} bald faellig")
        return "Belegordnung: " + ", ".join(teile) + "."

    def stand_felder(self) -> dict:
        felder = {"titel": self.name, "lage": self.kurzstand(), "kennzahlen": []}
        belege = self.liste("belege")
        abos = self.liste("abos")
        if belege:
            try:
                m = monatssumme(belege)
                felder["kennzahlen"].append({"name": "Belege", "wert": f"{m['anzahl']} / {m['summe']} EUR"})
            except ValueError:
                pass
        if abos:
            liste = abo_liste(abos)
            felder["kennzahlen"].append({"name": "Abos/Jahr", "wert": f"{liste['jahreslast_gesamt']} EUR"})
            if liste["abos"]:
                naechstes = liste["abos"][0]
                felder["kennzahlen"].append(
                    {"name": "Naechste Frist", "wert": f"{naechstes['name']} in {naechstes['tage_bis_frist']} T."})
        return felder
