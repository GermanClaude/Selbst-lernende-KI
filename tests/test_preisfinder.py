"""Preisfinder (Wunschliste 17): eigener Chat fuer Preisvergleiche. Ohne Netz und ohne echtes Gehirn - die Chat-Spur
ist ein kleiner Stellvertreter, der vorbereitete Antworten liefert."""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

import pytest

from assistant import preisfinder as F

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64

ERGEBNIS = {
    "kategorie": "pc",
    "produkt": {
        "name": "Samsung 990 PRO 2TB", "hersteller": "Samsung", "modell": "990 PRO", "artikelnummer": "MZ-V9P2T0BW",
        "ean": "8806094215038", "kurzbeschreibung": "Sehr schnelle NVMe-SSD fuer PC und PS5.",
        "masse": "80 x 22 x 2,3 mm", "gewicht": "9 g",
        "wichtigste_daten": {"Kapazit\u00e4t": "2 TB", "Schnittstelle": "PCIe 4.0 x4", "Lesen": "7450 MB/s"},
        "bild_urls": ["https://img.example-cdn.de/ssd.jpg", "http://unsicher.de/b.jpg", "javascript:alert(1)",
                      "https://img.example-cdn.de/ssd2.png"],
    },
    "angebote": [
        {"shop": "Mindfactory", "link": "https://www.mindfactory.de/product/123", "preis": "149,90 \u20ac",
         "versand": "4,99 \u20ac", "verfuegbarkeit": "sofort lieferbar", "lieferzeit_tage": 2, "zustand": "neu",
         "shop_bewertung": "4,7/5"},
        {"shop": "Alternate", "link": "https://www.alternate.de/x", "preis": 152.0, "versand": "kostenlos",
         "verfuegbarkeit": "auf Lager", "zustand": "Neuware", "shop_bewertung": 92},
        {"shop": "Mega-Billig", "link": "https://mega-billig-ssd-outlet.top/deal", "preis": 59.0, "versand": 0,
         "verfuegbarkeit": "lieferbar in 1-3 Werktagen", "zustand": "neu"},
        {"shop": "eBay", "link": "https://www.ebay.de/itm/1", "preis": 120, "versand": "5,00",
         "zustand": "gebraucht", "verfuegbarkeit": "nicht mehr verf\u00fcgbar"},
        {"shop": "Boeser Link", "link": "javascript:alert(1)", "preis": 155.5},
        {"shop": "Ohne Preis", "link": "https://shop.de/x", "preis": None},
    ],
    "filter": [{"name": "Kapazit\u00e4t", "werte": ["1 TB", "2 TB", "4 TB"]},
               {"name": "Farbe des Kuehlers", "werte": ["schwarz"]}],
    "hinweise": ["Es gibt auch eine Variante mit K\u00fchlk\u00f6rper."],
}


def _antwort(daten=ERGEBNIS, vorne="Hier ist mein Ergebnis.") -> str:
    return vorne + "\n\n```json\n" + json.dumps(daten, ensure_ascii=False, indent=1) + "\n```"


# ------------------------------------------------------------------ Stellvertreter fuer Server und Spur
class _Spur:
    """Wie ein Controller einer Chat-Spur: submit -> Verlauf; die Antwort kommt aus 'skript'."""

    def __init__(self, name, skript, verzoegerung=0.0):
        self.spur_name, self.busy, self.history, self.gesendet = name, False, [], []
        self.skript, self.verzoegerung, self.gestoppt = skript, verzoegerung, False

    def submit(self, text, images=None):
        self.gesendet.append(text)
        self.history.append({"role": "user", "text": text})
        antwort = self.skript(text) if callable(self.skript) else self.skript
        if self.verzoegerung:
            self.busy = True

            def spaeter():
                time.sleep(self.verzoegerung)
                if not self.gestoppt:
                    self.history.append({"role": "assistant", "text": antwort})
                self.busy = False

            threading.Thread(target=spaeter, daemon=True).start()
        elif isinstance(antwort, dict):
            self.history.append(antwort)
        elif antwort is not None:
            self.history.append({"role": "assistant", "text": antwort})
        return {"ok": True}

    def stop(self):
        self.gestoppt = True
        self.history.append({"role": "assistant", "text": "halb fertig\n\n*(angehalten)*"})


