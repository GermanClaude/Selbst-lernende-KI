"""Themen-Modus Rechnungsbuch: offene Posten, Skonto, Verzug und Mahnstufe.

Der Rechenkern beantwortet die Fragen, bei denen ein Zahlendreher Geld kostet:
- Summe je Rechnung und Gesamtsumme (doppelt gerechnet)
- offene Posten mit Faelligkeit, Verzugstagen und Mahnstufe
- Skonto (Prozent in Tagen) und was es bringt
- doppelte Rechnungsnummern und fehlende Nummern
- Mahnentwurf mit den echten Zahlen

Keine Rechts- oder Steuerberatung.
"""
from __future__ import annotations

import datetime as _dt
from decimal import Decimal, ROUND_HALF_UP

from .basis import Modus, _zahlenwert
from .fristenbuch import datum_lesen


def betrag(wert) -> Decimal:
    return Decimal(str(_zahlenwert(wert))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def betrag_deutsch(wert) -> str:
    ganz, rest = f"{betrag(wert):,.2f}".split(".")
    return f"{ganz.replace(',', '.')},{rest} EUR"


def positions_summe(positionen) -> Decimal:
    """Summe der Positionen - vorwaerts und rueckwaerts gerechnet, Abweichung ist ein Fehler."""
    werte = [betrag(p.get("betrag") if isinstance(p, dict) else p) for p in positionen or []]
    if not werte:
        return Decimal("0.00")
    vorwaerts = sum(werte, Decimal("0"))
    rueckwaerts = sum(reversed(werte), Decimal("0"))
    if vorwaerts != rueckwaerts:
        raise ValueError("Positionssumme stimmt nicht - Zahlendreher")
    return vorwaerts


def brutto(netto, satz: str = "19") -> dict:
    """Aus netto brutto rechnen - Steuerbetrag getrennt ausweisen (kaufmaennisch gerundet)."""
    n = betrag(netto)
    s = Decimal(str(_zahlenwert(satz)))
    steuer = (n * s / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {"netto": str(n), "satz": str(s), "steuer": str(steuer), "brutto": str(n + steuer)}


def faellig_am(rechnungsdatum, tage: int = 14, verschieben: bool = True) -> _dt.date:
    """Zahlungsziel in Tagen; faellt es auf Sa/So, rutscht es auf Montag."""
    ende = datum_lesen(rechnungsdatum) + _dt.timedelta(days=int(tage))
    if verschieben:
        while ende.weekday() >= 5:
            ende += _dt.timedelta(days=1)
    return ende


def verzugstage(rechnung, heute=None) -> int:
    """Tage seit Faelligkeit (0, wenn noch nicht faellig) - Grundlage der Mahnstufe."""
    heute_d = datum_lesen(heute or "heute")
    faellig = datum_lesen(rechnung.get("faellig") or rechnung.get("datum") or "heute")
    return max(0, (heute_d - faellig).days)


def mahnstufe(tage_verzug: int) -> int:
    """0 = noch nicht faellig, 1 = Zahlungserinnerung, 2 = 1. Mahnung, 3 = 2. Mahnung/letzte Frist."""
    if tage_verzug <= 0:
        return 0
    if tage_verzug <= 14:
        return 1
    if tage_verzug <= 30:
        return 2
    return 3


def offen(rechnung) -> Decimal:
    """Noch offener Betrag = Brutto minus bezahlt (nie negativ)."""
    gesamt = betrag(rechnung.get("brutto") or rechnung.get("betrag") or 0)
    bezahlt = betrag(rechnung.get("bezahlt") or 0)
    return max(Decimal("0.00"), gesamt - bezahlt)


def offene_posten(rechnungen, heute=None) -> dict:
    """Alle nicht voll bezahlten Rechnungen, sortiert nach Verzug - mit Summe (gegengeprueft)."""
    heute_d = datum_lesen(heute or "heute")
    heute_text = heute_d.isoformat()
    posten = []
    for r in rechnungen or []:
        rest = offen(r)
        if rest <= 0:
            continue
        tage = verzugstage(r, heute_text)
        posten.append({"nummer": str(r.get("nummer") or ""), "empfaenger": str(r.get("empfaenger") or ""),
                       "offen": str(rest), "faellig": str(r.get("faellig") or ""),
                       "verzugstage": tage, "mahnstufe": mahnstufe(tage)})
    posten.sort(key=lambda p: (-p["verzugstage"], p["nummer"]))
    summe = sum((betrag(p["offen"]) for p in posten), Decimal("0"))
    return {"posten": posten, "anzahl": len(posten), "summe": str(summe),
            "ueberfaellig": sum(1 for p in posten if p["verzugstage"] > 0)}


def skonto_gewinn(rechnung, prozent: str = "2", tage: int = 10, heute=None) -> dict:
    """Was Skonto bringt: Abzug in Euro, Bedingung (Tage), gesparte Tage, Jahreszins als Hinweis."""
    heute_d = datum_lesen(heute or "heute")
    gesamt = offen(rechnung)
    p = Decimal(str(_zahlenwert(prozent)))
    abzug = (gesamt * p / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    faellig = datum_lesen(rechnung.get("faellig") or rechnung.get("datum") or heute_text(heute_d))
    skonto_bis = faellig
    rest_tage = (skonto_bis - heute_d).days
    nutzbar = rest_tage >= 0
    ersparnis_tage = max(0, (faellig - heute_d).days - int(tage))
    jahreszins = ""
    if ersparnis_tage > 0 and abzug > 0:
        jahreszins = str(((abzug / (gesamt - abzug)) * (Decimal(360) / Decimal(ersparnis_tage)) * 100)
                         .quantize(Decimal("0.1")))
    return {"abzug": str(abzug), "prozent": str(p), "frist_tage": int(tage),
            "skonto_bis": skonto_bis.isoformat(), "nutzbar": nutzbar,
            "jahreszins_hinweis": jahreszins}


def heute_text(heute=None) -> str:
    return (heute if isinstance(heute, _dt.date) else _dt.date.today()).isoformat()


def doppelte_nummern(rechnungen) -> dict:
    """Doppelt vergebene und fehlende Rechnungsnummern finden (rein numerische Nummern)."""
    zahlen = []
    doppelt = set()
    for r in rechnungen or []:
        roh = str(r.get("nummer") or "").strip()
        if not roh.isdigit():
            continue
        zahl = int(roh)
        if zahl in zahlen:
            doppelt.add(roh)
        zahlen.append(zahl)
    fehlend = []
    if zahlen:
        vorhanden = set(zahlen)
        fehlend = [str(n) for n in range(min(zahlen), max(zahlen) + 1) if n not in vorhanden]
    return {"doppelt": sorted(doppelt), "fehlend": fehlend}


def jahressumme(rechnungen, jahr=None) -> dict:
    """Summen eines Jahres: brutto, bezahlt, offen - Pluskontrolle inklusive."""
    ziel = int(jahr) if jahr else _dt.date.today().year
    im_jahr = [r for r in (rechnungen or []) if str(r.get("datum") or "").startswith(str(ziel))]
    gesamt = sum((betrag(r.get("brutto") or r.get("betrag") or 0) for r in im_jahr), Decimal("0"))
    bezahlt = sum((betrag(r.get("bezahlt") or 0) for r in im_jahr), Decimal("0"))
    rest = sum((offen(r) for r in im_jahr), Decimal("0"))
    return {"jahr": ziel, "anzahl": len(im_jahr), "brutto": str(gesamt),
            "bezahlt": str(bezahlt), "offen": str(rest),
            "stimmt": bezahlt + rest == gesamt}


def mahnung_entwurf(rechnung, heute=None) -> str:
    """Kurzer Mahnentwurf mit den echten Zahlen - zum Pruefen, nicht zum Auto-Versenden."""
    tage = verzugstage(rechnung, heute)
    stufe = mahnstufe(tage)
    titel = {1: "Zahlungserinnerung", 2: "1. Mahnung", 3: "2. Mahnung mit letzter Frist"}[stufe or 1]
    zeilen = [f"Betreff: {titel} zur Rechnung {rechnung.get('nummer') or '(ohne Nummer)'}", "",
              "Guten Tag,", ""]
    if stufe <= 1:
        zeilen.append(f"vermutlich ist unsere Rechnung vom {rechnung.get('datum') or '?'} uebersehen worden. "
                      f"Der offene Betrag von {betrag_deutsch(offen(rechnung))} ist seit {tage} Tagen faellig.")
    else:
        zeilen.append(f"trotz Faelligkeit am {rechnung.get('faellig') or '?'} ist der Betrag von "
                      f"{betrag_deutsch(offen(rechnung))} noch offen ({tage} Tage Verzug).")
    zeilen += ["", "Bitte pruefen Sie den Betrag und ueberweisen Sie ihn innerhalb von 14 Tagen.", "",
               "Sollte sich die Angelegenheit bereits erledigt haben, betrachten Sie dieses Schreiben als "
               "gegenstandslos.", "", "Mit freundlichen Gruessen"]
    return "\n".join(zeilen)


def tabelle(rechnungen, heute=None) -> str:
    """Offene Posten als Texttabelle (Breite bewusst schmal, damit sie in die App passt)."""
    lage = offene_posten(rechnungen, heute)
    if not lage["posten"]:
        return "Keine offenen Posten."
    zeilen = [f"{'Nr.':<8}{'offen':>12}  {'faellig':<11}{'Verzug':>7}  Stufe"]
    for p in lage["posten"]:
        zeilen.append(f"{p['nummer'][:7]:<8}{betrag_deutsch(p['offen']):>12}  "
                      f"{(p['faellig'] or '-')[:10]:<11}{p['verzugstage']:>7}  {p['mahnstufe']}")
    zeilen.append(f"Summe: {betrag_deutsch(lage['summe'])} aus {lage['anzahl']} Rechnungen, "
                  f"davon {lage['ueberfaellig']} ueberfaellig.")
    return "\n".join(zeilen)


class Rechnungsbuch(Modus):
    schluessel = "rechnungsbuch"
    name = "Rechnungsbuch"
    beruf = "Rechnungspruefer und Offene-Posten-Betreuer"
    beschreibung = ("Du fuehrst Rechnungen mit Nummer, Datum, Betrag, Steuer und Zahlungsstand. Du rechnest "
                    "Summen nach (doppelt), haeltst offene Posten mit Verzug und Mahnstufe im Blick und "
                    "lieferst Tabelle und Mahnentwurf mit echten Zahlen.")

    rechenkern = (
        "positions_summe(positionen) - Summe der Positionen, doppelt gerechnet",
        "brutto(netto, satz) - Steuer und Bruttobetrag getrennt ausgewiesen",
        "faellig_am(datum, tage) - Zahlungsziel, Sa/So auf Montag",
        "verzugstage(rechnung) / mahnstufe(tage) - 0/1/2/3 nach Verzug",
        "offen(rechnung) / offene_posten(rechnungen) - Rest und Gesamtliste mit Summe",
        "skonto_gewinn(rechnung) - Abzug in Euro und was Skonto als Jahreszins bedeutet",
        "doppelte_nummern(rechnungen) / jahressumme(rechnungen)",
        "mahnung_entwurf / tabelle - Text und Tabelle zum Weitergeben",
    )
    werkzeuge = (
        "rechnung_lesen - Felder aus einer Rechnung ziehen (Betrag, Frist, Nummer, IBAN)",
        "rechner - Gegenprobe einzelner Zahlen",
        "steuer - Umsatzsteuer pruefen",
        "datum_rechnen - Faelligkeiten und Abstaende",
        "zeitplan - Erinnerung vor Faelligkeit",
    )
    ablauf = (
        "Erststart: klaeren, ob du Rechnungen ausstellst, erhaeltst oder beides; Zahlungsziel und "
        "Skontoregel festhalten.",
        "Erfassen: Nummer, Datum, Empfaenger, Netto, Steuersatz, Zahlungsziel. Betrag und Steuer werden "
        "gerechnet, nicht geschaetzt.",
        "Nachrechnen: positions_summe gegen die Rechnungssumme halten - eine Abweichung ueber einem Cent "
        "wird gemeldet, nicht ueberschrieben.",
        "Pflegen: Zahlungseingang eintragen (bezahlt), dann offen() neu rechnen. Teilzahlungen sind erlaubt.",
        "Mahnwesen: offene Posten mit Verzug und Mahnstufe, Entwurf erst zeigen, senden nur nach "
        "ausdruecklichem Ja.",
        "Abschluss: Jahres- oder Monatssumme, doppelte und fehlende Nummern, Tabelle als Uebersicht.",
    )
    regeln = (
        "Jede Summe doppelt rechnen (vorwaerts und rueckwaerts) - die Differenz gehoert in die Antwort.",
        "Rundung kaufmaennisch auf den Cent; Steuer je Satz getrennt ausweisen.",
        "Offener Betrag = brutto minus bezahlt, nie negativ (Ueberzahlung wird als Guthaben benannt).",
        "Mahnstufe folgt aus den Verzugstagen (0/14/30) - Stufen nicht raten.",
        "Ein Mahnentwurf ist immer ein Entwurf: senden erst nach ausdruecklichem Ja, nie automatisch.",
        "Skonto nur als Rechnung mit Bedingung nennen ('2 % bei Zahlung in 10 Tagen'), nie als Zusage.",
    )
    ausgaben = (
        "Tabelle offener Posten mit Faelligkeit, Verzug und Mahnstufe",
        "Mahnentwurf mit den echten Betraegen und Fristen",
        "Positions- und Jahreskontrolle (stimmt die Summe?)",
        "Liste doppelter und fehlender Rechnungsnummern",
    )
    grenzen = ("Keine Rechts- und Steuerberatung, keine Buchfuehrung im Rechtssinne, kein Versand ohne Ja. "
               "Verzugszinsen und Mahnkosten nur als Hinweis, nicht als Forderung.")

    def kurzstand(self) -> str:
        rechnungen = self.liste("posten")
        if not rechnungen:
            return "Noch keine Rechnungen erfasst."
        lage = offene_posten(rechnungen)
        if not lage["anzahl"]:
            return f"{len(rechnungen)} Rechnungen erfasst, alle bezahlt."
        wort = "offene Rechnung" if lage["anzahl"] == 1 else "offene Rechnungen"
        text = (f"{lage['anzahl']} {wort} ueber {betrag_deutsch(lage['summe'])}, "
                f"davon {lage['ueberfaellig']} ueberfaellig")
        hoechste = max((p["mahnstufe"] for p in lage["posten"]), default=0)
        if hoechste:
            text += f", hoechste Mahnstufe {hoechste}"
        return text + "."

    def stand_felder(self) -> dict:
        rechnungen = self.liste("posten")
        lage = offene_posten(rechnungen)
        kennzahlen = [{"wert": lage["anzahl"], "text": "offen"},
                      {"wert": betrag_deutsch(lage["summe"]), "text": "offener Betrag"}]
        if lage["ueberfaellig"]:
            kennzahlen.append({"wert": lage["ueberfaellig"], "text": "ueberfaellig"})
        return {"titel": self.name, "lage": self.kurzstand(), "kennzahlen": kennzahlen}
