"""Waechter/Ausloeser (Roadmap CZ, Stufe 1): Nova beobachtet + MELDET (kein Senden/Anrufen).
Die reine Logik (welche Regel feuert, Cooldown) + die Controller-Verdrahtung (melden + Protokoll)."""
from assistant import waechter as W
from assistant.app.controller import AppController
from assistant.config import load_config


def _ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda *_: None)


# -- Reine Bedingungen -----------------------------------------------------------
def test_feuert_bedingungen():
    assert W.feuert({"typ": "cpu", "schwelle": 90, "aktiv": True}, {"cpu": 95})
    assert not W.feuert({"typ": "cpu", "schwelle": 90, "aktiv": True}, {"cpu": 40})
    assert W.feuert({"typ": "ram", "schwelle": 80, "aktiv": True}, {"ram": 85})
    # Akku: unter Grenze UND nicht am Netz
    assert W.feuert({"typ": "akku", "schwelle": 20, "aktiv": True}, {"akku": 12, "am_netz": False})
    assert not W.feuert({"typ": "akku", "schwelle": 20, "aktiv": True}, {"akku": 12, "am_netz": True})
    assert W.feuert({"typ": "speicher", "schwelle": 10, "aktiv": True}, {"speicher_gb": 4})
    assert W.feuert({"typ": "neue_exe", "aktiv": True}, {"neue_exe": ["böse.exe"]})
    assert not W.feuert({"typ": "neue_exe", "aktiv": True}, {"neue_exe": []})
    assert W.feuert({"typ": "prozess", "wert": "Chrome.exe", "aktiv": True}, {"prozesse": {"chrome.exe"}})
    # inaktive Regel feuert nie
    assert not W.feuert({"typ": "cpu", "schwelle": 10, "aktiv": False}, {"cpu": 99})


def test_neue_ausloeser_typen():
    # akku_voll: voll UND noch am Netz -> Ladegeraet ziehen
    assert W.feuert({"typ": "akku_voll", "schwelle": 80, "aktiv": True}, {"akku": 95, "am_netz": True})
    assert not W.feuert({"typ": "akku_voll", "schwelle": 80, "aktiv": True}, {"akku": 95, "am_netz": False})
    assert not W.feuert({"typ": "akku_voll", "schwelle": 80, "aktiv": True}, {"akku": 60, "am_netz": True})
    # prozess_weg: Prozess fehlt in der (nicht-leeren) Liste
    assert W.feuert({"typ": "prozess_weg", "wert": "Backup.exe", "aktiv": True},
                    {"prozesse": {"chrome.exe", "explorer.exe"}})
    assert not W.feuert({"typ": "prozess_weg", "wert": "Backup.exe", "aktiv": True},
                        {"prozesse": {"backup.exe", "chrome.exe"}})
    # leere/fehlende Prozessliste = Lesefehler -> KEIN Fehlalarm
    assert not W.feuert({"typ": "prozess_weg", "wert": "Backup.exe", "aktiv": True}, {"prozesse": set()})
    assert not W.feuert({"typ": "prozess_weg", "wert": "Backup.exe", "aktiv": True}, {})
    # beide in der UI-Typliste und per hinzufuegen anlegbar
    assert {"akku_voll", "prozess_weg"} <= set(W.TYPEN)


def test_pruefen_mit_cooldown():
    regeln = [{"id": "a", "typ": "cpu", "schwelle": 90, "aktiv": True, "cooldown_min": 30, "letzte": 0}]
    jetzt = 1_000_000.0
    assert [g["id"] for g in W.pruefen(regeln, {"cpu": 95}, jetzt)] == ["a"]
    regeln[0]["letzte"] = jetzt          # gerade gefeuert
    assert W.pruefen(regeln, {"cpu": 95}, jetzt + 60) == []            # innerhalb Cooldown: nichts
    assert [g["id"] for g in W.pruefen(regeln, {"cpu": 95}, jetzt + 31 * 60)] == ["a"]  # danach wieder


