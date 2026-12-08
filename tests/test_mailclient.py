"""Mail-Client Stufe 1 (nur Lesen): Presets/Parsing/Konten-Speicher sind rein; die IMAP-Zugriffe
werden mit einem Fake-IMAP getestet (kein Netz). Sicherheitsgrenze: Passwort nie in der Ausgabe."""
from assistant import mailclient
from assistant.config import load_config


# ------------------------------------------------------------------ Presets / Konten
def test_preset_bekannt_und_unbekannt():
    assert mailclient.preset_fuer("a@gmx.de")["host"] == "imap.gmx.net"
    assert mailclient.preset_fuer("a@gmail.com")["host"] == "imap.gmail.com"
    p = mailclient.preset_fuer("a@meinefirma.xyz")
    assert p["host"] == "imap.meinefirma.xyz" and p["port"] == 993


def test_konto_anlegen_laden_entfernen(tmp_path):
    k = mailclient.konto_hinzufuegen(tmp_path, "max@gmx.de", "geheim", name="GMX")
    assert k["host"] == "imap.gmx.net" and k["user"] == "max@gmx.de" and k["id"]
    konten = mailclient.konten_laden(tmp_path)
    assert len(konten) == 1 and konten[0]["passwort"] == "geheim"
    # oeffentlich() entfernt das Passwort
    assert "passwort" not in mailclient.oeffentlich(konten[0])
    assert mailclient.konto_entfernen(tmp_path, k["id"]) is True
    assert mailclient.konten_laden(tmp_path) == []


def test_konto_anlegen_prueft_eingaben(tmp_path):
    import pytest
    with pytest.raises(ValueError):
        mailclient.konto_hinzufuegen(tmp_path, "keine-mail", "pw")
    with pytest.raises(ValueError):
        mailclient.konto_hinzufuegen(tmp_path, "a@b.de", "")


# ------------------------------------------------------------------ Parsing (rein)
def test_parse_liste_liest_koepfe_und_flags():
    kopf = (b"From: Alice <alice@example.com>\r\nSubject: =?UTF-8?B?SGFsbG8=?=\r\n"
            b"Date: Mon, 01 Dec 2026 10:00:00 +0000\r\n\r\n")
    resp = [(b"1 (UID 7 FLAGS (\\Seen) BODY[HEADER.FIELDS (FROM SUBJECT DATE)] {80}", kopf), b")"]
    liste = mailclient._parse_liste(resp)
    assert len(liste) == 1
    assert liste[0]["uid"] == "7" and liste[0]["gelesen"] is True
    assert liste[0]["von"].startswith("Alice") and liste[0]["betreff"] == "Hallo"
    assert liste[0]["datum"] == "01.12.2026 10:00"


def test_html_zu_text():
    t = mailclient._html_zu_text("<p>Hallo<br>Welt</p><script>böse()</script>")
    assert "Hallo" in t and "Welt" in t and "böse" not in t


# ------------------------------------------------------------------ IMAP mit Fake
class FakeIMAP:
    def __init__(self):
        self.selected = None
        self.readonly = None
    def select(self, ordner, readonly=False):
        self.selected = ordner; self.readonly = readonly; return ("OK", [b"2"])
    def uid(self, befehl, *args):
        if befehl.upper() == "SEARCH":
            return ("OK", [b"1 2"])
        if befehl.upper() == "FETCH":
            spezi = args[1] if len(args) > 1 else ""
            if "HEADER" in spezi:
                k1 = b"From: A <a@x.de>\r\nSubject: Alt\r\nDate: Mon, 01 Dec 2026 09:00:00 +0000\r\n\r\n"
                k2 = b"From: B <b@x.de>\r\nSubject: Neu\r\nDate: Mon, 01 Dec 2026 12:00:00 +0000\r\n\r\n"
                return ("OK", [(b"1 (UID 1 FLAGS () BODY[] {1}", k1), b")",
                               (b"2 (UID 2 FLAGS (\\Seen) BODY[] {1}", k2), b")"])
            voll = (b"From: B <b@x.de>\r\nSubject: Neu\r\nDate: Mon, 01 Dec 2026 12:00:00 +0000\r\n"
                    b"Content-Type: text/plain; charset=utf-8\r\n\r\nHallo Welt, dein Code 445566.")
            return ("OK", [(b"2 (UID 2 BODY[] {1}", voll), b")"])
        return ("OK", [b""])
    def list(self):
        return ("OK", [b'(\\HasNoChildren) "/" "INBOX"', b'(\\HasNoChildren) "/" "Sent"'])
    def login(self, user, pw):
        return ("OK", [b""])
    def logout(self):
        return ("BYE", [b""])


