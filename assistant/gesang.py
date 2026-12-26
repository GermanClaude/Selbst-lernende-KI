"""Gesang-Grundgeruest (EXPERIMENTELL): gesprochene Silben auf eine Melodie umstimmen.

Idee: Eine normale Sprachstimme spricht Silbe fuer Silbe; jede Silbe wird dann per ffmpeg
auf die TONHOEHE der zugehoerigen Note gezogen und ihre Dauer angepasst. Das ergibt einen
einfachen, bewusst ROBOTERHAFTEN Gesang - ein Grundgeruest, KEIN echter Gesangs-Synthesizer.
Spaeter ersetzbar/erweiterbar durch ein echtes Singstimmen-Modell (z.B. DiffSinger).

Die reine Logik (Noten -> Plan, Halbton-Abstand, ffmpeg-Argumente) ist von den Nebenwirkungen
getrennt und testbar; TTS- und ffmpeg-Aufrufe sind einspeisbar, damit Tests ohne Audio-Stack
laufen.
"""
from __future__ import annotations

import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

STANDARD_SILBE = "la"
# Ungefaehre Grundtonhoehe, auf der eine normale Sprachstimme liegt (fuer die Umrechnung der
# Verschiebung). A3 = 220 Hz entspricht etwa MIDI 57. Bewusst grob - fuer ein Grundgeruest genug.
BASIS_MIDI = 57
STANDARD_SR = 44100

HINWEIS = ("Hinweis: Das ist ein einfacher, roboterhafter Gesang (umgestimmte Sprachstimme) - "
           "ein Grundgeruest, kein echter Gesangs-Synthesizer. Fuer natuerlichen Gesang braucht es "
           "spaeter ein eigenes Singstimmen-Modell.")


class GesangFehler(Exception):
    """Gesang konnte nicht erzeugt werden - mit verstaendlicher Meldung."""


# -- reine Tonhoehen-Mathematik ----------------------------------------------

def midi_zu_frequenz(m: float) -> float:
    return 440.0 * (2.0 ** ((float(m) - 69.0) / 12.0))


def halbton_abstand(von_midi: float, nach_midi: float) -> float:
    return float(nach_midi) - float(von_midi)


def tonhoehe_faktor(halbtoene: float) -> float:
    """Faktor fuer die Abtastrate, um um 'halbtoene' Halbtoene zu verschieben (asetrate-Trick)."""
    return 2.0 ** (float(halbtoene) / 12.0)


# -- Silben ------------------------------------------------------------------

_VOKALE = "aeiouyäöüAEIOUYÄÖÜ"


def _wort_silben(wort: str) -> list[str]:
    """Sehr grobe Silbentrennung: schneidet nach einer Vokalgruppe, wenn danach noch ein
    Konsonant + Vokal kommt. Reicht fuers Grundgeruest; Feinschliff per Hand im Text."""
    wort = wort.strip()
    if not wort:
        return []
    silben: list[str] = []
    aktuell = ""
    hatte_vokal = False
    i = 0
    while i < len(wort):
        z = wort[i]
        aktuell += z
        ist_vokal = z in _VOKALE
        if ist_vokal:
            hatte_vokal = True
        else:
            # Konsonant nach einer Vokalgruppe, und danach kommt noch ein Vokal -> hier trennen
            # (den Konsonanten der NAECHSTEN Silbe zuschlagen).
            if hatte_vokal and i + 1 < len(wort) and wort[i + 1] in _VOKALE:
                silben.append(aktuell[:-1])
                aktuell = z
                hatte_vokal = False
        i += 1
    if aktuell:
        if silben and not hatte_vokal:
            silben[-1] += aktuell   # Rest ohne Vokal an die letzte Silbe
        else:
            silben.append(aktuell)
    return [s for s in silben if s]


def silben_zerlegen(text: str) -> list[str]:
    """Grobe Silbentrennung eines ganzen Textes (Woerter per Leerzeichen/Bindestrich)."""
    if not text or not text.strip():
        return []
    silben: list[str] = []
    for wort in text.replace("-", " ").split():
        silben.extend(_wort_silben(wort))
    return silben


