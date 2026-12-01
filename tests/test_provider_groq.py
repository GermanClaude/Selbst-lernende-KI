"""Groq-Gehirn: Verdrahtung (build_provider waehlt GroqProvider) + Modell/Adresse aus der Config.
Kein Netz - es wird nur die Auswahl/Verdrahtung geprueft, nicht ein echter Aufruf."""
import pytest

from assistant.config import load_config
from assistant.memory import Memory
from assistant.permissions import PermissionManager
from assistant.providers import build_provider
from assistant.providers.groq_provider import GroqProvider
from assistant.tools import ToolContext, build_registry


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    for var in ("DEEPSEEK_API_KEY", "ANTHROPIC_API_KEY", "KI_MODEL", "GROQ_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    config = load_config(tmp_path)
    config.anthropic_api_key = config.deepseek_api_key = None
    config.provider.aktiv = "groq"
    config.groq_api_key = "gsk_" + "a" * 40
    return config


def test_build_provider_nimmt_groq(tmp_path, cfg):
    mem = Memory(tmp_path / "m.sqlite3")
    ctx = ToolContext(permissions=PermissionManager(cfg.permissions, tmp_path, confirm_fn=lambda m, r: True),
                      memory=mem)
    prov = build_provider(cfg, "S", build_registry(), ctx)
    assert isinstance(prov, GroqProvider)
    assert prov.name == "groq"
    assert "groq.com" in cfg.groq.base_url            # Adresse der Groq-API
    assert cfg.groq.model                               # ein Standard-Modell ist gesetzt
    mem.close()


def test_groq_modelle_konsistent_und_normalisierung():
    import types
    from assistant import modelle
    from assistant.config import DEFAULT_GROQ_MODEL, GROQ_BASE_URL

    ids = [m["id"] for m in modelle.GROQ_MODELLE]
    assert DEFAULT_GROQ_MODEL in ids, "Standard-Groq-Modell fehlt in der Liste"
    for m in modelle.GROQ_MODELLE:                      # gleiche Felder wie bei den anderen Modellen
        for feld in ("id", "name", "kurz", "info", "preis", "sieht_bilder", "denkt"):
            assert feld in m, f"Feld {feld} fehlt bei Groq-Modell {m.get('id')}"

    # normalisiere_groq: leeres/unsinniges Modell -> Standard; Grenzwerte werden geklemmt
    g = types.SimpleNamespace(model="  ", denken="tief", base_url="ftp://x",
                              max_tokens=10_000_000, temperature=99)
    modelle.normalisiere_groq(g)
    assert g.model == DEFAULT_GROQ_MODEL
    assert g.base_url == GROQ_BASE_URL and g.base_url.startswith("https://")
    assert 512 <= g.max_tokens <= 32768
    assert 0.0 <= g.temperature <= 2.0
    assert g.denken == "aus"