def test_nachrichten_neueste_zuerst_readonly():
    fake = FakeIMAP()
    liste = mailclient.nachrichten({"host": "x"}, "INBOX", 25, verbinden=lambda k: fake)
    assert fake.readonly is True   # nie als gelesen markieren
    assert [m["betreff"] for m in liste] == ["Neu", "Alt"]   # neueste zuerst


def test_nachricht_volltext():
    m = mailclient.nachricht({"host": "x"}, "2", "INBOX", verbinden=lambda k: FakeIMAP())
    assert m["betreff"] == "Neu" and "Hallo Welt" in m["text"] and m["von"].startswith("B")


def test_ordner_namen():
    assert mailclient.ordner({"host": "x"}, verbinden=lambda k: FakeIMAP()) == ["INBOX", "Sent"]


def test_test_verbindung_ok_und_fehler():
    assert mailclient.test_verbindung({"host": "x"}, verbinden=lambda k: FakeIMAP())["ok"] is True

    def kaputt(k):
        raise OSError("AUTHENTICATIONFAILED")
    r = mailclient.test_verbindung({"host": "x"}, verbinden=kaputt)
    assert r["ok"] is False and "App-Passwort" in r["error"]


# ------------------------------------------------------------------ Controller
def test_controller_mail(tmp_path, monkeypatch):
    from assistant.app.controller import AppController

    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    ctl = AppController(cfg, lambda *_: None)
    try:
        # Hinzufuegen: Verbindungstest nicht uebers Netz
        monkeypatch.setattr(mailclient, "test_verbindung", lambda k, verbinden=None: {"ok": True})
        z = ctl.mail_konto_hinzufuegen(adresse="max@gmx.de", passwort="pw", name="GMX")
        assert z["ok"] and z["test"]["ok"] and z["neu"]
        # Konten werden OHNE Passwort geliefert
        assert all("passwort" not in k for k in z["konten"])
        kid = z["konten"][0]["id"]
        # Nachrichten + OTP aus dem Betreff
        monkeypatch.setattr(mailclient, "nachrichten",
                            lambda konto, ordner="INBOX", anzahl=25: [{"uid": "2", "betreff": "Dein Code: 123456", "von": "x", "datum": "", "gelesen": False}])
        n = ctl.mail_nachrichten(kid)
        assert n["ok"] and n["nachrichten"][0]["otp"] == "123456"
    finally:
        ctl.shutdown()


def test_controller_mail_scam_vorwarnung(tmp_path, monkeypatch):
    """Eingehende Mails werden automatisch auf Betrug/Phishing vorgewarnt - in der Liste (Betreff/Absender)
    und beim Oeffnen (Volltext, mit Gruenden). Nur melden: nichts wird geloescht/verschoben."""
    from assistant.app.controller import AppController

    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    ctl = AppController(cfg, lambda *_: None)
    try:
        monkeypatch.setattr(mailclient, "test_verbindung", lambda k, verbinden=None: {"ok": True})
        z = ctl.mail_konto_hinzufuegen(adresse="max@gmx.de", passwort="pw", name="GMX")
        kid = z["konten"][0]["id"]

        # Liste: auffaelliger Betreff wird vorgewarnt, harmloser nicht.
        monkeypatch.setattr(mailclient, "nachrichten", lambda konto, ordner="INBOX", anzahl=25: [
            {"uid": "1", "betreff": "Herzlichen Glueckwunsch, Sie haben gewonnen!", "von": "lotto@win.top",
             "datum": "", "gelesen": False},
            {"uid": "2", "betreff": "Mittagessen morgen?", "von": "Anna <anna@firma.de>",
             "datum": "", "gelesen": False},
        ])
        liste = ctl.mail_nachrichten(kid)["nachrichten"]
        assert liste[0].get("scam") in ("verdaechtig", "warnung")
        assert "scam" not in liste[1]

        # Volltext: klares Phishing -> warnung + Details; harmlose Mail -> keine Warnung.
        def fake_nachricht(konto, uid, ordner="INBOX"):
            if uid == "9":
                return {"uid": uid, "von": "PayPal <x@paypal-login.top>", "an": "max@gmx.de",
                        "betreff": "Ihr Konto wurde gesperrt",
                        "text": "Bestaetigen Sie Ihr Passwort unter http://paypal-login.top, "
                                "sonst wird Ihr Konto geschlossen."}
            return {"uid": uid, "von": "Anna <anna@firma.de>", "an": "max@gmx.de",
                    "betreff": "Mittagessen morgen?", "text": "Treffen wir uns um 12 beim Italiener? LG Anna"}
        monkeypatch.setattr(mailclient, "nachricht", fake_nachricht)

        phish = ctl.mail_nachricht(kid, "9")
        assert phish["scam"] == "warnung" and phish["scam_details"]["signale"]
        harmlos = ctl.mail_nachricht(kid, "5")
        assert "scam" not in harmlos and "scam_details" not in harmlos
    finally:
        ctl.shutdown()


