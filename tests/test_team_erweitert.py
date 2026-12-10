"""Entwickler-Team, Erweiterungen: Ersatz-KI bei Ausfall, mehrere Durchlaeufe aus verschiedenen Blickwinkeln,
Ober-Direktorin (zweite Nova) und die Rechte-Stufe 'ohne Nachfrage' nach AFK-Regeln. Ohne echte Gehirne."""
from __future__ import annotations

import threading

from assistant import team
from assistant.config import PermissionSettings
from assistant.permissions import PermissionManager
from assistant.tools import ToolContext


class _Prov:
    def __init__(self, name, system_prompt, log, antworten):
        self.name, self.system_prompt, self.log, self.antworten, self.last_text = name, system_prompt, log, antworten, ""

    def respond(self, text, max_tool_rounds=None, announce_limit=True, allow_tools=True, **kw):
        self.log.append((self.name, text, self.system_prompt))
        wie = self.antworten.get(self.name, "ok")
        if wie == "fehler":
            raise RuntimeError("401 Unauthorized")
        if wie == "leer":
            return None
        if self.system_prompt == team.DIREKTION_PROMPT:
            return f"Urteil von {self.name}: brauchbar. Anweisung: Tests ergaenzen."
        return f"Ergebnis {self.name}: {text.splitlines()[0]}"


def _fabrik(log, antworten=None, ctxs=None):
    def factory(config, system_prompt, registry, tool_ctx, client=None, provider_name=None):
        if ctxs is not None:
            ctxs.append(tool_ctx)
        return _Prov(provider_name, system_prompt, log, antworten or {})
    return factory


def _splitter(aufgaben):
    return lambda task, mitglieder: list(aufgaben)


def test_ausgefallenes_gehirn_wird_ersetzt_und_nicht_mehr_benutzt():
    log, schritte = [], []
    aufgaben = [team.Teilaufgabe(1, "deepseek", "Plane", art="logik"),
                team.Teilaufgabe(2, "deepseek", "Baue", art="code")]
    lauf = team.team_ausfuehren(None, None, None, "Baue eine App", mitglieder=["deepseek", "gemini", "claude"],
                                splitter=_splitter(aufgaben), provider_factory=_fabrik(log, {"deepseek": "fehler"}),
                                max_parallel=1, ersatz=True, on_schritt=schritte.append)
    erg = {e.nr: e for e in lauf.ergebnisse}
    assert not erg[1].fehler and erg[1].gehirn != "deepseek" and "Ersatz: DeepSeek ging nicht" in erg[1].hinweis
    assert not erg[2].fehler and erg[2].gehirn != "deepseek"
    assert [n for n, *_ in log].count("deepseek") == 1          # danach nie wieder an das kaputte Gehirn
    ersatz = [s for s in schritte if s["art"] == "ersatz"]
    assert ersatz[0]["von"] == "deepseek" and "401" in ersatz[0]["grund"]
    assert ersatz[1]["grund"] == "fiel vorher schon aus"


def test_ohne_ersatz_bleibt_der_fehler_sichtbar_und_leere_antwort_ist_ein_fehler():
    log = []
    lauf = team.team_ausfuehren(None, None, None, "T", mitglieder=["deepseek", "gemini"],
                                splitter=_splitter([team.Teilaufgabe(1, "deepseek", "Plane")]),
                                provider_factory=_fabrik(log, {"deepseek": "leer"}))
    assert "Keine Antwort erhalten" in lauf.ergebnisse[0].fehler
    assert "(FEHLER: Keine Antwort" in lauf.text


def test_alle_gehirne_kaputt_meldet_ehrlich_den_fehler():
    lauf = team.team_ausfuehren(None, None, None, "T", mitglieder=["deepseek", "gemini"], ersatz=True,
                                splitter=_splitter([team.Teilaufgabe(1, "deepseek", "Plane")]),
                                provider_factory=_fabrik([], {"deepseek": "fehler", "gemini": "leer"}))
    assert lauf.ergebnisse[0].fehler


