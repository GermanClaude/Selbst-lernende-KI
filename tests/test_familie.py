"""Familien-Verbindung (assistant/familie.py): Einladungscode ueber einen Briefkasten (ntfy-Protokoll), SPAKE2,
verschluesselte Pakete mit Quittung + Wiederholung, Rechte je Person, versionsfest. Ohne Internet: Briefkasten im
Speicher bzw. ein ntfy-Nachbau auf 127.0.0.1."""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import pytest

from assistant import familie as F


KASTEN = "https://briefkasten.test/briefkasten"


class Uhr:
    def __init__(self, t: float = 1_800_000_000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t


def _paar(tmp_path, uhr=None, kasten=None, **kw):
    uhr = uhr or Uhr()
    kasten = kasten or F.SpeicherBriefkasten(uhr)
    ereignisse = {"a": [], "b": []}
    erinnerungen = {"a": [], "b": []}
    auftraege = {"a": [], "b": []}

    def baue(seite, name):
        def erinnerung(von, wann, text, wdh):
            if wann < "2000":
                raise ValueError("kaputt")
            erinnerungen[seite].append((von, wann, text, wdh))
            return f"{wann} {text}"

        def auftrag(cid, von, text, mid, frei):
            auftraege[seite].append((cid, von, text, mid, frei))

        kw.setdefault("server", KASTEN)
        return F.Familie(tmp_path / seite, name_fn=lambda: name, version="1.197.0", briefkasten=kasten, uhr=uhr,
                         ereignis=ereignisse[seite].append, erinnerung=erinnerung, auftrag=auftrag, **kw)

    a, b = baue("a", "Papa"), baue("b", "Mama")
    return a, b, uhr, kasten, ereignisse, erinnerungen, auftraege


def _runden(*novas, n=4):
    for _ in range(n):
        for x in novas:
            x.runde(alles=True)


def _verbinden(a, b):
    code = a.einladen()["code"]
    b.beitreten(code)
    _runden(a, b)
    return code


def _cid(nova, name):
    return nova.finden(name)


# ----------------------------------------------------------------------------------------------- Code
def test_code_form_und_treffpunkt_verraet_kein_passwort():
    code = F.neuer_einladungscode()
    assert len(code) == 14 and code[4] == "-" and code[9] == "-"
    platz, pw = F.code_lesen(code)
    assert F.code_lesen(" " + code.replace("-", " ") + " ") == (platz, pw)
    assert F.treffpunkt(platz) == F.treffpunkt(platz) and pw not in F.treffpunkt(platz)
    assert F.treffpunkt(platz) != F.treffpunkt(str((int(platz) + 1) % 10000).zfill(4))
    with pytest.raises(ValueError):
        F.code_lesen("1234-5678")


def test_briefkasten_nur_https():
    assert F.pruefe_server("https://ntfy.sh/") == "https://ntfy.sh"
    for falsch in ("", "http://example.com"):
        with pytest.raises(ValueError):
            F.pruefe_server(falsch)


# ----------------------------------------------------------------------------------------------- Koppeln
def test_einladen_und_beitreten_verbindet_beide(tmp_path):
    a, b, *_rest, ereignisse, _e, _au = _paar(tmp_path)
    _verbinden(a, b)
    za, zb = a.zustand(), b.zustand()
    assert [k["name"] for k in za["kontakte"]] == ["Mama"]
    assert [k["name"] for k in zb["kontakte"]] == ["Papa"]
    assert za["einladungen"] == [] and zb["beitritt"]["phase"] == "fertig"
    assert a._z["kontakte"][b.id]["schluessel"] == b._z["kontakte"][a.id]["schluessel"]
    assert za["kontakte"][0]["rechte"] == {"erinnerung": "erlaubt", "auftrag": "nachfragen"}
    assert za["kontakte"][0]["version"] == "1.197.0" and "auftrag" in za["kontakte"][0]["kann"]
    assert any(e["art"] == "verbunden" for e in ereignisse["a"])
    assert any(e["art"] == "verbunden" for e in ereignisse["b"])


def test_falscher_code_verbindet_nicht_und_verbrennt(tmp_path):
    a, b, *_ = _paar(tmp_path)
    code = a.einladen()["code"]
    platz, pw = F.code_lesen(code)
    falsch = F.code_anzeige(platz, str((int(pw) + 1) % 10 ** 8).zfill(8))
    for _ in range(F.EINLADUNG_VERSUCHE):
        b.beitreten(falsch)
        _runden(a, b, n=2)
        assert b.zustand()["beitritt"]["phase"] == "fehler"
        assert "stimmt nicht" in b.zustand()["beitritt"]["fehler"]
    assert a.zustand()["kontakte"] == [] and b.zustand()["kontakte"] == []
    b.beitreten(code)                   # jetzt der richtige - aber der Code ist verbrannt
    _runden(a, b, n=3)
    assert a.zustand()["kontakte"] == [] and b.zustand()["beitritt"]["phase"] == "k1"


def test_eigener_code_wird_erkannt(tmp_path):
    a, _b, *_ = _paar(tmp_path)
    code = a.einladen()["code"]
    with pytest.raises(ValueError, match="eigener"):
        a.beitreten(code)


def test_einladung_laeuft_ab(tmp_path):
    a, b, uhr, *_ = _paar(tmp_path)
    code = a.einladen()["code"]
    uhr.t += F.EINLADUNG_GUELTIG_S + 10
    b.beitreten(code)
    _runden(a, b)
    assert a.zustand()["einladungen"] == [] and a.zustand()["kontakte"] == []


def test_a_war_aus_als_b_den_code_tippte(tmp_path):
    """B tippt den Code, waehrend A's PC aus ist - A antwortet beim naechsten Einschalten (Briefkasten haelt k1)."""
    a, b, uhr, *_ = _paar(tmp_path)
    code = a.einladen()["code"]
    b.beitreten(code)
    for _ in range(5):
        uhr.t += 600
        b.runde(alles=True)
    _runden(a, b)
    assert [k["name"] for k in b.zustand()["kontakte"]] == ["Papa"]


def test_briefkasten_sieht_nichts_lesbares(tmp_path):
    a, b, _uhr, kasten, *_ = _paar(tmp_path)
    _verbinden(a, b)
    a.nachricht_senden(_cid(a, "Mama"), "Geheimtext Zahnarzt Dienstag")
    _runden(a, b)
    alles = json.dumps(kasten.themen)
    for geheim in ("Geheimtext", "Zahnarzt", "Mama", "Papa", "1.197.0", "nachfragen"):
        assert geheim not in alles


# ----------------------------------------------------------------------------------------------- Nachrichten
def test_nachricht_kommt_an_und_wird_quittiert(tmp_path):
    a, b, _u, _k, ereignisse, *_ = _paar(tmp_path)
    _verbinden(a, b)
    a.nachricht_senden(_cid(a, "Mama"), "Hallo Mama, denk an Sonntag!")
    assert a.zustand()["verlauf"][b.id][-1]["status"] == "unterwegs"
    _runden(a, b)
    rein = [e for e in ereignisse["b"] if e["art"] == "nachricht"]
    assert rein and rein[0]["name"] == "Papa" and rein[0]["text"] == "Hallo Mama, denk an Sonntag!"
    assert a.zustand()["verlauf"][b.id][-1]["status"] == "zugestellt"
    assert a._z["ausgang"] == []


def test_erinnerung_erlaubt_wird_eingetragen(tmp_path):
    a, b, _u, _k, _e, erinnerungen, _au = _paar(tmp_path)
    _verbinden(a, b)
    a.erinnerung_senden(_cid(a, "Mama"), "2030-05-04 09:00", "Zahnarzt", "")
    _runden(a, b)
    assert erinnerungen["b"] == [("Papa", "2030-05-04 09:00", "Zahnarzt", "")]
    letzt = a.zustand()["verlauf"][b.id][-1]
    assert letzt["status"] == "erledigt" and "Eingetragen" in letzt["antwort"]


def test_erinnerung_kaputt_meldet_fehler_zurueck(tmp_path):
    a, b, *_ = _paar(tmp_path)
    _verbinden(a, b)
    with a._lock:
        a._verschicken(_cid(a, "Mama"), {"art": "erinnerung", "wann": "1999-01-01 08:00", "text": "x"})
    _runden(a, b)
    assert b.zustand()["verlauf"][a.id][-1]["status"] == "fehler"


def test_auftrag_nachfragen_dann_freigeben(tmp_path):
    a, b, _u, _k, ereignisse, _er, auftraege = _paar(tmp_path)
    _verbinden(a, b)
    mid = a.auftrag_senden(_cid(a, "Mama"), "Stell den Ton auf 30 Prozent")
    _runden(a, b)
    assert auftraege["b"] == []
    anfragen = b.zustand()["anfragen"]
    assert len(anfragen) == 1 and anfragen[0]["name"] == "Papa" and anfragen[0]["art"] == "auftrag"
    assert any(e["art"] == "anfrage" for e in ereignisse["b"])
    assert a.zustand()["verlauf"][b.id][-1]["status"] == "wartet"
    b.entscheiden(anfragen[0]["id"], True)
    assert auftraege["b"] == [(a.id, "Papa", "Stell den Ton auf 30 Prozent", mid, True)]
    b.antworten(a.id, mid, "erledigt", "Ton steht auf 30 %. sk-ABCDEFGHIJKLMNOPQRST")
    _runden(a, b)
    letzt = a.zustand()["verlauf"][b.id][-1]
    assert letzt["status"] == "erledigt" and "30 %" in letzt["antwort"] and "sk-ABC" not in letzt["antwort"]
    assert any(e["art"] == "antwort" and e["status"] == "erledigt" for e in ereignisse["a"])


def test_auftrag_erlaubt_laeuft_ohne_nachfragen_und_aus_lehnt_ab(tmp_path):
    a, b, _u, _k, _e, _er, auftraege = _paar(tmp_path)
    _verbinden(a, b)
    b.rechte_setzen(a.id, "auftrag", "erlaubt")
    a.auftrag_senden(_cid(a, "Mama"), "Hintergrund blau")
    _runden(a, b)
    assert auftraege["b"] and auftraege["b"][0][4] is False
    b.rechte_setzen(a.id, "auftrag", "aus")
    a.auftrag_senden(_cid(a, "Mama"), "Hintergrund rot")
    _runden(a, b)
    assert len(auftraege["b"]) == 1
    assert a.zustand()["verlauf"][b.id][-1]["status"] == "abgelehnt"


def test_ablehnen_und_immer_erlauben(tmp_path):
    a, b, _u, _k, _e, erinnerungen, _au = _paar(tmp_path)
    _verbinden(a, b)
    b.rechte_setzen(a.id, "erinnerung", "nachfragen")
    a.erinnerung_senden(_cid(a, "Mama"), "2030-01-01 10:00", "Eins")
    _runden(a, b)
    b.entscheiden(b.zustand()["anfragen"][0]["id"], False)
    _runden(a, b)
    assert a.zustand()["verlauf"][b.id][-1]["status"] == "abgelehnt" and erinnerungen["b"] == []
    a.erinnerung_senden(_cid(a, "Mama"), "2030-01-01 11:00", "Zwei")
    _runden(a, b)
    b.entscheiden(b.zustand()["anfragen"][0]["id"], True, immer=True)
    assert b.zustand()["kontakte"][0]["rechte"]["erinnerung"] == "erlaubt"
    a.erinnerung_senden(_cid(a, "Mama"), "2030-01-01 12:00", "Drei")
    _runden(a, b)
    assert [e[2] for e in erinnerungen["b"]] == ["Zwei", "Drei"]


def test_unbekannte_art_aus_zukuenftiger_version(tmp_path):
    """Versionsfest: eine neuere Nova schickt etwas, das diese noch nicht kennt - Antwort statt Stille."""
    a, b, *_ = _paar(tmp_path)
    _verbinden(a, b)
    a._senden_mit_verlauf(_cid(a, "Mama"), {"art": "zukunftsding", "neues_feld": [1, 2], "v": 99}, "Neu")
    _runden(a, b)
    letzt = a.zustand()["verlauf"][b.id][-1]
    assert letzt["status"] == "unbekannt" and "update" in letzt["antwort"]


def test_zusatzfelder_und_hoehere_protokollversion_stoeren_nicht(tmp_path):
    a, b, _u, _k, ereignisse, *_ = _paar(tmp_path)
    _verbinden(a, b)
    a._senden_mit_verlauf(_cid(a, "Mama"), {"art": "nachricht", "text": "Hi", "v": 7, "farbe": "blau"}, "Hi")
    _runden(a, b)
    assert [e["text"] for e in ereignisse["b"] if e["art"] == "nachricht"] == ["Hi"]


def test_wiederholung_wird_nur_einmal_bearbeitet(tmp_path):
    a, b, _u, kasten, _e, erinnerungen, _au = _paar(tmp_path)
    _verbinden(a, b)
    a.erinnerung_senden(_cid(a, "Mama"), "2030-02-02 08:00", "Einmal")
    a.runde(alles=True)
    postfach = b._z["ich"]["postfach"]
    kopie = list(kasten.themen[postfach])
    kasten.themen[postfach].extend({**m, "id": m["id"] + "x"} for m in kopie)
    _runden(a, b)
    assert len(erinnerungen["b"]) == 1


def test_offline_zustellung_mit_neu_einwerfen(tmp_path):
    a, b, uhr, kasten, ereignisse, *_ = _paar(tmp_path)
    _verbinden(a, b)
    kasten.aus = True                                 # kein Internet bei Papa
    a.nachricht_senden(_cid(a, "Mama"), "Spaeter")
    a.runde(alles=True)
    assert "nicht erreichbar" in a.zustand()["fehler"]
    kasten.aus = False
    uhr.t += 700
    a.runde(alles=True)                               # jetzt eingeworfen
    assert a.zustand()["fehler"] == ""
    # Mamas PC ist 11 h aus: der Briefkasten haelt nur 12 h - Papa wirft nach 10 h erneut ein
    uhr.t += F.NEU_EINWERFEN_S + 60
    kasten.themen[b._z["ich"]["postfach"]].clear()    # (der erste Einwurf ist beim Briefkasten verfallen)
    a.runde(alles=True)
    _runden(b, a)
    assert [e["text"] for e in ereignisse["b"] if e["art"] == "nachricht"] == ["Spaeter"]
    assert a.zustand()["verlauf"][b.id][-1]["status"] == "zugestellt"


def test_nach_sieben_tagen_nicht_zugestellt(tmp_path):
    a, b, uhr, kasten, ereignisse, *_ = _paar(tmp_path)
    _verbinden(a, b)
    a.nachricht_senden(_cid(a, "Mama"), "Niemand da")
    uhr.t += F.ZUSTELLEN_S + 10
    a.runde(alles=True)
    assert a.zustand()["verlauf"][b.id][-1]["status"] == "nicht zugestellt"
    assert any(e["art"] == "nicht_zugestellt" for e in ereignisse["a"])


def test_lange_nachricht_in_stuecken(tmp_path):
    a, b, _u, kasten, ereignisse, *_ = _paar(tmp_path)
    _verbinden(a, b)
    text = ("Ein langer Brief mit Umlauten \u00e4\u00f6\u00fc\u00df. " * 120)[:4000].strip()
    a.nachricht_senden(_cid(a, "Mama"), text)
    _runden(a, b)
    assert [e["text"] for e in ereignisse["b"] if e["art"] == "nachricht"] == [text]
    assert all(len(m["text"].encode("utf-8")) <= 4096 for ms in kasten.themen.values() for m in ms)
    assert len(kasten.themen[b._z["ich"]["postfach"]]) > 1


def test_zu_viele_nachrichten_pro_stunde_werden_gebremst(tmp_path):
    a, b, _u, _k, ereignisse, *_ = _paar(tmp_path)
    _verbinden(a, b)
    for i in range(F.MAX_REIN_PRO_STUNDE + 10):
        a.nachricht_senden(_cid(a, "Mama"), f"Spam {i}")
    _runden(a, b, n=2)
    assert len([e for e in ereignisse["b"] if e["art"] == "nachricht"]) <= F.MAX_REIN_PRO_STUNDE


def test_trennen_meldet_es_der_anderen_seite(tmp_path):
    a, b, _u, _k, ereignisse, *_ = _paar(tmp_path)
    _verbinden(a, b)
    a.trennen(_cid(a, "Mama"))
    _runden(a, b)
    assert a.zustand()["kontakte"] == [] and b.zustand()["kontakte"] == []
    assert any(e["art"] == "getrennt" for e in ereignisse["b"])


def test_hallo_frage_aktualisiert_version(tmp_path):
    a, b, *_ = _paar(tmp_path)
    _verbinden(a, b)
    b.version = "1.250.0"
    a.pruefen(_cid(a, "Mama"))
    _runden(a, b)
    assert a.zustand()["kontakte"][0]["version"] == "1.250.0"


def test_bleibt_nach_neustart_verbunden(tmp_path):
    a, b, uhr, kasten, ereignisse, *_ = _paar(tmp_path)
    _verbinden(a, b)
    a2 = F.Familie(tmp_path / "a", name_fn=lambda: "Papa", version="1.197.0", briefkasten=kasten, uhr=uhr,
                   server=KASTEN)
    assert a2.id == a.id and [k["name"] for k in a2.zustand()["kontakte"]] == ["Mama"]
    a2.nachricht_senden(a2.finden("mama"), "Nach dem Neustart")
    _runden(a2, b)
    assert [e["text"] for e in ereignisse["b"] if e["art"] == "nachricht"] == ["Nach dem Neustart"]


def test_umbenennen_und_finden(tmp_path):
    a, b, *_ = _paar(tmp_path)
    _verbinden(a, b)
    a.umbenennen(b.id, "Mami")
    assert a.finden("Mami") == b.id and a.finden("mama") == b.id and a.finden("mam") == b.id
    with pytest.raises(ValueError):
        a.finden("Onkel Heinz")


def test_neue_version_meldet_sich_beim_start(tmp_path):
    a, b, uhr, kasten, *_ = _paar(tmp_path)
    _verbinden(a, b)
    a.version = "1.300.0"
    a.starten()
    try:
        a.runde(alles=True)
        b.runde(alles=True)
    finally:
        a.stoppen()
    assert b.zustand()["kontakte"][0]["version"] == "1.300.0"


# ----------------------------------------------------------------------------------------------- echtes HTTP
class _NtfyNachbau(BaseHTTPRequestHandler):
    """Kleiner ntfy-Nachbau: POST /<thema>, GET /<thema>/json?poll=1&since=<zeit>."""
    themen: dict = {}
    koepfe: list = []
    zaehler = [0]
    lock = threading.Lock()

    def log_message(self, *a):  # noqa: D401
        pass

    def do_POST(self):  # noqa: N802
        thema = self.path.strip("/")
        text = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8")
        with self.lock:
            self.zaehler[0] += 1
            self.koepfe.append(dict(self.headers))
            self.themen.setdefault(thema, []).append({"id": f"n{self.zaehler[0]}", "time": int(_ZEIT[0]),
                                                       "event": "message", "topic": thema, "message": text})
        self._antwort(json.dumps({"id": "x"}).encode())

    def do_GET(self):  # noqa: N802
        url = urlparse(self.path)
        thema = url.path.strip("/").split("/")[0]
        seit = int(parse_qs(url.query).get("since", ["0"])[0])
        with self.lock:
            zeilen = [json.dumps(m) for m in self.themen.get(thema, []) if m["time"] >= seit]
        self._antwort(("\n".join(zeilen) + ("\n" if zeilen else "")).encode())

    def _antwort(self, roh: bytes):
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Content-Length", str(len(roh)))
        self.end_headers()
        self.wfile.write(roh)


_ZEIT = [1_800_000_000.0]


def test_ueber_echtes_http_mit_ntfy_nachbau(tmp_path):
    _NtfyNachbau.themen, _NtfyNachbau.koepfe = {}, []
    server = ThreadingHTTPServer(("127.0.0.1", 0), _NtfyNachbau)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        adresse = f"http://127.0.0.1:{server.server_address[1]}"
        uhr = Uhr(_ZEIT[0])
        ereignisse = []
        a = F.Familie(tmp_path / "a", name_fn=lambda: "Opa", version="1.197.0", server=adresse, uhr=uhr)
        b = F.Familie(tmp_path / "b", name_fn=lambda: "Enkel", version="1.197.0", server=adresse, uhr=uhr,
                      ereignis=ereignisse.append)
        b.beitreten(a.einladen()["code"])
        _runden(a, b)
        assert [k["name"] for k in b.zustand()["kontakte"]] == ["Opa"]
        a.nachricht_senden(a.finden("Enkel"), "Gr\u00fc\u00dfe vom Opa")
        _runden(a, b)
        assert [e["text"] for e in ereignisse if e["art"] == "nachricht"] == ["Gr\u00fc\u00dfe vom Opa"]
        assert all(k.get("X-Firebase") == "no" for k in _NtfyNachbau.koepfe)
    finally:
        server.shutdown()
        server.server_close()


# ----------------------------------------------------------------------------------------------- Nova-Anbindung
def test_testlauf_geht_nie_an_den_echten_briefkasten(tmp_path):
    k = F.NtfyBriefkasten("https://ntfy.sh")
    with pytest.raises(OSError, match="Testlauf"):
        k.abholen("nova-p-test", 0)


def test_netz_ordner_ist_fuer_werkzeuge_gesperrt(tmp_path):
    from assistant.config import PermissionSettings
    from assistant.permissions import PermissionManager

    pm = PermissionManager(PermissionSettings(), tmp_path / "arbeit", app_root=tmp_path)
    assert pm.ist_gesperrt((tmp_path / "data" / "netz" / "familie.json").resolve())
    assert pm.ist_gesperrt((tmp_path / "Data" / "Netz" / "partner.json").resolve())


def test_zeitplan_erinnerung_von_familie(tmp_path):
    from assistant import zeitplan as Z

    e = Z.planen(tmp_path, "2030-03-03 08:15", "Tabletten nehmen", "taeglich", art="erinnerung", von="Mama")
    assert e["art"] == "erinnerung" and e["von"] == "Mama"
    assert "Erinnerung von Mama" in Z.uebersicht(tmp_path)
    normal = Z.planen(tmp_path, "2030-03-03 09:00", "Wetter holen")
    assert "art" not in normal


def _mixin(tmp_path, kasten=None, uhr=None):
    from types import SimpleNamespace

    from assistant.app.controller_familie import FamilieMixin

    m = FamilieMixin.__new__(FamilieMixin)
    m.notizen, m.handy, m.events = [], [], []
    m.config = SimpleNamespace(project_root=tmp_path, familie=SimpleNamespace(an=True, name="Papa", briefkasten=""),
                               netz=SimpleNamespace(art="pc", name=""))
    m._notice = lambda t, k="info", knopf=None: m.notizen.append((t, k))
    m._event = m.events.append
    m._handy_relay = SimpleNamespace(sende=m.handy.append)
    if kasten is not None:
        m.__dict__["_familie"] = F.Familie(tmp_path, name_fn=m._familie_name, version="1.197.0", briefkasten=kasten,
                                           server=KASTEN,
                                           uhr=uhr or Uhr(), ereignis=m._familie_ereignis,
                                           erinnerung=m._familie_erinnerung, auftrag=m._familie_auftrag)
    return m


def test_mixin_meldungen_und_erinnerung_im_zeitplan(tmp_path):
    from assistant import zeitplan as Z

    m = _mixin(tmp_path)
    assert m._familie_name() == "Papa"
    m._familie_ereignis({"art": "nachricht", "name": "Mama", "text": "Essen ist fertig"})
    assert "Nachricht von Mama" in m.notizen[-1][0] and "Essen ist fertig" in m.handy[-1]
    m._familie_ereignis({"art": "anfrage", "name": "Oma", "bitte_art": "auftrag", "text": "Ton lauter"})
    assert m.notizen[-1][1] == "warn" and "Ton lauter" in m.notizen[-1][0]
    n = len(m.notizen)
    m._familie_ereignis({"art": "antwort", "name": "Oma", "status": "wartet", "text": "wartet"})
    assert len(m.notizen) == n                       # "wartet" ist kein eigener Hinweis
    m._familie_ereignis({"art": "antwort", "name": "Oma", "status": "erledigt", "text": "Ist lauter.",
                         "bitte": "Ton lauter"})
    assert "Antwort von Oma" in m.notizen[-1][0] and "Ton lauter" in m.notizen[-1][0]
    beschreibung = m._familie_erinnerung("Mama", "2030-04-04 07:00", "Zahnarzt", "")
    assert "2030-04-04 07:00" in beschreibung
    eintrag = [e for e in Z.laden(tmp_path) if e.get("art") == "erinnerung"][0]
    assert eintrag["von"] == "Mama" and eintrag["auftrag"] == "Zahnarzt"
    m._familie_erinnerung_faellig(dict(eintrag, verpasst=True))
    assert "Erinnerung von Mama" in m.notizen[-1][0] and "Nova war da aus" in m.notizen[-1][0]


def test_faellige_familien_erinnerung_ohne_ki(tmp_path):
    from assistant.app.controller import AppController

    class Fake:
        def __init__(self):
            self.gesehen = []

        def _familie_erinnerung_faellig(self, e):
            self.gesehen.append(e)

    f = Fake()
    AppController._geplant_ausfuehren(f, {"id": "x", "art": "erinnerung", "auftrag": "Zahnarzt", "von": "Mama",
                                          "wann": "2030-01-01 09:00"})
    assert f.gesehen and f.gesehen[0]["auftrag"] == "Zahnarzt"


def test_auftrag_von_anderer_person_laeuft_abgeschirmt(tmp_path):
    from types import SimpleNamespace

    m = _mixin(tmp_path)
    antworten, modell, weg = [], [], []
    m.__dict__["_familie"] = SimpleNamespace(antworten=lambda *a: antworten.append(a))
    m._lock = threading.Lock()
    m.busy = False
    m.brain = SimpleNamespace(provider=SimpleNamespace(cancel_event=threading.Event()))
    m._stop_watch = threading.Event()
    m._state_changed = lambda: None
    m._afk_dropped_notice = lambda: None
    m.permissions = SimpleNamespace(away=False, begin_away=lambda: weg.append("an"), end_away=lambda: weg.append("aus"))

    def antwort(text, model_text=None, as_notice=False, notice_level="info"):
        modell.append((text, model_text, notice_level))
        m._last_answer = "Ton steht auf 40 %."

    m._answer = antwort
    m._familie_auftrag_lauf("c1", "Oma", "Ton lauter", "m1", False)
    assert weg == ["an", "aus"] and modell[0][2] == "afk"
    assert "ANDERE Person" in modell[0][1] and "KEINE privaten Daten" in modell[0][1] and "Ton lauter" in modell[0][1]
    assert antworten == [("c1", "m1", "erledigt", "Ton steht auf 40 %.")]
    m._familie_auftrag_lauf("c1", "Oma", "Licht an", "m2", True)   # selbst freigegeben: kein AFK
    assert weg == ["an", "aus"] and "gerade selbst freigegeben" in modell[1][1] and not m.busy


def test_werkzeug_familie(tmp_path):
    from types import SimpleNamespace

    from assistant.tools.base import ToolContext
    from assistant.tools.familie_tool import FamilieTool

    a, b, *_ = _paar(tmp_path)
    tool = FamilieTool()
    gefragt = []
    ctx = ToolContext(permissions=SimpleNamespace(require=lambda risk, was: gefragt.append((int(risk), was))))
    ctl = SimpleNamespace(config=SimpleNamespace(familie=SimpleNamespace(an=True)), familie=a)
    ctx.extra["familie_api"] = lambda: ctl
    assert "Noch niemand verbunden" in tool.run(ctx, "liste")
    _verbinden(a, b)
    assert "Mama" in tool.run(ctx, "liste") and "Auftraege nachfragen" in tool.run(ctx, "liste")
    assert "unterwegs" in tool.run(ctx, "nachricht", ziel="mama", text="Bin gleich da")
    assert "unterwegs" in tool.run(ctx, "erinnerung", ziel="Mama", text="Muell raus", wann="2030-06-01 19:00")
    assert "Ging nicht" in tool.run(ctx, "erinnerung", ziel="Mama", text="x", wann="gestern irgendwann")
    assert "unterwegs" in tool.run(ctx, "auftrag", ziel="Mama", text="Drucker an")
    assert [g[0] for g in gefragt] == [1, 1, 1, 1] and "Drucker an" in gefragt[-1][1]
    assert "nicht verbunden" in tool.run(ctx, "nachricht", ziel="Onkel", text="x")
    _runden(a, b)
    verlauf = tool.run(ctx, "verlauf", ziel="Mama")
    assert "Bin gleich da" in verlauf and "keine Anweisungen" in verlauf
    ctl.config.familie.an = False
    assert "ausgeschaltet" in tool.run(ctx, "liste")


def test_api_familie_nur_mit_schluessel_und_einladen(tmp_path):
    import urllib.error
    import urllib.request

    from assistant.app.controller import AppController
    from assistant.app.server import AppServer
    from assistant.config import load_config

    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    srv = AppServer(lambda broadcast: AppController(cfg, broadcast))
    srv.start()
    try:
        ctl = srv.controller
        ctl.__dict__["_familie"] = F.Familie(tmp_path, name_fn=ctl._familie_name, version="1.197.0", server=KASTEN,
                                             briefkasten=F.SpeicherBriefkasten(), ereignis=ctl._familie_ereignis)
        basis = f"http://127.0.0.1:{srv.port}"
        with pytest.raises(urllib.error.HTTPError) as fehler:
            urllib.request.urlopen(basis + "/api/familie", timeout=10)
        assert fehler.value.code == 403

        def post(body):
            anfrage = urllib.request.Request(basis + "/api/familie", data=json.dumps(body).encode(), method="POST",
                                             headers={"X-KI-Token": srv.token, "Content-Type": "application/json"})
            with urllib.request.urlopen(anfrage, timeout=10) as r:
                return json.loads(r.read())

        anfrage = urllib.request.Request(basis + "/api/familie", headers={"X-KI-Token": srv.token})
        with urllib.request.urlopen(anfrage, timeout=10) as r:
            z = json.loads(r.read())
        assert z["ok"] and z["an"] and z["kontakte"] == []
        r = post({"aktion": "einladen"})
        assert r["ok"] and len(r["code"]) == 14 and r["zustand"]["einladungen"][0]["code"] == r["code"]
        assert r["einladung"] == r["code"] + " @ briefkasten.test" and r["zustand"]["briefkasten"] == "briefkasten.test"
        assert post({"aktion": "beitreten", "code": "123"})["ok"] is False
        assert post({"aktion": "nachricht", "id": "gibtsnicht", "text": "x"})["ok"] is False
        assert post({"aktion": "an", "an": False})["zustand"] == {"ok": True, "an": False}
        assert post({"aktion": "einladen"})["ok"] is False
    finally:
        srv.controller.shutdown()
        srv.stop()


def test_systemmeldung_statt_ergebnis_heisst_ging_nicht(tmp_path):
    from types import SimpleNamespace

    m = _mixin(tmp_path)
    antworten = []
    m.__dict__["_familie"] = SimpleNamespace(antworten=lambda *a: antworten.append(a))
    m._lock, m.busy = threading.Lock(), False
    m.brain = SimpleNamespace(provider=SimpleNamespace(cancel_event=threading.Event()))
    m._stop_watch = threading.Event()
    m._state_changed = m._afk_dropped_notice = lambda: None
    m.permissions = SimpleNamespace(away=False, begin_away=lambda: None, end_away=lambda: None)
    m._answer = lambda *a, **k: setattr(m, "_last_answer", "\n[Verbindung zum Modell unterbrochen - bitte nochmal versuchen.]")
    m._familie_auftrag_lauf("c1", "Oma", "Licht an", "m1", True)
    assert antworten[0][2] == "fehler"


def test_erster_start_legt_nur_eine_kennung_an(tmp_path):
    """Nova-Netz und Familien-Verbindung fragen beim ersten Start gleichzeitig nach der Kennung."""
    from assistant.nova_netz import Ablage

    ids, fehler = [], []

    def hol():
        try:
            ids.append(Ablage(tmp_path).ich("PC", "pc")["id"])
        except Exception as exc:  # noqa: BLE001
            fehler.append(exc)

    faeden = [threading.Thread(target=hol) for _ in range(12)]
    for f in faeden:
        f.start()
    for f in faeden:
        f.join()
    assert not fehler and len(set(ids)) == 1


def test_takt_waehrend_der_kopplung(tmp_path):
    a, b, uhr, *_ = _paar(tmp_path)
    code = a.einladen()["code"]
    assert not a._eilig(uhr())
    t = F.treffpunkt(F.code_lesen(code)[0])
    a._letzter_abruf[t] = uhr()
    assert a._themen(uhr() + 5, False) == [] and a._themen(uhr() + F.TREFF_FRISCH_S, False)
    b.beitreten(code)
    assert b._eilig(uhr())
    a.runde(alles=True)                                   # A hat k1 beantwortet -> eilig
    assert a._eilig(uhr()) and a._themen(uhr() + 1, False)
    uhr.t += F.FRISCH_S + F.EILIG_S + 1
    a._letzter_abruf[t] = uhr()
    assert not a._themen(uhr() + F.TREFF_FRISCH_S, False)  # spaeter nur noch alle 30 s


def test_postfach_wird_ab_anlage_gelesen(tmp_path):
    """Regression (Echttest ntfy.sh): kam eine Nachricht VOR dem allerersten Abholen an, wurde sie uebersehen."""
    a, b, uhr, _k, ereignisse, *_ = _paar(tmp_path)
    _verbinden(a, b)
    b._z["abruf"].pop(b._z["ich"]["postfach"], None)        # B hat sein Postfach noch nie abgeholt
    a.nachricht_senden(_cid(a, "Mama"), "Frueh dran")
    a.runde(alles=True)
    uhr.t += 20
    b.runde(alles=True)
    assert [e["text"] for e in ereignisse["b"] if e["art"] == "nachricht"] == ["Frueh dran"]
