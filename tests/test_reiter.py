"""Eigene Reiter oben: anlegen (Mensch und Nova), pruefen, entfernen, aendern - und das Werkzeug 'reiter'."""
from __future__ import annotations

from assistant import reiter
from assistant.tools.base import ToolContext
from assistant.tools.reiter_tool import ReiterTool


def test_anlegen_pruefen_entfernen(tmp_path):
    r = reiter.anlegen(tmp_path, "  KI-Rat <b>", "bot", "modus:kirat")
    assert r["name"] == "KI-Rat b" and r["symbol"] == "bot" and r["ziel"] == "modus:kirat" and r["von"] == "mensch"
    chat = reiter.anlegen(tmp_path, "Recherche", "unbekannt", "chat")
    assert chat["symbol"] == "chat"                                   # unbekanntes Symbol -> passendes Standard
    assert [x["id"] for x in reiter.laden(tmp_path)] == [r["id"], chat["id"]]
    for falsch in (("", "bot", "chat"), ("X", "bot", "modus:gibtsnicht"), ("Doppelt", "bot", "kirat")):
        try:
            reiter.anlegen(tmp_path, *falsch)
            raise AssertionError(falsch)
        except reiter.ReiterFehler:
            pass
    assert reiter.aendern(tmp_path, chat["id"], name="Suche", symbol="search")["symbol"] == "search"
    assert reiter.entfernen(tmp_path, r["id"]) and not reiter.entfernen(tmp_path, r["id"])
    assert [x["name"] for x in reiter.laden(tmp_path)] == ["Suche"]


def test_hoechstzahl_und_aktion(tmp_path):
    for i in range(reiter.MAX_REITER):
        reiter.anlegen(tmp_path, f"Chat {i}")
    r = reiter.aktion(tmp_path, {"aktion": "anlegen", "name": "zu viel"})
    assert not r["ok"] and "Mehr als" in r["error"] and len(r["reiter"]) == reiter.MAX_REITER
    assert reiter.aktion(tmp_path, {"aktion": "quatsch"})["ok"] is False


def test_werkzeug_nova_legt_reiter_mit_symbol_an(tmp_path):
    gemeldet = []
    ctx = ToolContext(permissions=None, extra={"app_root": str(tmp_path), "on_reiter": lambda: gemeldet.append(1)})
    w = ReiterTool()
    text = w.run(ctx, "anlegen", name="KI-Rat", symbol="bot", ziel="modus:kirat")
    assert "angelegt" in text and gemeldet == [1]
    assert reiter.laden(tmp_path)[0]["von"] == "nova"
    assert "KI-Rat" in w.run(ctx, "liste")
    assert "Unbekannte Anwendung" in w.run(ctx, "anlegen", name="X", ziel="modus:quatsch")
    rid = reiter.laden(tmp_path)[0]["id"]
    assert w.run(ctx, "entfernen", id=rid) == "Reiter entfernt." and gemeldet == [1, 1]


def test_anwendungen_passen_zur_oberflaeche():
    import re
    from pathlib import Path

    js = (Path(__file__).resolve().parents[1] / "assistant" / "app" / "static" / "app.js").read_text(encoding="utf-8")
    modi = set(re.findall(r"^      ([a-z]+): \{ icon: '", js, re.M))
    # beide Richtungen: das Menue "Anwendung als Reiter anheften" bietet ALLE MODI an - fehlte eine hier, kam
    # "Unbekannte Anwendung" (so war es bei Nova-Telefon, gefunden im Funktions-Rundgang 26.12.2026)
    assert set(reiter.ANWENDUNGEN) == modi
    icons = set(re.findall(r"^    ([a-zA-Z]+): '", js, re.M))
    assert set(reiter.SYMBOLE) <= icons
