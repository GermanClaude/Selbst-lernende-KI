"""Tests fuer das Rechnungslesen (assistant/rechnung_lesen.py) und das Werkzeug 'rechnung_lesen'.

Grundsatz: NUR lesen - es wird nie etwas gezahlt. Darum prueft ein Test auch, dass die
Zusammenfassung immer den deutlichen Hinweis traegt, dass nichts automatisch bezahlt wird.
"""
from __future__ import annotations

from assistant import rechnung_lesen as R
from assistant.tools import build_registry
from assistant.tools.base import ToolContext
from assistant.tools.rechnung_tool import RechnungLesenTool

# Eine realistische deutsche Rechnung (rein ASCII; Umlaute testen wir separat ueber chr()).
RECHNUNG = (
    "RECHNUNG\n"
    "Stromwerke Musterstadt GmbH\n"
    "Rechnungsnummer: 2027-000042\n"
    "Rechnungsdatum: 03.12.2027\n"
    "Faellig am 17.12.2027\n"
    "\n"
    "Verbrauch Strom .......... 980,00 EUR\n"
    "Grundgebuehr .............  45,50 EUR\n"
    "Gesamtbetrag: 1.234,56 EUR\n"
    "\n"
    "Bitte ueberweisen Sie auf:\n"
    "IBAN: DE89 3704 0044 0532 0130 00\n"
    "BIC: COBADEFFXXX\n"
    "Verwendungszweck: Kundennr 55512 Rechnung 2027-000042\n"
    "Glaeubiger-ID: DE98ZZZ09999999999\n"
)


def _ctx() -> ToolContext:
    # Das Werkzeug benutzt ctx nicht - ein leerer Kontext genuegt.
    return ToolContext(permissions=None)


def test_lesen_zieht_alle_felder():
    d = R.lesen(RECHNUNG)
    assert d["betrag"] == 1234.56
    assert d["waehrung"] == "EUR"
    assert d["faellig_am"] == "17.12.2027"
    assert d["rechnungsdatum"] == "03.12.2027"
    assert d["rechnungsnummer"] == "2027-000042"
    assert d["iban"] == "DE89370400440532013000"
    assert d["bic"] == "COBADEFFXXX"
    assert d["glaeubiger_id"] == "DE98ZZZ09999999999"
    assert d["verwendungszweck"] == "Kundennr 55512 Rechnung 2027-000042"


def test_gesamtbetrag_wird_bevorzugt():
    # Mehrere Betraege; der mit 'Gesamt'-Label (und groesste) gewinnt, nicht der erste.
    d = R.lesen(RECHNUNG)
    assert d["betrag"] == 1234.56


def test_zahlformate():
    assert R.lesen("Summe: 1.234,56 EUR")["betrag"] == 1234.56   # deutsch
    assert R.lesen("Total: USD 1,234.56")["betrag"] == 1234.56   # englisch
    assert R.lesen("Betrag 99,00 EUR")["betrag"] == 99.0
    assert R.lesen("zu zahlen 7.80 EUR")["betrag"] == 7.8


def test_waehrungszeichen_euro():
    # Euro-Zeichen (chr(0x20ac)) wird als EUR erkannt - Quelltext bleibt ASCII.
    text = "Zu zahlen: 2.500,00 " + chr(0x20ac)
    d = R.lesen(text)
    assert d["betrag"] == 2500.0
    assert d["waehrung"] == "EUR"


def test_umlaut_wird_erfasst():
    # 'Faellig' mit echtem Umlaut -> \w im Muster muss ihn mitfangen.
    text = "F" + chr(0xe4) + "llig am 01.02.2028\nBetrag: 10,00 EUR"
    assert R.lesen(text)["faellig_am"] == "01.02.2028"


def test_iban_pruefziffer():
    assert R.iban_gueltig("DE89 3704 0044 0532 0130 00") is True
    assert R.iban_gueltig("DE00 0000 0000 0000 0000 00") is False
    assert R.iban_gueltig("nonsense") is False
    # eine ungueltige IBAN im Text wird nicht als IBAN zurueckgegeben
    assert R.lesen("IBAN: DE00 1234 5678 9012 3456 78")["iban"] is None


def test_leerer_text():
    d = R.lesen("")
    assert d["betrag"] is None
    assert d["iban"] is None


def test_zusammenfassung_warnt_immer_vor_auto_zahlung():
    text = R.zusammenfassung(R.lesen(RECHNUNG))
    assert "1234.56 EUR" in text
    assert "NICHTS automatisch" in text
    assert "bestaetigst du selbst" in text


def test_zusammenfassung_ohne_betrag():
    text = R.zusammenfassung(R.lesen("Hallo Welt, keine Rechnung."))
    assert "Betrag: nicht gefunden" in text
    assert "NICHTS automatisch" in text


def test_werkzeug_mit_text():
    out = RechnungLesenTool().run(_ctx(), text=RECHNUNG)
    assert "1234.56 EUR" in out
    assert "DE89370400440532013000" in out
    assert "NICHTS automatisch" in out


