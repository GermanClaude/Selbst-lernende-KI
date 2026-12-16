"""Nova-Browser (eigener Edge/Chrome ueber CDP): Adressen, Freigaben, WebSocket, Darstellung, Werkzeug.
Kein echter Browser, kein Netz - nur Loopback und Attrappen."""
from __future__ import annotations

import base64
import hashlib
import json
import socket
import struct
import threading
from pathlib import Path

import pytest

from assistant import nova_browser as NB
from assistant.permissions import Risk
from assistant.tools.base import ToolContext
from assistant.tools.browser_tool import BrowserTool


# ------------------------------------------------------------------------------------------- Adressen / Freigaben
@pytest.mark.parametrize("roh", ["http://localhost:8765/?t=x", "http://127.0.0.1/", "http://[::1]/", "file:///C:/x.txt",
                                 "javascript:alert(1)", "http://192.168.178.1/", "fritz.box", "http://a.localhost/",
                                 "chrome://settings", "http://0.0.0.0/", ""])
def test_gesperrte_adressen(roh):
    with pytest.raises(NB.BrowserFehler):
        NB.adresse_pruefen(roh)


def test_adresse_bekommt_https_und_heimnetz_nur_auf_wunsch():
    assert NB.adresse_pruefen("amazon.de") == "https://amazon.de"
    assert NB.adresse_pruefen("https://de.wikipedia.org/wiki/X") == "https://de.wikipedia.org/wiki/X"
    assert NB.adresse_pruefen("http://192.168.178.1/", heimnetz=True) == "http://192.168.178.1/"


@pytest.mark.parametrize("text,folgen", [("Jetzt kaufen", True), ("Zahlungspflichtig bestellen", True),
                                         ("Senden", True), ("Konto l\u00f6schen", True), ("Jetzt spenden", True),
                                         ("Abo k\u00fcndigen", True), ("Place order", True),
                                         ("Suchen", False), ("Weiter", False), ("Anmelden", False),
                                         ("In den Warenkorb", False), ("Mehr erfahren", False)])
def test_knoepfe_mit_folgen(text, folgen):
    assert NB.hat_folgen(text) is folgen


# ------------------------------------------------------------------------------------------- WebSocket (Loopback)
def _server_rahmen(opcode: int, daten: bytes, fin: bool = True) -> bytes:
    n = len(daten)
    b1 = (0x80 if fin else 0) | opcode
    if n < 126:
        return struct.pack("!BB", b1, n) + daten
    if n < 65536:
        return struct.pack("!BBH", b1, 126, n) + daten
    return struct.pack("!BBQ", b1, 127, n) + daten


def _lies_client_rahmen(conn) -> tuple[int, bytes]:
    def genau(n):
        d = b""
        while len(d) < n:
            d += conn.recv(n - len(d))
        return d
    b1, b2 = genau(2)
    n = b2 & 0x7F
    if n == 126:
        (n,) = struct.unpack("!H", genau(2))
    elif n == 127:
        (n,) = struct.unpack("!Q", genau(8))
    assert b2 & 0x80, "Client-Rahmen muessen maskiert sein"
    maske = genau(4)
    daten = bytes(b ^ maske[i % 4] for i, b in enumerate(genau(n)))
    return b1 & 0x0F, daten


