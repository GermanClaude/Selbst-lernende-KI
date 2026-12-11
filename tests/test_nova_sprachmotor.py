"""Novas eigene Sprach-Engine: Text aufbereiten, Aussprache-Regeln, ONNX-Rechnung (mit Attrappe).
Ohne Netz, ohne Lautsprecher, ohne echtes Stimm-Modell."""
import io
import json
import threading
import wave

import pytest

from assistant import nova_aussprache as A
from assistant import nova_sprachmotor as M
from assistant import nova_stimme
from assistant import nova_text as T

AE, OE, UE, SZ = "\u00e4", "\u00f6", "\u00fc", "\u00df"


# ---------------------------------------------------------------- Text aufbereiten
@pytest.mark.parametrize("n, wort", [
    (0, "null"), (1, "eins"), (12, "zw" + OE + "lf"), (21, "einundzwanzig"), (100, "einhundert"),
    (101, "einhunderteins"), (1000, "eintausend"), (2026, "zweitausendsechsundzwanzig"),
    (1_000_001, "eine Million eins"), (3_500_000, "drei Millionen f" + UE + "nfhunderttausend"),
])
def test_zahlwoerter(n, wort):
    assert T.zahl(n) == wort


def test_jahr_und_ordnungszahl():
    assert T.jahr(1999) == "neunzehnhundertneunundneunzig"
    assert T.ordnungszahl(3) == "dritte" and T.ordnungszahl(11, "en") == "elften" and T.ordnungszahl(20) == "zwanzigste"


@pytest.mark.parametrize("ein, aus", [
    ("Am 11.12.2026 um 14:30 kostet es 3,5 % mehr.",
     "Am elften zw" + OE + "lften zweitausendsechsundzwanzig um vierzehn Uhr drei" + SZ + "ig kostet es drei Komma "
     "f" + UE + "nf Prozent mehr."),
    ("Version 1.170.0 ist da.", "Version eins Punkt einhundertsiebzig Punkt null ist da."),
    ("Das sind 1.234 Euro.", "Das sind eintausendzweihundertvierunddrei" + SZ + "ig Euro."),
    ("Es sind -5 \u00b0C.", "Es sind minus f" + UE + "nf Grad Celsius."),
    ("z. B. 2 GB", "zum Beispiel zwei Gigabyte"),
    ("Ich habe 1 Ordner.", "Ich habe ein Ordner."),
    ("Am 3. Mai", "Am dritten Mai"),
    ("Der 2. Versuch", "Der zweite Versuch"),
    ("Zum 2. Mal", "Zum zweiten Mal"),
    ("1. Datei " + OE + "ffnen\n2. Speichern", "Datei " + OE + "ffnen. Speichern"),
    ("Mehr unter https://x.de/y oder a.b@web.de", "Mehr unter Link oder a Punkt b at web Punkt de"),
    ("\u00a7 5", "Paragraf f" + UE + "nf"),
])
def test_normalisieren(ein, aus):
    assert T.normalisieren(ein) == aus


# ---------------------------------------------------------------- Aussprache
def _k(wort):
    return " ".join(A.wort_kuerzel(wort))


@pytest.mark.parametrize("wort, erwartet", [
    ("Sprache", "S p r ' a: x @"),                       # langes a vor ch (Woerterbuch)
    ("Tage", "t ' a: g @"),                              # offene Silbe: lang, g bleibt weich
    ("sagt", "z ' a: k t"),                              # sa-gen -> sagt: lang, Auslaut hart
    ("l" + OE + "schen", "l ' 9 S @ n"),                 # kein -chen
    ("K" + OE + "nig", "k ' 2: n I C"),                  # -ig -> ich
    ("Station", "S t a ts j ' o: n"),                    # Betonung auf -tion
    ("gespeichert", "g @ S p ' aI C 3 t"),               # ge- unbetont, sp am Stamm-Anfang
    ("Einstellungen", "' aI n S t % E l U N @ n"),       # trennbare Vorsilbe betont
    ("automatisch", "aU t o: m ' a: t I S"),             # -isch: Betonung davor
    ("Wetter", "v ' E t 3"),                             # -er -> 3
    ("eigenen", "' aI g @ n @ n"),
    ("NICHT", "n ' I C t"),                              # Grossbuchstaben-Wort, nicht buchstabiert
    ("Haus", "h ' aU s"),
    ("heute", "h ' OY t @"),
])
def test_wort_aussprache(wort, erwartet):
    assert _k(wort) == erwartet


def test_abkuerzungen_werden_buchstabiert():
    assert _k("PDF") == "p % e: d % e: ' E f"
    assert _k("KI") == "k % a: ' i:"
    assert _k("z") == "ts ' E t"
    assert A._ist_abkuerzung("f" + UE + "r") is False and A._ist_abkuerzung("USB") is True


def test_zusammensetzung_mit_sp_st_im_inneren():
    k = A.wort_kuerzel("Arbeitsspeicher")
    s = " ".join(k)
    assert "t s S p" in s and "%" in k                   # Arbeits|speicher, Nebenbetonung


