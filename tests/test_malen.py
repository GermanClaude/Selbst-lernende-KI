"""Nova malt selbst: Plan -> Bild, Plan -> Paint-Striche, Paint-Steuerung (nachgebaut, keine echte Maus),
Werkzeug 'malen' und Hintergrundbild (Bereich, Verkleinern, Bilder von Nova)."""
from __future__ import annotations

import io
import threading
from pathlib import Path

import pytest
from PIL import Image

from assistant import aussehen, malen, paint_maler
from assistant.config import PermissionSettings
from assistant.permissions import PermissionManager
from assistant.tools import ToolContext

HAUS = {"breite": 400, "hoehe": 300, "hintergrund": "Himmelblau", "elemente": [
    {"form": "rechteck", "x": 0, "y": 215, "b": 400, "h": 85, "farbe": "Grün"},
    {"form": "kreis", "x": 330, "y": 60, "r": 30, "farbe": "gelb"},
    {"form": "vieleck", "punkte": [[140, 150], [195, 105], [250, 150]], "farbe": "#b97a57"},
    {"form": "rechteck", "x": 150, "y": 150, "b": 90, "h": 70, "farbe": "rot"},
    {"form": "linie", "punkte": [[20, 240], [40, 220], [60, 240]], "farbe": "schwarz", "dicke": 3},
]}


# ------------------------------------------------------------------ Plan lesen
def test_plan_lesen_farben_und_formen():
    z = malen.zeichnung_lesen(HAUS)
    assert (z["breite"], z["hoehe"]) == (400, 300)
    assert z["hintergrund"] == (135, 206, 235)
    assert z["elemente"][0]["farbe"] == (34, 177, 76)            # "Grün" mit Umlaut
    assert z["elemente"][1]["form"] == "ellipse" and z["elemente"][1]["rx"] == 30   # kreis -> ellipse
    assert z["elemente"][4]["gefuellt"] is False and z["elemente"][4]["dicke"] == 3
    assert malen.farbe_lesen("weiß") == (255, 255, 255) and malen.farbe_lesen("#fff") == (255, 255, 255)
    hinweise: list[str] = []
    assert malen.farbe_lesen("regenbogenglitzer", hinweise) == (0, 0, 0) and hinweise


@pytest.mark.parametrize("plan, teil", [
    ({"elemente": []}, "elemente"),
    ({"elemente": [{"form": "stern"}]}, "unbekannte form"),
    ({"elemente": [{"form": "linie", "punkte": [[1, 2]]}]}, "mindestens 2"),
    ({"elemente": [{"form": "kreis", "r": "gross"}]}, "Zahl"),
    ({"elemente": [{"form": "kreis", "r": 3}] * 301}, "Hoechstens"),
    ("{kaputt", "JSON"),
])
def test_plan_fehler_verstaendlich(plan, teil):
    with pytest.raises(ValueError, match=teil):
        malen.zeichnung_lesen(plan)


def test_plan_grenzen_werden_eingehalten():
    z = malen.zeichnung_lesen({"breite": 99999, "hoehe": 1, "elemente": [
        {"form": "vieleck", "punkte": [[-99999, 0], [99999, 5], [0, 99999]], "farbe": "rot"}]})
    assert z["breite"] == malen.MAX_SEITE and z["hoehe"] == malen.MIN_SEITE
    assert all(-z["breite"] <= x <= 2 * z["breite"] for x, _ in z["elemente"][0]["punkte"])


# ------------------------------------------------------------------ fertiges Bild
def test_als_png_malt_die_formen():
    z = malen.zeichnung_lesen(HAUS)
    bild = Image.open(io.BytesIO(malen.als_png(z))).convert("RGB")
    assert bild.size == (400, 300)
    assert bild.getpixel((5, 5)) == (135, 206, 235)       # Himmel
    assert bild.getpixel((330, 60)) == (255, 242, 0)      # Sonne
    assert bild.getpixel((195, 190)) == (237, 28, 36)     # Haus
    assert bild.getpixel((10, 290)) == (34, 177, 76)      # Wiese
    vorschau = malen.als_bild(z, palette=malen.PAINT_PALETTE)
    assert vorschau.getpixel((5, 5)) in malen.PAINT_PALETTE  # Paint-Vorschau nur in Paint-Farben


