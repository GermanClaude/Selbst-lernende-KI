"""PC-weiter Adblocker (assistant/adblocker.py). Arbeitet IMMER mit einer Temp-hosts-Datei,
nie mit der echten Systemdatei."""
from assistant import adblocker as A


def test_einschalten_blockt_und_laesst_rest_in_ruhe(tmp_path):
    hosts = tmp_path / "hosts"
    hosts.write_text("127.0.0.1 localhost\n# eigene Zeile\n1.2.3.4 meinserver.local\n", encoding="utf-8")
    r = A.einschalten(hosts, ["doubleclick.net", "ads.example"])
    assert r["ok"] and r["anzahl"] == 2
    text = hosts.read_text(encoding="utf-8")
    assert "0.0.0.0 doubleclick.net" in text
    assert "127.0.0.1 localhost" in text and "1.2.3.4 meinserver.local" in text   # Rest unangetastet
    assert A._MARK_START in text and A._MARK_END in text
    bak = hosts.with_name("hosts.nova-bak")                                        # Sicherung angelegt
    assert bak.exists() and A._MARK_START not in bak.read_text(encoding="utf-8")


def test_status_und_ausschalten(tmp_path):
    hosts = tmp_path / "hosts"
    hosts.write_text("127.0.0.1 localhost\n", encoding="utf-8")
    A.einschalten(hosts, ["ads.example"])
    assert A.status(hosts)["aktiv"] and A.status(hosts)["anzahl"] == 1
    A.ausschalten(hosts)
    text = hosts.read_text(encoding="utf-8")
    assert A._MARK_START not in text and "127.0.0.1 localhost" in text
    assert A.status(hosts)["aktiv"] is False


def test_idempotent_ein_einziger_block(tmp_path):
    hosts = tmp_path / "hosts"
    hosts.write_text("127.0.0.1 localhost\n", encoding="utf-8")
    A.einschalten(hosts, ["a.example"])
    A.einschalten(hosts, ["b.example", "c.example"])
    text = hosts.read_text(encoding="utf-8")
    assert text.count(A._MARK_START) == 1               # genau EIN Nova-Block
    assert "0.0.0.0 b.example" in text and "0.0.0.0 a.example" not in text
    assert A.status(hosts)["anzahl"] == 2


def test_sanitize_wirft_muell_und_localhost_raus(tmp_path):
    hosts = tmp_path / "hosts"
    hosts.write_text("", encoding="utf-8")
    r = A.einschalten(hosts, ["gut.example", "0.0.0.0 boese", "kein domain", "a.b",
                              "  GROSS.Example  ", "gut.example", "localhost"])
    text = hosts.read_text(encoding="utf-8")
    assert "0.0.0.0 gut.example" in text and "0.0.0.0 a.b" in text and "0.0.0.0 gross.example" in text
    assert "boese" not in text and "kein domain" not in text
    assert "0.0.0.0 localhost" not in text               # localhost (kein Punkt) wird NICHT geblockt
    assert r["anzahl"] == 3


def test_eine_zeile_pro_domain_keine_www_variante(tmp_path):
    hosts = tmp_path / "hosts"
    hosts.write_text("", encoding="utf-8")
    A.einschalten(hosts, ["ads.example"])
    text = hosts.read_text(encoding="utf-8")
    assert "0.0.0.0 ads.example" in text
    assert "0.0.0.0 www.ads.example" not in text         # keine automatische www-Variante mehr
    assert A.status(hosts)["anzahl"] == 1


def test_erlaubnisliste_laesst_echte_angebote_durch(tmp_path):
    hosts = tmp_path / "hosts"
    hosts.write_text("", encoding="utf-8")
    r = A.einschalten(hosts, ["ads.example", "shop.example", "track.example"],
                      erlaubt=["shop.example"])
    text = hosts.read_text(encoding="utf-8")
    assert "0.0.0.0 ads.example" in text and "0.0.0.0 track.example" in text
    assert "0.0.0.0 shop.example" not in text            # auf der Erlaubnisliste -> nicht geblockt
    assert "# erlaubt: shop.example" in text             # ... aber vermerkt: kommt beim Entfernen zurueck
    assert r["anzahl"] == 2


def test_schreibfehler_meldet_administrator(tmp_path, monkeypatch):
    hosts = tmp_path / "hosts"
    hosts.write_text("127.0.0.1 localhost\n", encoding="utf-8")

    def boom(self, *a, **k):
        raise PermissionError("Zugriff verweigert")
    monkeypatch.setattr(A.Path, "write_text", boom)
    r = A.einschalten(hosts, ["ads.example"])
    assert r["ok"] is False and "Administrator" in r["error"]


def test_aktualisieren_mit_fake_quelle(tmp_path):
    hosts = tmp_path / "hosts"
    hosts.write_text("", encoding="utf-8")
    liste = "# Kommentar\n0.0.0.0 track.example\n127.0.0.1 ad.example\n0.0.0.0 localhost\nmuell\n"
    r = A.aktualisieren(hosts, http=lambda url: liste.encode("utf-8"), quelle="http://x")
    text = hosts.read_text(encoding="utf-8")
    assert r["ok"] and r["quelle"] == "http://x"
    assert "0.0.0.0 track.example" in text and "0.0.0.0 ad.example" in text
    assert "0.0.0.0 localhost" not in text


def test_aktualisieren_offline_faellt_auf_standard(tmp_path):
    hosts = tmp_path / "hosts"
    hosts.write_text("", encoding="utf-8")

    def kaputt(url):
        raise OSError("offline")
    r = A.aktualisieren(hosts, http=kaputt)
    assert r["ok"] and r["quelle"] == "standard" and r["anzahl"] >= 10   # Standard-Liste


def test_erlaubnisliste_persistenz(tmp_path):
    (tmp_path / "data").mkdir()
    assert A.erlaubt_laden(tmp_path) == []
    A.erlaubt_setzen(tmp_path, "Shop.Example")
    A.erlaubt_setzen(tmp_path, "zweite.example")
    assert set(A.erlaubt_laden(tmp_path)) == {"shop.example", "zweite.example"}   # klein, persistent
    A.erlaubt_setzen(tmp_path, "shop.example", an=False)
    assert A.erlaubt_laden(tmp_path) == ["zweite.example"]


def test_urteil_je_domain():
    assert A.urteil("doubleclick.net")["kategorie"] == "werbung"          # bekannte Liste
    assert A.urteil("sub.google-analytics.com")["kategorie"] == "werbung"  # Subdomain einer bekannten
    assert A.urteil("ads.example.com")["kategorie"] == "werbung"           # Label 'ads'
    assert A.urteil("adserver.foo.net")["kategorie"] == "werbung"
    assert A.urteil("telemetry.beispiel.de")["kategorie"] == "tracker"     # Label 'telemetry'
    assert A.urteil("pixel.shop.de")["kategorie"] == "tracker"
    assert A.urteil("www.wikipedia.org")["kategorie"] == "unbekannt"       # unauffaellig
    assert A.urteil("nachrichten.example")["kategorie"] == "unbekannt"
    assert A.urteil("kein domain name")["kategorie"] == "ungueltig"
    # URL wird auf die Domain reduziert
    assert A.urteil("https://ads.example.com/pfad")["domain"] == "ads.example.com"
    assert "WERBUNG" in A.urteil_text("doubleclick.net")