# ================================================================== Stufe 2: Senden / Aufraeumen
def _msg(roh: str):
    from email import message_from_string
    return message_from_string(roh)


# ------------------------------------------------------------------ Einschaetzung (rein)
def test_ist_werbung_erkennt_massenmail():
    assert mailclient.ist_werbung(_msg(
        "From: Shop <service@shop.de>\r\nSubject: Angebot\r\nList-Unsubscribe: <http://x>\r\n\r\n")) is True
    assert mailclient.ist_werbung(_msg(
        "From: noreply@bank.de\r\nSubject: Hinweis\r\n\r\n")) is True
    assert mailclient.ist_werbung(_msg(
        "From: Verteiler <x@y.de>\r\nPrecedence: bulk\r\nSubject: Info\r\n\r\n")) is True
    # echte, persoenliche Mail -> keine Werbung
    assert mailclient.ist_werbung(_msg(
        "From: Anna <anna@firma.de>\r\nSubject: Mittagessen?\r\n\r\n")) is False


def test_wichtig_erkennt_persoenlich_mit_signalwort():
    amt = _msg("From: Amt <sachbearbeiter@amt.de>\r\nTo: max@gmx.de\r\nSubject: Ihre Rechnung - Frist\r\n\r\n")
    assert mailclient.ist_wichtig(amt, "max@gmx.de") is True
    # Newsletter ist nie "wichtig", auch mit Reizwort im Betreff
    newsletter = _msg("From: Shop <news@shop.de>\r\nList-Unsubscribe: <http://x>\r\nSubject: Rechnung sparen\r\n\r\n")
    assert mailclient.ist_wichtig(newsletter, "max@gmx.de") is False


class FakeIMAPFlags:
    def select(self, ordner, readonly=False):
        return ("OK", [b"2"])
    def uid(self, befehl, *args):
        if befehl.upper() == "SEARCH":
            return ("OK", [b"1 2"])
        if befehl.upper() == "FETCH":
            werbung = (b"From: Shop <news@shop.de>\r\nSubject: Rabatt\r\nList-Unsubscribe: <http://x>\r\n"
                       b"Date: Mon, 01 Dec 2026 09:00:00 +0000\r\n\r\n")
            wichtig = (b"From: Amt <s@amt.de>\r\nTo: max@gmx.de\r\nSubject: Ihre Rechnung Frist\r\n"
                       b"Date: Mon, 01 Dec 2026 12:00:00 +0000\r\n\r\n")
            return ("OK", [(b"1 (UID 1 FLAGS () BODY[] {1}", werbung), b")",
                           (b"2 (UID 2 FLAGS () BODY[] {1}", wichtig), b")"])
        return ("OK", [b""])
    def logout(self):
        return ("BYE", [b""])


def test_nachrichten_kennzeichnet_werbung_und_wichtig():
    liste = mailclient.nachrichten({"email": "max@gmx.de", "host": "x"}, "INBOX", 25,
                                   verbinden=lambda k: FakeIMAPFlags())
    nach_uid = {m["uid"]: m for m in liste}
    assert nach_uid["1"]["werbung"] is True and nach_uid["1"]["wichtig"] is False
    assert nach_uid["2"]["wichtig"] is True and nach_uid["2"]["werbung"] is False


