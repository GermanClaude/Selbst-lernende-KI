"""Whisper-Motor: EIN geteiltes faster-whisper-Modell fuer Spracheingabe (F2), Live-Modus und Mitschnitt.

- Geraet: "auto" nimmt die Grafikkarte (CUDA, int8_float16), wenn eine da ist UND die CUDA-Bibliothek
  (cuBLAS) ladbar ist - sonst die CPU (int8). Geht die GPU beim Laden ODER beim Erkennen schief
  (fehlende DLL, zu wenig Grafikspeicher ...), faellt der Motor still auf die CPU zurueck, merkt sich den
  Grund fuer diesen Lauf und versucht es mit demselben Audio gleich nochmal - der Mensch merkt nur, dass
  es etwas langsamer ist.
- Stufen: schnell (base), genau (medium), beste (large-v3-turbo), maximal (large-v3).
- "auto" (Standard seit 1.180.0): mit Grafikkarte large-v3-turbo, wenn es schon heruntergeladen ist - sonst
  das genaueste schon vorhandene kleine Modell (small/base). Nie ein grosser Download ohne Wunsch.
- Namen und Fachwoerter: Novas Name, der Spitzname des Nutzers (Profil "So soll sie mich nennen") und die
  gelernten Begriffe (sprachkorrektur) gehen als hotwords bzw. initial_prompt an Whisper.
- Die Modelle werden beim ersten Gebrauch geladen (Hugging-Face-Cache), nie in die exe gepackt.

Alle schweren Importe (faster_whisper, ctranslate2, numpy) passieren erst bei Bedarf - der Rest der App
und die Tests laufen ohne sie.
"""
from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path

from .logging_setup import get_logger

logger = get_logger()

# -- Modelle und Stufen --------------------------------------------------------
# large-v3-turbo: Whisper large-v3 mit 4 statt 32 Decoder-Schichten - fast so genau, aber ein Vielfaches
# schneller. Die CTranslate2-Fassung fuer faster-whisper liegt bei Mobius Labs (MIT-Lizenz wie Whisper).
_MODELL_QUELLEN = {
    "large-v3-turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
    "turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
}
WHISPER_MODELLE = ("tiny", "base", "small", "medium", "large-v3-turbo", "large-v3")
_WEITERE_MODELLE = ("large-v2", "large", "distil-large-v3", "small.en", "medium.en", "turbo")
# "auto": Nova sucht das Modell selbst aus (modell_name). Freundliche Stufen -> Modell.
AUTO = "auto"
WHISPER_STUFEN = {"auto": AUTO, "automatisch": AUTO, "schnell": "base", "genau": "medium", "langsam": "medium",
                  "beste": "large-v3-turbo", "best": "large-v3-turbo", "turbo": "large-v3-turbo",
                  "maximal": "large-v3"}
# Ungefaehre Download-Groessen (MB) fuer die Anzeige vor dem ersten Laden.
MODELL_MB = {"tiny": 75, "base": 145, "small": 484, "medium": 1530, "large-v3-turbo": 1620,
             "turbo": 1620, "large-v3": 3090, "large-v2": 3090, "large": 3090, "distil-large-v3": 1510}


def modell_normalisieren(modell: str) -> str:
    """Nur bekannte Modellnamen zulassen, sonst 'base' (die KI soll nie Unsinn laden)."""
    m = (modell or "").strip().lower()
    if m == "turbo":
        return "large-v3-turbo"
    if m in WHISPER_MODELLE or m in _WEITERE_MODELLE:
        return m
    return "base"


def modell_name(settings, name: str | None = None) -> str:
    """Eingestelltes Modell -> das Modell, das wirklich geladen wird. Bei "auto": mit Grafikkarte das
    beste (large-v3-turbo, gemessen 5,6 % statt 10,4 % Fehler bei small, gleich schnell) - aber nur, wenn
    es schon da ist; sonst das genaueste schon vorhandene kleine Modell, sonst small. Erst die billigen
    Datei-Pruefungen, dann die GPU-Frage (die laedt ctranslate2)."""
    roh = (name or getattr(settings, "whisper_modell", "") or "").strip().lower()
    if roh != AUTO:
        return modell_normalisieren(roh or "base")
    if modell_heruntergeladen("large-v3-turbo") and gpu_bereit(settings):
        return "large-v3-turbo"
    for m in ("small", "base", "tiny"):
        if modell_heruntergeladen(m):
            return m
    return "small"


