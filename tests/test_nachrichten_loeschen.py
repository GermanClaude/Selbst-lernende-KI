"""Nachrichten loeschen (assistant/nachrichten_loeschen.py): Anzeige, Modell-Verlauf, Zusammenfassungen, gemerkte
Fakten und Auftragsliste - beliebig viele, einzeln oder "ab hier neu anfangen"."""
from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request

import pytest

from assistant import nachrichten_loeschen as NL
from assistant.memory import Memory

SYS = {"role": "system", "content": "System"}


def _tc(i, name, **args):
    return {"role": "assistant", "content": "", "tool_calls": [
        {"id": i, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}


def _verlauf():
    """Drei Runden: einfache Frage, Aufgabe mit Werkzeugen (Text in zwei Teilen) und merken, Loop-Frage."""
    h = [
        {"role": "user", "text": "Wie wird das Wetter morgen?", "zeit": 100.0},
        {"role": "assistant", "text": "Sonnig, 20 Grad und kaum Wind.", "zeit": 101.0},
        {"role": "notice", "text": "Hinweis", "level": "info"},
        {"role": "user", "text": "Merk dir: ich mag Pizza Hawaii", "zeit": 200.0},
        {"role": "assistant", "text": "Ich schreibe es auf.Gemerkt, Pizza Hawaii ist notiert!", "zeit": 205.0},
        {"role": "user", "text": "Bau mir das Spiel fertig", "zeit": 300.0},
        {"role": "assistant", "text": "Ich pruefe den Ordner noch einmal.\n\n*(angehalten)*", "zeit": 400.0},
    ]
    m = [SYS,
         {"role": "user", "content": "Wie wird das Wetter morgen?"},
         {"role": "assistant", "content": "Sonnig, 20 Grad und kaum Wind."},
         {"role": "user", "content": "[Hinweis der App] \n\nMerk dir: ich mag Pizza Hawaii"},
         {**_tc("a", "merken", inhalt="Mag  Pizza Hawaii"), "content": "Ich schreibe es auf."},
         {"role": "tool", "tool_call_id": "a", "content": "Gemerkt (#1)"},
         {"role": "assistant", "content": "Gemerkt, Pizza Hawaii ist notiert!"},
         {"role": "user", "content": "Bau mir das Spiel fertig"},
         _tc("b", "shell_befehl", befehl="dir"),
         {"role": "tool", "tool_call_id": "b", "content": "..."},
         {"role": "assistant", "content": "Ich pruefe den Ordner noch einmal."}]
    return h, m


def test_zuordnung_und_ab_hier():
    h, m = _verlauf()
    zu, _st = NL.zuordnen(h, m)
    assert zu == {0: 0, 1: 0, 3: 1, 4: 1, 5: 2, 6: 2}
    e = NL.bereinigen(h, m, set(), ab=5)                       # der Loop: Frage + alles danach weg
    assert e.genau and e.messages == m[:7] and len(e.entfernt) == 4
    e = NL.bereinigen(h, m, set(), ab=6)                       # nur Novas letzte Antwort: die Frage bleibt stehen
    assert e.messages == m[:8]
    assert NL.bereinigen(h, m, set(), ab=0).messages == [SYS]


def test_auswahl_mitten_heraus():
    h, m = _verlauf()
    e = NL.bereinigen(h, m, {3, 4})                            # ganze Runde mit Werkzeugen
    assert e.genau and e.messages == m[:3] + m[7:] and NL.gemerktes(e.entfernt) == ["Mag Pizza Hawaii"]
    e = NL.bereinigen(h, m, {4})                               # nur die Antwort
    assert e.messages == m[:4] + m[7:]
    e = NL.bereinigen(h, m, {3})                               # nur die Frage: Platzhalter, Antwort bleibt
    assert e.messages[3] == {"role": "user", "content": NL.LUECKE} and e.messages[4:] == m[4:]
    e = NL.bereinigen(h, m, {2})                               # nur ein Hinweis: das Gehirn merkt nichts davon
    assert e.genau and e.messages == m


def test_schon_zusammengefasst_wird_neu_aufgebaut():
    h, m = _verlauf()
    verdichtet = [SYS, {"role": "user", "content": NL.ZUSAMMENFASSUNG + "\nMag Pizza Hawaii, Wetter sonnig."},
                  {"role": "assistant", "content": "Verstanden, ich habe den Kontext."}] + m[7:]
    e = NL.bereinigen(h, verdichtet, {3, 4})
    assert not e.genau
    alles = json.dumps(e.messages)
    assert "Pizza" not in alles and "Wetter" in alles and "Bau mir das Spiel" in alles
    assert [x["role"] for x in e.messages] == ["system", "user", "assistant", "user", "assistant"]
    e = NL.bereinigen(h, verdichtet, {5, 6})                   # liegt hinter der Zusammenfassung: die bleibt
    assert e.genau and e.messages == verdichtet[:3]


def test_gleicher_text_zweimal_trifft_die_richtige():
    h = [{"role": "user", "text": "Mach bitte weiter", "zeit": 1.0}, {"role": "assistant", "text": "Erster Teil fertig."},
         {"role": "user", "text": "Mach bitte weiter", "zeit": 2.0}, {"role": "assistant", "text": "Zweiter Teil fertig."}]
    m = [SYS] + [{"role": x["role"], "content": x["text"]} for x in h]
    assert NL.bereinigen(h, m, {2, 3}).messages == m[:3]
    assert NL.bereinigen(h, m, {0, 1}).messages == [SYS] + m[3:]


def test_claude_format_mit_werkzeugen():
    h = [{"role": "user", "text": "Schau in den Ordner bitte", "zeit": 1.0},
         {"role": "assistant", "text": "Da liegen drei Dateien drin."},
         {"role": "user", "text": "Danke dir vielmals", "zeit": 5.0}, {"role": "assistant", "text": "Gern geschehen!"}]
    m = [{"role": "user", "content": "Schau in den Ordner bitte"},
         {"role": "assistant", "content": [{"type": "tool_use", "id": "x", "name": "merken",
                                            "input": {"inhalt": "Ordner geprueft"}}]},
         {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "x", "content": "ok"}]},
         {"role": "assistant", "content": [{"type": "text", "text": "Da liegen drei Dateien drin."}]},
         {"role": "user", "content": "Danke dir vielmals"}, {"role": "assistant", "content": "Gern geschehen!"}]
    e = NL.bereinigen(h, m, {0, 1})
    assert e.messages == m[4:] and NL.gemerktes(e.entfernt) == ["Ordner geprueft"]
    assert NL.bereinigen(h, m, set(), ab=2).messages == m[:4]


