"""Preisfinder-Schnellweg (2.93): Suchtreffer und Shopseiten gleichzeitig holen, Preise aus den Shop-Daten lesen und
dem Gehirn alles in EINEM Aufruf geben - statt ~15 Werkzeug-Runden nacheinander (Owner: "39 Sekunden, Tendenz
steigend"). Ohne Netz und ohne echtes Gehirn: Suche, Seitenabruf und Gehirn sind Stellvertreter."""
from __future__ import annotations

import json
import threading
import time

import pytest

from assistant import preis_schnell as S
from assistant import preisfinder as F
from assistant.cancel import Abgebrochen


# ============================================================================== Shop-Daten auslesen
def _ld(*objekte) -> str:
    return "".join(f'<script type="application/ld+json">{json.dumps(o)}</script>' for o in objekte)


def test_json_ld_produkt_mit_angebot_versand_verkaeufer_und_zustand():
    html = "<html><head>" + _ld({
        "@context": "https://schema.org", "@type": "Product", "name": "Samsung 990 PRO 2TB",
        "brand": {"@type": "Brand", "name": "Samsung"}, "mpn": "MZ-V9P2T0BW", "gtin13": "8806094215038",
        "image": ["https://img.shop.de/ssd.jpg"], "description": "Sehr  schnelle\nSSD",
        "offers": {"@type": "Offer", "price": "149.90", "priceCurrency": "EUR",
                   "availability": "https://schema.org/InStock", "itemCondition": "https://schema.org/NewCondition",
                   "seller": {"@type": "Organization", "name": "Marktplatz-H\u00e4ndler"},
                   "shippingDetails": {"@type": "OfferShippingDetails",
                                       "shippingRate": {"@type": "MonetaryAmount", "value": 4.99}}},
    }) + "</head><body>x</body></html>"
    produkt, angebote = S.strukturiert(html, "https://www.shop.de/p/1")
    assert produkt["name"] == "Samsung 990 PRO 2TB" and produkt["hersteller"] == "Samsung"
    assert produkt["artikelnummer"] == "MZ-V9P2T0BW" and produkt["ean"] == "8806094215038"
    assert produkt["bild_urls"] == ["https://img.shop.de/ssd.jpg"] and produkt["kurzbeschreibung"] == "Sehr schnelle SSD"
    assert angebote == [{"shop": "www.shop.de", "link": "https://www.shop.de/p/1", "preis": 149.9, "waehrung": "EUR",
                         "verfuegbarkeit": "sofort lieferbar", "zustand": "neu", "versand": 4.99,
                         "merkmale": {"verkaeufer": "Marktplatz-H\u00e4ndler"}}]


def test_aggregate_offer_mit_und_ohne_einzelangebote():
    nur_tief = _ld({"@type": "Product", "name": "A", "offers": {"@type": "AggregateOffer", "lowPrice": "99,00",
                                                                 "highPrice": "130", "offerCount": 12}})
    _p, a = S.strukturiert(nur_tief, "https://vergleich.de/a")
    assert len(a) == 1 and a[0]["preis"] == 99.0 and "12" in a[0]["warnung"]
    mit_innen = _ld({"@type": "Product", "name": "B", "offers": {"@type": "AggregateOffer", "lowPrice": 10, "offers": [
        {"@type": "Offer", "price": 10.5, "url": "https://haendler-eins.de/b", "priceCurrency": "EUR"},
        {"@type": "Offer", "price": "12,99", "url": "javascript:alert(1)"}]}})
    _p, a = S.strukturiert(mit_innen, "https://vergleich.de/b")
    assert [x["preis"] for x in a] == [10.5, 12.99]
    assert a[0]["link"] == "https://haendler-eins.de/b"
    assert a[1]["link"] == "https://vergleich.de/b"          # kein http(s)-Link -> die Seite selbst


