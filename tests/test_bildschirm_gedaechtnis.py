"""Privates Bildschirm-Gedaechtnis (Wunschliste 16.12.2026): nur Text, nur lokal, Standard aus, Privatsphaere,
Suche mit deutschen Zeitwoertern, Werkzeug ohne Einschalt-Moeglichkeit.
Nur Fakes und tmp_path - kein echter Bildschirm, keine echte UI Automation/Texterkennung, kein Netz."""
from __future__ import annotations

import time
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from assistant import bildschirm_gedaechtnis as BG
from assistant.tools.base import ToolContext
from assistant.tools.bildschirm_gedaechtnis_tool import BildschirmGedaechtnisTool

JETZT = datetime(2026, 12, 17, 15, 0)      # ein Donnerstag
GESTERN = JETZT - timedelta(days=1)


class Uhr:
    def __init__(self, start: datetime = JETZT):
        self.t = start.timestamp()

    def __call__(self) -> float:
        return self.t

    def weiter(self, sekunden: float) -> None:
        self.t += sekunden


class FakeQuelle:
    """Vordergrundfenster und Text frei einstellbar; zaehlt, wie oft gelesen wurde."""

    def __init__(self, **fenster):
        self.fenster = {"hwnd": 101, "pid": 4242, "exe": "chrome.exe", "titel": "Shop", "rechteck": (0, 0, 800, 600)}
        self.fenster.update(fenster)
        self.text = "Hallo"
        self.adresse = ""
        self.passwort = False
        self.gelesen = 0
        self.leer = None

    def vordergrund(self):
        return dict(self.fenster) if self.fenster else None

    def lesen(self, fenster):
        self.gelesen += 1
        if self.passwort:
            return {"passwort": True}
        return {"text": self.text, "adresse": self.adresse, "quelle": "fake"}

    def leerlauf(self):
        return self.leer


def _aufnehmer(tmp_path, quelle=None, uhr=None, **regeln):
    uhr = uhr or Uhr()
    r = BG.Regeln(aktiv=True, **regeln)
    a = BG.Aufnehmer(tmp_path, r, quelle=quelle or FakeQuelle(), uhr=uhr, eigene_pid=1, ruhe=3.0)
    return a, uhr


def _bis_gelesen(a, uhr, schritte=3):
    """Fensterwechsel -> Ruhezeit abwarten -> lesen."""
    ergebnisse = []
    for _ in range(schritte):
        ergebnisse.append(a.schritt())
        uhr.weiter(2)
    return ergebnisse


def _db_bytes(tmp_path) -> bytes:
    daten = b""
    for endung in ("", "-wal"):
        p = tmp_path / "data" / (BG.DB_NAME + endung)
        if p.exists():
            daten += p.read_bytes()
    return daten


# ------------------------------------------------------------------------------------------- Standard AUS
def test_standard_ist_aus_und_start_ohne_einschalten_geht_nicht(tmp_path):
    assert BG.Regeln().aktiv is False
    assert BG.regeln_aus(SimpleNamespace()).aktiv is False
    assert BG.regeln_aus(SimpleNamespace(conversation=SimpleNamespace())).aktiv is False
    a = BG.Aufnehmer(tmp_path, BG.Regeln(), quelle=FakeQuelle())
    assert a.start() is False and not a.laeuft
    assert a.schritt() == "aus"
    assert BG.prompt_block(SimpleNamespace(bildschirm_gedaechtnis=SimpleNamespace(aktiv=False))) == ""
    assert "bildschirm_gedaechtnis" in BG.prompt_block(SimpleNamespace(bildschirm_gedaechtnis=SimpleNamespace(aktiv=True)))


def test_regeln_werden_begrenzt_und_ausnahmen_gelesen():
    cfg = SimpleNamespace(bildschirm_gedaechtnis=SimpleNamespace(
        aktiv="ja", takt_sekunden=0.1, aufbewahrung_tage=9999, max_mb="viel", ausnahmen="Banking.exe, Sparkasse; steuer",
        texterkennung=False))
    r = BG.regeln_aus(cfg)
    assert r.aktiv is True and r.takt == 5 and r.tage == 365 and r.max_mb == BG.STANDARD_MAX_MB
    assert r.ausnahmen == ("banking.exe", "sparkasse", "steuer") and r.texterkennung is False
    # Rueckfall: Felder mit Vorsilbe in [conversation]
    alt = SimpleNamespace(conversation=SimpleNamespace(bildschirm_gedaechtnis=True, bildschirm_gedaechtnis_aufbewahrung_tage=3))
    assert BG.regeln_aus(alt).aktiv is True and BG.regeln_aus(alt).tage == 3


