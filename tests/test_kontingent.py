"""Kontingent / Kostenwarnung (Auftrag 8, P2.3).

Kern: Tageskosten werden mitgezaehlt; ueberschreitet der Tag die Schwelle, kommt EINMAL pro Tag eine
Warnung - nie ein Stopp. Schwelle 0 = aus. Persistenz je Tag.
"""
from assistant.kontingent import Kontingent


class _Uhr:
    def __init__(self, t=1_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


def test_warnung_erst_ab_schwelle_und_nur_einmal(tmp_path):
    k = Kontingent(tmp_path / "k.json")
    assert k.buchen(1.0, schwelle_eur=5.0) is None     # unter der Schwelle -> keine Warnung
    assert k.buchen(2.0, schwelle_eur=5.0) is None
    w = k.buchen(2.5, schwelle_eur=5.0)                 # jetzt 5.5 >= 5 -> Warnung
    assert w and "5" in w
    assert k.buchen(1.0, schwelle_eur=5.0) is None      # schon gewarnt -> nicht nochmal heute


def test_schwelle_null_schaltet_aus(tmp_path):
    k = Kontingent(tmp_path / "k.json")
    assert k.buchen(1000.0, schwelle_eur=0.0) is None   # keine Warnung, egal wie teuer


def test_nie_ein_stopp_nur_text(tmp_path):
    # buchen gibt hoechstens einen Hinweis-Text zurueck - es gibt kein "stopp"-Signal.
    k = Kontingent(tmp_path / "k.json")
    w = k.buchen(10.0, schwelle_eur=1.0)
    assert isinstance(w, str)


def test_tageswechsel_warnt_erneut(tmp_path):
    uhr = _Uhr()
    k = Kontingent(tmp_path / "k.json", jetzt=uhr)
    assert k.buchen(5.0, 1.0)                            # Tag 1: Warnung
    assert k.buchen(5.0, 1.0) is None                    # Tag 1: nicht nochmal
    uhr.t += 24 * 3600                                   # naechster Tag
    assert k.heute_eur() == 0.0
    assert k.buchen(5.0, 1.0)                            # Tag 2: wieder Warnung


def test_persistenz_der_tagessumme(tmp_path):
    pfad = tmp_path / "k.json"
    uhr = _Uhr()
    Kontingent(pfad, jetzt=uhr).buchen(3.0, 100.0)
    assert round(Kontingent(pfad, jetzt=uhr).heute_eur(), 2) == 3.0


def test_negative_oder_kaputte_kosten_als_null(tmp_path):
    k = Kontingent(tmp_path / "k.json")
    k.buchen(-5.0, 100.0)
    k.buchen("abc", 100.0)
    assert k.heute_eur() == 0.0
