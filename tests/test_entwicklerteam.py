"""Reiter 'Entwickler-Team' (assistant/entwicklerteam.py + App-Anbindung) - ohne Netz, ohne echte Gehirne."""
from __future__ import annotations

import hashlib
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from assistant import ecc, team
from assistant.entwicklerteam import EntwicklerTeam
from tests.test_ecc import LISTE, PLANER, PRUEFER

STATIC = Path(__file__).resolve().parents[1] / "assistant" / "app" / "static"


@pytest.fixture
def umgebung(tmp_path, monkeypatch):
    """Kleine Pruefliste (3 Rollen), Rollen-Ordner und Arbeitsordner in tmp, Premium Max."""
    dateien = {"agents/planner.md": PLANER.encode(), "agents/python-reviewer.md": PRUEFER.encode(),
               "agents/security-reviewer.md": LISTE.encode(), "LICENSE": b"MIT License\n\nCopyright (c) Test"}
    sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731
    monkeypatch.setattr(ecc.PL, "COMMIT", "b" * 40)
    monkeypatch.setattr(ecc.PL, "LIZENZ", ("LICENSE", len(dateien["LICENSE"]), sha(dateien["LICENSE"])))
    monkeypatch.setattr(ecc.PL, "ROLLEN", tuple((p.split("/")[1], len(b), sha(b)) for p, b in dateien.items()
                                                if p.startswith("agents/")))
    monkeypatch.setattr(ecc, "ordner", lambda: tmp_path / "Nova" / "ecc")
    stufe = {"wert": "max"}
    monkeypatch.setattr("assistant.premium.stufe", lambda root, *a, **k: stufe["wert"])

    def holen(url, max_bytes):
        return dateien[url.split("/" + "b" * 40 + "/", 1)[1]]

    cfg = SimpleNamespace(project_root=tmp_path, workspace_path=tmp_path / "Arbeitsordner",
                          active_provider="deepseek", anthropic_api_key="sk-test")
    return SimpleNamespace(cfg=cfg, holen=holen, stufe=stufe, tmp=tmp_path)


class _Ereignisse:
    def __init__(self):
        self.liste, self.ende, self.geladen = [], threading.Event(), threading.Event()

    def __call__(self, ev):
        self.liste.append(ev)
        if ev.get("ende"):
            self.ende.set()
        if ev.get("neu_laden"):
            self.geladen.set()


def _team(u, team_fn=None, **kw):
    ev = _Ereignisse()
    et = EntwicklerTeam(u.cfg, "REG", "CTX", ev, team_fn=team_fn,
                        laden_fn=lambda melde=None: ecc.herunterladen(holen=u.holen, melde=melde), **kw)
    return et, ev


def _geladen(u, team_fn=None, **kw):
    ecc.herunterladen(holen=u.holen)
    return _team(u, team_fn, **kw)


def _fake_team(gesehen, warten=None):
    """Spielt einen Lauf mit zwei Phasen durch und meldet strukturiert wie team.team_ausfuehren."""
    def fn(config, registry, ctx, aufgabe, *, rollen, max_teilaufgaben, werkzeug_modus, routing, cancel_event,
           on_schritt, on_nutzung=None, durchlaeufe=1, ersatz=False, direktorin=False, zusatz_mitglieder=None):
        gesehen.update(rollen=[r.name for r in rollen], teile=max_teilaufgaben, modus=werkzeug_modus,
                       routing=routing, registry=registry, ctx=ctx, on_nutzung=on_nutzung,
                       durchlaeufe=durchlaeufe, ersatz=ersatz, direktorin=direktorin)
        on_schritt({"art": "aufteilen", "mitglieder": ["deepseek"]})
        on_schritt({"art": "plan", "hinweis": "Nur ein Gehirn verfuegbar (DeepSeek).", "teilaufgaben": [
            {"nr": 1, "gehirn": "deepseek", "rolle": "planner", "phase": 1, "art": "logik", "auftrag": "Plane"},
            {"nr": 2, "gehirn": "claude", "rolle": "python-reviewer", "phase": 3, "art": "code", "auftrag": "Pruefe"}]})
        on_schritt({"art": "phase", "phase": 1, "anzahl": 1})
        on_schritt({"art": "start", "nr": 1})
        if warten is not None:
            warten.wait(5)
        on_schritt({"art": "fertig", "nr": 1, "sekunden": 2.5, "fehler": "", "text": "## Plan\n1. bauen"})
        ergebnisse = [team.Teilergebnis(1, "deepseek", "Plane", text="## Plan\n1. bauen", rolle="planner")]
        if not cancel_event.is_set():
            on_schritt({"art": "phase", "phase": 3, "anzahl": 1})
            on_schritt({"art": "start", "nr": 2})
            on_schritt({"art": "fertig", "nr": 2, "sekunden": 1.0, "fehler": "", "text": "Alles gut."})
            ergebnisse.append(team.Teilergebnis(2, "claude", "Pruefe", text="Alles gut.", rolle="python-reviewer",
                                                phase=3))
        return team.TeamLauf(task=aufgabe, mitglieder=["deepseek"], ergebnisse=ergebnisse,
                             hinweis="Nur ein Gehirn verfuegbar (DeepSeek).")
    return fn


