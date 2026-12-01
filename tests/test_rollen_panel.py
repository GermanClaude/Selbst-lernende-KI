"""Themen-Modi-Reiter (Experten-Rollen) auf Controller- und Routen-Ebene.

Die Rollen-Daten selbst testet test_rollen.py; hier geht es um den Reiter: Liste lesen, Umschalten,
Abschalten und die Premium-Sperre (ohne Premium nur Liste, kein Umschalten)."""
import json
import urllib.error
import urllib.request

import pytest

from assistant import rollen as R
from assistant.app.controller import AppController
from assistant.app.server import AppServer
from assistant.config import load_config


def _ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda *_: None)


def _frei(monkeypatch):
    """Premium vortaeuschen: stufe 'owner', alle Funktionen frei."""
    import assistant.premium as PM
    monkeypatch.setattr(PM, "stufe", lambda *a, **k: "owner")
    monkeypatch.setattr(PM, "features", lambda *a, **k: None)


# -- Controller -------------------------------------------------------------------
def test_zustand_listet_alle_rollen_und_ist_ohne_premium_gesperrt(tmp_path):
    ctl = _ctl(tmp_path)
    r = ctl.rollen_zustand()
    assert r["ok"] and r["frei"] is False          # ohne Premium: nur anschauen
    schluessel = {x["schluessel"] for x in r["rollen"]}
    # die 27 Themen-Modi + die aelteren Coach-Rollen sind alle dabei
    assert {"coder", "tagesanker", "postordnung", "druckteile", "gespraechsnotizen"} <= schluessel
    assert len(r["rollen"]) == len(R.KATALOG)
    assert r["aktiv"] == "" and r["aktiv_name"] == ""
    # Schluessel bleibt roh (nicht verumlautet), Name bekommt echte Umlaute
    gn = next(x for x in r["rollen"] if x["schluessel"] == "gespraechsnotizen")
    assert gn["name"] == "Gespraechsnotizen" or "ä" in gn["name"]  # Name darf huebsch sein, Schluessel nicht


def test_setzen_ohne_premium_wird_abgelehnt(tmp_path):
    ctl = _ctl(tmp_path)
    r = ctl.rollen_setzen("coder")
    assert r["ok"] is False and "Premium" in r["error"]
    assert R.aktive(ctl.config.project_root) == ""   # nichts gesetzt


def test_setzen_und_abschalten_mit_premium(tmp_path, monkeypatch):
    _frei(monkeypatch)
    ctl = _ctl(tmp_path)
    r = ctl.rollen_setzen("tagesanker")
    assert r["ok"] and r["aktiv"] == "tagesanker" and r["frei"] is True
    assert R.aktive(ctl.config.project_root) == "tagesanker"
    # wechseln
    r = ctl.rollen_setzen("coder")
    assert r["aktiv"] == "coder"
    # abschalten
    r = ctl.rollen_aus()
    assert r["ok"] and r["aktiv"] == ""
    assert R.aktive(ctl.config.project_root) == ""


def test_unbekannte_rolle_mit_premium(tmp_path, monkeypatch):
    _frei(monkeypatch)
    ctl = _ctl(tmp_path)
    r = ctl.rollen_setzen("gibtsnicht")
    assert r["ok"] is False and "Unbekannt" in r["error"]


# -- End-to-End ueber den echten AppServer ----------------------------------------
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


def _req(server, path, body=None):
    headers = {"Content-Type": "application/json", "X-KI-Token": server.token}
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"http://127.0.0.1:{server.port}{path}", data=data,
                                 headers=headers, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as exc:
        return exc.code, None


def test_api_rollen_get_und_post(server, monkeypatch):
    _frei(monkeypatch)
    code, r = _req(server, "/api/rollen")
    assert code == 200 and r["ok"] and any(x["schluessel"] == "coder" for x in r["rollen"])
    code, r = _req(server, "/api/rollen", {"action": "setzen", "schluessel": "lerncoach"})
    assert code == 200 and r["ok"] and r["aktiv"] == "lerncoach"
    code, r = _req(server, "/api/rollen", {"action": "aus"})
    assert code == 200 and r["ok"] and r["aktiv"] == ""
    code, r = _req(server, "/api/rollen", {"action": "quatsch"})
    assert code == 200 and r["ok"] is False