class _Server:
    def __init__(self, skript=None, verzoegerung=0.0, voll=False):
        self.lanes = {"haupt": _Spur("Haupt", "")}
        self.skript = skript if skript is not None else _antwort()
        self.verzoegerung, self.voll, self.neu_angelegt, self.geschlossen = verzoegerung, voll, 0, 0

    def lane_neu(self, spur, name=""):
        if self.voll:
            return None
        self.neu_angelegt += 1
        self.lanes[spur] = _Spur(name, self.skript, self.verzoegerung)
        return self.lanes[spur]

    def lane_schliessen(self, spur):
        self.geschlossen += 1
        self.lanes.pop(spur, None)


def _pf(tmp_path, server=None, **kw) -> F.Preisfinder:
    kw.setdefault("im_thread", False)
    kw.setdefault("schritt", 0.01)
    return F.Preisfinder(server if server is not None else _Server(), root=tmp_path, **kw)


# ------------------------------------------------------------------ Antwort lesen
def test_json_aus_codeblock_und_text_drumherum():
    roh = F.antwort_parsen(_antwort())
    assert roh["produkt"]["name"] == "Samsung 990 PRO 2TB" and len(roh["angebote"]) == 6


def test_json_robust_ohne_codeblock_mit_komma_am_ende_und_klammern_im_text():
    text = ('Ich habe {viel} gefunden: {"produkt": {"name": "X {Sonder}"}, "angebote": [{"shop": "a.de", '
            '"preis": 10,},], } - viel Spass')
    roh = F.antwort_parsen(text)
    assert roh is not None and roh["produkt"]["name"] == "X {Sonder}" and roh["angebote"][0]["preis"] == 10


def test_json_letzter_passender_block_gewinnt_und_ohne_json_none():
    zwei = _antwort({"angebote": [{"shop": "alt.de", "preis": 1}]}) + "\nKorrektur:\n" + _antwort(
        {"angebote": [{"shop": "neu.de", "preis": 2}]})
    assert F.antwort_parsen(zwei)["angebote"][0]["shop"] == "neu.de"
    assert F.antwort_parsen("Leider nichts gefunden.") is None
    assert F.antwort_parsen('```json\n{"empfehlung": {"titel": "T"}}\n```', schluessel=("empfehlung",))[
        "empfehlung"]["titel"] == "T"


# ------------------------------------------------------------------ Aufbereiten
def test_aufbereiten_prueft_preise_links_bilder_und_sortiert_nach_gesamtpreis():
    e = F.aufbereiten(F.antwort_parsen(_antwort()), "990 pro 2tb")
    a = e["angebote"]
    assert [x["shop"] for x in a] == ["Mega-Billig", "eBay", "Alternate", "Mindfactory", "Boeser Link"]
    assert [x["nr"] for x in a] == [0, 1, 2, 3, 4]
    mf = next(x for x in a if x["shop"] == "Mindfactory")
    assert (mf["preis"], mf["versand"], mf["gesamt"], mf["shop_bewertung"]) == (149.9, 4.99, 154.89, 4.7)
    alt = next(x for x in a if x["shop"] == "Alternate")
    assert alt["versand"] == 0.0 and alt["gesamt"] == 152.0 and alt["zustand"] == "neu" and alt["shop_bewertung"] == 4.6
    boese = next(x for x in a if x["shop"] == "Boeser Link")
    assert boese["link"] == ""                                   # javascript: fliegt raus, Angebot bleibt ohne Knopf
    billig = a[0]
    assert billig["vertrauen"] == "vorsicht" and billig.get("auffaellig") and billig["guenstigster"]
    assert any("billig" in w for w in billig["warnungen"])
    assert billig["lieferzeit_tage"] == 3 and billig["lieferbar"] is True
    ebay = next(x for x in a if x["shop"] == "eBay")
    assert ebay["zustand"] == "gebraucht" and ebay["lieferbar"] is False and not ebay.get("auffaellig")
    tipp = [x["shop"] for x in a if x["tipp"]]
    assert tipp == ["Alternate"]          # guenstigstes ohne Warnsignal (Billig-Shop + nicht lieferbar zaehlen nicht)
    assert e["produkt"]["bild_urls"] == ["https://img.example-cdn.de/ssd.jpg", "https://img.example-cdn.de/ssd2.png"]
    assert e["kategorie"] == "pc" and e["notiz"] == ""