def test_graph_productgroup_varianten_und_kaputtes_json():
    html = _ld({"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "name": "Seite"},
        {"@type": "ProductGroup", "name": "Blaster-Familie", "hasVariant": [
            {"@type": "Product", "name": "Blaster rot", "offers": {"@type": "Offer", "price": 39.99}},
            {"@type": "Product", "name": "Blaster blau", "offers": [{"@type": "Offer", "price": 41}]}]}]})
    html += '<script type="application/ld+json">{"@type": "Product", "name": "Kaputt", "offers": ' \
            '{"@type": "Offer", "price": 5,},}</script>'
    html += '<script type="application/ld+json">{das ist kein json</script>'
    produkt, angebote = S.strukturiert(html, "https://blaster.de/x")
    assert sorted(a["preis"] for a in angebote) == [5.0, 39.99, 41.0]
    assert produkt["name"] in ("Blaster rot", "Blaster blau", "Kaputt")     # ein Produkt MIT Angebot


def test_ohne_json_ld_opengraph_und_mikrodaten():
    og = ('<meta property="og:title" content="Gartenschlauch 20 m">'
          '<meta property="product:price:amount" content="19,99">'
          '<meta property="product:price:currency" content="EUR">'
          '<meta property="og:image" content="https://img.garten.de/s.jpg">')
    produkt, a = S.strukturiert(og, "https://garten.de/s")
    assert a == [{"shop": "garten.de", "link": "https://garten.de/s", "preis": 19.99, "waehrung": "EUR",
                  "verfuegbarkeit": ""}]
    assert produkt["name"] == "Gartenschlauch 20 m" and produkt["bild_urls"] == ["https://img.garten.de/s.jpg"]
    _p, a = S.strukturiert('<span itemprop="price" content="12.50">12,50 \u20ac</span>', "https://m.de/1")
    assert a[0]["preis"] == 12.5
    assert S.strukturiert("<p>Nur Text, 9,99 \u20ac</p>", "https://t.de") == ({}, [])   # Text wird NICHT geraten


def test_null_und_negative_preise_zaehlen_nicht():
    html = _ld({"@type": "Product", "name": "X", "offers": [{"@type": "Offer", "price": 0},
                                                           {"@type": "Offer", "price": "-3"},
                                                           {"@type": "Offer", "price": "auf Anfrage"}]})
    assert S.strukturiert(html, "https://x.de")[1] == []


# ============================================================================== Suche und Auswahl
DDG = ("<table>"
       "<tr><td><a rel='nofollow' href='//duckduckgo.com/l/?uddg=https%3A%2F%2Fshop.de%2Fp%2F1&amp;rut=x' "
       "class='result-link'>Shop Eins</a></td></tr><tr><td class='result-snippet'>Nur 19,99 \u20ac</td></tr>"
       "<tr><td><a href='https://zwei.de/x' class='result-link'>Zwei</a></td></tr>"
       "<tr><td class='result-snippet'>Zweiter</td></tr></table>")


def test_ddg_treffer_mit_umleitung():
    t = S.ddg_parsen(DDG)
    assert t == [{"titel": "Shop Eins", "url": "https://shop.de/p/1", "text": "Nur 19,99 \u20ac"},
                 {"titel": "Zwei", "url": "https://zwei.de/x", "text": "Zweiter"}]
    assert S.ddg_parsen("") == []
    assert S.suchanfragen("  Minigun   Blaster ") == ["Minigun Blaster preis", "Minigun Blaster kaufen",
                                                     "Minigun Blaster preisvergleich"]
    assert S.suchanfragen("   ") == []


def test_seiten_auswahl_ohne_doppelte_video_lexikon_und_hoechstens_zwei_je_shop():
    treffer = [{"url": u} for u in (
        "https://www.youtube.com/watch?v=1", "https://de.wikipedia.org/wiki/Minigun", "ftp://alt.de/x",
        "https://a.de/1", "https://a.de/1", "https://a.de/2", "https://a.de/3", "https://b.de/1",
        "javascript:alert(1)", "https://c.de/1")]
    assert S.seiten_waehlen(treffer) == ["https://a.de/1", "https://a.de/2", "https://b.de/1", "https://c.de/1"]
    assert S.seiten_waehlen(treffer, max_n=2) == ["https://a.de/1", "https://a.de/2"]


