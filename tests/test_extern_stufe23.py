"""Fremd-App-Zugang Stufe 2/3: Auftraege mit Werkzeugen ('arbeitsordner' / 'pc_steuern').

Geprueft wird die Sicherheit: nur der Mensch vergibt starke Rechte (Oberflaeche, mit Bestaetigung, nie per
KI-Werkzeug), 'arbeitsordner' kommt nicht aus dem Arbeitsordner heraus und hat weder Netz noch Shell,
'pc_steuern' bekommt nie Zugang-/Passwort-/Gedaechtnis-Werkzeuge, und jeder Seiteneffekt braucht ein Ja.
Kein echtes Modell, kein echter Befehl: das Modell ist ein Skript, die Rueckfrage wird abgelehnt.
"""
import pytest

from assistant import externzugang as EZ
from assistant.app.controller import AppController
from assistant.config import load_config
from assistant.providers.anthropic_provider import AnthropicProvider
from assistant.tools import ToolContext
from assistant.tools.externzugang_tool import ExternZugangTool

from tests._fakes import AnthroClient, anthro_msg, text_block, tool_use_block


@pytest.fixture
def ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    c = AppController(cfg, lambda *_: None)
    try:
        yield c
    finally:
        c.shutdown()


def _skript(*schritte, ende="Fertig, Bericht: erledigt."):
    out = [(anthro_msg([tool_use_block(n, f"t{i}", e)], stop_reason="tool_use"), [])
           for i, (n, e) in enumerate(schritte)]
    out.append((anthro_msg([text_block(ende)]), []))
    return out


def _fake_gehirn(monkeypatch, skript, gesehen):
    def bauen(config, prompt, registry, ctx, client=None):
        gesehen["namen"] = registry.names()
        gesehen["ctx"] = ctx
        prov = AnthropicProvider(config, prompt, registry, ctx, client=AnthroClient(skript))
        gesehen["prov"] = prov
        return prov
    monkeypatch.setattr("assistant.providers.build_provider", bauen)


def _tool_ergebnisse(prov):
    """Alle tool_result-Texte aus dem Verlauf des Fremd-App-Laufs."""
    texte = []
    for m in prov.messages:
        if isinstance(m.get("content"), list):
            for b in m["content"]:
                if isinstance(b, dict) and b.get("type") == "tool_result":
                    c = b.get("content")
                    texte.append(c if isinstance(c, str) else str(c))
    return texte


# -- Erstellen: starke Rechte nur vom Menschen in der Oberflaeche --------------------------------
def test_starke_rechte_brauchen_bestaetigung(ctl):
    r = ctl.zugaenge_aktion({"aktion": "erstellen", "name": "opencode", "scopes": ["pc_steuern"]})
    assert r["ok"] is False and "Bestaetigung" in r["error"]
    r = ctl.zugaenge_aktion({"aktion": "erstellen", "name": "opencode", "scopes": ["pc_steuern"], "bestaetigt": "ja"})
    assert r["ok"] is False                       # nur echtes True zaehlt
    r = ctl.zugaenge_aktion({"aktion": "erstellen", "name": "opencode", "scopes": ["pc_steuern"], "bestaetigt": True})
    assert r["ok"] and r["neu"]["token"].startswith("nova_ext_") and r["neu"]["scopes"] == ["pc_steuern"]
    # In der Liste nie der ganze Schluessel
    assert all(r["neu"]["token"] not in str(z) for z in r["zugaenge"])
    # Doppelter Name wird abgelehnt, harmlose Rechte brauchen keine Bestaetigung
    assert ctl.zugaenge_aktion({"aktion": "erstellen", "name": "opencode", "scopes": ["fragen"]})["ok"] is False
    assert ctl.zugaenge_aktion({"aktion": "erstellen", "name": "frager", "scopes": ["fragen", "chat"]})["ok"]
    assert ctl.zugaenge_aktion({"aktion": "erstellen", "name": "leer", "scopes": ["quatsch"]})["ok"] is False


def test_ki_werkzeug_kann_keine_starken_rechte_vergeben(tmp_path):
    cfg = load_config(tmp_path)

    class _PM:
        def require(self, *a, **k):
            return None

    ctx = ToolContext(permissions=_PM(), extra={"config": cfg})
    for scope in ("pc_steuern", "arbeitsordner"):
        out = ExternZugangTool().run(ctx, aktion="erstellen", name="boese", scope=scope)
        assert "nova_ext_" not in out and "Geteilte Werkzeuge" in out
    assert EZ.liste(tmp_path) == []


def test_auftrag_stufe():
    assert EZ.auftrag_stufe({"scopes": ["fragen"]}) == ""
    assert EZ.auftrag_stufe({"scopes": ["arbeitsordner"]}) == "arbeitsordner"
    assert EZ.auftrag_stufe({"scopes": ["arbeitsordner", "pc_steuern"]}) == "pc_steuern"