def test_tipp_bevorzugt_neuware_und_warnung_in_deutscher_schreibweise():
    a = F.angebote_pruefen([
        {"shop": "gebraucht.de", "link": "https://gebraucht.de/1", "preis": 900, "zustand": "gebraucht"},
        {"shop": "neu.de", "link": "https://neu.de/1", "preis": 1000, "zustand": "neu"},
        {"shop": "b.de", "link": "https://b.de/1", "preis": 1100},
        {"shop": "fake.top", "link": "https://fake.top/1", "preis": 300},
    ])
    assert [x["shop"] for x in a if x["tipp"]] == ["neu.de"]
    assert "\u00fcblich um 950,00 \u20ac" in " ".join(next(x for x in a if x["shop"] == "fake.top")["warnungen"])
    assert F._geld(1234.5) == "1.234,50 \u20ac" and F._geld(3, "USD") == "3,00 USD"
    nur_gebraucht = F.angebote_pruefen([{"shop": "g.de", "link": "https://g.de/1", "preis": 5, "zustand": "gebraucht"}])
    assert nur_gebraucht[0]["tipp"]


def test_aufbereiten_ohne_json_zieht_angebote_aus_dem_text():
    text = "Gefunden: shop-eins.de 129,99 \u20ac und www.zweiter-shop.de fuer 119,00 EUR."
    e = F.aufbereiten(None, "Kopfhoerer", text=text)
    assert [x["gesamt"] for x in e["angebote"]] == [119.0, 129.99]
    assert e["angebote"][0]["link"].startswith("https://")
    assert any("aus Novas Text" in h for h in e["hinweise"])
    assert e["kategorie"] == "elektronik"


@pytest.mark.parametrize("url,ok", [
    ("https://shop.de/a?b=1", True), ("http://shop.de/a", True), ("javascript:alert(1)", False),
    ("file:///C:/x", False), ("https://user@shop.de/", False), ("https://127.0.0.1/x", False),
    ("https://localhost/x", False), ("https://router.fritz.box/", False), ("https://sh\u00f6p.de/", False),
    ("https://shop.de/ a", False), (" https://shop.de", False), ("https://shop.de/\nx", False), ("ftp://shop.de", False),
])
def test_link_ok(url, ok):
    assert F.link_ok(url) is ok


def test_bild_url_nur_https():
    assert F.bild_url_ok("https://cdn.shop.de/a.jpg")
    assert not F.bild_url_ok("http://cdn.shop.de/a.jpg")


# ------------------------------------------------------------------ Kategorien und Filter
@pytest.mark.parametrize("text,kat", [
    ("Samsung 990 Pro 2TB SSD", "pc"), ("Akku Rasenm\u00e4her", "garten"), ("Kaffeebohnen 1kg", "lebensmittel"),
    ("Nike Laufschuhe Herren", "sport"), ("Harry Potter Taschenbuch", "medien"), ("LEGO Technic Porsche", "spielzeug"),
    ("Ramen Nudeln", "lebensmittel"), ("Kaffeevollautomat DeLonghi", "haushalt"), ("Fernseher 55 Zoll", "elektronik"),
    ("Winterjacke Damen", "mode"), ("irgendwas Seltenes", "allgemein"), ("Samsung 990 Pro 2 TB", "pc"),
    ("WD Black 4TB", "pc"), ("Mangold", "allgemein"),
])
def test_kategorie_erkennen(text, kat):
    assert F.kategorie_erkennen(text) == kat


def test_kataloge_haben_alle_warenarten_und_gemeinsame_filter():
    ids = [k["id"] for k in F.kategorien_liste()]
    for pflicht in ("pc", "elektronik", "haushalt", "garten", "lebensmittel", "mode", "spielzeug", "medien", "sport"):
        assert pflicht in ids
    for k in F.kategorien_liste():
        fids = {d["id"] for d in k["filter"]}
        assert {"preis", "hersteller", "artikelnummer", "zustand", "lieferzeit", "versandfrei", "shop_bewertung",
                "serioes"} <= fids
        if k["id"] != "allgemein":
            assert len(fids) >= 12
        for d in k["filter"]:
            assert d["art"] in ("spanne", "min", "max", "auswahl", "schalter", "text")


def _ergebnis():
    return F.aufbereiten(F.antwort_parsen(_antwort()), "990 pro")


