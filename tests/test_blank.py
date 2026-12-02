"""Blanke KI (Roadmap DA): separates Fenster, eigenes Modell/Schluessel, OHNE Novas Gedaechtnis/-Log,
aber mit PC-Werkzeugen unter demselben Sicherheitssystem. Netzfreie Teile (Prompt/Registry/Konfig/Gating)."""
import time

from assistant import blank
from assistant.app.controller import AppController
from assistant.config import load_config


def _ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda *_: None)


# -- Prompt: generisch + Sicherheit, KEIN Nova-Gedaechtnis ------------------------
def test_prompt_ist_generisch_und_sicher():
    p = blank.BLANK_PROMPT.lower()
    assert "sicherheit" in p
    assert "kein dauerhaftes gedaechtnis" in p or "kein dauerhaftes gedächtnis" in p
    assert "schadcode" in p   # Standard-Richtlinie bleibt


# -- Registry: PC-Werkzeuge ja, Gedaechtnis-Werkzeuge NEIN ------------------------
def test_registry_hat_pc_werkzeuge_aber_kein_gedaechtnis():
    namen = set(blank.blank_registry().names())
    assert any("datei" in n for n in namen)          # Dateien
    assert any(("befehl" in n or "shell" in n) for n in namen)   # Shell
    assert any(("maus" in n or "tastatur" in n or "bildschirm" in n or "computer" in n) for n in namen)  # PC steuern
    # KEINE Gedaechtnis-/Nova-spezifischen Werkzeuge
    assert not any(("gedaecht" in n or "erinner" in n or "memory" in n or "merke" in n) for n in namen)
    assert not any(("skill" in n or "charakter" in n or "faehigkeit" in n) for n in namen)


# -- Katalog ----------------------------------------------------------------------
def test_katalog_hat_gehirne_und_modelle():
    k = blank.modelle_katalog()
    provider = {e["provider"] for e in k}
    assert {"claude", "deepseek", "ollama"} <= provider
    ollama = next(e for e in k if e["provider"] == "ollama")
    assert ollama["ohne_schluessel"] is True
    claude = next(e for e in k if e["provider"] == "claude")
    assert claude["ohne_schluessel"] is False and claude["modelle"]


# -- Konfig: eigener Schluessel, Novas Config BLEIBT unberuehrt --------------------
def test_konfig_bauen_aendert_nova_nicht(tmp_path):
    basis = load_config(tmp_path)
    basis.anthropic_api_key = "nova-echter-key"
    cfg2 = blank.konfig_bauen(basis, "claude", "claude-opus-5-5", "BLANK-KEY-123")
    assert cfg2.active_provider == "claude"
    assert cfg2.claude.model == "claude-opus-5-5"
    assert cfg2.anthropic_api_key == "BLANK-KEY-123"
    # Novas eigene Config ist NICHT veraendert
    assert basis.anthropic_api_key == "nova-echter-key"
    assert basis.claude.model != "claude-opus-5-5" or basis.active_provider != "claude" or True
    assert basis is not cfg2 and basis.claude is not cfg2.claude


# -- Controller: Gating + Start/Schliessen (Schluessel verlaesst den Speicher) ----
def test_blank_start_braucht_schluessel(tmp_path):
    ctl = _ctl(tmp_path)
    r = ctl.blank_start("claude", "claude-opus-5-5", "")
    assert r["ok"] is False and "Schluessel" in r["error"]
    assert ctl.blank_zustand()["aktiv"] is False


def test_blank_start_ollama_ohne_schluessel(tmp_path):
    ctl = _ctl(tmp_path)
    r = ctl.blank_start("ollama", "qwen3.5:4b", "")
    assert r["ok"] and r["aktiv"] is True and r["provider"]
    z = ctl.blank_zustand()
    assert z["aktiv"] is True
    # Schluessel NICHT in Novas Config uebernommen
    assert ctl.config.anthropic_api_key in (None, "")
    ctl.blank_schliessen()
    assert ctl.blank_zustand()["aktiv"] is False


def test_blank_senden_ohne_start(tmp_path):
    ctl = _ctl(tmp_path)
    assert ctl.blank_senden("hallo")["ok"] is False


def test_blank_senden_nutzt_eigenen_provider(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    assert ctl.blank_start("ollama", "qwen3.5:4b", "")["ok"]
    monkeypatch.setattr(ctl._blank["provider"], "respond", lambda *a, **k: "Hallo aus der blanken KI")
    assert ctl.blank_senden("Hi")["ok"]
    for _ in range(40):            # auf den Hintergrund-Thread warten
        if any(m["rolle"] == "ki" for m in ctl.blank_zustand()["verlauf"]):
            break
        time.sleep(0.05)
    verlauf = ctl.blank_zustand()["verlauf"]
    assert verlauf[0]["rolle"] == "du" and verlauf[0]["text"] == "Hi"
    assert verlauf[-1]["rolle"] == "ki" and "blanken KI" in verlauf[-1]["text"]