def test_naechste_paint_farbe():
    assert malen.naechste_farbe((10, 10, 10)) == (0, 0, 0)
    assert malen.naechste_farbe((135, 206, 235)) == (153, 217, 234)    # himmelblau -> Helltuerkis
    assert malen.naechste_farbe((250, 250, 250)) == (255, 255, 255)


# ------------------------------------------------------------------ Striche
def _pixel_aus_strichen(liste, b, h):
    """Striche wie Paint nachmalen (Linien zwischen den Punkten) -> Bild."""
    from PIL import ImageDraw
    bild = Image.new("RGB", (b, h), (255, 255, 255))
    d = ImageDraw.Draw(bild)
    for s in liste:
        d.line(s.punkte if len(s.punkte) > 1 else s.punkte * 2, fill=s.farbe, width=1)
    return bild


def test_striche_decken_flaechen_lueckenlos_und_in_paint_farben():
    z = malen.zeichnung_lesen(HAUS)
    liste = malen.striche(z)
    assert all(s.farbe in malen.PAINT_PALETTE for s in liste)
    assert liste[0].farbe == (153, 217, 234)                # erst grundieren (Himmel)
    erwartet = malen.als_bild(z, palette=malen.PAINT_PALETTE)
    gemalt = _pixel_aus_strichen(liste, 400, 300)
    assert paint_maler.treffer(gemalt, erwartet, toleranz=0) > 0.97
    # Zickzack: die ganze Himmelsflaeche braucht nur wenige Striche statt 300 Zeilen
    himmel = [s for s in liste if s.farbe == (153, 217, 234)]
    assert len(himmel) <= 3


def test_weisser_hintergrund_wird_nicht_grundiert_und_linien_haben_dicke():
    z = malen.zeichnung_lesen({"elemente": [{"form": "linie", "punkte": [[10, 10], [200, 10]], "dicke": 5}]})
    liste = malen.striche(z)
    assert len(liste) == 5 and {s.punkte[0][1] for s in liste} == {8, 9, 10, 11, 12}


# ------------------------------------------------------------------ Paint: Hilfen
def test_leinwand_passt_auf_den_bildschirm():
    z = malen.zeichnung_lesen(HAUS | {"breite": 1600, "hoehe": 1200})
    b, h = paint_maler.leinwand_groesse(z, 1920, 1080, 1.0)
    assert b <= 1920 * 0.62 and h <= 1080 - 330 and abs(b / h - 4 / 3) < 0.02
    assert paint_maler.leinwand_groesse(malen.zeichnung_lesen(HAUS), 3440, 1440, 1.0) == (400, 300)
    klein = paint_maler.leinwand_groesse(z, 1920, 1080, 1.5)
    assert klein[1] <= 1080 / 1.5 - 330


def test_nie_auf_einem_groessen_griff_ansetzen():
    # Strich beginnt in der Ecke oben links (Griff!) -> Druck erst weiter innen, dann zurueck zum Anfang
    weg = paint_maler.mal_pfad([(0, 0), (399, 0), (399, 1), (0, 1)], 400, 300)
    assert weg[0] != (0, 0)
    x, y = weg[0]
    assert all((x - gx) ** 2 + (y - gy) ** 2 > 144 for gx in (0, 200, 400) for gy in (0, 150, 300))
    assert (0, 0) in weg and weg[-1] == (0, 1)
    assert paint_maler.mal_pfad([(10, 10), (50, 10)], 400, 300) == [(10, 10), (50, 10)]   # sicher: unveraendert
    assert paint_maler.mal_pfad([(399, 299), (398, 299)], 400, 300) is None               # nur am Griff


