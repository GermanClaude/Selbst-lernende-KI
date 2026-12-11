"""Novas eigene Stimme: lokal, kostenlos, offline - EIN Weg fuer alle Modi (Vorlesen, Sprachmodus, Anruf).

Zwei Motoren, gleiche Stimmen (Einstellung voice.stimme_motor):
  "eigen" (Standard): Novas eigene Sprach-Engine (nova_sprachmotor.py) - rechnet die Stimme direkt in Nova
      mit onnxruntime (MIT, steckt schon in Nova), Aussprache mit eigenen Regeln (nova_aussprache.py).
      Kein Hilfsprogramm, kein GPL, nur die Stimme (~63 MB) wird geladen.
  "piper": Piper 1.9 als eigenes Programm (siehe unten) - Aussprache ueber espeak-ng, ~77 MB mehr.

Motor "piper": Piper 1.9 (github.com/OHF-Voice/piper1-gpl, Lizenz GPL-3.0-or-later). Damit Novas eigener Code davon
getrennt bleibt, laeuft Piper als EIGENES Programm in einem eigenen Prozess (eine kleine, eigene Python-
Laufzeit neben Nova); Nova schickt ihm Text ueber eine Pipe und bekommt eine WAV-Datei zurueck. Nova
importiert Piper nie und packt es nicht in die exe - alles wird beim ersten Gebrauch vom Original-Ort
geladen (python.org / PyPI / Hugging Face) und per fester SHA-256 geprueft.

  Laufzeit (~77 MB):  Python 3.14 "embeddable" (PSF), numpy (BSD), onnxruntime (MIT), piper-tts (GPL-3),
                      pathvalidate (MIT)
  Stimme (~63 MB):    Kerstin (weiblich) oder Thorsten (maennlich), Piper-1.5-Modelle aus rhasspy/piper-voices
                      (fest auf einen Stand gepinnt). Beide: Aufnahmen CC0. Kerstin wurde von einem CC-BY-4.0-
                      Grundmodell (Hi-Fi TTS, Sprecherin 92) aus trainiert -> Namensnennung in den Lizenzhinweisen.

Protokoll Nova <-> Motor (eine Zeile je Auftrag, wie bei piper.exe --json-input):
  -> {"text": "...", "output_file": "C:\\...\\x.wav"}      <- "C:\\...\\x.wav"   (oder "FEHLER ...")
Der Motor startet einmal und bleibt geladen - so dauert ein Satz auf einer normalen CPU nur ~0,1-0,3 s
(schnell genug fuer Sprachmodus und Anrufe).
"""
from __future__ import annotations

import json
import queue
import subprocess
import sys
import threading
import uuid
import wave
from pathlib import Path

from .logging_setup import get_logger

logger = get_logger()

