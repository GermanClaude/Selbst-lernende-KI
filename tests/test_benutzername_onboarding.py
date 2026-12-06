"""Erststart-Abfrage des (pseudonymen) Benutzernamens im Chat: die erste normale Nachricht wird als
Benutzername aufgefasst, geprueft und gespeichert - nicht an die KI geschickt. In einer Sandbox NIE.
Nur Tests, kein Produktionscode wird hier geaendert."""
from assistant import benutzername, sandbox
from assistant.app.controller import AppController
from assistant.config import load_config


def _ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    ctl = AppController(cfg, lambda *_: None)
    ctl._nutzer_gestartet = True        # den Hintergrund-/Netz-Check im Test nicht anwerfen
    ctl._benutzername_wartet = True     # so, als haette startup() schon nach dem Namen gefragt
    ctl.run_background = lambda fn: fn()  # Hintergrundarbeit sofort inline ausfuehren
    return ctl


def test_braucht_benutzername_frisch_dann_gemerkt(tmp_path):
    ctl = _ctl(tmp_path)
    assert ctl._braucht_benutzername() is True
    # ist einer gesetzt, wird das gemerkt (kein Platten-Check mehr noetig)
    benutzername.setzen(tmp_path, "Dabei")
    ctl2 = _ctl(tmp_path)
    assert ctl2._braucht_benutzername() is False


def test_braucht_benutzername_in_sandbox_nie(tmp_path, monkeypatch):
    monkeypatch.setattr(sandbox, "aktiv", lambda: {"system": "Test"})
    ctl = _ctl(tmp_path)
    assert ctl._braucht_benutzername() is False     # Testinstanz ist kein echter Nutzer


def test_submit_erststart_nimmt_benutzername_entgegen(tmp_path):
    ctl = _ctl(tmp_path)
    assert benutzername.vorhanden(tmp_path) is False
    r = ctl.submit("MeinName")
    assert r == {"ok": True}                        # abgefangen - NICHT an die KI
    assert benutzername.lesen(tmp_path) == "MeinName"
    assert ctl._braucht_benutzername() is False      # Erststart vorbei


def test_submit_erststart_lehnt_vergebenen_namen_ab(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    monkeypatch.setattr(benutzername, "reservieren", lambda root, cfg, name, **k: "vergeben")
    r = ctl.submit("Belegt")
    assert r == {"ok": True}                         # Eingabe abgefangen (nicht an die KI)
    assert benutzername.vorhanden(tmp_path) is False  # vergeben -> nicht gespeichert
    assert ctl._braucht_benutzername() is True        # weiterhin Erststart (naechster Versuch moeglich)
