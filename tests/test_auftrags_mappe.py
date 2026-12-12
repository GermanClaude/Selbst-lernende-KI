"""Auftrags-Mappe (Wunsch c): wenn an, legt Nova bei groesseren Auftraegen eine Mappe im Arbeitsordner
an (Aufgabe/Zwischenstand/Ergebnis). Standard AUS. Nur der Prompt-Block wird geprueft."""
from assistant.config import load_config
from assistant.einstellungen import lesen
from assistant.memory import Memory
from assistant.personality import build_system_prompt


def test_standard_ist_an(tmp_path):
    assert load_config(tmp_path).conversation.auftrags_mappe is True   # auf Owner-Wunsch default an


def test_nicht_mehr_im_prompt_sondern_als_hinweis(tmp_path):
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    try:
        # Seit 12.12.2026 nie mehr fest im System-Prompt - nur noch als Hinweis bei grossen
        # Aufgaben (assistant/sorgfalt.py, tests/test_sorgfalt_gross.py).
        from assistant.sorgfalt import hinweis_text
        cfg.conversation.auftrags_mappe = True
        assert "AUFTRAGS-MAPPE IST AN" not in build_system_prompt(cfg, mem)
        assert hinweis_text(cfg)
    finally:
        mem.close()


def test_im_einstellungen_panel(tmp_path):
    schluessel = {(e["section"], e["key"]) for e in lesen(load_config(tmp_path))}
    assert ("conversation", "auftrags_mappe") in schluessel
