"""Regressionstests zu einem Code-Review (Dezember 2026): Kreis-Eskalation im Gehirn (Denk-Tiefe, Uebergabe an ein
anderes Gehirn) und strengere Sofort-Aktionen. Fake-Gehirne, kein Netz.

Weitere Tests zum selben Review stehen bei den passenden Modulen: test_schlanke_werkzeuge.py (werkzeug_nutzen in
eingeschraenkten Laeufen), test_extern_stufe23.py (Fremd-App), test_kraftstufe.py (Denk-Tiefe im Provider),
test_sackgasse.py (Warte-Ausnahme) und test_schnellschreiben.py (Mail-Erkenner).
"""
from __future__ import annotations

import pytest

from assistant import sofortaktion as A
from assistant.cancel import Abgebrochen
from assistant.providers.base import KEINE_TEXTANTWORT
from assistant.sackgasse import KREIS_DENKEN
from tests.test_gehirnwahl import Fake, _brain


def _kreis(prov) -> None:
    """Wie im echten Provider: die Runde dreht sich im Kreis, die Denk-Tiefe geht auf "high"."""
    prov._sackgasse_start(True)
    prov._sackgasse.gesperrt_folge = KREIS_DENKEN
    prov._kreis_eskalation()
    assert prov.effort_override == "high"


# ================================================================ Kreis: Denk-Tiefe bleibt nicht auf "high"
@pytest.mark.parametrize("autopilot,vorher", [(True, "low"), (False, None)])
def test_stopp_im_kreis_setzt_denktiefe_zurueck(tmp_path, monkeypatch, autopilot, vorher):
    # Stopp-Knopf mitten im Kreis: vorher blieb "high" stehen - und _autopilot_vor hielt es danach fuer den
    # Live-Modus ("hat Vorrang"), also fuer immer.
    brain, erst, _gebaut, mem, team = _brain(tmp_path)
    monkeypatch.setattr(team, "verfuegbare_gehirne", lambda cfg: ["deepseek"])
    brain.config.gehirnwahl.aktiv = autopilot
    erst.effort_override = vorher                      # "low" = Sprachmodus "schnell antworten"

    def kreis_dann_stopp(user_text, on_text=None, **kw):
        _kreis(erst)
        raise Abgebrochen()

    erst.respond = kreis_dann_stopp
    with pytest.raises(Abgebrochen):
        brain.respond("Bau mir ein Python-Skript")
    assert erst.effort_override == vorher and not erst._kreis_denken
    del erst.respond                                   # wieder das normale Fake-Gehirn
    brain.respond("hallo")
    assert erst.gesehen_effort[-1] != "high"
    assert erst.effort_override == vorher
    mem.close()


def test_ausweich_gehirn_bekommt_nicht_das_kreis_high(tmp_path, monkeypatch):
    # Runde scheitert nach einem Kreis (Fehler 401) -> Ausweich-Gehirn. Es uebernahm bisher das "high" des Kreises
    # als seine feste Denk-Tiefe.
    brain, erst, gebaut, mem, team = _brain(tmp_path, aktiv_fehler=401)
    monkeypatch.setattr(team, "verfuegbare_gehirne", lambda cfg: ["deepseek", "gemini"])
    erst.effort_override = "low"
    echt = erst.respond

    def kreis_dann_fehler(user_text, on_text=None, **kw):
        _kreis(erst)
        return echt(user_text, on_text=on_text, **kw)

    erst.respond = kreis_dann_fehler
    assert brain.respond("hallo") == "Antwort von gemini"
    assert gebaut[0].gesehen_effort == ["low"] and gebaut[0].effort_override == "low"
    assert erst.effort_override == "low"
    mem.close()


def test_nachbesserung_nach_gegenpruefung_im_kreis(tmp_path, monkeypatch):
    # Die Nachbesserung (Gegenpruefung) lief NACH dem Zuruecksetzen der Antwort: ein Kreis darin liess die
    # Denk-Tiefe auf "high" stehen - und mit erlaubter Uebergabe endete sie ohne Text ("(keine Textantwort)").
    brain, erst, gebaut, mem, team = _brain(tmp_path)
    monkeypatch.setattr(team, "verfuegbare_gehirne", lambda cfg: ["deepseek", "gemini"])
    brain.config.gehirnwahl.gruendlich = "immer"

    def fabrik(config, system, registry, ctx, provider_name=None, **kw):
        p = Fake(brain.config, mem, provider_name)
        p.pruef_antwort = "1. In main.py fehlt die Fehlerbehandlung."
        gebaut.append(p)
        return p

    brain._fabrik = fabrik
    erst.text = "Der Himmel ist blau wegen der Rayleigh-Streuung. " * 12
    echt = erst.respond
    in_nachbesserung = []

    def respond(user_text, on_text=None, **kw):
        if user_text.startswith("Gegenpruefung"):
            in_nachbesserung.append(erst.kreis_hilfe_moeglich)
            _kreis(erst)
            erst.messages.append({"role": "user", "content": user_text})
            return KEINE_TEXTANTWORT
        return echt(user_text, on_text=on_text, **kw)

    erst.respond = respond
    antwort = brain.respond("Erklaer mir ausfuehrlich, warum der Himmel blau ist, und begruende es physikalisch")
    assert in_nachbesserung == [False]                 # dort darf ein Kreis nie "Runde beenden" heissen
    assert erst.effort_override is None and not erst._kreis_denken
    assert KEINE_TEXTANTWORT not in antwort and "Fehlerbehandlung" in antwort
    mem.close()