# ------------------------------------------------------------------ Senden (Fake-SMTP)
class FakeSMTP:
    def __init__(self):
        self.sent = []
        self.eingeloggt = None
    def login(self, user, pw):
        self.eingeloggt = (user, pw)
    def send_message(self, msg):
        self.sent.append(msg)
    def quit(self):
        pass


def test_senden_baut_und_schickt():
    fake = FakeSMTP()
    konto = {"email": "max@gmx.de", "name": "Max", "smtp_host": "mail.gmx.net",
             "user": "max@gmx.de", "passwort": "pw"}
    r = mailclient.senden(konto, "a@b.de, c@d.de", "Hallo", "Text hier", cc="e@f.de",
                          verbinden=lambda k: fake)
    assert r["ok"] is True
    assert r["an"] == ["a@b.de", "c@d.de"] and r["cc"] == ["e@f.de"]
    assert len(fake.sent) == 1
    msg = fake.sent[0]
    assert msg["Subject"] == "Hallo"
    assert "max@gmx.de" in msg["From"] and msg["To"] == "a@b.de, c@d.de" and msg["Cc"] == "e@f.de"
    assert "Text hier" in msg.get_content()
    assert "pw" not in str(r)          # Passwort nie in der Antwort


def test_senden_ohne_empfaenger_oder_smtp():
    assert mailclient.senden({"email": "x@y.de", "smtp_host": "h"}, "keine-adresse", "B", "T",
                             verbinden=lambda k: FakeSMTP())["ok"] is False
    assert mailclient.senden({"email": "x@y.de"}, "a@b.de", "B", "T",
                             verbinden=lambda k: FakeSMTP())["ok"] is False   # kein SMTP hinterlegt


def test_senden_meldet_netzfehler():
    def kaputt(k):
        raise OSError("timed out")
    r = mailclient.senden({"email": "x@y.de", "smtp_host": "h"}, "a@b.de", "B", "T", verbinden=kaputt)
    assert r["ok"] is False and "Zeit" in r["error"]


def test_entwurf_baut_vorschau_ohne_senden():
    e = mailclient.entwurf({"email": "x@y.de"}, ["a@b.de"], "Betreff", "Inhalt", cc="c@d.de")
    assert e["von"] == "x@y.de" and e["an"] == ["a@b.de"] and e["cc"] == ["c@d.de"]
    assert e["betreff"] == "Betreff" and e["text"] == "Inhalt"


# ------------------------------------------------------------------ Aufraeumen (Fake-IMAP, schreibend)
class FakeIMAPWrite:
    def __init__(self):
        self.calls = []
        self.selected = None
    def select(self, ordner, readonly=False):
        self.selected = (ordner, readonly)
        return ("OK", [b"2"])
    def uid(self, befehl, *args):
        self.calls.append((befehl.upper(), args))
        return ("OK", [b""])
    def expunge(self):
        self.calls.append(("EXPUNGE", ()))
        return ("OK", [b""])
    def list(self):
        return ("OK", [b'(\\HasNoChildren) "/" "INBOX"', b'(\\HasNoChildren) "/" "Trash"'])
    def logout(self):
        return ("BYE", [b""])


def test_verschieben_kopiert_markiert_expunged():
    fake = FakeIMAPWrite()
    r = mailclient.verschieben({"host": "x"}, ["1", "2"], "Archiv", verbinden=lambda k: fake)
    assert r["ok"] and r["verschoben"] == 2 and r["ziel"] == "Archiv"
    assert fake.selected == ("INBOX", False)          # NICHT readonly - wir veraendern
    assert [c[0] for c in fake.calls] == ["COPY", "STORE", "EXPUNGE"]
    assert fake.calls[0] == ("COPY", ("1,2", "Archiv"))
    assert fake.calls[1][1] == ("1,2", "+FLAGS", r"(\Deleted)")


def test_in_papierkorb_findet_trash():
    fake = FakeIMAPWrite()
    r = mailclient.in_papierkorb({"host": "x"}, ["5"], verbinden=lambda k: fake)
    assert r["ok"] and r["ziel"] == "Trash"
    assert fake.calls[0] == ("COPY", ("5", "Trash"))


