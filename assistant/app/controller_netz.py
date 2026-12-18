"""Controller-Teil "Nova-Netz" (17.12.2026): Novas im WLAN, Kopplung per Code, geteiltes Gedaechtnis + Auftragsliste,
Auftraege an andere Novas, Nova auf USB-Stick. Technik: assistant/nova_netz.py, assistant/usb_nova.py."""
from __future__ import annotations

import threading

from ..logging_setup import get_logger

logger = get_logger()

GETEILT_ZUSAETZLICH = ("data/auftragsliste.json",)


class NetzMixin:
    """Wird in AppController gemischt (braucht config, memory, auftraege, submit, _notice, _event)."""

    @property
    def netz(self):
        n = self.__dict__.get("_netz")
        if n is None:
            from .. import __version__
            from ..nova_netz import NovaNetz, os_name

            c = self.config.netz
            n = NovaNetz(self.config.project_root, name=(c.name or os_name()), art=c.art, version=__version__,
                         tragbar=c.art == "usb", ereignis=self._netz_ereignis, sync_export=self._netz_export,
                         sync_import=self._netz_import, auftrag=self._netz_auftrag)
            self.__dict__["_netz"] = n
        return n

    def _netz_starten(self) -> None:
        """Beim Start (nur Haupt-Nova am PC): ist 'im Netz sichtbar' an, Netz starten."""
        try:
            from .handy_server import cloud_modus

            if cloud_modus() or not getattr(self, "primary", True) or not self.config.netz.sichtbar:
                return
        except Exception:  # noqa: BLE001
            return
        threading.Thread(target=lambda: self.netz.starten(), name="netz-start", daemon=True).start()

    # ------------------------------------------------------------------ Hooks fuer nova_netz
    def _netz_dateien(self):
        from ..abgleich import GETEILTE_DATEIEN, MitDateien

        return MitDateien(self.memory, self.config.project_root, GETEILTE_DATEIEN + GETEILT_ZUSAETZLICH)

    def _netz_export(self) -> dict:
        if not bool(getattr(self.config.memory, "aktiv", True)):
            return {}
        return self._netz_dateien().exportieren()

    def _netz_import(self, daten: dict) -> dict:
        if not bool(getattr(self.config.memory, "aktiv", True)) or not daten:
            return {}
        zahlen = self._netz_dateien().importieren(daten)
        if zahlen.get("dateien"):
            try:
                self.auftraege._laden()           # die Auftragsliste kam neu von der anderen Nova
                self._event({"type": "auftraege"})
            except Exception:  # noqa: BLE001
                pass
        try:
            self.brain.gedaechtnis_neu_laden()
        except Exception:  # noqa: BLE001
            pass
        return zahlen

    def _netz_auftrag(self, von: str, text: str) -> str:
        """Auftrag einer gekoppelten Nova: in die Auftragsliste und als Nachricht in den Chat (die Rechte hier gelten
        wie immer - Rueckfragen beantwortet der Mensch an DIESEM Geraet)."""
        if not self.config.netz.auftraege_annehmen:
            return "Diese Nova nimmt gerade keine Auftraege aus dem Netz an."
        try:
            self.auftraege.anlegen(f"Aus dem Nova-Netz ({von}): {text[:120]}", [], text, quelle="netz")
        except Exception:  # noqa: BLE001
            pass
        self._notice(f"\U0001f310 Auftrag aus dem Nova-Netz von \u201e{von}\u201c: {text[:300]}", "info")
        self.submit(f"[Auftrag aus dem Nova-Netz von deiner Nova \u201e{von}\u201c - gleicher Mensch, anderes Geraet] {text}")
        return (f"Angenommen \u2013 \u201e{self.netz.name}\u201c arbeitet daran. Der Stand erscheint in der "
                "Auftragsliste (Abgleich alle 2 Minuten).")

    def _netz_ereignis(self, e: dict) -> None:
        art = e.get("art")
        if art == "kopplung_code":
            code = str(e.get("code") or "")
            self._notice(f"\U0001f510 \u201e{e.get('name')}\u201c ({e.get('adresse')}) m\u00f6chte sich mit dieser Nova "
                         f"koppeln. Code: {code[:3]} {code[3:]} \u2013 tippe ihn auf dem anderen Ger\u00e4t ein. "
                         "Warst du das nicht? Dann einfach ignorieren.", "warn")
        elif art == "gekoppelt":
            self._notice(f"\U0001f310 Gekoppelt mit \u201e{e.get('name')}\u201c \u2013 ab jetzt teilt ihr euch das "
                         "Ged\u00e4chtnis und k\u00f6nnt euch Auftr\u00e4ge schicken.", "info")
        try:
            self._event({"type": "netz", "art": art})
        except Exception:  # noqa: BLE001
            pass

    # ------------------------------------------------------------------ API fuer das Netz-Fenster
    def netz_zustand(self) -> dict:
        from .. import usb_nova

        z = self.netz.zustand()
        z.update(ok=True, sichtbar=bool(self.config.netz.sichtbar), auftraege_annehmen=self.config.netz.auftraege_annehmen,
                 usb=usb_nova.zustand())
        return z

    def netz_aktion(self, body: dict) -> dict:
        from ..config import save_setting, toml_string

        b = body if isinstance(body, dict) else {}
        akt = str(b.get("aktion") or "")
        pid = str(b.get("id") or "")
        try:
            if akt == "sichtbar":
                an = bool(b.get("an"))
                save_setting(self.config.project_root, "netz", "sichtbar", "true" if an else "false")
                self.config.netz.sichtbar = an
                if an and not self.netz.starten():
                    return {"ok": False, "error": "Der Netz-Port ist belegt \u2013 l\u00e4uft schon eine Nova?"}
                if not an:
                    self.netz.stoppen()
            elif akt == "name":
                name = str(b.get("name") or "").strip()[:40]
                save_setting(self.config.project_root, "netz", "name", toml_string(name))
                self.config.netz.name = name
                self.netz.name = name or self.netz.name
            elif akt == "koppeln":
                return {**self.netz.koppeln_start(pid), "zustand": self.netz_zustand()}
            elif akt == "code":
                r = self.netz.koppeln_code(pid, str(b.get("code") or ""))
                threading.Thread(target=lambda: self._netz_sicher(self.netz.abgleichen, pid), daemon=True).start()
                return {**r, "zustand": self.netz_zustand()}
            elif akt == "trennen":
                self.netz.trennen(pid)
            elif akt == "teilen":
                self.netz.einstellen(pid, bool(b.get("an")))
            elif akt == "abgleichen":
                r = self.netz.abgleichen(pid)
                neu = sum(v for v in (r.get("ergebnis") or {}).values() if isinstance(v, int))
                hinweis = ("Abgleich ist f\u00fcr diese Nova ausgeschaltet." if r.get("aus") else
                           f"Abgeglichen \u2013 {neu} neue Eintr\u00e4ge hier." if neu else
                           "Abgeglichen \u2013 beide sind auf demselben Stand.")
                return {"ok": True, **r, "hinweis": hinweis, "zustand": self.netz_zustand()}
            elif akt == "auftrag":
                text = str(b.get("text") or "").strip()
                if not text:
                    return {"ok": False, "error": "Was soll die andere Nova tun?"}
                return {"ok": True, "antwort": self.netz.auftrag_senden(pid, text, timeout=30)}
            elif akt == "annehmen":
                an = bool(b.get("an"))
                save_setting(self.config.project_root, "netz", "auftraege_annehmen", "true" if an else "false")
                self.config.netz.auftraege_annehmen = an
            elif akt == "fenster":
                return self._netz_fenster()
            elif akt == "usb":
                from .. import usb_nova

                return usb_nova.anlegen_starten(str(b.get("laufwerk") or ""), self.config.project_root,
                                                schluessel=bool(b.get("schluessel")), melde=self._event)
            else:
                return {"ok": False, "error": "Unbekannte Aktion."}
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        return {"ok": True, "zustand": self.netz_zustand()}

    def _netz_fenster(self) -> dict:
        """Eigenes Programmfenster (wie Preisfinder/Labor); ohne echtes Fenster: 'browser'."""
        neu = getattr(self, "_neues_fenster", None)
        basis = str(getattr(self, "_haupt_url", "") or "")
        if not neu or "?" not in basis:
            return {"ok": True, "fenster": "browser"}
        vorhanden = self.__dict__.get("_netz_win")
        if vorhanden is not None:
            try:
                vorhanden.show()
                return {"ok": True, "fenster": "nativ"}
            except Exception:  # noqa: BLE001 - war wohl schon zu
                self.__dict__.pop("_netz_win", None)
        wurzel, abfrage = basis.split("?", 1)
        try:
            win = neu("Nova \u2013 Netz & Familie", wurzel.rstrip("/") + "/netz?" + abfrage)
        except Exception as exc:  # noqa: BLE001
            logger.info("Netz-Fenster ging nicht: %s", exc)
            return {"ok": True, "fenster": "browser"}
        self.__dict__["_netz_win"] = win
        try:
            win.events.closed += lambda *_a: self.__dict__.pop("_netz_win", None)
            win.resize(1040, 860)
        except Exception:  # noqa: BLE001
            pass
        return {"ok": True, "fenster": "nativ"}

    @staticmethod
    def _netz_sicher(fn, *args) -> None:
        try:
            fn(*args)
        except Exception as exc:  # noqa: BLE001
            logger.info("Nova-Netz: %s", exc)