ELEMENTE = (
    [{"id": "image", "klasse": "", "typ": 50026, "r": (1370, 538, 1770, 838)},
     {"id": "PencilTool", "klasse": "ToggleButton", "typ": 50000, "r": (242, 72, 274, 104)},
     {"id": "", "klasse": "RadioButton", "typ": 50013, "r": (731, 109, 767, 145)},
     {"id": "", "klasse": "RadioButton", "typ": 50013, "r": (731, 71, 767, 107)},
     {"id": "", "klasse": "GridViewItem", "typ": 50007, "r": (445, 73, 467, 95)}]   # Form "Linie" - keine Farbe
    + [{"id": "", "klasse": "GridViewItem", "typ": 50007,
        "r": (773 + 24 * (i % 10), 72 + 24 * (i // 10), 797 + 24 * (i % 10), 96 + 24 * (i // 10))} for i in range(20)]
)


def test_bedienelemente_sprachunabhaengig_finden():
    fl = paint_maler.flaeche_aus_elementen(7, ELEMENTE)
    assert fl.leinwand == (1370, 538, 1770, 838) and fl.bleistift == (242, 72, 274, 104)
    assert fl.farbe1 == (731, 71, 767, 107)                    # der obere RadioButton
    assert len(fl.palette) == 20 and fl.palette[0] == ((773, 72, 797, 96), (0, 0, 0))
    assert fl.palette[10][1] == (255, 255, 255)
    with pytest.raises(paint_maler.PaintFehler, match="Leinwand"):
        paint_maler.flaeche_aus_elementen(7, ELEMENTE[1:])


class _FalschesPaint:
    """Paint-Ersatz: merkt sich Mausbewegungen, malt Striche in ein Bild, kann 'den Menschen' simulieren."""

    def __init__(self, stoerung=None):
        self.ereignisse: list = []
        self.zeiger = (0, 0)
        self.gedrueckt = False
        self.hwnd = 42
        self.vorne_hwnd = 42
        self.stoerung = stoerung
        self.bewegungen = 0
        self.gespeichert = False
        self.leinwand = (100, 200, 500, 500)       # 400 x 300, Massstab 1
        self.farbe = (0, 0, 0)
        self.bild_ = Image.new("RGB", (400, 300), (255, 255, 255))
        self.gestartet = None

    def bildschirm(self):
        return 3440, 1440, 1.0

    def starten(self, pfad):
        self.gestartet = Path(pfad)
        assert Image.open(pfad).size == (400, 300)
        return self.hwnd

    def vorbereiten(self, hwnd):
        self.ereignisse.append(("vorbereiten", hwnd))

    def flaeche(self, hwnd):
        palette = [((900 + 30 * i, 80, 920 + 30 * i, 100), f) for i, f in enumerate(malen.PAINT_PALETTE)]
        return paint_maler.PaintFlaeche(hwnd, self.leinwand, (240, 70, 270, 100), (730, 70, 760, 100), palette)

    def vorne(self):
        return self.vorne_hwnd

    def cursor(self):
        return self.zeiger

    def bewegen(self, x, y):
        from PIL import ImageDraw
        alt = self.zeiger
        self.zeiger = (x, y)
        self.bewegungen += 1
        if self.gedrueckt and self.leinwand[0] <= x < self.leinwand[2]:
            ImageDraw.Draw(self.bild_).line([(alt[0] - 100, alt[1] - 200), (x - 100, y - 200)], fill=self.farbe)
        if self.stoerung:
            self.stoerung(self)

    def knopf(self, runter):
        if runter and not self.gedrueckt:
            x, y = self.zeiger
            if 880 <= x <= 1520 and 80 <= y <= 100:          # Farbfeld angeklickt
                self.farbe = malen.PAINT_PALETTE[(x - 900) // 30]
            elif self.leinwand[0] <= x < self.leinwand[2]:
                self.bild_.putpixel((x - 100, y - 200), self.farbe)
        self.gedrueckt = runter
        self.ereignisse.append(("knopf", runter, self.zeiger))

    def speichern(self):
        self.gespeichert = True

    def bild(self, rechteck):
        return self.bild_.copy()

    def warten(self, s):
        pass


def test_maler_malt_strich_fuer_strich_und_speichert(tmp_path):
    ui = _FalschesPaint()
    erg = paint_maler.Maler(ui, pause=0).malen(malen.zeichnung_lesen(HAUS), tmp_path / "bilder" / "haus.png")
    assert ui.gespeichert and not ui.gedrueckt
    assert erg["groesse"] == (400, 300) and erg["farben"] >= 5 and erg["treffer"] > 0.95
    assert ("vorbereiten", 42) in ui.ereignisse
    # nie auf einem Griff gedrueckt
    for e in ui.ereignisse:
        if e[0] == "knopf" and e[1] and 100 <= e[2][0] <= 500 and 200 <= e[2][1] <= 500:
            x, y = e[2][0] - 100, e[2][1] - 200
            assert all((x - gx) ** 2 + (y - gy) ** 2 > 144 for gx in (0, 200, 400) for gy in (0, 150, 300))


def test_maler_hoert_sofort_auf_wenn_der_mensch_die_maus_bewegt(tmp_path):
    def mensch(ui):
        if ui.bewegungen == 150:
            ui.zeiger = (ui.zeiger[0] + 60, ui.zeiger[1])    # der Mensch schiebt die Maus weg
    ui = _FalschesPaint(stoerung=mensch)
    with pytest.raises(paint_maler.Abgebrochen, match="Maus bewegt"):
        paint_maler.Maler(ui, pause=0).malen(malen.zeichnung_lesen(HAUS), tmp_path / "a.png")
    assert not ui.gedrueckt and not ui.gespeichert


def test_maler_hoert_auf_wenn_paint_nicht_mehr_vorne_ist_oder_stopp(tmp_path):
    def wegklicken(ui):
        if ui.bewegungen == 40:
            ui.vorne_hwnd = 99
    ui = _FalschesPaint(stoerung=wegklicken)
    with pytest.raises(paint_maler.Abgebrochen, match="nicht mehr vorne"):
        paint_maler.Maler(ui, pause=0).malen(malen.zeichnung_lesen(HAUS), tmp_path / "b.png")
    assert not ui.gedrueckt
    stopp = threading.Event()
    stopp.set()
    with pytest.raises(paint_maler.Abgebrochen, match="Gestoppt"):
        paint_maler.Maler(_FalschesPaint(), pause=0, abbruch=stopp).malen(malen.zeichnung_lesen(HAUS),
                                                                         tmp_path / "c.png")


def test_verkleinerte_leinwand_wird_abgelehnt(tmp_path):
    ui = _FalschesPaint()
    ui.leinwand = (100, 200, 300, 350)     # nur halb so gross angezeigt
    with pytest.raises(paint_maler.PaintFehler, match="verkleinert"):
        paint_maler.Maler(ui, pause=0).malen(malen.zeichnung_lesen(HAUS), tmp_path / "d.png")


# ------------------------------------------------------------------ Werkzeug 'malen'
def _ctx(tmp_path, extra=None, away=False):
    pm = PermissionManager(PermissionSettings(safe_mode=False, auto_confirm=True), tmp_path / "ws",
                           confirm_fn=lambda text, risk: True, app_root=tmp_path / "app")
    (tmp_path / "ws").mkdir(exist_ok=True)
    (tmp_path / "app" / "config").mkdir(parents=True, exist_ok=True)
    if away:
        pm.away = True
    ex = {"app_root": str(tmp_path / "app")}
    ex.update(extra or {})
    return ToolContext(permissions=pm, memory=None, extra=ex)


def test_werkzeug_bild_malt_datei_zeigt_sie_und_setzt_hintergrund(tmp_path):
    from assistant.tools.malen_tool import MalenTool
    bilder, neu = [], []
    ctx = _ctx(tmp_path, {"on_image": bilder.append, "on_appearance": lambda: neu.append(1)})
    text = MalenTool().run(ctx, "bild", zeichnung=HAUS, titel="Haus am See", als_hintergrund=True, bereich="chat")
    assert "Gemalt und gespeichert" in text and "Als Hintergrundbild gesetzt (nur hinter dem Chat)" in text
    datei = bilder[0]["pfad"]
    assert datei.parent == (tmp_path / "ws" / "bilder").resolve() and "_gemalt-haus-am-see" in datei.name
    assert bilder[0]["anbieter"] == "Nova (selbst gemalt)"
    assert bilder[0]["lokal"] is True          # kein "Bildbeschreibungen gehen an AI Horde"-Hinweis
    hg = aussehen.load(tmp_path / "app")["hintergrund"]
    assert hg["bereich"] == "chat" and neu
    assert "Nicht gemalt" in MalenTool().run(ctx, "bild", zeichnung={"elemente": [{"form": "stern"}]})


def test_werkzeug_paint_nie_im_afk_und_mit_ersatz_paint(tmp_path, monkeypatch):
    from assistant.tools.malen_tool import MalenTool
    text = MalenTool().run(_ctx(tmp_path, away=True), "paint", zeichnung=HAUS)
    assert "nur, wenn du da bist" in text
    ui = _FalschesPaint()
    monkeypatch.setattr(paint_maler, "WindowsPaint", lambda: ui)
    bilder = []
    ctx = _ctx(tmp_path, {"on_image": bilder.append})
    gefragt = []
    ctx.permissions.confirm_fn = lambda t, r: gefragt.append(t) or True
    text = MalenTool().run(ctx, "paint", zeichnung=HAUS, titel="Haus")
    assert "In Paint gemalt" in text and "getroffen" in text and ui.gespeichert
    assert ui.gestartet.name.endswith(".png") and "_paint-haus" in ui.gestartet.name
    assert bilder and bilder[0]["anbieter"] == "Nova in Paint"


# ------------------------------------------------------------------ Hintergrundbild
def _png(groesse=(64, 48), farbe=(10, 120, 200)) -> bytes:
    puffer = io.BytesIO()
    Image.new("RGB", groesse, farbe).save(puffer, "PNG")
    return puffer.getvalue()


def test_hintergrund_nur_hinter_dem_chat_und_vorschau(tmp_path):
    (tmp_path / "config").mkdir()
    aussehen.set_hintergrund(tmp_path, _png(), "png", 0.4, bereich="chat")
    css = aussehen.generated_css(tmp_path)
    assert "#chat-scroll{background-image:" in css and "body{background-image" not in css
    aussehen.set_hintergrund_bereich(tmp_path, "app")
    assert "body{background-image" in aussehen.generated_css(tmp_path)
    assert "bereich" not in aussehen.load(tmp_path)["hintergrund"]
    aussehen.set_hintergrund(tmp_path, _png(), "png", 0.4)          # neues Bild behaelt den Bereich
    assert aussehen.hintergrund_vorschau(tmp_path).startswith("data:image/jpeg;base64,")
    with pytest.raises(ValueError):
        aussehen.set_hintergrund_bereich(tmp_path, "decke")


def test_grosse_fotos_werden_verkleinert():
    gross = _png((3000, 2000))
    daten, endung = aussehen.hintergrund_vorbereiten(gross, "png", grenze=10)
    assert endung == "jpg" and max(Image.open(io.BytesIO(daten)).size) == 2560
    klein = _png()
    assert aussehen.hintergrund_vorbereiten(klein, "png") == (klein, "png")


def test_design_seite_bilder_von_nova_als_hintergrund(tmp_path):
    from assistant.app.controller import AppController
    from assistant.config import load_config
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    c = AppController(cfg, [].append)
    ordner = Path(c.permissions.workspace_root) / "bilder"
    ordner.mkdir(parents=True, exist_ok=True)
    (ordner / "20261210-120000_gemalt-wald.png").write_bytes(_png())
    (ordner / "notizen.txt").write_text("x")
    liste = c.design_bilder()["bilder"]
    assert [b["name"] for b in liste] == ["20261210-120000_gemalt-wald.png"]
    assert liste[0]["url"] == "/api/bild/e/20261210-120000_gemalt-wald.png"
    r = c.design_aktion({"aktion": "hg_aus_bild", "name": "20261210-120000_gemalt-wald.png"})
    assert r["ok"] and r["einstellungen"]["hintergrund"]["datei"].startswith("app-hintergrund")
    assert c.design_aktion({"aktion": "hg_bereich", "bereich": "chat"})["ok"]
    z = c.design_zustand()
    assert z["hintergrund"]["bereich"] == "chat" and z["hg_vorschau"].startswith("data:image/jpeg")
    assert not c.design_aktion({"aktion": "hg_aus_bild", "name": "../geheim.png"})["ok"]


def test_app_anpassen_css_zeigen_und_bereich(tmp_path):
    from assistant.tools.aussehen import AppAnpassenTool
    from tests.test_design import _ctx as design_ctx
    (tmp_path / "config").mkdir()
    tool = AppAnpassenTool()
    ctx = design_ctx(tmp_path)
    assert "Noch kein eigenes CSS" in tool.run(ctx, "css_zeigen")
    tool.run(ctx, "css_anhaengen", css=".sidebar{border-radius:20px}")
    assert ".sidebar{border-radius:20px}" in tool.run(ctx, "css_zeigen")
    aussehen.set_hintergrund(tmp_path, _png(), "png")
    tool.run(ctx, "hintergrund", bereich="chat")
    assert aussehen.load(tmp_path)["hintergrund"]["bereich"] == "chat"
    assert ".msg.ai .bubble" in tool.description and "#chat-scroll" in tool.description