def test_mehrere_durchlaeufe_aus_verschiedenen_blickwinkeln():
    log, schritte = [], []
    aufgaben = [team.Teilaufgabe(1, "claude", "Entwirf die Architektur", rolle="architect", phase=1),
                team.Teilaufgabe(2, "claude", "Setze um", rolle="tdd-guide", phase=2)]
    lauf = team.team_ausfuehren(None, None, None, "App", mitglieder=["claude"], splitter=_splitter(aufgaben),
                                provider_factory=_fabrik(log), durchlaeufe=3, on_schritt=schritte.append)
    planer = [t for n, t, _ in log if t.startswith("Entwirf die Architektur")]
    assert len(planer) == 3
    assert "DURCHLAUF 1 VON 3" in planer[0] and "Grundlage" in planer[0]
    assert "DURCHLAUF 3 VON 3" in planer[2] and "Ergebnis claude: Entwirf" in planer[2]   # baut auf vorigen auf
    assert len([t for n, t, _ in log if t.startswith("Setze um")]) == 1                    # nur Phase 1 mehrfach
    plan = next(e for e in lauf.ergebnisse if e.nr == 1)
    assert plan.auftrag == "Entwirf die Architektur" and plan.text.count("### Durchlauf") == 3
    assert [s["durchlauf"] for s in schritte if s["art"] == "durchlauf"] == [1, 2, 3]
    log2 = []
    team.team_ausfuehren(None, None, None, "x", mitglieder=["claude"], durchlaeufe=99,
                         splitter=_splitter([team.Teilaufgabe(1, "claude", "a")]), provider_factory=_fabrik(log2))
    assert len(log2) == team.MAX_DURCHLAEUFE == 5                                     # nie mehr als 5


def test_ober_direktorin_prueft_jede_phase_mit_anderem_gehirn():
    log, schritte = [], []
    aufgaben = [team.Teilaufgabe(1, "deepseek", "Plane", phase=1), team.Teilaufgabe(2, "deepseek", "Baue", phase=2)]
    lauf = team.team_ausfuehren(None, None, None, "App", mitglieder=["deepseek", "claude"],
                                splitter=_splitter(aufgaben), provider_factory=_fabrik(log), direktorin=True,
                                on_schritt=schritte.append)
    direktion = [(n, t) for n, t, p in log if p == team.DIREKTION_PROMPT]
    assert len(direktion) == 2 and all(n == "claude" for n, _ in direktion)      # nicht die Leiterin selbst
    bau = next(t for n, t, p in log if t.startswith("Baue"))
    assert "ANWEISUNGEN DER OBER-DIREKTORIN" in bau and "Tests ergaenzen" in bau
    assert [d["ende"] for d in lauf.direktion] == [False, True]
    assert "Ober-Direktorin (Claude), Abschluss-Urteil" in lauf.text
    assert any(s["art"] == "direktion" and s["ende"] for s in schritte)


def test_ohne_nachfrage_heisst_afk_regeln_auf_einer_kopie(tmp_path):
    pm = PermissionManager(PermissionSettings(safe_mode=False, auto_confirm=False), tmp_path,
                           confirm_fn=lambda text, risk: True)
    ctx = ToolContext(permissions=pm, memory=None, extra={})
    ctxs = []
    team.team_ausfuehren(None, "REG", ctx, "T", mitglieder=["claude"], werkzeug_modus="frei",
                         splitter=_splitter([team.Teilaufgabe(1, "claude", "Schreib die Datei")]),
                         provider_factory=_fabrik([], ctxs=ctxs))
    mitglied = ctxs[-1]
    assert mitglied.permissions is not pm and mitglied.permissions.away is True
    assert pm.away is False                                                       # die App selbst bleibt normal
    (tmp_path / "alt.txt").write_text("x")
    assert not mitglied.permissions.check_path_write(tmp_path / "alt.txt").allowed   # nichts ueberschreiben
    assert mitglied.permissions.check_path_write(tmp_path / "neu.txt").allowed       # neue Datei im Arbeitsordner
    assert not mitglied.permissions.check(team_risk_destruktiv(), "loeschen", zerstoerend=True).allowed


def team_risk_destruktiv():
    from assistant.permissions import Risk
    return Risk.DANGEROUS


def test_frei_ist_ein_gueltiger_modus_und_arbeitet_nacheinander():
    assert "frei" in team.WERKZEUG_MODI
    gleichzeitig, max_gleich, lock = [0], [0], threading.Lock()

    class _Langsam(_Prov):
        def respond(self, text, **kw):
            with lock:
                gleichzeitig[0] += 1
                max_gleich[0] = max(max_gleich[0], gleichzeitig[0])
            threading.Event().wait(0.05)
            with lock:
                gleichzeitig[0] -= 1
            return "fertig"

    fabrik = lambda config, sp, reg, ctx, client=None, provider_name=None: _Langsam(provider_name, sp, [], {})  # noqa: E731
    team.team_ausfuehren(None, None, None, "T", mitglieder=["claude"], werkzeug_modus="frei",
                         splitter=_splitter([team.Teilaufgabe(i, "claude", f"A{i}") for i in range(1, 4)]),
                         provider_factory=fabrik, max_parallel=5)
    assert max_gleich[0] == 1
