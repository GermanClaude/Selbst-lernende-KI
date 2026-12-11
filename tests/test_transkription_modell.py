"""Transkriptions-Modell umschaltbar (schnell <-> genau): die reine Logik in mitschnitt.py.
Spracheingabe UND Mitschnitt nutzen dieselbe Einstellung (voice.whisper_modell)."""
from assistant import mitschnitt as M


def test_stufe_zu_modell():
    assert M.modell_fuer_stufe("schnell") == "base"
    assert M.modell_fuer_stufe("genau") == "medium"
    assert M.modell_fuer_stufe("beste") == "large-v3-turbo"   # seit 1.169.0: turbo (fast so genau, viel schneller)
    assert M.modell_fuer_stufe("maximal") == "large-v3"
    assert M.modell_fuer_stufe("langsam") == "medium"
    assert M.modell_fuer_stufe("quatsch") == "base"      # unbekannt -> sicher schnell
    assert M.modell_fuer_stufe("") == "base"


def test_modell_zu_stufe():
    assert M.stufe_fuer_modell("tiny") == "schnell"
    assert M.stufe_fuer_modell("base") == "schnell"
    assert M.stufe_fuer_modell("small") == "genau"
    assert M.stufe_fuer_modell("medium") == "genau"
    assert M.stufe_fuer_modell("large-v3") == "beste"
    assert M.stufe_fuer_modell("large-v3-turbo") == "beste"


def test_modell_normalisieren():
    for gut in ("tiny", "base", "small", "medium", "large-v3", "large-v2", "distil-large-v3"):
        assert M.modell_normalisieren(gut) == gut
    assert M.modell_normalisieren("boese/../pfad") == "base"
    assert M.modell_normalisieren("") == "base"
    assert M.modell_normalisieren(None) == "base"


def test_mitschnitt_nimmt_modell_an(tmp_path):
    m = M.Mitschnitt(tmp_path, modell="medium")
    assert m.modell == "medium"
    # Unsinn wird abgefangen (die KI soll nie irgendein Modell laden)
    assert M.Mitschnitt(tmp_path, modell="irgendwas-boeses").modell == "base"
    # Standard bleibt "small" (wie bisher), wenn nichts angegeben
    assert M.Mitschnitt(tmp_path).modell == "small"