def test_werkzeug_mit_txt_datei(tmp_path):
    p = tmp_path / "rechnung.txt"
    p.write_text(RECHNUNG, encoding="utf-8")
    out = RechnungLesenTool().run(_ctx(), datei=str(p))
    assert "1234.56 EUR" in out


def test_werkzeug_pdf_bittet_um_text():
    # Seit 2.68 liest das Werkzeug Text-PDFs selbst (tests/test_rechnung_pdf.py). Fehlt die Datei, sagt es
    # das ehrlich; ein BILD (Scan/Foto) braucht weiter die Bilderkennung 'sehen'.
    out = RechnungLesenTool().run(_ctx(), datei="irgendwo/rechnung.pdf")
    assert "finde ich nicht" in out
    out = RechnungLesenTool().run(_ctx(), datei="irgendwo/rechnung.jpg")
    assert "Bild" in out and "sehen" in out


def test_werkzeug_ohne_eingabe():
    out = RechnungLesenTool().run(_ctx())
    assert "Kein Rechnungstext" in out


def test_werkzeug_ist_registriert():
    reg = build_registry(include_computer=False, include_agents=False)
    assert "rechnung_lesen" in reg.names()


# -- Bruecke zum Zeitplan: an die Faelligkeit erinnern (nur Notiz - zahlt nichts) ----------------
class _JaPermissions:
    """Fake, das jede Rueckfrage bejaht und zaehlt, wie oft gefragt wurde."""
    def __init__(self):
        self.gefragt = 0

    def require(self, *args, **kwargs):
        self.gefragt += 1
        return True


def test_erinnerung_vorschlag_iso_und_deutsch():
    assert R.erinnerung_vorschlag({"faellig_am": "2026-12-20"})["wann"] == "2026-12-20 09:00"
    assert R.erinnerung_vorschlag({"faellig_am": "20.12.2026"})["wann"] == "2026-12-20 09:00"
    assert R.erinnerung_vorschlag({"faellig_am": "20/12/26"})["wann"] == "2026-12-20 09:00"


def test_erinnerung_vorschlag_tage_vorher_und_uhrzeit():
    v = R.erinnerung_vorschlag({"faellig_am": "2026-12-20"}, tage_vorher=3, uhrzeit="8:30")
    assert v["wann"] == "2026-12-17 08:30"


def test_erinnerung_vorschlag_auftrag_text():
    v = R.erinnerung_vorschlag({"faellig_am": "17.12.2027", "betrag": 1234.56, "waehrung": "EUR",
                                "rechnungsnummer": "2027-000042"})
    assert "17.12.2027" in v["auftrag"]
    assert "1234.56 EUR" in v["auftrag"]
    assert "NICHTS automatisch" in v["auftrag"]
    assert v["faellig_am"] == "17.12.2027"


def test_erinnerung_vorschlag_ohne_oder_unmoegliches_datum_none():
    assert R.erinnerung_vorschlag({"faellig_am": None}) is None
    assert R.erinnerung_vorschlag({}) is None
    assert R.erinnerung_vorschlag({"faellig_am": "31.02.2027"}) is None   # 31. Februar gibt es nicht


def test_werkzeug_erinnern_plant(tmp_path):
    from assistant import zeitplan as Z

    perms = _JaPermissions()
    ctx = ToolContext(permissions=perms, extra={"app_root": tmp_path})
    out = RechnungLesenTool().run(ctx, text=RECHNUNG, erinnern=True, tage_vorher=2)
    assert "Erinnerung geplant" in out
    assert "NICHTS automatisch" in out        # der Lese-Teil ist weiter dabei
    assert perms.gefragt >= 1                  # es wurde nachgefragt (MODERATE)
    eintraege = Z.laden(tmp_path)
    assert len(eintraege) == 1 and "faellig" in eintraege[0]["auftrag"]
    assert eintraege[0]["wann"].startswith("2027-12-15")   # 17.12.2027 minus 2 Tage


def test_werkzeug_erinnern_ohne_datenordner():
    ctx = ToolContext(permissions=_JaPermissions(), extra={})
    out = RechnungLesenTool().run(ctx, text=RECHNUNG, erinnern=True)
    assert "kein Datenordner" in out


def test_werkzeug_erinnern_ohne_faelligkeit(tmp_path):
    ctx = ToolContext(permissions=_JaPermissions(), extra={"app_root": tmp_path})
    out = RechnungLesenTool().run(ctx, text="Nur Text, 10,00 EUR, ohne Datum.", erinnern=True)
    assert "kein Faelligkeitsdatum" in out


def test_werkzeug_erinnern_vergangenheit(tmp_path):
    # Laengst faellig -> zeit_verstehen lehnt die Vergangenheit ab; sauberer Hinweis, kein Absturz.
    ctx = ToolContext(permissions=_JaPermissions(), extra={"app_root": tmp_path})
    out = RechnungLesenTool().run(ctx, text="Faellig am 01.01.2020\nBetrag: 10,00 EUR", erinnern=True)
    assert "Erinnern ging nicht" in out


def test_werkzeug_lesen_weist_auf_erinnern_hin():
    out = RechnungLesenTool().run(_ctx(), text=RECHNUNG)   # erinnern standardmaessig aus
    assert "erinnern" in out.lower()
