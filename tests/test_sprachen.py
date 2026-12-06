"""Oberflaechen-Sprache: 50-Sprachen-Liste, Aufloesung, Katalog-Rueckfall, Sandbox-Erbe."""
import json
import types

import pytest

from assistant import sprachen as S


@pytest.fixture(autouse=True)
def _caches_leeren():
    # Modulweite Caches vor JEDEM Test verwerfen (sonst leckt eine tmp-Liste in den naechsten Test).
    S._sprachen_cache = None
    S.cache_leeren()
    yield
    S._sprachen_cache = None
    S.cache_leeren()


def _cfg(code):
    return types.SimpleNamespace(oberflaeche=types.SimpleNamespace(sprache=code))


# -- Echte Sprachliste (locales/sprachen.json) --------------------------------
def test_genau_50_sprachen_eindeutig_englisch_zuerst():
    codes = S.codes()
    assert len(codes) == 50
    assert len(set(codes)) == 50                 # keine Dubletten
    assert codes[0] == "en"                       # Standard zuerst
    assert "de" in codes                          # Deutsch ist dabei


def test_namen_und_rtl():
    assert S.name_en("de") == "German" and S.name_nativ("de") == "Deutsch"
    assert S.name_en("es") == "Spanish"
    assert S.ist_rtl("ar") is True and S.ist_rtl("he") is True and S.ist_rtl("fa") is True
    assert S.ist_rtl("en") is False and S.ist_rtl("de") is False
    assert S.ist_bekannt("xx") is False and S.name_nativ("xx") == ""


# -- Aktuelle Sprache aufloesen -----------------------------------------------
def test_aktuelle_sprache_aufloesung():
    assert S.aktuelle_sprache(_cfg("es")) == "es"
    assert S.aktuelle_sprache(_cfg("ES")) == "es"             # Gross/Klein egal
    assert S.aktuelle_sprache(_cfg("xx")) == "en"             # Unbekannt -> Standard
    assert S.aktuelle_sprache(_cfg("")) == "en"               # leer -> Standard
    assert S.aktuelle_sprache(types.SimpleNamespace()) == "en"  # kein oberflaeche-Feld -> Standard


# -- Katalog + Uebersetzen (eingespeiste tmp-locales) -------------------------
def _tmp_locales(tmp_path, monkeypatch):
    (tmp_path / "sprachen.json").write_text(json.dumps(
        [{"code": "en", "nativ": "English", "de": "Englisch", "en": "English"},
         {"code": "de", "nativ": "Deutsch", "de": "Deutsch", "en": "German"},
         {"code": "es", "nativ": "Español", "de": "Spanisch", "en": "Spanish"}]), encoding="utf-8")
    (tmp_path / "en.json").write_text(json.dumps(
        {"Hund": "Dog", "Katze": "Cat", "Hallo {name}": "Hello {name}"}), encoding="utf-8")
    (tmp_path / "es.json").write_text(json.dumps(
        {"Hund": "Perro", "Hallo {name}": "Hola {name}"}), encoding="utf-8")
    (tmp_path / "de.json").write_text(json.dumps({}), encoding="utf-8")
    monkeypatch.setattr(S, "_locales_dir", lambda: tmp_path)
    S._sprachen_cache = None
    S.cache_leeren()


def test_t_zielsprache(tmp_path, monkeypatch):
    _tmp_locales(tmp_path, monkeypatch)
    assert S.t("Hund", code="es") == "Perro"


def test_t_faellt_auf_englisch_zurueck(tmp_path, monkeypatch):
    _tmp_locales(tmp_path, monkeypatch)
    # "Katze" fehlt in es.json -> Englisch
    assert S.t("Katze", code="es") == "Cat"


def test_t_faellt_auf_quelltext_zurueck(tmp_path, monkeypatch):
    _tmp_locales(tmp_path, monkeypatch)
    # ganz unbekannt -> der deutsche Quelltext (Schluessel) selbst
    assert S.t("Pferd", code="es") == "Pferd"


def test_t_deutsch_nie_auf_englisch(tmp_path, monkeypatch):
    _tmp_locales(tmp_path, monkeypatch)
    # Deutsch ist die Quelle: "Hund" steht nur in en.json -> trotzdem NICHT "Dog", sondern der Quelltext.
    assert S.t("Hund", code="de") == "Hund"


