"""Tests fuer die tiefen Themen-Modi (assistant/modi/).

Der Kern der Sache: die Rechenkerne muessen exakt sein. Ein Modus, der Fristen oder Betraege
falsch rechnet, ist schlimmer als einer ohne Rechner.
"""
from __future__ import annotations

import datetime as dt
import json
from decimal import Decimal

import pytest

from assistant import rollen
from assistant.modi import faehigkeiten, hat_tiefe, kurzstand, prompt_block, schluessel
from assistant.modi import fristenbuch as FR
from assistant.modi import kassenbuch as KA
from assistant.modi import tagesanker as TA

HEUTE = dt.date(2026, 12, 8)


# ---------------------------------------------------------------- Fristenbuch

def test_datum_lesen_formate():
    assert FR.datum_lesen("24.12.2026") == dt.date(2026, 12, 24)
    assert FR.datum_lesen("2026-12-24") == dt.date(2026, 12, 24)
    assert FR.datum_lesen("heute", HEUTE) == HEUTE
    assert FR.datum_lesen("morgen", HEUTE) == dt.date(2026, 12, 9)


def test_datum_lesen_unsinn_klare_fehlermeldung():
    with pytest.raises(ValueError):
        FR.datum_lesen("irgendwann")


def test_monate_addieren_klemmt_auf_monatsletzten():
    assert FR.monate_addieren(dt.date(2026, 1, 31), 1) == dt.date(2026, 2, 28)
    assert FR.monate_addieren(dt.date(2028, 1, 31), 1) == dt.date(2028, 2, 29)   # Schaltjahr
    assert FR.monate_addieren(dt.date(2026, 12, 15), 1) == dt.date(2027, 1, 15)
    assert FR.monate_addieren(dt.date(2026, 3, 31), -1) == dt.date(2026, 2, 28)


def test_frist_ende_widerspruch_ein_monat():
    # 08.12.2026 + 1 Monat = 08.01.2027 (ein Freitag) - keine Verschiebung
    assert FR.frist_ende("08.12.2026", "widerspruch") == dt.date(2027, 1, 8)


def test_frist_ende_schiebt_wochenende_auf_montag():
    # 01.01.2027 ist ein Freitag; 14 Tage spaeter = 15.01.2027, ebenfalls Freitag.
    # 30 Tage: 31.01.2027 ist ein Sonntag -> Montag 01.02.2027
    assert FR.frist_ende("01.01.2027", "eigene", anzahl=30, einheit="tage") == dt.date(2027, 2, 1)
    ohne = FR.frist_ende("01.01.2027", "eigene", anzahl=30, einheit="tage", verschieben=False)
    assert ohne == dt.date(2027, 1, 31)


def test_frist_ende_wochen_und_eigene_angaben():
    assert FR.frist_ende("08.12.2026", "kuendigung") == dt.date(2027, 1, 5)      # 4 Wochen
    assert FR.frist_ende("08.12.2026", "eigene", anzahl=3, einheit="tage") == dt.date(2026, 12, 11)


def test_tage_bis_und_werktage():
    assert FR.tage_bis("10.12.2026", HEUTE) == 2
    assert FR.tage_bis("08.12.2026", HEUTE) == 0
    assert FR.tage_bis("01.12.2026", HEUTE) == -7
    # 08.12.2026 (Di) bis 15.12.2026 (Di) = 5 Werktage
    assert FR.werktage_bis("15.12.2026", HEUTE) == 5


def test_ampel_grenzen():
    assert FR.ampel(0) == "rot"
    assert FR.ampel(2) == "rot"
    assert FR.ampel(3) == "gelb"
    assert FR.ampel(13) == "gelb"
    assert FR.ampel(14) == "gruen"


def test_jahresuebersicht_sortiert_und_filtert():
    posten = [{"titel": "B", "faellig": "20.12.2026"},
              {"titel": "A", "faellig": "10.12.2026"},
              {"titel": "Alt", "faellig": "10.12.2025"}]
    zeilen = FR.jahresuebersicht(posten, 2026, HEUTE)
    assert [z["titel"] for z in zeilen] == ["A", "B"]
    assert zeilen[0]["tage"] == 2 and zeilen[0]["ampel"] == "rot"


def test_naechste_ignoriert_erledigte():
    posten = [{"titel": "weg", "faellig": "09.12.2026", "erledigt": "ja"},
              {"titel": "dran", "faellig": "12.12.2026"}]
    assert FR.naechste(posten, HEUTE)["titel"] == "dran"
    assert FR.naechste([], HEUTE) is None


