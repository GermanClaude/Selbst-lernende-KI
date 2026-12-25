"""I) Zeitstempel an Chat-Nachrichten - streng additiv: nur Anzeige, kein Eingriff in den
Modell-/Antwortpfad. Die Anzeige-Historie (self.history) bekommt pro Nachricht eine 'zeit';
der Modellpfad (provider.messages) bleibt davon voellig unberuehrt."""
from pathlib import Path

from assistant.app.controller import AppController
from assistant.config import load_config

STATIC = Path(__file__).resolve().parent.parent / "assistant" / "app" / "static"
APP_JS = (STATIC / "app.js").read_text(encoding="utf-8")
CSS = (STATIC / "app.css").read_text(encoding="utf-8")


def _ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda *_: None)


def test_nutzer_nachricht_bekommt_zeit(tmp_path):
    ctl = _ctl(tmp_path)
    eintrag = ctl._user_message("Hallo", None, None)
    assert eintrag["role"] == "user" and eintrag["text"] == "Hallo"
    assert isinstance(eintrag["zeit"], (int, float)) and eintrag["zeit"] > 0
    assert ctl.history[-1] is eintrag


def test_zeit_geht_nicht_in_den_modellpfad(tmp_path):
    """Kernzusage der Aufgabe: die Zeit landet NUR in der Anzeige, nie im Pfad zum Modell."""
    ctl = _ctl(tmp_path)
    vorher = len(getattr(ctl.brain.provider, "messages", []) or [])
    ctl._user_message("Testnachricht", None, None)
    nachher = ctl.brain.provider.messages
    # _user_message fasst den Modellpfad nicht an
    assert len(nachher) == vorher
    # und falls dort doch etwas stuende, traegt es jedenfalls keine 'zeit'
    assert all("zeit" not in m for m in nachher if isinstance(m, dict))


def test_frontend_nutzt_gespeicherte_zeit():
    # Zeitstempel akzeptiert eine gespeicherte Zeit (Verlauf) statt nur "jetzt"
    assert "function uhrzeitJetzt(zeit)" in APP_JS
    assert "function zeitEl(zeit)" in APP_JS
    # beim Verlauf-Aufbau wird die gespeicherte Zeit an die Blasen durchgereicht
    assert "new Reply(m.zeit)" in APP_JS
    assert ", m.zeit, m.images)" in APP_JS  # addUser(..., m.zeit, Dateien)
    # Stil fuer den Zeitstempel ist vorhanden
    assert ".msg-time" in CSS