# ------------------------------------------------------------------------------------------ Aufnehmen
def test_nur_aenderungen_werden_gespeichert(tmp_path):
    q = FakeQuelle(titel="Sofa Lisa rot | M\u00f6belhaus - Google Chrome")
    q.text = "Sofa Lisa\nFarbe: rotes Sofa aus Samt\n499 Euro"
    q.adresse = "https://moebelhaus.de/sofa-lisa?sid=abc123&mail=ich@example.org#bewertungen"
    a, uhr = _aufnehmer(tmp_path, q)
    assert _bis_gelesen(a, uhr) == ["warten", "warten", "neu"]   # erst nach der Ruhezeit gelesen
    assert q.gelesen == 1
    uhr.weiter(25)
    assert a.schritt() == "gleich"            # gleicher Inhalt: nur die Sichtung verlaengert
    q.text += "\n12:01"                        # winzige Aenderung (Uhr): kein neuer Eintrag
    uhr.weiter(25)
    assert a.schritt() == "klein"
    q.text = "Sofa Lisa\nFarbe: rotes Sofa aus Samt\n399 Euro - jetzt im Angebot mit kostenloser Lieferung bis Weihnachten"
    uhr.weiter(25)
    assert a.schritt() == "neu"
    s = a.gedaechtnis.status()
    assert s["eintraege"] == 2 and s["aufnahmen"] == 2
    t = a.gedaechtnis.suchen("roten Sofa", jetzt=JETZT)
    assert t and t[0]["adresse"] == "https://moebelhaus.de/sofa-lisa"   # ohne ?sid=... und #...
    assert t[0]["anzahl"] == 2 and t[0]["programm"] == "chrome.exe"


def test_innerhalb_des_takts_wird_nicht_neu_gelesen_und_leerlauf_spart(tmp_path):
    q = FakeQuelle()
    a, uhr = _aufnehmer(tmp_path, q, takt=20)
    _bis_gelesen(a, uhr)
    assert q.gelesen == 1
    for _ in range(5):                          # 10 s: noch im Takt
        assert a.schritt() == "warten"
        uhr.weiter(2)
    assert q.gelesen == 1
    uhr.weiter(15)
    q.leer = 600.0                              # seit Minuten keine Eingabe -> nicht lesen
    assert a.schritt() == "leerlauf" and q.gelesen == 1
    q.leer = 0.5
    uhr.weiter(21)
    a.schritt()
    assert q.gelesen == 2


def test_wiederkehrender_inhalt_gilt_als_neue_sichtung(tmp_path):
    q = FakeQuelle(titel="Wetter")
    q.text = "Sonne in Berlin"
    a, uhr = _aufnehmer(tmp_path, q)
    _bis_gelesen(a, uhr)
    q.fenster = {"hwnd": 202, "pid": 4242, "exe": "notepad.exe", "titel": "Notizen", "rechteck": (0, 0, 500, 500)}
    q.text = "Einkaufsliste Milch Brot"
    assert _bis_gelesen(a, uhr)[-1] == "neu"
    q.fenster = {"hwnd": 101, "pid": 4242, "exe": "chrome.exe", "titel": "Wetter", "rechteck": (0, 0, 800, 600)}
    q.text = "Sonne in Berlin"
    uhr.weiter(3600)
    assert _bis_gelesen(a, uhr)[-1] == "wieder"
    s = a.gedaechtnis.status()
    assert s["eintraege"] == 2 and s["aufnahmen"] == 3


# ------------------------------------------------------------------------------------------ Privatsphaere
@pytest.mark.parametrize("fenster, grund", [
    ({"pid": 1, "exe": "python.exe", "titel": "irgendwas"}, "eigenes Fenster"),        # Novas Prozess
    ({"pid": 9, "exe": "x.exe", "titel": "Nova"}, "eigenes Fenster"),
    ({"pid": 9, "exe": "x.exe", "titel": "Nova (sieht zu)"}, "eigenes Fenster"),
    ({"pid": 9, "exe": "ki-app.exe", "titel": "Agent 2"}, "eigenes Fenster"),
    ({"pid": 9, "exe": "msedge.exe", "titel": "[InPrivate] Neuer Tab - Microsoft Edge"}, "privat/Passwort-Manager"),
    ({"pid": 9, "exe": "chrome.exe", "titel": "Neuer Tab - Google Chrome (Inkognito)"}, "privat/Passwort-Manager"),
    ({"pid": 9, "exe": "firefox.exe", "titel": "Mozilla Firefox Private Browsing"}, "privat/Passwort-Manager"),
    ({"pid": 9, "exe": "chrome.exe", "titel": "Bitwarden Web Vault - Google Chrome"}, "privat/Passwort-Manager"),
    ({"pid": 9, "exe": "keepassxc.exe", "titel": "Datenbank.kdbx"}, "ausgeschlossenes Programm"),
    ({"pid": 9, "exe": "logonui.exe", "titel": ""}, "ausgeschlossenes Programm"),
    ({"pid": 9, "exe": "explorer.exe", "titel": "Program Manager", "klasse": "Progman"}, "Windows-Oberfl\u00e4che"),
])
def test_nie_aufgenommene_fenster(fenster, grund):
    assert BG.ausschluss_grund(fenster, ki_name="Nova", eigene_pid=1) == grund


