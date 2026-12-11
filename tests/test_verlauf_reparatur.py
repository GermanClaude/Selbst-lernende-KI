"""Zwei echte Fehler aus Novas Protokoll (Dez. 2026):

1. Nach einem PC-Neustart mitten in einem Werkzeug wurde das Gespraech mit einem offenen Werkzeugaufruf wieder
   geladen - danach lehnte die API JEDE Anfrage ab ("An assistant message with 'tool_calls' must be followed by
   tool messages"). Jetzt repariert jedes Gehirn den Verlauf vor der Anfrage.
2. Nach normalem Herunterfahren hielt Nova die letzte Sitzung fuer einen Fenster-Absturz und bot bei jedem Start
   das Browser-Fenster an. Jetzt zaehlt nur noch ein Absturz, bevor das Fenster je geladen hatte."""
import json
import os
import time

from assistant.config import load_config
from assistant.memory import Memory
from assistant.permissions import PermissionManager
from assistant.providers.anthropic_provider import AnthropicProvider
from assistant.providers.base import NIE_BEENDET
from assistant.providers.deepseek_provider import DeepSeekProvider
from assistant.tools import ToolContext, build_registry
from tests._fakes import AnthroClient, DSClient, anthro_msg, ds_text_chunk, ds_usage_chunk, text_block


def _ctx(tmp_path, aktiv):
    cfg = load_config(tmp_path)
    cfg.provider.aktiv = aktiv
    pm = PermissionManager(cfg.permissions, tmp_path, confirm_fn=lambda m, r: True)
    return cfg, ToolContext(permissions=pm, memory=Memory(tmp_path / "m.sqlite3"))


def _tc(tid, name="web_suche"):
    return {"id": tid, "type": "function", "function": {"name": name, "arguments": "{}"}}


def _gueltig_openai(messages) -> bool:
    offen = []
    for m in messages:
        if m["role"] == "tool":
            if m["tool_call_id"] not in offen:
                return False
            offen.remove(m["tool_call_id"])
            continue
        if offen:
            return False
        if m["role"] == "assistant":
            offen = [tc["id"] for tc in m.get("tool_calls") or []]
    return not offen


def test_deepseek_repariert_offene_und_verwaiste_aufrufe(tmp_path):
    cfg, ctx = _ctx(tmp_path, "deepseek")
    client = DSClient([[ds_text_chunk("Alles klar."), ds_usage_chunk()]])
    prov = DeepSeekProvider(cfg, "SYSTEM", build_registry(), ctx, client=client)
    prov.messages += [
        {"role": "user", "content": "Such was"},
        {"role": "assistant", "content": "", "tool_calls": [_tc("a1"), _tc("a2")]},
        {"role": "tool", "tool_call_id": "a1", "content": "Ergebnis 1"},     # a2 fehlt (PC aus)
        {"role": "user", "content": "Und?"},
        {"role": "tool", "tool_call_id": "geist", "content": "ohne Aufruf"},  # verwaist
        {"role": "assistant", "content": "", "tool_calls": [_tc("b1")]},      # ganz am Ende offen
    ]
    assert "Alles klar." in prov.respond("Hallo wieder")
    gesendet = client.chat.completions.requests[-1]
    assert _gueltig_openai(gesendet)
    nachgetragen = [m for m in gesendet if m["role"] == "tool" and m["content"] == NIE_BEENDET]
    assert sorted(m["tool_call_id"] for m in nachgetragen) == ["a2", "b1"]
    assert not any(m.get("tool_call_id") == "geist" for m in gesendet)
    assert gesendet[-1] == {"role": "user", "content": "Hallo wieder"}


