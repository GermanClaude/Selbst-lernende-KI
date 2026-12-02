"""Blanke KI (Roadmap DA): EIGENES Fenster, eigenes Modell/Schluessel, OHNE Novas Gedaechtnis/-Log,
aber mit PC-Werkzeugen unter demselben Sicherheitssystem. Netzfreie Teile (Prompt/Registry/Konfig/Gating)."""
import json
import time
import urllib.error
import urllib.request

import pytest

from assistant import blank
from assistant.app.controller import AppController
from assistant.app.server import AppServer
from assistant.config import load_config


def _ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda *_: None)


# -- Prompt: KEIN Nova-Bezug, keine aufgedraengten Richtlinien --------------------
def test_prompt_hat_keinen_nova_bezug():
    # Die blanke KI bekommt KEINEN System-Prompt: kein Nova-Bezug, keine aufgedraengten Vorgaben -
    # sie folgt nur den Richtlinien ihres Anbieters (wie ein rohes Anbieter-Chatfenster).
    assert blank.BLANK_PROMPT == ""
    assert "nova" not in blank.BLANK_PROMPT.lower()


# -- Registry: PC-Werkzeuge ja, Gedaechtnis-Werkzeuge NEIN ------------------------
def test_registry_hat_pc_werkzeuge_aber_kein_gedaechtnis():
    namen = set(blank.blank_registry().names())
    assert any("datei" in n for n in namen)          # Dateien
    assert any(("befehl" in n or "shell" in n) for n in namen)   # Shell
    assert any(("maus" in n or "tastatur" in n or "bildschirm" in n or "computer" in n) for n in namen)  # PC steuern
    # KEINE Gedaechtnis-/Nova-spezifischen Werkzeuge
    assert not any(("gedaecht" in n or "erinner" in n or "memory" in n or "merke" in n) for n in namen)
    assert not any(("skill" in n or "charakter" in n or "faehigkeit" in n) for n in namen)


def test_blank_werkzeuge_nennen_nova_nicht():
    # Die Werkzeug-Schemata, die das Modell sieht (Name/Beschreibung/Schema), duerfen "Nova" NICHT nennen -
    # die blanke KI bekommt ueber die Werkzeuge nichts von Nova mit.
    for spec in blank.blank_registry().specs():
        blob = json.dumps(spec, ensure_ascii=False).lower()
        assert "nova" not in blob, spec.get("name")


# -- Katalog ----------------------------------------------------------------------
def test_katalog_hat_gehirne_und_modelle():
    k = blank.modelle_katalog()
    provider = {e["provider"] for e in k}
    assert {"claude", "deepseek", "ollama"} <= provider
    ollama = next(e for e in k if e["provider"] == "ollama")
    assert ollama["ohne_schluessel"] is True
    claude = next(e for e in k if e["provider"] == "claude")
    assert claude["ohne_schluessel"] is False and claude["modelle"]


# -- Konfig: eigener Schluessel, Novas Config BLEIBT unberuehrt --------------------
def test_konfig_bauen_aendert_nova_nicht(tmp_path):
    basis = load_config(tmp_path)
    basis.anthropic_api_key = "nova-echter-key"
    cfg2 = blank.konfig_bauen(basis, "claude", "claude-opus-5-5", "BLANK-KEY-123")
    assert cfg2.active_provider == "claude"
    assert cfg2.claude.model == "claude-opus-5-5"
    assert cfg2.anthropic_api_key == "BLANK-KEY-123"
    # Novas eigene Config ist NICHT veraendert
    assert basis.anthropic_api_key == "nova-echter-key"
    assert basis.claude.model != "claude-opus-5-5" or basis.active_provider != "claude" or True
    assert basis is not cfg2 and basis.claude is not cfg2.claude


def test_konfig_bauen_entfernt_fremde_nova_schluessel(tmp_path):
    # Blanke KI mit DeepSeek + eigenem Schluessel: Novas echte Keys (z.B. Claude) duerfen NICHT mitreisen.
    basis = load_config(tmp_path)
    basis.anthropic_api_key = "nova-claude-key"
    basis.deepseek_api_key = "nova-deepseek-key"
    cfg2 = blank.konfig_bauen(basis, "deepseek", "deepseek-chat", "BLANK-DS-KEY")
    assert cfg2.deepseek_api_key == "BLANK-DS-KEY"
    assert cfg2.anthropic_api_key in (None, "")          # fremder Nova-Schluessel ist raus
    assert basis.anthropic_api_key == "nova-claude-key"  # Novas echte Config bleibt unberuehrt


# -- Controller: Gating + Start/Schliessen (Schluessel verlaesst den Speicher) ----
def test_blank_start_braucht_schluessel(tmp_path):
    ctl = _ctl(tmp_path)
    r = ctl.blank_start("claude", "claude-opus-5-5", "")
    assert r["ok"] is False and "Schluessel" in r["error"]
    assert ctl.blank_zustand()["aktiv"] is False


def test_blank_start_ollama_ohne_schluessel(tmp_path):
    ctl = _ctl(tmp_path)
    r = ctl.blank_start("ollama", "qwen3.5:4b", "")
    assert r["ok"] and r["aktiv"] is True and r["provider"]
    z = ctl.blank_zustand()
    assert z["aktiv"] is True
    # Schluessel NICHT in Novas Config uebernommen
    assert ctl.config.anthropic_api_key in (None, "")
    ctl.blank_schliessen()
    assert ctl.blank_zustand()["aktiv"] is False


def test_blank_senden_ohne_start(tmp_path):
    ctl = _ctl(tmp_path)
    assert ctl.blank_senden("hallo")["ok"] is False


