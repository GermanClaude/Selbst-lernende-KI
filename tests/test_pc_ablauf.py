"""PC-Tempo: pc_ablauf fuehrt viele Schritte in EINEM Aufruf aus (ueber das normale Werkzeug-Register), wartet auf
aufgehende Fenster, haelt beim Fehler an; Muskelgedaechtnis merkt/abspielt mit Platzhaltern und Ausloesern.
Alles mit Fake-Werkzeugen - nie der echte PC."""
from __future__ import annotations

import pytest

from assistant import muskelgedaechtnis as M
from assistant.permissions import PermissionError_
from assistant.tools import pc_ablauf_tool as P
from assistant.tools.base import Tool, ToolContext, ToolRegistry


class _Fake(Tool):
    def __init__(self, name, log, antworten=None):
        self.name = name
        self.description = name
        self.input_schema = {"type": "object", "properties": {}}
        self.log = log
        self.antworten = list(antworten or [])

    def run(self, ctx, **kw):
        self.log.append((self.name, kw))
        if self.antworten:
            a = self.antworten.pop(0)
            if isinstance(a, Exception):
                raise a
            return a
        return f"Erledigt: {self.name}"


class _Rechte:
    def __init__(self):
        self.app_root = None

    def require(self, *a, **k):
        return None


def _aufbau(tmp_path, antworten=None):
    log = []
    reg = ToolRegistry()
    for n in ("programm_starten", "fenster", "app_bedienen", "tasten", "bildschirm_text", "maus", "zwischenablage",
              "datei_lesen"):
        reg.register(_Fake(n, log, (antworten or {}).get(n)))
    tool = P.PcAblaufTool()
    tool._registry = reg
    reg.register(tool)
    rechte = _Rechte()
    rechte.app_root = tmp_path
    ctx = ToolContext(permissions=rechte, extra={"app_root": tmp_path})
    return reg, tool, ctx, log


def test_mehrere_schritte_in_einem_aufruf(tmp_path):
    reg, tool, ctx, log = _aufbau(tmp_path, {"app_bedienen": ["Erledigt: klicken", "Text von 'Ergebnis':\n84"]})
    out, fehler = reg.execute(ctx, "pc_ablauf", {"schritte": [
        {"tun": "starten", "ziel": "Rechner"},
        {"tun": "klicken", "fenster": "Rechner", "element": "Sieben"},
        {"tun": "tippen", "text": "*12="},
        {"tun": "taste", "tasten": "Strg+C"},
        {"tun": "lesen", "fenster": "Rechner", "element": "Ergebnis"},
    ]})
    assert not fehler
    assert out.startswith("Ablauf fertig: 5 Schritt(e)")
    assert [n for n, _ in log] == ["programm_starten", "app_bedienen", "tasten", "tasten", "app_bedienen"]
    assert log[0][1] == {"aktion": "starten", "ziel": "Rechner"}
    assert log[1][1]["aktion"] == "klicken" and log[1][1]["element"] == "Sieben"
    assert log[3][1] == {"aktion": "druecken", "tasten": ["ctrl", "c"]}
    assert "84" in out          # Lese-Ergebnisse kommen voll mit


def test_haelt_beim_ersten_fehler_an(tmp_path):
    reg, tool, ctx, log = _aufbau(tmp_path, {"app_bedienen": ["Ging nicht: Kein Element 'Speichern'"]})
    out, _ = reg.execute(ctx, "pc_ablauf", {"geduld": 0, "schritte": [
        {"tun": "klicken", "element": "Speichern"},
        {"tun": "tippen", "text": "x"},
    ]})
    assert "mit Fehler" in out and "FEHLER" in out and "1 Schritt(e) nicht ausgefuehrt" in out
    assert [n for n, _ in log] == ["app_bedienen"]


def test_weiter_bei_fehler(tmp_path):
    reg, tool, ctx, log = _aufbau(tmp_path, {"tasten": ["Ging nicht: x"]})
    out, _ = reg.execute(ctx, "pc_ablauf", {"weiter_bei_fehler": True, "schritte": [
        {"tun": "tippen", "text": "a"}, {"tun": "tippen", "text": "b"}]})
    assert len(log) == 2 and "mit Fehler" in out


