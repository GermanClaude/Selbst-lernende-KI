"""Stimme waehlen: kostenlose Computerstimme oder realistische Cloud-Stimme (OpenAI/ElevenLabs)."""
import json

from assistant import voice as voicemod
from assistant.config import PermissionSettings, VoiceSettings, load_config
from assistant.permissions import PermissionManager
from assistant.tools import ToolContext, build_registry

from tests.test_erlauben import _cli


class _Fake:
    """Nimmt die HTTP-Aufrufe der Cloud-Stimme auf, ohne ins Netz zu gehen."""
    def __init__(self):
        self.calls = []

    def __call__(self, url, data, headers):
        self.calls.append((url, json.loads(data.decode("utf-8")), headers))
        return b""  # bei gesetztem http wird nichts abgespielt


def _spk(provider, settings, key="k-123"):
    fake = _Fake()
    spk = voicemod.CloudSpeaker(provider, key, settings, "de", http=fake)
    assert spk.available
    spk.say("Hallo Welt")
    assert spk.wait(5)
    spk.stop()
    return fake


def test_build_speaker_frei_ohne_schluessel():
    # "frei" -> immer die kostenlose Speaker-Klasse (pyttsx3), nie Cloud.
    spk = voicemod.build_speaker(VoiceSettings(stimme="frei"), {"openai": "x"}, http=_Fake())
    assert isinstance(spk, voicemod.Speaker)
    # "openai" gewaehlt, aber kein Schluessel -> Rueckfall auf die kostenlose Stimme.
    spk2 = voicemod.build_speaker(VoiceSettings(stimme="openai"), {"openai": None}, http=_Fake())
    assert isinstance(spk2, voicemod.Speaker)


def test_build_speaker_openai_mit_schluessel_ist_cloud():
    spk = voicemod.build_speaker(VoiceSettings(stimme="openai"), {"openai": "sk-proj-abc"}, http=_Fake())
    assert isinstance(spk, voicemod.CloudSpeaker) and spk.provider == "openai"


def test_cloud_openai_request_shape():
    fake = _spk("openai", VoiceSettings(stimme="openai", stimme_name="cedar", stimme_anweisung="freundlich"))
    url, body, headers = fake.calls[0]
    assert url == voicemod.OPENAI_TTS_URL
    assert body["model"] == voicemod.OPENAI_TTS_MODELL and body["voice"] == "cedar"
    assert body["response_format"] == "pcm" and body["instructions"] == "freundlich"
    assert headers["Authorization"].startswith("Bearer ")


def test_cloud_elevenlabs_request_shape():
    fake = _spk("elevenlabs", VoiceSettings(stimme="elevenlabs", stimme_name="voice-42"))
    url, body, headers = fake.calls[0]
    assert url.startswith(voicemod.ELEVEN_TTS_URL + "voice-42")
    assert "output_format=pcm_24000" in url
    assert body["model_id"] == voicemod.ELEVEN_MODELL and body["text"] == "Hallo Welt"
    assert headers["xi-api-key"] == "k-123"


def test_set_stimme_speichert_und_meldet_fehlenden_schluessel(tmp_path, monkeypatch):
    c = _cli(tmp_path, [], monkeypatch)
    r = c.set_stimme("openai")
    assert r["stimme"] == "openai" and r["fehlt_schluessel"] is True  # kein OpenAI-Schluessel im Test
    assert load_config(tmp_path).voice.stimme == "openai"
    r2 = c.set_stimme("elevenlabs", "meine-stimme")
    assert r2["stimme"] == "elevenlabs"
    cfg = load_config(tmp_path)
    assert cfg.voice.stimme == "elevenlabs" and cfg.voice.stimme_name == "meine-stimme"
    # unbekannte Stimme -> Fehler
    import pytest
    with pytest.raises(ValueError):
        c.set_stimme("quatsch")


def test_elevenlabs_schluessel_speichern(tmp_path, monkeypatch):
    import os
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    c = _cli(tmp_path, [], monkeypatch)
    try:
        c.set_elevenlabs_key("xi-geheim")
        assert load_config(tmp_path).elevenlabs_api_key == "xi-geheim"
        assert c.set_stimme("elevenlabs")["fehlt_schluessel"] is False
    finally:
        os.environ.pop("ELEVENLABS_API_KEY", None)  # set_elevenlabs_key schreibt os.environ direkt


