"""Sofort-Antworten ohne Gehirn (assistant/sofortantwort.py): nur reiner Dank, nie Zustimmung."""
from __future__ import annotations

import random

import pytest

from assistant import sofortantwort as S


@pytest.mark.parametrize("text", ["danke", "Danke!", "Dankeschön", "danke dir", "vielen Dank", "Super, danke!",
                                  "ok danke", "thx", "Danke für die Hilfe", "danke 👍", "Merci :)"])
def test_reiner_dank_wird_sofort_beantwortet(text):
    assert S.antwort(text, zufall=random.Random(1)) in S.ANTWORTEN


@pytest.mark.parametrize("text", ["ok", "ja", "mach", "ja mach das", "danke, und jetzt noch die Datei loeschen",
                                  "danke aber das stimmt nicht", "Danke! Kannst du noch X?", ""])
def test_alles_andere_geht_ans_gehirn(text):
    assert S.antwort(text) is None


def test_nach_einer_frage_geht_auch_dank_ans_gehirn():
    assert S.antwort("danke", letzte_antwort="Soll ich die Datei auch gleich hochladen?") is None
    assert S.antwort("danke", letzte_antwort="Fertig - die Datei liegt auf dem Desktop.") is not None


# ================================================================ Sofort-Aktionen (assistant/sofortaktion.py)
from datetime import datetime

from assistant import sofortaktion as A


@pytest.mark.parametrize("text,ziel", [
    ("öffne Steam", "Steam"), ("Hey Nova, starte bitte Discord", "Discord"), ("mach mal Spotify auf", "Spotify"),
    ("öffne mir den Rechner", "Rechner"), ("Starte das Spiel Manor Lords", "Manor Lords"),
    ("kannst du Steam öffnen?", "Steam"), ("oeffne Word", "Word"),
])
def test_kurzbefehle_oeffnen(text, ziel):
    a = A.erkennen(text)
    assert a is not None and a.art == "starten" and a.ziel == ziel


@pytest.mark.parametrize("text", [
    "öffne die Datei test.txt", "starte Steam und dann Discord", "öffne https://x.de",
    "öffne den Ordner mit den Bildern", "starte das Projekt neu, weil es haengt", "Steam",
    "Kannst du mir erklaeren, wie man Steam oeffnet?", "öffne einen neuen Tab im Browser mit der Seite von Amazon"])
def test_kein_kurzbefehl(text):
    a = A.erkennen(text)
    assert a is None or a.art != "starten"


def test_uhr_und_datum():
    j = datetime(2026, 12, 15, 9, 5)
    assert A.erkennen("Wie spaet ist es?").art == "uhr" and A.uhrzeit(j) == "Es ist 09:05 Uhr."
    assert A.erkennen("welcher Tag ist heute").art == "datum"
    assert A.datum(j) == "Heute ist Dienstag, der 15. Dezember 2026."


def test_oeffnen_ueber_die_app_ohne_gehirn(tmp_path):
    from assistant.app.controller import AppController
    from assistant.app.server import AppServer
    from assistant.config import load_config
    from tests._fakes import AnthroClient
    from tests.test_app import _events_until, _req

    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    cfg.gehirnwahl.aktiv = True
    cfg.anthropic_api_key = cfg.anthropic_api_key or "sk-ant-test-schluessel"
    server = AppServer(lambda broadcast: AppController(cfg, broadcast))
    server.start()
    try:
        prov = server.controller.brain.provider
        prov.client = AnthroClient([])
        gestartet = []
        prov._exec_tool = lambda name, args: (gestartet.append((name, args)) or ("Gestartet: Steam.", False))
        server.events = server.hub.subscribe()
        assert _req(server, "/api/send", {"text": "öffne Steam"})[0] == 200
        events = _events_until(server, "done")
        assert "".join(e["text"] for e in events if e["type"] == "chunk").endswith("Ich habe Steam geöffnet.")
        assert gestartet == [("programm_starten", {"aktion": "starten", "ziel": "Steam"})]
        assert prov.client.messages.calls == 0
    finally:
        server.controller.shutdown()
        server.stop()
