import sys
from array import array
from pathlib import Path
from types import SimpleNamespace

from assistant import voice
from assistant.config import VoiceSettings


def _pcm(seconds, loud=True):
    value = 8000 if loud else 0
    return array("h", [value, -value] * int(8000 * seconds)).tobytes()


def test_split_audio_cuts_at_quiet_point():
    pcm = _pcm(27) + _pcm(1, loud=False) + _pcm(20)
    chunks = voice.split_audio(pcm)
    assert b"".join(chunks) == pcm
    assert len(chunks) == 2
    first_seconds = len(chunks[0]) / 32000
    assert 27 <= first_seconds <= 28  # in der Sprechpause geschnitten


def test_split_audio_long_recording_all_chunks_short():
    pcm = _pcm(95)
    chunks = voice.split_audio(pcm)
    assert b"".join(chunks) == pcm
    assert all(len(c) <= 30 * 32000 for c in chunks)


def test_problem_explains_missing_packages(monkeypatch):
    monkeypatch.setattr(voice, "_importable", lambda name: False)
    msg = voice.VoiceCapture(VoiceSettings()).problem()
    assert "sounddevice" in msg and "/sprache einrichten" in msg


def test_problem_in_der_exe_nennt_fehlende_pakete(monkeypatch):
    """In der fertigen .exe (frozen) nennt die Meldung die fehlenden Pakete klar - genau diese Meldung
    sah der Nutzer ('... in dieser KI.exe nicht enthalten')."""
    monkeypatch.setattr(voice, "_importable", lambda name: False)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    msg = voice.VoiceCapture(VoiceSettings()).problem()
    assert "KI.exe" in msg and "sounddevice" in msg and "SpeechRecognition" in msg


def test_build_spec_sammelt_sprachpakete_unabhaengig():
    """ki.spec muss sounddevice UND SpeechRecognition buendeln - in EIGENEN try-Bloecken, damit ein
    fehlendes faster-whisper die Spracheingabe nicht aus der .exe wirft (Regressionsschutz)."""
    spec = (Path(__file__).resolve().parent.parent / "packaging" / "ki.spec").read_text(encoding="utf-8")
    assert 'collect_dynamic_libs("sounddevice")' in spec
    assert 'collect_all("speech_recognition")' in spec     # war frueher gar nicht enthalten
    sd = spec.index('collect_dynamic_libs("sounddevice")')
    sr = spec.index('collect_all("speech_recognition")')
    fw = spec.index("import faster_whisper  # noqa")       # die echte Code-Zeile, nicht der Kommentar
    assert sd < fw and sr < fw                             # beide Sprachpakete VOR faster-whisper
    # ... und jeweils in einem eigenen, vorher geschlossenen try (ein 'except' trennt sie):
    assert "except" in spec[sd:sr], "sounddevice und SpeechRecognition brauchen getrennte try-Bloecke"
    assert "except" in spec[sr:fw], "SpeechRecognition und faster-whisper duerfen nicht im selben try stehen"


def test_backend_choice(monkeypatch):
    monkeypatch.setattr(voice, "_importable", lambda name: name in ("sounddevice", "speech_recognition"))
    assert voice.VoiceCapture(VoiceSettings()).backend() == "google"
    assert voice.VoiceCapture(VoiceSettings()).problem() is None
    assert voice.VoiceCapture(VoiceSettings(erkennung="whisper")).backend() is None


def test_short_press_without_speech_returns_nothing():
    cap = voice.VoiceCapture(VoiceSettings())
    cap._frames = [b"\0\0" * 1000]  # 1/16 s
    assert cap.stop() == ""


def test_install_voice_packages_uses_pip():
    calls = []
    ok, msg = voice.install_voice_packages(
        run=lambda cmd, **kw: calls.append(cmd) or SimpleNamespace(returncode=0, stdout="", stderr="")
    )
    assert ok and calls[0][1:4] == ["-m", "pip", "install"] and "sounddevice" in calls[0]


