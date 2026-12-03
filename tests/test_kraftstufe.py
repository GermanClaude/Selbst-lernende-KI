"""Kraftstufe (nur Denk-Tiefe/Antwortlaenge) + unbegrenzte Werkzeuge.

Korrektur 03.12.2026: Es gibt KEIN Werkzeug-Budget mehr. Die Kraftstufe steuert nur das WIE
(knapp/gruendlich) ueber einen System-Prompt-Block, NICHT die Zahl der Werkzeugaufrufe. Einzige
Bremse ist die Sackgassen-Erkennung (siehe test_sackgasse.py) - sie haelt NIE an.
"""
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


def test_skala_und_anzeige():
    assert K.stufe_nr("sparflamme") == 1
    assert K.stufe_nr("normal") == 2
    assert K.stufe_nr("volle_kraft") == 3
    assert K.skala("normal") == {"stufe": "normal", "label": "Normalbetrieb", "nr": 2, "von": 3}
    assert "2/3" in K.skala_text("normal")
    assert K.anzeige(4) == "Werkzeuge 4"          # nur ein Zaehler, keine Obergrenze


def test_prompt_block_nur_abweichende_stufen():
    assert K.prompt_block("normal") == ""          # Standard: kein Zusatz
    assert "SPARFLAMME" in K.prompt_block("sparflamme")
    assert "VOLLE KRAFT" in K.prompt_block("volle_kraft")


def test_kein_budget_mehr_in_der_api():
    for weg in ("budget_fuer_stufe", "budget_klemmen", "budget_satz", "stufe_fuer_budget",
                "BUDGET_SKIP", "BUDGET_MAX", "BUDGET_STANDARD"):
        assert not hasattr(K, weg), f"{weg} sollte entfernt sein"
    # Die Kraftstufe traegt auch kein 'budget'-Feld mehr.
    assert all("budget" not in daten for daten in K.STUFEN.values())


# -- Laden / Normalisieren ---------------------------------------------------
def test_defaults():
    cfg = load_config()
    assert cfg.conversation.kraftstufe == "normal"
    assert cfg.conversation.sackgasse is True
    assert not hasattr(cfg.conversation, "werkzeug_budget")   # Budget-Feld ist weg


def test_alte_settings_werden_ignoriert(tmp_path):
    cfgdir = tmp_path / "config"
    cfgdir.mkdir()
    # Ein altes settings.toml mit werkzeug_budget darf NICHT mehr greifen und auch nicht abstuerzen.
    (cfgdir / "settings.toml").write_text(
        "[conversation]\nwerkzeug_budget = 99\nkraftstufe = \"voll\"\n", encoding="utf-8")
    cfg = load_config(tmp_path)
    assert cfg.conversation.kraftstufe == "volle_kraft"        # "voll" -> normalisiert
    assert not hasattr(cfg.conversation, "werkzeug_budget")    # alter Schluessel wird ignoriert


# -- Einstellungen-Panel -----------------------------------------------------
def test_einstellungen_kraftstufe_nur_stufe(tmp_path):
    from assistant import einstellungen
    cfg = load_config(tmp_path)
    res = einstellungen.schreiben(tmp_path, cfg, "conversation", "kraftstufe", "sparflamme")
    assert res["ok"] and res["wert"] == "sparflamme"
    assert cfg.conversation.kraftstufe == "sparflamme"
    assert not hasattr(cfg.conversation, "werkzeug_budget")    # kein Budget-Nebeneffekt mehr


def test_einstellungen_sackgasse_schalter(tmp_path):
    from assistant import einstellungen
    cfg = load_config(tmp_path)
    res = einstellungen.schreiben(tmp_path, cfg, "conversation", "sackgasse", False)
    assert res["ok"] and res["wert"] is False
    assert cfg.conversation.sackgasse is False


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


# -- Durchsetzung DeepSeek (= OpenAI-kompatible Gehirne) ---------------------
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


def test_deepseek_viele_werkzeuge_laufen_ohne_stopp(tmp_path):
    # 22 Werkzeugschritte am Stueck + Schlusstext: ALLE laufen durch, kein Anhalten, kein Budget-Satz.
    scripted = [_ds_tool_turn() for _ in range(22)] + [[ds_text_chunk("fertig"), ds_usage_chunk()]]
    prov, mem = _ds(tmp_path, scripted)
    out = prov.respond("mach ganz viel", sackgasse=True)
    tool_msgs = [m for m in prov.messages if m.get("role") == "tool"]
    assert len(tool_msgs) == 22                 # unbegrenzt - keine Obergrenze gegriffen
    assert "fertig" in out
    assert "weitermachen" not in out.lower() and "budget" not in out.lower()
    # Dieselben Aufrufe im Kreis -> Sackgasse wurde bemerkt, hat aber NICHT gebremst.
    assert prov._sackgasse.notizen
    mem.close()


def test_deepseek_sackgasse_abschaltbar(tmp_path):
    scripted = [_ds_tool_turn() for _ in range(5)] + [[ds_text_chunk("ok"), ds_usage_chunk()]]
    prov, mem = _ds(tmp_path, scripted)
    prov.respond("mach was", sackgasse=False)
    tool_msgs = [m for m in prov.messages if m.get("role") == "tool"]
    assert len(tool_msgs) == 5
    assert not prov._sackgasse.notizen                       # aus = kein Hinweis
    assert all("Sackgasse" not in str(m["content"]) for m in tool_msgs)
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


def test_anthropic_viele_werkzeuge_laufen_ohne_stopp(tmp_path):
    tool_turn = (anthro_msg([tool_use_block("system_info", "t", {})], stop_reason="tool_use"), [])
    end_turn = (anthro_msg([text_block("fertig")], stop_reason="end_turn"), [])
    scripted = [tool_turn for _ in range(22)] + [end_turn]
    prov, mem = _anth(tmp_path, scripted)
    out = prov.respond("mach ganz viel", sackgasse=True)
    assert prov.client.messages.calls == 23       # 22 Werkzeug-Runden + Schlussrunde, kein Stopp
    assert "fertig" in out
    assert prov._sackgasse.notizen                # Sackgasse bemerkt, aber nicht gebremst
    mem.close()
