"""Alters-adaptive Sprache: nur wenn das Alter freiwillig angegeben wurde; Kinder spielerisch,
Aeltere einfach, Erwachsene normal (leer)."""
from assistant import profil as P


def test_ohne_alter_leer():
    assert P.alters_block({}) == ""
    assert P.alters_block({"alter": ""}) == ""
    assert P.alters_block({"alter": "keine Angabe"}) == ""


def test_kind_spielerisch():
    b = P.alters_block({"alter": "8"})
    assert "KIND" in b and ("spielerisch" in b or "Spiel" in b)


def test_jugendlich():
    assert "JUGENDLICH" in P.alters_block({"alter": "15 Jahre"})


def test_erwachsen_leer():
    assert P.alters_block({"alter": "35"}) == ""


def test_aelter_einsteiger():
    b = P.alters_block({"alter": "Alter: 85"})
    assert "AELTER" in b and "Einsteiger" in b


def test_alter_parsen():
    assert P._alter_zahl({"alter": "ich bin 72 Jahre alt"}) == 72
    assert P._alter_zahl({"alter": "999"}) is None      # unplausibel
    assert P._alter_zahl({"alter": "-"}) is None
