"""Winziger MIDI-Schreiber - macht aus Noten eine abspielbare .mid-Datei.

Reine Standardbibliothek, kein externer Dienst, nichts kostet etwas, alles bleibt lokal. Nova komponiert
die Noten, dieser Schreiber giesst sie in eine gueltige MIDI-Datei (Format 0), die jeder Media-Player
oder jedes Musikprogramm abspielen kann.
"""
from __future__ import annotations

import re
import struct
from pathlib import Path

_TICKS = 480   # Ticks pro Viertelnote (uebliche Aufloesung)

# Notenname -> Halbton im Oktavraster (C = 0). Deutsch: H = englisch B; "B" nehmen wir ebenfalls als H.
_HALBTON = {"c": 0, "c#": 1, "db": 1, "d": 2, "d#": 3, "eb": 3, "e": 4, "f": 5, "f#": 6, "gb": 6,
            "g": 7, "g#": 8, "ab": 8, "a": 9, "a#": 10, "bb": 10, "h": 11, "b": 11}


def note_nummer(name: str) -> int | None:
    """'C4', 'G#3', 'Eb5' -> MIDI-Notennummer (C4 = 60). None, wenn unverstaendlich."""
    m = re.fullmatch(r"\s*([a-hA-H])([#b]?)(-?\d{1,2})\s*", name or "")
    if not m:
        return None
    halbton = _HALBTON.get((m.group(1) + m.group(2)).lower())
    if halbton is None:
        return None
    nummer = (int(m.group(3)) + 1) * 12 + halbton
    return nummer if 0 <= nummer <= 127 else None


def _vlq(n: int) -> bytes:
    """Variable-length quantity, wie MIDI die Delta-Zeiten speichert."""
    n = max(0, int(n))
    teile = [n & 0x7F]
    n >>= 7
    while n:
        teile.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(teile))


def schreibe(pfad, events, tempo: int = 120, titel: str = "") -> Path:
    """events = [(notennummer, start_in_vierteln, dauer_in_vierteln, velocity)]. Schreibt eine .mid-Datei."""
    marken: list[tuple[int, int, int, int, int]] = []   # (tick, prioritaet, status, note, velocity)
    for note, start, dauer, vel in events:
        an = int(round(float(start) * _TICKS))
        aus = int(round((float(start) + max(0.0, float(dauer))) * _TICKS))
        if aus <= an:
            aus = an + 1
        note = max(0, min(127, int(note)))
        vel = max(1, min(127, int(vel)))
        marken.append((an, 1, 0x90, note, vel))   # Note an
        marken.append((aus, 0, 0x80, note, 0))     # Note aus (Prioritaet 0: am selben Tick vor neuen Noten)
    marken.sort(key=lambda e: (e[0], e[1]))

    track = bytearray()
    mpqn = int(60_000_000 / max(1, int(tempo)))                     # Mikrosekunden pro Viertelnote
    track += _vlq(0) + b"\xff\x51\x03" + struct.pack(">I", mpqn)[1:]
    if titel:
        roh = titel.encode("utf-8")[:120]
        track += _vlq(0) + b"\xff\x03" + _vlq(len(roh)) + roh
    letzter = 0
    for tick, _prio, status, note, vel in marken:
        track += _vlq(tick - letzter) + bytes([status, note & 0x7F, vel & 0x7F])
        letzter = tick
    track += _vlq(0) + b"\xff\x2f\x00"                              # Ende der Spur

    kopf = b"MThd" + struct.pack(">IHHH", 6, 0, 1, _TICKS)          # Format 0, 1 Spur, Ticks/Viertel
    spur = b"MTrk" + struct.pack(">I", len(track)) + bytes(track)
    p = Path(pfad)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(kopf + spur)
    return p
