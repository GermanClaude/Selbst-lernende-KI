"""Nova-Werbeblocker fuer den Browser (eigene Erweiterung): Listen, Regeln, Dateien, Reiter-Anbindung.
Kein echter Browser, keine echte hosts-Datei - alles im tmp-Ordner."""
from __future__ import annotations

import json
import time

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


# ---------------------------------------------------------------------------------- 1.1: EasyList + Pop-up-Schutz
EASY = """[Adblock Plus 2.0]
! Title: EasyList (Test)
! Version: 1
! Kommentar
||12ezo5v60.com^
||fvcwqkkqmuv.com^
||werbung.example^$third-party
/bultykh/ipp24/7/*$third-party
/lv/esnk/*$script,third-party
||cdn.example^$script,domain=seite.example|~gut.seite.example
@@||ok.example/ads.js$script,domain=news.example
||pop.example^$popup
/^https?:\\/\\/regex\\./$script
##.werbung
news.example##.banner
||google.*/ads^$domain=google.*
-ad-banner.
"""


def test_easylist_regel_lesen():
    r = W.listen_regel("||werbung.example^$third-party")
    assert r["domain"] == "werbung.example" and r["dritt"] == "thirdParty" and not r["erlauben"]
    r = W.listen_regel("/lv/esnk/*$script,third-party")
    assert r["filter"] == "/lv/esnk/*" and r["typen"] == ["script"]
    r = W.listen_regel("@@||ok.example/ads.js$script,domain=news.example")
    assert r["erlauben"] and r["filter"] == "||ok.example/ads.js" and r["auf"] == ["news.example"]
    r = W.listen_regel("||cdn.example^$script,domain=seite.example|~gut.seite.example")
    assert r["auf"] == ["seite.example"] and r["nicht_auf"] == ["gut.seite.example"]
    for nicht in ("||pop.example^$popup", "/^https?:\\/\\/regex\\./$script", "##.werbung", "news.example##.banner",
                  "||google.*/ads^$domain=google.*", "! Kommentar", "[Adblock Plus 2.0]", "",
                  "||x.example^$csp=script-src 'self'", "||y.example^$redirect=noopjs", "ab$script"):
        assert W.listen_regel(nicht) is None, nicht
    # '$' in der Adresse ist keine Option
    assert W.listen_regel("/werbung/$preis/x")["filter"] == "/werbung/$preis/x"


def test_easylist_wird_zu_gueltigen_regeln_ausnahmen_vor_sperren():
    rs = W.listen_regeln([EASY, EASY])                      # doppelt geladen: keine doppelten Regeln
    assert len({r["id"] for r in rs}) == len(rs) and [r["id"] for r in rs] == list(range(1, len(rs) + 1))
    erlauben = [r for r in rs if r["action"]["type"] == "allow"]
    sperren = [r for r in rs if r["action"]["type"] == "block"]
    assert erlauben and all(r["priority"] == 2 for r in erlauben) and all(r["priority"] == 1 for r in sperren)
    assert rs.index(erlauben[0]) < rs.index(sperren[0])     # Ausnahmen zuerst (bleiben beim Kappen)
    gebuendelt = [r for r in sperren if set(r["condition"].get("requestDomains", [])) >= {"12ezo5v60.com",
                                                                                          "fvcwqkkqmuv.com"}]
    assert len(gebuendelt) == 1 and "domainType" not in gebuendelt[0]["condition"]
    dritt = [r for r in sperren if r["condition"].get("requestDomains") == ["werbung.example"]]
    assert dritt and dritt[0]["condition"]["domainType"] == "thirdParty"
    muster = {r["condition"].get("urlFilter"): r["condition"] for r in rs if "urlFilter" in r["condition"]}
    assert muster["/bultykh/ipp24/7/*"]["domainType"] == "thirdParty"
    assert muster["/lv/esnk/*"]["resourceTypes"] == ["script"]
    assert muster["-ad-banner."]["isUrlFilterCaseSensitive"] is False
    cdn = [r for r in sperren if r["condition"].get("requestDomains") == ["cdn.example"]][0]["condition"]
    assert cdn["initiatorDomains"] == ["seite.example"] and cdn["excludedInitiatorDomains"] == ["gut.seite.example"]
    for r in rs:                                            # die Seite selbst wird nie gesperrt
        assert "main_frame" not in r["condition"]["resourceTypes"]
    assert len(W.listen_regeln([EASY], max_regeln=3)) == 3


