"""Persistentes Aktivitaets-Protokoll: was Nova tut (Werkzeuge, Hinweise, Nachrichten) - lokal.

Anders als assistant/protokoll.py (App-/Fenster-Schnappschuesse fuer eine eigene Funktion)
sammelt dieses Modul einen durchsuchbaren Verlauf der Taetigkeiten der App, damit der
Aktivitaets-Reiter sie mit Filtern (Zeitraum, Typ) anzeigen kann. Alles bleibt auf dem Geraet.

data/aktivitaet.json = {"eintraege": [{"t": <epoch-sek>, "typ": "...", "text": "...", "name": "..."}]}
Reihenfolge: aelteste zuerst in der Datei; die Liste ist auf _MAX Eintraege gekappt (die
aeltesten fliegen raus). lesen() gibt neueste zuerst zurueck.
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

_LOCK = threading.Lock()
_MAX = 1500          # mehr Eintraege werden gekappt (die aeltesten fliegen raus)
_MAX_TEXT = 400      # jeder Eintrag-Text wird auf diese Laenge gekuerzt
TYPEN = ("nachricht", "hinweis", "werkzeug", "agent")   # bekannte Aktivitaetstypen


def _pfad(root) -> Path:
    return Path(root) / "data" / "aktivitaet.json"


def _laden(root) -> list:
    try:
        d = json.loads(_pfad(root).read_bytes().decode("utf-8-sig"))
    except (OSError, ValueError):
        return []
    eintraege = d.get("eintraege") if isinstance(d, dict) else None
    return eintraege if isinstance(eintraege, list) else []


def _speichern(root, eintraege: list) -> None:
    p = _pfad(root)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        # Atomar schreiben (temp + ersetzen): ein Absturz mitten im Schreiben laesst nie eine halbe,
        # kaputte Datei zurueck. lesen() liest ohne Lock - os.replace ist dabei ein sauberer Tausch.
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(json.dumps({"eintraege": eintraege}, separators=(",", ":"), ensure_ascii=False),
                       encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        pass


def erfassen(root, typ: str, text: str, name: str = "") -> None:
    """Eine Taetigkeit anhaengen. Fehler werden still geschluckt - das Protokoll darf nie stoeren."""
    if root is None:
        return
    try:
        typ = (typ or "").strip() or "hinweis"
        text = (text or "").strip()
        name = (name or "").strip()
        if not text and not name:
            return
        # Verteidigung in der Tiefe: egal welcher Aufrufer - ein ganzer API-Schluessel landet nie
        # im Protokoll (wird gekuerzt). Faellt der Import aus, bleibt der Text unveraendert.
        try:
            from .schluessel import maskiere_alle
            text = maskiere_alle(text)
            name = maskiere_alle(name)
        except Exception:  # noqa: BLE001
            pass
        if len(text) > _MAX_TEXT:
            text = text[:_MAX_TEXT - 1] + "…"
        eintrag = {"t": int(time.time()), "typ": typ, "text": text}
        if name:
            eintrag["name"] = name[:120]
        with _LOCK:
            eintraege = _laden(root)
            eintraege.append(eintrag)
            if len(eintraege) > _MAX:
                eintraege = eintraege[-_MAX:]
            _speichern(root, eintraege)
    except Exception:  # noqa: BLE001 - ein Protokoll-Fehler darf eine Antwort nie stoeren
        pass


def lesen(root, typen=None, seit=None, limit: int = 300) -> list:
    """Eintraege, neueste zuerst. typen = erlaubte Typen (None/leer = alle);
    seit = epoch-Sekunden (nur Eintraege ab diesem Zeitpunkt); limit = Hoechstzahl."""
    if root is None:
        return []
    eintraege = _laden(root)
    if isinstance(typen, str):          # ein einzelner Typ als Text -> nicht in Buchstaben zerlegen
        typen = [typen]
    try:
        erlaubt = set(typen) if typen else None
    except TypeError:                   # etwas Unerwartetes (kein iterierbarer Typenfilter) -> kein Filter
        erlaubt = None
    try:
        seit_f = float(seit) if seit not in (None, "") else None
    except (TypeError, ValueError):
        seit_f = None
    try:
        grenze = max(1, int(limit or 300))
    except (TypeError, ValueError):
        grenze = 300
    raus: list = []
    for e in reversed(eintraege):
        if not isinstance(e, dict):
            continue
        if erlaubt is not None and e.get("typ") not in erlaubt:
            continue
        if seit_f is not None and float(e.get("t", 0) or 0) < seit_f:
            continue
        raus.append(e)
        if len(raus) >= grenze:
            break
    return raus


def leeren(root) -> None:
    """Das Protokoll leeren. Bewusst nur auf ausdrueckliche Nutzeraktion aufrufen (es sind die
    eigenen lokalen Daten des Nutzers)."""
    if root is None:
        return
    with _LOCK:
        _speichern(root, [])
