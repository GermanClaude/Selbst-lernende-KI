"""Novas Logbuch: ein ruhiger, eigener Platz, an dem Nova in ein paar Saetzen festhaelt, was sie gebaut oder
gelernt hat - in ihren eigenen Worten (Owner-Idee 26.12.2026: "mal was fuer euch KIs, dass ihr euren Spass habt").

Fuer den Menschen eine schoene Rueckschau, fuer Nova ein kleiner Ausdrucksraum. Rein lokal, in
data/logbuch.json (Nutzerdaten, vor Updates geschuetzt). Nova schreibt FREIWILLIG; der Mensch behaelt die
Kontrolle (ansehen, loeschen). Es passiert nichts von selbst - das Logbuch handelt nie, es haelt nur fest.
"""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime
from pathlib import Path

MAX_EINTRAEGE = 500       # mehr Eintraege: die aeltesten fallen hinten weg (das Logbuch bleibt handlich)
MAX_TEXT = 1500           # ein Eintrag sind ein paar Saetze, kein Roman
ARTEN = ("notiz", "gelernt", "gebaut", "gedanke")
_LOCK = threading.Lock()


def pfad(root) -> Path:
    return Path(root) / "data" / "logbuch.json"


def _laden(root) -> list:
    try:
        d = json.loads(pfad(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [e for e in d if isinstance(e, dict)] if isinstance(d, list) else []


def _speichern(root, eintraege: list) -> None:
    p = pfad(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(eintraege, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def eintragen(root, text: str, art: str = "notiz") -> dict:
    """Einen Eintrag anhaengen (neueste Zeit). Gibt den Eintrag zurueck. Leerer Text -> ValueError."""
    text = " ".join((text or "").split())[:MAX_TEXT]
    if not text:
        raise ValueError("Ein Logbuch-Eintrag braucht Text.")
    eintrag = {"zeit": datetime.now().strftime("%Y-%m-%d %H:%M"),
               "art": art if art in ARTEN else "notiz", "text": text}
    with _LOCK:
        alle = _laden(root)
        alle.append(eintrag)
        if len(alle) > MAX_EINTRAEGE:
            alle = alle[-MAX_EINTRAEGE:]
        _speichern(root, alle)
    return eintrag


def eintraege(root, grenze: int | None = None) -> list:
    """Die Eintraege, neueste zuerst (optional nur die letzten `grenze`)."""
    e = list(reversed(_laden(root)))
    return e[:grenze] if grenze else e


def anzahl(root) -> int:
    return len(_laden(root))


def loeschen(root) -> int:
    """Das ganze Logbuch leeren (nur der Mensch tut das). Gibt zurueck, wie viele Eintraege es waren."""
    with _LOCK:
        n = len(_laden(root))
        try:
            pfad(root).unlink()
        except OSError:
            pass
    return n


_MARKE = {"gelernt": " (gelernt)", "gebaut": " (gebaut)", "gedanke": " (Gedanke)"}


def text_fuer_mensch(eintraege: list) -> str:
    """Die Eintraege als lesbarer Text (fuer /logbuch und das Werkzeug)."""
    if not eintraege:
        return "Das Logbuch ist noch leer. Nova schreibt hier von selbst, wenn ihr etwas der Rede wert erscheint."
    teile = []
    for e in eintraege:
        kopf = str(e.get("zeit", "")) + _MARKE.get(e.get("art"), "")
        teile.append(f"{kopf}:\n{e.get('text', '')}")
    return "\n\n".join(teile)
