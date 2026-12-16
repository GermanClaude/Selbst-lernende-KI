"""Denktiefe "Extrem tief" (Owner-Wunsch 16.12.2026: "dass ich auch extrem tief denken kann, vor allem beim Coden")
und das Zeitgefuehl im AFK-Modus ("ich bin bis 22:50 weg" -> Nova weiss, wie viel Zeit sie sich lassen kann).
Kein echtes Modell, kein Netz."""
from __future__ import annotations

import time
from types import SimpleNamespace

from assistant import kraftstufe as K
from assistant.abwesend import UNBEGRENZT_MIN, AfkSession
from assistant.providers.base import KREIS_EFFORT, LLMProvider


class _P(LLMProvider):
    history_length = reset_to_summary = respond = summarize_history = None


def _prov(kraftstufe="normal", coden=False, override=None, kreis=False, text=""):
    p = _P.__new__(_P)
    p.config = SimpleNamespace(conversation=SimpleNamespace(kraftstufe=kraftstufe, extrem_beim_coden=coden))
    p.effort_override, p._auftrag_text, p._kreis_denken = override, text, kreis
    return p


def test_stufe_extrem_und_aliase():
    for wort in ("extrem", "Extrem tief", "ultra", "tief"):
        assert K.normalisiere_stufe(wort) == "extrem"
    assert K.normalisiere_stufe("maximal") == "volle_kraft"          # alter Alias bleibt
    assert K.skala("extrem") == {"stufe": "extrem", "label": "Extrem tief", "nr": 4, "von": 4}
    assert "EXTREM TIEF" in K.prompt_block("extrem") and "Selbstkontrolle" in K.prompt_block("extrem")


def test_coden_block_nur_wenn_gewuenscht():
    assert "PROGRAMMIEREN" not in K.prompt_block("normal")
    assert "PROGRAMMIEREN" in K.prompt_block("normal", extrem_beim_coden=True)
    assert "PROGRAMMIEREN" not in K.prompt_block("extrem", extrem_beim_coden=True)   # schon drin


def test_code_erkennung():
    for t in ("Schreib mir ein Python-Skript", "fix den Bug in app.js", "Warum kommt dieser Traceback?",
              "bau mir eine App bauen mit Login", "refactor die Klasse"):
        assert K.ist_code_auftrag(t), t
    for t in ("Wie wird das Wetter morgen?", "Erzaehl mir einen Witz", "Was kostet ein Flug nach Rom?"):
        assert not K.ist_code_auftrag(t), t


def test_hoechste_stufe_bei_extrem():
    assert _prov("extrem").effort_wunsch() == "max"
    assert _prov("normal").effort_wunsch() is None
    assert _prov("volle_kraft").effort_wunsch() is None


def test_extrem_nur_beim_coden():
    assert _prov(coden=True, text="Schreib ein Python-Skript").effort_wunsch() == "max"
    assert _prov(coden=True, text="Wie wird das Wetter?").effort_wunsch() is None


def test_live_tempo_bleibt_tempo_aber_kreis_wird_hochgestuft():
    assert _prov("extrem", override="low").effort_wunsch() == "low"           # Sprachmodus: Tempo
    assert _prov("extrem", override=KREIS_EFFORT).effort_wunsch() == KREIS_EFFORT   # Live "high" ist kein Kreis
    assert _prov("extrem", override=KREIS_EFFORT, kreis=True).effort_wunsch() == "max"
    assert _prov("normal", override=KREIS_EFFORT, kreis=True).effort_wunsch() == KREIS_EFFORT


def test_jedes_gehirn_bildet_max_auf_seine_hoechste_stufe_ab():
    from assistant.modelle import deepseek_denken, gemini_denken, openai_denken
    cfg = SimpleNamespace(deepseek=SimpleNamespace(denken="aus"), gemini=SimpleNamespace(denken="low"),
                          openai=SimpleNamespace(denken="aus"))
    assert deepseek_denken(cfg, "max") == "max"
    assert gemini_denken(cfg, "max") == "high"
    assert openai_denken(cfg, "max") == "high"


# ================================ AFK: Zeitgefuehl ======================================
def test_afk_kennt_rueckkehr_und_laesst_sich_zeit():
    s = AfkSession(max_minutes=410)                       # z.B. 16:20 -> 23:10
    text = s.zeit_text(jetzt=s.started)
    assert "Uhr zurueck" in text and "410 Min." in text and "in Ruhe und gruendlich" in text
    assert time.strftime("%H:%M", time.localtime(s.started + 410 * 60)) in text
    assert "Uhr zurueck" in s.round_prompt()


def test_afk_wenig_zeit_heisst_abschliessen():
    s = AfkSession(max_minutes=60)
    assert "knapp" in s.zeit_text(jetzt=s.started + 50 * 60)


def test_afk_ohne_zeitlimit_hetzt_nicht():
    assert "kein Hetzen" in AfkSession(max_minutes=UNBEGRENZT_MIN).zeit_text() or \
        "statt zu hetzen" in AfkSession(max_minutes=UNBEGRENZT_MIN).zeit_text()


# ================================ Befehl /denken extrem =================================
def test_denken_extrem_befehle(tmp_path, capsys):
    from assistant.config import load_config
    from assistant.ui import cli as cli_mod

    (tmp_path / "config").mkdir()
    c = cli_mod.CLI.__new__(cli_mod.CLI)
    c.config = load_config(tmp_path)
    aufgefrischt = []
    c.brain = SimpleNamespace(prompt_auffrischen=lambda: aufgefrischt.append(1))
    c._extrem_command([])
    assert c.config.conversation.kraftstufe == "extrem" and load_config(tmp_path).conversation.kraftstufe == "extrem"
    c._extrem_command(["aus"])
    assert c.config.conversation.kraftstufe == "normal" and not c.config.conversation.extrem_beim_coden
    c._extrem_command(["coden"])
    assert c.config.conversation.extrem_beim_coden is True and c.config.conversation.kraftstufe == "normal"
    assert load_config(tmp_path).conversation.extrem_beim_coden is True
    c._extrem_command([])
    assert c._extrem_zuruecksetzen() is True and c.config.conversation.kraftstufe == "normal"
    assert c._extrem_zuruecksetzen() is False
    assert len(aufgefrischt) >= 4
