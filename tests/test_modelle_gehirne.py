"""Jedes Gehirn hat seinen eigenen Einstellungs-Abschnitt (Modell + Denk-Tiefe).

Frueher fielen OpenRouter, Groq, Mammouth, Grok, NVIDIA, IONOS und Strata in modelle._section auf [claude]
zurueck: Die Gehirn-Karten zeigten 'claude-opus-5-5', und eine Modell-Wahl fuer z.B. Groq setzte im
laufenden Programm Claudes Modell auf das Groq-Modell (Claude-Anfragen gingen dann mit falschem Modell raus).
"""
import pytest

from assistant import modelle as M
from assistant.config import load_config

ANDERE = [p for p in M.MODELLE if p not in ("claude", "ollama")]


@pytest.fixture
def cfg(tmp_path):
    (tmp_path / "config").mkdir()
    return load_config(tmp_path)


@pytest.mark.parametrize("gehirn", ANDERE)
def test_anzeige_zeigt_eigenes_modell(cfg, gehirn):
    text = M.kurzbeschreibung(cfg, gehirn)
    assert "claude-opus" not in text.lower()
    section, schluessel = M._section(cfg, gehirn)
    assert section is getattr(cfg, gehirn) and schluessel == "denken"
    assert M.aktuelle_denktiefe(cfg, gehirn) == getattr(cfg, gehirn).denken


@pytest.mark.parametrize("gehirn", [p for p in ANDERE if len(M.MODELLE[p]) > 1])
def test_modellwahl_trifft_nur_dieses_gehirn(cfg, gehirn):
    claude_vorher = (cfg.claude.model, cfg.claude.effort)
    ziel = next(m["id"] for m in M.MODELLE[gehirn] if m["id"] != getattr(cfg, gehirn).model)
    r = M.waehle(cfg, provider=gehirn, model=ziel)
    assert r["ok"] and r["changed"]
    assert getattr(cfg, gehirn).model == ziel                      # gilt sofort, ohne Neustart
    assert (cfg.claude.model, cfg.claude.effort) == claude_vorher  # Claude bleibt unberuehrt
    neu = load_config(cfg.project_root)
    assert getattr(neu, gehirn).model == ziel and neu.claude.model == claude_vorher[0]


@pytest.mark.parametrize("gehirn", [p for p in ANDERE if len(M.DENKTIEFEN.get(p, [])) > 1])
def test_denktiefe_wird_unter_denken_gespeichert(cfg, gehirn):
    stufen = [w for w, _n, _i in M.DENKTIEFEN[gehirn]]
    ziel = next(w for w in stufen if w != getattr(cfg, gehirn).denken)
    effort_vorher = cfg.claude.effort
    r = M.waehle(cfg, provider=gehirn, denken=ziel)
    assert r["ok"] and getattr(cfg, gehirn).denken == ziel and cfg.claude.effort == effort_vorher
    text = (cfg.project_root / "config" / "settings.toml").read_text(encoding="utf-8")
    assert "effort" not in text.split(f"[{gehirn}]", 1)[-1].split("[", 1)[0]   # kein fremder Schluessel
    assert getattr(load_config(cfg.project_root), gehirn).denken == ziel


def test_claude_wie_bisher(cfg):
    section, schluessel = M._section(cfg, "claude")
    assert section is cfg.claude and schluessel == "effort"
    assert M._section(cfg, "gibtsnicht")[0] is cfg.claude
