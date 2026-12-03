"""Tests fuer die KI-Dienste-Registry (ki_dienste.py) - zusaetzliche KI-Apps/Web-Dienste."""
from __future__ import annotations

import pytest

from assistant import ki_dienste


def test_hinzufuegen_liste_finde_entfernen(tmp_path):
    ki_dienste.hinzufuegen(tmp_path, "web", "Poe", "https://poe.com")
    ki_dienste.hinzufuegen(tmp_path, "app", "LM Studio", r"C:\x\lmstudio.exe")
    liste = ki_dienste.liste(tmp_path)
    assert {e["name"] for e in liste} == {"Poe", "LM Studio"}
    assert ki_dienste.finde(tmp_path, "poe")["ziel"] == "https://poe.com"   # case-insensitiv
    ki_dienste.entfernen(tmp_path, "Poe")
    assert {e["name"] for e in ki_dienste.liste(tmp_path)} == {"LM Studio"}


def test_hinzufuegen_ersetzt_gleichen_namen(tmp_path):
    ki_dienste.hinzufuegen(tmp_path, "web", "X", "https://a")
    ki_dienste.hinzufuegen(tmp_path, "web", "x", "https://b")   # gleicher Name (case-insensitiv)
    liste = ki_dienste.liste(tmp_path)
    assert len(liste) == 1 and liste[0]["ziel"] == "https://b"


def test_hinzufuegen_prueft_art_und_pflichtfelder(tmp_path):
    with pytest.raises(ValueError):
        ki_dienste.hinzufuegen(tmp_path, "quatsch", "X", "y")
    with pytest.raises(ValueError):
        ki_dienste.hinzufuegen(tmp_path, "web", "", "y")
    with pytest.raises(ValueError):
        ki_dienste.hinzufuegen(tmp_path, "app", "X", "")


def test_liste_leer_ohne_datei(tmp_path):
    assert ki_dienste.liste(tmp_path) == []


def test_coder_charakter_und_ki_dienste_tool_registriert():
    from assistant import profil
    from assistant.tools import build_registry

    c = profil.character("coder")
    assert c is not None
    assert "ki_team" in c.text.lower() or "team" in c.text.lower()
    namen = set(build_registry(include_computer=False, include_agents=False).names())
    assert "ki_dienste" in namen