def test_verschieben_ohne_uids_macht_nichts():
    assert mailclient.verschieben({"host": "x"}, [], "Archiv", verbinden=lambda k: FakeIMAPWrite()) == \
        {"ok": True, "verschoben": 0}


# ------------------------------------------------------------------ Controller Stufe 2
def test_controller_mail_entwurf_senden_aufraeumen(tmp_path, monkeypatch):
    from assistant.app.controller import AppController

    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    ctl = AppController(cfg, lambda *_: None)
    try:
        monkeypatch.setattr(mailclient, "test_verbindung", lambda k, verbinden=None: {"ok": True})
        z = ctl.mail_konto_hinzufuegen(adresse="max@gmx.de", passwort="pw", name="GMX")
        kid = z["konten"][0]["id"]
        # Entwurf (nichts gesendet)
        e = ctl.mail_entwurf(kid, an="a@b.de", betreff="Hi", text="Text")
        assert e["ok"] and e["an"] == ["a@b.de"] and e["betreff"] == "Hi"
        # Senden (SMTP gefaked)
        gesendet = {}

        def fake_senden(konto, an, betreff="", text="", cc="", antwort_auf=None):
            gesendet.update({"an": an, "betreff": betreff})
            return {"ok": True, "an": [an], "betreff": betreff}
        monkeypatch.setattr(mailclient, "senden", fake_senden)
        r = ctl.mail_senden(kid, an="a@b.de", betreff="Hi", text="Text")
        assert r["ok"] and gesendet["betreff"] == "Hi"
        # Aufraeumen -> Papierkorb (gefaked)
        monkeypatch.setattr(mailclient, "in_papierkorb",
                            lambda konto, uids, quelle="INBOX", verbinden=None:
                            {"ok": True, "verschoben": len(uids), "ziel": "Trash"})
        a = ctl.mail_aufraeumen(kid, ["1", "2"])
        assert a["ok"] and a["verschoben"] == 2
        # unbekanntes Konto -> sauberer Fehler, kein Absturz
        assert ctl.mail_senden("gibtsnicht", an="a@b.de")["ok"] is False
    finally:
        ctl.shutdown()


# ------------------------------------------------------------------ Stufe 2: Ordnerverwaltung
class FakeIMAPOrdner:
    """Fake-IMAP, das seinen Ordnerbestand mitfuehrt; ergebnis='NO' simuliert eine Server-Ablehnung."""
    def __init__(self, namen=None, ergebnis="OK"):
        self.namen = list(namen if namen is not None else ["INBOX", "Trash"])
        self.ergebnis = ergebnis
        self.calls = []

    def list(self):
        return ("OK", [f'(\\HasNoChildren) "/" "{n}"'.encode() for n in self.namen])

    def create(self, name):
        self.calls.append(("CREATE", name))
        if self.ergebnis == "OK":
            self.namen.append(name)
        return (self.ergebnis, [b""])

    def rename(self, alt, neu):
        self.calls.append(("RENAME", alt, neu))
        if self.ergebnis == "OK":
            self.namen = [neu if n == alt else n for n in self.namen]
        return (self.ergebnis, [b""])

    def delete(self, name):
        self.calls.append(("DELETE", name))
        if self.ergebnis == "OK":
            self.namen = [n for n in self.namen if n != name]
        return (self.ergebnis, [b""])

    def logout(self):
        return ("BYE", [b""])


def test_ordner_anlegen_neu():
    fake = FakeIMAPOrdner(["INBOX"])
    r = mailclient.ordner_anlegen({"host": "x"}, "Archiv", verbinden=lambda k: fake)
    assert r == {"ok": True, "schon_da": False, "ordner": "Archiv"}
    assert fake.calls == [("CREATE", "Archiv")] and "Archiv" in fake.namen


def test_ordner_anlegen_schon_da_legt_nicht_doppelt_an():
    fake = FakeIMAPOrdner(["INBOX", "Archiv"])
    r = mailclient.ordner_anlegen({"host": "x"}, "Archiv", verbinden=lambda k: fake)
    assert r["ok"] and r["schon_da"] is True
    assert fake.calls == []                      # kein CREATE, wenn es ihn schon gibt


def test_ordner_anlegen_leerer_name():
    r = mailclient.ordner_anlegen({"host": "x"}, "  ", verbinden=lambda k: FakeIMAPOrdner())
    assert r["ok"] is False and "Ordnernamen" in r["error"]


