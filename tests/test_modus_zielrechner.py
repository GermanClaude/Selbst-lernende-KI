"""Tests fuer den Themen-Modus Zielrechner (assistant/modi/zielrechner.py).

Kern: die Raten muessen exakt stimmen und immer AUFgerundet sein - eine zu kleine Rate verfehlt das
Ziel. Zinsen sind Annahmen, aber die Rechnung selbst muss stimmen.
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from assistant.modi import zielrechner as ZR


# ---------------------------------------------------------------- Rate

def test_rate_einfach():
    r = ZR.rate_berechnen(1200, 0, 12)
    assert r["rate"] == "100.00"
    assert r["fehlt"] == "1200.00"
    assert r["erreicht"] is False


def test_rate_wird_aufgerundet_und_gegengeprueft():
    # 1000 / 3 = 333,333... -> 333,34; 333,34 * 3 = 1000,02 >= 1000
    r = ZR.rate_berechnen(1000, 0, 3)
    assert r["rate"] == "333.34"
    assert Decimal(r["gegenprobe"]) >= Decimal(r["fehlt"])


def test_rate_mit_stand_und_komma_eingabe():
    r = ZR.rate_berechnen("1.200,00", "200", 10)
    assert r["fehlt"] == "1000.00"
    assert r["rate"] == "100.00"


def test_rate_ziel_schon_erreicht():
    r = ZR.rate_berechnen(500, 800, 12)
    assert r["erreicht"] is True and r["rate"] == "0.00"


def test_rate_monate_null_ist_fehler():
    with pytest.raises(ValueError):
        ZR.rate_berechnen(100, 0, 0)


# ---------------------------------------------------------------- Dauer

def test_monate_bei_rate_rundet_auf():
    m = ZR.monate_bei_rate(1000, 0, 300)
    assert m["monate"] == 4          # 3 volle Raten + 100 Rest
    assert m["letzte_rate"] == "100.00"


def test_monate_bei_rate_glatt():
    m = ZR.monate_bei_rate(1000, 0, 250)
    assert m["monate"] == 4 and m["letzte_rate"] == "250.00"


def test_monate_bei_rate_null_ist_fehler():
    with pytest.raises(ValueError):
        ZR.monate_bei_rate(1000, 0, 0)


# ---------------------------------------------------------------- Zinsen

def test_zinseszins_zehn_jahre():
    z = ZR.zinseszins(1000, 5, 10)
    # 1000 * 1,05^10 = 1628,8946... -> 1628,89
    assert z["endkapital"] == "1628.89"
    assert z["gewinn"] == "628.89"


def test_zinseszins_ohne_zins():
    z = ZR.zinseszins(1000, 0, 5)
    assert z["endkapital"] == "1000.00" and z["gewinn"] == "0.00"


def test_sparplan_ohne_zins_ist_rate_mal_monate():
    s = ZR.sparplan_endwert(100, 0, 12)
    assert s["endwert"] == "1200.00" and s["zinsgewinn"] == "0.00"


def test_sparplan_mit_zins_ist_mehr_als_eingezahlt():
    s = ZR.sparplan_endwert(100, 6, 12)
    assert Decimal(s["endwert"]) > Decimal(s["eingezahlt"])
    assert Decimal(s["zinsgewinn"]) > 0


# ---------------------------------------------------------------- Warten / Varianten

def test_kosten_des_wartens_erhoeht_die_rate():
    w = ZR.kosten_des_wartens(1200, 0, 12, 6)
    assert w["rate_jetzt"] == "100.00"
    assert w["rate_spaeter"] == "200.00"        # nur noch 6 Monate
    assert w["mehr_pro_monat"] == "100.00"


def test_varianten_tabelle_hat_vier_zeilen_und_steigende_raten():
    v = ZR.varianten(1200, 0, (6, 12, 24, 36))
    assert [x["monate"] for x in v] == [6, 12, 24, 36]
    raten = [Decimal(x["rate"]) for x in v]
    assert raten == sorted(raten, reverse=True)


# ---------------------------------------------------------------- Modus / Speicher

def test_modus_kurzstand_ohne_ziele(tmp_path):
    m = ZR.Zielrechner(tmp_path)
    assert "noch kein Ziel" in m.kurzstand()


def test_modus_speichert_ziel_und_zeigt_kennzahlen(tmp_path):
    m = ZR.Zielrechner(tmp_path)
    m.eintragen({"name": "Neues Rad", "ziel": 1200, "stand": 0, "monate": 12}, "ziele")
    stand = m.stand_felder()
    assert "Neues Rad" in stand["lage"]
    namen = {k["name"]: k["wert"] for k in stand["kennzahlen"]}
    assert namen["Rate/Monat"] == "100.00 EUR"
    assert namen["Monate"] == "12"


def test_modus_prompt_block_enthaelt_rechenkern_und_grenzen(tmp_path):
    block = ZR.Zielrechner(tmp_path).prompt_block()
    assert "THEMEN-MODUS: Zielrechner" in block
    assert "rate_berechnen" in block
    assert "Keine Anlageberatung" in block
