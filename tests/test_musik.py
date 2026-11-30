"""Musik-Werkzeug: an/aus, Songwriting-Anleitung im Prompt wenn aktiv, Angebot wenn inaktiv."""
from assistant import musik
from assistant.config import load_config
from assistant.memory import Memory
from assistant.personality import build_system_prompt


def test_an_aus_roundtrip(tmp_path):
    assert musik.aktiv(tmp_path) is False
    musik.setzen(tmp_path, True)
    assert musik.aktiv(tmp_path) is True
    musik.setzen(tmp_path, False)
    assert musik.aktiv(tmp_path) is False


def test_prompt_block_inaktiv_ist_angebot(tmp_path):
    block = musik.prompt_block(tmp_path)
    assert "MUSIK-WERKZEUG" in block and "/musik" in block and "AKTIV" not in block


def test_prompt_block_aktiv_erklaert_songwriting(tmp_path):
    musik.setzen(tmp_path, True)
    block = musik.prompt_block(tmp_path)
    assert "MUSIK-MODUS AKTIV" in block
    assert "Refrain" in block and "Akkordfolge" in block
    assert "musik_komponieren" in block and "MIDI" in block   # kann jetzt echte abspielbare Stuecke erzeugen


def test_modus_landet_im_systemprompt(tmp_path):
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    assert "MUSIK-MODUS AKTIV" not in build_system_prompt(cfg, mem)
    musik.setzen(tmp_path, True)
    assert "MUSIK-MODUS AKTIV" in build_system_prompt(cfg, mem)
    mem.close()
