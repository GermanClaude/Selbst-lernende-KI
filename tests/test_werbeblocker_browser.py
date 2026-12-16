"""Nova-Werbeblocker fuer den Browser (eigene Erweiterung): Listen, Regeln, Dateien, Reiter-Anbindung.
Kein echter Browser, keine echte hosts-Datei - alles im tmp-Ordner."""
from __future__ import annotations

import json

from assistant import adblocker as A
from assistant import werbeblocker_browser as W
from assistant.app.controller import AppController
from assistant.config import load_config


def test_verdichten_spart_unteradressen_und_muell():
    d = W.verdichten(["ioam.de", "script.ioam.de", "a.b.ioam.de", "ads.yahoo.com", "Tracker.Example", "kein domain",
                      "tracker.example"])
    assert d == ["ads.yahoo.com", "ioam.de", "tracker.example"]


def test_domains_aus_block_eingebaut_deutsch_eigene_ohne_erlaubte(tmp_path):
    hosts = tmp_path / "hosts"
    hosts.write_text("127.0.0.1 localhost\n", encoding="utf-8")
    A.einschalten(hosts, ["werbung.example", "localhost.localdomain", "0.0.0.0", "doubleclick.net"])
    A.erlaubt_setzen(tmp_path, "doubleclick.net", an=True)
    A.gesperrt_setzen(tmp_path, "nervig.example", an=True)
    domains, erlaubt = W.domains_fuer(hosts, tmp_path)
    assert {"werbung.example", "stroeerws.de", "getjad.io", "identify.hotjar.com", "nervig.example"} <= set(domains)
    assert "doubleclick.net" not in domains and erlaubt == ["doubleclick.net"]
    assert not {"localhost.localdomain", "0.0.0.0", "localhost"} & set(domains)


def test_erweiterung_hat_nur_den_filter_und_sperrt_nie_die_seite_selbst(tmp_path):
    hosts = tmp_path / "hosts"
    hosts.write_text("", encoding="utf-8")
    A.erlaubt_setzen(tmp_path, "shop.example", an=True)
    r = W.erzeugen(hosts, tmp_path)
    ordner = W.ordner_fuer(tmp_path)
    assert r["ok"] and r["ordner"] == str(ordner) and r["anzahl"] > 50 and W.vorhanden(tmp_path)
    m = json.loads((ordner / "manifest.json").read_text(encoding="utf-8"))
    assert m["manifest_version"] == 3 and m["permissions"] == ["declarativeNetRequest"]
    assert "host_permissions" not in m and "background" not in m          # liest nichts mit, schickt nichts weg
    regeln = json.loads((ordner / "regeln.json").read_text(encoding="utf-8"))
    erlauben = [x for x in regeln if x["action"]["type"] == "allow"]
    sperren = [x for x in regeln if x["action"]["type"] == "block"]
    assert erlauben[0]["priority"] > sperren[0]["priority"] and erlauben[0]["condition"]["requestDomains"] == ["shop.example"]
    assert all("main_frame" not in x["condition"]["resourceTypes"] for x in sperren)
    assert sum(len(x["condition"]["requestDomains"]) for x in sperren) == r["anzahl"]
    assert len({x["id"] for x in regeln}) == len(regeln)
    assert "display: none !important" in (ordner / "flaechen.css").read_text(encoding="utf-8")
    if "icons" in m:
        assert (ordner / m["icons"]["128"]).is_file()


def test_grosse_liste_wird_auf_mehrere_regeln_verteilt(monkeypatch):
    monkeypatch.setattr(W, "JE_REGEL", 3)
    rs = W.regeln([f"w{i}.example" for i in range(7)], [])
    assert [len(r["condition"]["requestDomains"]) for r in rs] == [3, 3, 1] and [r["id"] for r in rs] == [1, 2, 3]


def _ctl(tmp_path, monkeypatch):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    ctl = AppController(cfg, lambda *_: None)
    hosts = tmp_path / "hosts"
    hosts.write_text("127.0.0.1 localhost\n", encoding="utf-8")
    monkeypatch.setattr(ctl, "_adblocker_hosts", lambda: hosts)
    return ctl, hosts


