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
