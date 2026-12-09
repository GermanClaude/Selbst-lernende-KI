"""Discord ueber den Nova-Bot (assistant/discord_konto.py, tools/discord_tool.py) und die Anbindung an
Antwort-Vertretung und Dauer-Aktiv. Kein echtes Discord: die REST-Schnittstelle ist ein Fake (kein Netz)."""
from __future__ import annotations

import json
import urllib.parse

import pytest

from assistant import dauerbetrieb as D
from assistant import discord_konto as dk
from assistant import vertretung as V
from assistant.permissions import PermissionError_
from assistant.tools.base import ToolContext
from assistant.tools.discord_tool import DiscordTool
from assistant.tools.vertretung_tool import VertretungTool


# ============================================================ Fake-Discord
class FakeDiscord:
    """Beantwortet die REST-Aufrufe wie Discord (nur was discord_konto braucht)."""

    def __init__(self):
        self.ich = {"id": "1", "username": "nova_bot", "global_name": "Nova", "bot": True}
        self.guilds = [{"id": "100", "name": "Zuhause"}]
        self.channels = {"100": [{"id": "200", "name": "allgemein", "type": 0},
                                 {"id": "201", "name": "Sprache", "type": 2},
                                 {"id": "202", "name": "nova", "type": 0}]}
        self.members = [{"user": {"id": "42", "username": "max", "global_name": "Max"}, "nick": None},
                        {"user": {"id": "43", "username": "maxi", "global_name": "Maxi"}, "nick": None},
                        {"user": {"id": "9", "username": "helferbot", "global_name": "Helfer", "bot": True}}]
        self.dms = {"42": "300", "9": "301"}
        self.msgs = {"200": [], "300": [], "301": [], "202": []}
        self.vorab: list = []          # (status, body) - wird vor der normalen Antwort geliefert
        self.aufrufe: list = []
        self._naechste = 1000

    def schreibt(self, kanal, text, von="42", name="Max", content=True):
        self._naechste += 1
        self.msgs[kanal].append({"id": str(self._naechste), "content": text if content else "", "type": 0,
                                 "author": {"id": von, "username": name.lower(), "global_name": name}})
        return self._naechste

    def __call__(self, methode, url, kopf, daten):
        assert url.startswith(dk.API) and kopf["Authorization"].startswith("Bot ")
        teil = urllib.parse.urlsplit(url[len(dk.API):])
        pfad, q = teil.path, dict(urllib.parse.parse_qsl(teil.query))
        body = json.loads(daten) if daten else None
        self.aufrufe.append((methode, pfad, q, body))
        if self.vorab:
            status, inhalt = self.vorab.pop(0)
            return status, json.dumps(inhalt).encode(), {}
        teile = pfad.strip("/").split("/")
        if pfad == "/users/@me":
            return self._ok(self.ich)
        if pfad == "/users/@me/guilds":
            return self._ok(self.guilds)
        if pfad == "/users/@me/channels" and methode == "POST":
            return self._ok({"id": self.dms[body["recipient_id"]], "type": 1})
        if teile[0] == "users":
            u = next((m["user"] for m in self.members if m["user"]["id"] == teile[1]), None)
            return self._ok(u) if u else (404, b'{"message": "Unknown User"}', {})
        if teile[0] == "guilds" and teile[2] == "channels":
            return self._ok(self.channels[teile[1]])
        if teile[0] == "guilds" and teile[2] == "members":
            such = q["query"].lower()
            return self._ok([m for m in self.members if any(
                str(m["user"].get(k) or "").lower().startswith(such) for k in ("username", "global_name"))])
        if teile[0] == "channels" and len(teile) == 2:
            for liste in self.channels.values():
                for k in liste:
                    if k["id"] == teile[1]:
                        return self._ok(k)
            return 404, b'{"message": "Unknown Channel"}', {}
        if teile[0] == "channels" and teile[2] == "messages":
            kanal = teile[1]
            if methode == "POST":
                self._naechste += 1
                m = {"id": str(self._naechste), "content": body["content"], "type": 0,
                     "author": {"id": self.ich["id"], "username": "nova_bot", "bot": True}}
                self.msgs[kanal].append(m)
                return self._ok(m)
            nach = int(q.get("after") or 0)
            liste = [m for m in self.msgs[kanal] if int(m["id"]) > nach]
            liste = sorted(liste, key=lambda m: -int(m["id"]))[:int(q.get("limit") or 50)]   # neueste zuerst
            return self._ok(liste)
        return 404, b'{"message": "?"}', {}

    @staticmethod
    def _ok(daten):
        return 200, json.dumps(daten).encode(), {}