# -- Was geladen wird (Stand 11.12.2026, alles mit fester Pruefsumme) -----------------------------------
_PYPI = "https://files.pythonhosted.org/packages/"
LAUFZEIT = [
    {"name": "python-3.14.11-embed-amd64.zip", "art": "python",
     "url": "https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip",
     "groesse": 12_663_205, "sha256": "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964",
     "lizenz": "PSF-2.0"},
    {"name": "numpy-2.5.5-cp314-cp314-win_amd64.whl", "art": "wheel",
     "url": _PYPI + "74/e2/494516771374b43060c1b778b371cba53d576abd3aee1275eecd73896e3b/" + "numpy-2.5.5-cp314-cp314-win_amd64.whl",
     "groesse": 12_710_543, "sha256": "20145b11776d2f7570cd61351b156a51d3a341822282095baa819d87272bc710",
     "lizenz": "BSD-3-Clause"},
    {"name": "onnxruntime-1.32.0-cp314-cp314-win_amd64.whl", "art": "wheel",
     "url": _PYPI + "da/50/bcc038601b4c044f07925ac11dc04e8ad4bbea87db9b4b3a2ac0823c6ddb/" + "onnxruntime-1.32.0-cp314-cp314-win_amd64.whl",
     "groesse": 17_123_630, "sha256": "2b08ee990d00ab2ee129c5e039f7339963335a4d76f5bd22bfb4f896ae1cec0a",
     "lizenz": "MIT"},
    {"name": "piper_tts-1.9.1-cp39-abi3-win_amd64.whl", "art": "wheel",
     "url": _PYPI + "c8/29/f2dacf86449f6f6b74d4de5700210691896d96cfedb19a2ba83e4e449fae/" + "piper_tts-1.9.1-cp39-abi3-win_amd64.whl",
     "groesse": 34_801_230, "sha256": "0bd30481bbdddb5f1f4744986fed02951e73b994c03685070dd0f379f8525e54",
     "lizenz": "GPL-3.0-or-later"},
    {"name": "pathvalidate-3.3.1-py3-none-any.whl", "art": "wheel",
     "url": _PYPI + "9a/70/875f4a23bfc4731703a5835487d0d2fb999031bd415e7d17c0ae615c18b7/" + "pathvalidate-3.3.1-py3-none-any.whl",
     "groesse": 24_305, "sha256": "5263baab691f8e1af96092fa5137ee17df5bdfbd6cff1fcac4d6ef4bc2e1735f",
     "lizenz": "MIT"},
]
_PYTHON_PTH = "python314._pth"

_HF_STAND = "a71e68ee0ba811eb9dccd018bcc7c824aaf3ac3e"   # rhasspy/piper-voices, 11.12.2026
_HF = f"https://huggingface.co/rhasspy/piper-voices/resolve/{_HF_STAND}/de/de_DE/"
STIMMEN = {
    "kerstin": {"titel": "Kerstin (weiblich)", "datei": "de_DE-kerstin-medium", "pfad": "kerstin/medium/",
                "onnx": (63_221_984, "c56d70475fb99248a20e60dafbcd107475e60d7e01deec18ba65201d288d015d"),
                "json": (6_390, "cf620f4fa16400f7e49d16b08fda3979d50f12d245870c0657e3b2e7ebf05081"),
                "lizenz": "Aufnahmen CC0 (OHF-Voice/voice-datasets); Grundmodell hifi_tts_92 (Hi-Fi TTS, "
                          "CC BY 4.0, Sprecherin Cori Samuel)"},
    "thorsten": {"titel": "Thorsten (m\u00e4nnlich)", "datei": "de_DE-thorsten-medium", "pfad": "thorsten/medium/",
                 "onnx": (63_221_984, "fd270eb3d1ebf91d763f8a0f949b1b1bebdfefaea18c3aaf8577dd34536e064f"),
                 "json": (6_455, "e5bb7410dcbbcc0be6f4544f6bc66612b315ab5cb3099ec44bb46d860bc7cca9"),
                 "lizenz": "Aufnahmen CC0 (Thorsten-Voice, Thorsten Mueller); Grundmodell rdh (CC0)"},
}
STANDARD_STIMME = "kerstin"


def _url(eintrag: dict) -> str:
    return eintrag["url"]


# -- Ordner -----------------------------------------------------------------------------------------------
def ordner() -> Path:
    """~/.nova-stimme/nova - ueberlebt Updates, liegt nicht im Repo und nicht in der exe."""
    from . import stimme_lokal

    return stimme_lokal.stimme_dir() / "nova"


def laufzeit_ordner() -> Path:
    return ordner() / "laufzeit"


def python_exe() -> Path:
    return laufzeit_ordner() / "python" / "python.exe"


def dienst_pfad() -> Path:
    return laufzeit_ordner() / "nova_piper_dienst.py"


def stimm_name(name: str = "") -> str:
    n = (name or "").strip().lower()
    for schluessel in STIMMEN:
        if n == schluessel or n == STIMMEN[schluessel]["datei"].lower():
            return schluessel
    return STANDARD_STIMME


def stimm_dateien(name: str = "") -> tuple[Path, Path]:
    s = STIMMEN[stimm_name(name)]
    basis = ordner() / "stimmen" / s["datei"]
    return basis.with_suffix(".onnx"), basis.with_suffix(".onnx.json")


