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
