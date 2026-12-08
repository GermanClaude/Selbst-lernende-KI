"""Werkzeug 'mail': E-Mails schreiben/senden + Werbung aufraeumen per Chat.

Nur nach ausdruecklicher Bestaetigung; kein Netz (mailclient.senden/nachrichten/in_papierkorb werden
gefaket). Sicherheitsgrenze: ohne 'Ja' wird nichts gesendet/verschoben.
"""
from __future__ import annotations

import pytest

from assistant import mailclient
from assistant.permissions import PermissionError_
from assistant.tools import build_registry
from assistant.tools.base import ToolContext
from assistant.tools.mail_tool import MailTool


class _JaPermissions:
    """Fake, das jede Rueckfrage bejaht und zaehlt, wie oft gefragt wurde."""
    def __init__(self):
        self.gefragt = 0

    def require(self, *args, **kwargs):
        self.gefragt += 1


class _NeinPermissions:
    def __init__(self):
        self.gefragt = 0

    def require(self, *args, **kwargs):
        self.gefragt += 1
        raise PermissionError_("Nein.")


_KONTO = {"id": "k1", "name": "GMX", "email": "max@gmx.de", "host": "imap.gmx.net", "smtp_host": "mail.gmx.net"}


def _ctx(perms=None):
    return ToolContext(permissions=perms, extra={"app_root": "."})


def test_werkzeug_registriert():
    assert build_registry(include_computer=False, include_agents=False).get("mail") is not None


def test_konten_auflisten(monkeypatch):
    monkeypatch.setattr(mailclient, "konten_laden", lambda root: [_KONTO])
    out = MailTool().run(_ctx(), "konten")
    assert "GMX" in out and "max@gmx.de" in out


def test_ohne_konto_hinweis(monkeypatch):
    monkeypatch.setattr(mailclient, "konten_laden", lambda root: [])
    assert "Noch kein Postfach" in MailTool().run(_ctx(), "konten")


def test_senden_fragt_nach_und_sendet(monkeypatch):
    monkeypatch.setattr(mailclient, "konten_laden", lambda root: [_KONTO])
    gesendet = {}

    def fake_senden(konto, an, betreff="", text="", *, cc="", **kw):
        gesendet["an"] = an
        gesendet["text"] = text
        return {"ok": True, "an": [an], "betreff": betreff}
    monkeypatch.setattr(mailclient, "senden", fake_senden)

    perms = _JaPermissions()
    out = MailTool().run(_ctx(perms), "senden", an="anna@firma.de", betreff="Hallo", text="Bis morgen!")
    assert perms.gefragt == 1                        # VOR dem Senden wurde gefragt
    assert gesendet["an"] == "anna@firma.de" and gesendet["text"] == "Bis morgen!"
    assert "Gesendet an anna@firma.de" in out


def test_senden_ohne_empfaenger_fragt_nicht(monkeypatch):
    monkeypatch.setattr(mailclient, "konten_laden", lambda root: [_KONTO])
    perms = _JaPermissions()
    out = MailTool().run(_ctx(perms), "senden", betreff="x", text="y")
    assert "Empfaenger" in out and perms.gefragt == 0   # Validierung noch vor der Rueckfrage


def test_senden_ohne_bestaetigung_schickt_nichts(monkeypatch):
    monkeypatch.setattr(mailclient, "konten_laden", lambda root: [_KONTO])
    mal = {"n": 0}

    def fake_senden(*a, **k):
        mal["n"] += 1
        return {"ok": True, "an": [], "betreff": ""}
    monkeypatch.setattr(mailclient, "senden", fake_senden)

    with pytest.raises(PermissionError_):
        MailTool().run(_ctx(_NeinPermissions()), "senden", an="x@y.de", text="hi")
    assert mal["n"] == 0                              # abgelehnt -> nie gesendet


def test_aufraeumen_verschiebt_nur_werbung_nach_bestaetigung(monkeypatch):
    monkeypatch.setattr(mailclient, "konten_laden", lambda root: [_KONTO])
    monkeypatch.setattr(mailclient, "nachrichten", lambda konto, ordner="INBOX", anzahl=50: [
        {"uid": "1", "von": "Shop", "betreff": "Rabatt!", "werbung": True},
        {"uid": "2", "von": "Anna", "betreff": "Hi", "werbung": False},
        {"uid": "3", "von": "News", "betreff": "Newsletter", "werbung": True},
    ])
    verschoben = {}

    def fake_papierkorb(konto, uids, *, quelle="INBOX", **kw):
        verschoben["uids"] = list(uids)
        return {"ok": True, "verschoben": len(uids), "ziel": "Trash"}
    monkeypatch.setattr(mailclient, "in_papierkorb", fake_papierkorb)

    perms = _JaPermissions()
    out = MailTool().run(_ctx(perms), "aufraeumen")
    assert perms.gefragt == 1
    assert verschoben["uids"] == ["1", "3"]           # nur die Werbung, nicht Anna
    assert "2 Mail(s) in 'Trash' verschoben" in out


def test_aufraeumen_ohne_werbung(monkeypatch):
    monkeypatch.setattr(mailclient, "konten_laden", lambda root: [_KONTO])
    monkeypatch.setattr(mailclient, "nachrichten", lambda konto, ordner="INBOX", anzahl=50: [
        {"uid": "2", "von": "Anna", "betreff": "Hi", "werbung": False}])
    out = MailTool().run(_ctx(_JaPermissions()), "aufraeumen")
    assert "Keine als Werbung erkannten" in out
