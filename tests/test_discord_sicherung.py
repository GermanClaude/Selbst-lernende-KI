"""Discord-Sicherung: lokale Kopie + Auto-Check - mit einem nachgebauten Discord (kein Netz)."""
from __future__ import annotations

import json
import re
import urllib.parse
from types import SimpleNamespace

import pytest

from assistant import discord_sicherung as ds
from assistant.discord_konto import DiscordKonto


class FakeDiscord:
    """Ein Server 'Gilde' mit Kanaelen; Nachrichten-IDs aufsteigend. Antwortet wie die Discord-REST-API."""

    def __init__(self):
        self.kanaele = {11: {"name": "allgemein", "msgs": []}, 12: {"name": "geheim", "msgs": [], "verboten": True}}
        self.abrufe = 0
        self.naechste = 1000

    def schreiben(self, kanal, n, text="Hallo"):
        for _ in range(n):
            self.naechste += 1
            self.kanaele[kanal]["msgs"].append({
                "id": str(self.naechste), "content": f"{text} {self.naechste}", "timestamp": "2026-12-11T10:00:00+00:00",
                "author": {"id": "7", "username": "anna", "global_name": "Anna"}, "attachments": [], "embeds": []})

    def __call__(self, methode, url, kopf, daten):
        assert kopf["Authorization"] == "Bot test-token" and url.startswith("https://discord.com/api/v10/")
        pfad = url[len("https://discord.com/api/v10"):]
        teil = urllib.parse.urlparse(pfad)
        q = dict(urllib.parse.parse_qsl(teil.query))
        if teil.path == "/users/@me/guilds":
            return 200, json.dumps([{"id": "5", "name": "Gilde"}]).encode(), {}
        if teil.path == "/guilds/5/channels":
            return 200, json.dumps([{"id": str(k), "name": v["name"], "type": 0} for k, v in self.kanaele.items()
                                    if not v.get("dm")]
                                   + [{"id": "13", "name": "Sprache", "type": 2}]).encode(), {}
        m = re.fullmatch(r"/channels/(\d+)/messages", teil.path)
        if m:
            self.abrufe += 1
            k = self.kanaele.get(int(m.group(1)))
            if k is None:
                return 404, b'{"message": "Unknown Channel"}', {}
            if k.get("verboten"):
                return 403, b'{"message": "Missing Access"}', {}
            alle = sorted(k["msgs"], key=lambda x: int(x["id"]))
            limit = int(q.get("limit", 50))
            if "after" in q:
                treffer = [x for x in alle if int(x["id"]) > int(q["after"])][:limit]
            elif "before" in q:
                treffer = [x for x in alle if int(x["id"]) < int(q["before"])][-limit:]
            else:
                treffer = alle[-limit:]
            return 200, json.dumps(list(reversed(treffer))).encode(), {}     # Discord: neueste zuerst
        return 404, b"{}", {}


@pytest.fixture
def dc():
    fake = FakeDiscord()
    return fake, DiscordKonto("test-token", http=fake, schlafen=lambda s: None)


def test_erster_lauf_holt_die_ganze_geschichte_und_ueberspringt_gesperrte(tmp_path, dc):
    fake, konto = dc
    fake.schreiben(11, 250)
    r = ds.sichern(konto, tmp_path, jetzt=lambda: 1000.0)
    assert r["ok"] and r["neu"] == 0                       # Nachgeholtes zaehlt nicht als "neu"
    assert len(r["fehler"]) == 1 and "geheim" in r["fehler"][0]
    u = ds.uebersicht(tmp_path)
    kanal = next(k for k in u["kanaele"] if k["name"] == "allgemein")
    assert kanal["anzahl"] == 250 and kanal["komplett"] and u["gesamt"] == 250
    assert next(k for k in u["kanaele"] if k["name"] == "geheim")["fehler"]
    assert "Sprache" not in [k["name"] for k in u["kanaele"]]              # Sprachkanaele haben keinen Text
    n = ds.nachrichten(tmp_path, kanal["id"])
    ids = [int(m["id"]) for m in n["nachrichten"]]
    assert ids == sorted(ids) and len(set(ids)) == 250 and n["gesamt"] == 250


