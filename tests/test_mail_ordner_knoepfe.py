"""Mail-Reiter: Ordner anlegen / umbenennen / loeschen per Knopf. Loeschen ist zerstoerend und geht nur mit
dem ausdruecklichen Bestaetigungs-Schritt ('bestaetigt': true). Offline - IMAP ist nie beteiligt."""
import http.client
import json

import pytest

from assistant.app.controller import AppController
from assistant.app.server import AppServer
from assistant.config import load_config
from assistant.anzeige import schoen

TOKEN = "mail-ordner-test-schluessel-abcdefghij"


def _ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda *_: None)


def _mitschreiben(ctl, monkeypatch):
    aufrufe = []
    for name in ("mail_ordner_anlegen", "mail_ordner_umbenennen", "mail_ordner_loeschen"):
        monkeypatch.setattr(ctl, name, (lambda n: lambda *a: (aufrufe.append((n, a)), {"ok": True})[1])(name))
    return aufrufe


def test_loeschen_nur_mit_bestaetigung(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    aufrufe = _mitschreiben(ctl, monkeypatch)
    for b in ({}, {"bestaetigt": False}, {"bestaetigt": "true"}, {"bestaetigt": 1}):
        r = ctl.mail_ordner_aktion({"aktion": "ordner_loeschen", "id": "k1", "name": "Alt", **b})
        assert r["ok"] is False
    assert aufrufe == []
    assert ctl.mail_ordner_aktion({"aktion": "ordner_loeschen", "id": "k1", "name": "Alt", "bestaetigt": True})["ok"]
    assert aufrufe == [("mail_ordner_loeschen", ("k1", "Alt"))]


def test_anlegen_und_umbenennen(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    aufrufe = _mitschreiben(ctl, monkeypatch)
    assert ctl.mail_ordner_aktion({"aktion": "ordner_anlegen", "id": "k1", "name": "Rechnungen"})["ok"]
    assert ctl.mail_ordner_aktion({"aktion": "ordner_umbenennen", "id": "k1", "alt": "A", "neu": "B"})["ok"]
    assert aufrufe == [("mail_ordner_anlegen", ("k1", "Rechnungen")), ("mail_ordner_umbenennen", ("k1", "A", "B"))]
    assert ctl.mail_ordner_aktion({"aktion": "ordner_weg", "id": "k1"})["ok"] is False


def test_fehlertext_schoen_aber_ordnername_bleibt(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    monkeypatch.setattr(ctl, "mail_ordner_umbenennen",
                        lambda *a: {"ok": False, "error": "Diesen Ordner gibt es nicht: Ablaeufe"})
    r = ctl.mail_ordner_aktion({"aktion": "ordner_umbenennen", "id": "k1", "alt": "Ablaeufe", "neu": "X"})
    assert r["error"] == schoen("Diesen Ordner gibt es nicht") + ": Ablaeufe"
    monkeypatch.setattr(ctl, "mail_ordner_loeschen",
                        lambda *a: {"ok": False, "error": "Den Papierkorb loesche ich nicht - da liegen geloeschte Mails."})
    r = ctl.mail_ordner_aktion({"aktion": "ordner_loeschen", "id": "k1", "name": "Trash", "bestaetigt": True})
    assert "lösche" in r["error"]


def test_unbekanntes_konto(tmp_path):
    ctl = _ctl(tmp_path)
    r = ctl.mail_ordner_aktion({"aktion": "ordner_anlegen", "id": "gibtsnicht", "name": "X"})
    assert r["ok"] is False and "Konto" in r["error"]


class FakeCtl:
    def __init__(self):
        self.bodies = []

    def state(self):
        return {"ok": True}

    def mail_ordner_aktion(self, body):
        self.bodies.append(body)
        return {"ok": True, "echo": body.get("aktion")}


@pytest.fixture
def server():
    fake = FakeCtl()
    s = AppServer(lambda b: fake, port=0, token=TOKEN)
    s.fake = fake
    s.start()
    yield s
    s.stop()


def test_server_leitet_die_ordner_aktionen_weiter(server):
    for akt in ("ordner_anlegen", "ordner_umbenennen", "ordner_loeschen"):
        c = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
        c.request("POST", "/api/mail", body=json.dumps({"aktion": akt, "id": "k1"}),
                  headers={"Content-Type": "application/json", "X-KI-Token": TOKEN})
        r = c.getresponse()
        assert r.status == 200 and json.loads(r.read())["echo"] == akt
    assert [b["aktion"] for b in server.fake.bodies] == ["ordner_anlegen", "ordner_umbenennen", "ordner_loeschen"]