def test_websocket_handschlag_stuecke_ping_und_grosse_nachricht():
    lauscher = socket.socket()
    lauscher.bind(("127.0.0.1", 0))
    lauscher.listen(1)
    port = lauscher.getsockname()[1]
    erhalten = {}
    gross = "x" * 70000

    def server():
        conn, _ = lauscher.accept()
        anfrage = b""
        while b"\r\n\r\n" not in anfrage:
            anfrage += conn.recv(4096)
        key = [z.split(b": ")[1] for z in anfrage.split(b"\r\n") if z.lower().startswith(b"sec-websocket-key")][0]
        accept = base64.b64encode(hashlib.sha1(key + NB._GUID.encode()).digest())
        conn.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                     b"Sec-WebSocket-Accept: " + accept + b"\r\n\r\n")
        conn.sendall(_server_rahmen(0x9, b"hi"))                                  # Ping zuerst
        conn.sendall(_server_rahmen(0x1, b'{"a":', fin=False) + _server_rahmen(0x0, b"1}"))  # in zwei Stuecken
        conn.sendall(_server_rahmen(0x1, gross.encode()))
        erhalten["pong"] = _lies_client_rahmen(conn)
        erhalten["text"] = _lies_client_rahmen(conn)
        conn.sendall(_server_rahmen(0x8, b""))
        conn.close()

    t = threading.Thread(target=server, daemon=True)
    t.start()
    ws = NB.WebSocket("127.0.0.1", port, "/devtools/page/1", timeout=5)
    assert ws.empfangen(5) == '{"a":1}'
    assert ws.empfangen(5) == gross
    ws.senden("hallo \u00e4")
    with pytest.raises(ConnectionError):
        ws.empfangen(5)
    t.join(5)
    lauscher.close()
    assert erhalten["pong"] == (0xA, b"hi")
    assert erhalten["text"] == (0x1, "hallo \u00e4".encode())


# ------------------------------------------------------------------------------------------- CDP mit Attrappe
class FakeWS:
    def __init__(self, antworten=None, vorher=None):
        self.gesendet = []
        self.eingang = list(vorher or [])
        self.antworten = antworten or {}

    def senden(self, text):
        m = json.loads(text)
        self.gesendet.append(m)
        a = self.antworten.get(m["method"], {})
        if isinstance(a, dict) and "error" in a:
            self.eingang.append({"id": m["id"], "error": a["error"]})
        else:
            self.eingang.append({"id": m["id"], "result": a})

    def empfangen(self, timeout=None):
        if not self.eingang:
            raise TimeoutError("leer")
        return json.dumps(self.eingang.pop(0))

    def schliessen(self):
        pass


def test_cdp_ordnet_antworten_zu_und_sammelt_ereignisse():
    ws = FakeWS({"Page.navigate": {"frameId": "F"}, "Kaputt.x": {"error": {"message": "nein"}}},
                vorher=[{"method": "Page.frameStartedLoading", "params": {}}])
    cdp = NB.Cdp(ws)
    assert cdp.befehl("Page.navigate", {"url": "https://x.de"}) == {"frameId": "F"}
    assert cdp.warte_auf(("Page.frameStartedLoading",), 0.1)["method"] == "Page.frameStartedLoading"
    assert cdp.warte_auf(("Page.loadEventFired",), 0.05) is None
    with pytest.raises(NB.CdpFehler):
        cdp.befehl("Kaputt.x")


def test_start_mit_eigenem_profil_unsichtbar_und_normaler_kennung(tmp_path):
    gestartet = {}
    ws = FakeWS({"Browser.getVersion": {"userAgent": "Mozilla/5.0 HeadlessChrome/140.0"}})

    class Proc:
        def poll(self):
            return 0                       # Zwischenprozess ist gleich wieder weg - das ist normal

    def starten(argumente, **k):
        gestartet["args"] = argumente
        (tmp_path / "p" / "DevToolsActivePort").write_text("54321\n/devtools/browser/x", encoding="utf-8")
        return Proc()

    def http(url):
        if url.endswith("/json/list"):
            return json.dumps([{"type": "page", "id": "T1", "webSocketDebuggerUrl": "ws://127.0.0.1:54321/devtools/page/T1"}])
        raise OSError("kein alter Browser")

    b = NB.NovaBrowser(tmp_path / "p", browser_exe=lambda: "C:/edge.exe", starten=starten, http_holen=http,
                       verbinden=lambda url: ws)
    b.starten(sichtbar=False)
    args = gestartet["args"]
    assert args[0] == "C:/edge.exe" and "--headless=new" in args and "--remote-debugging-port=0" in args
    assert any(a.startswith("--user-data-dir=") and a.endswith("p") for a in args)
    assert b.port == 54321 and b.ziel_id == "T1"
    ua = [m for m in ws.gesendet if m["method"] == "Emulation.setUserAgentOverride"]
    assert ua and "Headless" not in ua[0]["params"]["userAgent"]