def standard_umstellen(root, settings) -> bool:
    """Einmalig je Installation: das alte Vorlagen-"small" auf "auto" umstellen (die Vorlage schrieb es
    jedem in die settings.toml, gewaehlt hat es kaum jemand). True = gerade umgestellt. Eine andere
    Einstellung bleibt, und nach dem ersten Mal fasst Nova sie nie wieder an (Marke data/whisper_auto.json)."""
    import json

    if not root:
        return False
    marke = Path(root) / "data" / "whisper_auto.json"
    if marke.exists():
        return False
    alt = (getattr(settings, "whisper_modell", "") or "").strip().lower()
    neu = alt == "small"
    if neu:
        from .config import save_setting, toml_string

        save_setting(root, "voice", "whisper_modell", toml_string(AUTO))
        settings.whisper_modell = AUTO
        logger.info("Transkription: Vorlagen-Modell 'small' auf 'auto' umgestellt (mit Grafikkarte: large-v3-turbo)")
    marke.parent.mkdir(parents=True, exist_ok=True)
    marke.write_text(json.dumps({"vorher": alt, "umgestellt": neu, "zeit": time.time()}), encoding="utf-8")
    return neu


def modell_quelle(modell: str) -> str:
    """Name -> was WhisperModel() bekommt (Kurzname oder Hugging-Face-Repo). Aeltere faster-whisper-
    Versionen kennen den Kurznamen 'large-v3-turbo' noch nicht - darum hier selbst aufloesen."""
    m = modell_normalisieren(modell)
    return _MODELL_QUELLEN.get(m, m)


def modell_fuer_stufe(stufe: str) -> str:
    return WHISPER_STUFEN.get((stufe or "").strip().lower(), "base")


def stufe_fuer_modell(modell: str) -> str:
    """Modellname -> Stufe fuer die Anzeige (drei Stufen; large-v3 zaehlt wie turbo zu 'beste')."""
    m = (modell or "").strip().lower()
    if m == AUTO:
        return "automatisch"
    if m in ("tiny", "base"):
        return "schnell"
    if m.startswith("large") or m in ("turbo", "distil-large-v3"):
        return "beste"
    return "genau"   # small / medium


def _hf_cache() -> Path:
    basis = os.environ.get("HF_HUB_CACHE") or os.environ.get("HUGGINGFACE_HUB_CACHE")
    if basis:
        return Path(basis)
    home = os.environ.get("HF_HOME")
    return (Path(home) if home else Path.home() / ".cache" / "huggingface") / "hub"


def modell_heruntergeladen(modell: str) -> bool:
    """Liegt das Modell schon im Hugging-Face-Cache? (Dann gibt es beim Laden keinen grossen Download.)"""
    quelle = modell_quelle(modell)
    repo = quelle if "/" in quelle else f"Systran/faster-whisper-{quelle}"
    ordner = _hf_cache() / ("models--" + repo.replace("/", "--")) / "snapshots"
    try:
        return any((s / "model.bin").is_file() for s in ordner.iterdir())
    except OSError:
        return False


# -- GPU / CUDA ----------------------------------------------------------------
# CTranslate2 4.x (unter faster-whisper) laedt cuBLAS erst beim ersten Rechnen auf der GPU - per Dateiname
# (LoadLibrary "cublas64_12.dll"). Fehlt es, gibt es keinen Fehler beim Laden, sondern erst beim Erkennen.
# Darum hier vorab pruefen und (falls in einem der bekannten Ordner) mit vollem Pfad vorladen - dann findet
# CTranslate2 die schon geladene DLL, egal was PyInstaller/CUDA_PATH am Suchpfad drehen. Die Windows-
# Ausgabe von ctranslate2 4.9 ist fuer CUDA 12.8 gebaut (RTX 50 nativ), die CUDA-Laufzeit steckt fest drin,
# cuDNN braucht sie nicht mehr (Faltungen rechnet sie selbst). Bleibt: cuBLAS 12 (cublasLt zuerst).
CUDA_DLLS = ("cublasLt64_12.dll", "cublas64_12.dll")
_GPU_STICHWORTE = ("cuda", "cublas", "cudnn", "out of memory", "no kernel image", "gpu", "device")

