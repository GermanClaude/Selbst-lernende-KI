"""Tests fuer den KI-Team-Modus (team.py) und das Werkzeug 'ki_team'.

Die Netz-Teile (Lead-Aufteilung, Gehirn-Aufrufe) werden ueber einspeisbare Funktionen
(splitter / provider_factory) durch Fakes ersetzt - keine echten API-Aufrufe noetig.
"""
from __future__ import annotations

from types import SimpleNamespace

from assistant import team


# -- verfuegbare_gehirne -----------------------------------------------------

def test_verfuegbare_gehirne_aktiv_zuerst_und_nur_mit_key():
    cfg = SimpleNamespace(
        active_provider="ollama",
        anthropic_api_key="sk-x",
        deepseek_api_key="dk-y",
        gemini_api_key=None,
        openai_api_key="",
    )
    g = team.verfuegbare_gehirne(cfg)
    assert g[0] == "ollama"              # aktives Gehirn immer zuerst (laeuft nachweislich)
    assert "claude" in g and "deepseek" in g
    assert "gemini" not in g and "openai" not in g  # None / leer -> nicht dabei


def test_verfuegbare_gehirne_aktiv_mit_key_nicht_doppelt():
    cfg = SimpleNamespace(active_provider="claude", anthropic_api_key="sk-x", deepseek_api_key="dk")
    g = team.verfuegbare_gehirne(cfg)
    assert g.count("claude") == 1
    assert g[0] == "claude"
    assert "deepseek" in g


# -- gehirn_label ------------------------------------------------------------

def test_gehirn_label():
    assert team.gehirn_label("openai") == "ChatGPT"
    assert team.gehirn_label("claude") == "Claude"
    assert team.gehirn_label("unbekannt") == "unbekannt"


# -- plan_aus_json -----------------------------------------------------------

def test_plan_aus_json_normal():
    roh = '[{"gehirn":"claude","auftrag":"Teil A"},{"gehirn":"deepseek","auftrag":"Teil B"}]'
    p = team.plan_aus_json(roh, ["claude", "deepseek"])
    assert [(t.nr, t.gehirn, t.auftrag) for t in p] == [(1, "claude", "Teil A"), (2, "deepseek", "Teil B")]


def test_plan_aus_json_prosa_drumherum_und_unbekanntes_gehirn():
    roh = 'Klar! Hier:\n[{"gehirn":"xyz","auftrag":"A"},{"auftrag":"B"}]\nViel Erfolg.'
    p = team.plan_aus_json(roh, ["claude", "deepseek"])
    assert len(p) == 2
    assert p[0].gehirn == "claude"      # unbekanntes Gehirn -> erstes Mitglied
    assert p[1].gehirn == "deepseek"    # fehlendes Gehirn -> naechstes Mitglied


def test_plan_aus_json_kaputt_oder_leer():
    assert team.plan_aus_json("kein json hier", ["claude"]) == []
    assert team.plan_aus_json("", ["claude"]) == []
    assert team.plan_aus_json("[]", ["claude"]) == []


# -- gleichverteilung & bericht ----------------------------------------------

def test_gleichverteilung():
    p = team.gleichverteilung("Aufgabe X", ["claude", "deepseek"])
    assert len(p) == 2
    assert all(t.auftrag == "Aufgabe X" for t in p)
    assert [t.nr for t in p] == [1, 2]


def test_bericht_sortiert_und_mit_fehler():
    ergebnisse = [
        team.Teilergebnis(2, "deepseek", "B", text="Zwei"),
        team.Teilergebnis(1, "claude", "A", text="Eins"),
        team.Teilergebnis(3, "gemini", "C", fehler="RuntimeError: kaputt"),
    ]
    text = team.bericht("Ziel", ergebnisse)
    assert text.index("[1] Claude") < text.index("[2] DeepSeek") < text.index("[3] Gemini")
    assert "FEHLER: RuntimeError" in text
    assert "KI-Team-Ergebnis fuer: Ziel" in text


# -- team_ausfuehren (mit Fakes) ---------------------------------------------

class _FakeProvider:
    def __init__(self, name: str):
        self.name = name
        self.last_text = ""
        self.cancel_event = None
        self.wait_fn = None

    def respond(self, user_text, on_text=None, max_tool_rounds=None, announce_limit=True,
                allow_tools=True, **kwargs):
        if self.name == "gemini":
            raise RuntimeError("kaputt")
        return f"Antwort von {self.name}: {user_text}"


def _fake_factory(config, system_prompt, registry, tool_ctx, client=None, provider_name=None):
    return _FakeProvider(provider_name or "lead")


def test_team_lauf_parallel_und_fehler_aufgefangen():
    mitglieder = ["claude", "deepseek", "gemini"]

    def splitter(task, m):
        return [team.Teilaufgabe(1, "claude", "A"),
                team.Teilaufgabe(2, "deepseek", "B"),
                team.Teilaufgabe(3, "gemini", "C")]

    lauf = team.team_ausfuehren(None, None, None, "Mach was", mitglieder=mitglieder,
                                splitter=splitter, provider_factory=_fake_factory)
    assert [e.nr for e in lauf.ergebnisse] == [1, 2, 3]   # nach Nr sortiert
    gemini = next(e for e in lauf.ergebnisse if e.gehirn == "gemini")
    assert gemini.fehler and "kaputt" in gemini.fehler
    claude = next(e for e in lauf.ergebnisse if e.gehirn == "claude")
    assert "Antwort von claude: A" in claude.text
    assert "KI-Team-Ergebnis" in lauf.text


