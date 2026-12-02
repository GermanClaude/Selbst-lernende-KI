"""Auftrags-Mappe (Wunsch c): wenn an, legt Nova bei groesseren Auftraegen eine Mappe im Arbeitsordner
an (Aufgabe/Zwischenstand/Ergebnis). Standard AUS. Nur der Prompt-Block wird geprueft."""
from assistant.config import load_config
from assistant.einstellungen import lesen
from assistant.memory import Memory
from assistant.personality import build_system_prompt


def test_standard_ist_an(tmp_path):
    assert load_config(tmp_path).conversation.auftrags_mappe is True   # auf Owner-Wunsch default an


def test_prompt_block_folgt_dem_schalter(tmp_path):
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    try:
        cfg.conversation.auftrags_mappe = False
        assert "AUFTRAGS-MAPPE IST AN" not in build_system_prompt(cfg, mem)
        cfg.conversation.auftrags_mappe = True
        assert "AUFTRAGS-MAPPE IST AN" in build_system_prompt(cfg, mem)
    finally:
        mem.close()


def test_im_einstellungen_panel(tmp_path):
    schluessel = {(e["section"], e["key"]) for e in lesen(load_config(tmp_path))}
    assert ("conversation", "auftrags_mappe") in schluessel
