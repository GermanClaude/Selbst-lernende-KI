"""Versions-Anzeige (assistant/version_anzeige.py): 100er-Aufrundung fuer Menschen.
Nur Anzeige - die interne Nummer bleibt fuer Updater/Release unveraendert."""
from __future__ import annotations

from assistant import version_anzeige as V


def test_beispiele_des_nutzers():
    assert V.anzeige("0.100.0") == "1.0.0"
    assert V.anzeige("1.120.0") == "2.20.0"
    assert V.anzeige("1.130.0") == "2.30.0"


def test_fruehe_versionen_unter_hundert_bleiben_gleich():
    assert V.anzeige("0.35.2") == "0.35.2"
    assert V.anzeige("0.99.0") == "0.99.0"


def test_hunderter_grenze():
    assert V.anzeige("0.100.0") == "1.0.0"
    assert V.anzeige("0.101.3") == "1.1.3"
    assert V.anzeige("2.0.0") == "2.0.0"      # gesamt 200 -> 2.0.0
    assert V.anzeige("2.50.1") == "2.50.1"    # gesamt 250 -> 2.50.1


def test_patch_bleibt_erhalten():
    assert V.anzeige("1.130.7") == "2.30.7"


def test_fehlender_patch_wird_null():
    assert V.anzeige("1.130") == "2.30.0"


def test_fuehrendes_v_wird_akzeptiert():
    assert V.anzeige("v1.130.0") == "2.30.0"


def test_mit_v_praefix():
    assert V.mit_v("1.130.0") == "v2.30.0"


def test_unlesbares_kommt_unveraendert_zurueck():
    assert V.anzeige("") == ""
    assert V.anzeige("unbekannt") == "unbekannt"
    assert V.mit_v("unbekannt") == "unbekannt"
    assert V.anzeige(None) == ""


def test_zusatz_nach_der_nummer_stoert_nicht():
    # z.B. ein Suffix wird ignoriert, die Nummer zaehlt
    assert V.anzeige("1.130.0-beta") == "2.30.0"


def test_aktuelle_interne_version():
    from assistant import __version__
    # Soll sich sauber umrechnen lassen (kein Absturz, sinnvolles Format x.y.z)
    schoen = V.anzeige(__version__)
    teile = schoen.split(".")
    assert len(teile) == 3 and all(t.isdigit() for t in teile)
