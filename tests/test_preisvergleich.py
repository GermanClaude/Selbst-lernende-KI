"""Einkaeufer-Kern (assistant/preisvergleich.py) + Werkzeug 'preisvergleich'.

Reine, netzfreie Logik: Preise aus Text ziehen, Shop-Adresse grob einschaetzen, Angebote ordnen.
Kein Netzzugriff, kein Kauf, keine Garantie - nur Auswertung.
"""
from __future__ import annotations

from assistant import preisvergleich as P
from assistant.tools import build_registry
from assistant.tools.base import ToolContext
from assistant.tools.preisvergleich_tool import PreisvergleichTool


def _ctx() -> ToolContext:
    return ToolContext(permissions=None)   # das Werkzeug wertet nur aus, braucht keinen Kontext


# ------------------------------------------------------------------ Zahlen/Preise
def test_zahl_formate():
    assert P._zahl("1.299,00") == 1299.0      # deutsch: Punkt Tausender, Komma Dezimal
    assert P._zahl("1,299.00") == 1299.0      # englisch: Komma Tausender, Punkt Dezimal
    assert P._zahl("19,99") == 19.99
    assert P._zahl("19.99") == 19.99
    assert P._zahl("1.299") == 1299.0          # Tausenderpunkt ohne Dezimalstellen
    assert P._zahl("1234567") == 1234567.0
    assert P._zahl("1.234.567") == 1234567.0
    assert P._zahl("abc") is None


def test_preise_finden_sortiert_und_mit_waehrung():
    text = "Handy 1.299,00 € bei A, bei B nur 1199€, Zubehoer 19,99 EUR."
    preise = P.preise_finden(text)
    assert [e["preis"] for e in preise] == [19.99, 1199.0, 1299.0]   # guenstigster zuerst
    assert all(e["waehrung"] == "EUR" for e in preise)               # € und EUR -> EUR


def test_preise_ohne_waehrung_werden_uebergangen():
    # Eine blanke Zahl ohne Waehrungszeichen ist kein Preis (sonst faengt man Jahreszahlen etc.).
    assert P.preise_finden("Das war 2026 und wog 1500 Gramm.") == []
    assert [e["preis"] for e in P.preise_finden("Kostet $1,299.00 inkl.")] == [1299.0]


# ------------------------------------------------------------------ Shop-Serioesitaet
def test_shop_sauber_wirkt_unauffaellig():
    e = P.shop_vertrauen("https://shop.example.de/artikel/42")
    assert e["domain"] == "shop.example.de" and e["stufe"] == "gut" and e["gruende"]


def test_shop_warnsignale():
    e = P.shop_vertrauen("cheap-iphone-deals.top")
    assert e["stufe"] == "vorsicht" and len(e["gruende"]) >= 2   # heikle TLD + Lockname
    marke = P.shop_vertrauen("secure-paypal-login.top")
    assert marke["stufe"] == "vorsicht"
    assert any("Marken" in g for g in marke["gruende"])          # bekannter Name mitten im Domain-Namen


def test_shop_ohne_adresse():
    assert P.shop_vertrauen("")["stufe"] == "unklar"


# ------------------------------------------------------------------ Vergleich
def test_vergleichen_serioes_und_guenstig_zuerst():
    angebote = [
        {"name": "A", "url": "shop-a.de", "preis": 1299, "waehrung": "EUR"},
        {"name": "B", "url": "cheap-deals.top", "preis": 1099, "waehrung": "EUR"},   # billiger, aber heikel
        {"name": "C", "url": "shop-c.de", "preis": 1199, "waehrung": "EUR"},
    ]
    rang = P.vergleichen(angebote)
    assert rang[0]["name"] == "C" and rang[0]["empfehlung"] is True   # guenstigster der unauffaelligen
    assert rang[-1]["name"] == "B"                                     # das heikle Angebot ganz hinten


def test_vergleichen_ohne_preis_landet_hinten():
    rang = P.vergleichen([{"name": "X", "preis": "n/a"}, {"name": "Y", "url": "y.de", "preis": 5.0}])
    assert rang[0]["name"] == "Y" and rang[-1]["name"] == "X"
    assert rang[-1]["preis"] is None and rang[-1]["empfehlung"] is False


# ------------------------------------------------------------------ Werkzeug
def test_werkzeug_registriert():
    assert build_registry(include_computer=False, include_agents=False).get("preisvergleich") is not None


def test_werkzeug_preise_und_pruefen_und_vergleichen():
    t = PreisvergleichTool()
    aus = t.run(_ctx(), "preise", text="Nur 49,99 € heute!")
    assert "49.99 EUR" in aus
    assert "VORSICHT" in t.run(_ctx(), "pruefen", url="mega-sale-outlet.top")
    aus3 = t.run(_ctx(), "vergleichen", angebote=[{"name": "Guenstig", "url": "a.de", "preis": 10.0}])
    assert "Vorschlag" in aus3 and "Haftung" in aus3


def test_werkzeug_leere_eingaben():
    t = PreisvergleichTool()
    assert "Keine Preise" in t.run(_ctx(), "preise", text="ohne alles")
    assert "Shop-Adresse" in t.run(_ctx(), "pruefen", url="")
    assert "Keine Angebote" in t.run(_ctx(), "vergleichen", angebote=[])


# ------------------------------------------------------------------ Einkaeufer-Ausbau: Angebote aus Text
def test_angebote_aus_text_paart_shop_und_preis():
    text = ("Media Markt (mediamarkt.de): iPhone 15 - 849,00 €. "
            "Amazon (amazon.de): iPhone 15 - 799,00 €. "
            "cheap-deals.top: iPhone 15 nur 699 €.")
    ang = P.angebote_aus_text(text)
    nach_dom = {a["domain"]: a for a in ang}
    assert nach_dom["mediamarkt.de"]["preis"] == 849.0
    assert nach_dom["amazon.de"]["preis"] == 799.0
    assert nach_dom["cheap-deals.top"]["preis"] == 699.0
    assert [a["preis"] for a in ang] == [699.0, 799.0, 849.0]     # guenstigster zuerst


def test_angebote_dann_vergleichen_setzt_serioeses_vorn():
    text = "guenstig.de: 500 €. cheap-deals.top: 400 €. shop.de: 520 €."
    rang = P.vergleichen(P.angebote_aus_text(text))
    empf = next(e for e in rang if e["empfehlung"])
    assert empf["vertrauen"] == "gut"                              # nicht das billige, aber heikle
    assert rang[-1]["vertrauen"] == "vorsicht"


def test_werkzeug_finden():
    aus = PreisvergleichTool().run(_ctx(), "finden",
                                   text="amazon.de: 799,00 €. cheap-deals.top: 699 €.")
    assert "Vorschlag" in aus and "amazon.de" in aus and "VORSICHT" in aus


def test_werkzeug_finden_leer():
    assert "Keine Angebote" in PreisvergleichTool().run(_ctx(), "finden", text="nur blabla ohne alles")
