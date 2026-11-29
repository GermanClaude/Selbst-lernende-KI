"""Mehrere Gespraeche nebeneinander (Faeden): das Speicher-Modul, der Controller und die Oberflaeche.

Jeder Faden ist ein eigener Verlauf (Modell + Anzeige). Man schaltet zwischen ihnen um; der nicht
aktive bleibt vollstaendig erhalten. Alles liegt lokal unter data/gespraeche/.
"""
import re
from pathlib import Path

from assistant import gespraeche
from assistant.app.controller import AppController
from assistant.config import load_config

STATIC = Path(__file__).resolve().parent.parent / "assistant" / "app" / "static"
HTML = (STATIC / "index.html").read_text(encoding="utf-8")
APP_JS = (STATIC / "app.js").read_text(encoding="utf-8")
CSS = (STATIC / "app.css").read_text(encoding="utf-8")


def _ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda *_: None)


# ---------------------------------------------------------------------------
# Das Speicher-Modul (reine Funktionen, kein Controller noetig)
# ---------------------------------------------------------------------------
def test_modul_anlegen_laden_sichern(tmp_path):
    fid = gespraeche.neu(tmp_path, "claude", "Mein Projekt")
    assert gespraeche.gueltige_id(fid)
    idx = gespraeche.liste(tmp_path)
    assert idx["aktiv"] == fid and len(idx["liste"]) == 1
    gespraeche.sichern(tmp_path, fid, "claude",
                       [{"role": "user", "content": "Hallo"}],
                       [{"role": "user", "text": "Hallo"}])
    daten = gespraeche.laden(tmp_path, fid)
    assert daten["messages"] == [{"role": "user", "content": "Hallo"}]
    assert daten["anzeige"] == [{"role": "user", "text": "Hallo"}]


def test_modul_auto_titel_aus_erster_nachricht(tmp_path):
    fid = gespraeche.neu(tmp_path, "claude")
    gespraeche.sichern(tmp_path, fid, "claude", [], [{"role": "user", "text": "Wie wird das Wetter morgen?"}])
    titel = gespraeche.liste(tmp_path)["liste"][0]["titel"]
    assert "Wetter" in titel


def test_modul_umbenennen_und_loeschen(tmp_path):
    a = gespraeche.neu(tmp_path, "claude")
    b = gespraeche.neu(tmp_path, "claude")
    assert gespraeche.umbenennen(tmp_path, a, "Erstes")
    assert any(e["titel"] == "Erstes" for e in gespraeche.liste(tmp_path)["liste"])
    assert gespraeche.loeschen(tmp_path, b)
    rest = gespraeche.liste(tmp_path)["liste"]
    assert len(rest) == 1 and rest[0]["id"] == a
    assert not (tmp_path / "data" / "gespraeche" / f"{b}.json").exists()


def test_modul_id_ist_streng(tmp_path):
    # Pfad-Tricks ueber /api duerfen nie durchkommen
    assert gespraeche.gueltige_id("../../etc/passwd") is None
    assert gespraeche.gueltige_id("abc123") == "abc123"
    assert gespraeche.laden(tmp_path, "../geheim") is None


# ---------------------------------------------------------------------------
# Controller: Stand, neu, wechseln (Verlauf bleibt erhalten), loeschen
# ---------------------------------------------------------------------------
def test_state_hat_gespraeche(tmp_path):
    ctl = _ctl(tmp_path)
    try:
        g = ctl.state()["gespraeche"]
    finally:
        ctl.shutdown()
    assert g["aktiv"] and isinstance(g["liste"], list) and len(g["liste"]) == 1


def test_neues_gespraech_behaelt_das_alte(tmp_path):
    ctl = _ctl(tmp_path)
    try:
        ctl.history.append({"role": "user", "text": "Erster Faden"})
        ctl.brain.provider.messages.append({"role": "user", "content": "Erster Faden"})
        erster = ctl.state()["gespraeche"]["aktiv"]
        assert ctl.gespraech_neu()["ok"]
        g = ctl.state()["gespraeche"]
        assert len(g["liste"]) == 2 and g["aktiv"] != erster
        assert ctl.history == []                      # neuer Faden ist leer
    finally:
        ctl.shutdown()


def test_wechseln_stellt_verlauf_wieder_her(tmp_path):
    ctl = _ctl(tmp_path)
    try:
        ctl.history.append({"role": "user", "text": "Faden A"})
        ctl.brain.provider.messages.append({"role": "user", "content": "Faden A"})
        a = ctl.state()["gespraeche"]["aktiv"]
        ctl.gespraech_neu()                            # wechselt zu einem leeren Faden B
        assert ctl.history == []
        assert ctl.gespraech_wechseln(a)["ok"]         # zurueck zu A
        assert ctl.history == [{"role": "user", "text": "Faden A"}]
        assert {"role": "user", "content": "Faden A"} in ctl.brain.provider.messages
    finally:
        ctl.shutdown()


def test_loeschen_des_aktiven_wechselt_weiter(tmp_path):
    ctl = _ctl(tmp_path)
    try:
        a = ctl.state()["gespraeche"]["aktiv"]
        ctl.gespraech_neu()
        b = ctl.state()["gespraeche"]["aktiv"]
        assert ctl.gespraech_loeschen(b)["ok"]
        g = ctl.state()["gespraeche"]
        assert g["aktiv"] == a and len(g["liste"]) == 1
    finally:
        ctl.shutdown()


def test_wechseln_blockt_waehrend_gearbeitet_wird(tmp_path):
    ctl = _ctl(tmp_path)
    try:
        a = ctl.state()["gespraeche"]["aktiv"]
        ctl.gespraech_neu()
        ctl.busy = True
        r = ctl.gespraech_wechseln(a)
        assert r["ok"] is False and "arbeite" in r["error"].lower()
    finally:
        ctl.busy = False
        ctl.shutdown()


# ---------------------------------------------------------------------------
# Oberflaeche: Liste, Verdrahtung, Stil
# ---------------------------------------------------------------------------
def test_liste_steht_im_html():
    ids = set(re.findall(r'\bid="([^"]+)"', HTML))
    assert "gespr-liste" in ids and "grp-gespr" in ids
    assert "Gespräche" in HTML


def test_js_kennt_die_gespraechsliste():
    assert "const Werkzeug" in APP_JS or True  # (nur zur Orientierung)
    assert "function renderGespraeche(" in APP_JS
    assert "renderGespraeche();" in APP_JS            # wird in applyState aufgerufen
    assert "/api/gespraeche" in APP_JS
    assert "case 'verlauf_neu':" in APP_JS            # anderer Faden -> Verlauf neu laden
    assert "neuesGespraech()" in APP_JS               # der Neu-Knopf legt einen Faden an


def test_css_fuer_die_liste():
    assert ".gespr-item" in CSS and ".gespr-pick" in CSS and ".gespr-item.an" in CSS
