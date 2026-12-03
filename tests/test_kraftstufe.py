"""Werkzeug-Budget + Kraftstufe (Auftrag 7, Punkt 1).

Prueft die reine Logik, das Laden/Speichern, den System-Prompt-Block und - am wichtigsten -
die harte Durchsetzung in BEIDEN Provider-Schleifen (DeepSeek-Muster = 9 Gehirne, Anthropic = Claude).
"""
from pathlib import Path

from assistant import kraftstufe as K
from assistant.config import load_config
from assistant.memory import Memory
from assistant.permissions import PermissionManager
from assistant.tools import build_registry, ToolContext
from assistant.providers.deepseek_provider import DeepSeekProvider
from assistant.providers.anthropic_provider import AnthropicProvider

from tests._fakes import (
    AnthroClient, anthro_msg, text_block, tool_use_block,
    DSClient, ds_text_chunk, ds_toolcall_chunk, ds_usage_chunk,
)


# -- reine Logik -------------------------------------------------------------
def test_normalisiere_stufe():
    assert K.normalisiere_stufe("sparflamme") == "sparflamme"
    assert K.normalisiere_stufe("Volle Kraft") == "volle_kraft"
    assert K.normalisiere_stufe("voll") == "volle_kraft"
    assert K.normalisiere_stufe("quatsch") == "normal"
    assert K.normalisiere_stufe("") == "normal"
    assert K.normalisiere_stufe(None) == "normal"


def test_budget_klemmen():
    assert K.budget_klemmen(6) == 6
    assert K.budget_klemmen(0) == 0        # unbegrenzt
    assert K.budget_klemmen(-5) == 0
    assert K.budget_klemmen(99) == K.BUDGET_MAX
    assert K.budget_klemmen("abc") == K.BUDGET_STANDARD


def test_budget_fuer_stufe_und_rueckweg():
    assert K.budget_fuer_stufe("sparflamme") == 3
    assert K.budget_fuer_stufe("normal") == 6
    assert K.budget_fuer_stufe("volle_kraft") == 15
    assert K.stufe_fuer_budget(3) == "sparflamme"
    assert K.stufe_fuer_budget(15) == "volle_kraft"
    assert K.stufe_fuer_budget(7) is None   # benutzerdefiniert


def test_anzeige_und_satz():
    assert K.anzeige(2, 6) == "Werkzeuge 2/6"
    assert K.anzeige(2, 0) == "Werkzeuge 2"   # unbegrenzt
    satz = K.budget_satz(6)
    assert "6/6" in satz and "weitermachen" in satz.lower()


def test_prompt_block_nur_abweichende_stufen():
    assert K.prompt_block("normal") == ""          # Standard: kein Zusatz
    assert "SPARFLAMME" in K.prompt_block("sparflamme")
    assert "VOLLE KRAFT" in K.prompt_block("volle_kraft")


# -- Laden / Normalisieren ---------------------------------------------------
def test_defaults():
    cfg = load_config()
    assert cfg.conversation.werkzeug_budget == 6
    assert cfg.conversation.kraftstufe == "normal"


def test_load_config_klemmt_und_normalisiert(tmp_path):
    cfgdir = tmp_path / "config"
    cfgdir.mkdir()
    (cfgdir / "settings.toml").write_text(
        "[conversation]\nwerkzeug_budget = 99\nkraftstufe = \"voll\"\n", encoding="utf-8")
    cfg = load_config(tmp_path)
    assert cfg.conversation.werkzeug_budget == K.BUDGET_MAX   # 99 -> 20
    assert cfg.conversation.kraftstufe == "volle_kraft"       # "voll" -> volle_kraft


# -- Einstellungen-Panel: Kopplung Kraftstufe <-> Budget ---------------------
def test_einstellungen_kraftstufe_setzt_budget(tmp_path):
    from assistant import einstellungen
    cfg = load_config(tmp_path)
    res = einstellungen.schreiben(tmp_path, cfg, "conversation", "kraftstufe", "sparflamme")
    assert res["ok"] and res["wert"] == "sparflamme"
    assert cfg.conversation.kraftstufe == "sparflamme"
    assert cfg.conversation.werkzeug_budget == 3    # Kraftstufe setzt zugleich das Budget


def test_einstellungen_budget_wird_geklemmt(tmp_path):
    from assistant import einstellungen
    cfg = load_config(tmp_path)
    res = einstellungen.schreiben(tmp_path, cfg, "conversation", "werkzeug_budget", 50)
    assert res["ok"] and res["wert"] == K.BUDGET_MAX
    assert cfg.conversation.werkzeug_budget == K.BUDGET_MAX


