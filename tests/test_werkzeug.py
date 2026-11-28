"""Werkzeug-Seitenreiter: der Modi-Stand in state() und der Aufbau der Oberflaeche.

Die Modi (Automaton, Proben, KI-Rat, Musik, Mitschnitt) bekommen ein eigenes Panel neben
dem Chat. Der Server liefert ihren Stand unter state()["werkzeuge"]; die Oberflaeche zeigt
ihn an und treibt die bewaehrten Slash-Befehle.
"""
import re
from pathlib import Path

from assistant import kirat, musik, proben
from assistant.app.controller import AppController
from assistant.config import load_config

STATIC = Path(__file__).resolve().parent.parent / "assistant" / "app" / "static"
HTML = (STATIC / "index.html").read_text(encoding="utf-8")
APP_JS = (STATIC / "app.js").read_text(encoding="utf-8")
CSS = (STATIC / "app.css").read_text(encoding="utf-8")


def _ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda *_: None)


# ---------------------------------------------------------------------------
# Server: der Stand der Modi
# ---------------------------------------------------------------------------
def test_state_hat_werkzeuge(tmp_path):
    ctl = _ctl(tmp_path)
    try:
        w = ctl.state()["werkzeuge"]
    finally:
        ctl.shutdown()
    assert set(w) >= {"kirat", "musik", "proben", "mitschnitt"}
    assert w["kirat"] is False and w["musik"] is False and w["proben"] is None
    assert w["mitschnitt"]["laeuft"] is False


def test_state_spiegelt_aktive_modi(tmp_path):
    ctl = _ctl(tmp_path)
    root = ctl.config.project_root
    kirat.setzen(root, True)
    musik.setzen(root, True)
    proben.starten(root, "gehalt")
    try:
        w = ctl.state()["werkzeuge"]
    finally:
        ctl.shutdown()
    assert w["kirat"] is True and w["musik"] is True
    assert w["proben"]["key"] == "gehalt" and "Gehalt" in w["proben"]["titel"]


# ---------------------------------------------------------------------------
# Oberflaeche: das Panel und die Verdrahtung
# ---------------------------------------------------------------------------
def test_panel_steht_im_html():
    ids = set(re.findall(r'\bid="([^"]+)"', HTML))
    for i in ("werkzeug", "wz-body", "wz-title", "wz-sub", "wz-icon", "wz-close", "wz-scrim"):
        assert i in ids, i


def test_modi_knoepfe_oeffnen_den_seitenreiter():
    for modus in ("automaton", "proben", "kirat", "musik", "mitschnitt"):
        assert f'data-werkzeug="{modus}"' in HTML, modus
    # Der data-cmd-Klick leitet Modi an den Seitenreiter um statt in den Chat zu senden
    assert "if (b.dataset.werkzeug) { Werkzeug.toggle(b.dataset.werkzeug)" in APP_JS


def test_js_kennt_das_werkzeug_modul_und_den_stand():
    assert "const Werkzeug = (() => {" in APP_JS
    assert "state.werkzeuge" in APP_JS
    assert "Werkzeug.applyState()" in APP_JS       # offenes Panel folgt dem Server-Stand
    assert "app.classList.add('wz-auf')" in APP_JS  # eigene Spalte neben dem Chat


def test_css_legt_eine_eigene_spalte_an():
    assert "--wz-w:" in CSS
    assert ".app.wz-auf" in CSS
    assert "grid-template-columns: var(--sidebar-w) minmax(0, 1fr) var(--wz-w)" in CSS


def test_panel_schliesst_bei_neuem_gespraech_und_trennung():
    assert "Werkzeug.close(); if (!afkBlocksNew())" in APP_JS  # /neu
    onbye = APP_JS[APP_JS.index("function onBye()"):]
    onbye = onbye[:onbye.index("ttsStop();")]
    assert "Werkzeug.close();" in onbye
