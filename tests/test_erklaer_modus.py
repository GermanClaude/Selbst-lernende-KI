"""Erklaer-Modus (Wunsch e, Lizenz-Zusatz): wenn an, erklaert Nova jeden Schritt zusaetzlich in
einfachen Worten. Standard ist AUS (= bisheriges Verhalten). Nur der Prompt-Block wird geprueft."""
from assistant.config import load_config
from assistant.einstellungen import lesen
from assistant.memory import Memory
from assistant.personality import build_system_prompt


def test_standard_ist_aus(tmp_path):
    assert load_config(tmp_path).conversation.erklaer_modus is False


def test_prompt_block_nur_wenn_an(tmp_path):
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    try:
        assert "ERKLAER-MODUS IST AN" not in build_system_prompt(cfg, mem)
        cfg.conversation.erklaer_modus = True
        assert "ERKLAER-MODUS IST AN" in build_system_prompt(cfg, mem)
    finally:
        mem.close()


def test_im_einstellungen_panel(tmp_path):
    # Die Schalter tauchen im kuratierten Einstellungen-Panel auf, damit man sie per Klick umstellen kann.
    cfg = load_config(tmp_path)
    schluessel = {(e["section"], e["key"]) for e in lesen(cfg)}
    assert ("conversation", "erklaer_modus") in schluessel
    assert ("conversation", "still_modus") in schluessel


# -- Stillarbeits-Modus (Wunsch d) ------------------------------------------------
def test_still_standard_ist_aus(tmp_path):
    assert load_config(tmp_path).conversation.still_modus is False


def test_still_prompt_block_nur_wenn_an(tmp_path):
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    try:
        assert "STILLARBEITS-MODUS IST AN" not in build_system_prompt(cfg, mem)
        cfg.conversation.still_modus = True
        assert "STILLARBEITS-MODUS IST AN" in build_system_prompt(cfg, mem)
    finally:
        mem.close()
