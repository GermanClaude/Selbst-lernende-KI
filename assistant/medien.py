"""Medien-Werkzeuge fuer den Charakter "Filmemacher".

Kann:
  - UMWANDELN: jede lokale Video-/Audiodatei ODER (fast) jedes Video von jeder Plattform
    (ueber yt-dlp) nach mp3 oder mp4 (oder weitere Formate).
  - SCHNEIDEN: mehrere Clips aus einem Ordner der Reihe nach zu einem Video zusammenfuegen,
    optional vorne/hinten kuerzen.
  - TONSPUR: Ton aus einem Video ziehen (nur Ton), den Ton entfernen (stumm) oder versuchen,
    die Stimme/Gesang herauszurechnen (Karaoke, Mitten-Abzug).

Technik: ffmpeg (ueber das Extra "imageio-ffmpeg" bereitgestellt) und yt-dlp. Beide sind
OPTIONALE Extras wie die anderen Nova-Zusatzfunktionen - fehlen sie, gibt es einen freundlichen
Hinweis zum Nachinstallieren (oder Nova installiert sie auf Wunsch selbst).

Aufgeteilt in REINE Logik (Format-Normalisierung, ffmpeg-/yt-dlp-Argumente bauen - gut testbar)
und duenne Ausfuehrungs-Funktionen (rufen ffmpeg/yt-dlp wirklich auf).
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path


class MedienFehler(Exception):
    """Etwas an einer Medien-Aktion ging schief (verstaendlicher Text fuer den Menschen)."""


VIDEO_ENDUNGEN = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".flv", ".wmv", ".m4v",
                  ".mpg", ".mpeg", ".ts", ".3gp", ".ogv"}
AUDIO_ENDUNGEN = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wma"}
AUDIO_FORMATE = {"mp3", "wav", "m4a", "aac", "flac", "ogg", "opus"}
VIDEO_FORMATE = {"mp4", "mkv", "mov", "webm", "avi", "m4v"}

INSTALL_HINWEIS = ("Dafuer fehlen die Medien-Werkzeuge (ffmpeg + yt-dlp). Einmalig einrichten mit:\n"
                   "    pip install imageio-ffmpeg yt-dlp\n"
                   "oder sag mir einfach 'Filmemacher einrichten', dann hole ich sie selbst.")


# ------------------------------------------------------------------ reine Logik

def ist_link(quelle: str) -> bool:
    """True, wenn die Quelle ein Web-Link ist (dann uebernimmt yt-dlp)."""
    return bool(re.match(r"\s*https?://", quelle or "", re.IGNORECASE))


def norm_format(fmt: str, standard: str = "mp4") -> str:
    """Formatwunsch auf eine Dateiendung normalisieren.

    'MP3', ' .mp3 ', 'audio', 'ton', 'musik' -> 'mp3';
    'video', '' -> standard (mp4). Unbekanntes bleibt unveraendert (ffmpeg entscheidet)."""
    f = (fmt or "").strip().lower().lstrip(".")
    if f in ("audio", "ton", "nur ton", "nur-ton", "musik", "sound"):
        return "mp3"
    if f in ("video", "film", ""):
        return standard
    return f


def ist_audio_format(fmt: str) -> bool:
    return norm_format(fmt) in AUDIO_FORMATE


def ist_video_datei(pfad) -> bool:
    return Path(pfad).suffix.lower() in VIDEO_ENDUNGEN


def audio_codec_args(endung: str) -> list[str]:
    """ffmpeg-Audio-Argumente je Zielformat (reine Audiospur, ohne Video)."""
    e = endung.lower().lstrip(".")
    if e == "mp3":
        return ["-vn", "-c:a", "libmp3lame", "-q:a", "2"]
    if e == "wav":
        return ["-vn", "-c:a", "pcm_s16le"]
    if e in ("m4a", "aac"):
        return ["-vn", "-c:a", "aac", "-b:a", "192k"]
    if e == "flac":
        return ["-vn", "-c:a", "flac"]
    if e in ("ogg", "opus"):
        return ["-vn", "-c:a", "libopus" if e == "opus" else "libvorbis", "-b:a", "160k"]
    return ["-vn"]  # Unbekannt: ffmpeg nach Endung raten lassen


def umwandeln_args(ffmpeg: str, quelle: str, ziel: str) -> list[str]:
    """Baut den ffmpeg-Aufruf, um eine lokale Datei in ein anderes Format zu wandeln."""
    endung = Path(ziel).suffix.lower().lstrip(".")
    if endung in AUDIO_FORMATE:
        return [ffmpeg, "-y", "-i", quelle, *audio_codec_args(endung), ziel]
    # Video-Ziel: breit abspielbar kodieren (H.264/AAC, yuv420p)
    return [ffmpeg, "-y", "-i", quelle, "-c:v", "libx264", "-crf", "20", "-preset", "medium",
            "-c:a", "aac", "-b:a", "192k", "-pix_fmt", "yuv420p", "-movflags", "+faststart", ziel]


def concat_liste(dateien) -> str:
    """Inhalt der ffmpeg-concat-Listendatei ('file ...'-Zeilen). Pfade mit ' werden escaped."""
    zeilen = []
    for d in dateien:
        p = str(Path(d).resolve()).replace("'", "'\\''")
        zeilen.append(f"file '{p}'")
    return "\n".join(zeilen) + "\n"


