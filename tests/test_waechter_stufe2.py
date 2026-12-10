"""Waechter Stufe 2: neue Ausloeser (Programm braucht viel RAM, PC laeuft lange, neue Datei in einem Ordner,
Internet weg / wieder da). Weiter nur beobachten + melden. Alles offline: Systemwerte, Internet-Pruefung und
Prozessliste werden ersetzt; Ordner liegen in tmp_path."""
from pathlib import Path

import pytest

from assistant import waechter as W
from assistant.app.controller import AppController
from assistant.config import load_config

STATIC = Path(__file__).resolve().parents[1] / "assistant" / "app" / "static"


def _regel(typ, schwelle=0, wert=""):
    return {"id": typ, "typ": typ, "schwelle": schwelle, "wert": wert, "aktiv": True,
            "cooldown_min": 30, "letzte": 0}


@pytest.fixture
def heim(tmp_path, monkeypatch):
    h = tmp_path / "heim"
    (h / "Downloads").mkdir(parents=True)
    (h / "Desktop").mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: h))
    return h


def test_neue_typen_sind_bekannt():
    for typ in ("prozess_ram", "laufzeit", "datei_neu", "internet_weg", "internet_wieder"):
        assert typ in W.TYPEN
    info = {t["typ"]: t for t in W._typen_info()}
    assert info["datei_neu"]["richtung"] == "ordner"
    assert info["internet_weg"]["richtung"] == "ereignis"
    assert info["prozess_ram"]["einheit"] == "GB"


def test_prozess_ram_feuert_ueber_grenze():
    r = _regel("prozess_ram", 4)
    assert not W.feuert(r, {"prozess_ram": [("chrome.exe", 3.9)]})
    snap = {"prozess_ram": [("code.exe", 4.0), ("chrome.exe", 6.2), ("kaputt",)]}
    assert W.feuert(r, snap)
    text = W._regel_text(r, snap)
    assert text.index("chrome.exe 6,2 GB") < text.index("code.exe 4 GB")   # groesster zuerst
    assert "Grenze 4 GB" in text


def test_laufzeit():
    r = _regel("laufzeit", 72)
    assert not W.feuert(r, {"laufzeit_h": 10})
    assert not W.feuert(r, {})
    assert W.feuert(r, {"laufzeit_h": 80.4})
    assert "seit 80 Stunden" in W._regel_text(r, {"laufzeit_h": 80.4})


def test_internet_weg_nur_bei_klarem_nein():
    weg, wieder = _regel("internet_weg"), _regel("internet_wieder")
    assert W.feuert(weg, {"online": False})
    assert not W.feuert(weg, {"online": None})     # unbekannt -> kein Fehlalarm
    assert not W.feuert(weg, {"online": True})
    assert W.feuert(wieder, {"online": True, "online_wieder": True})
    assert not W.feuert(wieder, {"online": True, "online_wieder": False})


def test_ordner_pfad(heim):
    assert W.ordner_pfad("") == heim / "Downloads"
    assert W.ordner_pfad("Desktop") == heim / "Desktop"
    assert W.ordner_pfad("dokumente") == heim / "Documents"
    assert W.ordner_pfad("Downloads/Rechnungen") == heim / "Downloads" / "Rechnungen"
    absolut = heim / "irgendwo"
    assert W.ordner_pfad(f'"{absolut}"') == absolut
    assert W.ordner_schluessel("downloads") == W.ordner_schluessel("")


def test_neue_dateien_erst_merken_dann_melden(tmp_path):
    k = "ordner-a"
    assert W.neue_dateien(tmp_path, {k: ["alt.pdf"]}) == {}                       # erster Blick: nur merken
    assert W.neue_dateien(tmp_path, {k: ["alt.pdf", "film.mp4.crdownload"]}) == {}   # halb fertig zaehlt nicht
    assert W.neue_dateien(tmp_path, {k: ["alt.pdf", "film.mp4", "~$entwurf.docx"]}) == {k: ["film.mp4"]}
    assert W.neue_dateien(tmp_path, {k: ["alt.pdf", "film.mp4"]}) == {}            # schon gemeldet
    # Ordner ohne Regel fallen aus dem Gedaechtnis; beim naechsten Mal wieder nur merken
    W.neue_dateien(tmp_path, {})
    assert W.laden(tmp_path)["gesehen_ordner"] == {}
    assert W.neue_dateien(tmp_path, {k: ["alt.pdf", "neu.txt"]}) == {}


def test_ordner_vergessen(tmp_path):
    W.neue_dateien(tmp_path, {"x": ["a"]})
    W.ordner_vergessen(tmp_path)
    assert W.laden(tmp_path)["gesehen_ordner"] == {}


def test_datei_neu_text_und_feuern(heim):
    r = _regel("datei_neu", wert="Downloads")
    k = W.ordner_schluessel("Downloads")
    namen = [f"d{i}.pdf" for i in range(8)]
    assert not W.feuert(r, {"neue_dateien": {}})
    snap = {"neue_dateien": {k: namen}}
    assert W.feuert(r, snap)
    text = W._regel_text(r, snap)
    assert "(Downloads)" in text and "d0.pdf" in text and "und 2 weitere" in text


