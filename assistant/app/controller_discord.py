"""Discord-Sicherung in der App: Auto-Check im Hintergrund + Daten fuer die Ansicht (Werkzeug 'discord').

Die eigentliche Arbeit macht assistant/discord_sicherung.py. Hier nur: eine Hintergrund-Schleife, die - wenn ein
Bot-Token eingerichtet und der Auto-Check an ist - regelmaessig nach neuen Nachrichten schaut, und die Anfragen der
Ansicht (Uebersicht, Nachrichten, Suche, Jetzt pruefen, Einstellungen).
"""
from __future__ import annotations

import logging
import threading

logger = logging.getLogger(__name__)

_TAKT_SEK = 60.0           # so oft schaut die Schleife, ob ein Lauf faellig ist (der Lauf selbst: alle x Minuten)


class DiscordSicherungMixin:
    def _discord_root(self):
        return self.config.project_root

    def _discord_konto_holen(self):
        from .. import discord_konto as dk

        return dk.konto()

    def _discord_sicherung_starten(self) -> None:
        """Beim Start (nur Haupt-Spur): Auto-Check-Schleife im Hintergrund."""
        t = self.__dict__.get("_discord_thread")
        if t is not None and t.is_alive():
            return
        t = threading.Thread(target=self._discord_schleife, name="discord-sicherung", daemon=True)
        self._discord_thread = t
        t.start()

    def _discord_schleife(self) -> None:
        stop = self._stop_watch
        if stop.wait(90.0):                    # erst nach dem Start-Trubel
            return
        while not self._closing:
            try:
                self._discord_auto_runde()
            except Exception:  # noqa: BLE001 - die Schleife darf nie sterben
                logger.exception("Discord-Sicherung")
            if stop.wait(_TAKT_SEK):
                return

    def _discord_auto_runde(self) -> dict | None:
        from .. import discord_sicherung as ds

        konto = self._discord_konto_holen()
        if konto.problem() or not ds.faellig(self._discord_root()):
            return None
        r = ds.sichern(konto, self._discord_root())
        if r.get("ok") and r.get("neu"):
            self._state_changed()
            if ds.stand_laden(self._discord_root()).get("melden"):
                wo = ", ".join(r.get("wo", [])[:3])
                self._notice(f"\U0001F4E5 Discord: {r['neu']} neue Nachricht(en)" + (f" - {wo}" if wo else "")
                             + ". Ansehen: Seitenmen\u00fc \u2192 Discord-Sicherung.", "info")
        return r

    # -- Ansicht ------------------------------------------------------------------------------------
    def discord_sicherung_zustand(self, kanal: str = "", suche: str = "") -> dict:
        from .. import discord_sicherung as ds

        root = self._discord_root()
        if kanal or suche:
            r = ds.nachrichten(root, kanal, suche)
            if kanal and r.get("ok") and not suche:
                ds.gesehen(root, kanal)
            return r
        u = ds.uebersicht(root)
        u["eingerichtet"] = not self._discord_konto_holen().problem()
        return u

    def discord_sicherung_aktion(self, body: dict) -> dict:
        from .. import discord_sicherung as ds

        root = self._discord_root()
        aktion = str(body.get("aktion") or "")
        if aktion == "jetzt":
            konto = self._discord_konto_holen()
            if konto.problem():
                return {"ok": False, "error": "Discord ist noch nicht eingerichtet \u2013 im Chat: /discord"}
            if ds.laeuft():
                return {"ok": True, "laeuft": True}

            def lauf():
                try:
                    ds.sichern(konto, root)
                except Exception:  # noqa: BLE001
                    logger.exception("Discord-Sicherung (Jetzt pruefen)")
                self._state_changed()
            threading.Thread(target=lauf, name="discord-sicherung-jetzt", daemon=True).start()
            return {"ok": True, "laeuft": True}
        if aktion == "einstellen":
            iv = body.get("intervall")
            return ds.einstellen(root, auto=body.get("auto"), melden=body.get("melden"),
                                 intervall=int(iv) if str(iv or "").isdigit() else None)
        if aktion == "dm":
            konto = self._discord_konto_holen()
            if konto.problem():
                return {"ok": False, "error": "Discord ist noch nicht eingerichtet \u2013 im Chat: /discord"}
            person = str(body.get("person") or "").strip()[:100]
            if not person:
                return {"ok": False, "error": "Wen? (Name, @name oder ID)"}
            try:
                return ds.dm_dazunehmen(konto, root, person)
            except Exception as exc:  # noqa: BLE001 - KontoFehler: Person nicht gefunden usw.
                return {"ok": False, "error": str(exc)[:200]}
        return {"ok": False, "error": "Unbekannte Aktion."}
