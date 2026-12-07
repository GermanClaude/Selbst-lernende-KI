"""Geraete-/Hardware-Gesundheit (assistant/geraetegesundheit.py) + Werkzeug 'pc_gesundheit'.
Reines Beurteilen einer Messung - es wird nie eingegriffen."""
from __future__ import annotations

from assistant import geraetegesundheit as G
from assistant.tools import build_registry
from assistant.tools.base import ToolContext
from assistant.tools.gesundheit_tool import PcGesundheitTool


def test_alles_gut():
    u = G.urteil({"cpu": 12.0, "ram": 40.0, "akku": 80, "am_netz": True, "laufzeit_h": 3})
    assert u["stufe"] == G.GUT and not u["warnungen"]
    assert "gruenen Bereich" in u["text"]


def test_cpu_kritisch():
    u = G.urteil({"cpu": 99.0, "ram": 30.0})
    assert u["stufe"] == G.KRITISCH
    assert any("CPU" in w for w in u["warnungen"]) and u["tipps"]


def test_ram_achtung():
    u = G.urteil({"cpu": 10.0, "ram": 88.0})
    assert u["stufe"] == G.ACHTUNG
    assert any("Arbeitsspeicher" in w for w in u["warnungen"])


def test_akku_niedrig_und_kritisch():
    assert G.urteil({"akku": 15, "am_netz": False})["stufe"] == G.ACHTUNG
    u = G.urteil({"akku": 5, "am_netz": False})
    assert u["stufe"] == G.KRITISCH and any("Ladegeraet" in t for t in u["tipps"])


def test_akku_voll_am_netz_gibt_tipp():
    u = G.urteil({"akku": 100, "am_netz": True})
    assert u["stufe"] == G.GUT and any("ziehen" in t for t in u["tipps"])


def test_lange_laufzeit_neustart_tipp():
    u = G.urteil({"cpu": 10.0, "laufzeit_h": 24 * 9})
    assert any("Neustart" in t or "neu" in t.lower() for t in u["tipps"])


def test_hoechste_stufe_gewinnt():
    # CPU nur Achtung, RAM kritisch -> gesamt kritisch
    assert G.urteil({"cpu": 88.0, "ram": 96.0})["stufe"] == G.KRITISCH


def test_leere_oder_none_werte():
    assert G.urteil({})["stufe"] == G.GUT
    assert G.urteil({"cpu": None, "ram": None, "akku": None})["stufe"] == G.GUT


def test_werkzeug_liest_messung(monkeypatch):
    from assistant import systemstatus
    monkeypatch.setattr(systemstatus, "messen",
                        lambda *a, **k: {"cpu": 99.0, "ram": 50.0, "akku": 40, "am_netz": False, "laufzeit_h": 2})
    out = PcGesundheitTool().run(ToolContext(permissions=None))
    assert "KRITISCH" in out and "CPU 99%" in out


def test_werkzeug_messfehler_sauber(monkeypatch):
    from assistant import systemstatus

    def kaputt(*a, **k):
        raise RuntimeError("kein Zugriff")
    monkeypatch.setattr(systemstatus, "messen", kaputt)
    out = PcGesundheitTool().run(ToolContext(permissions=None))
    assert "nicht messen" in out


def test_werkzeug_registriert():
    reg = build_registry(include_computer=False, include_agents=False)
    assert "pc_gesundheit" in reg.names()
