"""Assistenzmodus (berufstaugliche Sekretaerin): das lokale Profil-Modul, der Controller und die Oberflaeche.

Der Modus ist ein eigenstaendiges Abo (premium.assistenz_aktiv). Das Profil liegt rein lokal in
data/assistenz.json; E-Mail-Zugaenge wandern verschluesselt in den Tresor (data/tresor.bin) - nie ins
GitHub-Repo, nie in den Chat. Das Briefing laeuft ueber den normalen Zeitplan.
"""
import json
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from assistant import assistenz as A
from assistant import tresor as TR
from assistant import zeitplan as ZP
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


def _frei(monkeypatch, name="Assistenz"):
    """Den Assistenzmodus fuer Controller-Tests freischalten, ohne echten Code (Crypto hat test_premium)."""
    from assistant import premium as PM

    monkeypatch.setattr(PM, "assistenz_aktiv", lambda *a, **k: True)
    monkeypatch.setattr(PM, "assistenz_status", lambda *a, **k: {"aktiv": True, "bis": 0.0, "name": name})


# ---------------------------------------------------------------------------
# Das Speicher-Modul (reine Funktionen)
# ---------------------------------------------------------------------------
def test_leeres_profil(tmp_path):
    s = A.status(tmp_path)
    assert s["eingerichtet"] is False and s["beruf"] == "" and s["dienste"] == []
    assert s["briefing"] == {"an": False, "uhrzeit": "07:30", "kanal": "app"}


def test_profil_setzen_und_laden(tmp_path):
    A.profil_setzen(tmp_path, beruf="Steuerberaterin", aufgaben="Mails sichten, Termine, Rechnungen")
    s = A.status(tmp_path)
    assert s["eingerichtet"] is True
    assert s["beruf"] == "Steuerberaterin"
    assert "Rechnungen" in s["aufgaben"]


def test_briefing_setzen(tmp_path):
    A.briefing_setzen(tmp_path, True, "08:15", "telegram", eintrag_id="abc123")
    br = A.laden(tmp_path)["briefing"]
    assert br["an"] is True and br["uhrzeit"] == "08:15" and br["kanal"] == "telegram"
    assert br["eintrag_id"] == "abc123"


def test_briefing_uhrzeit_wird_geprueft(tmp_path):
    with pytest.raises(A.AssistenzFehler):
        A.briefing_setzen(tmp_path, True, "25:99")


def test_briefing_kanal_wird_geprueft(tmp_path):
    with pytest.raises(A.AssistenzFehler):
        A.briefing_setzen(tmp_path, True, "07:30", "smoke-signale")


def test_dienst_merken_dedupliziert(tmp_path):
    A.dienst_merken(tmp_path, "email", "buero@firma.test", tresor_dienst="E-Mail: buero@firma.test")
    A.dienst_merken(tmp_path, "email", "buero@firma.test", tresor_dienst="E-Mail: buero@firma.test", hinweis="App-PW")
    dienste = A.status(tmp_path)["dienste"]
    assert len(dienste) == 1
    assert dienste[0]["verknuepft"] is True and dienste[0]["hinweis"] == "App-PW"


def test_dienst_entfernen(tmp_path):
    A.dienst_merken(tmp_path, "email", "a@firma.test")
    A.dienst_entfernen(tmp_path, "email", "a@firma.test")
    assert A.status(tmp_path)["dienste"] == []


def test_kaputte_datei_faellt_auf_standard_zurueck(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "assistenz.json").write_text("{kaputt", encoding="utf-8")
    assert A.laden(tmp_path)["eingerichtet"] is False   # kein Absturz


def test_speichern_ist_atomar(tmp_path, monkeypatch):
    # Bricht das Schreiben mittendrin ab, bleibt die alte Datei heil (tmp + replace).
    A.profil_setzen(tmp_path, beruf="alt")
    import assistant.assistenz as mod
    orig = Path.replace

    def kaputt(self, ziel):
        raise OSError("Platte voll")

    monkeypatch.setattr(Path, "replace", kaputt)
    with pytest.raises(OSError):
        A.profil_setzen(tmp_path, beruf="neu")
    monkeypatch.setattr(Path, "replace", orig)
    assert A.laden(tmp_path)["beruf"] == "alt"