_zustand = {"gpu_kaputt": "", "cuda_geladen": None, "hinweis": "", "geraet": "", "ladezeit": 0.0}


def cuda_download_ordner() -> Path:
    """Hierhin legt Nova die CUDA-Bibliotheken, wenn sie sie fuer die exe nachlaedt (~/.nova-whisper/cuda)."""
    return Path.home() / ".nova-whisper" / "cuda"


def _cuda_kandidaten() -> list[Path]:
    """Ordner, in denen cuBLAS/cuDNN liegen koennen - in dieser Reihenfolge."""
    ordner = [cuda_download_ordner()]
    try:   # pip-Paket nvidia-cublas-cu12 (Quellcode-Version)
        import importlib.util

        spec = importlib.util.find_spec("nvidia")
        for basis in list(getattr(spec, "submodule_search_locations", None) or []):
            for teil in ("cublas", "cuda_runtime"):
                ordner.append(Path(basis) / teil / "bin")
    except (ImportError, ValueError):
        pass
    cuda_path = os.environ.get("CUDA_PATH")
    if cuda_path:
        ordner.append(Path(cuda_path) / "bin")
    return [o for o in ordner if o.is_dir()]


def _dll_finden(name: str, ordner: list[Path]) -> Path | None:
    for o in ordner:
        p = o / name
        if p.is_file():
            return p
    return None


def cuda_bibliotheken_laden(lader=None) -> tuple[bool, str]:
    """Sucht cuBLAS und laedt es mit vollem Pfad vor (Windows). Gibt (ok, Grund) zurueck und
    merkt sich das Ergebnis fuer den Lauf. 'lader' ist fuer Tests (Standard: ctypes.WinDLL)."""
    if _zustand["cuda_geladen"] is not None and lader is None:
        return bool(_zustand["cuda_geladen"]), _zustand["hinweis"]
    if sys.platform != "win32":
        _zustand["cuda_geladen"] = True     # Linux/Mac: CTranslate2 findet sie selbst (oder meldet sich)
        return True, ""
    ordner = _cuda_kandidaten()
    for o in ordner:
        try:
            os.add_dll_directory(str(o))
        except (OSError, AttributeError):
            pass
    if ordner:   # Abhaengigkeiten der DLLs werden per Name gesucht - dafuer auch PATH
        os.environ["PATH"] = os.pathsep.join([str(o) for o in ordner] + [os.environ.get("PATH", "")])
    if lader is None:
        import ctypes

        lader = ctypes.WinDLL
    fehlt = []
    for name in CUDA_DLLS:
        pfad = _dll_finden(name, ordner)
        try:
            lader(str(pfad) if pfad else name)
        except OSError:
            fehlt.append(name)
    if fehlt:
        grund = ("Fuer die Grafikkarte fehlen die NVIDIA-Bibliotheken (" + ", ".join(fehlt) + "). "
                 "Nova erkennt deshalb auf der CPU - etwas langsamer. Mit '/sprache gpu' laedt Nova sie einmalig.")
        _zustand.update(cuda_geladen=False, hinweis=grund)
        return False, grund
    _zustand.update(cuda_geladen=True, hinweis="")
    return True, ""


