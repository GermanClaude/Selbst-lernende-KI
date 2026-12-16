"""Schnellschreiben (assistant/schnellschreiben.py): Erkennen, Mail in einem Aufruf, lange Texte parallel, und der
Weg ueber den Controller (Entwurf-Karte statt Senden). Fake-Gehirne, kein Netz."""
from __future__ import annotations

import json
import threading
import time

import pytest

from assistant import schnellschreiben as S
from tests._fakes import DSClient, ds_text_chunk, ds_usage_chunk


@pytest.mark.parametrize("text,art,an", [
    ("Schreib eine Mail an tom@example.org, dass ich morgen spaeter komme", "mail", "tom@example.org"),
    ("Kannst du eine E-Mail an Max Mustermann verfassen wegen der Rechnung?", "mail", ""),
    ("Formulier mir bitte eine kurze Mail an den Vermieter: die Heizung ist kaputt", "mail", ""),
    ("Bitte eine Bewerbungs-Mail schreiben fuer die Stelle als Elektriker", "mail", ""),
])
def test_mail_auftraege_werden_erkannt(text, art, an):
    a = S.erkennen(text)
    assert a is not None and a.art == art and a.an == an


def test_empfaenger_name_und_laenge():
    a = S.erkennen("Schreib eine sehr ausfuehrliche Mail an Max Mustermann ueber unser Projekt")
    assert a.an_name == "Max Mustermann" and a.woerter == 600
    assert S.erkennen("Schreib eine kurze Mail an Lisa: bin gleich da").woerter == 80
    assert S.erkennen("Schreib eine Mail an Tom mit 16 Seiten Projektbericht").woerter == 16 * S.WOERTER_PRO_SEITE


@pytest.mark.parametrize("text", [
    "Antworte auf die letzte Mail von Tom",        # braucht erst das Postfach
    "Lies meine Mails",
    "Was steht in der Mail von der Bank?",
    "Schreib mir einen kurzen Text ueber Katzen",  # kurzer Text: normaler Weg
    "Wie spaet ist es?",
    "Schick die Mail an Tom ab",                     # den vorhandenen Entwurf senden, keine neue Mail
    "Sende den Entwurf",
])
def test_kein_schnellweg(text):
    assert S.erkennen(text) is None


@pytest.mark.parametrize("text", [
    "Mach den Mail-Client auf",                                   # Programm oeffnen
    "Mach Thunderbird auf und check meine Mail",
    "Schick die Mail an Tom weiter",                              # weiterleiten (vorhandene Mail)
    "Schick mir eine Mail, wenn der Download fertig ist",         # Benachrichtigung spaeter
    "Schreib mir eine Mail, wenn der Download fertig ist",
    "mach eine Zusammenfassung der Mail",
    "Mach mir eine Notiz, dass ich Tom eine Mail schreiben muss",  # Notiz, kein Mail-Auftrag
    "Schreib mir die Mail-Adresse von Tom auf",
    "Schick Tom jeden Morgen eine Mail mit dem Wetter",           # wiederkehrend = Zeitplan
])
def test_nur_das_wort_mail_ist_kein_schreibauftrag(text):
    # Review: der Mail-Erkenner fing auch solche Auftraege ab und machte daraus einen Entwurf ohne Werkzeuge.
    assert S.erkennen(text) is None


@pytest.mark.parametrize("text,an_name", [
    ("Schreib eine Mail an Tom, dass ich spaeter komme", "Tom"),
    ("Nova, schreib bitte eine Mail an Tom", "Tom"),
    ("Kannst du Tom eine Mail schreiben?", ""),
    ("Schick Tom eine Mail, dass ich spaeter komme", ""),
    ("Sende eine E-Mail an Lisa: Termin verschoben", "Lisa"),
])
def test_schreibauftraege_bleiben_schnell(text, an_name):
    a = S.erkennen(text)
    assert a is not None and a.art == "mail" and a.an_name == an_name


def test_langer_text_wird_erkannt():
    a = S.erkennen("Schreib einen Bericht ueber erneuerbare Energien, 16 Seiten")
    assert a.art == "text" and a.woerter == 16 * S.WOERTER_PRO_SEITE


def test_mail_zerlegen():
    assert S.mail_zerlegen("Betreff: Hallo Tom\n\nHi Tom,\nbis morgen!") == ("Hallo Tom", "Hi Tom,\nbis morgen!")
    assert S.mail_zerlegen("**Betreff:** Termin\n\nText") == ("Termin", "Text")
    assert S.mail_zerlegen("nur Text") == ("", "nur Text")


