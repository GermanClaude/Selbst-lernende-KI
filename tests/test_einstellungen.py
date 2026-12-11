"""Einstellungen-Panel: kuratiertes Schema lesen/schreiben (sicher, nur bekannte Einstellungen)."""
from assistant import einstellungen as E
from assistant.config import load_config


def test_lesen_gibt_schema_mit_aktuellen_werten(tmp_path):
    cfg = load_config(tmp_path)
    liste = E.lesen(cfg)
    assert any(e["section"] == "voice" and e["key"] == "sofort_senden" for e in liste)
    wm = next(e for e in liste if e["key"] == "whisper_modell")
    werte = [o["wert"] if isinstance(o, dict) else o for o in wm["optionen"]]   # Optionen auch mit Anzeige-Namen
    assert wm["typ"] == "choice" and "base" in werte and wm["wert"] == cfg.voice.whisper_modell


def test_schreiben_bool_persistiert_und_wirkt_sofort(tmp_path):
    cfg = load_config(tmp_path)
    r = E.schreiben(tmp_path, cfg, "voice", "sofort_senden", True)
    assert r["ok"] and r["wert"] is True and cfg.voice.sofort_senden is True
    assert "sofort_senden = true" in (tmp_path / "config" / "settings.toml").read_text(encoding="utf-8")


def test_schreiben_choice_validiert(tmp_path):
    cfg = load_config(tmp_path)
    assert E.schreiben(tmp_path, cfg, "voice", "erkennung", "whisper")["ok"]
    assert cfg.voice.erkennung == "whisper"
    assert not E.schreiben(tmp_path, cfg, "voice", "erkennung", "quatsch")["ok"]


def test_schreiben_int_grenzen(tmp_path):
    cfg = load_config(tmp_path)
    r = E.schreiben(tmp_path, cfg, "conversation", "compact_after_messages", "5")
    assert r["ok"] and r["wert"] == 5 and cfg.conversation.compact_after_messages == 5
    assert not E.schreiben(tmp_path, cfg, "conversation", "compact_after_messages", "abc")["ok"]


def test_gefaehrliche_oder_unbekannte_einstellung_abgelehnt(tmp_path):
    cfg = load_config(tmp_path)
    # vollzugriff ist bewusst NICHT im Schema -> ueber das Panel nicht setzbar
    assert not E.schreiben(tmp_path, cfg, "permissions", "vollzugriff", True)["ok"]
    assert not E.schreiben(tmp_path, cfg, "voice", "gibtsnicht", "x")["ok"]


def test_schema_integritaet(tmp_path):
    """Jeder Schema-Eintrag muss auf ein ECHTES Config-Feld passenden Typs zeigen - ein Tippfehler
    im Schema wuerde einen Schalter sonst still wirkungslos machen (lesen zeigt None, schreiben
    legt ein totes Attribut an)."""
    cfg = load_config(tmp_path)
    erwartet = {"bool": bool, "int": int, "float": float, "choice": str, "text": str}
    for (section, key, label, typ, optionen) in E.SCHEMA:
        assert typ in erwartet, f"unbekannter Typ {typ} bei {section}.{key}"
        assert label and isinstance(label, str)
        sek = getattr(cfg, section, None)
        assert sek is not None and hasattr(sek, key), f"{section}.{key} gibt es in der Config nicht"
        wert = getattr(sek, key)
        if wert is not None:
            assert isinstance(wert, erwartet[typ]), f"{section}.{key}: {type(wert).__name__} statt {typ}"
        if typ == "choice":
            assert optionen, f"choice {section}.{key} ohne Optionen"
            werte = E._erlaubte_werte(optionen)   # Picker: {wert,label} und Funktion (spaet ausgewertet) erlaubt
            if wert is not None:
                assert wert in werte, f"Standard {wert!r} nicht in Optionen von {section}.{key}"
        else:
            assert optionen is None, f"{section}.{key} ({typ}) sollte keine Optionen haben"


def test_schreiben_unbekannter_abschnitt_wird_abgelehnt(tmp_path):
    cfg = load_config(tmp_path)
    # ein nicht im Schema stehendes Feld darf NIE geschrieben werden (auch wenn es die Config gaebe)
    assert not E.schreiben(tmp_path, cfg, "permissions", "safe_mode", False)["ok"]
    assert not E.schreiben(tmp_path, cfg, "voice", "gibtsnichtXY", "x")["ok"]


def test_sprach_picker_zeigt_native_namen_speichert_code(tmp_path):
    # Der Sprach-Picker bietet {wert: code, label: Anzeige} an - native Namen, Code wird gespeichert.
    cfg = load_config(tmp_path)
    eintrag = next(e for e in E.lesen(cfg) if (e["section"], e["key"]) == ("oberflaeche", "sprache"))
    assert eintrag["typ"] == "choice"
    opts = eintrag["optionen"]
    assert all(isinstance(o, dict) and "wert" in o and "label" in o for o in opts)
    labels = {o["wert"]: o["label"] for o in opts}
    assert labels["en"] == "English" and labels["de"] == "Deutsch (German)"
    assert eintrag["wert"] == "auto"                   # Standard: wie Windows (Owner-Entscheidung 09.12.2026)
    assert labels["auto"].startswith("Automatisch") and opts[0]["wert"] == "auto"
    assert E.schreiben(tmp_path, cfg, "oberflaeche", "sprache", "auto")["ok"]
    # gueltigen Code setzen -> gespeichert; Unsinn -> abgelehnt
    assert E.schreiben(tmp_path, cfg, "oberflaeche", "sprache", "es")["ok"]
    assert cfg.oberflaeche.sprache == "es"
    assert not E.schreiben(tmp_path, cfg, "oberflaeche", "sprache", "xx")["ok"]
