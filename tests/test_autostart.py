"""Offizieller, vom Nutzer gewollter Autostart (1.98.0): Nova startet mit Windows.

Deckt die reine Logik ab (Startbefehl-Marker, Boot-Erkennung, "nicht als verdaechtig melden",
Erststart-Frage) sowie das Werkzeug 'autostart' (an/aus/status + Bestaetigung beim Einschalten).
Das echte Setzen des Registry-/Autostart-Eintrags wird NICHT getestet (keine echten Systemeintraege
in der Suite) - nur die Logik drumherum.
"""
import json

from assistant import selbststart as S
from assistant.permissions import Decision
from assistant.tools import build_registry
from assistant.tools.autostart_tool import AutostartTool


# -- reine Logik -------------------------------------------------------------
def test_startbefehl_traegt_den_autostart_marker():
    exe, args = S.autostart_programm()
    assert exe and S.AUTOSTART_MARKER in args          # beim Boot in sys.argv -> von selbst melden
    assert "--app" in args                              # Autostart oeffnet die App (eigenes Fenster)


def test_boot_erkennung():
    assert S.gestartet_per_autostart(["ki", "--app", "--autostart"]) is True
    assert S.gestartet_per_autostart(["ki", "--app"]) is False


def test_offizieller_autostart_wird_nicht_als_verdaechtig_erkannt():
    # Genau unser Eintrag (HKCU\Run\Nova mit Marker) gilt als offiziell - sonst Verdacht.
    assert S._ist_offizieller_autostart("HKEY_CURRENT_USER", S.AUTOSTART_NAME, '"C:/x.exe" --app --autostart')
    assert not S._ist_offizieller_autostart("HKEY_LOCAL_MACHINE", S.AUTOSTART_NAME, '"x" --autostart')
    assert not S._ist_offizieller_autostart("HKEY_CURRENT_USER", "Anderes", "x --autostart")
    assert not S._ist_offizieller_autostart("HKEY_CURRENT_USER", S.AUTOSTART_NAME, "x.exe")


def test_erstfrage_round_trip(tmp_path):
    assert S.erstfrage_gestellt(tmp_path) is False
    S.erstfrage_merken(tmp_path)
    assert S.erstfrage_gestellt(tmp_path) is True


# -- Werkzeug 'autostart' ----------------------------------------------------
class _Perm:
    def __init__(self, erlaubt=True):
        self.erlaubt = erlaubt
        self.gefragt = []

    def confirm_always(self, desc):
        self.gefragt.append(desc)
        return Decision(True) if self.erlaubt else Decision(False, "Vom Nutzer abgelehnt.")


class _Ctx:
    def __init__(self, perm, extra):
        self.permissions = perm
        self.extra = extra


def _ctx(erlaubt=True, an_jetzt=False):
    calls = []
    extra = {"autostart_schalten": lambda an: calls.append(an) or ("AN" if an else "AUS"),
             "autostart_status": lambda: an_jetzt}
    return _Ctx(_Perm(erlaubt), extra), calls


def test_tool_status_fragt_nie_und_liest_den_stand():
    ctx, calls = _ctx(an_jetzt=True)
    assert "AN" in AutostartTool().run(ctx, "status")
    assert ctx.permissions.gefragt == [] and calls == []   # Nachsehen ist frei


def test_tool_einschalten_bestaetigt_und_schaltet():
    ctx, calls = _ctx(erlaubt=True)
    AutostartTool().run(ctx, "an")
    assert calls == [True] and len(ctx.permissions.gefragt) == 1   # erst bestaetigen, dann an


def test_tool_einschalten_abgelehnt_schaltet_nicht():
    ctx, calls = _ctx(erlaubt=False)
    out = AutostartTool().run(ctx, "an")
    assert "NICHT" in out and calls == []                          # abgelehnt -> nichts passiert


def test_tool_ausschalten_braucht_keine_bestaetigung():
    ctx, calls = _ctx()
    AutostartTool().run(ctx, "aus")
    assert calls == [False] and ctx.permissions.gefragt == []       # Abschalten ist frei


def test_tool_schema_nennt_nova_nicht():
    # Blank-KI-Invariante: die sichtbaren Werkzeugdaten duerfen "Nova" nicht nennen.
    t = AutostartTool()
    blob = (t.name + " " + t.description + " " + json.dumps(t.input_schema, ensure_ascii=False)).lower()
    assert "nova" not in blob


def test_tool_ist_registriert():
    reg = build_registry()
    assert reg.get("autostart") is not None
