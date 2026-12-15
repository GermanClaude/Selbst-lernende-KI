"""Adblocker Live-Demo (adblocker.demo_lauf, Controller-Aktionen demo/demo_seite). Kein echtes DNS, kein Browser."""
from __future__ import annotations

from assistant import adblocker as A


def test_demo_meldet_jede_adresse_live(tmp_path):
    hosts = tmp_path / "hosts"
    hosts.write_text("127.0.0.1 localhost\n", encoding="utf-8")
    A.einschalten(hosts, domains=["doubleclick.net", "adnxs.com"])
    zeilen = []

    def aufloesen(d):
        return ["0.0.0.0"] if d in ("doubleclick.net", "adnxs.com") else (["142.250.0.1"] if d != "media.net" else None)

    erg = A.demo_lauf(hosts, zeilen.append, aufloesen=aufloesen, pause=0)
    assert [z["nr"] for z in zeilen] == list(range(1, len(A.DEMO_DOMAINS) + 1))
    assert {z["domain"]: z["ergebnis"] for z in zeilen}["doubleclick.net"] == "geblockt"
    assert {z["domain"]: z["ergebnis"] for z in zeilen}["media.net"] == "unklar"
    assert erg["geblockt"] == 2 and erg["unklar"] == 1 and erg["offen"] == len(A.DEMO_DOMAINS) - 3
    assert erg["aktiv"] is True


def test_demo_seiten_nur_aus_der_festen_liste():
    assert A.demo_seite("test")["url"].startswith("https://")
    assert A.demo_seite("https://boese.example") is None
    assert all(s["url"].startswith("https://") for s in A.DEMO_SEITEN)


def test_controller_oeffnet_nur_feste_seiten(tmp_path, monkeypatch):
    import webbrowser

    from assistant.app.controller import AppController
    from assistant.config import load_config

    geoeffnet = []
    monkeypatch.setattr(webbrowser, "open", lambda url: geoeffnet.append(url) or True)
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    ctl = AppController(cfg, lambda ev: None)
    try:
        monkeypatch.setattr(ctl, "_adblocker_hosts", lambda: tmp_path / "hosts")
        (tmp_path / "hosts").write_text("", encoding="utf-8")
        r = ctl.adblocker_aktion({"aktion": "demo_seite", "seite": "voll"})
        assert r["ok"] and r["geoeffnet"] and geoeffnet == [A.demo_seite("voll")["url"]]
        assert not ctl.adblocker_aktion({"aktion": "demo_seite", "seite": "https://x.example"})["ok"]
        assert [s["id"] for s in ctl.adblocker_zustand()["demo_seiten"]] == ["test", "voll"]
    finally:
        ctl.shutdown()