def test_ordner_anlegen_server_lehnt_ab():
    fake = FakeIMAPOrdner(["INBOX"], ergebnis="NO")
    r = mailclient.ordner_anlegen({"host": "x"}, "Archiv", verbinden=lambda k: fake)
    assert r["ok"] is False and "abgelehnt" in r["error"]


def test_ordner_umbenennen():
    fake = FakeIMAPOrdner(["INBOX", "Alt"])
    r = mailclient.ordner_umbenennen({"host": "x"}, "Alt", "Neu", verbinden=lambda k: fake)
    assert r == {"ok": True, "alt": "Alt", "neu": "Neu"}
    assert fake.calls == [("RENAME", "Alt", "Neu")] and "Neu" in fake.namen and "Alt" not in fake.namen


def test_ordner_umbenennen_inbox_geschuetzt():
    fake = FakeIMAPOrdner(["INBOX"])
    r = mailclient.ordner_umbenennen({"host": "x"}, "INBOX", "Posteingang", verbinden=lambda k: fake)
    assert r["ok"] is False and "INBOX" in r["error"] and fake.calls == []


def test_ordner_umbenennen_quelle_fehlt_oder_ziel_belegt():
    fake = FakeIMAPOrdner(["INBOX", "Alt", "Belegt"])
    assert mailclient.ordner_umbenennen({"host": "x"}, "GibtsNicht", "Neu",
                                        verbinden=lambda k: fake)["ok"] is False
    assert mailclient.ordner_umbenennen({"host": "x"}, "Alt", "Belegt",
                                        verbinden=lambda k: fake)["ok"] is False
    assert fake.calls == []                      # keine Aenderung, wenn etwas nicht stimmt


def test_ordner_loeschen():
    fake = FakeIMAPOrdner(["INBOX", "Trash", "Weg"])
    r = mailclient.ordner_loeschen({"host": "x"}, "Weg", verbinden=lambda k: fake)
    assert r == {"ok": True, "ordner": "Weg"}
    assert fake.calls == [("DELETE", "Weg")] and "Weg" not in fake.namen


def test_ordner_loeschen_schuetzt_inbox_und_papierkorb():
    fake = FakeIMAPOrdner(["INBOX", "Trash"])
    assert mailclient.ordner_loeschen({"host": "x"}, "INBOX", verbinden=lambda k: fake)["ok"] is False
    assert mailclient.ordner_loeschen({"host": "x"}, "Trash", verbinden=lambda k: fake)["ok"] is False
    assert fake.calls == []                      # beide geschuetzt -> kein DELETE


def test_ordner_loeschen_unbekannt():
    fake = FakeIMAPOrdner(["INBOX", "Trash"])
    r = mailclient.ordner_loeschen({"host": "x"}, "GibtsNicht", verbinden=lambda k: fake)
    assert r["ok"] is False and "gibt es nicht" in r["error"] and fake.calls == []


def test_controller_mail_ordnerverwaltung(tmp_path, monkeypatch):
    from assistant.app.controller import AppController

    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    ctl = AppController(cfg, lambda *_: None)
    try:
        monkeypatch.setattr(mailclient, "test_verbindung", lambda k, verbinden=None: {"ok": True})
        kid = ctl.mail_konto_hinzufuegen(adresse="max@gmx.de", passwort="pw", name="GMX")["konten"][0]["id"]
        fake = FakeIMAPOrdner(["INBOX", "Trash"])
        monkeypatch.setattr(mailclient, "_verbinden", lambda konto: fake)
        assert ctl.mail_ordner_anlegen(kid, "Projekte")["ok"] is True
        assert "Projekte" in fake.namen
        assert ctl.mail_ordner_umbenennen(kid, "Projekte", "Arbeit")["ok"] is True
        assert "Arbeit" in fake.namen and "Projekte" not in fake.namen
        assert ctl.mail_ordner_loeschen(kid, "Arbeit")["ok"] is True
        assert "Arbeit" not in fake.namen
        # unbekanntes Konto -> sauberer Fehler
        assert ctl.mail_ordner_anlegen("gibtsnicht", "X")["ok"] is False
    finally:
        ctl.shutdown()