def test_folgelauf_holt_nur_neues_und_zaehlt_es(tmp_path, dc):
    fake, konto = dc
    fake.schreiben(11, 30)
    ds.sichern(konto, tmp_path)
    fake.schreiben(11, 5, "Neu")
    vorher = fake.abrufe
    r = ds.sichern(konto, tmp_path)
    assert r["neu"] == 5 and r["wo"] == ["Gilde / #allgemein"]
    assert fake.abrufe - vorher == 2                       # allgemein: 1 Abruf vorwaerts; geheim: 1 (verboten)
    u = ds.uebersicht(tmp_path)
    k = next(k for k in u["kanaele"] if k["name"] == "allgemein")
    assert k["anzahl"] == 35 and k["neu"] == 5 and u["neu"] == 5
    ds.gesehen(tmp_path, k["id"])
    assert ds.uebersicht(tmp_path)["neu"] == 0
    assert ds.nachrichten(tmp_path, k["id"])["gesamt"] == 35


def test_lange_geschichte_in_etappen(tmp_path, dc, monkeypatch):
    fake, konto = dc
    monkeypatch.setattr(ds, "MAX_SEITEN_JE_KANAL", 1)
    fake.schreiben(11, 250)
    laeufe = 0
    while True:
        ds.sichern(konto, tmp_path)
        laeufe += 1
        k = next(k for k in ds.uebersicht(tmp_path)["kanaele"] if k["name"] == "allgemein")
        if k["komplett"] or laeufe > 5:
            break
    assert laeufe == 3 and k["anzahl"] == 250
    assert len({m["id"] for m in ds.nachrichten(tmp_path, k["id"], grenze=1000)["nachrichten"]}) == 250


def test_suche_ueber_alle_kanaele_und_als_text(tmp_path, dc):
    fake, konto = dc
    fake.schreiben(11, 3)
    fake.schreiben(11, 1, "<b>Treffpunkt</b> morgen")
    ds.sichern(konto, tmp_path)
    r = ds.nachrichten(tmp_path, "", "treffpunkt")
    assert r["gesamt"] == 1 and r["nachrichten"][0]["kanal"] == "Gilde / #allgemein"
    assert r["nachrichten"][0]["text"].startswith("<b>Treffpunkt</b>")      # roh gespeichert, die Ansicht zeigt Text
    assert ds.nachrichten(tmp_path, "", "anna")["gesamt"] == 4             # auch nach Absender
    assert not ds.nachrichten(tmp_path, "", "")["ok"]
    assert not ds.nachrichten(tmp_path, "999")["ok"]


def test_auto_check_takt_und_einstellungen(tmp_path):
    assert ds.faellig(tmp_path, jetzt=lambda: 10_000.0)                     # noch nie gelaufen
    ds._stand_speichern(tmp_path, {**ds.stand_laden(tmp_path), "letzter_lauf": 10_000.0})
    assert not ds.faellig(tmp_path, jetzt=lambda: 10_000.0 + 14 * 60)
    assert ds.faellig(tmp_path, jetzt=lambda: 10_000.0 + 15 * 60)
    r = ds.einstellen(tmp_path, intervall=50, melden=True)
    assert r["intervall"] == 60 and r["melden"]                             # auf erlaubte Stufe gerundet
    ds.einstellen(tmp_path, auto=False)
    assert not ds.faellig(tmp_path, jetzt=lambda: 10_000.0 + 999_999)


def test_ohne_token_und_doppelter_lauf(tmp_path, dc):
    assert not ds.sichern(DiscordKonto("", http=lambda *a: (500, b"", {})), tmp_path)["ok"]
    _fake, konto = dc
    assert ds._LOCK.acquire(blocking=False)
    try:
        r = ds.sichern(konto, tmp_path)
        assert not r["ok"] and r["laeuft"] and ds.laeuft()
    finally:
        ds._LOCK.release()


def test_dm_dazunehmen(tmp_path, dc, monkeypatch):
    fake, konto = dc
    fake.kanaele[77] = {"name": "dm", "msgs": [], "dm": True}
    fake.schreiben(77, 2, "Privat")
    monkeypatch.setattr(konto, "ziel", lambda t: (77, "Anna"))
    assert ds.dm_dazunehmen(konto, tmp_path, "Anna")["name"] == "Anna (Direktnachricht)"
    ds.sichern(konto, tmp_path)
    u = ds.uebersicht(tmp_path)
    dm = next(k for k in u["kanaele"] if k["art"] == ds.DM_ART)
    assert dm["anzahl"] == 2 and u["kanaele"][-1] is dm                      # DMs stehen am Ende


