"""Abo-Ueberblick + Abo-Beratung (assistant/abos.py) und Werkzeug 'abos'.

Nur Fakes und tmp_path: keine echte Registry, kein Postfach, kein Netz. Das Datum wird fest gesetzt.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from assistant import abos as A
from assistant.permissions import PermissionError_
from assistant.tools import abos_tool
from assistant.tools.abos_tool import AbosTool, register
from assistant.tools.base import ToolContext, ToolRegistry

HEUTE = date(2026, 12, 17)


@pytest.fixture(autouse=True)
def _festes_datum(monkeypatch):
    monkeypatch.setattr(A, "_heute", lambda: HEUTE)


# ====================================================================== Werte lesen
@pytest.mark.parametrize("roh,erwartet", [
    ("monat", "monat"), ("monatlich", "monat"), ("Monthly", "monat"), ("pro Monat", "monat"),
    ("j\u00e4hrlich", "jahr"), ("Jahr", "jahr"), ("yearly", "jahr"), ("p.a.", "jahr"),
    ("w\u00f6chentlich", "woche"), ("week", "woche"), ("quartal", None), ("", None),
])
def test_intervall_normalisieren(roh, erwartet):
    assert A.intervall_normalisieren(roh) == erwartet


@pytest.mark.parametrize("roh,erwartet", [
    (12.99, 12.99), ("12,99", 12.99), ("12,99 \u20ac", 12.99), ("1.299,00", 1299.0), ("1,299.00", 1299.0),
    ("9.99$", 9.99), ("EUR 7", 7.0), ("1.000", 1000.0), ("abc", None), (-5, None), (None, None), (True, None),
])
def test_preis_lesen(roh, erwartet):
    assert A.preis_lesen(roh) == erwartet


@pytest.mark.parametrize("roh,erwartet", [
    ("2027-01-15", date(2027, 1, 15)), ("15.01.2027", date(2027, 1, 15)), ("15.01.27", date(2027, 1, 15)),
    ("15. Januar 2027", date(2027, 1, 15)), ("2. M\u00e4rz 2027", date(2027, 3, 2)),
    ("January 15, 2027", date(2027, 1, 15)), ("15 January 2027", date(2027, 1, 15)),
    ("20.12.", date(2026, 12, 20)), ("10.12.", date(2027, 12, 10)),     # ohne Jahr: naechstes Vorkommen
    ("31.02.2027", None), ("irgendwann", None),
])
def test_datum_lesen(roh, erwartet):
    assert A.datum_lesen(roh, HEUTE) == erwartet


def test_geld_format():
    assert A.geld(1299.5) == "1.299,50 \u20ac"
    assert A.geld(9.99, "USD") == "9,99 USD"
    assert A.geld(None) == "?"


# ====================================================================== Verwalten
def test_hinzufuegen_liste_und_datei(tmp_path):
    r = A.hinzufuegen(tmp_path, "Netflix", preis="13,99", intervall="monatlich", naechste_verlaengerung="05.01.2027")
    assert r["ok"] and r["neu"]
    abo = r["abo"]
    assert abo["id"] == "netflix" and abo["preis"] == 13.99 and abo["intervall"] == "monat"
    assert abo["naechste_verlaengerung"] == "2027-01-05" and abo["kategorie"] == "video"
    assert abo["quelle"] == "manuell" and abo["angelegt"] == "2026-12-17"
    daten = json.loads((tmp_path / "data" / "abos.json").read_text(encoding="utf-8"))
    assert [a["name"] for a in daten["abos"]] == ["Netflix"]
    assert [a["name"] for a in A.liste(tmp_path)] == ["Netflix"]


def test_gleicher_name_aktualisiert_nur_angegebene_felder(tmp_path):
    A.hinzufuegen(tmp_path, "Microsoft 365", preis=99, intervall="jahr", kuendigungsfrist_tage=14, notiz="Familie")
    r = A.hinzufuegen(tmp_path, "microsoft 365", preis="129,00")
    assert r["ok"] and r["neu"] is False
    abo = r["abo"]
    assert abo["preis"] == 129.0 and abo["intervall"] == "jahr"          # Intervall bleibt
    assert abo["kuendigungsfrist_tage"] == 14 and abo["notiz"] == "Familie"
    assert len(A.liste(tmp_path)) == 1


def test_ids_bleiben_eindeutig(tmp_path):
    A.hinzufuegen(tmp_path, "Netflix")
    r = A.hinzufuegen(tmp_path, "Netflix!")
    assert r["abo"]["id"] == "netflix-2"


@pytest.mark.parametrize("kw,fehler", [
    ({"name": ""}, "Namen"),
    ({"name": "X", "intervall": "quartal"}, "Intervall"),
    ({"name": "X", "preis": "gratis"}, "Preis"),
    ({"name": "X", "beginn": "bald"}, "Beginn"),
    ({"name": "X", "naechste_verlaengerung": "nie"}, "Verl\u00e4ngerungs"),
    ({"name": "X", "kuendigungsfrist_tage": "viele"}, "K\u00fcndigungsfrist"),
])
def test_hinzufuegen_prueft_eingaben(tmp_path, kw, fehler):
    r = A.hinzufuegen(tmp_path, **kw)
    assert r["ok"] is False and fehler in r["error"]
    assert A.liste(tmp_path) == []


def test_entfernen_per_name_oder_id(tmp_path):
    A.hinzufuegen(tmp_path, "Spotify Premium")
    A.hinzufuegen(tmp_path, "DAZN")
    assert A.entfernen(tmp_path, "spotify-premium") is True
    assert A.entfernen(tmp_path, "dazn") is True
    assert A.entfernen(tmp_path, "gibt es nicht") is False
    assert A.liste(tmp_path) == []


def test_kaputte_datei_ist_leere_liste(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "abos.json").write_text("{kaputt", encoding="utf-8")
    assert A.liste(tmp_path) == []
    assert A.hinzufuegen(tmp_path, "Netflix")["ok"]


# ====================================================================== Rechnen
def test_preise_umrechnen_und_summen():
    abos = [{"name": "A", "preis": 12.0, "intervall": "monat", "waehrung": "EUR"},
            {"name": "B", "preis": 120.0, "intervall": "jahr", "waehrung": "EUR"},
            {"name": "C", "preis": 3.0, "intervall": "woche", "waehrung": "EUR"},
            {"name": "D", "preis": 20.0, "intervall": "monat", "waehrung": "USD"},
            {"name": "E", "preis": None, "intervall": "monat"}]
    assert A.monatspreis(abos[1]) == 10.0 and A.jahrespreis(abos[2]) == 156.0 and A.monatspreis(abos[2]) == 13.0
    su = A.summen(abos)
    assert su["je_waehrung"]["EUR"] == {"monat": 35.0, "jahr": 420.0, "anzahl": 3}
    assert su["je_waehrung"]["USD"]["jahr"] == 240.0
    assert su["anzahl"] == 5 and su["ohne_preis"] == 1


def test_naechster_termin_rollt_vom_ursprung_weiter():
    monatlich = {"naechste_verlaengerung": "2026-01-31", "intervall": "monat"}
    assert A.naechster_termin(monatlich, date(2026, 2, 1)) == date(2026, 2, 28)
    assert A.naechster_termin(monatlich, date(2026, 3, 1)) == date(2026, 3, 31)   # kein Wandern auf den 28.
    jaehrlich = {"beginn": "2024-03-10", "intervall": "jahr"}
    assert A.naechster_termin(jaehrlich, HEUTE) == date(2027, 3, 10)
    woechentlich = {"beginn": "2026-12-10", "intervall": "woche"}
    assert A.naechster_termin(woechentlich, HEUTE) == date(2026, 12, 17)          # heute zaehlt mit
    assert A.naechster_termin({"intervall": "monat"}, HEUTE) is None


def test_bald_faellig_mit_kuendigungsfrist(tmp_path):
    A.hinzufuegen(tmp_path, "Microsoft 365", preis=129, intervall="jahr", naechste_verlaengerung="2027-01-02",
                  kuendigungsfrist_tage=14)
    A.hinzufuegen(tmp_path, "Netflix", preis=13.99, naechste_verlaengerung="2027-01-05")
    A.hinzufuegen(tmp_path, "Zeitung", preis=4.99, intervall="woche", beginn="2026-01-01")
    A.hinzufuegen(tmp_path, "Fitness", preis=24.9, naechste_verlaengerung="2026-12-20", kuendigungsfrist_tage=30)
    A.hinzufuegen(tmp_path, "Ohne Datum", preis=5)
    A.hinzufuegen(tmp_path, "Weit weg", preis=5, intervall="jahr", naechste_verlaengerung="2027-06-01")
    eintraege = A.bald_faellig(tmp_path, tage=14)
    namen = [e["abo"]["name"] for e in eintraege]
    assert namen == ["Zeitung", "Microsoft 365", "Fitness"]          # Netflix erst in 19 Tagen
    zeitung, ms, fitness = eintraege
    assert "heute" in zeitung["hinweis"]
    assert ms["kuendigen_bis"] == "2026-12-19" and ms["tage_bis_kuendigen"] == 2
    assert "K\u00fcndigen bis sp\u00e4testens 19.12.2026 (noch 2 Tage)" in ms["hinweis"]
    assert fitness["tage_bis_kuendigen"] < 0 and "schon vorbei" in fitness["hinweis"]
    assert [e["abo"]["name"] for e in A.bald_faellig(tmp_path, tage=30)][-1] == "Netflix"


def test_bald_faellig_letzter_kuendigungstag_heute(tmp_path):
    A.hinzufuegen(tmp_path, "Sky", preis=20, naechste_verlaengerung="2027-01-16", kuendigungsfrist_tage=30)
    (e,) = A.bald_faellig(tmp_path, tage=3)
    assert e["tage_bis_kuendigen"] == 0 and "Heute ist der letzte Tag" in e["hinweis"]


# ====================================================================== Erkennen
MAILS = [
    {"betreff": "Ihre Rechnung von Spotify", "von": "Spotify <no-reply@spotify.com>",
     "text": "Premium Individual 10,99 \u20ac / Monat. N\u00e4chste Zahlung: 15.01.2027"},
    {"betreff": "Ihre Netflix-Mitgliedschaft", "von": "Netflix <info@mailer.netflix.com>",
     "text": "Standard-Abo: 13,99 \u20ac werden am 05.01.2027 abgebucht."},
    {"betreff": "Your ChatGPT Plus subscription", "von": "OpenAI <noreply@tm.openai.com>",
     "text": "Receipt: $20.00 per month. Your subscription renews on January 3, 2027."},
    {"betreff": "Ihr McFit-Abo", "von": "McFit <service@mcfit.com>",
     "text": "Ihr Abonnement bei McFit: 24,90 EUR monatlich. K\u00fcndigungsfrist: 4 Wochen."},
    {"betreff": "Ihr Probezeitraum", "von": "Audible <noreply@audible.de>",
     "text": "Ihr kostenloser Probemonat endet am 30.12.2026. Danach 9,95 \u20ac pro Monat."},
    {"betreff": "Ihr Jahresabo Microsoft 365 Family", "von": "Microsoft <msa@microsoft.com>",
     "text": "Ihr Abonnement verl\u00e4ngert sich automatisch am 2. Februar 2027 f\u00fcr 129,00 \u20ac pro Jahr."},
]


def test_aus_mail_typische_belege():
    spotify, netflix, chatgpt, mcfit, audible, m365 = (A.aus_mail(m, HEUTE) for m in MAILS)
    assert (spotify["name"], spotify["preis"], spotify["intervall"], spotify["naechste_verlaengerung"]) == \
        ("Spotify", 10.99, "monat", "2027-01-15")
    assert spotify["kategorie"] == "musik" and spotify["sicherheit"] == "hoch" and spotify["quelle"] == "mail"
    assert (netflix["name"], netflix["preis"], netflix["naechste_verlaengerung"]) == ("Netflix", 13.99, "2027-01-05")
    assert (chatgpt["name"], chatgpt["preis"], chatgpt["waehrung"], chatgpt["intervall"]) == \
        ("ChatGPT Plus", 20.0, "USD", "monat")
    assert chatgpt["naechste_verlaengerung"] == "2027-01-03"
    assert (mcfit["name"], mcfit["preis"], mcfit["kuendigungsfrist_tage"]) == ("McFit", 24.9, 28)
    assert audible["probe"] is True and audible["naechste_verlaengerung"] == "2026-12-30"
    assert any("Probe-Abo" in h for h in audible["hinweise"])
    assert (m365["preis"], m365["intervall"], m365["naechste_verlaengerung"]) == (129.0, "jahr", "2027-02-02")


@pytest.mark.parametrize("mail", [
    "Neu auf Netflix: Die besten Serien im Januar",                                 # nur erwaehnt
    {"betreff": "K\u00fcndigungsbest\u00e4tigung", "von": "DAZN <noreply@dazn.com>", "text": "Ihr DAZN-Abo wurde gek\u00fcndigt."},
    {"betreff": "Rechnung zu Ihrer Bestellung", "von": "Amazon.de <b@amazon.de>",
     "text": "Bestellung 302-123: USB-Kabel 9,99 \u20ac"},                              # normaler Einkauf, kein Abo
    "Hallo Tom, das Abo-Thema besprechen wir morgen.",                             # Abo-Wort, aber kein Betrag
    "",
])
def test_aus_mail_keine_falschen_vorschlaege(mail):
    assert A.aus_mail(mail, HEUTE) is None


PROGRAMME = ["Spotify", "4DF9E0F8.Netflix", "Microsoft.MicrosoftOfficeHub", "Microsoft 365 - de-de",
             "Adobe Acrobat (64-bit)", "Adobe Photoshop 2025", "Adobe Photoshop Elements 2024", "NordVPN", "Claude",
             "Google Chrome", "Microsoft.XboxGamingOverlay", "Microsoft.GamingApp", "Norton 360", "7-Zip"]


def test_aus_programmen():
    vs = {v["name"]: v for v in A.aus_programmen(PROGRAMME)}
    assert set(vs) == {"Spotify", "Netflix", "Microsoft 365", "Adobe Creative Cloud", "NordVPN", "Claude Pro",
                       "Norton"}
    assert vs["Microsoft 365"]["sicherheit"] == "hoch" and vs["Claude Pro"]["sicherheit"] == "gering"
    assert all(v["preis"] is None and v["quelle"] == "programme" for v in vs.values())
    assert any("hei\u00dft nicht sicher" in h for h in vs["Spotify"]["hinweise"])


def test_erkennen_fuehrt_zusammen_und_markiert_eingetragene(tmp_path):
    A.hinzufuegen(tmp_path, "Netflix", preis=13.99)
    vs = A.erkennen(tmp_path, programme=PROGRAMME, mails=MAILS, heute=HEUTE)
    nach_name = {v["name"]: v for v in vs}
    spotify = nach_name["Spotify"]
    assert spotify["quelle"] == "programme+mail" and spotify["preis"] == 10.99 and spotify["sicherheit"] == "hoch"
    assert nach_name["Netflix"]["schon_eingetragen"] is True
    assert vs[-1]["schon_eingetragen"] is True                           # Eingetragene stehen hinten
    assert A.liste(tmp_path)[0]["name"] == "Netflix" and len(A.liste(tmp_path)) == 1   # nichts gespeichert


def test_erkennen_mit_programmfunktion_und_fehler():
    assert [v["name"] for v in A.erkennen(programme_fn=lambda: ["NordVPN"])] == ["NordVPN"]

    def kaputt():
        raise OSError("Registry weg")

    assert A.erkennen(programme_fn=kaputt) == []


def test_installierte_programme_liest_im_testlauf_nichts(monkeypatch):
    monkeypatch.setenv("NOVA_TESTLAUF", "1")
    assert A.installierte_programme() == []


# ====================================================================== Beratung
def test_beraten_checkliste_deutschland_eu():
    b = A.beraten("Spotify", "10,99", "monat")
    text = b["text"]
    assert b["kategorie"] == "musik"                                     # aus dem Anbieter erkannt
    assert b["preis_monat"] == 10.99 and b["preis_jahr"] == 131.88
    assert "131,88 \u20ac im Jahr" in text
    assert "14 Tage" in text and "\u00a7 355 BGB" in text
    assert "\u00a7 312k BGB" in text and "Vertr\u00e4ge hier k\u00fcndigen" in text
    assert "1. M\u00e4rz 2022" in text and "\u00a7 309 Nr. 9 BGB" in text
    assert "Probe-Abo-Falle" in text
    assert "Preise \u00e4ndern sich \u2013 vorher pr\u00fcfen" in text
    assert "keine Rechtsberatung" in text
    assert b["alternativen"] and b["vorteile"] and b["nachteile"]


@pytest.mark.parametrize("kategorie", ["Musik", "video", "Cloud-Speicher", "office", "VPN", "KI"])
def test_beraten_alternativen_je_kategorie(kategorie):
    b = A.beraten("Irgendein Dienst", 9.99, "monat", kategorie=kategorie)
    assert len(b["alternativen"]) >= 3
    assert "G\u00fcnstigere Alternativen" in b["text"]


def test_beraten_mindestlaufzeit_und_intervalle():
    lang = A.beraten("Fitness XY", 29.9, "monat", mindestlaufzeit_monate=36)
    assert any("Mehr als 24 Monate" in x for x in lang["checkliste"])
    assert any("Bindung \u00fcber 36 Monate" in x for x in lang["nachteile"])
    zwei_jahre = A.beraten("Fitness XY", 29.9, "monat", mindestlaufzeit_monate=24)
    assert any("mindestens 717,60 \u20ac" in x for x in zwei_jahre["checkliste"])
    jahr = A.beraten("Microsoft 365", 99, "jahr")
    assert jahr["preis_monat"] == 8.25 and any("g\u00fcnstiger pro Monat" in x for x in jahr["vorteile"])
    woche = A.beraten("Foto-App", 6.99, "woche")
    assert any("Wochen-Abos" in x and "363,48 \u20ac" in x for x in woche["nachteile"])
    ohne_preis = A.beraten("Unbekannt", None, "quatsch")
    assert ohne_preis["intervall"] == "monat" and "Preis unbekannt" in ohne_preis["checkliste"][0]
    assert ohne_preis["alternativen"] == []


def test_quelltexte_sind_ascii():
    wurzel = Path(__file__).resolve().parent.parent
    for rel in ("assistant/abos.py", "assistant/tools/abos_tool.py", "tests/test_abos.py"):
        assert all(b < 128 for b in (wurzel / rel).read_bytes()), rel


# ====================================================================== Werkzeug
class _Ja:
    def __init__(self, root=None):
        self.app_root = root
        self.gefragt: list[tuple] = []

    def require(self, risk, beschreibung, zerstoerend=False):
        self.gefragt.append((int(risk), beschreibung, zerstoerend))


class _Nein(_Ja):
    def require(self, risk, beschreibung, zerstoerend=False):
        raise PermissionError_("Vom Nutzer abgelehnt.")


def _ctx(root, perms=None) -> ToolContext:
    return ToolContext(permissions=perms if perms is not None else _Ja(root), extra={"app_root": root})


def test_werkzeug_liste_leer_und_mit_summe(tmp_path):
    t = AbosTool()
    assert "Noch keine Abos" in t.run(_ctx(tmp_path), "liste")
    A.hinzufuegen(tmp_path, "Netflix", preis=13.99)
    A.hinzufuegen(tmp_path, "Microsoft 365", preis=120, intervall="jahr")
    A.hinzufuegen(tmp_path, "Ohne Preis")
    out = t.run(_ctx(tmp_path), "liste")
    assert "Deine Abos (3)" in out
    assert "Summe: 23,99 \u20ac pro Monat = 287,88 \u20ac im Jahr" in out
    assert "1 Abo(s) ohne Preis" in out


def test_werkzeug_hinzufuegen_fragt_nach(tmp_path):
    perms = _Ja(tmp_path)
    out = AbosTool().run(_ctx(tmp_path, perms), "hinzufuegen", name="Disney+", preis=9.99, intervall="monat")
    assert out.startswith("Eingetragen: Disney+")
    assert perms.gefragt and perms.gefragt[0][0] == 1 and "Disney+" in perms.gefragt[0][1]
    assert A.liste(tmp_path)[0]["kategorie"] == "video"


def test_werkzeug_hinzufuegen_abgelehnt_speichert_nichts(tmp_path):
    with pytest.raises(PermissionError_):
        AbosTool().run(_ctx(tmp_path, _Nein(tmp_path)), "hinzufuegen", name="Disney+", preis=9.99)
    assert A.liste(tmp_path) == []


def test_werkzeug_entfernen_ist_zerstoerend_markiert(tmp_path):
    A.hinzufuegen(tmp_path, "DAZN", preis=34.99)
    perms = _Ja(tmp_path)
    out = AbosTool().run(_ctx(tmp_path, perms), "entfernen", name="DAZN")
    assert "aus der Liste entfernt" in out and "Gek\u00fcndigt ist es damit nicht" in out
    assert perms.gefragt[0][2] is True
    assert "steht nicht in der Abo-Liste" in AbosTool().run(_ctx(tmp_path), "entfernen", name="DAZN")


def test_werkzeug_bald_faellig(tmp_path):
    t = AbosTool()
    assert "verl\u00e4ngert sich nichts" in t.run(_ctx(tmp_path), "bald_faellig")
    A.hinzufuegen(tmp_path, "Sky", preis=20, naechste_verlaengerung="2026-12-24", kuendigungsfrist_tage=3)
    out = t.run(_ctx(tmp_path), "bald_faellig", tage=10)
    assert out.startswith("Bald f\u00e4llig:") and "Sky" in out and "21.12.2026" in out


def test_werkzeug_erkennen_mit_texten(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "installierte_programme", lambda **_: ["NordVPN", "Spotify"])

    def kein_postfach(*_a, **_k):
        raise AssertionError("Mit 'texte' darf das Postfach nicht abgefragt werden")

    monkeypatch.setattr(abos_tool, "_mail_betreffs", kein_postfach)
    A.hinzufuegen(tmp_path, "NordVPN", preis=4.99)
    out = AbosTool().run(_ctx(tmp_path), "erkennen",
                         texte=["Ihre Rechnung von Spotify: Premium Individual 10,99 \u20ac / Monat"])
    assert "VORSCHL\u00c4GE" in out and "Spotify | 10,99 \u20ac/monat" in out
    assert "Schon in der Liste: NordVPN" in out
    assert [a["name"] for a in A.liste(tmp_path)] == ["NordVPN"]       # nichts automatisch eingetragen


def test_werkzeug_erkennen_holt_betreffs_ueber_fake(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "installierte_programme", lambda **_: [])
    monkeypatch.setattr(abos_tool, "_mail_betreffs",
                        lambda root: [{"betreff": "Ihr DAZN-Abo: 34,99 \u20ac monatlich", "von": "DAZN <a@dazn.com>"}])
    out = AbosTool().run(_ctx(tmp_path), "erkennen", quelle="mails")
    assert "DAZN | 34,99 \u20ac/monat" in out


def test_werkzeug_erkennen_nichts_gefunden(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "installierte_programme", lambda **_: [])
    monkeypatch.setattr(abos_tool, "_mail_betreffs", lambda root: [])
    assert "keine Abos erkannt" in AbosTool().run(_ctx(tmp_path), "erkennen")


def test_mail_betreffs_mit_fake_postfach(tmp_path, monkeypatch):
    from assistant import mailclient

    monkeypatch.setattr(mailclient, "konten_laden", lambda root: [{"email": "a@b.de"}, {"email": "c@d.de"}])

    def nachrichten(konto, ordner, anzahl):
        if konto["email"] == "c@d.de":
            raise OSError("kein Netz")
        return [{"betreff": "Ihr Abo", "von": "X", "werbung": False}, {"betreff": "Rabatt!", "werbung": True}]

    monkeypatch.setattr(mailclient, "nachrichten", nachrichten)
    assert abos_tool._mail_betreffs(tmp_path) == [{"betreff": "Ihr Abo", "von": "X"}]


def test_werkzeug_beraten_und_fehler(tmp_path):
    t = AbosTool()
    out = t.run(_ctx(tmp_path), "beraten", name="Netflix", preis=13.99, intervall="monat")
    assert out.startswith("Abo-Check: Netflix \u2013 13,99 \u20ac pro Monat")
    assert "F\u00fcr welches Abo" in t.run(_ctx(tmp_path), "beraten")
    assert "Unbekannte Aktion" in t.run(_ctx(tmp_path), "kuendigen")
    assert "nicht verf\u00fcgbar" in t.run(ToolContext(permissions=None), "liste")


def test_werkzeug_registrieren_und_ausfuehren(tmp_path):
    reg = ToolRegistry()
    register(reg)
    tool = reg.get("abos")
    assert tool is not None and tool.liefert_fremdinhalt is True
    assert set(tool.spec()["input_schema"]["properties"]["aktion"]["enum"]) == {
        "liste", "hinzufuegen", "entfernen", "erkennen", "bald_faellig", "beraten"}
    ergebnis, fehler = reg.execute(_ctx(tmp_path), "abos", {"aktion": "beraten", "name": "NordVPN", "preis": 4.99})
    assert not fehler and "Abo-Check: NordVPN" in ergebnis
    ergebnis, fehler = reg.execute(_ctx(tmp_path, _Nein(tmp_path)), "abos", {"aktion": "hinzufuegen", "name": "X"})
    assert fehler and "abgelehnt" in ergebnis
