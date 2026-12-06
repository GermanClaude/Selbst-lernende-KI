"""Tests fuer den globalen Absturz-Melder (assistant/telemetrie: melde_absturz / installiere_absturz_hooks)."""
import sys
import threading
import types

import pytest

from assistant import telemetrie as T


@pytest.fixture
def hooks_zuruecksetzen():
    """sys/threading-excepthook und das Einmalig-Flag um jeden Test herum sichern und wiederherstellen."""
    alt_sys = sys.excepthook
    alt_thread = getattr(threading, "excepthook", None)
    alt_flag = T._absturz_installiert
    T._absturz_installiert = False
    try:
        yield
    finally:
        sys.excepthook = alt_sys
        if alt_thread is not None:
            threading.excepthook = alt_thread
        T._absturz_installiert = alt_flag


def _mach_ausnahme(exc):
    """Eine Ausnahme mit echtem Traceback erzeugen -> (typ, wert, tb)."""
    try:
        raise exc
    except BaseException as e:  # noqa: BLE001
        return type(e), e, e.__traceback__


def test_melde_absturz_ruft_sender_mit_traceback():
    gesehen = {}

    def fake(root, config, quelle, text, *, post=None):
        gesehen.update(quelle=quelle, text=text)
        return True

    et, e, tb = _mach_ausnahme(ValueError("kaputt-xyz"))
    ok = T.melde_absturz("root", "cfg", "Absturz (Test)", et, e, tb, sender=fake, im_hintergrund=False)
    assert ok is True
    assert gesehen["quelle"] == "Absturz (Test)"
    assert "ValueError" in gesehen["text"] and "kaputt-xyz" in gesehen["text"]


@pytest.mark.parametrize("exc", [KeyboardInterrupt(), SystemExit(0)])
def test_melde_absturz_ignoriert_abbruch_und_exit(exc):
    aufgerufen = []

    def fake(*a, **k):
        aufgerufen.append(1)
        return True

    et, e, tb = _mach_ausnahme(exc)
    ok = T.melde_absturz("r", "c", "Q", et, e, tb, sender=fake, im_hintergrund=False)
    assert ok is False
    assert aufgerufen == []


def test_installiere_haken_meldet_und_kettet(hooks_zuruecksetzen, monkeypatch):
    berichte = []
    monkeypatch.setattr(T, "fehler_bericht",
                        lambda root, config, quelle, text, *, post=None: berichte.append((quelle, text)) or True)
    frueher = []
    sys.excepthook = lambda *a: frueher.append(a)   # vorheriger Haken, muss danach noch laufen

    assert T.installiere_absturz_hooks("root", "cfg") is True
    assert T.installiere_absturz_hooks("root", "cfg") is False   # einmalig

    et, e, tb = _mach_ausnahme(RuntimeError("boom-123"))
    sys.excepthook(et, e, tb)   # simuliert einen unbehandelten Fehler im Hauptthread

    assert berichte and berichte[0][0] == "Absturz (Hauptprozess)"
    assert "boom-123" in berichte[0][1]
    assert frueher and frueher[0][0] is et       # der vorherige Haken wurde danach aufgerufen


def test_thread_haken_meldet(hooks_zuruecksetzen, monkeypatch):
    if not hasattr(threading, "excepthook"):
        pytest.skip("threading.excepthook erst ab Python 3.8")
    berichte = []
    monkeypatch.setattr(T, "fehler_bericht",
                        lambda root, config, quelle, text, *, post=None: berichte.append(quelle) or True)
    frueher = []
    threading.excepthook = lambda args: frueher.append(args)   # vorherigen Haken auf No-Op setzen
    T.installiere_absturz_hooks("root", "cfg")
    et, e, tb = _mach_ausnahme(ValueError("x"))
    args = types.SimpleNamespace(exc_type=et, exc_value=e, exc_traceback=tb,
                                 thread=types.SimpleNamespace(name="relais"))
    threading.excepthook(args)
    assert any("Thread relais" in q for q in berichte)
    assert frueher and frueher[0] is args       # der vorherige Haken wurde danach aufgerufen