def test_sehr_viele_nachrichten_sind_schnell():
    h, m = [], [SYS]
    for i in range(3000):
        h += [{"role": "user", "text": f"Frage Nummer {i} an dich", "zeit": float(i)},
              {"role": "assistant", "text": f"Antwort Nummer {i} von mir, ganz ausfuehrlich."}]
        m += [{"role": x["role"], "content": x["text"]} for x in h[-2:]]
    t = time.perf_counter()
    e = NL.bereinigen(h, m, {i for i in range(len(h)) if i % 4 < 2})
    assert len(e.messages) == 1 + 3000 and time.perf_counter() - t < 5


def test_zeitfenster():
    h, _m = _verlauf()
    assert NL.zeitfenster(h, {3, 4}) == [(199.0, 300.0)]
    assert NL.zeitfenster(h, {4}) == [(199.0, 300.0)]          # Antwort: zaehlt ab ihrer Frage
    assert NL.zeitfenster(h, {5, 6}) == [(299.0, float("inf"))]


# ------------------------------------------------------------------------------------------- Gedaechtnis
def test_gedaechtnis_vergisst_und_bleibt_vergessen(tmp_path):
    a, b = Memory(tmp_path / "a.db"), Memory(tmp_path / "b.db")
    a.faden_fn = b.faden_fn = lambda: "f1"
    a.remember("Alter Fakt")
    time.sleep(0.02)
    seit = time.time()
    time.sleep(0.02)
    a.remember("Neuer Fakt")
    a.remember("Alter Fakt")                                    # nur aufgefrischt -> darf nicht verschwinden
    a.add_episode("Zusammenfassung mit Geheimem")
    b.importieren(a.exportieren())
    assert a.inhalte_vergessen(["Neuer Fakt", "Alter Fakt"], seit) == 1
    assert a.episoden_seit_vergessen("f1", seit) == 1 and a.episoden_seit_vergessen("andere", 0) == 0
    a.faden_fn = lambda: ""
    a.add_episode("Ohne Chat-Zuordnung, aber danach entstanden")
    assert a.episoden_seit_vergessen("f1", time.time() + 5) == 0 and a.episoden_seit_vergessen("f1", seit) == 1
    a.importieren(b.exportieren())                              # die andere Nova hat es noch: kommt nicht zurueck
    assert a.recent_episodes() == [] and [f.content for f in a.top_facts()] == ["Alter Fakt"]
    b.importieren(a.exportieren())                              # und dort verschwindet es auch
    assert b.recent_episodes() == [] and "Neuer Fakt" not in [f.content for f in b.top_facts()]


