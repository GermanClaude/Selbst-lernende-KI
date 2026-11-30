"""Lokaler MIDI-Komponist: aus Noten eine abspielbare .mid-Datei (kostenlos, offline)."""
import struct

from assistant import midi, musik


def test_note_nummer():
    assert midi.note_nummer("C4") == 60
    assert midi.note_nummer("A4") == 69
    assert midi.note_nummer("C-1") == 0
    assert midi.note_nummer("G#3") == 56
    assert midi.note_nummer("Eb5") == 75
    assert midi.note_nummer("quatsch") is None
    assert midi.note_nummer("C-2") is None   # unter 0


def test_vlq():
    assert midi._vlq(0) == b"\x00"
    assert midi._vlq(127) == b"\x7f"
    assert midi._vlq(128) == b"\x81\x00"


def test_schreibt_gueltige_midi_datei(tmp_path):
    p = midi.schreibe(tmp_path / "t.mid", [(60, 0, 1, 80), (64, 1, 1, 80), (67, 2, 2, 80)],
                      tempo=120, titel="Test")
    daten = p.read_bytes()
    assert daten[:4] == b"MThd"
    assert b"MTrk" in daten
    assert struct.unpack(">IHHH", daten[4:14]) == (6, 0, 1, 480)   # Format 0, 1 Spur, 480 Ticks/Viertel
    assert len(daten) > 20


def test_noten_parsen_und_komponieren(tmp_path):
    events = musik.noten_parsen("C4/1 E4/1 G4/2 R/1 C4+E4+G4/2")
    assert len(events) == 6                                   # 3 Einzel + 3 Akkord; Pause erzeugt keine
    akkord = sorted(n for n, start, *_ in events if start == 5.0)   # Akkord bei Viertel 1+1+2+1=5
    assert akkord == [60, 64, 67]
    pfad = musik.komponieren(tmp_path, "C4/1 E4/1 G4/2", tempo=100, titel="Mein Lied")
    assert pfad is not None and pfad.suffix == ".mid" and pfad.exists()
    assert pfad.read_bytes()[:4] == b"MThd"


def test_komponieren_ohne_noten_gibt_nichts(tmp_path):
    assert musik.komponieren(tmp_path, "nur worte keine noten hier") is None
