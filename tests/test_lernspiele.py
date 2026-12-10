"""Lernspiele (assistant/lernspiele.py) + Lernen-Reiter im Controller: Runden, Pruefen, Werten, Bestwerte."""
from __future__ import annotations

import random
from datetime import date, timedelta

import pytest

from assistant import lernkarten as L
from assistant import lernspiele as S

KARTEN = [{"frage": f"Frage {i}", "antwort": f"Antwort {i}"} for i in range(1, 11)]


@pytest.fixture
def heute(monkeypatch):
    tag = {"d": date(2026, 12, 10)}
    monkeypatch.setattr(L, "_heute", lambda: tag["d"])
    return tag


def _stapel(root, karten=None, name="Test"):
    r = L.stapel_anlegen(root, name, karten or KARTEN)
    assert r["ok"]
    return r["id"]


# ------------------------------------------------------------------ Antwort pruefen
@pytest.mark.parametrize("eingabe, antwort", [
    ("paris", "Paris"),
    ("  Paris! ", "Paris"),
    ("Maedchen", "Mädchen"),
    ("mädchen", "Maedchen"),
    ("Hund", "der Hund"),
    ("the dog", "dog"),
    ("Wagen", "Auto; Wagen"),
    ("Auto", "Auto / Wagen"),
    ("cafe", "Café"),
])
def test_pruefen_richtig(eingabe, antwort):
    r = S.pruefen(eingabe, antwort)
    assert r["richtig"] and not r["fast"]


def test_pruefen_tippfehler_zaehlt_mit_hinweis():
    r = S.pruefen("Pariss", "Paris")
    assert r["richtig"] and r["fast"] and "Paris" in r["hinweis"]
    assert S.pruefen("Photosyntese", "Photosynthese")["richtig"]


def test_pruefen_streng_bei_zahlen_kurzen_und_falschen():
    assert not S.pruefen("65", "56")["richtig"]
    assert not S.pruefen("1867", "1876")["richtig"]
    assert not S.pruefen("Ron", "Rom")["richtig"]           # kurze Antworten nur exakt
    assert not S.pruefen("Berlin", "Paris")["richtig"]
    leer = S.pruefen("   ", "Paris")
    assert not leer["richtig"] and leer["hinweis"]


# ------------------------------------------------------------------ Karten aus Text
def test_karten_aus_text_trenner_und_fehler():
    text = ("# Kommentar\nHauptstadt Frankreich | Paris\nthe dog\tder Hund\n7 x 8 = 56\n"
            "Rot :: red\nnur eine Zeile ohne Trenner\n\n")
    karten, fehler = S.karten_aus_text(text)
    assert [k["antwort"] for k in karten] == ["Paris", "der Hund", "56", "red"]
    assert fehler == ["nur eine Zeile ohne Trenner"]


def test_stapel_aus_text(tmp_path, heute):
    r = S.stapel_aus_text(tmp_path, "Vokabeln", "Hund | dog\nKatze | cat\nkaputt")
    assert r["ok"] and r["karten_gesamt"] == 2 and r["nicht_erkannt"] == ["kaputt"]
    assert not S.stapel_aus_text(tmp_path, "Leer", "nichts hier")["ok"]


# ------------------------------------------------------------------ Runden
def test_runde_karte_nur_faellige_und_nichts_faellig(tmp_path, heute):
    sid = _stapel(tmp_path)
    r = S.runde(tmp_path, sid, "karte", anzahl=4, rng=random.Random(1))
    assert r["ok"] and len(r["items"]) == 4 and r["bucht"]
    for nr in range(1, 11):                       # alle gewusst -> morgen faellig
        L.antwort_werten(tmp_path, sid, nr, True)
    leer = S.runde(tmp_path, sid, "karte")
    assert leer["ok"] and leer["items"] == [] and leer["nichts_faellig"]
    assert leer["naechste_faellig"] == (heute["d"] + timedelta(days=1)).isoformat()
    alle = S.runde(tmp_path, sid, "karte", alle=True)
    assert len(alle["items"]) == 10


def test_runde_faellige_zuerst(tmp_path, heute):
    sid = _stapel(tmp_path)
    for nr in range(1, 9):                        # 8 Karten weg (morgen faellig), 9 und 10 bleiben faellig
        L.antwort_werten(tmp_path, sid, nr, True)
    r = S.runde(tmp_path, sid, "tippen", anzahl=10, rng=random.Random(3))
    assert {it["nr"] for it in r["items"][:2]} == {9, 10}
    assert len(r["items"]) == 10


def test_runde_auswahl_optionen(tmp_path, heute):
    sid = _stapel(tmp_path)
    r = S.runde(tmp_path, sid, "auswahl", rng=random.Random(5))
    assert r["ok"] and len(r["items"]) == 10
    for it in r["items"]:
        assert len(it["optionen"]) == 4 and len(set(it["optionen"])) == 4
        assert it["optionen"][it["richtig_index"]] == it["antwort"]


def test_runde_auswahl_braucht_zwei_verschiedene_antworten(tmp_path, heute):
    sid = _stapel(tmp_path, [{"frage": "a", "antwort": "Ja"}, {"frage": "b", "antwort": "ja"}], name="Gleich")
    r = S.runde(tmp_path, sid, "auswahl")
    assert not r["ok"] and "2 Karten" in r["error"]


def test_runde_blitz_wiederholt_kurze_stapel(tmp_path, heute):
    sid = _stapel(tmp_path, KARTEN[:3], name="Kurz")
    r = S.runde(tmp_path, sid, "blitz", rng=random.Random(2))
    assert r["ok"] and len(r["items"]) == S._STANDARD_ANZAHL["blitz"] >= 100 and not r["bucht"]
    assert all(len(it["optionen"]) == 3 for it in r["items"])