def test_unterlagen_luecken():
    posten = [{"titel": "X", "unterlagen": [{"was": "Ausweis", "da": "ja"}, {"was": "Antrag"}]}]
    assert FR.unterlagen_luecken(posten) == [{"titel": "X", "fehlt": ["Antrag"]}]


def test_betrag_deutsch_rundet_auf_cent():
    assert FR.betrag_deutsch("1234.5") == "1.234,50 EUR"
    assert FR.betrag_deutsch(0.005) == "0,01 EUR"


def test_ics_enthaelt_termin_und_warnung():
    text = FR.ics([{"titel": "Steuer", "faellig": "31.12.2026"}], heute=HEUTE)
    assert "BEGIN:VCALENDAR" in text and "END:VCALENDAR" in text
    assert "DTSTART;VALUE=DATE:20261231" in text
    assert "TRIGGER:-P14D" in text


def test_checkliste_zeigt_kontrollkaestchen():
    text = FR.checkliste([{"titel": "Antrag", "faellig": "20.12.2026",
                           "unterlagen": [{"was": "Ausweis", "da": "ja"}, "Foto"]}], HEUTE)
    assert "[x] Ausweis" in text and "[ ] Foto" in text


# ---------------------------------------------------------------- Kassenbuch

def test_betrag_akzeptiert_komma_und_tausenderpunkt():
    assert KA.betrag("12,50") == Decimal("12.50")
    assert KA.betrag("1.234,56") == Decimal("1234.56")
    assert KA.betrag(-3) == Decimal("-3.00")


def test_summe_doppelblick_stimmt():
    pruefung = KA.summe_doppelt(["10,10", "20,20", "0,10"])
    assert pruefung["ok"] is True
    assert pruefung["vorwaerts"] == pruefung["rueckwaerts"] == "30.40"
    assert Decimal(pruefung["differenz"]) == Decimal("0")


def test_summe_je_kategorie_und_salden():
    posten = [{"betrag": "-10,00", "kategorie": "Essen"},
              {"betrag": "-5,50", "kategorie": "Essen"},
              {"betrag": "2000,00", "kategorie": "Gehalt"}]
    assert KA.summe_je_kategorie(posten)["Essen"] == Decimal("-15.50")
    assert KA.ausgaben_summe(posten) == Decimal("15.50")
    assert KA.einnahmen_summe(posten) == Decimal("2000.00")


def test_median_und_ausreisser():
    assert KA.median([1, 2, 3]) == Decimal("2.00")
    assert KA.median([1, 2, 3, 4]) == Decimal("2.50")
    # Median der Betraege = 10 -> alles ueber 30 ist Ausreisser
    posten = [{"betrag": "-10,00"}, {"betrag": "-10,00"}, {"betrag": "-10,00"},
              {"betrag": "-10,00"}, {"betrag": "-500,00", "titel": "Fernseher"}]
    treffer = KA.ausreisser(posten)
    assert len(treffer) == 1 and treffer[0]["titel"] == "Fernseher"


def test_ausreisser_erst_ab_vier_buchungen():
    assert KA.ausreisser([{"betrag": "-500,00"}, {"betrag": "-1,00"}]) == []


def test_tage_im_monat_und_rest():
    assert KA.tage_im_monat("2026-02") == 28
    assert KA.tage_im_monat("2028-02") == 29
    stand = KA.restbudget_woche(400, 250, "2026-12", dt.date(2026, 12, 8))
    assert stand["rest"] == "150.00"
    assert Decimal(stand["je_woche"]) > 0
    assert stand["prozent"] == "62.5"
    assert stand["ueberzogen"] is False


def test_restbudget_woche_ueberzogen():
    stand = KA.restbudget_woche(100, 130, "2026-12", dt.date(2026, 12, 8))
    assert stand["ueberzogen"] is True and Decimal(stand["je_woche"]) < 0


def test_monatsbericht_erkennt_ueberzogenes_budget():
    posten = [{"betrag": "-60,00", "kategorie": "Essen", "datum": "2026-12-02"},
              {"betrag": "-60,00", "kategorie": "Essen", "datum": "2026-12-03"}]
    bericht = KA.monatsbericht(posten, {"Essen": 100}, "2026-12")
    assert bericht["ausgaben"] == "120.00"
    assert bericht["kategorien"]["Essen"]["ueberzogen"] is True
    assert bericht["kategorien"]["Essen"]["prozent"] == "120.0"


