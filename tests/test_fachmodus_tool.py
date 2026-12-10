"""Werkzeug 'fachmodus': Rechenkern und Speicher der tiefen Themen-Modi wirklich aufrufbar.

Alles offline in einem Temp-Ordner - kein Netz, keine echten Nutzerdaten. Benutzt nur die vier Modi, die fest
im Register stehen (Fristenbuch, Kassenbuch, Rechnungsbuch, Tagesanker).
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from assistant import modi as MODI
from assistant import rollen as R
from assistant.tools import build_registry
from assistant.tools.base import ToolContext
from assistant.tools.fachmodus_tool import FachmodusTool, funktionen


class _Rechte:
    def __init__(self, erlaubt=True):
        self.erlaubt = erlaubt
        self.fragen = []

    def check(self, risk, beschreibung, zerstoerend=False):
        self.fragen.append(beschreibung)
        return SimpleNamespace(allowed=self.erlaubt, reason="Vom Nutzer abgelehnt.")


@pytest.fixture
def umgebung(tmp_path, monkeypatch):
    # Premium standardmaessig AUS: nur der aktive Modus darf benutzt werden.
    monkeypatch.setattr("assistant.tools.fachmodus_tool._themen_frei", lambda root: False)
    rechte = _Rechte()
    ctx = ToolContext(permissions=rechte, extra={"config": SimpleNamespace(project_root=tmp_path)})
    return SimpleNamespace(root=tmp_path, ctx=ctx, rechte=rechte, tool=FachmodusTool())


def _json_teil(antwort: str):
    return json.loads(antwort.split("\n", 1)[1])


def test_ohne_aktiven_modus_klarer_hinweis(umgebung):
    antwort = umgebung.tool.run(umgebung.ctx, aktion="uebersicht")
    assert antwort.startswith("Nicht ausgefuehrt")
    assert "kassenbuch" in antwort


def test_uebersicht_zeigt_funktionen_mit_parametern(umgebung):
    R.setzen(umgebung.root, "kassenbuch")
    antwort = umgebung.tool.run(umgebung.ctx, aktion="uebersicht")
    assert "[aktiv]" in antwort
    assert "restbudget_woche(budget, ausgegeben, monat='', heute=None)" in antwort
    assert "Listen im Speicher: posten (0)" in antwort
    assert "Einstellungen: budgets" in antwort


def test_eintragen_und_rechnen_mit_feldern_eines_eintrags(umgebung):
    R.setzen(umgebung.root, "fristenbuch")
    t, ctx = umgebung.tool, umgebung.ctx
    antwort = t.run(ctx, aktion="eintragen", eintrag=json.dumps({"titel": "Stromrechnung", "start": "2026-12-01",
                                                                  "art": "zahlung"}))
    assert "Nr. 1" in antwort
    # frist_ende(start, art, ...) bekommt start/art aus dem gespeicherten Eintrag.
    ergebnis = t.run(ctx, aktion="rechnen", funktion="frist_ende", id=1)
    assert "start, art aus Eintrag Nr. 1" in ergebnis
    assert _json_teil(ergebnis) == "2026-12-15"
    # Der Modus selbst sieht den Eintrag (eigener Speicher, Kurzstand der App).
    assert MODI.bauen(umgebung.root, "fristenbuch").liste("posten")[0]["titel"] == "Stromrechnung"


def test_listen_parameter_kommen_aus_dem_speicher(umgebung):
    R.setzen(umgebung.root, "kassenbuch")
    t, ctx = umgebung.tool, umgebung.ctx
    for betrag, kat in (("-40,00", "Essen"), ("-12,50", "Essen"), ("2000", "Lohn")):
        t.run(ctx, aktion="eintragen", eintrag=json.dumps({"datum": "2026-12-03", "betrag": betrag, "kategorie": kat}))
    antwort = t.run(ctx, aktion="rechnen", funktion="ausgaben_summe")
    assert "posten = 3 gespeicherte Eintraege" in antwort
    assert _json_teil(antwort) == "52.50"


def test_einstellungen_werden_gespeichert_und_eingesetzt(umgebung):
    R.setzen(umgebung.root, "kassenbuch")
    antwort = umgebung.tool.run(umgebung.ctx, aktion="einstellen", eintrag='{"Essen": 300}')
    assert '"Essen": 300' in antwort
    assert MODI.bauen(umgebung.root, "kassenbuch").laden()["budgets"] == {"Essen": 300}
    falsch = umgebung.tool.run(umgebung.ctx, aktion="einstellen", schluessel="geheim", eintrag='{"a": 1}')
    assert falsch.startswith("Nicht ausgefuehrt")


def test_ganzer_eintrag_fuer_einzel_parameter(umgebung):
    R.setzen(umgebung.root, "rechnungsbuch")
    t, ctx = umgebung.tool, umgebung.ctx
    t.run(ctx, aktion="eintragen", eintrag=json.dumps({"nummer": "R-7", "datum": "2026-11-01", "faellig": "2026-11-15",
                                                       "brutto": "119.00", "bezahlt": "19.00", "empfaenger": "Kunde"}))
    antwort = t.run(ctx, aktion="rechnen", funktion="offen", id=1)
    assert "rechnung = Eintrag Nr. 1" in antwort
    assert _json_teil(antwort) == "100.00"


def test_nur_oeffentliche_funktionen_des_modus(umgebung):
    R.setzen(umgebung.root, "kassenbuch")
    t, ctx = umgebung.tool, umgebung.ctx
    for name in ("_zahlenwert", "Modus", "Decimal", "laden", "sichern", "__import__"):
        assert t.run(ctx, aktion="rechnen", funktion=name).startswith("Nicht ausgefuehrt"), name
    for schluessel in MODI.schluessel():
        m = MODI.bauen(umgebung.root, schluessel)
        modul = type(m).__module__
        assert funktionen(m), schluessel
        assert all(f.__module__ == modul and not n.startswith("_") for n, f in funktionen(m).items())


def test_unbekannte_parameter_und_kaputtes_json(umgebung):
    R.setzen(umgebung.root, "kassenbuch")
    t, ctx = umgebung.tool, umgebung.ctx
    assert "kennt zz nicht" in t.run(ctx, aktion="rechnen", funktion="median", werte='{"zz": 1}')
    assert "kein gueltiges JSON" in t.run(ctx, aktion="rechnen", funktion="median", werte="{kaputt")
    assert "JSON-Objekt" in t.run(ctx, aktion="eintragen", eintrag="[1, 2]")


def test_anderer_modus_nur_mit_premium(umgebung, monkeypatch):
    R.setzen(umgebung.root, "fristenbuch")
    t, ctx = umgebung.tool, umgebung.ctx
    assert "Premium" in t.run(ctx, aktion="uebersicht", modus="kassenbuch")
    monkeypatch.setattr("assistant.tools.fachmodus_tool._themen_frei", lambda root: True)
    assert "Kassenbuch" in t.run(ctx, aktion="uebersicht", modus="kassenbuch")
    assert "keinen Rechenkern" in t.run(ctx, aktion="uebersicht", modus="gibtsnicht")


def test_aendern_und_entfernen_mit_rueckfrage(umgebung):
    R.setzen(umgebung.root, "kassenbuch")
    t, ctx = umgebung.tool, umgebung.ctx
    t.run(ctx, aktion="eintragen", eintrag='{"titel": "Urlaub", "betrag": "-900", "kategorie": "Reisen"}')
    assert "Geaendert" in t.run(ctx, aktion="aendern", id=1, eintrag='{"betrag": "-850", "id": 99}')
    eintrag = MODI.bauen(umgebung.root, "kassenbuch").liste("posten")[0]
    assert eintrag["betrag"] == "-850" and eintrag["id"] == 1          # id laesst sich nicht ueberschreiben
    umgebung.rechte.erlaubt = False
    assert t.run(ctx, aktion="entfernen", id=1).startswith("Nicht entfernt")
    assert MODI.bauen(umgebung.root, "kassenbuch").liste("posten")
    umgebung.rechte.erlaubt = True
    assert "Entfernt" in t.run(ctx, aktion="entfernen", id=1)
    assert umgebung.rechte.fragen and "Urlaub" in umgebung.rechte.fragen[-1]
    assert not MODI.bauen(umgebung.root, "kassenbuch").liste("posten")


def test_textausgabe_als_datei_ueber_datei_schreiben(umgebung):
    R.setzen(umgebung.root, "tagesanker")
    aufrufe = []

    class Schreiber:
        def run(self, ctx, pfad, inhalt):
            aufrufe.append((pfad, inhalt))
            return f"Erstellt: {pfad}"

    umgebung.ctx.extra["registry"] = SimpleNamespace(get=lambda name: Schreiber() if name == "datei_schreiben" else None)
    t, ctx = umgebung.tool, umgebung.ctx
    t.run(ctx, aktion="eintragen", eintrag='{"was": "Arzt", "von": "09:00", "bis": "10:00"}')
    antwort = t.run(ctx, aktion="rechnen", funktion="ics", werte='{"tag": "24.12.2026"}', speichern_als="tag.ics")
    assert "BEGIN:VCALENDAR" in antwort and "Erstellt: tag.ics" in antwort
    assert "20261224T0900" in antwort.replace("-", "")                # Stichtag aus Text wird ein echtes Datum
    assert aufrufe and aufrufe[0][0] == "tag.ics" and "Arzt" in aufrufe[0][1]


def test_werkzeug_ist_registriert_und_im_modus_handbuch(tmp_path):
    assert build_registry(include_computer=False, include_agents=False).get("fachmodus") is not None
    R.setzen(tmp_path, "fristenbuch")
    assert "Werkzeug 'fachmodus'" in R.prompt_block(tmp_path)
    ohne_kern = next((k for k in R.KATALOG if not MODI.hat_tiefe(k)), "")
    if ohne_kern:                                                     # Rolle ohne Rechenkern: kein Hinweis
        R.setzen(tmp_path, ohne_kern)
        assert "fachmodus" not in R.prompt_block(tmp_path)
