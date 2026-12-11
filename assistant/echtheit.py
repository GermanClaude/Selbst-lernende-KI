"""Echtheitspruefung externer Programme (Auftrag 8 P2.2 / Auftrag 10 S1+S4).

Bevor Nova ein externes Programm startet, merkt sie sich dessen "Fingerabdruck" (SHA256 + Groesse,
auf Wunsch die Code-Signatur). Startet spaeter ein Programm mit DEMSELBEN Pfad, aber ANDEREM
Fingerabdruck, ist das ein Warnsignal (ausgetauscht, manipuliert, Schadsoftware untergeschoben) -
dann WARNT Nova und startet nicht einfach stillschweigend. Beim ersten Mal wird der Stand als
vertrauenswuerdig gemerkt ("Vertrauen beim ersten Start").

Bewusst schnell und deterministisch: SHA256 + Groesse brauchen keinen Netz- oder Fremdprozess. Die
Signaturpruefung (Windows Authenticode) ist optional und wird nur auf ausdruecklichen Wunsch geholt,
damit der normale Weg nicht langsam wird. Die Merk-Datei (`data/echtheit.json`) steht auf der
Sperrliste der Werkzeuge - kein Werkzeug der KI kann Vertrauen fuer sich selbst eintragen.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

DATEI = "echtheit.json"
_MAX_BYTES = 400_000_000       # groesser als das pruefen wir nicht am Stueck (haengt sonst)
_PROGRAMM_ENDUNGEN = (".exe", ".com", ".bat", ".cmd", ".ps1", ".msi", ".scr", ".dll")


def sha256(pfad: Path) -> str | None:
    try:
        h = hashlib.sha256()
        with Path(pfad).open("rb") as fh:
            gelesen = 0
            for brocken in iter(lambda: fh.read(1_048_576), b""):
                gelesen += len(brocken)
                if gelesen > _MAX_BYTES:
                    return None
                h.update(brocken)
        return h.hexdigest()
    except OSError:
        return None


def fingerabdruck(pfad: Path) -> dict | None:
    """SHA256 + Groesse einer Programmdatei. None, wenn es die Datei nicht (mehr) gibt."""
    p = Path(pfad)
    try:
        if not p.is_file():
            return None
        groesse = p.stat().st_size
    except OSError:
        return None
    return {"sha256": sha256(p), "groesse": groesse}


def signatur(pfad: Path, timeout: float = 8.0) -> str:
    """Code-Signatur best-effort (nur Windows): 'gueltig' / 'ungueltig' / 'keine' / 'unbekannt'.

    Ruft PowerShell Get-AuthenticodeSignature. Bewusst NICHT im normalen Startweg (zu langsam) -
    nur fuer die Anzeige auf ausdruecklichen Wunsch.
    """
    if sys.platform != "win32":
        return "unbekannt"
    p = Path(pfad)
    if not p.is_file():
        return "keine"
    try:
        roh = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command",
             f"(Get-AuthenticodeSignature -LiteralPath '{p}').Status"],
            capture_output=True, text=True, errors="replace", timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout.strip().lower()
    except (OSError, subprocess.SubprocessError):
        return "unbekannt"
    if roh == "valid":
        return "gueltig"
    if roh in ("notsigned", ""):
        return "keine"
    if roh == "unknownerror":
        return "unbekannt"
    return "ungueltig"      # HashMismatch, NotTrusted, ... = auffaellig


def programme_im_befehl(befehl: str) -> list[Path]:
    """Findet Programmdateien, die ein Shell-Befehl ausfuehrt (best-effort, ohne den Befehl zu starten).

    Erkannt werden: das erste Wort (ueber PATH aufgeloest) und jedes Token, das auf eine vorhandene
    Programmdatei (.exe/.bat/.cmd/.ps1/...) zeigt. Reihenfolge bleibt, Doppelte raus.
    """
    tokens = _zerlege(befehl)
    gefunden: list[Path] = []
    gesehen: set[str] = set()

    def merke(p: Path | None) -> None:
        if p is None:
            return
        schluessel = str(p).lower()
        if schluessel not in gesehen:
            gesehen.add(schluessel)
            gefunden.append(p)

    for i, tok in enumerate(tokens):
        roh = tok.strip().strip('"').strip("'")
        if not roh:
            continue
        kandidat = Path(roh)
        if kandidat.suffix.lower() in _PROGRAMM_ENDUNGEN and kandidat.is_file():
            merke(kandidat.resolve())
            continue
        if i == 0:                         # erstes Wort = aufgerufenes Programm -> ueber PATH suchen
            wo = shutil.which(roh)
            if wo and Path(wo).suffix.lower() in _PROGRAMM_ENDUNGEN:
                merke(Path(wo).resolve())
    return gefunden


def _zerlege(befehl: str) -> list[str]:
    import shlex
    try:
        return shlex.split(befehl, posix=False)
    except ValueError:
        return befehl.split()


class Echtheit:
    """Merkt sich vertrauenswuerdige Fingerabdruecke und meldet Aenderungen."""

    def __init__(self, pfad: Path | str | None = None):
        self.pfad = Path(pfad) if pfad else None
        self._stand: dict[str, dict] = {}
        self._laden()

    def _laden(self) -> None:
        if not self.pfad or not self.pfad.exists():
            return
        try:
            roh = json.loads(self.pfad.read_text(encoding="utf-8"))
            if isinstance(roh, dict):
                self._stand = {str(k): v for k, v in roh.items() if isinstance(v, dict)}
        except (OSError, ValueError, TypeError):
            self._stand = {}

    def _speichern(self) -> None:
        if not self.pfad:
            return
        try:
            self.pfad.parent.mkdir(parents=True, exist_ok=True)
            self.pfad.write_text(json.dumps(self._stand, ensure_ascii=False, indent=0), encoding="utf-8")
        except OSError:
            pass

    @staticmethod
    def _schluessel(pfad: Path) -> str:
        return str(Path(pfad).resolve()).lower()

    def pruefen(self, pfad: Path) -> dict:
        """Vergleicht den aktuellen Fingerabdruck mit dem gemerkten.

        status: 'fehlt' (keine Datei), 'neu' (erstmals gesehen -> wird als vertrauenswuerdig gemerkt),
        'unveraendert' oder 'geaendert' (SHA/Groesse weichen ab -> Warnung).
        """
        jetzt = fingerabdruck(pfad)
        if jetzt is None:
            return {"status": "fehlt", "pfad": str(pfad), "warnung": None}
        schluessel = self._schluessel(pfad)
        bekannt = self._stand.get(schluessel)
        if bekannt is None:
            self._stand[schluessel] = {**jetzt, "pfad": str(Path(pfad).resolve())}
            self._speichern()
            return {"status": "neu", "pfad": str(pfad), "warnung": None, "fingerabdruck": jetzt}
        if bekannt.get("sha256") == jetzt.get("sha256") and bekannt.get("groesse") == jetzt.get("groesse"):
            return {"status": "unveraendert", "pfad": str(pfad), "warnung": None}
        warnung = (f"ACHTUNG: Das Programm '{Path(pfad).name}' hat sich seit dem letzten Start GEAENDERT "
                   f"(anderer Inhalt/andere Groesse). Das kann ein Update sein - oder ein Austausch durch "
                   f"Schadsoftware. Pfad: {Path(pfad).resolve()}")
        return {"status": "geaendert", "pfad": str(pfad), "warnung": warnung,
                "vorher": bekannt, "jetzt": jetzt}

    def vertrauen(self, pfad: Path) -> dict:
        """Den aktuellen Stand ausdruecklich als vertrauenswuerdig merken (z.B. nach einem bewussten Update)."""
        jetzt = fingerabdruck(pfad)
        if jetzt is None:
            return {"ok": False, "error": "Datei nicht gefunden."}
        self._stand[self._schluessel(pfad)] = {**jetzt, "pfad": str(Path(pfad).resolve())}
        self._speichern()
        return {"ok": True, "pfad": str(Path(pfad).resolve())}

    def vergessen(self, pfad: Path) -> None:
        self._stand.pop(self._schluessel(pfad), None)
        self._speichern()

    def pruefen_befehl(self, befehl: str) -> list[dict]:
        """Alle Programme eines Befehls pruefen. Gibt nur die auffaelligen (status 'geaendert') zurueck."""
        auffaellig = []
        for p in programme_im_befehl(befehl):
            erg = self.pruefen(p)
            if erg.get("status") == "geaendert":
                auffaellig.append(erg)
        return auffaellig
