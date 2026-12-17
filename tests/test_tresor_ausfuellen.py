"""Wunschliste 2: Passwort-Tresor fuellt Login-Seiten aus (nie absenden), speichert waehrend Nova laeuft, staerkerer
Schutz (Windows-Huelle, Sperre bei Windows-Sperre, 5 Fehlversuche -> 15 Min.), blindes Tippen nur ins Passwortfeld.
Nur Attrappen: kein echter Browser, kein echtes DPAPI, keine echte Tastatur."""
from __future__ import annotations

import json
import threading
import time

import pytest

from assistant import nova_browser as NB
from assistant import tresor as T
from assistant.permissions import PermissionError_, Risk
from assistant.tools.base import ToolContext
from assistant.tools.browser_tool import BrowserTool
from assistant.tools.tresor_tool import ZugangTool

HAUPT = "superGeheim123"
PW = "PayPal-Geheim!42"


@pytest.fixture
def root(tmp_path):
    (tmp_path / "data").mkdir()
    yield tmp_path
    T.alle_zusperren()
    T.dpapi_zuruecksetzen()
    T.sperr_pruefung_setzen(None)
    T._sperre_ram.clear()


def _xor(d: bytes) -> bytes:
    return bytes(x ^ 0x5A for x in d)


def _fake_dpapi():
    def schuetzen(d):
        return b"K1" + _xor(d)

    def oeffnen(h):
        if not h.startswith(b"K1"):
            raise OSError(13, "DPAPI")
        return _xor(h[2:])
    return schuetzen, oeffnen


def _tresor_mit_paypal(root):
    T.einrichten(root, HAUPT)
    T.eintrag(root, "PayPal", benutzer="kunde@example.com", passwort=PW, url="https://www.paypal.com")


# ------------------------------------------------------------------------------------------- Windows-Huelle (DPAPI)
def test_dpapi_huelle_und_alte_dateien_bleiben_lesbar(root):
    T.einrichten(root, HAUPT)                      # Testlauf: ohne Huelle (wie eine alte Datei)
    T.eintrag(root, "Mail", benutzer="ich", passwort="pw1", url="https://mail.example.com")
    assert not T.ist_umhuellt(root)
    T.zusperren(root)
    T.dpapi_setzen(*_fake_dpapi())
    T.oeffnen(root, HAUPT)                         # alte Datei lesbar ...
    assert T.ist_umhuellt(root)                    # ... und gleich umhuellt
    roh = (root / "data" / "tresor.bin").read_bytes()
    assert roh.startswith(T._DPAPI_KOPF) and b"NOVA-ABGLEICH" not in roh
    T.zusperren(root)
    T.oeffnen(root, HAUPT)
    assert T.liste(root)[0]["dienst"] == "Mail"


def test_dpapi_anderes_konto_zaehlt_nicht_als_fehlversuch(root):
    T.dpapi_setzen(*_fake_dpapi())
    T.einrichten(root, HAUPT)
    T.zusperren(root)
    T.dpapi_setzen(lambda d: d, lambda h: (_ for _ in ()).throw(OSError(13, "anderes Konto")))
    for _ in range(T.FEHL_MAX + 1):
        with pytest.raises(T.TresorFehler, match="anderen Windows-Konto"):
            T.oeffnen(root, HAUPT)
    assert T.gesperrt_noch(root) == 0
    T.dpapi_setzen(None, None)                     # Huelle aus: umhuellte Datei bleibt zu
    with pytest.raises(T.TresorFehler, match="Windows-Konto"):
        T.oeffnen(root, HAUPT)


def test_tragbare_kopie_fuer_neuen_pc(root, tmp_path):
    T.dpapi_setzen(*_fake_dpapi())
    _tresor_mit_paypal(root)
    kopie = T.tragbare_kopie_schreiben(root, tmp_path / "umzug")
    assert not kopie.read_bytes().startswith(T._DPAPI_KOPF)
    neu = tmp_path / "neuer_pc"
    (neu / "data").mkdir(parents=True)
    (neu / "data" / "tresor.bin").write_bytes(kopie.read_bytes())
    T.oeffnen(neu, HAUPT)
    assert T.liste(neu)[0]["dienst"] == "PayPal" and T.ist_umhuellt(neu)
    T.zusperren(neu)


