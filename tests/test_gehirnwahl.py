"""Gehirn-Autopilot (assistant/gehirnwahl.py) und Gegenpruefung (assistant/gegenpruefung.py) - mit Fake-Gehirnen,
nichts geht ins Netz."""
from __future__ import annotations

import json

import pytest

from assistant import gegenpruefung as G
from assistant import gehirnwahl as W
from assistant.brain import Brain
from assistant.config import load_config
from assistant.memory import Memory
from assistant.permissions import PermissionManager
from assistant.providers.base import LLMProvider, Usage
from assistant.tools import ToolContext, build_registry


# ================================================================ Einstufen
@pytest.mark.parametrize("text,art", [
    ("hi", "plaudern"),
    ("Wie geht es dir heute?", "plaudern"),
    ("Schreib eine Mail an Tom, dass ich morgen spaeter komme", "schreiben"),
    ("Kannst du mir einen Bewerbungs-Text verfassen? Ich bewerbe mich als Elektriker.", "schreiben"),
    ("Bau mir ein Python-Skript, das Bilder verkleinert", "code"),
    ("Traceback (most recent call last): ...", "code"),
    ("Öffne bitte Steam", "pc"),
    ("Wie wird das Wetter morgen in Berlin?", "recherche"),
    ("Vergleiche bitte die Vor- und Nachteile von Waermepumpe und Gasheizung und begruende deine Empfehlung "
     "ausfuehrlich mit einer Analyse der Kosten", "denken"),
])
def test_einstufen(text, art):
    assert W.einstufen(text) == art


def test_einstufen_bild():
    assert W.einstufen("was ist das?", bilder=1) == "bild"


# ================================================================ Gesundheit
def test_gesundheit_messung_und_sperren(tmp_path):
    g = W.Gesundheit(pfad=tmp_path / "t.json")
    for erstes in (1.0, 3.0, 2.0):
        g.gemessen("deepseek", erstes, 5.0, jetzt=100.0)
    assert g.stand("deepseek").runden == 3 and 1.0 < g.stand("deepseek").erstes_wort < 3.0
    g.fehler_melden("claude", 401, "invalid x-api-key", jetzt=1000.0)
    assert not g.gesund("claude", jetzt=1000.0 + 3600) and g.gesund("claude", jetzt=1000.0 + 7 * 3600)
    g.fehler_melden("gemini", 429, "rate", jetzt=1000.0)
    assert not g.gesund("gemini", jetzt=1050.0) and g.gesund("gemini", jetzt=1200.0)
    g.fehler_melden("venice", 400, "bad request", jetzt=1000.0)          # Anfrage-Fehler: keine Sperre
    assert g.gesund("venice", jetzt=1000.0)
    neu = W.Gesundheit.laden(tmp_path.parent / tmp_path.name / "..")    # laedt aus data/ - hier leer
    assert neu.staende == {}
    roh = json.loads((tmp_path / "t.json").read_text(encoding="utf-8"))
    assert roh["claude"]["letzter_fehler"].startswith("401")


# ================================================================ Waehlen
def _cfg():
    return load_config()


def test_waehlen_denktiefe_je_art_und_aktives_bleibt():
    cfg = _cfg()
    w = W.waehlen(cfg, "hallo du", aktiv="deepseek", verfuegbar=["deepseek"], gesundheit=W.Gesundheit())
    assert (w.art, w.gehirn, w.denken, w.wechsel) == ("plaudern", "deepseek", "low", False)
    w = W.waehlen(cfg, "Bau mir ein Python-Skript", aktiv="deepseek", verfuegbar=["deepseek", "claude"],
                  gesundheit=W.Gesundheit())
    assert (w.art, w.gehirn, w.denken) == ("code", "deepseek", "high")        # gleich gut -> kein Wechsel


def test_waehlen_kaputtes_gehirn_wird_ersetzt():
    g = W.Gesundheit()
    g.fehler_melden("deepseek", 402, "Insufficient Balance", jetzt=10.0)
    w = W.waehlen(_cfg(), "hallo", aktiv="deepseek", verfuegbar=["deepseek", "gemini"], gesundheit=g, jetzt=20.0)
    assert w.wechsel and w.gehirn == "gemini" and "402" in w.grund