# -------------------------------------------------------------------------------- Zustand + Freischaltung
def test_ohne_premium_max_gesperrt_und_ohne_rollen(umgebung):
    umgebung.stufe["wert"] = "premium"
    et, _ev = _geladen(umgebung)
    z = et.zustand()
    assert z["ok"] and not z["freigeschaltet"] and not z["geladen"] and z["rollen"] == []
    assert "Premium Max" in et.installieren()["error"]
    assert "Premium Max" in et.starten("Baue X")["error"]


def test_rollen_laden_im_hintergrund_mit_fortschritt(umgebung):
    et, ev = _team(umgebung)
    assert not et.zustand()["geladen"]
    assert et.installieren()["ok"]
    assert ev.geladen.wait(5)
    z = et.zustand()
    assert z["geladen"] and [r["name"] for r in z["rollen"]] == ["planner", "python-reviewer", "security-reviewer"]
    assert z["rollen"][0]["nur_lesen"] and z["lizenz"].startswith("MIT") and z["stand"]["commit"] == "b" * 40
    assert "3 Rollen geladen" in z["installation"]["text"] and not z["installation"]["laeuft"]
    assert z["gehirne"][0] == {"name": "deepseek", "label": "DeepSeek"} and len(z["gehirne"]) == 2


def test_laden_fehler_wird_angezeigt(umgebung):
    def kaputt(url, max_bytes):
        raise OSError("weg")
    ev = _Ereignisse()
    et = EntwicklerTeam(umgebung.cfg, None, None, ev, laden_fn=lambda melde=None: ecc.herunterladen(holen=kaputt))
    et.installieren()
    assert ev.geladen.wait(5)
    z = et.zustand()
    assert not z["geladen"] and "Internet" in z["installation"]["fehler"]


# -------------------------------------------------------------------------------- Lauf
def test_lauf_live_bis_zum_gespeicherten_bericht(umgebung):
    gesehen = {}
    et, ev = _geladen(umgebung, _fake_team(gesehen))
    r = et.starten("Baue ein Passwort-Modul", teilaufgaben=99, werkzeuge="lesen")
    assert r["ok"] and ev.ende.wait(5)
    assert gesehen["teile"] == 60 and gesehen["modus"] == "lesen" and gesehen["routing"] is True
    assert gesehen["registry"] == "REG" and gesehen["ctx"] == "CTX" and len(gesehen["rollen"]) == 3
    z = et.zustand()
    lauf = z["lauf"]
    assert lauf["status"] == "fertig" and not z["laeuft"] and lauf["dauer"] is not None
    assert [(t["nr"], t["status"], t["label"]) for t in lauf["teilaufgaben"]] == [(1, "fertig", "DeepSeek"),
                                                                                (2, "fertig", "Claude")]
    assert lauf["teilaufgaben"][0]["text"].startswith("## Plan") and lauf["phase"] == 3
    assert "KI-Team-Ergebnis" in lauf["bericht"] or "Plan" in lauf["bericht"]
    datei = Path(lauf["datei"])
    assert datei.parent == umgebung.cfg.workspace_path / "Entwickler-Team" and datei.suffix == ".md"
    assert "Baue ein Passwort-Modul" in datei.read_text(encoding="utf-8")
    # Ereignisse: klein waehrend des Laufs (keine Texte im Lauf), der Text kommt einzeln mit 'teil'
    arten = [e for e in ev.liste if e.get("lauf")]
    assert all(t["text"] == "" for e in arten for t in e["lauf"]["teilaufgaben"])
    teile = [e["teil"] for e in ev.liste if e.get("teil")]
    assert [t["nr"] for t in teile] == [1, 2] and teile[1]["text"] == "Alles gut."
    assert ev.liste[-1]["ende"] and ev.liste[-1]["type"] == "entwicklerteam"


