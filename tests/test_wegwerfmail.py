"""Wegwerf-E-Mail (assistant/wegwerfmail.py + Controller-Seite). Netz ist ausgetauscht (Fake-http),
die Tests laufen ohne Internet. Premium-Gating wird mitgeprueft."""
import json

import pytest

from assistant import wegwerfmail as WM
from assistant.app.controller import AppController
from assistant.config import load_config


def _enc(d):
    return json.dumps(d).encode("utf-8")


class FakeMailTm:
    """Spielt die mail.tm-API nach (nur so viel, wie das Modul braucht)."""

    def __init__(self, messages=None):
        self.konten = {}
        self.messages = messages if messages is not None else [
            {"id": "m1", "from": {"address": "shop@x.test", "name": "Shop"},
             "subject": "Bitte bestätigen", "intro": "Klicke zum Bestätigen …",
             "createdAt": "2026-12-01T05:00:00+00:00", "seen": False},
        ]

    def __call__(self, method, url, token=None, body=None):
        if url.endswith("/domains"):
            return 200, _enc({"hydra:member": [{"domain": "wegwerf.test", "isActive": True}]})
        if url.endswith("/accounts"):
            self.konten[body["address"]] = body["password"]
            return 201, _enc({"id": "a1", "address": body["address"]})
        if url.endswith("/token"):
            if self.konten.get(body["address"]) == body["password"]:
                return 200, _enc({"token": "JWT-" + body["address"]})
            return 401, _enc({})
        if url.endswith("/messages"):
            if not token:
                return 401, _enc({})
            return 200, _enc({"hydra:member": self.messages})
        if "/messages/" in url:
            return 200, _enc({"id": "m1", "from": {"address": "shop@x.test"},
                              "subject": "Bitte bestätigen", "createdAt": "2026-12-01T05:00:00+00:00",
                              "text": "Dein Code lautet 1234."})
        return 404, _enc({})


def test_erzeuge_nachrichten_nachricht():
    http = FakeMailTm()
    pf = WM.erzeuge(http=http)
    assert pf["adresse"].endswith("@wegwerf.test") and pf["token"].startswith("JWT-")
    msgs = WM.nachrichten(pf["token"], http=http)
    assert len(msgs) == 1
    assert msgs[0]["von"] == "shop@x.test" and msgs[0]["betreff"] == "Bitte bestätigen"
    assert msgs[0]["gesehen"] is False
    voll = WM.nachricht(pf["token"], "m1", http=http)
    assert "1234" in voll["text"] and voll["von"] == "shop@x.test"


def test_abgelaufenes_postfach_meldet_sich():
    http = FakeMailTm()
    with pytest.raises(WM.WegwerfFehler):
        WM.nachrichten(None, http=http)   # kein Token -> 401 -> abgelaufen


def test_kein_server_frei():
    def http(method, url, token=None, body=None):
        return 200, _enc({"hydra:member": [{"domain": "x", "isActive": False}]})
    with pytest.raises(WM.WegwerfFehler):
        WM.erzeuge(http=http)


# -- Controller-Seite + Premium-Gating ---------------------------------------------
def _ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda *_: None)


def _premium_an(monkeypatch):
    from assistant import premium as PM
    monkeypatch.setattr(PM, "stufe", lambda root, *a, **k: "max")
    monkeypatch.setattr(PM, "features", lambda root: None)   # None = alle Funktionen der Stufe


def test_frei_auch_ohne_premium(tmp_path, monkeypatch):
    # Nicht mehr Premium-gated (Besitzerwunsch): auch ohne Premium ist die Seite nutzbar.
    from assistant import premium as PM
    monkeypatch.setattr(PM, "stufe", lambda root, *a, **k: None)
    ctl = _ctl(tmp_path)
    z = ctl.wegwerfmail_zustand()
    assert z["ok"] and z["frei"] is True and z["adresse"] is None


def test_flow_mit_premium(tmp_path, monkeypatch):
    _premium_an(monkeypatch)
    fake = FakeMailTm()
    echt_nachrichten, echt_nachricht = WM.nachrichten, WM.nachricht
    # Wichtig: den Fake-http fest an 'fake' binden (nicht an den http-Parameter, sonst Netz-Zugriff).
    monkeypatch.setattr(WM, "erzeuge", lambda http=None: {
        "adresse": "abc@wegwerf.test", "token": "JWT-abc@wegwerf.test", "passwort": "x"})
    monkeypatch.setattr(WM, "nachrichten", lambda token, http=None: echt_nachrichten(token, http=fake))
    monkeypatch.setattr(WM, "nachricht", lambda token, mid, http=None: echt_nachricht(token, mid, http=fake))
    ctl = _ctl(tmp_path)
    # vor dem Anlegen: frei, aber keine Adresse
    z0 = ctl.wegwerfmail_zustand()
    assert z0["frei"] is True and z0["adresse"] is None
    # anlegen
    r = ctl.wegwerfmail_neu()
    assert r["ok"] and r["adresse"] == "abc@wegwerf.test"
    # Zustand zeigt Adresse + Nachrichten
    z = ctl.wegwerfmail_zustand()
    assert z["adresse"] == "abc@wegwerf.test" and len(z["nachrichten"]) == 1
    # eine Mail lesen
    m = ctl.wegwerfmail_lesen(z["nachrichten"][0]["id"])
    assert m["ok"] and "1234" in m["nachricht"]["text"]
    # lokal gespeichert (fuer Neuladen)
    assert (tmp_path / "data" / "wegwerfmail.json").exists()