def test_waehlen_bild_geht_an_ein_sehendes_gehirn(monkeypatch):
    import assistant.gehirnwahl as gw

    monkeypatch.setattr(gw, "_sieht_bilder", lambda cfg, g: g == "gemini")
    w = W.waehlen(_cfg(), "was siehst du", bilder=1, aktiv="deepseek", verfuegbar=["deepseek", "gemini"],
                  gesundheit=W.Gesundheit())
    assert w.wechsel and w.gehirn == "gemini"


def test_langer_verlauf_wechselt_nur_aus_not():
    w = W.waehlen(_cfg(), "Wie wird das Wetter morgen in Berlin?", aktiv="deepseek",
                  verfuegbar=["deepseek", "gemini"], verlauf_zeichen=500_000, gesundheit=W.Gesundheit())
    assert w.gehirn == "deepseek" and not w.wechsel


# ================================================================ Verlauf umschreiben
OPENAI_VERLAUF = [
    {"role": "system", "content": "SYS"},
    {"role": "user", "content": "Lies a.txt"},
    {"role": "assistant", "content": "", "reasoning_content": "denke", "tool_calls": [
        {"id": "call_0:1", "type": "function", "function": {"name": "datei_lesen", "arguments": '{"pfad": "a.txt"}'},
         "extra_content": {"google": {"thought_signature": "x"}}}]},
    {"role": "tool", "tool_call_id": "call_0:1", "content": "Inhalt A"},
    {"role": "assistant", "content": "Da steht Inhalt A."},
]


def test_openai_zu_claude_und_zurueck():
    claude = W.openai_zu_claude(OPENAI_VERLAUF)
    assert [m["role"] for m in claude] == ["user", "assistant", "user", "assistant"]
    tool_use = claude[1]["content"][0]
    assert tool_use == {"type": "tool_use", "id": "call_0_1", "name": "datei_lesen", "input": {"pfad": "a.txt"}}
    assert claude[2]["content"][0] == {"type": "tool_result", "tool_use_id": "call_0_1", "content": "Inhalt A"}
    zurueck = W.claude_zu_openai(claude + [{"role": "assistant", "content": [
        {"type": "thinking", "thinking": "geheim", "signature": "sig"}, {"type": "text", "text": "fertig"}]}])
    assert zurueck[1]["tool_calls"][0]["function"] == {"name": "datei_lesen", "arguments": '{"pfad": "a.txt"}'}
    assert zurueck[2] == {"role": "tool", "tool_call_id": "call_0_1", "content": "Inhalt A"}
    assert zurueck[-1] == {"role": "assistant", "content": "fertig"}      # Denk-Block faellt weg


def test_openai_zu_openai_entfernt_anbieter_felder():
    an_venice = W.openai_zu_openai(OPENAI_VERLAUF, "venice")
    assert an_venice[0]["role"] == "user" and "reasoning_content" not in an_venice[1]
    assert "extra_content" not in an_venice[1]["tool_calls"][0]
    assert "extra_content" in W.openai_zu_openai(OPENAI_VERLAUF, "gemini")[1]["tool_calls"][0]


# ================================================================ Brain: Autopilot, Ausweich-Gehirn, Hintergrund
class Fake(LLMProvider):
    """Ein Fake-Gehirn: antwortet mit seinem Namen - oder scheitert wie ein echtes (fehler_fn mit HTTP-Status)."""

    def __init__(self, cfg, mem, name, fehler=None):
        reg = build_registry()
        ctx = ToolContext(permissions=PermissionManager(cfg.permissions, cfg.workspace_path), memory=mem)
        super().__init__(cfg, "SYS", reg, ctx)
        self.name = name
        self.fehler = fehler
        self.messages = [{"role": "system", "content": "SYS"}]
        self.usage = Usage()
        self.gesehen_effort = []
        self.client = object()
        self.text = f"Antwort von {name}"

    def respond(self, user_text, on_text=None, **kw):
        self.gesehen_effort.append(self.effort_override)
        self.messages.append({"role": "user", "content": user_text})
        if self.fehler:
            self.fehler_fn(self.name, self.fehler, "kaputt")
            return f"Es gab ein Problem bei der Verbindung zu {self.name}."
        self.messung_fn(self.name, 0.5, 1.0)
        self.messages.append({"role": "assistant", "content": self.text})
        if on_text:
            on_text(self.text)
        return self.text

    def history_length(self):
        return len(self.messages)

    def summarize_history(self):
        return "Zusammenfassung"

    def reset_to_summary(self, summary):
        self.messages = self.messages[:1] + [{"role": "user", "content": summary}]

    def ask_once(self, prompt, max_tokens=1500):
        self.gefragt = prompt
        return self.pruef_antwort


