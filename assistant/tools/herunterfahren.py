"""Herunterfahr-Werkzeug: den PC (oder Neustart) zu einer Uhrzeit oder nach X Minuten herunterfahren.

Nova nutzt dafuer den Windows-Befehl 'shutdown' - der plant das Abschalten auf Betriebssystem-Ebene.
Das ist zuverlaessig: der PC faehrt auch dann zur gewuenschten Zeit herunter, wenn Nova selbst
abstuerzt oder geschlossen wird. Abbrechen jederzeit mit 'shutdown /a' (aktion 'abbrechen').

Nur auf ausdruecklichen Wunsch des Menschen - der Schritt wird als DANGEROUS bestaetigt.
"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime, timedelta

from ..permissions import Risk
from .base import Tool, ToolContext

# shutdown erlaubt hoechstens 315360000 Sekunden (~10 Jahre) Vorlauf
_MAX_SEK = 315360000
_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def _sekunden_bis(uhrzeit: str) -> int | None:
    """Sekunden bis zur naechsten 'HH:MM' (heute, sonst morgen). None bei Formatfehler."""
    uhrzeit = (uhrzeit or "").strip().replace(".", ":")
    teile = uhrzeit.split(":")
    try:
        stunde, minute = int(teile[0]), int(teile[1]) if len(teile) > 1 else 0
    except (ValueError, IndexError):
        return None
    if not (0 <= stunde <= 23 and 0 <= minute <= 59):
        return None
    jetzt = datetime.now()
    ziel = jetzt.replace(hour=stunde, minute=minute, second=0, microsecond=0)
    if ziel <= jetzt:
        ziel += timedelta(days=1)
    return int((ziel - jetzt).total_seconds())


def _shutdown(args: list[str]) -> tuple[bool, str]:
    """Ruft shutdown.exe auf. Gibt (ok, meldung) zurueck."""
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "shutdown.exe")
    if not os.path.exists(exe):
        exe = "shutdown"
    try:
        fertig = subprocess.run([exe, *args], capture_output=True, text=True, errors="replace",
                                creationflags=_NO_WINDOW, timeout=20)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"Der Herunterfahr-Befehl ging nicht ({exc})."
    if fertig.returncode != 0:
        grund = (fertig.stderr or fertig.stdout or "").strip()
        return False, f"Windows hat das Herunterfahren abgelehnt: {grund or 'unbekannter Fehler'}"
    return True, ""


class HerunterfahrenTool(Tool):
    name = "herunterfahren"
    description = (
        "Faehrt den PC zu einer Uhrzeit oder nach einer Anzahl Minuten herunter - oder startet ihn neu, "
        "oder bricht ein geplantes Herunterfahren wieder ab. Nutze es NUR, wenn dein Mensch ausdruecklich "
        "darum bittet (z.B. 'schalte den PC um 5:20 ab', 'fahr in 30 Minuten runter', 'doch nicht mehr "
        "abschalten'). Das Abschalten wird vom Betriebssystem geplant und passiert zuverlaessig zur "
        "gewuenschten Zeit - auch wenn Nova dann nicht mehr laeuft. aktion: 'herunterfahren' (Standard), "
        "'neustart' oder 'abbrechen'. Gib ENTWEDER uhrzeit ('HH:MM') ODER in_minuten an (ohne beides: "
        "nach 1 Minute). erzwingen=true schliesst offene Programme ohne Rueckfrage (ungespeichertes "
        "geht verloren) - frag im Zweifel vorher."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["herunterfahren", "neustart", "abbrechen"]},
            "uhrzeit": {"type": "string", "description": "Zielzeit als 'HH:MM', z.B. '05:20'."},
            "in_minuten": {"type": "integer", "description": "Alternativ: in so vielen Minuten."},
            "erzwingen": {"type": "boolean", "description": "Offene Programme ohne Speichern schliessen."},
        },
    }

    def run(self, ctx: ToolContext, aktion: str = "herunterfahren", uhrzeit: str = "",
            in_minuten: int | None = None, erzwingen: bool = False) -> str:
        if os.name != "nt":
            return "Das Herunterfahren ist bisher nur unter Windows eingebaut."

        if aktion == "abbrechen":
            ctx.permissions.require(Risk.MODERATE, "ein geplantes Herunterfahren abbrechen")
            ok, meldung = _shutdown(["/a"])
            if ok:
                return "Alles gut - das geplante Herunterfahren ist abgebrochen. Der PC bleibt an."
            # /a scheitert, wenn gar nichts geplant war - das ist kein echter Fehler
            return "Es war gerade kein Herunterfahren geplant - es gibt also nichts abzubrechen."

        # Zeitpunkt bestimmen
        if uhrzeit.strip():
            sek = _sekunden_bis(uhrzeit)
            if sek is None:
                return "Die Uhrzeit habe ich nicht verstanden - bitte als 'HH:MM', z.B. '05:20'."
            wann = f"um {uhrzeit.strip().replace('.', ':')} Uhr"
        elif in_minuten is not None:
            try:
                minuten = max(0, int(in_minuten))
            except (TypeError, ValueError):
                return "Die Minutenangabe habe ich nicht verstanden."
            sek = minuten * 60
            wann = "jetzt gleich" if minuten == 0 else f"in {minuten} Minute(n)"
        else:
            sek, wann = 60, "in 1 Minute"
        sek = max(0, min(sek, _MAX_SEK))

        was = "neu starten" if aktion == "neustart" else "herunterfahren"
        zielzeit = (datetime.now() + timedelta(seconds=sek)).strftime("%H:%M")
        hinweis = " Offene Programme werden dabei ohne Speichern geschlossen." if erzwingen else ""
        # Folgenabschaetzung: vor JEDEM Neustart/Herunterfahren pruefen, ob Treiber-Reste den naechsten Start
        # verhindern wuerden (Avast-Vorfall 18.12.2026). Findet der Check etwas, wird nicht einfach geplant.
        freigabe = getattr(ctx.permissions, "neustart_freigabe", None)
        entscheidung = freigabe("den PC " + ("neu starte" if aktion == "neustart" else "herunterfahre")) \
            if callable(freigabe) else None
        if entscheidung is not None and not entscheidung.allowed:
            return entscheidung.reason
        if entscheidung is None:
            ctx.permissions.require(
                Risk.DANGEROUS,
                f"den PC {wann} (gegen {zielzeit} Uhr) {was}.{hinweis}")

        flagge = "/r" if aktion == "neustart" else "/s"
        args = [flagge, "/t", str(sek)]
        if erzwingen:
            args.append("/f")
        args += ["/c", "Von Nova geplant"]
        ok, meldung = _shutdown(args)
        if not ok:
            # Haeufig: es ist schon eins geplant - dann erst abbrechen und neu setzen
            _shutdown(["/a"])
            ok, meldung = _shutdown(args)
        if not ok:
            return meldung
        verb = "startet neu" if aktion == "neustart" else "faehrt herunter"
        return (f"Erledigt - der PC {verb} {wann} (gegen {zielzeit} Uhr). Das laeuft auch, wenn ich bis "
                f"dahin nicht mehr an bin. Wenn du es dir anders ueberlegst, sag einfach Bescheid - dann "
                f"breche ich es ab.")


def register(registry) -> None:
    registry.register(HerunterfahrenTool())
