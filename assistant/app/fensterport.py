"""Gleichbleibende Fenster-Adresse (Port) fuer die App.

Das App-Fenster zeigt die Oberflaeche ueber einen lokalen Server
(http://127.0.0.1:<port>). Der Browser-Unterbau (WebView2) merkt sich
Einstellungen wie Design-Vorlage, Hell/Dunkel und App-Stil PRO ADRESSE
(localStorage ist pro Herkunft = Schema+Host+Port). Bekaeme das Fenster bei
jedem Start einen zufaelligen neuen Port, waere die Adresse jedes Mal anders -
und alles Gemerkte weg (genau das Problem: nach einem Neustart war das Design
wieder zurueckgesetzt). Darum nehmen wir moeglichst immer DENSELBEN Port wie
beim letzten Mal und halten ihn in data/app-port fest.

Ist der gemerkte Port gerade belegt (z.B. ein zweites Fenster laeuft schon),
nimmt das Betriebssystem einen freien (Port 0) - dann gehen die Einstellungen
dieses eine Mal verloren, danach stabilisiert es sich wieder.
"""
from __future__ import annotations

from pathlib import Path

from ..logging_setup import get_logger

logger = get_logger()

_MIN_PORT = 1024
_MAX_PORT = 65535


def port_datei(root) -> Path:
    """Wo der zuletzt genutzte Fenster-Port steht (Nutzerdaten, bleibt bei Updates)."""
    return Path(root) / "data" / "app-port"


def gemerkter_port(root) -> int:
    """Der zuletzt genutzte Fenster-Port - 0, wenn keiner gemerkt oder er ungueltig ist."""
    try:
        wert = int(port_datei(root).read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return 0
    return wert if _MIN_PORT <= wert <= _MAX_PORT else 0


def port_merken(root, port) -> None:
    """Den tatsaechlich genutzten Port fuer den naechsten Start festhalten."""
    try:
        port = int(port)
    except (TypeError, ValueError):
        return
    if not _MIN_PORT <= port <= _MAX_PORT:
        return
    try:
        datei = port_datei(root)
        datei.parent.mkdir(parents=True, exist_ok=True)
        datei.write_text(str(port), encoding="utf-8")
    except OSError as exc:  # noqa: BLE001 - nur eine Bequemlichkeit, nie ein harter Fehler
        logger.info("Fenster-Port liess sich nicht merken: %s", exc)


def port_belegt(port) -> bool:
    """Horcht schon jemand auf diesem Port (z.B. ein zweites Fenster)? Wir fragen per
    Verbindungsversuch statt per Bind: unter Windows laesst SO_REUSEADDR ein zweites Bind
    sonst faelschlich zu (zwei Server auf einem Port). Antwortet jemand, ist er belegt."""
    import socket

    try:
        port = int(port)
    except (TypeError, ValueError):
        return False
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.3):
            return True
    except OSError:
        return False


def server_mit_festem_port(fabrik, root):
    """Baut den AppServer moeglichst mit dem zuletzt genutzten Port - so bleibt die
    Adresse gleich und Gemerktes (Design-Vorlage / App-Stil / Hell-Dunkel) ueberlebt den
    Neustart. Ist der Port belegt, wird ein freier genommen (Port 0)."""
    from .server import AppServer

    bevorzugt = gemerkter_port(root)
    if bevorzugt and not port_belegt(bevorzugt):
        try:
            server = AppServer(fabrik, port=bevorzugt)
            logger.info("App: Fenster-Port %s wiederverwendet (Einstellungen bleiben erhalten)", bevorzugt)
            return server
        except OSError as exc:  # noqa: BLE001 - Port doch belegt: dann eben ein freier
            logger.info("App: Fenster-Port %s ist belegt, nehme einen freien: %s", bevorzugt, exc)
    elif bevorzugt:
        logger.info("App: Fenster-Port %s ist belegt, nehme einen freien", bevorzugt)
    return AppServer(fabrik, port=0)
