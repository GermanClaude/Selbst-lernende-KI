"""Tempo: Fordert die KI in EINER Antwort mehrere reine Lese-Werkzeuge an (z.B. drei Webseiten), laufen sie
gleichzeitig (assistant/providers/base.py: PARALLEL_WERKZEUGE / _werkzeuge_vorab). Alles mit Wirkung bleibt
nacheinander, ebenso im Rechte-Modus 'streng'. Werkzeuge sind hier Attrappen (kein Netz)."""
import threading
import time

import pytest

from assistant.cancel import Abgebrochen
from assistant.config import load_config
from assistant.memory import Memory
from assistant.permissions import PermissionManager
from assistant.providers.anthropic_provider import AnthropicProvider
from assistant.providers.base import PARALLEL_WERKZEUGE
from assistant.providers.deepseek_provider import DeepSeekProvider
from assistant.tools.base import Tool, ToolContext, ToolRegistry
from tests._fakes import (AnthroClient, DSClient, anthro_msg, ds_text_chunk, ds_toolcall_chunk, ds_usage_chunk,
                          text_block, tool_use_block)

PAUSE = 0.4


class _Zaehler:
    def __init__(self):
        self.lock = threading.Lock()
        self.jetzt = 0
        self.hoechst = 0
        self.reihenfolge = []
        self.zeiten = []

    def spanne(self) -> float:
        """Vom ersten Start bis zum letzten Ende der Werkzeuge (ohne Modell-/Import-Zeit)."""
        return max(e for _s, e in self.zeiten) - min(s for s, _e in self.zeiten)


def _werkzeug(name, zaehler, fehler=None):
    class W(Tool):
        input_schema = {"type": "object", "properties": {"x": {"type": "string"}}}
        description = "Attrappe"

        def run(self, ctx, x=""):
            ctx.permissions.require(__import__("assistant.permissions", fromlist=["Risk"]).Risk.SAFE, name)
            with zaehler.lock:
                zaehler.jetzt += 1
                zaehler.hoechst = max(zaehler.hoechst, zaehler.jetzt)
                zaehler.reihenfolge.append(f"{name}:{x}")
            start = time.perf_counter()
            try:
                time.sleep(PAUSE)
                if fehler:
                    raise fehler
                return f"{name} sagt {x}"
            finally:
                with zaehler.lock:
                    zaehler.jetzt -= 1
                    zaehler.zeiten.append((start, time.perf_counter()))

    W.name = name
    return W()


def _ctx(tmp_path, modus=None):
    cfg = load_config(tmp_path)
    if modus:
        cfg.permissions.rechte_modus = modus
    pm = PermissionManager(cfg.permissions, tmp_path, confirm_fn=lambda m, r: True)
    assert pm.modus == (modus or pm.modus)
    return cfg, ToolContext(permissions=pm, memory=Memory(tmp_path / "m.sqlite3"))


def _registry(zaehler, *namen, fehler=None):
    reg = ToolRegistry()
    for n in namen:
        reg.register(_werkzeug(n, zaehler, fehler if n == "web_suche" else None))
    return reg


def _claude(tmp_path, zaehler, aufrufe, namen, modus=None, fehler=None):
    cfg, ctx = _ctx(tmp_path, modus)
    skript = [(anthro_msg([tool_use_block(n, f"t{i}", {"x": str(i)}) for i, n in enumerate(aufrufe)],
                          stop_reason="tool_use"), []),
              (anthro_msg([text_block("Fertig.")]), [])]
    client = AnthroClient(skript)
    prov = AnthropicProvider(cfg, "SYSTEM", _registry(zaehler, *namen, fehler=fehler), ctx, client=client)
    return prov, client


def test_liste_enthaelt_nur_lesende_werkzeuge():
    from assistant.schutzschild import NUR_LESEN
    assert PARALLEL_WERKZEUGE <= NUR_LESEN
    for gefaehrlich in ("shell_befehl", "datei_schreiben", "maus_klick", "bildschirmfoto", "web_crawler", "passwort"):
        assert gefaehrlich not in PARALLEL_WERKZEUGE


def test_claude_drei_webseiten_gleichzeitig(tmp_path):
    z = _Zaehler()
    prov, client = _claude(tmp_path, z, ["web_abrufen", "web_abrufen", "web_abrufen"], ["web_abrufen"])
    gesehen = []
    out = prov.respond("Lies drei Seiten", on_text=gesehen.append)
    assert "Fertig." in out
    assert z.hoechst == 3                              # wirklich gleichzeitig
    assert z.spanne() < PAUSE * 2                      # statt 3 x PAUSE
    ergebnisse = [m for m in prov.messages if m["role"] == "user" and isinstance(m["content"], list)][-1]["content"]
    assert [r["tool_use_id"] for r in ergebnisse] == ["t0", "t1", "t2"]   # Reihenfolge wie angefragt
    assert [r["content"] for r in ergebnisse] == ["web_abrufen sagt 0", "web_abrufen sagt 1", "web_abrufen sagt 2"]
    assert sum("nutze Werkzeug: web_abrufen" in s for s in gesehen) == 3   # Chips wie bisher


