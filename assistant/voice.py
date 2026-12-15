"""Optionale Sprachein- und -ausgabe.

Beides ist bewusst optional und faellt sauber zurueck, wenn die Pakete fehlen -
die KI laeuft dann einfach per Tastatur weiter.

  Spracheingabe:  SpeechRecognition (+ Mikrofon)  -> Text
  Sprachausgabe:  pyttsx3 (offline)               -> Stimme
"""
from __future__ import annotations

import sys
import threading
from pathlib import Path

from .logging_setup import get_logger

logger = get_logger()

# pyttsx3/SAPI ist eine GETEILTE Engine (ein Singleton je Treiber): sprechen zwei Stimmen gleichzeitig
# (z.B. die laufende Antwort und ein "Anhoeren"-Test), gibt es "run loop already started". Darum spricht
# immer nur EINE zur Zeit - dieses Schloss serialisiert alle pyttsx3-Laeufe.
_PYTTSX_LOCK = threading.Lock()


class VoiceOutput:
    """Spricht Text vor - mit der gewaehlten Stimme (kostenlos oder realistisch).

    Baut je nach Einstellung die passende Stimme (build_speaker): die kostenlose
    Computerstimme (pyttsx3) oder eine realistische Cloud-Stimme (OpenAI/ElevenLabs).
    Ohne 'settings' bleibt es die kostenlose Stimme (Rueckwaertskompatibilitaet)."""

    def __init__(self, enabled: bool = False, settings=None, keys: dict | None = None):
        self.enabled = enabled
        self.grund = ""           # falls die Ausgabe aus bleibt: warum (fuer eine klare Meldung)
        self._speaker = None
        if enabled:
            try:
                self._speaker = build_speaker(settings or _FreieStimme(), keys)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Sprachausgabe nicht verfuegbar: %s", exc)
                self.grund = str(exc)
            # Die freie Computerstimme meldet 'available' erst zuverlaessig, nachdem ihr
            # Hintergrund-Thread pyttsx3 gestartet hat - kurz darauf warten, sonst gilt sie
            # faelschlich als bereit und der Nutzer hoert stumm nichts (ohne Hinweis).
            warte = getattr(self._speaker, "warte_bereit", None)
            if callable(warte):
                try:
                    warte(2.5)
                except Exception:  # noqa: BLE001
                    pass
            if not self._speaker or not getattr(self._speaker, "available", False):
                self.enabled = False
                if not self.grund:
                    self.grund = getattr(self._speaker, "fehler", "") or "keine Sprachstimme gefunden"

    def stop(self) -> None:
        try:
            if self._speaker:
                self._speaker.stop()
        except Exception:  # noqa: BLE001
            pass

    def speak(self, text: str) -> None:
        if not self.enabled or not self._speaker or not text.strip():
            return
        try:
            self._speaker.speak(text)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Sprachausgabe-Fehler: %s", exc)


class _FreieStimme:
    """Mini-Einstellung, wenn VoiceOutput ohne config gebaut wird: immer die freie Stimme."""
    stimme = "frei"
    sprache = "de"


class VoiceInput:
    """Nimmt gesprochene Sprache auf und wandelt sie in Text (via SpeechRecognition)."""

    def __init__(self, enabled: bool = False):
        self.enabled = enabled
        self._recognizer = None
        self._mic = None
        if enabled:
            try:
                import speech_recognition as sr

                self._recognizer = sr.Recognizer()
                self._mic = sr.Microphone()
            except Exception as exc:  # noqa: BLE001
                logger.warning("Spracheingabe nicht verfuegbar: %s", exc)
                self.enabled = False

    def available(self) -> bool:
        return self.enabled and self._recognizer is not None and self._mic is not None

    def listen(self, language: str = "de-DE") -> str | None:
        """Hoert einmal zu und gibt den erkannten Text zurueck (oder None)."""
        if not self.available():
            return None
        import speech_recognition as sr

        try:
            with self._mic as source:
                self._recognizer.adjust_for_ambient_noise(source, duration=0.4)
                audio = self._recognizer.listen(source, timeout=8, phrase_time_limit=20)
            return self._recognizer.recognize_google(audio, language=language)
        except sr.WaitTimeoutError:
            return None
        except sr.UnknownValueError:
            return None
        except Exception as exc:  # noqa: BLE001
            logger.warning("Spracherkennung-Fehler: %s", exc)
            return None


# ---------------------------------------------------------------------------
#  Freie Aufnahme fuer die Sprechtaste (F2): Start/Stopp per Taste, beliebig lang.
# ---------------------------------------------------------------------------
VOICE_PACKAGES = ["sounddevice", "SpeechRecognition"]
_SAMPLE_RATE = 16_000


def pcm_als_float(pcm: bytes):
    """16-Bit-Aufnahme (Mono, 16 kHz) -> float32-Array (-1..1) fuer faster-whisper. So bekommt Whisper die
    Aufnahme direkt und braucht kein PyAV zum Einlesen einer Datei - neuere PyAV-Versionen kennen das von
    faster-whisper genutzte 'metadata_errors' nicht mehr ("open() got an unexpected keyword argument")."""
    import numpy as np

    return np.frombuffer(pcm[: len(pcm) - len(pcm) % 2], dtype=np.int16).astype(np.float32) / 32768.0
_CHUNK_SECONDS = 30  # Google nimmt nur kurze Stuecke - laengere Aufnahmen werden geteilt


class VoiceError(Exception):
    """Aufnahme oder Erkennung ging schief - mit verstaendlicher Meldung."""


def _importable(name: str) -> bool:
    import importlib.util

    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


