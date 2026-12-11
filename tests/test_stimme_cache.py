"""Stimmen-Zustand fuer die Oberflaeche: kurz zwischengespeichert (state() fragt ihn bei jeder Aenderung)
und die Mikrofon-Pruefung laedt dafuer kein ctranslate2."""
from types import SimpleNamespace

from assistant import voice as voicemod
from assistant import whisper_motor
from assistant.app.controller_oberflaeche import OberflaecheMixin


class Ding(OberflaecheMixin):
    def __init__(self):
        self.config = SimpleNamespace(voice=SimpleNamespace(stimme="frei", stimme_name=""))
        self.berechnet = 0

    def _stimme_zustand_neu(self):
        self.berechnet += 1
        return {"aktiv": self.config.voice.stimme, "optionen": [{"id": "frei"}]}


def test_zwischengespeichert_und_kopie():
    d = Ding()
    a = d.stimme_zustand()
    a["optionen"].append("kaputt")              # wer das Ergebnis aendert, aendert nicht den Speicher
    b = d.stimme_zustand()
    assert d.berechnet == 1 and b["optionen"] == [{"id": "frei"}]


def test_neu_bei_anderer_stimme_download_und_nach_ablauf(monkeypatch):
    d = Ding()
    d.stimme_zustand()
    d.config.voice.stimme = "nova"
    assert d.stimme_zustand()["aktiv"] == "nova" and d.berechnet == 2
    d._downloads_laufend = {"Novas Stimme"}
    d.stimme_zustand()
    assert d.berechnet == 3
    d._downloads_laufend = set()
    d.stimme_zustand()
    assert d.berechnet == 4
    d._stimme_cache = (d._stimme_cache[0] - 31, *d._stimme_cache[1:])   # 30 s vorbei
    d.stimme_zustand()
    assert d.berechnet == 5
    d._lokal_install_laeuft = True                  # Chatterbox-Einrichtung startet / endet
    d.stimme_zustand()
    d._lokal_install_laeuft = False
    d.stimme_zustand()
    assert d.berechnet == 7


def test_stimme_api_vergisst_den_speicher():
    d = Ding()
    d.stimme_zustand()
    try:
        d.stimme_api({"action": "laden"})
    except Exception:  # noqa: BLE001 - hier zaehlt nur das Vergessen davor
        pass
    assert "_stimme_cache" not in d.__dict__


def test_mikrofon_pruefung_ohne_gpu_abfrage(monkeypatch):
    def nie(*_a, **_k):
        raise AssertionError("problem() darf die GPU nicht abfragen")

    monkeypatch.setattr(whisper_motor, "gpu_anzahl", nie)
    monkeypatch.setattr(whisper_motor, "gpu_bereit", nie)
    monkeypatch.setattr(voicemod, "_importable", lambda name: True)
    cap = voicemod.VoiceCapture(SimpleNamespace(erkennung="auto"))
    assert cap.problem() is None


def test_ohne_modell_keine_gpu_abfrage(monkeypatch):
    def nie(*_a, **_k):
        raise AssertionError("ohne Modell nicht nach der GPU fragen")

    monkeypatch.setattr(whisper_motor, "modell_heruntergeladen", lambda modell: False)
    monkeypatch.setattr(whisper_motor, "gpu_bereit", nie)
    monkeypatch.setattr(voicemod, "_importable", lambda name: True)
    cap = voicemod.VoiceCapture(SimpleNamespace(erkennung="auto", whisper_modell="large-v3-turbo"))
    assert cap.backend() == "google"


def test_sackgassen_stimmen_in_der_exe_ausgeblendet(monkeypatch):
    """Piper (alt) und Kokoro lassen sich in der fertigen exe nicht nachinstallieren -> dort nicht anbieten,
    ausser sie sind gerade gewaehlt. Im Quelltext (nicht frozen) bleiben sie sichtbar."""
    monkeypatch.setattr(voicemod, "_importable", lambda name: False)
    monkeypatch.setattr(voicemod.sys, "frozen", True, raising=False)
    assert not voicemod.in_auswahl_zeigen("piper") and not voicemod.in_auswahl_zeigen("kokoro")
    assert voicemod.in_auswahl_zeigen("piper", aktiv="piper")
    assert voicemod.in_auswahl_zeigen("nova") and voicemod.in_auswahl_zeigen("frei")
    monkeypatch.setattr(voicemod.sys, "frozen", False, raising=False)
    assert voicemod.in_auswahl_zeigen("kokoro")