def test_deepseek_gesunder_verlauf_bleibt_gleich(tmp_path):
    cfg, ctx = _ctx(tmp_path, "deepseek")
    prov = DeepSeekProvider(cfg, "SYSTEM", build_registry(), ctx, client=DSClient([[ds_text_chunk("x")]]))
    prov.messages += [{"role": "user", "content": "a"},
                      {"role": "assistant", "content": "", "tool_calls": [_tc("c1")]},
                      {"role": "tool", "tool_call_id": "c1", "content": "ok"},
                      {"role": "assistant", "content": "fertig"}]
    vorher = [dict(m) for m in prov.messages]
    assert prov._verlauf_reparieren() == 0
    assert prov.messages == vorher


def _block(typ, **kw):
    return {"type": typ, **kw}


def test_claude_repariert_offene_und_verwaiste_aufrufe(tmp_path):
    cfg, ctx = _ctx(tmp_path, "claude")
    client = AnthroClient([(anthro_msg([text_block("Weiter geht's.")]), [])])
    prov = AnthropicProvider(cfg, "SYSTEM", build_registry(), ctx, client=client)
    prov.messages += [
        {"role": "user", "content": "Mach zwei Dinge"},
        {"role": "assistant", "content": [_block("text", text="Mache ich."), _block("tool_use", id="t1", name="x", input={}),
                                          _block("tool_use", id="t2", name="y", input={})]},
        {"role": "user", "content": [_block("tool_result", tool_use_id="t1", content="ok")]},     # t2 fehlt
        {"role": "assistant", "content": [_block("text", text="Danke.")]},
        {"role": "user", "content": [_block("tool_result", tool_use_id="geist", content="?"),
                                     _block("text", text="noch was")]},                           # verwaist
        {"role": "assistant", "content": [_block("tool_use", id="t3", name="z", input={})]},      # offen am Ende
    ]
    assert "Weiter" in prov.respond("Hallo wieder")
    m = prov.messages
    ergebnisse = m[2]["content"]
    assert [b["tool_use_id"] for b in ergebnisse] == ["t2", "t1"]          # fehlendes vorn ergaenzt
    assert ergebnisse[0]["content"] == NIE_BEENDET and ergebnisse[0]["is_error"] is True
    assert m[4]["content"] == [_block("text", text="noch was")]             # verwaistes Ergebnis weg
    assert m[6]["role"] == "user" and m[6]["content"][0]["tool_use_id"] == "t3"
    assert m[7]["content"] == "Hallo wieder"
    assert prov._verlauf_reparieren() == 0                                  # danach ist alles gueltig


def test_absturz_nur_wenn_fenster_nie_geladen(tmp_path):
    from assistant.app import launcher

    info = tmp_path / "app.json"
    info.write_text(json.dumps({"pid": 999999, "fenster": "programm", "geladen": False}), encoding="utf-8")
    assert launcher._crashed_last_time(info)                     # abgestuerzt, bevor das Fenster lud
    info.write_text(json.dumps({"pid": 999999, "fenster": "programm", "geladen": True}), encoding="utf-8")
    assert not launcher._crashed_last_time(info)                 # lief schon - z.B. PC heruntergefahren
    info.write_text(json.dumps({"pid": 999999, "fenster": "programm"}), encoding="utf-8")
    alt = time.time() - 8 * 3600
    os.utime(info, (alt, alt))
    assert not launcher._crashed_last_time(info)                 # alte app.json von gestern: kein Fehlalarm


def test_fenster_geladen_merken(tmp_path):
    from assistant.app import launcher

    info = tmp_path / "app.json"
    info.write_text(json.dumps({"pid": os.getpid(), "fenster": "programm", "geladen": False}), encoding="utf-8")
    launcher._fenster_geladen_merken(info)
    assert json.loads(info.read_text(encoding="utf-8"))["geladen"] is True
    fremd = {"pid": 999999, "fenster": "programm", "geladen": False}
    info.write_text(json.dumps(fremd), encoding="utf-8")
    launcher._fenster_geladen_merken(info)                       # fremder Prozess: nichts aendern
    assert json.loads(info.read_text(encoding="utf-8")) == fremd
    launcher._fenster_geladen_merken(None)
