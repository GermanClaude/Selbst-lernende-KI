"""Kontingent / Kostenwarnung (Auftrag 8, P2.3).

Nova zaehlt die aufgelaufenen KI-Kosten pro Tag mit. Ueberschreitet der Tag eine vom Menschen
eingestellte Schwelle (in Euro), WARNT sie einmal pro Tag - damit nie unbemerkt viel Geld
verbraucht wird (z.B. durch eine eingeschleuste, teure Dauer-Aufgabe).

WICHTIG: Das ist bewusst nur eine Warnung, KEIN Stopp. Die Werkzeugzahl bleibt unbegrenzt, Nova
arbeitet immer weiter (siehe Korrektur zu P1.1). Schwelle 0 = aus. Kostenlose Gehirne zaehlen nicht.
Gespeichert wird je Tag die Summe (`data/kontingent.json`); nur die letzten Tage bleiben erhalten.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

DATEI = "kontingent.json"
_TAGE_BEHALTEN = 40


def _heute(jetzt) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(jetzt()))


class Kontingent:
    def __init__(self, pfad: Path | str | None = None, jetzt=None):
        self.pfad = Path(pfad) if pfad else None
        self._jetzt = jetzt or time.time
        self._tage: dict[str, float] = {}      # "YYYY-MM-DD" -> Euro
        self._gewarnt: set[str] = set()         # Tage, an denen schon gewarnt wurde
        self._laden()

    def _laden(self) -> None:
        if not self.pfad or not self.pfad.exists():
            return
        try:
            roh = json.loads(self.pfad.read_text(encoding="utf-8"))
            self._tage = {str(k): float(v) for k, v in (roh.get("tage") or {}).items()}
            self._gewarnt = set(str(t) for t in (roh.get("gewarnt") or []))
        except (OSError, ValueError, TypeError, AttributeError):
            self._tage, self._gewarnt = {}, set()

    def _speichern(self) -> None:
        if not self.pfad:
            return
        # Nur die letzten Tage behalten (sparsam, keine Datensammlung).
        if len(self._tage) > _TAGE_BEHALTEN:
            for tag in sorted(self._tage)[:-_TAGE_BEHALTEN]:
                self._tage.pop(tag, None)
                self._gewarnt.discard(tag)
        try:
            self.pfad.parent.mkdir(parents=True, exist_ok=True)
            self.pfad.write_text(json.dumps({"tage": self._tage, "gewarnt": sorted(self._gewarnt)},
                                            ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    def heute_eur(self) -> float:
        return round(self._tage.get(_heute(self._jetzt), 0.0), 6)

    def buchen(self, kosten_eur: float, schwelle_eur: float) -> str | None:
        """Kosten eines Schritts dazubuchen. Gibt EINMAL pro Tag eine Warnung zurueck, wenn die
        Tagessumme die Schwelle erreicht - sonst None. Schwelle <= 0 schaltet die Warnung ab."""
        try:
            kosten = max(0.0, float(kosten_eur))
        except (TypeError, ValueError):
            kosten = 0.0
        tag = _heute(self._jetzt)
        self._tage[tag] = round(self._tage.get(tag, 0.0) + kosten, 6)
        warnung = None
        try:
            grenze = float(schwelle_eur)
        except (TypeError, ValueError):
            grenze = 0.0
        if grenze > 0 and self._tage[tag] >= grenze and tag not in self._gewarnt:
            self._gewarnt.add(tag)
            warnung = (f"Hinweis: Die KI-Kosten liegen heute bei rund {self._tage[tag]:.2f} Euro und haben "
                       f"deine Warnschwelle ({grenze:.2f} Euro) erreicht. Ich arbeite normal weiter - sag "
                       f"Bescheid, wenn ich kuerzer treten oder ein kostenloses Gehirn nehmen soll.")
        self._speichern()
        return warnung

    def zuruecksetzen_heute(self) -> None:
        tag = _heute(self._jetzt)
        self._tage.pop(tag, None)
        self._gewarnt.discard(tag)
        self._speichern()
