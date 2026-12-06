"""IONOS AI Model Hub als Gehirn: OpenAI-kompatibel (Muster wie Groq/Grok). Netzfreie Teile:
Config/Modelle/Provider-Auswahl/Schluessel/Setup. Modell-ID ist frei; Zugang per Token (kein festes Praefix,
darum beim Einrichten ausdruecklich IONOS waehlen)."""
import types

from assistant import modelle
from assistant.config import DEFAULT_IONOS_MODEL, IONOS_BASE_URL, load_config
from assistant.permissions import PermissionManager
from assistant.providers import build_provider
from assistant.providers.ionos_provider import IonosProvider
from assistant.tools import ToolContext, ToolRegistry


def _ctx(cfg, tmp_path):
    pm = PermissionManager(cfg.permissions, tmp_path, confirm_fn=lambda m, r=None: True)
    return ToolContext(permissions=pm, memory=None, extra={"config": cfg})


def test_config_und_props(tmp_path):
    cfg = load_config(tmp_path)
    assert cfg.ionos.model == DEFAULT_IONOS_MODEL
    assert cfg.ionos.base_url == IONOS_BASE_URL
    assert cfg.model_of("ionos") == DEFAULT_IONOS_MODEL
    cfg.provider.aktiv = "ionos"
    cfg.ionos_api_key = "token-testschluessel"
    assert cfg.api_key == "token-testschluessel"      # eigener Token (kein Platzhalter)
    assert cfg.prices.for_provider("ionos")[2] > 0


def test_modelle_und_namen():
    assert "ionos" in modelle.MODELLE and modelle.MODELLE["ionos"]
    assert modelle.MODELLE["ionos"][0]["id"] == DEFAULT_IONOS_MODEL
    assert "ionos" in modelle.DENKTIEFEN
    assert modelle._GEHIRN_NAME.get("ionos") == "IONOS"
    assert "ionos" in modelle._EIGENE_MODELLE_OK


def test_freie_modell_id():
    # IONOS-Modelle haben IDs mit "/" - jede eingegebene ID bleibt erhalten.
    m = types.SimpleNamespace(model="mistralai/Mistral-Small-3.2-24B-Instruct",
                              base_url="https://openai.inference.de-txl.ionos.com/v1",
                              max_tokens=8192, temperature=0.7, denken="aus")
    modelle.normalisiere_ionos(m)
    assert m.model == "mistralai/Mistral-Small-3.2-24B-Instruct"
    m2 = types.SimpleNamespace(model="", base_url="kaputt", max_tokens="x", temperature="y", denken="an")
    modelle.normalisiere_ionos(m2)
    assert m2.model == DEFAULT_IONOS_MODEL and m2.base_url == IONOS_BASE_URL and m2.denken == "aus"


def test_build_provider(tmp_path):
    cfg = load_config(tmp_path)
    cfg.provider.aktiv = "ionos"
    prov = build_provider(cfg, "sys", ToolRegistry(), _ctx(cfg, tmp_path))
    assert isinstance(prov, IonosProvider)
    assert prov.name == "ionos" and "IONOS" in prov.label


def test_schluessel_und_setup(tmp_path):
    import os

    from assistant.schluessel import PROVIDERS, braucht_schluessel, describe, key_of, save_key

    assert "ionos" in PROVIDERS and braucht_schluessel("ionos") is True
    cfg = load_config(tmp_path)
    assert key_of(cfg, "ionos") in (None, "")
    try:
        save_key(cfg, "ionos", "ionos-token-1234567890")   # schreibt auch os.environ[IONOS_API_KEY]
        assert cfg.ionos_api_key == "ionos-token-1234567890" and key_of(cfg, "ionos") == "ionos-token-1234567890"
        ids = {p["id"]: p for p in describe(cfg)["providers"]}
        assert "ionos" in ids and ids["ionos"]["needs_key"] is True
    finally:
        os.environ.pop("IONOS_API_KEY", None)    # globale Umgebung fuer andere Tests sauber halten
        os.environ.pop("IONOS_TOKEN", None)