def test_werkzeug_stimme_waehlen(tmp_path):
    root = tmp_path
    (root / "config").mkdir()
    reg = build_registry()
    pm = PermissionManager(PermissionSettings(safe_mode=False, auto_confirm=True), root,
                           confirm_fn=lambda m, r: True)
    gewaehlt = {}

    def setter(stimme, name=""):
        gewaehlt["stimme"], gewaehlt["name"] = stimme, name
        return {"ok": True, "stimme": stimme, "name": name, "fehlt_schluessel": stimme == "elevenlabs",
                "info": voicemod.stimme_info(stimme)}

    ctx = ToolContext(permissions=pm, extra={"set_stimme": setter})
    out, err = reg.execute(ctx, "stimme_waehlen", {"stimme": "openai", "name": "nova"})
    assert not err and gewaehlt == {"stimme": "openai", "name": "nova"} and "nova" not in out.lower()
    out2, _ = reg.execute(ctx, "stimme_waehlen", {"stimme": "elevenlabs"})
    assert "Schluessel" in out2 or "schluessel" in out2.lower()


def test_stimme_info():
    assert voicemod.stimme_info("openai")["kostenlos"] is False
    assert voicemod.stimme_info("frei")["kostenlos"] is True
    assert voicemod.stimme_info("gibtsnicht")["id"] == "frei"  # unbekannt -> Standard


def test_app_stimme_api(tmp_path, monkeypatch):
    import os
    from assistant.app.controller import AppController

    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)  # kein geleakter Schluessel aus anderen Tests
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    cfg.anthropic_api_key = cfg.anthropic_api_key or "sk-ant-test"
    ctl = AppController(cfg, lambda e: None)
    try:
        z = ctl.state()["stimme"]
        assert z["aktiv"] == "frei" and any(o["id"] == "openai" for o in z["optionen"])
        assert z["openai_stimmen"] and z["openai_standard"] in z["openai_stimmen"]
        # Ohne ElevenLabs-Schluessel: Liste leer, Auswahl meldet fehlenden Schluessel.
        assert ctl.stimme_api({"action": "laden"})["stimmen"] == []
        r = ctl.stimme_api({"action": "waehlen", "stimme": "elevenlabs"})
        assert r["ok"] and r["state"]["stimme"]["aktiv"] == "elevenlabs" and r["fehlt_schluessel"] is True
        # Schluessel speichern -> Option hat jetzt einen Schluessel.
        r2 = ctl.stimme_api({"action": "schluessel", "key": "xi-abc"})
        eleven = next(o for o in r2["state"]["stimme"]["optionen"] if o["id"] == "elevenlabs")
        assert r2["ok"] and eleven["hat_schluessel"] is True
    finally:
        ctl.shutdown()
        os.environ.pop("ELEVENLABS_API_KEY", None)  # unsere "schluessel"-Aktion wieder aufraeumen


def test_build_speaker_fishaudio_mit_schluessel_ist_cloud():
    spk = voicemod.build_speaker(VoiceSettings(stimme="fishaudio"), {"fishaudio": "fa-abc"}, http=_Fake())
    assert isinstance(spk, voicemod.CloudSpeaker) and spk.provider == "fishaudio"
    # ohne Schluessel -> Rueckfall auf die kostenlose Stimme
    spk2 = voicemod.build_speaker(VoiceSettings(stimme="fishaudio"), {"fishaudio": None}, http=_Fake())
    assert isinstance(spk2, voicemod.Speaker)


def test_cloud_fishaudio_request_shape():
    fake = _spk("fishaudio", VoiceSettings(stimme="fishaudio", stimme_name="modell-123"))
    url, body, headers = fake.calls[0]
    assert url == voicemod.FISH_TTS_URL
    assert body["text"] == "Hallo Welt" and body["format"] == "pcm"
    assert body["sample_rate"] == voicemod._TTS_RATE
    assert body["reference_id"] == "modell-123"          # gewaehltes Stimm-Modell
    assert headers["Authorization"] == "Bearer k-123"
    assert headers["model"] == voicemod.FISH_MODELL       # kostenloses Modell als Standard


def test_cloud_fishaudio_ohne_stimmname_ohne_reference():
    fake = _spk("fishaudio", VoiceSettings(stimme="fishaudio"))
    _url, body, _headers = fake.calls[0]
    assert "reference_id" not in body                     # Standardstimme des Modells


def test_stimme_keys_enthaelt_fishaudio(tmp_path):
    cfg = load_config(tmp_path)
    cfg.fishaudio_api_key = "fa-xyz"
    assert cfg.stimme_keys.get("fishaudio") == "fa-xyz"