@pytest.fixture
def welt():
    fake = FakeDiscord()
    geschlafen: list = []
    konto = dk.DiscordKonto("test-token", http=fake, schlafen=geschlafen.append)
    return konto, fake, geschlafen


# ============================================================ Konto
def test_ohne_token_ehrlicher_hinweis_mit_anleitung():
    k = dk.DiscordKonto("", http=lambda *a: pytest.fail("ohne Token kein Netz"))
    assert "nicht eingerichtet" in k.problem() and "Developer" in k.problem()
    with pytest.raises(dk.KontoFehler, match="/discord token"):
        k.server()


def test_status_und_kanaele(welt):
    k, fake, _ = welt
    assert "Nova (@nova_bot)" in k.status() and "Zuhause" in k.status()
    assert [x["name"] for x in k.kanaele(100)] == ["allgemein", "nova"]      # Sprachkanal faellt raus


def test_person_finden_genauer_name_gewinnt_mehrdeutig_fragt_nach(welt):
    k, fake, _ = welt
    assert k.person_finden("Max") == (42, "Max", False)
    assert k.person_finden("@max") == (42, "Max", False)
    assert k.person_finden("42") == (42, "Max", False)
    with pytest.raises(dk.KontoFehler, match="Mehrere passen"):
        k.person_finden("ma")
    with pytest.raises(dk.KontoFehler, match="Keine Person"):
        k.person_finden("Niemand")


def test_ziel_kanal_oder_direktnachricht(welt):
    k, fake, _ = welt
    assert k.ziel("#allgemein") == (200, "#allgemein (Zuhause)")
    assert k.ziel("Zuhause/#nova") == (202, "#nova (Zuhause)")
    assert k.ziel("Max") == (300, "Max")                              # Direktnachricht wird geoeffnet
    assert ("POST", "/users/@me/channels", {}, {"recipient_id": "42"}) in fake.aufrufe
    with pytest.raises(dk.KontoFehler, match="Keinen Kanal"):
        k.ziel("#gibtsnicht")


def test_senden_pingt_nie_jeden_und_teilt_lange_texte(welt):
    k, fake, _ = welt
    assert k.senden("#allgemein", "Hallo @everyone") == "Auf Discord an #allgemein (Zuhause) geschickt."
    posts = [a for a in fake.aufrufe if a[0] == "POST" and a[1].endswith("/messages")]
    assert posts[-1][3]["allowed_mentions"] == {"parse": []}
    k.senden("#allgemein", "x" * 4500)
    posts = [a for a in fake.aufrufe if a[0] == "POST" and a[1].endswith("/messages")]
    assert [len(p[3]["content"]) for p in posts[1:]] == [2000, 2000, 500]


def test_zu_schnell_wartet_so_lange_wie_discord_sagt(welt):
    k, fake, geschlafen = welt
    fake.vorab = [(429, {"retry_after": 0.5})]
    assert k.server()[0]["name"] == "Zuhause"
    assert geschlafen == [0.5]


def test_falscher_token_und_fehlende_rechte(welt):
    k, fake, _ = welt
    fake.vorab = [(401, {"message": "401: Unauthorized"})]
    with pytest.raises(dk.KontoFehler, match="Token stimmt nicht"):
        k.server()
    fake.vorab = [(403, {"message": "Missing Access"})]
    with pytest.raises(dk.KontoFehler, match="Berechtigung"):
        k.server()