def _brain(tmp_path, aktiv_fehler=None, verfuegbar=("deepseek", "gemini")):
    cfg = load_config()
    cfg.gehirnwahl.aktiv = True
    mem = Memory(tmp_path / "m.sqlite3")
    erst = Fake(cfg, mem, "deepseek", fehler=aktiv_fehler)
    brain = Brain(cfg, mem, erst.registry, erst.tool_ctx, provider=erst)
    gebaut = []

    def fabrik(config, system, registry, ctx, provider_name=None, **kw):
        p = Fake(cfg, mem, provider_name)
        p.pruef_antwort = "OK"
        gebaut.append(p)
        return p

    brain._fabrik = fabrik
    import assistant.team as team

    W._GESUNDHEIT.clear()
    return brain, erst, gebaut, mem, team


def test_autopilot_setzt_denktiefe_nur_fuer_diese_antwort(tmp_path, monkeypatch):
    brain, erst, _gebaut, mem, team = _brain(tmp_path)
    monkeypatch.setattr(team, "verfuegbare_gehirne", lambda cfg: ["deepseek"])
    brain.respond("hallo")
    brain.respond("Bau mir ein Python-Skript")
    assert erst.gesehen_effort == ["low", "high"] and erst.effort_override is None
    assert brain.autopilot_stand["art"] == "code"
    erst.effort_override = "medium"                         # Sprachmodus hat Vorrang
    brain.respond("hallo")
    assert erst.gesehen_effort[-1] == "medium" and erst.effort_override == "medium"
    mem.close()


def test_ausweich_gehirn_bei_kaputtem_schluessel(tmp_path, monkeypatch):
    brain, erst, gebaut, mem, team = _brain(tmp_path, aktiv_fehler=401)
    monkeypatch.setattr(team, "verfuegbare_gehirne", lambda cfg: ["deepseek", "gemini"])
    gezeigt = []
    antwort = brain.respond("hallo", on_text=gezeigt.append)
    assert antwort == "Antwort von gemini" and brain.provider.name == "gemini"
    assert any("springt ein" in g and "401" in g for g in gezeigt)
    assert [m["content"] for m in gebaut[0].messages if m["role"] == "user"] == ["hallo"]   # nicht doppelt
    assert not W.gesundheit_fuer(None).gesund("deepseek")
    mem.close()


def test_ohne_autopilot_kein_wechsel(tmp_path, monkeypatch):
    brain, erst, gebaut, mem, team = _brain(tmp_path, aktiv_fehler=401)
    brain.config.gehirnwahl.aktiv = False
    monkeypatch.setattr(team, "verfuegbare_gehirne", lambda cfg: ["deepseek", "gemini"])
    assert "Problem" in brain.respond("hallo") and brain.provider is erst and not gebaut
    assert erst.gesehen_effort == [None]
    mem.close()


def test_zusammenfassen_im_hintergrund(tmp_path, monkeypatch):
    brain, erst, _g, mem, team = _brain(tmp_path)
    monkeypatch.setattr(team, "verfuegbare_gehirne", lambda cfg: ["deepseek"])
    brain.config.economy.verlauf_kompakt_nach = 1
    brain.kompakt_im_hintergrund = True
    brain.respond("eins")
    brain._kompaktierung_abwarten()
    assert erst.messages[-1]["content"] == "Zusammenfassung"
    mem.close()


