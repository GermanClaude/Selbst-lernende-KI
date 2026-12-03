"""Freigaben mit Ablaufdatum (Auftrag 8, P2.1).

Statt eine erhoehte Berechtigung DAUERHAFT einzuschalten (z.B. "ohne Rueckfrage handeln"), kann der
Mensch sie hier ZEITLICH BEGRENZT erteilen. Nach Ablauf faellt alles automatisch auf den normalen,
sicheren Stand zurueck - man muss nichts mehr von Hand ausschalten. Das ist bewusst eine reine
ZUSATZ-Erlaubnis: die festen Einstellungen (safe_mode, vollzugriff ...) bleiben unangetastet, und eine
Freigabe hebt NIE eine harte Grenze auf (Safe Mode, gesperrte Dateien, Zugangsdaten bleiben gesperrt).

Die Freigaben erteilt und widerruft NUR der Mensch (ueber /freigabe bzw. die Oberflaeche). Die Datei
(`data/freigaben.json`) steht auf der Sperrliste der Werkzeuge - kein Werkzeug der KI kann sich selbst
eine Freigabe schreiben.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

# Bekannte Freigaben (Name -> was sie bewirkt). Bewusst wenige und klar benannt.
OHNE_RUECKFRAGE = "ohne_rueckfrage"   # mittlere/riskante Aktionen laufen ohne Nachfrage (Safe Mode bleibt!)
VOLLER_ZUGRIFF = "voller_zugriff"     # voller Dateizugriff ausserhalb des Arbeitsordners (zeitlich begrenzt)

BEKANNT = {
    OHNE_RUECKFRAGE: "Ohne Rueckfrage handeln (mittlere/riskante Aktionen) - Safe Mode bleibt die harte Grenze",
    VOLLER_ZUGRIFF: "Voller Dateizugriff ausserhalb des Arbeitsordners - gesperrte Dateien bleiben gesperrt",
}

MAX_MINUTEN = 24 * 60     # eine Freigabe gilt hoechstens einen Tag - danach neu erteilen
DATEI = "freigaben.json"


def _jetzt() -> float:
    return time.time()


class Freigaben:
    """Zeitlich begrenzte Zusatz-Erlaubnisse, auf Platte gespeichert."""

    def __init__(self, pfad: Path | str | None = None, jetzt=None):
        self.pfad = Path(pfad) if pfad else None
        self._jetzt = jetzt or _jetzt
        self._stand: dict[str, float] = {}
        self._laden()

    # -- Speicher ------------------------------------------------------------
    def _laden(self) -> None:
        if not self.pfad or not self.pfad.exists():
            return
        try:
            roh = json.loads(self.pfad.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self._stand = {}
            return
        if not isinstance(roh, dict):
            return
        obergrenze = self._jetzt() + MAX_MINUTEN * 60
        stand: dict[str, float] = {}
        for k, v in roh.items():
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                continue
            ablauf = float(v)
            if not math.isfinite(ablauf):      # NaN/Infinity liefen sonst "nie ab"
                continue
            # Auch eine von aussen (z.B. von Hand) geschriebene, weit in der Zukunft liegende Frist wird
            # gedeckelt: eine Freigabe gilt nie laenger als MAX_MINUTEN ab jetzt.
            stand[str(k)] = min(ablauf, obergrenze)
        self._stand = stand

    def _speichern(self) -> None:
        if not self.pfad:
            return
        try:
            self.pfad.parent.mkdir(parents=True, exist_ok=True)
            self.pfad.write_text(json.dumps(self._stand, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    def _aufraeumen(self) -> bool:
        """Abgelaufene Freigaben entfernen. Gibt True zurueck, wenn sich etwas geaendert hat."""
        jetzt = self._jetzt()
        weg = [name for name, ablauf in self._stand.items() if ablauf <= jetzt]
        for name in weg:
            del self._stand[name]
        return bool(weg)

    # -- erteilen / widerrufen ----------------------------------------------
    def erteilen(self, name: str, dauer_minuten: float) -> dict:
        """Eine Freigabe fuer `dauer_minuten` ab jetzt erteilen (hoechstens MAX_MINUTEN)."""
        name = str(name or "").strip()
        if name not in BEKANNT:
            return {"ok": False, "error": f"Unbekannte Freigabe. Moeglich: {', '.join(sorted(BEKANNT))}."}
        try:
            minuten = float(dauer_minuten)
        except (TypeError, ValueError):
            return {"ok": False, "error": "Bitte eine Zeit in Minuten angeben."}
        if not math.isfinite(minuten) or minuten <= 0:
            return {"ok": False, "error": "Die Zeit muss eine gueltige Zahl groesser als 0 sein."}
        minuten = min(minuten, MAX_MINUTEN)
        ablauf = self._jetzt() + minuten * 60
        self._stand[name] = ablauf
        self._aufraeumen()
        self._speichern()
        return {"ok": True, "name": name, "minuten": minuten, "ablauf": ablauf,
                "beschreibung": BEKANNT[name]}

    def widerrufen(self, name: str) -> dict:
        name = str(name or "").strip()
        hatte = name in self._stand
        self._stand.pop(name, None)
        self._speichern()
        return {"ok": True, "widerrufen": hatte, "name": name}

    def alle_widerrufen(self) -> None:
        self._stand = {}
        self._speichern()

    # -- abfragen ------------------------------------------------------------
    def gilt(self, name: str) -> bool:
        """Ist die Freigabe `name` JETZT gueltig (erteilt und nicht abgelaufen)?"""
        if self._aufraeumen():
            self._speichern()
        return str(name) in self._stand

    def restdauer_minuten(self, name: str) -> float | None:
        ablauf = self._stand.get(str(name))
        if ablauf is None:
            return None
        rest = (ablauf - self._jetzt()) / 60
        return max(0.0, rest)

    def aktive(self) -> list[dict]:
        """Liste der gueltigen Freigaben mit Restdauer (abgelaufene vorher entfernt)."""
        if self._aufraeumen():
            self._speichern()
        aus = []
        for name, ablauf in sorted(self._stand.items()):
            aus.append({
                "name": name,
                "beschreibung": BEKANNT.get(name, name),
                "ablauf": ablauf,
                "rest_minuten": round(max(0.0, (ablauf - self._jetzt()) / 60), 1),
            })
        return aus
