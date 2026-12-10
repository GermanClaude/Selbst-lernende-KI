"""Dienste-Reiter aus controller.py ausgelagert (Auftrag 12: reine Umstrukturierung, kein
Verhaltenswechsel): Ollama-Stand/Modelle, fertige Bilder + Fortschritt, Feedback & Fragen.
Die Methoden laufen unveraendert an AppController.
"""
from __future__ import annotations

from pathlib import Path

from ..anzeige import schoen
from ..config import save_setting, toml_string
from ..logging_setup import get_logger
from ..ui.cli import BILD_HINWEIS

logger = get_logger()


class DiensteMixin:
    # -- Ollama (kostenlos, auf dem PC): Stand, Modelle laden, Adresse -------------------
    def ollama_info(self) -> dict:
        """GET /api/ollama: laeuft Ollama? welche Modelle (mit Faehigkeiten)? was wird geladen?"""
        from .. import ollama
        from ..modelle import kurzbeschreibung

        info = ollama.status(self.config, http=self._ollama_http)
        dienst = ollama.Dienst(info["adresse"], self._ollama_http)
        for m in info["modelle"]:
            caps = self._ollama_caps.get((info["adresse"], m["name"]))
            if caps is None and info["laeuft"] and not info["openai"]:
                try:
                    caps = sorted(dienst.faehigkeiten(m["name"]))
                except ollama.OllamaFehler:
                    caps = None
                if caps is not None:
                    self._ollama_caps[(info["adresse"], m["name"])] = caps
            m["werkzeuge"] = None if caps is None else "tools" in caps
            m["sieht_bilder"] = None if caps is None else "vision" in caps
            m["denkt"] = None if caps is None else "thinking" in caps
            m["groesse_text"] = ollama.groesse_text(m["groesse"])
            m["aktiv"] = ollama.ist_installiert(self.config.ollama.model, [m["name"]])
            emp = ollama.empfohlen_info(m["name"])
            m["anzeige"] = emp["name"] if emp else m["name"]
        info["fehler"] = schoen(info["fehler"])
        info["empfohlen"] = [{**m, "info": schoen(m["info"])} for m in info["empfohlen"]]
        info["laden"] = self.ollama_lader.zustand()
        info["aktiv"] = self.config.active_provider == "ollama"
        info["model_name"] = schoen(kurzbeschreibung(self.config, "ollama"))
        info["kontext"] = int(self.config.ollama.kontext)
        return info

    def kontolos_info(self) -> dict:
        """GET /api/kontolos: Kann Nova ganz ohne Anmeldung laufen (Ollama + AI Horde + Wegwerf-Mail)?
        Liefert Bereitschaft je Baustein und die naechsten Schritte - rein informativ, aendert nichts."""
        from .. import kontolos
        u = kontolos.uebersicht(self.config, http=self._ollama_http)
        u["text"] = kontolos.text(self.config, http=self._ollama_http)
        return {"ok": True, **u}

    def ollama_laden(self, data: dict) -> dict:
        """POST /api/ollama/laden {"model"}: im Hintergrund herunterladen; Fortschritt als Ereignis
        {"type": "ollama_pull", "model", "text", "prozent", "erledigt", "gesamt", "fertig", "ok", ...}."""
        from .. import ollama

        modell = str(data.get("model") or "").strip()
        if not ollama.gueltiger_name(modell):
            return {"ok": False, "error": "Bitte einen g\u00fcltigen Modellnamen angeben (z.B. qwen3.5:4b)."}
        dienst = ollama.Dienst(ollama.adresse_aus(self.config), self._ollama_http)
        ok, message = self.ollama_lader.starten(dienst, modell, self._ollama_melde)
        if not ok:
            return {"ok": False, "error": schoen(message)}
        self._state_changed()
        return {"ok": True, "message": schoen(message)}

    def _ollama_melde(self, ev: dict) -> None:
        ev = dict(ev)
        if ev.get("fertig"):
            if ev.get("ok"):
                try:
                    extra = self._ollama_nach_laden(ev["model"])
                except Exception as exc:  # noqa: BLE001
                    logger.info("Nach dem Herunterladen: %s", exc)
                    extra = ""
                if extra:
                    ev["text"] = f"{ev.get('text', '')} {extra}".strip()
            for k in ("text", "fehler"):
                if ev.get(k):
                    ev[k] = schoen(ev[k])
        self._event({"type": "ollama_pull", **ev})
        if ev.get("fertig"):
            self._state_changed()

    def ollama_abbrechen(self) -> dict:
        return {"ok": self.ollama_lader.abbrechen()}

    def ollama_adresse(self, data: dict) -> dict:
        """POST /api/ollama/adresse {"adresse", "token"?}: nur http(s); leer = Standard. 'token' ist
        optional fuer einen OpenAI-kompatiblen LOKALEN Server mit Auth (z.B. Locally Uncensored)."""
        from .. import ollama

        try:
            adresse = ollama.pruefe_adresse(data.get("adresse"))
        except ValueError as exc:
            return {"ok": False, "error": schoen(str(exc))}
        try:
            save_setting(self.config.project_root, "ollama", "adresse", toml_string(adresse))
            if "token" in (data or {}):           # Token nur anfassen, wenn mitgeschickt
                token = str(data.get("token") or "").strip()
                save_setting(self.config.project_root, "ollama", "token", toml_string(token))
                self.config.ollama.token = token
        except OSError:
            return {"ok": False, "error": schoen("Konnte die Einstellung nicht speichern.")}
        self.config.ollama.adresse = adresse
        self._ollama_caps.clear()
        self._model_changed()
        return {"ok": True, "message": f"Ollama-Adresse: {adresse}", "ollama": self.ollama_info()}

    def ollama_starten(self) -> dict:
        from .. import ollama

        ok, message = ollama.starten()
        return {"ok": ok, "message": schoen(message), "error": "" if ok else schoen(message)}

    def _ollama_laden(self, modell: str) -> None:
        """'/ollama laden <modell>' im Chat der App: im Hintergrund, Fortschritt im Fenster."""
        result = self.ollama_laden({"model": modell})
        print(result.get("message") or result.get("error") or "")

    # In der App oeffnen /jarvis und /tutorial die Ansichten im Fenster (statt der Terminal-Versionen).
    def _jarvis_terminal(self) -> None:
        result = self.jarvis("start", "client")
        if result.get("ok"):
            self._event({"type": "open", "what": "jarvis"})
        else:
            print(result.get("error") or "Der Sprachmodus ging nicht.")

    def _bildpfad_hinweis(self, pfad: str) -> None:
        print("Bilder bitte \u00fcber die B\u00fcroklammer, mit Strg+V oder durch Hineinziehen anh\u00e4ngen.")

    def _tutorial_terminal(self) -> None:
        self._event({"type": "open", "what": "tutorial"})

    def _feedback_terminal(self) -> None:
        self._event({"type": "open", "what": "feedback"})

    def _bild_hilfe(self) -> None:
        print("Bilder schickst du in der App \u00fcber die B\u00fcroklammer neben dem Eingabefeld, mit Strg+V "
              "oder indem du sie ins Fenster ziehst.")

    # -- Bildgenerator: fertige Bilder und Fortschritt ins Fenster -----------------------
    def _on_image(self, info: dict) -> None:
        """Werkzeug bild_erstellen: {"pfad", "name", "prompt", "anbieter"} -> Ereignis "image"
        (und Verlauf, damit das Bild nach dem Neuladen wieder erscheint)."""
        from ..bildgenerator import DATEINAME_MUSTER, bilder_ordner

        self._bild_fortschritt = ""
        pfad = Path(str(info.get("pfad") or ""))
        name = str(info.get("name") or pfad.name)
        root = Path(self.permissions.workspace_root)
        try:
            rel = pfad.resolve().relative_to(root.resolve()).as_posix()
        except (OSError, ValueError):
            rel = name
        try:
            im_ordner = pfad.resolve().parent == bilder_ordner(root).resolve()
        except OSError:
            im_ordner = False
        entry = {"name": name, "prompt": str(info.get("prompt") or "")[:2000], "pfad": rel,
                 "anbieter": str(info.get("anbieter") or "")}
        if im_ordner and DATEINAME_MUSTER.match(name):
            entry = {"url": f"/api/bild/e/{name}", **entry}
            self.history.append({"role": "image", **entry})
            self._event({"type": "image", **entry})
        else:  # kann die App nicht anzeigen - wenigstens sagen, wo es liegt
            self._notice(f"Bild gespeichert: {rel}")
        if not info.get("lokal") and self._bild_hinweis_faellig():   # selbst gemalt: nichts ging nach aussen
            self._notice(BILD_HINWEIS)

    def _on_image_progress(self, text: str) -> None:
        text = " ".join(str(text or "").split())[:300]
        if text:
            self._event({"type": "image_progress", "text": schoen(text)})

    # -- Feedback & Fragen ----------------------------------------------------------------
    def feedback_status(self) -> dict:
        """GET /api/feedback (kann einmal am Tag kurz im Netz nachsehen, ob ein Postfach da ist)."""
        from .. import feedback

        try:
            return feedback.status(self.config, fetch=self._feedback_fetch)
        except Exception as exc:  # noqa: BLE001
            logger.info("Feedback-Status: %s", type(exc).__name__)
            return {"ok": True, "configured": False, "due": self._feedback_due(), "pending": 0,
                    "max_images": feedback.MAX_BILDER}

    def feedback_send(self, data: dict) -> dict:
        """POST /api/feedback - laeuft im Anfrage-Thread des Servers (der Chat bleibt frei)."""
        from .. import feedback

        images = data.get("images")
        if images is not None and not isinstance(images, list):
            return {"ok": False, "status": "abgelehnt", "error": "Die Bilder kamen nicht richtig an."}
        # Aus dem Fenster nur eingebettete Bilder - nie Dateipfade (sonst liest die Anfrage beliebige
        # Dateien, unter Windows auch \\server\freigabe).
        if images and not all(isinstance(e, dict) and isinstance(e.get("data"), str)
                              and e["data"].strip().lower().startswith("data:image/") for e in images):
            return {"ok": False, "status": "abgelehnt", "error": "Die Bilder kamen nicht richtig an."}
        contact = data.get("contact")
        if not self._feedback_lock.acquire(blocking=False):  # Doppelklick: nur EINE Sendung
            return {"ok": False, "status": "abgelehnt", "error": "Dein Feedback wird gerade schon gesendet."}
        try:
            ergebnis = feedback.abschicken(
                self.config, kind=str(data.get("kind") or "feedback"), stars=data.get("stars"),
                text=str(data.get("text") or ""), contact=str(contact) if contact else None,
                bilder=images or None, trigger=str(data.get("trigger") or "menue"),
                oeffentlich=data.get("public") is True, name=str(data.get("name") or "")[:200],
                hardware=data.get("hardware") is True, software=data.get("software") is True,
                stern_pflicht=True, post=self._feedback_post, fetch=self._feedback_fetch)
        finally:
            self._feedback_lock.release()
        if ergebnis.ok:
            self._state_changed()  # Nachfrage erledigt
        if ergebnis.status == "gesendet":
            self._feedback_ausgang_bald()
        return ergebnis.als_antwort()

    def bewertungen(self) -> dict:
        """GET /api/bewertungen - Durchschnitt und oeffentliche Rezensionen (1 Stunde gemerkt)."""
        from .. import feedback

        try:
            daten = feedback.bewertungen(self.config, fetch=self._feedback_fetch)
        except Exception as exc:  # noqa: BLE001
            logger.info("Bewertungen: %s", type(exc).__name__)
            daten = None
        return {"ok": True, "bewertungen": daten}

    def feedback_seen(self, which: str = "gezeigt") -> dict:
        """POST /api/feedback/gezeigt (Pop-up erscheint) und /api/feedback/spaeter (weggeklickt):
        beides heisst "jetzt gezeigt" - die naechste Nachfrage kommt erst in ein paar Tagen."""
        from .. import feedback

        feedback.gezeigt(root=self.config)
        self._state_changed()
        return {"ok": True, "due": self._feedback_due()}

    def _feedback_changed(self) -> None:
        self._state_changed()