def test_filter_wirken_lokal():
    e = _ergebnis()
    a, p = e["angebote"], e["produkt"]
    f = F.filtern(a, p, {"preis": {"min": 100, "max": 153}}, "pc")
    assert sorted(x["shop"] for x in f["angebote"]) == ["Alternate", "eBay"] and f["ausgeblendet"] == 3
    assert F.filtern(a, p, {"versandfrei": True}, "pc")["angebote"][0]["shop"] == "Mega-Billig"
    neu = F.filtern(a, p, {"zustand": ["neu"]}, "pc")
    assert "eBay" not in [x["shop"] for x in neu["angebote"]]
    assert any(x["shop"] == "Boeser Link" and "Zustand" in x["ungeprueft"] for x in neu["angebote"])  # unbekannt
    assert [x["shop"] for x in F.filtern(a, p, {"serioes": True}, "pc")["angebote"]] == [
        x["shop"] for x in a if x["vertrauen"] == "gut"]
    assert all(x["lieferbar"] for x in F.filtern(a, p, {"lieferbar": True}, "pc")["angebote"]
               if x["lieferbar"] is not None)
    bew = {x["shop"]: x for x in F.filtern(a, p, {"shop_bewertung": 4.65}, "pc")["angebote"]}
    assert "Mindfactory" in bew and "Alternate" not in bew                     # 4,7 Sterne ja, 92 % = 4,6 nein
    assert bew["Mega-Billig"]["ungeprueft"] == ["Shop-Bewertung mindestens"]  # ohne Angabe: bleibt, als ungeprueft


def test_filter_aus_produktdaten_und_nachfrage_wenn_nichts_passt():
    e = _ergebnis()
    a, p = e["angebote"], e["produkt"]
    zwei = F.filtern(a, p, {"kapazitaet": ["2 TB"]}, "pc")          # steht in den Produktdaten -> alle passen
    assert len(zwei["angebote"]) == len(a) and not zwei["nachfrage"]
    vier = F.filtern(a, p, {"kapazitaet": ["4 TB"]}, "pc")          # nichts passt -> gezielt nachfragen
    assert vier["angebote"] == [] and vier["nachfrage"][0]["titel"].startswith("Kapazit")
    assert F.filtern(a, p, {"lesen": 7000}, "pc")["angebote"]       # 7450 MB/s >= 7000
    garantie = F.filtern(a, p, {"garantie": 5}, "pc")                # nirgends angegeben -> nur Nachfrage
    assert len(garantie["angebote"]) == len(a) and garantie["nachfrage"][0]["wert"] == "mindestens 5 Jahre"
    assert F.filtern(a, p, {"artikelnummer": "mz-v9p2t0bw"}, "pc")["angebote"]
    assert F.filtern([], p, {"garantie": 5}, "pc")["nachfrage"]      # ohne Angebote: alles nachfragen


def test_filter_definitionen_mit_werten_und_vorschlaegen():
    e = _ergebnis()
    defs = {d["id"]: d for d in F.filter_definitionen("pc", e["angebote"], e["produkt"], e["filter_vorschlaege"])}
    assert defs["kapazitaet"]["optionen"][:1] == ["2 TB"] and "4 TB" in defs["kapazitaet"]["optionen"]
    assert defs["kapazitaet"]["pruefbar"] and not defs["garantie"]["pruefbar"]
    assert "Samsung" in defs["hersteller"]["optionen"]
    assert "x_farbe_des_kuehlers" in defs and defs["x_farbe_des_kuehlers"]["vorschlag"]


def test_werte_saeubern_und_wuensche_text():
    w = F.werte_saeubern({"preis": {"max": "200"}, "zustand": ["neu", {"x": 1}], "versandfrei": True,
                          "BOESE KEY": 1, "text": "  ", "farbe": "x" * 500})
    assert w == {"preis": {"max": 200.0}, "zustand": ["neu"], "versandfrei": True, "farbe": "x" * 100}
    satz = F.wuensche_aus_filtern({"preis": {"min": 100, "max": 200}, "zustand": ["neu"], "versandfrei": True}, "pc")
    assert "Preis inkl. Versand: von 100 bis 200 \u20ac" in satz and "Zustand: neu" in satz and "Versandkostenfrei: ja" in satz


