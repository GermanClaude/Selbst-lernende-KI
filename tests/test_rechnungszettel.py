"""Rechnungszettel (Auftrag 8, P1.2): ehrliche Schlusszeile nach groesseren Aufgaben.

Prueft die reine Logik: Schwelle (erscheint nur bei groesseren Aufgaben), keine erfundenen Werte
(fehlt eine Zahl -> "unbekannt"), kostenlos, beteiligte Agenten.
"""
from assistant.rechnungszettel import zettel, ist_gross


def test_kleine_aufgabe_kein_zettel():
    # <= 3 Schritte UND < 30 s -> kein Zettel.
    assert zettel(0, 1.0) is None
    assert zettel(3, 5.0) is None
    assert not ist_gross(3, 29.9)


def test_grosse_aufgabe_durch_schritte_oder_zeit():
    assert ist_gross(4, 0.0)      # mehr als 3 Schritte
    assert ist_gross(1, 30.0)     # oder ab 30 s
    z = zettel(4, 2.0, tokens=1234, kosten_eur=0.0123)
    assert z is not None
    assert "4 Werkzeugschritte" in z and "2 s" in z
    assert "1234 Tokens" in z and "0.0123" in z


def test_lange_aufgabe_trotz_weniger_schritte():
    z = zettel(1, 42.0, tokens=10, kosten_eur=0.0)
    assert z is not None and "42 s" in z


def test_keine_erfundenen_werte_unbekannt():
    # Fehlende Zahlen muessen ehrlich als "unbekannt" erscheinen, nicht als 0 oder Schaetzung.
    z = zettel(5, 3.0, tokens=None, kosten_eur=None)
    assert "Tokens unbekannt" in z
    assert "Kosten unbekannt" in z
    assert "0 Tokens" not in z      # keine erfundene Null


def test_kostenlos_statt_null_euro():
    z = zettel(5, 3.0, tokens=100, kostenlos=True)
    assert "kostenlos" in z and "€" not in z


def test_agenten_werden_genannt_sonst_keine():
    z = zettel(5, 3.0, agenten=["Rechercheur", "Pruefer", "Rechercheur"])
    assert "Agenten: Pruefer, Rechercheur" in z     # sortiert, ohne Doppelte
    z2 = zettel(5, 3.0)
    assert "keine Agenten" in z2