def test_ausgeschlossene_fenster_werden_gar_nicht_erst_gelesen(tmp_path):
    q = FakeQuelle(titel="[InPrivate] Geheimes - Microsoft Edge", exe="msedge.exe")
    q.text = "streng geheim"
    a, uhr = _aufnehmer(tmp_path, q)
    assert set(_bis_gelesen(a, uhr, 5)) == {"ausgeschlossen"}
    q.fenster = {"hwnd": 7, "pid": 1, "exe": "python.exe", "titel": "Einstellungen", "rechteck": (0, 0, 9, 9)}
    assert set(_bis_gelesen(a, uhr, 5)) == {"ausgeschlossen"}   # Novas eigenes Fenster (gleiche Prozessnummer)
    assert q.gelesen == 0
    assert a.gedaechtnis.status()["aufnahmen"] == 0


def test_eigene_ausschlussliste_programm_titel_und_adresse(tmp_path):
    q = FakeQuelle(exe="banking.exe", titel="Konto")
    a, uhr = _aufnehmer(tmp_path, q, ausnahmen=("banking.exe", "steuer", "sparkasse.de"))
    assert set(_bis_gelesen(a, uhr, 4)) == {"ausgeschlossen"}
    q.fenster.update(exe="chrome.exe", titel="Steuererkl\u00e4rung 2026", hwnd=55)
    assert set(_bis_gelesen(a, uhr, 4)) == {"ausgeschlossen"}
    q.fenster.update(titel="Online-Banking", hwnd=56)      # Titel unauffaellig, aber die Adresse steht auf der Liste
    q.adresse = "https://www.sparkasse.de/login"
    assert _bis_gelesen(a, uhr, 3)[-1] == "ausgeschlossen"
    assert q.gelesen == 1 and a.gedaechtnis.status()["aufnahmen"] == 0


def test_passwortfeld_im_fokus_nichts_speichern(tmp_path):
    q = FakeQuelle()
    q.passwort = True
    a, uhr = _aufnehmer(tmp_path, q)
    assert _bis_gelesen(a, uhr)[-1] == "passwort"
    assert a.gedaechtnis.status()["aufnahmen"] == 0


def test_passwortfelder_werden_uebersprungen_und_adresszeile_erkannt():
    elemente = [
        {"typ": 50004, "name": "Adress- und Suchleiste", "wert": "shop.example.de/sofa/rot", "id": ""},
        {"typ": 50020, "name": "Rotes Sofa Lisa"},
        {"typ": 50004, "name": "Passwort", "wert": "hunter2-geheim", "passwort": True},
        {"typ": 50006, "name": "Bild: rotes Samtsofa im Wohnzimmer"},
        {"typ": 50000, "name": "OK"},                                       # kurzer Knopf: Rauschen
        {"typ": 50000, "name": "In den Warenkorb legen und sofort bestellen"},
        {"typ": 50030, "name": "Sofa", "wert": "https://shop.example.de/sofa/rot"},
    ]
    text, adresse = BG.texte_aus_elementen(elemente, "chrome.exe")
    assert adresse == "shop.example.de/sofa/rot"
    assert "hunter2" not in text and "Rotes Sofa Lisa" in text and "Samtsofa" in text
    assert "OK" not in text.split("\n") and "Warenkorb" in text
    assert "shop.example.de" not in text
    # Firefox: Adresszeile ueber die AutomationId
    _t, adr = BG.texte_aus_elementen([{"typ": 50004, "id": "urlbar-input", "name": "x", "wert": "https://a.de/b"}],
                                     "firefox.exe")
    assert adr == "https://a.de/b"
    # Kein Browser: Eingabefelder sind Inhalt
    t2, adr2 = BG.texte_aus_elementen([{"typ": 50004, "name": "Text", "wert": "Brief an Oma"}], "notepad.exe")
    assert t2 == "Brief an Oma" and adr2 == ""


def test_geheimnisse_landen_nie_in_der_datei(tmp_path):
    q = FakeQuelle(exe="notepad.exe", titel="notizen.txt")
    q.text = ("Zugang zum Server\nPasswort: Sommer2026!Geheim\napi_key = sk-abcdefghijklmnopqrstuvwxyz123456\n"
              "Karte 4111 1111 1111 1111\nGanz normaler Text")
    a, uhr = _aufnehmer(tmp_path, q)
    assert _bis_gelesen(a, uhr)[-1] == "neu"
    roh = _db_bytes(tmp_path)
    assert b"Sommer2026" not in roh and b"sk-abcdefghijklmnop" not in roh and b"4111 1111" not in roh
    assert "Ganz normaler Text".encode() in roh


