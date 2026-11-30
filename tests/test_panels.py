"""Die heute Nacht neuen Seiten-Reiter auf Controller-Ebene: Aktivitaets-Reiter (J),
Nachrichten-Farben (U). Prueft die Endpunkte inkl. unsauberer Eingaben (Politur/Sicherheit)."""
from pathlib import Path

from assistant.app.controller import AppController
from assistant.config import load_config


def _ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda *_: None)


# -- Aktivitaets-Reiter (J) ---------------------------------------------------------
def test_aktivitaet_lesen_und_leeren(tmp_path):
    from assistant import aktivitaet
    ctl = _ctl(tmp_path)
    root = ctl.config.project_root
    aktivitaet.erfassen(root, "werkzeug", "etwas getan", name="datei_lesen")
    aktivitaet.erfassen(root, "hinweis", "ein hinweis")
    r = ctl.aktivitaet_lesen()
    assert r["ok"] and len(r["eintraege"]) == 2
    assert "werkzeug" in r["typen"]
    # Filtern auf einen Typ
    nur = ctl.aktivitaet_lesen(typen=["werkzeug"])
    assert [e["typ"] for e in nur["eintraege"]] == ["werkzeug"]
    # Leeren
    assert ctl.aktivitaet_leeren()["ok"]
    assert ctl.aktivitaet_lesen()["eintraege"] == []


def test_aktivitaet_typ_als_string_haerte(tmp_path):
    """Randfall: ein einzelner Typ als Text darf NICHT in Buchstaben zerlegt werden."""
    from assistant import aktivitaet
    ctl = _ctl(tmp_path)
    aktivitaet.erfassen(ctl.config.project_root, "werkzeug", "x")
    r = ctl.aktivitaet_lesen(typen="werkzeug")   # String statt Liste
    assert [e["typ"] for e in r["eintraege"]] == ["werkzeug"]


# -- Nachrichten-Farben (U) ---------------------------------------------------------
def test_appearance_setzen_gut(tmp_path):
    from assistant import aussehen
    ctl = _ctl(tmp_path)
    r = ctl.appearance_setzen({"blase_ich": "#112233", "chat_hintergrund": "#000000"})
    assert r["ok"]
    css = aussehen.generated_css(ctl.config.project_root)
    assert "#112233" in css and ".chat-scroll{background:#000000 !important}" in css


def test_appearance_setzen_zuruecksetzen(tmp_path):
    from assistant import aussehen
    ctl = _ctl(tmp_path)
    ctl.appearance_setzen({"blase_ich": "#112233"})
    ctl.appearance_setzen({"blase_ich": ""})   # leer = zuruecksetzen
    assert aussehen.generated_css(ctl.config.project_root) == ""


def test_appearance_setzen_schlechte_eingaben(tmp_path):
    ctl = _ctl(tmp_path)
    assert ctl.appearance_setzen({})["ok"] is False           # nichts angegeben
    assert ctl.appearance_setzen(["nope"])["ok"] is False     # gar kein Objekt
    assert ctl.appearance_setzen({"blase_ich": "rot"})["ok"] is False   # keine Hex-Farbe
    # ein unbekannter Schluessel wird schlicht ignoriert (kein Absturz)
    assert ctl.appearance_setzen({"foo": "#112233"})["ok"] is False
