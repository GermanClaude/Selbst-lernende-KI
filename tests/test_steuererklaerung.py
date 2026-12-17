"""Steuererklaerung vorbereiten (assistant/steuererklaerung.py) und Werkzeug 'steuererklaerung'.

Nur Fakes und tmp_path: kein echtes PowerShell, keine Texterkennung, kein Netz. Das Datum wird fest gesetzt.
"""
from __future__ import annotations

import json
import socket
from datetime import date
from pathlib import Path

import pytest

from assistant import scanner_drucker as SD
from assistant import steuererklaerung as S
from assistant.config import PermissionSettings
from assistant.permissions import PermissionError_, PermissionManager, Risk
from assistant.tools import steuererklaerung_tool as WT
from assistant.tools.base import ToolContext, ToolRegistry
from assistant.tools.steuererklaerung_tool import SteuererklaerungTool, register

HEUTE = date(2026, 12, 17)


@pytest.fixture(autouse=True)
def _sicher(monkeypatch):
    """Festes Datum, nie echtes PowerShell, nie Netz."""
    monkeypatch.setattr(S, "_heute", lambda: HEUTE)

    def kein_powershell(*_a, **_k):
        raise AssertionError("In Tests laeuft kein echtes PowerShell.")

    monkeypatch.setattr(SD, "_powershell", kein_powershell)
    monkeypatch.setattr(WT, "_ocr_funktion", lambda: None)

    def kein_netz(*_a, **_k):
        raise AssertionError("Die Steuer-Vorbereitung darf nichts ins Netz schicken.")

    monkeypatch.setattr(socket, "create_connection", kein_netz)
    monkeypatch.setattr(socket.socket, "connect", kein_netz)


# ====================================================================== Kategorien
@pytest.mark.parametrize("text,kategorie,unterart,unsicher", [
    ("MediaMarkt\nLenovo Laptop ThinkPad 899,00 EUR", "wk_arbeitsmittel", "", False),
    ("ARAL Tankstelle\nSuper E10 45,3 Liter\nSUMME EUR 78,12", "wk_fahrtkosten", "tank", True),
    ("Deutsche Bahn\nDeutschlandticket Januar 58,00 EUR", "wk_fahrtkosten", "oepnv", False),
    ("Hotel am Bahnhof - Dienstreise Hamburg\n1 \u00dcbernachtung 119,00 EUR", "wk_fahrtkosten", "reise", True),
    ("IHK Akademie\nSeminar Projektmanagement Teilnahmegeb\u00fchr 450,00 EUR", "wk_fortbildung", "", False),
    ("Sparkasse\nEntgelt Kontof\u00fchrung 2026 72,00 EUR", "wk_kontofuehrung", "", False),
    ("ver.di Mitgliedsbeitrag Gewerkschaft 2026", "wk_sonstige", "gewerkschaft", False),
    ("Kita Sonnenschein\nElternbeitrag Betreuungsgeb\u00fchr M\u00e4rz 280,00 EUR", "sa_kinderbetreuung", "", False),
    ("UNICEF Deutschland\nZuwendungsbest\u00e4tigung Spende 100,00 EUR", "spenden", "", False),
    ("SPD Landesverband\nSpende an eine Partei 200,00 EUR", "spenden", "partei", False),
    ("Allianz Privathaftpflicht Beitragsrechnung 2026 89,00 EUR", "vers_vorsorge", "", False),
    ("Zahnarztpraxis Dr. Weiss\nEigenanteil Zahnersatz 640,00 EUR", "agb_krankheit", "", False),
    ("Glas- und Fensterreinigung Blitz\nFensterputz 4 Std. 160,00 EUR", "hn_dienstleistung", "", False),
    ("Malerbetrieb Huber\nMalerarbeiten Wohnzimmer", "hn_handwerker", "", False),
    ("Netflix Abo Dezember 13,99 EUR", "privat", "", False),
    ("Irgendwas ohne Stichwort 12,00 EUR", "unklar", "", True),
])
def test_kategorisieren(text, kategorie, unterart, unsicher):
    k = S.kategorisieren(text)
    assert k["kategorie"] == kategorie
    assert k["unterart"] == unterart
    assert k["unsicher"] is unsicher, k["gruende"]
    if unsicher:
        assert k["gruende"]