# ------------------------------------------------------------------------------------------- 5 Fehlversuche -> 15 Min.
def test_fuenf_falsche_hauptpasswoerter_sperren_15_minuten(root, monkeypatch):
    T.einrichten(root, HAUPT)
    T.zusperren(root)
    for i in range(1, T.FEHL_MAX):
        with pytest.raises(T.TresorFehler, match=f"Noch {T.FEHL_MAX - i} Versuch"):
            T.oeffnen(root, "falsch" + str(i) * 4)
    with pytest.raises(T.TresorFehler, match="15 Minuten gesperrt"):
        T.oeffnen(root, "falschfalsch")
    with pytest.raises(T.TresorFehler, match="nicht oeffnen"):
        T.oeffnen(root, HAUPT)                     # auch das richtige Passwort wird jetzt nicht geprueft
    (root / "data" / "tresor.sperre").unlink()     # Datei weg -> die Sperre im Speicher gilt weiter
    with pytest.raises(T.TresorFehler, match="nicht oeffnen"):
        T.oeffnen(root, HAUPT)
    echt = time.time()
    monkeypatch.setattr(T.time, "time", lambda: echt + T.FEHL_SPERRE + 5)
    assert "Tresor offen" in T.oeffnen(root, HAUPT)
    assert T.gesperrt_noch(root) == 0 and not (root / "data" / "tresor.sperre").exists()


def test_richtiges_passwort_setzt_zaehler_zurueck(root):
    T.einrichten(root, HAUPT)
    T.zusperren(root)
    with pytest.raises(T.TresorFehler, match="Falsches Haupt-Passwort"):
        T.oeffnen(root, "falschfalsch")
    T.oeffnen(root, HAUPT)
    T.zusperren(root)
    with pytest.raises(T.TresorFehler, match=f"Noch {T.FEHL_MAX - 1} Versuch"):
        T.oeffnen(root, "falschfalsch")


# ------------------------------------------------------------------------------------------- Windows gesperrt -> zu
def test_tresor_schliesst_wenn_windows_gesperrt_wird(root):
    gesperrt = {"ja": False}
    T.sperr_pruefung_setzen(lambda: gesperrt["ja"])
    T.einrichten(root, HAUPT)
    assert T.ist_offen(root)
    gesperrt["ja"] = True
    assert not T.ist_offen(root)                   # beim naechsten Zugriff
    gesperrt["ja"] = False
    T.oeffnen(root, HAUPT)
    gesperrt["ja"] = True
    T.waechter_runde()                             # der Waechter (sonst alle 2 s im Hintergrund)
    assert T._offen == {}


def test_sperr_erkennung_aus_wenn_beim_oeffnen_schon_gesperrt(root):
    T.sperr_pruefung_setzen(lambda: True)          # z.B. Nova laeuft ohne eigenen Desktop: nie "entsperrt"
    T.einrichten(root, HAUPT)
    assert T.ist_offen(root)


def test_zusperren_vergisst_abgeleitete_schluessel(root):
    from assistant import abgleich

    T.einrichten(root, HAUPT)
    assert any(k[0] == HAUPT.encode() for k in abgleich._schluessel_cache)
    T.zusperren(root)
    assert not any(k[0] == HAUPT.encode() for k in abgleich._schluessel_cache)


# ------------------------------------------------------------------------------------------- Streng nach Adresse
@pytest.mark.parametrize("seite,passt", [
    ("https://www.paypal.com/signin", True),
    ("https://paypal.com/signin?x=1#a", True),
    ("https://accounts.paypal.com/login", True),
    ("https://paypal.com.evil.de/signin", False),
    ("https://paypal-login.de/", False),
    ("https://paypal.co/signin", False),               # passt nur ueber den Namen -> nie ausfuellen
    ("https://xn--pypal-4ve.com/signin", False),       # nachgemachtes 'paypal' mit kyrillischem a
    ("http://www.paypal.com/signin", False),           # kein https
    ("https://192.168.0.1/", False), ("https://2130706433/", False), ("https://[::1]/", False),
    ("https://localhost/", False), ("https://intranet/", False),
])
def test_strenge_zuordnung(root, seite, passt):
    _tresor_mit_paypal(root)
    if passt:
        assert T.login_fuer_adresse(root, seite)["passwort"] == PW
    else:
        with pytest.raises(T.TresorFehler):
            T.login_fuer_adresse(root, seite)
    assert all("passwort" not in e for e in T.logins_fuer_adresse(root, seite))


def test_geteilte_hoster_sind_keine_gemeinsame_domain(root):
    T.einrichten(root, HAUPT)
    T.eintrag(root, "Mein Blog", benutzer="ich", passwort="b", url="https://ich.github.io")
    assert T.logins_fuer_adresse(root, "https://ich.github.io/admin")
    assert not T.logins_fuer_adresse(root, "https://angreifer.github.io/admin")
    assert T._domain("x.y.s3.amazonaws.com") == "y.s3.amazonaws.com"


def test_nur_namens_treffer_ergibt_hinweis_statt_ausfuellen(root):
    T.einrichten(root, HAUPT)
    T.eintrag(root, "PayPal", benutzer="k", passwort=PW)           # ohne Adresse
    assert T.nur_namens_treffer(root, "https://paypal.co/signin") == ["PayPal"]
    assert not T.logins_fuer_adresse(root, "https://paypal.co/signin")


