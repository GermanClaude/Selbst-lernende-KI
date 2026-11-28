"""Leitplanken: Regeln als Prompt-Block + Mensch-in-der-Schleife (Plan muss bestaetigt werden)."""
from assistant import leitplanken as L


def test_regeln_und_prompt():
    assert len(L.REGELN) >= 5
    block = L.prompt_block()
    assert "als KI" in block or "KI/Automat" in block
    assert "betruegst" in block or "taeuschst" in block
    assert "bestaetigt" in block.lower()


def test_plan_muss_bestaetigt_werden():
    p = L.plan_erstellen(["Markt beobachten", "Strategie testen"])
    assert p.status == "entwurf" and L.darf_ausfuehren(p) is False     # Entwurf -> nein
    L.bestaetigen(p)
    assert L.darf_ausfuehren(p) is True                                 # bestaetigt -> ja
    L.bearbeiten(p, ["Neuer Schritt"])
    assert p.status == "entwurf" and L.darf_ausfuehren(p) is False     # nach Aenderung wieder Entwurf


def test_ablehnen_und_leer():
    p = L.plan_erstellen(["x"])
    L.ablehnen(p, "zu riskant")
    assert p.status == "abgelehnt" and p.anmerkung == "zu riskant" and L.darf_ausfuehren(p) is False
    leer = L.plan_erstellen([])
    L.bestaetigen(leer)
    assert L.darf_ausfuehren(leer) is False                             # leerer Plan laeuft nie
    assert L.darf_ausfuehren(None) is False
