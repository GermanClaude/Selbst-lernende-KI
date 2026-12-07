"""Tests fuer das Werkzeug 'live_fenster' (assistant/tools/livefenster_tool.py).

Es oeffnet/schliesst das vorhandene Live-Coding-Fenster (assistant/live_coding.py) auf Zuruf. Tests
oeffnen kein echtes Fenster - live_coding.starten/aktiv werden ersetzt.
"""
from __future__ import annotations

import types

from assistant.tools.base import ToolContext
from assistant.tools.livefenster_tool import LiveFensterTool


def _ctx(root):
    return ToolContext(permissions=None, extra={"config": types.SimpleNamespace(project_root=root)})


def test_status_wenn_zu(tmp_path, monkeypatch):
    monkeypatch.setattr("assistant.live_coding.aktiv", lambda: False)
    out = LiveFensterTool().run(_ctx(tmp_path), aktion="status")
    assert "Kein Live-Fenster" in out


def test_status_wenn_offen(tmp_path, monkeypatch):
    monkeypatch.setattr("assistant.live_coding.aktiv", lambda: True)
    out = LiveFensterTool().run(_ctx(tmp_path), aktion="status")
    assert "offen" in out


def test_aus_schliesst(tmp_path, monkeypatch):
    gestoppt = {"n": 0}
    monkeypatch.setattr("assistant.live_coding.stoppen", lambda: gestoppt.update(n=gestoppt["n"] + 1))
    out = LiveFensterTool().run(_ctx(tmp_path), aktion="aus")
    assert "geschlossen" in out and gestoppt["n"] == 1


def test_an_ohne_premium_weist_hin(tmp_path, monkeypatch):
    monkeypatch.setattr("assistant.premium.stufe", lambda root, *a, **k: None)
    out = LiveFensterTool().run(_ctx(tmp_path), aktion="an")
    assert "Premium" in out


def test_an_mit_premium_oeffnet(tmp_path, monkeypatch):
    monkeypatch.setattr("assistant.premium.stufe", lambda root, *a, **k: "premium")
    monkeypatch.setattr("assistant.premium.features", lambda root: None)
    monkeypatch.setattr("assistant.live_coding.starten", lambda titel="x": True)
    out = LiveFensterTool().run(_ctx(tmp_path), aktion="an")
    assert "geoeffnet" in out


def test_an_ohne_anzeige_meldet_ehrlich(tmp_path, monkeypatch):
    monkeypatch.setattr("assistant.premium.stufe", lambda root, *a, **k: "premium")
    monkeypatch.setattr("assistant.premium.features", lambda root: ["live_coding"])
    monkeypatch.setattr("assistant.live_coding.starten", lambda titel="x": False)
    out = LiveFensterTool().run(_ctx(tmp_path), aktion="an")
    assert "kein Fenster" in out
