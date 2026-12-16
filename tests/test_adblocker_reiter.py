"""Reiter "Adblocker": Stand, Domain pruefen, Wirkt-es-Test, Erlaubnis-/eigene Sperrliste. Eine geladene
grosse Liste bleibt beim Aendern der Erlaubnisliste gross. Nur mit einer hosts-Datei im tmp-Ordner - die echte
System-hosts-Datei wird nie angefasst, und der Test loest keine Namen im Netz auf."""
from assistant import adblocker as A
from assistant.app.controller import AppController
from assistant.config import load_config


def _ctl(tmp_path, monkeypatch, events=None):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    ctl = AppController(cfg, (events.append if events is not None else (lambda *_: None)))
    hosts = tmp_path / "hosts"
    hosts.write_text("127.0.0.1 localhost\n", encoding="utf-8")
    monkeypatch.setattr(ctl, "_adblocker_hosts", lambda: hosts)
    return ctl, hosts


def test_erlauben_behaelt_die_grosse_liste_und_entfernen_bringt_zurueck(tmp_path):
    hosts = tmp_path / "hosts"
    hosts.write_text("127.0.0.1 localhost\n", encoding="utf-8")
    gross = [f"werbung{i}.example" for i in range(500)]
    A.einschalten(hosts, gross)
    r = A.neu_anwenden(hosts, erlaubt=["werbung7.example"])
    assert r["ok"] and r["anzahl"] == 499                   # NICHT auf die kleine Standard-Liste geschrumpft
    assert "werbung7.example" not in A.block_domains(hosts)
    r = A.neu_anwenden(hosts, erlaubt=[])                   # von der Erlaubnisliste genommen ...
    assert r["anzahl"] == 500 and "werbung7.example" in A.block_domains(hosts)   # ... wieder geblockt
    assert "127.0.0.1 localhost" in hosts.read_text(encoding="utf-8")            # Rest der Datei bleibt


def test_neu_anwenden_dazu_weg_und_aus(tmp_path):
    hosts = tmp_path / "hosts"
    hosts.write_text("", encoding="utf-8")
    assert A.neu_anwenden(hosts, [])["hinweis"]             # aus -> nichts geschrieben
    assert hosts.read_text(encoding="utf-8") == ""
    A.einschalten(hosts, ["a.example"])
    A.neu_anwenden(hosts, [], dazu=["b.example"])
    assert A.block_domains(hosts) == {"a.example", "b.example"}
    A.neu_anwenden(hosts, [], weg=["b.example"])
    assert A.block_domains(hosts) == {"a.example"}


def test_wirkt_test_ohne_netz():
    alle_null = A.wirkt_test(lambda d: ["0.0.0.0"])
    assert alle_null["wirkt"] == "ja" and {g["ergebnis"] for g in alle_null["geprueft"]} == {"geblockt"}
    offen = A.wirkt_test(lambda d: ["142.250.1.1"] if d == "doubleclick.net" else ["0.0.0.0"])
    assert offen["wirkt"] == "nein"
    assert A.wirkt_test(lambda d: None)["wirkt"] == "unklar"     # offline ist KEIN Beweis
    assert A.wirkt_test(lambda d: 1 / 0)["wirkt"] == "unklar"


def test_wirkt_test_fragt_nur_wirklich_geblockte(tmp_path):
    hosts = tmp_path / "hosts"
    hosts.write_text("", encoding="utf-8")
    assert A.test_kandidaten(hosts) == A.TEST_DOMAINS                  # aus -> Standard-Kandidaten
    A.einschalten(hosts, erlaubt=["doubleclick.net"])
    k = A.test_kandidaten(hosts)
    assert len(k) == 3 and "doubleclick.net" not in k and all(d in A.block_domains(hosts) for d in k)
    A.einschalten(hosts, ["nur.example"])
    assert A.test_kandidaten(hosts) == ("nur.example",)


def test_domain_info(tmp_path):
    hosts = tmp_path / "hosts"
    hosts.write_text("", encoding="utf-8")
    A.einschalten(hosts, ["ads.example"])
    A.erlaubt_setzen(tmp_path, "shop.example")
    A.gesperrt_setzen(tmp_path, "nervig.example")
    i = A.domain_info(hosts, tmp_path, "https://ads.example/pfad")
    assert i["domain"] == "ads.example" and i["geblockt"] and i["kategorie"] == "werbung"
    assert A.domain_info(hosts, tmp_path, "shop.example")["erlaubt"] is True
    assert A.domain_info(hosts, tmp_path, "nervig.example")["eigen"] is True
    assert A.domain_info(hosts, tmp_path, "kein domain")["kategorie"] == "ungueltig"
    assert A.gesperrt_setzen(tmp_path, "<script>") == ["nervig.example"]   # Muell kommt nie auf die Liste


