"""Fenster-Glas: echtes Windows-11-Glas (Mica/Acryl) fuers App-Fenster. Ohne echtes Fenster: DWM und das
pywebview-Formular sind nachgebaut."""
from __future__ import annotations

import ctypes
import sys
import types
from pathlib import Path

import pytest

from assistant import aussehen
from assistant.app import fensterglas

STATIC = Path(__file__).resolve().parents[1] / "assistant" / "app" / "static"


class _FalschesDwm:
    def __init__(self):
        self.rand = None
        self.attribute = {}

    def DwmExtendFrameIntoClientArea(self, hwnd, margins_ref):  # noqa: N802 - Windows-Name
        m = ctypes.cast(margins_ref, ctypes.POINTER(fensterglas._Margins)).contents
        self.rand = (m.links, m.rechts, m.oben, m.unten)
        return 0

    def DwmSetWindowAttribute(self, hwnd, attr, wert_ref, groesse):  # noqa: N802
        self.attribute[attr] = ctypes.cast(wert_ref, ctypes.POINTER(ctypes.c_int)).contents.value
        return 0


@pytest.fixture
def system_netz(monkeypatch):
    """pythonnet-Ersatz: System.Drawing.Color und System.Action."""
    farbe = types.SimpleNamespace(Transparent="TRANSPARENT", Black="SCHWARZ",
                                  FromArgb=lambda a, r, g, b: f"ARGB({a},{r},{g},{b})")
    system = types.ModuleType("System")
    system.Action = lambda f: f
    drawing = types.ModuleType("System.Drawing")
    drawing.Color = farbe
    system.Drawing = drawing
    monkeypatch.setitem(sys.modules, "System", system)
    monkeypatch.setitem(sys.modules, "System.Drawing", drawing)
    monkeypatch.setattr(fensterglas, "windows_build", lambda: 26100)


def _fenster():
    form = types.SimpleNamespace(webview=types.SimpleNamespace(DefaultBackgroundColor=None), BackColor=None,
                                 Handle=types.SimpleNamespace(ToInt64=lambda: 4242), InvokeRequired=True)
    form.Invoke = lambda aktion: aktion()
    return types.SimpleNamespace(native=form)


def test_unterstuetzt_erst_ab_windows_11_22h2():
    assert fensterglas.unterstuetzt(22621) and fensterglas.unterstuetzt(26300)
    assert not fensterglas.unterstuetzt(22000) and not fensterglas.unterstuetzt(19045)


def test_mica_acryl_aus_setzen_dwm_und_flaechen(system_netz):
    win = _fenster()
    dwm = _FalschesDwm()
    ok, text = fensterglas.anwenden(win, "mica", dunkel=True, dwm=dwm)
    assert ok and "Mica" in text
    assert dwm.rand == (-1, -1, -1, -1)
    assert dwm.attribute[fensterglas.DWMWA_SYSTEMBACKDROP_TYPE] == 2
    assert dwm.attribute[fensterglas.DWMWA_USE_IMMERSIVE_DARK_MODE] == 1
    assert win.native.webview.DefaultBackgroundColor == "TRANSPARENT" and win.native.BackColor == "SCHWARZ"
    ok, _ = fensterglas.anwenden(win, "acryl", dunkel=False, dwm=dwm)
    assert ok and dwm.attribute[fensterglas.DWMWA_SYSTEMBACKDROP_TYPE] == 3
    assert dwm.attribute[fensterglas.DWMWA_USE_IMMERSIVE_DARK_MODE] == 0
    ok, text = fensterglas.anwenden(win, "aus", grundfarbe="#f7f7f9", dwm=dwm)
    assert ok and "aus" in text
    assert dwm.rand == (0, 0, 0, 0) and dwm.attribute[fensterglas.DWMWA_SYSTEMBACKDROP_TYPE] == 0
    assert win.native.webview.DefaultBackgroundColor == "ARGB(255,247,247,249)"   # wieder deckend in der Seitenfarbe


def test_ohne_app_fenster_oder_altes_windows(system_netz, monkeypatch):
    ok, text = fensterglas.anwenden(types.SimpleNamespace(native=None), "mica")
    assert not ok and "App-Fenster" in text
    ok, text = fensterglas.anwenden(_fenster(), "regenbogen")
    assert not ok
    monkeypatch.setattr(fensterglas, "windows_build", lambda: 19045)
    ok, text = fensterglas.anwenden(_fenster(), "mica")
    assert not ok and "Windows 11" in text


