"""MwSt/Umsatzsteuer (assistant/steuer.py) + Werkzeug 'steuer'. Reines Rechnen - Richtwerte."""
from __future__ import annotations

from assistant import steuer as S
from assistant.tools import build_registry
from assistant.tools.base import ToolContext
from assistant.tools.steuer_tool import SteuerTool


def _ctx() -> ToolContext:
    return ToolContext(permissions=None)   # das Werkzeug rechnet nur, braucht keinen Kontext


def test_satz_per_code_und_name():
    assert S.satz_fuer("DE") == 19.0
    assert S.satz_fuer("de") == 19.0
    assert S.satz_fuer("Deutschland") == 19.0
    assert S.satz_fuer("Germany") == 19.0
    assert S.satz_fuer("AT", "ermaessigt") == 10.0


def test_satz_unbekannt_oder_fehlend():
    assert S.satz_fuer("Atlantis") is None
    assert S.satz_fuer("DK", "ermaessigt") is None     # Daenemark hat keinen ermaessigten Satz hinterlegt


def test_brutto_rechnung():
    r = S.brutto(100.0, "DE")
    assert r["ok"] and r["satz"] == 19.0 and r["mwst"] == 19.0 and r["brutto"] == 119.0
    r2 = S.brutto(50.0, "AT", "ermaessigt")           # 10 Prozent
    assert r2["mwst"] == 5.0 and r2["brutto"] == 55.0


def test_netto_aus_brutto_rechnung():
    r = S.netto_aus_brutto(119.0, "DE")
    assert r["ok"] and r["netto"] == 100.0 and r["mwst"] == 19.0
    # Gegenprobe: brutto(netto) ergibt wieder den Ausgangsbetrag
    assert S.brutto(r["netto"], "DE")["brutto"] == 119.0


def test_usa_null_mit_hinweis():
    r = S.brutto(100.0, "USA")
    assert r["ok"] and r["satz"] == 0.0 and r["mwst"] == 0.0 and r["brutto"] == 100.0
    assert "hinweis" in r and "Sales Tax" in r["hinweis"]
    # netto aus brutto bei 0 Prozent = brutto
    assert S.netto_aus_brutto(100.0, "US")["netto"] == 100.0


def test_land_unbekannt_sauberer_fehler():
    r = S.brutto(100.0, "Nirgendwo")
    assert r["ok"] is False and "unbekannt" in r["error"]


def test_betrag_keine_zahl():
    assert S.brutto("viel", "DE")["ok"] is False


def test_laender_liste_sortiert():
    liste = S.laender()
    assert any(e["code"] == "DE" for e in liste)
    namen = [e["name"] for e in liste]
    assert namen == sorted(namen)


def test_werkzeug_satz():
    out = SteuerTool().run(_ctx(), "satz", land="DE")
    assert "19" in out


def test_werkzeug_brutto():
    out = SteuerTool().run(_ctx(), "brutto", land="DE", betrag=100.0)
    assert "119.00" in out and "19.00" in out


def test_werkzeug_netto():
    out = SteuerTool().run(_ctx(), "netto", land="DE", betrag=119.0)
    assert "100.00" in out


def test_werkzeug_laender():
    out = SteuerTool().run(_ctx(), "laender")
    assert "DE" in out and "Deutschland" in out


def test_werkzeug_registriert():
    reg = build_registry(include_computer=False, include_agents=False)
    assert "steuer" in reg.names()