def test_wartet_geduldig_auf_aufgehendes_fenster(tmp_path, monkeypatch):
    monkeypatch.setattr(P.time, "sleep", lambda s: None)
    reg, tool, ctx, log = _aufbau(tmp_path, {"app_bedienen": [
        "Ging nicht: Kein Fenster gefunden, das 'Editor' heisst", "Ging nicht: Kein Fenster gefunden, das 'Editor' heisst",
        "Erledigt: text_eingeben"]})
    out, _ = reg.execute(ctx, "pc_ablauf", {"geduld": 5, "schritte": [
        {"tun": "eingeben", "fenster": "Editor", "text": "Hallo", "enter": True}]})
    assert "Ablauf fertig" in out
    assert len(log) == 3


def test_rechte_und_ablehnung_wie_einzelwerkzeug(tmp_path):
    reg, tool, ctx, log = _aufbau(tmp_path, {"tasten": [PermissionError_("Vom Nutzer abgelehnt.")]})
    out, _ = reg.execute(ctx, "pc_ablauf", {"schritte": [{"tun": "tippen", "text": "x"}, {"tun": "starten", "ziel": "y"}]})
    assert "Vom Nutzer abgelehnt" in out and "angehalten" in out
    assert [n for n, _ in log] == ["tasten"]


def test_unbekannter_schritt_und_keine_rekursion(tmp_path):
    reg, tool, ctx, log = _aufbau(tmp_path)
    out, _ = reg.execute(ctx, "pc_ablauf", {"schritte": [{"tun": "fliegen"}]})
    assert "Unbekannter Schritt" in out
    out, _ = reg.execute(ctx, "pc_ablauf", {"schritte": [{"tun": "werkzeug", "name": "pc_ablauf",
                                                          "argumente": {"aktion": "liste"}}]})
    assert "geht hier nicht" in out
    out, _ = reg.execute(ctx, "pc_ablauf", {"schritte": [{"tun": "werkzeug", "name": "datei_lesen",
                                                          "argumente": {"pfad": "a.txt"}}]})
    assert "Ablauf fertig" in out and log[-1] == ("datei_lesen", {"pfad": "a.txt"})


def test_werkzeug_nur_aus_dem_eigenen_register(tmp_path):
    """Ein eingeschraenkter Agent (Teil-Register) kommt ueber pc_ablauf nicht an fehlende Werkzeuge."""
    from assistant.tools import subset
    reg, tool, ctx, log = _aufbau(tmp_path)
    teil = subset(reg, ["pc_ablauf", "datei_lesen"])
    assert teil.get("pc_ablauf") is not tool and teil.get("pc_ablauf")._registry is teil
    out, _ = teil.execute(ctx, "pc_ablauf", {"schritte": [{"tun": "tippen", "text": "x"}]})
    assert "Unbekanntes Werkzeug" in out
    assert log == []


def test_sichtbares_tempo_macht_pausen(tmp_path, monkeypatch):
    pausen = []
    monkeypatch.setattr(P.time, "sleep", lambda s: pausen.append(s))
    reg, tool, ctx, log = _aufbau(tmp_path)
    reg.execute(ctx, "pc_ablauf", {"tempo": "sichtbar", "schritte": [{"tun": "tippen", "text": "a"},
                                                                       {"tun": "tippen", "text": "b"}]})
    assert P.SICHTBAR_PAUSE_S in pausen


