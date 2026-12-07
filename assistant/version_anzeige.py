"""Versions-Anzeige: die interne Nummer fuer Menschen aufgeraeumt zeigen.

Intern zaehlen wir die mittlere Zahl einfach hoch (..., 1.129.0, 1.130.0). Fuer
Menschen klingt "Version 1.130.0" seltsam. Nach aussen zeigen wir darum eine
aufgeraeumte Nummer: je 100 Minor-Schritte werden zu einer Hauptversion.

    intern 0.100.0  -> Anzeige 1.0.0
    intern 1.120.0  -> Anzeige 2.20.0
    intern 1.130.0  -> Anzeige 2.30.0

Rechnung: gesamt = major*100 + minor ; Anzeige = (gesamt//100).(gesamt%100).patch

WICHTIG: Das ist NUR die Anzeige. Die interne Nummer (`assistant.__version__`) bleibt
unveraendert - der Updater, die Releases (v<intern>) und der CHANGELOG rechnen weiter
mit ihr. Hier wird nichts verglichen und nichts entschieden.
"""
from __future__ import annotations

import re

_MUSTER = re.compile(r"^\s*v?(\d+)\.(\d+)(?:\.(\d+))?")


def anzeige(intern: str) -> str:
    """Interne Version -> Anzeige-Version (100er-Aufrundung). Unlesbares kommt
    unveraendert zurueck, damit nie etwas kaputt aussieht."""
    text = str(intern or "")
    m = _MUSTER.match(text)
    if not m:
        return text.strip()
    major, minor = int(m.group(1)), int(m.group(2))
    patch = int(m.group(3) or 0)
    gesamt = major * 100 + minor
    return f"{gesamt // 100}.{gesamt % 100}.{patch}"


def mit_v(intern: str) -> str:
    """Wie anzeige(), aber mit fuehrendem 'v' (z.B. 'v2.30.0'). Unlesbares unveraendert."""
    schoen = anzeige(intern)
    return "v" + schoen if _MUSTER.match(str(intern or "")) else schoen