def silben_auf_noten(silben: list[str], anzahl_noten: int, fueller: str = STANDARD_SILBE) -> list[str]:
    """Bringt die Silben auf die Zahl der Noten: zu wenige -> mit 'fueller' auffuellen,
    zu viele -> ueberzaehlige an die letzte Note anhaengen, keine -> alles 'fueller'."""
    if anzahl_noten <= 0:
        return []
    silben = [s for s in (silben or []) if s]
    if not silben:
        return [fueller] * anzahl_noten
    if len(silben) == anzahl_noten:
        return list(silben)
    if len(silben) < anzahl_noten:
        return silben + [fueller] * (anzahl_noten - len(silben))
    kopf = silben[:anzahl_noten - 1]
    rest = " ".join(silben[anzahl_noten - 1:])
    return kopf + [rest]


# -- Plan --------------------------------------------------------------------

@dataclass(frozen=True)
class GesangNote:
    silbe: str
    midi: int
    dauer_sek: float


def plan_gesang(melodie: str, text: str = "", bpm: int = 100) -> list[GesangNote]:
    """Macht aus Notenschrift ('C4/1 E4/1 G4/2 ...') + Text einen Gesangs-Plan.

    Monophon: je Startzeit die erste Note (Akkorde -> erste Note). Pausen werden hier nicht
    gesungen (im Grundgeruest ohne Luecken aneinandergereiht)."""
    from . import musik

    events = musik.noten_parsen(melodie)
    nach_start: dict[float, tuple[int, float]] = {}
    for note, start, dauer, _vel in events:
        if start not in nach_start:
            nach_start[start] = (note, dauer)
    bpm = max(20, min(300, int(bpm or 100)))
    sek_pro_viertel = 60.0 / bpm
    noten = [(nach_start[s][0], nach_start[s][1] * sek_pro_viertel) for s in sorted(nach_start)]
    silben = silben_auf_noten(silben_zerlegen(text), len(noten))
    return [GesangNote(silbe=silben[i], midi=noten[i][0], dauer_sek=round(max(0.05, noten[i][1]), 4))
            for i in range(len(noten))]


# -- ffmpeg-Argumente (rein) -------------------------------------------------

def _atempo_kette(rate: float) -> str:
    """atempo akzeptiert nur 0.5..2.0 - grosse Faktoren in Teilschritte zerlegen."""
    rate = max(0.01, float(rate))
    schritte: list[float] = []
    while rate > 2.0:
        schritte.append(2.0)
        rate /= 2.0
    while rate < 0.5:
        schritte.append(0.5)
        rate /= 0.5
    schritte.append(rate)
    return ",".join(f"atempo={s:.6f}" for s in schritte)


def tonhoehe_filter(halbtoene: float, sr: int = STANDARD_SR, ziel_dauer: float | None = None) -> str:
    """ffmpeg-Audiofilter, der um 'halbtoene' verschiebt (asetrate) und die Dauer zurueckholt
    (atempo); optional hart auf 'ziel_dauer' bringen (auffuellen/abschneiden)."""
    f = tonhoehe_faktor(halbtoene)
    teile = [f"asetrate={int(sr)}*{f:.6f}", f"aresample={int(sr)}", _atempo_kette(1.0 / f)]
    if ziel_dauer and ziel_dauer > 0:
        teile.append("apad")
        teile.append(f"atrim=0:{ziel_dauer:.4f}")
    return ",".join(teile)


def retune_args(ffmpeg: str, eingabe: str, ausgabe: str, halbtoene: float,
                sr: int = STANDARD_SR, ziel_dauer: float | None = None) -> list[str]:
    """Vollstaendige ffmpeg-Argumente, um EINE Silben-Datei auf die Zieltonhoehe/-dauer zu bringen."""
    return [ffmpeg, "-y", "-i", str(eingabe), "-af",
            tonhoehe_filter(halbtoene, sr=sr, ziel_dauer=ziel_dauer),
            "-ar", str(int(sr)), "-ac", "1", str(ausgabe)]