def test_mit_wirkung_dabei_bleibt_es_nacheinander(tmp_path):
    z = _Zaehler()
    prov, _ = _claude(tmp_path, z, ["web_abrufen", "datei_schreiben", "web_abrufen"], ["web_abrufen", "datei_schreiben"])
    prov.respond("gemischt")
    assert z.hoechst == 1
    assert z.reihenfolge == ["web_abrufen:0", "datei_schreiben:1", "web_abrufen:2"]


def test_strenger_rechte_modus_bleibt_nacheinander(tmp_path):
    z = _Zaehler()
    prov, _ = _claude(tmp_path, z, ["web_suche", "web_suche"], ["web_suche"], modus="streng")
    prov.respond("streng")
    assert z.hoechst == 1
    assert z.spanne() >= PAUSE * 1.9                   # wirklich nacheinander


def test_einzelner_aufruf_unveraendert(tmp_path):
    z = _Zaehler()
    prov, _ = _claude(tmp_path, z, ["web_suche"], ["web_suche"])
    assert "Fertig." in prov.respond("eins")
    assert z.hoechst == 1


def test_fehler_eines_werkzeugs_trifft_nur_dieses(tmp_path):
    z = _Zaehler()
    prov, _ = _claude(tmp_path, z, ["web_suche", "web_abrufen"], ["web_suche", "web_abrufen"],
                      fehler=RuntimeError("Netz weg"))
    prov.respond("zwei")
    ergebnisse = [m for m in prov.messages if m["role"] == "user" and isinstance(m["content"], list)][-1]["content"]
    assert ergebnisse[0]["is_error"] is True and "Netz weg" in ergebnisse[0]["content"]
    assert ergebnisse[1]["is_error"] is False and ergebnisse[1]["content"] == "web_abrufen sagt 1"


def test_stopp_waehrend_paralleler_werkzeuge(tmp_path):
    z = _Zaehler()
    prov, _ = _claude(tmp_path, z, ["web_suche", "web_abrufen"], ["web_suche", "web_abrufen"],
                      fehler=Abgebrochen())
    with pytest.raises(Abgebrochen):
        prov.respond("stopp")
    assert z.jetzt == 0          # kein Werkzeug-Faden laeuft weiter


def test_deepseek_gleichzeitig(tmp_path):
    z = _Zaehler()
    cfg, ctx = _ctx(tmp_path)
    cfg.provider.aktiv = "deepseek"
    runde1 = [ds_toolcall_chunk(0, tid="c0", name="web_suche", args_fragment='{"x": "a"}'),
              ds_toolcall_chunk(1, tid="c1", name="datei_lesen", args_fragment='{"x": "b"}'),
              ds_usage_chunk()]
    runde2 = [ds_text_chunk("Erledigt."), ds_usage_chunk()]
    prov = DeepSeekProvider(cfg, "SYSTEM", _registry(z, "web_suche", "datei_lesen"), ctx,
                            client=DSClient([runde1, runde2]))
    assert "Erledigt." in prov.respond("zwei Dinge")
    assert z.spanne() < PAUSE * 1.8
    assert z.hoechst == 2
    antworten = [m for m in prov.messages if m["role"] == "tool"]
    assert [(m["tool_call_id"], m["content"]) for m in antworten] == [("c0", "web_suche sagt a"),
                                                                       ("c1", "datei_lesen sagt b")]


def test_deepseek_kaputte_argumente_werden_nicht_ausgefuehrt(tmp_path):
    z = _Zaehler()
    cfg, ctx = _ctx(tmp_path)
    runde1 = [ds_toolcall_chunk(0, tid="c0", name="web_suche", args_fragment='{"x": "a"}'),
              ds_toolcall_chunk(1, tid="c1", name="web_abrufen", args_fragment='{"x": "abgeschn'),
              ds_usage_chunk()]
    runde2 = [ds_text_chunk("Ok."), ds_usage_chunk()]
    prov = DeepSeekProvider(cfg, "SYSTEM", _registry(z, "web_suche", "web_abrufen"), ctx,
                            client=DSClient([runde1, runde2]))
    prov.respond("x")
    assert z.reihenfolge == ["web_suche:a"]
    antworten = {m["tool_call_id"]: m["content"] for m in prov.messages if m["role"] == "tool"}
    assert antworten["c0"] == "web_suche sagt a" and antworten["c1"] != "web_abrufen sagt abgeschn"