def test_zusammenfassen_bremst_die_naechste_antwort_nicht(tmp_path, monkeypatch):
    """Owner, 17.12.2026: "manchmal braucht sie Minuten". Frueher wartete die naechste Antwort, bis das Zusammenfassen
    (bis zu 400.000 Zeichen rein, 4000 Tokens raus) fertig war. Jetzt laeuft sie gleich - und nichts geht verloren."""
    import threading
    import time

    brain, erst, _g, mem, team = _brain(tmp_path)
    monkeypatch.setattr(team, "verfuegbare_gehirne", lambda cfg: ["deepseek"])
    brain.config.economy.verlauf_kompakt_nach = 1
    brain.kompakt_im_hintergrund = True
    frei = threading.Event()
    gesehen = []

    def langsam(nachrichten=None):
        gesehen.append([m["content"] for m in nachrichten])
        frei.wait(10)
        return "Zusammenfassung"

    erst.summarize_history = langsam
    brain.respond("eins")
    start = time.monotonic()
    brain.respond("zwei")                                    # das Zusammenfassen laeuft noch
    assert time.monotonic() - start < 2
    frei.set()
    brain._kompakt_faden.join(5)
    assert "zwei" not in gesehen[0]                           # zusammengefasst wurde die feste Kopie
    brain._kompaktierung_abwarten(warten=False)
    inhalte = [m["content"] for m in erst.messages]
    assert inhalte[1] == "Zusammenfassung" and "zwei" in inhalte and "eins" not in inhalte
    mem.close()


# ================================================================ Gegenpruefung
def test_schritte_seit_sammelt_werkzeuge_und_code():
    verlauf = [{"role": "user", "content": "Schreib main.py"},
               {"role": "assistant", "content": "", "tool_calls": [{"id": "1", "type": "function", "function": {
                   "name": "datei_schreiben", "arguments": json.dumps({"pfad": "main.py", "inhalt": "print(1)"})}}]},
               {"role": "tool", "tool_call_id": "1", "content": "ok"}]
    s = G.schritte_seit(verlauf, "Schreib main.py")
    assert s["code"] and s["werkzeuge"] == ["datei_schreiben"] and "print(1)" in s["text"]


def test_gruendlich_laesst_anderes_gehirn_pruefen_und_bessert_nach(tmp_path, monkeypatch):
    brain, erst, gebaut, mem, team = _brain(tmp_path)
    monkeypatch.setattr(team, "verfuegbare_gehirne", lambda cfg: ["deepseek", "gemini"])
    brain.config.gehirnwahl.gruendlich = "immer"

    def fabrik(config, system, registry, ctx, provider_name=None, **kw):
        p = Fake(brain.config, mem, provider_name)
        p.pruef_antwort = "1. In main.py fehlt die Fehlerbehandlung."
        gebaut.append(p)
        return p

    brain._fabrik = fabrik
    erst.text = "Der Himmel ist blau wegen der Rayleigh-Streuung. " * 12      # lange Antwort = Arbeit zum Pruefen
    antwort = brain.respond("Erklaer mir ausfuehrlich, warum der Himmel blau ist, und begruende es physikalisch")
    assert gebaut and gebaut[0].name == "gemini"
    assert "Gegenprüfung durch Gemini" in antwort and "Fehlerbehandlung" in antwort
    assert erst.messages[-2]["content"].startswith("Gegenpruefung durch Gemini")   # Nova bessert einmal nach
    mem.close()


def test_kreis_anderes_gehirn_uebernimmt(tmp_path, monkeypatch):
    brain, erst, gebaut, mem, team = _brain(tmp_path)
    monkeypatch.setattr(team, "verfuegbare_gehirne", lambda cfg: ["deepseek", "gemini"])
    echt_respond = erst.respond

    def haengt_fest(user_text, on_text=None, **kw):
        assert erst.kreis_hilfe_moeglich is True                 # Brain hat es vorher erlaubt
        echt_respond(user_text, on_text=on_text, **kw)
        erst.kreis_hilfe = True                                  # Provider meldet: dreht sich im Kreis
        erst._sackgasse = type("S", (), {"letzter_gesperrter": "shell_befehl"})()
        return "Teil eins"

    erst.respond = haengt_fest
    gezeigt = []
    antwort = brain.respond("Bau mir ein Python-Skript fuer Backups", on_text=gezeigt.append)
    assert brain.provider.name == "gemini" and gebaut[0].name == "gemini"
    assert antwort.startswith("Teil eins") and antwort.endswith("Antwort von gemini")
    assert any("frischem Blick" in g for g in gezeigt)
    uebergabe = [m["content"] for m in gebaut[0].messages if m["role"] == "user"][-1]
    assert "shell_befehl" in uebergabe and "ANDEREN Weg" in uebergabe
    assert gebaut[0].effort_override is None                     # danach wieder zurueckgesetzt
    mem.close()
