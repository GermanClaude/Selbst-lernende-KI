"""Start-Gruss und Hintergrund-Wortmeldungen (Owner-Bugs 2026-12-09):
1. Nach dem Hochfahren sagte Nova "Guten Morgen, Master ..." auch um 16 Uhr - der Hinweis nannte keine Uhrzeit.
2. Autostart-Gruss und Proaktiv-Meldung oeffneten ueber provider.wait_fn eine "denkt nach"-Blase, endeten aber
   nur mit einer Hinweis-Karte (nie "done") -> die Blase zaehlte endlos ("denkt nach … 53 s")."""
from __future__ import annotations

import json
import queue
import time
from datetime import datetime
from types import SimpleNamespace

import pytest

from assistant.app.controller import AppController
from assistant.app.server import AppServer
from assistant.config import load_config
from assistant.tagesbrief import begruessung, gruss_korrigieren
from tests._fakes import AnthroClient, anthro_msg, text_block


@pytest.mark.parametrize("text,stunde,erwartet", [
    ("Guten Morgen, Master! Ich bin da und einsatzbereit.", 16, "Guten Tag, Master! Ich bin da und einsatzbereit."),
    ("Hey, guten Morgen! Woran arbeiten wir?", 20, "Hey, guten Abend! Woran arbeiten wir?"),
    ("Gute Nacht und los geht's", 9, "Guten Morgen und los geht's"),
    ("Guten  Morgen!", 13, "Guten Tag!"),                                   # auch mit doppeltem Leerzeichen
    ("Guten Tag! Bereit.", 14, "Guten Tag! Bereit."),                       # passt schon
    ("Ich bin da. Morgen geht es weiter.", 16, "Ich bin da. Morgen geht es weiter."),   # "Morgen" allein bleibt
    ("", 16, ""),
])
def test_gruss_wird_zur_uhrzeit_passend(text, stunde, erwartet):
    assert gruss_korrigieren(text, stunde) == erwartet


# ------------------------------------------------------------------ echte App
def _antwort(text):
    return (anthro_msg([text_block(text)]), [SimpleNamespace(type="text", text=text)])


@pytest.fixture
def server(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    cfg.anthropic_api_key = cfg.anthropic_api_key or "sk-ant-test-schluessel"
    # Gehirn festnageln: load_config wechselt automatisch auf einen Anbieter, dessen Schluessel in der
    # Umgebung steht - im vollen Testlauf hinterlaesst ein frueherer Test DEEPSEEK_API_KEY dort.
    cfg.provider.aktiv = "claude"
    srv = AppServer(lambda broadcast: AppController(cfg, broadcast))
    srv.start()
    srv.events = srv.hub.subscribe()
    try:
        yield srv
    finally:
        srv.controller.shutdown()
        srv.stop()


def _leeren(srv):
    alle = []
    while True:
        try:
            alle.append(json.loads(srv.events.get(timeout=0.3)))
        except queue.Empty:
            return alle


def _falscher_gruss():
    return "Guten Abend" if begruessung(datetime.now().hour) == "Guten Morgen" else "Guten Morgen"


def _karten(ereignisse):
    return [e["text"] for e in ereignisse if e.get("type") == "notice" and "\U0001F4A1" in str(e.get("text"))]


def test_kontrolle_normale_antworten_zeigen_die_denkblase_weiter(server):
    # Gegenprobe: ohne den Schutz erzeugt wait_fn wirklich ein "thinking"-Ereignis - sonst waeren die
    # Tests unten wertlos.
    _leeren(server)
    server.controller.brain.provider._waiting()
    assert [e for e in _leeren(server) if e.get("type") == "thinking"]


def test_autostart_hinweis_nennt_uhrzeit_und_passenden_gruss(server):
    hinweis = server.controller._autostart_hallo_hinweis()
    assert "Uhr" in hinweis and f'"{begruessung(datetime.now().hour)}"' in hinweis


def test_autostart_gruss_ohne_denkblase_und_mit_richtiger_tageszeit(server, monkeypatch):
    falsch = _falscher_gruss()
    server.controller.brain.provider.client = AnthroClient(
        [_antwort(f"{falsch}, Master! Ich bin da und einsatzbereit. Woran arbeiten wir?")])
    echt = time.sleep
    monkeypatch.setattr(time, "sleep", lambda s: echt(min(s, 0.01)))   # 2 s Start-Wartezeit abkuerzen
    _leeren(server)
    server.controller._autostart_begruessung()
    ereignisse = _leeren(server)
    assert not [e for e in ereignisse if e.get("type") == "thinking"]          # keine endlose Denk-Blase
    karten = _karten(ereignisse)
    assert karten and begruessung(datetime.now().hour) in karten[0] and falsch not in karten[0]
    assert server.controller.brain.provider.wait_fn is not None                 # fuer normale Antworten zurueck
    assert server.controller.busy is False


def test_proaktive_meldung_ohne_denkblase(server, monkeypatch):
    monkeypatch.setattr("assistant.premium.stufe", lambda root, *a, **k: "premium")
    falsch = _falscher_gruss()
    server.controller.brain.provider.client = AnthroClient(
        [_antwort(f"{falsch}! Dein Handy-Fernzugriff ist gerade aktiv.")])
    _leeren(server)
    assert server.controller._proaktiv_pruefen() is True
    ereignisse = _leeren(server)
    assert not [e for e in ereignisse if e.get("type") == "thinking"]
    karten = _karten(ereignisse)
    assert karten and falsch not in karten[0] and "Handy-Fernzugriff" in karten[0]
    assert server.controller.brain.provider.wait_fn is not None
