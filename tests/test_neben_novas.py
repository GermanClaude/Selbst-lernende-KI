"""Neben-Novas (Owner-Wunsch 16.12.2026): Nova teilt sich auf - parallele Spuren mit Namen, Auftraegen, Warten und
Ergebnis; Fenster "Nova-Team". Ohne echte Gehirne: der Server ist ein kleiner Stellvertreter."""
from __future__ import annotations

import threading
from types import SimpleNamespace

from assistant.neben_novas import MAX_NEBEN, NAMEN, Team
from assistant.tools.base import ToolContext
from assistant.tools.neben_nova_tool import NebenNovaTool


class _Spur:
    def __init__(self, name):
        self.spur_name, self.busy, self.history, self.gesendet = name, False, [], []

    def submit(self, text, images=None):
        self.gesendet.append((text, images))
        self.history.append({"role": "user", "text": text})
        return {"ok": True}


class _Server:
    def __init__(self):
        self.lanes = {"haupt": _Spur("Haupt")}

    def lane_neu(self, spur, name=""):
        self.lanes[spur] = _Spur(name)
        return self.lanes[spur]

    def lane_schliessen(self, spur):
        self.lanes.pop(spur, None)


def _pm():
    return SimpleNamespace(require=lambda *a, **k: None)


def test_starten_vergibt_namen_und_schickt_den_auftrag_mit_kopf():
    team = Team(_Server())
    r = team.starten("Recherchiere Preise fuer Laptops")
    assert r["ok"] and r["name"] == NAMEN[0] and r["spur"].startswith("neben-")
    _s, ctl = team.finde(NAMEN[0])
    text = ctl.gesendet[0][0]
    assert text.startswith(f"[Du bist {NAMEN[0]}, eine Neben-Nova") and text.endswith("Recherchiere Preise fuer Laptops")
    assert team.starten("x")["name"] == NAMEN[1]                 # Namen werden nicht doppelt vergeben
    assert team.starten("y", name="Rex!")["name"] == "Rex"        # eigener Name (bereinigt)
    assert team.starten("z", name="rex")["name"] == NAMEN[2]      # schon vergeben -> naechster freier


def test_mensch_startet_ohne_kopf_und_haupt_spur_zaehlt_nicht():
    server = _Server()
    team = Team(server)
    r = team.starten("Hallo", von_mensch=True)
    assert server.lanes[r["spur"]].gesendet[0][0] == "Hallo"
    assert [n["name"] for n in team.liste()] == [r["name"]]       # Haupt-Spur ist keine Neben-Nova


def test_grenze_von_zehn():
    team = Team(_Server())
    for i in range(MAX_NEBEN):
        assert team.starten(f"a{i}")["ok"]
    assert not team.starten("zu viel")["ok"]


def test_warten_ergebnis_schliessen():
    server = _Server()
    team = Team(server)
    spur = team.starten("Teil A", name="Mira")["spur"]
    ctl = server.lanes[spur]
    ctl.busy = True

    def fertig():
        ctl.history.append({"role": "assistant", "text": "Ergebnis A: 3 Laptops gefunden."})
        ctl.busy = False

    threading.Timer(0.15, fertig).start()
    assert team.warten("Mira", max_sekunden=5, schritt=0.05) is True
    assert team.letzte_antwort(ctl) == "Ergebnis A: 3 Laptops gefunden."
    stopp = threading.Event()
    stopp.set()
    ctl.busy = True
    assert team.warten("", max_sekunden=5, abbruch=stopp, schritt=0.05) is False
    assert team.schliessen("Mira")["ok"] and team.liste() == []


def test_werkzeug_ablauf():
    server = _Server()
    team = Team(server)
    geoeffnet = []
    ctx = ToolContext(permissions=_pm(), extra={"neben_novas": team, "team_fenster": lambda: geoeffnet.append(1) or {"fenster": "nativ"},
                                               "config": SimpleNamespace(conversation=SimpleNamespace(parallel_arbeiten="fragen"))})
    t = NebenNovaTool()
    out = t.run(ctx, "starten", auftrag="Schreib die Einleitung", name="Juno")
    assert "Juno arbeitet jetzt" in out and geoeffnet == [1]
    assert "Juno: fertig/bereit" in t.run(ctx, "status")
    spur, ctl = team.finde("Juno")
    ctl.history.append({"role": "assistant", "text": "Einleitung fertig."})
    assert "fertig" in t.run(ctx, "warten", name="Juno", sekunden=2)
    assert "Einleitung fertig." in t.run(ctx, "ergebnis", name="Juno")
    assert "geschickt" in t.run(ctx, "nachricht", name="Juno", text="Kuerzer bitte")
    assert ctl.gesendet[-1][0] == "Kuerzer bitte"
    assert "geschlossen" in t.run(ctx, "schliessen", name="Juno")


def test_werkzeug_ohne_haupt_nova_oder_ausgeschaltet():
    t = NebenNovaTool()
    assert "nur in der Haupt-Nova" in t.run(ToolContext(permissions=_pm(), extra={}), "starten", auftrag="x")
    ctx = ToolContext(permissions=_pm(), extra={"neben_novas": Team(_Server()),
                                               "config": SimpleNamespace(conversation=SimpleNamespace(parallel_arbeiten="aus"))})
    assert "ausgeschaltet" in t.run(ctx, "starten", auftrag="x")