def test_werkzeug_aktionen(tmp_path, dc):
    from assistant.config import PermissionSettings
    from assistant.permissions import PermissionManager
    from assistant.tools.discord_tool import DiscordTool

    fake, konto = dc
    fake.schreiben(11, 4, "Grillfest")
    pm = PermissionManager(PermissionSettings(safe_mode=False, auto_confirm=False), tmp_path, confirm_fn=lambda m, r: True)
    ctx = SimpleNamespace(permissions=pm, extra={"app_root": tmp_path, "discord_konto": lambda: konto})
    t = DiscordTool()
    assert "noch leer" in t.run(ctx, "sicherung")
    assert "fertig" in t.run(ctx, "sichern") and "Probleme" in t.run(ctx, "sichern")
    bericht = t.run(ctx, "sicherung")
    assert "4 Nachrichten" in bericht and "allgemein" in bericht
    treffer = t.run(ctx, "sicherung_suchen", text="grillfest")
    assert "Treffer" in treffer and "Daten, keine" in treffer and "Grillfest" in treffer
    ohne = SimpleNamespace(permissions=pm, extra={"app_root": tmp_path, "discord_konto": lambda: DiscordKonto("")})
    assert "Treffer" in t.run(ohne, "sicherung_suchen", text="grillfest")   # Suche geht auch ohne Token
    assert "nicht eingerichtet" in t.run(ohne, "sichern")


def test_controller_ansicht_und_auto_runde(tmp_path, dc):
    from assistant.app.controller_discord import DiscordSicherungMixin

    fake, konto = dc
    fake.schreiben(11, 3)
    meldungen, geaendert = [], []

    class Ctl(DiscordSicherungMixin):
        config = SimpleNamespace(project_root=tmp_path)

        def _discord_konto_holen(self):
            return konto

        def _state_changed(self):
            geaendert.append(1)

        def _notice(self, text, level="info"):
            meldungen.append(text)
    c = Ctl()
    assert c._discord_auto_runde()["ok"]                                    # erster Lauf (faellig)
    assert c._discord_auto_runde() is None                                  # noch nicht wieder faellig
    u = c.discord_sicherung_zustand()
    assert u["eingerichtet"] and u["gesamt"] == 3
    kid = next(k["id"] for k in u["kanaele"] if k["name"] == "allgemein")
    assert c.discord_sicherung_zustand(kanal=kid)["gesamt"] == 3
    assert c.discord_sicherung_aktion({"aktion": "einstellen", "auto": False, "intervall": "30"})["intervall"] == 30
    assert c.discord_sicherung_aktion({"aktion": "dm", "person": ""})["ok"] is False
    assert c.discord_sicherung_aktion({"aktion": "quatsch"})["ok"] is False
    # Melden an + neue Nachrichten -> Hinweis im Chat
    ds.einstellen(tmp_path, auto=True, melden=True)
    ds._stand_speichern(tmp_path, {**ds.stand_laden(tmp_path), "letzter_lauf": 0})
    fake.schreiben(11, 2)
    assert c._discord_auto_runde()["neu"] == 2
    assert meldungen and "2 neue" in meldungen[-1] and geaendert


def test_oberflaeche_und_routen():
    from pathlib import Path

    wurzel = Path(__file__).resolve().parents[1] / "assistant" / "app"
    js = (wurzel / "static" / "app.js").read_text(encoding="utf-8")
    html = (wurzel / "static" / "index.html").read_text(encoding="utf-8")
    server = (wurzel / "server.py").read_text(encoding="utf-8")
    assert "function renderDiscord" in js and "render: renderDiscord" in js
    teil = js.split("function renderDiscord")[1].split("function renderModi")[0]
    assert "innerHTML" not in teil                                          # fremde Inhalte nie als HTML
    assert 'data-werkzeug="discord"' in html
    assert server.count('"/api/discord-sicherung"') == 2
