"""Tests fuer den Schnittprogramm-Finder/Installer (schnittstudio.py) und den Fein-Trim-Runner
(medien.trimmen) - Filmemacher-Ausbau."""
from __future__ import annotations

import pytest

from assistant import medien, schnittstudio


# -- Editor-Finder -----------------------------------------------------------

def test_glob_muster_ersetzt_platzhalter():
    muster = dict(schnittstudio.glob_muster())
    assert "Shotcut" in muster and "Kdenlive" in muster
    for liste in muster.values():
        for m in liste:
            assert "{pf" not in m


def test_finde_editoren_mit_injiziertem_sucher():
    def fake_sucher(muster):
        return [muster] if "shotcut.exe" in muster.lower() else []

    gefunden = schnittstudio.finde_editoren(sucher=fake_sucher)
    namen = [n for n, _ in gefunden]
    assert "Shotcut" in namen
    assert "Kdenlive" not in namen


def test_finde_editoren_nichts():
    assert schnittstudio.finde_editoren(sucher=lambda m: []) == []
    text = schnittstudio.vorschlag_text()
    assert "Shotcut" in text


# -- Installer (winget) mit injiziertem Runner -------------------------------

class _FakeProc:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def test_installiere_ruft_winget_mit_richtiger_id():
    gesehen = {}

    def fake_run(args):
        gesehen["args"] = args
        return _FakeProc(returncode=0)

    ok, text = schnittstudio.installiere("Shotcut", run=fake_run)
    assert ok
    assert gesehen["args"][:2] == ["winget", "install"]
    assert "Meltytech.Shotcut" in gesehen["args"]


def test_installiere_standard_ist_shotcut():
    gesehen = {}

    def fake_run(args):
        gesehen["args"] = args
        return _FakeProc(returncode=0)

    ok, _ = schnittstudio.installiere("", run=fake_run)
    assert ok
    assert "Meltytech.Shotcut" in gesehen["args"]


def test_installiere_fehler_gibt_hinweis():
    ok, text = schnittstudio.installiere("Kdenlive", run=lambda a: _FakeProc(returncode=1, stderr="nope"))
    assert not ok
    assert "kdenlive" in text.lower() or "manuell" in text.lower()


# -- Fein-Trim-Runner --------------------------------------------------------

def test_trim_args_vorne_und_hinten():
    args = medien.trim_args("ffmpeg", "in.mp4", "out.mp4", start="5", ende="12")
    assert "-ss" in args and "5" in args
    assert "-to" in args and "12" in args
    assert args[-1] == "out.mp4"


def test_trimmen_ohne_grenzen_meldet_sich(monkeypatch):
    # ffmpeg vortaeuschen, damit der Fehler wirklich an den fehlenden Grenzen haengt
    monkeypatch.setattr(medien, "finde_ffmpeg", lambda: "ffmpeg")
    with pytest.raises(medien.MedienFehler):
        medien.trimmen("in.mp4", "out.mp4", start="", ende="")


# -- Werkzeuge & Charakter ---------------------------------------------------

def test_filmemacher_tools_erweitert_registriert():
    from assistant.tools import build_registry
    reg = build_registry(include_computer=False, include_agents=False)
    namen = set(reg.names())
    assert "video_trimmen" in namen
    assert "schnittprogramm" in namen


def test_filmemacher_charakter_nennt_neue_faehigkeiten():
    from assistant import profil
    c = profil.character("filmemacher")
    assert c is not None
    text = c.text.lower()
    assert "video_trimmen" in text or "fein schneiden" in text
    assert "schnittprogramm" in text
