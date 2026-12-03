"""Tests fuer Musikerkennung (melodie.py) und DAW-Finder (musikstudio.py) - Musikmacher."""
from __future__ import annotations

import math

import pytest

from assistant import melodie, midi, musikstudio


def test_hz_zu_midi():
    assert melodie.hz_zu_midi(440.0) == pytest.approx(69.0, abs=1e-6)
    assert melodie.hz_zu_midi(261.63) == pytest.approx(60.0, abs=0.02)
    assert melodie.hz_zu_midi(0) == -1.0


def test_midi_zu_name_und_rueckweg():
    assert melodie.midi_zu_name(60) == "C4"
    assert melodie.midi_zu_name(69) == "A4"
    assert melodie.midi_zu_name(61) == "C#4"
    # Round-trip: Name -> Nummer (musik.py) muss die Ausgangsnummer treffen
    for n in range(48, 85):
        assert midi.note_nummer(melodie.midi_zu_name(n)) == n


def test_dauer_quantisieren():
    assert melodie.dauer_quantisieren(0.48) == 0.5
    assert melodie.dauer_quantisieren(0.9) == 1.0
    assert melodie.dauer_quantisieren(1.9) == 2.0
    assert melodie.dauer_quantisieren(0) == 0.25


def test_segmentiere_merge_und_pausen():
    hop, sr = 512, 22050
    folge = [None, None] + [60] * 10 + [None] * 6 + [67] * 10 + [None, None]
    seg = melodie.segmentiere(folge, hop, sr, min_dauer_ms=90)
    keys = [k for k, _ in seg]
    assert keys == [60, None, 67]          # fuehrende/abschliessende Pause entfernt


def test_segmentiere_kurze_note_faellt_weg():
    hop, sr = 512, 22050
    assert melodie.segmentiere([60, 60], hop, sr, min_dauer_ms=90) == []


def test_zu_notation():
    seg = [(60, 0.5), (None, 0.25), (67, 1.0)]
    assert melodie.zu_notation(seg, tempo=120) == "C4/1 R/0.5 G4/2"


def test_yin_erkennt_sinuston():
    np = pytest.importorskip("numpy")
    sr = 22050
    t = np.arange(2048) / sr
    frame = 0.5 * np.sin(2 * np.pi * 440.0 * t)
    f, konf = melodie.yin_tonhoehe(frame, sr)
    assert f == pytest.approx(440.0, rel=0.03)
    assert konf > 0.5


def test_erkenne_zweitonmelodie():
    np = pytest.importorskip("numpy")
    sr = 22050

    def ton(freq, dur):
        t = np.arange(int(sr * dur)) / sr
        env = np.minimum(1, np.minimum(t / 0.02, (dur - t) / 0.05)).clip(0)
        return 0.4 * env * np.sin(2 * np.pi * freq * t)

    mel = np.concatenate([ton(440.0, 0.5), np.zeros(int(sr * 0.08)), ton(523.25, 0.5)])
    noten = melodie.erkenne(mel, sr, tempo=120)
    namen = [stueck.split("/")[0] for stueck in noten.split()]
    assert "A4" in namen and "C5" in namen
    assert namen.index("A4") < namen.index("C5")


def test_zu_kurze_aufnahme_meldet_sich():
    np = pytest.importorskip("numpy")
    with pytest.raises(melodie.MelodieFehler):
        melodie.erkenne(np.zeros(100), 22050)


def test_musikstudio_glob_muster():
    muster = dict(musikstudio.glob_muster())
    assert "LMMS" in muster and "REAPER" in muster
    # Platzhalter sind ersetzt (kein '{pf}' mehr)
    for liste in muster.values():
        for m in liste:
            assert "{pf" not in m


def test_musikstudio_finde_mit_injiziertem_sucher():
    treffer_fuer = {}

    def fake_sucher(muster):
        # nur LMMS "gefunden"
        if "lmms.exe" in muster.lower():
            return [muster]
        return []

    gefunden = musikstudio.finde_studios(sucher=fake_sucher)
    namen = [n for n, _ in gefunden]
    assert "LMMS" in namen
    assert "REAPER" not in namen


def test_musikstudio_nichts_gefunden():
    gefunden = musikstudio.finde_studios(sucher=lambda m: [])
    assert gefunden == []
    assert "kostenlos" in musikstudio.vorschlag_text().lower() or "LMMS" in musikstudio.vorschlag_text()


def test_musikmacher_charakter_existiert():
    from assistant import profil
    c = profil.character("musikmacher")
    assert c is not None
    assert "melodie" in c.text.lower() or "komponier" in c.text.lower()


def test_musikmacher_tools_registriert():
    from assistant.tools import build_registry
    reg = build_registry(include_computer=False, include_agents=False)
    namen = set(reg.names())
    assert "melodie_erkennen" in namen
    assert "musikstudio_oeffnen" in namen
