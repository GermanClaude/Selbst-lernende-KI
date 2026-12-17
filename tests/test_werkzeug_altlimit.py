"""Alte Schritt-Grenzen aus einer frueheren settings.toml duerfen Nova nicht mehr anhalten.

Hintergrund: Seit dem 03.12.2026 sind Werkzeuge unbegrenzt (Owner-Wunsch). Aeltere settings.toml
enthielten aber noch "max_werkzeug_runden = 60" und "agent_runden = 40" - und die Einstellung gibt es
in der Oberflaeche nicht mehr. Folge: nach 4 x 60 Schritten hielt Nova an und wartete auf "weiter",
auch im AFK-Modus, wo niemand "weiter" schreibt.
"""
from assistant.brain import CONTINUE_PROMPT, Brain
from assistant.config import load_config
from assistant.memory import Memory
from assistant.permissions import PermissionManager
from assistant.providers.anthropic_provider import AnthropicProvider
from assistant.tools import ToolContext, build_registry

from tests._fakes import AnthroClient, anthro_msg, text_block, tool_use_block

_ALTE_EINSTELLUNGEN = """
[conversation]
# So viele Werkzeug-Schritte (Datei lesen, schreiben, ...) darf die KI pro Nachricht
# machen. Danach haelt sie an und du schreibst "weiter".
max_werkzeug_runden = 60
automatisch_weiter = 3
agent_runden = 40
"""


def _alte_config(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "settings.toml").write_text(_ALTE_EINSTELLUNGEN, encoding="utf-8")
    return load_config(tmp_path)


def test_alte_grenzen_werden_beim_laden_ignoriert(tmp_path):
    cfg = _alte_config(tmp_path)
    assert cfg.conversation.max_werkzeug_runden == 0
    assert cfg.conversation.agent_runden == 0
    # Die Datei selbst bleibt unangetastet (Nutzerdaten).
    assert "max_werkzeug_runden = 60" in (tmp_path / "config" / "settings.toml").read_text(encoding="utf-8")


def test_ohne_settings_ist_alles_unbegrenzt(tmp_path):
    cfg = load_config(tmp_path)
    assert cfg.conversation.max_werkzeug_runden == 0
    assert cfg.conversation.agent_runden == 0


def test_arbeitet_mit_alter_datei_ueber_240_schritte_ohne_weiter(tmp_path):
    cfg = _alte_config(tmp_path)
    cfg.conversation.sackgasse = False      # hier geht es nur um die Zahlengrenze
    schritte = 245                          # mehr als die frueheren 4 x 60
    script = [(anthro_msg([tool_use_block("system_info", f"t{i}", {})], stop_reason="tool_use"), [])
              for i in range(schritte)]
    script.append((anthro_msg([text_block("Fertig, alles erledigt.")]), []))
    mem = Memory(tmp_path / "m.sqlite3")
    try:
        pm = PermissionManager(cfg.permissions, tmp_path, confirm_fn=lambda m, r: True)
        reg = build_registry()
        ctx = ToolContext(permissions=pm, memory=mem)
        prov = AnthropicProvider(cfg, "SYSTEM", reg, ctx, client=AnthroClient(script))
        gezeigt: list[str] = []
        out = Brain(cfg, mem, reg, ctx, provider=prov).respond("Bau das Spiel fertig", on_text=gezeigt.append)
        assert "Fertig, alles erledigt." in out
        assert "Limit" not in out and "weiter" not in out.lower()
        assert not any("arbeite weiter" in s for s in gezeigt)       # kein Abschnitts-Wechsel noetig
        assert not [m for m in prov.messages if m.get("content") == CONTINUE_PROMPT]
        assert prov.client.messages.calls == schritte + 1
        assert prov.hit_limit is False
    finally:
        mem.close()


# ----------------------------------------------------------------- 17.12.2026: frei einstellbare Werkzeug-Grenze
def test_alte_afk_grenze_25_haelt_nicht_mehr_an(tmp_path):
    """Beim Owner stand aus einer alten Vorlage [afk] max_werkzeug_schritte = 25 - Nova hielt im AFK-Modus nach
    25 Werkzeug-Schritten an. Ohne eigene Wahl gilt jetzt: unbegrenzt."""
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "settings.toml").write_text(
        "[afk]\nmax_minuten = 120\nmax_werkzeug_schritte = 25  # alt\n", encoding="utf-8")
    cfg = load_config(tmp_path)
    assert cfg.afk.max_werkzeug_schritte == 0 and cfg.conversation.max_werkzeug_runden == 0
    assert cfg.conversation.werkzeug_grenze == 0


def test_eigene_werkzeug_grenze_gilt_fuer_chat_und_afk(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "settings.toml").write_text(
        "[conversation]\nwerkzeug_grenze = 40\n[afk]\nmax_werkzeug_schritte = 25\n", encoding="utf-8")
    cfg = load_config(tmp_path)
    assert cfg.conversation.werkzeug_grenze == 40
    assert cfg.conversation.max_werkzeug_runden == 40 and cfg.afk.max_werkzeug_schritte == 40


def test_werkzeug_grenze_im_einstellungen_panel_sofort_wirksam(tmp_path):
    from assistant import einstellungen

    cfg = load_config(tmp_path)
    eintrag = [e for e in einstellungen.lesen(cfg) if e["key"] == "werkzeug_grenze"]
    assert eintrag and eintrag[0]["typ"] == "int" and eintrag[0]["wert"] == 0
    r = einstellungen.schreiben(tmp_path, cfg, "conversation", "werkzeug_grenze", "75")
    assert r == {"ok": True, "wert": 75}
    assert cfg.conversation.max_werkzeug_runden == 75 and cfg.afk.max_werkzeug_schritte == 75
    assert load_config(tmp_path).conversation.max_werkzeug_runden == 75          # gespeichert
    assert einstellungen.schreiben(tmp_path, cfg, "conversation", "werkzeug_grenze", 0)["wert"] == 0
    assert cfg.conversation.max_werkzeug_runden == 0 and cfg.afk.max_werkzeug_schritte == 0
    assert einstellungen.schreiben(tmp_path, cfg, "conversation", "werkzeug_grenze", "viele")["ok"] is False