def test_csv_text_hat_summe_und_komma():
    text = KA.csv_text([{"datum": "2026-12-02", "titel": "Brot", "kategorie": "Essen", "betrag": "-3,50"}])
    assert "Brot" in text and "-3,50" in text
    assert text.splitlines()[-1].startswith(";Summe;")


# ---------------------------------------------------------------- Tagesanker

def test_minuten_und_uhrzeit():
    assert TA.minuten("07:30") == 450
    assert TA.uhrzeit(450) == "07:30"
    assert TA.dauer_text(85) == "1 h 25 min"
    assert TA.dauer_text(120) == "2 h"
    with pytest.raises(ValueError):
        TA.minuten("halb acht")


def test_zusammenfassen_verschmilzt_ueberlappung():
    bloecke = [{"von": "09:00", "bis": "10:00"}, {"von": "09:30", "bis": "11:00"}]
    assert TA.zusammenfassen(bloecke) == [{"von": "09:00", "bis": "11:00", "minuten": 120}]


def test_frei_rechnet_luecken_und_rest():
    lage = TA.frei("08:00", "18:00", [{"von": "09:00", "bis": "10:00"},
                                      {"von": "10:00", "bis": "11:00"}])
    assert lage["fenster_minuten"] == 600
    assert lage["belegt_minuten"] == 120
    assert lage["frei_minuten"] == 480
    assert [l["von"] for l in lage["luecken"]] == ["08:00", "11:00"]
    assert lage["ueberbucht"] is False


def test_frei_meldet_ueberbuchung():
    bloecke = [{"von": "08:00", "bis": "15:00"}, {"von": "15:00", "bis": "20:00"}]
    lage = TA.frei("08:00", "18:00", bloecke)
    assert lage["ueberbucht"] is True
    assert lage["ausserhalb"] == ["15:00-20:00"]


def test_passt_erkennt_zu_viele_aufgaben():
    ergebnis = TA.passt([{"minuten": 60}, {"minuten": 60}], "10:00", "11:00")
    assert ergebnis["passt"] is False
    assert ergebnis["ueber_minuten"] == 60


def test_nach_ort_buendelt_und_sortiert():
    gruppen = TA.nach_ort([{"was": "B", "von": "14:00", "bis": "15:00", "ort": "Stadt"},
                           {"was": "A", "von": "09:00", "bis": "10:00", "ort": "Stadt"},
                           {"was": "C", "von": "11:00", "bis": "12:00"}])
    assert [x["was"] for x in gruppen["Stadt"]] == ["A", "B"]
    assert "ohne Ort" in gruppen


def test_tageskarte_und_ics():
    bloecke = [{"was": "Arzt", "von": "09:00", "bis": "10:00", "ort": "Praxis"}]
    karte = TA.tageskarte("08:00", "12:00", bloecke, "08.12.2026")
    assert "08.12.2026" in karte and "Arzt" in karte and "[ ] 09:00-10:00" in karte
    text = TA.ics(bloecke, dt.date(2026, 12, 8))
    assert "DTSTART:20261208T090000" in text and "TRIGGER:-PT5M" in text


# ---------------------------------------------------------------- Rechnungsbuch

KB = __import__("assistant.modi.rechnungsbuch", fromlist=["x"])


def test_brutto_weist_steuer_getrennt_aus():
    r = KB.brutto("100,00", "19")
    assert r["steuer"] == "19.00" and r["brutto"] == "119.00"
    assert KB.brutto("9,99", "7")["steuer"] == "0.70"          # 0,6993 kaufmaennisch gerundet


def test_positions_summe_stimmt_und_ist_doppelt():
    assert KB.positions_summe([{"betrag": "10,00"}, {"betrag": "2,50"}]) == Decimal("12.50")


def test_faellig_am_rutscht_auf_montag():
    # 31.01.2027 ist Sonntag -> Montag, 01.02.2027
    assert KB.faellig_am("17.01.2027", 14) == dt.date(2027, 2, 1)
    assert KB.faellig_am("17.01.2027", 14, verschieben=False) == dt.date(2027, 1, 31)