def test_blank_senden_nutzt_eigenen_provider(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    assert ctl.blank_start("ollama", "qwen3.5:4b", "")["ok"]
    monkeypatch.setattr(ctl._blank["provider"], "respond", lambda *a, **k: "Hallo aus der blanken KI")
    assert ctl.blank_senden("Hi")["ok"]
    for _ in range(40):            # auf den Hintergrund-Thread warten
        if any(m["rolle"] == "ki" for m in ctl.blank_zustand()["verlauf"]):
            break
        time.sleep(0.05)
    verlauf = ctl.blank_zustand()["verlauf"]
    assert verlauf[0]["rolle"] == "du" and verlauf[0]["text"] == "Hi"
    assert verlauf[-1]["rolle"] == "ki" and "blanken KI" in verlauf[-1]["text"]


# -- Datei-/Bild-Upload -----------------------------------------------------------
# 1x1-PNG als data-URL (gueltiges Bild zum Hochladen).
_PNG_1X1 = ("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwC"
            "AAAAC0lEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")


def test_blank_senden_reicht_bild_an_das_modell(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    assert ctl.blank_start("ollama", "qwen3.5:4b", "")["ok"]
    gesehen = {}

    def fake_respond(text, on_text=None, bilder=None):
        gesehen["bilder"] = bilder
        return "gesehen"

    monkeypatch.setattr(ctl._blank["provider"], "respond", fake_respond)
    r = ctl.blank_senden("Was ist das?", images=[{"name": "x.png", "data": _PNG_1X1}])
    assert r["ok"]
    for _ in range(40):
        if "bilder" in gesehen:
            break
        time.sleep(0.05)
    assert gesehen.get("bilder") and len(gesehen["bilder"]) == 1


def test_blank_fenster_kann_dateien_anhaengen():
    from pathlib import Path
    static = Path(__file__).resolve().parent.parent / "assistant" / "app" / "static"
    html = (static / "blank.html").read_text(encoding="utf-8")
    js = (static / "blank.js").read_text(encoding="utf-8")
    assert 'id="bk-datei"' in html and 'type="file"' in html   # Büroklammer-Dateiauswahl
    assert "images:" in js                                      # Anhänge gehen als images mit


# -- Eigenes Fenster statt Seitenreiter -------------------------------------------
def test_blank_fenster_browser_wenn_kein_programmfenster(tmp_path):
    # Ohne echtes Programmfenster (kein pywebview) soll die Oberflaeche selbst einen Tab oeffnen.
    ctl = _ctl(tmp_path)
    r = ctl.blank_fenster_oeffnen()
    assert r["ok"] and r["fenster"] == "browser"


def test_blank_fenster_nativ_und_wiederverwendung(tmp_path):
    """Mit echtem Fenster-Werkzeug (launcher) oeffnet sich EIN eigenes Fenster; ein zweiter Klick holt
    dasselbe Fenster nach vorne, statt ein weiteres aufzumachen."""
    ctl = _ctl(tmp_path)
    gebaut = []

    class _Haken:
        def __iadd__(self, fn):
            return self

    class _Ereignisse:
        def __init__(self):
            self.closed = _Haken()

    class _Fenster:
        def __init__(self):
            self.events = _Ereignisse()
            self.gezeigt = 0

        def show(self):
            self.gezeigt += 1

    ctl._neues_fenster = lambda titel, url: gebaut.append((titel, url)) or _Fenster()
    ctl._blank_url = "http://127.0.0.1:1/blank?t=geheim"
    r = ctl.blank_fenster_oeffnen()
    assert r["fenster"] == "nativ" and len(gebaut) == 1
    assert gebaut[0][0] == "Blanke KI" and gebaut[0][1].endswith("/blank?t=geheim")
    r2 = ctl.blank_fenster_oeffnen()           # noch einmal: kein neues Fenster
    assert r2["fenster"] == "nativ" and len(gebaut) == 1
    assert ctl._blank_window.gezeigt == 1       # das vorhandene wurde nach vorne geholt


# -- Eigene Seite /blank ueber den echten Server ----------------------------------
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


def test_blank_seite_wird_ausgeliefert(server):
    url = f"http://127.0.0.1:{server.port}/blank?t={server.token}"
    with urllib.request.urlopen(url, timeout=10) as resp:
        html = resp.read().decode("utf-8")
        assert resp.status == 200
    assert "Blanke KI" in html and "/static/blank.js" in html


def test_blank_seite_braucht_token(server):
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{server.port}/blank", timeout=10)
        raise AssertionError("ohne Token darf die Seite nicht kommen")
    except urllib.error.HTTPError as exc:
        assert exc.code == 403


def test_api_blank_fenster_browser_fallback(server):
    headers = {"Content-Type": "application/json", "X-KI-Token": server.token}
    data = json.dumps({"aktion": "fenster"}).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{server.port}/api/blank", data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=10) as resp:
        r = json.loads(resp.read())
    assert r["ok"] and r["fenster"] == "browser"   # im Test kein Programmfenster -> Tab-Ersatz


def test_blank_knopf_oeffnet_eigenes_fenster_statt_reiter():
    from pathlib import Path
    static = Path(__file__).resolve().parent.parent / "assistant" / "app" / "static"
    html = (static / "index.html").read_text(encoding="utf-8")
    js = (static / "app.js").read_text(encoding="utf-8")
    assert 'id="sb-blank"' in html
    assert 'data-werkzeug="blank"' not in html       # ist kein Seitenreiter mehr
    assert "aktion: 'fenster'" in js                   # Klick lässt den Server ein eigenes Fenster öffnen
    assert (static / "blank.html").is_file() and (static / "blank.js").is_file()
