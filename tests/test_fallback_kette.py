"""Automatische Fallback-Kette: ist das aktive Gehirn am Limit (Guthaben leer) und eine Kette gesetzt,
wechselt Nova aufs naechstbeste verfuegbare Gehirn (bestes -> schlechtestes), statt hart zu stoppen."""
from assistant.app.controller import AppController
from assistant.config import load_config
from assistant.permissions import PermissionManager
from assistant.providers import build_provider
from assistant.tools import ToolContext, ToolRegistry


def _ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda *_: None)


def test_naechstes_fallback_gehirn(tmp_path):
    ctl = _ctl(tmp_path)
    try:
        ctl.config.conversation.fallback_kette = "ollama"
        assert ctl._naechstes_fallback_gehirn() == "ollama"       # lokal, immer verfuegbar
        ctl.config.conversation.fallback_kette = "deepseek ollama"
        assert ctl._naechstes_fallback_gehirn() == "ollama"       # deepseek ohne Schluessel -> uebersprungen
        ctl.config.deepseek_api_key = "sk-testschluessel"
        assert ctl._naechstes_fallback_gehirn() == "deepseek"     # jetzt mit Schluessel -> zuerst deepseek
        ctl.config.conversation.fallback_kette = ""
        assert ctl._naechstes_fallback_gehirn() is None           # keine Kette -> kein Fallback
    finally:
        ctl.shutdown()


def test_mark_quota_nur_bei_guthaben(tmp_path):
    cfg = load_config(tmp_path)
    pm = PermissionManager(cfg.permissions, tmp_path, confirm_fn=lambda m, r=None: True)
    prov = build_provider(cfg, "sys", ToolRegistry(),
                          ToolContext(permissions=pm, memory=None, extra={"config": cfg}))

    class Guthaben(Exception):
        status_code = 402

    prov._mark_quota(Guthaben("insufficient balance"))
    assert prov.quota_erschoepft is True

    prov.quota_erschoepft = False

    class RateLimit(Exception):
        status_code = 429

    prov._mark_quota(RateLimit("rate limit"))
    assert prov.quota_erschoepft is False   # 429 = nur kurz ausgelastet, kein Fallback


def test_fallback_wechselt_und_antwortet(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    try:
        ctl.config.conversation.fallback_kette = "ollama"
        ctl._answer_parts = []
        ctl.brain.provider.quota_erschoepft = True

        gewechselt = {}

        def fake_switch():
            gewechselt["ja"] = True
            ctl.brain.provider.quota_erschoepft = False   # das neue Gehirn startet frisch
            return True

        monkeypatch.setattr(ctl.brain, "switch_provider", fake_switch)
        monkeypatch.setattr(ctl.brain, "respond", lambda *a, **k: "FALLBACK-ANTWORT")
        out = ctl._fallback_bei_limit("hallo", None, "[Guthaben leer]")
        assert gewechselt.get("ja") and "FALLBACK-ANTWORT" in out
        assert ctl.config.active_provider == "ollama"   # auf die Fallback-Stufe umgeschaltet
    finally:
        ctl.shutdown()


def test_ohne_kette_kein_wechsel(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    try:
        ctl.config.conversation.fallback_kette = ""     # nichts angegeben
        ctl._answer_parts = []
        ctl.brain.provider.quota_erschoepft = True
        monkeypatch.setattr(ctl.brain, "switch_provider", lambda: (_ for _ in ()).throw(AssertionError("kein Wechsel erwartet")))
        out = ctl._fallback_bei_limit("hallo", None, "[Guthaben leer]")
        assert out == "[Guthaben leer]"                 # bleibt beim Guthaben-Hinweis, kein Wechsel
    finally:
        ctl.shutdown()