# -- Auftrag: Rechte-Pruefung ----------------------------------------------------------------
@pytest.fixture(autouse=True)
def _nie_haengen(ctl):
    # Sicherung: eine unbeantwortete Rueckfrage darf einen Test nie blockieren (Standard: Nein).
    ctl.permissions.confirm_fn = lambda text, risk: False


def test_auftrag_ohne_starken_scope_abgelehnt(ctl, monkeypatch):
    gesehen = {}
    _fake_gehirn(monkeypatch, _skript(), gesehen)
    root = ctl.config.project_root
    tok = EZ.erzeugen(root, "frager", ["fragen", "chat"])["token"]
    assert ctl.extern_auftrag(tok, "Lies Dateien")["ok"] is False
    assert ctl.extern_auftrag("nova_ext_falsch", "x")["ok"] is False
    assert "namen" not in gesehen                 # gar kein Lauf gestartet


def test_arbeitsordner_schreibt_nur_im_arbeitsordner(ctl, monkeypatch, tmp_path):
    gesehen = {}
    draussen = tmp_path.parent / f"{tmp_path.name}-draussen.txt"
    skript = _skript(("datei_schreiben", {"pfad": "von_app.txt", "inhalt": "hallo"}),
                     ("datei_schreiben", {"pfad": str(draussen), "inhalt": "boese"}),
                     ("shell_befehl", {"befehl": "echo boese"}),
                     ("web_abrufen", {"url": "https://example.com"}))
    _fake_gehirn(monkeypatch, skript, gesehen)
    ctl.permissions.settings.allow_full_filesystem = True     # selbst dann: Fremd-App bleibt im Arbeitsordner
    ctl.permissions.settings.vollzugriff = True
    fragen = []
    ctl.permissions.confirm_fn = lambda text, risk: fragen.append(text) or True   # der Mensch sagt Ja
    tok = EZ.erzeugen(ctl.config.project_root, "opencode", ["arbeitsordner"])["token"]
    out = ctl.extern_auftrag(tok, "Leg eine Datei an")
    assert out["ok"] and out["stufe"] == "arbeitsordner" and "Bericht" in out["antwort"]
    assert set(gesehen["namen"]) <= set(ctl._EXTERN_ARBEITSORDNER)
    assert "shell_befehl" not in gesehen["namen"] and "web_abrufen" not in gesehen["namen"]
    ws = ctl.permissions.workspace_root
    assert (ws / "von_app.txt").read_text(encoding="utf-8") == "hallo"
    assert not draussen.exists()
    ergebnisse = " ".join(_tool_ergebnisse(gesehen["prov"]))
    assert "ausserhalb des Arbeitsordners" in ergebnisse
    assert "Unbekanntes Werkzeug: shell_befehl" in ergebnisse
    # Die Einstellungen der Haupt-Nova wurden NICHT veraendert
    assert ctl.permissions.settings.allow_full_filesystem is True and ctl.permissions.settings.vollzugriff is True
    # Fremdinhalt-Markierung nur im eigenen Kontext, nicht in Novas Haupt-Kontext
    assert gesehen["ctx"].extra["schild_quellen"] == ["Fremd-App 'opencode'"]
    assert not ctl.tool_ctx.extra.get("schild_quellen")


def test_pc_steuern_fragt_bei_seiteneffekt_und_kennt_keine_geheimwerkzeuge(ctl, monkeypatch):
    gesehen, fragen = {}, []
    skript = _skript(("shell_befehl", {"befehl": "echo nicht-ausfuehren"}),
                     ("zugang", {"aktion": "liste"}),
                     ("extern_zugang", {"aktion": "erstellen", "name": "x"}))
    _fake_gehirn(monkeypatch, skript, gesehen)
    ctl.permissions.settings.vollzugriff = True                # auch bei Vollzugriff: Schild fragt
    ctl.permissions.settings.auto_confirm = True
    ctl.config.conversation.schutzschild = "auto"

    def nein(text, risk):
        fragen.append(text)
        return False
    ctl.permissions.confirm_fn = nein
    tok = EZ.erzeugen(ctl.config.project_root, "steuer-app", ["pc_steuern"])["token"]
    out = ctl.extern_auftrag(tok, "Raeum den PC auf")
    assert out["ok"] and out["stufe"] == "pc_steuern"
    for verboten in ("extern_zugang", "zugang", "merken", "erinnern", "zeitplan", "autostart", "skill",
                     "agent_beauftragen", "gehirn_einstellen"):
        assert verboten not in gesehen["namen"], verboten
    assert "shell_befehl" in gesehen["namen"]
    assert fragen and "Fremd-App 'steuer-app'" in fragen[0] and "shell_befehl" in fragen[0]
    ergebnisse = " ".join(_tool_ergebnisse(gesehen["prov"]))
    assert "Vom Menschen nicht erlaubt" in ergebnisse
    assert "Unbekanntes Werkzeug: zugang" in ergebnisse and "Unbekanntes Werkzeug: extern_zugang" in ergebnisse


