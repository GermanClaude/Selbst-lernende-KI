"""Auftrag 14 - Werkzeuge als ganze Seiten + Mitschnitt-Seite (gespeicherte Transkripte)."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "assistant" / "app" / "static"
AUFTRAG_14 = {"werkstatt", "zugaenge", "waechter", "proben", "musik", "mitschnitt", "einstellungen", "aktivitaet"}


def _js() -> str:
    return (STATIC / "app.js").read_text(encoding="utf-8")


def _modi_namen(js: str) -> set[str]:
    start = js.index("    const MODI = {")
    ende = js.index("\n    };", start)
    return set(re.findall(r"^      (\w+): \{ icon:", js[start:ende], re.M))


def test_seiten_standard_deckt_auftrag_14_und_gibt_es_wirklich():
    js = _js()
    m = re.search(r"const SEITEN_STANDARD = new Set\(\[(.*?)\]\);", js, re.S)
    assert m, "SEITEN_STANDARD fehlt"
    seiten = set(re.findall(r"'(\w+)'", m.group(1)))
    assert AUFTRAG_14 <= seiten
    assert seiten <= _modi_namen(js), "jede Seite muss ein echtes Werkzeug sein"


def test_kopf_hat_umschalter_und_zurueck():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    for ident in ('id="wz-ansicht"', 'id="wz-zurueck"', 'id="wz-neu"', 'id="wz-close"'):
        assert ident in html
    js = _js()
    assert "byId('wz-ansicht').addEventListener" in js and "byId('wz-zurueck').addEventListener" in js
    # Senden aus einer ganzen Seite rueckt sie neben den Chat, eine fertige Antwort zaehlt am Zurueck-Knopf
    send = js[js.index("  async function send(text, fromInput, interrupt) {"):][:1500]
    assert "Werkzeug.nebenChat();" in send
    assert "Werkzeug.neueAntwort();" in js
    css = (STATIC / "app.css").read_text(encoding="utf-8")
    assert ".app.wz-seite .main { display: none; }" in css


# ------------------------------------------------------------------ Mitschnitt-Seite (Controller)
@pytest.fixture
def ctl(tmp_path):
    from assistant.app.controller import AppController
    from assistant.config import load_config
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    c = AppController(cfg, [].append)
    c.gezeigt = []
    c._datei_zeigen = c.gezeigt.append        # kein echtes Explorer-Fenster
    return c


def test_mitschnitte_liste_und_lesen(ctl):
    ordner = ctl._mitschnitt_ordner()
    assert ctl.mitschnitte_liste() == {"ok": True, "ordner": str(ordner), "dateien": []}
    ordner.mkdir(parents=True)
    (ordner / "mitschnitt_2026-12-01_10-00-00.md").write_text("# alt\nHallo", encoding="utf-8")
    neu = ordner / "mitschnitt_2026-12-10_09-30-00.md"
    neu.write_text("# Mitschnitt\n[00:00] Sprecher 1: Guten Morgen", encoding="utf-8")
    (ordner / "notizen.txt").write_text("gehoert nicht dazu", encoding="utf-8")
    import os
    import time
    os.utime(ordner / "mitschnitt_2026-12-01_10-00-00.md", (time.time() - 9000, time.time() - 9000))
    liste = ctl.mitschnitte_liste()["dateien"]
    assert [d["name"] for d in liste] == [neu.name, "mitschnitt_2026-12-01_10-00-00.md"]
    r = ctl.mitschnitte_aktion({"aktion": "lesen", "name": neu.name})
    assert r["ok"] and "Guten Morgen" in r["text"] and not r["gekuerzt"]


@pytest.mark.parametrize("name", ["../geheim.md", "mitschnitt_x.md/../a", "notizen.txt", "mitschnitt_gibtsnicht.md",
                                  "C:\\Windows\\win.ini", ""])
def test_mitschnitt_lesen_nur_eigene_dateien(ctl, name):
    ctl._mitschnitt_ordner().mkdir(parents=True)
    (ctl._mitschnitt_ordner() / "notizen.txt").write_text("x", encoding="utf-8")
    r = ctl.mitschnitte_aktion({"aktion": "lesen", "name": name})
    assert not r["ok"] and "gibt es nicht" in r["error"]


def test_mitschnitt_ordner_nur_per_klick(ctl):
    r = ctl.mitschnitte_aktion({"aktion": "ordner"})
    assert r["ok"] and ctl.gezeigt == [ctl._mitschnitt_ordner()] and ctl._mitschnitt_ordner().is_dir()
    assert not ctl.mitschnitte_aktion({"aktion": "loeschen", "name": "x"})["ok"]
