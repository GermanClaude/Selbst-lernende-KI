"""KI-Rat: an/aus, Anleitung im System-Prompt wenn aktiv, Angebot wenn inaktiv."""
from assistant import kirat
from assistant.config import load_config
from assistant.memory import Memory
from assistant.personality import build_system_prompt


def test_an_aus_roundtrip(tmp_path):
    assert kirat.aktiv(tmp_path) is False
    kirat.setzen(tmp_path, True)
    assert kirat.aktiv(tmp_path) is True
    kirat.setzen(tmp_path, False)
    assert kirat.aktiv(tmp_path) is False


def test_raete_haben_mehrere_perspektiven():
    namen = [n for n, _ in kirat.RAETE]
    assert len(namen) >= 4 and "Die Kritikerin" in namen and "Das Herz" in namen


def test_prompt_block_inaktiv_ist_angebot(tmp_path):
    block = kirat.prompt_block(tmp_path)
    assert "KI-RAT" in block and "/rat" in block and "AKTIV" not in block


def test_prompt_block_aktiv_erklaert_den_ablauf(tmp_path):
    kirat.setzen(tmp_path, True)
    block = kirat.prompt_block(tmp_path)
    assert "KI-RAT AKTIV" in block
    assert "keine echten Personen" in block        # transparent, Leitplanken-konform
    assert "Die Pragmatikerin" in block and "Das Herz" in block


def test_rat_landet_im_systemprompt(tmp_path):
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    assert "KI-RAT AKTIV" not in build_system_prompt(cfg, mem)
    kirat.setzen(tmp_path, True)
    assert "KI-RAT AKTIV" in build_system_prompt(cfg, mem)
    mem.close()