def test_team_fallback_gleichverteilung_bei_leerer_aufteilung():
    lauf = team.team_ausfuehren(None, None, None, "Aufgabe X", mitglieder=["claude", "deepseek"],
                                splitter=lambda t, m: [], provider_factory=_fake_factory)
    assert len(lauf.teilaufgaben) == 2
    assert all(t.auftrag == "Aufgabe X" for t in lauf.teilaufgaben)
    assert "automatisch" in lauf.hinweis.lower()


def test_team_ein_gehirn_gibt_hinweis():
    lauf = team.team_ausfuehren(None, None, None, "X", mitglieder=["claude"],
                                splitter=lambda t, m: [team.Teilaufgabe(1, "claude", "X")],
                                provider_factory=_fake_factory)
    assert "Nur ein Gehirn" in lauf.hinweis


def test_team_leere_aufgabe():
    lauf = team.team_ausfuehren(None, None, None, "   ")
    assert "Keine Aufgabe" in lauf.hinweis
    assert lauf.ergebnisse == []


def test_team_provider_factory_bekommt_provider_name():
    """Beweist, dass jedes Mitglied mit SEINEM Gehirn (provider_name) gebaut wird."""
    gesehen = []

    def factory(config, system_prompt, registry, tool_ctx, client=None, provider_name=None):
        gesehen.append(provider_name)
        return _FakeProvider(provider_name or "lead")

    team.team_ausfuehren(None, None, None, "T", mitglieder=["claude", "deepseek"],
                         splitter=lambda t, m: [team.Teilaufgabe(1, "claude", "A"),
                                                team.Teilaufgabe(2, "deepseek", "B")],
                         provider_factory=factory)
    assert set(gesehen) == {"claude", "deepseek"}


# -- build_provider: Override + keine Mutation -------------------------------

def test_build_provider_override_baut_anderes_gehirn_ohne_mutation():
    from assistant import config as cfgmod
    from assistant.providers import build_provider

    c = cfgmod.load_config()
    vorher = c.active_provider
    # grok ist OpenAI-kompatibel: ohne Schluessel wird kein Client gebaut -> kein Netz, keine Ausnahme.
    p = build_provider(c, "sys", None, None, provider_name="grok")
    assert getattr(p, "name", "") == "grok"
    assert c.active_provider == vorher   # Original-Konfiguration bleibt unveraendert


# -- Charakter & Registrierung -----------------------------------------------

def test_team_charakter_existiert():
    from assistant import profil
    c = profil.character("team")
    assert c is not None
    assert "team" in c.text.lower()


def test_ki_team_tool_registriert():
    from assistant.tools import build_registry
    reg = build_registry(include_computer=False, include_agents=False)
    assert "ki_team" in set(reg.names())


# -- Routing (bestes Gehirn je Art) ------------------------------------------

def test_beste_fuer_waehlt_passend_und_verteilt():
    verf = ["gemini", "deepseek", "claude"]
    assert team.beste_fuer("code", verf) == "deepseek"      # erstes code-starkes
    assert team.beste_fuer("vision", verf) == "gemini"      # nur gemini kann vision
    assert team.beste_fuer("code", verf, belegt=["deepseek"]) == "claude"  # deepseek belegt -> claude
    assert team.beste_fuer("unbekannt", ["gemini"]) == "gemini"            # keine Passung -> erstes
    assert team.beste_fuer("code", []) is None


def test_route_weist_staerkste_zu():
    mitglieder = ["gemini", "deepseek", "claude"]
    tas = [team.Teilaufgabe(1, "gemini", "A", art="code"),
           team.Teilaufgabe(2, "gemini", "B", art="vision")]
    neu = team.route(tas, mitglieder)
    assert neu[0].gehirn == "deepseek"   # code -> staerkstes freies
    assert neu[1].gehirn == "gemini"     # vision -> gemini


def test_plan_aus_json_liest_art():
    roh = '[{"gehirn":"claude","auftrag":"A","art":"code"},{"gehirn":"deepseek","auftrag":"B","art":"quatsch"}]'
    p = team.plan_aus_json(roh, ["claude", "deepseek"])
    assert p[0].art == "code"
    assert p[1].art == "allgemein"   # unbekannte Art -> allgemein


def test_team_routing_weist_zu():
    lauf = team.team_ausfuehren(None, None, None, "T", mitglieder=["gemini", "deepseek"],
                                splitter=lambda t, m: [team.Teilaufgabe(1, "gemini", "code-teil", art="code")],
                                provider_factory=_fake_factory, routing=True)
    assert lauf.teilaufgaben[0].gehirn == "deepseek"   # code -> deepseek statt gemini


# -- Werkzeug-Stufen ---------------------------------------------------------

def test_team_werkzeug_modus_setzt_allow_tools():
    erfasst = {}

    class _P:
        def __init__(self, name):
            self.name = name
            self.last_text = ""

        def respond(self, text, on_text=None, max_tool_rounds=None, announce_limit=True,
                    allow_tools=True, **kwargs):
            erfasst[self.name] = allow_tools
            return "ok"

    def factory(config, system_prompt, registry, tool_ctx, client=None, provider_name=None):
        return _P(provider_name or "lead")

    team.team_ausfuehren(None, None, None, "T", mitglieder=["claude"],
                         splitter=lambda t, m: [team.Teilaufgabe(1, "claude", "A")],
                         provider_factory=factory, werkzeug_modus="aus")
    assert erfasst["claude"] is False

    erfasst.clear()
    team.team_ausfuehren(None, None, None, "T", mitglieder=["claude"],
                         splitter=lambda t, m: [team.Teilaufgabe(1, "claude", "A")],
                         provider_factory=factory, werkzeug_modus="voll")
    assert erfasst["claude"] is True