# ------------------------------------------------------------------------------------------- Speichern-Vorschlag
def test_speichern_vorschlag_neu_aktualisieren_gleich(root):
    T.einrichten(root, HAUPT)
    v = T.speichern_vorschlag(root, "https://www.example.com/login", "ich@example.com", "pw-1")
    assert v == {"art": "neu", "dienst": "example.com", "benutzer": "ich@example.com", "url": "https://example.com"}
    assert "pw-1" not in json.dumps(v)
    T.zugang_uebernehmen(root, "https://www.example.com/login", v["benutzer"], "pw-1", v["dienst"])
    assert T.speichern_vorschlag(root, "https://example.com/login", "ich@example.com", "pw-1") is None   # schon so da
    v2 = T.speichern_vorschlag(root, "https://login.example.com/", "ich@example.com", "pw-2")
    assert v2["art"] == "aktualisieren" and v2["dienst"] == "example.com"
    assert T.speichern_vorschlag(root, "http://example.com/login", "ich", "pw") is None       # nur https
    T.zusperren(root)
    assert T.speichern_vorschlag(root, "https://neu.example.org/", "ich", "pw") is None       # nur mit offenem Tresor


# ------------------------------------------------------------------------------------------- Blind tippen (Rueckfall)
PWF = {"ok": True, "passwort": True, "typ": "Edit", "pid": 7, "fenster": 99, "eigen": False, "titel": "Login - App"}
TXT = {"ok": True, "passwort": False, "typ": "Edit", "pid": 7, "fenster": 99, "eigen": False}


class FakeW:
    def __init__(self, fokus, eigen_vorne=False):
        self.SKRIPTE: dict = {}
        self.fokus = list(fokus)
        self.eigen_vorne = eigen_vorne
        self.log = []

    def verfuegbar(self):
        return True

    def eigenes_fenster_vorne(self, ki_name="Nova"):
        return self.eigen_vorne

    def ausfuehren(self, skript, args, ki_name="Nova", **k):
        if skript == "tresor_fokus":
            if not self.fokus:
                raise RuntimeError("UIA nicht da")
            return self.fokus.pop(0)
        self.log.append((skript, dict(args)))
        return {"ok": True}


def test_blind_nur_ins_passwortfeld_mit_benutzer_davor():
    w = FakeW([PWF, TXT, PWF])
    assert T.tippe_login({"benutzer": "ich", "passwort": "geheim"}, steuerung=w) is True
    assert w.log == [("tasten", {"aktion": "tasten", "tasten": ["shift", "tab"]}),
                     ("tasten", {"aktion": "tasten", "tasten": ["ctrl", "a"]}),
                     ("tasten", {"aktion": "tippen", "text": "ich"}),
                     ("tasten", {"aktion": "tasten", "tasten": ["tab"]}),
                     ("tasten", {"aktion": "tippen", "text": "geheim"})]
    assert "tresor_fokus" in w.SKRIPTE                       # UIA-Abfrage (nur lesen) wird bereitgestellt
    assert not any("enter" in str(a).lower() for _s, a in w.log)


@pytest.mark.parametrize("w,grund", [
    (FakeW([PWF], eigen_vorne=True), "eigenes Fenster"),
    (FakeW([TXT]), "kein Passwortfeld"),
    (FakeW([]), "nicht sicher pruefen"),
    (FakeW([dict(PWF, eigen=True)]), "eigenem Fenster"),
])
def test_blind_lehnt_ab(w, grund):
    with pytest.raises(T.TresorFehler, match=grund):
        T.tippe_login({"benutzer": "", "passwort": "geheim"}, steuerung=w)
    assert not [x for x in w.log if x[1].get("aktion") == "tippen"]


def test_blind_tippt_passwort_nicht_wenn_fokus_danach_woanders():
    w = FakeW([PWF, TXT, TXT])                                  # nach Tab ist nicht wieder das Passwortfeld vorne
    with pytest.raises(T.TresorFehler, match="NICHT getippt"):
        T.tippe_login({"benutzer": "ich", "passwort": "geheim"}, steuerung=w)
    assert ("tasten", {"aktion": "tippen", "text": "geheim"}) not in w.log


def test_blind_kein_zeilenumbruch():
    w = FakeW([PWF])
    with pytest.raises(T.TresorFehler, match="Zeilenumbruch"):
        T.tippe_login({"benutzer": "", "passwort": "a\nb"}, steuerung=w)
    assert w.log == []