def test_fusszeile_betriebshaftpflicht_zieht_nicht_zur_versicherung():
    text = ("Elektro Meier GmbH\nElektroinstallation K\u00fcche\nArbeitslohn 165,00 EUR\n"
            "Betriebshaftpflichtversicherung: Allianz Versicherung AG")
    assert S.kategorisieren(text)["kategorie"] == "hn_handwerker"


def test_keine_falschen_treffer_bei_alltagswoertern():
    # "Tafel" (Schokolade) ist keine Spende, "Kurs" (Wechselkurs) keine Fortbildung, "angegeben" kein Bargeld.
    assert S.kategorisieren("1 Tafel Schokolade 1,99")["kategorie"] != "spenden"
    assert S.kategorisieren("Kurs: 1,08 USD")["kategorie"] != "wk_fortbildung"
    assert not S._BAR.search(S._norm("Wie angegeben zahlbar per \u00dcberweisung"))
    assert S._BAR.search(S._norm("Gegeben 50,00 R\u00fcckgeld 2,50"))


def test_gleichstand_wird_markiert_nicht_geraten():
    k = S.kategorisieren("Laptop und Fortbildung")
    assert k["unsicher"] and any("Passt zu" in g for g in k["gruende"])


def test_unsichere_stichworte_bringen_grund_mit():
    k = S.kategorisieren("Apotheke am Markt\nIbuprofen 8,95 EUR")
    assert k["kategorie"] == "agb_krankheit" and k["unsicher"]
    assert any("Verordnung" in g for g in k["gruende"])


# ====================================================================== Felder lesen
def test_betrag_nie_aus_datum_zusammengesetzt():
    assert S._betrag_finden("Datum 01.03.2026 120,00 EUR")[:2] == (120.0, "EUR")
    assert S._betrag_finden("Leistung vom 01.03.2026 Betrag 99,90")[0] == 99.9


def test_betrag_summe_bevorzugt_und_kassenbon_ohne_waehrung():
    bon = "Zwischensumme 10,00 EUR\nSumme 23,45 EUR\nGegeben 50,00 EUR\nR\u00fcckgeld 26,55 EUR"
    assert S._betrag_finden(bon)[0] == 23.45
    wert, waehrung, herkunft = S._betrag_finden("REWE\nSUMME [EUR] 12,34\nBAR 20,00")
    assert (wert, waehrung, herkunft) == (12.34, "EUR", "summenzeile")
    assert S._betrag_finden("gar keine Zahl") == (None, "", "")
    assert S._betrag_finden("Gesamtbetrag:\n320,00 EUR\nAnzahlung erhalten 500,00 EUR")[0] == 320.0


def test_lohnanteil():
    assert S.lohnanteil_finden("Gesamt 500,00 EUR\nEnthaltener Lohnanteil gem. \u00a735a EStG: 250,00 EUR") == (250.0, True)
    assert S.lohnanteil_finden("Arbeitslohn 3 Std. a 55,00 EUR 165,00 EUR\nAnfahrt 35,00 EUR\nMaterial 120,00") == (200.0, False)
    assert S.lohnanteil_finden("Material 120,00 EUR") == (None, False)
    assert S.lohnanteil_finden("Arbeitslohn vom 01.03.2026 120,00") == (120.0, False)


def test_beleg_aus_text_handwerker_mit_barzahlung():
    b = S.beleg_aus_text("Malerbetrieb Huber\nRechnungsdatum 02.05.2026\nArbeitskosten 400,00 EUR\n"
                         "Gesamtbetrag 650,00 EUR\nBar erhalten")
    assert b["kategorie"] == "hn_handwerker" and b["betrag"] == 650.0 and b["datum"] == "2026-05-02"
    assert b["lohnanteil"] == 400.0
    assert any("Barzahlung" in g for g in b["gruende"]) and b["unsicher"]


def test_beleg_aus_text_ohne_lohnanteil_und_ohne_datum():
    b = S.beleg_aus_text("Schornsteinfeger Meister Kehr\nRechnung Gesamt 95,00 EUR")
    assert b["kategorie"] == "hn_handwerker" and b["lohnanteil"] is None
    assert any("Lohnanteil" in g for g in b["gruende"])
    assert any("Datum" in g for g in b["gruende"])


