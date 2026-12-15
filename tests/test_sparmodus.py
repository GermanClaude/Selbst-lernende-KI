"""Sparmodus (Owner 12.12.2026): weniger Kosten, ohne dass die Arbeit schlechter wird.

Verdichtet werden nur alte, erledigte Zwischenschritte (Werkzeug-Ausgaben, geschriebene Dateiinhalte in alten
Aufrufen, alte Denk-Texte) - und nur, wenn es sich mit den Preisen und dem Cache des Modells rechnet. Die
juengsten Schritte, Nachrichten des Menschen und Novas Antworttexte bleiben unangetastet. Fake-Clients, kein Netz.
"""
from __future__ import annotations

import itertools
import json
from types import SimpleNamespace

import pytest

from assistant import einstellungen
from assistant import sparmodus as S
from assistant.config import load_config
from assistant.memory import Memory
from assistant.permissions import PermissionManager
from assistant.providers.base import Usage
from assistant.providers.deepseek_provider import DeepSeekProvider
from assistant.tools import ToolContext, build_registry

from tests._fakes import AnthroClient, DSClient, anthro_msg, ds_text_chunk, ds_toolcall_chunk, ds_usage_chunk
from tests._fakes import text_block, tool_use_block

R = S.REGELN["ausgewogen"]
GROSS = "x" * 9000


# ----- Stufen & Einstellung -------------------------------------------------------------------------------------
def test_stufen_und_aliase():
    assert S.normalisieren("Mittel") == "ausgewogen" and S.normalisieren("0") == "aus"
    assert S.normalisieren("max") == "stark" and S.normalisieren("quatsch") == ""
    cfg = SimpleNamespace(economy=SimpleNamespace(aktiv=True, stufe=""))
    assert S.stufe_von(cfg) == S.STANDARD == "ausgewogen"
    cfg.economy.aktiv = False                     # alte Einstellung [sparsam] aktiv = false
    assert S.stufe_von(cfg) == "aus"


def test_einstellung_setzen_auch_aus(tmp_path):
    cfg = load_config(tmp_path)
    assert S.stufe_von(cfg) == "ausgewogen"       # neuer Standard
    assert einstellungen.sparmodus_setzen(tmp_path, cfg, "stark")["wert"] == "stark"
    assert S.stufe_von(cfg) == "stark" and cfg.economy.aktiv
    assert einstellungen.schreiben(tmp_path, cfg, "sparsam", "stufe", "aus")["ok"]
    assert S.stufe_von(cfg) == "aus" and not cfg.economy.aktiv
    assert S.stufe_von(load_config(tmp_path)) == "aus"            # dauerhaft gespeichert
    assert einstellungen.schreiben(tmp_path, cfg, "sparsam", "stufe", "sanft")["ok"]
    neu = load_config(tmp_path)
    assert S.stufe_von(neu) == "sanft" and neu.economy.aktiv
    assert not einstellungen.sparmodus_setzen(tmp_path, cfg, "turbo")["ok"]
    eintrag = next(e for e in einstellungen.lesen(cfg) if e["section"] == "sparsam")
    assert eintrag["wert"] == "sanft"


# ----- Was verdichtet wird (OpenAI-Format: DeepSeek, Gemini, ...) --------------------------------------------
def _schritt(i, inhalt=GROSS, ergebnis=GROSS, denken=None, extra=None):
    tc = {"id": f"c{i}", "type": "function",
          "function": {"name": "datei_schreiben", "arguments": json.dumps({"pfad": f"d{i}.txt", "inhalt": inhalt})}}
    if extra:
        tc["extra_content"] = extra
    a = {"role": "assistant", "content": f"Schritt {i}", "tool_calls": [tc]}
    if denken is not None:
        a["reasoning_content"] = denken
    return [a, {"role": "tool", "tool_call_id": f"c{i}", "content": ergebnis}]


def _verlauf(n, **kw):
    m = [{"role": "system", "content": "SYSTEM"}, {"role": "user", "content": "Bau mir das Spiel " + "y" * 3000}]
    for i in range(n):
        m += _schritt(i, **kw)
    return m


def test_alte_schritte_werden_verdichtet_juengste_bleiben():
    msgs = _verlauf(12, denken="d" * 4000)
    plan = S.planen(msgs, R)
    grenze = S.schutz_ab(msgs, R.behalten)
    assert grenze == 2 + 2 * (12 - R.behalten)           # die letzten 8 Schritte sind geschuetzt
    assert plan.neu and max(plan.neu) < grenze
    assert plan.ersparnis > 4 * 18_000       # je alter Schritt: Dateiinhalt + Ausgabe + Denk-Text
    for i, kurz in plan.neu.items():
        alt = msgs[i]
        if alt["role"] == "tool":
            assert S.MARKE in kurz["content"] and kurz["content"].startswith(GROSS[:700])
        else:
            werte = json.loads(kurz["tool_calls"][0]["function"]["arguments"])   # bleibt gueltiges JSON
            assert werte["pfad"] == json.loads(alt["tool_calls"][0]["function"]["arguments"])["pfad"]
            assert S.MARKE in werte["inhalt"] and len(werte["inhalt"]) < 600
            assert S.MARKE in kurz["reasoning_content"]
            assert kurz["content"] == alt["content"]          # Novas Text bleibt
    assert 1 not in plan.neu                                  # die Nachricht des Menschen nie