def test_verzugstage_und_mahnstufe():
    rechnung = {"faellig": "01.12.2026"}
    assert KB.verzugstage(rechnung, HEUTE) == 7
    assert KB.mahnstufe(0) == 0 and KB.mahnstufe(7) == 1
    assert KB.mahnstufe(20) == 2 and KB.mahnstufe(45) == 3


def test_offen_und_offene_posten_mit_summe():
    rechnungen = [{"nummer": "1", "brutto": "100,00", "bezahlt": "40,00", "faellig": "01.12.2026"},
                  {"nummer": "2", "brutto": "50,00", "faellig": "20.12.2026"},
                  {"nummer": "3", "brutto": "80,00", "bezahlt": "80,00"}]
    lage = KB.offene_posten(rechnungen, HEUTE)
    assert lage["anzahl"] == 2 and lage["summe"] == "110.00"
    assert lage["ueberfaellig"] == 1                          # nur Nr. 1 ist vorbei
    assert lage["posten"][0]["nummer"] == "1"                 # nach Verzug sortiert


def test_offen_wird_nie_negativ():
    assert KB.offen({"brutto": "50,00", "bezahlt": "80,00"}) == Decimal("0.00")


def test_skonto_rechnet_abzug_und_hinweis():
    ergebnis = KB.skonto_gewinn({"brutto": "1000,00", "faellig": "20.12.2026"}, "2", 10, HEUTE)
    assert ergebnis["abzug"] == "20.00"
    assert ergebnis["nutzbar"] is True
    assert ergebnis["jahreszins_hinweis"]                       # Hinweis statt Zusage


def test_doppelte_und_fehlende_nummern():
    ergebnis = KB.doppelte_nummern([{"nummer": "1"}, {"nummer": "2"}, {"nummer": "1"}, {"nummer": "4"}])
    assert ergebnis["doppelt"] == ["1"]
    assert ergebnis["fehlend"] == ["3"]


def test_jahressumme_kontrolle():
    rechnungen = [{"datum": "2026-05-01", "brutto": "100,00", "bezahlt": "100,00"},
                  {"datum": "2026-06-01", "brutto": "200,00", "bezahlt": "50,00"}]
    summe = KB.jahressumme(rechnungen, 2026)
    assert summe["brutto"] == "300.00" and summe["offen"] == "150.00"
    assert summe["stimmt"] is True


def test_mahnung_entwurf_nennt_betrag_und_verzug():
    text = KB.mahnung_entwurf({"nummer": "4711", "brutto": "99,90", "faellig": "01.12.2026",
                               "datum": "17.11.2026"}, HEUTE)
    assert "4711" in text and "99,90 EUR" in text and "7 Tagen" in text


# ---------------------------------------------------------------- Modus-Rahmen

def test_fachmodi_registriert():
    # Batch 1 (fristenbuch, kassenbuch, rechnungsbuch, tagesanker) + Batch 2 (belegordnung, zielrechner).
    assert schluessel() == ["belegordnung", "fristenbuch", "kassenbuch", "rechnungsbuch", "tagesanker",
                            "zielrechner"]
    assert hat_tiefe("rechnungsbuch") and not hat_tiefe("coder")


def test_speicher_traegt_ein_und_vergibt_nummern(tmp_path):
    buch = FR.Fristenbuch(tmp_path)
    a = buch.eintragen({"titel": "Steuer", "faellig": "31.12.2026"})
    b = buch.eintragen({"titel": "Miete", "faellig": "01.01.2027"})
    assert (a["id"], b["id"]) == (1, 2)
    assert [p["titel"] for p in buch.liste()] == ["Steuer", "Miete"]
    assert buch.entfernen(1) is True
    assert [p["titel"] for p in buch.liste()] == ["Miete"]
    assert buch.entfernen(99) is False


def test_gespeicherte_daten_landen_wirklich_auf_der_platte(tmp_path):
    buch = KA.Kassenbuch(tmp_path)
    buch.eintragen({"betrag": "-3,50", "kategorie": "Essen", "datum": "2026-12-02"})
    datei = tmp_path / "data" / "modi" / "kassenbuch.json"
    assert datei.exists()
    assert json.loads(datei.read_text(encoding="utf-8"))["posten"][0]["kategorie"] == "Essen"


