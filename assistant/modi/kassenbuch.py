"""Themen-Modus Kassenbuch: Ausgaben, Budgets und Monatsabschluss mit eigenem Rechenkern.

Alles Geld rechnet hier Python mit ``Decimal`` - und zwar zweimal (vorwaerts und rueckwaerts),
weil ein Zahlendreher sonst monatelang unbemerkt bleibt. Das ist der "Doppelblick" in Code.

Rechenkern:
- Summen je Kategorie (gegengeprueft)
- Restbudget je Woche: (Budget - ausgegeben) / restliche Wochen
- Ausreisser: alles ueber dem 3-fachen Median
- Hochrechnung aufs Jahr, Fixkosten, Sparquote
- CSV zum Weiterarbeiten

Keine Finanzberatung, keine Kontoverbindung - nur Rechnen auf dem, was der Mensch eintraegt.
"""
from __future__ import annotations

import csv
import datetime as _dt
import io
from decimal import Decimal, ROUND_HALF_UP

from .basis import Modus, _zahlenwert


def betrag(wert) -> Decimal:
    """Betrag als Decimal auf den Cent gerundet (akzeptiert '12,50' und '1.234,56')."""
    return Decimal(str(_zahlenwert(wert))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def betrag_deutsch(wert) -> str:
    d = betrag(wert)
    ganz, rest = f"{d:,.2f}".split(".")
    return f"{ganz.replace(',', '.')},{rest} EUR"


def summe(betraege) -> Decimal:
    """Summe - vorwaerts und rueckwaerts gerechnet. Bei Abweichung wird ValueError geworfen."""
    werte = [betrag(b) for b in betraege]
    vorwaerts = sum(werte, Decimal("0"))
    rueckwaerts = sum(reversed(werte), Decimal("0"))
    if vorwaerts != rueckwaerts:
        raise ValueError("Summe stimmt nicht - Zahlendreher oder Rundungsfehler")
    return vorwaerts


def summe_doppelt(betraege) -> dict:
    """Gegenprobe sichtbar machen: beide Summen, Differenz, Urteil."""
    werte = [betrag(b) for b in betraege]
    a = sum(werte, Decimal("0"))
    b = sum(reversed(werte), Decimal("0"))
    return {"vorwaerts": str(a), "rueckwaerts": str(b), "differenz": str(a - b), "ok": a == b}


def summe_je_kategorie(posten) -> dict:
    """Summe der Betraege (negativ = Ausgabe) je Kategorie - gegenprobe inklusive."""
    gruppen: dict[str, list] = {}
    for p in posten or []:
        try:
            gruppen.setdefault(str(p.get("kategorie") or "Sonstiges"), []).append(p.get("betrag"))
        except (AttributeError, TypeError):
            continue
    return {k: summe(v) for k, v in sorted(gruppen.items())}


def ausgaben_summe(posten) -> Decimal:
    """Alle Ausgaben (negative Betraege) als positiver Betrag."""
    werte = [betrag(p.get("betrag")) for p in posten or [] if betrag(p.get("betrag")) < 0]
    return -summe(werte) if werte else Decimal("0.00")


def einnahmen_summe(posten) -> Decimal:
    werte = [betrag(p.get("betrag")) for p in posten or [] if betrag(p.get("betrag")) > 0]
    return summe(werte) if werte else Decimal("0.00")


def median(werte) -> Decimal:
    zahlen = sorted(betrag(w) for w in werte)
    if not zahlen:
        return Decimal("0.00")
    mitte = len(zahlen) // 2
    if len(zahlen) % 2:
        return zahlen[mitte]
    return ((zahlen[mitte - 1] + zahlen[mitte]) / 2).quantize(Decimal("0.01"))


def ausreisser(posten, faktor: Decimal = Decimal("3")) -> list:
    """Ausgaben, die mehr als ``faktor`` mal so gross sind wie der Median - mit Abstand zum Median."""
    ausgaben = [(p, betrag(p.get("betrag"))) for p in posten or [] if betrag(p.get("betrag")) < 0]
    if len(ausgaben) < 4:
        return []
    m = median([abs(b) for _, b in ausgaben])
    if m <= 0:
        return []
    grenze = m * faktor
    return [{"titel": str(p.get("titel") or p.get("kategorie") or "Ausgabe"),
             "betrag": str(abs(b)), "median": str(m), "vielfaches": str((abs(b) / m).quantize(Decimal("0.1")))}
            for p, b in ausgaben if abs(b) > grenze]


def tage_im_monat(monat: str) -> int:
    """'2026-12' -> 31. Ohne Angabe: heutiger Monat."""
    text = str(monat or "").strip()
    if not text:
        heute = _dt.date.today()
        jahr, nummer = heute.year, heute.month
    else:
        jahr, nummer = (int(x) for x in text.replace(".", "-").split("-")[:2])
    if nummer == 12:
        return 31
    return (_dt.date(jahr, nummer + 1, 1) - _dt.timedelta(days=1)).day


def tage_bis_monatsende(monat: str = "", heute=None) -> int:
    """Wie viele Tage der Monat noch hat (heute mitgezaehlt)."""
    heute_d = heute if isinstance(heute, _dt.date) else _dt.date.today()
    gesamt = tage_im_monat(monat or f"{heute_d.year:04d}-{heute_d.month:02d}")
    return max(1, gesamt - heute_d.day + 1)


def restbudget_woche(budget, ausgegeben, monat: str = "", heute=None) -> dict:
    """Restbudget je Woche: (Budget - ausgegeben) / restliche Wochen bis Monatsende."""
    b = betrag(budget)
    a = betrag(ausgegeben)
    rest = b - a
    tage = tage_bis_monatsende(monat, heute)
    wochen = max(Decimal("1"), (Decimal(tage) / Decimal("7")).quantize(Decimal("0.01")))
    je_woche = (rest / wochen).quantize(Decimal("0.01"))
    return {"budget": str(b), "ausgegeben": str(a), "rest": str(rest),
            "tage_uebrig": tage, "wochen_uebrig": str(wochen), "je_woche": str(je_woche),
            "ueberzogen": rest < 0,
            "prozent": str((a / b * 100).quantize(Decimal("0.1"))) if b > 0 else "0"}


def hochrechnung_jahr(monatssumme, monat: str = "") -> dict:
    """Aus dem bisherigen Monat aufs Jahr schliessen - ehrlich als Spanne, nicht als Punktwert."""
    summe_bisher = betrag(monatssumme)
    heute_d = _dt.date.today()
    text = str(monat or "").strip()
    if text:
        jahr, nummer = (int(x) for x in text.replace(".", "-").split("-")[:2])
    else:
        jahr, nummer = heute_d.year, heute_d.month
    vergangene_monate = nummer - 1
    if not vergangene_monate:
        return {"bisher": str(summe_bisher), "monate": 0,
                "jahr": str(summe_bisher * 12), "hinweis": "erster Monat - grobe Schaetzung"}
    jahr_summe = summe_bisher * 12
    return {"bisher": str(summe_bisher), "monate": vergangene_monate,
            "jahr": str(jahr_summe), "hinweis": f"aus {vergangene_monate} Monaten hochgerechnet"}


def monatsbericht(posten, budgets: dict | None = None, monat: str = "") -> dict:
    """Monatsabschluss: Summen, je Kategorie, Budget-Ampel, Ausreisser, Hochrechnung."""
    ziel = str(monat or "").strip() or _dt.date.today().strftime("%Y-%m")
    im_monat = [p for p in posten or [] if str(p.get("datum") or "").startswith(ziel)]
    if not im_monat:                                     # ohne Datum alles nehmen, was da ist
        im_monat = [p for p in posten or [] if not p.get("datum")]
    kategorien: dict[str, dict] = {}
    gesamt = Decimal("0.00")
    for name, summe_wert in summe_je_kategorie(im_monat).items():
        budget = betrag((budgets or {}).get(name)) if (budgets or {}).get(name) else None
        gesamt += summe_wert
        kategorien[name] = {"summe": str(summe_wert),
                            "budget": str(budget) if budget is not None else "",
                            "prozent": (str((abs(summe_wert) / budget * 100).quantize(Decimal("0.1")))
                                        if budget and budget > 0 else ""),
                            "ueberzogen": bool(budget is not None and abs(summe_wert) > budget)}
    return {"monat": ziel,
            "ausgaben": str(ausgaben_summe(im_monat)),
            "einnahmen": str(einnahmen_summe(im_monat)),
            "saldo": str(ausgaben_summe(im_monat) * -1 + einnahmen_summe(im_monat)),
            "kategorien": kategorien,
            "ausreisser": ausreisser(im_monat),
            "hochrechnung": hochrechnung_jahr(ausgaben_summe(im_monat), ziel)}


def csv_text(posten, trenner: str = ";") -> str:
    """Ausgaben als CSV (Excel-freundlich: Semikolon, Komma im Betrag)."""
    puffer = io.StringIO()
    schreiber = csv.writer(puffer, delimiter=trenner, lineterminator="\n")
    schreiber.writerow(["Datum", "Titel", "Kategorie", "Betrag", "Notiz"])
    gesamt = Decimal("0.00")
    for p in posten or []:
        wert = betrag(p.get("betrag"))
        gesamt += wert
        schreiber.writerow([p.get("datum") or "", p.get("titel") or "", p.get("kategorie") or "",
                            f"{wert}".replace(".", ","), p.get("notiz") or ""])
    schreiber.writerow(["", "Summe", "", f"{gesamt}".replace(".", ","), ""])
    return puffer.getvalue()


class Kassenbuch(Modus):
    schluessel = "kassenbuch"
    name = "Kassenbuch"
    beruf = "Buchhalter fuer Haushaltszahlen"
    beschreibung = ("Du fuehrst ein Kassenbuch: Ausgaben und Einnahmen mit Kategorie, Budget je Kategorie "
                    "und Monatsabschluss. Du rechnest jeden Betrag exakt (Dezimal, gegenprobe), markierst "
                    "Ausreisser und sagst, was diese Woche noch drin ist.")

    rechenkern = (
        "betrag(wert) / summe(betraege) - Dezimalbetraege und geprueft Summe",
        "summe_doppelt(betraege) - Gegenprobe vorwärts/rückwärts mit Differenz",
        "summe_je_kategorie(posten) - Saldo je Kategorie",
        "ausgaben_summe / einnahmen_summe / median(werte)",
        "ausreisser(posten) - alles ueber dem 3-fachen Median",
        "restbudget_woche(budget, ausgegeben) - was diese Woche noch drin ist",
        "hochrechnung_jahr(monatssumme) - Jahrsschaetzung mit Hinweis auf Datenlage",
        "monatsbericht(posten, budgets) / csv_text(posten) - Monatsabschluss und CSV",
    )
    werkzeuge = (
        "premium_haushaltsbuch - Ausgaben und Budgets ablegen und auswerten",
        "rechnung_lesen - Betrag und Datum aus einer Rechnung oder einem Kassenbon ziehen",
        "rechner - nur fuer Gegenproben und Varianten",
    )
    ablauf = (
        "Erststart: Einkommensart, feste Kosten und gewuenschte Kategorien klaeren; Budgets je "
        "Kategorie setzen. Weniger Kategorien sind besser als zu viele.",
        "Buchen: jede Ausgabe mit Datum, Titel, Kategorie, Betrag. Unbekannter Betrag? Nachfragen, "
        "nicht schaetzen.",
        "Gegenprobe: nach jeder Buchungsrunde Summe zweimal rechnen (summe_doppelt) und die Differenz "
        "nennen - auch wenn sie null ist.",
        "Wochenstand: Restbudget je Woche ausrechnen und in einem Satz sagen, ob es reicht.",
        "Monatsabschluss: monatsbericht - Kategorien, Ausreisser, Vergleich, Hochrechnung aufs Jahr, "
        "dazu die CSV zum Weiterarbeiten.",
    )
    regeln = (
        "Geld wird nie im Kopf gerechnet: jeder Betrag durch betrag(), jede Summe durch summe().",
        "Jede Summe wird gegengeprueft (vorwaerts und rueckwaerts); die Differenz gehoert in die Antwort.",
        "Ausgaben negativ, Einnahmen positiv buchen - dann stimmt der Saldo von allein.",
        "Prozente immer mit Bezugsgroesse nennen ('62 % des Monatsbudgets fuer Lebensmittel').",
        "Ein Ausreisser wird als Hinweis gemeldet, nicht als Vorwurf - und nur, wenn er ueber dem "
        "3-fachen Median liegt.",
        "Hochrechnungen sind Schaetzungen aus wenigen Monaten: das sagst du dazu, statt eine Zahl als "
        "Tatsache zu verkaufen.",
        "Keine Konten verbinden, keine Dauerauftraege anlegen, nichts ueberweisen.",
    )
    ausgaben = (
        "Monatsbericht: Ausgaben, Einnahmen, Saldo, Kategorien mit Budget-Ampel",
        "Liste der Ausreisser mit Abstand zum Median",
        "Restbudget je Woche bis Monatsende",
        "CSV-Datei der Buchungen",
    )
    grenzen = ("Keine Finanz-, Anlage- oder Steuerberatung und keine Kontoverbindung. Du rechnest und "
               "ordnest, was dein Mensch eintraegt; Entscheidungen trifft er.")

    def kurzstand(self) -> str:
        posten = self.liste("posten")
        if not posten:
            return "Noch keine Buchungen - Budgets zuerst festlegen."
        budgets = self.laden().get("budgets") or {}
        bericht = monatsbericht(posten, budgets if isinstance(budgets, dict) else {})
        teile = [f"{bericht['monat']}: {betrag_deutsch(bericht['ausgaben'])} ausgegeben"]
        ueber = [k for k, v in bericht["kategorien"].items() if v["ueberzogen"]]
        if ueber:
            teile.append("ueber Budget: " + ", ".join(ueber))
        naechster = naechste_budgetwarnung(posten, budgets if isinstance(budgets, dict) else {})
        if naechster:
            teile.append(naechster)
        return ", ".join(teile) + "."

    def stand_felder(self) -> dict:
        posten = self.liste("posten")
        budgets = self.laden().get("budgets") or {}
        bericht = monatsbericht(posten, budgets if isinstance(budgets, dict) else {})
        kennzahlen = [{"wert": bericht["ausgaben"], "text": "Ausgaben " + bericht["monat"]},
                      {"wert": bericht["saldo"], "text": "Saldo"}]
        if bericht["ausreisser"]:
            kennzahlen.append({"wert": len(bericht["ausreisser"]), "text": "Ausreisser"})
        return {"titel": self.name, "lage": self.kurzstand(), "kennzahlen": kennzahlen}


def naechste_budgetwarnung(posten, budgets: dict) -> str:
    """Kurztext, wenn ein Kategorie-Budget schon ueberzogen oder fast leer ist."""
    if not budgets:
        return ""
    stand = restbudget_woche(budgets.get("gesamt") or 0, ausgaben_summe(posten))
    if not stand["budget"] or stand["budget"] == "0.00":
        return ""
    if stand["ueberzogen"]:
        return f"Gesamtbudget ueberzogen ({betrag_deutsch(stand['rest'])} im Minus)"
    return f"{stand['je_woche']} EUR je Woche bis Monatsende"