def test_ohne_browser_klare_meldung(tmp_path):
    b = NB.NovaBrowser(tmp_path / "p", browser_exe=lambda: None)
    with pytest.raises(NB.BrowserFehler, match="Edge oder Chrome"):
        b.starten()


# ------------------------------------------------------------------------------------------- Darstellung
def test_darstellung_zeigt_keine_geheimen_werte():
    stand = {"titel": "Login", "url": "https://x.de/login", "weitere": 3, "text": "Bitte anmelden",
             "elemente": [
                 {"ref": "e1", "rolle": "textfeld", "name": "E-Mail", "wert": "a@b.de", "sicht": True},
                 {"ref": "e2", "rolle": "textfeld", "name": "Passwort", "geheim": True, "gefuellt": True, "sicht": True},
                 {"ref": "e3", "rolle": "auswahl", "name": "Land", "wert": "DE", "optionen": ["DE", "AT"], "sicht": True},
                 {"ref": "e4", "rolle": "link", "name": "Hilfe", "ziel": "/hilfe", "sicht": False},
             ]}
    text = NB.darstellen(stand, "Ge\u00f6ffnet")
    assert '[e1] Textfeld "E-Mail" = "a@b.de"' in text
    assert '[e2] Textfeld "Passwort" (geheim, ausgef\u00fcllt)' in text
    assert '{DE | AT}' in text and "-> /hilfe" in text and "weiter unten" in text
    assert "+3 weitere" in text and "Bitte anmelden" in text


# ------------------------------------------------------------------------------------------- Werkzeug
class Perm:
    def __init__(self, nein=False):
        self.aufrufe = []
        self.nein = nein

    def require(self, risk, beschreibung, zerstoerend=False):
        self.aufrufe.append((risk, beschreibung))
        if self.nein and risk >= Risk.DANGEROUS:
            from assistant.permissions import PermissionError_

            raise PermissionError_("Vom Nutzer abgelehnt.")


class FakeBrowser:
    """Verhaelt sich wie NovaBrowser, ohne echten Browser."""

    def __init__(self, ziele=None):
        self.lock = threading.RLock()
        self.cdp = type("C", (), {"ereignisse": []})()
        self.doc = "d1"
        self.ziele = ziele or {}
        self.log = []
        self.offen = False

    def laeuft(self):
        return self.offen

    def starten(self, sichtbar=False):
        self.offen = True
        self.log.append(("starten", sichtbar))

    def beenden(self):
        self.offen = False

    def navigieren(self, url):
        self.log.append(("nav", url))

    def lesen(self, suche="", kurz=False):
        return {"titel": "T", "url": "https://x.de/", "elemente": [{"ref": "e9", "rolle": "button", "name": "OK",
                                                                    "sicht": True}], "text": ""}

    def ziel(self, ref):
        return self.ziele.get(ref, {"fehler": "ref_alt"})

    def fokus(self, ref, ersetzen=True):
        z = self.ziele.get(ref)
        return dict(z, ok=True) if z else {"fehler": "ref_weg"}

    def maus_klick(self, x, y):
        self.log.append(("klick", x, y))

    def _laden_abwarten(self, start_frist=0.0, max_s=12.0):
        pass

    def neue_seite_pruefen(self):
        return False

    def text_einfuegen(self, text):
        self.log.append(("text", text))

    def taste(self, t):
        self.log.append(("taste", t))

    def js(self, ausdruck, timeout=10.0):
        return "https://x.de/" if ausdruck == "location.href" else {}


def _ctx(b, perm=None):
    return ToolContext(permissions=perm or Perm(), extra={"nova_browser": b})


