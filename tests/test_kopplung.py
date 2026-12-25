"""Live-Kopplung Handy <-> PC: Filter, Schutz des Live-Tors, Gast-Bruecke, Dienst in der App.
Alles nur ueber 127.0.0.1 (kein echtes WLAN, kein Internet) und ohne echte Bildschirmaufnahme."""
from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request

import pytest

from assistant import live_kopplung as lk
from assistant.app.kopplung_dienst import KopplungDienst

SCHLUESSEL = "k" * 43


def _warte(bedingung, sekunden=5.0):
    ende = time.monotonic() + sekunden
    while time.monotonic() < ende:
        if bedingung():
            return True
        time.sleep(0.02)
    return False


def _anfrage(tor, pfad, obj=None, schluessel=SCHLUESSEL, kopf=None):
    daten = json.dumps(obj).encode() if obj is not None else None
    h = {"X-Live-Schluessel": schluessel} if schluessel else {}
    h.update(kopf or {})
    req = urllib.request.Request(f"http://127.0.0.1:{tor.port}{pfad}", data=daten, headers=h,
                                 method="POST" if daten is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), dict(exc.headers)


@pytest.fixture
def tor():
    nachrichten, stopps, gast = [], [], []
    t = lk.LiveTor(SCHLUESSEL, host="127.0.0.1", port=0, bild_quelle=lambda: b"\xff\xd8jpeg",
                   auf_nachricht=lambda text, sofort: nachrichten.append((text, sofort)),
                   auf_stopp=lambda: stopps.append(1), auf_gast_ereignis=gast.append,
                   zustand=lambda: {"beschaeftigt": False})
    t.nachrichten, t.stopps, t.gast_ereignisse = nachrichten, stopps, gast
    t.starten()
    yield t
    t.stoppen()


# ------------------------------------------------------------------ Filter
def test_nur_harmlose_kurze_ereignisse_gehen_raus():
    assert lk.ereignis_fuer_partner({"type": "chunk", "text": "Hallo"}) == {"type": "chunk", "text": "Hallo"}
    assert lk.ereignis_fuer_partner({"type": "user", "text": "x", "images": [{"data": "riesig"}],
                                     "client_id": "geheim"}) == {"type": "user", "text": "x", "bilder": 1}
    assert lk.ereignis_fuer_partner({"type": "user", "text": "", "images": [
        {"url": "/api/bild/h/a.png"}, {"datei": "C:\\Privat\\Steuer.pdf", "name": "Steuer.pdf"}]}) == \
        {"type": "user", "text": "", "bilder": 1, "dateien": 1}
    assert lk.ereignis_fuer_partner({"type": "tool", "name": "datei", "detail": "y" * 900})["detail"].endswith("\u2026")
    assert lk.ereignis_fuer_partner({"type": "chunk", "text": "a", "spur": "zweite"}) is None   # Nebenspur privat
    for privat in ("gedanken", "thinking", "state", "hello", "appearance", "kopplung", "partner"):
        assert lk.ereignis_fuer_partner({"type": privat, "text": "x"}) is None
    bild = lk.ereignis_fuer_partner({"type": "image", "pfad": "C:/Users/x/bild.png", "prompt": "Katze", "anbieter": "Nova"})
    assert bild == {"type": "image", "text": "Katze", "anbieter": "Nova"}                       # kein lokaler Pfad
    assert lk.ereignis_fuer_partner({"type": "bildschirm", "bild": "javascript:alert(1)"}) is None


@pytest.mark.parametrize("ip, erlaubt", [("192.168.1.20", True), ("10.0.0.5", True), ("127.0.0.1", True),
                                          ("::1", True), ("::ffff:192.168.0.2", True), ("fe80::1%eth0", True),
                                          ("8.8.8.8", False), ("2a00:1450::1", False), ("kaputt", False)])
def test_nur_das_eigene_netz(ip, erlaubt):
    assert lk.erlaubter_absender(ip) is erlaubt


