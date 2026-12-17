"""Offline-Gehirn (Wunschliste 5): Nova arbeitet ohne Internet mit einem lokalen Modell weiter.

Faellt das Internet weg, scheitert jede Runde am Cloud-Gehirn (Claude, ChatGPT ...). Dann prueft Nova kurz, ob
wirklich das Netz fehlt (nicht nur ein Anbieter), und springt auf ein lokales Gehirn um, das auf diesem PC laeuft
(Ollama mit mindestens einem Modell, sonst Strata). Ist das Netz wieder da, geht es beim naechsten Mal zurueck zum
gewohnten Gehirn. Die gespeicherte Einstellung bleibt dabei unveraendert.

Einstellung conversation.offline_gehirn: "auto" (Standard) oder "aus".
Alle Netz-/Dienst-Pruefungen sind einspeisbar; im Testlauf wird nie ins Netz gegangen.
"""
from __future__ import annotations

import socket
import threading
import time
from typing import Callable

# Wohin "ist Internet da?" kurz anklopft (nur TCP-Verbindungsaufbau, keine Daten). Zwei unabhaengige Betreiber.
PRUEF_ZIELE = (("1.1.1.1", 443), ("8.8.8.8", 53))
PRUEF_TIMEOUT = 1.0
CACHE_S = 15.0
LOKALE = ("ollama", "strata")

_lock = threading.Lock()
_stand: dict = {"zeit": 0.0, "da": True}


def internet_da(verbinden: Callable | None = None, jetzt: Callable[[], float] = time.monotonic,
                cache: bool = True) -> bool:
    """True, wenn mindestens ein bekanntes Ziel erreichbar ist (Ergebnis 15 s gemerkt)."""
    if verbinden is None:
        from .feedback import testlauf_ohne_netz

        if testlauf_ohne_netz():
            return True              # Tests gehen nie ins Netz
        verbinden = socket.create_connection
    t = jetzt()
    with _lock:
        if cache and t - _stand["zeit"] < CACHE_S:
            return bool(_stand["da"])
    da = False
    for host, port in PRUEF_ZIELE:
        try:
            s = verbinden((host, port), PRUEF_TIMEOUT)
            try:
                s.close()
            except Exception:  # noqa: BLE001
                pass
            da = True
            break
        except OSError:
            continue
    with _lock:
        _stand.update(zeit=t, da=da)
    return da


def vergessen() -> None:
    with _lock:
        _stand.update(zeit=0.0, da=True)


def an(config) -> bool:
    return str(getattr(getattr(config, "conversation", None), "offline_gehirn", "auto") or "auto").lower() != "aus"


def lokales_gehirn(config, ollama_status: Callable | None = None, strata_bereit: Callable | None = None) -> str | None:
    """Welches lokale Gehirn ist jetzt einsatzbereit? 'ollama' (laeuft + hat ein Modell), sonst 'strata', sonst None."""
    try:
        if ollama_status is None:
            from . import ollama

            ollama_status = ollama.status
        st = ollama_status(config) or {}
        if st.get("laeuft") and st.get("modelle"):
            return "ollama"
    except Exception:  # noqa: BLE001
        pass
    try:
        if strata_bereit is None:
            from . import strata_dienst

            def strata_bereit(cfg):
                return strata_dienst.laeuft(cfg.project_root)
        if callable(strata_bereit) and strata_bereit(config):
            return "strata"
    except Exception:  # noqa: BLE001
        pass
    return None


def modell_fuer_ollama(config, ollama_status: Callable | None = None) -> str:
    """Ist das eingestellte Ollama-Modell nicht da, das erste vorhandene nehmen (sonst scheitert der Wechsel)."""
    try:
        if ollama_status is None:
            from . import ollama

            ollama_status = ollama.status
        st = ollama_status(config) or {}
        if st.get("modell_da"):
            return str(st.get("modell") or "")
        modelle = [m.get("name") for m in st.get("modelle") or [] if m.get("name")]
        return str(modelle[0]) if modelle else ""
    except Exception:  # noqa: BLE001
        return ""