# -- System-Prompt -----------------------------------------------------------
def test_system_prompt_bekommt_kraftstufe(tmp_path):
    from assistant.personality import build_system_prompt
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    cfg.conversation.kraftstufe = "normal"
    assert "KRAFTSTUFE" not in build_system_prompt(cfg, mem)
    cfg.conversation.kraftstufe = "sparflamme"
    assert "KRAFTSTUFE: SPARFLAMME" in build_system_prompt(cfg, mem)
    mem.close()


# -- Durchsetzung DeepSeek (= 9 OpenAI-kompatible Gehirne) -------------------
def _ds(tmp_path, scripted):
    cfg = load_config(tmp_path)
    cfg.provider.aktiv = "deepseek"
    mem = Memory(tmp_path / "m.sqlite3")
    pm = PermissionManager(cfg.permissions, tmp_path, confirm_fn=lambda m, r: True)
    reg = build_registry()
    ctx = ToolContext(permissions=pm, memory=mem)
    prov = DeepSeekProvider(cfg, "SYSTEM", reg, ctx, client=DSClient(scripted))
    return prov, mem


def _ds_tool_turn():
    return [ds_toolcall_chunk(0, tid="c", name="system_info", args_fragment="{}"), ds_usage_chunk()]


def test_deepseek_budget_haelt_an(tmp_path):
    # Jede Runde will ein Werkzeug; Budget 3 -> nach genau 3 Aufrufen Schluss mit klarem Satz.
    scripted = [_ds_tool_turn() for _ in range(6)]
    prov, mem = _ds(tmp_path, scripted)
    out = prov.respond("mach was", werkzeug_budget=3)
    tool_msgs = [m for m in prov.messages if m.get("role") == "tool"]
    assert len(tool_msgs) == 3                 # harte Grenze eingehalten
    assert prov.budget_voll is True
    assert "3/3" in out and "weitermachen" in out.lower()
    mem.close()


def test_deepseek_budget_aus_laeuft_durch(tmp_path):
    # Budget 0 (aus): arbeitet bis zur Textantwort, kein Budget-Satz.
    scripted = [_ds_tool_turn(), _ds_tool_turn(), [ds_text_chunk("fertig"), ds_usage_chunk()]]
    prov, mem = _ds(tmp_path, scripted)
    out = prov.respond("mach was", werkzeug_budget=0)
    assert prov.budget_voll is False
    assert "fertig" in out and "weitermachen" not in out.lower()
    mem.close()


def test_deepseek_budget_pro_einzelaufruf_im_batch(tmp_path):
    # Zwei parallele Werkzeuge in EINER Runde, Budget 1: erstes laeuft, zweites wird uebersprungen.
    turn = [ds_toolcall_chunk(0, tid="a", name="system_info", args_fragment="{}"),
            ds_toolcall_chunk(1, tid="b", name="system_info", args_fragment="{}"),
            ds_usage_chunk()]
    prov, mem = _ds(tmp_path, [turn, [ds_text_chunk("x"), ds_usage_chunk()]])
    prov.respond("mach was", werkzeug_budget=1)
    tool_msgs = [m for m in prov.messages if m.get("role") == "tool"]
    assert len(tool_msgs) == 2                                  # beide beantwortet (API-Pflicht)
    assert any(m["content"] == K.BUDGET_SKIP for m in tool_msgs)  # aber einer NICHT ausgefuehrt
    assert prov.budget_voll is True
    mem.close()


# -- Durchsetzung Anthropic (Claude) ----------------------------------------
def _anth(tmp_path, scripted):
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    pm = PermissionManager(cfg.permissions, tmp_path, confirm_fn=lambda m, r: True)
    reg = build_registry()
    ctx = ToolContext(permissions=pm, memory=mem)
    prov = AnthropicProvider(cfg, "SYSTEM", reg, ctx, client=AnthroClient(scripted))
    return prov, mem


def test_anthropic_budget_haelt_an(tmp_path):
    tool_turn = (anthro_msg([tool_use_block("system_info", "t", {})], stop_reason="tool_use"), [])
    scripted = [tool_turn for _ in range(5)]
    prov, mem = _anth(tmp_path, scripted)
    out = prov.respond("mach was", werkzeug_budget=2)
    assert prov.client.messages.calls == 2     # nach 2 Werkzeug-Runden Schluss
    assert prov.budget_voll is True
    assert "2/2" in out and "weitermachen" in out.lower()
    mem.close()
