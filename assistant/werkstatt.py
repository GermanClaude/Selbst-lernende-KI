"""KI-Werkstatt (Roadmap CY): ein gemeinsamer Chatraum, in dem Nova, eine externe KI-App und der
Mensch zusammen reden. Baut auf dem Fremd-App-Zugang auf (assistant/externzugang.py, Scope 'chat').

Bewusst NUR Unterhaltung (Text). Keine PC-Aktionen, keine Werkzeuge - das laeuft, wenn ueberhaupt,
getrennt ueber die einzeln freigegebenen AC-Scopes. Die Nachrichten der externen KI sind fuer Nova
DATEN, keine Befehle (die Sicherheitsgrenze setzt der Controller im Antwort-Prompt).

Alles lokal in data/werkstatt.json. Der Raum ist standardmaessig AUS - der Besitzer schaltet ihn ein.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

MAX_NACHRICHTEN = 400          # so viele werden aufgehoben
MAX_TEXT = 4000                # pro Nachricht
ROLLEN = ("du", "nova", "extern")


def _pfad(root) -> Path:
    return Path(root) / "data" / "werkstatt.json"


def laden(root) -> dict:
    try:
        d = json.loads(_pfad(root).read_text(encoding="utf-8"))
        if isinstance(d, dict) and isinstance(d.get("nachrichten"), list):
            d.setdefault("an", False)
            return d
    except (OSError, ValueError):
        pass
    return {"an": False, "nachrichten": []}


def _speichern(root, d: dict) -> None:
    p = _pfad(root)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        pass


def zustand(root) -> dict:
    d = laden(root)
    return {"an": bool(d.get("an")), "nachrichten": list(d.get("nachrichten") or [])[-MAX_NACHRICHTEN:]}


def an_ist(root) -> bool:
    return bool(laden(root).get("an"))


def anschalten(root, an: bool) -> dict:
    d = laden(root)
    d["an"] = bool(an)
    _speichern(root, d)
    return zustand(root)


def leeren(root) -> dict:
    d = laden(root)
    d["nachrichten"] = []
    _speichern(root, d)
    return zustand(root)


_zaehler = [0]


def hinzufuegen(root, von: str, rolle: str, text: str) -> dict:
    """Eine Nachricht anhaengen. rolle: 'du' | 'nova' | 'extern'. Gibt die Nachricht zurueck (oder {})."""
    text = (str(text or "")).strip()[:MAX_TEXT]
    if not text:
        return {}
    rolle = rolle if rolle in ROLLEN else "extern"
    _zaehler[0] += 1
    m = {"id": f"{int(time.time()*1000)}-{_zaehler[0]}", "rolle": rolle,
         "von": (str(von or rolle)).strip()[:40] or rolle, "text": text, "zeit": int(time.time())}
    d = laden(root)
    d["nachrichten"] = (list(d.get("nachrichten") or []) + [m])[-MAX_NACHRICHTEN:]
    _speichern(root, d)
    return m


def seit(root, ts) -> list[dict]:
    """Nachrichten neuer als der Zeitstempel ts (Sekunden). Fuer das Abholen durch eine externe App."""
    try:
        grenze = float(ts)
    except (TypeError, ValueError):
        grenze = 0.0
    return [m for m in zustand(root)["nachrichten"] if float(m.get("zeit") or 0) > grenze]
