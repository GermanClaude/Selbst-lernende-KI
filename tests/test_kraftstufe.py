"""Kraftstufe (nur Denk-Tiefe/Antwortlaenge) + unbegrenzte Werkzeuge.

Korrektur 03.12.2026: Es gibt KEIN Werkzeug-Budget mehr. Die Kraftstufe steuert nur das WIE
(knapp/gruendlich) ueber einen System-Prompt-Block, NICHT die Zahl der Werkzeugaufrufe. Einzige
Bremse ist die Sackgassen-Erkennung (siehe test_sackgasse.py): bei ECHTER Arbeit (verschiedene
Aufrufe) haelt sie nicht an; dreht sich aber DERSELBE Aufruf im Kreis, zieht ab 1.97.0 die Notbremse
(Kreis-Abbruch) und stoppt den Schritt hart - sonst fraesse ein Loop ueber Nacht Zeit und Budget.
"""
import json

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
    assert K.skala("normal") == {"stufe": "normal", "label": "Normalbetrieb", "nr": 2, "von": 4}  # seit 16.12.2026 mit "Extrem tief"
    assert "2/4" in K.skala_text("normal")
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


def _ds_tool_turn(i=0, stichwort=None):
    # Verschiedene Aufrufe = verschiedenes Stichwort (echte produktive Arbeit, kein Im-Kreis-Drehen).
    wort = stichwort if stichwort is not None else f"thema{i}"
    return [ds_toolcall_chunk(0, tid=f"c{i}", name="erinnern",
                              args_fragment=json.dumps({"stichwort": wort})), ds_usage_chunk()]


def test_deepseek_viele_werkzeuge_laufen_ohne_stopp(tmp_path):
    # 22 VERSCHIEDENE Werkzeugschritte am Stueck + Schlusstext: ALLE laufen durch, keine Zahlengrenze,
    # kein Budget-Satz - und die Kreis-Notbremse greift NICHT (verschiedene Aufrufe sind kein Loop).
    scripted = [_ds_tool_turn(i) for i in range(22)] + [[ds_text_chunk("fertig"), ds_usage_chunk()]]
    prov, mem = _ds(tmp_path, scripted)
    out = prov.respond("mach ganz viel", sackgasse=True)
    tool_msgs = [m for m in prov.messages if m.get("role") == "tool"]
    assert len(tool_msgs) == 22                 # unbegrenzt - keine Obergrenze gegriffen
    assert "fertig" in out
    assert "weitermachen" not in out.lower() and "budget" not in out.lower()
    # Verschiedene Aufrufe -> kein Kreis -> weder Hinweis noch Notbremse.
    assert not prov._sackgasse.abbruch and not prov._sackgasse.notizen
    mem.close()


def test_deepseek_kreis_abbruch_stoppt_endlos_loop(tmp_path):
    # DERSELBE Aufruf im Kreis (gleiches Stichwort -> gleiches Ergebnis) -> Notbremse haelt hart an,
    # bevor alle 20 Runden durch sind. So frisst ein haengengebliebener Loop nachts nichts auf.
    # Seit 15.12.2026: erst gruendlich nachdenken (Denk-Tiefe high), Notbremse erst nach 15 gesperrten Versuchen.
    scripted = [_ds_tool_turn(stichwort="immer_gleich") for _ in range(40)] + \
               [[ds_text_chunk("nie erreicht"), ds_usage_chunk()]]
    prov, mem = _ds(tmp_path, scripted)
    out = prov.respond("dreh dich im kreis", sackgasse=True)
    tool_msgs = [m for m in prov.messages if m.get("role") == "tool"]
    assert prov._sackgasse.abbruch is True and prov._kreis_denken and prov.effort_override == "high"
    assert 0 < len(tool_msgs) < 40              # hart gestoppt, NICHT alle 40 Runden
    assert "nie erreicht" not in out and "Gib mir kurz einen Tipp" in out
    prov.kreis_zuruecksetzen()
    assert prov.effort_override is None and not prov._kreis_denken
    mem.close()


def test_deepseek_sackgasse_abschaltbar(tmp_path):
    # Dieselben Aufrufe, aber Sackgasse AUS -> nichts bremst (auch keine Notbremse).
    scripted = [_ds_tool_turn(stichwort="immer_gleich") for _ in range(10)] + [[ds_text_chunk("ok"), ds_usage_chunk()]]
    prov, mem = _ds(tmp_path, scripted)
    prov.respond("mach was", sackgasse=False)
    tool_msgs = [m for m in prov.messages if m.get("role") == "tool"]
    assert len(tool_msgs) == 10
    assert not prov._sackgasse.notizen and not prov._sackgasse.abbruch   # aus = kein Hinweis, kein Stopp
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
    # 22 VERSCHIEDENE Aufrufe laufen durch - keine Zahlengrenze, keine Notbremse (kein Loop).
    turns = [(anthro_msg([tool_use_block("erinnern", f"t{i}", {"stichwort": f"thema{i}"})],
                         stop_reason="tool_use"), []) for i in range(22)]
    end_turn = (anthro_msg([text_block("fertig")], stop_reason="end_turn"), [])
    scripted = turns + [end_turn]
    prov, mem = _anth(tmp_path, scripted)
    out = prov.respond("mach ganz viel", sackgasse=True)
    assert prov.client.messages.calls == 23       # 22 Werkzeug-Runden + Schlussrunde, kein Stopp
    assert "fertig" in out
    assert not prov._sackgasse.abbruch and not prov._sackgasse.notizen  # verschiedene Aufrufe -> keine Bremse
    mem.close()


