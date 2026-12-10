"""Kombinierbare Zusatz-Charaktere (assistant/zusatzrollen.py): mehrere Fach-Rollen gleichzeitig, als
zusaetzlicher Prompt-Block neben der Grund-Persoenlichkeit. Alles lokal, kein Netz."""
import json

import pytest

from assistant import zusatzrollen
from assistant.app.controller import AppController
from assistant.config import load_config
from assistant.memory import Memory
from assistant.personality import build_system_prompt
from assistant.tools import build_registry
from assistant.tools.base import ToolContext
from assistant.tools.zusatzrollen_tool import ZusatzCharakterTool


def test_standard_ist_keiner_an(tmp_path):
    assert zusatzrollen.aktive(tmp_path) == []
    assert zusatzrollen.prompt_block(tmp_path) == ""
    assert all(z["aktiv"] is False for z in zusatzrollen.liste(tmp_path))


def test_setzen_ordnet_und_entdoppelt(tmp_path):
    an = zusatzrollen.setzen(tmp_path, ["lehrer", "SICHERHEIT", "lehrer"])
    assert an == ["sicherheit", "lehrer"]          # Reihenfolge wie in ROLLEN, doppelt nur einmal
    assert zusatzrollen.aktive(tmp_path) == ["sicherheit", "lehrer"]


def test_unbekannt_und_zu_viele_aendern_nichts(tmp_path):
    zusatzrollen.setzen(tmp_path, ["berater"])
    with pytest.raises(ValueError):
        zusatzrollen.setzen(tmp_path, ["berater", "zauberer"])
    with pytest.raises(ValueError):
        zusatzrollen.setzen(tmp_path, ["sicherheit", "berater", "lehrer", "geraete", "einkaeufer"])
    assert zusatzrollen.aktive(tmp_path) == ["berater"]


def test_ein_und_ausschalten(tmp_path):
    zusatzrollen.einschalten(tmp_path, "geraete")
    zusatzrollen.einschalten(tmp_path, "geraete")
    assert zusatzrollen.einschalten(tmp_path, "einkaeufer") == ["geraete", "einkaeufer"]
    assert zusatzrollen.ausschalten(tmp_path, "geraete") == ["einkaeufer"]
    with pytest.raises(ValueError):
        zusatzrollen.ausschalten(tmp_path, "gibtsnicht")


def test_kaputte_datei_heisst_keiner(tmp_path):
    p = tmp_path / "data" / "zusatzrollen.json"
    p.parent.mkdir(parents=True)
    p.write_text("{kaputt", encoding="utf-8")
    assert zusatzrollen.aktive(tmp_path) == []
    p.write_text(json.dumps({"aktiv": ["lehrer", 5, "unbekannt"]}), encoding="utf-8")
    assert zusatzrollen.aktive(tmp_path) == ["lehrer"]


def test_prompt_block_nennt_rollen_und_grenze(tmp_path):
    zusatzrollen.setzen(tmp_path, ["sicherheit", "einkaeufer"])
    block = zusatzrollen.prompt_block(tmp_path)
    assert "Sicherheitsbeauftragter" in block and "Einkaeufer" in block
    assert "KEINE zusaetzlichen Rechte" in block
    assert "Lehrer" not in block
    assert "scam_pruefen" in block and "preisvergleich" in block


def test_rollen_verweisen_nur_auf_echte_werkzeuge():
    namen = set(build_registry().names())
    for r in zusatzrollen.ROLLEN:
        for w in r.werkzeuge:
            assert w in namen, (r.key, w)
            assert w in r.text, (r.key, w)       # das Werkzeug steht auch wirklich im Rollen-Text
    assert "zusatz_charakter" in namen


def test_rollen_texte_sind_ascii():
    for r in zusatzrollen.ROLLEN:
        assert (r.key + r.name + r.beschreibung + r.text).isascii(), r.key


def test_system_prompt_enthaelt_block_nur_wenn_an(tmp_path):
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    try:
        assert "ZUSATZ-ROLLEN" not in build_system_prompt(cfg, mem)
        zusatzrollen.setzen(tmp_path, ["lehrer"])
        prompt = build_system_prompt(cfg, mem)
        assert "ZUSATZ-ROLLEN" in prompt and "lernkarten" in prompt
        # Die Grund-Persoenlichkeit bleibt davor stehen (zusaetzlich, nicht ersetzt)
        assert prompt.index("DEINE PERSOENLICHKEIT") < prompt.index("ZUSATZ-ROLLEN")
    finally:
        mem.close()


class _Ctl:
    """Nur das, was profile()/save_profile() brauchen."""

    profile = AppController.profile
    save_profile = AppController.save_profile

    def __init__(self, cfg):
        self.config = cfg

    def _state_changed(self):
        pass


def test_profil_liefert_und_speichert_zusatz(tmp_path):
    ctl = _Ctl(load_config(tmp_path))
    p = ctl.profile()
    assert p["zusatz_max"] == zusatzrollen.MAX_AKTIV
    assert {z["id"] for z in p["zusatz"]} == {r.key for r in zusatzrollen.ROLLEN}
    assert not any(z["active"] for z in p["zusatz"])
    sicher = next(z for z in p["zusatz"] if z["id"] == "sicherheit")
    assert sicher["name"] == "Sicherheitsbeauftragter"
    neu = ctl.save_profile({"zusatz": ["berater", "lehrer"]})
    assert sorted(z["id"] for z in neu["zusatz"] if z["active"]) == ["berater", "lehrer"]
    assert zusatzrollen.aktive(tmp_path) == ["berater", "lehrer"]
    # Ungueltige Auswahl: Fehler, und auch der Name im selben Speichern bleibt unveraendert
    name_vorher = ctl.config.ki.name
    with pytest.raises(ValueError):
        ctl.save_profile({"zusatz": ["hexer"], "name": "Andere"})
    assert ctl.config.ki.name == name_vorher
    assert zusatzrollen.aktive(tmp_path) == ["berater", "lehrer"]


def test_werkzeug_liste_an_aus(tmp_path):
    cfg = load_config(tmp_path)
    ctx = ToolContext(permissions=None, extra={"config": cfg})
    tool = ZusatzCharakterTool()
    assert "sicherheit" in tool.run(ctx, aktion="liste")
    out = tool.run(ctx, aktion="an", rolle="sicherheit")
    assert "Sicherheitsbeauftragter" in out and "naechsten Gespraech" in out
    assert "[AN]" in tool.run(ctx, aktion="liste")
    assert "Unbekannter" in tool.run(ctx, aktion="an", rolle="pirat")
    assert "keiner" in tool.run(ctx, aktion="aus", rolle="sicherheit")
    assert zusatzrollen.aktive(tmp_path) == []


def test_terminal_befehl_plus_minus(tmp_path, capsys):
    from assistant.ui.cli import CLI

    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    cfg.anthropic_api_key = "sk-ant-test-schluessel"
    cli = CLI(cfg)
    try:
        cli._character_command(["+lehrer"])
        assert "Lehrer" in capsys.readouterr().out
        assert zusatzrollen.aktive(tmp_path) == ["lehrer"]
        cli._character_command(["+zauberer"])
        assert "Unbekannter" in capsys.readouterr().out
        cli._character_command([])
        out = capsys.readouterr().out
        assert "Zusatz-Charaktere" in out and "<- an" in out
        cli._character_command(["-lehrer"])
        assert zusatzrollen.aktive(tmp_path) == []
    finally:
        cli.memory.close()