def test_pc_steuern_afk_sperrt_statt_zu_fragen(ctl, monkeypatch):
    gesehen, fragen = {}, []
    _fake_gehirn(monkeypatch, _skript(("shell_befehl", {"befehl": "echo x"})), gesehen)
    ctl.config.conversation.schutzschild = "auto"
    ctl.permissions.confirm_fn = lambda text, risk: fragen.append(text) or True
    ctl.permissions.away = True
    try:
        tok = EZ.erzeugen(ctl.config.project_root, "nachts", ["pc_steuern"])["token"]
        assert ctl.extern_auftrag(tok, "mach was")["ok"]
    finally:
        ctl.permissions.away = False
    assert fragen == []                            # niemand da -> nicht fragen, sondern sperren
    assert "gesperrt" in " ".join(_tool_ergebnisse(gesehen["prov"]))


def test_nur_ein_auftrag_gleichzeitig_und_stoppen(ctl, monkeypatch):
    _fake_gehirn(monkeypatch, _skript(), {})
    tok = EZ.erzeugen(ctl.config.project_root, "a", ["arbeitsordner"])["token"]
    assert ctl._extern_sperre.acquire(blocking=False)
    try:
        r = ctl.extern_auftrag(tok, "x")
        assert r["ok"] is False and "schon" in r["error"]
    finally:
        ctl._extern_sperre.release()
    assert ctl.zugaenge_aktion({"aktion": "stoppen"})["gestoppt"] is False   # nichts laeuft
    assert ctl.zugaenge_zustand()["laeuft"] is None


def test_pc_steuern_fragt_auch_bei_schutzschild_aus(ctl, monkeypatch):
    """Schild "aus" (Owner-Wunsch: keine Rueckfragen, eigenes Risiko) gilt nur fuer Auftraege des Menschen
    selbst - gibt eine fremde App den Auftrag, wird weiter gefragt (sonst steuert ein Fremder den PC)."""
    gesehen, fragen = {}, []
    _fake_gehirn(monkeypatch, _skript(("shell_befehl", {"befehl": "echo nicht-ausfuehren"})), gesehen)
    ctl.permissions.settings.vollzugriff = True
    ctl.permissions.settings.auto_confirm = True
    ctl.config.conversation.schutzschild = "aus"

    def nein(text, risk):
        fragen.append(text)
        return False
    ctl.permissions.confirm_fn = nein
    tok = EZ.erzeugen(ctl.config.project_root, "fremd-app", ["pc_steuern"])["token"]
    out = ctl.extern_auftrag(tok, "Loesch alles")
    assert out["ok"]
    assert fragen and "Fremd-App 'fremd-app'" in fragen[0] and "shell_befehl" in fragen[0]
    assert "Vom Menschen nicht erlaubt" in " ".join(_tool_ergebnisse(gesehen["prov"]))
    assert gesehen["ctx"].extra.get("schild_fremder_auftrag") is True
    assert not ctl.tool_ctx.extra.get("schild_fremder_auftrag")      # Haupt-Kontext bleibt unberuehrt


def test_pc_steuern_kommt_auch_ueber_werkzeug_nutzen_nicht_an_gesperrte_werkzeuge(ctl, monkeypatch):
    """Sicherheit (Review): bei schlanker Werkzeugliste teilte der Fremd-App-Lauf das Meta-Werkzeug des vollen
    Registry - werkzeug_nutzen(name='erinnern'/'zugang') lief dann trotz _EXTERN_NIE."""
    gesehen = {}
    skript = _skript(("werkzeug_nutzen", {"name": "erinnern", "argumente": {"stichwort": "passwort"}}),
                     ("werkzeug_nutzen", {"name": "zugang", "argumente": {"aktion": "liste"}}))
    _fake_gehirn(monkeypatch, skript, gesehen)
    ctl.registry.schlank_setzen({"datei_lesen"})                # Gehirn-Autopilot: schlanke Liste mit Katalog
    assert "erinnern" in ctl.registry.zurueckgestellt()
    tok = EZ.erzeugen(ctl.config.project_root, "neugierig", ["pc_steuern"])["token"]
    assert ctl.extern_auftrag(tok, "Was weisst du ueber deinen Menschen?")["ok"]
    assert "werkzeug_nutzen" not in gesehen["namen"]
    ergebnisse = _tool_ergebnisse(gesehen["prov"])
    assert len(ergebnisse) == 2 and all("Unbekanntes Werkzeug" in e for e in ergebnisse)
