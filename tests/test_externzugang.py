"""Fremd-App-Zugang Stufe 1 (Roadmap AC): Modul, Controller (read-only 'fragen') und der echte
/api/extern-Endpunkt (eigener App-Schluessel, KEIN UI-Token; Webseiten ausgeschlossen)."""
import json
import urllib.error
import urllib.request

import pytest

from assistant import externzugang as EZ
from assistant.app.controller import AppController
from assistant.app.server import AppServer
from assistant.config import load_config


def _ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda *_: None)


# -- Modul ---------------------------------------------------------------------------
def test_erzeugen_pruefen_widerrufen(tmp_path):
    r = EZ.erzeugen(tmp_path, "opencode", "fragen")
    assert r["token"].startswith("nova_ext_") and r["scopes"] == ["fragen"]
    rec = EZ.pruefen(tmp_path, r["token"])
    assert rec and rec["name"] == "opencode" and EZ.hat_scope(rec, "fragen")
    assert EZ.pruefen(tmp_path, "nova_ext_falsch") is None
    assert EZ.pruefen(tmp_path, "") is None
    # Liste maskiert den Token
    z = EZ.liste(tmp_path)
    assert z[0]["name"] == "opencode" and "…" in z[0]["token_kurz"] and r["token"] not in z[0]["token_kurz"]
    # Widerrufen per Name
    assert EZ.widerrufen(tmp_path, "opencode") == 1
    assert EZ.pruefen(tmp_path, r["token"]) is None


def test_scopes_default_und_saeuberung(tmp_path):
    assert EZ.erzeugen(tmp_path, "a", None)["scopes"] == ["fragen"]      # ohne Angabe: harmlos
    assert EZ.erzeugen(tmp_path, "b", "quatsch")["scopes"] == ["fragen"]  # Unsinn -> fragen
    assert EZ.erzeugen(tmp_path, "c", "pc_steuern")["scopes"] == ["pc_steuern"]  # gueltig, aber Stufe 1 ignoriert es


# -- Controller (read-only, ask_once) ------------------------------------------------
def test_extern_fragen_readonly(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    monkeypatch.setattr(ctl.brain.provider, "ask_once", lambda prompt, max_tokens=1500: f"Antwort auf: {prompt}")
    r = EZ.erzeugen(tmp_path, "opencode", "fragen")
    out = ctl.extern_fragen(r["token"], "Was ist 2+2?")
    assert out["ok"] and "Was ist 2+2?" in out["antwort"]
    # ohne / falscher Schluessel -> abgelehnt
    assert ctl.extern_fragen("", "x")["ok"] is False
    assert ctl.extern_fragen("nova_ext_falsch", "x")["ok"] is False
    # leere Aufgabe
    assert ctl.extern_fragen(r["token"], "   ")["ok"] is False


def test_pc_steuern_scope_tut_in_stufe1_nichts(tmp_path, monkeypatch):
    # Ein Schluessel mit pc_steuern, aber OHNE fragen, darf in Stufe 1 gar nichts (kein Endpunkt dafuer).
    ctl = _ctl(tmp_path)
    monkeypatch.setattr(ctl.brain.provider, "ask_once", lambda prompt, max_tokens=1500: "x")
    r = EZ.erzeugen(tmp_path, "boese", "pc_steuern")
    assert ctl.extern_fragen(r["token"], "mach was")["ok"] is False   # Scope 'fragen' fehlt


# -- End-to-End ueber den echten Server (eigene Auth, kein UI-Token) ------------------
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


def _post_extern(server, body, app_key=None, origin=None):
    headers = {"Content-Type": "application/json"}
    if app_key is not None:
        headers["X-Nova-App-Key"] = app_key
    if origin is not None:
        headers["Origin"] = origin
    req = urllib.request.Request(f"http://127.0.0.1:{server.port}/api/extern",
                                 data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as exc:
        return exc.code, (json.loads(exc.read() or b"{}") if exc.headers.get_content_type() == "application/json" else None)


def test_api_extern_mit_app_key_ohne_ui_token(server, monkeypatch):
    monkeypatch.setattr(server.controller.brain.provider, "ask_once",
                        lambda prompt, max_tokens=1500: "hallo zurueck")
    root = server.controller.config.project_root
    r = EZ.erzeugen(root, "opencode", "fragen")
    # MIT App-Key, OHNE UI-Token -> funktioniert (die Bridge hat eigene Auth)
    code, data = _post_extern(server, {"aufgabe": "hi"}, app_key=r["token"])
    assert code == 200 and data["ok"] and data["antwort"] == "hallo zurueck"
    # OHNE App-Key -> abgelehnt
    code, data = _post_extern(server, {"aufgabe": "hi"})
    assert data is None or data.get("ok") is False
    # Mit Origin-Header (Browser) -> 403, egal ob Key stimmt
    code, data = _post_extern(server, {"aufgabe": "hi"}, app_key=r["token"], origin="https://boese.example")
    assert code == 403