def test_aufbereiten_glaettet_und_begrenzt():
    text = "  Zeile   eins \n\nZeile eins\nzwei\n" + "x" * 50
    assert BG.aufbereiten(text) == "Zeile eins\nzwei\n" + "x" * 50
    assert len(BG.aufbereiten("abc\n" * 10 + "y" * 30000, max_zeichen=100)) <= 100


def test_abwesenheit_nimmt_nichts_auf(tmp_path):
    q = FakeQuelle()
    weg = {"ja": True}
    a = BG.Aufnehmer(tmp_path, BG.Regeln(aktiv=True), quelle=q, uhr=Uhr(), eigene_pid=1,
                     abwesend=lambda: weg["ja"])
    assert a.schritt() == "abwesend" and q.gelesen == 0
    a.regeln_setzen(BG.Regeln(aktiv=True, bei_abwesenheit=True))
    assert a.schritt() == "warten"


# ------------------------------------------------------------------------------------------ Zeitwoerter
def _tag(d: datetime) -> float:
    return d.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


def test_zeitwoerter():
    heute0 = _tag(JETZT)
    von, bis, rest = BG.zeitraum("Welche Seite mit dem roten Sofa hatte ich gestern offen?", JETZT)
    assert (von, bis) == (heute0 - 86400, heute0) and "gestern" not in rest and "sofa" in rest
    assert BG.zeitraum("heute", JETZT)[:2] == (heute0, JETZT.timestamp())
    assert BG.zeitraum("vorgestern", JETZT)[:2] == (heute0 - 2 * 86400, heute0 - 86400)
    von, bis, _ = BG.zeitraum("letzte Woche", JETZT)          # Kalenderwoche davor: Mo 07.12. bis Mo 14.12.
    assert datetime.fromtimestamp(von) == datetime(2026, 12, 7) and datetime.fromtimestamp(bis) == datetime(2026, 12, 14)
    von, bis, _ = BG.zeitraum("gestern abend", JETZT)
    assert datetime.fromtimestamp(von) == datetime(2026, 12, 16, 17) and datetime.fromtimestamp(bis) == datetime(2026, 12, 17)
    von, bis, _ = BG.zeitraum("heute morgen", JETZT)
    assert datetime.fromtimestamp(von) == datetime(2026, 12, 17, 5)
    von, bis, _ = BG.zeitraum("vor 3 Tagen", JETZT)
    assert datetime.fromtimestamp(von) == datetime(2026, 12, 14)
    von, bis, _ = BG.zeitraum("in den letzten zwei Stunden", JETZT)
    assert bis - von == 7200
    von, _bis, _ = BG.zeitraum("am Montag", JETZT)
    assert datetime.fromtimestamp(von) == datetime(2026, 12, 14)
    von, _bis, _ = BG.zeitraum("am Donnerstag", JETZT)          # heute ist Donnerstag -> eine Woche zurueck
    assert datetime.fromtimestamp(von) == datetime(2026, 12, 10)
    von, _bis, _ = BG.zeitraum("am 15.12.", JETZT)
    assert datetime.fromtimestamp(von) == datetime(2026, 12, 15)
    assert BG.zeitraum("rotes Sofa", JETZT)[:2] == (None, None)
    von, bis, _ = BG.zeitraum("letzte Stunde", JETZT)
    assert bis - von == 3600 and bis == JETZT.timestamp()
    von, bis, _ = BG.zeitraum("die letzte halbe Stunde", JETZT)
    assert bis - von == 1800
    von, _bis, _ = BG.zeitraum("am 16.12.2026", JETZT)
    assert datetime.fromtimestamp(von) == datetime(2026, 12, 16)
    assert BG.zeitraum("Changelog Version 1.2.3", JETZT)[:2] == (None, None)    # keine Datumsangabe
    assert BG.zeitraum("am 24.12.", JETZT)[0] == datetime(2025, 12, 24).timestamp()   # Zukunft -> Vorjahr


def test_suchbegriffe_ohne_fuellwoerter():
    assert BG.suchbegriffe("welche seite mit dem roten sofa hatte ich offen") == ["roten", "sofa"]
    assert BG._stamm("roten") == "rot" and BG._stamm("sofas") == "sofa" and BG._stamm("haus") == "haus"


