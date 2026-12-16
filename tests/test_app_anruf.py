"""App-Anruf (assistant/app_anruf.py, Vertrag docs/APP-ANRUF.md): Nova ruft in der Nova-Handy-App an.

Kein echtes Netz, kein echtes Gehirn: der Zustandsautomat laeuft mit falscher Uhr bzw. falschem antworten(),
die Endpunkte gegen einen Loopback-Server mit gefaelschtem Anthropic-Client (wie tests/test_app.py)."""
import json
import threading
import time
import urllib.error
import urllib.request
import uuid
from types import SimpleNamespace

import pytest

from assistant import app_anruf as AA
from assistant import handy_app as H
from assistant.app.controller import AppController
from assistant.app.server import AppServer
from assistant.config import load_config
from tests._fakes import AnthroClient, anthro_msg, text_block, tool_use_block


@pytest.fixture(autouse=True)
def _frischer_dienst(monkeypatch):
    """Jeder Test bekommt einen eigenen Anruf-Dienst und einen eigenen Handy-Kanal (beide sind global)."""
    monkeypatch.setattr(AA, "DIENST", AA.AppAnrufDienst(wecker=AA._kanal_wecken))
    monkeypatch.setattr(H, "KANAL", H.GeraeteKanal())
    yield
    AA.DIENST.zuruecksetzen()


