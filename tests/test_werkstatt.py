"""KI-Werkstatt (Roadmap CY): gemeinsamer Chatraum Nova <-> externe KI-App, Mensch moderiert.
Sicherheit: externe KI = Daten, keine Befehle; Raum standardmaessig AUS; Scope 'chat' noetig."""
import types

from assistant import externzugang, werkstatt
from assistant.app.controller import AppController
from assistant.config import load_config


def _ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda *_: None)


# -- Modul -----------------------------------------------------------------------
def test_raum_standardmaessig_aus_und_persistiert(tmp_path):
    assert werkstatt.an_ist(tmp_path) is False
    werkstatt.anschalten(tmp_path, True)
    assert werkstatt.an_ist(tmp_path) is True
    m = werkstatt.hinzufuegen(tmp_path, "Du", "du", "Hallo zusammen")
    assert m and m["rolle"] == "du" and m["text"] == "Hallo zusammen"
    z = werkstatt.zustand(tmp_path)
    assert z["an"] is True and len(z["nachrichten"]) == 1
    werkstatt.leeren(tmp_path)
    assert werkstatt.zustand(tmp_path)["nachrichten"] == []


def test_leere_und_lange_nachricht(tmp_path):
    assert werkstatt.hinzufuegen(tmp_path, "x", "du", "   ") == {}        # leer -> nichts
    m = werkstatt.hinzufuegen(tmp_path, "x", "quatschrolle", "a" * 9000)  # Rolle gesaeubert, Text gekuerzt
    assert m["rolle"] == "extern" and len(m["text"]) == werkstatt.MAX_TEXT


def test_seit_filtert(tmp_path):
    werkstatt.hinzufuegen(tmp_path, "a", "extern", "eins")
    grenze = werkstatt.zustand(tmp_path)["nachrichten"][-1]["zeit"]
    import time as _t
    _t.sleep(1.1)
    werkstatt.hinzufuegen(tmp_path, "a", "extern", "zwei")
    neu = werkstatt.seit(tmp_path, grenze)
    assert [m["text"] for m in neu] == ["zwei"]


# -- Externe App (Scope 'chat', Raum muss AN sein) --------------------------------
def test_extern_chat_gating(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    monkeypatch.setattr(ctl, "_werkstatt_nova_antwort", lambda: None)   # keine Nova-Antwort/kein Netz im Test
    root = ctl.config.project_root
    # falscher/kein Schluessel
    assert ctl.extern_chat("", "hi")["ok"] is False
    assert ctl.extern_chat("nova_ext_falsch", "hi")["ok"] is False
    # Schluessel ohne 'chat'-Scope
    nur_fragen = externzugang.erzeugen(root, "FragerApp", "fragen")["token"]
    r = ctl.extern_chat(nur_fragen, "hi")
    assert r["ok"] is False and "chat" in r["error"]
    # Schluessel mit 'chat', aber Raum ist AUS
    chat_key = externzugang.erzeugen(root, "ChatApp", "chat")["token"]
    r = ctl.extern_chat(chat_key, "hi")
    assert r["ok"] is False and "aus" in r["error"].lower()
    # Raum an -> geht
    werkstatt.anschalten(root, True)
    r = ctl.extern_chat(chat_key, "Hallo Nova")
    assert r["ok"] and r["nachricht"]["rolle"] == "extern" and r["nachricht"]["von"] == "ChatApp"


def test_extern_chat_lesen(tmp_path):
    ctl = _ctl(tmp_path)
    root = ctl.config.project_root
    key = externzugang.erzeugen(root, "App", "chat")["token"]
    werkstatt.anschalten(root, True)
    werkstatt.hinzufuegen(root, "Nova", "nova", "Willkommen")
    r = ctl.extern_chat_lesen(key, 0)
    assert r["ok"] and r["an"] is True and any(m["text"] == "Willkommen" for m in r["nachrichten"])
    # ohne gueltigen Schluessel: nichts
    assert ctl.extern_chat_lesen("", 0)["ok"] is False


# -- UI-Aktionen -----------------------------------------------------------------
def test_werkstatt_aktion(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    monkeypatch.setattr(ctl, "_werkstatt_nova_antwort", lambda: None)
    assert ctl.werkstatt_aktion({"aktion": "an"})["an"] is True
    r = ctl.werkstatt_aktion({"aktion": "senden", "text": "Lass uns ueber X reden"})
    assert any(m["rolle"] == "du" for m in r["nachrichten"])
    assert ctl.werkstatt_aktion({"aktion": "leeren"})["nachrichten"] == []
    assert ctl.werkstatt_aktion({"aktion": "aus"})["an"] is False


# -- Nova-Antwort: Sicherheit + Schleifen-Schutz ----------------------------------
def test_nova_antwortet(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    root = ctl.config.project_root
    werkstatt.anschalten(root, True)
    werkstatt.hinzufuegen(root, "ChatApp", "extern", "Hallo Nova, Thema?")
    ctl.brain.provider = types.SimpleNamespace(ask_once=lambda *a, **k: "Hi, gern! Worum soll es gehen?")
    ctl._werkstatt_denken()
    msgs = werkstatt.zustand(root)["nachrichten"]
    assert msgs[-1]["rolle"] == "nova" and "Worum" in msgs[-1]["text"]


def test_schleifen_schutz(tmp_path):
    ctl = _ctl(tmp_path)
    root = ctl.config.project_root
    werkstatt.anschalten(root, True)
    for _ in range(ctl._WERKSTATT_MAX_NOVA_FOLGE):
        werkstatt.hinzufuegen(root, "Nova", "nova", "weiter")
    werkstatt.hinzufuegen(root, "ChatApp", "extern", "und?")   # letzte ist extern -> denken laeuft

    def boom(*a, **k):
        raise AssertionError("ask_once darf bei zu vielen Nova-Antworten am Stueck NICHT aufgerufen werden")

    ctl.brain.provider = types.SimpleNamespace(ask_once=boom)
    ctl._werkstatt_denken()
    msgs = werkstatt.zustand(root)["nachrichten"]
    assert msgs[-1]["rolle"] == "nova" and "Pause" in msgs[-1]["text"]


# -- Geteilte Werkzeuge (Zugangsliste) -------------------------------------------
def test_zugaenge_liste_und_widerruf(tmp_path):
    ctl = _ctl(tmp_path)
    root = ctl.config.project_root
    externzugang.erzeugen(root, "opencode", "chat")
    externzugang.erzeugen(root, "FreeBuf", "fragen")
    z = ctl.zugaenge_zustand()
    assert z["ok"] and {e["name"] for e in z["zugaenge"]} == {"opencode", "FreeBuf"}
    r = ctl.zugaenge_aktion({"aktion": "widerrufen", "name": "FreeBuf"})
    assert r["ok"] and r["widerrufen"] == 1
    assert {e["name"] for e in r["zugaenge"]} == {"opencode"}