# ------------------------------------------------------------------------------------------- Attrappen Browser
class Perm:
    def __init__(self, nein=False):
        self.aufrufe = []
        self.nein = nein

    def require(self, risk, beschreibung, zerstoerend=False):
        self.aufrufe.append((risk, beschreibung))
        if self.nein:
            raise PermissionError_("Vom Nutzer abgelehnt.")


class LoginBrowser:
    """Verhaelt sich wie NovaBrowser auf einer Login-Seite (ohne echten Browser)."""

    def __init__(self, url="https://www.paypal.com/signin", felder=None, sichtbar=False):
        self.lock = threading.RLock()
        self.cdp = type("C", (), {"ereignisse": [], "dialoge": [], "gesperrt": []})()
        self.url = url
        self.felder = felder if felder is not None else {"art": "beide", "benutzer": "e1", "passwort": "e2", "ziel": ""}
        self.sichtbar = sichtbar
        self.doc = "d1"
        self.gesetzt: dict = {}
        self.log = []
        self.tresor = {}
        self.tresor_sperre = None
        self.offen = True
        self.ziele = {"e3": {"x": 5, "y": 5, "ok": True, "name": "Anmelden", "rolle": "button", "pwform": True},
                      "e4": {"x": 6, "y": 6, "ok": True, "name": "Hilfe", "rolle": "link"},
                      "e1": {"x": 1, "y": 1, "ok": True, "name": "E-Mail", "rolle": "textfeld"},
                      "e2": {"x": 2, "y": 2, "ok": True, "name": "Passwort", "rolle": "textfeld", "geheim": True}}

    def laeuft(self):
        return self.offen

    def starten(self, sichtbar=False):
        self.log.append(("starten", sichtbar))
        self.sichtbar = sichtbar
        self.offen = True

    def beenden(self):
        self.offen = False

    def navigieren(self, url):
        self.log.append(("nav", url))
        self.url = url

    def aktuelle_url(self):
        return self.url

    def login_felder(self):
        return dict(self.felder, url=self.url, doc=self.doc)

    def feld_setzen(self, ref, wert, nur_leer=False, geheim=False):
        ist_pw = ref == "e2"
        if ist_pw != geheim:
            return {"fehler": "falsches_feld"}
        self.log.append(("setzen", ref))
        self.gesetzt[ref] = wert
        return {"ok": True}

    def tresor_einstellen(self, **k):
        self.tresor = k

    def lesen(self, suche="", kurz=False):
        return {"titel": "PayPal", "url": self.url, "elemente": [
            {"ref": "e1", "rolle": "textfeld", "name": "E-Mail", "wert": self.gesetzt.get("e1", ""), "sicht": True},
            {"ref": "e2", "rolle": "textfeld", "name": "Passwort", "geheim": True, "gefuellt": "e2" in self.gesetzt,
             "sicht": True},
            {"ref": "e3", "rolle": "button", "name": "Anmelden", "sicht": True}], "text": ""}

    def ziel(self, ref):
        return self.ziele.get(ref, {"fehler": "ref_alt"})

    def fokus(self, ref, ersetzen=True):
        z = self.ziele.get(ref)
        return dict(z, ok=True, enter="Anmelden", pwform=True) if z else {"fehler": "ref_weg"}

    def maus_klick(self, x, y):
        self.log.append(("klick", x, y))

    def _laden_abwarten(self, start_frist=0.0, max_s=12.0):
        pass

    def neue_seite_pruefen(self):
        return False

    def text_einfuegen(self, text):
        self.log.append(("text", text))

    def taste(self, t):
        self.log.append(("taste", t))

    def js(self, ausdruck, timeout=10.0):
        if ausdruck == "location.href":
            return self.url
        if ausdruck == "N.aktiv()":
            return {"name": "Passwort", "enter": "Anmelden", "pwform": True}
        return {}


def _ctx(root, b, perm=None, **extra):
    return ToolContext(permissions=perm or Perm(), extra={"nova_browser": b, "app_root": str(root), **extra})


def _keine_absende_aktion(b):
    return not [x for x in b.log if x[0] in ("klick", "taste")]


# ------------------------------------------------------------------------------------------- Ausfuellen im Nova-Browser
def test_ausfuellen_setzt_werte_zeigt_fenster_und_klickt_nie(root):
    _tresor_mit_paypal(root)
    b = LoginBrowser()
    perm = Perm()
    out = str(BrowserTool().run(_ctx(root, b, perm), aktion="ausfuellen"))
    assert b.gesetzt == {"e1": "kunde@example.com", "e2": PW}
    i_start = b.log.index(("starten", True))
    assert i_start < b.log.index(("setzen", "e1"))           # ZUERST sichtbar (Neustart laedt neu), dann ausfuellen
    assert PW not in out and "PayPal" in out and "Anmelden" in out and "das mache ich nie" in out
    assert _keine_absende_aktion(b)
    assert perm.aufrufe[0][0] == Risk.MODERATE and "ohne Absenden" in perm.aufrufe[0][1]