def test_beleg_teures_arbeitsmittel_afa_hinweis():
    b = S.beleg_aus_text("B\u00fcrostuhl ergonomisch\n14.02.2026\nGesamt 1.199,00 EUR")
    assert b["kategorie"] == "wk_arbeitsmittel" and b["betrag"] == 1199.0
    assert any("952" in g for g in b["gruende"])
    laptop = S.beleg_aus_text("Laptop\n14.02.2026\nGesamt 1.499,00 EUR")
    assert not any("952" in g for g in laptop["gruende"])     # Computer: Nutzungsdauer 1 Jahr


def test_beleg_fremdwaehrung_wird_markiert():
    b = S.beleg_aus_text("Udemy Kurs Python\n03.04.2026\nTotal $ 19.99")
    assert b["waehrung"] == "USD" and any("Euro" in g for g in b["gruende"])


# ====================================================================== Pauschalen
def test_entfernungspauschale_2026_ab_erstem_km():
    assert S.entfernungspauschale(2026, 220, 30) == (2508.0, "220 Tage \u00d7 30 km \u00d7 0,38 \u20ac")


def test_entfernungspauschale_2025_gestaffelt_und_deckel():
    betrag, weg = S.entfernungspauschale(2025, 220, 30)
    assert betrag == 2156.0 and "20 km" in weg and "10 km" in weg
    assert S.entfernungspauschale(2026, 230, 80, mit_auto=False)[0] == 4500.0
    assert S.entfernungspauschale(2026, 230, 80, mit_auto=True)[0] == 6992.0
    assert S.entfernungspauschale(2026, 0, 30) == (0.0, "")


def test_homeoffice_hoechstens_210_tage():
    assert S.homeoffice_pauschale(2026, 250) == (1260.0, "210 Tage \u00d7 6 \u20ac (h\u00f6chstens 210 Tage)")
    assert S.homeoffice_pauschale(2026, 10)[0] == 60.0


def test_zumutbare_belastung_stufenweise():
    assert S.zumutbare_belastung(40000, "ledig", 0) == 2246.6
    assert S.zumutbare_belastung(60000, "verheiratet", 2) == 1735.3
    assert S.zumutbare_belastung(10000, "ledig", 3) == 100.0


def test_pauschalen_tragen_jahr_und_pruefhinweis():
    for jahr, werte in S.PAUSCHALEN.items():
        assert werte["arbeitnehmer_pauschbetrag"] == 1230.0 and werte["abgabefrist"]
    assert S.PAUSCHALEN[2026]["entfernung_satz_bis_20"] == 0.38
    assert S.PAUSCHALEN[2025]["entfernung_satz_bis_20"] == 0.30
    _w, hinweis = S.pauschalen(2031)
    assert "2026" in hinweis and S.PRUEFEN in hinweis
    assert "pr\u00fcfen" in S.OHNE_GEWAEHR and "Steuerberatung" in S.OHNE_GEWAEHR


def test_standard_jahr():
    assert S.standard_jahr(date(2026, 3, 1)) == 2025
    assert S.standard_jahr(date(2026, 12, 17)) == 2026


# ====================================================================== Speicher
def test_hinzufuegen_ohne_doppelte_und_korrigieren(tmp_path):
    b = S.beleg_aus_text("Unbekannter Laden\n02.02.2026\nSumme 30,00 EUR")
    erst, neu = S.beleg_hinzufuegen(tmp_path, b)
    nochmal, neu2 = S.beleg_hinzufuegen(tmp_path, b)
    assert neu and not neu2 and erst["id"] == nochmal["id"] == 1
    k = S.korrigieren(tmp_path, 1, kategorie="wk_arbeitsmittel", beruflich_prozent=50)
    assert k["manuell"] and not k["unsicher"] and k["gruende"] == []
    assert S._angesetzt(k) == 15.0
    with pytest.raises(S.SteuerFehler, match="Unbekannte Kategorie"):
        S.korrigieren(tmp_path, 1, kategorie="urlaub")
    with pytest.raises(S.SteuerFehler, match="zwischen 0 und 100"):
        S.korrigieren(tmp_path, 1, beruflich_prozent=150)
    with pytest.raises(S.SteuerFehler, match="gibt es nicht"):
        S.korrigieren(tmp_path, 99, betrag=1)
    assert S.entfernen(tmp_path, 1) and not S.entfernen(tmp_path, 1)


