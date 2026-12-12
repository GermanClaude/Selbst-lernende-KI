"""Schutzschild abschaltbar (Owner-Wunsch 12.12.2026): "keine Rueckfragen mehr - auf eigenes Risiko".

- /schutzschild aus, der Schalter in den Einstellungen und "Immer erlauben" in einer Schutzschild-Frage
  (mit anschliessender Bestaetigung) stellen den Schild auf "aus" und speichern das.
- "aus" gilt nur, solange der Mensch da ist und selbst den Auftrag gibt. Gibt eine fremde App oder eine
  fremde Nachricht (Dauer-Aktiv) den Auftrag oder ist niemand da (AFK), bleibt der Schutz - sonst koennte
  ein Fremder ueber Nova den PC steuern.
- Nebenbei: /api/toggle reicht Text-Werte an mehrstufige Regler durch (vorher kam "alles" als True an
  und der Rechte-Regler aenderte in der Oberflaeche nichts).
Kein echtes Modell, kein Netz (nur Loopback), kein echter Befehl.
"""
from __future__ import annotations

import json
import urllib.request
from types import SimpleNamespace

import pytest

from assistant import schutzschild as S
from assistant.config import PermissionSettings, load_config
from assistant.permissions import PermissionManager, Risk
from assistant.tools.base import Tool, ToolContext, ToolRegistry
from assistant.ui import cli as cli_mod


# ================================ reine Logik =======================================
def test_aus_erlaubt_nur_wenn_der_mensch_da_ist_und_selbst_fragt():
    assert S.entscheiden("shell_befehl", quellen=["bildschirmfoto"], vertrauen="hoch", modus="aus").aktion \
        == "erlauben"
    assert S.entscheiden("fenster", quellen=["bildschirmfoto"], vertrauen="niedrig", modus="aus").aktion \
        == "erlauben"
    # niemand da -> wie "auto": gesperrt statt gefragt
    assert S.entscheiden("shell_befehl", quellen=["web_abrufen"], vertrauen="hoch", afk=True,
                         modus="aus").aktion == "sperren"
    # fremder Auftraggeber -> wie "auto": der Mensch wird gefragt
    e = S.entscheiden("shell_befehl", quellen=["Fremd-App 'x'"], vertrauen="hoch", modus="aus",
                      fremder_auftrag=True)
    assert e.aktion == "fragen" and "Fremd-App 'x'" in e.grund
    # lokales Modell + fremder Auftrag: der harte Kaefig bleibt
    assert S.entscheiden("shell_befehl", quellen=["discord"], vertrauen="niedrig", modus="aus",
                         fremder_auftrag=True).aktion == "sperren"


def test_schild_frage_ist_erkennbar():
    e = S.entscheiden("fenster", quellen=["bildschirmfoto"], vertrauen="hoch")
    assert e.aktion == "fragen" and S.ist_schild_frage(e.grund) and S.ist_schild_frage("  " + e.grund)
    assert not S.ist_schild_frage("Shell-Befehl ausfuehren:\n    dir")
    assert not S.ist_schild_frage(None) and not S.ist_schild_frage("")


# ======================== Durchsetzung in ToolRegistry.execute() =======================
class _Fake(Tool):
    def __init__(self, name):
        self.name, self.description, self.input_schema, self.aufrufe = name, "x", {"type": "object"}, []

    def run(self, ctx, **kw):
        self.aufrufe.append(kw)
        return "ok"


def _welt(modus="aus", away=False, **extra):
    reg = ToolRegistry()
    tools = {n: _Fake(n) for n in ("bildschirmfoto", "fenster")}
    for t in tools.values():
        reg.register(t)
    fragen = []
    pm = SimpleNamespace(away=away, confirm_fn=lambda f, r: fragen.append(f) or False)
    ctx = ToolContext(permissions=pm, extra={"modell_vertrauen": "hoch", "schild_modus": modus, **extra})
    reg.execute(ctx, "bildschirmfoto", {})            # Bildschirmtext im Kontext = Fremdinhalt
    return reg, tools, fragen, ctx


def test_aus_fenster_minimieren_ohne_rueckfrage():
    reg, tools, fragen, ctx = _welt("aus")
    assert reg.execute(ctx, "fenster", {"aktion": "minimieren", "fenster": "Claude"}) == ("ok", False)
    assert fragen == [] and tools["fenster"].aufrufe == [{"aktion": "minimieren", "fenster": "Claude"}]


def test_auto_fragt_weiter_wie_bisher():
    reg, tools, fragen, ctx = _welt("auto")
    out, fehler = reg.execute(ctx, "fenster", {"aktion": "minimieren"})
    assert fehler and len(fragen) == 1 and S.ist_schild_frage(fragen[0]) and tools["fenster"].aufrufe == []


@pytest.mark.parametrize("marke", ["schild_fremder_auftrag", "dauer_runde"])
def test_aus_wirkt_nicht_bei_fremdem_auftraggeber(marke):
    reg, tools, fragen, ctx = _welt("aus", **{marke: True})
    out, fehler = reg.execute(ctx, "fenster", {"aktion": "schliessen"})
    assert fehler and len(fragen) == 1 and tools["fenster"].aufrufe == []


