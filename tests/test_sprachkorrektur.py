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


def test_controller_lernt_aus_gesprochener_korrektur(tmp_path):
    import time
    from assistant.app.controller import AppController
    from assistant.config import load_config
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    cfg.anthropic_api_key = cfg.anthropic_api_key or "sk-ant-test-schluessel"
    ctl = AppController(cfg, lambda e: None)
    try:
        ctl._letzte_erkennung = ("frag klaut nach dem code", time.monotonic())
        ctl._aus_sprache_lernen("frag Claude nach dem code")        # korrigiert vor dem Senden
        assert SK.anwenden(tmp_path, "klaut") == "Claude"
        ctl._aus_sprache_lernen("ohne neue Erkennung")              # einmalig: jetzt kein Lernen mehr
        assert SK.anwenden(tmp_path, "ohne") == "ohne"
    finally:
        ctl.shutdown()


def test_aus_korrektur_lernt_einzelne_woerter_vorsichtig(tmp_path):
    # gleiche Wortzahl, EIN Wort weicht ab -> wird gelernt
    assert SK.aus_korrektur(tmp_path, "frag klaut nach dem code", "frag Claude nach dem code") == 1
    assert SK.anwenden(tmp_path, "klaut") == "Claude"
    # voellig andere Laenge -> das ist keine Korrektur, sondern eine neue Nachricht: nichts lernen
    assert SK.aus_korrektur(tmp_path, "hallo", "ein voellig anderer langer satz hier") == 0


def test_atomar_gespeichert_kein_temp_rest(tmp_path):
    # gelernte Korrekturen sind Nutzerdaten -> atomar schreiben, kein .tmp-Rest, Daten bleiben erhalten
    SK.lernen(tmp_path, "Klaut", "Claude")
    SK.lernen(tmp_path, "Noffa", "Nova")
    reste = sorted(p.name for p in (tmp_path / "data").glob("sprachkorrektur.json*"))
    assert reste == ["sprachkorrektur.json"]
    assert SK.anwenden(tmp_path, "Klaut und Noffa") == "Claude und Nova"