# cuBLAS fuer die exe (dort laesst sich nichts per pip nachinstallieren): das offizielle NVIDIA-Paket von PyPI
# (eine .whl ist eine ZIP-Datei) einmalig laden, Pruefsumme pruefen und nur die zwei DLLs + Lizenz behalten.
# NVIDIA erlaubt die Weitergabe dieser DLLs mit einer Anwendung (CUDA-EULA, Anhang A). Version 12.9.2.10 ist
# die neueste mit Windows-Paket (12.9.3 gibt es nur fuer Linux). Stand 11.12.2026.
CUBLAS_WHEEL_URL = ("https://files.pythonhosted.org/packages/20/e2/fc9a0e985249d873150276d5afb02e39a66817fedbf"
                    "1a385724393e505ed/nvidia_cublas_cu12-12.9.2.10-py3-none-win_amd64.whl")
CUBLAS_WHEEL_GROESSE = 553_162_896
CUBLAS_WHEEL_SHA256 = "623f43027d40d44ceadf0043f002bd25cf353e8f13ce90b9a87057019f560661"


def cuda_einrichten(fortschritt=None, urlopen=None) -> tuple[bool, str]:
    """Laedt cuBLAS (~553 MB, einmalig) nach cuda_download_ordner(). Gibt (ok, Meldung)."""
    import zipfile

    from . import ladehelfer

    ordner = cuda_download_ordner()
    if all((ordner / n).is_file() for n in CUDA_DLLS):
        _zustand.update(cuda_geladen=None, gpu_kaputt="")
        return True, "Die GPU-Bibliothek ist schon da."
    paket = ordner / "_nvidia_cublas.whl"
    try:
        ladehelfer.laden(CUBLAS_WHEEL_URL, paket, sha256=CUBLAS_WHEEL_SHA256, groesse=CUBLAS_WHEEL_GROESSE,
                         fortschritt=fortschritt, urlopen=urlopen)
        with zipfile.ZipFile(paket) as z:
            for eintrag in z.namelist():
                name = eintrag.rsplit("/", 1)[-1]
                if name in CUDA_DLLS or (name.lower() == "license.txt" and "dist-info" in eintrag):
                    ziel = ordner / ("NVIDIA-LICENSE.txt" if name.lower() == "license.txt" else name)
                    with z.open(eintrag) as quelle, open(ziel, "wb") as aus:
                        while True:
                            b = quelle.read(1 << 20)
                            if not b:
                                break
                            aus.write(b)
    except (ladehelfer.LadeFehler, zipfile.BadZipFile, OSError) as exc:
        return False, f"Die GPU-Bibliothek liess sich nicht einrichten: {exc}"
    finally:
        paket.unlink(missing_ok=True)
    fehlt = [n for n in CUDA_DLLS if not (ordner / n).is_file()]
    if fehlt:
        return False, "Im NVIDIA-Paket fehlten: " + ", ".join(fehlt)
    _zustand.update(cuda_geladen=None, gpu_kaputt="", hinweis="")   # beim naechsten Mal neu pruefen
    freigeben()
    return True, "Die GPU-Bibliothek ist eingerichtet - Whisper rechnet ab der naechsten Aufnahme auf der Grafikkarte."


_GPU_ANZAHL: list[int] = []
_GPU_RECHENART: list[str] = []


def gpu_anzahl() -> int:
    """Wie viele CUDA-Grafikkarten sieht CTranslate2? 0, wenn keine da ist oder ctranslate2 fehlt.
    Einmal je Lauf gefragt (die Grafikkarte wechselt nicht, und backend() fragt oft)."""
    if _GPU_ANZAHL:
        return _GPU_ANZAHL[0]
    try:
        import ctranslate2  # type: ignore

        n = int(ctranslate2.get_cuda_device_count())
    except Exception:  # noqa: BLE001 - kein ctranslate2, kein Treiber ...
        n = 0
    _GPU_ANZAHL.append(n)
    return n


def geraet_waehlen(settings) -> tuple[str, str]:
    """(device, compute_type) fuer WhisperModel - GPU, wenn sinnvoll und moeglich, sonst CPU."""
    wunsch = (getattr(settings, "whisper_geraet", "auto") or "auto").strip().lower()
    if wunsch == "cpu" or _zustand["gpu_kaputt"]:
        return "cpu", "int8"
    if gpu_anzahl() > 0:
        ok, _grund = cuda_bibliotheken_laden()
        if ok:
            return "cuda", gpu_rechenart()
    elif wunsch in ("gpu", "cuda"):
        _zustand["hinweis"] = "Keine NVIDIA-Grafikkarte gefunden - Nova erkennt auf der CPU."
    return "cpu", "int8"