def test_link_lesen():
    assert lk.link_lesen(f"http://192.168.1.20:8766/?k={SCHLUESSEL}") == ("http://192.168.1.20:8766", SCHLUESSEL)
    for falsch, teil in ((f"https://192.168.1.20/?k={SCHLUESSEL}", "kein Kopplungs-Link"),
                         (f"http://example.com:8766/?k={SCHLUESSEL}", "eigene WLAN"),
                         ("http://192.168.1.20:8766/?k=kurz", "Schl\u00fcssel")):
        with pytest.raises(lk.KopplungFehler, match=teil):
            lk.link_lesen(falsch)


def test_speichern_laden_loeschen(tmp_path):
    assert lk.laden(tmp_path) == {}
    lk.speichern(tmp_path, {"rolle": "gast", "link": "x"})
    assert lk.laden(tmp_path)["rolle"] == "gast"
    (tmp_path / "data" / lk.DATEI).write_text('{"rolle": "boese"}')
    assert lk.laden(tmp_path) == {}
    lk.loeschen(tmp_path)
    assert not (tmp_path / "data" / lk.DATEI).exists()


# ------------------------------------------------------------------ Live-Tor
def test_ohne_richtigen_schluessel_nichts_und_sperre(tor):
    assert _anfrage(tor, "/", schluessel=None)[0] == 403
    code, html, kopf = _anfrage(tor, "/")
    assert code == 200 and b"Nova live" in html and "frame-ancestors 'none'" in kopf["Content-Security-Policy"]
    assert kopf["Referrer-Policy"] == "no-referrer"
    assert _anfrage(tor, "/kopplung.js", schluessel=None)[0] == 200        # Skript ohne Inhalt darf ohne
    for _ in range(lk.SPERRE_VERSUCHE - 1):                                # der erste ohne Schluessel zaehlt mit
        assert _anfrage(tor, "/zustand", schluessel="falsch" * 8)[0] == 403
    assert _anfrage(tor, "/zustand")[0] == 429                             # jetzt gesperrt - auch mit richtigem
    assert tor.nachrichten == []


def test_nachricht_stopp_und_bildschirm(tor):
    assert _anfrage(tor, "/senden", {"text": "  Mach mal Pause  ", "unterbrechen": True})[0] == 200
    assert tor.nachrichten == [("Mach mal Pause", True)]
    assert _anfrage(tor, "/senden", {"text": "  "})[0] == 400
    assert _anfrage(tor, "/stopp", {})[0] == 200 and tor.stopps == [1]
    code, antwort, _ = _anfrage(tor, "/bildschirm", {"an": True})
    assert code == 200 and json.loads(antwort)["bildschirm"] is True
    code, _, _ = _anfrage(tor, "/senden", {"text": "x" * 70000})
    assert code == 413


def _strom_lesen(tor, pfad, ziel: list, stopp: threading.Event):
    req = urllib.request.Request(f"http://127.0.0.1:{tor.port}{pfad}", headers={"X-Live-Schluessel": SCHLUESSEL})
    with urllib.request.urlopen(req, timeout=10) as r:
        for roh in r:
            zeile = roh.decode().strip()
            if zeile.startswith("data: "):
                ziel.append(json.loads(zeile[6:]))
            if stopp.is_set():
                return