def test_hinzufuegen_kurze_pause_und_langer_pfad(tmp_path):
    lang = "C:/" + "x" * 200
    r = W.hinzufuegen(tmp_path, "datei_neu", wert=lang)
    assert r["cooldown_min"] == 1 and r["wert"] == lang
    assert W.hinzufuegen(tmp_path, "internet_wieder")["cooldown_min"] == 1
    assert W.hinzufuegen(tmp_path, "cpu", 90)["cooldown_min"] == W.STANDARD_COOLDOWN_MIN
    assert len(W.hinzufuegen(tmp_path, "prozess", wert="p" * 200)["wert"]) == 80


# -- Controller: Schnappschuss-Ergaenzung + Tick (alles ersetzt, kein echtes System) --------------------
def _ctl(tmp_path, events):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, events.append)


@pytest.fixture
def ctl(tmp_path, heim, monkeypatch):
    events = []
    c = _ctl(tmp_path / "nova", events)
    c._test_events = events
    from assistant import systemstatus
    monkeypatch.setattr(systemstatus, "messen", lambda: {"cpu": 5, "ram": 40, "akku": None, "am_netz": None,
                                                         "laufzeit_h": 3})
    monkeypatch.setattr(type(c), "_prozess_namen", staticmethod(lambda: {"explorer.exe"}))
    monkeypatch.setattr(type(c), "_prozess_ram", staticmethod(lambda: [("chrome.exe", 5.5)]))
    return c


def test_tick_meldet_neue_datei_und_ram(ctl, heim, monkeypatch):
    netz = []
    monkeypatch.setattr(type(ctl), "_internet_da", staticmethod(lambda: netz.append(1) or True))
    root = ctl.config.project_root
    (heim / "Downloads" / "alt.pdf").write_text("x")
    assert ctl.waechter_aktion({"aktion": "hinzufuegen", "typ": "datei_neu", "wert": "Downloads"})["ok"]
    assert ctl.waechter_aktion({"aktion": "hinzufuegen", "typ": "prozess_ram", "schwelle": 4})["ok"]
    ctl.waechter_aktion({"aktion": "an"})            # erster Tick: Ordner nur merken, RAM meldet
    karten = [e["text"] for e in ctl._test_events if e.get("type") == "notice"]
    assert any("chrome.exe 5,5 GB" in t for t in karten)
    assert not any("alt.pdf" in t for t in karten)
    (heim / "Downloads" / "rechnung.pdf").write_text("y")
    (heim / "Downloads" / "halb.zip.part").write_text("z")
    ctl._waechter_tick()
    karten = [e["text"] for e in ctl._test_events if e.get("type") == "notice"]
    assert any("rechnung.pdf" in t and "halb.zip" not in t for t in karten)
    assert netz == []                     # ohne Internet-Ausloeser wird nie eine Verbindung aufgebaut
    assert W.zustand(root)["alarme"]


def test_tick_internet_weg_und_wieder(ctl, monkeypatch):
    zustaende = iter([True, False, True])
    monkeypatch.setattr(type(ctl), "_internet_da", staticmethod(lambda: next(zustaende)))
    ctl.waechter_aktion({"aktion": "hinzufuegen", "typ": "internet_weg"})
    ctl.waechter_aktion({"aktion": "hinzufuegen", "typ": "internet_wieder"})
    ctl.waechter_aktion({"aktion": "an"})            # online: nichts
    ctl._waechter_tick()                             # weg
    ctl._waechter_tick()                             # wieder da
    karten = [e["text"] for e in ctl._test_events if e.get("type") == "notice"]
    assert sum("Internet weg" in t for t in karten) == 1
    assert sum("Internet wieder da" in t for t in karten) == 1
    assert karten.index(next(t for t in karten if "Internet weg" in t)) < \
        karten.index(next(t for t in karten if "wieder da" in t))


def test_unbekannter_ordner_wird_abgelehnt(ctl, heim):
    r = ctl.waechter_aktion({"aktion": "hinzufuegen", "typ": "datei_neu", "wert": str(heim / "gibtsnicht")})
    assert r["ok"] is False and "Ordner" in r["error"]
    assert not W.zustand(ctl.config.project_root)["regeln"]


def test_typ_namen_kommen_schoen_an(ctl):
    namen = {t["typ"]: t["name"] for t in ctl.waechter_zustand()["typen"]}
    assert namen["prozess"] == "Bestimmter Prozess läuft"
    assert namen["laufzeit"].startswith("PC läuft")


def test_panel_nutzt_richtung_statt_feste_typen():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    block = js.split("function renderWaechter(body)", 1)[1].split("function renderVirenscan", 1)[0]
    assert "richtungVon" in block and "r === 'ordner'" in block
    # Frueher bekam 'prozess_weg' ein Zahlenfeld und damit nie einen Prozess-Namen.
    assert "if (t === 'prozess')" not in block