def concat_args(ffmpeg: str, listen_datei: str, ziel: str) -> list[str]:
    """Clips der Reihe nach zu einem Video zusammenfuegen (neu kodiert = robust bei Mischformaten)."""
    return [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", listen_datei,
            "-c:v", "libx264", "-crf", "20", "-preset", "medium",
            "-c:a", "aac", "-b:a", "192k", "-pix_fmt", "yuv420p", "-movflags", "+faststart", ziel]


def trim_args(ffmpeg: str, quelle: str, ziel: str, start: str = "", ende: str = "") -> list[str]:
    """Einen Clip vorne/hinten kuerzen. start/ende als Sekunden oder 'HH:MM:SS'."""
    args = [ffmpeg, "-y"]
    if start:
        args += ["-ss", str(start)]
    if ende:
        args += ["-to", str(ende)]
    args += ["-i", quelle, "-c:v", "libx264", "-crf", "20", "-preset", "medium",
             "-c:a", "aac", "-b:a", "192k", "-pix_fmt", "yuv420p", "-movflags", "+faststart", ziel]
    return args


def ton_entfernen_args(ffmpeg: str, quelle: str, ziel: str) -> list[str]:
    """Video ohne Ton (stumm) - Bild bleibt unveraendert (Stream-Kopie)."""
    return [ffmpeg, "-y", "-i", quelle, "-c:v", "copy", "-an", ziel]


def stimme_entfernen_args(ffmpeg: str, quelle: str, ziel: str) -> list[str]:
    """Versucht, Gesang/Stimme aus der Mitte herauszurechnen (Karaoke-Trick, Stereo noetig)."""
    return [ffmpeg, "-y", "-i", quelle, "-af", "pan=stereo|c0=c0-c1|c1=c1-c0", ziel]


def ytdlp_optionen(ziel_format: str, outtmpl: str, ffmpeg_ordner: str | None = None) -> dict:
    """yt-dlp-Optionen fuer den Download + Umwandlung nach mp3/mp4 (reine Logik, keine Netzaktion)."""
    fmt = norm_format(ziel_format)
    opts: dict = {"outtmpl": outtmpl, "noplaylist": True, "quiet": True, "no_warnings": True}
    if ffmpeg_ordner:
        opts["ffmpeg_location"] = ffmpeg_ordner
    if fmt in AUDIO_FORMATE:
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [{"key": "FFmpegExtractAudio",
                                   "preferredcodec": fmt,
                                   "preferredquality": "192"}]
    else:
        opts["format"] = "bestvideo*+bestaudio/best"
        opts["merge_output_format"] = fmt if fmt in VIDEO_FORMATE else "mp4"
    return opts


def sortiere_clips(dateien):
    """Clips in natuerlicher Reihenfolge (teil2 vor teil10) nach Dateiname sortieren."""
    def schluessel(p):
        name = Path(p).name.lower()
        return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", name)]
    return sorted(dateien, key=schluessel)


def videos_im_ordner(ordner) -> list[str]:
    """Alle Videodateien eines Ordners in natuerlicher Reihenfolge."""
    p = Path(ordner)
    gefunden = [str(f) for f in p.iterdir() if f.is_file() and f.suffix.lower() in VIDEO_ENDUNGEN]
    return sortiere_clips(gefunden)