def test_gleicher_beleg_in_zwei_dateien_wird_markiert(tmp_path):
    text = "Elektro Meier GmbH\n14.03.2026\nGesamtbetrag 320,00 EUR"
    erst, _ = S.beleg_hinzufuegen(tmp_path, S.beleg_aus_text(text, datei="foto.png"), "kennung-foto")
    zweit, neu = S.beleg_hinzufuegen(tmp_path, S.beleg_aus_text(text, datei="scan.pdf"), "kennung-scan")
    assert neu and zweit["unsicher"] and zweit["doppelt_von"] == erst["id"]
    assert any("Vielleicht doppelt" in g for g in zweit["gruende"])
    anders, _ = S.beleg_hinzufuegen(tmp_path, S.beleg_aus_text(text.replace("320", "321")), "kennung-3")
    assert "doppelt_von" not in anders


def test_angaben_setzen_und_pruefen(tmp_path):
    a = S.angaben_setzen(tmp_path, 2026, arbeitstage=220, entfernung_km=18.5, familienstand="Verheiratet",
                         kinder=None)
    assert a["arbeitstage"] == 220 and a["entfernung_km"] == 18.5 and a["familienstand"] == "verheiratet"
    assert a["mit_auto"] is True and a["kinder"] == 0          # Standardwerte
    assert "arbeitstage" not in S.angaben(tmp_path, 2025)                 # je Jahr getrennt
    with pytest.raises(S.SteuerFehler, match="366"):
        S.angaben_setzen(tmp_path, 2026, homeoffice_tage=400)
    with pytest.raises(S.SteuerFehler, match="negativ"):
        S.angaben_setzen(tmp_path, 2026, entfernung_km=-3)


# ====================================================================== Einlesen
def _text_pdf(zeilen: list[str]) -> bytes:
    inhalt = b"BT /F1 11 Tf 50 800 Td (" + zeilen[0].encode("latin-1") + b") Tj\n" + b"".join(
        b"0 -14 Td (" + z.encode("latin-1") + b") Tj\n" for z in zeilen[1:]) + b"ET"
    objekte = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 5 0 R >> >> "
               b"/Contents 4 0 R >>",
               b"<< /Length %d >>\nstream\n" % len(inhalt) + inhalt + b"\nendstream",
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    aus = bytearray(b"%PDF-1.4\n")
    stellen = []
    for i, k in enumerate(objekte, 1):
        stellen.append(len(aus))
        aus += b"%d 0 obj\n" % i + k + b"\nendobj\n"
    xref = len(aus)
    aus += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objekte) + 1)
    aus += b"".join(b"%010d 00000 n \n" % s for s in stellen)
    aus += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objekte) + 1, xref)
    return bytes(aus)


def _belegordner(tmp_path: Path) -> Path:
    o = tmp_path / "Belege"
    (o / "2026").mkdir(parents=True)
    (o / "laptop.txt").write_text("MediaMarkt\nRechnungsdatum 10.01.2026\nLaptop 899,00 EUR\nGesamt 899,00 EUR",
                                  encoding="utf-8")
    (o / "2026" / "maler.pdf").write_bytes(_text_pdf(["Malerbetrieb Huber", "Rechnungsdatum 02.05.2026",
                                                      "Lohnanteil 400,00 EUR", "Gesamtbetrag 650,00 EUR"]))
    (o / "kassenbon.jpg").write_bytes(b"\xff\xd8kein echtes bild")
    (o / "kassenbon.txt").write_text("Apotheke\n05.06.2026\nZuzahlung Rezept 10,00 EUR", encoding="utf-8")
    (o / "foto_spende.png").write_bytes(b"\x89PNG kein echtes bild")
    (o / "Aufstellung_2026.txt").write_text("eigene Ausgabe - nie als Beleg", encoding="utf-8")
    (o / "notiz.docx").write_bytes(b"PK")
    return o


