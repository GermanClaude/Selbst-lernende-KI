"""Mail-Client in der App, Stufe 2: Entwerfen, Senden und Aufraeumen ueber echtes HTTP.

Diese drei Wege sind bewusst NUR im Fenster erreichbar (die KI hat kein Werkzeug dafuer).
Hier wird geprueft, dass die Wege vorhanden sind, die richtigen Daten weitergeben und
sauber auf Fehler antworten - ohne echtes IMAP/SMTP (der Client wird ersetzt).
"""
import pytest

from tests.test_app import _req, app

_FIXTURES = (app,)

KONTO = {"id": "k1", "email": "ich@example.org", "name": "Privat", "host": "imap.example.org"}


def _fake_mail(monkeypatch, fehlt=False):
    """Ersetzt den Mail-Client: merkt sich alle Aufrufe, sendet nichts wirklich."""
    from assistant import mailclient

    calls = []

    def konto_finden(root, konto_id):
        return None if fehlt else dict(KONTO)

    def entwurf(konto, an, betreff="", text="", *, cc=""):
        calls.append(("entwurf", an, betreff, text, cc))
        return {"von": konto["email"], "an": [an], "betreff": betreff or "(kein Betreff)", "text": text}

    def senden(konto, an, betreff="", text="", *, cc="", antwort_auf=None, verbinden=None):
        calls.append(("senden", an, betreff, text, cc))
        return {"ok": True, "an": [an], "betreff": betreff}

    def in_papierkorb(konto, uids, *, quelle="INBOX", verbinden=None):
        calls.append(("papierkorb", list(uids), quelle))
        return {"ok": True, "verschoben": len(uids), "ziel": "Papierkorb"}

    def verschieben(konto, uids, ziel, *, quelle="INBOX", verbinden=None):
        calls.append(("verschieben", list(uids), ziel, quelle))
        return {"ok": True, "verschoben": len(uids), "ziel": ziel}

    for name, fn in (("konto_finden", konto_finden), ("entwurf", entwurf), ("senden", senden),
                     ("in_papierkorb", in_papierkorb), ("verschieben", verschieben)):
        monkeypatch.setattr(mailclient, name, fn)
    return calls


def test_entwurf_baut_nur_einen_entwurf(app, monkeypatch):
    calls = _fake_mail(monkeypatch)
    server = app([])
    body = _req(server, "/api/mail", {"aktion": "entwurf", "id": "k1", "an": "du@example.org",
                                      "betreff": "Hallo", "text": "Ein Text."})[1]
    assert body["ok"] is True and body["betreff"] == "Hallo" and body["an"] == ["du@example.org"]
    assert calls == [("entwurf", "du@example.org", "Hallo", "Ein Text.", "")]   # nichts gesendet
    assert not [c for c in calls if c[0] in ("senden", "papierkorb", "verschieben")]


def test_senden_geht_nur_ueber_das_fenster(app, monkeypatch):
    calls = _fake_mail(monkeypatch)
    server = app([])
    body = _req(server, "/api/mail", {"aktion": "senden", "id": "k1", "an": "du@example.org",
                                      "betreff": "Hallo", "text": "Ein Text."})[1]
    assert body["ok"] is True and body["an"] == ["du@example.org"]
    assert calls == [("senden", "du@example.org", "Hallo", "Ein Text.", "")]


def test_aufraeumen_verschiebt_in_den_papierkorb_oder_einen_ordner(app, monkeypatch):
    calls = _fake_mail(monkeypatch)
    server = app([])
    body = _req(server, "/api/mail", {"aktion": "aufraeumen", "id": "k1", "uids": ["7", "9"]})[1]
    assert body["ok"] is True and body["verschoben"] == 2 and body["ziel"] == "Papierkorb"
    assert calls == [("papierkorb", ["7", "9"], "INBOX")]

    body = _req(server, "/api/mail", {"aktion": "aufraeumen", "id": "k1", "uids": ["11"],
                                      "ordner": "INBOX", "ziel": "Werbung"})[1]
    assert body["ok"] is True and body["ziel"] == "Werbung"
    assert calls[-1] == ("verschieben", ["11"], "Werbung", "INBOX")

    # ohne uid-Liste wird nichts verschoben, aber auch nichts kaputt gemacht
    body = _req(server, "/api/mail", {"aktion": "aufraeumen", "id": "k1"})[1]
    assert body["ok"] is True and body["verschoben"] == 0


def test_unbekanntes_konto_und_unbekannte_aktion_antworten_verstaendlich(app, monkeypatch):
    _fake_mail(monkeypatch, fehlt=True)
    server = app([])
    for aktion in ("entwurf", "senden", "aufraeumen"):
        body = _req(server, "/api/mail", {"aktion": aktion, "id": "weg", "an": "du@example.org"})[1]
        assert body["ok"] is False and "Konto nicht gefunden" in body["error"], (aktion, body)
    body = _req(server, "/api/mail", {"aktion": "gießen", "id": "k1"})[1]
    assert body["ok"] is False and "Unbekannte Aktion" in body["error"]


def test_die_ki_hat_kein_werkzeug_zum_senden():
    """Senden und Verschieben bleiben beim Menschen: ausser dem Fenster-Weg (controller/server)
    darf niemand mailclient.senden oder in_papierkorb aufrufen - kein Chat-Werkzeug, kein Agent."""
    from pathlib import Path

    # canary.py ist der Einbruchsmelder - er schickt seine Alarm-Mail an die EINMAL eingerichtete
    # Adresse des Menschen, nicht an ein Ziel, das die KI bestimmt. Alles andere darf nicht senden.
    erlaubt = {"controller.py", "server.py", "mailclient.py", "canary.py"}
    treffer = []
    for datei in Path("assistant").glob("*.py"):
        if datei.name in erlaubt:
            continue
        text = datei.read_text(encoding="utf-8", errors="ignore")
        for name in ("mailclient.senden(", "mailclient.in_papierkorb(", "mail_senden("):
            if name in text:
                treffer.append((datei.name, name))
    assert treffer == []