def gpu_rechenart() -> str:
    """Rechenart auf der Grafikkarte: int8_float16 (Gewichte int8, Rechnen float16). Gemessen am 15.12.2026 auf
    einer RTX 5060 (8 GB) mit dem Testsatz der Phase 1: large-v3-turbo braucht 1,2 statt 2,2 GB Grafikspeicher,
    bei gleicher Genauigkeit (4,8 statt 5,6 % Fehler) und gleichem Tempo (Echtzeitfaktor 0,031 statt 0,035).
    Wichtig neben einem Spiel, das die Karte fast fuellt. Karten ohne int8 (sehr alte) rechnen weiter float16."""
    if _GPU_RECHENART:
        return _GPU_RECHENART[0]
    try:
        import ctranslate2  # type: ignore

        arten = set(ctranslate2.get_supported_compute_types("cuda"))
    except Exception:  # noqa: BLE001
        arten = set()
    art = "int8_float16" if "int8_float16" in arten else "float16"
    _GPU_RECHENART.append(art)
    return art


def gpu_bereit(settings) -> bool:
    """Laeuft (oder liefe) Whisper jetzt auf der Grafikkarte? Ohne Modell zu laden."""
    return geraet_waehlen(settings)[0] == "cuda"


def ist_gpu_fehler(exc: BaseException) -> bool:
    text = f"{type(exc).__name__} {exc}".lower()
    return any(w in text for w in _GPU_STICHWORTE)


# -- Das geteilte Modell -------------------------------------------------------
_LOCK = threading.Lock()
_cache: dict = {}      # hoechstens EIN Modell zur Zeit: {"schluessel": (name, device, ct), "modell": ...}


def _laden(name: str, device: str, compute_type: str, fabrik=None):
    if fabrik is None:
        from faster_whisper import WhisperModel  # type: ignore

        fabrik = WhisperModel
    return fabrik(modell_quelle(name), device=device, compute_type=compute_type)


def modell_holen(settings, name: str | None = None, fabrik=None):
    """Das (geteilte) WhisperModel fuer die Einstellungen - laedt es beim ersten Mal. Gibt (modell, device).
    Wirft, wenn faster-whisper fehlt oder das Modell auch auf der CPU nicht ladbar ist."""
    wunsch, name = name, modell_name(settings, name)
    device, ct = geraet_waehlen(settings)
    schluessel = (name, device, ct)
    with _LOCK:
        if _cache.get("schluessel") == schluessel:
            return _cache["modell"], device
        _cache.clear()                     # altes Modell freigeben (RAM / Grafikspeicher)
        start = time.monotonic()
        try:
            modell = _laden(name, device, ct, fabrik)
        except Exception as exc:  # noqa: BLE001
            if device != "cuda":
                raise
            logger.warning("Whisper auf der GPU nicht ladbar (%s) - nehme die CPU", exc)
            _zustand["gpu_kaputt"] = f"{type(exc).__name__}: {exc}"[:300]
            device, ct = "cpu", "int8"
            name = modell_name(settings, wunsch)   # "auto": auf der CPU nicht turbo, sondern small (viel schneller)
            schluessel = (name, device, ct)
            modell = _laden(name, device, ct, fabrik)
        _zustand["ladezeit"] = round(time.monotonic() - start, 2)
        _zustand["geraet"] = device
        _cache.update(schluessel=schluessel, modell=modell)
        logger.info("Whisper '%s' geladen auf %s (%s) in %.1f s", name, device, ct, _zustand["ladezeit"])
        return modell, device


def modell_geladen(settings) -> bool:
    """Ist das passende Modell schon im Speicher? (Dann antwortet die Erkennung ohne Ladezeit.)"""
    name = modell_name(settings)
    schluessel = _cache.get("schluessel")
    return bool(schluessel) and schluessel[0] == name