# ================================================================ Kreis: Uebergabe an ein anderes Gehirn
def test_kreis_hilfe_gilt_nur_fuer_die_hauptrunde(tmp_path, monkeypatch):
    brain, erst, _gebaut, mem, team = _brain(tmp_path)
    monkeypatch.setattr(team, "verfuegbare_gehirne", lambda cfg: ["deepseek", "gemini"])
    gesehen = []
    echt = erst.respond

    def respond(user_text, on_text=None, **kw):
        gesehen.append(erst.kreis_hilfe_moeglich)
        return echt(user_text, on_text=on_text, **kw)

    erst.respond = respond
    brain.respond("Bau mir ein Python-Skript fuer Backups")
    assert gesehen == [True] and erst.kreis_hilfe_moeglich is False
    # Auch ein Stopp mitten in der Runde laesst die Erlaubnis nicht stehen.
    def stopp(user_text, on_text=None, **kw):
        raise Abgebrochen()

    erst.respond = stopp
    with pytest.raises(Abgebrochen):
        brain.respond("Bau mir ein Python-Skript fuer Backups")
    assert erst.kreis_hilfe_moeglich is False
    mem.close()


def test_kreis_ohne_startbares_zweites_gehirn_arbeitet_selbst_weiter(tmp_path, monkeypatch):
    # Laesst sich das andere Gehirn nicht starten, endete die Antwort bisher mit "(keine Textantwort)".
    brain, erst, _gebaut, mem, team = _brain(tmp_path)
    monkeypatch.setattr(team, "verfuegbare_gehirne", lambda cfg: ["deepseek", "gemini"])

    def kaputt(*a, **k):
        raise RuntimeError("nicht startbar")

    brain._fabrik = kaputt
    aufrufe = []

    def respond(user_text, on_text=None, **kw):
        aufrufe.append((user_text, erst.kreis_hilfe_moeglich, erst.effort_override))
        if len(aufrufe) == 1:
            erst.kreis_hilfe = True                    # Provider meldet: dreht sich im Kreis, Runde beendet
            erst._sackgasse = type("S", (), {"letzter_gesperrter": "shell_befehl"})()
            return KEINE_TEXTANTWORT
        return "Erledigt auf einem anderen Weg."

    erst.respond = respond
    antwort = brain.respond("Bau mir ein Python-Skript fuer Backups")
    assert antwort == "Erledigt auf einem anderen Weg."
    assert brain.provider is erst and len(aufrufe) == 2
    weiter_text, moeglich, effort = aufrufe[1]
    assert "ANDEREN Weg" in weiter_text and "shell_befehl" in weiter_text
    assert moeglich is False and effort == "high"
    assert erst.effort_override is None
    mem.close()


# ================================================================ Sofort-Aktionen: nur eindeutige App-Namen
@pytest.mark.parametrize("text", [
    "starte das Spiel neu", "starte neu", "starte den PC neu", "starte Windows neu", "starte den Rechner neu",
    "starte ein neues Gespr\u00e4ch", "starte ein neues Gespraech", "starte einen neuen Chat",
    "starte eine neue Unterhaltung", "starte das Spiel von vorne", "starte ein neues Spiel",
    "starte Spotify nicht", "\u00f6ffne Steam nicht", "starte blo\u00df nicht Steam",
    "starte den Timer", "starte den Download", "starte die Musik", "mach das Licht auf", "mach die Augen auf",
    "\u00f6ffne das Fenster", "starte den Computer", "\u00f6ffne meine Mails", "\u00f6ffne ein Terminal",
    "starte powershell -c calc", "starte format c", "starte shutdown -s", "\u00f6ffne google.de",
])
def test_unklare_ziele_gehen_ans_gehirn(text):
    assert A.erkennen(text) is None


@pytest.mark.parametrize("text,ziel", [
    ("\u00f6ffne Steam", "Steam"), ("starte Counter-Strike 2", "Counter-Strike 2"), ("\u00f6ffne ChatGPT", "ChatGPT"),
    ("\u00f6ffne den Explorer", "Explorer"), ("starte League of Legends", "League of Legends"),
])
def test_eindeutige_app_namen_bleiben_sofort(text, ziel):
    a = A.erkennen(text)
    assert a is not None and a.art == "starten" and a.ziel == ziel


def test_abgelehnter_start_fragt_nicht_noch_einmal(tmp_path):
    # Sagt der Mensch bei der Rueckfrage Nein, kommt eine kurze Antwort - die Nachricht geht NICHT ans Gehirn
    # (das fragte bisher dieselbe Frage gleich noch einmal).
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
        versucht = []
        prov._exec_tool = lambda name, args: (versucht.append(name)
                                              or ("Fehler bei 'programm_starten': Vom Nutzer abgelehnt.", True))
        server.events = server.hub.subscribe()
        assert _req(server, "/api/send", {"text": "\u00f6ffne Steam"})[0] == 200
        events = _events_until(server, "done")
        assert "".join(e["text"] for e in events if e["type"] == "chunk").endswith(A.ABGELEHNT_ANTWORT)
        assert versucht == ["programm_starten"]
        assert prov.client.messages.calls == 0
    finally:
        server.controller.shutdown()
        server.stop()
