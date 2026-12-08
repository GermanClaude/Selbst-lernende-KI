"""Tests fuers Live-Fenster mit 2 Modi (live.html/live.js + Anbindung):
Melder-Haken in live_coding, die /live-Route, das Werkzeug-Oeffnen ueber den App-Haken und das
livecode-Ereignis im Web-Kanal. Es wird KEIN echtes Fenster geoeffnet (Fenster-Werkzeug ist ein Fake)."""
from __future__ import annotations

import json
import queue
import time
import types
import urllib.error
import urllib.request

import pytest

from assistant import live_coding
from assistant.app.controller import AppController
from assistant.app.server import AppServer
from assistant.config import PermissionSettings, load_config
from assistant.permissions import PermissionManager
from assistant.tools import ToolContext, build_registry
from assistant.tools.livefenster_tool import LiveFensterTool
from tests._fakes import AnthroClient


def _pm(tmp_path):
    return PermissionManager(PermissionSettings(safe_mode=False, auto_confirm=True, use_quarantine=True),
                             tmp_path, confirm_fn=lambda m, r: True)


# ================== Melder (Web-Relais fuer Datei-Inhalte) ==========================
def test_melder_bekommt_schreibvorgaenge_auch_ohne_tkinter():
    rufe = []
    live_coding.melder_setzen(lambda p, i, a: rufe.append((p, i, a)))
    try:
        live_coding.zeige("x.py", "print(1)", "schreibt")
        assert rufe == [("x.py", "print(1)", "schreibt")]
    finally:
        live_coding.melder_setzen(None)
    rufe.clear()
    live_coding.zeige("y.py", "x", "schreibt")        # abgemeldet -> still
    assert rufe == []


def test_melder_fehler_stoert_den_schreibvorgang_nicht():
    live_coding.melder_setzen(lambda p, i, a: (_ for _ in ()).throw(RuntimeError("autsch")))
    try:
        live_coding.zeige("z.py", "x", "schreibt")    # darf NICHT werfen
    finally:
        live_coding.melder_setzen(None)


def test_dateiwerkzeug_speist_den_melder(tmp_path):
    rufe = []
    live_coding.melder_setzen(lambda p, i, a: rufe.append((str(p), i, a)))
    try:
        reg = build_registry()
        ctx = ToolContext(permissions=_pm(tmp_path), memory=None)
        reg.execute(ctx, "datei_schreiben", {"pfad": "code.py", "inhalt": "a = 1\n"})
        assert rufe and rufe[-1][1] == "a = 1\n" and rufe[-1][2] in ("erstellt", "schreibt")
    finally:
        live_coding.melder_setzen(None)


# ================== Werkzeug live_fenster: Web-Fenster vs. Tkinter ==================
def _ctx(tmp_path, extra=None):
    e = {"config": types.SimpleNamespace(project_root=tmp_path)}
    if extra:
        e.update(extra)
    return ToolContext(permissions=None, extra=e)


def test_werkzeug_nutzt_web_fenster_wenn_haken_da(tmp_path, monkeypatch):
    monkeypatch.setattr("assistant.premium.stufe", lambda root, *a, **k: "premium")
    monkeypatch.setattr("assistant.premium.features", lambda root: None)
    gerufen = {}

    def oeffnen(modus=""):
        gerufen["modus"] = modus
        return {"ok": True, "fenster": "nativ", "modus": modus}

    out = LiveFensterTool().run(_ctx(tmp_path, {"live_fenster_oeffnen": oeffnen}), aktion="an", modus="kino")
    assert gerufen["modus"] == "kino" and "geoeffnet" in out and "Kino" in out


def test_werkzeug_faellt_auf_tkinter_zurueck_ohne_haken(tmp_path, monkeypatch):
    monkeypatch.setattr("assistant.premium.stufe", lambda root, *a, **k: "premium")
    monkeypatch.setattr("assistant.premium.features", lambda root: ["live_coding"])
    monkeypatch.setattr("assistant.live_coding.starten", lambda titel="x": True)
    out = LiveFensterTool().run(_ctx(tmp_path), aktion="an")
    assert "geoeffnet" in out


