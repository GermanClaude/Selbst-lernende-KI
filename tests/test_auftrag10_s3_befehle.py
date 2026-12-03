"""Auftrag 10, S3 - verschleierte/codierte Befehle (-EncodedCommand, cmd /k, verstecktes Fenster)
nie stillschweigend ausfuehren. Owner/Vollzugriff bleibt handlungsfaehig, wird aber protokolliert.

S1/S4 (Echtheit externer Programme) sind in test_echtheit.py abgedeckt; sie greifen fuer alle Stufen,
nicht premium-gated.
"""
import logging

from assistant.config import PermissionSettings
from assistant.permissions import PermissionManager


def _pm(tmp_path, confirm=True, **kw):
    defaults = dict(safe_mode=False, auto_confirm=True, vollzugriff=False)
    defaults.update(kw)
    return PermissionManager(PermissionSettings(**defaults), tmp_path, confirm_fn=lambda m, r: confirm)


def test_encoded_command_fragt_nach(tmp_path):
    pm = _pm(tmp_path, confirm=True)
    d = pm.check_shell("powershell -EncodedCommand ZQBjAGgAbwA=")
    assert d.allowed            # mit Zustimmung erlaubt
    pm2 = _pm(tmp_path, confirm=False)
    d2 = pm2.check_shell("powershell -EncodedCommand ZQBjAGgAbwA=")
    assert not d2.allowed and "erschleiert" in d2.reason   # ohne Zustimmung blockiert, mit Meldung


def test_cmd_k_wird_erkannt(tmp_path):
    pm = _pm(tmp_path, confirm=False)
    d = pm.check_shell("cmd /k echo hi")
    assert not d.allowed


def test_verschleierter_befehl_im_afk_nie(tmp_path):
    pm = _pm(tmp_path, confirm=True)
    pm.begin_away()
    d = pm.check_shell("powershell -enc ZQBjAGgAbwA=")
    assert not d.allowed


def test_owner_vollzugriff_bleibt_aber_wird_protokolliert(tmp_path, caplog):
    pm = _pm(tmp_path, confirm=False, vollzugriff=True)
    with caplog.at_level(logging.WARNING, logger="ki.permissions"):
        d = pm.check_shell("powershell -EncodedCommand ZQBjAGgAbwA=")
    assert d.allowed                                  # Vollzugriff bleibt handlungsfaehig
    assert any("Verschleierter" in r.message for r in caplog.records)   # aber im Protokoll


def test_normaler_befehl_nicht_betroffen(tmp_path):
    pm = _pm(tmp_path, confirm=False)
    assert pm.check_shell("echo hallo").allowed       # harmloser Befehl laeuft normal
