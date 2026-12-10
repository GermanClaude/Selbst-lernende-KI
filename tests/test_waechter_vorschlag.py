"""Waechter: der vorgeschlagene Schritt eines Ausloesers per Klick an Nova geben.

Der Tick fuehrt weiterhin NIE etwas aus. Neu ist nur, dass Karte, Verlauf und Alarm-Protokoll den Vorschlag
mitliefern - die App zeigt dazu einen Knopf, der ihn als normale Chat-Nachricht schickt (Rueckfragen wie
immer). Alles offline.
"""
from pathlib import Path

from assistant import waechter as W
from assistant.app.controller import AppController
from assistant.config import load_config

STATIC = Path(__file__).resolve().parents[1] / "assistant" / "app" / "static"


def _ctl(tmp_path, events):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, events.append)


def test_alarm_protokoll_merkt_den_vorschlag(tmp_path):
    W.gefeuert_merken(tmp_path, [], alarm_texte=["CPU hoch", "Akku voll"], alarm_aktionen=["schließ Chrome", ""])
    alarme = W.zustand(tmp_path)["alarme"]
    assert alarme[-2]["aktion"] == "schließ Chrome"
    assert "aktion" not in alarme[-1]
    # Ohne Aktionen bleibt alles wie vorher (alte Aufrufer).
    W.gefeuert_merken(tmp_path, [], alarm_texte=["nur Text"])
    assert "aktion" not in W.zustand(tmp_path)["alarme"][-1]


def test_tick_liefert_vorschlag_an_karte_und_verlauf_fuehrt_nichts_aus(tmp_path, monkeypatch):
    events = []
    ctl = _ctl(tmp_path, events)
    root = ctl.config.project_root
    W.an_setzen(root, True)
    W.hinzufuegen(root, "cpu", 90, aktion="schließ Chrome")
    monkeypatch.setattr(ctl, "_waechter_snapshot", lambda: {"cpu": 97, "neue_exe": []})
    gestartet = []
    monkeypatch.setattr(ctl, "submit", lambda *a, **k: gestartet.append(a))
    monkeypatch.setattr(ctl, "send", lambda *a, **k: gestartet.append(a))
    ctl._waechter_tick()
    karte = [e for e in events if e.get("type") == "notice"][-1]
    assert karte["level"] == "warn"
    assert karte["knopf"]["label"].startswith("An ") and karte["knopf"]["label"].endswith(" geben")
    assert karte["knopf"]["nachricht"].endswith('"schließ Chrome"')
    assert "Wächter" in karte["knopf"]["nachricht"]
    assert ctl.history[-1]["knopf"] == karte["knopf"]
    assert W.zustand(root)["alarme"][-1]["aktion"] == "schließ Chrome"
    assert gestartet == []          # nur vorgeschlagen - nichts ausgefuehrt


def test_hinweis_ohne_vorschlag_unveraendert(tmp_path):
    events = []
    ctl = _ctl(tmp_path, events)
    ctl._notice("Nur ein Hinweis", "info")
    karte = [e for e in events if e.get("type") == "notice"][-1]
    assert "knopf" not in karte and "knopf" not in ctl.history[-1]
    ctl._notice("Mit leerem Knopf", "info", knopf={"label": "X", "nachricht": "  "})
    assert "knopf" not in ctl.history[-1]


def test_app_zeigt_knopf_und_schickt_als_chat_nachricht():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "function karteKnopf(k)" in js
    assert "addCard(ev.level, String(ev.text || ''), karteKnopf(ev.knopf))" in js
    assert "addCard(m.level, text, karteKnopf(m.knopf))" in js
    assert "wch-a-geben" in js
    # Der Knopf geht ueber send() (normale Nachricht) - kein eigener Ausfuehr-Endpunkt.
    block = js.split("function karteKnopf(k)", 1)[1].split("function addCard", 1)[0]
    assert "send(" in block and "post(" not in block
