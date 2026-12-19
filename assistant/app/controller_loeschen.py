"""Controller-Teil "Nachrichten loeschen" (19.12.2026): beliebig viele eigene und Nova-Nachrichten aus dem Chat nehmen -
auch aus Novas Verlauf, Zusammenfassungen, gemerkten Fakten und Auftragsliste. Rechnen: assistant/nachrichten_loeschen.py."""
from __future__ import annotations

import time
from typing import Any

from ..logging_setup import get_logger

logger = get_logger()

ANHALTEN_S = 20.0


class LoeschenMixin:
    """Wird in AppController gemischt (braucht history, brain, memory, auftraege, stop, _lock, busy)."""

    def verlauf_anzeige(self) -> list:
        """GET /api/history: die letzten 400 Eintraege, jeder mit fester Kennung (nid) zum Loeschen."""
        from .. import nachrichten_loeschen as NL

        NL.kennungen_vergeben(self.history)
        return self.history[-400:]

    def _anhalten_und_warten(self, sekunden: float = ANHALTEN_S) -> bool:
        """Nova arbeitet gerade (z.B. im Kreis): anhalten und warten, bis sie wirklich steht."""
        if not self.busy:
            return True
        self.stop()
        ende = time.monotonic() + sekunden
        while time.monotonic() < ende:
            if not self.busy:
                return True
            time.sleep(0.05)
        return not self.busy

    def verlauf_loeschen(self, body: Any) -> dict:
        """POST /api/verlauf {aktion: "ab", nid} = diese Nachricht und alles danach; {aktion: "auswahl", nids: [...]}
        = genau diese; {aktion: "alles"} = der ganze Chat-Inhalt. Nur das Fenster ruft das auf, nie ein Werkzeug."""
        from .. import nachrichten_loeschen as NL

        b = body if isinstance(body, dict) else {}
        aktion = str(b.get("aktion") or "")
        if aktion not in ("ab", "auswahl", "alles"):
            return {"ok": False, "error": "Unbekannte Aktion."}
        if not self._anhalten_und_warten():
            return {"ok": False, "error": "Ich halte noch an \u2013 versuch es bitte in ein paar Sekunden noch einmal."}
        with self._lock:
            if self.busy:
                return {"ok": False, "error": "Ich arbeite gerade \u2013 halt mich kurz an (Stopp)."}
            h = self.history
            NL.kennungen_vergeben(h)
            stelle = {e.get("nid"): i for i, e in enumerate(h)}
            ab = None
            if aktion == "alles":
                ab = 0
            elif aktion == "ab":
                ab = stelle.get(str(b.get("nid") or ""))
                if ab is None:
                    return {"ok": False, "error": "Diese Nachricht gibt es nicht mehr."}
            weg = set(range(ab, len(h))) if ab is not None else \
                {stelle[n] for n in (b.get("nids") or []) if isinstance(n, str) and n in stelle}
            if not weg:
                return {"ok": False, "error": "Nichts ausgew\u00e4hlt."}
            # Eigene Frage zum Neu-Anfangen: zurueck ins Eingabefeld (nur beim "ab hier")
            text = next((str(h[i].get("text") or "") for i in sorted(weg) if h[i].get("role") == "user"), "") \
                if aktion == "ab" else ""
            fenster = NL.zeitfenster(h, weg)
            erg = NL.bereinigen(h, list(getattr(self.brain.provider, "messages", []) or []), weg, ab)
            gesamt = len(weg)
            alter_titel = self._verlauf_titel()
            self.history[:] = [e for i, e in enumerate(h) if i not in weg]
            vergessen = self._verlauf_gedaechtnis(NL.gemerktes(erg.entfernt) if erg.genau else None, fenster)
            self.brain.verlauf_setzen(erg.messages)
            self._last_answer = ""
            try:
                self._verlauf_sichern(alter_titel)
            except Exception:  # noqa: BLE001 - geloescht ist es trotzdem; beim naechsten Sichern kommt es auf die Platte
                logger.exception("Nach dem Loeschen von Nachrichten nicht gesichert")
        logger.info("Nachrichten geloescht: %d (%s), Verlauf %s.", gesamt, aktion,
                    "genau gekuerzt" if erg.genau else "aus der Anzeige neu aufgebaut")
        self._event({"type": "verlauf_neu"})
        if vergessen["auftraege"]:
            self._event({"type": "auftraege"})
        self._state_changed()
        return {"ok": True, "geloescht": gesamt, "text": text, **vergessen}

    def _verlauf_gedaechtnis(self, gemerkt: list | None, fenster: list) -> dict:
        """Was in den geloeschten Nachrichten gelernt wurde, mit vergessen. gemerkt=None: die Aufrufe selbst sind nicht
        mehr da (schon zusammengefasst) -> nach Entstehungszeit."""
        aus = {"fakten": 0, "zusammenfassungen": 0, "auftraege": 0}
        if not fenster:
            return aus
        seit = min(v for v, _b in fenster)
        mem = getattr(self, "memory", None)
        faden = ""
        try:
            faden = str(self._gespraech_id() or "") if getattr(self, "primary", True) else ""
        except Exception:  # noqa: BLE001
            pass
        try:
            if mem is not None:
                if gemerkt is None:
                    aus["fakten"] = sum(mem.fakten_im_zeitraum_vergessen(v, b) for v, b in fenster)
                elif gemerkt:
                    aus["fakten"] = mem.inhalte_vergessen(gemerkt, seit)
                aus["zusammenfassungen"] = mem.episoden_seit_vergessen(faden, seit)
        except Exception:  # noqa: BLE001
            logger.exception("Gedaechtnis beim Loeschen")
        try:
            aus["auftraege"] = sum(self.auftraege.im_zeitraum_loeschen(v, b, faden) for v, b in fenster)
        except Exception:  # noqa: BLE001
            logger.exception("Auftragsliste beim Loeschen")
        return aus

    def _verlauf_titel(self) -> str:
        from .. import gespraeche

        return gespraeche._auto_titel(self.history)

    def _verlauf_sichern(self, alter_titel: str) -> None:
        """Sofort auf die Platte (sonst kaeme das Geloeschte nach einem Absturz zurueck). Hiess der Chat nach der
        geloeschten ersten Nachricht, bekommt er einen neuen Namen."""
        from .. import gespraeche

        if not getattr(self, "primary", True):
            return
        fid = self._gespraech_id()
        root = self.config.project_root
        eintrag = next((e for e in gespraeche.liste(root)["liste"] if e["id"] == fid), None)
        if eintrag and alter_titel and eintrag.get("titel") == alter_titel and self._verlauf_titel() != alter_titel:
            gespraeche.umbenennen(root, fid, self._verlauf_titel())
        self._gespraech_sichern_locked()