# ------------------------------------------------------------ Bereitstellung

def finde_ffmpeg() -> str | None:
    """Pfad zu ffmpeg finden: PATH zuerst, sonst das von imageio-ffmpeg bereitgestellte Binary."""
    p = shutil.which("ffmpeg")
    if p:
        return p
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).exists():
            return exe
    except Exception:  # noqa: BLE001 - Extra fehlt / Download nicht moeglich
        pass
    return None


def hat_ytdlp() -> bool:
    try:
        import yt_dlp  # noqa: F401
        return True
    except Exception:  # noqa: BLE001
        return False


def werkzeuge_bereit() -> tuple[bool, str]:
    """(bereit, hinweis). bereit=True, wenn ffmpeg UND yt-dlp verfuegbar sind."""
    fehlt = []
    if finde_ffmpeg() is None:
        fehlt.append("ffmpeg")
    if not hat_ytdlp():
        fehlt.append("yt-dlp")
    if fehlt:
        return False, INSTALL_HINWEIS
    return True, ""


def installiere(pip_runner=None) -> tuple[bool, str]:
    """Installiert die Medien-Extras (imageio-ffmpeg + yt-dlp) per pip, on demand.

    pip_runner(list_of_args) ist fuer Tests injizierbar; Standard ruft wirklich pip auf."""
    def standard(args):
        return subprocess.run([sys.executable, "-m", "pip", "install", *args],
                              capture_output=True, text=True, errors="replace")
    runner = pip_runner or standard
    r = runner(["imageio-ffmpeg", "yt-dlp"])
    ok = getattr(r, "returncode", 1) == 0
    if ok:
        return True, "Die Medien-Werkzeuge (ffmpeg + yt-dlp) sind jetzt eingerichtet."
    text = (getattr(r, "stderr", "") or getattr(r, "stdout", "") or "").strip()
    return False, "Das Einrichten der Medien-Werkzeuge ging schief:\n" + text[-800:]


# ------------------------------------------------------------ Ausfuehrung

def _lauf(args: list[str], was: str) -> None:
    """ffmpeg/Hilfsprogramm aufrufen und bei Fehler verstaendlich melden."""
    from .leise import KEIN_FENSTER
    try:
        r = subprocess.run(args, capture_output=True, text=True, errors="replace", creationflags=KEIN_FENSTER)
    except FileNotFoundError:
        raise MedienFehler("Ich finde ffmpeg nicht. " + INSTALL_HINWEIS)
    if r.returncode != 0:
        tail = (r.stderr or r.stdout or "").strip()[-700:]
        raise MedienFehler(f"{was} ist schiefgegangen:\n{tail}")


def umwandeln(quelle: str, ziel: str) -> str:
    """Lokale Datei `quelle` nach `ziel` (Pfad mit Zielendung) umwandeln. Gibt den Zielpfad zurueck."""
    ffmpeg = finde_ffmpeg()
    if ffmpeg is None:
        raise MedienFehler("Fuer das Umwandeln fehlt ffmpeg. " + INSTALL_HINWEIS)
    Path(ziel).parent.mkdir(parents=True, exist_ok=True)
    _lauf(umwandeln_args(ffmpeg, quelle, ziel), "Das Umwandeln")
    return ziel


def herunterladen(link: str, ziel_format: str, ordner) -> str:
    """Video/Audio von einem Link holen und nach mp3/mp4 (o.a.) wandeln. Gibt den Dateipfad zurueck."""
    if not hat_ytdlp():
        raise MedienFehler("Zum Laden von einem Link fehlt yt-dlp. " + INSTALL_HINWEIS)
    import yt_dlp

    ordner = Path(ordner)
    ordner.mkdir(parents=True, exist_ok=True)
    ffmpeg = finde_ffmpeg()
    ffmpeg_ordner = str(Path(ffmpeg).parent) if ffmpeg else None
    outtmpl = str(ordner / "%(title).80s.%(ext)s")
    opts = ytdlp_optionen(ziel_format, outtmpl, ffmpeg_ordner)
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(link, download=True)
            pfad = ydl.prepare_filename(info)
    except Exception as exc:  # noqa: BLE001 - yt-dlp-Fehler verstaendlich machen
        raise MedienFehler("Das Laden von dem Link hat nicht geklappt. Moeglich: die Seite ist "
                            "kopiergeschuetzt (z.B. Netflix/Disney+) oder nicht unterstuetzt. "
                            f"Details: {str(exc)[-400:]}")
    # Bei Audio-Nachbearbeitung heisst die Enddatei anders als prepare_filename
    fmt = norm_format(ziel_format)
    endpfad = Path(pfad)
    if fmt in AUDIO_FORMATE:
        endpfad = endpfad.with_suffix("." + fmt)
    if not endpfad.exists() and Path(pfad).exists():
        endpfad = Path(pfad)
    return str(endpfad)