def test_kaufen_braucht_hoechste_freigabe_weiter_nicht():
    b = FakeBrowser({"e1": {"x": 5, "y": 6, "ok": True, "name": "Jetzt kaufen"},
                     "e2": {"x": 1, "y": 2, "ok": True, "name": "Weiter"}})
    perm = Perm()
    BrowserTool().run(_ctx(b, perm), aktion="klicken", ref="e1")
    BrowserTool().run(_ctx(b, perm), aktion="klicken", ref="e2")
    assert perm.aufrufe[0][0] == Risk.DANGEROUS and "Jetzt kaufen" in perm.aufrufe[0][1]
    assert perm.aufrufe[1][0] == Risk.MODERATE
    assert ("klick", 5.0, 6.0) in b.log and ("klick", 1.0, 2.0) in b.log


def test_abgelehnter_kauf_klickt_nicht():
    b = FakeBrowser({"e1": {"x": 5, "y": 6, "ok": True, "name": "Zahlungspflichtig bestellen"}})
    out = BrowserTool().run(_ctx(b, Perm(nein=True)), aktion="klicken", ref="e1")
    assert "nicht erlaubt" in str(out) and not [x for x in b.log if x[0] == "klick"]


def test_geheimes_feld_hoechste_freigabe_und_wert_bleibt_geheim():
    b = FakeBrowser({"e3": {"name": "Passwort", "geheim": True, "x": 1, "y": 1}})
    perm = Perm()
    out = str(BrowserTool().run(_ctx(b, perm), aktion="tippen", ref="e3", text="supergeheim123"))
    assert perm.aufrufe[0][0] == Risk.DANGEROUS
    assert "supergeheim123" not in out and "(geheim)" in out
    assert ("text", "supergeheim123") in b.log


def test_mehrere_schritte_in_einem_aufruf_und_abbruch_beim_fehler():
    b = FakeBrowser({"e1": {"name": "E-Mail", "x": 1, "y": 1, "ok": True},
                     "e2": {"name": "Anmelden", "x": 3, "y": 4, "ok": True}})
    out = str(BrowserTool().run(_ctx(b), schritte=[
        {"aktion": "tippen", "ref": "e1", "text": "a@b.de"},
        {"aktion": "klicken", "ref": "e2"},
        {"aktion": "klicken", "ref": "e77"},          # veraltet -> Abbruch mit Hinweis
        {"aktion": "klicken", "ref": "e2"},
    ]))
    assert "1. In \u201eE-Mail\u201c getippt" in out and "2. Geklickt: \u201eAnmelden\u201c" in out
    assert "3. klicken: Fehler" in out and "gilt nicht mehr" in out and "4." not in out
    assert [x for x in b.log if x[0] == "klick"] == [("klick", 3.0, 4.0)]
    assert "[e9] Knopf" in out                       # Stand nach dem letzten Schritt


def test_verdecktes_ziel_wird_nicht_geklickt():
    b = FakeBrowser({"e1": {"x": 1, "y": 1, "ok": False, "verdeckt": "div Cookies akzeptieren", "name": "Suchen"}})
    out = str(BrowserTool().run(_ctx(b), aktion="klicken", ref="e1"))
    assert "verdeckt" in out and "Cookies" in out and not [x for x in b.log if x[0] == "klick"]


def test_eigener_rechner_wird_nicht_geoeffnet():
    b = FakeBrowser()
    out = str(BrowserTool().run(_ctx(b), aktion="oeffnen", url="http://127.0.0.1:8765/?t=geheim"))
    assert "Fehler" in out and "Selbstschutz" in out and not [x for x in b.log if x[0] == "nav"]


def test_im_testlauf_startet_kein_echter_browser():
    out = str(BrowserTool().run(ToolContext(permissions=Perm(), extra={}), aktion="oeffnen", url="example.com"))
    assert "Testlauf" in out


def test_werkzeug_ist_registriert_kern_und_im_prompt():
    from assistant import gehirnwahl
    from assistant.tools import build_registry

    assert build_registry().get("browser") is not None
    assert "browser" in gehirnwahl.KERN_WERKZEUGE
    assert "strict" not in BrowserTool().spec()
    src = Path(__file__).resolve().parents[1].joinpath("assistant", "personality.py").read_text(encoding="utf-8")
    assert "=== WEBSEITEN: NOVA-BROWSER ===" in src and "+ browser_block" in src