def test_runde_paare(tmp_path, heute):
    sid = _stapel(tmp_path)
    r = S.runde(tmp_path, sid, "paare", anzahl=20, rng=random.Random(4))
    assert r["ok"] and r["paare"] == 8                       # hoechstens 8 Paare
    assert {f["nr"] for f in r["fragen"]} == {a["nr"] for a in r["antworten"]}
    texte = {k["nr"]: k for k in L._laden(tmp_path, sid)["karten"]}
    assert all(texte[a["nr"]]["antwort"] == a["text"] for a in r["antworten"])


def test_runde_fehler(tmp_path, heute):
    sid = _stapel(tmp_path)
    assert not S.runde(tmp_path, sid, "schach")["ok"]
    assert not S.runde(tmp_path, "gibtsnicht", "karte")["ok"]
    assert S.runde(tmp_path, sid, "karte", anzahl="quatsch")["ok"]


# ------------------------------------------------------------------ Werten
def test_werten_falsch_immer_richtig_nur_wenn_faellig(tmp_path, heute):
    sid = _stapel(tmp_path)
    r = S.werten(tmp_path, sid, 1, True)                     # faellig -> gebucht, Box 2
    assert r["gebucht"] and r["box"] == 2
    r2 = S.werten(tmp_path, sid, 1, True)                    # nicht mehr faellig -> nicht gebucht
    assert r2["ok"] and not r2["gebucht"] and r2["box"] == 2
    r3 = S.werten(tmp_path, sid, 1, False)                   # falsch -> immer zurueck in Box 1
    assert r3["gebucht"] and r3["box"] == 1
    assert not S.werten(tmp_path, sid, 99, True)["ok"]


# ------------------------------------------------------------------ Bestwerte
def test_bestwerte(tmp_path, heute):
    sid = _stapel(tmp_path)
    assert S.bestwert(tmp_path, sid, "paare", 30.04)["neu"]
    schlechter = S.bestwert(tmp_path, sid, "paare", 41)
    assert not schlechter["neu"] and schlechter["best"] == 30.0
    besser = S.bestwert(tmp_path, sid, "paare", 22.5)
    assert besser["neu"] and besser["vorher"] == 30.0
    assert S.bestwert(tmp_path, sid, "blitz", 12)["neu"]
    assert not S.bestwert(tmp_path, sid, "blitz", 9)["neu"]
    assert S.bestwert(tmp_path, sid, "blitz", 15)["best"] == 15
    assert not S.bestwert(tmp_path, sid, "karte", 3)["ok"]
    assert not S.bestwert(tmp_path, sid, "blitz", -1)["ok"]
    assert S.runde(tmp_path, sid, "paare")["bestwert"] == 22.5
    # Bestwerte gehen beim Ergaenzen des Stapels nicht verloren
    L.stapel_anlegen(tmp_path, "Test", [{"frage": "neu", "antwort": "Neu"}])
    assert S.runde(tmp_path, sid, "blitz")["bestwert"] == 15


# ------------------------------------------------------------------ Controller (Reiter)
def _ctl(tmp_path):
    from assistant.app.controller import AppController
    from assistant.config import load_config
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    events: list = []
    return AppController(cfg, events.append), events


def test_controller_lernen(tmp_path, heute):
    ctl, events = _ctl(tmp_path)
    z = ctl.lernen_zustand()
    assert z["ok"] and z["stapel"] == [] and [m["id"] for m in z["modi"]] == list(S.MODI)
    r = ctl.lernen_aktion({"aktion": "anlegen", "name": "Hauptstädte", "text": "Frankreich | Paris\nItalien | Rom"})
    assert r["ok"] and r["zustand"]["stapel"][0]["gesamt"] == 2
    assert {"type": "lernen"} in events
    sid = r["id"]
    runde = ctl.lernen_aktion({"aktion": "runde", "stapel": sid, "modus": "auswahl"})
    assert runde["ok"] and len(runde["items"]) == 2
    p = ctl.lernen_aktion({"aktion": "pruefen", "eingabe": "pariss", "antwort": "Paris"})
    assert p["richtig"] and p["fast"] and "ü" not in p["hinweis"]
    w = ctl.lernen_aktion({"aktion": "werten", "stapel": sid, "nr": 1, "richtig": True})
    assert w["gebucht"]
    assert not ctl.lernen_aktion({"aktion": "werten", "stapel": sid, "nr": "x"})["ok"]
    assert ctl.lernen_aktion({"aktion": "bestwert", "stapel": sid, "modus": "blitz", "wert": 7})["neu"]
    nein = ctl.lernen_aktion({"aktion": "loeschen", "stapel": sid})
    assert not nein["ok"] and "bestätigen" in nein["error"]
    assert L._laden(tmp_path, sid)
    ja = ctl.lernen_aktion({"aktion": "loeschen", "stapel": sid, "bestaetigt": True})
    assert ja["ok"] and ja["zustand"]["stapel"] == [] and not L._laden(tmp_path, sid)
    assert not ctl.lernen_aktion({"aktion": "quatsch"})["ok"]


def test_lernkarten_werkzeug_meldet_dem_reiter(tmp_path, heute):
    from assistant.tools.base import ToolContext
    from assistant.tools.lernkarten_tool import LernkartenTool
    gemeldet = []
    ctx = ToolContext(permissions=None, extra={"app_root": tmp_path, "lernen_geaendert": lambda: gemeldet.append(1)})
    r = LernkartenTool().run(ctx, aktion="anlegen", name="Bio", karten=[{"frage": "Zelle?", "antwort": "Baustein"}])
    assert "Bio" in r and gemeldet == [1]
