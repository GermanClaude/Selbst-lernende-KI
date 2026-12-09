"""Dauer-Aktiv-Modus im App-Controller (Logik: assistant/dauerbetrieb.py).

Eine Hintergrund-Schleife schaut alle 1,5 s in die beobachteten Kanaele. Neue Ereignisse werden eine Aufgabe in
derselben Warteschlange wie alles andere: Nachrichten deines Menschen gehen immer vor, eine Dauer-Runde beginnt nie
mitten in einer laufenden Antwort. Laeuft der AFK-Modus, gehen die Ereignisse in dessen naechsten Schritt.
"""
from __future__ import annotations

import logging
import os
import threading

from ..anzeige import schoen

logger = logging.getLogger(__name__)


class DauerMixin:
    # -- Objekt / Zustand ------------------------------------------------------------------------
    def _dauerbetrieb(self):
        db = self.__dict__.get("_dauer_obj")
        if db is None:
            from .. import dauerbetrieb, discord_konto, telegram_konto

            root = self.config.project_root
            db = dauerbetrieb.Dauerbetrieb(root, konto_fn=lambda: telegram_konto.konto(root),
                                           discord_fn=discord_konto.konto)
            self._dauer_obj = db
        return db

    def _dauer_kurz(self) -> dict | None:
        """Klein fuer state(): nur ob er laeuft (der Reiter holt den Rest ueber /api/dauer)."""
        db = self.__dict__.get("_dauer_obj")
        if db is None or not db.aktiv:
            return None
        return {"aktiv": True, "pausiert": bool(db.pausiert), "runden": db.runden, "wartend": len(db.wartend),
                "runde_laeuft": db.runde_laeuft}

    def dauer_zustand(self) -> dict:
        hinweis = ""
        try:
            from .. import telegram_konto

            hinweis = telegram_konto.konto(self.config.project_root).problem() or ""
        except Exception:  # noqa: BLE001
            hinweis = "Telegram-Konto nicht verfuegbar."
        from .. import discord_konto

        dc_hinweis = "" if discord_konto.konto().token else (
            "Discord ist noch nicht eingerichtet – /discord zeigt, wie (ein eigener Bot, ca. 3 Minuten).")
        return {"ok": True, **self._dauerbetrieb().status(), "telegram_hinweis": schoen(hinweis) if hinweis else "",
                "discord_hinweis": dc_hinweis}

    def dauer_aktion(self, body: dict) -> dict:
        """UI: start (auftrag, dateien = Text mit einer Datei pro Zeile, telegram_chat, discord_ziel, wecker_minuten,
        max_runden, minuten, handy) | stopp | weiter."""
        from .. import dauerbetrieb

        body = body or {}
        akt = str(body.get("aktion") or "")
        if akt == "start":
            dateien = body.get("dateien") or []
            if isinstance(dateien, str):
                dateien = [z for z in dateien.splitlines() if z.strip()]
            try:
                einst = self._dauer_vorbereiten(
                    auftrag=str(body.get("auftrag") or ""), dateien=dateien,
                    telegram_chat=str(body.get("telegram_chat") or ""),
                    discord_ziel=str(body.get("discord_ziel") or ""),
                    wecker_minuten=_zahl(body.get("wecker_minuten")), max_runden=_zahl(body.get("max_runden")),
                    minuten=_zahl(body.get("minuten")), handy=bool(body.get("handy")))
                self._dauer_starten(einst)
            except dauerbetrieb.DauerFehler as exc:
                return {**self.dauer_zustand(), "ok": False, "error": schoen(str(exc))}
            except Exception as exc:  # noqa: BLE001 - z.B. Telegram-Chat nicht gefunden
                return {**self.dauer_zustand(), "ok": False, "error": schoen(f"Ging nicht: {exc}")}
            return self.dauer_zustand()
        if akt == "stopp":
            self._dauer_stoppen("Stopp per Knopf")
            return self.dauer_zustand()
        if akt == "weiter":
            self._dauer_weiter()
            return self.dauer_zustand()
        return {"ok": False, "error": "Unbekannte Aktion."}

    # -- Start / Stopp ------------------------------------------------------------------------------
    def _dauer_api(self) -> dict:
        """Haken fuer das Werkzeug 'dauer_aktiv'."""
        return {
            "status": lambda: self._dauerbetrieb().status_text(),
            "vorbereiten": self._dauer_vorbereiten,
            "starten": self._dauer_starten,
            "stoppen": lambda: self._dauer_stoppen("Stopp auf deinen Wunsch"),
            "weiter": self._dauer_weiter,
        }

    def _dauer_vorbereiten(self, *, auftrag: str = "", dateien=None, telegram_chat: str = "", discord_ziel: str = "",
                           wecker_minuten: int = 0, max_runden: int = 0, minuten: int = 0, handy: bool = False):
        from .. import dauerbetrieb

        telegram = None
        chat = (telegram_chat or "").strip()
        if chat:
            from .. import telegram_konto

            konto = telegram_konto.konto(self.config.project_root)
            problem = konto.problem()
            if problem:
                raise dauerbetrieb.DauerFehler(problem)
            chat_id, name = konto.chat_aufloesen(chat)
            telegram = {"chat_id": int(chat_id), "name": name}
        discord = None
        ziel = (discord_ziel or "").strip()
        if ziel:
            from .. import discord_konto

            dk = discord_konto.konto()
            if dk.problem():   # kurz - die ganze Anleitung zeigt /discord
                raise dauerbetrieb.DauerFehler("Discord ist noch nicht eingerichtet (kein Bot-Token) - /discord zeigt, "
                                               "wie (ein eigener Bot, ca. 3 Minuten).")
            try:
                kanal_id, name = dk.ziel(ziel)
            except discord_konto.KontoFehler as exc:
                raise dauerbetrieb.DauerFehler(f"Discord: {exc}") from exc
            discord = {"chat_id": int(kanal_id), "name": name}
        return dauerbetrieb.Einstellungen(auftrag=auftrag, dateien=list(dateien or []), telegram=telegram,
                                          discord=discord, wecker_minuten=wecker_minuten, max_runden=max_runden, minuten=minuten,
                                          handy=handy).pruefen()

    def _dauer_starten(self, einst) -> str:
        from .. import dauerbetrieb

        if not self.config.api_key:
            raise dauerbetrieb.DauerFehler("Dafuer brauche ich erst einen Schluessel (Gehirn & Schluessel).")
        if self.spiel.aktiv:
            raise dauerbetrieb.DauerFehler("Gerade laeuft der Spielmodus - erst anhalten.")
        db = self._dauerbetrieb()
        if db.aktiv:
            db.stoppen("neu gestartet")
        db.starten(einst)
        self._dauer_ende_gemeldet = False
        self.tool_ctx.extra["werkzeug_beobachter"] = db.beobachten
        self._dauer_schleife_starten()
        text = ("\U0001F501 Dauer-Aktiv an – ich bleibe dran und reagiere sofort auf: "
                + ", ".join(k.titel for k in db.kanaele) + f" ({dauerbetrieb.grenzen_text(einst.max_runden, einst.minuten)})."
                + " Stoppen: Knopf im Reiter „Dauer-Aktiv“, /dauer stopp oder sag mir einfach, dass es reicht.")
        self._notice(text, "info")
        self._state_changed()
        return text

    def _dauer_stoppen(self, grund: str) -> str:
        db = self.__dict__.get("_dauer_obj")
        if db is None or not db.stoppen(grund):
            return "Der Dauer-Aktiv-Modus lief nicht."
        with self._lock:
            if getattr(self, "_dauer_runde_jetzt", False):
                self.brain.provider.cancel()   # die laufende Dauer-Runde gleich mit anhalten
        self.tool_ctx.extra.pop("werkzeug_beobachter", None)
        self._dauer_ende_gemeldet = True
        text = f"\U0001F501 Dauer-Aktiv-Modus beendet: {grund} – {db.runden} Runde(n)."
        self._dauer_melden(text, wichtig=db.einst.handy)
        self._state_changed()
        return text

    def _dauer_weiter(self) -> str:
        db = self.__dict__.get("_dauer_obj")
        if db is None or not db.weiter():
            return "Da ist nichts pausiert."
        self._notice("\U0001F501 Dauer-Aktiv: weiter.", "info")
        self._state_changed()
        self._dauer_wecken()
        return "Weiter - ich reagiere wieder auf neue Ereignisse."

    def _dauer_fortsetzen(self) -> None:
        """Nach einem Neustart: lief der Modus noch, geht er mit dem gemerkten Lese-Stand weiter."""
        if not self.primary:
            return
        try:
            db = self._dauerbetrieb()
            if not db.fortsetzen():
                return
        except Exception:  # noqa: BLE001
            logger.exception("Dauer-Aktiv: Fortsetzen ging nicht")
            return
        self._dauer_ende_gemeldet = False
        self.tool_ctx.extra["werkzeug_beobachter"] = db.beobachten
        self._dauer_schleife_starten()
        self._notice("\U0001F501 Dauer-Aktiv laeuft nach dem Neustart weiter. " + db.status_text(), "info")

    # -- Schleife und Runden -------------------------------------------------------------------------
    def _dauer_schleife_starten(self) -> None:
        t = self.__dict__.get("_dauer_thread")
        if t is not None and t.is_alive():
            return
        t = threading.Thread(target=self._dauer_schleife, name="dauer-aktiv", daemon=True)
        self._dauer_thread = t
        t.start()

    def _dauer_schleife(self) -> None:
        from .. import dauerbetrieb

        db = self._dauerbetrieb()
        while db.aktiv and not self._closing:
            try:
                if db.pruefen():
                    self._state_changed()
                self._dauer_wecken()
            except Exception:  # noqa: BLE001 - die Schleife darf nie sterben
                logger.exception("Dauer-Aktiv-Schleife")
            if self._stop_watch.wait(dauerbetrieb.PRUEF_INTERVALL_SEK):
                return
        if not db.aktiv:
            self.tool_ctx.extra.pop("werkzeug_beobachter", None)
            if not getattr(self, "_dauer_ende_gemeldet", True):
                self._dauer_ende_gemeldet = True
                self._dauer_melden(f"\U0001F501 Dauer-Aktiv-Modus beendet: {db.ende_grund or 'Ende'} – "
                                   f"{db.runden} Runde(n).", wichtig=db.einst.handy)
                self._state_changed()

    def _dauer_job_locked(self) -> dict | None:
        """Unter self._lock: liegt eine Dauer-Runde an? (Nach Nachrichten deines Menschen und dem AFK-Start.)"""
        db = self.__dict__.get("_dauer_obj")
        if db is None or not db.aktiv or self._afk is not None or self.spiel.aktiv:
            return None
        if getattr(self, "_show_aktiv", False) or not self.config.api_key:
            return None
        ereignisse = db.nehmen()
        if not ereignisse:
            return None
        self.brain.provider.cancel_event.clear()
        self._drop_turn = False
        return {"dauer": ereignisse}

    def _dauer_wecken(self) -> None:
        """Ist Nova frei, gleich eine Runde beginnen; sonst holt _next_job_locked sie, sobald sie frei ist."""
        db = self.__dict__.get("_dauer_obj")
        if db is None or not db.bereit():
            return
        with self._lock:
            if self._closing or self.busy or self._afk_pending is not None:
                return
            job = self._dauer_job_locked()
            if job is None:
                return
            self.busy = True
            self._live_turn = None
        self._start_job(job)

    def _run_dauer(self, ereignisse: list) -> None:
        """Eine Dauer-Runde: wie eine Nachricht, aber als Hinweis-Karte (keine Sprechblase 'von dir'), ohne
        Werkzeug-Grenze. Fremde Telegram-/Discord-Nachrichten belasten die Runde von Anfang an (Schutzschild)."""
        from .. import dauerbetrieb

        db = self._dauerbetrieb()
        if not db.aktiv:
            db.runde_fertig("", ereignisse)
            return
        extra = self.tool_ctx.extra
        extra["dauer_runde"] = True
        quellen = dauerbetrieb.schild_quellen(ereignisse)
        if quellen:
            extra["schild_vorbelastung"] = quellen
        anzeige = db.anzeige(ereignisse)
        self._last_answer = ""
        fehler = False
        with self._lock:
            self._dauer_runde_jetzt = True
        try:
            self._answer(anzeige, model_text=db.prompt(ereignisse), as_notice=True, notice_level="info")
        except Exception:
            fehler = True
            raise
        finally:
            with self._lock:
                self._dauer_runde_jetzt = False
            extra.pop("dauer_runde", None)
            extra.pop("schild_vorbelastung", None)
            antwort = (self._last_answer or "").strip()
            meldung = db.runde_fertig(antwort, ereignisse, fehler=fehler)
            if meldung:
                if not db.aktiv:
                    self._dauer_ende_gemeldet = True
                self._dauer_melden("\U0001F501 " + meldung, wichtig=True)
            elif db.einst.handy and antwort:
                self._dauer_handy(f"{anzeige}\n\n{antwort[:3000]}")
            self._state_changed()

    def _dauer_fuer_afk(self) -> str:
        """Im AFK-Modus: Ereignisse in den naechsten AFK-Schritt (keine eigene Runde, die den Schritt stoeren wuerde)."""
        db = self.__dict__.get("_dauer_obj")
        if db is None:
            return ""
        ereignisse = db.nehmen_fuer_afk()
        if not ereignisse:
            return ""
        from .. import dauerbetrieb

        neu = dauerbetrieb.schild_quellen(ereignisse)
        if neu:
            quellen = self.tool_ctx.extra.setdefault("schild_quellen", [])
            for q in neu:
                if q not in quellen:
                    quellen.append(q)
        return db.afk_text(ereignisse)

    # -- Melden ---------------------------------------------------------------------------------------
    def _dauer_melden(self, text: str, wichtig: bool = False) -> None:
        self._notice(text, "info")
        if wichtig:
            self._dauer_handy(text)

    def _dauer_handy(self, text: str) -> None:
        """Aufs Handy: ueber den laufenden Fernzugriff, sonst ueber den Nova-Bot aus der .env (wenn eingerichtet)."""
        try:
            relay = getattr(self, "_handy_relay", None)
            if relay is not None:
                relay.sende(text[:3500])
                return
            from ..handy import HandyRelay

            token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
            chat_id = int(os.environ.get("TELEGRAM_CHAT_ID", "").strip() or "0")
            if token and chat_id:
                HandyRelay(token, chat_id=chat_id).sende(text[:3500])
        except Exception:  # noqa: BLE001 - das Handy ist nur ein Zusatz
            logger.debug("Dauer-Aktiv: Handy-Hinweis ging nicht", exc_info=True)

    # -- /dauer ---------------------------------------------------------------------------------------
    def _dauer_command(self, args: str) -> None:
        sub = (args or "").strip().lower()
        if sub in ("stopp", "stop", "aus", "ende", "beenden"):
            self._dauer_stoppen("Stopp per /dauer stopp")
            return
        if sub in ("weiter", "fortsetzen"):
            print(self._dauer_weiter())
            return
        self._event({"type": "open", "what": "werkzeug", "werkzeug": "dauer"})
        if sub in ("", "status"):
            print(self._dauerbetrieb().status_text() + " Einstellen und starten: im Reiter „Dauer-Aktiv“ "
                  "oder sag mir, worauf ich warten soll.")
            return
        print("So geht's: /dauer (Reiter oeffnen + Stand), /dauer stopp, /dauer weiter (nach einer Pause).")


def _zahl(wert) -> int:
    try:
        return max(0, int(float(wert or 0)))
    except (TypeError, ValueError):
        return 0
