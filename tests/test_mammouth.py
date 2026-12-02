"""Mammouth AI als Gehirn: EIN Schluessel, viele Modelle (OpenAI-kompatibler Aggregator, Muster wie
OpenRouter/Groq). Netzfreie Teile: Config/Modelle/Provider-Auswahl/Schluessel/Setup."""
import types

from assistant import modelle
from assistant.config import DEFAULT_MAMMOUTH_MODEL, MAMMOUTH_BASE_URL, load_config
from assistant.permissions import PermissionManager
from assistant.providers import build_provider
from assistant.providers.mammouth_provider import MammouthProvider
from assistant.tools import ToolContext, ToolRegistry


def _ctx(cfg, tmp_path):
    pm = PermissionManager(cfg.permissions, tmp_path, confirm_fn=lambda m, r=None: True)
    return ToolContext(permissions=pm, memory=None, extra={"config": cfg})


def test_config_und_props(tmp_path):
    cfg = load_config(tmp_path)
    assert cfg.mammouth.model == DEFAULT_MAMMOUTH_MODEL
    assert cfg.mammouth.base_url == MAMMOUTH_BASE_URL
    assert cfg.model_of("mammouth") == DEFAULT_MAMMOUTH_MODEL
    cfg.provider.aktiv = "mammouth"
    cfg.mammouth_api_key = "testschluessel"
    assert cfg.api_key == "testschluessel"           # eigener Schluessel (kein Platzhalter)
    assert cfg.prices.for_provider("mammouth")[2] > 0


def test_modelle_und_namen():
    assert "mammouth" in modelle.MODELLE and modelle.MODELLE["mammouth"]
    assert modelle.MODELLE["mammouth"][0]["id"] == DEFAULT_MAMMOUTH_MODEL
    assert any(m["id"] == "claude-opus-5-5" for m in modelle.MODELLE["mammouth"])  # Aggregator: fremde Modelle
    assert "mammouth" in modelle.DENKTIEFEN
    assert modelle._GEHIRN_NAME.get("mammouth") == "Mammouth AI"
    assert "mammouth" in modelle._EIGENE_MODELLE_OK


def test_freie_modell_id():
    m = types.SimpleNamespace(model="gpt-6.2-astra", base_url="https://api.mammouth.ai/v1",
                              max_tokens=8192, temperature=0.7, denken="aus")
    modelle.normalisiere_mammouth(m)
    assert m.model == "gpt-6.2-astra"                 # jede Mammouth-ID bleibt erhalten
    m2 = types.SimpleNamespace(model="", base_url="kaputt", max_tokens="x", temperature="y", denken="an")
    modelle.normalisiere_mammouth(m2)
    assert m2.model == DEFAULT_MAMMOUTH_MODEL and m2.base_url == MAMMOUTH_BASE_URL and m2.denken == "aus"


def test_build_provider(tmp_path):
    cfg = load_config(tmp_path)
    cfg.provider.aktiv = "mammouth"
    prov = build_provider(cfg, "sys", ToolRegistry(), _ctx(cfg, tmp_path))
    assert isinstance(prov, MammouthProvider)
    assert prov.name == "mammouth" and "Mammouth" in prov.label


def test_schluessel_und_setup(tmp_path):
    import os

    from assistant.schluessel import PROVIDERS, braucht_schluessel, describe, key_of, save_key

    assert "mammouth" in PROVIDERS and braucht_schluessel("mammouth") is True
    cfg = load_config(tmp_path)
    assert key_of(cfg, "mammouth") in (None, "")
    try:
        save_key(cfg, "mammouth", "mykey12345")   # schreibt auch os.environ[MAMMOUTH_API_KEY]
        assert cfg.mammouth_api_key == "mykey12345" and key_of(cfg, "mammouth") == "mykey12345"
        ids = {p["id"]: p for p in describe(cfg)["providers"]}
        assert "mammouth" in ids and ids["mammouth"]["needs_key"] is True
    finally:
        os.environ.pop("MAMMOUTH_API_KEY", None)   # globale Umgebung fuer andere Tests sauber halten
