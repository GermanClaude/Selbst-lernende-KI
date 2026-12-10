"""Design total individualisierbar: jede Grundfarbe, Schrift, Calminium (Glas-Modus), Themes aus dem Web,
Teilen erst nach Pruefung, Meine Designs. Kein Test geht ins Netz."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from assistant import aussehen, design, updater

STATIC = Path(__file__).resolve().parents[1] / "assistant" / "app" / "static"

VSCODE = """{
  // So sehen VS-Code-Themes oft aus: Kommentare und Kommas am Ende
  "name": "Abendrot",
  "type": "dark",
  "colors": {
    "editor.background": "#1b1d23", /* Block-Kommentar */
    "editor.foreground": "#d7dae0",
    "sideBar.background": "#16181d",
    "button.background": "#3d7ee0",
    "list.hoverBackground": "#ffffff14",
    "textLink.foreground": "#c678dd",
  },
  "tokenColors": [{"scope": "string", "settings": {"foreground": "#98c379"}},],
}"""

BASE16 = """scheme: "Ozean Test"
author: "Jemand"
base00: "2b303b"
base01: "343d46"
base02: "4f5b66"
base03: "65737e"
base04: "a7adba"
base05: "c0c5ce"
base06: "dfe1e8"
base07: "eff1f5"
base08: "bf616a"
base09: "d08770"
base0A: "ebcb8b"
base0B: "a3be8c"
base0C: "96b5b4"
base0D: "8fa1b3"
base0E: "b48ead"
base0F: "ab7967"
"""

TERMINAL = {"name": "Kampbell", "background": "#0C0C0C", "foreground": "#CCCCCC", "blue": "#0037DA",
            "brightBlue": "#3B78FF", "purple": "#881798", "selectionBackground": "#FFFFFF"}


def _root(tmp_path):
    (tmp_path / "config").mkdir(exist_ok=True)
    return tmp_path


# ------------------------------------------------------------------ Formate
def test_vscode_theme_mit_kommentaren_und_alpha():
    d, art = design.umwandeln(VSCODE)
    assert art == "VS-Code-Theme"
    assert d["name"] == "Abendrot"
    assert d["farben"]["bg"] == "#1b1d23" and d["farben"]["text"] == "#d7dae0"
    assert d["farben"]["bg-sidebar"] == "#16181d"
    assert d["akzentfarbe"] == "#3d7ee0" and d["sphaere_farbe"] == "#c678dd"
    # "#ffffff14" (Alpha) wird mit dem Hintergrund verrechnet statt einfach weiss
    assert d["farben"]["surface-2"] not in ("#ffffff", "#ffffff14")
    assert set(d["farben"]) == set(aussehen.FARB_VARS)
    assert design.pruefen(d)["ok"]


def test_base16_und_tinted_palette():
    d, art = design.umwandeln(BASE16)
    assert art == "Base16-Schema" and d["name"] == "Ozean Test" and d["autor"] == "Jemand"
    assert d["farben"]["bg"] == "#2b303b" and d["farben"]["text"] == "#c0c5ce"
    assert d["akzentfarbe"] == "#8fa1b3" and d["sphaere_farbe"] == "#b48ead"
    tinted = {"name": "T", "palette": {f"base0{c}": "#" + "%02x" % (i * 15) * 3 for i, c in enumerate("0123456789ABCDEF")}}
    tinted["palette"]["base05"] = "#eeeeee"
    d2, art2 = design.umwandeln(json.dumps(tinted))
    assert art2 == "Base16-Schema" and d2["farben"]["text"] == "#eeeeee"


def test_windows_terminal_schema_auch_in_liste():
    d, art = design.umwandeln(json.dumps(TERMINAL))
    assert art == "Windows-Terminal-Schema" and d["name"] == "Kampbell"
    assert d["farben"]["bg"] == "#0c0c0c"
    assert d["akzentfarbe"] == "#3b78ff"      # dunkles Blau zu kontrastarm -> helles Blau
    d2, _ = design.umwandeln(json.dumps({"schemes": [TERMINAL]}))
    assert d2["farben"] == d["farben"]


@pytest.mark.parametrize("text, teil", [
    ("", "Leer"),
    ("<!DOCTYPE html><html>", "Webseite"),
    ('{"hallo": 1}', "kenne ich nicht"),
    ("irgendein Text", "nicht erkannt"),
    ("NOVA-DESIGN-1:kaputt!!", "beschaedigt"),
])
def test_unbekanntes_wird_verstaendlich_abgelehnt(text, teil):
    with pytest.raises(ValueError) as fehler:
        design.umwandeln(text)
    assert teil in str(fehler.value)


def test_teilen_code_hin_und_zurueck():
    d = {"name": "Mein Look", "farben": {"bg": "#101010", "text": "#f0f0f0"}, "akzentfarbe": "#22c55e"}
    code = design.code_erzeugen(d)
    assert code.startswith(design.CODE_PREFIX) and len(code) < 400
    zurueck, art = design.umwandeln("  " + code[:30] + "\n" + code[30:] + "  ")   # Zeilenumbruch beim Kopieren
    assert art == "Nova-Design-Code" and zurueck == d


def test_zu_grosser_code_wird_abgelehnt():
    with pytest.raises(ValueError):
        design.aus_code(design.CODE_PREFIX + "A" * 7000)


# ------------------------------------------------------------------ Pruefung
def test_unlesbares_design_wird_abgelehnt_schwaches_nur_lokal():
    unlesbar = {"farben": {"bg": "#000000", "text": "#111111"}}
    erg = design.pruefen(unlesbar)
    assert not erg["ok"] and any("kaum lesbar" in f for f in erg["fehler"])
    schwach = {"name": "Grau", "farben": {"bg": "#000000", "surface": "#000000", "text": "#6a6a6a"}}
    lokal = design.pruefen(schwach)
    assert lokal["ok"] and lokal["hinweise"]                         # zum Ausprobieren ok, mit Hinweis
    assert not design.pruefen(schwach, veroeffentlichen=True)["ok"]  # zum Teilen zu schwach


def test_pruefung_entfernt_css_und_unbekanntes():
    erg = design.pruefen({"name": "X1", "css": "body{display:none}", "hintergrund": {"datei": "a.png"},
                          "fremd": 1, "akzentfarbe": "#ff0000", "farben": {"bg": "#ffffff", "text": "#000000",
                                                                          "unbekannt": "#123456"}})
    assert erg["ok"]
    assert "css" not in erg["design"] and "hintergrund" not in erg["design"] and "fremd" not in erg["design"]
    assert "unbekannt" not in erg["design"]["farben"]
    assert any("nie uebernommen" in h for h in erg["hinweise"])


@pytest.mark.parametrize("name", ["Besuch https://x.de", "<b>fett</b>", "mail an a@b.de", "www.seite.org"])
def test_name_ohne_links_oder_html(name):
    erg = design.pruefen({"name": name, "akzentfarbe": "#ff0000"}, veroeffentlichen=True)
    assert not erg["ok"]


def test_pruefung_nutzt_vorlage_als_basis():
    erg = design.pruefen({"thema": "dracula", "farben": {"text": "#282a36"}})   # Text = Hintergrundfarbe
    assert not erg["ok"]
    assert design.pruefen({"thema": "dracula"})["ok"]


def test_ungueltige_werte_sind_fehler():
    erg = design.pruefen({"schriftart": "comic-neon", "ecken": "spitz"})
    assert not erg["ok"] and len(erg["fehler"]) == 2


def test_alle_vorlagen_sind_gut_lesbar():
    for name, th in aussehen.THEMES.items():
        v = th["vars"]
        assert design.kontrast(v["text"], v["bg"]) >= 4.5, name
        assert design.kontrast(v["text"], v["surface"]) >= 4.5, name
        assert design.pruefen({"name": th["name"][:40], "thema": name}, veroeffentlichen=True)["ok"], name


# ------------------------------------------------------------------ Aussehen: Farben, Schrift, Calminium
def test_eigene_grundfarben_erzeugen_css_und_gewinnen_ueber_vorlage(tmp_path):
    root = _root(tmp_path)
    aussehen.set_thema(root, "hacker")
    aussehen.save(root, {"farben": {"bg": "#123456", "surface": "#222222"}})
    css = aussehen.generated_css(root)
    assert "--bg:#123456" in css and "--input-bg:#222222" in css
    assert css.index("--bg:#000700") < css.index("--bg:#123456")      # eigene Farbe kommt nach der Vorlage
    # Vorlage waehlen raeumt eigene Grundfarben weg (sonst verdecken sie die Vorlage)
    aussehen.set_thema(root, "fjord")
    assert "farben" not in aussehen.load(root)


def test_farben_mischen_aendert_nur_eine(tmp_path):
    root = _root(tmp_path)
    aussehen.save(root, {"farben": {"bg": "#111111", "text": "#eeeeee"}})
    aussehen.save(root, {"farben": aussehen.farben_mischen(root, {"text": "#dddddd"})})
    assert aussehen.load(root)["farben"] == {"bg": "#111111", "text": "#dddddd"}
    aussehen.save(root, {"farben": aussehen.farben_mischen(root, {"bg": "", "text": ""})})
    assert "farben" not in aussehen.load(root)
    with pytest.raises(ValueError):
        aussehen.save(root, {"farben": {"accent": "#ffffff"}})   # nur die zehn Grundfarben


def test_schriftart_nur_lokale_schriften(tmp_path):
    root = _root(tmp_path)
    aussehen.save(root, {"schriftart": "serif"})
    css = aussehen.generated_css(root)
    assert "Georgia" in css and "url(" not in css
    aussehen.save(root, {"schriftart": "standard"})
    assert "schriftart" not in aussehen.load(root)


def test_calminium_glas_css_und_grenzen(tmp_path):
    root = _root(tmp_path)
    aussehen.save(root, {"calminium": {"deckkraft": 5, "unschaerfe": -3}})
    assert aussehen.load(root)["calminium"] == {"deckkraft": 0.95, "unschaerfe": 0}
    aussehen.save(root, {"calminium": True})
    css = aussehen.generated_css(root)
    assert "backdrop-filter:blur(18px)" in css and "62%" in css
    assert "animation" not in css                     # ruhig: nichts bewegt sich
    assert "prefers-reduced-transparency" in css
    aussehen.save(root, {"calminium": "aus"})
    assert "calminium" not in aussehen.load(root)
    assert "backdrop-filter" not in aussehen.generated_css(root)


def test_calminium_mit_hintergrundbild_laesst_bild_gewinnen(tmp_path):
    root = _root(tmp_path)
    aussehen.set_hintergrund(root, b"\x89PNG\r\n\x1a\n" + b"\x00" * 40, "png")
    aussehen.save(root, {"calminium": True})
    css = aussehen.generated_css(root)
    assert css.index("radial-gradient") < css.index("url(data:image/png")   # Bild kommt danach -> gewinnt


# ------------------------------------------------------------------ Anwenden, Meine Designs, Teilen
def test_anwenden_ersetzt_nur_das_design(tmp_path):
    root = _root(tmp_path)
    aussehen.save(root, {"begruessung": "Moin!", "ecken": "rund", "schriftart": "mono"})
    aussehen.set_css(root, ".x{color:red}")
    d, _ = design.umwandeln(VSCODE)
    design.anwenden(root, d)
    data = aussehen.load(root)
    assert data["begruessung"] == "Moin!"               # bleibt
    assert data["ecken"] == "rund" and data["schriftart"] == "mono"   # reines Farbthema: Form/Schrift bleiben
    assert data["farben"]["bg"] == "#1b1d23" and aussehen.css(root) == ".x{color:red}"
    design.anwenden(root, {"farben": {"bg": "#ffffff", "text": "#111111"}}, komplett=True)
    data = aussehen.load(root)
    assert "ecken" not in data and "schriftart" not in data and "akzentfarbe" not in data   # komplett ersetzt
    with pytest.raises(ValueError):
        design.anwenden(root, {"farben": {"bg": "#000000", "text": "#000000"}})
    assert aussehen.load(root)["farben"]["bg"] == "#ffffff"   # unlesbares Design aendert nichts


def test_farbthema_laesst_calminium_an(tmp_path):
    root = _root(tmp_path)
    aussehen.save(root, {"calminium": True, "akzentfarbe": "#ff0000"})
    design.anwenden(root, design.umwandeln(BASE16)[0])
    data = aussehen.load(root)
    assert data["calminium"] == aussehen.CALMINIUM_STANDARD and data["akzentfarbe"] == "#8fa1b3"
    design.anwenden(root, {"farben": {"bg": "#ffffff", "text": "#111111"}, "calminium": False})
    assert "akzentfarbe" not in aussehen.load(root)      # Farben immer als Ganzes getauscht


def test_vorlage_im_design_bringt_ihre_akzentfarbe(tmp_path):
    root = _root(tmp_path)
    design.anwenden(root, {"thema": "wald"})
    data = aussehen.load(root)
    assert data["thema"] == "wald" and data["akzentfarbe"] == aussehen.THEMES["wald"]["akzent"]


def test_meine_designs_sichern_ersetzen_loeschen(tmp_path):
    root = _root(tmp_path)
    aussehen.save(root, {"akzentfarbe": "#ff8800", "dichte": "luftig"})
    design.design_sichern(root, "Orange")
    aussehen.save(root, {"akzentfarbe": "#0088ff"})
    design.design_sichern(root, "orange")                # gleicher Name (gross/klein egal) = ersetzen
    liste = design.meine_designs(root)
    assert len(liste) == 1 and liste[0]["akzentfarbe"] == "#0088ff" and liste[0]["dichte"] == "luftig"
    with pytest.raises(ValueError):
        design.design_sichern(root, "http://x.de")
    assert design.design_loeschen(root, "ORANGE") and design.meine_designs(root) == []
    assert not design.design_loeschen(root, "gibt es nicht")


def test_teilen_prueft_streng_und_schreibt_datei(tmp_path):
    root = _root(tmp_path)
    assert not design.teilen(root, "")["ok"]                         # ohne Namen nicht teilbar
    aussehen.save(root, {"farben": {"bg": "#0b0f14", "text": "#e8edf2"}, "akzentfarbe": "#5b9bd5",
                         "begruessung": "privat"})
    aussehen.set_css(root, ".geheim{}")
    erg = design.teilen(root, "Nachtblau", "Tester", "ruhig und dunkel", ordner=tmp_path / "designs")
    assert erg["ok"] and erg["code"].startswith(design.CODE_PREFIX)
    paket = json.loads(Path(erg["datei"]).read_text(encoding="utf-8"))
    assert paket["format"] == "nova-design" and paket["name"] == "Nachtblau"
    assert "begruessung" not in paket and "css" not in json.dumps(paket)     # Privates bleibt privat
    zurueck, _ = design.umwandeln(erg["code"])
    assert zurueck["farben"] == {"bg": "#0b0f14", "text": "#e8edf2"}
    zurueck2, art = design.umwandeln(Path(erg["datei"]).read_text(encoding="utf-8"))
    assert art == "Nova-Design" and zurueck2["name"] == "Nachtblau"


def test_updates_fassen_meine_designs_nie_an():
    assert updater._is_protected("config/app-designs.json")


# ------------------------------------------------------------------ Aus dem Web (ohne Netz)
def test_web_adresse_github_wird_rohdatei(monkeypatch):
    from assistant.tools import web
    monkeypatch.setattr(web, "_netz_problem", lambda url: None)
    assert design.web_adresse("https://github.com/a/b/blob/main/themes/x.json") == \
        "https://raw.githubusercontent.com/a/b/main/themes/x.json"
    for schlecht in ("http://example.org/x.json", "ftp://x/y", "https://", "keine adresse"):
        with pytest.raises(ValueError):
            design.web_adresse(schlecht)


@pytest.mark.parametrize("url", ["https://localhost/t.json", "https://127.0.0.1/t.json", "https://192.168.1.2/t.json",
                                 "https://nas.local/t.json"])
def test_web_adresse_blockt_interne_ziele(url):
    with pytest.raises(ValueError):
        design.web_adresse(url)


def test_aus_dem_web_mit_falschem_abruf(monkeypatch):
    from assistant.tools import web
    monkeypatch.setattr(web, "_netz_problem", lambda url: None)
    geholt = []

    def holen(url):
        geholt.append(url)
        return json.dumps(TERMINAL | {"name": ""})

    d, art, adresse = design.aus_dem_web("https://github.com/x/y/blob/main/schemes/Stiller_See.json", holen=holen)
    assert geholt == ["https://raw.githubusercontent.com/x/y/main/schemes/Stiller_See.json"]
    assert art == "Windows-Terminal-Schema" and d["name"] == "Stiller See"    # Name aus dem Dateinamen
    assert adresse == geholt[0]


# ------------------------------------------------------------------ Werkzeug (Nova im Chat)
class _Erlaubt:
    app_root = None
    workspace_root = None

    def require(self, *a, **k):
        return True


def _ctx(root):
    from assistant.tools.base import ToolContext
    erlaubt = _Erlaubt()
    erlaubt.app_root = str(root)
    ctx = ToolContext.__new__(ToolContext)
    ctx.permissions = erlaubt
    ctx.extra = {"app_root": str(root), "on_appearance": lambda: None}
    return ctx


def test_werkzeug_import_calminium_teilen(tmp_path):
    from assistant.tools.aussehen import AppAnpassenTool
    root = _root(tmp_path)
    tool = AppAnpassenTool()
    ctx = _ctx(root)
    aus = tool.run(ctx, "design_import", quelle=BASE16)
    assert "geprueft und uebernommen" in aus and aussehen.load(root)["farben"]["bg"] == "#2b303b"
    aus = tool.run(ctx, "setzen", calminium="an", glas_deckkraft=0.5, farben={"text": "#ffffff"})
    data = aussehen.load(root)
    assert data["calminium"]["deckkraft"] == 0.5 and data["farben"]["text"] == "#ffffff"
    assert data["farben"]["bg"] == "#2b303b"          # die anderen Grundfarben bleiben
    tool.run(ctx, "setzen", glas_unschaerfe=30)                 # nur ein Glas-Wert: an lassen, Rest bleibt
    assert aussehen.load(root)["calminium"] == {"deckkraft": 0.5, "unschaerfe": 30}
    tool.run(ctx, "setzen", calminium="0.45")                     # Zahl statt an/aus = Deckkraft
    assert aussehen.load(root)["calminium"]["deckkraft"] == 0.45
    tool.run(ctx, "setzen", calminium={"deckkraft": 0.7})         # Objekt
    assert aussehen.load(root)["calminium"] == {"deckkraft": 0.7, "unschaerfe": 30}
    tool.run(ctx, "setzen", calminium="aus")
    assert "calminium" not in aussehen.load(root)
    aus = tool.run(ctx, "design_teilen", name="Ozean")
    assert design.CODE_PREFIX in aus
    assert tool.run(ctx, "design_import", quelle="Quatsch").startswith("Nicht")


# ------------------------------------------------------------------ App (Controller + Oberflaeche)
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


def test_controller_design_seite(ctl):
    z = ctl.design_zustand()
    assert z["ok"] and len(z["vorlagen"]) == len(aussehen.THEMES) and z["farb_vars"] == list(aussehen.FARB_VARS)
    assert ctl.design_aktion({"aktion": "farbe", "name": "bg", "wert": "#202020"})["ok"]
    assert ctl.design_aktion({"aktion": "farbe", "name": "akzentfarbe", "wert": "#ff5500"})["ok"]
    assert ctl.design_aktion({"aktion": "calminium", "an": True, "deckkraft": 0.4, "unschaerfe": 10})["ok"]
    assert ctl.design_aktion({"aktion": "setzen", "schriftart": "technisch", "ecken": "rund"})["ok"]
    data = aussehen.load(ctl.config.project_root)
    assert data["farben"] == {"bg": "#202020"} and data["akzentfarbe"] == "#ff5500"
    assert data["calminium"] == {"deckkraft": 0.4, "unschaerfe": 10} and data["schriftart"] == "technisch"
    assert any(e.get("type") == "appearance" for e in ctl.ereignisse)
    assert not ctl.design_aktion({"aktion": "setzen", "schriftart": "wingdings"})["ok"]
    p = ctl.design_aktion({"aktion": "pruefen", "text": VSCODE})
    assert p["ok"] and p["art"] == "VS-Code-Theme" and p["pruefung"]["ok"]
    assert ctl.design_aktion({"aktion": "anwenden", "design": p["pruefung"]["design"]})["ok"]
    t = ctl.design_aktion({"aktion": "teilen", "name": "Abendrot"})
    assert t["ok"] and Path(t["datei"]).parent == ctl.config.workspace_path / "designs"
    assert not ctl.design_aktion({"aktion": "zuruecksetzen"})["ok"]          # ohne Bestaetigung nicht
    assert ctl.design_aktion({"aktion": "sichern", "name": "Abend"})["ok"]
    assert not ctl.design_aktion({"aktion": "meine_loeschen", "name": "Abend"})["ok"]
    assert ctl.design_aktion({"aktion": "zuruecksetzen", "bestaetigt": True})["ok"]
    assert "farben" not in aussehen.load(ctl.config.project_root)
    assert ctl.design_aktion({"aktion": "meine_anwenden", "name": "abend"})["ok"]
    assert aussehen.load(ctl.config.project_root)["farben"]["bg"] == "#1b1d23"
    assert ctl.design_aktion({"aktion": "gibts-nicht"})["error"] == "Unbekannte Aktion."


def test_controller_web_meldet_interne_adresse(ctl):
    r = ctl.design_aktion({"aktion": "web", "url": "https://localhost/theme.json"})
    assert not r["ok"] and r["error"]


def test_oberflaeche_hat_design_seite():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "design: { icon: 'sparkles', titel: 'Design'" in js and "function renderDesign(body)" in js
    assert "'entwicklerteam', 'design']);" in js            # oeffnet als ganze Seite
    fall = js[js.index("      case 'appearance':"):][:200]
    assert "Werkzeug.designLive();" in fall
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert 'data-werkzeug="design"' in html
    css = (STATIC / "app.css").read_text(encoding="utf-8")
    assert ".ds-vorlage {" in css and ".ds-kontrast.schlecht" in css