# ---------------------------------------------------------------------------
# Controller: Freischaltung (Gate), Profil, Briefing -> Zeitplan, E-Mail -> Tresor
# ---------------------------------------------------------------------------
def test_status_geht_immer_auch_ohne_freischaltung(tmp_path, monkeypatch):
    from assistant import premium as PM

    monkeypatch.setattr(PM, "assistenz_aktiv", lambda *a, **k: False)
    monkeypatch.setattr(PM, "assistenz_status", lambda *a, **k: {"aktiv": False, "bis": 0.0, "name": ""})
    ctl = _ctl(tmp_path)
    r = ctl.assistenz_aktion({"action": "status"})
    assert r["ok"] is True and r["assistenz"]["frei"] is False


def test_aktion_ohne_freischaltung_wird_abgewiesen(tmp_path, monkeypatch):
    from assistant import premium as PM

    monkeypatch.setattr(PM, "assistenz_aktiv", lambda *a, **k: False)
    ctl = _ctl(tmp_path)
    r = ctl.assistenz_aktion({"action": "profil", "beruf": "x"})
    assert r["ok"] is False and "nicht freigeschaltet" in r["error"]


def test_profil_ueber_controller(tmp_path, monkeypatch):
    _frei(monkeypatch)
    ctl = _ctl(tmp_path)
    r = ctl.assistenz_aktion({"action": "profil", "beruf": "Anwalt", "aufgaben": "Fristen, Schriftsaetze"})
    assert r["ok"] is True
    assert r["assistenz"]["frei"] is True and r["assistenz"]["profil"]["beruf"] == "Anwalt"


def test_briefing_legt_zeitplan_an_und_wieder_weg(tmp_path, monkeypatch):
    _frei(monkeypatch)
    ctl = _ctl(tmp_path)
    r = ctl.assistenz_aktion({"action": "briefing", "an": True, "uhrzeit": "06:45", "kanal": "app"})
    assert r["ok"] is True
    eintraege = ZP.laden(tmp_path)
    assert len(eintraege) == 1
    eintrag_id = (A.laden(tmp_path)["briefing"]).get("eintrag_id")
    assert eintrag_id and eintrag_id == eintraege[0]["id"]
    # Aus: der Zeitplan-Eintrag verschwindet wieder
    r2 = ctl.assistenz_aktion({"action": "briefing", "an": False, "uhrzeit": "06:45", "kanal": "app"})
    assert r2["ok"] is True and ZP.laden(tmp_path) == []


def test_briefing_ersetzt_alten_eintrag_statt_zu_haeufen(tmp_path, monkeypatch):
    _frei(monkeypatch)
    ctl = _ctl(tmp_path)
    ctl.assistenz_aktion({"action": "briefing", "an": True, "uhrzeit": "06:45", "kanal": "app"})
    ctl.assistenz_aktion({"action": "briefing", "an": True, "uhrzeit": "09:00", "kanal": "telegram"})
    assert len(ZP.laden(tmp_path)) == 1   # genau EIN Briefing-Eintrag, nicht zwei


def test_email_wandert_verschluesselt_in_den_tresor(tmp_path, monkeypatch):
    _frei(monkeypatch)
    ctl = _ctl(tmp_path)
    r = ctl.assistenz_aktion({"action": "dienst_verknuepfen", "art": "email",
                              "adresse": "kanzlei@firma.test", "passwort": "geheim-app-pw", "haupt": "TresorHaupt1"})
    assert r["ok"] is True
    # Im Tresor liegt der Zugang - aber die Liste gibt NIE das Passwort heraus.
    assert TR.hat(tmp_path, "E-Mail: kanzlei@firma.test")
    liste = TR.liste(tmp_path)
    roh = json.dumps(liste)
    assert "geheim-app-pw" not in roh
    # Antwort und Profil enthalten ebenfalls nie das Passwort, nur den Verweis.
    assert "geheim-app-pw" not in json.dumps(r)
    dienst = A.status(tmp_path)["dienste"][0]
    assert dienst["adresse"] == "kanzlei@firma.test" and dienst["verknuepft"] is True


