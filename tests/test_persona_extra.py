"""Lokale Persona-Erweiterung: optionale Datei config/persona-extra.md (per .gitignore ausgeschlossen)
wird an die Persona angehaengt, falls vorhanden. Nur auf dem eigenen PC - nie gebuendelt, nie im Repo.
So kann EINE Installation einen eigenen Stil/Zusatz haben, ohne dass andere ihn bekommen."""
from pathlib import Path

from assistant.config import load_config
from assistant.memory import Memory
from assistant.personality import build_system_prompt

MARKER = "PERSONA-EXTRA-MARKER-7Q"


def test_ohne_datei_bleibt_leer(tmp_path):
    cfg = load_config(tmp_path)
    assert cfg.persona_extra_text == ""
    mem = Memory(tmp_path / "m.sqlite3")
    try:
        assert MARKER not in build_system_prompt(cfg, mem)
    finally:
        mem.close()


def test_lokale_datei_wird_angehaengt(tmp_path):
    cdir = tmp_path / "config"
    cdir.mkdir(parents=True, exist_ok=True)
    (cdir / "persona-extra.md").write_text(MARKER + ": eigener Stil, nur dieser PC.", encoding="utf-8")
    cfg = load_config(tmp_path)
    assert MARKER in cfg.persona_extra_text
    mem = Memory(tmp_path / "m.sqlite3")
    try:
        assert MARKER in build_system_prompt(cfg, mem)   # landet in der Persona des Prompts
    finally:
        mem.close()


def test_ist_in_gitignore():
    gi = (Path(__file__).resolve().parent.parent / ".gitignore").read_text(encoding="utf-8")
    assert "config/persona-extra.md" in gi   # darf nie ins (oeffentliche) Repo