def test_zuschauer_sieht_live_mit_und_bildschirm_nur_auf_wunsch(tor, monkeypatch):
    monkeypatch.setattr(lk, "BILD_TAKT", 0.05)
    tor._stopp.set(); tor._stopp = threading.Event()           # Bildschleife mit kurzem Takt neu starten
    threading.Thread(target=tor._bild_schleife, daemon=True).start()
    ohne, mit, stopp = [], [], threading.Event()
    threading.Thread(target=_strom_lesen, args=(tor, "/ereignisse", ohne, stopp), daemon=True).start()
    threading.Thread(target=_strom_lesen, args=(tor, "/ereignisse?bild=1", mit, stopp), daemon=True).start()
    assert _warte(lambda: len(ohne) >= 1 and len(mit) >= 1 and tor.zuschauer_zahl == 2)
    assert ohne[0]["type"] == "hallo" and ohne[0]["beschaeftigt"] is False
    tor.verteilen({"type": "chunk", "text": "Ich arbeite"})
    tor.verteilen({"type": "gedanken", "text": "geheim"})
    tor.bildschirm(True)
    assert _warte(lambda: any(e["type"] == "bildschirm" for e in mit))
    assert _warte(lambda: any(e.get("text") == "Ich arbeite" for e in ohne))
    assert not any(e["type"] in ("bildschirm", "gedanken") for e in ohne)
    stopp.set()
    tor.bildschirm(False)


# ------------------------------------------------------------------ Gast-Bruecke
def test_gast_und_gastgeber_sehen_sich_und_geben_sich_auftraege(tor):
    vom_pc, auftraege, aenderungen = [], [], []
    gast = lk.GastBruecke(f"http://127.0.0.1:{tor.port}/?k={SCHLUESSEL}", name="Handy",
                          auf_partner_ereignis=vom_pc.append, auf_auftrag=auftraege.append,
                          auf_aenderung=lambda: aenderungen.append(1))
    gast.starten()
    try:
        assert _warte(lambda: gast.verbunden and tor.zuschauer_zahl >= 1)
        tor.verteilen({"type": "tool", "name": "datei_lesen", "detail": "notizen.txt"})
        assert _warte(lambda: any(e.get("name") == "datei_lesen" for e in vom_pc))
        for stueck in ("Hal", "lo ", "PC"):                   # Antwort-Stueckchen werden gebuendelt
            gast.verteilen({"type": "chunk", "text": stueck})
        assert _warte(lambda: any(e.get("text") == "Hallo PC" for e in tor.gast_ereignisse))
        assert tor.gast_verbunden and tor.gast_name == "Handy"
        tor.auftrag_an_gast({"text": "Mach ein Foto", "unterbrechen": False})
        assert _warte(lambda: auftraege == [{"text": "Mach ein Foto", "unterbrechen": False}], 8)
        gast.senden("Bitte speichern", unterbrechen=True)
        assert tor.nachrichten == [("Bitte speichern", True)]
    finally:
        gast.stoppen()


def test_gast_mit_altem_schluessel_meldet_es_verstaendlich(tor):
    gast = lk.GastBruecke(f"http://127.0.0.1:{tor.port}/?k={'z' * 43}")
    gast.starten()
    try:
        assert _warte(lambda: "neu koppeln" in gast.fehler)
        with pytest.raises(lk.KopplungFehler, match="Falscher oder alter"):
            gast.senden("hallo")
    finally:
        gast.stoppen()


# ------------------------------------------------------------------ Dienst in der App
class _Ctl:
    def __init__(self):
        self.nachrichten, self.gestoppt, self.busy = [], 0, False

    def submit(self, text, interrupt=False, images=None, client_id=None):
        self.nachrichten.append((text, interrupt, client_id))
        return {"ok": True}

    def stop(self):
        self.gestoppt += 1


