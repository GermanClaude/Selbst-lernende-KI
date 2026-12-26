"""Melodie-Erkennung fuer den Charakter "Musikmacher": aus einer vorgesungenen/-gesummten
Aufnahme eine Melodie in Notenschrift machen (Musikerkennung, keine Spracherkennung).

Ablauf:
  Audiodatei --(ffmpeg)--> Mono-PCM --(YIN-Tonhoehe je Fenster)--> MIDI-Tonfolge
  --(zu Noten zusammenfassen)--> Notenschrift 'C4/1 E4/1 G4/2 ...'
Die Notenschrift passt direkt zu `musik.komponieren` (MIDI-Datei) bzw. kann in einem
echten Musikstudio weiterverwendet werden.

Reine Logik (gut testbar): hz_zu_midi, midi_zu_name, yin_tonhoehe, segmentiere,
dauer_quantisieren, zu_notation. Technik/IO (ffmpeg, numpy): dekodiere, erkenne_datei.

numpy + ffmpeg sind OPTIONALE Extras (wie Sehen/Stimme/Filmemacher) - fehlen sie, gibt es
einen freundlichen Hinweis."""
from __future__ import annotations

import math
import subprocess
from pathlib import Path


class MelodieFehler(Exception):
    """Etwas an der Melodie-Erkennung ging schief (verstaendlicher Text)."""


NOTEN_NAMEN = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
QUANT_DAUERN = [0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0]


# ------------------------------------------------------------------ reine Logik

def hz_zu_midi(frequenz: float) -> float:
    """Frequenz (Hz) -> MIDI-Notennummer (A4 = 440 Hz = 69). 0 Hz -> -1 (ungueltig)."""
    if frequenz <= 0:
        return -1.0
    return 69.0 + 12.0 * math.log2(frequenz / 440.0)