class VoiceCapture:
    """Nimmt vom Mikrofon auf, bis stop() kommt, und wandelt das Gesagte in Text."""

    def __init__(self, settings, root=None):
        self.settings = settings
        self._root = root     # Projektordner fuer die gelernten Sprach-Korrekturen (optional)
        self._stream = None
        self._frames: list[bytes] = []
        self._whisper = None
        self._umstellen_geprueft = False
        self.on_level = None   # z.B. die App: Sphaere reagiert auf deine Stimme (0..1, ~10x pro Sekunde)
        self._level_at = 0.0

    # -- Verfuegbarkeit -----------------------------------------------------
    def backend(self) -> str | None:
        wanted = (self.settings.erkennung or "auto").strip().lower()
        has_whisper = _importable("faster_whisper")
        has_google = _importable("speech_recognition")
        if wanted == "whisper":
            return "whisper" if has_whisper else None
        if wanted == "google":
            return "google" if has_google else None
        # "auto": Whisper, wenn es auf der Grafikkarte laeuft UND das Modell schon da ist (dann ist es
        # schnell, offline und mindestens so genau wie Google). Sonst Google zuerst - schnell, ohne
        # Modell-Download, so wie es immer lief (seit 0.27.1 steckt faster-whisper fuer den Mitschnitt in
        # der .exe - es soll die Spracheingabe nicht stillschweigend auf einen grossen Download umstellen).
        if has_whisper and self._whisper_lohnt():
            return "whisper"
        return "google" if has_google else ("whisper" if has_whisper else None)

    def _irgendeine_erkennung(self) -> bool:
        """Wie 'backend() is not None', aber ohne GPU-/Modell-Pruefung (problem() laeuft bei jedem state())."""
        wanted = (self.settings.erkennung or "auto").strip().lower()
        if wanted == "whisper":
            return _importable("faster_whisper")
        if wanted == "google":
            return _importable("speech_recognition")
        return _importable("faster_whisper") or _importable("speech_recognition")

    def _whisper_lohnt(self) -> bool:
        """Im Modus "auto": GPU bereit und gewaehltes Modell schon heruntergeladen?"""
        try:
            from . import whisper_motor

            # erst die billige Datei-Pruefung: ohne Modell muss ctranslate2 (~0,1 s) gar nicht geladen werden
            return (whisper_motor.modell_heruntergeladen(whisper_motor.modell_name(self.settings))
                    and whisper_motor.gpu_bereit(self.settings))
        except Exception:  # noqa: BLE001 - im Zweifel wie bisher Google
            return False

    def problem(self) -> str | None:
        """None, wenn alles bereit ist - sonst eine Erklaerung fuer den Menschen."""
        missing = []
        if not _importable("sounddevice"):
            missing.append("sounddevice")
        if not self._irgendeine_erkennung():
            wanted = (self.settings.erkennung or "auto").strip().lower()
            missing.append("faster-whisper" if wanted == "whisper" else "SpeechRecognition")
        if not missing:
            return None
        import sys

        if getattr(sys, "frozen", False):
            return "Die Spracheingabe ist in dieser KI.exe nicht enthalten (fehlt: " + ", ".join(missing) + ")."
        return (
            "Die Spracheingabe ist noch nicht eingerichtet (fehlt: " + ", ".join(missing) + "). "
            "Tippe /sprache einrichten - das installiert alles Noetige."
        )

    def packages(self) -> list[str]:
        """Was /sprache einrichten installiert - passend zur eingestellten Erkennung."""
        wanted = (self.settings.erkennung or "auto").strip().lower()
        return ["sounddevice", "faster-whisper" if wanted == "whisper" else "SpeechRecognition"]

    def warm_up(self) -> None:
        """Laedt die Mikrofon-Bibliothek vorab (sonst dauert der erste F2-Druck)."""
        try:
            if _importable("sounddevice"):
                import sounddevice  # noqa: F401
        except Exception as exc:  # noqa: BLE001
            logger.info("Mikrofon-Vorbereitung: %s", exc)

    # -- Aufnahme -----------------------------------------------------------
    def start(self) -> None:
        try:
            import sounddevice as sd

            self._frames = []
            self._stream = sd.RawInputStream(
                samplerate=_SAMPLE_RATE, channels=1, dtype="int16", callback=self._on_audio
            )
            self._stream.start()
        except Exception as exc:  # noqa: BLE001 - kein Mikrofon, Treiber, ...
            self._stream = None
            raise VoiceError(f"Mikrofon konnte nicht gestartet werden: {exc}") from exc
        self._im_hintergrund_vorladen()

    def _im_hintergrund_vorladen(self) -> None:
        """Waehrend du sprichst, laedt Whisper schon (GPU: 1-3 s) - sonst wartete die erste Erkennung nach dem
        Start darauf. Alles im Hintergrund: die Aufnahme laeuft schon, nichts hier darf sie aufhalten."""
        import threading

        def arbeit():
            try:
                self.vorladen()
            except Exception:  # noqa: BLE001
                logger.debug("Whisper-Vorladen bei Aufnahme-Start ging nicht", exc_info=True)

        threading.Thread(target=arbeit, name="whisper-aufnahme-vorladen", daemon=True).start()

    def _on_audio(self, indata, frames, time_info, status) -> None:  # noqa: ARG002
        data = bytes(indata)
        self._frames.append(data)
        if self.on_level is not None:
            import time

            now = time.monotonic()
            if now - self._level_at >= 0.1:
                self._level_at = now
                try:
                    self.on_level(round(min(1.0, _rms(data) / 3000.0), 3))
                except Exception:  # noqa: BLE001 - Anzeige darf die Aufnahme nie stoeren
                    pass

    def seconds(self) -> float:
        return sum(len(f) for f in self._frames) / (2 * _SAMPLE_RATE)

    def _close(self) -> bytes:
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:  # noqa: BLE001
                pass
            self._stream = None
        audio, self._frames = b"".join(self._frames), []
        return audio

    def cancel(self) -> None:
        self._close()

    def stop(self) -> str:
        """Beendet die Aufnahme und gibt den erkannten Text zurueck ("" = nichts)."""
        audio = self._close()
        if len(audio) < 2 * _SAMPLE_RATE // 3:  # unter ~0,3 s: versehentlich gedrueckt
            return ""
        return self.transcribe(audio)

    # -- Erkennung ----------------------------------------------------------
    def transcribe(self, pcm: bytes) -> str:
        backend = self.backend()
        if backend == "whisper":
            text = self._transcribe_whisper(pcm)
        elif backend == "google":
            text = self._transcribe_google(pcm)
        else:
            raise VoiceError(self.problem() or "Keine Spracherkennung verfuegbar.")
        return self._korrigieren(text)

    def _korrigieren(self, text: str) -> str:
        """Gelernte Sprach-Korrekturen anwenden (falls ein Projektordner bekannt ist)."""
        root = getattr(self, "_root", None)
        if not root or not text:
            return text
        try:
            from . import sprachkorrektur
            return sprachkorrektur.anwenden(root, text)
        except Exception:  # noqa: BLE001 - Korrektur darf die Erkennung nie stoppen
            return text

    def _transcribe_whisper(self, pcm: bytes) -> str:
        """Whisper ueber den geteilten Motor (GPU wenn moeglich, sonst CPU; ein Modell fuer F2, Live und
        Mitschnitt). Beim allerersten Mal wird das Modell heruntergeladen."""
        from . import whisper_motor

        root = getattr(self, "_root", None)
        ki_name = getattr(self, "ki_name", "") or "Nova"
        if self._whisper is not None:   # fest vorgegebenes Modell (Tests / Sonderfaelle)
            kw = whisper_motor._transcribe_kwargs(self.settings, whisper_motor.initial_prompt(root),
                                                  whisper_motor.hotwords(root, ki_name))
            return whisper_motor._einmal(self._whisper, pcm_als_float(pcm), kw)
        return whisper_motor.transkribieren(pcm_als_float(pcm), self.settings, root=root, ki_name=ki_name)

    def transcribe_genau(self, pcm: bytes) -> str:
        """Fuer den Live-Modus: den genauen Endtext lieber von Whisper (wenn da), sonst wie transcribe()."""
        if _importable("faster_whisper"):
            return self._korrigieren(self._transcribe_whisper(pcm))
        return self.transcribe(pcm)

    def whisper_schnell(self) -> bool:
        """Liefert Whisper den Endtext so schnell, dass der Live-Modus darauf warten kann? (GPU + Modell
        schon im Speicher.) Laedt nichts - die Frage muss sofort beantwortet sein."""
        if not _importable("faster_whisper") or (self.settings.erkennung or "").strip().lower() == "google":
            return False
        try:
            from . import whisper_motor

            return whisper_motor.modell_geladen(self.settings) and whisper_motor.zustand()["geraet"] == "cuda"
        except Exception:  # noqa: BLE001
            return False

    def vorladen(self):
        """Whisper-Modell im Hintergrund laden (z.B. beim Start des Sprachmodus), wenn es genutzt wird."""
        if not _importable("faster_whisper"):
            return None
        self._standard_umstellen()
        wanted = (self.settings.erkennung or "auto").strip().lower()
        if wanted == "google":
            return None
        if wanted == "auto" and not self._whisper_lohnt():
            return None
        from . import whisper_motor

        return whisper_motor.vorladen(self.settings)

    def _standard_umstellen(self) -> None:
        """Einmal je Lauf: altes Vorlagen-'small' -> 'auto' (whisper_motor.standard_umstellen). Nie in Tests."""
        if self._umstellen_geprueft or not self._root:
            return
        self._umstellen_geprueft = True
        try:
            from .feedback import testlauf_ohne_netz

            if testlauf_ohne_netz():
                return
            from . import whisper_motor

            whisper_motor.standard_umstellen(self._root, self.settings)
        except Exception:  # noqa: BLE001 - die Umstellung darf die Spracheingabe nie stoeren
            logger.debug("Whisper-Standard nicht umgestellt", exc_info=True)

    def _transcribe_google(self, pcm: bytes) -> str:
        import speech_recognition as sr

        recognizer = sr.Recognizer()
        recognizer.operation_timeout = 20  # sonst haengt es ohne Internet endlos
        lang = self.settings.sprache or "de"
        language = f"{lang}-{lang.upper()}" if len(lang) == 2 else lang
        texts: list[str] = []
        failed = 0
        last_error: Exception | None = None
        for chunk in split_audio(pcm):
            audio = sr.AudioData(chunk, _SAMPLE_RATE, 2)
            for attempt in (1, 2):  # ein kurzer Aussetzer soll nicht alles kosten
                try:
                    texts.append(recognizer.recognize_google(audio, language=language))
                    break
                except sr.UnknownValueError:
                    break  # in diesem Stueck nichts verstanden
                except (sr.RequestError, OSError) as exc:
                    if "FLAC" in str(exc):
                        raise VoiceError(
                            "Fuer die Google-Erkennung fehlt auf diesem Computer das Programm 'flac' "
                            "(z.B. Windows auf ARM). Alternative: [voice] erkennung = \"whisper\"."
                        ) from exc
                    last_error = exc
                    if attempt == 2:
                        failed += 1
                        texts.append("[…]")
        text = " ".join(t.strip() for t in texts if t).strip()
        if failed and not text.replace("[…]", "").strip():
            raise VoiceError(f"Google-Spracherkennung nicht erreichbar (Internet?): {last_error}")
        if failed:
            logger.warning("%d Teil(e) der Aufnahme nicht erkannt: %s", failed, last_error)
        return text