def test_anthropic_kreis_abbruch_stoppt_endlos_loop(tmp_path):
    # DERSELBE Aufruf im Kreis -> Notbremse stoppt hart, der Schlusstext wird nie erreicht.
    tool_turn = (anthro_msg([tool_use_block("erinnern", "t", {"stichwort": "immer_gleich"})],
                            stop_reason="tool_use"), [])
    end_turn = (anthro_msg([text_block("nie erreicht")], stop_reason="end_turn"), [])
    scripted = [tool_turn for _ in range(40)] + [end_turn]
    prov, mem = _anth(tmp_path, scripted)
    out = prov.respond("dreh dich im kreis", sackgasse=True)
    assert prov._sackgasse.abbruch is True and prov.effort_override == "high"
    assert 0 < prov.client.messages.calls < 41    # hart gestoppt, nicht alle 40 Runden + Schluss
    assert "nie erreicht" not in out
    mem.close()


def test_deepseek_kreis_uebergibt_an_anderes_gehirn_statt_abzubrechen(tmp_path):
    # Mit Gehirn-Autopilot + zweitem Gehirn: nach sackgasse.KREIS_HILFE gesperrten Versuchen endet nur die RUNDE
    # (ohne Abbruch-Text) - das Gehirn uebernimmt dann ein anderes (Brain._kreis_hilfe).
    scripted = [_ds_tool_turn(stichwort="immer_gleich") for _ in range(40)] + \
               [[ds_text_chunk("nie erreicht"), ds_usage_chunk()]]
    prov, mem = _ds(tmp_path, scripted)
    prov.kreis_hilfe_moeglich = True
    out = prov.respond("dreh dich im kreis", sackgasse=True)
    assert prov.kreis_hilfe and not prov._sackgasse.abbruch
    assert "Tipp" not in out and "angehalten" not in out
    mem.close()


def test_warten_ist_kein_kreis():
    from assistant.sackgasse import Sackgasse, ist_warten

    assert ist_warten("shell_befehl", {"befehl": "Start-Sleep 10; Get-Process steam"})
    assert not ist_warten("shell_befehl", {"befehl": "Get-Process steam"})
    s = Sackgasse()
    for _ in range(20):      # nie gesperrt; seit 19.12.2026 gibt es bei vergeblichem Warten aber Hinweise
        hinweis = s.beobachte("shell_befehl", {"befehl": "timeout /t 5 && type log.txt"}, "laeuft noch")
        assert hinweis is None or ("vergeblich gewartet" in hinweis and "SPERRE" not in hinweis)
        assert s.sperre_pruefen("shell_befehl", {"befehl": "timeout /t 5 && type log.txt"}) is None
    assert not s.gesperrt


def test_kreis_denktiefe_bleibt_nach_abgebrochener_runde_nicht_haengen(tmp_path):
    # Review: Stopp-Knopf mitten im Kreis -> Brain._kreis_hilfe lief nie, die naechste Runde loeschte nur den
    # Kreis-Zustand und die Denk-Tiefe blieb fuer immer auf "high" (auch "Live-Modus hat Vorrang" danach).
    from assistant.sackgasse import KREIS_DENKEN

    prov, mem = _ds(tmp_path, [])
    prov.effort_override = "low"                       # z.B. Sprachmodus "schnell antworten"
    prov._sackgasse_start(True)
    prov._sackgasse.gesperrt_folge = KREIS_DENKEN
    prov._kreis_eskalation()
    assert prov.effort_override == "high"
    prov._sackgasse_start(True)                        # naechste Runde, ohne dass jemand zurueckgesetzt hat
    assert prov.effort_override == "low" and not prov._kreis_denken
    # Hat inzwischen jemand anderes die Denk-Tiefe umgestellt (Sprachmodus beendet), bleibt dessen Wert.
    prov._sackgasse.gesperrt_folge = KREIS_DENKEN
    prov._kreis_eskalation()
    prov.effort_override = None
    prov._sackgasse_start(True)
    assert prov.effort_override is None
    mem.close()
