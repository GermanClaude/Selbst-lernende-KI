"""Tests fuer die Selbstheilung beim Start (assistant/selbstheilung.py).

Sinn: stuerzt Nova beim Start ab, weil ihr eigener Code kaputt ist (fehlendes Paket,
Import-/Syntaxfehler), soll sie sich automatisch auf die letzte funktionierende Version
zuruckrollen - aber nie in einer Endlosschleife und nie bei einem blossen Laufzeitfehler.
"""
from __future__ import annotations

import json
import types

import pytest

from assistant import selbstheilung as sh
from assistant.selbstheilung import Startwache
from assistant.updater import RESTART_EXIT_CODE


class FakeBackup:
    def __init__(self, version):
        self.version = version
        self.name = f"{version}_2026-12-05_0000"
        self.path = None


class FakeUpdater:
    """Statt echtem Zuruckrollen nur merken, dass restore() gerufen wurde."""

    def __init__(self, backups=(), frozen=False):
        self._backups = list(backups)
        self.frozen = frozen
        self.restored = []

    def backups(self):
        return list(self._backups)

    def restore(self, choice, say=lambda *_: None):
        self.restored.append(choice)
        return f"Version {self._backups[0].version} wiederhergestellt."


def _config(tmp_path):
    return types.SimpleNamespace(project_root=tmp_path, update=object())


def _boot(tmp_path):
    return json.loads((tmp_path / "data" / "boot.json").read_text(encoding="utf-8"))


# -- ist_code_bruch ---------------------------------------------------------
@pytest.mark.parametrize("exc,erwartet", [
    (ModuleNotFoundError("No module named 'moviepy'"), True),
    (ImportError("cannot import name x"), True),
    (SyntaxError("invalid syntax"), True),
    (OSError("Adresse schon belegt"), False),
    (ValueError("nope"), False),
])
def test_ist_code_bruch(exc, erwartet):
    assert sh.ist_code_bruch(exc) is erwartet


def test_ist_code_bruch_ueber_ursachenkette():
    try:
        try:
            raise ModuleNotFoundError("moviepy")
        except ModuleNotFoundError as e:
            raise RuntimeError("beim Laden des Filmemacher-Moduls") from e
    except RuntimeError as e:
        assert sh.ist_code_bruch(e) is True


# -- Zaehlerlogik -----------------------------------------------------------
def test_gesunder_start_setzt_zaehler_zurueck(tmp_path):
    w = Startwache(tmp_path, "1.100.0", pid=111)
    w.beginne_versuch()
    assert "versuch" in _boot(tmp_path)
    w.melde_gesund()
    d = _boot(tmp_path)
    assert "versuch" not in d
    assert d["fehlversuche"] == 0 and d["heilungen"] == 0


def test_fehlstart_wird_beim_naechsten_start_gezaehlt(tmp_path):
    Startwache(tmp_path, "1.100.0", pid=111).beginne_versuch()   # Start begonnen ...
    # ... Prozess stirbt hart, ohne melde_gesund. Naechster Start merkt das:
    w2 = Startwache(tmp_path, "1.100.0", pid=222)
    assert w2.vorherigen_ausgang_erfassen() is True
    d = _boot(tmp_path)
    assert d["fehlversuche"] == 1 and "versuch" not in d


def test_gesund_nach_timer_meldet_erfolg(tmp_path):
    class SofortTimer:
        def __init__(self, _sek, fn):
            self.fn, self.daemon = fn, False

        def start(self):
            self.fn()

        def cancel(self):
            pass

    w = Startwache(tmp_path, "1.100.0", pid=111)
    w.beginne_versuch()
    w.gesund_nach(90, timer=lambda sek, fn: SofortTimer(sek, fn))
    assert w._gesund is True
    assert "versuch" not in _boot(tmp_path)


# -- behandle_absturz -------------------------------------------------------
def test_behandle_absturz_heilt_bei_code_bruch(tmp_path, monkeypatch):
    monkeypatch.setenv("KI_NEUSTART", "1")   # _neu_starten -> RESTART_EXIT_CODE ohne echten Prozess
    up = FakeUpdater(backups=[FakeBackup("1.99.0")])
    monkeypatch.setattr(sh, "_updater", lambda config: up)
    meldungen = []
    monkeypatch.setattr(sh, "_melde", lambda app_mode, text: meldungen.append(text))

    w = Startwache(tmp_path, "1.100.0", pid=111)
    w.beginne_versuch()
    code = sh.behandle_absturz(w, _config(tmp_path),
                               ModuleNotFoundError("No module named 'moviepy'"), app_mode=True)
    assert code == RESTART_EXIT_CODE
    assert up.restored == ["1"]
    d = _boot(tmp_path)
    assert d["heilungen"] == 1 and d["fehlversuche"] == 0
    assert meldungen and "1.99.0" in meldungen[0]