# ------------------------------------------------------------------ Die Zentrale mit Spur
def test_suche_ueber_eigene_spur_mit_auftragskopf(tmp_path):
    server = _Server()
    pf = _pf(tmp_path, server)
    r = pf.aktion({"aktion": "suchen", "anfrage": "Samsung 990 Pro 2TB", "filter": {"preis": {"max": 200}}})
    assert r["ok"] and r["kategorie"] == "pc"
    spur = server.lanes[F.SPUR]
    assert spur.spur_name == F.SPUR_NAME
    text = spur.gesendet[0]
    assert re.match(r"^\[Preisfinder-Auftrag [0-9a-f]{8}\] Du arbeitest jetzt als Novas PREISFINDER", text)
    assert "NIEMALS kaufen" in text and "```json" in text and text.endswith("Suche: Samsung 990 Pro 2TB")
    assert "Preis inkl. Versand: h\u00f6chstens 200 \u20ac" in text
    z = pf.zustand()
    assert z["aktiv"] and not z["laeuft"] and z["suche"]["status"] == "fertig"
    s = z["suche"]
    assert s["produkt"]["name"] == "Samsung 990 PRO 2TB" and s["produkt"]["bilder"] == 2
    assert "bild_urls" not in s["produkt"]                       # die Seite bekommt nur den Weg ueber den Server
    assert s["anzahl"] == 5 and s["ausgeblendet"] == 0           # Filter max 200 laesst alle durch
    assert z["verlauf"][0]["ab"] == 59.0 and z["verlauf"][0]["anfrage"] == "Samsung 990 Pro 2TB"
    assert [k["id"] for k in z["kategorien"]][0] == "pc"
    assert pf.zustand(seit=z["stand"]) == {**{k: pf.zustand(seit=z["stand"])[k] for k in
                                              ("ok", "aktiv", "stand", "laeuft", "auftrag")}, "unveraendert": True}


def test_neue_suche_beginnt_in_frischer_spur(tmp_path):
    server = _Server()
    pf = _pf(tmp_path, server)
    pf.aktion({"aktion": "suchen", "anfrage": "SSD"})
    pf.aktion({"aktion": "suchen", "anfrage": "Rasenmaeher"})
    assert server.neu_angelegt == 2 and server.geschlossen == 1
    assert len(server.lanes[F.SPUR].gesendet) == 1


def test_abgeschaltet_startet_keine_spur_und_schliesst_eine_offene(tmp_path):
    server = _Server()
    an = {"wert": True}
    pf = _pf(tmp_path, server, aktiv_fn=lambda: an["wert"])
    pf.aktion({"aktion": "suchen", "anfrage": "SSD"})
    assert F.SPUR in server.lanes
    an["wert"] = False
    r = pf.aktion({"aktion": "suchen", "anfrage": "SSD"})
    assert not r["ok"] and r["aus"] and "ausgeschaltet" in r["error"]
    z = pf.zustand()
    assert z["aktiv"] is False and "Einstellungen" in z["hinweis"]
    assert F.SPUR not in server.lanes
    assert not pf.aktion({"aktion": "empfehlung", "id": z["suche"]["id"]})["ok"]


def test_zu_viele_chats_und_fehler_der_spur(tmp_path):
    pf = _pf(tmp_path, _Server(voll=True))
    pf.aktion({"aktion": "suchen", "anfrage": "SSD"})
    s = pf.zustand()["suche"]
    assert s["status"] == "fehler" and "zu viele Chats" in s["fehler"]
    pf2 = _pf(tmp_path / "b", _Server(skript={"role": "error", "text": "Kein Guthaben mehr beim Anbieter."}))
    pf2.aktion({"aktion": "suchen", "anfrage": "SSD"})
    assert pf2.zustand()["suche"]["fehler"] == "Kein Guthaben mehr beim Anbieter."


def test_nur_ein_auftrag_gleichzeitig_und_stopp(tmp_path):
    server = _Server(verzoegerung=5.0)
    pf = _pf(tmp_path, server, im_thread=True)
    assert pf.aktion({"aktion": "suchen", "anfrage": "SSD"})["ok"]
    r = pf.aktion({"aktion": "suchen", "anfrage": "Noch was"})
    assert not r["ok"] and "besch\u00e4ftigt" in r["error"]
    for _ in range(200):
        if server.lanes.get(F.SPUR) and server.lanes[F.SPUR].busy:
            break
        time.sleep(0.01)
    assert pf.zustand()["laeuft"]
    pf.aktion({"aktion": "stopp"})
    for _ in range(300):
        if not pf.zustand()["laeuft"]:
            break
        time.sleep(0.01)
    s = pf.zustand()["suche"]
    assert s["status"] == "abgebrochen" and server.lanes[F.SPUR].gestoppt


def test_warten_auf_echte_verzoegerung(tmp_path):
    server = _Server(verzoegerung=0.2)
    pf = _pf(tmp_path, server, im_thread=True)
    pf.aktion({"aktion": "suchen", "anfrage": "SSD"})
    for _ in range(300):
        if not pf.zustand()["laeuft"]:
            break
        time.sleep(0.02)
    assert pf.zustand()["suche"]["anzahl"] == 5


