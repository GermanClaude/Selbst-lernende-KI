"""Schlanke Werkzeugliste (tools/base.WerkzeugNutzenTool + gehirnwahl.kern_werkzeuge): seltene Werkzeuge nur als
Katalog, Aufruf ueber werkzeug_nutzen - mit denselben Pruefungen wie direkt."""
from __future__ import annotations

import json

from assistant.gehirnwahl import kern_werkzeuge, schlank_einrichten
from assistant.providers.base import werkzeug_ankuendigen
from assistant.tools import ToolContext, build_registry
from assistant.tools.base import META_WERKZEUG, ToolRegistry, _schild_pruefen


def test_voll_ist_wie_bisher_und_ohne_meta():
    reg = build_registry()
    namen = [s["function"]["name"] for s in reg.specs_openai()]
    assert META_WERKZEUG not in namen and "tonstudio" in namen


def test_schlank_nur_kern_plus_katalog(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "aktivitaet.json").write_text(json.dumps(
        [{"werkzeug": "malen"}, {"werkzeug": "malen"}, {"werkzeug": "tonstudio"}]), encoding="utf-8")
    reg = build_registry()
    kern = kern_werkzeuge(tmp_path, reg)
    assert "shell_befehl" in kern and "malen" in kern and "tonstudio" not in kern   # 2x genutzt = Kern
    voll = len(json.dumps(reg.specs_openai()))
    reg.schlank_setzen(kern)
    specs = reg.specs_openai()
    namen = [s["function"]["name"] for s in specs]
    assert namen[-1] == META_WERKZEUG and "tonstudio" not in namen and "shell_befehl" in namen
    assert len(json.dumps(specs)) < voll * 0.5
    katalog = specs[-1]["function"]["description"]
    assert "- tonstudio:" in katalog and "- shell_befehl:" not in katalog
    claude = [s for s in reg.specs() if s["name"] == META_WERKZEUG][0]
    assert "strict" not in claude                                   # freie Argumente: ohne strict
    reg.schlank_setzen(None)
    assert len(reg.specs_openai()) == len(build_registry().specs_openai())


def test_meta_werkzeug_zeigt_parameter_und_fuehrt_aus(tmp_path):
    from assistant.tools.base import Tool

    class Echo(Tool):
        name = "echo_test"
        description = "Gibt Text zurueck. Mehr steht hier."
        input_schema = {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}

        def run(self, ctx, text=""):
            return f"echo:{text}"

    reg = ToolRegistry()
    reg.register(Echo())
    reg.schlank_setzen({"nichts"})
    ctx = ToolContext(permissions=None, memory=None)
    info, fehler = reg.execute(ctx, META_WERKZEUG, {"name": "echo_test"})
    assert not fehler and "Parameter (JSON-Schema)" in info and '"text"' in info
    assert reg.execute(ctx, META_WERKZEUG, {"name": "echo_test", "argumente": {"text": "hi"}}) == ("echo:hi", False)
    assert "Unbekanntes Werkzeug 'gibtsnicht'" in reg.execute(ctx, META_WERKZEUG, {"name": "gibtsnicht"})[0]
    assert "[echo_test] Falsche Argumente" in reg.execute(ctx, META_WERKZEUG,
                                                          {"name": "echo_test", "argumente": {"x": 1}})[0]


def test_schutzschild_prueft_nur_den_inneren_aufruf():
    ctx = ToolContext(permissions=None, memory=None)
    ctx.extra["schild_quellen"] = {"web_abrufen"}
    assert _schild_pruefen(ctx, META_WERKZEUG, {"name": "shell_befehl"}) is None


def test_anzeige_nennt_das_eigentliche_werkzeug():
    gesehen = []
    werkzeug_ankuendigen(gesehen.append, META_WERKZEUG, {"name": "malen", "argumente": {"beschreibung": "Katze"}})
    assert "nutze Werkzeug: malen" in gesehen[0]


def test_einrichten_folgt_den_einstellungen():
    from assistant.config import load_config

    cfg = load_config()
    reg = build_registry()
    cfg.gehirnwahl.aktiv, cfg.gehirnwahl.schlanke_werkzeuge = True, True
    assert schlank_einrichten(cfg, reg) and reg.zurueckgestellt()
    cfg.gehirnwahl.schlanke_werkzeuge = False
    assert not schlank_einrichten(cfg, reg) and reg.zurueckgestellt() == []