def test_merken_und_ohne_planen_abspielen_mit_platzhaltern(tmp_path):
    reg, tool, ctx, log = _aufbau(tmp_path)
    schritte = [{"tun": "starten", "ziel": "Editor"}, {"tun": "eingeben", "fenster": "Editor", "text": "{text}"}]
    out, _ = reg.execute(ctx, "pc_ablauf", {"schritte": schritte, "werte": {"text": "Erste Notiz"},
                                            "merken_als": "Notiz schreiben", "ausloeser": ["Notiz!"]})
    assert "Ins Muskelgedaechtnis gelegt" in out
    assert log[-1][1]["text"] == "Erste Notiz"
    gemerkt = M.holen(tmp_path, "notiz schreiben")
    assert gemerkt["schritte"][1]["text"] == "{text}"          # Platzhalter bleibt fuer spaeter
    log.clear()
    assert ctx.extra.get("schild_quellen") == ["app_bedienen"]   # Gelesenes zaehlt fuer spaetere Aufrufe
    ctx.extra.pop("schild_quellen")                                # neue Anfrage des Menschen
    out, _ = reg.execute(ctx, "pc_ablauf", {"aktion": "abspielen", "name": "Notiz", "werte": {"text": "Zweite"}})
    assert out.startswith("Muskelgedaechtnis \"Notiz schreiben\"") and log[-1][1]["text"] == "Zweite"
    ctx.extra.pop("schild_quellen", None)
    out, _ = reg.execute(ctx, "pc_ablauf", {"aktion": "abspielen", "name": "Notiz schreiben"})
    assert "fehlt ein Wert" in out and "text" in out
    assert M.holen(tmp_path, "Notiz schreiben")["abgespielt"] == 1
    # Ausloeser nur fuer Ablaeufe ohne Platzhalter
    assert M.ausloeser_finden(tmp_path, "Notiz") is None


def test_fehlerhafter_ablauf_wird_nicht_gemerkt(tmp_path):
    reg, tool, ctx, log = _aufbau(tmp_path, {"tasten": ["Ging nicht: x"]})
    out, _ = reg.execute(ctx, "pc_ablauf", {"schritte": [{"tun": "tippen", "text": "a"}], "merken_als": "Kaputt"})
    assert "Nicht gemerkt" in out and M.holen(tmp_path, "Kaputt") is None


def test_ausloeser_satz_und_liste(tmp_path):
    M.merken(tmp_path, "Feierabend", [{"tun": "taste", "tasten": "win+d"}], ausloeser=["Feierabend!", "Nova, Schluss"])
    assert M.ausloeser_finden(tmp_path, "feierabend")["name"] == "Feierabend"
    assert M.ausloeser_finden(tmp_path, "Hey Nova, Feierabend.")["name"] == "Feierabend"
    assert M.ausloeser_finden(tmp_path, "schluss")["name"] == "Feierabend"
    assert M.ausloeser_finden(tmp_path, "Feierabend machen wir spaeter") is None
    # ein Ausloeser gehoert genau einem Ablauf
    M.merken(tmp_path, "Andere", [{"tun": "taste", "tasten": "win+e"}], ausloeser=["schluss"])
    assert M.ausloeser_finden(tmp_path, "schluss")["name"] == "Andere"
    reg, tool, ctx, log = _aufbau(tmp_path)
    out, _ = reg.execute(ctx, "pc_ablauf", {"aktion": "liste"})
    assert "Feierabend" in out and "Andere" in out
    out, _ = reg.execute(ctx, "pc_ablauf", {"aktion": "loeschen", "name": "Andere"})
    assert "vergessen" in out and M.holen(tmp_path, "Andere") is None


@pytest.mark.parametrize("schritt", [
    {"tun": "eingeben", "element": "Passwort", "text": "x"},
    {"tun": "eingeben", "automation_id": "pinField", "text": "1234"},
    {"tun": "tippen", "text": "sk-ant-api03-" + "a" * 40},
])
def test_keine_passwoerter_im_muskelgedaechtnis(tmp_path, schritt):
    with pytest.raises(M.AblaufFehler):
        M.merken(tmp_path, "Login", [schritt])


def test_tasten_und_pc_erkennung():
    assert P.tasten_liste("Strg + Umschalt + Esc") == ["ctrl", "shift", "esc"]
    assert P.tasten_liste(["Alt", "F4"]) == ["alt", "f4"]
    assert P.tasten_liste("Entf") == ["delete"]
    assert P.klingt_nach_pc("\u00d6ffne bitte Spotify und klick auf Play")
    assert P.klingt_nach_pc("mach die Lautst\u00e4rke leiser")
    assert not P.klingt_nach_pc("Was ist die Hauptstadt von Frankreich?")


def test_spec_ohne_strict():
    assert "strict" not in P.PcAblaufTool().spec()