def zusammenschneiden(dateien, ziel: str, arbeits_ordner=None) -> str:
    """Clips der Reihe nach zu einem Video `ziel` zusammenfuegen. Gibt den Zielpfad zurueck."""
    ffmpeg = finde_ffmpeg()
    if ffmpeg is None:
        raise MedienFehler("Fuer das Zusammenschneiden fehlt ffmpeg. " + INSTALL_HINWEIS)
    dateien = list(dateien)
    if not dateien:
        raise MedienFehler("Ich habe keine Videodateien zum Zusammenschneiden gefunden.")
    ziel_p = Path(ziel)
    ziel_p.parent.mkdir(parents=True, exist_ok=True)
    ordner = Path(arbeits_ordner or ziel_p.parent)
    listen_datei = ordner / "_nova_concat.txt"
    listen_datei.write_text(concat_liste(dateien), encoding="utf-8")
    try:
        _lauf(concat_args(ffmpeg, str(listen_datei), ziel), "Das Zusammenschneiden")
    finally:
        try:
            listen_datei.unlink()
        except OSError:
            pass
    return ziel


def trimmen(quelle: str, ziel: str, start: str = "", ende: str = "") -> str:
    """Einen Clip vorne/hinten feiner schneiden (start/ende als Sekunden oder 'HH:MM:SS').
    Gibt den Zielpfad zurueck."""
    ffmpeg = finde_ffmpeg()
    if ffmpeg is None:
        raise MedienFehler("Fuer das Schneiden fehlt ffmpeg. " + INSTALL_HINWEIS)
    if not str(start).strip() and not str(ende).strip():
        raise MedienFehler("Sag mir, ab wann (start) und/oder bis wann (ende) ich schneiden soll "
                           "(z.B. start=5, ende=12 oder '00:00:05').")
    Path(ziel).parent.mkdir(parents=True, exist_ok=True)
    _lauf(trim_args(ffmpeg, quelle, ziel, start=str(start).strip(), ende=str(ende).strip()), "Das Schneiden")
    return ziel


def tonspur(quelle: str, aktion: str, ziel: str) -> str:
    """aktion: 'nur_ton' (Ton als Audio herausziehen), 'ton_raus' (Video stumm),
    'stimme_entfernen' (Gesang/Stimme herausrechnen). Gibt den Zielpfad zurueck."""
    ffmpeg = finde_ffmpeg()
    if ffmpeg is None:
        raise MedienFehler("Dafuer fehlt ffmpeg. " + INSTALL_HINWEIS)
    Path(ziel).parent.mkdir(parents=True, exist_ok=True)
    a = (aktion or "").strip().lower()
    if a in ("nur_ton", "nur-ton", "ton_raus_ziehen", "extrahieren"):
        _lauf(umwandeln_args(ffmpeg, quelle, ziel), "Das Herausziehen des Tons")
    elif a in ("ton_raus", "ton-raus", "stumm", "ton_entfernen"):
        _lauf(ton_entfernen_args(ffmpeg, quelle, ziel), "Das Entfernen des Tons")
    elif a in ("stimme_entfernen", "stimme-entfernen", "gesang_entfernen", "karaoke"):
        _lauf(stimme_entfernen_args(ffmpeg, quelle, ziel), "Das Herausrechnen der Stimme")
    else:
        raise MedienFehler("Unbekannte Tonspur-Aktion. Moeglich: 'nur_ton', 'ton_raus', "
                           "'stimme_entfernen'.")
    return ziel
