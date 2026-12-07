"""Tests fuer den Koeder-Modus (Canarytoken, assistant/canary.py) und das Werkzeug 'koeder'.

Grundsatz: Der Koeder MELDET nur (Datum, Uhrzeit, IP, Browser) - er schadet niemandem und zahlt/
loescht nichts (ausser der Koeder-Datei selbst beim Abschalten). Tests oeffnen keine echten Sockets
(mit_listener=False) und schreiben nie auf den echten Desktop (ziel_ordner=tmp).
"""
from __future__ import annotations

import types
from datetime import datetime

from assistant import canary
from assistant.tools.base import ToolContext
from assistant.tools.canary_tool import KoederTool


class FakePerms:
    def __init__(self):
        self.gefragt = []

    def require(self, risk, beschreibung):   # noqa: D401 - nur mitschreiben, immer erlauben
        self.gefragt.append((risk, beschreibung))


def _ctx(root):
    return ToolContext(permissions=FakePerms(), extra={"config": types.SimpleNamespace(project_root=root)})


def _aktiv(tmp_path, **kw):
    desk = tmp_path / "Desktop"
    return canary.aktivieren(tmp_path, ziel_ordner=desk, host="127.0.0.1", mit_listener=False, **kw)


def test_aktivieren_legt_koeder_datei_an(tmp_path):
    r = _aktiv(tmp_path, email="chef@example.com", konto_id="k1")
    assert r["ok"] is True
    datei = tmp_path / "Desktop" / "Passwoerter-privat.html"
    assert datei.exists()
    html = datei.read_text(encoding="utf-8")
    assert r["url"] in html            # der unsichtbare Pixel zeigt auf Novas Horchdienst
    assert ":8787/" in r["url"]
    s = canary.status(tmp_path)
    assert s["aktiv"] is True and s["email"] == "chef@example.com"


def test_eigener_name_bekommt_html_endung(tmp_path):
    r = _aktiv(tmp_path, name="Gehalt_2027")
    assert r["name"] == "Gehalt_2027.html"
    assert (tmp_path / "Desktop" / "Gehalt_2027.html").exists()


def test_treffer_protokolliert_und_meldet(tmp_path):
    _aktiv(tmp_path, email="chef@example.com", konto_id="k1")
    gesendet = {}

    def fake_senden(an, betreff, text):
        gesendet.update(an=an, betreff=betreff, text=text)
        return {"ok": True}

    r = canary.verarbeite_treffer(tmp_path, ip="203.0.113.9", user_agent="Mozilla/5.0",
                                  jetzt=datetime(2026, 12, 7, 14, 32, 5), senden=fake_senden)
    assert r["ok"] is True and r["gemeldet"] is True
    assert r["ereignis"]["ip"] == "203.0.113.9"
    assert r["ereignis"]["datum"] == "2026-12-07" and r["ereignis"]["uhrzeit"] == "14:32:05"
    # Alarm-Mail traegt die wichtigen Angaben
    assert gesendet["an"] == "chef@example.com"
    assert "203.0.113.9" in gesendet["text"] and "2026-12-07" in gesendet["text"]
    assert "Mozilla/5.0" in gesendet["text"]
    # ... und es ist protokolliert
    s = canary.status(tmp_path)
    assert s["treffer"] == 1 and s["letzter_treffer"]["ip"] == "203.0.113.9"


def test_treffer_ohne_aktiven_koeder_wird_ignoriert(tmp_path):
    r = canary.verarbeite_treffer(tmp_path, ip="1.2.3.4")
    assert r["ok"] is False and r["ignoriert"] is True


def test_treffer_ohne_eingerichtete_mail_meldet_nicht(tmp_path):
    _aktiv(tmp_path)   # keine email
    r = canary.verarbeite_treffer(tmp_path, ip="10.0.0.2", senden=lambda *a: {"ok": True})
    assert r["ok"] is True and r["gemeldet"] is False
    assert "keine Alarm-Mail" in r["fehler"]


def test_treffer_werden_begrenzt(tmp_path):
    _aktiv(tmp_path, email="chef@example.com", konto_id="k1")
    for i in range(canary._MAX_TREFFER + 7):
        canary.verarbeite_treffer(tmp_path, ip=f"10.0.0.{i % 200}", senden=lambda *a: {"ok": True})
    assert len(canary.laden(tmp_path).get("treffer")) == canary._MAX_TREFFER


def test_deaktivieren_loescht_datei(tmp_path):
    _aktiv(tmp_path)
    datei = tmp_path / "Desktop" / "Passwoerter-privat.html"
    assert datei.exists()
    r = canary.deaktivieren(tmp_path)
    assert r["ok"] is True and r["datei_geloescht"] is True
    assert not datei.exists()
    assert canary.status(tmp_path)["aktiv"] is False


def test_starten_wenn_aktiv_ohne_koeder_tut_nichts(tmp_path):
    assert canary.starten_wenn_aktiv(tmp_path) is False
    assert canary.aktiv() is False


# -- Werkzeug 'koeder' ---------------------------------------------------------------

def test_werkzeug_status_aus(tmp_path):
    out = KoederTool().run(_ctx(tmp_path), aktion="status")
    assert "AUS" in out


def test_werkzeug_an_ohne_desktop_schreiben(tmp_path, monkeypatch):
    # Desktop auf tmp umbiegen und keinen echten Horchdienst starten.
    monkeypatch.setattr("assistant.deinstallieren.desktop", lambda: tmp_path / "Desktop")
    monkeypatch.setattr("assistant.canary.starten", lambda root: False)
    ctx = _ctx(tmp_path)
    out = KoederTool().run(ctx, aktion="an", email="ich@example.com", konto_id="k1")
    assert "Koeder-Modus AN" in out
    assert (tmp_path / "Desktop" / "Passwoerter-privat.html").exists()
    assert ctx.permissions.gefragt   # Aktivierung hat um Erlaubnis gefragt
    # und wieder aus
    out2 = KoederTool().run(ctx, aktion="aus")
    assert "AUS" in out2


def test_werkzeug_an_mehrere_konten_fragt_nach(tmp_path, monkeypatch):
    monkeypatch.setattr("assistant.mailclient.konten_laden",
                        lambda root: [{"id": "a", "email": "a@x.de"}, {"id": "b", "email": "b@x.de"}])
    out = KoederTool().run(_ctx(tmp_path), aktion="an", email="ich@example.com")
    assert "konto_id" in out and "a@x.de" in out
