"""Mehrere Gespraeche nebeneinander (Faeden): das Speicher-Modul, der Controller und die Oberflaeche.

Jeder Faden ist ein eigener Verlauf (Modell + Anzeige). Man schaltet zwischen ihnen um; der nicht
aktive bleibt vollstaendig erhalten. Alles liegt lokal unter data/gespraeche/.
"""
import json
import re
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from assistant import gespraeche
from assistant.app.controller import AppController
from assistant.app.server import AppServer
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


def test_aktiver_faden_wird_nach_neustart_wiederhergestellt(tmp_path):
    # App schliessen + neu starten = ein frischer Controller auf demselben Ordner. Der aktive Faden
    # (Anzeige UND Modell-Verlauf) muss dann von selbst wieder da sein - sonst "vergisst" Nova nach
    # einem Neustart das laufende Gespraech, obwohl es auf der Platte liegt.
    nachricht = {"role": "user", "text": "Merk dir: mein Hund heisst Rex"}
    modell_nachricht = {"role": "user", "content": "Merk dir: mein Hund heisst Rex"}
    ctl1 = _ctl(tmp_path)
    try:
        ctl1.state()                                     # legt Faden Nr. 1 an + macht ihn aktiv
        ctl1.history.append(dict(nachricht))
        ctl1.brain.provider.messages.append(dict(modell_nachricht))
        ctl1._gespraech_sichern_locked()                 # wie das Sofort-Speichern nach jeder Antwort
    finally:
        ctl1.shutdown()

    ctl2 = _ctl(tmp_path)                                # "Neustart"
    try:
        g = ctl2.state()["gespraeche"]                   # der erste Zustand stellt den aktiven Faden her
        assert ctl2.history == [nachricht]               # Anzeige ist wieder da
        assert modell_nachricht in ctl2.brain.provider.messages   # und der Modell-Verlauf (Kontext)
        assert g["aktiv"] and len(g["liste"]) == 1       # kein zweiter, leerer Faden angelegt
    finally:
        ctl2.shutdown()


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


# ---------------------------------------------------------------------------
# Robustheit: leere / kaputte Dateien duerfen nie abstuerzen
# ---------------------------------------------------------------------------
def test_kaputte_gespraechsdatei_laedt_als_none(tmp_path):
    fid = gespraeche.neu(tmp_path, "claude")
    (tmp_path / "data" / "gespraeche" / f"{fid}.json").write_text("{kaputt , kein json", encoding="utf-8")
    assert gespraeche.laden(tmp_path, fid) is None
    assert any(e["id"] == fid for e in gespraeche.liste(tmp_path)["liste"])  # Index bleibt lesbar


def test_kaputter_index_faellt_auf_leer_zurueck(tmp_path):
    (tmp_path / "data" / "gespraeche").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data" / "gespraeche" / "index.json").write_text("<<< kaputt >>>", encoding="utf-8")
    assert gespraeche.liste(tmp_path) == {"aktiv": None, "liste": []}


def test_leere_gespraechsdatei(tmp_path):
    fid = gespraeche.neu(tmp_path, "claude")
    daten = gespraeche.laden(tmp_path, fid)
    assert daten["messages"] == [] and daten["anzeige"] == []


def test_controller_wechseln_zu_kaputtem_faden_meldet_sauber(tmp_path):
    ctl = _ctl(tmp_path)
    try:
        a = ctl.state()["gespraeche"]["aktiv"]
        ctl.history.append({"role": "user", "text": "bleibt"})
        ctl.gespraech_neu()                                  # Faden B aktiv; A hat "bleibt" gesichert
        (tmp_path / "data" / "gespraeche" / f"{a}.json").write_text("kaputt", encoding="utf-8")
        r = ctl.gespraech_wechseln(a)
        assert r["ok"] is False                              # sauber gemeldet, kein Absturz
        assert ctl.state()["gespraeche"]["aktiv"] != a       # aktiver Faden (B) unveraendert
    finally:
        ctl.shutdown()