def test_reiter_ablauf(tmp_path, monkeypatch):
    events = []
    ctl, hosts = _ctl(tmp_path, monkeypatch, events)
    z = ctl.adblocker_zustand()
    assert z["ok"] and z["aktiv"] is False and z["standard_anzahl"] == len(A.EINGEBAUT)
    r = ctl.adblocker_aktion({"aktion": "an"})
    assert r["ok"] and r["zustand"]["aktiv"] and r["zustand"]["anzahl"] == len(A.EINGEBAUT)
    assert {"type": "adblocker"} in events
    # selbst blocken -> sofort im Block und auf der eigenen Liste
    r = ctl.adblocker_aktion({"aktion": "blocken", "domain": "nervig.example"})
    assert "nervig.example" in A.block_domains(hosts) and r["zustand"]["eigene"] == ["nervig.example"]
    # durchlassen -> raus aus dem Block, auf die Erlaubnisliste, nicht mehr "eigen"
    r = ctl.adblocker_aktion({"aktion": "erlauben", "domain": "doubleclick.net"})
    assert "doubleclick.net" not in A.block_domains(hosts) and r["zustand"]["erlaubt"] == ["doubleclick.net"]
    r = ctl.adblocker_aktion({"aktion": "erlaubt_entfernen", "domain": "doubleclick.net"})
    assert "doubleclick.net" in A.block_domains(hosts) and r["zustand"]["erlaubt"] == []
    ctl.adblocker_aktion({"aktion": "eigene_entfernen", "domain": "nervig.example"})
    assert "nervig.example" not in A.block_domains(hosts)
    # einschalten nimmt die eigene Sperrliste mit
    A.gesperrt_setzen(tmp_path, "nochwas.example")
    ctl.adblocker_aktion({"aktion": "an"})
    assert "nochwas.example" in A.block_domains(hosts)
    assert ctl.adblocker_aktion({"aktion": "aus"})["zustand"]["aktiv"] is False
    assert hosts.read_text(encoding="utf-8").strip() == "127.0.0.1 localhost"


def test_reiter_pruefen_test_und_fehler(tmp_path, monkeypatch):
    ctl, hosts = _ctl(tmp_path, monkeypatch)
    monkeypatch.setattr(A, "_aufloesen", lambda d, timeout=3.0: ["0.0.0.0"])
    assert ctl.adblocker_aktion({"aktion": "test"})["wirkt"] == "ja"
    r = ctl.adblocker_aktion({"aktion": "pruefen", "domain": "pixel.tracker.example"})
    assert r["ok"] and r["kategorie"] == "tracker" and r["geblockt"] is False
    assert ctl.adblocker_aktion({"aktion": "blocken", "domain": "kein domain"})["ok"] is False
    assert ctl.adblocker_aktion({"aktion": "quatsch"})["ok"] is False

    def verboten(*a, **k):
        raise PermissionError
    monkeypatch.setattr(type(hosts), "write_text", verboten)
    r = ctl.adblocker_aktion({"aktion": "an"})
    assert r["ok"] is False and "Administrator" in r["error"]


def test_grosse_liste_behaelt_die_eingebaute_und_die_ergaenzung(tmp_path):
    """Frueher ging die eingebaute Liste beim Laden der grossen Liste verloren (business-api.tiktok.com blieb offen),
    und typische Unteradressen (z.B. identify.hotjar.com) fehlen in grossen hosts-Listen."""
    hosts = tmp_path / "hosts"
    hosts.write_text("127.0.0.1 localhost\n", encoding="utf-8")
    r = A.aktualisieren(hosts, http=lambda url: b"0.0.0.0 werbung.example\n0.0.0.0 tracker.example\n")
    geblockt = A.block_domains(hosts)
    assert r["ok"] and {"werbung.example", "tracker.example", "business-api.tiktok.com", "identify.hotjar.com"} <= geblockt
    assert not {"app.bugsnag.com", "app.getsentry.com", "careers.hotjar.com", "grs.hicloud.com"} & geblockt
    assert "127.0.0.1 localhost" in hosts.read_text(encoding="utf-8")


def test_demo_testseite_ist_die_laufende():
    assert A.demo_seite("test")["url"] == "https://adblock.turtlecute.org/"
    assert all("d3ward" not in s["url"] for s in A.DEMO_SEITEN)


def test_urteil_kennt_alle_eingebauten_listen():
    """Frueher kannte urteil() nur STANDARD_DOMAINS - Domains, die Nova selbst sperrt (Ergaenzung, deutsche Liste des
    Browser-Blockers), hiessen dann "Unauffaellig ... sieht nach normalem Inhalt aus"."""
    from assistant import werbeblocker_browser as W

    for d in A.ERGAENZUNG_DOMAINS + W.DEUTSCH_ERGAENZUNG:
        assert A.urteil(d)["kategorie"] == "werbung", d
    assert A.urteil("ioam.de")["kategorie"] == "werbung" and "ioam.de" in A.urteil("script.ioam.de")["grund"]
    assert A.urteil("identify.hotjar.com")["kategorie"] == "werbung"
    assert A.urteil("careers.hotjar.com")["kategorie"] == "unbekannt"        # bewusst nicht auf der Liste
    assert "doubleclick.net" in A.urteil("doubleclick.net")["grund"]         # Standard-Liste wie bisher


def test_pfad_kopieren_meldet_erfolg_erst_nach_dem_kopieren():
    """navigator.clipboard.writeText liefert ein Promise: ohne await kam "Pfad kopiert." auch, wenn es scheiterte."""
    from pathlib import Path

    js = (Path(A.__file__).resolve().parent / "app" / "static" / "app.js").read_text(encoding="utf-8")
    start = js.index("function renderAdblocker(")
    stelle = js.index("'Pfad kopieren'", start)
    handler = js[stelle:js.index("});", stelle)]
    assert "async () =>" in handler
    warten = handler.index("await navigator.clipboard.writeText(")
    assert handler.index("toast('Pfad kopiert.', 'ok')") > warten
    assert handler.index("catch") > handler.index("toast('Pfad kopiert.', 'ok')")
    assert "toast('Kopieren ging nicht.', 'error')" in handler
