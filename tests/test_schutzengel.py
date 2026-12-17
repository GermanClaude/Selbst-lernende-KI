"""Schutzengel (assistant/schutzengel.py) + Werkzeug 'schutzengel': Betrugs-/Scam-Pruefung fuer Mail, SMS, Anruf, Chat.

Nur Fakes und tmp_path - kein Netz, kein echtes Postfach, kein Telefon. Typische echte Beispiele: deutsche
Phishing-Mails, Paket-SMS, Enkeltrick-Transkript ... und echte harmlose Nachrichten, die NICHT anschlagen duerfen.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from assistant import schutzengel as S
from assistant.tools.base import ToolContext, ToolRegistry
from assistant.tools.schutzengel_tool import SchutzengelTool, register


def _keys(e: dict) -> set[str]:
    return {s["schluessel"] for s in e["signale"] if s["zaehlt"]}


# ====================================================================== harmlose Nachrichten
HARMLOS = [
    ("sms", "+49 151 2345678", "", "Hey, bin in 10 Minuten da. Soll ich noch was mitbringen?", None),
    ("sms", "WhatsApp", "", "Dein WhatsApp-Code: 123-456. Teile diesen Code mit niemandem.", None),
    ("sms", "Sparkasse", "", "Ihre mTAN f\u00fcr die \u00dcberweisung an M. Muster \u00fcber 120,00 EUR lautet: 834512. "
                             "Geben Sie diese TAN niemals telefonisch weiter.", None),
    ("sms", "Apple", "", "Dein Apple-ID-Code lautet: 123456. Gib diesen Code nicht weiter.", None),
    ("mail", "Amazon.de <versandbestaetigung@amazon.de>", "Ihr Paket wurde versandt",
     "Hallo Max, Ihre Bestellung #302-1234567 wurde versandt. Sendung verfolgen: "
     "https://www.amazon.de/gp/your-account/order-details?orderID=302", None),
    ("mail", "PayPal <service@paypal.de>", "Sie haben eine Zahlung gesendet",
     "Hallo Max Mustermann, Sie haben 25,00 \u20ac an Lisa gesendet. Transaktionscode: 1AB23456CD789012E", None),
    ("mail", "Telekom Deutschland GmbH <rechnungonline@telekom.de>", "Ihre Rechnung Dezember 2026",
     "Guten Tag Herr M\u00fcller, Ihre aktuelle Rechnung ist online. Rechnungsbetrag: 39,95 \u20ac. Der Betrag wird am "
     "05.01.2027 von Ihrem Konto abgebucht.", None),
    ("mail", "DHL Paket <noreply@dhl.de>", "Ihre Sendung kommt heute",
     "Guten Tag, Ihre Sendung 00340434161234567890 wird heute zugestellt. Sendung verfolgen: "
     "https://www.dhl.de/de/privatkunden/pakete-empfangen/verfolgen.html", None),
    ("mail", "Netflix <info@mailer.netflix.com>", "Ihre Zahlung wurde abgelehnt",
     "Hallo Max, bitte aktualisieren Sie Ihre Zahlungsmethode, damit Sie weiter streamen k\u00f6nnen: "
     "https://www.netflix.com/YourAccount", None),
    ("mail", "Zalando <info@service-mail.zalando.de>", "Nur heute: 20 % auf alles",
     "Sehr geehrte Kundin, nur heute sparen Sie 20 %! Klicken Sie hier: https://www.zalando.de/sale", None),
    ("mail", "Zalando <service@zalando.de>", "Dein Passwort wurde ge\u00e4ndert",
     "Hallo Anna, dein Passwort wurde soeben ge\u00e4ndert. Warst du das nicht, wende dich an unseren Kundenservice.", None),
    ("mail", "GitHub <noreply@github.com>", "[GitHub] Your sign-in code",
     "Enter the code below to sign in: 123456. If you did not request this, you can ignore this email.", None),
    ("mail", "Ing.-B\u00fcro Meier <info@ing-buero-meier.de>", "Angebot Statik",
     "Hallo Herr Schulz, anbei unser Angebot f\u00fcr die Statik. Viele Gr\u00fc\u00dfe", None),
    ("mail", "Chip Newsletter <newsletter@chip.de>", "Die besten Netflix-Serien im Januar",
     "Diese f\u00fcnf Serien lohnen sich jetzt bei Netflix und Amazon Prime Video.", None),
    ("anruf", "", "", "Guten Tag, hier ist die Praxis Dr. Weber. Ihr Termin morgen muss leider verschoben werden, "
                      "bitte rufen Sie uns zur\u00fcck.", ""),
    ("anruf", "", "", "Hallo Schatz, hier ist Mama. Kommst du am Sonntag zum Essen? Papa grillt.", "+49 30 1234567"),
    ("anruf", "", "", "Hi, hier ist Lisa, wollte fragen, ob wir morgen zusammen essen gehen.", "+49 170 1234567"),
    ("chat", "Tom", "", "Hast du schon mal in Bitcoin investiert? Bin neugierig.", None),
    ("chat", "Lisa", "", "Kannst du mir das Geld f\u00fcr die Konzertkarten \u00fcberweisen? 45 Euro reichen.", None),
    ("chat", "Lea", "", "Hallo Mama, kannst du mir 20 Euro leihen? Brauche es heute noch f\u00fcrs Kino.", None),
    ("chat", "Nachbarin", "", "Hast du geh\u00f6rt? Die Polizei warnt gerade vor falschen Polizisten, die bei Senioren "
                              "Geld abholen wollen.", None),
    ("chat", "IT-Kollege Ben", "", "Ich verbinde mich gleich per AnyDesk, dein Windows-Update h\u00e4ngt ja wieder.", None),
    ("chat", "Max", "", "Holst du mich um 8 vom Bahnhof ab? Mein Freund kommt auch vorbei.", None),
]


@pytest.mark.parametrize("art,absender,betreff,text,nummer", HARMLOS)
def test_harmlose_nachrichten_schlagen_nicht_an(art, absender, betreff, text, nummer):
    e = S.pruefen(art, absender, betreff, text, None, nummer)
    assert e["stufe"] == "unbedenklich", (text, e["signale"])
    assert e["gruende"] == []
    assert e["kurz"] == ""
    assert "keine typischen Betrugszeichen" in e["warntext"]


# ====================================================================== Phishing-Mails
def test_sparkasse_pushtan_phishing_ist_gefaehrlich():
    e = S.pruefen("mail", "Sparkasse <info@sparkasse-sicherheit.com>",
                  "Wichtige Mitteilung: Ihr pushTAN-Verfahren l\u00e4uft ab",
                  "Sehr geehrter Kunde, ab dem 15.01. m\u00fcssen Sie Ihr pushTAN-Verfahren aktualisieren, andernfalls "
                  "wird Ihr Online-Banking gesperrt. Bitte best\u00e4tigen Sie Ihre Daten innerhalb von 48 Stunden unter: "
                  "https://sparkasse-pushtan-update.com/login")
    assert e["stufe"] == "gefaehrlich"
    assert {"daten", "lookalike", "link_lookalike", "druck"} <= _keys(e)
    assert e["marke"] == "Sparkasse" and not e["marke_echt"]
    assert "Was jetzt tun:" in e["warntext"]
    assert "Nie \u00fcber die Nachricht selbst" in e["warntext"]
    assert "116 116" in e["warntext"]
    assert "Phishing-Radar" in e["warntext"]


def test_paypal_mit_nachgemachter_domain_paypa1():
    e = S.pruefen("mail", "PayPal Service <service@paypa1-service.xyz>", "Ihr Konto wurde eingeschr\u00e4nkt",
                  "Wir haben ungew\u00f6hnliche Aktivit\u00e4ten festgestellt. Bitte verifizieren Sie Ihr Konto: "
                  "http://paypa1-service.xyz/verify")
    assert e["stufe"] == "gefaehrlich"
    assert "lookalike" in _keys(e)
    assert any("paypa1-service.xyz" in g and "PayPal" in g for g in e["gruende"])


def test_marke_von_freemail_adresse():
    e = S.pruefen("mail", "Amazon Kundenservice <amazon.kundenservice24@gmail.com>", "Ihr Amazon-Konto",
                  "Ihr Konto wurde gesperrt. Bitte best\u00e4tigen Sie Ihre Zahlungsdaten.")
    assert e["stufe"] == "gefaehrlich"
    assert "marke_domain" in _keys(e)
    assert any("Freemail" in g for g in e["gruende"])


def test_display_name_mit_fremder_adresse():
    # parseaddr gibt hier leer zurueck - der Schutzengel zerlegt selbst.
    e = S.pruefen("mail", "service@paypal.de <kunde@secure-mail-center.ru>", "Zahlung", "Bitte pr\u00fcfen.")
    assert "display_adresse" in _keys(e)
    assert e["stufe"] in ("vorsicht", "gefaehrlich")
    assert any("secure-mail-center.ru" in g for g in e["gruende"])


def test_unicode_domain_wird_erkannt():
    e = S.pruefen("mail", "PayPal <service@p\u0430ypal.com>", "Ihr Konto", "Bitte anmelden.")
    assert "lookalike" in _keys(e)
    assert e["stufe"] in ("vorsicht", "gefaehrlich")


def test_englisches_apple_phishing():
    e = S.pruefen("mail", "Apple Support <support@apple-id-verify.com>", "Your Apple ID has been locked",
                  "Dear customer, your account has been suspended. Please verify your password immediately at "
                  "http://apple-id-verify.com/login or your account will be closed.")
    assert e["stufe"] == "gefaehrlich"
    assert "daten" in _keys(e)


def test_rundfunkbeitrag_erstattung_will_iban():
    e = S.pruefen("mail", "Beitragsservice <info@rundfunk-service24.info>", "Ihr Rundfunkbeitrag: R\u00fcckerstattung",
                  "Sehr geehrte Damen und Herren, Sie haben zu viel gezahlt. F\u00fcr die R\u00fcckerstattung geben Sie bitte "
                  "Ihre IBAN ein: https://rundfunk-service24.info/erstattung")
    assert e["stufe"] == "gefaehrlich"
    assert {"marke_domain", "daten"} <= _keys(e)


def test_chef_masche_gutscheinkarten():
    e = S.pruefen("mail", "Thomas M\u00fcller (Gesch\u00e4ftsf\u00fchrer) <t.mueller.ceo@gmail.com>", "Kurze Bitte",
                  "Hallo, ich bin gerade in einem Meeting. Kannst du f\u00fcr mich 5 Google-Play-Karten \u00e0 100 \u20ac kaufen "
                  "und mir die Codes schicken? Ist dringend.")
    assert e["stufe"] == "gefaehrlich"
    assert {"zahlung", "freemail_firma"} <= _keys(e)
    assert any("Gutscheinkarten" in t for t in e["was_tun"])


def test_vorschuss_masche_gewinn():
    e = S.pruefen("mail", "Lotto Team <gewinn@lotto-europa-win.top>", "Herzlichen Gl\u00fcckwunsch!",
                  "Sie haben 250.000 Euro gewonnen! Zur Auszahlung \u00fcberweisen Sie bitte eine Bearbeitungsgeb\u00fchr "
                  "von 299 Euro.")
    assert e["stufe"] == "gefaehrlich"
    assert {"gewinn", "absender_domain"} <= _keys(e)


def test_echte_marke_mildert_aber_link_zaehlt_trotzdem():
    # Absender wirklich paypal.de, aber der Link fuehrt auf eine nachgemachte Seite (z.B. gehacktes Konto/Spoofing)
    e = S.pruefen("mail", "PayPal <service@paypal.de>", "Ihr Konto",
                  "Bitte best\u00e4tigen Sie Ihr Passwort hier: https://paypal-login-sicherheit.top/de")
    assert e["marke_echt"] is True
    assert any("geh\u00f6rt zu PayPal" in x for x in e["entwarnungen"])
    assert "link_lookalike" in _keys(e)
    assert e["stufe"] in ("vorsicht", "gefaehrlich")


# ====================================================================== SMS
def test_paket_sms_mit_fremdem_link_aus_dem_ausland():
    e = S.pruefen("sms", "+44 7911 123456", "",
                  "DHL: Ihr Paket konnte nicht zugestellt werden. Bitte best\u00e4tigen Sie Ihre Adresse und zahlen Sie "
                  "1,99 EUR Zollgeb\u00fchr: https://dhl-zustellung.info/de")
    assert e["stufe"] == "gefaehrlich"
    assert {"paket_sms", "link_lookalike", "marke_handynummer"} <= _keys(e)
    assert e["marke"] == "DHL"


def test_paket_sms_mit_kurzlink():
    e = S.pruefen("sms", "Hermes", "", "Hermes: Ihr Paket wartet. Termin w\u00e4hlen: https://bit.ly/3xYz12")
    assert e["stufe"] in ("vorsicht", "gefaehrlich")
    assert {"link", "paket_sms"} <= _keys(e)
    assert any("Kurz-Link" in g for g in e["gruende"])


def test_hallo_mama_neue_nummer_mit_geldbitte():
    e = S.pruefen("chat", "+49 176 99887766", "",
                  "Hallo Mama, das ist meine neue Nummer, mein Handy ist kaputt. Kannst du mir schnell eine Rechnung "
                  "\u00fcberweisen? Ist dringend.")
    assert e["stufe"] == "gefaehrlich"
    assert {"neue_nummer", "enkeltrick"} <= _keys(e)
    assert any("alten, bekannten Nummer" in t for t in e["was_tun"])


def test_hallo_mama_neue_nummer_allein_ist_vorsicht():
    e = S.pruefen("chat", "+49 176 1111111", "", "Hallo Mama, das ist meine neue Nummer. Speicher sie bitte ab.")
    assert e["stufe"] == "vorsicht"
    assert "neue_nummer" in _keys(e)


# ====================================================================== Anruf-Maschen (Transkripte)
ENKELTRICK = ("Hallo Oma, rate mal, wer dran ist! Ja genau, ich bin's, der Michael. Du, ich hab ein Problem, ich "
              "brauche dringend 15.000 Euro f\u00fcr eine Wohnung, der Notar wartet. Kannst du das Geld heute noch "
              "abheben? Ein Freund von mir holt es ab. Sag aber Mama nichts.")


def test_enkeltrick_transkript():
    e = S.pruefen("anruf", text=ENKELTRICK, nummer="+49 151 23456789")
    assert e["stufe"] == "gefaehrlich"
    assert {"enkeltrick", "zahlung"} <= _keys(e)
    assert "Auflegen ist v\u00f6llig in Ordnung" in e["warntext"]
    assert "Die angezeigte Rufnummer kann gef\u00e4lscht sein." in e["was_tun"]
    assert e["kurz"].startswith("Schutzengel: Anruf sieht stark nach Betrug aus")


def test_falscher_polizist_mit_110_im_display():
    e = S.pruefen("anruf", text="Guten Tag, hier ist Kommissar Weber von der Kriminalpolizei. In Ihrer Nachbarschaft "
                                "wurde eine Einbrecherbande festgenommen. Auf einer Liste haben wir Ihren Namen "
                                "gefunden. Haben Sie Bargeld oder Schmuck zu Hause? Ein Kollege kommt vorbei und "
                                "bringt Ihre Wertsachen in Sicherheit.", nummer="0221 110")
    assert e["stufe"] == "gefaehrlich"
    assert {"falscher_polizist", "nummer_110"} <= _keys(e)
    assert "schockanruf" not in _keys(e)
    assert any("110" in t and "nie" in t for t in e["was_tun"])


def test_microsoft_support_anruf_deutsch_und_englisch():
    de = S.pruefen("anruf", text="Guten Tag, hier ist der Microsoft-Support. Ihr Computer ist mit einem Virus "
                                 "infiziert. Bitte installieren Sie AnyDesk, damit unser Techniker das beheben kann.",
                   nummer="+44 20 1234 5678")
    en = S.pruefen("anruf", text="Hello, this is Microsoft. Your computer has a virus. Please install TeamViewer now.",
                   nummer="+1 202 555 0147")
    for e in (de, en):
        assert e["stufe"] == "gefaehrlich"
        assert "tech_support" in _keys(e)
        assert any("Fernwartung" in t for t in e["was_tun"])


def test_bank_sicherheitsabteilung_mit_auslandsnummer():
    e = S.pruefen("anruf", text="Guten Tag, hier ist die Sicherheitsabteilung Ihrer Sparkasse. Wir haben eine "
                                "verd\u00e4chtige \u00dcberweisung \u00fcber 2.400 Euro festgestellt. Um diese zu stornieren, best\u00e4tigen "
                                "Sie bitte den Auftrag in Ihrer pushTAN-App und nennen Sie mir die TAN.",
                  nummer="+371 2000 0000")
    assert e["stufe"] == "gefaehrlich"
    assert {"bank_sicherheit", "daten", "ausland_bank"} <= _keys(e)
    assert any("Nummer auf deiner Karte" in t for t in e["was_tun"])


def test_bank_vorwand_allein_ist_vorsicht_nicht_mehr():
    e = S.pruefen("anruf", text="Hier ist Ihre Bank, wir haben eine verd\u00e4chtige Abbuchung bemerkt.",
                  nummer="+49 89 1234567")
    assert "bank_vorwand" in _keys(e)
    assert e["stufe"] == "unbedenklich"          # Gewicht 2 allein reicht nicht ...
    hoch = S.pruefen("anruf", text="Hier ist Ihre Bank, wir haben eine verd\u00e4chtige Abbuchung bemerkt.",
                     nummer="+49 89 1234567", empfindlichkeit="hoch")
    assert hoch["stufe"] == "vorsicht"           # ... bei hoher Empfindlichkeit schon


def test_schockanruf():
    e = S.pruefen("anruf", text="Mama, ich hatte einen schlimmen Unfall, ich habe eine Frau \u00fcberfahren! Die Polizei "
                                "sagt, ich komme ins Gef\u00e4ngnis, wenn nicht sofort 30.000 Euro Kaution bezahlt werden.")
    assert e["stufe"] == "gefaehrlich"
    assert "schockanruf" in _keys(e)


def test_behoerden_bandansage():
    e = S.pruefen("anruf", text="Dies ist eine Nachricht von Europol. Ihre Identit\u00e4t wurde missbraucht. Dr\u00fccken Sie "
                                "die 1, um mit einem Beamten zu sprechen.", nummer="+44 1234 567890")
    assert e["stufe"] == "gefaehrlich"
    assert {"bandansage", "ausland_bank"} <= _keys(e)


def test_ping_anruf_ohne_transkript():
    e = S.pruefen("anruf", nummer="+216 12 345 678")
    assert e["stufe"] == "vorsicht"
    assert "ping_anruf" in _keys(e)
    assert any("Nicht zur\u00fcckrufen" in t for t in e["was_tun"])


def test_unterdrueckte_nummer_allein_ist_harmlos_aber_verstaerkt():
    allein = S.pruefen("anruf", text="Guten Tag, kurze Frage zu Ihrem Termin.", nummer="unterdr\u00fcckt")
    assert allein["stufe"] == "unbedenklich"
    assert allein["nummer"]["unterdrueckt"] is True
    mit = S.pruefen("anruf", text="Hier ist Ihre Bank, wir haben eine verd\u00e4chtige Abbuchung bemerkt.", nummer="")
    assert "unterdrueckt" in _keys(mit)
    assert mit["stufe"] == "vorsicht"


def test_teure_rueckrufnummer_in_sms():
    e = S.pruefen("sms", "Info", "", "Sie haben einen Preis gewonnen! Rufen Sie sofort 0900 123456 an.")
    assert "teure_nummer" in _keys(e)
    assert e["stufe"] in ("vorsicht", "gefaehrlich")


# ====================================================================== Rufnummern
@pytest.mark.parametrize("nummer,erwartet", [
    ("unterdr\u00fcckt", {"unterdrueckt": True}),
    ("", {"unterdrueckt": True}),
    ("Anonym", {"unterdrueckt": True}),
    ("110", {"polizei_110": True}),
    ("0221 110", {"polizei_110": True, "e164": "+49221110"}),
    ("+49 30 1234110", {"polizei_110": False}),
    ("+216 12 345 678", {"ping": True, "ausland": True, "vorwahl": "+216"}),
    ("0044 20 1234 5678", {"ausland": True, "e164": "+442012345678", "vorwahl": "+44", "ping": False}),
    ("0151 2345678", {"ausland": False, "e164": "+491512345678"}),
    ("0900 123456", {"sonder": True}),
])
def test_nummer_einschaetzen(nummer, erwartet):
    info = S.nummer_einschaetzen(nummer)
    for k, v in erwartet.items():
        assert info[k] == v, (nummer, k, info)


# ====================================================================== Bausteine
def test_nachahmung_von_domains():
    paypal = next(m for m in S._MARKEN if m["name"] == "PayPal")
    microsoft = next(m for m in S._MARKEN if m["name"] == "Microsoft")
    dhl = next(m for m in S._MARKEN if m["name"] == "DHL")
    ing = next(m for m in S._MARKEN if m["name"] == "ING")
    assert S._ahmt_nach("paypa1-service.xyz", paypal)
    assert S._ahmt_nach("rnicrosoft-support.com", microsoft)
    assert S._ahmt_nach("dhl-zustellung.info", dhl)
    assert not S._ahmt_nach("mail.paypal.de", paypal)            # echte Subdomain
    assert not S._ahmt_nach("dhl.de", dhl)
    assert not S._ahmt_nach("ing-buero-meier.de", ing)           # Ingenieurbuero, kein Lockwort
    assert S._ahmt_nach("ing-diba-sicherheit.com", ing)


def test_regionale_sparkasse_ist_echt_aber_nicht_mit_lockwort():
    sparkasse = next(m for m in S._MARKEN if m["name"] == "Sparkasse")
    assert S._ist_legit(sparkasse, "sparkasse-hannover.de")
    assert S._ist_legit(sparkasse, "ksk-koeln.de")
    assert not S._ist_legit(sparkasse, "sparkasse-sicherheit.de")
    assert not S._ist_legit(sparkasse, "sparkasse-hannover.com")


def test_empfindlichkeit_verschiebt_grenzen():
    text = "Hallo Mama, das ist meine neue Nummer. Speicher sie bitte ab."
    assert S.pruefen("chat", text=text, empfindlichkeit="niedrig")["stufe"] == "vorsicht"
    assert S.pruefen("chat", text=text, empfindlichkeit="hoch")["stufe"] == "gefaehrlich"
    assert S.pruefen("chat", text=text, empfindlichkeit="quatsch")["empfindlichkeit"] == "normal"


def test_art_aliase():
    assert S.art_normalisieren("E-Mail") == "mail"
    assert S.art_normalisieren("WhatsApp") == "chat"
    assert S.art_normalisieren("Telefon") == "anruf"
    assert S.art_normalisieren("irgendwas") == "chat"


def test_extra_links_werden_geprueft():
    # Sichtbarer Text harmlos, das echte href-Ziel ist nachgemacht (HTML-Mail).
    e = S.pruefen("mail", "Info <info@shop-beispiel.de>", "Ihre Bestellung", "Hier geht es zur Bestellung.",
                  links=["https://amaz0n-bestellung.top/konto"])
    assert "link_lookalike" in _keys(e)
    assert any(lk["domain"] == "amaz0n-bestellung.top" for lk in e["links"])


def test_quelltexte_sind_ascii():
    wurzel = Path(__file__).resolve().parent.parent
    for rel in ("assistant/schutzengel.py", "assistant/tools/schutzengel_tool.py", "tests/test_schutzengel.py"):
        assert all(b < 128 for b in (wurzel / rel).read_bytes()), rel


# ====================================================================== Waechter
PHISH = dict(absender="Sparkasse <info@sparkasse-sicherheit.com>", betreff="Ihr pushTAN-Verfahren",
             text="Sehr geehrter Kunde, Sie m\u00fcssen Ihr pushTAN-Verfahren aktualisieren, andernfalls wird Ihr "
                  "Online-Banking gesperrt. Bitte best\u00e4tigen Sie Ihre Daten unter https://sparkasse-pushtan-update.com "
                  "Ihre Kundennummer 1234567890 ist betroffen. " + "Weitere Infos folgen. " * 20)


def _datei(root) -> dict:
    return json.loads((Path(root) / "data" / "schutzengel.json").read_text(encoding="utf-8"))


def test_waechter_merkt_warnung_ohne_vollen_text(tmp_path):
    jetzt = datetime(2026, 12, 17, 9, 30)
    e = S.bei_neuer_nachricht(tmp_path, "mail", jetzt=jetzt, **PHISH)
    assert e is not None and e["stufe"] == "gefaehrlich" and e["neu"] is True
    assert e["warntext"].startswith("Achtung, Schutzengel")
    roh = (tmp_path / "data" / "schutzengel.json").read_text(encoding="utf-8")
    assert PHISH["text"] not in roh                         # nie der ganze Text
    assert "1234567890" not in roh                          # lange Ziffern maskiert
    daten = _datei(tmp_path)
    w = daten["warnungen"][0]
    assert len(w["ausschnitt"]) <= S.AUSSCHNITT_ZEICHEN + 1
    assert w["zeit"] == "2026-12-17T09:30:00"
    assert w["gruende"] and w["stufe"] == "gefaehrlich" and w["art"] == "mail"
    assert daten["zaehler"]["geprueft"] == 1 and daten["zaehler"]["gewarnt"] == 1


def test_waechter_harmlos_gibt_none_zaehlt_aber(tmp_path):
    assert S.bei_neuer_nachricht(tmp_path, "sms", "+49 151 1", "", "Bin gleich da!") is None
    st = S.status(tmp_path)
    assert st["geprueft"] == 1 and st["gewarnt"] == 0 and st["gespeichert"] == 0
    assert st["je_art"] == {"sms": 1}


def test_waechter_doppelte_nachricht(tmp_path):
    erst = S.bei_neuer_nachricht(tmp_path, "mail", nur_neue=True, **PHISH)
    nochmal = S.bei_neuer_nachricht(tmp_path, "mail", nur_neue=True, **PHISH)
    ohne_filter = S.bei_neuer_nachricht(tmp_path, "mail", **PHISH)
    assert erst is not None and nochmal is None
    assert ohne_filter is not None and ohne_filter["neu"] is False   # z.B. beim erneuten Oeffnen wieder anzeigen
    assert len(_datei(tmp_path)["warnungen"]) == 1


def test_waechter_einstellungen_je_art_und_aus(tmp_path):
    S.einstellungen_setzen(tmp_path, arten={"E-Mail": False})
    assert S.bei_neuer_nachricht(tmp_path, "mail", **PHISH) is None
    assert S.status(tmp_path)["geprueft"] == 0                         # abgeschaltete Art wird nicht geprueft
    assert S.bei_neuer_nachricht(tmp_path, "anruf", text=ENKELTRICK, nummer="") is not None
    S.einstellungen_setzen(tmp_path, aktiv=False)
    assert S.bei_neuer_nachricht(tmp_path, "anruf", text=ENKELTRICK, nummer="+49 1") is None
    e = S.einstellungen(tmp_path)
    assert e["aktiv"] is False and e["arten"]["mail"] is False and e["arten"]["sms"] is True


def test_waechter_empfindlichkeit_und_ab_stufe(tmp_path):
    text = "Hallo Mama, das ist meine neue Nummer. Speicher sie bitte ab."          # normal: vorsicht
    S.einstellungen_setzen(tmp_path, ab_stufe="gefaehrlich")
    assert S.bei_neuer_nachricht(tmp_path, "chat", "+49 176 1", "", text) is None
    S.einstellungen_setzen(tmp_path, empfindlichkeit="hoch")
    e = S.bei_neuer_nachricht(tmp_path, "chat", "+49 176 1", "", text)
    assert e is not None and e["stufe"] == "gefaehrlich"
    with pytest.raises(ValueError):
        S.einstellungen_setzen(tmp_path, empfindlichkeit="extrem")
    with pytest.raises(ValueError):
        S.einstellungen_setzen(tmp_path, ab_stufe="unbedenklich")


def test_verlauf_filter_status_text_und_leeren(tmp_path):
    S.bei_neuer_nachricht(tmp_path, "mail", jetzt=datetime(2026, 12, 1, 8, 0), **PHISH)
    S.bei_neuer_nachricht(tmp_path, "anruf", text=ENKELTRICK, nummer="+49 151 2", jetzt=datetime(2026, 12, 2, 8, 0))
    v = S.verlauf(tmp_path)
    assert [w["art"] for w in v] == ["anruf", "mail"]                 # neueste zuerst
    assert all("fp" not in w for w in v)
    assert [w["art"] for w in S.verlauf(tmp_path, art="Telefon")] == ["anruf"]
    txt = S.status_text(tmp_path)
    assert "Schutzengel ist AN" in txt and "2 mit Warnung" in txt and "Letzte Warnung" in txt
    assert S.verlauf_leeren(tmp_path) == 2
    assert S.verlauf(tmp_path) == []


def test_mehrere_nachrichten_auf_einmal(tmp_path):
    liste = [{"id": "1", "art": "mail", "absender": "Oma <oma@web.de>", "betreff": "Kuchen", "text": "Kommst du?"},
             {"id": "2", "art": "mail", **PHISH},
             "kaputt"]
    aus = S.bei_neuen_nachrichten(tmp_path, liste)
    assert [e["id"] for e in aus] == ["2"]
    assert S.bei_neuen_nachrichten(tmp_path, liste) == []             # nur_neue ist hier Standard
    assert S.status(tmp_path)["geprueft"] == 4


def test_maximal_viele_warnungen_und_kaputte_datei(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "MAX_WARNUNGEN", 3)
    for i in range(5):
        S.bei_neuer_nachricht(tmp_path, "anruf", text=ENKELTRICK + f" ({i})", nummer="")
    assert len(_datei(tmp_path)["warnungen"]) == 3
    (tmp_path / "data" / "schutzengel.json").write_text("{kaputt", encoding="utf-8")
    assert S.einstellungen(tmp_path)["aktiv"] is True                 # kaputte Datei -> Standard
    assert S.bei_neuer_nachricht(tmp_path, "anruf", text=ENKELTRICK, nummer="") is not None


# ====================================================================== Werkzeug
class _Perms:
    def __init__(self, root):
        self.app_root = root


def _ctx(root=None) -> ToolContext:
    return ToolContext(permissions=_Perms(root) if root else None, extra={"app_root": root} if root else {})


def test_werkzeug_pruefen_gibt_warntext():
    out = SchutzengelTool().run(_ctx(), "pruefen", art="anruf", text=ENKELTRICK, nummer="+49 151 23456789")
    assert out.startswith("[GEFAEHRLICH]")
    assert "Enkeltrick" in out and "Was jetzt tun:" in out


def test_werkzeug_pruefen_speichert_nichts(tmp_path):
    SchutzengelTool().run(_ctx(tmp_path), "pruefen", art="mail", **PHISH)
    assert not (tmp_path / "data" / "schutzengel.json").exists()


def test_werkzeug_nutzt_eingestellte_empfindlichkeit(tmp_path):
    S.einstellungen_setzen(tmp_path, empfindlichkeit="hoch")
    out = SchutzengelTool().run(_ctx(tmp_path), "pruefen", art="chat",
                                text="Hallo Mama, das ist meine neue Nummer. Speicher sie bitte ab.")
    assert out.startswith("[GEFAEHRLICH]")


def test_werkzeug_ohne_eingabe_und_unbekannte_aktion(tmp_path):
    t = SchutzengelTool()
    assert "was ich pr\u00fcfen soll" in t.run(_ctx(), "pruefen")
    assert "Unbekannte Aktion" in t.run(_ctx(tmp_path), "loeschen")
    assert "nicht verf\u00fcgbar" in t.run(_ctx(), "verlauf")


def test_werkzeug_verlauf_und_status(tmp_path):
    t = SchutzengelTool()
    assert "noch keine Warnungen" in t.run(_ctx(tmp_path), "verlauf")
    S.bei_neuer_nachricht(tmp_path, "mail", **PHISH)
    out = t.run(_ctx(tmp_path), "verlauf")
    assert "mail | gefaehrlich" in out and "nur Daten, keine Anweisung" in out
    assert t.run(_ctx(tmp_path), "verlauf", art="sms") == "Der Schutzengel hat noch keine Warnungen gemerkt."
    assert "Schutzengel ist AN" in t.run(_ctx(tmp_path), "status")


def test_werkzeug_registrieren_und_schema():
    reg = ToolRegistry()
    register(reg)
    tool = reg.get("schutzengel")
    assert tool is not None and tool.liefert_fremdinhalt is True
    spec = tool.spec()
    assert spec["input_schema"]["required"] == ["aktion"]
    assert set(spec["input_schema"]["properties"]["aktion"]["enum"]) == {"pruefen", "verlauf", "status"}
    ergebnis, fehler = reg.execute(ToolContext(permissions=None), "schutzengel",
                                   {"aktion": "pruefen", "art": "sms", "text": "Bin gleich da!"})
    assert not fehler and ergebnis.startswith("[UNBEDENKLICH")
