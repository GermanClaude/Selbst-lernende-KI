"""Strata als lokales Gehirn (OpenAI-kompatibel, KEIN Schluessel). Muster wie Groq, aber: api_key-Platzhalter
'strata', kostenlos, Preise 0, nicht im Auto-Umschalt-Keys-Dict. Netzfreie Teile."""
import types

from assistant import modelle
from assistant.config import DEFAULT_STRATA_MODEL, STRATA_BASE_URL, load_config
from assistant.permissions import PermissionManager
from assistant.providers import build_provider
from assistant.providers.strata_provider import StrataProvider
from assistant.tools import ToolContext, ToolRegistry


def _ctx(cfg, tmp_path):
    pm = PermissionManager(cfg.permissions, tmp_path, confirm_fn=lambda m, r=None: True)
    return ToolContext(permissions=pm, memory=None, extra={"config": cfg})


def test_config_defaults_und_props(tmp_path):
    cfg = load_config(tmp_path)
    assert cfg.strata.model == DEFAULT_STRATA_MODEL
    assert cfg.strata.base_url == STRATA_BASE_URL
    assert cfg.model_of("strata") == DEFAULT_STRATA_MODEL
    assert cfg.prices.for_provider("strata") == (0.0, 0.0, 0.0)
    cfg.provider.aktiv = "strata"
    assert cfg.api_key == "strata"       # Platzhalter, kein echter Schluessel
    assert cfg.kostenlos is True


def test_modelle_und_namen():
    assert "strata" in modelle.MODELLE and modelle.MODELLE["strata"]
    assert modelle.MODELLE["strata"][0]["id"] == DEFAULT_STRATA_MODEL
    assert "strata" in modelle.DENKTIEFEN
    assert modelle._GEHIRN_NAME.get("strata") == "Strata"
    assert "strata" in modelle._EIGENE_MODELLE_OK


def test_normalisiere_faengt_unsinn():
    s = types.SimpleNamespace(model="", base_url="kaputt", max_tokens="x", temperature="y",
                              denken="an", kontext="z")
    modelle.normalisiere_strata(s)
    assert s.model == DEFAULT_STRATA_MODEL and s.base_url == STRATA_BASE_URL
    assert s.denken == "aus" and isinstance(s.max_tokens, int) and isinstance(s.temperature, float)


def test_lokale_http_adresse_bleibt():
    s = types.SimpleNamespace(model="qwen", base_url="http://127.0.0.1:8080/v1", max_tokens=8192,
                              temperature=0.7, denken="aus", kontext=16384)
    modelle.normalisiere_strata(s)
    assert s.base_url == "http://127.0.0.1:8080/v1"   # lokale http-Adresse erlaubt


def test_build_provider_waehlt_strata(tmp_path):
    cfg = load_config(tmp_path)
    cfg.provider.aktiv = "strata"
    prov = build_provider(cfg, "sys", ToolRegistry(), _ctx(cfg, tmp_path))
    assert isinstance(prov, StrataProvider)
    assert prov.name == "strata" and "Strata" in prov.label


def test_kein_auto_umschalten_ohne_schluessel(tmp_path):
    # Strata aktiv, keine Schluessel -> bleibt strata (anders als ein Provider, der einen Schluessel braucht).
    (tmp_path / "config").mkdir(parents=True, exist_ok=True)
    (tmp_path / "config" / "settings.toml").write_text('[provider]\naktiv = "strata"\n', encoding="utf-8")
    cfg = load_config(tmp_path)
    assert cfg.active_provider == "strata"


def test_setup_waehlt_ohne_schluessel_und_listet(tmp_path):
    from assistant.schluessel import PROVIDERS, describe, setup

    assert PROVIDERS.get("strata", {}).get("ohne_schluessel") is True
    cfg = load_config(tmp_path)
    r = setup(cfg, provider="strata", test=False)
    assert r["ok"] and r["provider"] == "strata"
    assert cfg.active_provider == "strata"
    ids = {p["id"]: p for p in describe(cfg)["providers"]}
    assert "strata" in ids and ids["strata"]["needs_key"] is False


def test_freundliche_meldung_wenn_strata_aus(tmp_path):
    cfg = load_config(tmp_path)
    cfg.provider.aktiv = "strata"
    prov = build_provider(cfg, "sys", ToolRegistry(), _ctx(cfg, tmp_path))
    txt = prov._error_text(ConnectionError("Connection refused")).lower()
    assert "strata launch" in txt and "8080" in txt
