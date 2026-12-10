"""Tests fuer den Themen-Modus Belegordnung (assistant/modi/belegordnung.py).

Kern: der Abgleich muss eindeutig sein (jeder Eintrag hoechstens einmal), die Toleranzen muessen exakt
stimmen (1 Cent, 3 Tage) und Abo-Fristen duerfen nicht verrutschen.
"""
from __future__ import annotations

import pytest

from assistant.modi import belegordnung as BO


# ---------------------------------------------------------------- Toleranzen

def test_passt_genau():
    assert BO.passt({"betrag": 49.99, "datum": "2026-12-01"}, {"betrag": 49.99, "datum": "2026-12-01"})


def test_passt_ein_cent_abweichung():
    assert BO.passt({"betrag": 49.99, "datum": "2026-12-01"}, {"betrag": 50.00, "datum": "2026-12-01"})


def test_passt_zwei_cent_abweichung_nicht():
    assert not BO.passt({"betrag": 49.99, "datum": "2026-12-01"}, {"betrag": 50.01, "datum": "2026-12-01"})


def test_passt_drei_tage_abstand():
    assert BO.passt({"betrag": 10, "datum": "2026-12-01"}, {"betrag": 10, "datum": "2026-12-04"})


def test_passt_vier_tage_abstand_nicht():
    assert not BO.passt({"betrag": 10, "datum": "2026-12-01"}, {"betrag": 10, "datum": "2026-12-05"})


def test_passt_unsinn_ist_false():
    assert not BO.passt({"betrag": "abc", "datum": "2026-12-01"}, {"betrag": 10, "datum": "2026-12-01"})


# ---------------------------------------------------------------- Abgleich

def test_abgleich_findet_paar_und_luecken():
    belege = [{"betrag": 49.99, "datum": "2026-12-01", "empfaenger": "Shop A"}]
    zahlungen = [{"betrag": 49.99, "datum": "2026-12-02"},
                 {"betrag": 12.00, "datum": "2026-12-03"}]
    r = BO.abgleichen(belege, zahlungen)
    assert len(r["zugeordnet"]) == 1
    assert r["zugeordnet"][0]["tage_abstand"] == 1
    assert len(r["ohne_beleg"]) == 1 and r["summe_ohne_beleg"] == "12.00"
    assert r["ohne_zahlung"] == []


def test_abgleich_jeder_eintrag_nur_einmal():
    belege = [{"betrag": 10, "datum": "2026-12-01"}]
    zahlungen = [{"betrag": 10, "datum": "2026-12-01"}, {"betrag": 10, "datum": "2026-12-02"}]
    r = BO.abgleichen(belege, zahlungen)
    assert len(r["zugeordnet"]) == 1
    assert len(r["ohne_beleg"]) == 1


def test_abgleich_waehlt_den_naechsten_tag():
    belege = [{"betrag": 10, "datum": "2026-12-05"}]
    zahlungen = [{"betrag": 10, "datum": "2026-12-02"}, {"betrag": 10, "datum": "2026-12-05"}]
    r = BO.abgleichen(belege, zahlungen)
    assert r["zugeordnet"][0]["tage_abstand"] == 0


def test_abgleich_leere_listen():
    r = BO.abgleichen([], [])
    assert r["anzahl_belege"] == 0 and r["summe_ohne_beleg"] == "0.00"


def test_abgleich_beleg_ohne_zahlung_summe():
    r = BO.abgleichen([{"betrag": 25.50, "datum": "2026-12-01"},
                       {"betrag": 10.00, "datum": "2026-12-02"}], [])
    assert r["summe_ohne_zahlung"] == "35.50"


# ---------------------------------------------------------------- Abos

def test_kuendigungsfrist_rot():
    a = BO.kuendigungsfrist({"name": "Streaming", "verlaengert_am": "2026-12-15", "frist_tage": 30,
                             "betrag": 12.99, "zahlung_monate": 1}, heute="2026-12-09")
    assert a["frist"] == "2026-11-15"
    assert a["tage_bis_frist"] < 0 and a["ampel"] == "vorbei"


def test_kuendigungsfrist_gelb_und_jahreslast():
    a = BO.kuendigungsfrist({"name": "Fitness", "verlaengert_am": "2027-01-20", "frist_tage": 30,
                             "betrag": 30, "zahlung_monate": 1}, heute="2026-12-09")
    assert a["frist"] == "2026-12-21"
    assert a["tage_bis_frist"] == 12 and a["ampel"] == "gelb"
    assert a["jahreslast"] == "360.00"


def test_kuendigungsfrist_gruen():
    a = BO.kuendigungsfrist({"name": "Zeitung", "verlaengert_am": "2027-06-01", "frist_tage": 14,
                             "betrag": 5, "zahlung_monate": 1}, heute="2026-12-09")
    assert a["ampel"] == "gruen"


def test_abo_liste_sortiert_und_summiert():
    abos = [{"name": "Spaet", "verlaengert_am": "2027-06-01", "frist_tage": 14, "betrag": 5, "zahlung_monate": 1},
            {"name": "Frueh", "verlaengert_am": "2026-12-20", "frist_tage": 7, "betrag": 10, "zahlung_monate": 1}]
    r = BO.abo_liste(abos, heute="2026-12-09")
    assert [a["name"] for a in r["abos"]] == ["Frueh", "Spaet"]
    assert r["jahreslast_gesamt"] == "180.00"
    assert r["bald_faellig"] == 1


def test_abo_jahreslast_bei_quartalszahlung():
    a = BO.kuendigungsfrist({"name": "Vierteljaehrlich", "verlaengert_am": "2027-06-01", "frist_tage": 14,
                             "betrag": 30, "zahlung_monate": 3}, heute="2026-12-09")
    assert a["jahreslast"] == "120.00"


# ---------------------------------------------------------------- Monatssumme / Modus

def test_monatssumme_filtert_den_monat():
    belege = [{"betrag": 10, "datum": "2026-12-01"}, {"betrag": 5.50, "datum": "2026-12-20"},
              {"betrag": 99, "datum": "2026-11-30"}]
    r = BO.monatssumme(belege, "2026-12")
    assert r["anzahl"] == 2 and r["summe"] == "15.50"


def test_modus_kurzstand_und_kennzahlen(tmp_path):
    m = BO.Belegordnung(tmp_path)
    assert "noch keine Belege" in m.kurzstand()
    m.eintragen({"betrag": 10, "datum": "2026-12-01"}, "belege")
    m.eintragen({"name": "Streaming", "verlaengert_am": "2027-01-20", "frist_tage": 30,
                 "betrag": 12.99, "zahlung_monate": 1}, "abos")
    felder = m.stand_felder()
    namen = {k["name"] for k in felder["kennzahlen"]}
    assert "Belege" in namen and "Abos/Jahr" in namen


def test_modus_prompt_block_enthaelt_kern_und_grenzen(tmp_path):
    block = BO.Belegordnung(tmp_path).prompt_block()
    assert "THEMEN-MODUS: Belegordnung" in block
    assert "abgleichen" in block
    assert "Keine Steuerberatung" in block