def audio_zu_pcm16(daten: bytes, timeout: float = 300.0) -> bytes:
    """Beliebige Audiodatei (z.B. Telegram-Sprachnachricht OGG/Opus, MP3, M4A) -> PCM16 mono 16 kHz,
    wie es die Spracherkennung braucht. Erst PyAV (steckt mit faster-whisper in der .exe), sonst ffmpeg.
    Wirft VoiceError, wenn kein Decoder da ist oder die Datei nicht lesbar ist."""
    import io

    if not daten:
        raise VoiceError("Die Audiodatei ist leer.")
    if _importable("av") and _importable("numpy"):
        try:
            import av  # type: ignore

            ausgabe = bytearray()
            with av.open(io.BytesIO(daten)) as behaelter:
                stroeme = [s for s in behaelter.streams if s.type == "audio"]
                if not stroeme:
                    raise VoiceError("In der Datei ist keine Tonspur.")
                umrechner = av.AudioResampler(format="s16", layout="mono", rate=_SAMPLE_RATE)
                for rahmen in behaelter.decode(stroeme[0]):
                    for teil in umrechner.resample(rahmen):
                        ausgabe += teil.to_ndarray().tobytes()
                for teil in umrechner.resample(None):
                    ausgabe += teil.to_ndarray().tobytes()
            return bytes(ausgabe)
        except VoiceError:
            raise
        except Exception as exc:  # noqa: BLE001 - dann ffmpeg versuchen
            logger.info("Audio per PyAV nicht lesbar (%s) - versuche ffmpeg", type(exc).__name__)
    from .medien import finde_ffmpeg

    ffmpeg = finde_ffmpeg()
    if not ffmpeg:
        raise VoiceError("Zum Anhoeren fehlt ein Audio-Decoder (ffmpeg/PyAV) auf diesem Computer.")
    import subprocess

    try:
        proc = subprocess.run([ffmpeg, "-v", "error", "-i", "pipe:0", "-f", "s16le", "-ac", "1",
                               "-ar", str(_SAMPLE_RATE), "pipe:1"], input=daten, capture_output=True,
                              timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise VoiceError(f"Die Audiodatei liess sich nicht umwandeln ({type(exc).__name__}).") from exc
    if proc.returncode != 0 or not proc.stdout:
        raise VoiceError("Die Audiodatei liess sich nicht lesen (kaputt oder unbekanntes Format).")
    return proc.stdout


def datei_transkribieren(daten: bytes, settings, root=None) -> str:
    """Audiodatei -> Text mit der eingestellten Erkennung (Google oder Whisper) - ohne Mikrofon."""
    capture = VoiceCapture(settings, root=root)
    if capture.backend() is None:
        raise VoiceError("Keine Spracherkennung verfuegbar (SpeechRecognition oder faster-whisper fehlt).")
    pcm = audio_zu_pcm16(daten)
    if len(pcm) < 2 * _SAMPLE_RATE // 3:
        return ""
    return capture.transcribe(pcm)


def split_audio(pcm: bytes, max_seconds: int = _CHUNK_SECONDS) -> list[bytes]:
    """Teilt lange Aufnahmen in Stuecke - moeglichst an leisen Stellen (Sprechpausen)."""
    from array import array

    bytes_per_second = 2 * _SAMPLE_RATE
    max_len = max_seconds * bytes_per_second
    if len(pcm) <= max_len:
        return [pcm]
    window = bytes_per_second // 10  # 100-ms-Fenster
    chunks, start = [], 0
    while len(pcm) - start > max_len:
        # In den letzten 5 Sekunden des Stuecks die leiseste Stelle suchen.
        search_from = start + max_len - 5 * bytes_per_second
        best_pos, best_energy = start + max_len, None
        for pos in range(search_from, start + max_len - window + 1, window):
            samples = array("h", pcm[pos : pos + window])
            energy = sum(abs(s) for s in samples)
            if best_energy is None or energy < best_energy:
                best_pos, best_energy = pos + window // 2, energy
        best_pos -= best_pos % 2  # nie mitten in einem 16-bit-Wert teilen
        chunks.append(pcm[start:best_pos])
        start = best_pos
    chunks.append(pcm[start:])
    return chunks


def install_voice_packages(run=None, packages: list[str] | None = None) -> tuple[bool, str]:
    """Installiert Pakete fuer Sprache (pip, in die laufende Umgebung)."""
    import subprocess
    import sys

    if getattr(sys, "frozen", False):
        return False, "In der KI.exe koennen keine Pakete nachinstalliert werden."
    run = run or subprocess.run
    result = run(
        [sys.executable, "-m", "pip", "install", *(packages or VOICE_PACKAGES)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        tail = "\n".join(((result.stdout or "") + (result.stderr or "")).splitlines()[-6:])
        return False, "Installation fehlgeschlagen:\n" + tail
    import importlib
    import site

    importlib.invalidate_caches()
    # .pth-Dateien neuer Pakete (z.B. pywin32 fuer pyttsx3) wirken sonst erst nach
    # einem Neustart.
    for path in list(sys.path):
        if path.rstrip("/\\").endswith("site-packages"):
            site.addsitedir(path)
    return True, "Installiert."


# ---------------------------------------------------------------------------
#  Jarvis-Modus: freihaendig zuhoeren (Sprechpausen-Erkennung) und vorlesen
# ---------------------------------------------------------------------------
_BLOCK = 1600  # 100 ms bei 16 kHz


def _rms(block: bytes) -> float:
    from array import array

    samples = array("h", block)
    if not samples:
        return 0.0
    return (sum(s * s for s in samples) / len(samples)) ** 0.5


def listen_utterance(on_level=None, stop_event=None, max_seconds: float = 40.0, silence: float = 1.0,
                     start_timeout: float | None = None, sd_module=None) -> bytes | None:
    """Wartet, bis jemand spricht, und nimmt auf, bis eine Sprechpause kommt.

    Gibt die Aufnahme (16 kHz, 16 bit, mono) zurueck, b"" wenn in start_timeout
    niemand gesprochen hat, oder None, wenn stop_event gesetzt wurde. on_level(0..1)
    bekommt etwa 10-mal pro Sekunde die Lautstaerke (fuer die Anzeige).
    """
    import queue as queue_mod
    import time
    from collections import deque
    from statistics import median

    sd = sd_module
    if sd is None:
        import sounddevice as sd  # type: ignore

    blocks: queue_mod.Queue = queue_mod.Queue()

    def callback(indata, frames, time_info, status):  # noqa: ARG001
        blocks.put(bytes(indata))

    noise: list[float] = []
    pre: deque = deque(maxlen=4)  # 400 ms vor dem ersten Laut mitnehmen
    voiced: list[bytes] = []
    speaking, loud, quiet = False, 0, 0
    began = last_block = time.monotonic()
    with sd.RawInputStream(samplerate=_SAMPLE_RATE, channels=1, dtype="int16", blocksize=_BLOCK,
                           callback=callback):
        while True:
            if stop_event is not None and stop_event.is_set():
                return None
            try:
                block = blocks.get(timeout=0.5)
                last_block = time.monotonic()
            except queue_mod.Empty:
                # Kein Ton mehr vom Mikrofon (z.B. Headset abgezogen) oder niemand spricht.
                if speaking and time.monotonic() - last_block > 3:
                    return b"".join(voiced)
                if not speaking and start_timeout and time.monotonic() - began > start_timeout:
                    return b""
                if time.monotonic() - last_block > 10:
                    raise VoiceError("Vom Mikrofon kommt nichts an - ist es angeschlossen und erlaubt?")
                continue
            level = _rms(block)
            if len(noise) < 5 and not speaking:  # erste halbe Sekunde: Grundrauschen messen
                noise.append(level)
                pre.append(block)
                continue
            threshold = max(median(noise) * 2.5, 350.0)
            if on_level:
                on_level(min(1.0, level / (threshold * 4)))
            if not speaking:
                pre.append(block)
                loud = loud + 1 if level > threshold else 0
                if loud >= 2:
                    speaking, voiced, quiet = True, list(pre), 0
                    continue
                if level <= threshold:
                    noise = (noise + [level])[-30:]  # Raum wird leiser/lauter: nachfuehren
                if start_timeout and time.monotonic() - began > start_timeout:
                    return b""
            else:
                voiced.append(block)
                quiet = quiet + 1 if level < threshold * 0.8 else 0
                if quiet * 0.1 >= silence or len(voiced) * 0.1 >= max_seconds:
                    return b"".join(voiced)


def speech_text(markdown: str) -> str:
    """Macht aus einer Markdown-Antwort gut vorlesbaren Text."""
    import re

    text = re.sub(r"```.*?```", " (Code siehe Bildschirm) ", markdown, flags=re.S)
    text = re.sub(r"```.*", " (Code siehe Bildschirm) ", text, flags=re.S)  # noch offener Codeblock
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if re.fullmatch(r"\|?[\s:\-|]+\|?", stripped) and "-" in stripped:
            continue  # Trennzeile einer Tabelle
        if stripped.startswith("|"):
            stripped = ", ".join(c.strip() for c in stripped.strip("|").split("|") if c.strip())
        lines.append(stripped)
    text = "\n".join(lines)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)      # Links -> Linktext
    text = re.sub(r"https?://\S+", "(Link)", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.M)   # Ueberschriften
    text = re.sub(r"^\s*[-*+]\s+", "", text, flags=re.M)         # Aufzaehlungen
    text = re.sub(r"[*_~>#]+", "", text)
    return re.sub(r"\s+", " ", text).strip()


class Speaker:
    """Vorlesen im Hintergrund (pyttsx3) - mit deutscher Stimme, wenn vorhanden.

    Ein eigener Thread besitzt die Sprach-Engine (unter Windows wichtig: SAPI mag
    keine Thread-Wechsel). say() reiht ein, stop() bricht ab, wait() wartet.
    """

    def __init__(self, language: str = "de"):
        import queue as queue_mod
        import threading

        self.language = language
        self._queue: queue_mod.Queue = queue_mod.Queue()
        self._idle = threading.Event()
        self._idle.set()
        self._engine = None
        self.completed = 0      # fertig gesprochene Saetze (fuer den Jarvis-Modus)
        self._generation = 0    # stop() beginnt eine neue Zaehlung
        self._pending = 0       # eingereiht, noch nicht fertig
        self._lock = threading.Lock()
        self.fehler = ""                     # warum die Stimme nicht startet (fuer eine klare Meldung)
        self._startup = threading.Event()    # gesetzt, sobald der Start-Versuch (pyttsx3.init) durch ist
        self.available = _importable("pyttsx3")
        if not self.available:
            self.fehler = "pyttsx3 ist nicht installiert"
            self._startup.set()
        self._thread = threading.Thread(target=self._run, name="vorlesen", daemon=True) if self.available else None
        if self._thread:
            self._thread.start()

    def _pick_voice(self, engine) -> None:
        try:
            for voice in engine.getProperty("voices") or []:
                info = f"{voice.id} {voice.name} {getattr(voice, 'languages', '')}".lower()
                if any(k in info for k in (self.language, "german", "deutsch", "hedda", "katja", "stefan")):
                    engine.setProperty("voice", voice.id)
                    return
        except Exception:  # noqa: BLE001
            pass

    def _run(self) -> None:
        try:
            import pyttsx3

            self._engine = pyttsx3.init()
            self._pick_voice(self._engine)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Vorlesen nicht verfuegbar: %s", exc)
            self.available = False
            self.fehler = f"Computerstimme (SAPI) startet nicht: {exc}"
            self._startup.set()
            return
        self._startup.set()   # Engine laeuft - ab jetzt ist available verlaesslich
        while True:
            item = self._queue.get()
            if item is None:
                return
            generation, text = item
            with self._lock:
                if generation != self._generation:
                    continue  # nach stop() nichts Altes mehr sprechen
            try:
                with _PYTTSX_LOCK:   # nur EIN pyttsx3-Lauf gleichzeitig -> kein "run loop already started"
                    self._engine.say(text)
                    self._engine.runAndWait()
            except Exception as exc:  # noqa: BLE001
                logger.warning("Vorlese-Fehler: %s", exc)
            with self._lock:
                if generation == self._generation:
                    self.completed += 1
                    self._pending -= 1
                    if self._pending <= 0:
                        self._pending = 0
                        self._idle.set()

    def say(self, text: str) -> None:
        text = speech_text(text)
        if not text or not self.available:
            return
        with self._lock:
            self._pending += 1
            self._idle.clear()
            self._queue.put((self._generation, text))

    def speak(self, text: str) -> None:
        """Einfacher Weg (wie VoiceOutput): sprechen und warten, bis fertig."""
        self.say(text)
        self.wait()

    def wait(self, timeout: float | None = None) -> bool:
        return self._idle.wait(timeout)

    def warte_bereit(self, timeout: float = 2.0) -> bool:
        """Wartet kurz, bis der Start-Versuch der Engine durch ist, und sagt dann ehrlich,
        ob die Stimme wirklich spricht. Ohne das meldet 'available' faelschlich True, bevor
        pyttsx3.init() im Hintergrund-Thread fehlschlaegt (haeufige Ursache fuer 'kein Ton')."""
        self._startup.wait(timeout)
        return self.available

    def stop(self) -> None:
        with self._lock:
            self._generation += 1
            try:
                while not self._queue.empty():
                    self._queue.get_nowait()
            except Exception:  # noqa: BLE001
                pass
            self._pending = 0
            self._idle.set()
        try:
            if self._engine:
                self._engine.stop()
        except Exception:  # noqa: BLE001
            pass


# ---------------------------------------------------------------------------
#  Stimmen-Auswahl: kostenlos (Computerstimme) oder realistisch (kostet Geld)
# ---------------------------------------------------------------------------
# OpenAI-TTS: nutzt denselben Schluessel wie das ChatGPT-Gehirn (kein neues Konto).
# ACHTUNG: OpenAI hat /v1/audio/speech samt dieser Modelle zum 6.1.2027 abgekuendigt
# (Nachfolger: Realtime-API). Laeuft bis dahin; Modell hier bei Bedarf anpassen.
# Stand 20.11.2026 - regelmaessig pruefen (siehe docs/ENTWICKLUNG.md).
OPENAI_TTS_URL = "https://api.openai.com/v1/audio/speech"
OPENAI_TTS_MODELL = "gpt-4o-mini-tts"
OPENAI_TTS_STANDARD = "cedar"  # laut OpenAI mit "marin" die natuerlichsten Stimmen
OPENAI_TTS_STIMMEN = ["alloy", "ash", "ballad", "coral", "echo", "fable", "nova", "onyx",
                      "sage", "shimmer", "verse", "marin", "cedar"]

# ElevenLabs: am natuerlichsten, eigener Schluessel (xi-api-key), kein Sunset.
ELEVEN_TTS_URL = "https://api.elevenlabs.io/v1/text-to-speech/"
ELEVEN_VOICES_URL = "https://api.elevenlabs.io/v2/voices"
ELEVEN_MODELL = "eleven_multilingual_v2"  # gutes Deutsch, stabil fuer lange Texte

# Fish Audio: realistische Stimme, eigener Schluessel (Bearer). Hat eine kostenlose Stimme
# (Modell 's2.1-pro-free'); bezahlte Modelle kosten pro Zeichen. Modell geht per 'model'-Header.
# ACHTUNG: Das Gratis-Modell 's2.1-pro-free' kann zeitlich begrenzt sein - bei Bedarf hier anpassen
# oder in den Einstellungen ein anderes Modell waehlen. Stand 28.11.2026 (siehe docs/ENTWICKLUNG.md).
FISH_TTS_URL = "https://api.fish.audio/v1/tts"
FISH_MODELL = "s2.1-pro-free"  # kostenlose Stimme; bezahlt z.B. "s2.1-pro"

_TTS_RATE = 24_000  # OpenAI pcm und ElevenLabs pcm_24000 liefern 24 kHz, 16 bit, mono

# Kokoro-82M: realistische Stimme KOMPLETT lokal (kein Konto, kein Schluessel), als Alternative zu ElevenLabs.
# Laeuft ueber das Paket 'kokoro-onnx' + zwei Modelldateien (einmaliger Download, ~330 MB). Gibt 24 kHz-Audio.
KOKORO_RATE = 24_000
_KOKORO_DIR = Path.home() / ".nova-kokoro"
_KOKORO_MODELL = _KOKORO_DIR / "kokoro-v1.0.onnx"
_KOKORO_STIMMEN_DAT = _KOKORO_DIR / "voices-v1.0.bin"
KOKORO_MODELL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx"
KOKORO_STIMMEN_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin"
KOKORO_PACKAGES = ["kokoro-onnx", "soundfile"]
KOKORO_STANDARD_STIMME = "af_heart"   # warme Stimme; viele weitere im Modell (af_*, am_*, bf_* ...)
_kokoro_cache: dict = {}


def kokoro_dateien_da() -> bool:
    """True, wenn die beiden Kokoro-Modelldateien schon heruntergeladen sind."""
    return _KOKORO_MODELL.exists() and _KOKORO_STIMMEN_DAT.exists()


def in_auswahl_zeigen(stimme_id: str, aktiv: str = "") -> bool:
    """Soll die Stimme in der Auswahl der App stehen? Piper (alt, in Novas Prozess) und Kokoro lassen sich in
    der fertigen exe nicht nachinstallieren (kein pip) - dort waeren sie nur eine Sackgasse; Novas eigene
    Stimme ersetzt sie. Sichtbar bleiben sie, wenn das Paket da ist (Entwickler/Quelltext) oder die Stimme
    gerade gewaehlt ist."""
    if stimme_id == aktiv or stimme_id not in ("piper", "kokoro"):
        return True
    paket = "piper" if stimme_id == "piper" else "kokoro_onnx"
    return _importable(paket) or not getattr(sys, "frozen", False)


def kokoro_verfuegbar() -> bool:
    """True, wenn Kokoro genutzt werden kann (Paket installiert UND Modelldateien da)."""
    return _importable("kokoro_onnx") and kokoro_dateien_da()


def _kokoro_laden():
    """Laedt das Kokoro-Modell einmal und merkt es sich (teuer beim ersten Mal)."""
    tts = _kokoro_cache.get("tts")
    if tts is None:
        from kokoro_onnx import Kokoro

        tts = Kokoro(str(_KOKORO_MODELL), str(_KOKORO_STIMMEN_DAT))
        _kokoro_cache["tts"] = tts
    return tts


def kokoro_pcm(text: str, voice: str = "", tempo: float = 1.0, sprache: str = "de") -> bytes:
    """Erzeugt lokal aus Text rohes PCM (24 kHz, 16 bit, mono) mit Kokoro - gleiche Form wie die Cloud-Stimmen."""
    import numpy as np

    tts = _kokoro_laden()
    lang = "de" if (sprache or "de").lower().startswith("de") else (sprache or "en-us")
    try:
        samples, sr = tts.create(text, voice=(voice or KOKORO_STANDARD_STIMME),
                                 speed=max(0.5, min(2.0, float(tempo or 1.0))), lang=lang)
    except TypeError:                      # aeltere Signatur ohne 'lang'
        samples, sr = tts.create(text, voice=(voice or KOKORO_STANDARD_STIMME),
                                 speed=max(0.5, min(2.0, float(tempo or 1.0))))
    samples = np.asarray(samples, dtype="float32").flatten()
    if sr and sr != KOKORO_RATE:           # sollte 24 kHz sein; sonst einfache Neuabtastung
        idx = (np.arange(0, len(samples), sr / KOKORO_RATE)).astype(int)
        samples = samples[idx[idx < len(samples)]]
    return (np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()


def install_kokoro(run=None, fetch=None, fortschritt=None) -> tuple[bool, str]:
    """Richtet Kokoro ein: 1) pip install kokoro-onnx soundfile, 2) die zwei Modelldateien laden (~330 MB).
    'run'/'fetch' sind fuer Tests ueberschreibbar. Gibt (ok, Meldung)."""
    import subprocess
    import urllib.request

    run = run or (lambda cmd: subprocess.run(cmd, capture_output=True, text=True, errors="replace"))
    if not _importable("kokoro_onnx"):
        if getattr(sys, "frozen", False):
            # In der fertigen .exe wuerde [sys.executable, -m, pip, ...] NICHT pip starten, sondern die
            # App erneut oeffnen (sys.executable ist die KI.exe) - das hat frueher zu mehreren haengenden
            # Instanzen gefuehrt. Darum hier gar nicht erst versuchen, sondern sauber Bescheid geben.
            return False, ("Die lokale Realistik-Stimme (Kokoro) laesst sich in der fertigen KI.exe nicht "
                           "nachinstallieren. Nimm so lange eine Cloud-Stimme (OpenAI / ElevenLabs / Fish "
                           "Audio) oder die freie Computerstimme.")
        res = run([sys.executable, "-m", "pip", "install", *KOKORO_PACKAGES])
        if getattr(res, "returncode", 1) != 0:
            return False, "Konnte 'kokoro-onnx' nicht installieren: " + (getattr(res, "stderr", "") or "")[-400:]
    _KOKORO_DIR.mkdir(parents=True, exist_ok=True)

    def hol(url: str, ziel: Path) -> None:
        if ziel.exists() and ziel.stat().st_size > 1_000_000:
            return
        if fetch is not None:
            ziel.write_bytes(fetch(url))
            return
        tmp = ziel.with_suffix(ziel.suffix + ".teil")
        with urllib.request.urlopen(url, timeout=60) as r:
            gesamt = int(r.headers.get("Content-Length") or 0)
            geladen = 0
            with open(tmp, "wb") as f:
                while True:
                    brocken = r.read(1 << 16)
                    if not brocken:
                        break
                    f.write(brocken)
                    geladen += len(brocken)
                    if fortschritt and gesamt:
                        fortschritt(ziel.name, geladen, gesamt)
        tmp.replace(ziel)

    try:
        hol(KOKORO_MODELL_URL, _KOKORO_MODELL)
        hol(KOKORO_STIMMEN_URL, _KOKORO_STIMMEN_DAT)
    except Exception as exc:  # noqa: BLE001
        return False, f"Download der Kokoro-Modelldateien ging nicht: {exc}"
    if not kokoro_dateien_da():
        return False, "Die Kokoro-Modelldateien fehlen noch."
    return True, "Kokoro ist eingerichtet - stell die Stimme um mit: /stimme kokoro"


# Piper: bekanntes Open-Source-TTS (github.com/rhasspy/piper), laeuft lokal, mit SEHR gutem Deutsch
# (Stimme "Thorsten"). Stimmen sind kleine .onnx-Dateien, die man einmal herunterlaedt.
_PIPER_DIR = Path.home() / ".nova-piper"
_PIPER_STANDARD_STIMME = "de_DE-thorsten-medium"
_PIPER_BASIS_URL = ("https://huggingface.co/rhasspy/piper-voices/resolve/main/"
                    "de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx")
PIPER_PACKAGES = ["piper-tts"]
_piper_cache: dict = {}


def _piper_pfade(voice: str = ""):
    name = (voice or _PIPER_STANDARD_STIMME).strip() or _PIPER_STANDARD_STIMME
    modell = _PIPER_DIR / (name + ".onnx")
    return modell, modell.with_suffix(".onnx.json")


def piper_dateien_da(voice: str = "") -> bool:
    modell, konfig = _piper_pfade(voice)
    return modell.exists() and konfig.exists()


def piper_verfuegbar(voice: str = "") -> bool:
    return _importable("piper") and piper_dateien_da(voice)


def _piper_laden(voice: str = ""):
    modell, konfig = _piper_pfade(voice)
    schluessel = str(modell)
    stimme = _piper_cache.get(schluessel)
    if stimme is None:
        from piper import PiperVoice

        stimme = PiperVoice.load(str(modell), config_path=str(konfig))
        _piper_cache[schluessel] = stimme
    return stimme


def piper_pcm(text: str, voice: str = "", tempo: float = 1.0, sprache: str = "de") -> bytes:
    """Erzeugt lokal PCM (24 kHz, 16 bit, mono) mit Piper. Resamplet von der Stimm-Rate (meist 22,05 kHz)."""
    import numpy as np

    stimme = _piper_laden(voice)
    tempo = max(0.5, min(2.0, float(tempo or 1.0)))
    laenge_skala = 1.0 / tempo                      # Piper: groesser = langsamer
    roh = bytearray()
    rate = 22050
    # Neuere piper-API (synthesize -> AudioChunk) und aeltere (synthesize_stream_raw -> bytes) abdecken.
    if hasattr(stimme, "synthesize"):
        try:
            for chunk in stimme.synthesize(text, length_scale=laenge_skala):
                roh += getattr(chunk, "audio_int16_bytes", b"") or b""
                rate = getattr(chunk, "sample_rate", rate) or rate
        except TypeError:
            for chunk in stimme.synthesize(text):
                roh += getattr(chunk, "audio_int16_bytes", b"") or b""
                rate = getattr(chunk, "sample_rate", rate) or rate
    else:
        try:
            cfg = getattr(stimme, "config", None)
            rate = int(getattr(cfg, "sample_rate", rate) or rate)
        except Exception:  # noqa: BLE001
            pass
        for stueck in stimme.synthesize_stream_raw(text, length_scale=laenge_skala):
            roh += stueck
    samples = np.frombuffer(bytes(roh), dtype="<i2").astype("float32") / 32768.0
    if rate and rate != KOKORO_RATE:
        idx = (np.arange(0, len(samples), rate / KOKORO_RATE)).astype(int)
        samples = samples[idx[idx < len(samples)]]
    return (np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()


def install_piper(run=None, fetch=None, fortschritt=None, voice: str = "") -> tuple[bool, str]:
    """Richtet Piper ein: pip install piper-tts + eine Stimme (2 Dateien, ~60 MB) herunterladen."""
    import subprocess
    import urllib.request

    run = run or (lambda cmd: subprocess.run(cmd, capture_output=True, text=True, errors="replace"))
    if not _importable("piper"):
        if getattr(sys, "frozen", False):
            # Siehe install_kokoro: in der .exe startet [sys.executable, -m, pip, ...] nur die App neu.
            return False, ("Die lokale Realistik-Stimme (Piper) laesst sich in der fertigen KI.exe nicht "
                           "nachinstallieren. Nimm so lange eine Cloud-Stimme (OpenAI / ElevenLabs / Fish "
                           "Audio) oder die freie Computerstimme.")
        res = run([sys.executable, "-m", "pip", "install", *PIPER_PACKAGES])
        if getattr(res, "returncode", 1) != 0:
            return False, "Konnte 'piper-tts' nicht installieren: " + (getattr(res, "stderr", "") or "")[-400:]
    _PIPER_DIR.mkdir(parents=True, exist_ok=True)
    modell, konfig = _piper_pfade(voice)

    def hol(url: str, ziel: Path, mindest: int) -> None:
        if ziel.exists() and ziel.stat().st_size >= mindest:
            return
        if fetch is not None:
            ziel.write_bytes(fetch(url))
            return
        tmp = ziel.with_suffix(ziel.suffix + ".teil")
        with urllib.request.urlopen(url, timeout=60) as r:
            gesamt = int(r.headers.get("Content-Length") or 0)
            geladen = 0
            with open(tmp, "wb") as f:
                while True:
                    brocken = r.read(1 << 16)
                    if not brocken:
                        break
                    f.write(brocken)
                    geladen += len(brocken)
                    if fortschritt and gesamt:
                        fortschritt(ziel.name, geladen, gesamt)
        tmp.replace(ziel)

    try:
        hol(_PIPER_BASIS_URL, modell, 1_000_000)
        hol(_PIPER_BASIS_URL + ".json", konfig, 100)
    except Exception as exc:  # noqa: BLE001
        return False, f"Download der Piper-Stimme ging nicht: {exc}"
    if not piper_dateien_da(voice):
        return False, "Die Piper-Dateien fehlen noch."
    return True, "Piper ist eingerichtet - stell die Stimme um mit: /stimme piper"


STIMMEN = [
    {"id": "nova", "provider": "nova", "name": "Nova (eigene Stimme, lokal)", "kostenlos": True,
     # Sichtbarer Text der App: Umlaute als \u-Escapes (Python-Quelltext bleibt ASCII). Lizenzen/Namensnennung
     # der Stimmen stehen in DRITTLIZENZEN.md und in LIZENZEN.txt neben dem Stimm-Modell.
     "info": "Novas eigene Stimme \u2013 nat\u00fcrlich, offline, gratis, f\u00fcr Vorlesen, Sprachmodus und "
             "Anrufe. Einmal ~63 MB laden, danach sofort bereit."},
    {"id": "frei", "provider": "lokal", "name": "Frei (Computerstimme)", "kostenlos": True,
     "info": "die eingebaute Stimme deines PCs - gratis, offline, ohne Konto"},
    {"id": "lokal", "provider": "lokal", "name": "Lokale Stimme (offline, automatisch beste)", "kostenlos": True,
     "info": "komplett offline, ohne Konto: nimmt automatisch die beste verfuegbare lokale Stimme - "
             "Chatterbox (realistisch, braucht GPU + einmaligen Download ~1 GB), sonst Piper (CPU, ~60 MB), "
             "sonst die freie Computerstimme. Kuenstliche Stimme, kein Klonen echter Personen."},
    {"id": "kokoro", "provider": "kokoro", "name": "Kokoro (lokal, realistisch)", "kostenlos": True,
     "info": "realistische Stimme komplett offline auf deinem PC (Kokoro-82M) - gratis, ohne Konto. "
             "Einmaliger Download (~330 MB). Englisch top, Deutsch mit leichtem Akzent."},
    {"id": "piper", "provider": "piper", "name": "Piper (lokal, Open-Source)", "kostenlos": True,
     "info": "offline Open-Source-Stimme (Piper von GitHub) - gratis, ohne Konto, sehr gutes Deutsch "
             "(Stimme Thorsten). Einmaliger Download (~60 MB)."},
    {"id": "openai", "provider": "openai", "name": "OpenAI (realistisch)", "kostenlos": False,
     "preis": "ca. 0,60 $ je 1 Mio. Zeichen-Tokens", "schluessel": "openai",
     "info": "natuerliche Stimme ueber deinen vorhandenen ChatGPT-Schluessel (guenstig)"},
    {"id": "elevenlabs", "provider": "elevenlabs", "name": "ElevenLabs (am echtesten)", "kostenlos": False,
     "preis": "ca. 0,08 $ je 1.000 Zeichen", "schluessel": "elevenlabs",
     "info": "die natuerlichste Stimme - braucht ein eigenes (kostenloses) ElevenLabs-Konto"},
    {"id": "fishaudio", "provider": "fishaudio", "name": "Fish Audio (realistisch)", "kostenlos": False,
     "preis": "kostenlose Stimme (begrenzt) oder ab ca. 15 $ je 1 Mio. Zeichen", "schluessel": "fishaudio",
     "info": "realistische Stimme ueber einen eigenen Fish-Audio-Schluessel (fish.audio). Es gibt eine "
             "kostenlose Stimme; ein bestimmtes Stimm-Modell waehlst du optional ueber den Namen (reference_id)."},
]


def stimme_info(stimme: str) -> dict:
    s = (stimme or "frei").strip().lower()
    for eintrag in STIMMEN:
        if eintrag["id"] == s:
            return eintrag
    return next(e for e in STIMMEN if e["id"] == "frei")


class CloudSpeaker:
    """Realistische Stimme aus der Cloud (OpenAI oder ElevenLabs) - gleiche Schnittstelle
    wie Speaker (say/speak/wait/stop/completed), damit sie ueberall einsetzbar ist.

    Spielt rohes PCM (24 kHz) ueber sounddevice ab. Fehlt sounddevice oder der Schluessel,
    ist available=False - dann nimmt build_speaker() die kostenlose Stimme.
    """

    def __init__(self, provider: str, key: str, settings, language: str = "de", http=None):
        import queue as queue_mod
        import threading

        self.provider = provider
        self.key = key or ""
        self.settings = settings
        self.language = language
        self._http = http  # fuer Tests: (url, daten_bytes, header) -> pcm_bytes
        self._queue: queue_mod.Queue = queue_mod.Queue()
        self._idle = threading.Event()
        self._idle.set()
        self.completed = 0
        self._generation = 0
        self._pending = 0
        self._stop = False
        self._lock = threading.Lock()
        self._stream = None
        self._voice_id = (getattr(settings, "stimme_name", "") or "").strip()
        self.available = bool(self.key) and (self._http is not None or _importable("sounddevice"))
        self._thread = None
        if self.available:
            self._thread = threading.Thread(target=self._run, name="stimme-cloud", daemon=True)
            self._thread.start()

    # -- Audio holen --------------------------------------------------------
    def _request(self, url: str, body: dict, headers: dict) -> bytes:
        import json
        data = json.dumps(body).encode("utf-8")
        if self._http is not None:
            return self._http(url, data, headers)
        import urllib.request
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read()

    def _synthesize(self, text: str) -> bytes:
        tempo = float(getattr(self.settings, "stimme_tempo", 1.0) or 1.0)
        if self.provider == "openai":
            body = {
                "model": (getattr(self.settings, "stimme_modell", "") or OPENAI_TTS_MODELL),
                "input": text,
                "voice": self._voice_id or OPENAI_TTS_STANDARD,
                "response_format": "pcm",
            }
            anweisung = (getattr(self.settings, "stimme_anweisung", "") or "").strip()
            if anweisung:
                body["instructions"] = anweisung
            headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
            return self._request(OPENAI_TTS_URL, body, headers)
        if self.provider == "fishaudio":
            body = {
                "text": text,
                "format": "pcm",
                "sample_rate": _TTS_RATE,          # 24 kHz, 16 bit, mono - wie die anderen Cloud-Stimmen
                "latency": "balanced",
                "prosody": {"speed": max(0.5, min(2.0, tempo))},
            }
            if self._voice_id:                     # optionales Stimm-Modell (reference_id)
                body["reference_id"] = self._voice_id
            modell = (getattr(self.settings, "stimme_modell", "") or FISH_MODELL)
            headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json",
                       "model": modell}
            return self._request(FISH_TTS_URL, body, headers)
        # ElevenLabs
        voice_id = self._voice_id or self._eleven_default_voice()
        body = {
            "text": text,
            "model_id": (getattr(self.settings, "stimme_modell", "") or ELEVEN_MODELL),
            "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "speed": tempo},
        }
        headers = {"xi-api-key": self.key, "Content-Type": "application/json"}
        url = f"{ELEVEN_TTS_URL}{voice_id}?output_format=pcm_24000"
        return self._request(url, body, headers)

    def _eleven_default_voice(self) -> str:
        """Ohne gewaehlte Stimme die erste des Kontos nehmen (einmal holen, dann merken)."""
        if self._voice_id:
            return self._voice_id
        try:
            import json
            import urllib.request
            req = urllib.request.Request(ELEVEN_VOICES_URL, headers={"xi-api-key": self.key})
            with urllib.request.urlopen(req, timeout=15) as resp:
                voices = json.loads(resp.read().decode("utf-8")).get("voices") or []
            if voices:
                self._voice_id = voices[0].get("voice_id", "")
        except Exception as exc:  # noqa: BLE001
            logger.warning("ElevenLabs-Stimmen nicht abrufbar: %s", exc)
        return self._voice_id or "21m00Tcm4TlvDq8ikWAM"  # letzter Ausweg (oeffentliche Standardstimme)

    # -- Abspielen ----------------------------------------------------------
    def _play(self, pcm: bytes) -> None:
        if not pcm or self._http is not None:  # im Test nicht wirklich abspielen
            return
        import sounddevice as sd
        rate = int(getattr(self, "_rate", 0) or _TTS_RATE)   # Novas Stimme: 22,05 kHz, Cloud: 24 kHz
        self._stream = sd.RawOutputStream(samplerate=rate, channels=1, dtype="int16")
        try:
            self._stream.start()
            block = 2 * rate  # ~1 s Haeppchen, damit stop() schnell greift
            for i in range(0, len(pcm), block):
                if self._stop:
                    break
                self._stream.write(pcm[i:i + block])
        finally:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:  # noqa: BLE001
                pass
            self._stream = None

    def _run(self) -> None:
        while True:
            item = self._queue.get()
            if item is None:
                return
            generation, text = item
            if generation != self._generation:
                continue
            try:
                self._ausgeben(text, generation)
            except Exception as exc:  # noqa: BLE001 - lieber still bleiben als abstuerzen
                logger.warning("Cloud-Stimme (%s) ging nicht: %s", self.provider, exc)
            with self._lock:
                if generation == self._generation:
                    self.completed += 1
                    self._pending -= 1
                    if self._pending <= 0:
                        self._pending = 0
                        self._idle.set()

    def _ausgeben(self, text: str, generation: int) -> None:
        """Einen eingereihten Text erzeugen und abspielen (NovaSpeaker macht das Satz fuer Satz)."""
        self._stop = False
        pcm = self._synthesize(text)
        if generation == self._generation and not self._stop:
            self._play(pcm)

    # -- gleiche Schnittstelle wie Speaker ----------------------------------
    def say(self, text: str) -> None:
        text = speech_text(text)
        if not text or not self.available:
            return
        with self._lock:
            self._pending += 1
            self._idle.clear()
            self._queue.put((self._generation, text))

    def speak(self, text: str) -> None:
        self.say(text)
        self.wait()

    def wait(self, timeout: float | None = None) -> bool:
        return self._idle.wait(timeout)

    def stop(self) -> None:
        with self._lock:
            self._generation += 1
            self._stop = True
            try:
                while not self._queue.empty():
                    self._queue.get_nowait()
            except Exception:  # noqa: BLE001
                pass
            self._pending = 0
            self._idle.set()
        try:
            if self._stream is not None:
                self._stream.abort()
        except Exception:  # noqa: BLE001
            pass


class KokoroSpeaker(CloudSpeaker):
    """Realistische Stimme KOMPLETT lokal (Kokoro-82M, kein Konto/kein Schluessel). Erzeugt PCM 24 kHz
    und spielt es ueber dieselbe Maschinerie wie CloudSpeaker ab. available=True nur, wenn 'kokoro-onnx'
    installiert, die Modelldateien da sind UND sich Audio abspielen laesst (sonst nimmt build_speaker 'frei')."""

    def __init__(self, settings, language: str = "de", http=None):
        import queue as queue_mod
        import threading

        self.provider = "kokoro"
        self.key = ""
        self.settings = settings
        self.language = language
        self._http = http
        self._queue = queue_mod.Queue()
        self._idle = threading.Event()
        self._idle.set()
        self.completed = 0
        self._generation = 0
        self._pending = 0
        self._stop = False
        self._lock = threading.Lock()
        self._stream = None
        self._voice_id = (getattr(settings, "stimme_name", "") or "").strip()
        self.available = kokoro_verfuegbar() and (self._http is not None or _importable("sounddevice"))
        self._thread = None
        if self.available:
            self._thread = threading.Thread(target=self._run, name="stimme-kokoro", daemon=True)
            self._thread.start()

    def _synthesize(self, text: str) -> bytes:
        return kokoro_pcm(text, voice=self._voice_id,
                          tempo=float(getattr(self.settings, "stimme_tempo", 1.0) or 1.0),
                          sprache=self.language)


class PiperSpeaker(CloudSpeaker):
    """Realistische Stimme KOMPLETT lokal (Piper, Open-Source). Erzeugt PCM 24 kHz, kein Konto/Schluessel."""

    def __init__(self, settings, language: str = "de", http=None):
        import queue as queue_mod
        import threading

        self.provider = "piper"
        self.key = ""
        self.settings = settings
        self.language = language
        self._http = http
        self._queue = queue_mod.Queue()
        self._idle = threading.Event()
        self._idle.set()
        self.completed = 0
        self._generation = 0
        self._pending = 0
        self._stop = False
        self._lock = threading.Lock()
        self._stream = None
        self._voice_id = (getattr(settings, "stimme_name", "") or "").strip()
        self.available = piper_verfuegbar(self._voice_id) and (self._http is not None or _importable("sounddevice"))
        self._thread = None
        if self.available:
            self._thread = threading.Thread(target=self._run, name="stimme-piper", daemon=True)
            self._thread.start()

    def _synthesize(self, text: str) -> bytes:
        return piper_pcm(text, voice=self._voice_id,
                         tempo=float(getattr(self.settings, "stimme_tempo", 1.0) or 1.0),
                         sprache=self.language)


class NovaSpeaker(CloudSpeaker):
    """Novas EIGENE Stimme: lokal, kostenlos, offline (Piper 1.9 als eigener Prozess, siehe nova_stimme.py).
    Gleiche Schnittstelle wie Speaker/CloudSpeaker - damit gilt sie ueberall, wo Nova spricht. Lange Texte
    werden Satz fuer Satz erzeugt: waehrend ein Satz laeuft, entsteht schon der naechste."""

    def __init__(self, settings, language: str = "de", http=None, motor_fabrik=None):
        import queue as queue_mod
        import threading

        from . import nova_stimme

        self.provider = "nova"
        self.key = ""
        self.settings = settings
        self.language = language
        self._http = http
        self._fabrik = motor_fabrik         # fuer Tests: (name, laenge) -> Motor-Attrappe
        self._queue = queue_mod.Queue()
        self._idle = threading.Event()
        self._idle.set()
        self.completed = 0
        self._generation = 0
        self._pending = 0
        self._stop = False
        self._lock = threading.Lock()
        self._stream = None
        self._rate = 22050
        self._voice_id = nova_stimme.stimm_name(getattr(settings, "stimme_name", "") or "")
        nova_stimme.art_setzen(getattr(settings, "stimme_motor", "eigen"))   # eigen (Standard) oder piper
        bereit = motor_fabrik is not None or nova_stimme.bereit(self._voice_id)
        self.available = bereit and (self._http is not None or _importable("sounddevice"))
        self.fehler = "" if bereit else (f"Novas Stimme ist noch nicht geladen (einmalig ~"
                                         f"{nova_stimme.download_mb(self._voice_id)} MB).")
        self._thread = None
        if self.available:
            self._thread = threading.Thread(target=self._run, name="stimme-nova", daemon=True)
            self._thread.start()
            if motor_fabrik is None:      # Motor schon jetzt starten - der erste Satz kommt dann sofort
                nova_stimme.vorwaermen(self._voice_id, float(getattr(settings, "stimme_tempo", 1.0) or 1.0))

    def _synthesize(self, text: str) -> bytes:
        from . import nova_stimme

        tempo = float(getattr(self.settings, "stimme_tempo", 1.0) or 1.0)
        daten = nova_stimme.motor(self._voice_id, tempo, fabrik=self._fabrik).wav(text)
        pcm, self._rate = nova_stimme.wav_lesen(daten)
        return pcm

    def _ausgeben(self, text: str, generation: int) -> None:
        from . import nova_stimme

        self._stop = False
        stuecke = nova_stimme.saetze(text) or [text]
        fertig: dict = {}

        def vorbereiten(i: int) -> None:
            try:
                fertig[i] = self._synthesize(stuecke[i])
            except Exception as exc:  # noqa: BLE001 - im Abspiel-Faden melden
                fertig[i] = exc

        import threading

        faden = threading.Thread(target=vorbereiten, args=(0,), daemon=True)
        faden.start()
        for i in range(len(stuecke)):
            faden.join()
            ergebnis = fertig.pop(i)
            weiter = generation == self._generation and not self._stop
            if weiter and i + 1 < len(stuecke):
                faden = threading.Thread(target=vorbereiten, args=(i + 1,), daemon=True)
                faden.start()
            if isinstance(ergebnis, Exception):
                raise ergebnis
            if not weiter:
                return
            self._play(ergebnis)


# -- Chatterbox (lokale Stufe A, GPU) -----------------------------------------
_chatterbox_cache: dict = {}


def _chatterbox_laden():
    """Laedt das Chatterbox-Multilingual-V3-Modell aus dem geprueften lokalen Ordner (einmal, gecacht).
    Braucht das Paket 'chatterbox-tts' + eine CUDA-GPU. Wirft, wenn etwas fehlt (Aufrufer faellt dann zurueck)."""
    from . import stimme_lokal

    modell = _chatterbox_cache.get("modell")
    if modell is None:
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS

        ordner = str(stimme_lokal.chatterbox_dir())
        try:
            modell = ChatterboxMultilingualTTS.from_local(ordner, device="cuda")
        except TypeError:
            modell = ChatterboxMultilingualTTS.from_local(ckpt_dir=ordner, device="cuda")
        _chatterbox_cache["modell"] = modell
    return modell


def chatterbox_pcm(text: str, tempo: float = 1.0, sprache: str = "de") -> bytes:  # noqa: ARG001
    """Erzeugt lokal PCM (24 kHz, 16 bit, mono) mit Chatterbox. Nutzt - wenn vorhanden - eine EIGENE,
    frei lizenzierte Referenz-WAV des Nutzers, sonst die neutrale Standardstimme (kein Klonen)."""
    import numpy as np

    from . import stimme_lokal

    modell = _chatterbox_laden()
    ref = stimme_lokal.referenz_wav()
    sprach_id = (sprache or stimme_lokal.CHATTERBOX_SPRACHE_STANDARD or "de").strip().lower()[:2]
    kwargs = {"language_id": sprach_id}
    if ref is not None:
        kwargs["audio_prompt_path"] = str(ref)
    wav = modell.generate(text, **kwargs)
    # wav ist ein torch-Tensor [1, N] oder [N] in float [-1, 1]; Rate = modell.sr.
    try:
        import torch

        if isinstance(wav, torch.Tensor):
            wav = wav.detach().cpu().float().numpy()
    except Exception:  # noqa: BLE001
        pass
    samples = np.asarray(wav, dtype="float32").reshape(-1)
    rate = int(getattr(modell, "sr", KOKORO_RATE) or KOKORO_RATE)
    if rate and rate != KOKORO_RATE and len(samples):
        idx = (np.arange(0, len(samples), rate / KOKORO_RATE)).astype(int)
        samples = samples[idx[idx < len(samples)]]
    return (np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()


class ChatterboxSpeaker(CloudSpeaker):
    """Beste lokale Stimme (Chatterbox Multilingual V3, GPU). Erzeugt PCM 24 kHz, kein Konto/Schluessel.
    available=True nur, wenn Paket + GPU + gepruefte Modelldateien da sind (sonst faellt build_speaker auf
    Piper bzw. die freie Stimme zurueck)."""

    def __init__(self, settings, language: str = "de", http=None):
        import queue as queue_mod
        import threading

        from . import stimme_lokal

        self.provider = "chatterbox"
        self.key = ""
        self.settings = settings
        self.language = language
        self._http = http
        self._queue = queue_mod.Queue()
        self._idle = threading.Event()
        self._idle.set()
        self.completed = 0
        self._generation = 0
        self._pending = 0
        self._stop = False
        self._lock = threading.Lock()
        self._stream = None
        self._voice_id = ""
        self.available = stimme_lokal.chatterbox_bereit() and (self._http is not None or _importable("sounddevice"))
        self._thread = None
        if self.available:
            self._thread = threading.Thread(target=self._run, name="stimme-chatterbox", daemon=True)
            self._thread.start()

    def _synthesize(self, text: str) -> bytes:
        return chatterbox_pcm(text, tempo=float(getattr(self.settings, "stimme_tempo", 1.0) or 1.0),
                              sprache=self.language)


def build_speaker(settings, keys: dict | None = None, language: str = "de", http=None):
    """Baut die passende Stimme: realistisch (Kokoro lokal, oder OpenAI/ElevenLabs mit Schluessel) wenn
    gewaehlt und verfuegbar, sonst die kostenlose Computerstimme. Faellt immer sauber auf 'frei' zurueck."""
    keys = keys or {}
    stimme = (getattr(settings, "stimme", "") or "frei").strip().lower()
    provider = {"chatgpt": "openai", "eleven": "elevenlabs", "11labs": "elevenlabs",
                "koko": "kokoro", "fish": "fishaudio", "fishaudio": "fishaudio", "eigene": "nova"}.get(stimme, stimme)
    if provider == "nova":
        spk = NovaSpeaker(settings, language, http=http)
        if spk.available:
            return spk
        return Speaker(language)   # noch nicht geladen: so lange die freie Computerstimme
    if provider == "lokal":
        # "lokal" = automatisch die beste verfuegbare Stufe: A Chatterbox (GPU) -> B Piper (CPU) -> C frei.
        from . import stimme_lokal

        stufe = stimme_lokal.beste_stufe()
        if stufe == "chatterbox":
            spk = ChatterboxSpeaker(settings, language, http=http)
            if spk.available:
                return spk
        spk = NovaSpeaker(settings, language, http=http)   # Novas Stimme (Piper als eigener Prozess)
        if spk.available:
            return spk
        if stufe in ("chatterbox", "piper"):
            spk = PiperSpeaker(settings, language, http=http)
            if spk.available:
                return spk
        return Speaker(language)
    if provider == "kokoro":
        spk = KokoroSpeaker(settings, language, http=http)
        if spk.available:
            return spk
    elif provider == "piper":
        spk = PiperSpeaker(settings, language, http=http)
        if spk.available:
            return spk
    elif provider in ("openai", "elevenlabs", "fishaudio"):
        key = keys.get(provider)
        if key:
            spk = CloudSpeaker(provider, key, settings, language, http=http)
            if spk.available:
                return spk
    return Speaker(language)