class _FakeSR:
    """Nachbau von speech_recognition fuer die Fehlerfaelle."""

    class UnknownValueError(Exception):
        pass

    class RequestError(Exception):
        pass

    class AudioData:
        def __init__(self, data, rate, width):
            self.data = data

    def __init__(self, results):
        self.results = list(results)
        outer = self

        class Recognizer:
            operation_timeout = None

            def recognize_google(self, audio, language):
                outer.timeout = self.operation_timeout
                result = outer.results.pop(0)
                if isinstance(result, Exception):
                    raise result
                return result

        self.Recognizer = Recognizer


def test_google_keeps_partial_text_when_one_chunk_fails(monkeypatch):
    import sys

    fake = _FakeSR(["Erster Teil", _FakeSR.RequestError("weg"), _FakeSR.RequestError("weg"), "dritter Teil"])
    monkeypatch.setitem(sys.modules, "speech_recognition", fake)
    text = voice.VoiceCapture(VoiceSettings())._transcribe_google(_pcm(29) + _pcm(29) + _pcm(10))
    assert text == "Erster Teil […] dritter Teil"
    assert fake.timeout == 20  # nie endlos warten


def test_google_retries_once(monkeypatch):
    import sys

    fake = _FakeSR([OSError("kurz weg"), "geklappt"])
    monkeypatch.setitem(sys.modules, "speech_recognition", fake)
    assert voice.VoiceCapture(VoiceSettings())._transcribe_google(_pcm(5)) == "geklappt"


def test_google_offline_gives_clear_error(monkeypatch):
    import sys

    import pytest

    fake = _FakeSR([_FakeSR.RequestError("x"), _FakeSR.RequestError("x")])
    monkeypatch.setitem(sys.modules, "speech_recognition", fake)
    with pytest.raises(voice.VoiceError, match="Internet"):
        voice.VoiceCapture(VoiceSettings())._transcribe_google(_pcm(5))
    fake = _FakeSR([OSError("FLAC conversion utility not available")])
    monkeypatch.setitem(sys.modules, "speech_recognition", fake)
    with pytest.raises(voice.VoiceError, match="flac"):
        voice.VoiceCapture(VoiceSettings())._transcribe_google(_pcm(5))


def test_setup_installs_what_is_configured():
    assert voice.VoiceCapture(VoiceSettings()).packages() == ["sounddevice", "SpeechRecognition"]
    assert voice.VoiceCapture(VoiceSettings(erkennung="whisper")).packages() == ["sounddevice", "faster-whisper"]


# ---- Vorlesen: ehrlich melden, WARUM kein Ton kommt (statt stumm nichts) ---------------------
def test_voiceoutput_meldet_grund_wenn_stimme_nicht_startet(monkeypatch):
    """Die freie Computerstimme meldet 'available' erst, nachdem ihr Hintergrund-Thread pyttsx3
    gestartet hat. VoiceOutput muss darauf warten und, wenn sie nicht spricht, einen Grund nennen -
    sonst hoert der Nutzer stumm nichts, ohne jeden Hinweis (genau der gemeldete Fehler)."""

    class _Stumm:
        available = False
        fehler = "Computerstimme (SAPI) startet nicht: boom"

        def warte_bereit(self, timeout=2.0):
            return self.available

    monkeypatch.setattr(voice, "build_speaker", lambda *a, **k: _Stumm())
    vo = voice.VoiceOutput(True, VoiceSettings(), {})
    assert vo.enabled is False
    assert "SAPI" in vo.grund


def test_voiceoutput_bleibt_an_wenn_stimme_bereit(monkeypatch):
    class _Spricht:
        available = True
        fehler = ""

        def __init__(self):
            self.gesprochen = []

        def warte_bereit(self, timeout=2.0):
            return True

        def speak(self, text):
            self.gesprochen.append(text)

    spk = _Spricht()
    monkeypatch.setattr(voice, "build_speaker", lambda *a, **k: spk)
    vo = voice.VoiceOutput(True, VoiceSettings(), {})
    assert vo.enabled is True and vo.grund == ""
    vo.speak("hallo")
    assert spk.gesprochen == ["hallo"]


def test_speaker_ohne_pyttsx3_nennt_grund(monkeypatch):
    monkeypatch.setattr(voice, "_importable", lambda name: False)
    spk = voice.Speaker("de")
    assert spk.available is False
    assert spk.warte_bereit(0.1) is False     # blockiert nicht und sagt ehrlich: nein
    assert "pyttsx3" in spk.fehler