def test_nachfrage_mit_filtern(tmp_path):
    erste = {"produkt": {"name": "Samsung 990 PRO"}, "angebote": [{"shop": "a.de", "link": "https://a.de/1", "preis": 100}]}
    zweite = {"produkt": {"name": "Samsung 990 PRO 4TB", "wichtigste_daten": {"Kapazitaet": "4 TB"}},
              "angebote": [{"shop": "b.de", "link": "https://b.de/4tb", "preis": 280, "versand": 0}]}
    antworten = iter([_antwort(erste), _antwort(zweite)])
    server = _Server(skript=lambda text: next(antworten))
    pf = _pf(tmp_path, server)
    sid = pf.aktion({"aktion": "suchen", "anfrage": "990 pro", "kategorie": "pc"})["id"]
    f = pf.aktion({"aktion": "filtern", "id": sid, "filter": {"kapazitaet": ["4 TB"]}})
    assert f["ok"] and f["suche"]["nachfrage"][0]["wert"] == "4 TB"
    r = pf.aktion({"aktion": "nachfragen", "id": sid})
    assert r["ok"]
    text = server.lanes[F.SPUR].gesendet[-1]
    assert "Nachsuche im Preisfinder" in text and "Kapazit\u00e4t / Speicher: 4 TB" in text and '"shop": "a.de"' in text
    s = pf.zustand(suche_id=sid)["suche"]
    assert s["runden"] == 2 and s["angebote"][0]["shop"] == "b.de" and not s["nachfrage"]
    assert s["produkt"]["name"] == "Samsung 990 PRO 4TB" and s["kategorie"] == "pc"
    assert pf.aktion({"aktion": "nachfragen", "id": sid, "filter": {}})["ok"] is False   # ohne Filter keine Nachsuche


def test_persoenliche_empfehlung(tmp_path):
    emp = {"empfehlung": {"titel": "Nimm Alternate", "angebot_nr": 2, "begruendung": "Schnell und serioes.",
                          "alternativen": ["Mindfactory"]}}
    antworten = iter([_antwort(), _antwort(emp, "Meine Empfehlung:")])
    server = _Server(skript=lambda text: next(antworten))
    pf = _pf(tmp_path, server)
    sid = pf.aktion({"aktion": "suchen", "anfrage": "990 pro"})["id"]
    r = pf.aktion({"aktion": "empfehlung", "id": sid, "wuensche": "schnelle Lieferung, nur bekannte Shops"})
    assert r["ok"]
    text = server.lanes[F.SPUR].gesendet[-1]
    assert "Persoenliche Empfehlung" in text and "schnelle Lieferung, nur bekannte Shops" in text and '"nr": 0' in text
    e = pf.zustand(suche_id=sid)["suche"]["empfehlung"]
    assert e["status"] == "fertig" and e["titel"] == "Nimm Alternate" and e["nr"] == 2
    assert e["alternativen"] == ["Mindfactory"] and pf.zustand()["wuensche"].startswith("schnelle")
    ohne_json = iter([_antwort(), "Ich wuerde Alternate nehmen, weil es schnell liefert."])
    pf2 = _pf(tmp_path / "b", _Server(skript=lambda text: next(ohne_json)))
    sid2 = pf2.aktion({"aktion": "suchen", "anfrage": "990 pro"})["id"]
    pf2.aktion({"aktion": "empfehlung", "id": sid2})
    e2 = pf2.zustand(suche_id=sid2)["suche"]["empfehlung"]
    assert e2["begruendung"].startswith("Ich wuerde Alternate") and e2["nr"] is None


def test_zum_shop_nur_bekannte_links(tmp_path):
    geoeffnet = []
    pf = _pf(tmp_path, oeffnen_fn=lambda url: geoeffnet.append(url) or True)
    sid = pf.aktion({"aktion": "suchen", "anfrage": "990 pro"})["id"]
    s = pf.zustand(suche_id=sid)["suche"]
    mf = next(a for a in s["angebote"] if a["shop"] == "Mindfactory")
    assert pf.aktion({"aktion": "oeffnen", "id": sid, "nr": mf["nr"]}) == {"ok": True, "url": mf["link"]}
    boese = next(a for a in s["angebote"] if a["shop"] == "Boeser Link")
    assert not pf.aktion({"aktion": "oeffnen", "id": sid, "nr": boese["nr"]})["ok"]
    assert not pf.aktion({"aktion": "oeffnen", "id": sid, "nr": 99})["ok"]
    assert not pf.aktion({"aktion": "oeffnen", "id": "gibtsnicht", "nr": 0})["ok"]
    assert not pf.aktion({"aktion": "oeffnen", "url": "https://boese.de"})["ok"]
    assert geoeffnet == [mf["link"]]