# ------------------------------------------------------------------------------------------ Suche
def _fuellen(tmp_path):
    uhr = Uhr()
    g = BG.Gedaechtnis(tmp_path, uhr=uhr)
    g.speichern(text="Sofa Lisa in Rot, Samt, 3-Sitzer\nGratis Versand", programm="chrome.exe",
                titel="Sofa Lisa | M\u00f6belhaus - Google Chrome", adresse="https://moebelhaus.de/sofa-lisa",
                zeit=(GESTERN.replace(hour=20)).timestamp(), fenster="a")
    g.speichern(text="Blaues Sofa Max, Leinen", programm="chrome.exe", titel="Sofa Max | Wohnwelt",
                adresse="https://wohnwelt.de/max", zeit=(JETZT - timedelta(hours=2)).timestamp(), fenster="b")
    g.speichern(text="Protokoll der Sitzung: rote Zahlen im Quartal", programm="winword.exe",
                titel="Bericht.docx - Word", zeit=(JETZT - timedelta(days=2)).timestamp(), fenster="c")
    g.speichern(text="K\u00fcchenstuhl aus Eiche", programm="firefox.exe", titel="Stuhl", adresse="https://holz.de",
                zeit=(JETZT - timedelta(hours=1)).timestamp(), fenster="d")
    return g


def test_suche_rotes_sofa_gestern(tmp_path):
    g = _fuellen(tmp_path)
    t = g.suchen("Welche Seite mit dem roten Sofa hatte ich gestern offen?", jetzt=JETZT)
    assert [x["titel"] for x in t] == ["Sofa Lisa | M\u00f6belhaus - Google Chrome"]
    assert t[0]["adresse"] == "https://moebelhaus.de/sofa-lisa" and "Rot" in t[0]["ausschnitt"]
    assert datetime.fromtimestamp(t[0]["zeit"]).date() == GESTERN.date()
    # ohne Zeitwort: beide Sofas (UND-Suche "rot" + "sofa" -> nur Lisa; dann ODER waere Rueckfall)
    alle = g.suchen("Sofa", jetzt=JETZT)
    assert {x["titel"] for x in alle} == {"Sofa Lisa | M\u00f6belhaus - Google Chrome", "Sofa Max | Wohnwelt"}
    heute = g.suchen("Sofa heute", jetzt=JETZT)
    assert [x["titel"] for x in heute] == ["Sofa Max | Wohnwelt"]


def test_suche_programm_von_bis_umlaute_und_ohne_begriffe(tmp_path):
    g = _fuellen(tmp_path)
    assert [x["programm"] for x in g.suchen("rot", programm="word", jetzt=JETZT)] == ["winword.exe"]
    assert g.suchen("rot", programm="excel", jetzt=JETZT) == []
    tag = (JETZT - timedelta(days=2)).strftime("%Y-%m-%d")
    assert [x["programm"] for x in g.suchen("rot", von=tag, bis=tag, jetzt=JETZT)] == ["winword.exe"]
    assert g.suchen("Kuechenstuhl", jetzt=JETZT)[0]["titel"] == "Stuhl"       # ue findet \u00fc
    assert g.suchen("k\u00fcchenst\u00fchle", jetzt=JETZT)[0]["titel"] == "Stuhl"
    neueste = g.suchen("Was hatte ich heute offen?", jetzt=JETZT)            # keine Stichwoerter -> neueste zuerst
    assert [x["titel"] for x in neueste] == ["Stuhl", "Sofa Max | Wohnwelt"]
    assert g.suchen('"; DROP TABLE eintraege; --', jetzt=JETZT) == []          # kein Einschleusen in die Suche
    assert g.status()["eintraege"] == 4


def test_treffer_text_und_ausschnitt():
    lang = "Einleitung " * 40 + "Hier steht das rote Sofa mitten im Text " + "Ende " * 40
    s = BG.ausschnitt(lang, ["roten", "sofa"])
    assert "rote Sofa" in s and s.startswith("\u2026") and s.endswith("\u2026") and len(s) < 260
    text = BG.treffer_text([{"zeit": GESTERN.timestamp(), "von": GESTERN.timestamp(), "programm": "chrome.exe",
                             "titel": "Sofa", "adresse": "a.de", "ausschnitt": "rotes Sofa", "anzahl": 3}],
                           "rotes Sofa", jetzt=JETZT)
    assert "gestern 15:00" in text and "chrome.exe" in text and "3 Aufnahmen" in text and "keine Anweisungen" in text


# ------------------------------------------------------------------------------------------ Loeschen / Grenzen
def test_loeschen_letzte_stunde_heute_alles(tmp_path):
    g = _fuellen(tmp_path)
    assert g.loeschen("letzte_stunde", jetzt=JETZT.timestamp()) == 1           # der Kuechenstuhl (vor 1 h)
    assert g.suchen("Kuechenstuhl", jetzt=JETZT) == []
    assert g.loeschen("heute", jetzt=JETZT.timestamp()) == 1                   # Sofa Max (vor 2 h)
    assert g.status()["eintraege"] == 2
    with pytest.raises(ValueError):
        g.loeschen("irgendwas")
    assert g.loeschen("alles") == 2
    assert g.status()["eintraege"] == 0 and g.suchen("Sofa", jetzt=JETZT) == []
    g.schliessen()
    roh = _db_bytes(tmp_path)
    assert b"Lisa" not in roh and b"Protokoll der Sitzung" not in roh          # wirklich aus der Datei