# -- CRUD ------------------------------------------------------------------------
def test_crud(tmp_path):
    assert W.an_ist(tmp_path) is False
    r = W.hinzufuegen(tmp_path, "cpu", 80)
    assert r["typ"] == "cpu" and r["schwelle"] == 80 and r["aktiv"] is True
    assert W.hinzufuegen(tmp_path, "gibtsnicht") == {}        # unbekannter Typ
    z = W.zustand(tmp_path)
    assert len(z["regeln"]) == 1 and z["typen"]               # Typ-Infos fuer die UI dabei
    W.umschalten(tmp_path, r["id"])
    assert W.zustand(tmp_path)["regeln"][0]["aktiv"] is False
    assert W.entfernen(tmp_path, r["id"]) == 1
    assert W.zustand(tmp_path)["regeln"] == []


# -- Controller: pruefen -> melden + Protokoll -----------------------------------
def test_tick_meldet_und_merkt(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    root = ctl.config.project_root
    W.an_setzen(root, True)
    regel = W.hinzufuegen(root, "cpu", 90)
    monkeypatch.setattr(ctl, "_waechter_snapshot", lambda: {"cpu": 97, "neue_exe": []})
    ctl._waechter_tick()
    z = W.zustand(root)
    assert z["alarme"] and "CPU" in z["alarme"][-1]["text"]
    # Cooldown: gleich nochmal -> kein zweiter Alarm
    n = len(z["alarme"])
    ctl._waechter_tick()
    assert len(W.zustand(root)["alarme"]) == n


def test_aus_meldet_nicht(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    root = ctl.config.project_root
    W.an_setzen(root, False)
    W.hinzufuegen(root, "cpu", 10)
    monkeypatch.setattr(ctl, "_waechter_snapshot", lambda: {"cpu": 99, "neue_exe": []})
    ctl._waechter_tick()
    assert W.zustand(root)["alarme"] == []     # aus = keine Meldung


def test_controller_aktionen(tmp_path):
    ctl = _ctl(tmp_path)
    assert ctl.waechter_aktion({"aktion": "an"})["an"] is True
    r = ctl.waechter_aktion({"aktion": "hinzufuegen", "typ": "akku", "schwelle": 15})
    assert any(g["typ"] == "akku" for g in r["regeln"])
    rid = r["regeln"][0]["id"]
    assert ctl.waechter_aktion({"aktion": "entfernen", "id": rid})["regeln"] == []
    assert ctl.waechter_aktion({"aktion": "aus"})["an"] is False


# -- Gekoppelte Aktion (freigabepflichtiger Vorschlag) ---------------------------
def test_gekoppelte_aktion_wird_gespeichert_und_gemeldet(tmp_path):
    r = W.hinzufuegen(tmp_path, "cpu", 90, aktion="schließ Chrome")
    assert r["aktion"] == "schließ Chrome"
    gef = W.pruefen([r], {"cpu": 95})
    assert gef and gef[0]["aktion"] == "schließ Chrome"
    # ohne Aktion bleibt das Feld leer (nicht None) - keine Ueberraschung in der UI
    r2 = W.hinzufuegen(tmp_path, "ram", 90)
    assert r2["aktion"] == ""


def test_controller_hinzufuegen_mit_auftrag_nicht_mit_operation_verwechselt(tmp_path):
    # 'aktion' ist die Operation ('hinzufuegen'); die gekoppelte Aktion kommt als 'auftrag' - darf
    # NICHT mit 'hinzufuegen' befuellt werden.
    ctl = _ctl(tmp_path)
    r = ctl.waechter_aktion({"aktion": "hinzufuegen", "typ": "cpu", "schwelle": 80,
                             "auftrag": "räum den Arbeitsspeicher auf"})
    regel = next(g for g in r["regeln"] if g["typ"] == "cpu")
    assert regel["aktion"] == "räum den Arbeitsspeicher auf"


def test_tick_schlaegt_aktion_nur_vor_fuehrt_sie_nicht_aus(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    root = ctl.config.project_root
    W.an_setzen(root, True)
    W.hinzufuegen(root, "cpu", 90, aktion="schließ Chrome")
    monkeypatch.setattr(ctl, "_waechter_snapshot", lambda: {"cpu": 97, "neue_exe": []})
    # Sicherheitsnachweis: der Waechter-Tick darf NIE von selbst etwas ausfuehren (kein submit).
    gestartet = []
    monkeypatch.setattr(ctl, "submit", lambda *a, **k: gestartet.append(a))
    ctl._waechter_tick()
    letzter = W.zustand(root)["alarme"][-1]["text"]
    assert "Vorgeschlagene Aktion" in letzter and "schließ Chrome" in letzter
    assert gestartet == []     # nichts wurde unbeaufsichtigt ausgefuehrt
