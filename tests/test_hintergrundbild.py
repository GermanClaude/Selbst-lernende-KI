"""Hintergrundbild direkt im Farben-Panel (Erweiterung von Wunsch U): setzen (Bild als data-URL),
Deckkraft-nur aendern (Schieberegler), entfernen. Update-fest in config/app-hintergrund.*."""
from assistant import aussehen
from assistant.app.controller import AppController
from assistant.config import load_config

# 1x1-PNG als data-URL
_PNG = ("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwC"
        "AAAAC0lEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")


def _ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda *_: None)


def test_setzen_und_entfernen(tmp_path):
    ctl = _ctl(tmp_path)
    r = ctl.hintergrundbild_setzen(_PNG, 0.4)
    assert r["ok"] and isinstance(r["settings"].get("hintergrund"), dict)
    # landet im erzeugten CSS (als Hintergrund)
    assert "background-image" in aussehen.generated_css(ctl.config.project_root)
    r2 = ctl.hintergrundbild_entfernen()
    assert r2["ok"] and r2["settings"].get("hintergrund") is None


def test_nur_deckkraft_aendern(tmp_path):
    ctl = _ctl(tmp_path)
    ctl.hintergrundbild_setzen(_PNG, 0.3)
    r = ctl.hintergrundbild_setzen("", 0.8)   # kein neues Bild -> nur Schleier
    assert r["ok"]
    assert abs(r["settings"]["hintergrund"]["deckkraft"] - 0.8) < 0.01


def test_deckkraft_ohne_bild_fehler(tmp_path):
    ctl = _ctl(tmp_path)
    r = ctl.hintergrundbild_setzen("", 0.5)   # kein Bild gesetzt
    assert r["ok"] is False


def test_kein_bild_ungueltig(tmp_path):
    ctl = _ctl(tmp_path)
    r = ctl.hintergrundbild_setzen("data:text/plain;base64,aGFsbG8=", 0.4)
    assert r["ok"] is False