def test_nach_dem_ausfuellen_kein_klick_auf_anmelden_und_kein_enter(root):
    _tresor_mit_paypal(root)
    b = LoginBrowser(sichtbar=True)
    ctx = _ctx(root, b)
    BrowserTool().run(ctx, aktion="ausfuellen")
    out = str(BrowserTool().run(ctx, aktion="klicken", ref="e3"))
    assert "Fehler" in out and "dein Mensch selbst" in out
    out = str(BrowserTool().run(ctx, aktion="taste", taste="Enter"))
    assert "Fehler" in out
    out = str(BrowserTool().run(ctx, aktion="tippen", ref="e1", text="x", enter=True))
    assert "Fehler" in out
    assert _keine_absende_aktion(b)
    BrowserTool().run(ctx, aktion="klicken", ref="e4")        # "Hilfe" ist kein Absenden - erlaubt
    assert ("klick", 6.0, 6.0) in b.log
    b.url = "https://www.paypal.com/myaccount"              # neue Seite (der Mensch hat sich angemeldet)
    BrowserTool().run(ctx, aktion="klicken", ref="e3")
    assert ("klick", 5.0, 5.0) in b.log


@pytest.mark.parametrize("url,felder,grund", [
    ("https://paypal.com.evil.de/signin", None, "kein Login"),
    ("http://www.paypal.com/signin", None, "https"),
    ("https://www.paypal.com/signup", {"art": "mehrere"}, "Registrierung"),
    ("https://www.paypal.com/signin", {"art": "beide", "benutzer": "e1", "passwort": "e2",
                                       "ziel": "https://sammler.example.net/x"}, "andere Adresse"),
    ("https://www.paypal.com/", {"art": ""}, "kein Anmeldefeld"),
])
def test_ausfuellen_lehnt_ab(root, url, felder, grund):
    _tresor_mit_paypal(root)
    b = LoginBrowser(url=url, felder=felder)
    out = str(BrowserTool().run(_ctx(root, b), aktion="ausfuellen"))
    assert grund in out and b.gesetzt == {} and PW not in out


def test_ausfuellen_tresor_zu(root):
    _tresor_mit_paypal(root)
    T.zusperren(root)
    b = LoginBrowser()
    out = str(BrowserTool().run(_ctx(root, b), aktion="ausfuellen"))
    assert "Tresor ist zu" in out and b.gesetzt == {}


def test_zweistufig_erst_benutzer(root):
    _tresor_mit_paypal(root)
    b = LoginBrowser(felder={"art": "benutzer", "benutzer": "e1", "passwort": "", "ziel": ""}, sichtbar=True)
    out = str(BrowserTool().run(_ctx(root, b), aktion="ausfuellen"))
    assert b.gesetzt == {"e1": "kunde@example.com"} and "Weiter" in out and "automatisch" in out
    b.felder = {"art": "passwort", "benutzer": "", "passwort": "e2", "ziel": ""}
    b.url = "https://www.paypal.com/signin/password"
    erg = NB.tresor_ausfuellen(b, root, nur_leere=True, sichtbar_machen=False)
    assert erg["ok"] and b.gesetzt["e2"] == PW and PW not in erg["meldung"]


def test_automatisch_nach_dem_oeffnen(root):
    _tresor_mit_paypal(root)
    b = LoginBrowser(sichtbar=True)
    out = str(BrowserTool().run(_ctx(root, b), aktion="oeffnen", url="https://www.paypal.com/signin"))
    assert b.gesetzt.get("e2") == PW and "Tresor:" in out and PW not in out
    assert _keine_absende_aktion(b)


def test_oeffnen_einer_login_seite_startet_gleich_sichtbar(root):
    _tresor_mit_paypal(root)
    b = LoginBrowser(sichtbar=False)
    b.offen = False
    BrowserTool().run(_ctx(root, b), aktion="oeffnen", url="https://www.paypal.com/signin")
    assert b.log.index(("starten", True)) < b.log.index(("nav", "https://www.paypal.com/signin"))
    assert ("starten", False) not in b.log                 # kein unsichtbarer Umweg (spart einen Neustart)
    b2 = LoginBrowser(url="https://www.wikipedia.org/", sichtbar=False)
    b2.offen = False
    BrowserTool().run(_ctx(root, b2), aktion="oeffnen", url="https://de.wikipedia.org/wiki/Login")
    assert ("starten", False) in b2.log and ("starten", True) not in b2.log   # kein Tresor-Login -> unsichtbar


