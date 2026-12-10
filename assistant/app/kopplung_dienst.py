"""Live-Kopplung in der App: verbindet assistant.live_kopplung mit dem App-Server (Ereignisse, Chat, Oberflaeche).

* Gastgeber (PC): LiveTor im Heimnetz; die eigenen Ereignisse gehen an die Zuschauer, Ereignisse der Handy-Nova
  kommen als {"type": "partner", ...} in die eigene Oberflaeche.
* Gast (z.B. Handy-Nova): GastBruecke zum PC; dessen Ereignisse kommen ebenso als "partner" an.
* In beiden Richtungen: Nachricht an die andere Nova (normal oder sofort), Stopp, Bildschirm des PCs ein/aus.

Die Kopplung bleibt gespeichert (data/live_kopplung.json) und startet mit der App wieder.
"""
from __future__ import annotations

import secrets
import threading
from pathlib import Path
from typing import Any, Callable

from .. import live_kopplung as lk
from ..anzeige import schoen
from ..logging_setup import get_logger

logger = get_logger(__name__)


class KopplungDienst:
    def __init__(self, root: Path | str, broadcast: Callable[[dict], Any], controller: Callable[[], Any], *,
                 name: str = "PC", port: int = lk.STANDARD_PORT, host: str = "0.0.0.0",
                 bild_quelle: Callable[[], bytes] | None = lk.bildschirm_jpeg,
                 gast_oeffnen: Callable[..., Any] | None = None):
        self.root = Path(root)
        self._broadcast = broadcast
        self._controller = controller
        self.name = name
        self.port = port
        self.host = host
        self.bild_quelle = bild_quelle
        self.gast_oeffnen = gast_oeffnen
        self.tor: lk.LiveTor | None = None
        self.gast: lk.GastBruecke | None = None
        self.daten: dict = {}
        self._lock = threading.RLock()

    # -- Ereignisse der eigenen Nova (vom EventHub) -------------------------------------
    def mithoeren(self, ev: dict) -> None:
        if ev.get("type") in ("partner", "kopplung"):
            return
        tor, gast = self.tor, self.gast
        if tor is not None:
            tor.verteilen(ev)
        if gast is not None:
            gast.verteilen(ev)

    def _partner(self, von: str, ev: dict) -> None:
        self._broadcast({"type": "partner", "von": von, "ereignis": ev})

    def _geaendert(self) -> None:
        self._broadcast({"type": "kopplung", "zustand": self.zustand(mit_qr=False)})

    # -- Nachrichten aus der Ferne -------------------------------------------------------
    def _an_eigene_nova(self, vorsilbe: str, text: str, sofort: bool) -> None:
        ctl = self._controller()
        if ctl is None:
            raise lk.KopplungFehler("Nova startet noch.")
        erg = ctl.submit(vorsilbe + text.strip(), interrupt=bool(sofort), client_id="live-kopplung")
        if isinstance(erg, dict) and erg.get("ok") is False:
            raise lk.KopplungFehler(str(erg.get("error") or erg.get("fehler") or "Nova hat abgelehnt."))

    def _stopp_eigene(self) -> None:
        ctl = self._controller()
        if ctl is not None:
            try:
                ctl.stop()
            except Exception:  # noqa: BLE001
                logger.debug("Kopplung: Stopp ging nicht", exc_info=True)

    def _auftrag(self, auftrag: dict) -> None:
        """Gast: ein Auftrag, den jemand am PC fuer diese Nova getippt hat."""
        try:
            if auftrag.get("stopp"):
                self._stopp_eigene()
            elif str(auftrag.get("text") or "").strip():
                self._an_eigene_nova(lk.VOM_PC, str(auftrag["text"])[:lk.MAX_TEXT], bool(auftrag.get("unterbrechen")))
        except Exception as exc:  # noqa: BLE001
            logger.info("Kopplung: Auftrag vom PC ging nicht: %s", exc)

    # -- Starten/Stoppen ------------------------------------------------------------------
    def autostart(self) -> None:
        daten = lk.laden(self.root)
        if not daten:
            return
        try:
            if daten["rolle"] == "gastgeber":
                self._tor_starten(daten)
            else:
                self._gast_starten(daten)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Kopplung: Start mit der App ging nicht: %s", exc)

    def _tor_starten(self, daten: dict) -> None:
        tor = lk.LiveTor(daten["schluessel"], name=self.name, host=self.host,
                         port=int(daten.get("port") or self.port),
                         auf_nachricht=lambda text, sofort: self._an_eigene_nova(lk.VOM_HANDY, text, sofort),
                         auf_stopp=self._stopp_eigene,
                         auf_gast_ereignis=lambda ev: self._partner(self.tor.gast_name if self.tor else "Handy", ev),
                         zustand=self._kurz_zustand, bild_quelle=self.bild_quelle, auf_aenderung=self._geaendert)
        tor.starten()
        with self._lock:
            self.tor, self.daten = tor, dict(daten, port=tor.port)
        if tor.port != daten.get("port"):
            lk.speichern(self.root, self.daten)

    def _gast_starten(self, daten: dict) -> None:
        extra = {"oeffnen": self.gast_oeffnen} if self.gast_oeffnen else {}
        gast = lk.GastBruecke(daten["link"], name=self.name, auf_auftrag=self._auftrag, auf_aenderung=self._geaendert,
                              auf_partner_ereignis=lambda ev: self._partner(self.gast.partner_name if self.gast else "PC", ev),
                              **extra)
        with self._lock:
            self.gast, self.daten = gast, dict(daten)
        gast.starten()

    def beenden(self) -> None:
        with self._lock:
            tor, gast = self.tor, self.gast
            self.tor = self.gast = None
        if tor:
            tor.stoppen()
        if gast:
            gast.stoppen()

    def _gast_pruefen(self) -> None:
        if self.tor is not None and not self.tor.gast_verbunden:
            raise lk.KopplungFehler("Auf dem Handy ist keine eigene Nova verbunden, die Auftr\u00e4ge abholt. "
                                    "Vom Handy aus kannst du den PC aber trotzdem sehen und steuern.")

    def _kurz_zustand(self) -> dict:
        ctl = self._controller()
        return {"beschaeftigt": bool(getattr(ctl, "busy", False))}

    # -- Fuer die Oberflaeche ---------------------------------------------------------------
    def zustand(self, mit_qr: bool = True) -> dict:
        with self._lock:
            tor, gast, daten = self.tor, self.gast, dict(self.daten)
        z: dict = {"rolle": None, "name": self.name}
        if tor is not None:
            link = lk.gastgeber_link(tor.port, tor.schluessel)
            z.update(rolle="gastgeber", link=link, port=tor.port, zuschauer=tor.zuschauer_zahl,
                     partner_verbunden=tor.gast_verbunden, partner_name=tor.gast_name or "Handy",
                     bildschirm=tor.bildschirm_an, bildschirm_moeglich=tor.bild_quelle is not None,
                     kein_netz=link.startswith("http://127."))
            if mit_qr:
                from ..kamera.qr import qr_svg   # noqa: PLC0415
                z["qr_svg"] = qr_svg(link, titel="QR-Code für die Live-Kopplung")
        elif gast is not None:
            z.update(rolle="gast", link=daten.get("link", ""), partner_verbunden=gast.verbunden,
                     partner_name=gast.partner_name or "PC", fehler=schoen(gast.fehler) if gast.fehler else "",
                     bildschirm=gast.bildschirm_an, bildschirm_moeglich=True)
        return z

    def aktion(self, daten: dict) -> dict:
        art = str(daten.get("aktion") or "")
        try:
            if art == "gastgeber":
                self.beenden()
                alt = lk.laden(self.root)
                neu = {"rolle": "gastgeber", "port": int(alt.get("port") or self.port),
                       "schluessel": alt.get("schluessel") if alt.get("rolle") == "gastgeber" and not daten.get("neu")
                       else secrets.token_urlsafe(32)}
                self._tor_starten(neu)
                lk.speichern(self.root, self.daten)
            elif art == "verbinden":
                lk.link_lesen(str(daten.get("link") or ""))          # prueft vorher - klare Meldung
                self.beenden()
                neu = {"rolle": "gast", "link": str(daten.get("link")).strip()}
                self._gast_starten(neu)
                lk.speichern(self.root, neu)
            elif art == "trennen":
                self.beenden()
                lk.loeschen(self.root)
                with self._lock:
                    self.daten = {}
            elif art == "senden":
                text = str(daten.get("text") or "").strip()
                if not text:
                    raise lk.KopplungFehler("Schreib erst etwas.")
                sofort = bool(daten.get("unterbrechen"))
                if self.gast is not None:
                    self.gast.senden(text, sofort)
                elif self.tor is not None:
                    self._gast_pruefen()
                    self.tor.auftrag_an_gast({"text": text[:lk.MAX_TEXT], "unterbrechen": sofort})
                else:
                    raise lk.KopplungFehler("Noch nicht gekoppelt.")
            elif art == "stopp":
                if self.gast is not None:
                    self.gast.stopp()
                elif self.tor is not None:
                    self._gast_pruefen()
                    self.tor.auftrag_an_gast({"stopp": True})
            elif art == "bildschirm":
                an = bool(daten.get("an"))
                if self.tor is not None:
                    self.tor.bildschirm(an)
                elif self.gast is not None:
                    self.gast.bildschirm(an)
            else:
                return {"ok": False, "error": "Unbekannte Aktion."}
        except (lk.KopplungFehler, ValueError, OSError) as exc:
            return {"ok": False, "error": schoen(str(exc)), "zustand": self.zustand()}
        self._geaendert()
        return {"ok": True, "zustand": self.zustand()}
