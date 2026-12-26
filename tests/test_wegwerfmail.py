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


def test_erzeuge_merkt_den_server():
    pf = WM.erzeuge(http=FakeMailTm())
    assert pf["server"] == WM._BASE   # Postfach weiss, auf welchem Server es lebt


def test_drossel_meldung_ist_ehrlich():
    # HTTP 429 darf NICHT als "kein Server frei" verschleiert werden, sondern als Auslastung gemeldet.
    def http(method, url, token=None, body=None):
        return 429, b""
    with pytest.raises(WM.WegwerfFehler) as ei:
        WM.erzeuge(http=http)
    text = str(ei.value).lower()
    assert "ausgelastet" in text and "kein wegwerf-mail-server frei" not in text


def test_member_ohne_hydra_praefix():
    # Neuere JSON-LD-Antwort schreibt nur "member" statt "hydra:member" - muss trotzdem klappen.
    class Neu(FakeMailTm):
        def __call__(self, method, url, token=None, body=None):
            if url.endswith("/domains"):
                return 200, _enc({"member": [{"domain": "neu.test", "isActive": True}]})
            return super().__call__(method, url, token, body)
    pf = WM.erzeuge(http=Neu())
    assert pf["adresse"].endswith("@neu.test")


def test_http_wiederholt_bei_drossel(monkeypatch):
    # Einmal 429, dann 200: _http wartet kurz (hier abgeschaltet) und versucht erneut.
    import io
    import types
    import urllib.error
    monkeypatch.setattr(WM, "time", types.SimpleNamespace(sleep=lambda *_: None))
    n = {"i": 0}

    def fake_einmal(method, url, token=None, body=None):
        n["i"] += 1
        if n["i"] == 1:
            raise urllib.error.HTTPError(url, 429, "slow down", {}, io.BytesIO(b""))
        return 200, _enc({"hydra:member": []})
    monkeypatch.setattr(WM, "_einmal", fake_einmal)
    status, _roh = WM._http("GET", "/messages", token="t")
    assert status == 200 and n["i"] == 2


def test_ausweichen_auf_zweiten_server(monkeypatch):
    # mail.tm drosselt dauerhaft -> Nova weicht automatisch auf mail.gw aus (ohne neue Anmeldung).
    import io
    import types
    import urllib.error
    monkeypatch.setattr(WM, "time", types.SimpleNamespace(sleep=lambda *_: None))

    def fake_einmal(method, url, token=None, body=None):
        if url.startswith(WM._SERVER[0]):
            raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, io.BytesIO(b""))
        if url.endswith("/domains"):
            return 200, _enc({"hydra:member": [{"domain": "gw.test", "isActive": True}]})
        if url.endswith("/accounts"):
            return 201, _enc({"id": "a1"})
        if url.endswith("/token"):
            return 200, _enc({"token": "JWT-gw"})
        return 404, _enc({})
    monkeypatch.setattr(WM, "_einmal", fake_einmal)
    pf = WM.erzeuge()   # kein http -> echte Ausweichlogik
    assert pf["server"] == WM._SERVER[1] and pf["adresse"].endswith("@gw.test")


def test_nicht_erreichbar_wird_gemeldet(monkeypatch):
    # Alle drei Dienste offline -> klare Meldung, kein stilles Scheitern.
    import types
    import urllib.error
    monkeypatch.setattr(WM, "time", types.SimpleNamespace(sleep=lambda *_: None))

    def fake_einmal(method, url, token=None, body=None):
        raise urllib.error.URLError("offline")
    monkeypatch.setattr(WM, "_einmal", fake_einmal)

    def fake_guerrilla(params):
        raise WM.WegwerfFehler("Der Wegwerf-Mail-Dienst war nicht erreichbar - bist du online? (offline)")
    monkeypatch.setattr(WM, "_guerrilla_roh", fake_guerrilla)
    with pytest.raises(WM.WegwerfFehler) as ei:
        WM.erzeuge()
    assert "erreichbar" in str(ei.value).lower()


def test_mitglieder_versteht_nackte_liste():
    # mail.tm liefert bei "application/json" seit Ende 2026 eine nackte Liste statt {"hydra:member":[...]}.
    assert WM._mitglieder(b'[{"domain": "a.tld", "isActive": true}]') == [{"domain": "a.tld", "isActive": True}]
    assert WM._mitglieder(b'{"hydra:member": [{"domain": "b.tld"}]}') == [{"domain": "b.tld"}]
    assert WM._mitglieder(b'{"member": [{"domain": "c.tld"}]}') == [{"domain": "c.tld"}]
    assert WM._mitglieder(b'[]') == [] and WM._mitglieder(b'kaputt') == []


