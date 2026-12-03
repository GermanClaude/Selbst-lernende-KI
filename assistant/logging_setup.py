"""Zentrale Logging-Konfiguration."""
from __future__ import annotations

import logging
from pathlib import Path


def _schwaerze(text: str) -> str:
    try:
        from .geheimnisse import verschleiere, werte_schwaerzen
        return werte_schwaerzen(verschleiere(text))
    except Exception:  # noqa: BLE001 - ein Filterfehler darf das Logging nie abwuergen
        return text


class _GeheimnisFilter(logging.Filter):
    """Schwaerzt Schluessel/Passwoerter/Tokens, BEVOR sie in die Log-Datei geschrieben werden
    (Auftrag 10, S2). Gilt fuer ALLE Stufen - auch im Entwickler-/Owner-Modus, denn hier geht es um
    den Schutz Dritter, deren Geheimnisse sonst im Protokoll landen koennten."""

    def filter(self, record: logging.LogRecord) -> bool:  # noqa: A003
        try:
            nachricht = record.getMessage()
            sauber = _schwaerze(nachricht)
            if sauber != nachricht:
                record.msg = sauber
                record.args = ()
        except Exception:  # noqa: BLE001 - ein Filterfehler darf das Logging nie abwuergen
            pass
        return True


class _GeheimnisFormatter(logging.Formatter):
    """Schwaerzt Geheimnisse im FERTIG formatierten Satz - inklusive Traceback (exc_info) und stack_info,
    nicht nur in der Nachricht. Sonst landet z.B. ein Schluessel in einer URL aus einem Traceback
    (logger.exception / Provider-Fehler) ungeschwaerzt in ki.log."""

    def format(self, record: logging.LogRecord) -> str:
        return _schwaerze(super().format(record))


def setup_logging(log_dir: str | Path = "logs", level: int = logging.INFO) -> logging.Logger:
    """Richtet Datei- und Konsolen-Logging ein und gibt den Haupt-Logger zurueck."""
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("ki")
    logger.setLevel(level)
    logger.handlers.clear()

    fmt = _GeheimnisFormatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    geheim_filter = _GeheimnisFilter()
    file_handler = logging.FileHandler(log_path / "ki.log", encoding="utf-8")
    file_handler.setFormatter(fmt)
    file_handler.setLevel(level)
    file_handler.addFilter(geheim_filter)   # S2: keine Geheimnisse in die Log-Datei
    logger.addHandler(file_handler)

    # Auf der Konsole nur Warnungen/Fehler, damit der Chat sauber bleibt.
    console = logging.StreamHandler()
    console.setFormatter(_GeheimnisFormatter("[%(levelname)s] %(message)s"))
    console.setLevel(logging.WARNING)
    console.addFilter(geheim_filter)
    logger.addHandler(console)

    logger.propagate = False
    # Fehler des App-Fensters (pywebview) mit in die Datei - sonst unsichtbar.
    webview_log = logging.getLogger("pywebview")
    webview_log.setLevel(logging.INFO)
    webview_log.addHandler(file_handler)
    return logger


def get_logger(name: str = "ki") -> logging.Logger:
    return logging.getLogger(name)
