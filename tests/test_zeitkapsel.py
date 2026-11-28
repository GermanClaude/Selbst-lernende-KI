"""Zeitkapsel (Lebensbegleiter): Datum verstehen, anlegen/faellig/erledigen, App-Zustand, Nova weiss davon."""
from datetime import date

import pytest

from assistant import zeitkapsel as ZK
from assistant.app.controller import AppController
from assistant.config import load_config
from assistant.memory import Memory
from assistant.personality import build_system_prompt

BASIS = date(2026, 1, 15)


def test_datum_relativ_und_absolut():
    assert ZK.datum_verstehen("in 3 tagen", BASIS) == date(2026, 1, 18)
    assert ZK.datum_verstehen("in 2 wochen", BASIS) == date(2026, 1, 29)
    assert ZK.datum_verstehen("in 6 monaten", BASIS) == date(2026, 7, 15)
    assert ZK.datum_verstehen("in 1 jahr", BASIS) == date(2027, 1, 15)
    assert ZK.datum_verstehen("morgen", BASIS) == date(2026, 1, 16)
    assert ZK.datum_verstehen("2027-12-24", BASIS) == date(2027, 12, 24)
    assert ZK.datum_verstehen("24.12.2027", BASIS) == date(2027, 12, 24)
    # Datum ohne Jahr, das dieses Jahr schon vorbei waere -> naechstes Jahr
    assert ZK.datum_verstehen("1.1.", BASIS) == date(2027, 1, 1)


def test_monatsende_wird_geklammert():
    assert ZK.datum_verstehen("in 1 monat", date(2026, 1, 31)) == date(2026, 2, 28)


def test_vergangenheit_und_unsinn_werden_abgelehnt():
    with pytest.raises(ZK.ZeitkapselFehler):
        ZK.datum_verstehen("2020-01-01", BASIS)
    with pytest.raises(ZK.ZeitkapselFehler):
        ZK.datum_verstehen("irgendwann", BASIS)
    with pytest.raises(ZK.ZeitkapselFehler):
        ZK.datum_verstehen("32.13.2030", BASIS)


def test_anlegen_auflisten_erledigen_loeschen(tmp_path):
    e = ZK.anlegen(tmp_path, "in 1 jahr", "Hast du den Job gewechselt?")
    assert e["id"] and e["erledigt"] is False
    assert [x["text"] for x in ZK.offen(tmp_path)] == ["Hast du den Job gewechselt?"]
    assert ZK.erledigen(tmp_path, e["id"]) is True
    assert ZK.offen(tmp_path) == []        # erledigte zaehlen nicht mehr als offen
    assert ZK.loeschen(tmp_path, e["id"]) is True
    assert ZK.laden(tmp_path) == []


def test_leerer_text_wird_abgelehnt(tmp_path):
    with pytest.raises(ZK.ZeitkapselFehler):
        ZK.anlegen(tmp_path, "in 1 jahr", "   ")


def test_faellige_nur_einmal(tmp_path):
    # faellig in der Vergangenheit per direktem Schreiben simulieren
    e = ZK.anlegen(tmp_path, "in 1 jahr", "Rueckblick")
    daten = ZK.laden(tmp_path)
    daten[0]["faellig"] = "2026-01-01"
    ZK._speichern(tmp_path, daten)
    faellig = ZK.faellige(tmp_path, nun=date(2026, 6, 1))
    assert [x["text"] for x in faellig] == ["Rueckblick"]
    ZK.als_gezeigt_merken(tmp_path, [e["id"]])
    assert ZK.faellige(tmp_path, nun=date(2026, 6, 1)) == []   # nicht erneut von selbst
    assert [x["text"] for x in ZK.offen(tmp_path)] == ["Rueckblick"]  # bleibt offen, bis erledigt


def _ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda e: None)


def test_app_zustand_und_gesehen(tmp_path):
    ctl = _ctl(tmp_path)
    e = ZK.anlegen(tmp_path, "in 1 jahr", "Fensterkapsel")
    daten = ZK.laden(tmp_path)
    daten[0]["faellig"] = "2026-01-01"
    ZK._speichern(tmp_path, daten)
    faellig = ctl.state()["zeitkapseln_faellig"]
    assert [x["text"] for x in faellig] == ["Fensterkapsel"]
    ctl.zeitkapseln_gesehen([e["id"]])
    assert ctl.state()["zeitkapseln_faellig"] == []


def test_nova_kennt_die_zeitkapsel(tmp_path):
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    prompt = build_system_prompt(cfg, mem)
    assert "ZEITKAPSEL" in prompt and "/zeitkapsel" in prompt
    mem.close()