def test_guerrilla_ausweich(monkeypatch):
    # mail.tm + mail.gw haben keine Domain frei -> unabhaengiger Dienst Guerrilla Mail springt ein.
    import types
    import urllib.error
    monkeypatch.setattr(WM, "time", types.SimpleNamespace(sleep=lambda *_: None))
    monkeypatch.setattr(WM, "_einmal",
                        lambda *a, **k: (_ for _ in ()).throw(urllib.error.URLError("down")))

    konto = {"sid": "SID-xyz", "adresse": "abc@guerrillamailblock.com"}

    def fake_guerrilla(params):
        f = params.get("f")
        if f == "get_email_address":
            return _enc({"email_addr": konto["adresse"], "sid_token": konto["sid"]})
        if f == "get_email_list":
            assert params["sid_token"] == konto["sid"]
            return _enc({"list": [{"mail_id": "7", "mail_from": "shop@x.test",
                                   "mail_subject": "Dein Code", "mail_excerpt": "…",
                                   "mail_date": "2026-12-26 00:00:00", "mail_read": "0"}]})
        if f == "fetch_email":
            return _enc({"mail_id": params["email_id"], "mail_from": "shop@x.test",
                         "mail_subject": "Dein Code", "mail_date": "2026-12-26 00:00:00",
                         "mail_body": "<p>Dein Code lautet <b>4321</b>.</p>"})
        return _enc({})
    monkeypatch.setattr(WM, "_guerrilla_roh", fake_guerrilla)

    pf = WM.erzeuge()
    assert pf["server"] == WM.GUERRILLA and pf["adresse"] == konto["adresse"] and pf["token"] == konto["sid"]
    msgs = WM.nachrichten(pf["token"], server=pf["server"])
    assert len(msgs) == 1 and msgs[0]["id"] == "7" and msgs[0]["gesehen"] is False
    voll = WM.nachricht(pf["token"], "7", server=pf["server"])
    assert "4321" in voll["text"] and "<b>" not in voll["text"]    # HTML wird zu Text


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
    monkeypatch.setattr(WM, "nachrichten", lambda token, http=None, server=None: echt_nachrichten(token, http=fake))
    monkeypatch.setattr(WM, "nachricht",
                        lambda token, mid, http=None, server=None: echt_nachricht(token, mid, http=fake))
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


# -- Tageslimit fuers Neu-Anlegen (frei 2, Premium 10, Max unbegrenzt; nur das Anlegen ist begrenzt) --
def test_tageslimit_stufen_und_reset():
    assert WM.tageslimit(None) == 2 and WM.tageslimit("premium") == 10
    for s in ("max", "allrounder", "dev", "owner"):
        assert WM.tageslimit(s) is None
    heute = "2026-12-03"
    assert WM.darf_anlegen({"datum": heute, "neu": 1}, None, heute)[0] is True
    assert WM.darf_anlegen({"datum": heute, "neu": 2}, None, heute)[0] is False
    # Tageswechsel: alter Zaehler zaehlt nicht mehr
    assert WM.zaehler_fuer_tag({"datum": "2026-12-02", "neu": 2}, heute) == 0
    assert WM.darf_anlegen({"datum": "2026-12-02", "neu": 2}, None, heute)[0] is True
    assert WM.nach_anlegen({"datum": heute, "neu": 2}, heute) == {"datum": heute, "neu": 3}


def test_limit_meldung_wirbt_ohne_befehl():
    m = WM.limit_meldung(None, 2)
    assert "10 pro Tag" in m and "unbegrenzt" in m
    for befehl in ("/novaaiupdate", "/premium", "novaaiupdate"):   # Freischalt-Befehl NICHT nennen
        assert befehl not in m


def _nur_anlegen(monkeypatch):
    monkeypatch.setattr(WM, "erzeuge", lambda http=None: {
        "adresse": "x@wegwerf.test", "token": "JWT-x@wegwerf.test", "passwort": "x"})


def test_frei_erlaubt_2_pro_tag(tmp_path, monkeypatch):
    from assistant import premium as PM
    monkeypatch.setattr(PM, "stufe", lambda root, *a, **k: None)
    _nur_anlegen(monkeypatch)
    ctl = _ctl(tmp_path)
    assert ctl.wegwerfmail_neu()["ok"] is True
    assert ctl.wegwerfmail_neu()["ok"] is True
    dritter = ctl.wegwerfmail_neu()
    assert dritter["ok"] is False and dritter["limit_erreicht"] is True and "Premium" in dritter["error"]
    z = ctl.wegwerfmail_zustand()
    assert z["limit"] == 2 and z["rest"] == 0 and z["benutzt"] == 2


def test_premium_erlaubt_10(tmp_path, monkeypatch):
    from assistant import premium as PM
    monkeypatch.setattr(PM, "stufe", lambda root, *a, **k: "premium")
    _nur_anlegen(monkeypatch)
    ctl = _ctl(tmp_path)
    for _ in range(10):
        assert ctl.wegwerfmail_neu()["ok"] is True
    assert ctl.wegwerfmail_neu()["ok"] is False   # 11. abgelehnt


def test_max_ist_unbegrenzt(tmp_path, monkeypatch):
    from assistant import premium as PM
    monkeypatch.setattr(PM, "stufe", lambda root, *a, **k: "max")
    _nur_anlegen(monkeypatch)
    ctl = _ctl(tmp_path)
    for _ in range(15):
        assert ctl.wegwerfmail_neu()["ok"] is True
    z = ctl.wegwerfmail_zustand()
    assert z["limit"] is None and z["rest"] is None


def test_tageswechsel_setzt_zurueck(tmp_path, monkeypatch):
    from assistant import premium as PM
    monkeypatch.setattr(PM, "stufe", lambda root, *a, **k: None)
    _nur_anlegen(monkeypatch)
    monkeypatch.setattr(WM, "heute", lambda: "2026-12-03")
    ctl = _ctl(tmp_path)
    assert ctl.wegwerfmail_neu()["ok"] and ctl.wegwerfmail_neu()["ok"]
    assert ctl.wegwerfmail_neu()["ok"] is False          # 2/Tag aufgebraucht
    monkeypatch.setattr(WM, "heute", lambda: "2026-12-04")   # neuer Tag
    assert ctl.wegwerfmail_neu()["ok"] is True
