"""Die Spracheingabe lernt mit: gemerkte Korrekturen werden auf Transkripte angewandt."""
from assistant import sprachkorrektur as SK


def test_lernen_und_anwenden_ganze_woerter(tmp_path):
    assert SK.lernen(tmp_path, "Klaut", "Claude")
    assert SK.anwenden(tmp_path, "Frag Klaut mal") == "Frag Claude mal"
    assert SK.anwenden(tmp_path, "klaut hilft") == "Claude hilft"          # Wert-Schreibweise bleibt
    assert SK.anwenden(tmp_path, "Klauterei bleibt") == "Klauterei bleibt"  # keine Teilwoerter ersetzen


def test_satzanfang_wird_grossgeschrieben(tmp_path):
    SK.lernen(tmp_path, "hase", "haus")
    assert SK.anwenden(tmp_path, "Hase ist gross") == "Haus ist gross"     # Grossschreibung uebernommen


def test_vokabular_und_vergessen(tmp_path):
    SK.lernen(tmp_path, "Klaut", "Claude")
    SK.lernen(tmp_path, "Nowa", "Nova")
    vok = SK.vokabular(tmp_path)
    assert "Claude" in vok and "Nova" in vok
    assert SK.vergessen(tmp_path, "Klaut")
    assert "Claude" not in SK.vokabular(tmp_path)
    assert not SK.vergessen(tmp_path, "gibtsnicht")


def test_lernen_lehnt_unsinn_ab(tmp_path):
    assert not SK.lernen(tmp_path, "", "x")
    assert not SK.lernen(tmp_path, "gleich", "gleich")
    assert SK.anwenden(tmp_path, "nichts gelernt") == "nichts gelernt"


def test_aus_korrektur_lernt_einzelne_woerter_vorsichtig(tmp_path):
    # gleiche Wortzahl, EIN Wort weicht ab -> wird gelernt
    assert SK.aus_korrektur(tmp_path, "frag klaut nach dem code", "frag Claude nach dem code") == 1
    assert SK.anwenden(tmp_path, "klaut") == "Claude"
    # voellig andere Laenge -> das ist keine Korrektur, sondern eine neue Nachricht: nichts lernen
    assert SK.aus_korrektur(tmp_path, "hallo", "ein voellig anderer langer satz hier") == 0