def test_t_unbekannter_code_wird_standard(tmp_path, monkeypatch):
    _tmp_locales(tmp_path, monkeypatch)
    assert S.t("Hund", code="xx") == "Dog"          # xx unbekannt -> en


def test_t_formatierung(tmp_path, monkeypatch):
    _tmp_locales(tmp_path, monkeypatch)
    assert S.t("Hallo {name}", code="es", name="Nova") == "Hola Nova"
    # fehlendes Argument darf nicht abstuerzen -> unformatiert
    assert S.t("Hallo {name}", code="es") == "Hola {name}"


def test_t_nutzt_config(tmp_path, monkeypatch):
    _tmp_locales(tmp_path, monkeypatch)
    assert S.t("Hund", config=_cfg("es")) == "Perro"
    assert S.t("Hund", config=_cfg("de")) == "Hund"


# -- System-Prompt-Block ------------------------------------------------------
def test_antwort_sprache_block():
    block = S.antwort_sprache_block(_cfg("es"))
    assert "Spanish" in block and "Español" in block
    assert S.antwort_sprache_block(_cfg("de")) == ""          # Deutsch (Quelle) -> kein Zusatz
    # Unbekannt -> Standard Englisch; Block weist dann auf Englisch hin (nicht leer).
    assert "English" in S.antwort_sprache_block(_cfg("xx"))


# -- Picker-Optionen (native Namen, Code als Wert) ----------------------------
def test_wahl_optionen_native_namen():
    opts = S.wahl_optionen()
    assert len(opts) == 50 and opts[0]["wert"] == "en"       # Englisch zuerst
    d = {o["wert"]: o["label"] for o in opts}
    assert d["en"] == "English"                               # keine Dopplung bei Englisch
    assert d["de"] == "Deutsch (German)"                      # nativer + englischer Name
    assert d["es"].endswith("(Spanish)")
    assert all(o.get("wert") and o.get("label") for o in opts)


# -- Fertig aufgeloester UI-Katalog (fuer die Oberflaeche / JS) ----------------
def test_katalog_fuer_aufgeloest():
    es = S.katalog_fuer("es")
    assert es["Senden"] == "Enviar"
    assert "__note__" not in es                          # Doku-Schluessel gehoeren nicht in den Katalog
    assert S.katalog_fuer("de")["Senden"] == "Senden"    # Deutsch (Quelle): der Quelltext selbst
    assert S.katalog_fuer("en")["Senden"] == "Send"
    assert S.katalog_fuer("tr")["Senden"] == "Send"      # keine tr-Datei -> Rueckfall auf Englisch


def test_controller_i18n_block(tmp_path):
    from assistant.app.controller import AppController
    from assistant.config import load_config

    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    cfg.oberflaeche.sprache = "es"
    ctl = AppController(cfg, lambda *_: None)
    try:
        blk = ctl._i18n_block()
        assert blk["code"] == "es" and blk["rtl"] is False
        assert blk["texte"]["Senden"] == "Enviar"
        # arabisch -> rtl True
        cfg.oberflaeche.sprache = "ar"
        assert ctl._i18n_block()["rtl"] is True
    finally:
        if hasattr(ctl, "shutdown"):
            ctl.shutdown()


# -- Verdrahtung in den System-Prompt -----------------------------------------
def test_system_prompt_setzt_antwortsprache(tmp_path):
    from assistant.config import load_config
    from assistant.memory import Memory
    from assistant.personality import build_system_prompt

    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    try:
        # Standard ist Englisch -> der Sprach-Block weist auf Englisch hin
        p_en = build_system_prompt(cfg, mem)
        assert "=== SPRACHE ===" in p_en and "English" in p_en
        # Spanisch eingestellt -> Nova soll auf Spanisch antworten
        cfg.oberflaeche.sprache = "es"
        assert "Spanish" in build_system_prompt(cfg, mem)
        # Deutsch (Quelle) -> gar kein Sprach-Block (die Persona ist ohnehin deutsch)
        cfg.oberflaeche.sprache = "de"
        assert "=== SPRACHE ===" not in build_system_prompt(cfg, mem)
    finally:
        mem.close()
