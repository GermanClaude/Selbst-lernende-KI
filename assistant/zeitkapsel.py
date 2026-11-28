"""Zeitkapsel - der Lebensbegleiter: eine Nachricht, ein Ziel oder eine Frage an dein spaeteres Ich.

Anders als /zeitplan (dort HANDELT Nova zu einer Uhrzeit von selbst - Anruf, Nachricht aufs Handy) ist die
Zeitkapsel RUHIG und RUECKBLICKEND: Du hinterlaesst dir selbst etwas fuer spaeter, und Nova bringt es am
faelligen Tag behutsam EINMAL wieder zur Sprache. Sie tut nichts von selbst - sie erinnert nur, freundlich.
So wird Nova ueber Jahre zum Begleiter, nicht nur zum Werkzeug.

Gespeichert in data/zeitkapseln.json (Nutzerdaten, vor Updates geschuetzt). Alles bleibt lokal.
"""
from __future__ import annotations

import calendar
import json
import re
import secrets
import threading
from datetime import date, timedelta
from pathlib import Path

MAX_KAPSELN = 100
MAX_TEXT = 2000
ARTEN = ("nachricht", "ziel", "frage")
_LOCK = threading.Lock()

_IN = re.compile(r"^in\s+(\d{1,4})\s+(tag|woche|monat|jahr)")
_DATUM_ISO = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
_DATUM_DE = re.compile(r"^(\d{1,2})\.(\d{1,2})\.(\d{2,4})?$")


class ZeitkapselFehler(ValueError):
    pass


def heute() -> date:
    return date.today()


def _plus_monate(d: date, n: int) -> date:
    m = d.month - 1 + n
    jahr, monat = d.year + m // 12, m % 12 + 1
    return date(jahr, monat, min(d.day, calendar.monthrange(jahr, monat)[1]))


def datum_verstehen(wann: str, basis: date | None = None) -> date:
    """'in 3 tagen/wochen/monaten/jahren', 'morgen', 'uebermorgen', 'naechste woche/monat/jahr',
    '24.12.', '24.12.2027', '2027-12-24'. Ergebnis liegt immer in der Zukunft (ab morgen)."""
    basis = basis or heute()
    t = " ".join((wann or "").strip().lower().split())
    if not t:
        raise ZeitkapselFehler("Fuer wann denn? z.B. 'in 1 jahr', 'in 3 monaten' oder '24.12.2027'.")
    ziel: date | None = None
    m = _IN.match(t)
    if m:
        n, einheit = int(m.group(1)), m.group(2)
        if einheit == "tag":
            ziel = basis + timedelta(days=n)
        elif einheit == "woche":
            ziel = basis + timedelta(weeks=n)
        elif einheit == "monat":
            ziel = _plus_monate(basis, n)
        else:
            ziel = _plus_monate(basis, n * 12)
    elif t in ("morgen",):
        ziel = basis + timedelta(days=1)
    elif t in ("uebermorgen", chr(252) + "bermorgen"):
        ziel = basis + timedelta(days=2)
    elif t in ("naechste woche", chr(228) + "chste woche", "naechste woche"):
        ziel = basis + timedelta(weeks=1)
    elif t in ("naechsten monat", "n" + chr(228) + "chsten monat"):
        ziel = _plus_monate(basis, 1)
    elif t in ("naechstes jahr", "n" + chr(228) + "chstes jahr"):
        ziel = _plus_monate(basis, 12)
    else:
        mi = _DATUM_ISO.match(t)
        md = _DATUM_DE.match(t)
        try:
            if mi:
                ziel = date(int(mi.group(1)), int(mi.group(2)), int(mi.group(3)))
            elif md:
                jahr = int(md.group(3)) if md.group(3) else basis.year
                jahr = jahr + 2000 if jahr < 100 else jahr
                ziel = date(jahr, int(md.group(2)), int(md.group(1)))
                if not md.group(3) and ziel <= basis:   # '24.12.' ohne Jahr: naechstes Vorkommen
                    ziel = date(jahr + 1, int(md.group(2)), int(md.group(1)))
        except ValueError:
            raise ZeitkapselFehler(f"Dieses Datum gibt es nicht: '{wann}'.")
    if ziel is None:
        raise ZeitkapselFehler(
            f"Den Zeitpunkt '{wann}' verstehe ich nicht. Beispiele: 'in 1 jahr', 'in 6 monaten', '24.12.2027'.")
    if ziel <= basis:
        raise ZeitkapselFehler(f"{ziel:%d.%m.%Y} ist nicht in der Zukunft (heute: {basis:%d.%m.%Y}).")
    return ziel


def _pfad(root) -> Path:
    return Path(root) / "data" / "zeitkapseln.json"


def laden(root) -> list[dict]:
    try:
        daten = json.loads(_pfad(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [e for e in daten if isinstance(e, dict) and e.get("text")] if isinstance(daten, list) else []


def _speichern(root, eintraege: list[dict]) -> None:
    path = _pfad(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(eintraege, indent=2, ensure_ascii=False), encoding="utf-8")


def _sortiert(eintraege: list[dict]) -> list[dict]:
    return sorted(eintraege, key=lambda e: str(e.get("faellig", "")))


def anlegen(root, wann: str, text: str, art: str = "nachricht", basis: date | None = None) -> dict:
    text = " ".join(str(text or "").split())[:MAX_TEXT]
    if not text:
        raise ZeitkapselFehler("Was moechtest du deinem spaeteren Ich sagen?")
    faellig = datum_verstehen(wann, basis=basis)
    with _LOCK:
        eintraege = laden(root)
        if len(eintraege) >= MAX_KAPSELN:
            raise ZeitkapselFehler(f"Es gibt schon {MAX_KAPSELN} Zeitkapseln - bitte erst welche abschliessen.")
        eintrag = {
            "id": secrets.token_hex(6),
            "erstellt": heute().isoformat(),
            "faellig": faellig.isoformat(),
            "text": text,
            "art": art if art in ARTEN else "nachricht",
            "gezeigt": False,
            "erledigt": False,
        }
        eintraege.append(eintrag)
        _speichern(root, eintraege)
    return eintrag


def loeschen(root, kapsel_id: str) -> bool:
    with _LOCK:
        eintraege = laden(root)
        rest = [e for e in eintraege if e.get("id") != kapsel_id]
        if len(rest) == len(eintraege):
            return False
        _speichern(root, rest)
    return True


def erledigen(root, kapsel_id: str) -> bool:
    with _LOCK:
        eintraege = laden(root)
        getroffen = False
        for e in eintraege:
            if e.get("id") == kapsel_id:
                e["erledigt"] = True
                getroffen = True
        if getroffen:
            _speichern(root, eintraege)
    return getroffen


def faellige(root, nun: date | None = None) -> list[dict]:
    """Faellige, noch nicht erledigte und noch nicht gezeigte Kapseln (fuer die einmalige Erinnerung)."""
    nun = nun or heute()
    return [e for e in _sortiert(laden(root))
            if not e.get("erledigt") and not e.get("gezeigt")
            and str(e.get("faellig", "")) <= nun.isoformat()]


def als_gezeigt_merken(root, ids: list[str]) -> None:
    ids = set(ids or [])
    if not ids:
        return
    with _LOCK:
        eintraege = laden(root)
        for e in eintraege:
            if e.get("id") in ids:
                e["gezeigt"] = True
        _speichern(root, eintraege)


def offen(root) -> list[dict]:
    """Alle noch nicht erledigten Kapseln, naechste Faelligkeit zuerst."""
    return [e for e in _sortiert(laden(root)) if not e.get("erledigt")]