def test_controller_startet_frisch_bei_komplett_kaputtem_index(tmp_path):
    (tmp_path / "data" / "gespraeche").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data" / "gespraeche" / "index.json").write_text("voellig kaputt", encoding="utf-8")
    ctl = _ctl(tmp_path)
    try:
        g = ctl.state()["gespraeche"]
        assert g["aktiv"] and len(g["liste"]) == 1           # neuer Faden angelegt, kein Absturz
    finally:
        ctl.shutdown()


# ---------------------------------------------------------------------------
# End-to-End ueber den echten AppServer: die Route /api/gespraeche
# ---------------------------------------------------------------------------
@pytest.fixture
def server(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    srv = AppServer(lambda broadcast: AppController(cfg, broadcast))
    srv.start()
    try:
        yield srv
    finally:
        srv.controller.shutdown()
        srv.stop()


def _req(server, path, body=None, token=True):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-KI-Token"] = server.token
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"http://127.0.0.1:{server.port}{path}", data=data,
                                 headers=headers, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as exc:
        return exc.code, None


def _gespr(server):
    return _req(server, "/api/state")[1]["gespraeche"]


def test_api_gespraeche_voller_durchlauf(server):
    g = _gespr(server)
    assert g["aktiv"] and len(g["liste"]) == 1

    code, r = _req(server, "/api/gespraeche", {"action": "neu"})
    assert code == 200 and r["ok"]
    g = _gespr(server)
    assert len(g["liste"]) == 2
    neu_id = g["aktiv"]

    _, r = _req(server, "/api/gespraeche", {"action": "umbenennen", "id": neu_id, "titel": "Projekt X"})
    assert r["ok"]
    assert any(e["id"] == neu_id and e["titel"] == "Projekt X" for e in _gespr(server)["liste"])

    anderer = next(e["id"] for e in _gespr(server)["liste"] if e["id"] != neu_id)
    _, r = _req(server, "/api/gespraeche", {"action": "wechseln", "id": anderer})
    assert r["ok"]
    assert _gespr(server)["aktiv"] == anderer

    _, r = _req(server, "/api/gespraeche", {"action": "loeschen", "id": neu_id})
    assert r["ok"]
    g = _gespr(server)
    assert len(g["liste"]) == 1 and all(e["id"] != neu_id for e in g["liste"])


def test_api_gespraeche_unbekannte_aktion(server):
    code, r = _req(server, "/api/gespraeche", {"action": "quatsch"})
    assert code == 200 and r["ok"] is False


def test_api_gespraeche_braucht_token(server):
    code, _ = _req(server, "/api/gespraeche", {"action": "neu"}, token=False)
    assert code == 403                      # wie die anderen API-POSTs: ohne Token abgewiesen


# ---------------------------------------------------------------------------
# Randfall: ein Faden eines ANDEREN Gehirns (Provider) -> frisch beginnen
# ---------------------------------------------------------------------------
def test_wechseln_anderes_gehirn_startet_frisch(tmp_path):
    ctl = _ctl(tmp_path)
    try:
        a = ctl.state()["gespraeche"]["aktiv"]
        ctl.gespraech_neu()                          # Faden B aktiv
        # A-Datei auf ein anderes Gehirn umschreiben, mit Modell-Verlauf + Anzeige
        gespraeche.sichern(tmp_path, a, "ein_ganz_anderes_gehirn",
                           [{"role": "user", "content": "alt-geheim"}],
                           [{"role": "user", "text": "alt-geheim"}])
        assert ctl.gespraech_wechseln(a)["ok"]
        assert ctl.history == [{"role": "user", "text": "alt-geheim"}]   # Anzeige kommt zurueck
        # ... aber der fremde Modell-Verlauf wird NICHT uebernommen (frischer Provider)
        inhalte = [m.get("content") for m in ctl.brain.provider.messages if isinstance(m, dict)]
        assert "alt-geheim" not in inhalte
    finally:
        ctl.shutdown()