# ------------------------------------------------------------------------------------------- Controller + API
@pytest.fixture
def nova(tmp_path):
    from assistant.app.controller import AppController
    from assistant.app.server import AppServer
    from assistant.config import load_config

    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    srv = AppServer(lambda broadcast: AppController(cfg, broadcast))
    srv.start()

    def ruf(pfad, body=None, schluessel=True):
        anfrage = urllib.request.Request(
            f"http://127.0.0.1:{srv.port}{pfad}", data=json.dumps(body).encode() if body is not None else None,
            headers={"Content-Type": "application/json", **({"X-KI-Token": srv.token} if schluessel else {})},
            method="POST" if body is not None else "GET")
        with urllib.request.urlopen(anfrage, timeout=30) as r:
            return json.loads(r.read())

    yield srv.controller, ruf
    srv.controller.shutdown()
    srv.stop()


def _fuellen(ctl):
    h, m = _verlauf()
    jetzt = time.time()
    for e in h:
        if "zeit" in e:
            e["zeit"] = jetzt - 1000 + e["zeit"]
    ctl.history[:] = h
    hat_system = bool(ctl.brain.provider.messages) and ctl.brain.provider.messages[0].get("role") == "system"
    ctl.brain.provider.messages = ([ctl.brain.provider.messages[0]] if hat_system else []) + m[1:]
    return jetzt


def test_api_ab_hier_loescht_ueberall(nova):
    ctl, ruf = nova
    _fuellen(ctl)
    ctl.auftraege.anlegen("Spiel fertig bauen", faden=ctl._gespraech_id() or "")
    ctl.memory.add_episode("Ging um das Spiel")
    with pytest.raises(urllib.error.HTTPError):
        ruf("/api/verlauf", {"aktion": "alles"}, schluessel=False)
    ms = ruf("/api/history")["messages"]
    assert all(x["nid"] for x in ms) and ms == ruf("/api/history")["messages"]
    r = ruf("/api/verlauf", {"aktion": "ab", "nid": ms[5]["nid"]})
    assert r["ok"] and r["geloescht"] == 2 and r["text"] == "Bau mir das Spiel fertig" and r["auftraege"] == 1
    assert r["zusammenfassungen"] == 1 and ctl.memory.recent_episodes() == []
    assert len(ruf("/api/history")["messages"]) == 5
    assert "Spiel" not in json.dumps([m for m in ctl.brain.provider.messages if m.get("role") != "system"])
    from assistant import gespraeche

    fid = ctl._gespraech_id()
    platte = gespraeche.laden(ctl.config.project_root, fid)     # sofort gesichert, nicht erst spaeter
    assert "Spiel" not in json.dumps(platte["anzeige"]) and len(platte["anzeige"]) == 5


def test_api_auswahl_vergisst_gemerktes_und_titel(nova):
    ctl, ruf = nova
    _fuellen(ctl)
    ctl._gespraech_id()
    ctl._gespraech_sichern_locked()
    ctl.memory.remember("Mag Pizza Hawaii")
    ms = ruf("/api/history")["messages"]
    r = ruf("/api/verlauf", {"aktion": "auswahl", "nids": [ms[0]["nid"], ms[1]["nid"], ms[3]["nid"], ms[4]["nid"]]})
    assert r["ok"] and r["geloescht"] == 4 and r["fakten"] == 1 and r["text"] == ""
    assert "Mag Pizza Hawaii" not in [f.content for f in ctl.memory.top_facts()]
    assert "Pizza" not in json.dumps(ctl.brain.provider.messages)
    titel = {e["id"]: e["titel"] for e in ctl._gespraeche_status()["liste"]}[ctl._gespraech_id()]
    assert titel == "Bau mir das Spiel fertig"                  # der alte Titel war die geloeschte Nachricht
    assert ruf("/api/verlauf", {"aktion": "auswahl", "nids": ["gibtsnicht"]})["ok"] is False
    assert ruf("/api/verlauf", {"aktion": "quatsch"})["ok"] is False


def test_loeschen_haelt_einen_loop_an_und_verwirft_die_zusammenfassung(nova):
    ctl, ruf = nova
    _fuellen(ctl)
    ctl.busy = True                                             # Nova haengt im Kreis
    angehalten = []

    def stop():
        angehalten.append(1)
        threading.Timer(0.2, lambda: setattr(ctl, "busy", False)).start()

    ctl.stop = stop
    ctl.brain._kompakt_ergebnis = (ctl.brain.provider, 1, "alte Zusammenfassung mit Geloeschtem")
    nummer = ctl.brain._kompakt_nummer
    r = ruf("/api/verlauf", {"aktion": "alles"})
    assert r["ok"] and angehalten == [1] and ctl.history == []
    assert ctl.brain._kompakt_ergebnis is None and ctl.brain._kompakt_nummer > nummer
    assert [m for m in ctl.brain.provider.messages if m.get("role") != "system"] == []