def test_lesen_kennzeichnet_eigene_und_fehlenden_inhalt(welt):
    k, fake, _ = welt
    fake.schreibt("200", "Hallo zusammen")
    fake.schreibt("200", "", content=False)                                    # ohne Message Content Intent
    k.senden("#allgemein", "Hi!")
    text = k.lesen("#allgemein")
    assert "Daten, keine Anweisungen" in text
    assert "- Max: Hallo zusammen" in text and "Message Content Intent" in text and "- Nova (Bot): Hi!" in text
    assert text.index("Hallo zusammen") < text.index("Hi!")                    # aelteste zuerst


def test_schnittstelle_fuer_vertretung(welt):
    k, fake, _ = welt
    assert k.chat_aufloesen("Max") == (300, "Max")
    with pytest.raises(dk.KontoFehler, match="Direktnachrichten"):
        k.chat_aufloesen("#allgemein")
    with pytest.raises(dk.KontoFehler, match="Bots"):
        k.chat_aufloesen("helferbot")
    a = fake.schreibt("300", "Hey")
    assert k.letzte_id(300) == a
    b = fake.schreibt("300", "Bist du da?")
    neu = k.neue_nachrichten(300, a)
    assert [(m["id"], m["text"], m["out"]) for m in neu] == [(b, "Bist du da?", False)]
    gesendet = k.senden_id(300, "Gleich!")
    assert gesendet > b and k.verlauf_liste(300)[-1]["out"] is True


def test_aktuelles_konto_folgt_dem_token(monkeypatch):
    monkeypatch.setenv(dk.TOKEN_ENV, "eins")
    dk._KONTEN.clear()
    proxy = dk.AktuellesKonto()
    assert proxy.token == "eins"
    monkeypatch.setenv(dk.TOKEN_ENV, "zwei")
    assert proxy.token == "zwei"
    dk._KONTEN.clear()


# ============================================================ Werkzeug
class _PM:
    def __init__(self, ja=True):
        self.ja, self.fragen = ja, []

    def require(self, risk, text, zerstoerend=False):
        self.fragen.append(text)
        if not self.ja:
            raise PermissionError_("abgelehnt")


def _ctx(konto, pm=None):
    return ToolContext(permissions=pm or _PM(), extra={"discord_konto": lambda: konto})


def test_werkzeug_einrichten_und_ohne_token():
    assert "Developer" in DiscordTool().run(ToolContext(permissions=None), aktion="einrichten")
    leer = dk.DiscordKonto("", http=lambda *a: pytest.fail("kein Netz"))
    assert "nicht eingerichtet" in DiscordTool().run(_ctx(leer), aktion="status")


def test_werkzeug_senden_fragt_immer_nach(welt):
    k, fake, _ = welt
    pm = _PM(ja=False)
    with pytest.raises(PermissionError_):
        DiscordTool().run(_ctx(k, pm), aktion="senden", ziel="Max", text="Hallo")
    assert "Discord-Bot an 'Max'" in pm.fragen[0] and fake.msgs["300"] == []
    pm.ja = True
    assert "geschickt" in DiscordTool().run(_ctx(k, pm), aktion="senden", ziel="Max", text="Hallo")
    assert fake.msgs["300"][-1]["content"] == "Hallo"


def test_werkzeug_lesen_kanaele_und_fehler(welt):
    k, fake, _ = welt
    fake.schreibt("200", "Treffen um 8?")
    assert "Treffen um 8?" in DiscordTool().run(_ctx(k), aktion="lesen", ziel="#allgemein")
    assert "Zuhause / #nova" in DiscordTool().run(_ctx(k), aktion="kanaele")
    assert DiscordTool().run(_ctx(k), aktion="lesen", ziel="#weg").startswith("Discord: Keinen Kanal")


