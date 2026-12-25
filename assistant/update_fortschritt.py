"""Fortschritt eines Updates - fuer den Update-Ladebildschirm (Owner, 17.12.2026: "dass man wirklich sieht, da wird
jetzt was runtergeladen, und wie lange es ungefaehr dauert, der gesamte Prozess, bis du Nova wieder benutzen kannst").

Ein Update hat vier Schritte: Herunterladen (ab 3.1 meist nur die Aenderungen, sonst ~245 MB), Pruefen (Signatur),
Entpacken bzw. Zusammensetzen, Neu starten. Die Restzeit ist
ehrlich gerechnet: beim Herunterladen aus der gemessenen Geschwindigkeit, fuer die anderen Schritte aus der Dauer der
letzten Updates auf DIESEM PC (data/update.json, "dauer") - beim allerersten Mal aus vorsichtigen Standardwerten.
"""
from __future__ import annotations

import time
from collections import deque
from typing import Callable

PHASEN = (("laden", "Herunterladen"), ("pruefen", "Pr\u00fcfen"), ("entpacken", "Entpacken"),
          ("neustart", "Neu starten"))
_NAMEN = dict(PHASEN)

# Standardwerte, solange auf diesem PC noch nichts gemessen wurde (eher vorsichtig).
STANDARD = {"mb_s": 4.0, "pruefen_s": 3.0, "entpacken_s_je_mb": 0.06, "neustart_s": 12.0}
_MB = 1024 * 1024
_FENSTER_S = 4.0            # Geschwindigkeit ueber die letzten Sekunden (glaettet Schwankungen)
_MELDE_ABSTAND = 0.25       # hoechstens 4 Meldungen pro Sekunde an das Fenster


def zeiten_lesen(gespeichert: dict | None) -> dict:
    """Gemessene Dauern (data/update.json "dauer") mit Standardwerten aufgefuellt - nur plausible Zahlen."""
    zeiten = dict(STANDARD)
    for k, v in (gespeichert or {}).items():
        try:
            wert = float(v)
        except (TypeError, ValueError):
            continue
        if k in zeiten and 0 < wert < 10_000:
            zeiten[k] = wert
    return zeiten


def mitteln(alt: float | None, neu: float) -> float:
    """Neue Messung halb einrechnen (ein Ausreisser verdirbt die naechste Schaetzung nicht)."""
    return round(neu if not alt else (float(alt) + float(neu)) / 2, 3)


def dauer_text(sekunden: float | None) -> str:
    """'etwa 45 Sekunden', 'etwa 3 Minuten' - fuer Menschen gerundet."""
    if sekunden is None:
        return "wird berechnet \u2026"
    s = max(0, int(round(sekunden)))
    if s < 10:
        return "wenige Sekunden"
    if s < 60:
        return f"etwa {int(round(s / 5) * 5)} Sekunden"
    minuten = s / 60
    if minuten < 1.5:
        return "etwa 1 Minute"
    return f"etwa {int(round(minuten))} Minuten"


