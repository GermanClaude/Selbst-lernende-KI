"""Grosse Dateien beim ersten Gebrauch laden: mit Fortschritt, Pruefsumme und ohne halbe Dateien.

Genutzt fuer Dinge, die bewusst NICHT in der exe stecken (zu gross, eigene Lizenz): die GPU-Bibliothek fuer
Whisper (cuBLAS) und Novas eigene Stimme (Piper-Motor + Stimm-Modell).

- Es wird erst in '<ziel>.teil' geschrieben und nur bei passender Groesse/SHA-256 umbenannt - ein
  abgebrochener Download hinterlaesst nie eine kaputte Datei, die spaeter geladen wuerde.
- fortschritt(name, geladen_bytes, gesamt_bytes) etwa einmal pro Sekunde (und am Ende).
- urlopen ist fuer Tests ersetzbar (dann ohne Netz).
"""
from __future__ import annotations

import hashlib
import time
import urllib.request
from pathlib import Path

from .logging_setup import get_logger

logger = get_logger()

_BLOCK = 1 << 20
_AGENT = "Nova-Downloader"


class LadeFehler(RuntimeError):
    """Download ging nicht (Netz, Pruefsumme, Groesse) - mit verstaendlicher Meldung."""


def sha256_datei(pfad: Path) -> str:
    h = hashlib.sha256()
    with open(pfad, "rb") as f:
        for brocken in iter(lambda: f.read(_BLOCK), b""):
            h.update(brocken)
    return h.hexdigest()


def datei_ok(pfad: Path, sha256: str | None = None, groesse: int | None = None) -> bool:
    """Liegt die Datei vollstaendig da (Groesse/Pruefsumme passen, falls angegeben)?"""
    try:
        if not pfad.is_file():
            return False
        if groesse is not None and pfad.stat().st_size != groesse:
            return False
        return not sha256 or sha256_datei(pfad) == sha256.lower()
    except OSError:
        return False


def laden(url: str, ziel: Path, sha256: str | None = None, groesse: int | None = None, fortschritt=None,
          urlopen=None, timeout: float = 60.0) -> Path:
    """Laedt url nach ziel (falls nicht schon richtig da). Wirft LadeFehler."""
    ziel = Path(ziel)
    if datei_ok(ziel, sha256, groesse):
        return ziel
    ziel.parent.mkdir(parents=True, exist_ok=True)
    teil = ziel.with_name(ziel.name + ".teil")
    oeffnen = urlopen or urllib.request.urlopen
    h = hashlib.sha256()
    geladen = 0
    letzte = 0.0
    try:
        req = urllib.request.Request(url, headers={"User-Agent": _AGENT})
        with oeffnen(req, timeout=timeout) as antwort:
            gesamt = int(getattr(antwort, "headers", {}).get("Content-Length") or 0) or (groesse or 0)
            with open(teil, "wb") as f:
                while True:
                    brocken = antwort.read(_BLOCK)
                    if not brocken:
                        break
                    f.write(brocken)
                    h.update(brocken)
                    geladen += len(brocken)
                    jetzt = time.monotonic()
                    if fortschritt and jetzt - letzte >= 1.0:
                        letzte = jetzt
                        fortschritt(ziel.name, geladen, gesamt)
    except LadeFehler:
        raise
    except Exception as exc:  # noqa: BLE001 - Netz weg, Server-Fehler ...
        teil.unlink(missing_ok=True)
        raise LadeFehler(f"Download von {ziel.name} ging nicht ({type(exc).__name__}: {exc}).") from exc
    if groesse is not None and geladen != groesse:
        teil.unlink(missing_ok=True)
        raise LadeFehler(f"{ziel.name} kam unvollstaendig an ({geladen} statt {groesse} Bytes).")
    if sha256 and h.hexdigest() != sha256.lower():
        teil.unlink(missing_ok=True)
        raise LadeFehler(f"{ziel.name}: Pruefsumme passt nicht - die Datei wurde verworfen (beschaedigt oder "
                         "veraendert).")
    teil.replace(ziel)
    if fortschritt:
        fortschritt(ziel.name, geladen, geladen)
    return ziel


def mb(n_bytes: int) -> str:
    """Bytes -> '553 MB' (fuer Meldungen)."""
    return f"{round(n_bytes / 1_000_000):d} MB"