def test_eigene_rollen_auswahl_und_fehler(umgebung):
    gesehen = {}
    et, ev = _geladen(umgebung, _fake_team(gesehen))
    assert "gewaehlten" in et.starten("X", auswahl=["gibtsnicht"])["error"]
    assert et.starten("X", auswahl=["Planner", "python-reviewer"])["ok"] and ev.ende.wait(5)
    assert gesehen["rollen"] == ["planner", "python-reviewer"]
    assert et.zustand()["lauf"]["auswahl"] == ["planner", "python-reviewer"]


def test_starten_prueft_vorher(umgebung):
    et, _ev = _team(umgebung, _fake_team({}))
    assert "Beschreibe" in et.starten("   ")["error"]
    assert "zu lang" in et.starten("x" * 20_001)["error"]
    assert "Lade zuerst" in et.starten("Baue X")["error"]
    ecc.herunterladen(holen=umgebung.holen)
    umgebung.cfg.active_provider = ""
    umgebung.cfg.anthropic_api_key = ""
    assert "kein Gehirn" in et.starten("Baue X")["error"]


def test_stoppen_und_nur_ein_lauf_gleichzeitig(umgebung):
    weiter = threading.Event()
    et, ev = _geladen(umgebung, _fake_team({}, warten=weiter))
    assert et.starten("Baue X")["ok"]
    assert "arbeitet schon" in et.starten("Noch was")["error"]
    assert "erst stoppen" in et.entfernen()["error"]
    assert et.uebergabe() is None                                  # waehrend des Laufs nichts zu uebergeben
    assert et.stoppen()["ok"] and et.zustand()["lauf"]["status"] == "stoppt"
    weiter.set()
    assert ev.ende.wait(5)
    lauf = et.zustand()["lauf"]
    assert lauf["status"] == "abgebrochen"
    assert [t["status"] for t in lauf["teilaufgaben"]] == ["fertig", "uebersprungen"]
    assert "kein Team" in et.stoppen()["error"]


def test_ausfall_des_teams_wird_gemeldet(umgebung):
    def kaputt(*a, **k):
        raise RuntimeError("Gehirn weg")
    et, ev = _geladen(umgebung, kaputt)
    et.starten("Baue X")
    assert ev.ende.wait(5)
    lauf = et.zustand()["lauf"]
    assert lauf["status"] == "fehler" and "Gehirn weg" in lauf["fehler"] and lauf["datei"] == ""


def test_kosten_gehen_an_die_sitzung(umgebung):
    gesehen, zaehler = {}, object()
    ecc.herunterladen(holen=umgebung.holen)
    ev = _Ereignisse()
    et = EntwicklerTeam(umgebung.cfg, None, SimpleNamespace(extra={"nutzung_dazu": zaehler}), ev,
                        team_fn=_fake_team(gesehen))
    et.starten("Baue X")
    assert ev.ende.wait(5) and gesehen["on_nutzung"] is zaehler


def test_uebergabe_an_nova(umgebung):
    et, ev = _geladen(umgebung, _fake_team({}))
    assert et.uebergabe() is None
    et.starten("Baue ein Passwort-Modul")
    assert ev.ende.wait(5)
    anzeige, ki = et.uebergabe()
    assert "Baue ein Passwort-Modul" in anzeige and "Entwickler-Teams" in anzeige
    assert "Pruef-Rollen" in ki and "Alles gut." in ki and et.zustand()["lauf"]["datei"] in ki
    assert "Rueckfragen" in ki                                    # schreibt nur mit den ueblichen Rueckfragen


def test_rollen_entfernen(umgebung):
    et, ev = _geladen(umgebung)
    r = et.aktion({"aktion": "entfernen"})
    assert r["ok"] and not et.zustand()["geladen"] and ev.geladen.is_set()
    assert "keine Rollen" in et.aktion({"aktion": "entfernen"})["text"]
    assert et.aktion({"aktion": "quatsch"})["ok"] is False


# -------------------------------------------------------------------------------- team.py: strukturierte Meldungen
def test_team_meldet_schritte_strukturiert():
    class _P:
        def __init__(self, name):
            self.name, self.last_text = name, ""

        def respond(self, text, **kw):
            return f"ok {self.name}"

    schritte = []
    rollen = [ecc.rolle_parsen(PLANER, "planner.md"), ecc.rolle_parsen(PRUEFER, "python-reviewer.md")]
    team.team_ausfuehren(None, None, None, "T", mitglieder=["claude"], rollen=rollen, on_schritt=schritte.append,
                         splitter=lambda t, m: [team.Teilaufgabe(1, "claude", "A", rolle="planner"),
                                                team.Teilaufgabe(2, "claude", "B", rolle="python-reviewer", phase=2)],
                         provider_factory=lambda *a, provider_name=None, **k: _P(provider_name))
    assert [s["art"] for s in schritte] == ["aufteilen", "plan", "phase", "start", "fertig", "phase", "start", "fertig"]
    assert schritte[1]["teilaufgaben"][1] == {"nr": 2, "gehirn": "claude", "rolle": "python-reviewer", "phase": 2,
                                              "art": "code", "auftrag": "B"}
    assert schritte[4]["text"] == "ok claude" and schritte[5]["phase"] == 2


