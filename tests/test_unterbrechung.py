"""Weitermachen nach einem Update-Neustart: Marke "Aufgabe laeuft" + Angebot beim naechsten Start.

Nichts laeuft von selbst weiter - beim Start erscheint nur eine Karte mit Knopf "Weitermachen". Offline.
"""
import json
import time

from assistant import __version__
from assistant import unterbrechung as U
from assistant.app.controller import AppController
from assistant.config import load_config


def _ctl(tmp_path, events=None):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    cfg.anthropic_api_key = cfg.anthropic_api_key or "sk-ant-test-schluessel"   # sonst nur Schluessel-Hinweis
    return AppController(cfg, (events.append if events is not None else (lambda *_: None)))


# -- Reine Dateilogik ---------------------------------------------------------------------------
def test_beginnen_beenden_abholen(tmp_path):
    U.beginnen(tmp_path, "  Bau mir\neine Website  ", "1.0.0", gespraech="g1")
    assert U.laeuft(tmp_path)
    U.beenden(tmp_path)
    assert not U.laeuft(tmp_path) and U.abholen(tmp_path, "1.0.0") is None


def test_abholen_erkennt_update_und_ist_einmalig(tmp_path):
    U.beginnen(tmp_path, "Bau mir eine Website", "1.0.0")
    info = U.abholen(tmp_path, "1.1.0")
    assert info["auftrag"] == "Bau mir eine Website" and info["grund"] == "update"
    assert U.abholen(tmp_path, "1.1.0") is None              # nur einmal anbieten
    U.beginnen(tmp_path, "Noch was", "1.1.0")
    assert U.abholen(tmp_path, "1.1.0")["grund"] == "neustart"


def test_alte_leere_und_kaputte_marken_werden_nicht_angeboten(tmp_path):
    U.beginnen(tmp_path, "", "1.0.0")
    assert not U.laeuft(tmp_path)
    U.beginnen(tmp_path, "alt", "1.0.0")
    assert U.abholen(tmp_path, "1.0.0", jetzt=time.time() + U.MAX_ALTER_S + 10) is None
    pfad = tmp_path / "data" / U.DATEI
    pfad.write_text("{kaputt", encoding="utf-8")
    assert U.abholen(tmp_path) is None and not pfad.exists()


def test_langer_auftrag_wird_gekuerzt(tmp_path):
    U.beginnen(tmp_path, "x" * 5000, "1")
    gespeichert = json.loads((tmp_path / "data" / U.DATEI).read_text(encoding="utf-8"))
    assert len(gespeichert["auftrag"]) <= U.MAX_AUFTRAG + 3


def test_nachricht_laesst_die_worte_des_menschen_unveraendert():
    info = {"auftrag": "Schreib fuer Uebermorgen", "grund": "update"}
    text = U.nachricht(info, text_fn=lambda t: t.replace("aufgehoert", "aufgehört"))
    assert "aufgehört" in text and '"Schreib fuer Uebermorgen"' in text and "das Update" in text


# -- Controller -----------------------------------------------------------------------------------
def test_normale_aufgabe_raeumt_die_marke_wieder_weg(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    root = ctl.config.project_root
    gesehen = []
    monkeypatch.setattr(ctl, "_answer", lambda *a, **k: gesehen.append(U.laeuft(root)))
    ctl.busy = True
    ctl._work("Bitte räum den Ordner auf")
    assert gesehen == [True]                     # waehrend der Aufgabe liegt die Marke
    assert not U.laeuft(root)                    # danach ist sie weg


def test_befehle_setzen_keine_marke(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    monkeypatch.setattr(ctl, "_command", lambda text: None)
    ctl.busy = True
    ctl._work("/hilfe")
    assert not U.laeuft(ctl.config.project_root)


def test_neustart_mitten_in_der_aufgabe_behaelt_die_marke(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    neben = _ctl(tmp_path)                       # eine Neben-Spur loest das Update aus
    neben.primary = False
    root = ctl.config.project_root
    monkeypatch.setattr(neben.updater, "restart_exe", lambda *a, **k: None)

    def antwort(*a, **k):
        neben._restart("exe")                    # Update-Neustart, ausgeloest in der ANDEREN Spur
    monkeypatch.setattr(ctl, "_answer", antwort)
    try:
        ctl.busy = True
        ctl._work("Lade die Fotos hoch")
        assert U.laeuft(root)
        monkeypatch.setattr(ctl, "_shutdown", lambda: None)
        ctl.shutdown()                           # das Schliessen beim Neustart laesst die Marke liegen
        assert U.laeuft(root)
    finally:
        U.neustart_markieren(False)


def test_gescheiterter_neustart_raeumt_den_merker_weg(tmp_path, monkeypatch):
    from assistant.updater import UpdateError

    ctl = _ctl(tmp_path)

    def kaputt(*a, **k):
        raise UpdateError("vom Virenscanner entfernt")
    monkeypatch.setattr(ctl.updater, "restart_exe", kaputt)
    try:
        assert ctl._restart("exe") is False
        assert not U.neustart_laeuft()
    finally:
        U.neustart_markieren(False)


def test_fenster_schliessen_ist_gewollt_kein_angebot(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    U.beginnen(ctl.config.project_root, "irgendwas", __version__)
    monkeypatch.setattr(ctl, "_shutdown", lambda: None)
    ctl.shutdown()
    assert not U.laeuft(ctl.config.project_root)


def test_start_bietet_weitermachen_nur_an(tmp_path, monkeypatch):
    U.beginnen(tmp_path, "Bau mir eine Website für den Verein", "0.0.1")
    events = []
    ctl = _ctl(tmp_path, events)
    gestartet = []
    monkeypatch.setattr(ctl, "submit", lambda *a, **k: gestartet.append(a))
    monkeypatch.setattr(ctl, "send", lambda *a, **k: gestartet.append(a))
    ctl._unterbrechung_anbieten()
    karte = [e for e in events if e.get("type") == "notice"][-1]
    assert "Update" in karte["text"] and "Verein" in karte["text"]
    assert karte["knopf"]["label"] == "Weitermachen"
    assert '"Bau mir eine Website für den Verein"' in karte["knopf"]["nachricht"]
    assert "aufgehört" in karte["knopf"]["nachricht"]
    assert gestartet == []                       # nichts laeuft von selbst
    assert not U.laeuft(tmp_path)
    n = len(events)
    ctl._unterbrechung_anbieten()                # zweiter Start: kein zweites Angebot
    assert len(events) == n


def test_startup_ruft_das_angebot_auf():
    import inspect

    quelle = inspect.getsource(AppController.startup)
    assert "self._unterbrechung_anbieten()" in quelle