def test_preis_auszug_nimmt_nur_die_stellen_mit_preisen():
    text = ("Willkommen im Shop " * 40 + "Nerf Elite Titan CS-50 nur 79,99 \u20ac inkl. MwSt. " + "bla " * 300
            + "Versand 4,95 EUR")
    a = S.preis_auszug(text, "Titan")
    assert "79,99 \u20ac" in a and "4,95 EUR" in a and len(a) <= S.MAX_AUSZUG
    assert "\u2026" in a                                   # zwei getrennte Stellen
    assert S.preis_auszug("ganz ohne preis " * 100, "x") == ("ganz ohne preis " * 100)[:400]
    assert S.preis_auszug("", "x") == ""


def _seite(url, preis=None, **kw) -> S.Seite:
    angebote = [{"shop": S.P._domain(url), "link": url, "preis": preis, "waehrung": "EUR"}] if preis else []
    return S.Seite(url=url, titel=kw.pop("titel", "Titel " + url), angebote=angebote, **kw)


def test_material_mit_grenze_fehlerseiten_raus_und_ungelesene_treffer():
    erg = S.Ergebnis(anfrage="x", treffer=[{"titel": "Ungelesen", "url": "https://u.de/1", "text": "ab 5 \u20ac"},
                                           {"titel": "Gelesen", "url": "https://a.de/1", "text": ""}],
                     seiten=[_seite("https://a.de/1", 10.0, auszug="Preis 10,00 \u20ac"),
                             S.Seite(url="https://kaputt.de/1", fehler="HTTP 403")])
    m = S.material_text(erg)
    assert "https://a.de/1" in m and "Angebot (Shop-Daten)" in m and "Preis 10,00" in m
    assert "kaputt.de" not in m and "Ungelesen | https://u.de/1" in m
    assert "Gelesen | https://a.de/1" not in m             # schon gelesen -> nicht nochmal als Treffer
    gross = S.Ergebnis(anfrage="x", seiten=[_seite(f"https://s{i}.de/p", 1.0 + i, auszug="z" * 800)
                                            for i in range(60)])
    assert len(S.material_text(gross, max_zeichen=5000)) <= 5000


def test_link_muss_zu_einer_adresse_aus_dem_material_gehoeren():
    erg = S.Ergebnis(anfrage="x", treffer=[{"url": "https://www.mindfactory.de/p"}],
                     seiten=[_seite("https://shop.de/a", 3.0)])
    assert S.link_im_material("https://www.mindfactory.de/product/123", erg)
    assert S.link_im_material("https://mindfactory.de/x", erg)          # mit/ohne www
    assert S.link_im_material("https://www.shop.de/a", erg)
    assert not S.link_im_material("https://erfunden-billig.top/deal", erg)
    assert not S.link_im_material("", erg) and not S.link_im_material(None, erg)
    assert not S.link_im_material("https://evil-mindfactory.de/x", erg)


# ============================================================================== Ablauf (ohne Netz)
def _seite_html(preis: float, name: str = "Blaster") -> str:
    return (f"<html><head><title>{name}</title></head><body><p>{name} f\u00fcr {preis:.2f} \u20ac</p>"
            + _ld({"@type": "Product", "name": name, "offers": {"@type": "Offer", "price": preis}}) + "</body></html>")


def _ddg_fuer(*urls) -> str:
    return "<table>" + "".join(f"<tr><td><a href='{u}' class='result-link'>{u}</a></td></tr>"
                               f"<tr><td class='result-snippet'>s</td></tr>" for u in urls) + "</table>"


