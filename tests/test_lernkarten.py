"""Lehrer-Kern (assistant/lernkarten.py) + Werkzeug 'lernkarten': Leitner-Quiz, lokal/testbar."""
from __future__ import annotations

from datetime import date, timedelta

from assistant import lernkarten as L
from assistant.tools import build_registry
from assistant.tools.base import ToolContext
from assistant.tools.lernkarten_tool import LernkartenTool


class _Ja:
    def __init__(self):
        self.gefragt = 0

    def require(self, *a, **k):
        self.gefragt += 1


def _ctx(root, perms=None):
    return ToolContext(permissions=perms, extra={"app_root": root})


KARTEN = [{"frage": "Hauptstadt Frankreich?", "antwort": "Paris"},
          {"frage": "2+2?", "antwort": "4"}]


# ------------------------------------------------------------------ Kern
def test_anlegen_und_liste(tmp_path):
    r = L.stapel_anlegen(tmp_path, "Allgemein", KARTEN)
    assert r["ok"] and r["karten_gesamt"] == 2 and r["neu"] == 2
    liste = L.stapel_liste(tmp_path)
    assert len(liste) == 1 and liste[0]["gesamt"] == 2 and liste[0]["faellig"] == 2


def test_anlegen_ergaenzt_bestehenden(tmp_path):
    L.stapel_anlegen(tmp_path, "Allgemein", KARTEN)
    r = L.stapel_anlegen(tmp_path, "Allgemein", [{"frage": "Himmelsfarbe?", "antwort": "blau"}])
    assert r["karten_gesamt"] == 3 and r["neu"] == 1


def test_anlegen_ohne_gueltige_karten(tmp_path):
    assert L.stapel_anlegen(tmp_path, "X", [{"frage": "nur frage"}])["ok"] is False
    assert L.stapel_anlegen(tmp_path, "", KARTEN)["ok"] is False


def test_richtig_plant_wiederholung(tmp_path):
    L.stapel_anlegen(tmp_path, "Allgemein", KARTEN)
    k = L.naechste_karte(tmp_path, "allgemein")
    assert k is not None and k["box"] == 1
    r = L.antwort_werten(tmp_path, "allgemein", k["nr"], True)
    assert r["ok"] and r["box"] == 2
    assert r["naechste_faellig"] == (date.today() + timedelta(days=1)).isoformat()


def test_falsch_setzt_auf_box1(tmp_path):
    L.stapel_anlegen(tmp_path, "Allgemein", KARTEN)
    k = L.naechste_karte(tmp_path, "allgemein")
    L.antwort_werten(tmp_path, "allgemein", k["nr"], True)        # Box 2
    r = L.antwort_werten(tmp_path, "allgemein", k["nr"], False)   # zurueck auf 1
    assert r["box"] == 1 and r["naechste_faellig"] == date.today().isoformat()


def test_nicht_faellige_karte_kommt_erst_spaeter(tmp_path, monkeypatch):
    L.stapel_anlegen(tmp_path, "Allgemein", [{"frage": "f", "antwort": "a"}])
    k = L.naechste_karte(tmp_path, "allgemein")
    L.antwort_werten(tmp_path, "allgemein", k["nr"], True)        # morgen faellig
    assert L.naechste_karte(tmp_path, "allgemein") is None        # heute nichts mehr
    monkeypatch.setattr(L, "_heute", lambda: date.today() + timedelta(days=2))
    assert L.naechste_karte(tmp_path, "allgemein") is not None    # spaeter wieder


def test_stand_und_loeschen(tmp_path):
    L.stapel_anlegen(tmp_path, "Allgemein", KARTEN)
    s = L.stand(tmp_path, "allgemein")
    assert s["ok"] and s["gesamt"] == 2 and s["boxen"][1] == 2
    assert L.stapel_loeschen(tmp_path, "allgemein")["ok"]
    assert L.stapel_liste(tmp_path) == []


# ------------------------------------------------------------------ Werkzeug
def test_werkzeug_registriert():
    assert build_registry(include_computer=False, include_agents=False).get("lernkarten") is not None


def test_werkzeug_ablauf(tmp_path):
    t = LernkartenTool()
    assert "bereit" in t.run(_ctx(tmp_path), "anlegen", name="Bio", karten=KARTEN)
    ab = t.run(_ctx(tmp_path), "abfragen", stapel="bio")
    assert "Frage:" in ab and "Loesung:" in ab and "Nr 1" in ab
    assert "verbucht" in t.run(_ctx(tmp_path), "antwort", stapel="bio", nr=1, richtig=True)
    assert "Karten" in t.run(_ctx(tmp_path), "stand", stapel="bio")
    assert "Bio" in t.run(_ctx(tmp_path), "stapel")


def test_werkzeug_loeschen_fragt_nach(tmp_path):
    t = LernkartenTool()
    t.run(_ctx(tmp_path), "anlegen", name="Weg", karten=KARTEN)
    perms = _Ja()
    out = t.run(_ctx(tmp_path, perms), "loeschen", stapel="weg")
    assert perms.gefragt == 1 and "geloescht" in out