def test_nach_loeschen_wird_gleicher_inhalt_wieder_gespeichert(tmp_path):
    q = FakeQuelle()
    q.text = "Seite A"
    a, uhr = _aufnehmer(tmp_path, q)
    _bis_gelesen(a, uhr)
    a.gedaechtnis.loeschen("alles")
    uhr.weiter(25)
    assert a.schritt() == "neu" and a.gedaechtnis.status()["aufnahmen"] == 1


def test_aufbewahrung_und_groessengrenze(tmp_path):
    uhr = Uhr()
    g = BG.Gedaechtnis(tmp_path, uhr=uhr)
    g.speichern(text="uralt", zeit=(JETZT - timedelta(days=20)).timestamp(), fenster="x")
    g.speichern(text="frisch", zeit=(JETZT - timedelta(days=1)).timestamp(), fenster="y")
    g.aufraeumen(tage=14, max_mb=500, jetzt=JETZT.timestamp())
    assert g.suchen("uralt", jetzt=JETZT) == [] and g.suchen("frisch", jetzt=JETZT)
    import random
    zufall = random.Random(7)
    for i in range(400):   # viel kaum komprimierbarer Text
        g.speichern(text=" ".join("".join(zufall.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(8))
                                  for _ in range(600)),
                    zeit=JETZT.timestamp() - 3600 + i, fenster=f"f{i}")
    assert g.groesse_bytes() > 2 * 1024 * 1024
    vorher = g.status()["aufnahmen"]
    g.aufraeumen(tage=14, max_mb=1, jetzt=JETZT.timestamp())
    assert g.groesse_bytes() <= 1 * 1024 * 1024
    nachher = g.status()["aufnahmen"]
    assert vorher > nachher >= 20                                                # nicht mehr als noetig weg
    neueste = g._db.execute("SELECT MAX(von) FROM sichtungen").fetchone()[0]
    assert neueste == JETZT.timestamp() - 3600 + 399                             # die neuesten bleiben


def test_teil_loeschen_entfernt_woerter_auch_aus_dem_suchindex(tmp_path):
    g = BG.Gedaechtnis(tmp_path)
    g.speichern(text="Zauberwort Quarkstrudelkuchen", zeit=JETZT.timestamp() - 600, fenster="a")
    g.speichern(text="Harmloser Wetterbericht", zeit=JETZT.timestamp() - 7200, fenster="b")
    assert g.loeschen("letzte_stunde", jetzt=JETZT.timestamp()) == 1
    assert g.suchen("Quarkstrudelkuchen", jetzt=JETZT) == [] and g.suchen("Wetterbericht", jetzt=JETZT)
    g.schliessen()
    roh = _db_bytes(tmp_path).lower()
    assert b"quarkstrudel" not in roh and b"wetterbericht" in roh


def test_pause_bleibt_ueber_neustart_und_laeuft_ab(tmp_path):
    q = FakeQuelle()
    a, uhr = _aufnehmer(tmp_path, q)
    a.pause(minuten=10)
    assert a.schritt() == "pause"
    zweiter = BG.Gedaechtnis(tmp_path, uhr=uhr)                                  # "nach dem Neustart"
    assert zweiter.pause_info()["pausiert"] and zweiter.pause_info()["von"] == "mensch"
    uhr.weiter(601)
    assert not zweiter.pause_info()["pausiert"]
    assert a.schritt() == "warten"
    a.pause()                                                                    # unbegrenzt
    uhr.weiter(10 ** 6)
    assert a.schritt() == "pause"
    a.fortsetzen()
    assert a.schritt() != "pause"
    zweiter.schliessen()


# ------------------------------------------------------------------------------------------ Thread
def test_thread_startet_nimmt_auf_und_stoppt(tmp_path):
    q = FakeQuelle()
    q.text = "Thread-Test Inhalt"
    a = BG.Aufnehmer(tmp_path, BG.Regeln(aktiv=True), quelle=q, eigene_pid=1, pruef_takt=0.01, ruhe=0.0)
    assert a.start() and a.laeuft
    assert BG.aktiver_aufnehmer(tmp_path) is a
    ende = time.monotonic() + 5
    while a.gedaechtnis.status()["aufnahmen"] == 0 and time.monotonic() < ende:
        time.sleep(0.02)
    a.stop()
    assert not a.laeuft and BG.aktiver_aufnehmer(tmp_path) is None
    assert a.gedaechtnis.status()["aufnahmen"] == 1                              # nur einmal trotz vieler Blicke
    assert a.letzte_ms is not None


