"""Tests fuer das Gesang-Grundgeruest (gesang.py) - Singstimme (experimentell).

TTS und ffmpeg werden durch Fakes ersetzt (einspeisbar), daher kein Audio-Stack noetig.
"""
from __future__ import annotations

import math

import pytest

from assistant import gesang


# -- Tonhoehen-Mathematik ----------------------------------------------------

def test_midi_zu_frequenz():
    assert gesang.midi_zu_frequenz(69) == pytest.approx(440.0)
    assert gesang.midi_zu_frequenz(60) == pytest.approx(261.63, abs=0.02)


def test_tonhoehe_faktor_und_abstand():
    assert gesang.halbton_abstand(57, 69) == 12.0
    assert gesang.tonhoehe_faktor(12) == pytest.approx(2.0)
    assert gesang.tonhoehe_faktor(0) == pytest.approx(1.0)
    assert gesang.tonhoehe_faktor(-12) == pytest.approx(0.5)


# -- Silben ------------------------------------------------------------------

def test_silben_zerlegen_grob():
    s = gesang.silben_zerlegen("Hallo Welt")
    # grob: "Hallo" -> 2 Silben, "Welt" -> 1
    assert len(s) == 3
    assert s[0].lower().startswith("ha")


def test_silben_auf_noten_auffuellen_und_buendeln():
    assert gesang.silben_auf_noten([], 3) == ["la", "la", "la"]
    assert gesang.silben_auf_noten(["a", "b"], 3) == ["a", "b", "la"]
    assert gesang.silben_auf_noten(["a", "b", "c"], 3) == ["a", "b", "c"]
    # zu viele -> Rest an die letzte Note
    assert gesang.silben_auf_noten(["a", "b", "c", "d"], 2) == ["a", "b c d"]
    assert gesang.silben_auf_noten(["a"], 0) == []


# -- Plan --------------------------------------------------------------------

def test_plan_gesang_noten_und_dauer():
    plan = gesang.plan_gesang("C4/1 E4/1 G4/2", text="", bpm=120)
    assert [n.midi for n in plan] == [60, 64, 67]
    # bei 120 bpm ist ein Viertel 0.5 s; die letzte Note hat 2 Viertel -> 1.0 s
    assert plan[0].dauer_sek == pytest.approx(0.5)
    assert plan[2].dauer_sek == pytest.approx(1.0)
    # ohne Text werden Fueller-Silben gesetzt
    assert all(n.silbe == "la" for n in plan)


def test_plan_gesang_pausen_werden_uebersprungen():
    plan = gesang.plan_gesang("C4/1 R/1 G4/1", text="a b", bpm=120)
    assert [n.midi for n in plan] == [60, 67]   # Pause nicht gesungen


def test_plan_gesang_leer():
    assert gesang.plan_gesang("", "") == []


# -- ffmpeg-Argumente (rein) -------------------------------------------------

def test_atempo_kette_zerlegt_grosse_faktoren():
    # 4.0 -> 2.0 * 2.0
    kette = gesang._atempo_kette(4.0)
    assert kette.count("atempo=") == 2
    # 0.25 -> 0.5 * 0.5
    assert gesang._atempo_kette(0.25).count("atempo=") == 2
    # 1.5 -> ein Schritt
    assert gesang._atempo_kette(1.5).count("atempo=") == 1


def test_tonhoehe_filter_enthaelt_schritte_und_dauer():
    f = gesang.tonhoehe_filter(12, sr=44100, ziel_dauer=0.5)
    assert "asetrate=44100*" in f
    assert "aresample=44100" in f
    assert "atempo=" in f
    assert "atrim=0:0.5000" in f


def test_retune_und_concat_args():
    r = gesang.retune_args("ffmpeg", "in.wav", "out.wav", 7, sr=22050, ziel_dauer=0.4)
    assert r[0] == "ffmpeg" and "-i" in r and "in.wav" in r and r[-1] == "out.wav"
    assert "-af" in r
    c = gesang.concat_args("ffmpeg", "liste.txt", "fertig.wav")
    assert "concat" in c and "liste.txt" in c and c[-1] == "fertig.wav"


def test_concat_liste_zeilen():
    txt = gesang.concat_liste(["a.wav", "b.wav"])
    assert txt.splitlines() == ["file 'a.wav'", "file 'b.wav'"]


# -- Lauf mit Fakes ----------------------------------------------------------

def test_singe_mit_fakes(tmp_path):
    aufrufe = {"tts": [], "ff": []}

    def fake_tts(text, pfad):
        aufrufe["tts"].append(text)
        # eine (leere) Datei anlegen, damit der Pfad existiert
        from pathlib import Path
        Path(pfad).write_bytes(b"RIFF")

    def fake_lauf(args):
        aufrufe["ff"].append(args)
        # Ausgabedatei (letztes Argument) anlegen
        from pathlib import Path
        Path(args[-1]).write_bytes(b"RIFF")

    ziel = tmp_path / "lied.wav"
    ergebnis = gesang.singe("C4/1 E4/1 G4/1", "la la la", str(ziel),
                            tts_zu_wav=fake_tts, ffmpeg="ffmpeg", lauf=fake_lauf,
                            arbeitsordner=str(tmp_path))
    assert ergebnis == str(ziel)
    assert len(aufrufe["tts"]) == 3                 # drei Silben gesprochen
    # drei Umstimm-Laeufe + ein Concat-Lauf
    assert len(aufrufe["ff"]) == 4
    assert ziel.exists()


def test_singe_ohne_ffmpeg_meldet_sich(tmp_path):
    with pytest.raises(gesang.GesangFehler):
        gesang.singe("C4/1", "la", str(tmp_path / "x.wav"),
                     tts_zu_wav=lambda t, p: None, ffmpeg="", lauf=lambda a: None)


def test_singe_leere_melodie_meldet_sich(tmp_path):
    with pytest.raises(gesang.GesangFehler):
        gesang.singe("", "la", str(tmp_path / "x.wav"),
                     tts_zu_wav=lambda t, p: None, ffmpeg="ffmpeg", lauf=lambda a: None)


# -- Werkzeug-Registrierung --------------------------------------------------

def test_gesang_tool_registriert():
    from assistant.tools import build_registry
    reg = build_registry(include_computer=False, include_agents=False)
    assert "gesang_erzeugen" in set(reg.names())