def test_zweimal_verdichten_aendert_nichts_mehr():
    msgs = _verlauf(12)
    for i, kurz in S.planen(msgs, R).neu.items():
        msgs[i] = kurz
    assert not S.planen(msgs, R).neu


def test_zu_wenige_schritte_nichts_ist_alt():
    assert not S.planen(_verlauf(R.behalten), R).neu


def test_gemini_signaturen_und_kurzes_bleiben():
    msgs = _verlauf(12, extra={"google": {"thought_signature": "abc"}}, ergebnis="kurz")
    plan = S.planen(msgs, R)
    assert not plan.neu    # Aufrufe mit Denk-Signatur nie anfassen, kurze Ergebnisse lohnen nicht


# ----- Claude-Format ---------------------------------------------------------------------------------------------
def _claude_verlauf(n, denk_bloecke=False):
    m = [{"role": "user", "content": "Bau was"}]
    for i in range(n):
        inhalt = [{"type": "thinking", "thinking": "hm", "signature": "sig"}] if denk_bloecke else []
        inhalt.append(SimpleNamespace(type="tool_use", id=f"t{i}", name="datei_schreiben",
                                      input={"pfad": "a.txt", "inhalt": GROSS}))   # wie ein SDK-Objekt
        m.append({"role": "assistant", "content": inhalt})
        m.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": f"t{i}", "content": GROSS,
                                               "is_error": False}]})
    return m


def test_claude_ergebnisse_und_aufrufe():
    msgs = _claude_verlauf(12)
    plan = S.planen(msgs, R)
    assert plan.neu
    for i, kurz in plan.neu.items():
        if kurz["role"] == "user":
            assert S.MARKE in kurz["content"][0]["content"] and kurz["content"][0]["tool_use_id"]
        else:
            block = kurz["content"][0]
            assert block == {"type": "tool_use", "id": block["id"], "name": "datei_schreiben",
                             "input": {"pfad": "a.txt", "inhalt": block["input"]["inhalt"]}}
            assert S.MARKE in block["input"]["inhalt"]


def test_claude_mit_denk_bloecken_bleibt_der_aufruf_unberuehrt():
    msgs = _claude_verlauf(12, denk_bloecke=True)
    plan = S.planen(msgs, R)
    assert plan.neu and all(msgs[i]["role"] == "user" for i in plan.neu)   # nur Werkzeug-Ergebnisse


# ----- Rechnet es sich? ------------------------------------------------------------------------------------------
def test_lohnt_mit_billigem_cache_erst_bei_langen_aufgaben():
    plan = S.Plan({0: {}}, ersparnis=150_000, erste=2, danach=60_000)
    # DeepSeek Flash: 0.15 $ voll, 0.003 $ aus dem Cache (1/50)
    assert not S.lohnt(plan, R, 0.15, 0.003, runden=5)                      # zu frueh
    assert not S.lohnt(plan, R, 0.15, 0.003, runden=20)                     # Cache-Bruch kostet mehr
    assert S.lohnt(plan, R, 0.15, 0.003, runden=60)                         # lange Aufgabe: spart
    klein = S.Plan({0: {}}, ersparnis=3000, erste=2, danach=10_000)
    assert not S.lohnt(klein, R, 4.0, 0.2, runden=100)                      # zu wenig - buendeln


def test_ohne_cache_oder_nach_pause_sofort_und_kostenlos_nie():
    plan = S.Plan({0: {}}, ersparnis=20_000, erste=2, danach=200_000)
    assert S.lohnt(plan, R, 0.75, 0.075, runden=1, cache_wirkt=False)
    assert S.lohnt(plan, R, 4.0, 0.2, runden=1, cache_abgelaufen=True)
    assert not S.lohnt(plan, R, 0.0, 0.0, runden=100, cache_wirkt=False)    # Ollama: kostet ohnehin nichts


def test_cache_wirkt_aus_dem_echten_verbrauch():
    assert S._cache_wirkt(Usage(input_full_tokens=1000))                    # zu wenig gesehen
    assert S._cache_wirkt(Usage(input_full_tokens=1_000_000, cache_hit_tokens=100_000_000))
    assert not S._cache_wirkt(Usage(input_full_tokens=1_600_000, cache_hit_tokens=140_000))   # Gemini hier


# ----- In der echten Werkzeug-Schleife ---------------------------------------------------------------------------
def _setup(tmp_path):
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    pm = PermissionManager(cfg.permissions, tmp_path, confirm_fn=lambda m, r: True)
    return cfg, mem, build_registry(), ToolContext(permissions=pm, memory=mem)


def _ds_erinnern(i, text):
    return [ds_toolcall_chunk(0, tid=f"c{i}", name="erinnern", args_fragment=json.dumps({"stichwort": text})),
            ds_usage_chunk()]