def test_schnellsuche_parallel_mit_schritten_und_einer_kaputten_seite():
    gefragt, geholt, schritte = [], [], []

    def post(url, daten, timeout):
        assert url == "https://lite.duckduckgo.com/lite/" and daten["kl"] == "de-de"
        gefragt.append(daten["q"])
        return _ddg_fuer("https://a.de/1", "https://b.de/1", "https://kaputt.de/1", "https://www.youtube.com/v")

    def holen(url, timeout):
        geholt.append(url)
        if "kaputt" in url:
            raise RuntimeError("Verbindung weg")
        if "b.de" in url:
            return 403, "verboten", url
        return 200, _seite_html(29.99), url

    erg = S.schnellsuche("Minigun Blaster", post=post, holen=holen, melde=schritte.append)
    assert sorted(gefragt) == sorted(S.suchanfragen("Minigun Blaster"))
    assert sorted(geholt) == ["https://a.de/1", "https://b.de/1", "https://kaputt.de/1"]   # kein YouTube
    seiten = {s.url: s for s in erg.seiten}
    assert seiten["https://a.de/1"].angebote[0]["preis"] == 29.99 and "29.99" in seiten["https://a.de/1"].auszug
    assert seiten["https://b.de/1"].fehler == "HTTP 403" and "Verbindung weg" in seiten["https://kaputt.de/1"].fehler
    assert [a["preis"] for a in erg.angebote] == [29.99] and erg.produkt["name"] == "Blaster"
    assert erg.brauchbar() and not erg.abgebrochen
    assert schritte[0].startswith("Sucht im Netz") and "Liest 3 Seiten" in schritte[1]
    assert "1 von 3 Seiten gelesen, 1 Preise" in schritte[-1]


def test_schnellsuche_wartet_nicht_auf_langsame_seiten():
    def post(url, daten, timeout):
        return _ddg_fuer("https://flink.de/1", "https://lahm.de/1")

    def holen(url, timeout):
        if "lahm" in url:
            time.sleep(3)
        return 200, _seite_html(5.0), url

    t0 = time.monotonic()
    erg = S.schnellsuche("x", post=post, holen=holen, frist_seiten=0.4)
    assert time.monotonic() - t0 < 2.0
    assert [s.url for s in erg.seiten] == ["https://flink.de/1"]


def test_schnellsuche_haengende_suche_und_keine_treffer():
    def post(url, daten, timeout):
        if daten["q"].endswith("preis"):
            time.sleep(3)
        return "<html>nichts</html>"

    schritte = []
    t0 = time.monotonic()
    erg = S.schnellsuche("y", post=post, holen=lambda u, t: (200, "", u), frist_suche=0.3, melde=schritte.append)
    assert time.monotonic() - t0 < 2.0
    assert erg.treffer == [] and erg.seiten == [] and not erg.brauchbar()
    assert schritte[-1] == "Keine Treffer in der Websuche"


def test_schnellsuche_stopp():
    stopp = threading.Event()

    def melde(t):
        if t.startswith("Liest"):
            stopp.set()

    erg = S.schnellsuche("z", post=lambda u, d, t: _ddg_fuer("https://a.de/1"),
                         holen=lambda u, t: (200, _seite_html(1.0), u), abbruch=stopp, melde=melde)
    assert erg.abgebrochen
    stopp2 = threading.Event()
    stopp2.set()
    assert S.schnellsuche("z", post=lambda u, d, t: "", holen=lambda u, t: (200, "", u), abbruch=stopp2).abgebrochen


# ============================================================================== Preisfinder mit Schnellweg
class _Spur:
    def __init__(self, antwort):
        self.antwort, self.busy, self.history, self.gesendet = antwort, False, [], []
        self.spur_name = "Preisfinder"

    def submit(self, text, images=None):
        self.gesendet.append(text)
        self.history.append({"role": "user", "text": text})
        self.history.append({"role": "assistant", "text": self.antwort})
        return {"ok": True}

    def stop(self):
        pass


class _Server:
    def __init__(self, antwort=""):
        self.lanes: dict = {}
        self.antwort = antwort
        self.angelegt = 0

    def lane_neu(self, spur, name=""):
        self.angelegt += 1
        self.lanes[spur] = _Spur(self.antwort)
        return self.lanes[spur]

    def lane_schliessen(self, spur):
        self.lanes.pop(spur, None)


MATERIAL_ERG = S.Ergebnis(
    anfrage="Samsung 990 Pro 2TB",
    treffer=[{"titel": "Mindfactory", "url": "https://www.mindfactory.de/product/123", "text": ""}],
    seiten=[_seite("https://www.mindfactory.de/product/123", 149.9, auszug="149,90 \u20ac"),
            _seite("https://www.alternate.de/x", 152.0)])


