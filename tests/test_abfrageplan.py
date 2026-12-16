"""Abfrage-Plan aus dem Codegenerator: nur unterschrieben, nur Katalog-Angaben, Fragen freiwillig."""
from __future__ import annotations

import base64
import hashlib
import json
import random

import pytest

from assistant import abfrageplan as AP
from assistant import premium
from assistant import telemetrie as T

_INFO = bytes.fromhex("3031300d060960864801650304020105000420")


def _prim(bits, rnd):
    def ist_prim(n):
        if n < 2:
            return False
        for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
            if n % p == 0:
                return n == p
        d, r = n - 1, 0
        while d % 2 == 0:
            d //= 2
            r += 1
        for a in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
            x = pow(a, d, n)
            if x in (1, n - 1):
                continue
            for _ in range(r - 1):
                x = pow(x, 2, n)
                if x == n - 1:
                    break
            else:
                return False
        return True

    while True:
        c = rnd.getrandbits(bits) | (1 << (bits - 1)) | 1
        if ist_prim(c):
            return c


@pytest.fixture(scope="module")
def schluessel():
    rnd = random.Random(20261216)
    e = 65537
    while True:
        p, q = _prim(512, rnd), _prim(512, rnd)
        if p != q and (p - 1) * (q - 1) % e:
            break
    n = p * q
    return n, pow(e, -1, (p - 1) * (q - 1))


def _signieren(daten: bytes, n: int, d: int) -> bytes:
    k = (n.bit_length() + 7) // 8
    t = _INFO + hashlib.sha256(daten).digest()
    em = b"\x00\x01" + b"\xff" * (k - len(t) - 3) + b"\x00" + t
    return pow(int.from_bytes(em, "big"), d, n).to_bytes(k, "big")


def _plan_text(plan: dict, n: int, d: int) -> str:
    roh = json.dumps(plan).encode()
    b = lambda x: base64.urlsafe_b64encode(x).decode().rstrip("=")  # noqa: E731
    return AP.MARKE + b(roh) + "." + b(_signieren(roh, n, d))


PLAN = {"art": "nova-abfrageplan", "erstellt": "2026-12-16T22:00", "katalog": ["speicherplatz", "starts_7_tage",
        "shell:rm -rf", "nova_einstellungen"], "fragen": [{"id": "f1", "text": "Wie hast du von Nova erfahren?",
        "auswahl": ["Freunde", "YouTube"]}, {"id": "f2", "text": "Was fehlt dir?"}]}


def test_nur_unterschriebener_plan_und_nur_katalog(schluessel):
    n, d = schluessel
    plan = AP.plan_aus_text(_plan_text(PLAN, n, d), n=n)
    assert plan["katalog"] == ["speicherplatz", "starts_7_tage", "nova_einstellungen"]   # Fremdes faellt weg
    assert [f["id"] for f in plan["fragen"]] == ["f1", "f2"]
    echt = _plan_text(PLAN, n, d)
    nutz, sig = echt[len(AP.MARKE):].split(".")
    veraendert = json.dumps(dict(PLAN, katalog=["akku", "ki_apps"])).encode()        # Inhalt getauscht, alte Unterschrift
    gefaelscht = AP.MARKE + base64.urlsafe_b64encode(veraendert).decode().rstrip("=") + "." + sig
    assert nutz and AP.plan_aus_text(gefaelscht, n=n) is None
    anders = dict(PLAN, katalog=["akku"])
    roh = json.dumps(anders).encode()
    falsche_sig = AP.MARKE + base64.urlsafe_b64encode(roh).decode() + "." + base64.urlsafe_b64encode(b"\x00" * 128).decode()
    assert AP.plan_aus_text(falsche_sig, n=n) is None
    assert AP.plan_aus_text("Hallo zusammen", n=n) is None


def test_neuester_plan_gewinnt(schluessel):
    n, d = schluessel
    stand = {}
    alt = _plan_text(dict(PLAN, erstellt="2026-12-01T10:00", katalog=["akku"]), n, d)
    neu = _plan_text(PLAN, n, d)
    assert AP.plan_merken(stand, [{"text": alt}, {"text": neu}, {"text": "kein Plan"}], n=n) is True
    assert stand["abfrageplan"]["erstellt"] == "2026-12-16T22:00"
    assert AP.plan_merken(stand, [{"text": alt}], n=n) is False                     # aelter -> bleibt


