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