def _gehirn_json(angebote, **mehr) -> str:
    daten = {"kategorie": "pc", "produkt": {"name": "Samsung 990 PRO 2TB", "hersteller": "Samsung"},
             "angebote": angebote, "hinweise": ["Es gibt auch eine Variante mit K\u00fchlk\u00f6rper."]}
    daten.update(mehr)
    return "Hier das Ergebnis.\n```json\n" + json.dumps(daten, ensure_ascii=False) + "\n```"


ECHT = [{"shop": "Mindfactory", "link": "https://www.mindfactory.de/product/123", "preis": 149.9, "versand": 4.99},
        {"shop": "Alternate", "link": "https://www.alternate.de/x", "preis": 152.0, "versand": 0}]
ERFUNDEN = [{"shop": "Mega-Billig", "link": "https://mega-billig-ssd-outlet.top/deal", "preis": 59.0}]


def _pf(tmp_path, schnell, einmal=None, server=None, **kw):
    kw.setdefault("im_thread", False)
    kw.setdefault("schritt", 0.01)
    return F.Preisfinder(server if server is not None else _Server(), root=tmp_path, schnell_fn=schnell,
                         einmal_fn=einmal, **kw)


def _schnell(*ergebnisse, gefragt=None):
    folge = list(ergebnisse)

    def fn(anfrage, abbruch=None, melde=None):
        if gefragt is not None:
            gefragt.append(anfrage)
        if melde:
            melde(f"Sucht im Netz \u2013 \u201e{anfrage}\u201c")
        return folge.pop(0) if len(folge) > 1 else folge[0]
    return fn


def test_schnellweg_fertig_in_einem_aufruf_ohne_werkzeug_runden(tmp_path):
    aufrufe, zustaende = [], []
    server = _Server(antwort="die gruendliche Spur darf hier gar nicht gefragt werden")

    def einmal(system, prompt, on_text):
        aufrufe.append((system, prompt))
        on_text("Hier")
        zustaende.append(pf.zustand())
        return _gehirn_json(ECHT + ERFUNDEN)

    pf = _pf(tmp_path, _schnell(MATERIAL_ERG), einmal, server=server)
    r = pf.suchen_starten("Samsung 990 Pro 2TB")
    assert r["ok"]
    s = pf.zustand()["suche"]
    assert s["status"] == "fertig" and s["produkt"]["name"] == "Samsung 990 PRO 2TB"
    links = [a["link"] for a in s["angebote"]]
    assert links == ["https://www.alternate.de/x", "https://www.mindfactory.de/product/123"]   # erfunden: weg
    assert [a["gesamt"] for a in s["angebote"]] == [152.0, 154.89]                           # nach Gesamtpreis
    assert len(aufrufe) == 1 and server.angelegt == 0         # kein einziger Werkzeug-Umweg ueber die Spur
    system, prompt = aufrufe[0]
    assert "NUR DATEN" in system and "genauer_suchen" in system and "```json" in system
    assert "<<<MATERIAL" in prompt and "https://www.mindfactory.de/product/123" in prompt
    assert prompt.startswith("Suche: Samsung 990 Pro 2TB")
    z = zustaende[0]
    assert z["laeuft"] and z["auftrag"]["schreibt"] is True
    assert z["auftrag"]["schritte"][0].startswith("Sucht im Netz")
    assert "Nova pr\u00fcft die Treffer" in z["auftrag"]["schritte"][-1]
    assert pf.zustand()["auftrag"] is None


def test_ungenaue_anfrage_zweite_gezielte_suche(tmp_path):
    gefragt = []
    erste = S.Ergebnis(anfrage="Minigun Blaster", treffer=[{"titel": "Liste", "url": "https://liste.de/s"}],
                       seiten=[S.Seite(url="https://liste.de/s", auszug="ab 47 \u20ac")])
    antworten = [_gehirn_json([], genauer_suchen="Nerf Elite Titan CS-50",
                              hinweise=["Mehrdeutig."]), _gehirn_json(ECHT)]
    pf = _pf(tmp_path, _schnell(erste, MATERIAL_ERG, gefragt=gefragt), lambda sy, pr, cb: antworten.pop(0))
    pf.suchen_starten("Minigun Blaster")
    s = pf.zustand()["suche"]
    assert gefragt == ["Minigun Blaster", "Nerf Elite Titan CS-50"]
    assert s["status"] == "fertig" and len(s["angebote"]) == 2
    assert s["hinweise"][0].startswith("Gezielt gesucht nach \u201eNerf Elite Titan CS-50\u201c")
    assert s["anfrage"] == "Minigun Blaster"