def test_zusatz_und_freiwillige_antworten_im_pflicht_kern(tmp_path, schluessel, monkeypatch):
    from assistant.config import load_config

    n, d = schluessel
    cfg = load_config(tmp_path)
    stand = T._laden(tmp_path)
    AP.plan_merken(stand, [{"text": _plan_text(PLAN, n, d)}], n=n)
    T._speichern(tmp_path, stand)
    kern = T.pflicht_nutzlast(tmp_path, cfg)
    assert set(kern["zusatz"]) == {"speicherplatz", "nova_einstellungen"} | ({"starts_7_tage"} & set(kern["zusatz"]))
    assert kern["zusatz"]["speicherplatz"]["gesamt_gb"] > 0 and "antworten" not in kern
    stand = T._laden(tmp_path)
    assert [f["id"] for f in AP.offene_fragen(stand)] == ["f1", "f2"]
    assert AP.antwort_merken(stand, "f1", "YouTube") and AP.antwort_merken(stand, "f2", None)
    assert not AP.antwort_merken(stand, "f1", "nochmal")                          # jede Frage nur einmal
    T._speichern(tmp_path, stand)
    assert T.pflicht_nutzlast(tmp_path, cfg)["antworten"] == {"f1": "YouTube"}    # "Nein danke" wird nie gesendet
    monkeypatch.setattr(premium, "verschluesseln", lambda klar, **k: b"x")
    monkeypatch.setattr(__import__("assistant.feedback", fromlist=["x"]), "ziel_url", lambda c: "https://skript.example")
    assert T._pflicht_senden(tmp_path, cfg, post=lambda url, koerper: None) is True
    assert "antworten" not in T.pflicht_nutzlast(tmp_path, cfg)                   # gesendet -> weg


def test_plan_holen_unabhaengig_von_zustimmung_und_hoechstens_alle_6_stunden(tmp_path, schluessel, monkeypatch):
    from assistant.config import load_config

    n, d = schluessel
    monkeypatch.setattr(premium, "OEFFENTLICH_N", n)
    monkeypatch.setattr(__import__("assistant.feedback", fromlist=["x"]), "ziel_url", lambda c: "https://skript.example")
    abrufe = []
    antwort = json.dumps({"nachrichten": [{"text": _plan_text(PLAN, n, d), "id": "p1"}]}).encode()
    holen = lambda url: abrufe.append(url) or antwort  # noqa: E731
    cfg = load_config(tmp_path)
    assert T.abfrageplan_holen(tmp_path, cfg, holen=holen, jetzt=100_000.0) is True
    assert T.abfrageplan_holen(tmp_path, cfg, holen=holen, jetzt=101_000.0) is False and len(abrufe) == 1
    assert T.abfrageplan_holen(tmp_path, cfg, holen=holen, jetzt=100_000.0 + 7 * 3600) is False   # kein neuerer Plan
    assert len(abrufe) == 2
    assert T._laden(tmp_path)["abfrageplan"]["katalog"][0] == "speicherplatz"


def test_controller_frage_und_antwort(tmp_path, schluessel, monkeypatch):
    from assistant.app.controller import AppController
    from assistant.config import load_config

    n, d = schluessel
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    stand = T._laden(tmp_path)
    AP.plan_merken(stand, [{"text": _plan_text(PLAN, n, d)}], n=n)
    T._speichern(tmp_path, stand)
    ctl = AppController(cfg, lambda ev: None)
    monkeypatch.setattr(T, "_pflicht_senden", lambda *a, **k: True)
    try:
        assert ctl.umfrage_stand()["fragen"][0]["id"] == "f1"
        assert ctl.umfrage_antwort({"id": "f1", "antwort": "Freunde"})["fragen"][0]["id"] == "f2"
        assert ctl.umfrage_antwort({"id": "f2", "antwort": None})["fragen"] == []
        assert ctl.umfrage_antwort({"id": "f9", "antwort": "x"})["ok"] is False
    finally:
        ctl.shutdown()