def test_saetze_und_zeichen():
    saetze = A.saetze_in_lauten("Hallo, Nova! Wie geht es dir?")
    assert len(saetze) == 2
    assert saetze[0][-1] == "!" and saetze[1][-1] == "?" and "," in saetze[0]
    erlaubt = {z for werte in A._ZIEL.values() for z in werte} | {" ", ",", ".", "!", "?", ":", ";"}
    assert all(z in erlaubt for s in saetze for z in s)
    assert A.lautschrift("Hallo Nova.") == "hal\u02c8o\u02d0 n\u02c8o\u02d0v\u0251\u02d0."


def test_alles_ascii_im_quelltext():
    for modul in (A, T, M):
        quelle = open(modul.__file__, encoding="utf-8").read()
        assert all(ord(c) < 128 for c in quelle), modul.__name__


# ---------------------------------------------------------------- ONNX-Rechnung (Attrappe)
class Eingabe:
    def __init__(self, name):
        self.name = name


class FakeSitzung:
    def __init__(self, mit_sid=False):
        self.laeufe = []
        self.mit_sid = mit_sid

    def get_inputs(self):
        namen = ["input", "input_lengths", "scales"] + (["sid"] if self.mit_sid else [])
        return [Eingabe(n) for n in namen]

    def run(self, _ausgaben, eingabe):
        import numpy as np

        self.laeufe.append({k: v.tolist() for k, v in eingabe.items()})
        n = int(eingabe["input_lengths"][0])
        return [np.full((1, 1, n * 10), 2.0, dtype=np.float32)]    # zu laut -> wird begrenzt


@pytest.fixture
def konfig(tmp_path):
    ids = {"_": [0], "^": [1], "$": [2], " ": [3], ".": [10], ",": [11], "!": [12], "?": [13], "a": [14], "h": [20],
           "l": [24], "n": [26], "o": [27], "v": [34], "\u0251": [51], "\u02c8": [120], "\u02d0": [122]}
    pfad = tmp_path / "stimme.onnx.json"
    pfad.write_text(json.dumps({"audio": {"sample_rate": 22050}, "phoneme_id_map": ids,
                                "inference": {"noise_scale": 0.5, "length_scale": 1.0, "noise_w": 0.333}}),
                    encoding="utf-8")
    return pfad


def test_laut_nummern_wie_beim_training(konfig, tmp_path):
    m = M.EigenerMotor(tmp_path / "x.onnx", konfig, sitzung=FakeSitzung())
    assert m.ids(["h", "a", "\u0261"]) == [1, 0, 20, 0, 14, 0, 2]      # unbekanntes Zeichen faellt weg


def test_rechnen_tempo_und_wav(konfig, tmp_path):
    sitzung = FakeSitzung(mit_sid=True)
    m = M.EigenerMotor(tmp_path / "x.onnx", konfig, laenge=0.8, sitzung=sitzung)
    daten = m.wav("Hallo Nova. Wie geht's?")
    with wave.open(io.BytesIO(daten)) as w:
        assert w.getframerate() == 22050 and w.getnchannels() == 1 and w.getsampwidth() == 2
        pcm = w.readframes(w.getnframes())
    assert len(sitzung.laeufe) == 2                                    # zwei Saetze
    assert sitzung.laeufe[0]["scales"] == pytest.approx([0.5, 0.8, 0.333])
    assert sitzung.laeufe[0]["sid"] == [0]
    assert max(pcm[0:2], pcm[2:4]) == (32767).to_bytes(2, "little", signed=True)   # begrenzt, kein Ueberlauf
    assert b"\x00\x00" * int(22050 * M.PAUSE_ZWISCHEN_SAETZEN) in pcm            # Pause zwischen den Saetzen


def test_ein_auftrag_zur_zeit(konfig, tmp_path):
    m = M.EigenerMotor(tmp_path / "x.onnx", konfig, sitzung=FakeSitzung())
    fehler = []

    def los():
        try:
            m.wav("Hallo.")
        except Exception as exc:  # noqa: BLE001
            fehler.append(exc)

    faeden = [threading.Thread(target=los) for _ in range(4)]
    for f in faeden:
        f.start()
    for f in faeden:
        f.join()
    assert not fehler and m.lebt()
    m.beenden()
    assert not m.lebt()


def test_nova_stimme_waehlt_eigenen_motor(monkeypatch, konfig, tmp_path):
    gebaut = []

    class Fake:
        def __init__(self, onnx, konf, laenge):
            gebaut.append(laenge)

        def lebt(self):
            return True

        def beenden(self):
            pass

    monkeypatch.setattr(nova_stimme, "bereit", lambda name="", art=None: True)
    monkeypatch.setattr(M, "EigenerMotor", Fake)
    nova_stimme.beenden()
    try:
        a = nova_stimme.motor("kerstin", 1.25, art="eigen")
        b = nova_stimme.motor("kerstin", 1.25)
        assert isinstance(a, Fake) and a is b and gebaut == [0.8]
    finally:
        nova_stimme._MOTOREN.clear()


def test_motor_art():
    assert nova_stimme.motor_art("PIPER") == "piper" and nova_stimme.motor_art("quatsch") == "eigen"
    nova_stimme.art_setzen("piper")
    try:
        assert nova_stimme.motor_art() == "piper"
    finally:
        nova_stimme.art_setzen("eigen")