def test_kurzstand_ist_echt_und_nicht_leer(tmp_path):
    buch = FR.Fristenbuch(tmp_path)
    assert "keine" in buch.kurzstand().lower()
    buch.eintragen({"titel": "Steuer", "faellig": (dt.date.today() + dt.timedelta(days=5)).isoformat()})
    stand = buch.kurzstand()
    assert "Steuer" in stand and "in 5 Tagen" in stand
    felder = buch.stand_felder()
    assert felder["kennzahlen"] and felder["kennzahlen"][0]["wert"] == 1


def test_prompt_block_enthaelt_rechenkern_werkzeuge_und_stand(tmp_path):
    block = FR.Fristenbuch(tmp_path).prompt_block()
    assert "Fristenbuch" in block
    assert "frist_ende" in block              # Rechenkern genannt
    assert "datum_rechnen" in block           # Werkzeug genannt
    assert "ARBEITSREIHENFOLGE" in block and "GRENZEN" in block
    assert "Werte, Grenzen und Sicherheitsregeln" in block


def test_faehigkeiten_liefert_die_fachdetails(tmp_path):
    daten = faehigkeiten(tmp_path, "tagesanker")
    assert daten["beruf"] and daten["rechenkern"] and daten["ablauf"] and daten["ausgaben"]
    assert daten["stand"]["titel"] == "Tagesanker"


def test_rollen_prompt_nutzt_den_tiefen_block(tmp_path):
    rollen.setzen(tmp_path, "fristenbuch")
    block = rollen.prompt_block(tmp_path)
    assert "THEMEN-MODUS: Fristenbuch" in block
    assert "Zusatzpunkte, die du dabei mit abdeckst" not in block   # duenne Variante ersetzt
    rollen.aus(tmp_path)
    assert rollen.prompt_block(tmp_path) == ""


def test_rolle_ohne_rechenkern_bleibt_duenn(tmp_path):
    rollen.setzen(tmp_path, "coder")
    block = rollen.prompt_block(tmp_path)
    assert "DEINE AKTUELLE ROLLE: Coder" in block
    assert rollen.kurzstand(tmp_path) == ""


def test_kurzstand_und_faehigkeiten_ueber_rollen(tmp_path):
    rollen.setzen(tmp_path, "kassenbuch")
    assert rollen.kurzstand(tmp_path)
    assert rollen.faehigkeiten(tmp_path)["schluessel"] == "kassenbuch"


def test_app_zeigt_fachstand_und_fachtiefe(tmp_path, monkeypatch):
    """Der Reiter muss den ECHTEN Stand und die Fachdetails liefern - sonst bleibt es Optik."""
    import assistant.premium as PM
    from assistant.app.controller import AppController
    from assistant.config import load_config

    monkeypatch.setattr(PM, "stufe", lambda *a, **k: "owner")
    monkeypatch.setattr(PM, "features", lambda *a, **k: None)
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    ctl = AppController(cfg, lambda *_: None)

    zustand = ctl.rollen_setzen("fristenbuch")
    assert zustand["ok"] is True
    tiefe = {x["schluessel"]: x["tiefe"] for x in zustand["rollen"]}
    assert tiefe["fristenbuch"] is True and tiefe["kassenbuch"] is True
    assert tiefe["coder"] is False
    assert zustand["aktiv_stand"]["lage"]                 # Kurzstand ist da
    assert zustand["aktiv_fach"]["beruf"]
    assert any("frist_ende" in x for x in zustand["aktiv_fach"]["rechenkern"])

    ohne = ctl.rollen_setzen("coder")
    assert ohne["aktiv_fach"] == {} and ohne["aktiv_stand"] == {}


def test_bau_rezept_nimmt_die_modi_mit():
    """Die Modi werden erst zur Laufzeit importiert - ohne Eintrag in ki.spec fehlen sie in der .exe."""
    from pathlib import Path

    spec = (Path(__file__).resolve().parent.parent / "packaging" / "ki.spec").read_text(encoding="utf-8")
    for name in ("assistant.modi", *[f"assistant.modi.{k}" for k in schluessel()]):
        assert f'"{name}"' in spec, name


def test_tagesanker_einstellungen_beeinflussen_kurzstand(tmp_path):
    anker = TA.Tagesanker(tmp_path)
    anker.eintragen({"was": "Arzt", "von": "09:00", "bis": "10:00"}, "bloecke")
    anker.sichern({**anker.laden(), "einstellungen": {"tag_start": "08:00", "tag_ende": "20:00"}})
    stand = anker.kurzstand()
    assert "1 Bloecke" in stand and "frei" in stand
