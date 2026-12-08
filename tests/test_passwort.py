"""Passwort-Kern (assistant/passwort.py) + Werkzeug 'passwort'.

Staerke einschaetzen (Heuristik) und starke Passwoerter erzeugen (kryptografisch sicherer Zufall).
Das Werkzeug traegt nichts irgendwo ein - es zeigt nur.
"""
from __future__ import annotations

from assistant import passwort as P
from assistant.tools import build_registry
from assistant.tools.base import ToolContext
from assistant.tools.passwort_tool import PasswortTool


def _ctx() -> ToolContext:
    return ToolContext(permissions=None)


# ------------------------------------------------------------------ Staerke
def test_haeufiges_passwort_ist_schwach():
    e = P.staerke("passwort")
    assert e["stufe"] == "schwach"
    assert any("haeufig" in g.lower() or "geleakt" in g.lower() for g in e["gruende"])


def test_kurz_und_eine_klasse_schwach():
    assert P.staerke("abcdef")["stufe"] == "schwach"


def test_folge_und_jahr_werden_erkannt():
    e = P.staerke("Qwertz2024")
    assert any("Folge" in g for g in e["gruende"])
    assert any("Jahreszahl" in g for g in e["gruende"])


def test_langes_gemischtes_ist_stark():
    e = P.staerke("Kp9#mL2!vQ7xZr4$bN6w")       # 20 Zeichen, 4 Klassen, kein Muster
    assert e["stufe"] in ("stark", "sehr_stark")
    assert e["score"] >= 60 and e["bits"] >= 60


def test_leeres_passwort():
    e = P.staerke("")
    assert e["stufe"] == "schwach" and e["score"] == 0


# ------------------------------------------------------------------ Erzeugen (secrets)
def test_erzeugen_erfuellt_vorgaben_und_ist_stark():
    pw = P.erzeugen(laenge=24, sonderzeichen=True, zahlen=True, grossbuchstaben=True)[0]
    assert len(pw) == 24
    assert any(c.islower() for c in pw) and any(c.isupper() for c in pw)
    assert any(c.isdigit() for c in pw) and any(not c.isalnum() for c in pw)
    assert P.staerke(pw)["stufe"] in ("stark", "sehr_stark")


def test_erzeugen_optionen_und_grenzen():
    pw = P.erzeugen(laenge=5, sonderzeichen=False, zahlen=False, grossbuchstaben=False)[0]
    assert len(pw) == 8 and pw.isalpha() and pw.islower()   # <8 wird auf 8 angehoben, nur Kleinbuchstaben
    assert len(P.erzeugen(anzahl=50)) == 10                 # max 10 Vorschlaege


def test_erzeugen_ist_jedes_mal_anders():
    assert P.erzeugen(laenge=20)[0] != P.erzeugen(laenge=20)[0]


# ------------------------------------------------------------------ Werkzeug
def test_werkzeug_registriert():
    assert build_registry(include_computer=False, include_agents=False).get("passwort") is not None


def test_werkzeug_pruefen_und_erzeugen():
    t = PasswortTool()
    assert "SCHWACH" in t.run(_ctx(), "pruefen", passwort="123456")
    aus = t.run(_ctx(), "erzeugen", laenge=18)
    assert "Erzeugt" in aus and "Tresor" in aus
    assert len(aus.splitlines()[1]) == 18          # Kopfzeile, dann das 18-Zeichen-Passwort


def test_werkzeug_pruefen_ohne_eingabe():
    assert "angeben" in PasswortTool().run(_ctx(), "pruefen")
