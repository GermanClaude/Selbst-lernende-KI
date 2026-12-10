"""Webserver-Feinschliff: /custom.css nur mit Schluessel, Zeitlimit gegen langsame Verbindungen (Slowloris).

Alles lokal auf 127.0.0.1 mit einem Platzhalter-Controller - kein Netz nach draussen.
"""
import http.client
import socket
import time
from urllib.parse import quote

import pytest

from assistant.app import server as S
from assistant.app.server import AppServer

TOKEN = "feinschliff-test-schluessel+abcdefghij"


class FakeCtl:
    def state(self):
        return {"ok": True}

    def custom_css(self):
        return ".x{color:red}"


@pytest.fixture
def server():
    s = AppServer(lambda b: FakeCtl(), port=0, token=TOKEN)
    s.start()
    yield s
    s.stop()


def _get(server, pfad):
    c = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
    c.request("GET", pfad)
    r = c.getresponse()
    return r.status, r.read()


def test_custom_css_nur_mit_schluessel(server):
    assert _get(server, "/custom.css")[0] == 403
    assert _get(server, "/custom.css?t=falsch-falsch-falsch-falsch")[0] == 403
    code, body = _get(server, "/custom.css?t=" + quote(TOKEN, safe=""))
    assert code == 200 and body == b".x{color:red}"


def test_startseite_bringt_den_schluessel_im_css_link_mit(server):
    code, body = _get(server, "/?t=" + quote(TOKEN, safe=""))
    assert code == 200
    assert b'href="/custom.css?t=' + quote(TOKEN, safe="").encode() + b'"' in body
    assert b'href="/custom.css"' not in body
    # Ohne gueltigen Schluessel gibt es die Seite (und damit den Link) gar nicht.
    assert _get(server, "/")[0] == 403


def test_js_laedt_eigenes_css_mit_schluessel():
    from pathlib import Path

    js = (Path(S.__file__).parent / "static" / "app.js").read_text(encoding="utf-8")
    assert "'/custom.css?v=' + Date.now() + '&t=' + encodeURIComponent(TOKEN)" in js


def test_handler_hat_zeitlimit(server):
    assert server.httpd.RequestHandlerClass.timeout == S._SOCKET_TIMEOUT
    assert 15 < S._SOCKET_TIMEOUT <= 120      # ueber dem 15-s-Ping des Ereignisstroms, unter "ewig"


def test_tropfende_verbindung_wird_geschlossen(monkeypatch):
    monkeypatch.setattr(S, "_SOCKET_TIMEOUT", 0.5)
    s = AppServer(lambda b: FakeCtl(), port=0, token=TOKEN)
    s.start()
    try:
        sock = socket.create_connection(("127.0.0.1", s.port), timeout=5)
        sock.sendall(b"GET /custom.css HTTP/1.1\r\nHost: 127.0.0.1")   # Kopf nie fertig
        start = time.monotonic()
        rest = sock.recv(1024)                  # der Server legt auf, statt ewig zu warten
        assert rest == b"" and time.monotonic() - start < 4
        sock.close()
    finally:
        s.stop()
