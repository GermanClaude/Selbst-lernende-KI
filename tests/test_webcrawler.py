"""Web-Crawler-Engine (assistant/webcrawler.py). Netz ist durch einen Fake-Fetcher ersetzt -
die Tests laufen ohne Internet."""
from assistant import webcrawler as WC

# Eine kleine, verlinkte Mini-Website im Speicher (url -> {html, titel, text}).
SEITEN = {
    "https://start.example/": {
        "titel": "Start", "text": "Willkommen. Hier geht es um Katzen und Hunde.",
        "html": '<a href="/katzen">Katzen</a> <a href="https://extern.example/hunde">Hunde</a> '
                '<a href="https://werbung.example/x">Werbung</a>',
    },
    "https://start.example/katzen": {
        "titel": "Katzen-Seite", "text": "Katzen sind tolle Haustiere. Eine Katze schnurrt.",
        "html": '<a href="/katzen/pflege">Pflege</a>',
    },
    "https://start.example/katzen/pflege": {
        "titel": "Katzenpflege", "text": "Zur Pflege einer Katze gehoert Buersten und Futter.",
        "html": "",
    },
    "https://extern.example/hunde": {
        "titel": "Hunde", "text": "Hunde bellen. Ein Hund ist treu.", "html": "",
    },
}


def _fetch(url):
    return SEITEN.get(url)


def test_crawlt_folgt_links_und_findet_snippets():
    d = WC.crawle(["https://start.example/"], "Katze", _fetch, max_seiten=10, max_tiefe=2)
    besucht = d["besucht"]
    assert "https://start.example/" in besucht
    assert "https://start.example/katzen" in besucht           # interner Link gefolgt
    assert "https://start.example/katzen/pflege" in besucht     # Tiefe 2 gefolgt
    # Fokus 'Katze' -> Funde enthalten Katzen-Snippets
    titel = [f["titel"] for f in d["funde"]]
    assert "Katzen-Seite" in titel
    kp = next(f for f in d["funde"] if f["titel"] == "Katzenpflege")
    assert any("Katze" in s or "katze" in s.lower() for s in kp["snippets"])


def test_bleibt_auf_thema_oder_domain():
    # 'hunde' (fremde Domain) steht im Link-Text/URL -> passt NICHT zum Fokus 'Katze' und andere Domain
    d = WC.crawle(["https://start.example/"], "Katze", _fetch, max_seiten=10, max_tiefe=1)
    assert "https://werbung.example/x" not in d["besucht"]      # off-topic, fremde Domain -> nicht besucht


def test_max_seiten_wird_eingehalten():
    d = WC.crawle(["https://start.example/"], "Katze", _fetch, max_seiten=2, max_tiefe=3)
    assert len(d["besucht"]) <= 2


def test_fortschritt_callback():
    ereignisse = []
    WC.crawle(["https://start.example/"], "Katze", _fetch, max_seiten=5,
              on_fortschritt=ereignisse.append)
    typen = {e["typ"] for e in ereignisse}
    assert "besuch" in typen and "fund" in typen


def test_kaputte_seite_stoppt_den_crawl_nicht():
    def fetch(url):
        if url == "https://start.example/katzen":
            raise RuntimeError("kaputt")
        return SEITEN.get(url)
    d = WC.crawle(["https://start.example/"], "Katze", fetch, max_seiten=10)
    assert "https://start.example/" in d["besucht"]   # weiter trotz Fehler auf einer Seite


def test_nur_http_seeds():
    d = WC.crawle(["ftp://x", "javascript:alert(1)", "https://start.example/"], "Katze", _fetch)
    assert d["ziele"] == ["https://start.example/"]   # nur http(s) als Start


def test_dossier_text():
    d = WC.crawle(["https://start.example/"], "Katze", _fetch, max_seiten=5)
    md = WC.dossier_text(d)
    assert md.startswith("# Dossier:") and "Katzen-Seite" in md and "https://start.example/" in md


def test_parallel_gleiche_funde_wie_sequentiell():
    d1 = WC.crawle(["https://start.example/"], "Katze", _fetch, max_seiten=10, max_tiefe=2, arbeiter=1)
    d4 = WC.crawle(["https://start.example/"], "Katze", _fetch, max_seiten=10, max_tiefe=2, arbeiter=4)
    assert set(d1["besucht"]) == set(d4["besucht"])
    assert {f["titel"] for f in d1["funde"]} == {f["titel"] for f in d4["funde"]}
    assert d4["arbeiter"] == 4


def test_tiefer_modus_folgt_fremden_links():
    # normal: fremde Domain 'hunde' (off-topic zu 'Katze') wird NICHT besucht
    normal = WC.crawle(["https://start.example/"], "Katze", _fetch, max_seiten=10, max_tiefe=2, breit=False)
    assert "https://extern.example/hunde" not in normal["besucht"]
    # tief (breit): ALLE Links werden gefolgt -> fremde Domain wird besucht
    tief = WC.crawle(["https://start.example/"], "Katze", _fetch, max_seiten=10, max_tiefe=2, breit=True)
    assert "https://extern.example/hunde" in tief["besucht"] and tief["breit"] is True


# ------------------------------------------------------------------ Dark-Web-Grenze (.onion)
def test_ist_onion():
    assert WC.ist_onion("http://abc123def.onion/pfad")
    assert WC.ist_onion("abc.onion")
    assert WC.ist_onion("https://sub.shop.onion/")
    assert not WC.ist_onion("https://example.com/onion")
    assert not WC.ist_onion("https://notonion.com")


def test_links_finden_folgt_keinen_onion_links():
    html = ('<a href="http://good.example/a">a</a>'
            '<a href="http://evil.onion/x">dark</a>'
            '<a href="https://sub.evil.onion/y">dark2</a>')
    links = WC.links_finden(html, "http://good.example/", [], breit=True)
    assert "http://good.example/a" in links
    assert not any(".onion" in u for u in links)   # Dark-Web-Links werden NIE verfolgt


def test_crawl_landet_nie_auf_onion():
    seiten = {
        "https://start.example/": {"titel": "Start", "text": "Infos",
                                   "html": '<a href="http://geheim.onion/x">onion</a> <a href="/mehr">mehr</a>'},
        "https://start.example/mehr": {"titel": "Mehr", "text": "noch mehr Infos", "html": ""},
    }
    d = WC.crawle(["https://start.example/"], "Infos", lambda u: seiten.get(u),
                  max_seiten=10, max_tiefe=2, breit=True)
    assert not any(".onion" in u for u in d["besucht"])        # Crawler folgt keinem .onion-Link
    assert "https://start.example/mehr" in d["besucht"]        # normaler Link schon


def test_werkzeug_onion_nur_mit_tor():
    from assistant.tools.base import ToolContext
    from assistant.tools.webcrawler_tool import WebCrawlerTool

    class _Ja:
        workspace_root = None

        def require(self, *a, **k):
            pass

    out = WebCrawlerTool().run(ToolContext(permissions=_Ja()), ziele="http://abcd1234.onion/", tor=False)
    assert "tor=true" in out      # .onion-Ziel ohne tor -> uebergangen, mit Hinweis auf tor=true + Tor