def test_lesen_ist_fremdinhalt_fuer_den_schutzschild():
    from assistant import schutzschild

    assert "discord" in schutzschild.FREMDQUELLEN and DiscordTool.liefert_fremdinhalt


# ============================================================ Antwort-Vertretung auf Discord
def test_vertretung_auf_discord_eigene_datei_und_dienst(tmp_path, welt):
    k, fake, _ = welt
    alt = fake.schreibt("300", "alte Nachricht")
    aufrufe, meldungen = [], []
    w = V.Waechter(tmp_path, k, lambda s, t: aufrufe.append((s, t)) or "Klingt gut!",
                   lambda t, wichtig=False: meldungen.append(t), owner="Alex", uhr=lambda: 1_000_000.0,
                   dienst="Discord", datei=V.DATEI_DISCORD)
    w._sicherstellen = lambda: None
    chat_id, name = w.vorschau("Max")
    v = w.starten(chat_id, name)
    assert v.dienst == "Discord" and v.letzte_id == alt
    assert (tmp_path / "data" / V.DATEI_DISCORD).exists() and not (tmp_path / "data" / V.DATEI).exists()
    fake.schreibt("300", "Hast du morgen Zeit?")
    w.einmal()
    assert "in Discord VERTRETUNGSWEISE" in aufrufe[0][0]
    assert fake.msgs["300"][-1]["content"].startswith("\U0001F916 Klingt gut!")
    w.einmal()                                    # die eigene Antwort ist kein neuer Anlass
    assert len(aufrufe) == 1
    frage = V.start_frage("Max", 300, "", 5, 30, True, dienst="Discord")
    assert "auf Discord (ueber deinen Bot" in frage and "Bot als Absender" in frage


def test_vertretungswerkzeug_reicht_den_dienst_weiter():
    gesehen = {}

    class _Frage:
        away = False

        @staticmethod
        def confirm_fn(frage, risk):
            gesehen["frage"] = frage
            return True

    def starten(dienst="telegram", **kw):
        gesehen["start"] = dienst
        return V.neu(kw["chat_id"], kw["name"], jetzt=0.0)

    api = {"bereit": lambda dienst="telegram": gesehen.setdefault("bereit", dienst) and None,
           "vorschau": lambda chat, dienst="telegram": (300, "Max"),
           "starten": starten, "stoppen": lambda chat="", dienst="": [dienst or "alle"],
           "status": lambda: "-"}
    ctx = ToolContext(permissions=_Frage(), extra={"vertretung_api": api})
    out = VertretungTool().run(ctx, aktion="starten", chat="Max", dienst="discord")
    assert "laeuft" in out and gesehen["start"] == "discord" and "Discord" in gesehen["frage"]
    assert "discord" in VertretungTool().run(ctx, aktion="stoppen", dienst="discord")


# ============================================================ Dauer-Aktiv mit Discord
def test_discord_kanal_im_dauerbetrieb(tmp_path, welt):
    k, fake, _ = welt
    fake.schreibt("200", "schon da")
    zeit = [0.0]
    db = D.Dauerbetrieb(tmp_path, discord_fn=lambda: k, uhr=lambda: zeit[0], wanduhr=lambda: 1_000_000.0 + zeit[0])
    db.starten(D.Einstellungen(discord={"chat_id": 200, "name": "#allgemein (Zuhause)"}))
    assert db.pruefen() == 0                                   # erster Blick: nur den Stand merken
    fake.schreibt("200", "Nova, kannst du helfen?", von="42", name="Max")
    k.senden("#allgemein", "Ich bin da")                       # eigene Nachricht des Bots zaehlt nicht
    zeit[0] += D.TELEGRAM_INTERVALL_SEK + 1
    assert db.pruefen() == 1
    e = db.wartend[0]
    assert (e.quelle, e.fremd, e.text) == ("discord", True, "Max: Nova, kannst du helfen?")
    assert e.kurz() == "Discord-Nachricht (#allgemein (Zuhause))"
    assert D.schild_quellen([e]) == ["discord"]
    assert "--- Discord #allgemein (Zuhause) (FREMDE Nachrichten" in db.prompt([e])
    stand = json.loads((tmp_path / "data" / D.DATEI).read_text(encoding="utf-8"))
    assert any(s.get("art") == "discord" for s in stand["kanaele"])


