"""Oberflaechen-Sprache: 50-Sprachen-Liste, Aufloesung, Katalog-Rueckfall, Sandbox-Erbe."""
import json
import types

import pytest

from assistant import sprachen as S


@pytest.fixture(autouse=True)
def _caches_leeren():
    # Modulweite Caches/Zustand vor JEDEM Test verwerfen (sonst leckt eine tmp-Liste oder ein in einem
    # anderen Testlauf per __main__.main() gesetzter Benutzerordner in den naechsten Test).
    S._sprachen_cache = None
    S._benutzer_dir = None
    S.cache_leeren()
    yield
    S._sprachen_cache = None
    S._benutzer_dir = None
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


# -- Selbstuebersetzung: fehlende UI-Texte durch Nova ergaenzen ----------------
def _tmp_locales_gross(tmp_path, monkeypatch):
    (tmp_path / "sprachen.json").write_text(json.dumps(
        [{"code": "en", "nativ": "English", "de": "Englisch", "en": "English"},
         {"code": "de", "nativ": "Deutsch", "de": "Deutsch", "en": "German"},
         {"code": "tr", "nativ": "Turkce", "de": "Tuerkisch", "en": "Turkish"}]), encoding="utf-8")
    (tmp_path / "en.json").write_text(json.dumps(
        {"Hund": "Dog", "Katze": "Cat", "Vogel": "Bird", "__note__": "Doku"}), encoding="utf-8")
    # tr.json fehlt ganz -> alles offen
    monkeypatch.setattr(S, "_locales_dir", lambda: tmp_path)
    S._sprachen_cache = None
    S.cache_leeren()


def test_fehlende_schluessel_ignoriert_doku_und_quelle(tmp_path, monkeypatch):
    _tmp_locales_gross(tmp_path, monkeypatch)
    assert S.fehlende_schluessel("tr") == ["Hund", "Katze", "Vogel"]   # __note__ nicht dabei
    assert S.fehlende_schluessel("tr", grenze=2) == ["Hund", "Katze"]
    assert S.fehlende_schluessel("de") == [] and S.fehlende_schluessel("en") == []
    assert S.fehlende_schluessel("zz") == []                           # unbekannt


def test_fortschritt(tmp_path, monkeypatch):
    _tmp_locales_gross(tmp_path, monkeypatch)
    f = S.fortschritt("tr")
    assert f["gesamt"] == 3 and f["fehlen"] == 3 and f["uebersetzt"] == 0 and f["prozent"] == 0
    assert S.fortschritt("de")["prozent"] == 100 and S.fortschritt("en")["prozent"] == 100


def test_eintragen_speichert_nur_bekannte_schluessel(tmp_path, monkeypatch):
    _tmp_locales_gross(tmp_path, monkeypatch)
    r = S.eintragen("tr", {"Hund": "Kopek", "Erfundenes": "X", "Katze": ""})  # X unbekannt, Katze leer
    assert r["ok"] and r["neu"] == 1 and r["offen"] == 2
    assert S.t("Hund", code="tr") == "Kopek"
    assert (tmp_path / "tr.json").exists()
    # de/en und unbekannte Sprache werden abgelehnt
    assert S.eintragen("de", {"Hund": "x"})["ok"] is False
    assert S.eintragen("zz", {"Hund": "x"})["ok"] is False


def test_benutzer_locales_ueberlagern_und_schreiben(tmp_path, monkeypatch):
    _tmp_locales_gross(tmp_path, monkeypatch)
    user = tmp_path / "user"
    monkeypatch.setattr(S, "_benutzer_dir", user)
    S.cache_leeren()
    r = S.eintragen("tr", {"Hund": "Kopek", "Katze": "Kedi"})
    assert r["ok"] and r["neu"] == 2 and r["offen"] == 1
    # In den Benutzerordner geschrieben, NICHT in die mitgelieferten
    assert (user / "tr.json").exists() and not (tmp_path / "tr.json").exists()
    assert S.t("Hund", code="tr") == "Kopek"   # Benutzerordner ueberlagert


def test_tool_oberflaeche_sprache_selbstuebersetzung(tmp_path, monkeypatch):
    from assistant.tools.sprache_tool import OberflaecheSpracheTool

    _tmp_locales_gross(tmp_path, monkeypatch)
    werkzeug = OberflaecheSpracheTool()
    ctx = types.SimpleNamespace()
    assert "tr" in werkzeug.run(ctx, aktion="sprachen")
    offen = werkzeug.run(ctx, aktion="fehlend", code="tr", anzahl=2)
    assert "Hund" in offen and "Katze" in offen
    fertig = werkzeug.run(ctx, aktion="eintragen", code="tr",
                          schluessel=["Hund", "Katze", "Vogel"], uebersetzungen=["Kopek", "Kedi", "Kus"])
    assert "gespeichert" in fertig and "vollstaendig" in fertig.lower()
    assert S.t("Vogel", code="tr") == "Kus"
    # Schutzregeln
    assert "gleich lang" in werkzeug.run(ctx, aktion="eintragen", code="tr",
                                         schluessel=["Hund"], uebersetzungen=[])
    assert "Unbekannt" in werkzeug.run(ctx, aktion="fehlend", code="zz")