def test_fehler_im_fenster_stoert_nie(system_netz):
    class _Kaputt(_FalschesDwm):
        def DwmSetWindowAttribute(self, *a):  # noqa: N802
            return -2147024809   # E_INVALIDARG

    ok, text = fensterglas.anwenden(_fenster(), "mica", dwm=_Kaputt())
    assert not ok and "ging gerade nicht" in text


# ------------------------------------------------------------------ Controller + Werkzeug
@pytest.fixture
def ctl(tmp_path, monkeypatch):
    from assistant.app.controller import AppController
    from assistant.config import load_config
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    c = AppController(cfg, [].append)
    aufrufe = []
    monkeypatch.setattr(fensterglas, "anwenden",
                        lambda win, art, dunkel=True, grundfarbe="#111318", dwm=None:
                        (aufrufe.append((art, dunkel, grundfarbe)) or True, f"ok {art}"))
    monkeypatch.setattr(fensterglas, "windows_build", lambda: 26100)
    c.aufrufe = aufrufe
    return c


def test_controller_setzen_speichert_und_wendet_an(ctl):
    assert ctl.fensterglas_zustand()["art"] == "aus"
    r = ctl.fensterglas_aktion({"aktion": "setzen", "art": "mica", "dunkel": True, "grund": "#111318"})
    assert r["ok"] and not r["aktiv"] and "App-Fenster" in r["meldung"]      # ohne Fenster: nur gespeichert
    assert aussehen.load(ctl.config.project_root)["fensterglas"] == "mica"
    ctl._window = object()
    r = ctl.fensterglas_aktion({"aktion": "sync", "dunkel": False, "grund": "kaputt"})
    assert r["aktiv"] and ctl.aufrufe[-1] == ("mica", False, "#111318")    # ungueltige Grundfarbe -> Standard
    r = ctl.fensterglas_aktion({"aktion": "setzen", "art": "aus", "grund": "#f7f7f9"})
    assert r["ok"] and not r["aktiv"] and ctl.aufrufe[-1][0] == "aus"
    assert "fensterglas" not in aussehen.load(ctl.config.project_root)
    anzahl = len(ctl.aufrufe)
    r = ctl.fensterglas_aktion({"aktion": "sync", "war_aktiv": False})     # nichts an, nichts zu tun
    assert r["ok"] and len(ctl.aufrufe) == anzahl
    assert not ctl.fensterglas_aktion({"aktion": "setzen", "art": "regenbogen"})["ok"]
    assert "fensterglas" in ctl.design_zustand()


def test_controller_altes_windows(ctl, monkeypatch):
    monkeypatch.setattr(fensterglas, "windows_build", lambda: 19045)
    r = ctl.fensterglas_aktion({"aktion": "setzen", "art": "acryl"})
    assert not r["ok"] and "Windows 11" in r["error"]


def test_werkzeug_kann_fensterglas_setzen(tmp_path):
    from assistant.tools.aussehen import AppAnpassenTool
    from tests.test_design import _ctx
    (tmp_path / "config").mkdir()
    AppAnpassenTool().run(_ctx(tmp_path), "setzen", fensterglas="acryl")
    assert aussehen.load(tmp_path)["fensterglas"] == "acryl"
    with pytest.raises(ValueError):
        aussehen.validate({"fensterglas": "regenbogen"})


def test_seite_wird_nur_mit_echtem_glas_durchsichtig():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "function imAppFenster() { return !!window.pywebview; }" in js
    assert "window.addEventListener('pywebviewready'" in js
    fall = js[js.index("      case 'appearance':"):][:300]
    assert "fensterGlas();" in fall
    # erst nach erfolgreichem Anwenden durchsichtig; 'aus' nimmt die Durchsichtigkeit zuerst weg
    funk = js[js.index("  async function fensterGlas(art) {"):][:700]
    assert funk.index("if (art === 'aus') glasAnzeigen('aus', false);") < funk.index("await post('/api/fensterglas'")
    assert "if (r && r.ok) glasAnzeigen(r.art, r.aktiv);" in funk
    css = (STATIC / "app.css").read_text(encoding="utf-8")
    assert ":root[data-fensterglas], :root[data-fensterglas] body { background: transparent !important; }" in css
