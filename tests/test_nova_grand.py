"""Zweite Oberflaeche "Nova Grand": Umschalter, Anordnung, Fenster-Symbol, Desktop-Verknuepfung (nur auf Klick).
Nichts hier aendert ein echtes Fenster oder legt eine echte Verknuepfung an."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

STATIC = Path(__file__).resolve().parents[1] / "assistant" / "app" / "static"


def test_oberflaeche_ist_eingebaut_und_version_1_bleibt():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    css = (STATIC / "app.css").read_text(encoding="utf-8")
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert "const UI_KEY = 'nova-oberflaeche'" in js and "grandRahmen" in js and "function applyUi(" in js
    assert "['v1', 'Version 1 (alle Stile)'], ['grand', 'Nova Grand']" in js            # Wahl auf der Design-Seite
    assert 'id="sp-ui"' in html                                                          # und im Stil-Fenster
    assert ':root[data-ui="grand"]' in css and ".grand-rail" in css and ".grand-hud" in css
    assert "@media (max-width: 800px) { :root[data-ui=\"grand\"] .grand-rail { display: none !important; } }" in css
    assert (STATIC / "nova-grand.png").is_file() and (STATIC / "nova-grand.ico").is_file()


def _ctl(tmp_path):
    from assistant.app.controller import AppController
    from assistant.config import load_config

    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda ev: None)


def test_fenster_symbol_folgt_der_oberflaeche(tmp_path, monkeypatch):
    from assistant import oberflaeche_icon as OI

    ctl = _ctl(tmp_path)
    try:
        assert ctl.oberflaeche_aktion({"ui": "grand"}) == {"ok": True, "ui": "grand", "symbol": False}   # kein Fenster
        aufrufe = []
        monkeypatch.setattr(OI, "fenster_icon_setzen", lambda titel, ico, **k: aufrufe.append(("grand", titel, ico)) or True)
        monkeypatch.setattr(OI, "fenster_icon_zuruecksetzen", lambda titel, exe, **k: aufrufe.append(("v1", titel)) or True)
        monkeypatch.setattr(sys, "platform", "win32")
        ctl._window = SimpleNamespace(title="Nova")
        assert ctl.oberflaeche_aktion({"ui": "grand"})["symbol"] is True
        assert ctl.oberflaeche_aktion({"ui": "v1"})["symbol"] is True
        assert aufrufe[0][0] == "grand" and aufrufe[0][2].endswith("nova-grand.ico") and aufrufe[1] == ("v1", "Nova")
    finally:
        ctl.shutdown()


def test_desktop_symbol_nur_in_der_installierten_app(tmp_path, monkeypatch):
    from assistant import oberflaeche_icon as OI

    ctl = _ctl(tmp_path)
    try:
        assert not ctl.oberflaeche_aktion({"aktion": "verknuepfung"})["ok"]           # Quellcode-Lauf: nein
        angelegt = []
        monkeypatch.setattr(sys, "frozen", True, raising=False)
        monkeypatch.setattr(sys, "platform", "win32")
        import assistant.ordnerinstallation as O

        monkeypatch.setattr(O, "starter_exe", lambda: tmp_path / "KI-App.exe")
        monkeypatch.setattr(OI, "desktop_verknuepfung", lambda ziel, ico, **k: angelegt.append((ziel, ico)) or {"ok": True})
        assert ctl.oberflaeche_aktion({"aktion": "verknuepfung"})["ok"]
        ziel, ico = angelegt[0]
        assert ziel.endswith("KI-App.exe") and Path(ico) == tmp_path / "data" / "nova-grand.ico" and Path(ico).is_file()
    finally:
        ctl.shutdown()


def test_ladebildschirm_beim_wechseln_und_grand_anpassbar():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    css = (STATIC / "app.css").read_text(encoding="utf-8")
    # Ladebildschirm: sammelt die Anfragen der neuen Seite, zeigt sich nur wenn noetig, abschaltbar
    assert "const KEY = 'nova-wechsel-lader';" in js and "function anfrageMerken(p)" in js
    assert "function post(path, body) { return anfrageMerken(postRoh(path, body)); }" in js
    assert "wechselLader.zeigen(name, m.titel, gesammelt, panel)" in js
    assert "[['an', 'Lustige Szenen'], ['schlicht', 'Schlicht'], ['aus', 'Aus']]" in js
    assert ".wl-lader {" in css and "@media (prefers-reduced-motion: reduce)" in css
    for art in ("werbung", "scan", "gehirne", "musik", "post", "telefon", "werkstatt", "lernen", "netz", "rakete"):
        assert f".wl-{art} " in css, art
    # Grand anpassen: Knoepfe + Status-Spalte, Menue bleibt immer, Aufbau zuruecksetzbar
    assert "const GRAND_KEY = 'nova-grand-anpassung';" in js and "if (!out.leiste.includes('menu')) out.leiste.unshift('menu');" in js
    assert "'Grand-Aufbau zur\u00fccksetzen'" in js and ".app.gr-ohne-hud" in css
    # Schwebende Fenster in Grand sind dicht (vorher schien der Chat durch)
    assert ':root[data-ui="grand"] :is(.dialog, .setup, .stil-pop' in css


def test_fensterleiste_folgt_der_app_farbe(tmp_path, monkeypatch):
    from assistant import oberflaeche_icon as OI

    ctl = _ctl(tmp_path)
    try:
        assert ctl.oberflaeche_aktion({"leiste": "#111318"}) == {"ok": True, "leiste": False}     # kein Fenster
        aufrufe = []
        monkeypatch.setattr(OI, "fensterleiste_faerben", lambda titel, bg, text=None, dunkel=True, **k:
                            aufrufe.append((titel, bg, text, dunkel)) or True)
        monkeypatch.setattr(sys, "platform", "win32")
        ctl._window = SimpleNamespace(title="Nova")
        assert ctl.oberflaeche_aktion({"leiste": "#070c14", "text": "#6c8294", "dunkel": True})["leiste"] is True
        assert aufrufe == [("Nova", "#070c14", "#6c8294", True)]
    finally:
        ctl.shutdown()
    assert OI._farbref("#112233") == 0x332211 and OI._farbref("kaputt") is None
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "post('/api/oberflaeche', { leiste: bg, text, dunkel });" in js


def test_fensterleiste_faerben_mit_attrappen():
    from assistant import oberflaeche_icon as OI

    gesetzt = []

    class U32:
        def FindWindowW(self, k, t):
            return 7 if t == "Nova" else 0

    class Dwm:
        def DwmSetWindowAttribute(self, hwnd, attr, zeiger, groesse):
            gesetzt.append(attr)
            return 0

    class Ux:
        def SetWindowThemeAttribute(self, *a):
            gesetzt.append("ohne_titel")

    assert OI.fensterleiste_faerben("Nova", "#111318", "#8b93a7", user32=U32(), dwm=Dwm(), uxtheme=Ux())
    assert gesetzt == [OI.DWMWA_USE_IMMERSIVE_DARK_MODE, OI.DWMWA_CAPTION_COLOR, OI.DWMWA_TEXT_COLOR, "ohne_titel"]
    assert not OI.fensterleiste_faerben("Fremd", "#111318", user32=U32(), dwm=Dwm(), uxtheme=Ux())
