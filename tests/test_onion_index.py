""".onion-Index ueber Ahmia (assistant/onion_index.py) und das Werkzeug 'onion_suche' - ohne echtes Netz.
Dazu: web_crawler fragt den Menschen, bevor er eine .onion-Seite ueber Tor abruft."""
import pytest

from assistant import onion_index as O
from assistant import schutzschild
from assistant.permissions import PermissionError_, Risk
from assistant.tools import build_registry
from assistant.tools.base import ToolContext
from assistant.tools.webcrawler_tool import OnionSucheTool, WebCrawlerTool

V3 = "abcdefghijklmnopqrstuvwxyz234567abcdefghijklmnopqrstuvwx"   # 56 Zeichen base32
V3B = "zyxwvutsrqponmlkjihgfedcba765432zyxwvutsrqponmlkjihgfedc"

AHMIA_HTML = f"""
<html><body><ol class="searchResults">
<li class="result">
  <h4><a href="/search/redirect?search_term=nachrichten&amp;redirect_url=http://{V3}.onion/">Freie Nachrichten &amp; Mehr</a></h4>
  <p>Unabh&auml;ngige Nachrichten, gespiegelt als Tor-Dienst.</p>
  <cite>{V3}.onion</cite>
</li>
<li class="result">
  <h4><a href="http://{V3B}.onion/archiv">Bibliothek</a></h4>
  <p>Ein   Buecher-Archiv.</p>
</li>
<li class="result">
  <h4><a href="/search/redirect?redirect_url=http://{V3}.onion/">Doppelt</a></h4>
</li>
<li class="result"><h4><a href="https://ahmia.fi/kaputt">Kein onion</a></h4><cite>keine-adresse</cite></li>
</ol></body></html>
"""


def test_treffer_aus_html():
    t = O.treffer_aus_html(AHMIA_HTML)
    assert [x["adresse"] for x in t] == [f"http://{V3}.onion/", f"http://{V3B}.onion/archiv"]
    assert t[0]["titel"] == "Freie Nachrichten & Mehr"
    assert t[0]["text"] == "Unabh\u00e4ngige Nachrichten, gespiegelt als Tor-Dienst."
    assert t[1]["text"] == "Ein Buecher-Archiv."


def test_onion_adresse_nur_echte_onion():
    assert O.onion_adresse(f"http://{V3}.onion/x") == f"http://{V3}.onion/x"
    assert O.onion_adresse("http://kurz.onion/") == ""                     # kein gueltiger Name
    assert O.onion_adresse(f"http://{V3}.onion.boese.example/") == ""       # nur vorgetaeuscht
    assert O.onion_adresse("https://ahmia.fi/") == ""


def test_such_adresse_mit_verstecktem_feld():
    form = '<form><input type="hidden" name="a1b2" value="x y"><input type="hidden" name="q" value="alt"></form>'
    url = O.such_adresse("freie presse", form)
    assert url == "https://ahmia.fi/search/?q=freie+presse&a1b2=x+y"


def test_suchen_ruft_nur_ahmia_ab():
    abgerufen = []

    def holen(url):
        abgerufen.append(url)
        return AHMIA_HTML if "/search/" in url else ""

    t = O.suchen("  Nachrichten  ", holen)
    assert len(t) == 2
    assert abgerufen == ["https://ahmia.fi/", "https://ahmia.fi/search/?q=Nachrichten"]
    assert not any(".onion" in u for u in abgerufen)                         # nie eine .onion-Seite selbst


def test_suchen_fehler_und_leer():
    with pytest.raises(O.OnionIndexFehler, match="Suchbegriff"):
        O.suchen("  ", lambda u: "")

    def kaputt(url):
        raise OSError("keine Verbindung")

    with pytest.raises(O.OnionIndexFehler, match="erreiche ich gerade nicht"):
        O.suchen("x", kaputt)
    assert "nichts zu 'x' gefunden" in O.bericht("x", [])


def test_bericht_warnt():
    text = O.bericht("Nachrichten", O.treffer_aus_html(AHMIA_HTML))
    assert "KEINE Seite abgerufen" in text and "tor=true" in text
    assert f"{V3}.onion" in text


class _Antwort:
    def __init__(self, text):
        self.text = text

    def raise_for_status(self):
        pass


class _Ja:
    workspace_root = None

    def __init__(self):
        self.gefragt = []

    def require(self, risk, text, **k):
        self.gefragt.append((risk, text))


def test_werkzeug_onion_suche(monkeypatch):
    urls = []

    def get_checked(requests, url, *a, **k):
        urls.append(url)
        return _Antwort(AHMIA_HTML)

    monkeypatch.setattr("assistant.tools.web._get_checked", get_checked)
    pm = _Ja()
    out = OnionSucheTool().run(ToolContext(permissions=pm), begriff="Nachrichten")
    assert "Freie Nachrichten" in out and "KEINE Seite abgerufen" in out
    assert all(u.startswith("https://ahmia.fi/") for u in urls)
    assert pm.gefragt[0][0] == Risk.SAFE


def test_werkzeug_onion_suche_ssrf_ablehnung(monkeypatch):
    monkeypatch.setattr("assistant.tools.web._get_checked", lambda r, url, *a, **k: "Diese Adresse rufe ich nicht ab.")
    out = OnionSucheTool().run(ToolContext(permissions=_Ja()), begriff="x")
    assert "erreiche ich gerade nicht" in out


def test_werkzeug_registriert_und_fremdinhalt():
    reg = build_registry(include_computer=False, include_agents=False)
    assert "onion_suche" in reg.names()
    assert "onion_suche" in schutzschild.FREMDQUELLEN and "onion_suche" in schutzschild.NUR_LESEN


def test_crawler_fragt_vor_tor_abruf():
    class _Nein(_Ja):
        def require(self, risk, text, **k):
            self.gefragt.append((risk, text))
            if risk != Risk.SAFE:
                raise PermissionError_("abgelehnt")

    pm = _Nein()
    with pytest.raises(PermissionError_):
        WebCrawlerTool().run(ToolContext(permissions=pm), ziele=f"http://{V3}.onion/", tor=True)
    risiko, text = pm.gefragt[-1]
    assert risiko == Risk.MODERATE and f"{V3}.onion" in text and "Tor" in text
