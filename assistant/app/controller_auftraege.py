"""Controller-Teil "Auftragsliste" (17.12.2026): dauerhafte Strichliste, Erinnern alle N Nachrichten, Zwischenstaende
in Chat/Telegram, Erinnerung an Unfertiges beim Start und nach AFK, /liste vom Handy, Reiter "Auftraege".

Die Liste selbst: assistant/auftragsliste.py; das Werkzeug fuer das Gehirn: assistant/tools/auftragsliste_tool.py.
"""
from __future__ import annotations

import time

from ..auftragsliste import AuftragFehler, Auftragsliste
from ..logging_setup import get_logger

logger = get_logger()

HANDY_BEFEHLE = ("/liste", "/auftraege", "/auftr\u00e4ge", "/todo", "/stand")


class AuftraegeMixin:
    """Wird in AppController gemischt (braucht config, tool_ctx, _event, _notice, _dauer_handy, _state_changed)."""

    # ------------------------------------------------------------------ Einrichten
    @property
    def auftraege(self) -> Auftragsliste:
        liste = self.__dict__.get("_auftragsliste")
        if liste is None:
            liste = Auftragsliste(self.config.project_root, bei_aenderung=self._auftrag_geaendert)
            self.__dict__["_auftragsliste"] = liste
        return liste

    def _auftraege_einrichten(self) -> None:
        self.tool_ctx.extra["auftragsliste"] = self.auftraege
        self.tool_ctx.extra["auftragsliste_aus"] = lambda: not self._auftraege_an()
        self.tool_ctx.extra["gedaechtnis_aus"] = lambda: not bool(getattr(self.config.memory, "aktiv", True))
        self.tool_ctx.extra["labor_erlaubt"] = lambda: self._labor_erlaubt()   # Werkzeug 'dechiffrieren' (Owner)
        self.tool_ctx.extra["netz_api"] = lambda: self     # Werkzeug 'nova_netz' (Geraete, Auftraege, Abgleich)
        self.tool_ctx.extra["familie_api"] = lambda: self  # Werkzeug 'familie' (Nachrichten/Erinnerungen/Auftraege)
        self.__dict__.setdefault("_zwischenstand_zuletzt", 0.0)
        self.__dict__.setdefault("_antwort_start", 0.0)

    def _auftraege_an(self) -> bool:
        return bool(getattr(self.config.conversation, "auftragsliste", True))

    # ------------------------------------------------------------------ Erinnern (alle N Nachrichten / AFK)
    def _mit_auftraege_hinweis(self, text: str, model_text: str | None, *, afk: bool = False) -> str | None:
        """Hoechstens alle N Nachrichten (im AFK-Modus jede Runde) die offene Strichliste mitgeben - als
        angehaengter App-Hinweis, nicht im System-Prompt (der bleibt stabil fuer den Zwischenspeicher)."""
        if not self._auftraege_an():
            return model_text
        try:
            alle = int(getattr(self.config.conversation, "auftraege_erinnern_alle", 10) or 0)
        except (TypeError, ValueError):
            alle = 10
        liste = self.auftraege
        from ..auftragsliste import mehrere_auftraege

        if not afk and mehrere_auftraege(text) and not liste.offene():
            return ("[Hinweis der App, nicht von deinem Menschen: das sieht nach mehreren Auftraegen bzw. Arbeit ueber "
                    "laengere Zeit aus. Lege sie ZUERST mit dem Werkzeug auftragsliste an (aktion anlegen, Teilschritte "
                    "als punkte), arbeite sie dann ab und hake jeden Punkt ab, sobald er erledigt ist.]\n\n"
                    + (model_text or text))
        if not afk and not liste.erinnern_faellig(alle):
            return model_text
        hinweis = liste.hinweis_text()
        if not hinweis:
            if afk:
                return ("[Hinweis der App: lege die Aufgaben fuer diese AFK-Zeit zuerst mit dem Werkzeug auftragsliste "
                        "an (Teilschritte als punkte) und hake sie ab - so verlierst du ueber Nacht keine aus den "
                        "Augen.]\n\n" + (model_text or text))
            return model_text
        return ("[Hinweis der App, nicht von deinem Menschen: deine Auftragsliste (Strichliste) - was noch offen ist:\n"
                f"{hinweis}\nArbeite das Offene ab, hake Erledigtes mit dem Werkzeug auftragsliste ab, halte bei "
                "groesseren Auftraegen kurz den Stand fest. Neue Auftraege deines Menschen legst du dort an. Wenn "
                "etwas nicht fertig wird: sag es ihm ehrlich und lass es offen.]\n\n" + (model_text or text))

    # ------------------------------------------------------------------ Zwischenstaende
    def _zwischenstand_modus(self) -> str:
        m = str(getattr(self.config.conversation, "zwischenstaende", "aus") or "aus").lower()
        return m if m in ("aus", "chat", "telegram", "beides") else "aus"

    def _zwischenstand_senden(self, text: str, *, immer: bool = False) -> bool:
        modus = self._zwischenstand_modus()
        if modus == "aus":
            return False
        try:
            minuten = max(0, int(getattr(self.config.conversation, "zwischenstand_minuten", 5) or 0))
        except (TypeError, ValueError):
            minuten = 5
        jetzt = time.monotonic()
        if not immer and jetzt - self.__dict__.get("_zwischenstand_zuletzt", 0.0) < minuten * 60:
            return False
        self.__dict__["_zwischenstand_zuletzt"] = jetzt
        if modus in ("chat", "beides"):
            try:
                self._notice(text, "info")
            except Exception:  # noqa: BLE001
                logger.debug("Zwischenstand im Chat ging nicht", exc_info=True)
        if modus in ("telegram", "beides"):
            self._dauer_handy(text)
        return True

    def _auftrag_geaendert(self, auftrag: dict, anlass: str) -> None:
        try:
            self._event({"type": "auftraege"})
        except Exception:  # noqa: BLE001
            pass
        if anlass == "fertig":
            self._zwischenstand_senden(self.auftraege.zwischenstand_text(auftrag, "Fertig"), immer=True)
        elif anlass in ("stand", "abgehakt", "angelegt") and len(auftrag.get("punkte") or []) >= 2:
            self._zwischenstand_senden(self.auftraege.zwischenstand_text(auftrag))

    def _auftraege_takt(self) -> None:
        """Bei jedem Werkzeug-Schritt: laeuft eine Antwort schon lange, kommt (gedrosselt) ein Zwischenstand der
        Auftraege in Arbeit - auch wenn Nova selbst keinen festhaelt."""
        if self._zwischenstand_modus() == "aus" or not self._auftraege_an():
            return
        start = self.__dict__.get("_antwort_start", 0.0)
        try:
            minuten = max(1, int(getattr(self.config.conversation, "zwischenstand_minuten", 5) or 5))
        except (TypeError, ValueError):
            minuten = 5
        if not start or time.monotonic() - start < minuten * 60:
            return
        laufend = [a for a in self.auftraege.offene() if a["status"] == "in_arbeit"]
        if laufend:
            self._zwischenstand_senden(self.auftraege.zwischenstand_text(laufend[-1], "Zwischenstand (l\u00e4uft noch)"))

    # ------------------------------------------------------------------ Erinnern an Unfertiges
    def _auftraege_beim_start(self) -> None:
        if not self._auftraege_an():
            return
        z = self.auftraege.zaehlen()
        if not z["auftraege"]:
            return
        self._notice("\U0001f4cb Noch offen von vorher: " + f"{z['auftraege']} Auftrag/Auftr\u00e4ge mit {z['punkte']} "
                     "offenen Punkten. Sag \u201eweiter mit den Auftr\u00e4gen\u201c oder schau in den Reiter "
                     "\u201eAuftr\u00e4ge\u201c.\n\n" + self.auftraege.uebersicht_text(), "info")

    def _auftraege_nach_afk(self) -> str:
        """Fuer den AFK-Bericht: was ist noch offen? (und aufs Handy, wenn Zwischenstaende an sind)"""
        if not self._auftraege_an() or not self.auftraege.offene():
            return ""
        text = self.auftraege.uebersicht_text()
        if self._zwischenstand_modus() in ("telegram", "beides"):
            self._dauer_handy("\U0001f319 AFK beendet. " + text)
        return text

    def _auftraege_handy_befehl(self, text: str) -> str | None:
        kopf = (text or "").strip().split(maxsplit=1)[0].lower().split("@", 1)[0] if (text or "").strip() else ""
        if kopf not in HANDY_BEFEHLE:
            return None
        if not self._auftraege_an():
            return "Die Auftragsliste ist ausgeschaltet."
        return self.auftraege.uebersicht_text()

    def _labor_erlaubt(self) -> bool:
        """Dechiffrier-Labor nur fuer die Owner-Stufe (zwischengespeichert: die Lizenzpruefung liest Dateien)."""
        jetzt = time.monotonic()
        merk = self.__dict__.get("_labor_merk")
        if merk and jetzt - merk[0] < 60:
            return merk[1]
        from ..dechiffrier_labor import ist_owner

        wert = ist_owner(self.config.project_root)
        self.__dict__["_labor_merk"] = (jetzt, wert)
        return wert

    # ------------------------------------------------------------------ Reiter "Auftraege" (API)
    def auftraege_zustand(self) -> dict:
        return {"ok": True, "an": self._auftraege_an(), "zwischenstaende": self._zwischenstand_modus(),
                "erinnern_alle": getattr(self.config.conversation, "auftraege_erinnern_alle", 10),
                **self.auftraege.ansicht()}

    def auftraege_aktion(self, body: dict) -> dict:
        """Der MENSCH aendert die Liste: abhaken, streichen (wird gemerkt), wieder oeffnen, Punkt dazu, neue Liste,
        loeschen, Erledigtes aufraeumen."""
        b = body if isinstance(body, dict) else {}
        akt = str(b.get("aktion") or "")
        liste = self.auftraege
        auftrag = str(b.get("auftrag") or "")
        punkt = str(b.get("punkt") or "")
        grund = str(b.get("grund") or "")[:200]
        try:
            if akt == "abhaken":
                liste.punkt_setzen(auftrag, punkt, "erledigt", von="mensch")
            elif akt == "punkt_oeffnen":
                liste.punkt_setzen(auftrag, punkt, "offen", von="mensch")
            elif akt == "punkt_streichen":
                liste.punkt_setzen(auftrag, punkt, "gestrichen", von="mensch", grund=grund)
            elif akt == "punkt_dazu":
                liste.punkt_dazu(auftrag, str(b.get("text") or ""))
            elif akt == "anlegen":
                liste.anlegen(str(b.get("titel") or ""), [p for p in (b.get("punkte") or []) if isinstance(p, str)],
                              quelle="mensch")
            elif akt == "streichen":
                liste.auftrag_setzen(auftrag, "gestrichen", von="mensch", grund=grund)
            elif akt == "erledigt":
                liste.auftrag_setzen(auftrag, "erledigt", von="mensch")
            elif akt == "oeffnen":
                liste.auftrag_setzen(auftrag, "offen", von="mensch")
            elif akt == "loeschen":
                liste.loeschen(auftrag)
            elif akt == "aufraeumen":
                liste.erledigte_aufraeumen()
            else:
                return {"ok": False, "error": "Unbekannte Aktion."}
        except AuftragFehler as exc:
            return {"ok": False, "error": str(exc)}
        liste.neu_erinnern()            # Nova soll die Aenderung bei der naechsten Nachricht gleich mitbekommen
        self._event({"type": "auftraege"})
        return self.auftraege_zustand()
