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


# Private Woerter (Namen), die nie im oeffentlichen Prompt stehen duerfen - nur als Pruefsumme, damit sie hier
# nicht selbst im Klartext stehen.
_PRIVAT_SHA256 = {"16005a9acdf5cdc1f778c430c3e095442a27124caa7e8cdaa09fa82a1f449609",
                  "715ee009578a927f97fe44f9bba5e20b2f1e2f9dc19a7801f917d1b2c11b8813"}


def _private_woerter(text: str) -> set[str]:
    import hashlib
    import re

    return {w for w in re.findall(r"[a-z\u00e4\u00f6\u00fc\u00df]+", text.lower())
            if hashlib.sha256(w.encode("utf-8")).hexdigest() in _PRIVAT_SHA256}


def test_kein_personenbezug(tmp_path):
    # Der oeffentliche Block enthaelt nichts Persoenliches (bleibt unpersoenlich/allgemein).
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    try:
        p = build_system_prompt(cfg, mem).lower()
        assert not _private_woerter(p)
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
        assert not _private_woerter(p)
    finally:
        mem.close()
