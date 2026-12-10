"""Zielrechner - Themen-Modus mit echtem Rechenkern.

Wunschziel (Sparziel, Notgroschen, Anschaffung) in Raten erreichen: Rate = (Ziel - Stand) / Monate,
Zinseszins auf ein Anfangskapital, "Was kostet Warten" (dieselbe Rate spaeter = mehr Monate) und ein
Vergleich mehrerer Varianten. Alles rechnet Python exakt (Decimal), das Sprachmodell nur formuliert.

Ehrlich: reine Rechenhilfe, keine Anlageberatung. Zinssaetze sind Annahmen des Nutzers, keine Prognose.
"""
from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from .basis import Modus, _zahlenwert

CENT = Decimal("0.01")


def _d(x) -> Decimal:
    """Zahl -> Decimal (ueber die gemeinsame Zahlen-Lesefunktion, also auch '1.234,56')."""
    return Decimal(str(_zahlenwert(x)))


def _geld(x) -> Decimal:
    return _d(x).quantize(CENT, rounding=ROUND_HALF_UP)


def _monate_bis(datum: str, heute: date | None = None) -> int:
    """Ganze Monate von heute bis zu einem Zieldatum (mindestens 1)."""
    heute = heute or date.today()
    jahr, monat = _datum_teile(datum)
    monate = (jahr - heute.year) * 12 + (monat - heute.month)
    return max(1, monate)


def _datum_teile(datum: str) -> tuple[int, int]:
    """'2027-06-30' oder '30.06.2027' -> (Jahr, Monat)."""
    s = str(datum or "").strip()
    for trenner in ("-", ".", "/"):
        if trenner in s:
            teile = [t for t in s.split(trenner) if t]
            if len(teile) >= 2:
                a, b = teile[0], teile[1]
                if len(a) == 4:                     # JJJJ-MM-TT
                    return int(a), int(b)
                return int(teile[2]), int(b)        # TT.MM.JJJJ
    raise ValueError(f"Datum nicht lesbar: {datum!r}")


def rate_berechnen(ziel, stand=0, monate=12) -> dict:
    """Rate = (Ziel - Stand) / Monate. Ohne Zinsen - die einfache, ehrliche Grundrechnung."""
    ziel_d, stand_d = _d(ziel), _d(stand)
    m = int(_d(monate))
    if m < 1:
        raise ValueError("Monate muss mindestens 1 sein")
    fehlt = ziel_d - stand_d
    if fehlt <= 0:
        return {"ziel": str(_geld(ziel_d)), "stand": str(_geld(stand_d)), "fehlt": "0.00",
                "monate": m, "rate": "0.00", "erreicht": True}
    rate = (fehlt / m).quantize(CENT, rounding=ROUND_HALF_UP)
    # Gegenprobe: Rate * Monate muss das Fehlende decken (Rundung darf nicht zu wenig ergeben).
    if rate * m < fehlt:
        rate += CENT
    return {"ziel": str(_geld(ziel_d)), "stand": str(_geld(stand_d)), "fehlt": str(_geld(fehlt)),
            "monate": m, "rate": str(rate), "erreicht": False,
            "gegenprobe": str(_geld(rate * m))}