@pytest.mark.parametrize("stufe,verdichtet", [("ausgewogen", True), ("sanft", False), ("aus", False)])
def test_deepseek_schleife_ohne_wirksamen_cache(tmp_path, stufe, verdichtet):
    n = 14
    scripted = [_ds_erinnern(i, f"suche{i} " + "z" * 3000) for i in range(n)] + [[ds_text_chunk("fertig"),
                                                                               ds_usage_chunk()]]
    cfg, mem, reg, ctx = _setup(tmp_path)
    try:
        cfg.provider.aktiv = "deepseek"
        einstellungen.sparmodus_setzen(tmp_path, cfg, stufe)
        client = DSClient(scripted)
        prov = DeepSeekProvider(cfg, "SYSTEM", reg, ctx, client=client)
        prov.usage.add(input_full=2_000_000, cache_hit=0)       # wie Gemini hier: Cache bringt nichts
        out = prov.respond("such alles zusammen", sackgasse=False)
        assert "fertig" in out                                   # die Arbeit laeuft unveraendert zu Ende
        gesendet = client.chat.completions.requests[-1]
        alt = [m for m in gesendet if m.get("tool_calls")][:3]
        neu = [m for m in gesendet if m.get("tool_calls")][-R.behalten:]
        assert all(S.MARKE not in m["tool_calls"][0]["function"]["arguments"] for m in neu)   # juengste ganz
        assert any(S.MARKE in m["tool_calls"][0]["function"]["arguments"] for m in alt) is verdichtet
        assert (prov.usage.gespart_usd > 0) is verdichtet
        assert gesendet[1]["content"] == "such alles zusammen"   # die Nachricht des Menschen bleibt
    finally:
        mem.close()


def test_deepseek_kurze_aufgabe_mit_cache_bleibt_unangetastet(tmp_path):
    scripted = [_ds_erinnern(i, "z" * 3000) for i in range(10)] + [[ds_text_chunk("fertig"), ds_usage_chunk()]]
    cfg, mem, reg, ctx = _setup(tmp_path)
    try:
        cfg.provider.aktiv = "deepseek"
        client = DSClient(scripted)
        prov = DeepSeekProvider(cfg, "SYSTEM", reg, ctx, client=client)
        prov.usage.add(input_full=100_000, cache_hit=5_000_000)  # Cache wirkt (wie DeepSeek hier)
        assert "fertig" in prov.respond("such", sackgasse=False)
        assert all(S.MARKE not in json.dumps(m, ensure_ascii=False) for m in client.chat.completions.requests[-1])
    finally:
        mem.close()


def test_anthropic_schleife_nach_pause_verdichtet(tmp_path, monkeypatch):
    from assistant.providers.anthropic_provider import AnthropicProvider

    n = 12
    schritte = [(anthro_msg([tool_use_block("erinnern", f"t{i}", {"stichwort": f"s{i} " + "z" * 3000})],
                            stop_reason="tool_use"), []) for i in range(n)]
    ende = (anthro_msg([text_block("fertig")], stop_reason="end_turn"), [])
    cfg, mem, reg, ctx = _setup(tmp_path)
    try:
        uhr = itertools.count(0, 400)                               # jede Abfrage 400 s spaeter: Cache (5 Min) weg
        monkeypatch.setattr(S.time, "monotonic", lambda: float(next(uhr)))
        prov = AnthropicProvider(cfg, "SYSTEM", reg, ctx, client=AnthroClient(schritte + [ende]))
        assert "fertig" in prov.respond("such", sackgasse=False)
        aufrufe = [b for m in prov.messages if m["role"] == "assistant" and isinstance(m["content"], list)
                   for b in m["content"] if S._feld(b, "type") == "tool_use"]
        assert any(S.MARKE in S._feld(b, "input")["stichwort"] for b in aufrufe[:2])
        assert all(S.MARKE not in S._feld(b, "input")["stichwort"] for b in aufrufe[-R.behalten:])
    finally:
        mem.close()


def test_sparen_stoert_nie_eine_antwort(tmp_path, monkeypatch):
    scripted = [[ds_text_chunk("hallo"), ds_usage_chunk()]]
    cfg, mem, reg, ctx = _setup(tmp_path)
    try:
        cfg.provider.aktiv = "deepseek"
        monkeypatch.setattr(S, "runde", lambda p: 1 / 0)
        prov = DeepSeekProvider(cfg, "SYSTEM", reg, ctx, client=DSClient(scripted))
        assert "hallo" in prov.respond("hi")
    finally:
        mem.close()


def test_regler_in_der_kosten_karte():
    from pathlib import Path

    static = Path(S.__file__).parent / "app" / "static"
    html = (static / "index.html").read_text(encoding="utf-8")
    js = (static / "app.js").read_text(encoding="utf-8")
    assert 'id="sb-spar"' in html and all(f'value="{s}"' in html for s in S.STUFEN)
    assert "section: 'sparsam', key: 'stufe'" in js and "sparmodusZeigen(s.sparmodus)" in js