def test_ordner_einlesen_mit_beilage_text_und_ocr(tmp_path):
    o = _belegordner(tmp_path)
    gesehen = []

    def ocr(pfade):
        gesehen.extend(Path(p).name for p in pfade)
        return {str(p): "UNICEF\n12.12.2026\nSpende 50,00 EUR" for p in pfade}

    r = S.belege_einlesen(tmp_path, o, ocr=ocr)
    namen = sorted(Path(b["datei"]).name for b in r["neu"])
    assert namen == ["foto_spende.png", "kassenbon.jpg", "laptop.txt", "maler.pdf"]
    assert gesehen == ["foto_spende.png"]                       # das Bild mit .txt daneben braucht keine OCR
    kat = {Path(b["datei"]).name: b["kategorie"] for b in r["neu"]}
    assert kat == {"foto_spende.png": "spenden", "kassenbon.jpg": "agb_krankheit", "laptop.txt": "wk_arbeitsmittel",
                   "maler.pdf": "hn_handwerker"}
    maler = next(b for b in r["neu"] if b["datei"].endswith("maler.pdf"))
    assert maler["lohnanteil"] == 400.0 and maler["betrag"] == 650.0
    assert r["uebersprungen"] == 2                              # docx + eigene Ausgabe
    r2 = S.belege_einlesen(tmp_path, o, ocr=ocr)
    assert r2["neu"] == [] and r2["schon_da"] == 4


def test_ordner_ohne_ocr_markiert_unlesbar(tmp_path):
    o = tmp_path / "B"
    o.mkdir()
    (o / "foto.png").write_bytes(b"\x89PNG")
    r = S.belege_einlesen(tmp_path, o, ocr=None)
    assert r["unlesbar"] == ["foto.png"]
    b = r["neu"][0]
    assert b["unsicher"] and any("Kein Text" in g for g in b["gruende"])


def test_ocr_fehler_stuerzt_nicht_ab(tmp_path):
    o = tmp_path / "B"
    o.mkdir()
    (o / "foto.png").write_bytes(b"\x89PNG")

    def kaputt(_pfade):
        raise SD.GeraetFehler("Texterkennung fehlt")

    r = S.belege_einlesen(tmp_path, o, ocr=kaputt)
    assert r["unlesbar"] == ["foto.png"] and "Texterkennung" in r["fehler"][0]


def test_belegliste_der_belegordnung(tmp_path):
    pfad = tmp_path / "data" / "modi" / "belegordnung.json"
    pfad.parent.mkdir(parents=True)
    pfad.write_text(json.dumps({"belege": [{"id": 1, "name": "Fachbuch Python", "datum": "2026-03-01", "betrag": 39.9},
                                           {"id": 2, "name": "Caritas Spende", "datum": "15.11.2026",
                                            "betrag": "25,00"}]}), encoding="utf-8")
    r = S.belege_einlesen(tmp_path, None, aus_belegliste=True)
    assert [(b["kategorie"], b["betrag"], b["datum"]) for b in r["neu"]] == [
        ("wk_arbeitsmittel", 39.9, "2026-03-01"), ("spenden", 25.0, "2026-11-15")]
    assert S.belege_einlesen(tmp_path, None, aus_belegliste=True)["schon_da"] == 2


def test_ordner_fehlt(tmp_path):
    with pytest.raises(S.SteuerFehler, match="gibt es nicht"):
        S.belege_einlesen(tmp_path, tmp_path / "fehlt")