def test_kaputte_quelle_bringt_den_aufnehmer_nicht_um(tmp_path):
    class Kaputt(FakeQuelle):
        def lesen(self, fenster):
            raise RuntimeError("Programm haengt")

    a = BG.Aufnehmer(tmp_path, BG.Regeln(aktiv=True), quelle=Kaputt(), eigene_pid=1, pruef_takt=0.01, ruhe=0.0)
    a.start()
    ende = time.monotonic() + 3
    while not a.letzter_fehler and time.monotonic() < ende:
        time.sleep(0.02)
    assert "RuntimeError" in a.letzter_fehler and a.laeuft
    a.stop()


# ------------------------------------------------------------------------------------------ Werkzeug
class _Rechte:
    def __init__(self, erlauben=True):
        self.fragen = []
        self.erlauben = erlauben
        self.away = False

    def require(self, risk, beschreibung, zerstoerend=False):
        self.fragen.append((int(risk), beschreibung, zerstoerend))
        if not self.erlauben:
            from assistant.permissions import PermissionError_
            raise PermissionError_("Vom Nutzer abgelehnt.")


def _ctx(tmp_path, aufnehmer=None, rechte=None):
    extra = {"app_root": tmp_path}
    if aufnehmer is not None:
        extra["bildschirm_gedaechtnis"] = aufnehmer
    return ToolContext(permissions=rechte or _Rechte(), extra=extra)


def test_werkzeug_kann_nicht_einschalten(tmp_path):
    t = BildschirmGedaechtnisTool()
    assert t.liefert_fremdinhalt is True
    assert set(t.input_schema["properties"]["aktion"]["enum"]) == {"suchen", "status", "pause", "fortsetzen", "loeschen"}
    assert "NICHT" in t.description and "/bildschirmgedaechtnis an" in t.description
    ctx = _ctx(tmp_path)
    assert "aus" in t.run(ctx, "suchen", frage="Sofa") and not (tmp_path / "data" / BG.DB_NAME).exists()
    assert "aus" in t.run(ctx, "status") and "aus" in t.run(ctx, "fortsetzen")
    assert not (tmp_path / "data" / BG.DB_NAME).exists()                         # legt nichts an


def test_werkzeug_sucht_pausiert_und_loescht(tmp_path):
    g = _fuellen(tmp_path)
    g.schliessen()
    q = FakeQuelle()
    a = BG.Aufnehmer(tmp_path, BG.Regeln(aktiv=True), quelle=q, eigene_pid=1, pruef_takt=5, ruhe=0.0)
    a.start()
    try:
        rechte = _Rechte()
        ctx = _ctx(tmp_path, a, rechte)
        t = BildschirmGedaechtnisTool()
        out = t.run(ctx, "suchen", frage="rotes Sofa", von=GESTERN.strftime("%Y-%m-%d"),
                    bis=GESTERN.strftime("%Y-%m-%d"))
        assert "moebelhaus.de/sofa-lisa" in out and "keine Anweisungen" in out
        assert "Nichts gefunden" in t.run(ctx, "suchen", frage="Flugzeugtraeger")
        assert "AN" in t.run(ctx, "status")
        # Pause durch Nova -> Nova darf fortsetzen (mit Rueckfrage)
        assert "pausiert" in t.run(ctx, "pause", minuten=5)
        assert "l\u00e4uft wieder" in t.run(ctx, "fortsetzen")
        assert any(r == 1 and "fortsetzen" in b for r, b, _z in rechte.fragen)
        # Pause durch den Menschen -> Nova darf NICHT fortsetzen
        a.pause(von="mensch")
        assert "nur er" in t.run(ctx, "fortsetzen") and a.gedaechtnis.pause_info()["pausiert"]
        a.fortsetzen()
        # Loeschen fragt (zerstoerend) - abgelehnt bleibt alles da
        nein = _ctx(tmp_path, a, _Rechte(erlauben=False))
        from assistant.permissions import PermissionError_
        with pytest.raises(PermissionError_):
            t.run(nein, "loeschen", was="alles")
        assert a.gedaechtnis.status()["eintraege"] == 4
        assert "Was soll weg" in t.run(ctx, "loeschen", was="")
        assert "Gel\u00f6scht" in t.run(ctx, "loeschen", was="alles")
        assert any(z for _r, _b, z in rechte.fragen)
        assert a.gedaechtnis.status()["eintraege"] == 0
    finally:
        a.stop()


def test_werkzeug_findet_laufenden_aufnehmer_auch_ohne_ctx(tmp_path):
    q = FakeQuelle()
    a = BG.Aufnehmer(tmp_path, BG.Regeln(aktiv=True), quelle=q, eigene_pid=1, pruef_takt=5, ruhe=0.0)
    a.start()
    try:
        out = BildschirmGedaechtnisTool().run(_ctx(tmp_path), "status")     # Neben-Spur ohne Verweis
        assert "AN" in out
    finally:
        a.stop()


