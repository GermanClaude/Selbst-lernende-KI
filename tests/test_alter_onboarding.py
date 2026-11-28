"""Freiwillige Alters-Abfrage beim Erststart (App): Zustands-Flag, Speichern, Merken."""
from assistant import profil
from assistant.app.controller import AppController
from assistant.config import load_config


def _ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda e: None)


def test_flag_roundtrip(tmp_path):
    assert profil.alter_schon_gefragt(tmp_path) is False
    profil.alter_gefragt_merken(tmp_path)
    assert profil.alter_schon_gefragt(tmp_path) is True


def test_fragt_beim_erststart_dann_nie_wieder(tmp_path):
    ctl = _ctl(tmp_path)
    assert ctl._alter_fragen() is True          # frisch: einmal fragen
    assert ctl.state()["alter_fragen"] is True
    erg = ctl.alter_setzen("")                   # uebersprungen
    assert erg == {"ok": True, "gespeichert": False}
    assert ctl._alter_fragen() is False          # danach nie wieder
    assert ctl.state()["alter_fragen"] is False


def test_gueltiges_alter_wird_gespeichert(tmp_path):
    ctl = _ctl(tmp_path)
    erg = ctl.alter_setzen("34")
    assert erg["gespeichert"] is True
    assert profil.load_about(tmp_path).get("alter") == "34"
    assert ctl._alter_fragen() is False


def test_kind_alter_schaltet_altersgerechte_sprache(tmp_path):
    ctl = _ctl(tmp_path)
    assert ctl.alter_setzen("8")["gespeichert"] is True
    # Kind (<=12): Nova spricht spielerischer -> Alters-Block ist nicht leer
    assert profil.alters_block(profil.load_about(tmp_path)) != ""


def test_ungueltiges_alter_wird_verworfen_aber_nicht_erneut_gefragt(tmp_path):
    ctl = _ctl(tmp_path)
    erg = ctl.alter_setzen("abc")
    assert erg["gespeichert"] is False
    assert "alter" not in profil.load_about(tmp_path)
    assert ctl._alter_fragen() is False          # gefragt-Flag gesetzt -> keine erneute Abfrage


def test_vorhandenes_alter_wird_nicht_erneut_gefragt(tmp_path):
    cfg = load_config(tmp_path)
    profil.save_about(cfg, {"alter": "8"})
    ctl = AppController(cfg, lambda e: None)
    assert ctl._alter_fragen() is False
