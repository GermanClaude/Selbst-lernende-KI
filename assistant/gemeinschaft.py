"""Die Nova-Gemeinschaft: der oeffentliche Discord-Server.

Ein einziger Ort fuer den Einladungslink, damit ihn Oberflaeche (App + Terminal)
und Novas Persoenlichkeit gemeinsam nutzen. Der Link ist bewusst oeffentlich -
er soll geteilt werden und enthaelt keine privaten Daten.
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

# Dauerhafter Einladungslink (laeuft nie ab, unbegrenzte Beitritte).
DISCORD_EINLADUNG = "https://discord.gg/qB8pjgFR6b"
DISCORD_NAME = "Nova App"
BESCHREIBUNG = (
    "Fragen an Nova, Ideen, ehrliches Feedback, Support und ein Sprachkanal zum Reden - "
    "klein und persoenlich, kein Spam."
)


def oeffnen(url: str = DISCORD_EINLADUNG) -> bool:
    """Oeffnet den Discord-Server im Standardbrowser. True, wenn es geklappt hat."""
    try:
        import webbrowser

        return bool(webbrowser.open(url))
    except Exception as exc:  # noqa: BLE001 - das Oeffnen darf nie die App stoeren
        logger.info("Discord-Link konnte nicht geoeffnet werden: %s", exc)
        return False
