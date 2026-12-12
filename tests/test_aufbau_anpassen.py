"""Aufbau & Chat anpassen (Owner 12.12.2026: "weiter machen, dass man alles customisieren kann").

Seitenleiste rechts/breiter/schmaler, Chat-Breite, schlichte Antworten, eigene Nachrichten links, Gesicht neben
Antworten aus, Animationen aus. Nur feste Werte - nie freies CSS. Kein Test geht ins Netz.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from assistant import aussehen, design
from assistant.tools.aussehen import AppAnpassenTool

STATIC = Path(__file__).resolve().parents[1] / "assistant" / "app" / "static"


def test_jede_aufbau_einstellung_hat_feste_werte():
    for key in aussehen.AUFBAU_KEYS:
        assert key in aussehen.CHOICES
        for wert in aussehen.CHOICES[key]:
            assert aussehen.validate({key: wert}) == {key: wert}
        with pytest.raises(ValueError):
            aussehen.validate({key: "x}body{display:none"})


def test_standard_erzeugt_kein_css(tmp_path):
    aussehen.save(tmp_path, {"seitenleiste": "links", "leistenbreite": "normal", "chatbreite": "normal",
                             "nachrichten": "blasen", "meine_seite": "rechts", "antwort_gesicht": "zeigen",
                             "animationen": "an"})
    assert aussehen._aufbau_css(aussehen.load(tmp_path)) == ""


def test_seitenleiste_rechts_nur_in_breiten_fenstern(tmp_path):
    aussehen.save(tmp_path, {"seitenleiste": "rechts"})
    css = aussehen.generated_css(tmp_path)
    assert "@media (min-width:801px)" in css and "direction:rtl" in css
    assert ".app>*{direction:ltr}" in css          # Inhalt liest weiter normal von links nach rechts
    assert 'not([data-stil="einfach"])' in css      # im Stil "einfach" ist die Leiste ein Ausklapp-Menue


def test_breiten_und_chat_regeln(tmp_path):
    aussehen.save(tmp_path, {"leistenbreite": "breit", "chatbreite": "voll", "nachrichten": "schlicht",
                             "meine_seite": "links", "antwort_gesicht": "aus", "animationen": "aus"})
    css = aussehen.generated_css(tmp_path)
    assert "--sidebar-w:340px !important" in css
    assert "--col-w:none !important" in css          # Stile setzen --col-w spezifischer -> !important noetig
    assert ".msg.ai .bubble{background:transparent !important" in css
    assert ".msg.user{justify-content:flex-start !important}" in css
    assert ".msg.ai .avatar{display:none !important}" in css
    assert "animation-duration:.01ms" in css and ".spinner{animation:spin" in css


def test_aufbau_kommt_zuletzt_und_gewinnt(tmp_path):
    aussehen.save(tmp_path, {"blase_nova": "#223344", "nachrichten": "schlicht"})
    css = aussehen.generated_css(tmp_path)
    assert css.index("background:#223344") < css.index("background:transparent")


def test_kaputte_werte_in_der_datei_werden_ignoriert(tmp_path):
    ordner = tmp_path / "config"
    ordner.mkdir()
    (ordner / aussehen.JSON_FILE).write_text(json.dumps({"chatbreite": "9999px;}*{x", "seitenleiste": 5}),
                                             encoding="utf-8")
    assert aussehen._aufbau_css(aussehen.load(tmp_path)) == ""


def test_geteiltes_design_traegt_den_aufbau_mit(tmp_path):
    erg = design.pruefen({"name": "Breit", "chatbreite": "breit", "seitenleiste": "rechts",
                          "farben": {"bg": "#101217", "text": "#e9ebf0"}})
    assert erg["ok"], erg
    assert erg["design"]["chatbreite"] == "breit" and erg["design"]["seitenleiste"] == "rechts"
    falsch = design.pruefen({"name": "X", "chatbreite": "riesig"})
    assert not falsch["ok"]


def test_reines_farbthema_laesst_den_aufbau_stehen(tmp_path):
    aussehen.save(tmp_path, {"seitenleiste": "rechts", "nachrichten": "schlicht"})
    design.anwenden(tmp_path, {"name": "Nur Farben", "farben": {"bg": "#101217", "text": "#e9ebf0"}})
    data = aussehen.load(tmp_path)
    assert data["seitenleiste"] == "rechts" and data["nachrichten"] == "schlicht"


def test_nova_kann_den_aufbau_per_werkzeug_setzen():
    props = AppAnpassenTool.input_schema["properties"]
    for key in aussehen.AUFBAU_KEYS:
        assert props[key]["enum"] == list(aussehen.CHOICES[key])
        assert key in AppAnpassenTool.description


@pytest.fixture
def ctl(tmp_path):
    from assistant.app.controller import AppController
    from assistant.config import load_config
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    ereignisse = []
    c = AppController(cfg, ereignisse.append)
    c.ereignisse = ereignisse
    return c


def test_design_seite_speichert_und_setzt_zurueck(ctl):
    root = ctl.config.project_root
    assert ctl.design_aktion({"aktion": "setzen", "chatbreite": "breit", "animationen": "aus"})["ok"]
    assert aussehen.load(root)["chatbreite"] == "breit"
    assert ctl.design_aktion({"aktion": "setzen", "chatbreite": ""})["ok"]   # "" = Standard
    assert "chatbreite" not in aussehen.load(root)
    assert not ctl.design_aktion({"aktion": "setzen", "seitenleiste": "oben"})["ok"]


def test_oberflaeche_hat_aufbau_bereich():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "sektion(body, 'Aufbau & Chat')" in js
    for key in aussehen.AUFBAU_KEYS:
        assert f"'{key}'" in js
