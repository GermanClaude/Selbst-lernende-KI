"""Grok (xAI) als Gehirn: OpenAI-kompatibel (Muster wie Groq/Mammouth). Netzfreie Teile:
Config/Modelle/Provider-Auswahl/Schluessel/Setup. Modell-ID ist frei (xAI benennt oft um)."""
import types

from assistant import modelle
from assistant.config import DEFAULT_GROK_MODEL, GROK_BASE_URL, load_config
from assistant.permissions import PermissionManager
from assistant.providers import build_provider
from assistant.providers.grok_provider import GrokProvider
from assistant.tools import ToolContext, ToolRegistry


def _ctx(cfg, tmp_path):
    pm = PermissionManager(cfg.permissions, tmp_path, confirm_fn=lambda m, r=None: True)
    return ToolContext(permissions=pm, memory=None, extra={"config": cfg})


def test_config_und_props(tmp_path):
    cfg = load_config(tmp_path)
    assert cfg.grok.model == DEFAULT_GROK_MODEL
    assert cfg.grok.base_url == GROK_BASE_URL
    assert cfg.model_of("grok") == DEFAULT_GROK_MODEL
    cfg.provider.aktiv = "grok"
    cfg.grok_api_key = "testschluessel"
    assert cfg.api_key == "testschluessel"           # eigener Schluessel (kein Platzhalter)
    assert cfg.prices.for_provider("grok")[2] > 0


def test_modelle_und_namen():
    assert "grok" in modelle.MODELLE and modelle.MODELLE["grok"]
    assert modelle.MODELLE["grok"][0]["id"] == DEFAULT_GROK_MODEL
    assert "grok" in modelle.DENKTIEFEN
    assert modelle._GEHIRN_NAME.get("grok") == "Grok (xAI)"
    assert "grok" in modelle._EIGENE_MODELLE_OK


def test_freie_modell_id():
    # xAI benennt Modelle oft um - jede eingegebene ID bleibt erhalten (auch kuenftige Namen).
    m = types.SimpleNamespace(model="grok-5-flaggschiff", base_url="https://api.x.ai/v1",
                              max_tokens=8192, temperature=0.7, denken="aus")
    modelle.normalisiere_grok(m)
    assert m.model == "grok-5-flaggschiff"
    m2 = types.SimpleNamespace(model="", base_url="kaputt", max_tokens="x", temperature="y", denken="an")
    modelle.normalisiere_grok(m2)
    assert m2.model == DEFAULT_GROK_MODEL and m2.base_url == GROK_BASE_URL and m2.denken == "aus"


def test_build_provider(tmp_path):
    cfg = load_config(tmp_path)
    cfg.provider.aktiv = "grok"
    prov = build_provider(cfg, "sys", ToolRegistry(), _ctx(cfg, tmp_path))
    assert isinstance(prov, GrokProvider)
    assert prov.name == "grok" and "Grok" in prov.label


def test_schluessel_erkennung():
    from assistant.schluessel import provider_for_key

    assert provider_for_key("xai-abcDEF1234567890xyz") == "grok"


def test_schluessel_und_setup(tmp_path):
    import os

    from assistant.schluessel import PROVIDERS, braucht_schluessel, describe, key_of, save_key

    assert "grok" in PROVIDERS and braucht_schluessel("grok") is True
    cfg = load_config(tmp_path)
    assert key_of(cfg, "grok") in (None, "")
    try:
        save_key(cfg, "grok", "xai-mykey1234567890")   # schreibt auch os.environ[XAI_API_KEY]
        assert cfg.grok_api_key == "xai-mykey1234567890" and key_of(cfg, "grok") == "xai-mykey1234567890"
        ids = {p["id"]: p for p in describe(cfg)["providers"]}
        assert "grok" in ids and ids["grok"]["needs_key"] is True
    finally:
        os.environ.pop("XAI_API_KEY", None)    # globale Umgebung fuer andere Tests sauber halten
        os.environ.pop("GROK_API_KEY", None)