def midi_zu_name(nummer: int) -> str:
    """MIDI-Nummer -> Notenname wie in musik.py (C4 = 60). 64 -> 'E4'."""
    n = int(round(nummer))
    name = NOTEN_NAMEN[n % 12]
    oktave = (n // 12) - 1
    return f"{name}{oktave}"


def dauer_quantisieren(viertel: float) -> float:
    """Dauer in Vierteln auf einen sauberen Notenwert runden (0.25 .. 4)."""
    if viertel <= 0:
        return 0.25
    return min(QUANT_DAUERN, key=lambda q: abs(q - viertel))


def yin_tonhoehe(frame, sr: float, fmin: float = 70.0, fmax: float = 1000.0,
                 schwelle: float = 0.15):
    """YIN-Tonhoehe eines Fensters. Gibt (frequenz_hz, konfidenz 0..1) zurueck; 0 Hz = keine Tonhoehe.

    `frame` ist ein 1D-numpy-Array. Braucht numpy."""
    import numpy as np

    x = np.asarray(frame, dtype=np.float64)
    x = x - x.mean()
    W = len(x) // 2
    if W < 32:
        return 0.0, 0.0
    tau_max = min(W, int(sr / fmin) + 1)
    tau_min = max(2, int(sr / fmax))
    if tau_max <= tau_min + 1:
        return 0.0, 0.0
    basis = x[:W]
    d = np.zeros(tau_max)
    for tau in range(1, tau_max):
        diff = basis - x[tau:tau + W]
        d[tau] = float(np.dot(diff, diff))
    # kumulierte, normierte Differenz (CMND)
    dprime = np.ones(tau_max)
    laufend = 0.0
    for tau in range(1, tau_max):
        laufend += d[tau]
        dprime[tau] = d[tau] * tau / laufend if laufend > 0 else 1.0
    # erste Senke unter der Schwelle (sonst globales Minimum)
    tau = -1
    t = tau_min
    while t < tau_max:
        if dprime[t] < schwelle:
            while t + 1 < tau_max and dprime[t + 1] < dprime[t]:
                t += 1
            tau = t
            break
        t += 1
    if tau == -1:
        tau = tau_min + int(np.argmin(dprime[tau_min:tau_max]))
    # parabolische Verfeinerung
    tau_f = float(tau)
    if 1 < tau < tau_max - 1:
        a, b, c = d[tau - 1], d[tau], d[tau + 1]
        nenner = a - 2 * b + c
        if nenner != 0:
            tau_f = tau + 0.5 * (a - c) / nenner
    f = sr / tau_f if tau_f > 0 else 0.0
    konf = max(0.0, 1.0 - float(dprime[min(tau, tau_max - 1)]))
    return (f if fmin <= f <= fmax else 0.0), konf


def segmentiere(midi_je_fenster, hop: int, sr: float, min_dauer_ms: float = 90.0):
    """Tonfolge je Fenster (MIDI-Nummer oder None) zu Noten zusammenfassen.

    Gibt [(midi_oder_None, dauer_sekunden), ...] zurueck. Gleiche gerundete Tonhoehe = eine Note;
    None = Pause. Sehr kurze Toene werden verworfen/verschmolzen."""
    fenster_s = hop / sr
    min_s = min_dauer_ms / 1000.0
    # erst in Laeufe gleicher gerundeter Tonhoehe zerlegen
    laeufe = []
    for m in midi_je_fenster:
        key = None if m is None else int(round(m))
        if laeufe and laeufe[-1][0] == key:
            laeufe[-1][1] += 1
        else:
            laeufe.append([key, 1])
    # zu wenig Fenster -> Pause/Note verwerfen oder an Nachbarn haengen
    segmente = []
    for key, anzahl in laeufe:
        dauer = anzahl * fenster_s
        if dauer < min_s and key is not None:
            # zu kurze Note -> ueberspringen (Rauschen); Pause bleibt
            continue
        if segmente and segmente[-1][0] == key:
            segmente[-1] = (key, segmente[-1][1] + dauer)
        else:
            segmente.append((key, dauer))
    # fuehrende/abschliessende Pausen weg
    while segmente and segmente[0][0] is None:
        segmente.pop(0)
    while segmente and segmente[-1][0] is None:
        segmente.pop()
    return segmente


def zu_notation(segmente, tempo: int = 120) -> str:
    """Segmente [(midi_oder_None, dauer_s)] -> Notenschrift 'C4/1 R/0.5 E4/2 ...'."""
    sek_pro_viertel = 60.0 / max(1, int(tempo))
    teile = []
    for key, dauer_s in segmente:
        viertel = dauer_quantisieren(dauer_s / sek_pro_viertel)
        dstr = str(int(viertel)) if float(viertel).is_integer() else str(viertel)
        if key is None:
            teile.append(f"R/{dstr}")
        else:
            teile.append(f"{midi_zu_name(key)}/{dstr}")
    return " ".join(teile)


# ------------------------------------------------------------ Technik / IO

def dekodiere(pfad: str, sr: int = 22050):
    """Audiodatei via ffmpeg zu Mono-Float-Samples dekodieren. Gibt (samples, sr) zurueck. Braucht numpy."""
    import numpy as np

    from . import medien
    ffmpeg = medien.finde_ffmpeg()
    if ffmpeg is None:
        raise MelodieFehler("Zum Anhoeren der Aufnahme fehlt ffmpeg. " + medien.INSTALL_HINWEIS)
    args = [ffmpeg, "-i", pfad, "-ac", "1", "-ar", str(sr), "-f", "s16le", "-loglevel", "quiet", "-"]
    from .leise import KEIN_FENSTER
    try:
        r = subprocess.run(args, capture_output=True, creationflags=KEIN_FENSTER)
    except FileNotFoundError:
        raise MelodieFehler("Ich finde ffmpeg nicht. " + medien.INSTALL_HINWEIS)
    if r.returncode != 0 or not r.stdout:
        raise MelodieFehler("Die Aufnahme konnte ich nicht lesen - ist es eine Audiodatei?")
    samples = np.frombuffer(r.stdout, dtype=np.int16).astype(np.float64) / 32768.0
    return samples, sr


def erkenne(samples, sr: float, tempo: int = 120, frame: int = 2048, hop: int = 512,
            min_dauer_ms: float = 90.0) -> str:
    """Aus Mono-Samples eine Melodie in Notenschrift machen. Braucht numpy."""
    import numpy as np

    x = np.asarray(samples, dtype=np.float64)
    if len(x) < frame:
        raise MelodieFehler("Die Aufnahme ist zu kurz - summ oder sing bitte ein paar Sekunden.")
    # Lautstaerke je Fenster fuer die Stimmhaftigkeit (Ton da oder Pause?)
    starts = range(0, len(x) - frame + 1, hop)
    rms = []
    for s in starts:
        fr = x[s:s + frame]
        rms.append(float(np.sqrt(np.mean(fr * fr))))
    if not rms:
        raise MelodieFehler("Die Aufnahme ist zu kurz.")
    schwelle = 0.08 * max(rms)
    midi_je_fenster = []
    for i, s in enumerate(starts):
        fr = x[s:s + frame]
        if rms[i] < schwelle:
            midi_je_fenster.append(None)
            continue
        f, konf = yin_tonhoehe(fr, sr)
        if f > 0 and konf > 0.3:
            midi_je_fenster.append(hz_zu_midi(f))
        else:
            midi_je_fenster.append(None)
    segmente = segmentiere(midi_je_fenster, hop, sr, min_dauer_ms)
    if not any(k is not None for k, _ in segmente):
        raise MelodieFehler("Ich konnte keine klare Melodie heraushoeren. Tipp: ruhig und deutlich "
                            "auf 'daaa' oder 'laaa' summen, nah am Mikro, moeglichst ohne Hintergrundlaerm.")
    return zu_notation(segmente, tempo)


def erkenne_datei(pfad: str, tempo: int = 120) -> str:
    """Audiodatei -> Notenschrift (dekodieren + erkennen)."""
    samples, sr = dekodiere(pfad)
    return erkenne(samples, sr, tempo=tempo)
