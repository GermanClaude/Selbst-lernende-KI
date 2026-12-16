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


# ================================================================ Review-Fixes: werkzeug_nutzen in eingeschraenkten Laeufen
class _Lauf:
    """Dummy-Werkzeug: meldet nur, dass es lief."""

    input_schema = {"type": "object", "properties": {}, "required": []}

    def __init__(self, name):
        self.name = name
        self.description = f"{name}. Testwerkzeug."

    def spec(self):
        return {"name": self.name, "description": self.description, "input_schema": self.input_schema}

    def spec_openai(self):
        return {"type": "function", "function": {"name": self.name, "description": self.description,
                                                 "parameters": self.input_schema}}

    def run(self, ctx, **kw):
        return f"lief: {self.name}"


def _schlank(*namen):
    reg = ToolRegistry()
    for n in namen:
        reg.register(_Lauf(n))
    reg.schlank_setzen({"datei_lesen"})
    return reg


def test_ausschnitt_kommt_ueber_werkzeug_nutzen_nicht_an_gesperrte_werkzeuge():
    # Sicherheit: subset() teilte die Meta-Instanz des vollen Registry - ein Agent/eine Fremd-App mit
    # eingeschraenkter Liste konnte so werkzeug_nutzen(name="erinnern") ausfuehren.
    from assistant.tools import subset

    reg = _schlank("datei_lesen", "erinnern", "extern_zugang", "live_sehen")
    ctx = ToolContext(permissions=None, memory=None)
    sub = subset(reg, ["datei_lesen", "live_sehen", META_WERKZEUG])
    assert sub.get(META_WERKZEUG) is not reg.get(META_WERKZEUG)
    for gesperrt in ("erinnern", "extern_zugang"):
        ergebnis, _fehler = sub.execute(ctx, META_WERKZEUG, {"name": gesperrt, "argumente": {}})
        assert "lief" not in str(ergebnis) and "Unbekanntes Werkzeug" in str(ergebnis)
    assert sub.execute(ctx, META_WERKZEUG, {"name": "live_sehen", "argumente": {}}) == ("lief: live_sehen", False)
    # Das volle Registry selbst kann weiter alles aus seinem Katalog.
    assert reg.execute(ctx, META_WERKZEUG, {"name": "erinnern", "argumente": {}}) == ("lief: erinnern", False)
    # Eine fremde Meta-Instanz (an ein anderes Registry gebunden) reicht nie weiter.
    fremd = ToolRegistry()
    fremd.register(reg.get("datei_lesen"))
    fremd.register(reg.get(META_WERKZEUG))
    ergebnis, fehler = fremd.execute(ctx, META_WERKZEUG, {"name": "erinnern", "argumente": {}})
    assert fehler and "lief" not in str(ergebnis)


def test_wortmeldung_und_anruf_erreichen_lese_werkzeuge_im_katalog():
    # Live-Sehen-Wortmeldung / eingehender Anruf: nur lesen. Lese-Werkzeuge, die bei schlanker Liste nur im Katalog
    # stehen (live_sehen, einheiten_umrechnen, pc_auslastung), muessen ueber werkzeug_nutzen erreichbar sein -
    # alles andere bleibt auch darueber gesperrt.
    from assistant.sehen.dienst import WORTMELDUNG_WERKZEUGE
    from assistant.tools import READ_ONLY_TOOLS

    reg = _schlank("datei_lesen", "live_sehen", "einheiten_umrechnen", "pc_auslastung", "shell_befehl",
                   "datei_schreiben")
    assert {"live_sehen", "einheiten_umrechnen", "pc_auslastung"} <= set(reg.zurueckgestellt())
    seh = ToolContext(permissions=None, memory=None, extra={"nur_diese_werkzeuge": WORTMELDUNG_WERKZEUGE})
    assert reg.execute(seh, META_WERKZEUG, {"name": "live_sehen", "argumente": {}}) == ("lief: live_sehen", False)
    ergebnis, fehler = reg.execute(seh, META_WERKZEUG, {"name": "shell_befehl", "argumente": {}})
    assert fehler and "nur lesen" in ergebnis
    ergebnis, fehler = reg.execute(seh, META_WERKZEUG, {"name": "shell_befehl"})     # auch nicht ansehen
    assert fehler and "nur lesen" in ergebnis
    tel = ToolContext(permissions=None, memory=None, extra={"nur_diese_werkzeuge": set(READ_ONLY_TOOLS),
                                                            "nur_diese_werkzeuge_grund": "Am Telefon nur nachsehen."})
    for n in ("einheiten_umrechnen", "pc_auslastung"):
        assert reg.execute(tel, META_WERKZEUG, {"name": n, "argumente": {}}) == (f"lief: {n}", False)
    assert reg.execute(tel, META_WERKZEUG, {"name": "datei_schreiben", "argumente": {}}) == \
        ("Am Telefon nur nachsehen.", True)
    assert reg.execute(tel, "datei_schreiben", {}) == ("Am Telefon nur nachsehen.", True)   # direkt: wie bisher
