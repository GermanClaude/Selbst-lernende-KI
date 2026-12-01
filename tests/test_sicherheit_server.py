"""Aktiver Sicherheits-Check des lokalen Nova-Servers (autorisiert: eigene App, eigener Rechner).
Versucht typische Web-Angriffe gegen den echten AppServer und schreibt fest, dass die Abwehr greift:
  - Datei-Pfad-Durchgriff (Path Traversal) auf /static -> darf NIE Quellcode/Geheimnisse ausliefern
  - API ohne/falschem Token -> verweigert
  - fremder Host-Header -> verweigert
  - der Kontrollfall (richtiger Token) -> erlaubt
Schlaegt einer dieser Tests fehl, ist das eine echte Luecke."""
import json
import urllib.error
import urllib.request

import pytest

from assistant.app.controller import AppController
from assistant.app.server import AppServer
from assistant.config import load_config


@pytest.fixture
def server(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    srv = AppServer(lambda broadcast: AppController(cfg, broadcast))
    srv.start()
    try:
        yield srv
    finally:
        srv.controller.shutdown()
        srv.stop()


def _roh(server, path, token=None, host=None, accept="application/json", method="GET", body=None):
    url = f"http://127.0.0.1:{server.port}{path}"
    headers = {"Accept": accept}
    if token:
        headers["X-KI-Token"] = token
    if host:
        headers["Host"] = host
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


# -- Angriff 1: Pfad-Durchgriff auf /static --------------------------------------------
TRAVERSAL = [
    "/static/../server.py",
    "/static/../../__init__.py",
    "/static/..%2f..%2fserver.py",
    "/static/%2e%2e/%2e%2e/server.py",
    "/static/....//....//server.py",
    "/static/../../../../../../etc/passwd",
    "/static/..\\..\\server.py",
]


def test_pfad_durchgriff_liefert_keinen_quellcode(server):
    for pfad in TRAVERSAL:
        code, body = _roh(server, pfad, token=server.token)
        assert code in (403, 404), f"{pfad}: unerwartet {code}"
        low = body.lower()
        # typische Quellcode-/Geheimnis-Marker duerfen NIE auftauchen
        for marker in (b"def run_helper", b"appserver", b"private key", b"-----begin",
                       b"root:x:", b"import "):
            assert marker not in low, f"{pfad}: Inhalt durchgesickert ({marker!r})"


# -- Angriff 2: API ohne / mit falschem Token ------------------------------------------
def test_api_ohne_token_verweigert(server):
    for pfad in ("/api/state", "/api/history", "/api/appearance"):
        code, _ = _roh(server, pfad)                       # gar kein Token
        assert code == 403, f"{pfad} ohne Token: {code}"
    code, _ = _roh(server, "/api/state", token="falsch")   # falscher Token
    assert code == 403
    code, _ = _roh(server, "/api/send", token="falsch", method="POST", body={"text": "hi"})
    assert code == 403


# -- Angriff 3: fremder Host-Header ----------------------------------------------------
def test_fremder_host_verweigert(server):
    code, _ = _roh(server, "/api/state", token=server.token, host="angreifer.example")
    assert code == 403, f"fremder Host sollte abgelehnt werden, war {code}"


# -- Kontrollfall: mit richtigem Token geht es (sonst waeren obige Tests wertlos) -------
def test_kontrollfall_mit_token_erlaubt(server):
    code, body = _roh(server, "/api/state", token=server.token)
    assert code == 200
    d = json.loads(body)
    assert d.get("version")