def test_automatisch_aus_nur_hinweis(root):
    _tresor_mit_paypal(root)
    b = LoginBrowser(sichtbar=True)
    cfg = type("Cfg", (), {"tresor": type("Tr", (), {"auto_ausfuellen": False, "speichern_anbieten": True})(),
                           "project_root": str(root)})()
    out = str(BrowserTool().run(_ctx(root, b, config=cfg), aktion="lesen"))
    assert b.gesetzt == {} and "ausfuellen" in out and "PayPal" in out


def test_hinweis_wenn_tresor_zu(root):
    _tresor_mit_paypal(root)
    T.zusperren(root)
    b = LoginBrowser(sichtbar=True)
    out = str(BrowserTool().run(_ctx(root, b), aktion="lesen"))
    assert "Tresor ist zu" in out and b.gesetzt == {}


def test_ohne_tresor_ordner_keine_tresor_arbeit():
    b = LoginBrowser(sichtbar=True)
    out = str(BrowserTool().run(ToolContext(permissions=Perm(), extra={"nova_browser": b}), aktion="lesen"))
    assert "Tresor" not in out and b.gesetzt == {}


def test_auto_ausfuellen_abgelehnt(root):
    _tresor_mit_paypal(root)
    b = LoginBrowser(sichtbar=True)
    out = str(BrowserTool().run(_ctx(root, b, Perm(nein=True)), aktion="lesen"))
    assert "nicht erlaubt" in out and b.gesetzt == {}


# ------------------------------------------------------------------------------------------- Platzhalter
def test_platzhalter_passwort_nur_ins_passwortfeld(root):
    _tresor_mit_paypal(root)
    b = LoginBrowser(sichtbar=True)
    ctx = _ctx(root, b)
    out = str(BrowserTool().run(ctx, aktion="tippen", ref="e2", text="{{tresor:passwort}}"))
    assert b.gesetzt == {"e2": PW} and PW not in out and "aus dem Tresor" in out
    b.gesetzt.clear()
    b.tresor_sperre = None
    out = str(BrowserTool().run(ctx, aktion="tippen", ref="e1", text="{{tresor:passwort}}"))
    assert "nur in ein Passwortfeld" in out and b.gesetzt == {}
    out = str(BrowserTool().run(ctx, aktion="tippen", ref="e2", text="{{tresor:passwort}}", enter=True))
    assert "kein Enter" in out and b.gesetzt == {}
    out = str(BrowserTool().run(ctx, aktion="tippen", ref="e1", text="x {{tresor:passwort}}"))
    assert "allein" in out and not [x for x in b.log if x == ("text", "x " + PW)]


def test_platzhalter_auf_fremder_seite(root):
    _tresor_mit_paypal(root)
    b = LoginBrowser(url="https://paypal.com.evil.de/signin", sichtbar=True)
    out = str(BrowserTool().run(_ctx(root, b), aktion="tippen", ref="e2", text="{{tresor:passwort}}"))
    assert "Fehler" in out and b.gesetzt == {}


# ------------------------------------------------------------------------------------------- zugang einloggen
def test_einloggen_nimmt_den_nova_browser_wenn_er_die_seite_zeigt(root):
    _tresor_mit_paypal(root)
    b = LoginBrowser(sichtbar=True)
    blind = {}
    ctx = _ctx(root, b, tresor_filler=lambda d: blind.update(d) or True)
    out = ZugangTool().run(ctx, "einloggen", dienst="PayPal")
    assert b.gesetzt["e2"] == PW and blind == {} and PW not in out and "Anmelden" in out


def test_einloggen_blind_wenn_der_browser_woanders_ist(root):
    _tresor_mit_paypal(root)
    b = LoginBrowser(url="https://www.wikipedia.org/", sichtbar=True)
    blind = {}
    perm = Perm()
    ctx = _ctx(root, b, perm, tresor_filler=lambda d: blind.update(d) or True)
    out = ZugangTool().run(ctx, "einloggen", dienst="PayPal")
    assert blind.get("passwort") == PW and PW not in out and b.gesetzt == {}
    assert perm.aufrufe[-1][0] == Risk.DANGEROUS and "Passwortfeld" in perm.aufrufe[-1][1]


def test_einloggen_blind_ablehnung_kommt_als_meldung(root):
    _tresor_mit_paypal(root)

    def filler(d):
        raise T.TresorFehler("Ausgewaehlt ist kein Passwortfeld.")
    out = ZugangTool().run(ToolContext(permissions=Perm(), extra={"app_root": str(root), "tresor_filler": filler}),
                           "einloggen", dienst="PayPal")
    assert "kein Passwortfeld" in out and PW not in out


