"""Live-Ansicht: der Inhalt eines Schreib-Werkzeugs erscheint schon, WAEHREND das Modell ihn erzeugt
(providers/base.teil_json_feld + _live_argumente). Fake-Stream, kein Netz."""
from __future__ import annotations

import json

from assistant.providers.base import teil_json_feld
from tests._fakes import DSClient, ds_text_chunk, ds_toolcall_chunk, ds_usage_chunk


def test_teil_json_feld_liest_halbe_werte():
    assert teil_json_feld('{"pfad": "a.py", "inhalt": "def f():\\n    ret', ("inhalt",)) == "def f():\n    ret"
    assert teil_json_feld('{"pfad": "a.py", "inh', ("inhalt",)) is None
    assert teil_json_feld('{"inhalt": "x = \\"y\\"", "pfad": "b"}', ("inhalt",)) == 'x = "y"'
    assert teil_json_feld('{"inhalt": "Gr\\u00fc', ("inhalt",)) == "Grü"
    assert teil_json_feld('{"inhalt": "halb\\u00f', ("inhalt",)) == "halb"          # Escape noch unvollstaendig
    assert teil_json_feld('{"inhalt": "a\\', ("inhalt",)) == "a"
    assert teil_json_feld('{"content": "z"}', ("inhalt", "content")) == "z"


def test_deepseek_zeigt_dateiinhalt_waehrend_er_entsteht(tmp_path, monkeypatch):
    from assistant.config import load_config
    from assistant.memory import Memory
    from assistant.permissions import PermissionManager
    from assistant.providers import deepseek_provider as dp
    from assistant.providers.deepseek_provider import DeepSeekProvider
    from assistant.tools import ToolContext, build_registry

    uhr = iter(range(0, 100_000))
    monkeypatch.setattr(dp.time, "monotonic", lambda: float(next(uhr)))     # jedes Stueck "spaeter"
    cfg = load_config()
    mem = Memory(tmp_path / "m.sqlite3")
    ctx = ToolContext(permissions=PermissionManager(cfg.permissions, cfg.workspace_path), memory=mem)
    gesehen = []
    ctx.extra["live_schreiben"] = lambda werkzeug, pfad, inhalt: gesehen.append((werkzeug, pfad, inhalt))
    args = json.dumps({"pfad": "main.py", "inhalt": "print('hallo')\nprint('welt')\n"})
    stuecke = [args[i:i + 12] for i in range(0, len(args), 12)]
    strom = [ds_toolcall_chunk(0, tid="c1", name="datei_schreiben", args_fragment=stuecke[0])]
    strom += [ds_toolcall_chunk(0, args_fragment=s) for s in stuecke[1:]] + [ds_usage_chunk(10, 5)]
    client = DSClient([strom, [ds_text_chunk("fertig"), ds_usage_chunk(10, 5)]])
    p = DeepSeekProvider(cfg, "SYS", build_registry(), ctx, client=client)
    monkeypatch.setattr(p, "_exec_tool", lambda name, args: ("ok", False))
    assert "fertig" in p.respond("schreib main.py", sackgasse=False)
    inhalte = [g[2] for g in gesehen]
    assert len(inhalte) >= 3 and all(g[0] == "datei_schreiben" for g in gesehen)
    assert all(inhalte[i] == inhalte[i + 1][:len(inhalte[i])] for i in range(len(inhalte) - 1))   # waechst nur
    assert inhalte[-1].startswith("print('hallo')") and gesehen[-1][1] == "main.py"
    mem.close()