def test_dienst_koppeln_verbinden_eingreifen_trennen(tmp_path, monkeypatch):
    monkeypatch.setattr(lk, "lan_adresse", lambda: "127.0.0.1")
    pc_ctl, handy_ctl = _Ctl(), _Ctl()
    pc_events, handy_events = [], []
    pc = KopplungDienst(tmp_path / "pc", pc_events.append, lambda: pc_ctl, name="PC", port=0, host="127.0.0.1",
                        bild_quelle=None)
    handy = KopplungDienst(tmp_path / "handy", handy_events.append, lambda: handy_ctl, name="Handy")
    try:
        assert pc.zustand() == {"rolle": None, "name": "PC"}
        r = pc.aktion({"aktion": "gastgeber"})
        assert r["ok"] and r["zustand"]["rolle"] == "gastgeber" and "?k=" in r["zustand"]["link"]
        assert r["zustand"]["bildschirm_moeglich"] is False
        ohne = pc.aktion({"aktion": "senden", "text": "Hallo Handy"})         # noch keine Handy-Nova da
        assert not ohne["ok"] and "keine eigene Nova" in ohne["error"]
        assert lk.laden(tmp_path / "pc")["schluessel"] == pc.tor.schluessel
        link = r["zustand"]["link"]

        assert not handy.aktion({"aktion": "verbinden", "link": "http://8.8.8.8:8766/?k=" + "a" * 40})["ok"]
        assert handy.aktion({"aktion": "verbinden", "link": link})["ok"]
        assert _warte(lambda: handy.zustand()["partner_verbunden"])

        # PC -> Handy: was die PC-Nova tut, kommt auf dem Handy als "partner" an
        pc.mithoeren({"type": "chunk", "text": "Ich raeume auf"})
        assert _warte(lambda: any(e["type"] == "partner" and e["ereignis"].get("text") == "Ich raeume auf"
                                  for e in handy_events))
        # Handy -> PC eingreifen
        assert handy.aktion({"aktion": "senden", "text": "Stopp, erst speichern", "unterbrechen": True})["ok"]
        assert pc_ctl.nachrichten == [(lk.VOM_HANDY + "Stopp, erst speichern", True, "live-kopplung")]
        # PC -> Handy Auftrag (erst, wenn die Handy-Nova Auftraege abholt)
        assert _warte(lambda: pc.tor.gast_verbunden)
        assert pc.aktion({"aktion": "senden", "text": "Zeig mir die Fotos"})["ok"]
        assert _warte(lambda: handy_ctl.nachrichten == [(lk.VOM_PC + "Zeig mir die Fotos", False, "live-kopplung")], 8)
        assert pc.aktion({"aktion": "stopp"})["ok"]
        assert _warte(lambda: handy_ctl.gestoppt == 1, 8)
        # Handy -> PC sehen
        handy.mithoeren({"type": "tool", "name": "kamera", "detail": "Foto"})
        assert _warte(lambda: any(e["type"] == "partner" and e["ereignis"].get("name") == "kamera" for e in pc_events))
        assert _warte(lambda: pc.zustand()["partner_verbunden"])
        assert not pc.aktion({"aktion": "senden", "text": " "})["ok"]

        # Neustart der App: die Kopplung kommt von selbst wieder (gleicher Schluessel)
        alter = pc.tor.schluessel
        pc.beenden()
        pc2 = KopplungDienst(tmp_path / "pc", pc_events.append, lambda: pc_ctl, port=0, host="127.0.0.1", bild_quelle=None)
        pc2.autostart()
        assert pc2.tor is not None and pc2.tor.schluessel == alter
        assert pc2.aktion({"aktion": "gastgeber", "neu": True})["zustand"]["link"].split("k=")[1] != alter
        assert pc2.aktion({"aktion": "trennen"})["ok"] and lk.laden(tmp_path / "pc") == {}
        assert pc2.zustand()["rolle"] is None
    finally:
        handy.beenden()
        pc.beenden()


def test_eventhub_mithoerer_zaehlt_nicht_als_fenster_und_stoert_nie():
    from assistant.app.server import EventHub
    hub = EventHub()
    gehoert = []
    hub.mithoerer.append(gehoert.append)
    hub.mithoerer.append(lambda ev: 1 / 0)                  # kaputter Mithoerer darf nichts aufhalten
    q = hub.subscribe()
    hub.broadcast({"type": "chunk", "text": "x"})
    assert gehoert == [{"type": "chunk", "text": "x"}] and json.loads(q.get_nowait())["text"] == "x"
    hub.unsubscribe(q)
    assert hub.connected == 0
