"""Oberflaechen-Reiter aus controller.py ausgelagert (Auftrag 12: reine Umstrukturierung, kein
Verhaltenswechsel): Tutorial & Aussehen, Stimme, Einstellungen-Panel, Themen-Modi/Rollen.
Die Methoden laufen unveraendert an AppController.
"""
from __future__ import annotations

import json
import re
import threading
import time

from ..anzeige import schoen
from ..logging_setup import get_logger
from ..voice import VoiceOutput

logger = get_logger()


class OberflaecheMixin:
    # -- Tutorial & Aussehen --------------------------------------------------------
    def _tutorial_done(self) -> bool:
        from ..tutorial import is_done

        return is_done(self.config.project_root)

    def tutorial(self, ausfuehrlich: bool = False) -> dict:
        from ..tutorial import steps

        shown = [{k: (schoen(v) if k in ("titel", "text", "zeigen") and isinstance(v, str) else v)
                  for k, v in step.items()}
                 for step in steps(self.config, ausfuehrlich=ausfuehrlich)]  # ids/ziele bleiben unveraendert
        return {"steps": shown, "done": self._tutorial_done(), "ausfuehrlich": ausfuehrlich}

    def tutorial_action(self, action: str) -> dict:
        from ..tutorial import mark_done

        if action == "done":
            mark_done(self.config.project_root)
            self._state_changed()
        return {"ok": True}

    def appearance(self) -> dict:
        from .. import aussehen

        settings = aussehen.load(self.config.project_root)
        return {"settings": settings,
                "has_css": bool(aussehen.css(self.config.project_root)),
                # wie die gewaehlte Vorlage von Haus aus ist (hell/dunkel) - "Automatisch" zeigt sie so
                "thema_modus": aussehen.thema_modus(settings.get("thema"))}

    def appearance_setzen(self, body: dict) -> dict:
        """Direkte UI-Auswahl der Nachrichten-Farben (eigene Blase / Nova-Blase / Chat-Hintergrund).
        Leerer Wert = diese Farbe zuruecksetzen. Danach l\u00e4dt die App ihr Aussehen frisch."""
        from .. import aussehen

        if not isinstance(body, dict):
            return {"ok": False, "error": "Keine gueltige Eingabe."}
        erlaubt = ("blase_ich", "blase_nova", "chat_hintergrund", "akzentfarbe")
        aenderungen = {k: (body.get(k) or None) for k in erlaubt if k in body}
        if not aenderungen:
            return {"ok": False, "error": "Keine Farbe angegeben."}
        try:
            aussehen.save(self.config.project_root, aenderungen)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        self._event({"type": "appearance"})   # die App l\u00e4dt /custom.css + Aussehen neu
        return {"ok": True, "settings": aussehen.load(self.config.project_root)}

    def hintergrundbild_setzen(self, data_url, deckkraft=0.35, bereich=None) -> dict:
        """Direkte UI-Auswahl eines Hintergrundbilds (als data:-URL vom Datei-Dialog) + Deckkraft des
        Schleiers davor. Wird update-fest als config/app-hintergrund.* gespeichert."""
        import base64
        import re

        from .. import aussehen

        if not str(data_url or "").strip():
            # Kein neues Bild - nur die Deckkraft des vorhandenen Bilds aendern (Schieberegler).
            try:
                aussehen.set_deckkraft(self.config.project_root, deckkraft)
            except (ValueError, OSError) as exc:
                return {"ok": False, "error": str(exc)}
            self._event({"type": "appearance"})
            return {"ok": True, "settings": aussehen.load(self.config.project_root)}
        m = re.match(r"data:image/(png|jpe?g|webp|gif);base64,(.+)$", str(data_url or ""), re.S)
        if not m:
            return {"ok": False, "error": "Bitte ein Bild (PNG, JPG, WebP oder GIF) auswaehlen."}
        endung = "jpg" if m.group(1) in ("jpeg", "jpg") else m.group(1)
        try:
            daten = base64.b64decode(m.group(2))
        except Exception:  # noqa: BLE001
            return {"ok": False, "error": "Das Bild liess sich nicht lesen."}
        try:
            dk = min(0.9, max(0.0, float(deckkraft)))
        except (TypeError, ValueError):
            dk = 0.35
        daten, endung = aussehen.hintergrund_vorbereiten(daten, endung)
        bereich = bereich if bereich in aussehen.HINTERGRUND_BEREICHE else None
        try:
            aussehen.set_hintergrund(self.config.project_root, daten, endung, deckkraft=dk, bereich=bereich)
        except (ValueError, OSError) as exc:
            return {"ok": False, "error": schoen(str(exc))}
        self._event({"type": "appearance"})
        return {"ok": True, "settings": aussehen.load(self.config.project_root)}

    def hintergrundbild_entfernen(self) -> dict:
        from .. import aussehen

        aussehen.clear_hintergrund(self.config.project_root)
        self._event({"type": "appearance"})
        return {"ok": True, "settings": aussehen.load(self.config.project_root)}

    def avatarbild_setzen(self, data_url) -> dict:
        """Ein eigenes Avatar-Bild setzen (als data:-URL). Wird update-fest als config/app-avatar.*
        gespeichert und die Avatar-Art auf 'bild' gestellt. Nova belebt es dann als Begleiter."""
        import base64
        import re

        from .. import aussehen

        m = re.match(r"data:image/(png|jpe?g|webp|gif);base64,(.+)$", str(data_url or ""), re.S)
        if not m:
            return {"ok": False, "error": "Bitte ein Bild (PNG, JPG, WebP oder GIF) auswaehlen."}
        endung = "jpg" if m.group(1) in ("jpeg", "jpg") else m.group(1)
        try:
            daten = base64.b64decode(m.group(2))
        except Exception:  # noqa: BLE001
            return {"ok": False, "error": "Das Bild liess sich nicht lesen."}
        daten, endung = aussehen.avatar_vorbereiten(daten, endung)
        try:
            aussehen.set_avatar_bild(self.config.project_root, daten, endung)
        except (ValueError, OSError) as exc:
            return {"ok": False, "error": schoen(str(exc))}
        self._event({"type": "appearance"})
        return {"ok": True, "settings": aussehen.load(self.config.project_root)}

    def avatarbild_entfernen(self) -> dict:
        from .. import aussehen

        aussehen.clear_avatar_bild(self.config.project_root)
        self._event({"type": "appearance"})
        return {"ok": True, "settings": aussehen.load(self.config.project_root)}

    def custom_css(self) -> str:
        from .. import aussehen

        root = self.config.project_root
        # Erst das von Nova erzeugte CSS (Vorlage + Hintergrundbild), dann das eigene CSS des
        # Nutzers - so gewinnt sein handgeschriebenes CSS.
        erzeugt = aussehen.generated_css(root)
        eigen = aussehen.css(root)
        return (erzeugt + "\n" + eigen).strip() if erzeugt else eigen

    # -- Design-Seite: alle Farben, Schrift, Calminium, Import/Teilen ------------------
    def _design_pruefung(self, erg: dict) -> dict:
        """Pruef-Ergebnis fuer die Oberflaeche (Meldungen mit Umlauten)."""
        return {"ok": erg.get("ok", False), "fehler": [schoen(t) for t in erg.get("fehler", [])],
                "hinweise": [schoen(t) for t in erg.get("hinweise", [])],
                "design": erg.get("design", {}), "kontrast": erg.get("kontrast", {})}

    def design_zustand(self) -> dict:
        from .. import aussehen, design

        root = self.config.project_root
        data = aussehen.load(root)
        return {
            "ok": True,
            "einstellungen": {k: v for k, v in data.items() if k not in ("begruessung", "beispiele")},
            "design": design.aktuelles_design(root),
            "vorlagen": [{"id": k, "name": schoen(t["name"]), "akzent": t["akzent"], "vars": t["vars"]}
                         for k, t in aussehen.THEMES.items()],
            "schriften": [{"id": k, "name": schoen(n), "stapel": s} for k, (n, s) in aussehen.SCHRIFTEN.items()],
            "farb_vars": list(aussehen.FARB_VARS),
            "calminium_standard": aussehen.CALMINIUM_STANDARD,
            "meine": design.meine_designs(root),
            "css": aussehen.css(root),
            "fensterglas": self.fensterglas_zustand(),
            "hintergrund": data.get("hintergrund") if isinstance(data.get("hintergrund"), dict) else None,
            "hg_vorschau": aussehen.hintergrund_vorschau(root),
            "avatar_vorschau": aussehen.avatar_bild_vorschau(root),
        }

    def design_bilder(self) -> dict:
        """Bilder, die Nova erstellt oder gemalt hat (Arbeitsordner/bilder) - neueste zuerst, fuer die
        Auswahl als Hintergrund auf der Design-Seite."""
        from ..bildgenerator import DATEINAME_MUSTER, bilder_ordner

        ordner = bilder_ordner(self.permissions.workspace_root)
        try:
            dateien = [p for p in ordner.iterdir() if p.is_file() and DATEINAME_MUSTER.match(p.name)]
        except OSError:
            dateien = []
        dateien.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        return {"ok": True, "bilder": [{"name": p.name, "url": f"/api/bild/e/{p.name}"} for p in dateien[:36]]}

    def design_aktion(self, body: dict) -> dict:
        """Aenderungen von der Design-Seite. Jede wirksame Aenderung -> Ereignis 'appearance'."""
        from .. import aussehen, design

        if not isinstance(body, dict):
            return {"ok": False, "error": "Keine gueltige Eingabe."}
        root = self.config.project_root
        aktion = str(body.get("aktion") or "")
        try:
            if aktion == "farbe":                      # eine Grundfarbe ("" = zuruecksetzen)
                name, wert = str(body.get("name") or ""), body.get("wert") or ""
                if name in ("akzentfarbe", "sphaere_farbe"):
                    aussehen.save(root, {name: wert or None})
                else:
                    aussehen.save(root, {"farben": aussehen.farben_mischen(root, {name: wert})})
            elif aktion == "farben_weg":
                aussehen.save(root, {"farben": None})
            elif aktion == "setzen":                   # schriftart, schriftgroesse, ecken, dichte, stil ...
                erlaubt = ("schriftart", "schriftgroesse", "ecken", "dichte", "stil", "avatar", "bewegung",
                           "gefuehle", *aussehen.AUFBAU_KEYS)
                aenderungen = {k: (body.get(k) if body.get(k) not in ("",) else None) for k in erlaubt if k in body}
                if not aenderungen:
                    return {"ok": False, "error": "Nichts angegeben."}
                aussehen.save(root, aenderungen)
            elif aktion == "calminium":
                wert = ({"deckkraft": body.get("deckkraft", aussehen.CALMINIUM_STANDARD["deckkraft"]),
                         "unschaerfe": body.get("unschaerfe", aussehen.CALMINIUM_STANDARD["unschaerfe"])}
                        if body.get("an") else None)
                aussehen.save(root, {"calminium": wert})
            elif aktion == "vorlage":
                aussehen.set_thema(root, str(body.get("name") or ""))
            elif aktion in ("pruefen", "web"):         # nur ansehen - noch nichts uebernehmen
                if aktion == "web":
                    neu, art, adresse = design.aus_dem_web(str(body.get("url") or ""))
                else:
                    neu, art = design.umwandeln(str(body.get("text") or ""))
                    adresse = ""
                return {"ok": True, "art": art, "adresse": adresse, "pruefung": self._design_pruefung(design.pruefen(neu))}
            elif aktion == "anwenden":
                erg = design.anwenden(root, body.get("design") or {})
                self._event({"type": "appearance"})
                return {"ok": True, "pruefung": self._design_pruefung(erg)}
            elif aktion == "teilen":
                ordner = self.config.workspace_path / "designs"
                erg = design.teilen(root, str(body.get("name") or ""), str(body.get("autor") or ""),
                                    str(body.get("beschreibung") or ""), ordner=ordner)
                return {"ok": erg["ok"], "code": erg.get("code"), "datei": erg.get("datei"),
                        "pruefung": self._design_pruefung(erg["pruefung"])}
            elif aktion == "sichern":
                d = design.design_sichern(root, str(body.get("name") or "").strip()[:40])
                return {"ok": True, "gesichert": d, "meine": design.meine_designs(root)}
            elif aktion == "meine_anwenden":
                treffer = next((d for d in design.meine_designs(root)
                                if d.get("name", "").lower() == str(body.get("name") or "").lower()), None)
                if not treffer:
                    return {"ok": False, "error": "Dieses Design gibt es nicht mehr."}
                design.anwenden(root, treffer, komplett=True)
            elif aktion == "meine_loeschen":
                if not body.get("bestaetigt"):
                    return {"ok": False, "error": "Bitte bestaetigen."}
                if not design.design_loeschen(root, str(body.get("name") or "")):
                    return {"ok": False, "error": "Dieses Design gibt es nicht mehr."}
                return {"ok": True, "meine": design.meine_designs(root)}
            elif aktion == "hg_bereich":               # Hintergrundbild: ganze App oder nur hinter dem Chat
                aussehen.set_hintergrund_bereich(root, str(body.get("bereich") or ""))
            elif aktion == "hg_aus_bild":              # ein von Nova erstelltes/gemaltes Bild als Hintergrund
                from ..bildgenerator import DATEINAME_MUSTER, bilder_ordner

                name = str(body.get("name") or "")
                if not DATEINAME_MUSTER.match(name):
                    return {"ok": False, "error": "Dieses Bild gibt es nicht."}
                try:
                    daten = (bilder_ordner(self.permissions.workspace_root) / name).read_bytes()
                except OSError:
                    return {"ok": False, "error": "Dieses Bild gibt es nicht mehr."}
                alt = aussehen.load(root).get("hintergrund")
                deck = alt.get("deckkraft", 0.35) if isinstance(alt, dict) else 0.35
                daten, endung = aussehen.hintergrund_vorbereiten(daten, name.rsplit(".", 1)[-1])
                aussehen.set_hintergrund(root, daten, endung, deckkraft=deck)
            elif aktion == "css":                      # eigenes CSS (fuer Fortgeschrittene)
                text = aussehen.set_css(root, str(body.get("css") or ""))
                self._event({"type": "appearance"})
                return {"ok": True, "css": text}
            elif aktion == "zuruecksetzen":            # nur das Design - Bild, CSS, Begruessung bleiben
                if not body.get("bestaetigt"):
                    return {"ok": False, "error": "Bitte bestaetigen."}
                data = aussehen.load(root)
                for k in design.WERT_KEYS + ("thema",):
                    data.pop(k, None)
                aussehen.schreiben(root, data)
            else:
                return {"ok": False, "error": "Unbekannte Aktion."}
        except (ValueError, TypeError) as exc:
            return {"ok": False, "error": schoen(str(exc))}
        self._event({"type": "appearance"})
        zustand = self.design_zustand()
        return {"ok": True, "einstellungen": zustand["einstellungen"], "design": zustand["design"]}

    # -- Fenster-Glas (echtes Windows-11-Glas fuer das App-Fenster) ---------------------
    def fensterglas_zustand(self) -> dict:
        from .. import aussehen
        from . import fensterglas

        art = aussehen.load(self.config.project_root).get("fensterglas") or "aus"
        return {"ok": True, "art": art if art in fensterglas.ARTEN else "aus",
                "unterstuetzt": fensterglas.unterstuetzt(), "fenster": getattr(self, "_window", None) is not None}

    def fensterglas_aktion(self, body: dict) -> dict:
        """'setzen' {art, dunkel, grund}: speichern + am Fenster anwenden. 'sync' {dunkel, grund}: gespeicherte Art
        (neu) anwenden, z.B. nach dem Laden oder wenn hell/dunkel wechselt. -> {ok, aktiv, art, meldung}"""
        from .. import aussehen
        from . import fensterglas

        if not isinstance(body, dict):
            return {"ok": False, "error": "Keine gueltige Eingabe."}
        root = self.config.project_root
        aktion = str(body.get("aktion") or "sync")
        dunkel = bool(body.get("dunkel", True))
        grund = str(body.get("grund") or "")
        grund = grund if re.fullmatch(r"#[0-9a-fA-F]{6}", grund) else "#111318"
        if aktion == "setzen":
            art = str(body.get("art") or "")
            if art not in fensterglas.ARTEN:
                return {"ok": False, "error": "Moeglich sind aus, mica oder acryl."}
            if art != "aus" and not fensterglas.unterstuetzt():
                return {"ok": False, "error": schoen("Fenster-Glas braucht Windows 11 (ab Version 22H2).")}
            aussehen.save(root, {"fensterglas": None if art == "aus" else art})
        elif aktion == "sync":
            art = aussehen.load(root).get("fensterglas") or "aus"
            if body.get("war_aktiv") is False and art == "aus":
                return {"ok": True, "aktiv": False, "art": "aus", "meldung": ""}
        else:
            return {"ok": False, "error": "Unbekannte Aktion."}
        win = getattr(self, "_window", None)
        if win is None:
            return {"ok": True, "aktiv": False, "art": art,
                    "meldung": schoen("Gespeichert - sichtbar im App-Fenster (nicht im Browser oder auf dem Handy).")}
        ok, meldung = fensterglas.anwenden(win, art, dunkel=dunkel, grundfarbe=grund)
        return {"ok": True, "aktiv": bool(ok and art != "aus"), "art": art, "meldung": schoen(meldung),
                "fehler": not ok}

    # -- Stimme (Auswahl-Liste in der App) ---------------------------------------
    _STIMME_CACHE_S = 30.0

    def stimme_zustand(self) -> dict:
        """Alles, was die App fuer die Stimmen-Auswahl braucht. Kurz zwischengespeichert: state() fragt das
        bei jeder Aenderung, die Pruefungen (Pakete, Modell-Dateien, Manifeste) kosten sonst ~10 ms je Aufruf.
        Neu berechnet nach 30 s, bei anderer Stimme/anderem Namen und wenn ein Download startet oder endet."""
        import copy
        import time

        v = self.config.voice
        schluessel = (v.stimme, v.stimme_name, getattr(v, "stimme_motor", "eigen"),
                      tuple(sorted(self.__dict__.get("_downloads_laufend", ()))),
                      bool(self.__dict__.get("_lokal_install_laeuft")))
        merk = self.__dict__.get("_stimme_cache")
        jetzt = time.monotonic()
        if merk is not None and merk[1] == schluessel and jetzt - merk[0] < self._STIMME_CACHE_S:
            return copy.deepcopy(merk[2])
        ergebnis = self._stimme_zustand_neu()
        self._stimme_cache = (jetzt, schluessel, ergebnis)
        return copy.deepcopy(ergebnis)

    def _stimme_zustand_neu(self) -> dict:
        from .. import voice as voicemod

        from .. import stimme_lokal
        from .. import nova_stimme
        keys = self.config.stimme_keys
        lokal_status = stimme_lokal.stufen_status()
        nova_status = nova_stimme.zustand(self.config.voice.stimme_name,
                                          getattr(self.config.voice, "stimme_motor", "eigen"))
        nova_status["laedt"] = any("Novas Stimme" in t for t in self.__dict__.get("_downloads_laufend", ()))
        optionen = []
        for e in voicemod.STIMMEN:
            if not voicemod.in_auswahl_zeigen(e["id"], self.config.voice.stimme or "frei"):
                continue      # in der exe nicht einrichtbar (Piper alt, Kokoro) - keine Sackgasse anbieten
            hat = True if e.get("kostenlos") else bool(keys.get(e["id"]))
            if e["id"] == "nova":
                bereit = nova_status["bereit"]
            elif e["id"] == "kokoro":
                bereit = voicemod.kokoro_verfuegbar()
            elif e["id"] == "piper":
                bereit = voicemod.piper_verfuegbar()
            elif e["id"] == "lokal":
                bereit = True   # faellt immer sauber auf Piper/frei zurueck
            else:
                bereit = hat
            # "lokal" ist immer nutzbar; "braucht_download" zeigt nur, dass die BESTE Stufe (Chatterbox)
            # noch nicht da ist (optionaler Upgrade-Download ~1 GB).
            braucht = (e["id"] in ("kokoro", "piper", "nova") and not bereit) or \
                      (e["id"] == "lokal" and not lokal_status["chatterbox"]["bereit"])
            eintrag = {"id": e["id"], "name": e["name"], "info": e["info"],
                       "kostenlos": bool(e.get("kostenlos")), "preis": e.get("preis", ""),
                       "hat_schluessel": hat, "bereit": bereit, "braucht_download": braucht}
            if e["id"] == "lokal":
                eintrag["lokal_status"] = lokal_status
            if e["id"] == "nova":
                eintrag["nova_status"] = nova_status
            optionen.append(eintrag)
        aktiv = self.config.voice.stimme or "frei"
        aktiv_opt = next((o for o in optionen if o["id"] == aktiv), None)
        if aktiv == "lokal":
            echte = nova_status["bereit"] or lokal_status.get("beste") != "frei"
        else:
            echte = aktiv != "frei" and bool(aktiv_opt and aktiv_opt["bereit"])
        return {
            "aktiv": aktiv,
            "name": self.config.voice.stimme_name or "",
            # Sprachmodus: liest Python mit der gewaehlten Stimme vor (statt der Browser-Stimme)?
            "jarvis_server": bool(echte),
            "optionen": optionen,
            "openai_stimmen": voicemod.OPENAI_TTS_STIMMEN,
            "openai_standard": voicemod.OPENAI_TTS_STANDARD,
        }

    def _eleven_stimmen_liste(self) -> list:
        """Die Stimmen des ElevenLabs-Kontos holen: [{'id','name'}, \u2026] (leer ohne Schluessel)."""
        import json
        import urllib.request

        from .. import voice as voicemod

        key = self.config.elevenlabs_api_key
        if not key:
            return []
        try:
            req = urllib.request.Request(voicemod.ELEVEN_VOICES_URL, headers={"xi-api-key": key})
            with urllib.request.urlopen(req, timeout=15) as resp:
                voices = json.loads(resp.read().decode("utf-8")).get("voices") or []
            return [{"id": v.get("voice_id", ""), "name": v.get("name", "")} for v in voices if v.get("voice_id")]
        except Exception as exc:  # noqa: BLE001
            logger.warning("ElevenLabs-Stimmen nicht abrufbar: %s", exc)
            return []

    def stimme_api(self, body: dict) -> dict:
        aktion = str(body.get("action", "waehlen"))
        self.__dict__.pop("_stimme_cache", None)     # Schluessel/Downloads/Auswahl aendern sich gleich
        if aktion == "schluessel":
            prov = str(body.get("provider") or "elevenlabs").strip().lower()
            if prov == "fishaudio":
                self.set_fishaudio_key(str(body.get("key", "")))
            else:
                self.set_elevenlabs_key(str(body.get("key", "")))
            return {"ok": True, "state": self.state()}
        if aktion == "laden":  # ElevenLabs-Stimmen des Kontos
            return {"ok": True, "stimmen": self._eleven_stimmen_liste()}
        if aktion == "lokal_installieren":   # Beste lokale Stimme (Chatterbox) einmalig holen (~1 GB)
            from .. import stimme_lokal
            if getattr(self, "_lokal_install_laeuft", False):
                return {"ok": True, "gestartet": True, "schon_am_laufen": True}
            self._lokal_install_laeuft = True
            self._notice("Richte die beste lokale Stimme ein (Chatterbox, Paket + Modell ~1 GB, einmalig) - "
                         "das kann ein paar Minuten dauern. Bis dahin nutze ich die Piper- bzw. freie Stimme.", "info")

            def _einrichten():
                try:
                    ok, msg = stimme_lokal.installiere()
                    self._notice(msg, "info" if ok else "warn")
                    if ok:
                        self._state_changed()
                except Exception as exc:  # noqa: BLE001
                    logger.warning("Lokale Stimme einrichten ging nicht: %s", exc)
                    self._notice(f"Die lokale Stimme liess sich nicht einrichten: {exc}", "warn")
                finally:
                    self._lokal_install_laeuft = False

            threading.Thread(target=_einrichten, name="stimme-lokal-install", daemon=True).start()
            return {"ok": True, "gestartet": True}
        if aktion == "nova_laden":   # Novas eigene Stimme einmalig laden (~140 MB) - mit Fortschritt
            from .. import nova_stimme
            name = nova_stimme.stimm_name(str(body.get("name") or self.config.voice.stimme_name or ""))
            if nova_stimme.bereit(name):
                return {"ok": True, "bereit": True}
            self._stimme_nova([name])
            return {"ok": True, "gestartet": True, "mb": nova_stimme.download_mb(name)}
        if aktion == "test":
            from ..voice import VoiceOutput

            text = str(body.get("text") or "Hallo, so klinge ich mit dieser Stimme.")

            def _reden():
                try:
                    VoiceOutput(True, self.config.voice, self.config.stimme_keys).speak(text)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("Stimm-Test ging nicht: %s", exc)

            threading.Thread(target=_reden, name="stimme-test", daemon=True).start()
            return {"ok": True}
        try:
            result = self.set_stimme(str(body.get("stimme", "")), str(body.get("name", "")))
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        if result.get("fehlt_modell") and result["stimme"] == "nova":
            self._stimme_nova([])    # gleich im Hintergrund laden (Groesse + Fortschritt im Fenster)
        elif result.get("fehlt_modell"):
            st = result["stimme"]
            groesse = "~330 MB" if st == "kokoro" else "~60 MB"
            self._notice(f"Diese Stimme ist noch nicht eingerichtet (einmaliger Download {groesse}). Hol sie mit "
                         f"`/stimme {st} installieren` - bis dahin nehme ich die freie Computerstimme.", "warn")
        self._state_changed()
        return {"ok": True, "state": self.state(), "fehlt_schluessel": result["fehlt_schluessel"],
                "fehlt_modell": result.get("fehlt_modell", False)}

    # -- Einstellungen-Panel ------------------------------------------------------
    def einstellungen_lesen(self) -> dict:
        from .. import einstellungen
        return {"ok": True, "einstellungen": einstellungen.lesen(self.config), "sprache_stand": self._sprache_stand()}

    def _sprache_stand(self) -> dict:
        """Wie weit ist die gewaehlte Oberflaechen-Sprache uebersetzt? Fuer den Knopf "Jetzt uebersetzen"
        im Einstellungen-Panel (der Nova den Auftrag gibt; uebersetzt wird mit dem Werkzeug
        'oberflaeche_sprache')."""
        try:
            from .. import sprachen

            code = sprachen.aktuelle_sprache(self.config)
            return {**sprachen.fortschritt(code), "name": sprachen.name_de(code) or code,
                    "nativ": sprachen.name_nativ(code) or code}
        except Exception:  # noqa: BLE001 - ohne Stand zeigt das Panel einfach keinen Knopf
            return {}

    def einstellungen_setzen(self, body: dict) -> dict:
        from .. import einstellungen
        r = einstellungen.schreiben(self.config.project_root, self.config,
                                    str((body or {}).get("section") or ""),
                                    str((body or {}).get("key") or ""), (body or {}).get("wert"))
        if r.get("ok"):
            if str((body or {}).get("section") or "") in ("conversation", "memory"):
                try:
                    self.brain.prompt_auffrischen()   # Kraftstufe, Gedaechtnis an/aus & Co. ab der naechsten Antwort
                except Exception:  # noqa: BLE001
                    pass
            if str((body or {}).get("section") or "") == "bildschirm_gedaechtnis":
                self._bildschirm_gedaechtnis_starten()   # an/aus/Takt/Ausnahmen sofort wirksam
                try:
                    self.brain.prompt_auffrischen()
                except Exception:  # noqa: BLE001
                    pass
            self._state_changed()
        return r

    def aktivitaet_lesen(self, typen=None, seit=None, limit: int = 300) -> dict:
        """Aktivitaets-Reiter: den Taetigkeits-Verlauf gefiltert lesen (neueste zuerst)."""
        from .. import aktivitaet
        root = getattr(self.config, "project_root", None)
        eintraege = aktivitaet.lesen(root, typen=typen, seit=seit, limit=limit) if root else []
        return {"ok": True, "eintraege": eintraege, "typen": list(aktivitaet.TYPEN)}

    def aktivitaet_leeren(self) -> dict:
        """Aktivitaets-Reiter: den Verlauf leeren (nur auf ausdruecklichen Klick des Nutzers)."""
        from .. import aktivitaet
        root = getattr(self.config, "project_root", None)
        if root:
            aktivitaet.leeren(root)
        return {"ok": True}

    # -- Themen-Modi / Experten-Rollen (assistant/rollen.py) ---------------------
    def _rollen_frei(self) -> bool:
        """Darf in diesem Fenster ein Themen-Modus umgeschaltet werden? Die Rollen sind eine Premium-
        Funktion (premium_rollen). Ohne Premium zeigt der Reiter nur die Liste und einen Hinweis."""
        try:
            from .. import premium as PM

            root = self.config.project_root
            if not PM.stufe(root):
                sim = PM.lizenz(root).get("sim") or {}
                if not (sim.get("stufe") and float(sim.get("bis") or 0) > time.time()):
                    return False
            f = PM.features(root)
            return (f is None) or ("premium_rollen" in f)
        except Exception:  # noqa: BLE001
            return False

    def rollen_zustand(self) -> dict:
        """Themen-Modi-Reiter: alle Rollen aus dem Katalog + die gerade aktive. 'frei' sagt der Oberflaeche,
        ob das Umschalten freigeschaltet ist (Premium). Die Schluessel bleiben roh; nur Anzeigetexte
        bekommen echte Umlaute (schoen)."""
        from .. import rollen as R
        from ..anzeige import schoen

        root = self.config.project_root
        aktiv = R.aktive(root)
        from .. import modi as MODI

        rollen = [{"schluessel": k,
                   "name": schoen(e.get("name") or k),
                   "beschreibung": schoen(e.get("beschreibung") or ""),
                   "zusatzpunkte": [schoen(p) for p in (e.get("zusatzpunkte") or [])],
                   # tiefe = eigener Rechenkern + Speicher + Werkzeuge (assistant/modi/<schluessel>.py)
                   "tiefe": MODI.hat_tiefe(k)}
                  for k, e in R.KATALOG.items()]
        akt = R.KATALOG.get(aktiv) if aktiv else None
        # Der aktive Modus zeigt seinen ECHTEN Stand (Fristen, Budget, Tageslage) plus Fachdetails.
        stand = R.faehigkeiten(root, aktiv) if aktiv else {}
        roh_stand = stand.get("stand") or {} if stand else {}
        # Kurzstand kommt aus dem Rechenkern (ASCII) - fuer die Anzeige echte Umlaute.
        stand_fuer_app = ({"titel": schoen(roh_stand.get("titel") or ""),
                           "lage": schoen(roh_stand.get("lage") or ""),
                           "kennzahlen": [{"wert": schoen(str(k.get("wert") if k.get("wert") is not None else "")),
                                           "text": schoen(k.get("text") or "")}
                                          for k in (roh_stand.get("kennzahlen") or [])]}
                         if roh_stand else {})
        return {"ok": True, "frei": self._rollen_frei(),
                "aktiv": aktiv, "aktiv_name": (schoen(akt["name"]) if akt else ""),
                "aktiv_stand": stand_fuer_app,
                "aktiv_fach": ({"beruf": schoen(stand.get("beruf") or ""),
                                "rechenkern": [schoen(x) for x in stand.get("rechenkern") or []],
                                "werkzeuge": [schoen(x) for x in stand.get("werkzeuge") or []],
                                "ablauf": [schoen(x) for x in stand.get("ablauf") or []],
                                "ausgaben": [schoen(x) for x in stand.get("ausgaben") or []],
                                "grenzen": schoen(stand.get("grenzen") or "")} if stand else {}),
                "rollen": rollen}

    def rollen_setzen(self, schluessel: str) -> dict:
        """Einen Themen-Modus einschalten (bis man ihn wieder abschaltet)."""
        from .. import rollen as R

        if not self._rollen_frei():
            return {"ok": False, "error": "Themen-Modi sind eine Premium-Funktion - mit '/novaaiupdate "
                                          "<Schluessel>' freischalten."}
        try:
            R.setzen(self.config.project_root, str(schluessel or ""))
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        self._state_changed()
        return self.rollen_zustand()

    def rollen_aus(self) -> dict:
        """Den aktiven Themen-Modus wieder abschalten (zurueck zu Novas normaler Art)."""
        from .. import rollen as R

        R.aus(self.config.project_root)
        self._state_changed()
        return self.rollen_zustand()