# ------------------------------------------------------------------------------------------- PowerShell-Helfer (Tempo)
def test_powershell_helfer_nie_im_testlauf_und_nicht_mit_eigenem_lauf():
    from assistant import windows_steuerung as W

    assert W._arbeiter_nutzen(W.subprocess.run) is False          # Testlauf: nie ein echter Helfer
    assert W._arbeiter_nutzen(lambda *a, **k: None) is False


def test_powershell_helfer_protokoll_mit_attrappe(monkeypatch):
    import base64 as b64
    import queue

    from assistant import windows_steuerung as W

    a = W._Arbeiter()

    class Ein:
        def __init__(self):
            self.puffer = b""

        def write(self, daten):
            auftrag = json.loads(b64.b64decode(daten.strip()).decode("utf-8"))
            args = json.loads(auftrag["args"])
            if args.get("kaputt"):
                a.zeilen.put(W._ENDE_MARKE + "ERR " + b64.b64encode("Kein Fenster".encode()).decode())
            else:
                a.zeilen.put("Nebenausgabe")
                a.zeilen.put(W._ENDE_MARKE + "OK " + b64.b64encode(b'{"ok":true}').decode())

        def flush(self):
            pass

    class Proc:
        stdin = Ein()

        def poll(self):
            return None

        def kill(self):
            pass

    def starten():
        a.proc = Proc()

    monkeypatch.setattr(a, "_starten", starten)
    a.zeilen = queue.Queue()
    assert a.ausfuehren("Aus @{}", json.dumps({"x": 1}), 2) == '{"ok":true}'
    with pytest.raises(W.SteuerFehler, match="Kein Fenster"):
        a.ausfuehren("Aus @{}", json.dumps({"kaputt": 1}), 2)


# ------------------------------------------------------------------------------------------- localhost-Bremse (Tempo)
def test_lokale_gehirne_ueber_127_statt_localhost():
    from assistant import ollama

    ollama._SCHNELL_LOKAL.clear()
    gesehen = []

    class Sock:
        def close(self):
            pass

    def da(adr, timeout):
        gesehen.append(adr)
        return Sock()

    def weg(adr, timeout):
        raise ConnectionRefusedError

    assert ollama.verbindungs_adresse("http://localhost:11434", verbinden=da) == "http://127.0.0.1:11434"
    assert gesehen == [("127.0.0.1", 11434)]
    assert ollama.verbindungs_adresse("http://localhost:11434", verbinden=weg) == "http://127.0.0.1:11434"  # gemerkt
    assert ollama.verbindungs_adresse("http://localhost:1234/v1", verbinden=weg) == "http://localhost:1234/v1"
    assert ollama.verbindungs_adresse("https://localhost:11434", verbinden=da) == "https://localhost:11434"
    assert ollama.verbindungs_adresse("http://192.168.0.5:11434", verbinden=da) == "http://192.168.0.5:11434"
    assert ollama.Dienst("http://localhost:11434", http=lambda *a, **k: None)._basis == "http://localhost:11434"
    ollama._SCHNELL_LOKAL.clear()


def test_server_meldet_getrennte_verbindungen_nicht_als_fehler(capsys):
    from assistant.app.server import _LeiserServer

    srv = _LeiserServer(("127.0.0.1", 0), __import__("http.server").server.BaseHTTPRequestHandler)
    try:
        for fehler in (ConnectionResetError(), ConnectionAbortedError(), BrokenPipeError()):
            try:
                raise fehler
            except OSError:
                srv.handle_error(None, ("127.0.0.1", 1))
        assert capsys.readouterr().err == ""
        try:
            raise ValueError("echter Fehler")
        except ValueError:
            srv.handle_error(None, ("127.0.0.1", 1))
        assert "echter Fehler" in capsys.readouterr().err
    finally:
        srv.server_close()