def test_reiter_erstellt_ihn_und_er_zieht_bei_aenderungen_mit(tmp_path, monkeypatch):
    ctl, hosts = _ctl(tmp_path, monkeypatch)
    try:
        assert ctl.adblocker_zustand()["browser_blocker"] == {"vorhanden": False}
        r = ctl.adblocker_aktion({"aktion": "browser_blocker"})
        bb = r["zustand"]["browser_blocker"]
        assert r["ok"] and bb["vorhanden"] and bb["anzahl"] > 50 and bb["ordner"].endswith("nova-werbeblocker")
        ctl.adblocker_aktion({"aktion": "an"})
        ctl.adblocker_aktion({"aktion": "erlauben", "domain": "criteo.com"})
        regeln = json.loads((W.ordner_fuer(tmp_path) / "regeln.json").read_text(encoding="utf-8"))
        assert any(x["action"]["type"] == "allow" and "criteo.com" in x["condition"]["requestDomains"] for x in regeln)
        assert all("criteo.com" not in x["condition"]["requestDomains"] for x in regeln if x["action"]["type"] == "block")
    finally:
        ctl.shutdown()


def test_nicht_in_der_cloud_und_ordner_erst_nach_dem_erstellen(tmp_path, monkeypatch):
    ctl, _ = _ctl(tmp_path, monkeypatch)
    try:
        assert ctl.adblocker_aktion({"aktion": "browser_blocker_ordner"})["ok"] is False
        monkeypatch.setenv("NOVA_CLOUD", "1")
        assert ctl.adblocker_aktion({"aktion": "browser_blocker"})["ok"] is False
        assert not W.vorhanden(tmp_path)
    finally:
        ctl.shutdown()


# ---------------------------------------------------------------------------------- Erlaubnisliste vs. Sperren
def _dnr(regeln, host):
    """Wie Chromes declarativeNetRequest entscheidet (vereinfacht): requestDomains / excludedRequestDomains gelten
    samt Unteradressen, die hoechste Prioritaet gewinnt, bei Gleichstand 'allow' vor 'block'."""
    def passt(liste):
        return any(host == d or host.endswith("." + d) for d in liste or ())

    treffer = [r for r in regeln if passt(r["condition"].get("requestDomains"))
               and not passt(r["condition"].get("excludedRequestDomains"))]
    if not treffer:
        return None
    return max(treffer, key=lambda r: (r["priority"], r["action"]["type"] == "allow"))["action"]["type"]


def test_erlaubte_domain_gibt_gesperrte_unteradressen_nicht_frei(tmp_path):
    """Frueher galt die Erlaubnis-Regel ("requestDomains", Vorrang 2) auch fuer alle Unteradressen: "example.com"
    erlauben gab ein selbst gesperrtes "ads.example.com" frei, "google.com" das eingebaute adservice.google.com."""
    hosts = tmp_path / "hosts"
    hosts.write_text("127.0.0.1 localhost\n", encoding="utf-8")
    A.einschalten(hosts, list(A.EINGEBAUT) + ["x.stats.doubleclick.net", "tief.ads.example.com"])
    A.gesperrt_setzen(tmp_path, "ads.example.com", an=True)
    for frei in ("example.com", "google.com", "stats.doubleclick.net", "shop.example"):
        A.erlaubt_setzen(tmp_path, frei, an=True)
    A.neu_anwenden(hosts, A.erlaubt_laden(tmp_path), dazu=A.gesperrt_laden(tmp_path))
    assert W.erzeugen(hosts, tmp_path)["ok"]
    regeln = json.loads((W.ordner_fuer(tmp_path) / "regeln.json").read_text(encoding="utf-8"))
    geblockt = A.block_domains(hosts)
    assert {"ads.example.com", "adservice.google.com", "x.stats.doubleclick.net"} <= geblockt
    for d in geblockt:                                     # was in hosts gesperrt ist, ist es auch im Browser
        assert _dnr(regeln, d) == "block", d
    for d in ("example.com", "www.example.com", "google.com", "www.google.com", "stats.doubleclick.net",
              "shop.example"):                             # erlaubt (samt harmloser Unteradressen) bleibt offen
        assert _dnr(regeln, d) == "allow", d
    assert _dnr(regeln, "doubleclick.net") == "block"
    assert len({r["id"] for r in regeln}) == len(regeln)


def test_regeln_ausnahmen_nur_wo_noetig():
    rs = W.regeln(["ads.example.com", "doubleclick.net"], ["shop.example", "example.com"],
                  gesperrt=["ads.example.com", "tief.ads.example.com", "doubleclick.net"])
    assert rs[0] == {"id": 1, "priority": 2, "action": {"type": "allow"},
                     "condition": {"requestDomains": ["shop.example"]}}
    assert rs[1] == {"id": 2, "priority": 2, "action": {"type": "allow"},
                     "condition": {"requestDomains": ["example.com"], "excludedRequestDomains": ["ads.example.com"]}}
    assert [r["action"]["type"] for r in rs[2:]] == ["block"] and rs[2]["id"] == 3
    assert W.ausnahmen(["a.example"], ["a.example", "b.example"]) == {}       # nur echte Unteradressen
