"""Kostenloser Tagesbrief: Zeit/Datum/Regeln sind reine Logik; das Wetter wird mit einem
Fake-Holer getestet (kein Netz). Controller-Zustand/-Setzen ohne Netzzugriff (Ort leer / Wetter aus)."""
from datetime import datetime

from assistant import tagesbrief
from assistant.config import load_config


def test_begruessung_nach_stunde():
    assert tagesbrief.begruessung(7) == "Guten Morgen"
    assert tagesbrief.begruessung(13) == "Guten Tag"
    assert tagesbrief.begruessung(20) == "Guten Abend"
    assert tagesbrief.begruessung(3) == "Gute Nacht"


def test_regeln_liste_putzt_und_begrenzt():
    assert tagesbrief.regeln_liste("  a \r\n\n b \n") == ["a", "b"]
    assert tagesbrief.regeln_liste("") == []
    assert len(tagesbrief.regeln_liste("\n".join(str(i) for i in range(50)))) == 30


def test_zusammenstellen_ohne_wetter():
    jetzt = datetime(2026, 12, 2, 7, 5)   # Mittwoch
    b = tagesbrief.zusammenstellen(jetzt, ort="", regeln="Zahnarzt 9:00\nEinkaufen", mit_wetter=False)
    assert b["gruss"] == "Guten Morgen"
    assert b["zeit"] == "07:05"
    assert b["wochentag"] == "Mittwoch"
    assert b["datum"] == "2. Dezember 2026"
    assert b["wetter"] is None
    assert b["regeln"] == ["Zahnarzt 9:00", "Einkaufen"]


def test_wetter_zeile_mit_fake_holer():
    def holen(url):
        if "geocoding" in url:
            return {"results": [{"name": "Berlin", "latitude": 52.5, "longitude": 13.4}]}
        return {"current": {"temperature_2m": 4.0, "weather_code": 3},
                "daily": {"temperature_2m_max": [6.0], "temperature_2m_min": [1.0],
                          "precipitation_probability_max": [40]}}

    zeile = tagesbrief.wetter_zeile("Berlin", holen=holen)
    assert "Berlin" in zeile and "4.0 °C" in zeile and "bedeckt" in zeile and "Regen 40 %" in zeile


def test_wetter_zeile_leerer_ort_und_kein_treffer():
    assert tagesbrief.wetter_zeile("") is None
    assert tagesbrief.wetter_zeile("Nirgendwo", holen=lambda url: {"results": []}) is None


def test_als_text_liest_sich_vor():
    jetzt = datetime(2026, 12, 2, 8, 0)
    b = tagesbrief.zusammenstellen(jetzt, regeln="Sport", mit_wetter=False)
    text = tagesbrief.als_text(b)
    assert "Guten Morgen" in text and "Mittwoch" in text and "- Sport" in text


def test_config_default(tmp_path):
    cfg = load_config(tmp_path)
    assert cfg.tagesbrief.ort == "" and cfg.tagesbrief.wetter_an is True and cfg.tagesbrief.regeln == ""


def test_controller_zustand_und_setzen(tmp_path):
    from assistant.app.controller import AppController

    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    ctl = AppController(cfg, lambda *_: None)
    try:
        z = ctl.tagesbrief_zustand(mit_wetter=False)   # kein Netz
        assert z["ok"] and z["brief"]["zeit"] and z["wetter_an"] is True
        z2 = ctl.tagesbrief_setzen(ort="Hamburg", regeln="Regel 1\nRegel 2", wetter_an=False)
        assert z2["ort"] == "Hamburg" and z2["wetter_an"] is False
        assert z2["brief"]["regeln"] == ["Regel 1", "Regel 2"]
        assert z2["brief"]["wetter"] is None   # Wetter aus -> kein Netzzugriff
        assert ctl.config.tagesbrief.ort == "Hamburg"
    finally:
        ctl.shutdown()
