"""Berater-Kern (assistant/berater.py) + Werkzeug 'entscheidung': gewichtete Nutzwertanalyse.

Reine, netzfreie Rechenlogik - vergleicht Optionen anhand gewichteter Kriterien. NUR eine Rechenhilfe.
"""
from __future__ import annotations

from assistant import berater as B
from assistant.tools import build_registry
from assistant.tools.base import ToolContext
from assistant.tools.berater_tool import EntscheidungTool


def _ctx() -> ToolContext:
    return ToolContext(permissions=None)


def test_zahl_formate():
    assert B._zahl(1200) == 1200.0
    assert B._zahl("1.299,00") == 1299.0
    assert B._zahl("19,99") == 19.99
    assert B._zahl(True) is None          # bool ist keine Zahl
    assert B._zahl("abc") is None


def test_preis_doppelt_gewichtet_laesst_guenstigere_gewinnen():
    optionen = [
        {"name": "Laptop A", "werte": {"preis": 1200, "akku": 8}},
        {"name": "Laptop B", "werte": {"preis": 900, "akku": 6}},
    ]
    kriterien = [{"name": "preis", "gewicht": 3, "niedrig_besser": True},
                 {"name": "akku", "gewicht": 1}]
    r = B.entscheiden(optionen, kriterien)
    assert r["empfehlung"] == "Laptop B"           # Preis stark gewichtet -> der guenstigere vorn
    assert r["ergebnis"][0]["name"] == "Laptop B"
    assert r["ergebnis"][0]["punkte"] == 75.0 and r["ergebnis"][1]["punkte"] == 25.0


def test_hohes_gewicht_dreht_das_ergebnis():
    optionen = [{"name": "A", "werte": {"preis": 1200, "akku": 10}},
                {"name": "B", "werte": {"preis": 900, "akku": 5}}]
    r = B.entscheiden(optionen, [{"name": "preis", "gewicht": 1, "niedrig_besser": True},
                                 {"name": "akku", "gewicht": 5}])
    assert r["empfehlung"] == "A"                  # Akku-Gewicht schlaegt den Preisvorteil von B


def test_ohne_kriterien_hoch_ist_besser():
    r = B.entscheiden([{"name": "X", "werte": {"leistung": 10}},
                       {"name": "Y", "werte": {"leistung": 20}}])
    assert r["empfehlung"] == "Y"


def test_fehlende_werte_werden_neutral_gewertet():
    optionen = [{"name": "A", "werte": {"preis": 100, "akku": 10}},
                {"name": "B", "werte": {"preis": 100}},            # Akku fehlt
                {"name": "C", "werte": {"preis": 100, "akku": 2}}]
    r = B.entscheiden(optionen, [{"name": "preis", "niedrig_besser": True}, {"name": "akku"}])
    assert "neutral" in r["begruendung"].lower()   # fehlender Wert wird erwaehnt
    assert r["empfehlung"] == "A"                  # bester Akku, Preis ueberall gleich


def test_knapper_gleichstand_wird_benannt():
    r = B.entscheiden([{"name": "A", "werte": {"x": 10}}, {"name": "B", "werte": {"x": 10}}])
    assert "knapp" in r["begruendung"].lower() or "gleichauf" in r["begruendung"].lower()


def test_eine_option_und_keine_option():
    r1 = B.entscheiden([{"name": "Nur das", "werte": {"x": 1}}])
    assert r1["empfehlung"] == "Nur das" and "nichts zu vergleichen" in r1["begruendung"].lower()
    assert B.entscheiden([])["empfehlung"] is None


# ------------------------------------------------------------------ Werkzeug
def test_werkzeug_registriert():
    assert build_registry(include_computer=False, include_agents=False).get("entscheidung") is not None


def test_werkzeug_mit_schema_listenform():
    # Schema-Form: werte als Liste aus {kriterium, wert}
    optionen = [
        {"name": "A", "werte": [{"kriterium": "preis", "wert": 1200}, {"kriterium": "akku", "wert": 10}]},
        {"name": "B", "werte": [{"kriterium": "preis", "wert": 900}, {"kriterium": "akku", "wert": 6}]},
    ]
    aus = EntscheidungTool().run(_ctx(), optionen=optionen,
                                 kriterien=[{"name": "preis", "gewicht": 3, "niedrig_besser": True},
                                            {"name": "akku", "gewicht": 1}])
    assert "← Vorschlag" in aus and "/100" in aus
    assert aus.find("- B:") < aus.find("- A:")     # B (guenstiger, Preis stark) steht oben


def test_werkzeug_leer():
    assert "Keine Optionen" in EntscheidungTool().run(_ctx(), optionen=[])
