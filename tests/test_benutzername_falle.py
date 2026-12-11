"""Erststart: Eine Begruessung oder Frage darf NICHT als Benutzername gespeichert werden.
Frueher wurde "Hallo" (oder "Wie geht es dir" -> "Wiegehtesdir") zum Benutzernamen, und Nova sagte
"Jetzt kann es losgehen", obwohl noch kein Schluessel da war."""
import pytest

from assistant import benutzername
from assistant.app.controller import KEY_HINT_APP, AppController
from assistant.config import load_config


def _ctl(tmp_path, monkeypatch, schluessel=None):
    cfg = load_config(tmp_path)
    monkeypatch.setattr(type(cfg), "api_key", property(lambda self: schluessel))
    cfg.update.modus = "aus"
    ctl = AppController(cfg, lambda *_: None)
    ctl._nutzer_gestartet = True
    ctl._benutzername_wartet = True
    ctl.run_background = lambda fn: fn()
    meldungen = []
    ctl._notice = lambda text, art="info", *a, **k: meldungen.append(text)
    return ctl, meldungen


@pytest.mark.parametrize("text", ["Hallo", "hallo!", "Hi", "Moin", "Wie geht es dir", "Was kannst du?",
                                  "Guten Morgen", "Servus."])
def test_gruss_oder_frage_ist_kein_name(tmp_path, monkeypatch, text):
    ctl, meldungen = _ctl(tmp_path, monkeypatch)
    assert ctl.submit(text) == {"ok": True}                    # abgefangen, nicht an die KI
    assert benutzername.vorhanden(tmp_path) is False            # NICHT gespeichert
    assert ctl._braucht_benutzername() is True
    assert "Nachricht an mich" in meldungen[-1] and "nur den Namen" in meldungen[-1]


def test_echter_name_ohne_schluessel_verweist_auf_einrichtung(tmp_path, monkeypatch):
    ctl, meldungen = _ctl(tmp_path, monkeypatch)
    ctl.submit("Sternchen42")
    assert benutzername.lesen(tmp_path) == "Sternchen42"
    assert "Jetzt einrichten" in meldungen[-1] and "losgehen" not in meldungen[-1]


def test_echter_name_mit_schluessel_kann_losgehen(tmp_path, monkeypatch):
    ctl, meldungen = _ctl(tmp_path, monkeypatch, schluessel="sk-test")
    ctl.submit("Nachteule_7")
    assert benutzername.lesen(tmp_path) == "Nachteule_7"
    assert "losgehen" in meldungen[-1]


def test_schluessel_hinweis_ohne_ausrichtung():
    zeilen = KEY_HINT_APP.splitlines()
    assert "Jetzt einrichten" in zeilen[0]
    assert all("->" not in z and "  " not in z for z in zeilen)