def test_erweiterung_11_mit_popup_schutz_und_listen(tmp_path):
    hosts = tmp_path / "hosts"
    hosts.write_text("", encoding="utf-8")
    r = W.erzeugen(hosts, tmp_path)
    ordner = W.ordner_fuer(tmp_path)
    assert r["ok"] and r["listen_regeln"] == 0
    assert json.loads((ordner / "listen.json").read_text(encoding="utf-8")) == []   # noch keine Listen: leer, gueltig
    m = json.loads((ordner / "manifest.json").read_text(encoding="utf-8"))
    assert m["version"] == W.VERSION == "1.2.0" and m["permissions"] == ["declarativeNetRequest"]
    assert [x["path"] for x in m["declarative_net_request"]["rule_resources"]] == ["regeln.json", "listen.json"]
    js = [c for c in m["content_scripts"] if "js" in c][0]
    assert js["js"] == ["popup_schutz.js"] and js["world"] == "MAIN" and js["run_at"] == "document_start"
    assert js["all_frames"] and js["match_about_blank"]
    code = (ordner / "popup_schutz.js").read_text(encoding="utf-8")
    assert code == W.POPUP_JS and code.isascii()
    for teil in ("__novaPopupSchutz", "contentWindow", "currentTarget", "userActivation", "Trotzdem \\u00f6ffnen"):
        assert teil in code, teil
    for netz in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "chrome.runtime", "localStorage"):
        assert netz not in code, netz                      # liest nichts mit, schickt nichts weg
    # mit geholten Listen
    lo = W.listen_ordner(tmp_path)
    lo.mkdir(parents=True)
    (lo / "easylist.txt").write_text(EASY, encoding="utf-8")
    (lo / "easylistgermany.txt").write_text("kaputt", encoding="utf-8")   # keine Filterliste: wird ignoriert
    r = W.erzeugen(hosts, tmp_path)
    listen = json.loads((ordner / "listen.json").read_text(encoding="utf-8"))
    assert r["listen_regeln"] == len(listen) > 5
    assert any("12ezo5v60.com" in x["condition"].get("requestDomains", []) for x in listen)


def test_listen_holen_pruefen_und_bei_fehlern_die_alten_behalten(tmp_path):
    abrufe = []

    def http(url):
        abrufe.append(url)
        if "germany" in url:
            raise OSError("offline")
        return EASY.encode("utf-8")

    r = W.listen_aktualisieren(tmp_path, http=http)
    assert r["geholt"] == ["easylist"] and r["fehler"] and r["ok"]
    assert (W.listen_ordner(tmp_path) / "easylist.txt").read_text(encoding="utf-8") == EASY
    # Muell (keine Filterliste) und Riesen-Dateien ersetzen die gute Liste nicht
    r = W.listen_aktualisieren(tmp_path, http=lambda u: b"<html>Captcha</html>")
    assert not r["ok"] and (W.listen_ordner(tmp_path) / "easylist.txt").read_text(encoding="utf-8") == EASY
    # nur_wenn_alt: frisch -> kein Abruf; fehlt eine -> Abruf
    (W.listen_ordner(tmp_path) / "easylistgermany.txt").write_text(EASY, encoding="utf-8")
    abrufe.clear()
    assert W.listen_aktualisieren(tmp_path, http=http, nur_wenn_alt=True)["frisch"] and abrufe == []
    spaeter = time.time() + W.LISTEN_MAX_ALTER_S + 10
    W.listen_aktualisieren(tmp_path, http=http, nur_wenn_alt=True, jetzt=spaeter)
    assert len(abrufe) == 2