def test_behandle_absturz_ohne_sicherung_meldet_klar(tmp_path, monkeypatch):
    up = FakeUpdater(backups=[])
    monkeypatch.setattr(sh, "_updater", lambda config: up)
    meldungen = []
    monkeypatch.setattr(sh, "_melde", lambda app_mode, text: meldungen.append(text))

    exc = ModuleNotFoundError("No module named 'moviepy'")
    exc.name = "moviepy"
    code = sh.behandle_absturz(Startwache(tmp_path, "1.100.0", pid=111), _config(tmp_path), exc, app_mode=False)
    assert code == 1 and up.restored == []
    assert meldungen and "moviepy" in meldungen[0]


def test_einmaliger_nicht_code_fehler_rollt_nicht_zurueck(tmp_path, monkeypatch):
    up = FakeUpdater(backups=[FakeBackup("1.99.0")])
    monkeypatch.setattr(sh, "_updater", lambda config: up)
    monkeypatch.setattr(sh, "_melde", lambda *a: None)

    code = sh.behandle_absturz(Startwache(tmp_path, "1.100.0", pid=111), _config(tmp_path),
                               OSError("Port belegt"), app_mode=False)
    assert code == 1 and up.restored == []


def test_laufzeitfehler_wird_nicht_geheilt(tmp_path, monkeypatch):
    up = FakeUpdater(backups=[FakeBackup("1.99.0")])
    monkeypatch.setattr(sh, "_updater", lambda config: up)

    w = Startwache(tmp_path, "1.100.0", pid=111)
    w.melde_gesund()   # die App war schon oben -> spaeterer Fehler ist ein Laufzeitfehler
    assert sh.behandle_absturz(w, _config(tmp_path), ModuleNotFoundError("x"), app_mode=False) is None
    assert up.restored == []


def test_hoert_nach_max_heilungen_auf(tmp_path, monkeypatch):
    monkeypatch.setenv("KI_NEUSTART", "1")
    up = FakeUpdater(backups=[FakeBackup("1.99.0")])
    monkeypatch.setattr(sh, "_updater", lambda config: up)
    monkeypatch.setattr(sh, "_melde", lambda *a: None)
    cfg = _config(tmp_path)

    for _ in range(sh.MAX_HEILUNGEN):   # jeder Neustart stuerzt wieder ab
        code = sh.behandle_absturz(Startwache(tmp_path, "1.100.0", pid=111), cfg,
                                   ModuleNotFoundError("x"), app_mode=False)
        assert code == RESTART_EXIT_CODE
    # Danach ist Schluss: kein weiteres Zuruckrollen, nur noch eine Meldung.
    code = sh.behandle_absturz(Startwache(tmp_path, "1.100.0", pid=111), cfg,
                               ModuleNotFoundError("x"), app_mode=False)
    assert code == 1
    assert len(up.restored) == sh.MAX_HEILUNGEN


# -- pruefe_und_heile (vor dem Start) --------------------------------------
def test_pruefe_und_heile_nichts_zu_tun_bei_frischem_start(tmp_path, monkeypatch):
    up = FakeUpdater(backups=[FakeBackup("1.99.0")])
    monkeypatch.setattr(sh, "_updater", lambda config: up)
    w = Startwache(tmp_path, "1.100.0", pid=111)
    assert sh.pruefe_und_heile(w, _config(tmp_path), app_mode=False) is None
    assert up.restored == []


def test_pruefe_und_heile_ab_schwelle_hart(tmp_path, monkeypatch):
    monkeypatch.setenv("KI_NEUSTART", "1")
    up = FakeUpdater(backups=[FakeBackup("1.99.0")])
    monkeypatch.setattr(sh, "_updater", lambda config: up)
    monkeypatch.setattr(sh, "_melde", lambda *a: None)
    (tmp_path / "data").mkdir()
    # Mehrere harte Fehlstarts hintereinander (unbekannte Ursache, kein Code-Bruch markiert).
    (tmp_path / "data" / "boot.json").write_text(json.dumps({"fehlversuche": sh.SCHWELLE_HART}), encoding="utf-8")
    w = Startwache(tmp_path, "1.100.0", pid=111)
    assert sh.pruefe_und_heile(w, _config(tmp_path), app_mode=False) == RESTART_EXIT_CODE
    assert up.restored == ["1"]


def test_pruefe_und_heile_ohne_sicherung_laeuft_weiter(tmp_path, monkeypatch):
    up = FakeUpdater(backups=[])   # keine Sicherung -> nichts zum Zuruckrollen
    monkeypatch.setattr(sh, "_updater", lambda config: up)
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "boot.json").write_text(json.dumps({"fehlversuche": sh.SCHWELLE_HART}), encoding="utf-8")
    w = Startwache(tmp_path, "1.100.0", pid=111)
    assert sh.pruefe_und_heile(w, _config(tmp_path), app_mode=False) is None
    assert up.restored == []
