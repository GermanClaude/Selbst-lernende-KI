"""Proben-Modus: Szenario starten/beenden, Rolle im System-Prompt, Angebot wenn inaktiv."""
import pytest

from assistant import proben
from assistant.config import load_config
from assistant.memory import Memory
from assistant.personality import build_system_prompt


def test_starten_aktiv_beenden(tmp_path):
    assert proben.aktiv(tmp_path) is None
    fall = proben.starten(tmp_path, "bewerbung")
    assert fall["key"] == "bewerbung" and fall["titel"] == "Vorstellungsgespraech"
    assert proben.aktiv(tmp_path)["key"] == "bewerbung"
    assert proben.beenden(tmp_path) is True
    assert proben.aktiv(tmp_path) is None
    assert proben.beenden(tmp_path) is False   # lief keine mehr


def test_unbekanntes_szenario(tmp_path):
    with pytest.raises(KeyError):
        proben.starten(tmp_path, "gibtsnicht")


def test_liste_deckt_mehrere_zielgruppen(tmp_path):
    keys = {k for k, _, _ in proben.liste()}
    assert {"bewerbung", "gehalt", "konflikt", "arzt", "rede"} <= keys


def test_prompt_block_aktiv_und_inaktiv(tmp_path):
    offen = proben.prompt_block(tmp_path)
    assert "PROBEN-MODUS" in offen and "/proben" in offen and "LAEUFT" not in offen
    proben.starten(tmp_path, "gehalt")
    aktiv = proben.prompt_block(tmp_path)
    assert "LAEUFT" in aktiv and "Gehaltsverhandlung" in aktiv
    assert "TRANSPARENTE" in aktiv   # keine Taeuschung - Leitplanken


def test_rolle_landet_im_systemprompt(tmp_path):
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    assert "PROBEN-MODUS LAEUFT" not in build_system_prompt(cfg, mem)
    proben.starten(tmp_path, "arzt")
    prompt = build_system_prompt(cfg, mem)
    assert "PROBEN-MODUS LAEUFT" in prompt and "Arztgespraech" in prompt
    mem.close()