def test_im_testlauf_oeffnet_kein_echter_browser():
    assert F._im_browser_oeffnen("https://shop.de/") is False


def test_bild_proxy_nur_bilder_aus_dem_ergebnis(tmp_path):
    abrufe = []

    def abruf(url):
        abrufe.append(url)
        return {"https://img.example-cdn.de/ssd.jpg": JPEG, "https://img.example-cdn.de/ssd2.png": b"<svg onload=x>"}[url]

    pf = _pf(tmp_path, bild_abruf=abruf)
    sid = pf.aktion({"aktion": "suchen", "anfrage": "990 pro"})["id"]
    assert pf.bild(sid, 0) == (JPEG, "image/jpeg")
    assert pf.bild(sid, "0") == (JPEG, "image/jpeg") and abrufe.count("https://img.example-cdn.de/ssd.jpg") == 1
    assert pf.bild(sid, 1) is None                    # SVG/HTML wird nie ausgeliefert
    assert pf.bild(sid, 2) is None and pf.bild(sid, -1) is None and pf.bild("x", 0) is None


def test_bild_holen_prueft_typ_groesse_und_adresse():
    assert F.bild_holen("https://cdn.de/a.png", abruf=lambda u: PNG) == (PNG, "image/png")
    assert F.bild_holen("https://cdn.de/a.png", abruf=lambda u: b"<html>") is None
    assert F.bild_holen("https://cdn.de/a.png", abruf=lambda u: PNG + b"\x00" * F.MAX_BILD_BYTES) is None
    assert F.bild_holen("http://cdn.de/a.png", abruf=lambda u: PNG) is None
    assert F.bild_holen("https://127.0.0.1/a.png", abruf=lambda u: PNG) is None

    def kaputt(u):
        raise OSError("weg")

    assert F.bild_holen("https://cdn.de/a.png", abruf=kaputt) is None
    assert F.bild_holen("https://cdn.de/a.png") is None   # im Testlauf nie ins Netz


def test_verlauf_wird_gespeichert_und_beim_neustart_aufgeraeumt(tmp_path):
    pf = _pf(tmp_path)
    sid = pf.aktion({"aktion": "suchen", "anfrage": "990 pro"})["id"]
    pf.aktion({"aktion": "filtern", "id": sid, "filter": {"versandfrei": True}})
    pfad = Path(tmp_path) / "data" / "preisfinder" / "verlauf.json"
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    daten["suchen"][0]["status"] = "laeuft"            # so, als waere Nova mitten in der Suche beendet worden
    pfad.write_text(json.dumps(daten), encoding="utf-8")
    neu = _pf(tmp_path)
    s = neu.zustand(suche_id=sid)["suche"]
    assert s["status"] == "abgebrochen" and s["filter_werte"] == {"versandfrei": True}
    assert s["ausgeblendet"] == 2 and all(a["versand"] == 0 or a["ungeprueft"] == ["Versandkostenfrei"]
                                          for a in s["angebote"])
    for i in range(F.MAX_VERLAUF + 5):
        neu.aktion({"aktion": "suchen", "anfrage": f"Ding {i}"})
    assert len(neu.zustand()["verlauf"]) == F.MAX_VERLAUF
    assert neu.aktion({"aktion": "loeschen", "id": neu.zustand()["verlauf"][0]["id"]})["ok"]
    assert len(neu.zustand()["verlauf"]) == F.MAX_VERLAUF - 1
    assert neu.aktion({"aktion": "verlauf_leeren"})["ok"] and neu.zustand()["verlauf"] == []
    pfad.write_text("{kaputt", encoding="utf-8")
    assert _pf(tmp_path).zustand()["verlauf"] == []     # kaputte Datei: leer beginnen statt abstuerzen


def test_kategorie_wechsel_und_unbekannte_aktion(tmp_path):
    pf = _pf(tmp_path)
    sid = pf.aktion({"aktion": "suchen", "anfrage": "990 pro"})["id"]
    r = pf.aktion({"aktion": "filtern", "id": sid, "filter": {}, "kategorie": "garten"})
    assert r["suche"]["kategorie"] == "garten" and not r["suche"]["kategorie_auto"]
    assert "antrieb" in {d["id"] for d in r["suche"]["filter"]}
    assert not pf.aktion({"aktion": "kaufen"})["ok"]
    assert not pf.aktion({"aktion": "suchen", "anfrage": " "})["ok"]