def test_werkzeug_aus_meldet_melder_ab(tmp_path, monkeypatch):
    monkeypatch.setattr("assistant.live_coding.stoppen", lambda: None)
    live_coding.melder_setzen(lambda p, i, a: None)
    out = LiveFensterTool().run(_ctx(tmp_path), aktion="aus")
    # nach 'aus' ist der Melder ab -> ein Schreibvorgang wird nicht mehr gespiegelt
    assert "geschlossen" in out and live_coding._melder is None   # noqa: SLF001


# ================== Server /live-Route + livecode-Ereignis im Kanal =================
@pytest.fixture
def server(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    cfg.anthropic_api_key = cfg.anthropic_api_key or "sk-ant-test-schluessel"
    srv = AppServer(lambda broadcast: AppController(cfg, broadcast))
    srv.start()
    srv.controller.brain.provider.client = AnthroClient([])
    srv.events = srv.hub.subscribe()
    try:
        yield srv
    finally:
        live_coding.melder_setzen(None)   # globalen Melder nicht in andere Tests lecken lassen
        srv.controller.shutdown()
        srv.stop()


def _raw_get(srv, path, token=True):
    headers = {"X-KI-Token": srv.token} if token else {}
    req = urllib.request.Request(f"http://127.0.0.1:{srv.port}{path}", headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read()
    except urllib.error.HTTPError as exc:
        return exc.code, "", b""


def _warte_auf(srv, typ, timeout=5):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            ev = json.loads(srv.events.get(timeout=0.2))
        except queue.Empty:
            continue
        if ev.get("type") == typ:
            return ev
    raise AssertionError("kein Ereignis " + typ)


def test_live_route_braucht_token_und_liefert_die_seite(server):
    assert _raw_get(server, "/live", token=False)[0] == 403
    status, ctype, body = _raw_get(server, "/live")
    assert status == 200 and "text/html" in ctype
    assert b"/static/live.js" in body and b"modus-wahl" in body


def test_oeffnen_ohne_fenster_werkzeug_ist_browser_rueckfall(server):
    r = server.controller.live_fenster_oeffnen("kino")
    assert r["ok"] and r["fenster"] == "browser" and r["modus"] == "kino"


def test_oeffnen_spiegelt_datei_inhalte_als_livecode_ereignis(server):
    server.controller.live_fenster_oeffnen()          # setzt den Melder
    live_coding.zeige("c:/x/foo.py", "neuer inhalt", "schreibt")
    ev = _warte_auf(server, "livecode")
    assert ev["pfad"] == "c:/x/foo.py" and ev["inhalt"] == "neuer inhalt" and ev["aktion"] == "schreibt"
    assert ev["gekappt"] is False


def test_langer_inhalt_wird_fuer_das_ereignis_gekappt(server):
    server.controller.live_fenster_oeffnen()
    live_coding.zeige("gross.txt", "x" * 50000, "schreibt")
    ev = _warte_auf(server, "livecode")
    assert len(ev["inhalt"]) == 40000 and ev["gekappt"] is True


def test_nativ_fenster_bekommt_den_modus_in_die_adresse(server):
    aufgerufen = {}

    class _Ereignis:
        def __iadd__(self, fn):
            return self

    class FakeWin:
        def __init__(self):
            self.events = types.SimpleNamespace(closed=_Ereignis())

        def show(self):
            pass

    def neu(titel, url):
        aufgerufen["titel"], aufgerufen["url"] = titel, url
        return FakeWin()

    server.controller._neues_fenster = neu
    server.controller._live_url = "http://127.0.0.1:0/live?t=abc"
    r = server.controller.live_fenster_oeffnen("kino")
    assert r["fenster"] == "nativ" and r["modus"] == "kino"
    assert "modus=kino" in aufgerufen["url"] and aufgerufen["titel"]