class Fortschritt:
    """Zaehlt mit und meldet dem Fenster: Schritt, Bytes, Tempo, Restzeit bis Nova wieder benutzbar ist."""

    def __init__(self, melde: Callable[[dict], None] | None, von: str, nach: str, gesamt_bytes: int = 0,
                 zeiten: dict | None = None, jetzt: Callable[[], float] = time.monotonic):
        self.melde = melde
        self.von, self.nach = str(von), str(nach)
        self.jetzt = jetzt
        self.start = jetzt()
        self.zeiten = zeiten_lesen(zeiten)
        self.gesamt_erwartet = max(0, int(gesamt_bytes or 0))   # Summe der Release-Dateien (0 = unbekannt)
        self.dateien: dict[str, tuple[int, int]] = {}
        self.phase = "laden"
        self.phase_seit = self.start
        self.erledigt: list[str] = []
        self.anteil = 0.0                         # Fortschritt innerhalb von Entpacken (0..1)
        self.entpacken_mb = self.gesamt_erwartet / _MB if self.gesamt_erwartet else 220.0
        self._proben: deque = deque()
        self._max_prozent = 0.0
        self._letzte_meldung = 0.0
        self.fehler = ""
        self.gemessen: dict[str, float] = {}      # was dieses Update tatsaechlich gedauert hat
        self.laden_messen = True                  # False beim Teil-Update: da steckt Vergleichen mit in "laden"

    # -- Zaehlen ---------------------------------------------------------------------------------------------------
    def geladen(self) -> int:
        return sum(g for g, _t in self.dateien.values())

    def gesamt(self) -> int:
        bekannt = sum(max(g, t) for g, t in self.dateien.values())
        return max(self.gesamt_erwartet, bekannt)

    def bytes(self, datei: str, geladen: int, gesamt: int = 0) -> None:
        self.dateien[str(datei)] = (max(0, int(geladen)), max(0, int(gesamt or 0)))
        jetzt = self.jetzt()
        self._proben.append((jetzt, self.geladen()))
        while len(self._proben) > 2 and jetzt - self._proben[0][0] > _FENSTER_S:
            self._proben.popleft()
        self._senden()

    def tempo(self) -> float | None:
        """Bytes pro Sekunde (ueber die letzten Sekunden) - None, solange noch zu wenig gemessen ist."""
        if len(self._proben) < 2:
            return None
        (t0, b0), (t1, b1) = self._proben[0], self._proben[-1]
        if t1 - t0 < 0.8 or b1 <= b0:
            return None
        return (b1 - b0) / (t1 - t0)

    def phase_setzen(self, phase: str) -> None:
        if phase == self.phase or phase not in _NAMEN:
            return
        jetzt = self.jetzt()
        dauer = jetzt - self.phase_seit
        if self.phase == "laden" and self.laden_messen and dauer > 0.5 and self.geladen() > 5 * _MB:
            self.gemessen["mb_s"] = round(self.geladen() / _MB / dauer, 3)
        elif self.phase == "pruefen":
            self.gemessen["pruefen_s"] = round(dauer, 3)
        elif self.phase == "entpacken" and self.entpacken_mb > 0:
            self.gemessen["entpacken_s_je_mb"] = round(dauer / self.entpacken_mb, 4)
        if self.phase not in self.erledigt:
            self.erledigt.append(self.phase)
        self.phase, self.phase_seit, self.anteil = phase, jetzt, 0.0
        self._senden(erzwingen=True)

    def entpacken_anteil(self, fertig: int, gesamt: int) -> None:
        if gesamt > 0:
            self.anteil = min(1.0, max(0.0, fertig / gesamt))
            self._senden()

    def fehlgeschlagen(self, text: str) -> None:
        self.fehler = str(text or "Das Update ging nicht.")
        self._senden(erzwingen=True)

    # -- Restzeit -------------------------------------------------------------------------------------------------
    def _rest_laden(self) -> float | None:
        offen = max(0, self.gesamt() - self.geladen())
        tempo = self.tempo()
        if tempo is None:
            if self.jetzt() - self.phase_seit < 1.5:
                return None                        # gleich zu Beginn: lieber "wird berechnet" als raten
            tempo = self.zeiten["mb_s"] * _MB
        return offen / max(tempo, 1.0)

    def rest_s(self) -> float | None:
        """Sekunden, bis Nova wieder benutzbar ist (alle uebrigen Schritte zusammen). None = noch unbekannt."""
        z = self.zeiten
        entpacken = z["entpacken_s_je_mb"] * self.entpacken_mb
        seit = self.jetzt() - self.phase_seit
        if self.phase == "laden":
            rest = self._rest_laden()
            if rest is None:
                return None
            return rest + z["pruefen_s"] + entpacken + z["neustart_s"]
        if self.phase == "pruefen":
            return max(0.5, z["pruefen_s"] - seit) + entpacken + z["neustart_s"]
        if self.phase == "entpacken":
            if self.anteil > 0.05 and seit > 1:
                rest = seit / self.anteil * (1 - self.anteil)       # aus dem echten Entpack-Tempo
            else:
                rest = max(0.5, entpacken - seit)
            return rest + z["neustart_s"]
        return max(1.0, z["neustart_s"] - seit)

    def prozent(self) -> float:
        rest = self.rest_s()
        vorbei = self.jetzt() - self.start
        if rest is None:
            wert = 0.0
        else:
            wert = 100.0 * vorbei / max(0.001, vorbei + rest)
        if self.phase == "laden" and self.gesamt():          # beim Laden nie vor die echten Bytes laufen
            wert = min(wert, 100.0 * self.geladen() / self.gesamt())
        self._max_prozent = max(self._max_prozent, min(99.0, wert))   # 100 % erst, wenn Nova wieder da ist
        return round(self._max_prozent, 1)

    # -- Melden ---------------------------------------------------------------------------------------------------
    def stand(self) -> dict:
        rest = self.rest_s()
        tempo = self.tempo()
        phasen = []
        for pid, name in PHASEN:
            status = "fertig" if pid in self.erledigt else ("laeuft" if pid == self.phase else "offen")
            phasen.append({"id": pid, "name": name, "status": status})
        return {
            "aktiv": not self.fehler, "von": self.von, "nach": self.nach, "phase": self.phase,
            "phase_name": _NAMEN.get(self.phase, ""), "phasen": phasen, "geladen": self.geladen(),
            "gesamt": self.gesamt(), "tempo": round(tempo) if tempo else None,
            "rest_s": None if rest is None else round(rest, 1), "rest_text": dauer_text(rest),
            "prozent": self.prozent(), "fehler": self.fehler,
        }

    def _senden(self, erzwingen: bool = False) -> None:
        if self.melde is None:
            return
        jetzt = self.jetzt()
        if not erzwingen and jetzt - self._letzte_meldung < _MELDE_ABSTAND:
            return
        self._letzte_meldung = jetzt
        try:
            self.melde(self.stand())
        except Exception:  # noqa: BLE001 - die Anzeige darf das Update nie stoeren
            pass