# -- Standard "auto" = Windows-Sprache (Owner-Entscheidung 09.12.2026) ------------
def test_standard_ist_auto_in_der_config(tmp_path):
    from assistant.config import load_config

    assert load_config(tmp_path).oberflaeche.sprache == "auto"


def test_auto_folgt_der_systemsprache():
    S._system_cache[:] = ["de"]
    assert S.aktuelle_sprache(_cfg("auto")) == "de"
    assert S.aktuelle_sprache(_cfg("AUTO")) == "de"
    assert S.aktuelle_sprache(_cfg("")) == "de"                # leer = auto
    assert S.aktuelle_sprache(types.SimpleNamespace()) == "de"  # kein Feld = auto
    assert S.aktuelle_sprache(_cfg("en")) == "en"              # ausdruecklich gewaehlt bleibt
    assert S.aktuelle_sprache(_cfg("es")) == "es"
    assert S.aktuelle_sprache(_cfg("xx")) == "en"              # Unsinn -> Englisch, nicht System


def test_auto_ohne_erkannte_systemsprache_ist_englisch():
    S._system_cache[:] = [""]
    assert S.aktuelle_sprache(_cfg("auto")) == "en"


@pytest.mark.parametrize("roh, code", [
    ("de-DE", "de"), ("de_DE.UTF-8", "de"), ("de_AT@euro", "de"), ("en-US", "en"), ("pt-BR", "pt"),
    ("zh-Hans-CN", "zh"), ("yue-HK", "yue"), ("tr-TR", "tr"), ("C", ""), ("POSIX", ""), ("", ""),
    (None, ""), ("xx-YY", ""),
])
def test_code_aus_locale(roh, code):
    assert S.code_aus_locale(roh) == code


def test_systemsprache_wird_einmal_ermittelt(monkeypatch):
    aufrufe = []

    def roh():
        aufrufe.append(1)
        return "fr-FR"

    monkeypatch.setattr(S, "_system_locale_roh", roh)
    S._system_cache.clear()
    assert S.system_sprache() == "fr"
    assert S.system_sprache() == "fr" and len(aufrufe) == 1


def test_systemsprache_fehler_wird_still_englisch(monkeypatch):
    def kaputt():
        raise OSError("kein Zugriff")

    monkeypatch.setattr(S, "_system_locale_roh", kaputt)
    S._system_cache.clear()
    assert S.system_sprache() == ""
    assert S.aktuelle_sprache(_cfg("auto")) == "en"


def test_locale_aus_umgebung_ausserhalb_von_windows(monkeypatch):
    monkeypatch.setattr(S.sys, "platform", "linux")
    for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LANG", "es_ES.UTF-8")
    assert S._system_locale_roh() == "es_ES.UTF-8"
    monkeypatch.setenv("LANGUAGE", "it:en")
    assert S._system_locale_roh() == "it"


def test_picker_bietet_automatisch_zuerst_mit_ergebnis():
    S._system_cache[:] = ["de"]
    opts = S.wahl_optionen_mit_auto()
    assert opts[0]["wert"] == "auto" and "Deutsch" in opts[0]["label"]
    assert len(opts) == 51 and opts[1]["wert"] == "en"
    S._system_cache[:] = [""]
    assert "English" in S.wahl_optionen_mit_auto()[0]["label"]


# -- Vollstaendigkeit der mitgelieferten Sprachdateien ------------------------
def test_alle_locales_haben_die_englischen_schluessel():
    """Jede Oberflaechensprache (es/fr/it/nl/pt) muss jeden Schluessel aus en.json uebersetzen - sonst sieht
    der Nutzer dort Englisch statt seiner Sprache. (Luecke gefunden 26.12.2026: 8 Seitenleisten-Eintraege
    - Gehirne-Call, Preisfinder, Marktplatz, Live-Uebersetzer - fehlten in fuenf Sprachen.)"""
    ordner = S._locales_dir()
    en = json.loads((ordner / "en.json").read_text(encoding="utf-8"))
    en_keys = {k for k in en if not k.startswith("__")}
    for code in ("es", "fr", "it", "nl", "pt"):
        d = json.loads((ordner / f"{code}.json").read_text(encoding="utf-8"))
        fehlend = sorted(k for k in en_keys if k not in d)
        assert not fehlend, f"{code}.json fehlen {len(fehlend)} Uebersetzungen, z.B.: {fehlend[:3]}"
        leer = [k for k in en_keys if isinstance(d.get(k), str) and not d[k].strip()]
        assert not leer, f"{code}.json hat leere Uebersetzungen: {leer[:3]}"