def test_nur_erfundene_links_dann_gruendliche_spur_mit_notiz(tmp_path):
    from tests.test_preisfinder import _antwort

    server = _Server(antwort=_antwort())
    pf = _pf(tmp_path, _schnell(MATERIAL_ERG), lambda sy, pr, cb: _gehirn_json(ERFUNDEN), server=server)
    pf.suchen_starten("Samsung 990 Pro 2TB")
    spur = server.lanes[F.SPUR]
    assert len(spur.gesendet) == 1
    text = spur.gesendet[0]
    assert "Preisfinder-Auftrag" in text and "Schnellsuche hat schon 2 Seiten gelesen" in text
    assert "https://www.mindfactory.de/product/123" in text and "nicht noch einmal" in text
    s = pf.zustand()["suche"]
    assert s["status"] == "fertig" and s["angebote"]           # Ergebnis der gruendlichen Spur


def test_ohne_treffer_gleich_zur_spur_ohne_gehirn_aufruf(tmp_path):
    from tests.test_preisfinder import _antwort

    server = _Server(antwort=_antwort())
    gerufen = []
    leer = S.Ergebnis(anfrage="x")
    pf = _pf(tmp_path, _schnell(leer), lambda *a: gerufen.append(a) or "", server=server)
    pf.suchen_starten("Nischenteil 4711")
    assert gerufen == [] and len(server.lanes[F.SPUR].gesendet) == 1
    assert pf.zustand()["suche"]["status"] == "fertig"


def test_gehirn_ohne_json_oder_kaputter_schnellweg_dann_gruendlich(tmp_path):
    from tests.test_preisfinder import _antwort

    server = _Server(antwort=_antwort())
    pf = _pf(tmp_path, _schnell(MATERIAL_ERG), lambda *a: "", server=server)
    pf.suchen_starten("Samsung 990 Pro 2TB")
    assert pf.zustand()["suche"]["status"] == "fertig" and len(server.lanes[F.SPUR].gesendet) == 1

    def kaputt(anfrage, abbruch=None, melde=None):
        raise ValueError("unerwartet")

    server2 = _Server(antwort=_antwort())
    pf2 = _pf(tmp_path / "b", kaputt, lambda *a: "", server=server2)
    pf2.suchen_starten("Samsung 990 Pro 2TB")
    assert pf2.zustand()["suche"]["status"] == "fertig" and len(server2.lanes[F.SPUR].gesendet) == 1


def test_stopp_waehrend_des_gehirn_aufrufs(tmp_path):
    def einmal(system, prompt, on_text):
        pf.stoppen()
        return _gehirn_json(ECHT)

    server = _Server(antwort="nie")
    pf = _pf(tmp_path, _schnell(MATERIAL_ERG), einmal, server=server)
    pf.suchen_starten("Samsung 990 Pro 2TB")
    s = pf.zustand()["suche"]
    assert s["status"] == "abgebrochen" and not s["angebote"]
    assert F.SPUR not in server.lanes or not server.lanes[F.SPUR].gesendet


# ------------------------------------------------------------------ echtes _einmal ueber das Gehirn der Spur
class _Gehirn:
    """Wie ein Anbieter: schnell_schreiben streamt; cancel() bricht ab (Abgebrochen, wie im echten Gehirn)."""

    def __init__(self, antwort="", blockieren=False):
        self.antwort, self.blockieren = antwort, blockieren
        self.cancel_event = threading.Event()
        self.cancel_event.set()                   # von einem frueheren Stopp - muss vor dem Aufruf weg
        self.gerufen = threading.Event()
        self.client = object()
        self.aufrufe = []

    def schnell_schreiben(self, system, prompt, on_text=None, max_tokens=1500):
        assert not self.cancel_event.is_set()
        self.aufrufe.append((system, prompt, max_tokens))
        self.gerufen.set()
        if self.blockieren:
            for _ in range(400):
                if self.cancel_event.is_set():
                    raise Abgebrochen()
                time.sleep(0.01)
        if on_text:
            on_text(self.antwort[:5])
        return self.antwort

    def cancel(self):
        self.cancel_event.set()


