"""Widerspruchs-Waechter (Wunsch h): wenn an, meldet Nova Widersprueche zwischen einer neuen Aussage
und dem gespeicherten Wissen. Standard AUS. Nur der Prompt-Block wird geprueft."""
from assistant.config import load_config
from assistant.einstellungen import lesen
from assistant.memory import Memory
from assistant.personality import build_system_prompt


def test_standard_ist_aus(tmp_path):
    assert load_config(tmp_path).conversation.widerspruch_melden is False


def test_prompt_block_nur_wenn_an(tmp_path):
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    try:
        assert "WIDERSPRUCHS-WAECHTER IST AN" not in build_system_prompt(cfg, mem)
        cfg.conversation.widerspruch_melden = True
        assert "WIDERSPRUCHS-WAECHTER IST AN" in build_system_prompt(cfg, mem)
    finally:
        mem.close()


def test_im_einstellungen_panel(tmp_path):
    schluessel = {(e["section"], e["key"]) for e in lesen(load_config(tmp_path))}
    assert ("conversation", "widerspruch_melden") in schluessel
