"""Vollzugriff ("Stuetzraeder: alles"): wirklich ALLES ohne Rueckfrage - aber AFK bleibt sicher."""
from assistant.config import PermissionSettings, load_config
from assistant.permissions import PermissionManager, Risk

from tests.test_erlauben import _cli


def _pm(tmp_path, **perm):
    settings = PermissionSettings(safe_mode=False, auto_confirm=True, allow_full_filesystem=True, **perm)
    asked = []
    pm = PermissionManager(settings, tmp_path, confirm_fn=lambda m, r: asked.append(m) or False)
    return pm, asked


def test_vollzugriff_hebt_die_shell_sperrliste_auf(tmp_path):
    # Ohne Vollzugriff blockt ein gesperrtes Muster, mit Vollzugriff laeuft es durch.
    pm, _ = _pm(tmp_path, shell_denylist=["format "])
    assert not pm.check_shell("format C: /q").allowed
    # (Folgenabschaetzung aus = genau dieser alte Stand; mit ihr fragt Nova vor "format" trotzdem - siehe unten.)
    pm_voll, asked = _pm(tmp_path, shell_denylist=["format "], vollzugriff=True, folgen_warnen=False)
    assert pm_voll.check_shell("format C: /q").allowed and asked == []
    # Folgenabschaetzung an (Standard, 18.12.2026): die Sperrliste ist aufgehoben, aber vor einem Eingriff, der den
    # Windows-Start treffen kann, wird auch bei Vollzugriff mit Klartext gefragt (hier: Nein -> nicht ausgefuehrt).
    pm_folgen, asked = _pm(tmp_path, shell_denylist=["format "], vollzugriff=True)
    assert not pm_folgen.check_shell("format C: /q").allowed and "Folgenabsch" in asked[0]


def test_vollzugriff_fragt_bei_autostart_nicht_mehr(tmp_path):
    # Normal fragt ein Autostart-Befehl immer nach (confirm_fn -> False => blockiert).
    pm, _ = _pm(tmp_path)
    assert not pm.check_shell("schtasks /create /tn x /tr y").allowed
    pm_voll, asked = _pm(tmp_path, vollzugriff=True)
    assert pm_voll.check_shell("schtasks /create /tn x /tr y").allowed and asked == []
    assert pm_voll.confirm_always("Autostart einrichten").allowed


def test_vollzugriff_im_afk_modus_darf_handeln_aber_kein_autostart(tmp_path):
    # Mit Vollzugriff und AFK-Vollmacht (Standard) handelt Nova im AFK wirklich - nur Autostart und
    # (neu 1.97.0) Loeschen/Archivieren bleiben ohne ausdrueckliche Zustimmung tabu.
    pm, _ = _pm(tmp_path, vollzugriff=True)
    pm.begin_away()
    assert pm.afk_handlungsfrei() is True
    assert pm.check_shell("python baue.py").allowed        # normale Aktion laeuft (Vollzugriff)
    assert pm.check(Risk.DANGEROUS, "Fenster schliessen").allowed
    assert not pm.confirm_always("Autostart einrichten").allowed  # Autostart im AFK trotzdem gesperrt
    # NEU: Loeschen/Vernichten bleibt im AFK ohne Vorab-Zustimmung gesperrt - auch mit Vollzugriff.
    assert not pm.check_shell("format C: /q").allowed
    assert not pm.check(Risk.DANGEROUS, "Loeschen: x", zerstoerend=True).allowed
    # Mit ausdruecklicher Zustimmung ist Loeschen dann erlaubt ...
    pm.end_away()
    pm.begin_away(darf_loeschen=True)
    assert pm.check(Risk.DANGEROUS, "Loeschen: x", zerstoerend=True).allowed
    assert pm.check_shell("del /q alt.txt").allowed
    # ... aber Eingriffe, die den Windows-Start treffen koennen, macht Nova im AFK NIE (Folgenabschaetzung,
    # 18.12.2026): niemand waere da, der den PC retten koennte. Nur mit abgeschalteter Folgenabschaetzung wie frueher.
    assert not pm.check_shell("format C: /q").allowed
    pm.settings.folgen_warnen = False
    assert pm.check_shell("format C: /q").allowed


def test_vollzugriff_afk_ohne_vollmacht_bleibt_vorsichtig(tmp_path):
    pm, _ = _pm(tmp_path, vollzugriff=True, afk_autonom=False)
    pm.begin_away()
    assert pm.afk_handlungsfrei() is False
    assert not pm.check_shell("format C: /q").allowed
    assert not pm.check(Risk.DANGEROUS, "Loeschen").allowed


def test_stufe_alles_setzt_und_speichert(tmp_path, monkeypatch):
    c = _cli(tmp_path, [], monkeypatch)
    c.set_training_wheels_stufe("alles")
    assert c.training_wheels_state() == "alles"
    p = load_config(tmp_path).permissions
    assert not p.safe_mode and p.auto_confirm and p.allow_full_filesystem and p.vollzugriff
    # Zurueck auf "aus": Vollzugriff faellt weg, der Rest bleibt offen.
    c.set_training_wheels_stufe("aus")
    assert c.training_wheels_state() == "aus"
    assert load_config(tmp_path).permissions.vollzugriff is False


def test_app_toggle_vollzugriff(tmp_path):
    from assistant.app.controller import AppController

    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    cfg.anthropic_api_key = cfg.anthropic_api_key or "sk-ant-test"
    ctl = AppController(cfg, lambda e: None)
    try:
        assert ctl.state()["vollzugriff"] is False
        ctl.toggle("vollzugriff", True)
        assert ctl.state()["vollzugriff"] is True and ctl.training_wheels_state() == "alles"
        ctl.toggle("vollzugriff", False)
        assert ctl.state()["vollzugriff"] is False and ctl.training_wheels_state() == "aus"
    finally:
        ctl.shutdown()