class Uhr:
    """Falsche Uhr: warten() laesst nur die Zeit vorlaufen (kein echtes Schlafen)."""

    def __init__(self, t: float = 1000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t

    def warten(self, _bedingung, sekunden) -> None:
        self.t += max(float(sekunden), 0.001)


def _sofort(ziel, _name):
    ziel()


def _dienst(uhr=None, **kw):
    uhr = uhr or Uhr()
    kw.setdefault("waechter", False)
    kw.setdefault("faden", _sofort)
    kw.setdefault("fueller", lambda z: "Moment.")
    return AA.AppAnrufDienst(uhr=uhr, wand=lambda: 1765800000.0, warten=uhr.warten, **kw), uhr


def _bis(bedingung, timeout=5.0):
    ende = time.monotonic() + timeout
    while time.monotonic() < ende:
        if bedingung():
            return True
        time.sleep(0.02)
    return False


# ================================================================== Zustandsautomat
def test_klingeln_annehmen_sagen_saetze_fertig():
    gefragt = []

    def antworten(text, z, satz):
        gefragt.append((text, z))
        satz("Es ist zwei Uhr.")
        satz("Sonst noch etwas?")

    d, _uhr = _dienst(antworten=antworten)
    r = d.klingeln("erinnerung", "Kurzer Anlass")
    aid = r["aid"]
    assert r["ok"] and uuid.UUID(aid).version == 4
    assert d.warte_auf_klingeln(25) == {"aid": aid, "status": "klingelt", "grund": "erinnerung",
                                        "text": "Kurzer Anlass", "seit": 1765800000.0}
    r = d.annehmen(aid)
    assert r["ok"] and r["saetze"] == ["Hallo, hier ist Nova.", "Kurzer Anlass"]
    assert d.status()["status"] == "verbunden" and d.klingelnd() is None
    assert d.sagen(aid, "Wie sp\u00e4t ist es?") == {"ok": True, "z": 1}
    assert d.antwort(aid, 1, 0, 20) == {"ok": True, "saetze": ["Moment.", "Es ist zwei Uhr.", "Sonst noch etwas?"],
                                        "ab": 3, "fertig": True, "status": "verbunden"}
    assert d.antwort(aid, 1, 3, 0)["saetze"] == []
    assert gefragt == [("Wie sp\u00e4t ist es?", 1)]
    # Tschuess: Nova verabschiedet sich und legt auf (status "beendet")
    assert d.sagen(aid, "Danke, tsch\u00fcss")["z"] == 2
    r = d.antwort(aid, 2, 0, 5)
    assert r["status"] == "beendet" and r["fertig"] and r["saetze"] == [AA.TSCHUESS_ANTWORT]
    assert gefragt == [("Wie sp\u00e4t ist es?", 1)]                      # Tschuess geht nicht ans Gehirn
    assert d.sagen(aid, "Hallo?") == {"ok": False, "error": "Der Anruf ist schon beendet."}


def test_antwort_kommt_satz_fuer_satz():
    weiter = threading.Event()

    def antworten(text, z, satz):
        satz("Erster Satz.")
        weiter.wait(5)
        satz("Zweiter Satz.")

    d = AA.AppAnrufDienst(antworten=antworten, waechter=False, fueller=lambda z: None)
    aid = d.klingeln("x", "Anlass")["aid"]
    d.annehmen(aid)
    z = d.sagen(aid, "Erzaehl was")["z"]
    start = time.monotonic()
    r = d.antwort(aid, z, 0, 10)                       # kommt sofort mit dem ersten Satz, nicht nach 10 s
    assert time.monotonic() - start < 3
    assert r["saetze"] == ["Erster Satz."] and r["ab"] == 1 and r["fertig"] is False
    threading.Timer(0.2, weiter.set).start()
    r = d.antwort(aid, z, r["ab"], 10)
    if not r["fertig"]:
        r2 = d.antwort(aid, z, r["ab"], 10)
        r = {**r2, "saetze": r["saetze"] + r2["saetze"]}
    assert r["saetze"] == ["Zweiter Satz."] and r["fertig"] is True


def test_verpasst_nach_45_s_mit_falscher_uhr():
    verpasst, enden = [], []
    d, uhr = _dienst(on_verpasst=lambda g, t: verpasst.append((g, t)), on_ende=enden.append)
    aid = d.klingeln("erinnerung", "Wasser trinken")["aid"]
    uhr.t += 44.0
    d.pruefen()
    assert d.status()["status"] == "klingelt" and verpasst == []
    uhr.t += 2.0
    d.pruefen()
    assert d.status()["status"] == "verpasst"
    assert verpasst == [("erinnerung", "Wasser trinken")] and enden[0]["status"] == "verpasst"
    assert d.klingelnd() is None
    assert d.annehmen(aid) == {"ok": False, "error": "Der Anruf ist schon beendet."}
    assert d.klingeln("neu", "geht wieder")["ok"] is True     # danach ist die Leitung wieder frei


def test_long_poll_ohne_dauerfeuer_und_verpasst():
    verpasst = []
    d, uhr = _dienst(on_verpasst=lambda g, t: verpasst.append(t))
    aid = d.klingeln("erinnerung", "Anlass")["aid"]
    start = uhr.t
    assert d.warte_auf_klingeln(25)["aid"] == aid and uhr.t == start      # neu: sofort
    # Derselbe Abruf-Weg nochmal: wartet normal (kein Dauerfeuer), gibt den Anruf am Ende aber wieder mit
    assert d.warte_auf_klingeln(25)["aid"] == aid and uhr.t - start >= 25
    assert d.neu_fuer("geraet") is True                                    # anderer Weg: noch neu
    assert d.warte_auf_klingeln(25) is None and verpasst == ["Anlass"]     # 45 s vorbei: verpasst


def test_waechter_beendet_klingeln_von_selbst():
    verpasst = threading.Event()
    d = AA.AppAnrufDienst(on_verpasst=lambda g, t: verpasst.set(), klingeln_s=0.2)
    d.klingeln("x", "y")
    assert verpasst.wait(5) and d.status()["status"] == "verpasst"


def test_ablehnen():
    enden, verpasst = [], []
    d, _ = _dienst(on_ende=enden.append, on_verpasst=lambda g, t: verpasst.append(t))
    aid = d.klingeln("erinnerung", "Anlass")["aid"]
    assert d.ablehnen(aid) == {"ok": True}
    assert d.status()["status"] == "abgelehnt" and d.klingelnd() is None
    assert [e["status"] for e in enden] == ["abgelehnt"] and verpasst == []
    assert d.annehmen(aid)["ok"] is False
    assert d.ablehnen("falsch") == {"ok": False, "error": "Unbekannter Anruf."}


def test_auflegen_waehrend_nova_antwortet():
    angefangen, weiter, angekommen = threading.Event(), threading.Event(), []

    def antworten(text, z, satz):
        satz("Ich schaue nach.")
        angefangen.set()
        weiter.wait(5)
        angekommen.append(satz("Das hoert keiner mehr."))

    enden = []
    d = AA.AppAnrufDienst(antworten=antworten, on_ende=enden.append, waechter=False, fueller=lambda z: None)
    aid = d.klingeln("x", "y")["aid"]
    d.annehmen(aid)
    z = d.sagen(aid, "Such mir was")["z"]
    assert angefangen.wait(5)
    assert d.auflegen(aid) == {"ok": True}
    r = d.antwort(aid, z, 0, 5)
    assert r["status"] == "beendet" and r["saetze"] == ["Ich schaue nach."]
    weiter.set()
    assert _bis(lambda: angekommen == [False])           # die Antwort laeuft weiter, nur nicht mehr ins Handy
    assert enden[-1]["status"] == "beendet"


def test_rueckfrage_im_gespraech():
    antworten_auf_frage = []

    def antworten(text, z, satz):
        satz("Ich l\u00f6sche die Datei.")
        antworten_auf_frage.append(satz.frage("Darf ich die Datei l\u00f6schen? Sag ja oder nein."))
        satz("Gel\u00f6scht.")

    d = AA.AppAnrufDienst(antworten=antworten, waechter=False, fueller=lambda z: "Moment.")
    aid = d.klingeln("x", "y")["aid"]
    d.annehmen(aid)
    z1 = d.sagen(aid, "L\u00f6sch die alte Datei")["z"]
    assert _bis(lambda: d.antwort(aid, z1, 0, 0)["fertig"])
    assert d.antwort(aid, z1, 0, 0)["saetze"] == ["Moment.", "Ich l\u00f6sche die Datei.",
                                                  "Darf ich die Datei l\u00f6schen? Sag ja oder nein."]
    z2 = d.sagen(aid, "Ja, mach")["z"]
    assert z2 == z1 + 1
    assert _bis(lambda: d.antwort(aid, z2, 0, 0)["fertig"])
    assert d.antwort(aid, z2, 0, 0)["saetze"] == [AA.NACH_FRAGE, "Gel\u00f6scht."]
    assert antworten_auf_frage == ["Ja, mach"]


def test_rueckfrage_nach_auflegen_und_ohne_antwort():
    ergebnisse = []
    uhr = Uhr()

    def antworten(text, z, satz):
        ergebnisse.append(satz.frage("Darf ich? Sag ja oder nein.", timeout=10))

    d, _ = _dienst(uhr=uhr, antworten=antworten)
    aid = d.klingeln("x", "y")["aid"]
    d.annehmen(aid)
    d.sagen(aid, "Mach was")                              # falsche Uhr: die Frage wartet 10 s "ohne Antwort"
    assert ergebnisse == [""]
    d.auflegen(aid)
    sprecher = AA._Sprecher(d, d._anruf, 1)
    assert sprecher.frage("Noch da?") is None              # Anruf vorbei -> None (Controller fragt im Chat)


def test_testanruf_klingelt_verzoegert():
    geweckt = []
    d, uhr = _dienst(wecker=lambda: geweckt.append(uhr.t))
    start = uhr.t
    aid = d.klingeln(AA.TEST_GRUND, AA.TEST_TEXT, verzoegerung=3)["aid"]
    assert d.klingelnd() is None and geweckt == []
    assert d.annehmen(aid) == {"ok": False, "error": "Der Anruf klingelt noch nicht."}
    anruf = d.warte_auf_klingeln(25)                        # wacht genau zum Klingeln auf
    assert anruf["aid"] == aid and anruf["grund"] == "Testanruf" and anruf["seit"] == 1765800003.0
    assert 3.0 <= uhr.t - start < 4.0 and len(geweckt) == 1


def test_nur_ein_anruf_und_fehler():
    d, _ = _dienst(antworten=lambda text, z, satz: satz("ok"))
    aid = d.klingeln("x", "y")["aid"]
    assert d.klingeln("x", "z") == {"ok": False, "error": "Es l\u00e4uft schon ein Anruf."}
    assert d.sagen(aid, "zu frueh")["ok"] is False                     # noch nicht angenommen
    assert d.annehmen("falsch") == {"ok": False, "error": "Unbekannter Anruf."}
    first = d.annehmen(aid)
    assert d.annehmen(aid) == first                                    # doppelt (Netz): dieselbe Begruessung
    assert d.antwort(aid, 0, 0, 0)["saetze"] == first["saetze"]
    assert d.antwort(aid, 7, 0, 0)["ok"] is False
    assert d.antwort(aid, "x", 0, 0)["ok"] is False
    assert d.antwort("falsch", 1, 0, 0) == {"ok": False, "error": "Unbekannter Anruf."}
    z = d.sagen(aid, "   ")["z"]                                       # nichts erkannt
    assert d.antwort(aid, z, 0, 0)["saetze"] == [AA.NICHT_VERSTANDEN]


def test_fuellsatz_sofort_aber_nicht_jedes_mal():
    d, _ = _dienst(antworten=lambda text, z, satz: satz("Ok."), fueller=None)
    aid = d.klingeln("x", "y")["aid"]
    d.annehmen(aid)
    erste = []
    for i in range(6):
        z = d.sagen(aid, f"Frage {i}")["z"]
        erste.append(d.antwort(aid, z, 0, 0)["saetze"][0])
    fueller = [s for s in erste if s != "Ok."]
    assert fueller and len(fueller) < len(erste) and len(set(fueller)) >= 2


def test_lange_antwort_rest_steht_in_der_app():
    lang = "Das ist ein ziemlich langer Satz, der immer weiter geht und nicht aufhoert."

    def antworten(text, z, satz):
        for _ in range(60):
            satz(lang)

    d, _ = _dienst(antworten=antworten, fueller=lambda z: None)
    aid = d.klingeln("x", "y")["aid"]
    d.annehmen(aid)
    z = d.sagen(aid, "Erzaehl alles")["z"]
    saetze = d.antwort(aid, z, 0, 0)["saetze"]
    assert saetze[-1] == AA.REST_IN_APP and sum(len(s) for s in saetze) <= AA.MAX_ZEICHEN_ANTWORT + 100


def test_ohne_gesprochenen_satz_sagt_nova_erledigt():
    d, _ = _dienst(antworten=lambda text, z, satz: None, fueller=lambda z: None)
    aid = d.klingeln("x", "y")["aid"]
    d.annehmen(aid)
    z = d.sagen(aid, "Mach das Licht aus")["z"]
    assert d.antwort(aid, z, 0, 0)["saetze"] == [AA.ERLEDIGT]


@pytest.mark.parametrize("text, erwartet", [
    ("Danke, tsch\u00fcss", True), ("Tsch\u00fcss Nova", True), ("Okay, das war's", True), ("Ende", True),
    ("Anruf beenden", True), ("Bis dann!", True),
    ("Kannst du Spotify beenden?", False), ("Mach das bis dann fertig", False), ("Servus Nova", False),
    ("Nein, das war's noch nicht", False), ("", False),
])
def test_tschuess_erkennung(text, erwartet):
    assert AA.ist_tschuess(text) is erwartet


# ================================================================== Satz-Teiler
def _stueckweise(teiler, text, groesse=4):
    raus = []
    for i in range(0, len(text), groesse):
        raus += teiler.feed(text[i:i + groesse])
    return raus + teiler.flush()


def test_satzteiler_abkuerzungen_ordnungszahlen_daten():
    roh = ("Klar. Das ist z.B. ein Test mit Dr. Meier am 3. Mai. Am 15.12.2026 um 14.30 Uhr ist der Termin. "
           "Passt das?")
    saetze = _stueckweise(AA.SatzTeiler(), roh)
    assert saetze[0] == "Klar."                                   # der erste Satz kommt sofort
    assert " ".join(saetze) == roh                                # nichts verloren, nichts doppelt
    for s in saetze:
        assert not s.endswith(("z.B.", "Dr.", " 3.", "15.", "14."))
    assert AA.saetze_aus("Dr. Meier kommt am 3. Mai.") == ["Dr. Meier kommt am 3. Mai."]


def test_satzteiler_markdown_code_und_werkzeug():
    t = AA.SatzTeiler()
    saetze = _stueckweise(t, "**Fertig** ist es.\n```python\nprint(1)\n```\nMehr nicht.")
    text = " ".join(saetze)
    assert saetze[0] == "Fertig ist es." and "print" not in text and "**" not in text
    assert "in der App" in text and text.endswith("Mehr nicht.")
    t = AA.SatzTeiler()
    assert t.feed("Ich schaue nach.") == []                       # Satzende noch nicht sicher ...
    assert t.werkzeug() == ["Ich schaue nach."]                   # ... aber vor dem Werkzeug sofort raus
    t = AA.SatzTeiler()
    assert t.feed("Moment.\n\u2026 nutze Werkzeug: web_suche \u00b7 Wetter\n") == ["Moment."]


# ================================================================== Endpunkte (Loopback, ohne Netz/Gehirn)
@pytest.fixture
def app(tmp_path):
    servers = []

    def make(scripted, **perm):
        cfg = load_config(tmp_path)
        cfg.update.modus = "aus"
        cfg.anthropic_api_key = cfg.anthropic_api_key or "sk-ant-test-schluessel"
        for key, value in perm.items():
            setattr(cfg.permissions, key, value)
        server = AppServer(lambda broadcast: AppController(cfg, broadcast))
        server.start()
        server.controller.brain.provider.client = AnthroClient(scripted)
        server.events = server.hub.subscribe()
        servers.append(server)
        return server

    yield make
    for server in servers:
        server.controller.shutdown()
        server.stop()


def _req(server, path, body=None, timeout=15):
    headers = {"Content-Type": "application/json", "X-KI-Token": server.token}
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"http://127.0.0.1:{server.port}{path}", data=data, headers=headers,
                                 method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as exc:
        return exc.code, None


def _bis_fertig(server, aid, z, timeout=15):
    saetze, ab, ende = [], 0, time.monotonic() + timeout
    while time.monotonic() < ende:
        st, r = _req(server, f"/api/app-anruf/antwort?aid={aid}&z={z}&ab={ab}&warte=5")
        assert st == 200 and r["ok"], r
        saetze += r["saetze"]
        ab = r["ab"]
        if r["fertig"] or r["status"] != "verbunden":
            return saetze, r
    raise AssertionError(f"Antwort {z} wurde nicht fertig: {saetze}")


def _streamed(text):
    return (anthro_msg([text_block(text)]), [SimpleNamespace(type="text", text=t) for t in (text[:5], text[5:])])


def test_endpunkte_ueber_den_controller(app):
    server = app([])
    gehoert = []

    def falsch_antworten(text, z, satz):
        gehoert.append(text)
        satz("Klar, mache ich.")

    server.controller._app_anruf_antworten = falsch_antworten
    assert _req(server, "/api/app-anruf?warte=0") == (200, {"ok": True, "anruf": None})
    st, r = _req(server, "/api/app-anruf", {"aktion": "testen"})
    assert st == 200 and r["ok"] and r["aid"] and "3 Sekunden" in r["text"]
    aid = r["aid"]
    start = time.monotonic()
    st, r = _req(server, "/api/app-anruf?warte=10")            # Testanruf: klingelt nach 3 s
    assert st == 200 and r["anruf"]["aid"] == aid and r["anruf"]["grund"] == "Testanruf"
    assert 2.0 <= time.monotonic() - start < 8
    st, r = _req(server, "/api/app-anruf", {"aktion": "annehmen", "aid": aid})
    assert r["ok"] and r["saetze"][0].startswith("Hallo, hier ist") and "Testanruf" in " ".join(r["saetze"])
    st, r = _req(server, "/api/app-anruf", {"aktion": "sagen", "aid": aid, "text": "Mach das Licht an"})
    assert r == {"ok": True, "z": 1}
    saetze, r = _bis_fertig(server, aid, 1)
    assert saetze == ["Moment.", "Klar, mache ich."] and r["status"] == "verbunden"
    assert gehoert == ["Mach das Licht an"]
    assert _req(server, "/api/app-anruf", {"aktion": "auflegen", "aid": aid}) == (200, {"ok": True})
    assert _req(server, f"/api/app-anruf/antwort?aid={aid}&z=1&ab=2&warte=0")[1]["status"] == "beendet"
    assert _req(server, "/api/app-anruf", {"aktion": "sagen", "aid": aid, "text": "x"})[1]["ok"] is False
    assert _req(server, "/api/app-anruf", {"aktion": "quatsch"})[1] == {"ok": False, "error": "Unbekannte Aktion."}
    # nur mit Schluessel (wie alle anderen Routen)
    req = urllib.request.Request(f"http://127.0.0.1:{server.port}/api/app-anruf?warte=0")
    with pytest.raises(urllib.error.HTTPError) as fehler:
        urllib.request.urlopen(req, timeout=5)
    assert fehler.value.code == 403


def test_anruf_laeuft_durch_novas_gehirn(app):
    server = app([_streamed("Es ist zwei Uhr. Sonst noch was?")])
    ctl = server.controller
    text = ctl.tool_ctx.extra["app_anruf"]("Kurzer Anlass")           # das Werkzeug kehrt sofort zurueck
    assert text.startswith("Es klingelt auf deinem Handy")
    aid = AA.DIENST.klingelnd()["aid"]
    _req(server, "/api/app-anruf", {"aktion": "annehmen", "aid": aid})
    assert _req(server, "/api/app-anruf", {"aktion": "sagen", "aid": aid, "text": "Wie sp\u00e4t ist es?"})[1]["z"] == 1
    saetze, _r = _bis_fertig(server, aid, 1)
    assert saetze == ["Moment.", "Es ist zwei Uhr.", "Sonst noch was?"]
    anfragen = ctl.brain.provider.client.messages.requests
    assert any("ANRUF ueber die Nova-App" in a and "Kurzer Anlass" in a for a in anfragen)   # Hinweis ans Gehirn
    verlauf = _req(server, "/api/history")[1]["messages"]
    assert any(m["role"] == "assistant" and "Es ist zwei Uhr." in m["text"] for m in verlauf)   # steht im Chat
    assert any(m["role"] == "notice" and "Wie sp" in m["text"] for m in verlauf)
    assert _req(server, "/api/state")[1]["busy"] is False


def test_rueckfrage_im_anruf_wie_im_chat(app, tmp_path):
    ziel = tmp_path / "workspace" / "notiz.txt"
    script = [
        (anthro_msg([tool_use_block("datei_schreiben", "t1", {"pfad": "notiz.txt", "inhalt": "hallo"})],
                    stop_reason="tool_use"), []),
        _streamed("Gespeichert."),
    ]
    server = app(script, safe_mode=False, auto_confirm=False)
    server.controller.tool_ctx.extra["app_anruf"]("Kurzer Anlass")
    aid = AA.DIENST.klingelnd()["aid"]
    _req(server, "/api/app-anruf", {"aktion": "annehmen", "aid": aid})
    _req(server, "/api/app-anruf", {"aktion": "sagen", "aid": aid, "text": "Schreib eine Notiz"})
    saetze, _r = _bis_fertig(server, aid, 1)
    assert saetze[-1].startswith("Darf ich") and saetze[-1].endswith("Sag ja oder nein.")
    assert not ziel.exists()
    assert _req(server, "/api/app-anruf", {"aktion": "sagen", "aid": aid, "text": "Ja"})[1]["z"] == 2
    saetze, _r = _bis_fertig(server, aid, 2)
    assert saetze == [AA.NACH_FRAGE, "Gespeichert."]
    assert ziel.read_text(encoding="utf-8") == "hallo"


def test_geraet_auftrag_meldet_den_anruf_und_endet_sofort(app):
    server = app([])
    server.controller._app_anruf_dienst()
    ergebnis = {}

    def abholen():
        start = time.monotonic()
        ergebnis["antwort"] = _req(server, "/api/geraet/auftrag?modell=Pixel", timeout=30)
        ergebnis["dauer"] = time.monotonic() - start

    faden = threading.Thread(target=abholen, daemon=True)
    faden.start()
    time.sleep(0.5)                                      # die Abfrage wartet schon (Long-Poll bis 25 s)
    aid = AA.DIENST.klingeln("erinnerung", "Kurzer Anlass")["aid"]
    faden.join(10)
    st, r = ergebnis["antwort"]
    assert st == 200 and r["auftrag"] is None and ergebnis["dauer"] < 8          # sofort geweckt
    assert r["anruf"] == {"aid": aid, "status": "klingelt", "grund": "erinnerung", "text": "Kurzer Anlass",
                          "seit": r["anruf"]["seit"]}
    assert AA.DIENST.neu_fuer("geraet") is False and AA.DIENST.neu_fuer("anruf") is True   # kein Dauerfeuer


def test_verpasster_anruf_steht_im_chat(app, monkeypatch):
    monkeypatch.setattr(AA, "DIENST", AA.AppAnrufDienst(wecker=AA._kanal_wecken, klingeln_s=0.3))
    server = app([])
    server.controller.tool_ctx.extra["app_anruf"]("Wasser trinken")
    ende = time.monotonic() + 10
    while time.monotonic() < ende:
        verlauf = _req(server, "/api/history")[1]["messages"]
        if any("Verpasster Anruf" in m.get("text", "") and "Wasser trinken" in m.get("text", "") for m in verlauf):
            break
        time.sleep(0.1)
    else:
        raise AssertionError("kein Hinweis auf den verpassten Anruf im Chat")


# ================================================================== Werkzeug 'anrufen'
class _Rechte:
    def __init__(self, away=False):
        self.away = away
        self.gefragt = []

    def require(self, risk, beschreibung):
        self.gefragt.append((risk, beschreibung))


def _ctx(tmp_path, **extra):
    from assistant.tools import ToolContext

    ctx = ToolContext(permissions=_Rechte(), memory=None)
    ctx.extra.update(app_root=tmp_path, **extra)
    return ctx


@pytest.fixture
def ohne_anbieter(monkeypatch):
    for name in ("ANRUF_ANBIETER", "BLAND_API_KEY", "ANRUF_NUMMER", "VONAGE_APP_ID", "VONAGE_PRIVATE_KEY"):
        monkeypatch.delenv(name, raising=False)


def test_werkzeug_nimmt_standardmaessig_die_app(tmp_path, ohne_anbieter):
    from assistant.permissions import Risk
    from assistant.tools.anruf import AnrufTool

    gerufen = []
    ctx = _ctx(tmp_path, app_anruf=lambda anliegen: gerufen.append(anliegen) or "Es klingelt auf deinem Handy.")
    assert AnrufTool().run(ctx, "Erinnerung: Wasser trinken") == "Es klingelt auf deinem Handy."
    assert gerufen == ["Erinnerung: Wasser trinken"] and ctx.permissions.gefragt[0][0] == Risk.MODERATE
    ctx.permissions.away = True                                    # AFK/Erinnerung: ohne Nachfrage
    AnrufTool().run(ctx, "Fertig!")
    assert len(gerufen) == 2 and len(ctx.permissions.gefragt) == 1
    # SIM-Stick vorhanden, aber nicht bereit -> auch dann die App
    ctx = _ctx(tmp_path, app_anruf=lambda a: "APP", sim_anrufen=lambda *a, **k: "SIM", sim_bereit=lambda: False)
    assert AnrufTool().run(ctx, "x") == "APP"


def test_werkzeug_alte_wege_bleiben(tmp_path, ohne_anbieter, monkeypatch):
    from assistant.tools.anruf import AnrufTool

    app = lambda a: "APP"   # noqa: E731
    ctx = _ctx(tmp_path, app_anruf=app, sim_anrufen=lambda a, gespraech=False: "SIM", sim_bereit=lambda: True)
    assert AnrufTool().run(ctx, "x") == "SIM"                       # SIM-Stick bereit: wie bisher
    assert AnrufTool().run(ctx, "x", weg="app") == "APP"            # ausdruecklich die App
    assert "noch nicht eingerichtet" in AnrufTool().run(_ctx(tmp_path, app_anruf=app), "x", weg="anbieter")
    assert "Kein SIM-Stick" in AnrufTool().run(_ctx(tmp_path, app_anruf=app), "x", weg="sim")
    monkeypatch.setenv("BLAND_API_KEY", "KEY")                      # Anbieter eingerichtet ...
    monkeypatch.setenv("ANRUF_NUMMER", "0171 1234567")
    assert AnrufTool().run(_ctx(tmp_path, app_anruf=app), "x", weg="app") == "APP"   # ... App nur auf Wunsch
    assert "Ohne Anliegen" in AnrufTool().run(_ctx(tmp_path, app_anruf=app), " ", weg="app")
    assert "geht hier nicht" in AnrufTool().run(_ctx(tmp_path), "x", weg="app")


# ---------------------------------------------------------------------------------- PC -> Handy-Nova (Weiterleitung)
def _ctl_ohne_server(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda ev: None)


def test_link_der_handy_app_wird_zerlegt():
    from assistant.app.controller_app_anruf import ziel_aus_link

    assert ziel_aus_link("https://nova-ab12.onrender.com/?t=ABCDEFGHIJKLMNOPQRSTUVWX") == (
        "https://nova-ab12.onrender.com", "ABCDEFGHIJKLMNOPQRSTUVWX")
    for kaputt in ("", "nova.de", "https://x.de/", "https://x.de/?t=kurz", "ftp://x.de/?t=ABCDEFGHIJKLMNOPQRSTUVWX"):
        assert ziel_aus_link(kaputt) is None


def test_pc_nova_ruft_ueber_die_handy_nova_an(tmp_path, monkeypatch):
    from assistant.app import controller_app_anruf as M

    gesendet = []
    monkeypatch.setattr(M, "weiterleiten", lambda basis, schluessel, body, timeout=15.0:
                        gesendet.append((basis, schluessel, body)) or {"ok": True, "aid": "x"})
    ctl = _ctl_ohne_server(tmp_path)
    try:
        r = ctl.app_anruf_aktion({"aktion": "ziel", "link": "https://nova-ab12.onrender.com/?t=ABCDEFGHIJKLMNOPQRSTUVWX"})
        assert r == {"ok": True, "gesetzt": True, "host": "nova-ab12.onrender.com"}
        z = ctl.app_anruf_aktion({"aktion": "ziel_zeigen"})
        assert z["gesetzt"] and "ABCDEFGH" not in json.dumps(z)              # der Schluessel geht nie zurueck
        text = ctl._app_anruf_klingeln("Der Export ist fertig.")
        assert "ueber deine Handy-Nova" in text
        assert gesendet[-1] == ("https://nova-ab12.onrender.com", "ABCDEFGHIJKLMNOPQRSTUVWX",
                                {"aktion": "klingeln", "grund": "pc", "text": "Der Export ist fertig."})
        assert AA.DIENST.klingelnd() is None                                   # hier klingelt nichts
        t = ctl.app_anruf_aktion({"aktion": "testen"})
        assert t["ok"] and gesendet[-1][2] == {"aktion": "testen"}
        assert ctl.app_anruf_aktion({"aktion": "ziel", "link": ""})["gesetzt"] is False
        assert ctl.app_anruf_aktion({"aktion": "ziel", "link": "quatsch"})["ok"] is False
    finally:
        ctl.shutdown()


def test_weiterleitung_kaputt_dann_klingelt_es_hier(tmp_path, monkeypatch):
    from assistant.app import controller_app_anruf as M

    def kaputt(*a, **k):
        raise OSError("kein Netz")

    monkeypatch.setattr(M, "weiterleiten", kaputt)
    ctl = _ctl_ohne_server(tmp_path)
    try:
        ctl.app_anruf_aktion({"aktion": "ziel", "link": "https://nova-ab12.onrender.com/?t=ABCDEFGHIJKLMNOPQRSTUVWX"})
        assert "Es klingelt auf deinem Handy" in ctl._app_anruf_klingeln("Hallo")
        assert AA.DIENST.klingelnd() is not None
    finally:
        ctl.shutdown()


def test_handy_nova_nimmt_klingeln_von_der_pc_nova_an_und_ignoriert_ziel_in_der_cloud(tmp_path, monkeypatch):
    ctl = _ctl_ohne_server(tmp_path)
    try:
        r = ctl.app_anruf_aktion({"aktion": "klingeln", "grund": "pc", "text": "Export fertig"})
        assert r["ok"] and AA.DIENST.klingelnd()["text"] == "Export fertig"
        monkeypatch.setenv("NOVA_CLOUD", "1")
        ctl.app_anruf_aktion({"aktion": "ziel", "link": "https://x.onrender.com/?t=ABCDEFGHIJKLMNOPQRSTUVWX"})
        assert ctl._app_anruf_ziel() is None
    finally:
        ctl.shutdown()


# ================================================================== Review-Fixes (16.12.2026)
# --- 1. Ein gesprochenes "nein" darf nie als Ja durchgehen -----------------------------------------------
@pytest.mark.parametrize("antwort", [
    "Sicher nicht.", "Mach das nicht!", "Mach es blo\u00df nicht", "Klar nicht", "Okay, nein, lieber nicht",
    "Genau nicht", "Nein", "N\u00f6", "Nee", "Lieber nicht", "Stopp", "Abbrechen", "Auf keinen Fall", "Niemals",
    "No", "Don't", "don\u2019t do it", "Ja, aber nicht jetzt", "Warte mal", "Lass es", "Vergiss es",
])
def test_ja_oder_nein_verneinung_ist_immer_nein(antwort):
    assert AA.ja_oder_nein(antwort) is False


@pytest.mark.parametrize("antwort", ["Ja", "Ja, mach", "Jawohl", "Okay", "Klar", "Genau", "Sicher.", "Gerne",
                                     "Ja bitte", "Mach!", "Einverstanden", "Yes", "Jo, leg los"])
def test_ja_oder_nein_klares_ja(antwort):
    assert AA.ja_oder_nein(antwort) is True


@pytest.mark.parametrize("antwort", ["", "   ", "Hmm", "\u00c4hm", "Bist du sicher?", "Ja?", "Vielleicht",
                                     "Sp\u00e4ter", "Was?"])
def test_ja_oder_nein_unklar(antwort):
    assert AA.ja_oder_nein(antwort) is None


class _FalscherSatz:
    """Das 'satz' des Dienstes - Antworten auf Rueckfragen kommen aus einer Liste (None = Anruf vorbei)."""

    anlass = "Test"

    def __init__(self, antworten, aufgelegt=False):
        self.antworten = list(antworten)
        self.fragen = []
        self._aufgelegt = aufgelegt          # True: None aus frage() heisst "aufgelegt" (sonst: Anruf steht noch)
        self._verbunden = True

    def __call__(self, satz):
        return True

    def verbunden(self):
        return self._verbunden

    def frage(self, text, timeout=60.0):
        self.fragen.append(text)
        antwort = self.antworten.pop(0) if self.antworten else None
        if antwort is None and self._aufgelegt:
            self._verbunden = False
        return antwort


def _bestaetigen_im_anruf(tmp_path, monkeypatch, satz):
    """Laesst den Controller im Anruf um Erlaubnis fragen -> (erlaubt?, Rueckfragen am PC)."""
    ctl = _ctl_ohne_server(tmp_path)
    am_pc, ergebnis = [], []
    try:
        monkeypatch.setattr(ctl.permissions, "confirm_fn", lambda b, r=None: am_pc.append(b) or True)
        monkeypatch.setattr(ctl, "_answer", lambda *a, **k: ergebnis.append(
            ctl.permissions.confirm_fn("die Datei l\u00f6schen", None)))
        ctl._app_anruf_antworten("L\u00f6sch die Datei", 1, satz)
    finally:
        ctl.shutdown()
    assert len(ergebnis) == 1
    return ergebnis[0], am_pc


@pytest.mark.parametrize("antwort", ["Sicher nicht.", "Mach das nicht!", "Mach es blo\u00df nicht", "Klar nicht",
                                     "Okay, nein, lieber nicht", "Genau nicht"])
def test_rueckfrage_im_anruf_nein_wird_nie_ja(tmp_path, monkeypatch, antwort):
    satz = _FalscherSatz([antwort])
    erlaubt, am_pc = _bestaetigen_im_anruf(tmp_path, monkeypatch, satz)
    assert erlaubt is False and am_pc == [] and len(satz.fragen) == 1


def test_rueckfrage_im_anruf_unklar_fragt_einmal_nach(tmp_path, monkeypatch):
    satz = _FalscherSatz(["Hmm", "Ja"])
    assert _bestaetigen_im_anruf(tmp_path, monkeypatch, satz) == (True, [])
    assert len(satz.fragen) == 2 and "nicht sicher verstanden" in satz.fragen[1]
    satz = _FalscherSatz(["Hmm", "\u00c4hm"])                    # zweimal unklar -> nein, kein drittes Mal
    assert _bestaetigen_im_anruf(tmp_path, monkeypatch, satz) == (False, [])
    assert len(satz.fragen) == 2
    satz = _FalscherSatz(["Ja"])
    assert _bestaetigen_im_anruf(tmp_path, monkeypatch, satz) == (True, []) and len(satz.fragen) == 1


def test_rueckfrage_nie_still_am_pc_solange_der_anruf_steht(tmp_path, monkeypatch):
    erlaubt, am_pc = _bestaetigen_im_anruf(tmp_path, monkeypatch, _FalscherSatz([None]))
    assert erlaubt is False and am_pc == []                       # Anruf steht: nein statt PC-Dialog ohne Ende
    erlaubt, am_pc = _bestaetigen_im_anruf(tmp_path, monkeypatch, _FalscherSatz([None], aufgelegt=True))
    assert erlaubt is True and am_pc == ["die Datei l\u00f6schen"]   # aufgelegt: wie gewohnt im Chat


def test_rueckfrage_im_anruf_sicher_nicht_ueber_den_server(app, tmp_path):
    ziel = tmp_path / "workspace" / "notiz.txt"
    script = [
        (anthro_msg([tool_use_block("datei_schreiben", "t1", {"pfad": "notiz.txt", "inhalt": "hallo"})],
                    stop_reason="tool_use"), []),
        _streamed("Dann nicht."),
    ]
    server = app(script, safe_mode=False, auto_confirm=False)
    server.controller.tool_ctx.extra["app_anruf"]("Kurzer Anlass")
    aid = AA.DIENST.klingelnd()["aid"]
    _req(server, "/api/app-anruf", {"aktion": "annehmen", "aid": aid})
    _req(server, "/api/app-anruf", {"aktion": "sagen", "aid": aid, "text": "Schreib eine Notiz"})
    saetze, _r = _bis_fertig(server, aid, 1)
    assert saetze[-1].startswith("Darf ich")
    assert _req(server, "/api/app-anruf", {"aktion": "sagen", "aid": aid, "text": "Sicher nicht."})[1]["z"] == 2
    saetze, _r = _bis_fertig(server, aid, 2)
    assert saetze == [AA.NACH_FRAGE, "Dann nicht."]
    assert not ziel.exists()                                       # "Sicher nicht." hat NICHT erlaubt


# --- 3. Nach einer unbeantworteten Rueckfrage bleibt die naechste im Anruf ---------------------------------
def test_zweite_rueckfrage_nach_unbeantworteter_bleibt_im_anruf():
    ergebnisse = []

    def antworten(text, z, satz):
        if text == "Hallo?":
            satz("Ich bin da.")
            return
        ergebnisse.append(satz.frage("Darf ich A? Sag ja oder nein.", timeout=0.3))   # bleibt unbeantwortet
        satz("Dann nicht A.")
        ergebnisse.append(satz.frage("Darf ich B? Sag ja oder nein.", timeout=10))
        satz("B ist erledigt.")

    d = AA.AppAnrufDienst(antworten=antworten, waechter=False, fueller=lambda z: None)
    aid = d.klingeln("x", "y")["aid"]
    d.annehmen(aid)
    z1 = d.sagen(aid, "Mach A und B")["z"]
    assert _bis(lambda: d.antwort(aid, z1, 0, 0)["fertig"])
    assert d.antwort(aid, z1, 0, 0)["saetze"] == ["Darf ich A? Sag ja oder nein."]
    assert _bis(lambda: ergebnisse == [""] and d._anruf.frage is not None)   # A: keine Antwort; B wartet
    assert d.status()["status"] == "verbunden"
    z2 = d.sagen(aid, "Hallo?")["z"]                       # das Handy hoert zu: B wird jetzt hier gestellt
    r = d.antwort(aid, z2, 0, 5)
    assert r["fertig"] and r["saetze"] == ["Darf ich B? Sag ja oder nein."]
    z3 = d.sagen(aid, "Ja")["z"]
    assert _bis(lambda: d.antwort(aid, z3, 0, 0)["fertig"])
    assert ergebnisse == ["", "Ja"]                        # B im Anruf beantwortet - nicht None (PC-Dialog)
    assert d.antwort(aid, z3, 0, 0)["saetze"] == [AA.NACH_FRAGE, "B ist erledigt.", "Ich bin da."]   # nichts stumm
    assert _bis(lambda: not d._anruf.arbeitet)


def test_nach_unbeantworteter_rueckfrage_spricht_die_antwort_bei_der_naechsten_aeusserung_weiter():
    weiter = threading.Event()

    def antworten(text, z, satz):
        if text == "Hallo?":
            satz("Und hallo.")
            return
        satz.frage("Darf ich? Sag ja oder nein.", timeout=0.2)
        weiter.wait(5)
        satz("Ich habe es gelassen.")

    d = AA.AppAnrufDienst(antworten=antworten, waechter=False, fueller=lambda z: None)
    aid = d.klingeln("x", "y")["aid"]
    d.annehmen(aid)
    z1 = d.sagen(aid, "Mach was")["z"]
    assert _bis(lambda: d.antwort(aid, z1, 0, 0)["fertig"] and d._anruf.frage is None and d._anruf.arbeitet)
    z2 = d.sagen(aid, "Hallo?")["z"]
    weiter.set()
    assert _bis(lambda: d.antwort(aid, z2, 0, 0)["fertig"])
    assert d.antwort(aid, z2, 0, 0)["saetze"] == ["Ich habe es gelassen.", "Und hallo."]


# --- 2. Hop-Schutz: weitergeleitete Anfragen werden nie nochmal weitergeleitet ------------------------------
def test_weitergeleitetes_testen_klingelt_hier(tmp_path, monkeypatch):
    from assistant.app import controller_app_anruf as M

    gesendet = []
    monkeypatch.setattr(M, "weiterleiten", lambda *a, **k: gesendet.append(a) or {"ok": True, "aid": "x"})
    ctl = _ctl_ohne_server(tmp_path)
    try:
        ctl.app_anruf_aktion({"aktion": "ziel", "link": "https://nova-ab12.onrender.com/?t=ABCDEFGHIJKLMNOPQRSTUVWX"})
        r = ctl.app_anruf_aktion({"aktion": "testen", M.WEITER_FELD: True})
        assert r["ok"] and gesendet == [] and AA.DIENST.status()["status"] == "klingelt"
    finally:
        ctl.shutdown()


def test_link_auf_sich_selbst_laeuft_nicht_im_kreis(app):
    server = app([])
    ctl = server.controller
    assert ctl._app_anruf_ziel_setzen(f"http://127.0.0.1:{server.port}/?t={server.token}")["ok"]
    start = time.monotonic()
    st, r = _req(server, "/api/app-anruf", {"aktion": "testen"}, timeout=20)
    assert st == 200 and r["ok"] and "Handy-Nova" in r["text"] and time.monotonic() - start < 10
    assert AA.DIENST.status()["status"] == "klingelt"                  # einmal weitergeleitet, dann hier geklingelt


def test_eigene_adresse_wird_nicht_als_ziel_gespeichert(tmp_path):
    from assistant.app.fensterport import port_merken

    port_merken(tmp_path, 51734)
    ctl = _ctl_ohne_server(tmp_path)
    try:
        for eigen in ("http://127.0.0.1:51734/?t=ABCDEFGHIJKLMNOPQRSTUVWX",
                      "http://localhost:51734/?t=ABCDEFGHIJKLMNOPQRSTUVWX"):
            r = ctl.app_anruf_aktion({"aktion": "ziel", "link": eigen})
            assert r["ok"] is False and "dieser Nova selbst" in r["error"]
        assert ctl._app_anruf_ziel() is None
        (tmp_path / "data" / "app_anruf_ziel.json").write_text(              # frueher gespeichert: wird ignoriert
            json.dumps({"link": "http://127.0.0.1:51734/?t=ABCDEFGHIJKLMNOPQRSTUVWX"}), encoding="utf-8")
        assert ctl._app_anruf_ziel() is None
        assert ctl.app_anruf_aktion({"aktion": "ziel",
                                     "link": "http://127.0.0.1:51735/?t=ABCDEFGHIJKLMNOPQRSTUVWX"})["ok"] is True
    finally:
        ctl.shutdown()


# --- 4. Der Schluessel geht nie an einen fremden Host und nie im Klartext ins Internet ------------------------
def test_link_nur_https_oder_heimnetz():
    from assistant.app.controller_app_anruf import ziel_aus_link

    t = "?t=ABCDEFGHIJKLMNOPQRSTUVWX"
    for gut in ("https://nova.example.com/", "https://8.8.8.8/", "http://127.0.0.1:8765/", "http://localhost:8765/",
                "http://192.168.1.20:8765/", "http://10.0.0.5/", "http://172.16.3.4:80/", "http://[::1]:8765/",
                "http://[fd00::1]:8765/"):
        assert ziel_aus_link(gut + t) is not None, gut
    for schlecht in ("http://nova.example.com/", "http://8.8.8.8/", "http://172.32.0.1/", "http://fritz.box/",
                     "http://192.168.1.5@evil.example.com/", "https://user@nova.example.com/",
                     "https://nova.example.com:99999/"):
        assert ziel_aus_link(schlecht + t) is None, schlecht


@pytest.fixture
def loopback_server():
    """Kleine HTTP-Server nur auf 127.0.0.1: antwort(handler) -> (code, koepfe, json). Merkt sich jede Anfrage."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    server = []

    def make(antwort):
        gesehen = []

        class H(BaseHTTPRequestHandler):
            def _alles(self):
                laenge = int(self.headers.get("Content-Length") or 0)
                roh = self.rfile.read(laenge) if laenge else b""
                gesehen.append({"methode": self.command, "token": self.headers.get("X-KI-Token"),
                                "weiter": self.headers.get("X-Nova-Weiter"), "body": json.loads(roh or b"{}")})
                code, koepfe, body = antwort(self)
                daten = json.dumps(body).encode()
                self.send_response(code)
                for k, v in koepfe.items():
                    self.send_header(k, v)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(daten)))
                self.end_headers()
                self.wfile.write(daten)

            do_GET = do_POST = _alles

            def log_message(self, *a):
                pass

        srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        server.append(srv)
        return f"http://127.0.0.1:{srv.server_address[1]}", gesehen

    yield make
    for srv in server:
        srv.shutdown()
        srv.server_close()


@pytest.mark.parametrize("code", [301, 302, 303, 307, 308])
def test_weiterleitung_folgt_keiner_umleitung(loopback_server, code):
    from assistant.app import controller_app_anruf as M

    fremd, fremd_gesehen = loopback_server(lambda h: (200, {}, {"ok": True, "aid": "x"}))
    umleiter, gesehen = loopback_server(lambda h: (code, {"Location": fremd + "/api/app-anruf"}, {}))
    with pytest.raises(urllib.error.HTTPError):
        M.weiterleiten(umleiter, "GEHEIMER-SCHLUESSEL-1234567890", {"aktion": "testen"}, timeout=5)
    assert len(gesehen) == 1 and fremd_gesehen == []           # der Schluessel ging nie an die neue Adresse


def test_weiterleitung_traegt_die_hop_marke_und_bleibt_bei_klartext_weg(loopback_server):
    from assistant.app import controller_app_anruf as M

    basis, gesehen = loopback_server(lambda h: (200, {}, {"ok": True, "aid": "x"}))
    assert M.weiterleiten(basis, "S" * 24, {"aktion": "klingeln", "text": "Hallo"}, timeout=5) == {"ok": True, "aid": "x"}
    assert gesehen[0]["token"] == "S" * 24 and gesehen[0]["weiter"] == "1"
    assert gesehen[0]["body"] == {"aktion": "klingeln", "text": "Hallo", M.WEITER_FELD: True}
    with pytest.raises(ValueError):                             # http ins Internet: gar nicht erst senden
        M.weiterleiten("http://nova.example.com", "S" * 24, {"aktion": "testen"}, timeout=1)


def test_telefon_ueber_anbieter_und_sim_stick_werten_ein_nein_nie_als_ja():
    from assistant.anruf_gespraech import Gespraech
    from assistant.sim_telefon import SimGespraech

    for klasse in (Gespraech, SimGespraech):
        g = object.__new__(klasse)
        for antwort, erwartet in (("Sicher nicht.", False), ("Mach das nicht!", False), ("Okay, nein, lieber nicht", False),
                                  ("Ja, mach das.", True), ("Klar, gerne.", True), ("", False)):
            g.fragen = lambda frage, a=antwort: a
            assert g.darf_ich("Datei l\u00f6schen") is erwartet, (klasse.__name__, antwort)