class FakeProv:
    def __init__(self):
        self.gefragt = []
        self.lock = threading.Lock()

    def schnell_schreiben(self, system, prompt, on_text=None, max_tokens=1500):
        self.system = system
        text = "Betreff: Spaeter\n\nHallo Tom,\nich komme morgen spaeter.\nViele Gruesse"
        for teil in text.split(" "):
            if on_text:
                on_text(teil + " ")
        return text

    def ask_once(self, prompt, max_tokens=1500):
        with self.lock:
            self.gefragt.append(prompt)
        if "Gib NUR JSON" in prompt:
            return json.dumps({"titel": "Energie", "abschnitte": [{"ueberschrift": f"Teil {i}", "inhalt": "x"}
                                                                  for i in range(1, 9)]})
        time.sleep(0.2)                                  # jeder Abschnitt braucht "Zeit"
        nr = prompt.split("DEIN Abschnitt (")[1].split(" von")[0]
        return f"Inhalt von Abschnitt {nr}."


def test_mail_in_einem_aufruf():
    gezeigt = []
    a = S.erkennen("Schreib eine Mail an tom@example.org, dass ich morgen spaeter komme")
    e = S.mail_schreiben(FakeProv(), type("C", (), {"about": {"name": "Nathan"}})(), a, on_text=gezeigt.append)
    assert e == {"betreff": "Spaeter", "text": "Hallo Tom,\nich komme morgen spaeter.\nViele Gruesse",
                 "an": "tom@example.org", "an_name": ""}
    assert len(gezeigt) > 3                              # live gestreamt


def test_langer_text_schreibt_abschnitte_gleichzeitig():
    p = FakeProv()
    t0 = time.monotonic()
    r = S.lang_schreiben(p, object(), S.Auftrag("text", "Bericht, 8 Seiten", woerter=3600))
    dauer = time.monotonic() - t0
    assert r["abschnitte"] == 8 and r["titel"] == "Energie"
    assert r["text"].index("Inhalt von Abschnitt 1.") < r["text"].index("Inhalt von Abschnitt 8.")
    assert "## Teil 3" in r["text"]
    assert dauer < 1.0                                   # 8 x 0,2 s nacheinander waeren 1,6 s


def test_deepseek_schnell_schreiben_streamt_ohne_werkzeuge(tmp_path):
    from assistant.config import load_config
    from assistant.memory import Memory
    from assistant.permissions import PermissionManager
    from assistant.providers.deepseek_provider import DeepSeekProvider
    from assistant.tools import ToolContext, build_registry

    cfg = load_config()
    mem = Memory(tmp_path / "m.sqlite3")
    ctx = ToolContext(permissions=PermissionManager(cfg.permissions, cfg.workspace_path), memory=mem)
    client = DSClient([[ds_text_chunk("Betreff: X\n\n"), ds_text_chunk("Hallo"), ds_usage_chunk(10, 5)]])
    p = DeepSeekProvider(cfg, "SYS", build_registry(), ctx, client=client)
    gemessen = []
    p.messung_fn = lambda name, erstes, dauer: gemessen.append(name)
    gezeigt = []
    assert p.schnell_schreiben("SYSTEM", "Mail an Tom", on_text=gezeigt.append) == "Betreff: X\n\nHallo"
    kw = client.chat.completions.last_kwargs
    assert "tools" not in kw and kw["stream"] and kw["messages"][0] == {"role": "system", "content": "SYSTEM"}
    assert gezeigt == ["Betreff: X\n\n", "Hallo"] and gemessen == ["deepseek"]
    assert p.messages[1:] == []                          # nichts im Verlauf des Gehirns
    mem.close()


# ================================================================ Ueber die App (HTTP + Ereignisse)
def test_mail_auftrag_ergibt_entwurf_karte_und_danke_braucht_kein_gehirn(tmp_path):
    from types import SimpleNamespace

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
        prov.client = AnthroClient([])                       # die Werkzeug-Schleife darf NICHT laufen
        aufrufe = []

        def schnell(system, prompt, on_text=None, max_tokens=1500):
            aufrufe.append(prompt)
            text = "Betreff: Termin morgen\n\nHallo Tom,\nich komme morgen eine Stunde spaeter.\nGruss"
            on_text(text)
            return text

        prov.schnell_schreiben = schnell
        server.events = server.hub.subscribe()
        assert _req(server, "/api/send", {"text": "Schreib eine Mail an tom@example.org, dass ich morgen "
                                                  "eine Stunde spaeter komme"})[0] == 200
        events = _events_until(server, "done")
        karte = next(e for e in events if e["type"] == "mail_entwurf")
        assert karte["an"] == "tom@example.org" and karte["betreff"] == "Termin morgen"
        assert "eine Stunde spaeter" in karte["text"] and len(aufrufe) == 1
        assert prov.client.messages.calls == 0                       # keine Werkzeug-Schleife
        assert "noch NICHT gesendet" in prov.messages[-1]["content"]      # Nova weiss: nur Entwurf

        vorher = len(aufrufe)
        assert _req(server, "/api/send", {"text": "danke!"})[0] == 200
        events = _events_until(server, "done")
        antwort = "".join(e["text"] for e in events if e["type"] == "chunk")
        from assistant import sofortantwort

        assert antwort in sofortantwort.ANTWORTEN and len(aufrufe) == vorher
        assert prov.client.messages.calls == 0                       # auch hier kein Gehirn
    finally:
        server.controller.shutdown()
        server.stop()
