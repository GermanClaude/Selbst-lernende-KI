"""Listen-Kappung in apps.py (Auftrag 9, Schritt 2): lange Prozess-/Fensterlisten kuerzen."""
import importlib


def test_liste_kappen():
    apps = importlib.import_module("assistant.tools.apps")
    zeilen = [f"- z{i}" for i in range(50)]
    out = apps._liste_kappen(zeilen, 30, "Programme")
    assert len(out) == 31                           # 30 + ein Hinweis
    assert "20 weitere Programme" in out[-1]
    # Kurze Liste bleibt unveraendert.
    assert apps._liste_kappen(zeilen[:5], 30, "Programme") == zeilen[:5]