# ====================================================================== Aufstellung
def _szenario(root: Path, jahr: int = 2026) -> None:
    S.angaben_setzen(root, jahr, arbeitstage=200, entfernung_km=25, homeoffice_tage=40, kinder=1,
                     gesamtbetrag_einkuenfte=40000)
    for text in (
        "MediaMarkt\n10.01.2026\nLaptop Gesamt 899,00 EUR",
        "IHK Akademie\n02.02.2026\nSeminar Teilnahmegeb\u00fchr 450,00 EUR",
        "ver.di Gewerkschaft Beitrag\n01.03.2026\nGesamt 240,00 EUR",
        "ARAL Tankstelle\n04.03.2026\nSUMME EUR 70,00",
        "Kita Sonnenschein\n31.03.2026\nElternbeitrag Gesamt 3.000,00 EUR",
        "UNICEF\n12.12.2026\nZuwendungsbest\u00e4tigung Spende 500,00 EUR",
        "SPD\n12.12.2026\nParteispende Spende 100,00 EUR",
        "Zahnarztpraxis\n20.06.2026\nEigenanteil Zahnersatz Gesamt 3.000,00 EUR",
        "Malerbetrieb Huber\n02.05.2026\nLohnanteil 400,00 EUR\nGesamtbetrag 650,00 EUR",
        "Gartenpflege Gr\u00fcn\n03.05.2026\nRasenm\u00e4hen Gesamt 300,00 EUR",
        "Netflix\n05.05.2026\nGesamt 13,99 EUR",
        "Sparkasse Kontof\u00fchrung\n31.12.2026\nGesamt 60,00 EUR",
        "Laptop Tasche\n10.01.2025\nGesamt 49,00 EUR",
    ):
        S.beleg_hinzufuegen(root, S.beleg_aus_text(text))


def test_aufstellung_rechnet_je_anlage(tmp_path):
    _szenario(tmp_path)
    a = S.aufstellung(tmp_path, 2026)
    bl = {b["anlage"]: b for b in a["anlagen"]}
    n = bl["Anlage N"]
    titel = {x["titel"]: x["betrag"] for x in n["posten"]}
    assert titel["Entfernungspauschale"] == 1900.0                  # 200 x 25 x 0,38
    assert titel["Homeoffice-Pauschale"] == 240.0
    assert titel["Arbeitsmittel"] == 899.0 and titel["Fortbildung"] == 450.0
    assert titel["Kontof\u00fchrung (Pauschale)"] == 16.0
    assert titel["Gewerkschafts-/Berufsverbandsbeitr\u00e4ge"] == 240.0
    assert n["summe"] == 3745.0
    assert n["wirkt"] == 3745.0                                     # ueber dem Pauschbetrag
    assert bl["Anlage Sonderausgaben"]["summe"] == 600.0             # 500 Spende + 100 Partei
    assert bl["Anlage Kind"]["posten"][0]["betrag"] == 2400.0        # 80 Prozent von 3.000
    agb = bl["Anlage Au\u00dfergew\u00f6hnliche Belastungen"]
    assert agb["summe"] == 3000.0 and agb["zumutbar"] == 1046.6 and agb["wirkt"] == 1953.4   # 1 Kind: 2/3/4 %
    hn = bl["Anlage Haushaltsnahe Aufwendungen"]
    assert hn["ermaessigung"] == 80.0                                # 20 Prozent von 400; Gartenpflege ohne Lohn
    assert any("ohne Lohnanteil" in h for h in hn["hinweise"])
    assert a["anderes_jahr"] == 1
    nicht = {b["beschreibung"] for b in a["nicht_angesetzt"]}
    assert {"ARAL Tankstelle", "Netflix", "Sparkasse Kontof\u00fchrung"} <= nicht


def test_aufstellung_2025_gewerkschaft_im_pauschbetrag_und_oepnv(tmp_path):
    S.angaben_setzen(tmp_path, 2025, arbeitstage=100, entfernung_km=5)
    S.beleg_hinzufuegen(tmp_path, S.beleg_aus_text("Deutschlandticket Jahresabo\n01.01.2025\nGesamt 588,00 EUR"))
    S.beleg_hinzufuegen(tmp_path, S.beleg_aus_text("Gewerkschaft IG Metall\n01.01.2025\nGesamt 300,00 EUR"))
    a = S.aufstellung(tmp_path, 2025)
    n = a["anlagen"][0]
    titel = [x["titel"] for x in n["posten"]]
    assert titel[0].startswith("Bus/Bahn")                          # 588 > 100 x 5 x 0,30 = 150
    assert n["summe"] == 588.0 + 16.0 + 300.0
    assert n["wirkt"] == 1230.0                                     # 2025: Gewerkschaft steckt im Pauschbetrag
    assert any("nicht \u00fcber dem Arbeitnehmer-Pauschbetrag" in h for h in n["hinweise"])


