"""AFK-Schleife (Owner-Screenshot 16.12.2026, Schritt 27-31): Nova versuchte Schritt fuer Schritt dieselbe
gesperrte Aktion und verbrannte dabei Budget.

- Schutzschild "aus" + Rechte "alles" mit Vollzugriff (oder ein UNBEGRENZTER AFK-Auftrag): auch im AFK keine
  Sperre mehr fuer den eigenen Auftrag des Menschen. Fremde Auftraggeber bleiben gesperrt.
- Schild "aus" ohne diese Freigabe: im AFK wenigstens Arbeitsordner-Schritte (datei_schreiben) erlaubt.
- Novas AFK-Notizbuch (notiz/vorschlag/frage/fertig) ist nie gesperrt - sonst kann Nova nicht einmal "fertig" sagen.
- Zwei Schritte in Folge nur Gesperrtes, nichts geschafft -> der AFK-Modus haelt mit Grund "blockiert" an.
Kein echtes Modell, kein Netz, kein echter Befehl.
"""
from __future__ import annotations

from types import SimpleNamespace

from assistant import schutzschild as S
from assistant.abwesend import UNBEGRENZT_MIN, AfkSession
from assistant.tools.base import Tool, ToolContext, ToolRegistry


class _Fake(Tool):
    def __init__(self, name):
        self.name, self.description, self.input_schema, self.aufrufe = name, "x", {"type": "object"}, []

    def run(self, ctx, **kw):
        self.aufrufe.append(kw)
        return "ok"


def _welt(modus="aus", away=True, rechte="mittel", vollzugriff=False, **extra):
    reg = ToolRegistry()
    tools = {n: _Fake(n) for n in ("bildschirmfoto", "datei_schreiben", "shell_befehl", "abwesenheit")}
    for t in tools.values():
        reg.register(t)
    pm = SimpleNamespace(away=away, modus=rechte, settings=SimpleNamespace(vollzugriff=vollzugriff),
                         confirm_fn=None)
    ctx = ToolContext(permissions=pm, extra={"modell_vertrauen": "hoch", "schild_modus": modus, **extra})
    reg.execute(ctx, "bildschirmfoto", {})            # Fremdinhalt im Kontext
    return reg, tools, ctx


# ================================ Schutzschild im AFK ===================================
def test_logik_ohne_bremse_erlaubt_im_afk():
    assert S.entscheiden("shell_befehl", quellen=["web_abrufen"], vertrauen="hoch", afk=True, modus="aus",
                         ohne_bremse=True).aktion == "erlauben"
    # fremder Auftraggeber: auch ohne Bremse bleibt der Schild
    assert S.entscheiden("shell_befehl", quellen=["web_abrufen"], vertrauen="hoch", afk=True, modus="aus",
                         ohne_bremse=True, fremder_auftrag=True).aktion == "sperren"
    # Schild "auto": "ohne Bremse" allein schaltet nichts ab
    assert S.entscheiden("shell_befehl", quellen=["web_abrufen"], vertrauen="hoch", afk=True, modus="auto",
                         ohne_bremse=True).aktion == "sperren"


def test_logik_schild_aus_im_afk_erlaubt_arbeitsordner():
    assert S.entscheiden("datei_schreiben", quellen=["web_abrufen"], vertrauen="mittel", afk=True,
                         modus="aus").aktion == "erlauben"
    assert S.entscheiden("shell_befehl", quellen=["web_abrufen"], vertrauen="hoch", afk=True,
                         modus="aus").aktion == "sperren"
    # Schild "auto" im AFK: Arbeitsordner mit mittlerem Vertrauen bleibt gesperrt (wie bisher)
    assert S.entscheiden("datei_schreiben", quellen=["web_abrufen"], vertrauen="mittel", afk=True,
                         modus="auto").aktion == "sperren"


def test_rechte_alles_mit_vollzugriff_laeuft_im_afk_durch():
    reg, tools, ctx = _welt("aus", rechte="alles", vollzugriff=True)
    assert reg.execute(ctx, "shell_befehl", {"befehl": "dir"}) == ("ok", False)
    assert tools["shell_befehl"].aufrufe == [{"befehl": "dir"}]


def test_unbegrenzter_afk_auftrag_laeuft_durch():
    reg, tools, ctx = _welt("aus", afk_session=AfkSession(max_minutes=UNBEGRENZT_MIN))
    assert reg.execute(ctx, "shell_befehl", {"befehl": "dir"}) == ("ok", False)


def test_begrenzter_afk_ohne_alles_sperrt_weiter_seiteneffekte():
    reg, tools, ctx = _welt("aus", afk_session=AfkSession())
    out, fehler = reg.execute(ctx, "shell_befehl", {"befehl": "dir"})
    assert fehler and "niemand da" in out and tools["shell_befehl"].aufrufe == []
    assert reg.execute(ctx, "datei_schreiben", {"pfad": "x.md"}) == ("ok", False)   # Arbeitsordner geht


def test_fremder_auftrag_bleibt_gesperrt_trotz_alles():
    reg, tools, ctx = _welt("aus", rechte="alles", vollzugriff=True, dauer_runde=True)
    out, fehler = reg.execute(ctx, "shell_befehl", {"befehl": "dir"})
    assert fehler and tools["shell_befehl"].aufrufe == []


def test_afk_notizbuch_nie_gesperrt_aber_start_schon():
    reg, tools, ctx = _welt("auto")
    for aktion in ("notiz", "vorschlag", "frage", "fertig"):
        assert reg.execute(ctx, "abwesenheit", {"aktion": aktion, "text": "t"}) == ("ok", False)
    out, fehler = reg.execute(ctx, "abwesenheit", {"aktion": "start"})
    assert fehler and len(tools["abwesenheit"].aufrufe) == 4


# ================================ Zaehler fuer die Schleife ==============================
def test_zaehler_trennt_erfolg_und_gesperrt():
    reg, tools, ctx = _welt("auto")
    ctx.extra["runde_zaehler"] = {}
    reg.execute(ctx, "shell_befehl", {"befehl": "dir"})
    assert ctx.extra["runde_zaehler"] == {"blockiert": 1}
    reg.execute(ctx, "abwesenheit", {"aktion": "notiz", "text": "t"})
    assert ctx.extra["runde_zaehler"] == {"blockiert": 1, "erfolg": 1}


def test_bericht_nennt_den_grund():
    s = AfkSession()
    s.ended = "blockiert"
    assert "angehalten" in s.report()


# ================================ Anhalten statt Schleife ================================
def test_zwei_fruchtlose_schritte_halten_den_afk_an():
    from assistant.abwesend import run_session

    s = AfkSession(max_rounds=30, pause_seconds=0)

    def schritt(prompt):
        s.schritt_auswerten({"blockiert": 1})          # wie im Screenshot: nur die gesperrte Datei-Aktion

    assert run_session(s, schritt, cost_eur=lambda: 0.0) == "blockiert"
    assert s.rounds == 2


def test_ein_erfolg_setzt_den_zaehler_zurueck():
    s = AfkSession()
    s.schritt_auswerten({"blockiert": 2})
    s.schritt_auswerten({"blockiert": 1, "erfolg": 1})
    s.schritt_auswerten({"blockiert": 1})
    assert s.fruchtlos == 1 and not s.limit_hit
    s.schritt_auswerten({})                            # nur nachgedacht / geantwortet: kein Festhaengen
    assert s.fruchtlos == 0
