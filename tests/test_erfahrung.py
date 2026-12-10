"""Erfahrungsstufen (Anfaenger/Fortgeschritten/Experte/auto) und Novas Ehrlichkeit ueber KI."""
from __future__ import annotations

from assistant import einstellungen, erfahrung
from assistant.config import load_config
from assistant.memory import Memory
from assistant.personality import build_system_prompt
from assistant.tools.base import ToolContext
from assistant.tools.erfahrung_tool import ErfahrungsstufeTool


def test_normalisieren_und_naechste_stufe():
    assert erfahrung.normalisiere("") == "auto" and erfahrung.normalisiere("quatsch") == "auto"
    assert erfahrung.normalisiere("Anf\u00e4nger") == "anfaenger"
    assert erfahrung.normalisiere("mittel") == "fortgeschritten" and erfahrung.normalisiere("Profi") == "experte"
    assert erfahrung.naechste("anfaenger") == "fortgeschritten"
    assert erfahrung.naechste("fortgeschritten") == "experte"
    assert erfahrung.naechste("experte") is None and erfahrung.naechste("auto") is None


def test_standard_ist_auto_und_prompt_hat_stufe_und_ehrlichkeit(tmp_path):
    cfg = load_config(tmp_path)
    assert cfg.conversation.stufe == "auto"
    mem = Memory(tmp_path / "m.sqlite3")
    try:
        p = build_system_prompt(cfg, mem)
        assert "ERFAHRUNGSSTUFE: AUTOMATISCH" in p and "EHRLICH UEBER DICH UND UEBER KI" in p
        cfg.conversation.stufe = "anfaenger"
        p = build_system_prompt(cfg, mem)
        assert "ERFAHRUNGSSTUFE: ANFAENGER" in p and "Fortgeschritten" in p   # schlaegt die naechste Stufe vor
        assert "nie deine Rechte" in p
        cfg.conversation.stufe = "experte"
        assert "ERFAHRUNGSSTUFE: EXPERTE" in build_system_prompt(cfg, mem)
    finally:
        mem.close()


def test_einstellung_speichert_mit_alias(tmp_path):
    cfg = load_config(tmp_path)
    r = einstellungen.schreiben(tmp_path, cfg, "conversation", "stufe", "mittel")
    assert r == {"ok": True, "wert": "fortgeschritten", "label": "Fortgeschritten"}
    assert load_config(tmp_path).conversation.stufe == "fortgeschritten"   # liegt in settings.toml
    assert ("conversation", "stufe") in {(e["section"], e["key"]) for e in einstellungen.lesen(cfg)}


def test_werkzeug_zeigt_und_setzt_nach_ja(tmp_path):
    cfg = load_config(tmp_path)
    gemeldet = []
    ctx = ToolContext(permissions=None, extra={"config": cfg, "on_state": lambda: gemeldet.append(1)})
    w = ErfahrungsstufeTool()
    cfg.conversation.stufe = "anfaenger"
    assert "Anf\u00e4nger" in w.run(ctx, "zeigen") and "Fortgeschritten" in w.run(ctx, "zeigen")
    assert "Fortgeschritten" in w.run(ctx, "setzen", stufe="fortgeschritten")
    assert cfg.conversation.stufe == "fortgeschritten" and gemeldet == [1]
    assert load_config(tmp_path).conversation.stufe == "fortgeschritten"