# ------------------------------------------------------------------------------------------- CDP: Meldungen der Seite
class FakeWS:
    def __init__(self, vorher=None, antworten=None):
        self.gesendet = []
        self.eingang = list(vorher or [])
        self.antworten = antworten or {}

    def senden(self, text):
        m = json.loads(text)
        self.gesendet.append(m)
        self.eingang.append({"id": m["id"], "result": self.antworten.get(m["method"], {})})

    def empfangen(self, timeout=None):
        if not self.eingang:
            raise TimeoutError("leer")
        return json.dumps(self.eingang.pop(0))

    def schliessen(self):
        pass


def _bindung(payload: dict, name=NB.BINDING) -> dict:
    return {"method": "Runtime.bindingCalled", "params": {"name": name, "payload": json.dumps(payload),
                                                          "executionContextId": 3}}


def test_cdp_meldungen_gehen_nie_in_die_ereignisliste():
    ws = FakeWS(vorher=[
        _bindung({"typ": "login", "url": "https://x.example.com/", "benutzer": "ich", "passwort": "pw9"}),
        _bindung({"typ": "felder", "url": "https://x.example.com/"}),
        _bindung({"typ": "benutzer", "url": "https://x.example.com/", "benutzer": "ich"}),
        _bindung({"typ": "login", "url": "https://x.example.com/", "passwort": "fremd"}, name="andereBindung"),
    ])
    cdp = NB.Cdp(ws)
    cdp.befehl("Page.enable")
    assert [a["passwort"] for a in cdp.anmeldungen] == ["pw9"]
    assert cdp.felder_neu == "https://x.example.com/" and cdp.benutzer_eingaben[0][1] == "ich"
    assert "pw9" not in json.dumps(list(cdp.ereignisse))


def test_dialoge_des_menschen_bleiben_stehen_bis_nova_selbst_arbeitet():
    dialog = {"method": "Page.javascriptDialogOpening", "params": {"type": "confirm", "message": "Wirklich?"}}
    ws = FakeWS()
    cdp = NB.Cdp(ws)
    cdp.dialoge_stehen_lassen = True
    cdp._ereignis(dialog)
    assert not [m for m in ws.gesendet if m["method"] == "Page.handleJavaScriptDialog"] and cdp.dialog_wartet
    cdp.dialoge_stehen_lassen = False
    cdp.befehl("Runtime.evaluate", {})                     # Nova arbeitet wieder: wie frueher beantworten
    assert [m for m in ws.gesendet if m["method"] == "Page.handleJavaScriptDialog"]
    cdp.dialog_wartet.append(dialog)
    cdp._ereignis({"method": "Page.javascriptDialogClosed", "params": {}})   # Mensch hat selbst geantwortet
    assert cdp.dialog_wartet == []


def test_start_richtet_abfang_nur_in_novas_welt_ein(tmp_path):
    ws = FakeWS(antworten={"Browser.getVersion": {"userAgent": "Mozilla/5.0 Chrome/140.0"}})

    class Proc:
        def poll(self):
            return 0

    def starten(argumente, **k):
        (tmp_path / "p" / "DevToolsActivePort").write_text("54321\n/x", encoding="utf-8")
        return Proc()

    def http(url):
        if url.endswith("/json/list"):
            return json.dumps([{"type": "page", "id": "T1", "webSocketDebuggerUrl": "ws://127.0.0.1:54321/devtools/page/T1"}])
        raise OSError("nein")

    b = NB.NovaBrowser(tmp_path / "p", browser_exe=lambda: "C:/edge.exe", starten=starten, http_holen=http,
                       verbinden=lambda url: ws)
    b.starten(sichtbar=False)
    bindung = [m for m in ws.gesendet if m["method"] == "Runtime.addBinding"]
    skript = [m for m in ws.gesendet if m["method"] == "Page.addScriptToEvaluateOnNewDocument"]
    assert bindung and bindung[0]["params"] == {"name": NB.BINDING, "executionContextName": NB.WELT}
    assert skript and skript[0]["params"]["worldName"] == NB.WELT and "isTrusted" in skript[0]["params"]["source"]
    assert not [m for m in ws.gesendet if m["method"] == "Runtime.enable"]   # kein Automatisierungs-Merkmal
    assert b._lauscher is None                                               # unsichtbar: kein Lauscher


def _lausch_browser(root, ws, fragen, sichtbar=True):
    b = NB.NovaBrowser(root / "data" / "nb")
    b.cdp = NB.Cdp(ws)
    b.sichtbar = sichtbar
    b._kontext = 1
    b.hintergrund = lambda fn, *a: fn(*a)                  # im Test sofort statt im Hintergrund
    b.tresor_einstellen(root=str(root), fragen=fragen, auto=True, speichern=True)
    return b