def test_aufstellung_leer_und_ohne_arbeitnehmer(tmp_path):
    a = S.aufstellung(tmp_path, 2026)
    assert a["anlagen"][0]["anlage"] == "Anlage N" and a["belege"] == []
    S.angaben_setzen(tmp_path, 2026, arbeitnehmer=False)
    S.beleg_hinzufuegen(tmp_path, S.beleg_aus_text("Laptop\n01.02.2026\nGesamt 500,00 EUR"))
    a = S.aufstellung(tmp_path, 2026)
    assert all(b["anlage"] != "Anlage N" for b in a["anlagen"])
    assert any("E\u00dcR" in h for h in a["hinweise"])
    assert a["nicht_angesetzt"]


def test_markdown_csv_checkliste(tmp_path):
    _szenario(tmp_path)
    S.beleg_hinzufuegen(tmp_path, S.beleg_aus_text("=HYPERLINK(\"http://boese\") | Laptop\n01.02.2026\n"
                                                   "Gesamt 10,00 EUR"))
    a = S.aufstellung(tmp_path, 2026)
    md = S.aufstellung_markdown(a)
    assert "## Anlage N" in md and "Ohne Gew\u00e4hr" in md and "\u00a735a" in md
    assert '| =HYPERLINK("http://boese") / Laptop |' in md             # Pipe aus Fremdtext entschaerft
    csv_text = S.belege_csv(a)
    zeilen = csv_text.splitlines()
    assert zeilen[0].startswith("Nr;Datum;Beleg;Kategorie;Anlage;Betrag EUR")
    assert "899,00" in csv_text
    assert "'=HYPERLINK" in csv_text and ";=HYPERLINK" not in csv_text
    cl = S.checkliste_markdown(a)
    for anlage in ("Anlage N", "Anlage Kind", "Anlage Sonderausgaben", "Anlage Haushaltsnahe Aufwendungen"):
        assert f"## {anlage}" in cl
    assert "Nova gibt nichts ab" in cl and "31.07.2027" in cl and "Belegabruf" in cl
    assert "Zeile " not in cl                                       # keine Zeilennummern behaupten
    assert "Vorher kl\u00e4ren" in cl


def test_dateien_schreiben(tmp_path):
    _szenario(tmp_path)
    pfade = S.dateien_schreiben(S.aufstellung(tmp_path, 2026), tmp_path / "aus")
    assert pfade["csv"].read_bytes().startswith(b"\xef\xbb\xbf")     # BOM fuer Excel
    assert pfade["aufstellung"].read_text(encoding="utf-8").startswith("# Steuer-Aufstellung 2026")
    assert pfade["checkliste"].exists()
    assert "Anlage N" in S.kurzbericht(S.aufstellung(tmp_path, 2026))


# ====================================================================== Werkzeug
def _pm(ws: Path, antworten=None) -> PermissionManager:
    gefragt = []

    def bestaetigen(text, risk):
        gefragt.append((int(risk), text))
        return True if antworten is None else antworten.pop(0)

    pm = PermissionManager(PermissionSettings(), workspace_root=ws, confirm_fn=bestaetigen)
    pm.gefragt = gefragt
    return pm


def _ctx(tmp_path, antworten=None):
    root = tmp_path / "nova"
    ws = tmp_path / "arbeit"
    root.mkdir()
    ws.mkdir()
    return ToolContext(permissions=_pm(ws, antworten), extra={"app_root": root}), root, ws


def test_werkzeug_registriert_und_beschreibung():
    reg = ToolRegistry()
    register(reg)
    t = reg.get("steuererklaerung")
    assert t is not None and t.liefert_fremdinhalt
    assert "NIE" in t.description and "ohne Gew\u00e4hr" in t.description