def vorladen(settings, fabrik=None) -> threading.Thread | None:
    """Laedt das Modell im Hintergrund vor (z.B. beim Start des Sprachmodus). Ohne faster-whisper: nichts."""
    if modell_geladen(settings):
        return None
    try:
        import importlib.util

        if fabrik is None and importlib.util.find_spec("faster_whisper") is None:
            return None
    except (ImportError, ValueError):
        return None

    def arbeit():
        try:
            modell_holen(settings, fabrik=fabrik)
        except Exception as exc:  # noqa: BLE001
            logger.info("Whisper-Vorladen ging nicht: %s", exc)

    t = threading.Thread(target=arbeit, name="whisper-vorladen", daemon=True)
    t.start()
    return t


def _ordner_bytes(ordner: Path) -> int:
    try:
        return sum(p.stat().st_size for p in ordner.iterdir() if p.is_file())
    except OSError:
        return 0


def modell_vorbereiten(settings, fortschritt=None, fabrik=None) -> tuple[bool, str]:
    """Laedt (und laedt herunter) das eingestellte Modell und meldet dabei den Download-Fortschritt - gemessen
    an der wachsenden Datei im Hugging-Face-Cache. Blockiert bis fertig. Gibt (ok, Meldung)."""
    name = modell_name(settings)
    quelle = modell_quelle(name)
    repo = quelle if "/" in quelle else f"Systran/faster-whisper-{quelle}"
    blobs = _hf_cache() / ("models--" + repo.replace("/", "--")) / "blobs"
    gesamt = MODELL_MB.get(name, 0) * 1_000_000
    fertig = threading.Event()
    fehler: list = []
    ergebnis: list = []

    def arbeit():
        try:
            ergebnis.append(modell_holen(settings, fabrik=fabrik)[1])
        except Exception as exc:  # noqa: BLE001
            fehler.append(exc)
        finally:
            fertig.set()

    threading.Thread(target=arbeit, name="whisper-laden", daemon=True).start()
    while not fertig.wait(1.0):
        if fortschritt and gesamt:
            fortschritt(name, min(_ordner_bytes(blobs), gesamt), gesamt)
    if fehler:
        return False, f"Whisper '{name}' liess sich nicht laden: {fehler[0]}"
    wo = "auf der Grafikkarte" if ergebnis and ergebnis[0] == "cuda" else "auf der CPU"
    return True, f"Whisper '{name}' ist bereit ({wo}, geladen in {_zustand['ladezeit']:.1f} s)."


def status(settings) -> dict:
    """Alles fuer '/sprache gpu' und die Anzeige: Grafikkarte, Bibliothek, Geraet, Modell."""
    n = gpu_anzahl()
    libs_ok = cuda_bibliotheken_laden()[0] if n else False
    name = modell_name(settings)
    return {"gpus": n, "cuda_bibliothek": libs_ok, "geraet_wunsch": getattr(settings, "whisper_geraet", "auto"),
            "geraet": geraet_waehlen(settings)[0], "modell": name, "stufe": stufe_fuer_modell(name),
            "einstellung": (getattr(settings, "whisper_modell", "") or "base").strip().lower(),
            "modell_da": modell_heruntergeladen(name), "modell_mb": MODELL_MB.get(name, 0),
            "cuda_mb": round(CUBLAS_WHEEL_GROESSE / 1_000_000), **zustand()}


def freigeben() -> None:
    """Modell aus dem Speicher werfen (z.B. nach einem Wechsel der Stufe)."""
    with _LOCK:
        _cache.clear()


def zustand() -> dict:
    """Fuer Anzeige/Diagnose: wo laeuft Whisper, warum ggf. nicht auf der GPU."""
    return {"geraet": _zustand["geraet"], "gpu_problem": _zustand["gpu_kaputt"] or _zustand["hinweis"],
            "ladezeit": _zustand["ladezeit"],
            "geladen": (_cache.get("schluessel") or ("", "", ""))[0]}


