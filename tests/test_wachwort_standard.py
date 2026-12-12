"""Wachwort 'Hey Nova' standardmaessig an (Owner-Wunsch 12.12.2026) + der Startfehler des Lauschers.

Befund: Nova startete den Lauscher mit DETACHED_PROCESS - powershell.exe beendet sich dann sofort mit Code 0
und fuehrt nichts aus. Das Wachwort lief deshalb nur, wenn Windows es beim Anmelden selbst startete. Gleicher
Fehler beim Aufraeum-Skript der Deinstallation.

Nichts hier startet den echten Lauscher, setzt Autostart oder nimmt etwas auf: Registry und Start werden
ersetzt. Nur der Flag-Test startet ein harmloses PowerShell, das eine Datei in tmp_path schreibt.
"""
import json
import subprocess
import sys
from types import SimpleNamespace

import pytest

from assistant import deinstallieren as D
from assistant import wachwort as W
from assistant.app.controller import AppController


# ----- Standard ------------------------------------------------------------------
def test_standard_ist_an_mit_hey_nova(tmp_path):
    e = W.laden(tmp_path)
    assert e["an"] is True and e["wort"] == "Hey Nova" and e["sprechen"] is True


def test_standard_wird_beim_ersten_mal_festgeschrieben(tmp_path):
    assert W.standard_uebernehmen(tmp_path) is True
    daten = json.loads((tmp_path / "data" / "wachwort.json").read_text(encoding="utf-8"))
    assert daten["an"] is True and daten["wort"] == "Hey Nova"
    assert W.standard_uebernehmen(tmp_path) is False          # nur einmal


def test_ausgeschaltet_bleibt_ausgeschaltet(tmp_path):
    W.speichern(tmp_path, an=False)
    assert W.standard_uebernehmen(tmp_path) is False
    assert W.laden(tmp_path)["an"] is False


# ----- Startflags ------------------------------------------------------------------
def test_startflags_ohne_detached_process():
    flags = W.ps_start_flags()
    assert not flags & getattr(subprocess, "DETACHED_PROCESS", 0x8)
    if sys.platform == "win32":
        assert flags & subprocess.CREATE_NO_WINDOW


def test_lauscher_starten_nutzt_die_richtigen_flags(tmp_path):
    aufrufe = []
    W.lauscher_starten(tmp_path, popen=lambda cmd, **kw: aufrufe.append((cmd, kw)))
    (cmd, kw), = aufrufe
    assert cmd[0] == "powershell.exe" and cmd[-1].endswith("nova_wachwort.ps1")
    assert kw["creationflags"] == W.ps_start_flags()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows-Startflags")
def test_deinstallation_nutzt_keine_detached_flags(tmp_path):
    aufrufe = []
    D.loeschen_starten(tmp_path, [tmp_path / "gibtsnicht"], popen=lambda cmd, **kw: aufrufe.append(kw))
    (kw,) = aufrufe
    assert not kw["creationflags"] & subprocess.DETACHED_PROCESS
    assert kw["creationflags"] & subprocess.CREATE_NO_WINDOW


@pytest.mark.skipif(sys.platform != "win32", reason="PowerShell")
def test_powershell_mit_diesen_flags_fuehrt_wirklich_aus(tmp_path):
    """Gegenprobe am echten Windows: mit DETACHED_PROCESS lief NICHTS, mit den neuen Flags laeuft der Befehl.
    Harmlos: schreibt nur eine Datei in tmp_path."""
    ziel = tmp_path / "lief.txt"
    pfad = str(ziel).replace("'", "''")
    p = subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command",
                          f"Set-Content -LiteralPath '{pfad}' -Value ok"],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=W.ps_start_flags())
    try:
        p.wait(timeout=60)
    finally:
        if p.poll() is None:
            p.kill()
    assert ziel.exists()


# ----- Beim Start der App ---------------------------------------------------------------
def _fake_app(tmp_path, monkeypatch):
    """AppController._wachwort_beim_start mit einem schlanken self - Registry/Start/Skript ersetzt."""
    if sys.platform != "win32":
        pytest.skip("Wachwort gibt es nur unter Windows")
    monkeypatch.delenv("NOVA_CLOUD", raising=False)
    from assistant import feedback
    monkeypatch.setattr(feedback, "testlauf_ohne_netz", lambda: False)   # Sperre aus - alles darunter ist ersetzt
    log = {"autostart": [], "start": 0, "skript": 0, "notice": []}
    monkeypatch.setattr(W, "autostart", lambda an, root=None: log["autostart"].append(an))
    monkeypatch.setattr(W, "lauscher_starten", lambda root, popen=None: log.__setitem__("start", log["start"] + 1))
    monkeypatch.setattr(W, "skript_schreiben", lambda root: log.__setitem__("skript", log["skript"] + 1))
    app = SimpleNamespace(config=SimpleNamespace(project_root=tmp_path),
                          _notice=lambda text, level="info": log["notice"].append(text),
                          _WACHWORT_NEU=AppController._WACHWORT_NEU)
    return app, log


def test_erster_start_richtet_ein_und_sagt_einmal_bescheid(tmp_path, monkeypatch):
    app, log = _fake_app(tmp_path, monkeypatch)
    AppController._wachwort_beim_start(app)
    assert log["autostart"] == [True] and log["start"] == 1 and log["skript"] == 1
    assert len(log["notice"]) == 1 and "Hey Nova" in log["notice"][0] and "/wachwort aus" in log["notice"][0]

    AppController._wachwort_beim_start(app)                 # naechster Start: nur Lauscher, kein neuer Hinweis
    assert log["autostart"] == [True] and log["start"] == 2 and len(log["notice"]) == 1


def test_ausgeschaltet_startet_nichts(tmp_path, monkeypatch):
    app, log = _fake_app(tmp_path, monkeypatch)
    W.speichern(tmp_path, an=False)
    AppController._wachwort_beim_start(app)
    assert log == {"autostart": [], "start": 0, "skript": 0, "notice": []}


def test_hinweis_ist_ascii():
    AppController._WACHWORT_NEU.encode("ascii")


# ----- Sperren im Testlauf -------------------------------------------------------------
def test_im_testlauf_kein_echter_lauscher_und_kein_autostart(tmp_path, monkeypatch):
    """Ohne Ersatz: die App startet im Testlauf NICHTS Echtes (frueher war der Start ein Leerlauf, jetzt
    funktioniert er - deshalb diese Sperren)."""
    gestartet = []
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: gestartet.append(a))
    app = SimpleNamespace(config=SimpleNamespace(project_root=tmp_path), _notice=lambda *a, **k: None,
                          _WACHWORT_NEU=AppController._WACHWORT_NEU)
    AppController._wachwort_beim_start(app)
    assert gestartet == [] and not (tmp_path / "data" / "wachwort.json").exists()


def test_modul_sperren_greifen_im_testlauf(tmp_path, monkeypatch):
    if sys.platform == "win32":
        import winreg
        monkeypatch.setattr(winreg, "OpenKey", lambda *a, **k: (_ for _ in ()).throw(AssertionError("Registry!")))
    W.autostart(True, tmp_path)                            # keine Registry
    gerufen = []
    monkeypatch.setattr(W.subprocess, "Popen", lambda *a, **k: gerufen.append(a))
    W.lauscher_starten(tmp_path, popen=subprocess.Popen)   # echtes Popen-Objekt ist ersetzt -> waere sichtbar
    assert gerufen == []
