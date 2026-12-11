"""Lokale Stimme (offline, ohne Schluessel) - Stufe A: Chatterbox, mit Rueckfall auf Piper/Windows.

Die Option "lokal" in der Stimmen-Auswahl waehlt automatisch die beste verfuegbare Stufe:
  A) **Chatterbox Multilingual V3** (Resemble AI, MIT) - beste Qualitaet, braucht eine GPU (CUDA) und
     einen einmaligen Modell-Download (~1,0 GB). Paket: chatterbox-tts (PyPI). Modell von Hugging Face
     (ResembleAI/chatterbox). Ein Wasserzeichen ist im Modell eingebaut (Perth) - bleibt an.
  B) **Piper** (VITS, CPU) - laeuft auf jedem Rechner, kleiner Download (~60 MB). Bereits in voice.py.
  C) **Windows-Stimme** ("frei") - letzter Rueckfall, nie Stille.

WICHTIG - andere Klangfarbe als "James"/Packstart, KEIN Klonen fremder Stimmen:
  Wir uebernehmen NICHT das Stimmpaket von packstart.de (fremde Referenzaufnahme, fremde Trainingsleistung).
  Stattdessen nutzt Nova die EINGEBAUTE Standardstimme von Chatterbox (kein `audio_prompt_path`). Das ist
  von sich aus eine andere Klangfarbe als Packstarts "Uncle-Fu"-Klon und braucht keine fremde Referenz-WAV.
  Wer spaeter eine EIGENE, frei lizenzierte Referenz-WAV nutzen will, legt sie als `referenz.wav` in den
  Stimmen-Ordner (unten) und traegt Lizenz + SHA-256 in `referenz-lizenz.txt` daneben ein - dann nimmt Nova
  sie als Stimmvorlage. Ohne diese Datei bleibt es bei der neutralen, kuenstlichen Standardstimme.

Integritaet: Nach dem ersten Download wird je Datei die echte SHA-256 berechnet und in `manifest-nova.json`
abgelegt (Groesse + SHA-256 + aufgeloeste Revision). Vor jedem Laden wird dagegen geprueft - stimmt etwas
nicht, wird nicht geladen (Rueckfall auf Piper/frei). Die Modelle liegen NICHT im Repo, nur dieser Loader.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .logging_setup import get_logger

logger = get_logger()

# Hugging-Face-Quelle fuer Chatterbox Multilingual V3 (MIT-Lizenz). Revision bewusst auf "main";
# nach dem ersten Download merkt sich `manifest-nova.json` die aufgeloeste Revision + die echten Hashes,
# gegen die kuenftig geprueft wird (vertrauen-bei-erstem-Gebrauch, danach fest).
CHATTERBOX_REPO = "ResembleAI/chatterbox"
CHATTERBOX_REVISION = "main"
CHATTERBOX_SPRACHE_STANDARD = "de"          # Chatterbox-language_id; Nova ist deutschsprachig
CHATTERBOX_UNGEFAEHR_MB = 1024              # ~1,0 GB fuer die Fortschritts-/Hinweis-Anzeige
PIPER_UNGEFAEHR_MB = 60

_MANIFEST_NAME = "manifest-nova.json"
_REFERENZ_NAME = "referenz.wav"             # optionale eigene, frei lizenzierte Stimmvorlage
_PAKETE = ["chatterbox-tts"]


def stimme_dir() -> Path:
    """Basis-Ordner fuer lokale Stimm-Modelle (wie .nova-kokoro/.nova-piper: im Home, ueberlebt Updates,
    liegt NICHT im Repo). Entspricht dem im Auftrag gemeinten `data/stimme/`."""
    return Path.home() / ".nova-stimme"


def chatterbox_dir() -> Path:
    return stimme_dir() / "chatterbox"


def referenz_wav() -> Path | None:
    """Eigene, frei lizenzierte Referenz-WAV, falls der Nutzer eine hinterlegt hat (sonst None ->
    neutrale Standardstimme)."""
    pfad = stimme_dir() / _REFERENZ_NAME
    return pfad if pfad.is_file() else None


# -- Paket-/Geraete-Erkennung --------------------------------------------------
def _importierbar(name: str) -> bool:
    import importlib.util

    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def chatterbox_paket_da() -> bool:
    """Ist das Paket 'chatterbox-tts' (+ torch) installiert?"""
    return _importierbar("chatterbox") and _importierbar("torch")


_GPU_GEMERKT: list[bool] = []


def gpu_da() -> bool:
    """Gibt es eine nutzbare CUDA-GPU? Chatterbox ist ohne GPU in der Praxis zu langsam - dann Stufe B.
    Einmal je Lauf geprueft und gemerkt: torch zu laden dauert 1-2 s, und das lag sonst vor jeder ersten
    Antwort (Oberflaechen-Zustand -> Stimmen-Auswahl). Die Grafikkarte wechselt im Lauf nicht."""
    if _GPU_GEMERKT:
        return _GPU_GEMERKT[0]
    ergebnis = False
    if _importierbar("torch"):
        try:
            import torch

            ergebnis = bool(torch.cuda.is_available())
        except Exception as exc:  # noqa: BLE001
            logger.debug("GPU-Pruefung ging nicht: %s", exc)
    _GPU_GEMERKT.append(ergebnis)
    return ergebnis


# -- Integritaet (echte SHA-256, kein geratener Hash) --------------------------
def sha256_datei(pfad: Path) -> str:
    h = hashlib.sha256()
    with open(pfad, "rb") as f:
        for brocken in iter(lambda: f.read(1 << 20), b""):
            h.update(brocken)
    return h.hexdigest()


_MODELL_ENDUNGEN = (".safetensors", ".ckpt", ".pt", ".pth", ".bin", ".json", ".model")


def _modell_dateien(ordner: Path) -> list[Path]:
    """Alle relevanten Modell-Dateien im Ordner (ohne unser eigenes Manifest)."""
    if not ordner.is_dir():
        return []
    return sorted(p for p in ordner.rglob("*")
                  if p.is_file() and p.name != _MANIFEST_NAME and p.suffix.lower() in _MODELL_ENDUNGEN)


def manifest_schreiben(ordner: Path, revision: str, dateien: list[Path]) -> dict:
    """Nach dem Download: echte Hashes + Groessen je Datei festhalten (relativ zum Ordner)."""
    eintraege = []
    for p in dateien:
        eintraege.append({"name": p.relative_to(ordner).as_posix(),
                          "groesse": p.stat().st_size, "sha256": sha256_datei(p)})
    manifest = {"repo": CHATTERBOX_REPO, "revision": revision, "dateien": eintraege}
    (ordner / _MANIFEST_NAME).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def manifest_lesen(ordner: Path) -> dict | None:
    pfad = ordner / _MANIFEST_NAME
    if not pfad.is_file():
        return None
    try:
        return json.loads(pfad.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None


def pruefe_manifest(ordner: Path) -> tuple[bool, str]:
    """Vor dem Laden: jede im Manifest genannte Datei muss da sein und per SHA-256 passen."""
    manifest = manifest_lesen(ordner)
    if not manifest or not manifest.get("dateien"):
        return False, "Kein Manifest - Modell ist nicht (vollstaendig) heruntergeladen."
    for e in manifest["dateien"]:
        p = ordner / e["name"]
        if not p.is_file():
            return False, f"Datei fehlt: {e['name']}"
        if p.stat().st_size != e.get("groesse"):
            return False, f"Groesse passt nicht: {e['name']}"
        if sha256_datei(p) != e.get("sha256"):
            return False, f"Pruefsumme passt nicht (moeglich beschaedigt): {e['name']}"
    return True, "ok"


def chatterbox_modell_da() -> bool:
    """Modell vorhanden UND integer (Manifest + Hashes passen)?"""
    return pruefe_manifest(chatterbox_dir())[0]


def chatterbox_bereit() -> bool:
    """Stufe A nutzbar: Paket + GPU + gepruefte Modelldateien."""
    return chatterbox_paket_da() and gpu_da() and chatterbox_modell_da()


# -- Beste Stufe (A -> B -> C) -------------------------------------------------
def piper_bereit() -> bool:
    try:
        from . import voice as voicemod

        return bool(voicemod.piper_verfuegbar())
    except Exception as exc:  # noqa: BLE001
        logger.debug("Piper-Pruefung ging nicht: %s", exc)
        return False


def beste_stufe() -> str:
    """'chatterbox' (A) wenn bereit, sonst 'piper' (B) wenn bereit, sonst 'frei' (C)."""
    if chatterbox_bereit():
        return "chatterbox"
    if piper_bereit():
        return "piper"
    return "frei"


def stufen_status() -> dict:
    """Fuer die Oberflaeche: welche Stufe wie weit ist (ohne schwere Importe/Downloads)."""
    cb_paket = chatterbox_paket_da()
    cb_gpu = gpu_da() if cb_paket else False   # ohne Chatterbox egal - torch nicht laden
    cb_modell = chatterbox_modell_da()
    return {
        "beste": beste_stufe(),
        "chatterbox": {"paket": cb_paket, "gpu": cb_gpu, "modell": cb_modell,
                       "bereit": cb_paket and cb_gpu and cb_modell,
                       "ungefaehr_mb": CHATTERBOX_UNGEFAEHR_MB,
                       "eigene_referenz": referenz_wav() is not None},
        "piper": {"bereit": piper_bereit(), "ungefaehr_mb": PIPER_UNGEFAEHR_MB},
        "frei": {"bereit": True},
    }


# -- Herunterladen (einmalig) --------------------------------------------------
def lade_chatterbox(fortschritt=None, snapshot=None) -> tuple[bool, str]:
    """Laedt die Chatterbox-Modelldateien einmalig herunter (nach chatterbox_dir()) und schreibt das
    Integritaets-Manifest. `snapshot` ist fuer Tests injizierbar: (repo, revision, local_dir) -> local_dir.
    `fortschritt(name, geladen, gesamt)` fuer die Anzeige (best effort)."""
    ordner = chatterbox_dir()
    ordner.mkdir(parents=True, exist_ok=True)
    revision = CHATTERBOX_REVISION
    try:
        if snapshot is not None:
            snapshot(CHATTERBOX_REPO, revision, str(ordner))
        else:
            from huggingface_hub import snapshot_download

            snapshot_download(repo_id=CHATTERBOX_REPO, revision=revision, local_dir=str(ordner),
                              local_dir_use_symlinks=False)
    except ImportError:
        return False, ("Fuer den Modell-Download fehlt 'huggingface_hub'. Es wird mit 'chatterbox-tts' "
                       "zusammen installiert - bitte zuerst die lokale Stimme installieren.")
    except Exception as exc:  # noqa: BLE001
        return False, f"Download der lokalen Stimme ging nicht: {exc}"

    dateien = _modell_dateien(ordner)
    if not dateien:
        return False, "Nach dem Download fehlen die Modelldateien."
    if fortschritt:
        gesamt = len(dateien)
        for i, p in enumerate(dateien, 1):
            fortschritt(p.name, i, gesamt)   # Hash-Phase als Fortschritt (Datei fuer Datei)
    manifest_schreiben(ordner, revision, dateien)
    return True, "Die lokale Stimme (Chatterbox) ist eingerichtet - stell die Stimme um mit: /stimme lokal"


def installiere(run=None, fortschritt=None, snapshot=None) -> tuple[bool, str]:
    """Richtet Stufe A komplett ein: Paket 'chatterbox-tts' per pip + Modell-Download. In der fertigen
    KI.exe laesst sich nichts nachinstallieren - dann ehrlicher Hinweis + Rueckfall auf Piper/frei."""
    import subprocess
    import sys

    if not chatterbox_paket_da():
        if getattr(sys, "frozen", False):
            return False, ("Die beste lokale Stimme (Chatterbox) laesst sich in der fertigen KI.exe nicht "
                           "nachinstallieren. Nova nutzt so lange die leichte lokale Stimme (Piper) oder die "
                           "freie Computerstimme - beide laufen ohne Zusatz-Download.")
        run = run or (lambda cmd: subprocess.run(cmd, capture_output=True, text=True, errors="replace"))
        res = run([sys.executable, "-m", "pip", "install", *_PAKETE])
        if getattr(res, "returncode", 1) != 0:
            return False, "Konnte 'chatterbox-tts' nicht installieren: " + (getattr(res, "stderr", "") or "")[-400:]
    if not gpu_da():
        # Paket evtl. da, aber keine GPU: Stufe A bliebe zu langsam - ehrlich sagen, Piper nehmen.
        return False, ("Fuer die beste lokale Stimme (Chatterbox) braucht es eine Grafikkarte (GPU/CUDA). "
                       "Auf diesem Rechner ist keine nutzbare GPU zu finden - Nova nimmt die leichte lokale "
                       "Stimme (Piper) oder die freie Computerstimme.")
    return lade_chatterbox(fortschritt=fortschritt, snapshot=snapshot)
