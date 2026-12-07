"""Einmalcode-Erkennung (assistant/otp.py). Nova bietet den Code nur an - dieses Modul findet ihn.
Wichtig: konservativ (Hinweiswort noetig, keine Jahreszahlen, kein Geld-Kontext)."""
from assistant import otp


def _code(betreff="", text=""):
    t = otp.code_finden(betreff, text)
    return t["code"] if t else None


def test_deutscher_bestaetigungscode():
    assert _code("Dein Bestaetigungscode", "Dein Code lautet 482913. Gueltig 10 Minuten.") == "482913"


def test_englischer_verification_code():
    assert _code("Verify your e-mail", "Your verification code is 739201.") == "739201"


def test_code_mit_leerzeichen_oder_strich():
    assert _code("Login-Code", "Dein Einmalcode: 48 29 13") == "482913"
    assert _code("OTP", "one time passcode: 12-34-56") == "123456"


def test_alphanumerischer_code():
    assert _code("Security code", "Your code: A1B2C3 - do not share it.") == "A1B2C3"


def test_ohne_hinweiswort_kein_code():
    # Eine Zahl allein (ohne 'Code', 'OTP' ...) wird NICHT als Einmalcode genommen
    assert _code("Newsletter", "Wir haben 482913 Abonnenten erreicht!") is None


def test_jahreszahl_ist_kein_code():
    assert _code("Code-Info", "Dein Zugang ist gueltig bis 2026.") is None


def test_geld_kontext_wird_vermieden():
    # 'Code' kommt vor, aber die Zahl steht direkt an einem Betrag/Bestellnummer -> lieber nichts
    assert _code("Rechnung", "Rabattcode eingeloest. Betrag: 123456 Cent, Bestellnummer folgt.") is None


def test_nahester_kandidat_gewinnt():
    # weit weg eine Zahl, direkt am Hinweiswort die richtige
    txt = "Kundennummer 111222. ... Dein Bestaetigungscode lautet 654321."
    assert _code("Konto", txt) == "654321"


def test_leere_eingabe():
    assert otp.code_finden("", "") is None
    assert otp.code_finden(None, None) is None


# -- Controller: Wegwerf-Mail reicht den erkannten Code durch (angeboten, nie eingetragen) --------
def test_controller_wegwerfmail_bietet_otp_an(tmp_path, monkeypatch):
    from assistant.app.controller import AppController
    from assistant.config import load_config
    from assistant import wegwerfmail

    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    ctl = AppController(cfg, lambda *_: None)
    monkeypatch.setattr(ctl, "_wegwerf_frei", lambda: True)
    monkeypatch.setattr(ctl, "_wegwerf_laden", lambda: {"adresse": "a@b.c", "token": "t"})
    monkeypatch.setattr(wegwerfmail, "nachrichten", lambda token, http=None, server=None: [
        {"id": "1", "von": "service@x", "betreff": "Dein Code", "intro": "Dein Einmalcode lautet 998877.", "datum": "", "gesehen": False},
        {"id": "2", "von": "news@y", "betreff": "Angebot", "intro": "Nur heute 20 Prozent!", "datum": "", "gesehen": False},
    ])
    r = ctl.wegwerfmail_zustand()
    msgs = {m["id"]: m for m in r["nachrichten"]}
    assert msgs["1"].get("otp") == "998877"
    assert "otp" not in msgs["2"]       # keine Werbung als Code


# -- Stufe 2: heikle Zusammenhaenge (Passwort/Konto/Zahlung) - Code wird NICHT automatisch angeboten --
def test_heikel_passwort_reset():
    assert otp.ist_heikel("Passwort zuruecksetzen", "Dein Code lautet 482913.") is True
    assert otp.ist_heikel("Reset your password", "Your verification code is 739201.") is True


def test_heikel_konto_aenderung():
    assert otp.ist_heikel("Konto schliessen", "Bestaetige mit Code 112233.") is True
    assert otp.ist_heikel("Confirm account deletion", "Your code: 445566.") is True


def test_heikel_zahlung_freigabe():
    assert otp.ist_heikel("Zahlung bestaetigen", "Dein Freigabecode lautet 778899.") is True
    assert otp.ist_heikel("Authorize your payment", "Your confirmation code is 101010.") is True


def test_normaler_login_nicht_heikel():
    assert otp.ist_heikel("Dein Anmeldecode", "Dein Code lautet 482913.") is False
    assert otp.ist_heikel("Verify your e-mail", "Your verification code is 739201.") is False


def test_zahlungswort_ohne_freigabe_nicht_heikel():
    # 'Zahlung' allein (reine Quittung, keine Freigabe) soll einen Login-Code nicht sperren
    assert otp.ist_heikel("Deine Zahlung ist eingegangen", "Dein Anmeldecode lautet 482913.") is False


def test_pruefe_sperrt_heiklen_code():
    t = otp.pruefe("Passwort zuruecksetzen", "Dein Code lautet 482913.")
    assert t and t["code"] == "482913" and t["heikel"] is True and t["grund"]


def test_pruefe_gibt_normalen_code_frei():
    t = otp.pruefe("Login-Code", "Dein Code lautet 482913.")
    assert t and t["code"] == "482913" and t["heikel"] is False and t["grund"] == ""


def test_pruefe_ohne_code_none():
    assert otp.pruefe("Newsletter", "Wir haben viele Abonnenten.") is None


# -- Controller: Wegwerf-Mail sperrt den Code bei heiklem Zusammenhang ------------------------------
def test_controller_wegwerfmail_sperrt_heikle_otp(tmp_path, monkeypatch):
    from assistant.app.controller import AppController
    from assistant.config import load_config
    from assistant import wegwerfmail

    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    ctl = AppController(cfg, lambda *_: None)
    monkeypatch.setattr(ctl, "_wegwerf_frei", lambda: True)
    monkeypatch.setattr(ctl, "_wegwerf_laden", lambda: {"adresse": "a@b.c", "token": "t"})
    monkeypatch.setattr(wegwerfmail, "nachrichten", lambda token, http=None, server=None: [
        {"id": "1", "von": "security@x", "betreff": "Passwort zuruecksetzen", "intro": "Dein Code lautet 554433.", "datum": "", "gesehen": False},
        {"id": "2", "von": "service@x", "betreff": "Dein Anmeldecode", "intro": "Dein Code lautet 998877.", "datum": "", "gesehen": False},
    ])
    r = ctl.wegwerfmail_zustand()
    msgs = {m["id"]: m for m in r["nachrichten"]}
    assert "otp" not in msgs["1"] and msgs["1"].get("otp_gesperrt") is True   # Passwort-Reset: gesperrt
    assert msgs["2"].get("otp") == "998877"                                   # normaler Login: angeboten