def test_aus_wirkt_nicht_im_afk():
    reg, tools, fragen, ctx = _welt("aus", away=True)
    out, fehler = reg.execute(ctx, "fenster", {"aktion": "schliessen"})
    assert fehler and "niemand da" in out and fragen == [] and tools["fenster"].aufrufe == []


# ================================ Terminal-Befehl / Rueckfrage ===========================
def _cli(tmp_path, ja=True, antwort="immer"):
    (tmp_path / "config").mkdir(exist_ok=True)
    c = cli_mod.CLI.__new__(cli_mod.CLI)
    c.config = load_config(tmp_path)
    c.permissions = PermissionManager(PermissionSettings(), tmp_path, confirm_fn=lambda m, r: False)
    c.thinking = SimpleNamespace(stop=lambda: None)
    c.gefragt = []
    c._ask_yes = lambda frage, default=False: c.gefragt.append(frage) or ja
    c._permission_answer = lambda message, risk: antwort
    return c


def _schild_frage():
    return S.entscheiden("fenster", quellen=["bildschirmfoto"], vertrauen="hoch").grund + "\n    fenster()"


def test_immer_erlauben_in_schild_frage_schaltet_schild_ab(tmp_path):
    c = _cli(tmp_path, ja=True)
    assert c._confirm(_schild_frage(), Risk.DANGEROUS) is True
    assert len(c.gefragt) == 1 and "eigenes Risiko" in c.gefragt[0]          # ausdrueckliche Bestaetigung
    assert c.config.conversation.schutzschild == "aus"
    assert load_config(tmp_path).conversation.schutzschild == "aus"           # gespeichert
    assert c.permissions.settings.auto_confirm is False                     # normale Rueckfragen unberuehrt


def test_immer_erlauben_ohne_bestaetigung_gilt_nur_einmal(tmp_path):
    c = _cli(tmp_path, ja=False)
    assert c._confirm(_schild_frage(), Risk.DANGEROUS) is True               # dieses eine Mal erlaubt
    assert c.config.conversation.schutzschild == "auto"
    assert load_config(tmp_path).conversation.schutzschild == "auto"


def test_immer_erlauben_bei_normaler_frage_wie_bisher(tmp_path):
    c = _cli(tmp_path)
    assert c._confirm("Shell-Befehl ausfuehren:\n    dir", Risk.DANGEROUS) is True
    assert c.gefragt == [] and c.permissions.settings.auto_confirm is True
    assert c.config.conversation.schutzschild == "auto"


def test_befehl_schutzschild(tmp_path, capsys):
    c = _cli(tmp_path, ja=False)
    c._schutzschild_command(["aus"])                                        # ohne Ja: nichts aendern
    assert c.config.conversation.schutzschild == "auto" and len(c.gefragt) == 1
    c._ask_yes = lambda frage, default=False: True
    c._schutzschild_command(["aus"])
    assert load_config(tmp_path).conversation.schutzschild == "aus"
    c._schutzschild_command(["streng"])
    assert load_config(tmp_path).conversation.schutzschild == "streng"
    c._schutzschild_command(["an"])
    assert load_config(tmp_path).conversation.schutzschild == "auto"
    capsys.readouterr()
    c._schutzschild_command([])
    assert "Schutzschild: AN" in capsys.readouterr().out


# ================================ App: Schalter und Rechte-Regler ==========================
@pytest.fixture
def server(tmp_path):
    from assistant.app.controller import AppController
    from assistant.app.server import AppServer

    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    s = AppServer(lambda broadcast: AppController(cfg, broadcast))
    s.start()
    try:
        yield s
    finally:
        s.controller.shutdown()
        s.stop()


def _toggle(server, name, value):
    req = urllib.request.Request(f"http://127.0.0.1:{server.port}/api/toggle",
                                 data=json.dumps({"name": name, "value": value}).encode(),
                                 headers={"Content-Type": "application/json", "X-KI-Token": server.token},
                                 method="POST")
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())


def test_app_schalter_schutzschild(server, tmp_path):
    assert _toggle(server, "schutzschild", "aus")["state"]["schutzschild"] == "aus"
    assert load_config(tmp_path).conversation.schutzschild == "aus"
    assert _toggle(server, "schutzschild", "quatsch")["state"]["schutzschild"] == "aus"   # Unsinn aendert nichts
    assert _toggle(server, "schutzschild", "auto")["state"]["schutzschild"] == "auto"


def test_app_rechte_regler_kommt_wirklich_an(server, tmp_path):
    state = _toggle(server, "rechte_modus", "alles")["state"]
    assert state["rechte_modus"] == "alles" and state["vollzugriff"] is True
    assert load_config(tmp_path).permissions.rechte_modus == "alles"
    assert _toggle(server, "rechte_modus", "streng")["state"]["rechte_modus"] == "streng"
    # Ja/Nein-Schalter bleiben Ja/Nein (ein Text wird dort nicht durchgereicht)
    assert _toggle(server, "erlauben", True)["state"]["auto_confirm"] is True


def test_app_immer_erlauben_im_dialog(server, tmp_path):
    ctl = server.controller
    antworten = iter(["immer", "ja"])
    ctl._ask = lambda kind, text, options, risk=None, default="nein": next(antworten)
    assert ctl._confirm(_schild_frage(), Risk.DANGEROUS) is True
    assert ctl.state()["schutzschild"] == "aus"
    assert load_config(tmp_path).conversation.schutzschild == "aus"