def test_tests_holen_nie_etwas_aus_dem_netz():
    import pytest as _pytest

    with _pytest.raises(RuntimeError):
        W._http_echt("https://easylist.to/easylist/easylist.txt")


def test_auffrischen_schreibt_alte_erweiterung_neu_und_holt_listen_nur_alle_4_tage(tmp_path):
    hosts = tmp_path / "hosts"
    hosts.write_text("", encoding="utf-8")
    assert W.auffrischen(hosts, tmp_path, http=lambda u: 1 / 0) == {"neu": False}     # nicht eingerichtet: nichts
    W.erzeugen(hosts, tmp_path)
    ordner = W.ordner_fuer(tmp_path)
    m = json.loads((ordner / "manifest.json").read_text(encoding="utf-8"))
    m["version"] = "1.0.0"                                   # so lag 2.84-2.92 beim Owner
    (ordner / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
    (ordner / "popup_schutz.js").unlink()
    assert W.veraltet(tmp_path)
    abrufe = []
    r = W.auffrischen(hosts, tmp_path, http=lambda u: abrufe.append(u) or EASY.encode("utf-8"))
    assert r["neu"] and not W.veraltet(tmp_path) and len(abrufe) == 2
    assert json.loads((ordner / "listen.json").read_text(encoding="utf-8"))
    abrufe.clear()
    r = W.auffrischen(hosts, tmp_path, http=lambda u: abrufe.append(u) or EASY.encode("utf-8"))
    assert not r["neu"] and abrufe == []                    # frisch: kein Netz, nichts neu


def test_reiter_zeigt_listen_und_popup_schutz(tmp_path, monkeypatch):
    ctl, hosts = _ctl(tmp_path, monkeypatch)
    try:
        monkeypatch.setattr(W, "_http_echt", lambda url: EASY.encode("utf-8"))
        r = ctl.adblocker_aktion({"aktion": "browser_blocker"})
        bb = r["zustand"]["browser_blocker"]
        assert r["ok"] and bb["popup_schutz"] and bb["listen_regeln"] > 5 and not bb["veraltet"]
        assert "Pop-up-Schutz" in r["hinweis"] and "EasyList" in r["hinweis"]
    finally:
        ctl.shutdown()


def test_video_skip_skript(tmp_path):
    """Video-Werbung ueberspringen: Skript liegt in der Erweiterung, haengt nur an den Video-Seiten, ist
    ASCII, fasst nur den Player an und schickt nichts weg."""
    import json as _json
    hosts = tmp_path / "hosts"
    hosts.write_text("", encoding="utf-8")
    W.erzeugen(hosts, tmp_path)
    ordner = W.ordner_fuer(tmp_path)
    code = (ordner / "video_skip.js").read_text(encoding="utf-8")
    assert code == W.VIDEO_SKIP_JS and code.isascii()
    m = _json.loads((ordner / "manifest.json").read_text(encoding="utf-8"))
    vs = [c for c in m["content_scripts"] if c.get("js") == ["video_skip.js"]][0]
    assert "*://*.youtube.com/*" in vs["matches"] and "*://*.primevideo.com/*" in vs["matches"]
    assert vs["matches"] == W.VIDEO_SKIP_MATCHES and "<all_urls>" not in vs["matches"]   # nur Video-Seiten
    assert vs["run_at"] == "document_idle"
    for stueck in ("ad-showing", "ytp-ad-skip-button", "currentTime", "muted", "__novaVideoSkip"):
        assert stueck in code, stueck
    for netz in ("fetch(", "XMLHttpRequest", "sendBeacon", "chrome.runtime", "localStorage"):
        assert netz not in code, netz
    assert W.veraltet(tmp_path) is False
    (ordner / "video_skip.js").unlink()
    assert W.veraltet(tmp_path) is True                 # fehlt das Skript, schreibt Nova die Erweiterung neu
