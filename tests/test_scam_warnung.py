"""Sicherheitsbeauftragter: Nachrichten grob auf Betrug/Phishing pruefen (assistant/scam_warnung.py)
+ Werkzeug 'scam_pruefen'.

Reine Textlogik, netzfrei, nur warnen. Deutsch (mit Umlauten) und Englisch.
"""
from __future__ import annotations

from assistant import scam_warnung as S
from assistant.tools import build_registry
from assistant.tools.base import ToolContext
from assistant.tools.scam_tool import ScamPruefenTool


def _ctx() -> ToolContext:
    return ToolContext(permissions=None)   # das Werkzeug wertet nur aus, braucht keinen Kontext


def _schluessel(ergebnis) -> set[str]:
    return {s["schluessel"] for s in ergebnis["signale"]}


# ------------------------------------------------------------------ klare Phishing-Mail
def test_klassisches_phishing_wird_als_warnung_erkannt():
    text = ("Sehr geehrter Kunde, Ihr PayPal-Konto wurde gesperrt. Bestätigen Sie Ihr Passwort "
            "innerhalb von 24 Stunden unter http://paypal-sicherheit.top/login.")
    e = S.pruefe(text)
    assert e["stufe"] == "warnung"
    assert {"zugangsdaten", "autoritaet_marke"} <= _schluessel(e)   # Umlaut 'Bestätigen' trifft trotz ASCII-Muster
    assert any(l["domain"] == "paypal-sicherheit.top" and l["stufe"] == "vorsicht" for l in e["links"])
    assert any("Link" in s["erklaerung"] or "paypal-sicherheit" in s["erklaerung"] for s in e["signale"])


def test_otp_weitergeben_wird_erkannt_mit_tipp():
    text = "Hallo, hier ist der Amazon-Support. Nennen Sie uns bitte den Code, den wir Ihnen per SMS schickten."
    e = S.pruefe(text)
    assert e["stufe"] in ("verdaechtig", "warnung")
    assert "code_otp" in _schluessel(e)
    assert any("Einmalcode" in t for t in e["tipps"])


def test_gutschein_und_gewinn_masche():
    text = "Du hast einen 500 EUR Amazon Gutschein gewonnen! Kaufe eine Google Play Karte und sende uns den Code."
    e = S.pruefe(text)
    assert e["stufe"] == "warnung"
    assert {"zahlung_ungewoehnlich", "gewinn_erbe", "code_otp"} <= _schluessel(e)
    assert any("Gutscheinkarte" in t for t in e["tipps"])


def test_englisches_phishing():
    text = ("Dear customer, your account has been suspended. Please verify your password immediately "
            "at http://secure-bank-login.xyz or your account will be closed.")
    e = S.pruefe(text)
    assert e["stufe"] == "warnung"
    assert "zugangsdaten" in _schluessel(e)


def test_harmlose_nachricht_bleibt_ok():
    text = "Hi Anna, super dass es morgen klappt! Ich bringe den Kuchen mit. Bis dann, Tom"
    e = S.pruefe(text)
    assert e["stufe"] == "ok" and e["punkte"] == 0
    assert e["signale"] == [] and e["links"] == []


def test_normale_firmenmail_kein_fehlalarm():
    # Eine echte, unaufgeregte Nachricht mit Link soll NICHT als Betrug durchgehen.
    text = "Hallo Tom, danke für deine Bestellung. Die Rechnung findest du in deinem Konto auf shop.example.de."
    e = S.pruefe(text)
    assert e["stufe"] == "ok"
    assert any(l["domain"] == "shop.example.de" and l["stufe"] == "gut" for l in e["links"])


# ------------------------------------------------------------------ Links
def test_links_finden_bewertet_adressen():
    links = S.links_finden("Schau auf https://cheap-iphone-deals.top und auf shop.example.de vorbei.")
    nach_domain = {l["domain"]: l for l in links}
    assert nach_domain["cheap-iphone-deals.top"]["stufe"] == "vorsicht"
    assert nach_domain["shop.example.de"]["stufe"] == "gut"


def test_kurz_url_gilt_als_vorsicht():
    links = S.links_finden("Klick mal https://bit.ly/abc123")
    assert links and links[0]["domain"] == "bit.ly"
    assert links[0]["kurz_url"] is True and links[0]["stufe"] == "vorsicht"


def test_ip_adresse_als_link_faellt_auf():
    e = S.pruefe("Logge dich hier ein: http://203.0.113.9/bank")
    assert "ip_link" in _schluessel(e)
    assert e["stufe"] in ("verdaechtig", "warnung")


def test_normaler_text_ohne_echte_tld_ist_kein_link():
    # "z.B." oder Satzpunkte duerfen nicht als Web-Adresse zaehlen.
    assert S.links_finden("Nimm z.B. Mehl und Zucker. Fertig.") == []


# ------------------------------------------------------------------ Werkzeug
def test_werkzeug_registriert():
    assert build_registry(include_computer=False, include_agents=False).get("scam_pruefen") is not None


def test_werkzeug_meldet_warnung_und_domain():
    t = ScamPruefenTool()
    aus = t.run(_ctx(), text="Ihr Konto wurde gesperrt, bestätigen Sie Ihr Passwort unter http://paypal-login.top")
    assert "WARNUNG" in aus and "paypal-login.top" in aus


def test_werkzeug_leere_eingabe():
    assert "angeben" in ScamPruefenTool().run(_ctx(), text="")
