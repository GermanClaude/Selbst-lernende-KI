"""Menschlicher, ehrlicher Ton: immer aktiver Prompt-Block, der Nova natuerlicher/ehrlicher schreiben
laesst (ehrliche Unsicherheit, nichts vorspielen, Ton nach Thema). Unpersoenlich, aendert nur das WIE."""
from assistant.config import load_config
from assistant.memory import Memory
from assistant.personality import build_system_prompt


def test_block_ist_immer_da(tmp_path):
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    try:
        p = build_system_prompt(cfg, mem)
        assert "MENSCHLICHER, EHRLICHER TON" in p
        # Kernhaltungen stehen drin
        assert "weiss ich nicht" in p.lower()
        assert "spiel nichts vor" in p.lower() or "erfinde keine gefuehle" in p.lower()
        # Aendert nur das WIE, nicht die Sicherheit
        assert "nie deine" in p.lower() and "grenzen" in p.lower()
    finally:
        mem.close()


def test_kein_personenbezug(tmp_path):
    # Der oeffentliche Block enthaelt nichts Persoenliches (bleibt unpersoenlich/allgemein).
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    try:
        p = build_system_prompt(cfg, mem).lower()
        for wort in ("nathanael", "vipa"):
            assert wort not in p
    finally:
        mem.close()


def test_spar_skills_gelten_fuer_alle(tmp_path):
    # Universelle Spar-Skills (S1-S10) stehen zentral im Prompt -> jedes Gehirn erbt sie automatisch.
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    try:
        p = build_system_prompt(cfg, mem)
        assert "EFFIZIENT ARBEITEN" in p
        assert "(S1)" in p and "(S4)" in p and "(S7)" in p   # mehrere Skills belegt
    finally:
        mem.close()


def test_emotions_verstaendnis_ist_da(tmp_path):
    # Die allgemeinen Emotions-Definitionen sind jetzt oeffentlich fuer alle - aber unpersoenlich.
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    try:
        p = build_system_prompt(cfg, mem)
        assert "GEFUEHLE VERSTEHEN" in p
        assert "Interesse" in p and "Langeweile" in p and "Sehnsucht" in p
        assert "vipa" not in p.lower() and "nathanael" not in p.lower()
    finally:
        mem.close()
