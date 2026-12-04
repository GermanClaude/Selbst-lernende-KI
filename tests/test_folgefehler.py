"""Folgefehler-Kontrolle (1.99.0): nach einer Reparatur auch nach Folgefehlern schauen.

Reine Logik (normalisieren, an Vollzugriff koppeln, Prompt-Block), das Einstellungen-Panel
(speichern/normalisieren) und die Verdrahtung in den System-Prompt. Steuert nur ueber einen
System-Prompt-Block - kein Werkzeug-Budget, keine Zahlengrenze.
"""
from assistant import folgefehler as F
from assistant.config import load_config
from assistant.memory import Memory


# -- reine Logik -------------------------------------------------------------
def test_normalisiere():
    assert F.normalisiere("auto") == "auto"
    assert F.normalisiere("immer") == "immer"
    assert F.normalisiere("fragen") == "fragen"
    assert F.normalisiere("aus") == "aus"
    # Aliasse und Schreibweisen
    assert F.normalisiere("Nachfragen") == "fragen"
    assert F.normalisiere("an") == "immer"
    assert F.normalisiere("nie") == "aus"
    # Unbekannt / leer -> Standard (auto)
    assert F.normalisiere("quatsch") == "auto"
    assert F.normalisiere("") == "auto"
    assert F.normalisiere(None) == "auto"


def test_effektiv_koppelt_an_vollzugriff():
    # auto richtet sich nach Vollzugriff
    assert F.effektiv("auto", vollzugriff=True) == "immer"
    assert F.effektiv("auto", vollzugriff=False) == "fragen"
    # feste Werte bleiben, egal ob Vollzugriff
    assert F.effektiv("immer", vollzugriff=False) == "immer"
    assert F.effektiv("fragen", vollzugriff=True) == "fragen"
    assert F.effektiv("aus", vollzugriff=True) == "aus"
    # Ergebnis ist nie "auto"
    assert F.effektiv("auto", vollzugriff=True) != "auto"
    assert F.effektiv("auto", vollzugriff=False) != "auto"


def test_prompt_block():
    # aus -> leer, auch mit Vollzugriff
    assert F.prompt_block("aus", vollzugriff=True) == ""
    # immer / fragen tragen die passende Ueberschrift
    assert "FOLGEFEHLER-KONTROLLE: IMMER" in F.prompt_block("immer")
    assert "FOLGEFEHLER-KONTROLLE: NACHFRAGEN" in F.prompt_block("fragen")
    # auto loest ueber Vollzugriff auf
    assert "IMMER" in F.prompt_block("auto", vollzugriff=True)
    assert "NACHFRAGEN" in F.prompt_block("auto", vollzugriff=False)
    # der Owner-Fall (Taskleiste) ist als Beispiel drin
    assert "Taskleiste" in F.prompt_block("immer")


def test_label():
    assert F.label("immer") == "Immer"
    assert F.label("fragen") == "Jedes Mal fragen"
    assert F.label("aus") == "Aus"
    assert "Automatisch" in F.label("auto")


# -- Laden / Normalisieren ---------------------------------------------------
def test_default_ist_auto():
    cfg = load_config()
    assert cfg.conversation.folgefehler == "auto"


def test_settings_werden_normalisiert(tmp_path):
    cfgdir = tmp_path / "config"
    cfgdir.mkdir()
    (cfgdir / "settings.toml").write_text(
        "[conversation]\nfolgefehler = \"nachfragen\"\n", encoding="utf-8")
    cfg = load_config(tmp_path)
    assert cfg.conversation.folgefehler == "fragen"   # Alias -> normalisiert


# -- Einstellungen-Panel -----------------------------------------------------
def test_einstellungen_speichern_und_normalisieren(tmp_path):
    from assistant import einstellungen
    cfg = load_config(tmp_path)
    res = einstellungen.schreiben(tmp_path, cfg, "conversation", "folgefehler", "immer")
    assert res["ok"] and res["wert"] == "immer"
    assert cfg.conversation.folgefehler == "immer"
    # Alias wird freundlich abgebildet
    res2 = einstellungen.schreiben(tmp_path, cfg, "conversation", "folgefehler", "Nachfragen")
    assert res2["ok"] and res2["wert"] == "fragen"
    assert cfg.conversation.folgefehler == "fragen"


def test_einstellungen_im_schema(tmp_path):
    from assistant import einstellungen
    cfg = load_config(tmp_path)
    felder = {(e["section"], e["key"]) for e in einstellungen.lesen(cfg)}
    assert ("conversation", "folgefehler") in felder


# -- System-Prompt -----------------------------------------------------------
def test_system_prompt_koppelt_an_vollzugriff(tmp_path):
    from assistant.personality import build_system_prompt
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    # aus -> gar kein Block
    cfg.conversation.folgefehler = "aus"
    assert "FOLGEFEHLER-KONTROLLE" not in build_system_prompt(cfg, mem)
    # auto ohne Vollzugriff -> Nachfragen
    cfg.conversation.folgefehler = "auto"
    cfg.permissions.vollzugriff = False
    assert "FOLGEFEHLER-KONTROLLE: NACHFRAGEN" in build_system_prompt(cfg, mem)
    # auto mit Vollzugriff -> immer (von selbst)
    cfg.permissions.vollzugriff = True
    assert "FOLGEFEHLER-KONTROLLE: IMMER" in build_system_prompt(cfg, mem)
    mem.close()