def test_email_ohne_haupt_passwort_fragt_nach(tmp_path, monkeypatch):
    _frei(monkeypatch)
    ctl = _ctl(tmp_path)
    r = ctl.assistenz_aktion({"action": "dienst_verknuepfen", "art": "email",
                              "adresse": "neu@firma.test", "passwort": "pw"})
    assert r["ok"] is False and r.get("braucht") == "haupt_neu"


def test_dienst_ohne_passwort_nur_vermerkt(tmp_path, monkeypatch):
    _frei(monkeypatch)
    ctl = _ctl(tmp_path)
    r = ctl.assistenz_aktion({"action": "dienst_verknuepfen", "art": "email", "adresse": "nur@firma.test"})
    assert r["ok"] is True
    assert TR.existiert(tmp_path) is False   # kein Tresor noetig, wenn kein Passwort kam
    assert A.status(tmp_path)["dienste"][0]["verknuepft"] is False


def test_unbekannte_aktion(tmp_path, monkeypatch):
    _frei(monkeypatch)
    ctl = _ctl(tmp_path)
    r = ctl.assistenz_aktion({"action": "quatsch"})
    assert r["ok"] is False and "Unbekannte Aktion" in r["error"]


def test_state_enthaelt_assistenz(tmp_path, monkeypatch):
    _frei(monkeypatch)
    ctl = _ctl(tmp_path)
    st = ctl.state()
    assert "assistenz" in st and st["assistenz"]["frei"] is True


# ---------------------------------------------------------------------------
# End-to-End ueber den echten AppServer: die Route /api/assistenz
# ---------------------------------------------------------------------------
@pytest.fixture
def server(tmp_path, monkeypatch):
    _frei(monkeypatch)
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    srv = AppServer(lambda broadcast: AppController(cfg, broadcast))
    srv.start()
    try:
        yield srv
    finally:
        srv.stop()


def _req(server, path, body=None, token=True):
    data = json.dumps(body or {}).encode()
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-KI-Token"] = server.token
    req = urllib.request.Request(f"http://127.0.0.1:{server.port}{path}", data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        return exc.code, None


def test_api_assistenz_voller_durchlauf(server):
    code, r = _req(server, "/api/assistenz", {"action": "profil", "beruf": "Architektin", "aufgaben": "Angebote"})
    assert code == 200 and r["ok"] is True and r["assistenz"]["profil"]["beruf"] == "Architektin"
    _, r2 = _req(server, "/api/assistenz", {"action": "status"})
    assert r2["assistenz"]["frei"] is True


def test_api_assistenz_braucht_token(server):
    code, _ = _req(server, "/api/assistenz", {"action": "status"}, token=False)
    assert code == 403


# ---------------------------------------------------------------------------
# Oberflaeche (Vertrag HTML/JS/CSS)
# ---------------------------------------------------------------------------
def test_html_hat_assistenz_panel():
    for el in ("grp-assistenz", "ass-beruf", "ass-aufgaben", "ass-speichern", "ass-briefing",
               "ass-briefing-zeit", "ass-briefing-kanal", "ass-mail", "ass-mail-pw", "ass-mail-haupt",
               "ass-mail-link", "ass-dienste", "ass-look"):
        assert f'id="{el}"' in HTML, el
    # Panel ist standardmaessig versteckt (erst sichtbar, wenn freigeschaltet)
    assert 'id="grp-assistenz"' in HTML and "hidden" in HTML.split('id="grp-assistenz"')[1][:60]


def test_js_rendert_und_verdrahtet_assistenz():
    assert "function renderAssistenz(" in APP_JS
    assert "renderAssistenz(s.assistenz)" in APP_JS
    assert "/api/assistenz" in APP_JS
    # Passwort-Felder werden nach dem Verknuepfen sofort geleert
    assert "byId('ass-mail-pw').value = ''" in APP_JS


def test_css_hat_assistenz_overlay():
    assert '[data-assistenz="an"]' in CSS and ".sb-assistenz" in CSS


def test_keine_echte_mailadresse_im_panel():
    # Datenschutz: kein konkretes @...-Muster im Panel (Platzhalter in Worten).
    import re
    block = HTML.split('id="grp-assistenz"')[1].split("</details>")[0]
    assert not re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}", block)
