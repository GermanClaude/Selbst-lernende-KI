"""Programme OHNE aufblitzendes Konsolenfenster starten (Windows).

Owner, 26.12.2026: "Bei jedem Schritt blitzt ein schwarzes Fenster auf und klaut den Fokus - reisst mich
beim Schreiben/Spielen raus." Ursache: ein Konsolenprogramm (PowerShell, cmd, ffmpeg, pip ...) ohne
CREATE_NO_WINDOW oeffnet kurz ein eigenes Konsolenfenster und holt den Vordergrund.

KEIN_FENSTER an `creationflags` von subprocess.run/Popen uebergeben -> das Programm laeuft genauso, nur
unsichtbar im Hintergrund, ohne Fenster und ohne Fokusklau. Ausserhalb von Windows ist der Wert 0 (kein
Effekt). GUI-Programme (die ein eigenes Fenster haben) sind nicht betroffen - sie zeigen ihr Fenster weiter.
"""
from __future__ import annotations

import subprocess

KEIN_FENSTER = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def flags(weitere: int = 0) -> int:
    """creationflags fuer einen leisen Start, optional mit weiteren Flags kombiniert."""
    return KEIN_FENSTER | int(weitere or 0)