def test_werkzeug_text_einlesen_belege_korrigieren(tmp_path):
    ctx, root, _ws = _ctx(tmp_path)
    t = SteuererklaerungTool()
    out = t.run(ctx, "belege_einlesen", text="Schornsteinfeger Kehr\n02.03.2026\nGesamt 95,00 EUR")
    assert "Beleg eingetragen" in out and "UNSICHER" in out
    assert "#1" in t.run(ctx, "belege", jahr=2026)
    out = t.run(ctx, "korrigieren", id=1, lohnanteil=60)
    assert "Lohnanteil 60,00" in out and "gepr\u00fcft" in out
    assert "Welcher Beleg" in t.run(ctx, "korrigieren")
    assert "Unbekannte Kategorie" in t.run(ctx, "korrigieren", id=1, kategorie="urlaub")
    assert "entfernt" in t.run(ctx, "entfernen", id=1)
    assert ctx.permissions.gefragt and ctx.permissions.gefragt[-1][0] == int(Risk.MODERATE)


def test_werkzeug_standardordner_und_fehlender_ordner(tmp_path):
    ctx, _root, ws = _ctx(tmp_path)
    t = SteuererklaerungTool()
    assert "Wo liegen die Belege" in t.run(ctx, "belege_einlesen")
    (ws / "Belege").mkdir()
    (ws / "Belege" / "a.txt").write_text("Fachbuch\n01.02.2026\nGesamt 29,90 EUR", encoding="utf-8")
    (ws / "Scans").mkdir()
    (ws / "Scans" / "b.txt").write_text("UNICEF Spende\n01.03.2026\nGesamt 20,00 EUR", encoding="utf-8")
    out = t.run(ctx, "belege_einlesen")
    assert out.startswith("2 neue(r) Beleg(e)")


def test_werkzeug_ordner_ausserhalb_gesperrt(tmp_path):
    ctx, _root, _ws = _ctx(tmp_path)
    draussen = tmp_path / "draussen"
    draussen.mkdir()
    with pytest.raises(PermissionError_):
        SteuererklaerungTool().run(ctx, "belege_einlesen", ordner=str(draussen))


def test_werkzeug_angaben(tmp_path):
    ctx, _root, _ws = _ctx(tmp_path)
    t = SteuererklaerungTool()
    out = t.run(ctx, "angaben", jahr=2026, arbeitstage=220, entfernung_km=30, homeoffice_tage=20)
    assert "gespeichert" in out and "2.508,00 \u20ac" in out and "120,00 \u20ac" in out
    assert "Angaben 2026:" in t.run(ctx, "angaben", jahr=2026)
    assert "Steuerjahr 1999" in t.run(ctx, "angaben", jahr=1999)


def test_werkzeug_aufstellung_schreibt_in_arbeitsordner_mit_rueckfrage(tmp_path):
    ctx, root, ws = _ctx(tmp_path)
    _szenario(root)
    out = SteuererklaerungTool().run(ctx, "aufstellung", jahr=2026)
    ziel = ws / "Steuererklaerung_2026"
    assert (ziel / "Aufstellung_2026.md").exists() and (ziel / "Belege_2026.csv").exists()
    assert (ziel / "ELSTER_Checkliste_2026.md").exists()
    assert "Anlage N" in out and "Im Arbeitsordner" in out and "unsicher" in out
    assert any(r == int(Risk.MODERATE) and "Steuer-Aufstellung 2026" in txt for r, txt in ctx.permissions.gefragt)


def test_werkzeug_aufstellung_abgelehnt_schreibt_nichts(tmp_path):
    ctx, root, ws = _ctx(tmp_path, antworten=[False])
    _szenario(root)
    with pytest.raises(PermissionError_):
        SteuererklaerungTool().run(ctx, "aufstellung", jahr=2026)
    assert not (ws / "Steuererklaerung_2026").exists()


def test_werkzeug_checkliste(tmp_path):
    ctx, root, _ws = _ctx(tmp_path)
    _szenario(root)
    out = SteuererklaerungTool().run(ctx, "checkliste", jahr=2026)
    assert out.startswith("# ELSTER-Checkliste 2026") and "Gespeichert:" in out


def test_werkzeug_ohne_datenordner():
    out = SteuererklaerungTool().run(ToolContext(permissions=None), "belege")
    assert "nicht verf\u00fcgbar" in out


def test_quelltexte_sind_ascii():
    wurzel = Path(__file__).resolve().parent.parent
    for rel in ("assistant/steuererklaerung.py", "assistant/tools/steuererklaerung_tool.py",
                "tests/test_steuererklaerung.py"):
        assert all(b < 128 for b in (wurzel / rel).read_bytes()), rel