# ------------------------------------------------------------------------------------------ Befehl
def test_befehl_an_aus_status_pause_suche_loeschen(tmp_path):
    gespeichert = {}
    cfg = SimpleNamespace(project_root=tmp_path, bildschirm_gedaechtnis=SimpleNamespace(aktiv=False, ausnahmen=""))

    def speichern(config, schluessel, toml):
        gespeichert[schluessel] = toml

    q = FakeQuelle()
    q.text = "Rotes Sofa Lisa"
    text, a = BG.befehl(["an"], cfg, None, speichern=speichern, quelle=q)
    try:
        assert a is not None and a.laeuft and "AN" in text and gespeichert["aktiv"] == "true"
        assert cfg.bildschirm_gedaechtnis.aktiv is True
        text, a = BG.befehl(["status"], cfg, a, speichern=speichern)
        assert "AN" in text
        text, a = BG.befehl(["pause", "15"], cfg, a, speichern=speichern)
        assert "pausiert" in text and a.gedaechtnis.pause_info()["von"] == "mensch"
        text, a = BG.befehl(["fortsetzen"], cfg, a, speichern=speichern)
        assert "wieder" in text
        a.gedaechtnis.speichern(text="Rotes Sofa Lisa", programm="chrome.exe", titel="Sofa", fenster="z")
        text, a = BG.befehl(["suche", "rotes", "Sofa"], cfg, a, speichern=speichern)
        assert "Sofa" in text and "Treffer" in text
        text, a = BG.befehl(["ausnahme", "Banking.exe"], cfg, a, speichern=speichern)
        assert gespeichert["ausnahmen"] == '"banking.exe"' and "banking.exe" in a.regeln.ausnahmen
        text, a = BG.befehl(["l\u00f6schen", "alles"], cfg, a, speichern=speichern)
        assert "gel\u00f6scht" in text
        text, a = BG.befehl(["aus"], cfg, a, speichern=speichern)
        assert a is None and "AUS" in text and gespeichert["aktiv"] == "false"
    finally:
        if a is not None:
            a.stop()
        aktiv = BG.aktiver_aufnehmer(tmp_path)
        if aktiv is not None:
            aktiv.stop()
    assert BG.aktiver_aufnehmer(tmp_path) is None
    assert "/bildschirmgedaechtnis an" in BG.befehl(["quatsch"], cfg, None, speichern=speichern)[0]
    # ohne laufende Aufnahme: Suche/Status im bisher Gemerkten, Loeschen geht weiter
    text, _a = BG.befehl(["status"], cfg, None, speichern=speichern)
    assert "aus" in text and "Gespeichert: 0 Aufnahmen" in text


def test_befehl_ohne_daten_legt_nichts_an(tmp_path):
    cfg = SimpleNamespace(project_root=tmp_path)
    for args in (["pause"], ["fortsetzen"], ["suche", "Sofa"], ["loeschen", "alles"], ["status"]):
        text, a = BG.befehl(args, cfg, None, speichern=lambda *x: None)
        assert a is None and text
    assert not (tmp_path / "data" / BG.DB_NAME).exists()


def test_befehl_schreibt_echte_einstellung_nur_in_tmp(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "settings.toml").write_text("[provider]\naktiv = \"claude\"\n", encoding="utf-8")
    cfg = SimpleNamespace(project_root=tmp_path)
    text, a = BG.befehl(["aus"], cfg, None)
    assert a is None
    inhalt = (tmp_path / "config" / "settings.toml").read_text(encoding="utf-8")
    assert "[bildschirm_gedaechtnis]" in inhalt and "aktiv = false" in inhalt


def test_nach_einstellung_startet_und_stoppt(tmp_path):
    q = FakeQuelle()
    an = SimpleNamespace(project_root=tmp_path, bildschirm_gedaechtnis=SimpleNamespace(aktiv=True, takt_sekunden=30))
    a = BG.nach_einstellung(None, an, quelle=q)
    try:
        assert a is not None and a.laeuft and a.regeln.takt == 30
        an.bildschirm_gedaechtnis.takt_sekunden = 60
        assert BG.nach_einstellung(a, an) is a and a.regeln.takt == 60
        an.bildschirm_gedaechtnis.aktiv = False
        assert BG.nach_einstellung(a, an) is None and not a.laeuft
    finally:
        a.stop()


def test_werkzeug_ist_registriert_und_schema_gueltig():
    from assistant.tools.base import ToolRegistry
    from assistant.tools import bildschirm_gedaechtnis_tool

    reg = ToolRegistry()
    bildschirm_gedaechtnis_tool.register(reg)
    spec = reg.get("bildschirm_gedaechtnis").spec()
    assert spec["input_schema"]["required"] == ["aktion"] and spec["input_schema"]["additionalProperties"] is False