def _manifest() -> dict:
    try:
        return json.loads((laufzeit_ordner() / "manifest-nova.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def laufzeit_da() -> bool:
    """Laufzeit vollstaendig eingerichtet (gleiche Bauteile wie in diesem Nova-Stand)?"""
    m = _manifest()
    return (python_exe().is_file() and dienst_pfad().is_file()
            and m.get("bauteile") == [e["sha256"] for e in LAUFZEIT])


def stimme_da(name: str = "") -> bool:
    onnx, konfig = stimm_dateien(name)
    s = STIMMEN[stimm_name(name)]
    try:
        return onnx.stat().st_size == s["onnx"][0] and konfig.stat().st_size == s["json"][0]
    except OSError:
        return False


MOTOR_ARTEN = ("eigen", "piper")
_ART = {"wert": "eigen"}


def motor_art(art: str | None = None) -> str:
    """'eigen' (Standard) oder 'piper'. Ohne Angabe: die zuletzt eingestellte (art_setzen)."""
    a = str(art or _ART["wert"] or "eigen").strip().lower()
    return a if a in MOTOR_ARTEN else "eigen"


def art_setzen(art: str | None) -> None:
    """Den Motor aus den Einstellungen merken (voice.stimme_motor)."""
    _ART["wert"] = motor_art(art or "eigen")


def bereit(name: str = "", art: str | None = None) -> bool:
    """Kann Novas Stimme sofort sprechen? eigen: Stimme da + onnxruntime; piper: Windows, Laufzeit + Stimme."""
    if motor_art(art) == "eigen":
        from . import nova_sprachmotor

        return stimme_da(name) and nova_sprachmotor.onnx_da()
    return sys.platform == "win32" and laufzeit_da() and stimme_da(name)


def download_mb(name: str = "", art: str | None = None) -> int:
    """Was beim ersten Mal noch geladen werden muss (MB, gerundet)."""
    braucht_laufzeit = motor_art(art) == "piper" and not laufzeit_da()
    summe = sum(e["groesse"] for e in LAUFZEIT) if braucht_laufzeit else 0
    if not stimme_da(name):
        s = STIMMEN[stimm_name(name)]
        summe += s["onnx"][0] + s["json"][0]
    return round(summe / 1_000_000)


# -- Einrichten (einmalig) ----------------------------------------------------------------------------------
# Dieses kleine Programm laeuft in der eigenen Laufzeit und ist der einzige Teil, der Piper importiert.
# Lizenz: MIT (GPL-kompatibel) - es ist Novas Bruecke zu Piper, kein Teil von Piper.
DIENST_QUELLTEXT = r'''# Nova-Piper-Dienst (MIT-Lizenz). Laeuft als eigener Prozess in Novas Stimm-Laufzeit und nutzt Piper
# (piper-tts, GPL-3.0-or-later). Eine JSON-Zeile je Auftrag auf stdin, Antwort = Pfad der WAV-Datei.
import json
import sys
import wave


def main():
    from piper import PiperVoice
    try:
        from piper import SynthesisConfig
    except ImportError:
        SynthesisConfig = None
    modell = sys.argv[1]
    laenge = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
    stimme = PiperVoice.load(modell)
    einst = SynthesisConfig(length_scale=laenge) if SynthesisConfig else None
    rate = getattr(getattr(stimme, "config", None), "sample_rate", 22050)
    try:   # einmal vorwaermen: der allererste Satz braucht sonst ~1 s extra
        import io
        with wave.open(io.BytesIO(), "wb") as probe:
            if einst is not None:
                stimme.synthesize_wav("Hallo.", probe, syn_config=einst)
            else:
                stimme.synthesize_wav("Hallo.", probe)
    except Exception:  # noqa: BLE001
        pass
    sys.stdout.write(json.dumps({"bereit": True, "rate": rate}) + "\n")
    sys.stdout.flush()
    for zeile in sys.stdin:
        zeile = zeile.strip()
        if not zeile:
            continue
        try:
            auftrag = json.loads(zeile)
            with wave.open(auftrag["output_file"], "wb") as wav:
                if einst is not None:
                    stimme.synthesize_wav(auftrag["text"], wav, syn_config=einst)
                else:
                    stimme.synthesize_wav(auftrag["text"], wav)
            sys.stdout.write(auftrag["output_file"] + "\n")
        except Exception as exc:  # noqa: BLE001
            sys.stdout.write("FEHLER " + " ".join(str(exc).split()) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
'''


def _wheel_entpacken(paket: Path, ziel: Path) -> None:
    import zipfile

    with zipfile.ZipFile(paket) as z:
        for eintrag in z.infolist():
            name = eintrag.filename
            if name.startswith("/") or ".." in Path(name).parts:   # nie ausserhalb des Ordners schreiben
                continue
            z.extract(eintrag, ziel)


def laufzeit_einrichten(fortschritt=None, urlopen=None) -> tuple[bool, str]:
    """Laedt und baut die Stimm-Laufzeit (~77 MB). Gibt (ok, Meldung)."""
    import shutil
    import zipfile

    from . import ladehelfer

    if sys.platform != "win32":
        return False, "Novas eigene Stimme gibt es bisher nur unter Windows."
    if laufzeit_da():
        return True, "Die Stimm-Laufzeit ist schon da."
    basis = laufzeit_ordner()
    neu = basis.with_name("laufzeit.neu")
    shutil.rmtree(neu, ignore_errors=True)
    lager = ordner() / "_downloads"
    try:
        py = neu / "python"
        site = py / "Lib" / "site-packages"
        for e in LAUFZEIT:
            datei = ladehelfer.laden(_url(e), lager / e["name"], sha256=e["sha256"], groesse=e["groesse"],
                                     fortschritt=fortschritt, urlopen=urlopen)
            if e["art"] == "python":
                with zipfile.ZipFile(datei) as z:
                    z.extractall(py)
            else:
                site.mkdir(parents=True, exist_ok=True)
                _wheel_entpacken(datei, site)
        # Suchpfad der eingebetteten Python: Standardbibliothek + unsere Pakete, sonst nichts.
        (py / _PYTHON_PTH).write_text("python314.zip\n.\nLib\\site-packages\n", encoding="ascii")
        (neu / "nova_piper_dienst.py").write_text(DIENST_QUELLTEXT, encoding="utf-8")
        (neu / "LIZENZEN.txt").write_text(lizenz_text(), encoding="utf-8")
        (neu / "manifest-nova.json").write_text(json.dumps(
            {"bauteile": [e["sha256"] for e in LAUFZEIT], "dateien": [e["name"] for e in LAUFZEIT]}, indent=1),
            encoding="utf-8")
        shutil.rmtree(basis, ignore_errors=True)
        neu.replace(basis)
    except (ladehelfer.LadeFehler, zipfile.BadZipFile, OSError) as exc:
        shutil.rmtree(neu, ignore_errors=True)
        return False, f"Die Stimm-Laufzeit liess sich nicht einrichten: {exc}"
    shutil.rmtree(lager, ignore_errors=True)
    return True, "Die Stimm-Laufzeit ist eingerichtet."


def stimme_laden(name: str = "", fortschritt=None, urlopen=None) -> tuple[bool, str]:
    """Laedt das Stimm-Modell (~63 MB) mit fester Pruefsumme."""
    from . import ladehelfer

    s = STIMMEN[stimm_name(name)]
    onnx, konfig = stimm_dateien(name)
    try:
        ladehelfer.laden(_HF + s["pfad"] + s["datei"] + ".onnx", onnx, sha256=s["onnx"][1], groesse=s["onnx"][0],
                         fortschritt=fortschritt, urlopen=urlopen)
        ladehelfer.laden(_HF + s["pfad"] + s["datei"] + ".onnx.json", konfig, sha256=s["json"][1],
                         groesse=s["json"][0], urlopen=urlopen)
    except ladehelfer.LadeFehler as exc:
        return False, f"Die Stimme {s['titel']} liess sich nicht laden: {exc}"
    try:
        (onnx.parent / "LIZENZEN.txt").write_text(lizenz_text(nur_stimmen=True), encoding="utf-8")
    except OSError:
        pass
    return True, f"Die Stimme {s['titel']} ist da."


def einrichten(name: str = "", fortschritt=None, urlopen=None, art: str | None = None) -> tuple[bool, str]:
    """Alles fuer Novas Stimme einrichten (Stimme; beim Piper-Motor auch die Laufzeit). Gibt (ok, Meldung)."""
    if motor_art(art) == "piper":
        ok, meldung = laufzeit_einrichten(fortschritt=fortschritt, urlopen=urlopen)
        if not ok:
            return ok, meldung
    ok, meldung = stimme_laden(name, fortschritt=fortschritt, urlopen=urlopen)
    if not ok:
        return ok, meldung
    _MOTOREN.clear()
    return True, (f"Novas eigene Stimme ({STIMMEN[stimm_name(name)]['titel']}) ist eingerichtet - offline, "
                  "kostenlos, fuer Vorlesen, Sprachmodus und Anrufe.")


def lizenz_text(nur_stimmen: bool = False) -> str:
    zeilen = ["Novas Stimme - Bauteile und Lizenzen", "",
              "Diese Dateien wurden beim ersten Gebrauch vom Original-Ort geladen (nicht mit Nova ausgeliefert).", ""]
    if not nur_stimmen:
        zeilen.append("Piper laeuft als eigener Prozess; Novas Programm importiert es nicht.")
        for e in LAUFZEIT:
            zeilen.append(f"- {e['name']}: {e['lizenz']}")
        zeilen.append("- Piper-Quelltext: https://github.com/OHF-Voice/piper1-gpl (GPL-3.0-or-later, mit espeak-ng)")
        zeilen.append("")
    else:
        zeilen.append("Novas eigene Sprach-Engine rechnet diese Stimm-Modelle mit onnxruntime (MIT); die Aussprache")
        zeilen.append("kommt aus Novas eigenen Regeln (kein espeak).")
        zeilen.append("")
    for s in STIMMEN.values():
        zeilen.append(f"- Stimme {s['titel']} ({s['datei']}): {s['lizenz']}")
    zeilen.append("  Quelle: https://huggingface.co/rhasspy/piper-voices (Stand " + _HF_STAND[:12] + ")")
    return "\n".join(zeilen) + "\n"


# -- Der laufende Motor -------------------------------------------------------------------------------------
class MotorFehler(RuntimeError):
    pass


class Motor:
    """Ein laufender Piper-Prozess fuer EINE Stimme + Tempo. Thread-sicher (ein Auftrag zur Zeit)."""

    def __init__(self, befehl: list[str], arbeitsordner: Path, start_timeout: float = 60.0, popen=None):
        self._lock = threading.Lock()
        self._zeilen: queue.Queue = queue.Queue()
        self.temp = arbeitsordner / "temp"
        self.temp.mkdir(parents=True, exist_ok=True)
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
        self._proc = (popen or subprocess.Popen)(
            befehl, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            cwd=str(arbeitsordner), creationflags=flags)
        threading.Thread(target=self._lesen, name="nova-stimme-lesen", daemon=True).start()
        erste = self._zeile(start_timeout)
        try:
            info = json.loads(erste)
        except ValueError:
            info = {}
        if not info.get("bereit"):
            self.beenden()
            raise MotorFehler(f"Der Stimm-Motor startet nicht ({erste[:200] or 'keine Antwort'}).")
        self.rate = int(info.get("rate") or 22050)

    def _lesen(self) -> None:
        try:
            for roh in self._proc.stdout:
                self._zeilen.put(roh.decode("utf-8", errors="replace").strip())
        except (OSError, ValueError):
            pass
        self._zeilen.put(None)

    def _zeile(self, timeout: float) -> str:
        try:
            zeile = self._zeilen.get(timeout=timeout)
        except queue.Empty as exc:
            raise MotorFehler("Der Stimm-Motor antwortet nicht.") from exc
        if zeile is None:
            raise MotorFehler("Der Stimm-Motor wurde beendet.")
        return zeile

    def lebt(self) -> bool:
        return self._proc.poll() is None

    def wav(self, text: str, timeout: float = 60.0) -> bytes:
        """Text -> WAV-Bytes (16 bit, mono, Stimm-Rate)."""
        ziel = self.temp / f"{uuid.uuid4().hex}.wav"
        auftrag = json.dumps({"text": text, "output_file": str(ziel)}, ensure_ascii=True) + "\n"
        with self._lock:
            try:
                self._proc.stdin.write(auftrag.encode("ascii"))
                self._proc.stdin.flush()
            except OSError as exc:
                raise MotorFehler("Der Stimm-Motor laeuft nicht mehr.") from exc
            antwort = self._zeile(timeout)
        try:
            if antwort.startswith("FEHLER"):
                raise MotorFehler(antwort[7:] or "Fehler im Stimm-Motor")
            return ziel.read_bytes()
        finally:
            ziel.unlink(missing_ok=True)

    def beenden(self) -> None:
        try:
            if self._proc.stdin:
                self._proc.stdin.close()
        except OSError:
            pass
        try:
            self._proc.terminate()
        except OSError:
            pass


_MOTOREN: dict = {}
_MOTOR_LOCK = threading.Lock()


def _dienst_aktuell() -> None:
    """Das Hilfsskript auf den Stand dieser Nova-Version bringen (es liegt in der geladenen Laufzeit)."""
    pfad = dienst_pfad()
    try:
        if pfad.read_text(encoding="utf-8") != DIENST_QUELLTEXT:
            pfad.write_text(DIENST_QUELLTEXT, encoding="utf-8")
    except OSError:
        try:
            pfad.write_text(DIENST_QUELLTEXT, encoding="utf-8")
        except OSError:
            pass


def vorwaermen(name: str = "", tempo: float = 1.0, art: str | None = None) -> None:
    """Den Motor schon im Hintergrund starten (z.B. beim App-Start), damit der erste Satz sofort kommt."""
    if not bereit(name, art):
        return

    def los():
        try:
            m = motor(name, tempo, art=art)
            if motor_art(art) == "eigen":
                m.wav("Hallo.")              # erster Lauf von onnxruntime ist langsam - jetzt erledigen
        except (MotorFehler, OSError) as exc:
            logger.info("Novas Stimme vorwaermen ging nicht: %s", exc)

    threading.Thread(target=los, name="nova-stimme-vorwaermen", daemon=True).start()


def motor(name: str = "", tempo: float = 1.0, fabrik=None, art: str | None = None):
    """Der (geteilte) Motor fuer diese Stimme/dieses Tempo - startet ihn beim ersten Mal (~1-2 s)."""
    name = stimm_name(name)
    art = motor_art(art)
    laenge = round(1.0 / max(0.5, min(2.0, float(tempo or 1.0))), 3)   # Piper: groesser = langsamer
    schluessel = (name, laenge, art)
    with _MOTOR_LOCK:
        m = _MOTOREN.get(schluessel)
        if m is not None and m.lebt():
            return m
        for alt in list(_MOTOREN.values()):     # nur EIN Motor gleichzeitig (Speicher)
            alt.beenden()
        _MOTOREN.clear()
        if fabrik is None:
            if not bereit(name, art):
                raise MotorFehler("Novas Stimme ist noch nicht eingerichtet.")
            onnx, konfig = stimm_dateien(name)
            if art == "eigen":
                from .nova_sprachmotor import EigenerMotor

                try:
                    m = EigenerMotor(onnx, konfig, laenge)
                except Exception as exc:  # noqa: BLE001 - onnxruntime-/Modell-Fehler sauber melden
                    raise MotorFehler(f"Novas Stimme laesst sich nicht laden: {exc}") from exc
                _MOTOREN[schluessel] = m
                return m
            _dienst_aktuell()
            befehl = [str(python_exe()), "-I", "-X", "utf8", str(dienst_pfad()), str(onnx), str(laenge)]
            m = Motor(befehl, laufzeit_ordner())
        else:
            m = fabrik(name, laenge)
        _MOTOREN[schluessel] = m
        return m


def beenden() -> None:
    with _MOTOR_LOCK:
        for m in list(_MOTOREN.values()):
            m.beenden()
        _MOTOREN.clear()


def wav_lesen(daten: bytes) -> tuple[bytes, int]:
    """WAV-Bytes -> (PCM16 mono, Rate)."""
    import io

    with wave.open(io.BytesIO(daten), "rb") as w:
        rate = w.getframerate()
        pcm = w.readframes(w.getnframes())
        if w.getnchannels() == 2:     # sollte nicht vorkommen - zur Sicherheit links nehmen
            from array import array

            a = array("h", pcm)
            pcm = array("h", a[0::2]).tobytes()
    return pcm, rate


def umrechnen(pcm: bytes, von: int, nach: int) -> bytes:
    """PCM16 mono auf eine andere Abtastrate (lineare Interpolation, ohne numpy)."""
    from array import array

    if von == nach or not pcm:
        return pcm
    quelle = array("h", pcm[: len(pcm) - len(pcm) % 2])
    n = int(len(quelle) * nach / von)
    if n <= 0:
        return b""
    ziel = array("h", bytes(2 * n))
    schritt = von / nach
    letzte = len(quelle) - 1
    for i in range(n):
        pos = i * schritt
        k = int(pos)
        if k >= letzte:
            ziel[i] = quelle[letzte]
            continue
        f = pos - k
        ziel[i] = int(quelle[k] * (1.0 - f) + quelle[k + 1] * f)
    return ziel.tobytes()


def wav_bauen(pcm: bytes, rate: int) -> bytes:
    import io

    puffer = io.BytesIO()
    with wave.open(puffer, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return puffer.getvalue()


def sprechen_wav(text: str, name: str = "", tempo: float = 1.0, rate: int | None = None,
                 art: str | None = None) -> bytes:
    """Text -> fertige WAV-Datei (z.B. fuer Anrufe: rate=16000). Wirft MotorFehler, wenn nicht bereit."""
    daten = motor(name, tempo, art=art).wav(text)
    if rate:
        pcm, von = wav_lesen(daten)
        daten = wav_bauen(umrechnen(pcm, von, rate), rate)
    return daten


def saetze(text: str, max_laenge: int = 400) -> list[str]:
    """Text in Saetze teilen (fuer fluessiges Vorlesen: der naechste Satz entsteht, waehrend einer laeuft)."""
    import re

    teile = [t.strip() for t in re.split(r"(?<=[.!?:;])\s+|\n+", text or "") if t.strip()]
    ergebnis: list[str] = []
    for t in teile:
        while len(t) > max_laenge:                     # ueberlange Stuecke an einem Komma/Leerzeichen teilen
            schnitt = max(t.rfind(", ", 0, max_laenge), t.rfind(" ", 0, max_laenge))
            schnitt = schnitt if schnitt > 40 else max_laenge
            ergebnis.append(t[:schnitt].strip())
            t = t[schnitt:].strip()
        if t:
            ergebnis.append(t)
    return ergebnis


def zustand(name: str = "", art: str | None = None) -> dict:
    """Fuer die Oberflaeche: was da ist und was noch geladen werden muss."""
    return {"bereit": bereit(name, art), "laufzeit": laufzeit_da(), "stimme": stimm_name(name),
            "motor": motor_art(art), "stimme_da": stimme_da(name), "download_mb": download_mb(name, art),
            "stimmen": [{"id": k, "titel": v["titel"], "da": stimme_da(k)} for k, v in STIMMEN.items()],
            "windows": sys.platform == "win32"}