def test_lauscher_bietet_speichern_an_ohne_passwort_in_der_frage(root, caplog):
    T.einrichten(root, HAUPT)
    gefragt = []
    ws = FakeWS(vorher=[_bindung({"typ": "benutzer", "url": "https://login.example.com/", "benutzer": "ich@x.de"}),
                        _bindung({"typ": "login", "url": "https://login.example.com/pw", "benutzer": "",
                                  "passwort": "Neu-Geheim-7"})])
    b = _lausch_browser(root, ws, lambda info: gefragt.append(info) or True)
    b.lauscher_runde()
    assert gefragt == [{"art": "neu", "dienst": "example.com", "benutzer": "ich@x.de",
                        "url": "https://login.example.com"}]
    g = T.login_fuer_adresse(root, "https://login.example.com/")
    assert g["passwort"] == "Neu-Geheim-7" and g["benutzer"] == "ich@x.de"
    assert "Neu-Geheim-7" not in caplog.text


def test_lauscher_speichert_nicht_bei_nein_unsichtbar_oder_tresor_zu(root):
    T.einrichten(root, HAUPT)
    login = _bindung({"typ": "login", "url": "https://example.com/", "benutzer": "a", "passwort": "p1"})
    b = _lausch_browser(root, FakeWS(vorher=[login]), lambda info: False)
    b.lauscher_runde()
    gefragt = []
    b2 = _lausch_browser(root, FakeWS(vorher=[login]), lambda info: gefragt.append(info) or True, sichtbar=False)
    b2.cdp.befehl("Page.enable")                            # Meldung kommt an, aber unsichtbar -> verworfen
    b2.anmeldungen_verarbeiten()
    assert gefragt == [] and not b2.cdp.anmeldungen
    T.zusperren(root)
    b3 = _lausch_browser(root, FakeWS(vorher=[login]), lambda info: gefragt.append(info) or True)
    b3.lauscher_runde()
    assert gefragt == []
    T.oeffnen(root, HAUPT)
    assert T.liste(root) == []


def test_lauscher_fuellt_login_felder_automatisch_aus(root):
    _tresor_mit_paypal(root)
    ws = FakeWS(vorher=[_bindung({"typ": "felder", "url": "https://www.paypal.com/signin"})])
    b = _lausch_browser(root, ws, None)
    gesetzt = {}
    b.aktuelle_url = lambda: "https://www.paypal.com/signin"
    b.login_felder = lambda: {"art": "passwort", "passwort": "e7", "benutzer": "", "ziel": "", "passwort_voll": False}
    b.feld_setzen = lambda ref, wert, nur_leer=False, geheim=False: (gesetzt.update({ref: (wert, nur_leer, geheim)})
                                                                     or {"ok": True})
    b.lauscher_runde()
    assert gesetzt == {"e7": (PW, True, True)}              # nur leere Felder, nur ins Passwortfeld
    assert NB.absenden_gesperrt(b, "https://www.paypal.com/signin#x")


def test_lauscher_wartet_wenn_nova_selbst_arbeitet(root):
    T.einrichten(root, HAUPT)
    ws = FakeWS(vorher=[_bindung({"typ": "login", "url": "https://example.com/", "benutzer": "a", "passwort": "p"})])
    b = _lausch_browser(root, ws, lambda info: True)
    fertig = threading.Event()

    def halten():
        with b.lock:
            fertig.wait(2)
    t = threading.Thread(target=halten)
    t.start()
    time.sleep(0.05)
    b.lauscher_runde()                                      # Werkzeug haelt die Sperre: nichts lesen
    assert len(ws.eingang) == 1
    fertig.set()
    t.join(2)


def test_login_knopf_erkennung():
    assert NB.ist_login_knopf("Anmelden") and NB.ist_login_knopf("Weiter") and NB.ist_login_knopf("Sign in")
    assert NB.ist_login_knopf("Einloggen") and NB.ist_login_knopf("Log in")
    assert not NB.ist_login_knopf("Passwort vergessen?") and not NB.ist_login_knopf("Hilfe")
    assert NB.sieht_nach_login_aus("https://www.paypal.com/signin") and not NB.sieht_nach_login_aus("https://x.de/preise")
    # Echte Seiten 17.12.2026: Amazon meldet sich inzwischen unter /ax/claim an
    assert NB.sieht_nach_login_aus("https://www.amazon.de/ax/claim?arb=1")


def test_lauscher_fasst_fremde_seiten_gar_nicht_an(root):
    _tresor_mit_paypal(root)
    ws = FakeWS(vorher=[_bindung({"typ": "felder", "url": "https://www.example.org/login"})])
    b = _lausch_browser(root, ws, None)
    angefasst = []
    b.aktuelle_url = lambda: angefasst.append("url") or "https://www.example.org/login"
    b.login_felder = lambda: angefasst.append("felder") or {}
    b.lauscher_runde()
    assert angefasst == []
