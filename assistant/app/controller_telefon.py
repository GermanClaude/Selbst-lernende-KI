"""Telefon mit eigener SIM (assistant/sim_telefon.py) im Controller: Stick im Hintergrund suchen, eingehende und
ausgehende Anrufe ueber Novas Gespraechs-Ablauf (_gespraech_text), Zustand fuer den Telefon-Reiter.

Eigene Datei, damit controller.py nur drei Zeilen dazubekommt (Mixin, Start, Werkzeug-Anbindung)."""
from __future__ import annotations

import os
import sys
import threading

from ..logging_setup import get_logger

logger = get_logger()

SUCHEN_ALLE_S = 60.0


class TelefonMixin:
    """Braucht vom Controller: config, tool_ctx, _notice, _event, _gespraech_text, _stop_watch."""

    # -- Start -----------------------------------------------------------------------------------
    def _telefon_starten(self) -> None:
        """Beim Start: ist ein SIM-Stick angesteckt, wird er eingerichtet; sonst alle 60 s nachsehen."""
        if self.__dict__.get("_telefon_faden") is not None:
            return
        t = getattr(self.config, "telefon", None)
        if t is None or not t.aktiv or sys.platform != "win32" or os.environ.get("NOVA_CLOUD") == "1":
            return
        from ..feedback import testlauf_ohne_netz

        if testlauf_ohne_netz():      # Tests: nie echte COM-Ports oeffnen
            return
        dienst = self._telefon_dienst_bauen()
        self._telefon = dienst
        stop = self._stop_watch

        def schleife() -> None:
            gemeldet = False
            while True:
                try:
                    if dienst.modem is None and dienst.suchen():
                        s = dienst.status()
                        if not gemeldet:
                            self._notice(f"\U0001F4DE SIM-Stick bereit: {s.get('netz') or 'Netz'}"
                                         f"{(' - Nummer ' + s['nummer']) if s.get('nummer') else ''}.", "info")
                            gemeldet = True
                        self._event({"type": "telefon"})
                except Exception:  # noqa: BLE001 - Suchen darf nie die App stoeren
                    logger.debug("Telefon-Suche", exc_info=True)
                if stop.wait(SUCHEN_ALLE_S):
                    break
            dienst.schliessen()

        self._telefon_faden = threading.Thread(target=schleife, name="telefon-suche", daemon=True)
        self._telefon_faden.start()

    def _telefon_dienst_bauen(self, **kw):
        from .. import sim_telefon as T

        return T.TelefonDienst(self.config.project_root, self._telefon_einstellungen, erkennen=self._telefon_erkennen,
                               stimme=self._telefon_stimme, bei_text=self._telefon_text,
                               melden=lambda text, art="info": self._notice(text, art), gehirn=self._telefon_gehirn,
                               **kw)

    def _telefon_einstellungen(self):
        from .. import sim_telefon as T

        t = self.config.telefon
        return T.TelefonEinstellungen(
            annehmen=t.annehmen, besitzer=T.besitzer_nummern(t.besitzer_nummern), ausland=bool(t.ausland_erlaubt),
            max_minuten=max(1, min(60, int(t.max_minuten or 10))), anrufbeantworter=bool(t.anrufbeantworter),
            name=self.config.ki.name or "Nova",
            besitzer_name=str((getattr(self.config, "about", {}) or {}).get("name") or "").strip(),
            fremde=str(getattr(t, "fremde", "anrufbeantworter") or "anrufbeantworter"))

    # -- Ohr und Stimme --------------------------------------------------------------------------
    def _telefon_erkennen(self, pcm8k: bytes) -> str:
        from .. import sim_telefon as T
        from .. import whisper_motor

        return whisper_motor.transkribieren(T.pcm_zu_float16k(pcm8k), self.config.voice, self.config.project_root,
                                            self.config.ki.name)

    def _telefon_gehirn(self, system: str, prompt: str) -> str:
        """Gehirn der Telefon-Sekretaerin - QUARANTAENE wie bei der Vertretung: eigener Provider mit LEERER
        Werkzeugliste, ohne Verlauf und ohne Novas Gedaechtnis. Ein fremder Anrufer kann nur Text ausloesen."""
        from ..providers import build_provider
        from ..tools.base import ToolContext, ToolRegistry

        prov = build_provider(self.config, system, ToolRegistry(), ToolContext(permissions=self.permissions),
                              client=getattr(self.brain.provider, "client", None))
        prov.wait_fn = None
        try:
            return prov.schnell_schreiben(system, prompt, max_tokens=260) or ""
        finally:
            u = getattr(prov, "usage", None)
            if u is not None:
                try:
                    self.brain.provider.usage.add(input_full=u.input_full_tokens, cache_hit=u.cache_hit_tokens,
                                                  output=u.output_tokens, usd=u.usd, bepreist=u.bepreist)
                except Exception:  # noqa: BLE001
                    pass

    def _telefon_stimme(self, text: str) -> bytes:
        """Text -> PCM 8 kHz: Novas eigene Stimme, sonst die Windows-Stimme (beides lokal, kein Dienst)."""
        from .. import nova_stimme
        from .. import sim_telefon as T

        v = self.config.voice
        name = nova_stimme.stimm_name(getattr(v, "stimme_name", "") or "")
        art = nova_stimme.motor_art(getattr(v, "stimme_motor", "") or "eigen")
        if nova_stimme.bereit(name, art):
            try:
                tempo = float(getattr(v, "stimme_tempo", 1.0) or 1.0)
            except (TypeError, ValueError):
                tempo = 1.0
            pcm, rate = nova_stimme.wav_lesen(nova_stimme.sprechen_wav(text, name, tempo, rate=T.RATE, art=art))
            return T.pcm_umrechnen(pcm, rate, T.RATE)
        return _windows_stimme(text, T.RATE)

    # -- Auftraege am Telefon --------------------------------------------------------------------
    def _telefon_text(self, g, text: str) -> None:
        """Wie ein Vonage-Gespraech (_gespraech_text). Eingehende Anrufe: nur lesende Werkzeuge - die Rufnummer
        laesst sich faelschen, also darf ein Anruf nie Dateien aendern, Programme starten o.ae."""
        if not getattr(g, "nur_lesen", False):
            self._gespraech_text(g, text)
            return
        from ..tools import READ_ONLY_TOOLS

        extra = self.tool_ctx.extra
        alt = extra.get("nur_diese_werkzeuge"), extra.get("nur_diese_werkzeuge_grund")
        extra["nur_diese_werkzeuge"] = set(READ_ONLY_TOOLS)
        extra["nur_diese_werkzeuge_grund"] = ("Am Telefon (eingehender Anruf) darf ich nur nachsehen, nichts "
                                              "veraendern - die Rufnummer laesst sich faelschen. Sag deinem Menschen, "
                                              "er soll es in der App oder per Telegram auftragen.")
        try:
            self._gespraech_text(g, text)
        finally:
            for k, v in zip(("nur_diese_werkzeuge", "nur_diese_werkzeuge_grund"), alt):
                if v is None:
                    extra.pop(k, None)
                else:
                    extra[k] = v

    def _sim_anrufen(self, anliegen: str, gespraech: bool = False) -> str:
        """Fuer das Werkzeug 'anrufen' (Weg "sim"): NUR die eigene Nummer deines Menschen (wie Bland/Vonage)."""
        from .. import anruf as anruf_mod
        from .. import sim_telefon as T

        dienst = self.__dict__.get("_telefon")
        if dienst is None or not dienst.bereit():
            return "Kein SIM-Stick bereit (/telefon zeigt den Stand)."
        e = self._telefon_einstellungen()
        ziel = sorted(e.besitzer)[0] if e.besitzer else ""
        if not ziel:
            return "Keine Nummer: trag deine eigene Nummer in den Telefon-Einstellungen ein (oder ANRUF_NUMMER)."
        root = self.config.project_root
        grenze = T.MAX_PRO_TAG
        if anruf_mod.heute_anzahl(root) >= grenze:
            return f"Heute schon {grenze} Anrufe - mehr nicht (Schutz vor Dauerschleifen)."
        r = dienst.anrufen(ziel, anliegen, gespraech=gespraech)
        if r.get("ok"):
            anruf_mod.heute_zaehlen(root)
        if r.get("gespraech") is not None:
            return (f"Ich telefoniere jetzt mit ihm ({anruf_mod.maskiere(ziel)}). Was er sagt, bekommst du gleich als "
                    "neue Nachricht. Beende diese Antwort mit einem kurzen Satz.")
        if r.get("antwort"):
            return f"{r['text']} Antwort am Telefon: \"{r['antwort']}\""
        return r.get("text", "Anruf beendet.")

    # -- Zustand / Aktionen fuer den Reiter ------------------------------------------------------
    def telefon_zustand(self) -> dict:
        from .. import sekretaerin as SK
        from .. import sim_telefon as T

        dienst = self.__dict__.get("_telefon")
        t = self.config.telefon
        stand = dienst.status() if dienst is not None else {"gefunden": False,
                                                              "fehler": "Telefon ist aus." if not t.aktiv else
                                                              "Suche nach dem SIM-Stick l\u00e4uft noch nicht."}
        liste = []
        for a in reversed(T.anrufliste(self.config.project_root, 30)):
            liste.append({"zeit": a.get("zeit"), "richtung": a.get("richtung"), "nummer": a.get("nummer", ""),
                          "rolle": a.get("rolle", ""), "ergebnis": a.get("ergebnis", ""), "dauer": a.get("dauer", 0),
                          "art": a.get("art", ""),
                          "verlauf": [list(x) for x in (a.get("verlauf") or [])][:40]})
        return {"ok": True, "stand": stand, "anrufe": liste,
                "einstellungen": {"aktiv": t.aktiv, "annehmen": t.annehmen, "besitzer_nummern": t.besitzer_nummern,
                                  "ausland_erlaubt": t.ausland_erlaubt, "max_minuten": t.max_minuten,
                                  "anrufbeantworter": t.anrufbeantworter, "fremde": getattr(t, "fremde", "")},
                "notizen": SK.notizen(self.config.project_root, nur_offen=True, anzahl=20),
                "pin_gesetzt": bool(T.pin_aus_env())}

    def telefon_aktion(self, body: dict) -> dict:
        aktion = str((body or {}).get("aktion") or "")
        dienst = self.__dict__.get("_telefon")
        if aktion == "suchen":
            if dienst is None:
                self._telefon_starten()
                dienst = self.__dict__.get("_telefon")
            if dienst is not None:
                threading.Thread(target=dienst.suchen, name="telefon-suchen", daemon=True).start()
            return {"ok": True, "text": "Ich suche den SIM-Stick \u2026", "zustand": self.telefon_zustand()}
        if aktion == "auflegen":
            if dienst is not None:
                dienst.auflegen()
            return {"ok": True, "text": "Aufgelegt.", "zustand": self.telefon_zustand()}
        if aktion == "testanruf":
            text = self._sim_anrufen("Das ist ein Testanruf von deinem eigenen Nova-Telefon. Sag etwas, ich "
                                     "wiederhole es.", gespraech=False)
            return {"ok": True, "text": text, "zustand": self.telefon_zustand()}
        if aktion in ("notiz_erledigt", "notiz_loeschen"):      # direkte Klicks des Menschen
            from .. import sekretaerin as SK

            nid = (body or {}).get("id")
            ok = (SK.erledigen if aktion == "notiz_erledigt" else SK.loeschen)(self.config.project_root, nid)
            return {"ok": ok, "zustand": self.telefon_zustand()}
        return {"ok": False, "error": "Unbekannte Aktion."}

    def _telefon_befehl(self, args: list) -> None:
        """/telefon: Stand des SIM-Sticks; /telefon test ruft dich an; /telefon auflegen."""
        unter = (args[0].lower() if args else "")
        if unter in ("test", "testanruf"):
            print(self.telefon_aktion({"aktion": "testanruf"}).get("text", ""))
            return
        if unter == "auflegen":
            print(self.telefon_aktion({"aktion": "auflegen"}).get("text", ""))
            return
        if unter == "suchen":
            print(self.telefon_aktion({"aktion": "suchen"}).get("text", ""))
            return
        if unter in ("notizen", "notiz"):
            from .. import sekretaerin as SK

            n = SK.notizen(self.config.project_root, nur_offen=True, anzahl=10)
            print("\n".join(SK.notiz_text(x) for x in n) if n else "Keine offenen Anrufnotizen.")
            return
        s = self.telefon_zustand()["stand"]
        if not s.get("gefunden") or s.get("fehler"):
            print("Nova-Telefon: " + (s.get("fehler") or "noch kein SIM-Stick gefunden.") +
                  " Steck einen USB-LTE-Stick mit Sprachfunktion an (z.B. SIM7600 oder Quectel EC25) - Nova findet "
                  "ihn von selbst. PIN der SIM: TELEFON_SIM_PIN in die .env.")
            return
        print(f"Nova-Telefon bereit: {s.get('modell') or s.get('art')}, Netz {s.get('netz') or '?'}, Signal "
              f"{s.get('signal', 0)}/4{(', Nummer ' + s['nummer']) if s.get('nummer') else ''}. "
              "/telefon test ruft dich an.")


def _windows_stimme(text: str, rate: int) -> bytes:
    """Windows-eigene Sprachausgabe (System.Speech) als PCM - nur wenn Novas eigene Stimme nicht bereit ist."""
    import subprocess
    import tempfile
    from pathlib import Path

    from .. import nova_stimme
    from .. import sim_telefon as T

    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / "s.wav"
        txt = Path(d) / "t.txt"
        txt.write_text(text, encoding="utf-8")
        skript = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                  f"$f = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo({rate}, 16, 1); "
                  "$s.SetOutputToWaveFile($env:NOVA_WAV, $f); $s.Speak([IO.File]::ReadAllText($env:NOVA_TXT)); "
                  "$s.Dispose()")
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", skript], timeout=60,
                       capture_output=True, env={**os.environ, "NOVA_WAV": str(wav), "NOVA_TXT": str(txt)},
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        pcm, von = nova_stimme.wav_lesen(wav.read_bytes())
        return T.pcm_umrechnen(pcm, von, rate)