def test_vorwaermen_tut_im_testlauf_nichts(monkeypatch):
    from assistant import windows_steuerung as W
    assert W.vorwaermen() is False       # Testlauf ohne Netz -> kein Helfer, kein PowerShell


def test_registrierung_und_kern():
    from assistant.gehirnwahl import KERN_WERKZEUGE
    from assistant.tools import build_registry
    assert "pc_ablauf" in KERN_WERKZEUGE
    reg = build_registry()
    t = reg.get("pc_ablauf")
    assert t is not None and t._registry is reg
    assert reg.get("gehirne_call") is not None


def test_fremdinhalt_vor_dem_ablauf_bremst_weiter(tmp_path):
    """Stand schon VOR dem Ablauf Fremdinhalt im Kontext, gilt der Schutzschild wie bei Einzelwerkzeugen."""
    reg, tool, ctx, log = _aufbau(tmp_path)
    ctx.extra["schild_quellen"] = ["web_abrufen"]
    out, fehler = reg.execute(ctx, "pc_ablauf", {"schritte": [{"tun": "tippen", "text": "x"}]})
    assert "Schutzschild" in out and log == []


# ------------------------------------------------------------------ 2.91: Fenster vor Tasten nach vorne holen
def _warten_aufbau(tmp_path, monkeypatch, fokus_fehler=None):
    """warten_fenster mit gefakter Fensterliste; zeichnet die Helfer-Aufrufe auf (nie der echte PC)."""
    from assistant.tools import apps

    reg, tool, ctx, log = _aufbau(tmp_path)
    helfer = []

    def lauf(c, skript, args, timeout=None):
        helfer.append((skript, dict(args)))
        if args.get("aktion") == "liste":
            return [{"fenster": "Unbenannt - Editor", "programm": "notepad", "handle": 4242}]
        if args.get("aktion") == "fokus" and fokus_fehler:
            raise RuntimeError(fokus_fehler)
        return {"ok": True}

    monkeypatch.setattr(apps, "_lauf", lauf)
    return reg, ctx, log, helfer


def test_warten_fenster_holt_fenster_vor_tasten_nach_vorne(tmp_path, monkeypatch):
    reg, ctx, log, helfer = _warten_aufbau(tmp_path, monkeypatch)
    out, fehler = reg.execute(ctx, "pc_ablauf", {"schritte": [
        {"tun": "warten_fenster", "fenster": "notepad"},
        {"tun": "warten", "sekunden": 0},           # Wartepausen dazwischen zaehlen nicht
        {"tun": "tippen", "text": "Hallo"}]})
    assert ("fenster", {"aktion": "fokus", "fenster": "4242"}) in helfer
    assert "nach vorne geholt" in out and "Ablauf fertig" in out
    assert ("tasten", {"aktion": "tippen", "text": "Hallo"}) in log


def test_warten_fenster_ohne_tasten_danach_holt_nichts_nach_vorne(tmp_path, monkeypatch):
    reg, ctx, log, helfer = _warten_aufbau(tmp_path, monkeypatch)
    reg.execute(ctx, "pc_ablauf", {"schritte": [
        {"tun": "warten_fenster", "fenster": "notepad"},
        {"tun": "klicken", "fenster": "notepad", "element": "Datei"}]})
    assert not any(a.get("aktion") == "fokus" for _, a in helfer)


def test_warten_fenster_haelt_an_wenn_fenster_nicht_nach_vorne_kommt(tmp_path, monkeypatch):
    """Lieber anhalten als blind in das Fenster tippen, das gerade vorne ist."""
    reg, ctx, log, helfer = _warten_aufbau(tmp_path, monkeypatch, fokus_fehler="Windows laesst das nicht zu")
    out, fehler = reg.execute(ctx, "pc_ablauf", {"schritte": [
        {"tun": "warten_fenster", "fenster": "notepad"},
        {"tun": "taste", "tasten": "f5"},
        {"tun": "tippen", "text": "Hallo"}]})
    assert "FEHLER" in out and "nicht vorne" in out
    assert not any(n == "tasten" for n, _ in log)          # keine einzige Taste gesendet