class _SpurMitGehirn(_Spur):
    def __init__(self, antwort, gehirn):
        super().__init__(antwort)
        self.brain = type("B", (), {"provider": gehirn})()


class _ServerMitGehirn(_Server):
    def __init__(self, gehirn, antwort=""):
        super().__init__(antwort)
        self.gehirn = gehirn

    def lane_neu(self, spur, name=""):
        self.angelegt += 1
        self.lanes[spur] = _SpurMitGehirn(self.antwort, self.gehirn)
        return self.lanes[spur]


def test_einmal_nutzt_das_gehirn_der_spur_und_legt_sie_nur_einmal_an(tmp_path):
    gehirn = _Gehirn(antwort=_gehirn_json(ECHT))
    server = _ServerMitGehirn(gehirn)
    pf = _pf(tmp_path, _schnell(MATERIAL_ERG), None, server=server)
    pf.suchen_starten("Samsung 990 Pro 2TB")
    assert pf.zustand()["suche"]["status"] == "fertig"
    assert len(gehirn.aufrufe) == 1 and gehirn.aufrufe[0][2] >= 3000
    assert server.angelegt == 1 and not server.lanes[F.SPUR].gesendet   # vorgewaermt, aber nie Werkzeug-Runden


def test_stopp_bricht_den_laufenden_gehirn_aufruf_sofort_ab(tmp_path):
    gehirn = _Gehirn(antwort=_gehirn_json(ECHT), blockieren=True)
    pf = _pf(tmp_path, _schnell(MATERIAL_ERG), None, server=_ServerMitGehirn(gehirn), im_thread=True)
    pf.suchen_starten("Samsung 990 Pro 2TB")
    assert gehirn.gerufen.wait(3)
    t0 = time.monotonic()
    pf.stoppen()
    for _ in range(200):
        if pf.zustand()["auftrag"] is None:
            break
        time.sleep(0.01)
    assert time.monotonic() - t0 < 1.5
    assert pf.zustand()["suche"]["status"] == "abgebrochen"


def test_server_preisfinder_hat_den_schnellweg_tests_nicht():
    pf = F.fuer_server(type("Srv", (), {"lanes": {}, "controller": None, "hub": None})())
    assert pf._schnell_fn is S.schnellsuche
    assert F.Preisfinder(None)._schnell_fn is None               # Standard: aus (Tests gehen nie ins Netz)


@pytest.mark.parametrize("such,erwartet", [("Minigun Blaster", False), ("Nerf Titan", True)])
def test_auftrag_text_nennt_die_gezielte_suche(such, erwartet):
    system, prompt = F.schnell_auftrag("Minigun Blaster", such, "Spielzeug", "Farbe: rot", "MAT")
    assert ("Gezielte zweite Suche nach: Nerf Titan" in prompt) is erwartet
    assert "Farbe: rot" in prompt and "<<<MATERIAL\nMAT\nMATERIAL>>>" in prompt


def test_seiten_text_richtig_dekodiert_auch_ohne_zeichensatz_im_kopf():
    utf8 = "<html><head><meta charset='utf-8'></head><body>Gr\u00fc\u00dfe 9,99 \u20ac</body></html>".encode("utf-8")
    assert "Gr\u00fc\u00dfe 9,99 \u20ac" in S.dekodieren(utf8, "text/html")      # requests haette latin-1 geraten
    latin = '<meta http-equiv="Content-Type" content="text/html; charset=iso-8859-1">K\u00e4se'.encode("latin-1")
    assert S.dekodieren(latin, "text/html").endswith("K\u00e4se")
    assert S.dekodieren("\u00e4".encode("cp1252"), "text/html; charset=windows-1252") == "\u00e4"
    assert S.dekodieren(b"\xff\xfe kaputt", "text/html; charset=gibtsnicht") .endswith("kaputt")   # nie Absturz