def concat_args(ffmpeg: str, liste_datei: str, ausgabe: str, sr: int = STANDARD_SR) -> list[str]:
    """ffmpeg-Argumente, um die umgestimmten Silben (concat-Liste) zu einer Datei zu fuegen."""
    return [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(liste_datei),
            "-ar", str(int(sr)), "-ac", "1", str(ausgabe)]


def concat_liste(dateien: list[str]) -> str:
    """Inhalt einer ffmpeg-concat-Listendatei (eine Zeile je Datei)."""
    zeilen = []
    for d in dateien:
        sicher = str(d).replace("'", "'\\''")
        zeilen.append(f"file '{sicher}'")
    return "\n".join(zeilen) + "\n"


# -- Standard-Anbindungen (einspeisbar) --------------------------------------

def tts_pyttsx3(text: str, pfad: str) -> None:
    """Standard-TTS: spricht 'text' mit der lokalen Computerstimme in eine WAV-Datei."""
    import pyttsx3

    engine = pyttsx3.init()
    engine.save_to_file(text, str(pfad))
    engine.runAndWait()


def _lauf_subprozess(args: list[str]) -> None:
    from .leise import KEIN_FENSTER
    ergebnis = subprocess.run(args, capture_output=True, text=True, errors="replace", creationflags=KEIN_FENSTER)
    if ergebnis.returncode != 0:
        raise GesangFehler(f"ffmpeg-Schritt fehlgeschlagen: {ergebnis.stderr.strip()[:300]}")


# -- Lauf --------------------------------------------------------------------

def singe(melodie: str, text: str, ziel_wav: str, *,
          tts_zu_wav: Callable[[str, str], None] | None = None,
          ffmpeg: str | None = None,
          lauf: Callable[[list[str]], None] | None = None,
          bpm: int = 100, sr: int = STANDARD_SR,
          arbeitsordner: str | None = None) -> str:
    """Erzeugt aus Melodie + Text eine gesungene WAV-Datei (roboterhaft, experimentell).

    tts_zu_wav(text, pfad) und lauf(args) sind einspeisbar (Tests ohne Audio-Stack). Standard:
    lokale Computerstimme (pyttsx3) + ffmpeg (ueber medien.finde_ffmpeg)."""
    plan = plan_gesang(melodie, text, bpm=bpm)
    if not plan:
        raise GesangFehler("In der Melodie habe ich keine Noten gefunden (Format z.B. 'C4/1 E4/1 G4/2').")

    if ffmpeg is None:
        from . import medien
        ffmpeg = medien.finde_ffmpeg()
    if not ffmpeg:
        from . import medien
        raise GesangFehler("Fuer den Gesang fehlt ffmpeg. " + medien.INSTALL_HINWEIS)

    tts = tts_zu_wav or tts_pyttsx3
    run = lauf or _lauf_subprozess

    ordner = Path(arbeitsordner) if arbeitsordner else Path(tempfile.mkdtemp(prefix="nova-gesang-"))
    ordner.mkdir(parents=True, exist_ok=True)
    getunte: list[str] = []
    for i, note in enumerate(plan):
        roh = ordner / f"silbe_{i:03d}.wav"
        getunt = ordner / f"ton_{i:03d}.wav"
        tts(note.silbe or STANDARD_SILBE, str(roh))
        halbtoene = halbton_abstand(BASIS_MIDI, note.midi)
        run(retune_args(ffmpeg, str(roh), str(getunt), halbtoene, sr=sr, ziel_dauer=note.dauer_sek))
        getunte.append(str(getunt))

    liste = ordner / "liste.txt"
    liste.write_text(concat_liste(getunte), encoding="utf-8")
    run(concat_args(ffmpeg, str(liste), str(ziel_wav), sr=sr))
    return str(ziel_wav)
