"""Cloud-Nova nach einem Update: im selben Prozess neu laden statt den Container zu beenden.

Owner 12.12.2026: In der Handy-App (Cloud-Nova bei Render) kam beim Updaten "502 Bad Gateway". Ursache: Nach dem
Einspielen startete Nova wie am PC einen zweiten Prozess und beendete sich. Im Container ist Nova aber Prozess 1 -
mit ihr endete der ganze Container (samt neuem Prozess), Render zeigte minutenlang die Fehlerseite.
Kein Test hier startet einen echten Prozess oder ruft exec auf.
"""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from assistant import __main__ as M
from assistant import unterbrechung
from assistant.app import controller as C
from assistant.app import handy_server as H


@pytest.fixture(autouse=True)
def _aufraeumen():
    yield
    unterbrechung.neustart_markieren(False)


def test_neu_laden_im_selben_prozess(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("KI_NEUSTART_VON", "1")
    monkeypatch.delenv("NOVA_CLOUD", raising=False)
    monkeypatch.setattr(logging, "shutdown", lambda: None)   # Protokoll der Testsitzung nicht schliessen
    aufrufe = []
    H.cloud_neu_starten(execv=lambda prog, args: aufrufe.append((prog, list(args), Path.cwd())))
    assert len(aufrufe) == 1
    prog, args, ordner = aufrufe[0]
    assert prog == sys.executable
    assert args == [sys.executable, "-m", "assistant", "--cloud"]
    # "-m assistant" findet das Paket nur aus dem Programmordner heraus
    assert (ordner / "assistant" / "__init__.py").is_file()
    # gleiche PID nach exec: die neue Nova darf nicht auf "den alten Prozess" (sich selbst) warten
    assert "KI_NEUSTART_VON" not in os.environ
    assert os.environ.get("NOVA_CLOUD") == "1"


def test_beenden_laedt_cloud_neu(monkeypatch):
    monkeypatch.setenv("NOVA_CLOUD", "1")
    gerufen = []
    monkeypatch.setattr(H, "cloud_neu_starten", lambda: gerufen.append(True))
    M._beenden(H.CLOUD_NEUSTART)
    assert gerufen == [True]


def test_beenden_ohne_cloud_ist_normales_ende(monkeypatch):
    monkeypatch.delenv("NOVA_CLOUD", raising=False)
    monkeypatch.setattr(H, "cloud_neu_starten", lambda: pytest.fail("nur in der Cloud neu laden"))
    with pytest.raises(SystemExit) as ende:
        M._beenden(H.CLOUD_NEUSTART)
    assert ende.value.code == H.CLOUD_NEUSTART
    with pytest.raises(SystemExit) as ende:
        M._beenden(0)
    assert ende.value.code == 0


def _fake_ctl(tmp_path):
    ereignisse = []
    return SimpleNamespace(_event=ereignisse.append, exit_code=0,
                           config=SimpleNamespace(project_root=tmp_path)), ereignisse


def test_update_neustart_in_der_cloud_startet_keinen_zweiten_prozess(monkeypatch, tmp_path):
    monkeypatch.setenv("NOVA_CLOUD", "1")
    monkeypatch.setattr(C.time, "sleep", lambda s: None)
    monkeypatch.setattr(C.subprocess, "Popen", lambda *a, **k: pytest.fail("kein zweiter Prozess in der Cloud"))
    ctl, ereignisse = _fake_ctl(tmp_path)
    assert C.AppController._restart(ctl, "quelle") is True
    assert ctl.exit_code == H.CLOUD_NEUSTART
    assert {"type": "cloud_neustart"} in ereignisse
    assert unterbrechung.neustart_laeuft()   # laufende Aufgabe wird nach dem Neustart angeboten


def test_premium_neustart_in_der_cloud_auch_ohne_zweiten_prozess(monkeypatch, tmp_path):
    monkeypatch.setenv("NOVA_CLOUD", "1")
    monkeypatch.setattr(C.time, "sleep", lambda s: None)
    monkeypatch.setattr(C.subprocess, "Popen", lambda *a, **k: pytest.fail("kein zweiter Prozess in der Cloud"))
    ctl, _ = _fake_ctl(tmp_path)
    assert C.AppController._restart(ctl, "prozess") is True
    assert ctl.exit_code == H.CLOUD_NEUSTART


def test_am_pc_bleibt_der_neustart_wie_bisher(monkeypatch, tmp_path):
    monkeypatch.delenv("NOVA_CLOUD", raising=False)
    gestartet = []
    monkeypatch.setattr(C.subprocess, "Popen", lambda args, **k: gestartet.append(args))
    ctl, ereignisse = _fake_ctl(tmp_path)
    assert C.AppController._restart(ctl, "quelle") is True
    assert gestartet and gestartet[0][-1] == "--app"
    assert ctl.exit_code == 0
    assert not any(e.get("type") == "cloud_neustart" for e in ereignisse)


def test_seite_wartet_auf_gesund_und_laedt_dann_neu():
    js = (Path(C.__file__).parent / "static" / "app.js").read_text(encoding="utf-8")
    assert "case 'cloud_neustart'" in js
    teil = js[js.index("function cloudNeustartAbwarten"):]
    teil = teil[:teil.index("\n  }\n")]
    assert "fetch('/gesund'" in teil and "location.reload()" in teil
    # nie blind neu laden (sonst bleibt die 502-Seite des Anbieters stehen): nur wenn /gesund "ok" sagt
    assert "if (ok &&" in teil


def test_klappt_exec_nicht_endet_sie_normal(monkeypatch):
    monkeypatch.setenv("NOVA_CLOUD", "1")

    def kaputt():
        raise OSError("exec nicht erlaubt")

    monkeypatch.setattr(H, "cloud_neu_starten", kaputt)
    with pytest.raises(SystemExit) as ende:
        M._beenden(H.CLOUD_NEUSTART)
    assert ende.value.code == H.CLOUD_NEUSTART   # der Anbieter startet den Dienst dann neu
