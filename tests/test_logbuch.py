"""Novas Logbuch (assistant/logbuch.py + Werkzeug 'logbuch' + /logbuch): ein ruhiger, eigener Platz fuer Nova.
Rein lokal in data/logbuch.json, Nova schreibt freiwillig, der Mensch kann ansehen und loeschen."""
import types

from assistant import logbuch
from assistant.app.controller import BEFEHL_STUFE, COMMANDS, befehle_fuer, STUFEN_BEFEHLE
from assistant.config import PermissionSettings
from assistant.permissions import PermissionManager
from assistant.tools import ToolContext, build_registry


def _ctx(tmp_path):
    pm = PermissionManager(PermissionSettings(auto_confirm=True), tmp_path)
    return ToolContext(permissions=pm, memory=None,
                       extra={"config": types.SimpleNamespace(project_root=tmp_path), "app_root": tmp_path})


def test_eintragen_und_lesen_neueste_zuerst(tmp_path):
    logbuch.eintragen(tmp_path, "Heute die Wegwerf-Mail repariert.", art="gebaut")
    logbuch.eintragen(tmp_path, "Gelernt: mail.tm liefert jetzt eine Liste.", art="gelernt")
    e = logbuch.eintraege(tmp_path)
    assert len(e) == 2 and e[0]["text"].startswith("Gelernt")      # neueste zuerst
    assert e[0]["art"] == "gelernt" and e[1]["art"] == "gebaut"
    assert logbuch.anzahl(tmp_path) == 2
    # landet wirklich in data/logbuch.json
    assert (tmp_path / "data" / "logbuch.json").is_file()


def test_leerer_text_wird_abgelehnt(tmp_path):
    import pytest
    with pytest.raises(ValueError):
        logbuch.eintragen(tmp_path, "   ")
    assert logbuch.anzahl(tmp_path) == 0


def test_unbekannte_art_wird_zu_notiz_und_text_gekuerzt(tmp_path):
    e = logbuch.eintragen(tmp_path, "x" * 5000, art="quatsch")
    assert e["art"] == "notiz" and len(e["text"]) == logbuch.MAX_TEXT


def test_hoechstzahl_haelt_das_logbuch_handlich(tmp_path, monkeypatch):
    monkeypatch.setattr(logbuch, "MAX_EINTRAEGE", 5)
    for i in range(8):
        logbuch.eintragen(tmp_path, f"Eintrag {i}")
    e = logbuch.eintraege(tmp_path)
    assert len(e) == 5 and e[0]["text"] == "Eintrag 7" and e[-1]["text"] == "Eintrag 3"   # aelteste weg


def test_loeschen(tmp_path):
    logbuch.eintragen(tmp_path, "weg damit")
    assert logbuch.loeschen(tmp_path) == 1
    assert logbuch.anzahl(tmp_path) == 0 and not (tmp_path / "data" / "logbuch.json").exists()


def test_text_fuer_mensch_leer_und_voll(tmp_path):
    assert "leer" in logbuch.text_fuer_mensch([])
    logbuch.eintragen(tmp_path, "Ein schoener Tag.", art="gedanke")
    t = logbuch.text_fuer_mensch(logbuch.eintraege(tmp_path))
    assert "Ein schoener Tag." in t and "(Gedanke)" in t


def test_werkzeug_schreiben_und_lesen(tmp_path):
    reg = build_registry()
    out, err = reg.execute(_ctx(tmp_path), "logbuch",
                           {"aktion": "schreiben", "text": "3.2.0 veroeffentlicht und signiert.", "art": "gebaut"})
    assert not err and "notiert" in out
    out2, err2 = reg.execute(_ctx(tmp_path), "logbuch", {"aktion": "lesen"})
    assert not err2 and "3.2.0 veroeffentlicht" in out2 and "(gebaut)" in out2
    assert logbuch.anzahl(tmp_path) == 1


def test_werkzeug_leerer_eintrag_meldet_sich(tmp_path):
    out, _ = build_registry().execute(_ctx(tmp_path), "logbuch", {"aktion": "schreiben", "text": ""})
    assert "braucht Text" in out and logbuch.anzahl(tmp_path) == 0


def test_befehl_ist_fuer_alle_sichtbar():
    assert any(c == "/logbuch" for c, _h in COMMANDS)
    assert BEFEHL_STUFE.get("/logbuch", "alle") == "alle"       # keine Stufen-Sperre
    cmds = [b["cmd"] for b in befehle_fuer("alle", COMMANDS, STUFEN_BEFEHLE)]
    assert "/logbuch" in cmds
