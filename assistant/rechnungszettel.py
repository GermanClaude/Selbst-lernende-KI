"""Rechnungszettel: eine ehrliche Schlusszeile nach groesseren Aufgaben.

Nach einer groesseren Aufgabe (mehr als 3 Werkzeugschritte ODER mehr als 30 s Laufzeit) fasst Nova
kurz zusammen, was die Aufgabe gekostet hat: Werkzeugschritte, Dauer, Tokens, Kosten und beteiligte
Agenten. WICHTIG: nichts wird geschaetzt oder erfunden - fehlt eine Zahl, steht dort "unbekannt".

Reine Logik, keine Seiteneffekte - leicht testbar.
"""
from __future__ import annotations

SCHWELLE_SCHRITTE = 3      # mehr ALS so viele Werkzeugschritte = groessere Aufgabe
SCHWELLE_SEKUNDEN = 30.0   # oder laenger als so viele Sekunden


def ist_gross(schritte: int, dauer_s: float,
              schwelle_schritte: int = SCHWELLE_SCHRITTE, schwelle_s: float = SCHWELLE_SEKUNDEN) -> bool:
    """Lohnt sich ein Rechnungszettel? Mehr als N Schritte ODER ab M Sekunden."""
    return int(schritte or 0) > schwelle_schritte or float(dauer_s or 0.0) >= schwelle_s


def zettel(schritte: int, dauer_s: float, tokens: int | None = None, kosten_eur: float | None = None,
           agenten=None, kostenlos: bool = False,
           schwelle_schritte: int = SCHWELLE_SCHRITTE, schwelle_s: float = SCHWELLE_SEKUNDEN) -> str | None:
    """Die Schlusszeile - oder None, wenn die Aufgabe zu klein war. Fehlt eine Zahl, steht
    "unbekannt" (nie eine erfundene Schaetzung)."""
    schritte = int(schritte or 0)
    dauer_s = float(dauer_s or 0.0)
    if not ist_gross(schritte, dauer_s, schwelle_schritte, schwelle_s):
        return None

    teile = [f"{schritte} Werkzeugschritte", f"{dauer_s:.0f} s"]
    teile.append(f"{int(tokens)} Tokens" if tokens is not None else "Tokens unbekannt")
    if kostenlos:
        teile.append("Kosten: kostenlos")
    elif kosten_eur is not None:
        teile.append(f"Kosten {float(kosten_eur):.4f} €")
    else:
        teile.append("Kosten unbekannt")
    namen = sorted({str(a).strip() for a in (agenten or []) if str(a).strip()})
    teile.append("Agenten: " + ", ".join(namen) if namen else "keine Agenten")
    return "— Rechnungszettel: " + " · ".join(teile) + " —"
