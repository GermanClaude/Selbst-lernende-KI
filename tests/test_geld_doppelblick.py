"""Geld-Doppelblick (Wunsch i): wenn an, rechnet Nova Geldbetraege/Rechnungen zweimal gegen und weist
auf Abweichungen hin. Standard AUS. Nur der Prompt-Block wird geprueft (ersetzt keine Zahlungs-Rueckfrage)."""
from assistant.config import load_config
from assistant.einstellungen import lesen
from assistant.memory import Memory
from assistant.personality import build_system_prompt


def test_standard_ist_an(tmp_path):
    assert load_config(tmp_path).conversation.geld_doppelblick is True   # auf Owner-Wunsch default an


def test_prompt_block_folgt_dem_schalter(tmp_path):
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    try:
        cfg.conversation.geld_doppelblick = False
        assert "GELD-DOPPELBLICK IST AN" not in build_system_prompt(cfg, mem)
        cfg.conversation.geld_doppelblick = True
        p = build_system_prompt(cfg, mem)
        assert "GELD-DOPPELBLICK IST AN" in p
        assert "ersetzt keine Rueckfrage" in p   # Zahlungs-Rueckfrage bleibt
    finally:
        mem.close()


def test_im_einstellungen_panel(tmp_path):
    schluessel = {(e["section"], e["key"]) for e in lesen(load_config(tmp_path))}
    assert ("conversation", "geld_doppelblick") in schluessel
