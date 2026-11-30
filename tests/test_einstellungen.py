"""Einstellungen-Panel: kuratiertes Schema lesen/schreiben (sicher, nur bekannte Einstellungen)."""
from assistant import einstellungen as E
from assistant.config import load_config


def test_lesen_gibt_schema_mit_aktuellen_werten(tmp_path):
    cfg = load_config(tmp_path)
    liste = E.lesen(cfg)
    assert any(e["section"] == "voice" and e["key"] == "sofort_senden" for e in liste)
    wm = next(e for e in liste if e["key"] == "whisper_modell")
    assert wm["typ"] == "choice" and "base" in wm["optionen"] and wm["wert"] == cfg.voice.whisper_modell


def test_schreiben_bool_persistiert_und_wirkt_sofort(tmp_path):
    cfg = load_config(tmp_path)
    r = E.schreiben(tmp_path, cfg, "voice", "sofort_senden", True)
    assert r["ok"] and r["wert"] is True and cfg.voice.sofort_senden is True
    assert "sofort_senden = true" in (tmp_path / "config" / "settings.toml").read_text(encoding="utf-8")


def test_schreiben_choice_validiert(tmp_path):
    cfg = load_config(tmp_path)
    assert E.schreiben(tmp_path, cfg, "voice", "erkennung", "whisper")["ok"]
    assert cfg.voice.erkennung == "whisper"
    assert not E.schreiben(tmp_path, cfg, "voice", "erkennung", "quatsch")["ok"]


def test_schreiben_int_grenzen(tmp_path):
    cfg = load_config(tmp_path)
    r = E.schreiben(tmp_path, cfg, "conversation", "max_werkzeug_runden", "5")
    assert r["ok"] and r["wert"] == 5 and cfg.conversation.max_werkzeug_runden == 5
    assert not E.schreiben(tmp_path, cfg, "conversation", "max_werkzeug_runden", "abc")["ok"]


def test_gefaehrliche_oder_unbekannte_einstellung_abgelehnt(tmp_path):
    cfg = load_config(tmp_path)
    # vollzugriff ist bewusst NICHT im Schema -> ueber das Panel nicht setzbar
    assert not E.schreiben(tmp_path, cfg, "permissions", "vollzugriff", True)["ok"]
    assert not E.schreiben(tmp_path, cfg, "voice", "gibtsnicht", "x")["ok"]