def monate_bei_rate(ziel, stand=0, rate=50) -> dict:
    """Wie viele Monate dauert es bei einer festen Rate? (aufgerundet, letzte Rate kleiner)."""
    fehlt = _d(ziel) - _d(stand)
    r = _d(rate)
    if r <= 0:
        raise ValueError("Rate muss groesser als 0 sein")
    if fehlt <= 0:
        return {"monate": 0, "letzte_rate": "0.00", "erreicht": True}
    voll = int(fehlt // r)
    rest = _geld(fehlt - r * voll)
    monate = voll + (1 if rest > 0 else 0)
    return {"monate": monate, "letzte_rate": str(rest if rest > 0 else _geld(r)), "erreicht": True}


def zinseszins(kapital, zinssatz_prozent, jahre) -> dict:
    """Endkapital = K * (1 + p/100) ** n - jaehrliche Verzinsung, Zinseszins."""
    k = _d(kapital)
    p = _d(zinssatz_prozent) / Decimal(100)
    n = int(_d(jahre))
    if n < 0:
        raise ValueError("Jahre darf nicht negativ sein")
    end = (k * (1 + p) ** n).quantize(CENT, rounding=ROUND_HALF_UP)
    return {"kapital": str(_geld(k)), "satz": str(_d(zinssatz_prozent)), "jahre": n,
            "endkapital": str(end), "gewinn": str(_geld(end - k))}


def sparplan_endwert(rate, zinssatz_prozent, monate) -> dict:
    """Endwert einer monatlichen Rate mit monatlicher Verzinsung (Rate am Monatsende)."""
    r = _d(rate)
    i = _d(zinssatz_prozent) / Decimal(100) / Decimal(12)
    n = int(_d(monate))
    if n < 1:
        raise ValueError("Monate muss mindestens 1 sein")
    if i == 0:
        end = r * n
    else:
        end = r * (((1 + i) ** n - 1) / i)
    end = end.quantize(CENT, rounding=ROUND_HALF_UP)
    eingezahlt = (r * n).quantize(CENT, rounding=ROUND_HALF_UP)
    return {"rate": str(_geld(r)), "satz": str(_d(zinssatz_prozent)), "monate": n,
            "eingezahlt": str(eingezahlt), "endwert": str(end), "zinsgewinn": str(_geld(end - eingezahlt))}


def kosten_des_wartens(ziel, stand=0, monate=12, warte_monate=6) -> dict:
    """Was kostet es, spaeter anzufangen? Gleiche Rate, aber weniger Zeit -> Vergleich der Raten."""
    jetzt = rate_berechnen(ziel, stand, monate)
    spaeter = rate_berechnen(ziel, stand, max(1, int(monate) - int(warte_monate)))
    mehr = _d(spaeter["rate"]) - _d(jetzt["rate"])
    return {"rate_jetzt": jetzt["rate"], "rate_spaeter": spaeter["rate"],
            "mehr_pro_monat": str(_geld(mehr)),
            "mehr_gesamt": str(_geld(mehr * max(1, int(monate) - int(warte_monate)))),
            "warte_monate": int(warte_monate)}


def varianten(ziel, stand=0, monate_liste=(6, 12, 24, 36)) -> list[dict]:
    """Dieselbe Zielsumme in mehreren Zeitraeumen - als Tabelle fuer die Ausgabe."""
    return [rate_berechnen(ziel, stand, m) for m in monate_liste]


class Zielrechner(Modus):
    schluessel = "zielrechner"
    name = "Zielrechner"
    beruf = "Ziel- und Sparplan-Rechner"
    beschreibung = ("Du rechnest aus, wie ein Wunschziel erreichbar ist: noetige Monatsrate, Dauer bei fester "
                    "Rate, Zinseszins und was Warten kostet. Jede Zahl kommt aus dem Rechenkern, nie aus dem "
                    "Kopf. Du gibst keine Anlageempfehlung - du zeigst Varianten und Annahmen.")
    rechenkern = (
        "rate_berechnen(ziel, stand, monate) -> noetige Monatsrate (aufgerundet, mit Gegenprobe)",
        "monate_bei_rate(ziel, stand, rate) -> Dauer bei fester Rate",
        "zinseszins(kapital, zinssatz_prozent, jahre) -> Endkapital und Gewinn",
        "sparplan_endwert(rate, zinssatz_prozent, monate) -> Endwert eines Sparplans",
        "kosten_des_wartens(ziel, stand, monate, warte_monate) -> Mehrkosten durch spaeteren Start",
        "varianten(ziel, stand, monate_liste) -> Vergleichstabelle mehrerer Zeitraeume",
    )
    werkzeuge = ("rechner", "premium_finanzcoach")
    ablauf = (
        "Ziel klaeren: Wunschbetrag, schon vorhandener Stand, bis wann (Datum oder Monate).",
        "Rate berechnen (rate_berechnen) und die Gegenprobe nennen.",
        "Variante zeigen: dieselbe Summe in 6/12/24/36 Monaten (varianten) - der Nutzer waehlt.",
        "Bei Zins-Annahmen: Zinseszins oder Sparplan-Endwert rechnen und den Satz als ANNAHME kennzeichnen.",
        "Warten gegenrechnen (kosten_des_wartens), wenn der Nutzer zoegert.",
        "Ergebnis als kurze Tabelle ausgeben und den Eintrag speichern.",
    )
    ausgaben = ("Varianten-Tabelle (Rate je Zeitraum)", "Sparplan-Hochrechnung", "kurze Empfehlung ohne Anlagetipp")
    regeln = (
        "Jede Zahl aus dem Rechenkern - niemals im Kopf.",
        "Raten immer aufrunden und die Gegenprobe (Rate x Monate >= Fehlbetrag) mitliefern.",
        "Zinssaetze sind Annahmen des Nutzers, keine Prognose - das ausdruecklich dazusagen.",
        "Keine Anlageempfehlung, kein 'kauf X' - nur Rechnung und Varianten.",
    )
    grenzen = ("Keine Anlageberatung und keine Produktempfehlung. Keine Prognose von Renditen. "
               "Keine echten Kontobewegungen.")

    # ------------------------------------------------------------------ Anzeige

    def kurzstand(self) -> str:
        ziele = self.liste("ziele")
        if not ziele:
            return "Zielrechner: noch kein Ziel hinterlegt."
        offen = [z for z in ziele if _d(z.get("ziel") or 0) > _d(z.get("stand") or 0)]
        return (f"Zielrechner: {len(ziele)} Ziel(e), davon {len(offen)} offen. "
                f"Zuletzt: {ziele[-1].get('name') or 'ohne Namen'}.")

    def stand_felder(self) -> dict:
        ziele = self.liste("ziele")
        felder = {"titel": self.name, "lage": self.kurzstand(), "kennzahlen": []}
        if not ziele:
            return felder
        letztes = ziele[-1]
        try:
            r = rate_berechnen(letztes.get("ziel") or 0, letztes.get("stand") or 0,
                               letztes.get("monate") or 12)
            felder["kennzahlen"] = [
                {"name": "Ziel", "wert": f"{r['ziel']} EUR"},
                {"name": "Rate/Monat", "wert": f"{r['rate']} EUR"},
                {"name": "Monate", "wert": str(r["monate"])},
            ]
        except (ValueError, InvalidOperation):
            pass
        return felder