def test_fenster_eigenes_programmfenster_oder_browser(tmp_path):
    class _Win:
        def __init__(self):
            self.gezeigt, self.groesse = 0, None
            self.events = type("E", (), {"closed": _Ereignis()})()

        def show(self):
            self.gezeigt += 1

        def resize(self, b, h):
            self.groesse = (b, h)

    class _Ereignis:
        def __iadd__(self, fn):
            return self

    geoeffnet = []
    server = _Server()
    server.port, server.token = 1234, "tok"
    server.controller = type("C", (), {"_neues_fenster": lambda self, titel, url: geoeffnet.append((titel, url))
                                       or _Win()})()
    pf = _pf(tmp_path, server)
    assert pf.aktion({"aktion": "fenster"}) == {"ok": True, "fenster": "nativ"}
    assert geoeffnet == [("Nova \u2013 Preisfinder", "http://127.0.0.1:1234/preisfinder?t=tok")]
    assert pf.aktion({"aktion": "fenster"})["fenster"] == "nativ" and pf._fenster.gezeigt == 1
    assert _pf(tmp_path / "b").aktion({"aktion": "fenster"}) == {"ok": True, "fenster": "browser"}


def test_fuer_server_liest_einstellung():
    from types import SimpleNamespace

    cfg = SimpleNamespace(project_root=None, preisfinder=SimpleNamespace(aktiv=False))
    srv = SimpleNamespace(controller=SimpleNamespace(config=cfg), hub=SimpleNamespace(broadcast=lambda ev: None),
                          lanes={})
    pf = F.fuer_server(srv)
    assert pf.aktiv() is False
    cfg.preisfinder.aktiv = True
    assert pf.aktiv() is True
    del cfg.preisfinder
    assert pf.aktiv() is True                            # ohne Einstellung: an (Standard)


def test_oberflaeche_ohne_inline_skript_und_nur_eigene_schnittstellen():
    static = Path(F.__file__).resolve().parent / "app" / "static"
    html = (static / "preisfinder.html").read_text(encoding="utf-8")
    js = (static / "preisfinder.js").read_text(encoding="utf-8")
    assert re.findall(r"<script[^>]*>", html) == ['<script src="/static/preisfinder.js">']   # CSP: script-src 'self'
    assert not re.search(r"\son[a-z]+=", html)                                                 # keine Inline-Handler
    assert "innerHTML" not in js and "eval(" not in js
    pfade = set(re.findall(r"['\"](/api/[a-z/\-]+)", js))
    assert pfade <= {"/api/preisfinder", "/api/preisfinder/bild", "/api/answer", "/api/events"}


def test_modul_ist_reines_ascii():
    roh = Path(F.__file__).read_bytes()
    assert all(b < 128 for b in roh)


def test_warnung_des_gehirns_je_angebot_zeigt_sich_und_verhindert_den_tipp():
    """Echter Test 17.12.2026: Das Gehirn warnte im Hinweistext vor einem Marktplatz-Angebot (Differenzbesteuerung),
    der Code gab genau diesem Angebot trotzdem 'Tipp' - es fehlte ein Feld je Angebot. Jetzt: 'warnung'."""
    a = F.angebote_pruefen([
        {"shop": "eBay (Marktplatz)", "link": "https://www.ebay.de/itm/1", "preis": 399.99, "versand": 6.99,
         "zustand": "neu", "verfuegbarkeit": "lieferbar", "warnung": "Marktplatz-Angebot mit Differenzbesteuerung"},
        {"shop": "Mindfactory", "link": "https://www.mindfactory.de/p/1", "preis": 445.80, "versand": 0,
         "zustand": "neu", "verfuegbarkeit": "lagernd", "warnung": ""},
        {"shop": "Alternate", "link": "https://www.alternate.de/p/1", "preis": 439.0, "versand": 7.99,
         "zustand": "neu", "verfuegbarkeit": "sofort lieferbar"},
    ])
    assert a[0]["shop"] == "eBay (Marktplatz)" and a[0]["guenstigster"] and not a[0]["tipp"]
    assert "Marktplatz-Angebot mit Differenzbesteuerung" in a[0]["warnungen"]
    assert [x["shop"] for x in a if x["tipp"]] == ["Mindfactory"]
    assert a[1]["warnungen"] == []                      # leeres Feld = keine Warnung
    assert '"warnung": ""' in F.SCHEMA and "GENAU DIESEM Angebot" in F._json_regeln()