def test_kaputte_anzeige_stoppt_den_lauf_nicht():
    def kaputt(_d):
        raise ValueError("Anzeige kaputt")
    lauf = team.team_ausfuehren(None, None, None, "T", mitglieder=["claude"], on_schritt=kaputt,
                                splitter=lambda t, m: [team.Teilaufgabe(1, "claude", "A")],
                                provider_factory=lambda *a, provider_name=None, **k: SimpleNamespace(
                                    respond=lambda text, **kw: "fertig", last_text=""))
    assert lauf.ergebnisse[0].text == "fertig"


# -------------------------------------------------------------------------------- App-Anbindung
def test_controller_uebergibt_ins_gespraech():
    from assistant.app.controller import AppController

    gesendet = []
    fake = SimpleNamespace(send=lambda text, model_text=None: gesendet.append((text, model_text)) or (True, ""),
                           _entwicklerteam=lambda: SimpleNamespace(uebergabe=lambda: ("Anzeige", "Fuer die KI")))
    r = AppController.entwicklerteam_aktion(fake, {"aktion": "uebergeben"})
    assert r["ok"] and gesendet == [("Anzeige", "Fuer die KI")]
    leer = SimpleNamespace(send=None, _entwicklerteam=lambda: SimpleNamespace(uebergabe=lambda: None))
    assert AppController.entwicklerteam_aktion(leer, {"aktion": "uebergeben"})["ok"] is False
    besetzt = SimpleNamespace(send=lambda text, model_text=None: (False, "Ich arbeite noch"),
                              _entwicklerteam=lambda: SimpleNamespace(uebergabe=lambda: ("A", "B")))
    assert AppController.entwicklerteam_aktion(besetzt, {"aktion": "uebergeben"})["error"] == "Ich arbeite noch"


def test_reiter_ist_in_der_oberflaeche_verdrahtet():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    server = (STATIC.parent / "server.py").read_text(encoding="utf-8")
    assert 'data-werkzeug="entwicklerteam"' in html
    assert "entwicklerteam: { icon: 'code'" in js and "function renderEntwicklerteam" in js
    assert "case 'entwicklerteam':" in js and "    code: '<path" in js
    assert server.count('"/api/entwicklerteam"') == 2


# -------------------------------------------------------------------------------- Kosten zaehlen mit
def test_verbrauch_von_lead_und_mitgliedern_zaehlt_zur_sitzung():
    from assistant.providers import Usage

    class _P:
        def __init__(self, name):
            self.name, self.last_text, self.usage = name, "", Usage()

        def respond(self, text, **kw):
            self.usage.add(input_full=100, output=10, usd=0.01, bepreist=True)
            if self.name == "gemini":
                raise RuntimeError("kaputt")
            return '[{"gehirn":"claude","auftrag":"A"},{"gehirn":"gemini","auftrag":"B"}]'

    gezaehlt = []
    team.team_ausfuehren(None, None, None, "T", mitglieder=["claude", "gemini"], on_nutzung=gezaehlt.append,
                         provider_factory=lambda *a, provider_name=None, **k: _P(provider_name or "lead"))
    assert len(gezaehlt) == 3                                   # Lead + zwei Mitglieder (auch das kaputte)
    assert sum(u.output_tokens for u in gezaehlt) == 30


def test_brain_zaehlt_neben_verbrauch_dazu():
    from assistant.brain import Brain
    from assistant.providers import Usage

    sitzung = Usage()
    fake = SimpleNamespace(provider=SimpleNamespace(usage=sitzung), _nutzung_lock=threading.Lock())
    neben = Usage()
    neben.add(input_full=50, cache_hit=5, output=7, usd=0.02, bepreist=True)
    Brain.nutzung_dazu(fake, neben)
    Brain.nutzung_dazu(fake, None)
    assert (sitzung.input_full_tokens, sitzung.cache_hit_tokens, sitzung.output_tokens) == (50, 5, 7)
    assert sitzung.bepreist and abs(sitzung.usd - 0.02) < 1e-9