# -- Namen und Fachwoerter -----------------------------------------------------
def hotwords(root=None, ki_name: str = "Nova") -> str:
    """Namen, die Whisper sicher richtig schreiben soll: KI-Name + Spitzname des Nutzers.

    Steht nur EIN Name da, bekommt er einen Punkt. faster-whisper setzt die hotwords als "vorigen Text" vor
    jedes Stueck - ein einzelnes Wort ohne Satzzeichen bringt large-v3-turbo aus dem Tritt. Gemessen am
    15.12.2026 (RTX 5060, Testsatz der Phase 1): "Nova" -> 37,9 % Fehler (Wiederholungen wie "sprach sprach
    sprach", abgebrochene Saetze, 3x langsamer), "Nova." -> 5,2 %, "Nova, Chef" -> 4,8 %, ohne -> 5,6 %."""
    namen: list[str] = []
    for n in (ki_name or "Nova", _spitzname(root)):
        n = " ".join(str(n or "").split())[:40]
        if n and n.lower() not in (x.lower() for x in namen):
            namen.append(n)
    text = ", ".join(namen)
    return text + "." if len(namen) == 1 and not text.endswith((".", "!", "?")) else text


def _spitzname(root) -> str:
    if not root:
        return ""
    try:
        from . import telemetrie

        return telemetrie.spitzname(root)
    except Exception:  # noqa: BLE001
        return ""


def initial_prompt(root=None) -> str | None:
    """Gelernte Begriffe als Schreib-Vorbild fuer Whisper (oder None)."""
    if not root:
        return None
    try:
        from . import sprachkorrektur

        return sprachkorrektur.vokabular(root) or None
    except Exception:  # noqa: BLE001
        return None


# -- Erkennen ------------------------------------------------------------------
def _transcribe_kwargs(settings, prompt, hot) -> dict:
    return {
        "language": (getattr(settings, "sprache", "") or "de"),
        "vad_filter": True,                                   # Stille/Rauschen ueberspringen
        "vad_parameters": {"min_silence_duration_ms": 500},
        "beam_size": 5,
        "condition_on_previous_text": False,                  # kurze Saetze: keine Wiederhol-Schleifen
        "initial_prompt": prompt,
        "hotwords": hot or None,
    }


def _einmal(modell, audio, kw: dict) -> str:
    try:
        segmente, _info = modell.transcribe(audio, **kw)
    except TypeError:
        # aelteres faster-whisper ohne 'hotwords': die Namen dann in den initial_prompt
        hot = kw.pop("hotwords", None)
        if hot:
            kw["initial_prompt"] = ", ".join(x for x in (kw.get("initial_prompt"), hot) if x)
        segmente, _info = modell.transcribe(audio, **kw)
    # Achtung: segmente ist ein Generator - erst hier rechnet Whisper wirklich (GPU-Fehler kommen HIER).
    return " ".join((s.text or "").strip() for s in segmente).strip()


def transkribieren(audio, settings, root=None, ki_name: str = "Nova", fabrik=None) -> str:
    """Audio (float32-Array 16 kHz, mono) -> Text, mit dem geteilten Modell. GPU-Fehler -> einmal auf
    der CPU wiederholen (und fuer diesen Lauf bei der CPU bleiben)."""
    kw = _transcribe_kwargs(settings, initial_prompt(root), hotwords(root, ki_name))
    modell, device = modell_holen(settings, fabrik=fabrik)
    try:
        return _einmal(modell, audio, dict(kw))
    except Exception as exc:  # noqa: BLE001
        if device != "cuda" or not ist_gpu_fehler(exc):
            raise
        logger.warning("Whisper-GPU-Fehler (%s) - wiederhole auf der CPU", exc)
        _zustand["gpu_kaputt"] = f"{type(exc).__name__}: {exc}"[:300]
        freigeben()
        modell, _device = modell_holen(settings, fabrik=fabrik)
        return _einmal(modell, audio, dict(kw))


def _zuruecksetzen_fuer_tests() -> None:
    freigeben()
    _GPU_ANZAHL.clear()
    _GPU_RECHENART.clear()
    _zustand.update(gpu_kaputt="", cuda_geladen=None, hinweis="", geraet="", ladezeit=0.0)