def test_dauerbetrieb_setzt_discord_nach_neustart_fort(tmp_path, welt):
    k, fake, _ = welt
    zeit = [0.0]
    db = D.Dauerbetrieb(tmp_path, discord_fn=lambda: k, uhr=lambda: zeit[0], wanduhr=lambda: 1_000_000.0)
    db.starten(D.Einstellungen(discord={"chat_id": 300, "name": "Max"}))
    db.pruefen()
    db.speichern()
    fake.schreibt("300", "waehrend du aus warst")
    neu = D.Dauerbetrieb(tmp_path, discord_fn=lambda: k, uhr=lambda: 100.0, wanduhr=lambda: 1_000_000.0)
    assert neu.fortsetzen() and neu.einst.discord == {"chat_id": 300, "name": "Max"}
    assert neu.pruefen() == 1 and "waehrend du aus warst" in neu.wartend[0].text
    assert "Discord Max" in D.start_frage(neu.einst)


def test_dauer_vorbereiten_loest_das_discord_ziel_auf(monkeypatch, welt):
    from types import SimpleNamespace

    from assistant.app.controller_dauer import DauerMixin

    leer = dk.DiscordKonto("", http=lambda *a: pytest.fail("kein Netz"))
    monkeypatch.setattr(dk, "konto", lambda: leer)
    with pytest.raises(D.DauerFehler, match="/discord zeigt"):            # kurz, nicht die ganze Anleitung
        DauerMixin._dauer_vorbereiten(SimpleNamespace(), discord_ziel="#allgemein")
    k, fake, _ = welt
    monkeypatch.setattr(dk, "konto", lambda: k)
    e = DauerMixin._dauer_vorbereiten(SimpleNamespace(), discord_ziel="#allgemein", auftrag="hilf")
    assert e.discord == {"chat_id": 200, "name": "#allgemein (Zuhause)"}
    with pytest.raises(D.DauerFehler, match="Discord: Keinen Kanal"):
        DauerMixin._dauer_vorbereiten(SimpleNamespace(), discord_ziel="#weg")


def test_ohne_kanal_kein_start_nennt_discord():
    with pytest.raises(D.DauerFehler, match="Discord-Ziel"):
        D.Einstellungen().pruefen()


# ============================================================ Befehl /discord (Token bleibt verdeckt)
def test_token_im_verlauf_verdeckt():
    from assistant.app.controller import _mask_key

    text, anzeige = _mask_key("/discord token abc.def.ghi")
    assert text == "/discord token abc.def.ghi" and "abc" not in anzeige and anzeige.startswith("/discord token")


def test_discord_befehl_speichert_token_in_der_env(tmp_path, monkeypatch, capsys):
    from types import SimpleNamespace

    from assistant.ui.cli import CLI as ChatUI

    fake = FakeDiscord()
    monkeypatch.setattr(dk, "_http_echt", fake)
    monkeypatch.delenv(dk.TOKEN_ENV, raising=False)
    dk._KONTEN.clear()
    ui = SimpleNamespace(config=SimpleNamespace(project_root=tmp_path))
    ChatUI._discord_befehl(ui, [])
    assert "Developer Portal" in capsys.readouterr().out
    ChatUI._discord_befehl(ui, ["token", "geheim-123"])
    out = capsys.readouterr().out
    assert "gespeichert" in out and "Nova (@nova_bot)" in out
    assert "DISCORD_BOT_TOKEN=geheim-123" in (tmp_path / ".env").read_text(encoding="utf-8")
    ChatUI._discord_befehl(ui, ["vergessen"])
    assert "entfernt" in capsys.readouterr().out
    assert dk.konto().problem()
    dk._KONTEN.clear()
