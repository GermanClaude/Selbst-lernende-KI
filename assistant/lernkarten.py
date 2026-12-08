"""Lehrer-Kern: Lernkarten/Quiz mit Wiederholung (Leitner-System). Reine Logik + Persistenz, testbar.

Die KI liefert den Lernstoff als Frage/Antwort-Paare (z.B. aus eingescanntem Material per 'sehen').
Dieses Modul verwaltet die Stapel, fragt FAELLIGE Karten ab und plant per Leitner-Boxen die Wiederholung:
richtig -> hoehere Box (laengerer Abstand), falsch -> zurueck auf Box 1 (gleich wieder dran). Gespeichert
wird je Stapel eine JSON-Datei unter data/lernkarten/. Kein Netz, kein Modellaufruf - nur Verwaltung.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path

# Leitner-Abstaende in Tagen je Box (Box 1 = sofort wieder, dann groesser werdende Abstaende).
_ABSTAND = {1: 0, 2: 1, 3: 3, 4: 7, 5: 16, 6: 35}
_MAX_BOX = 6


def _heute() -> date:
    """Heutiges Datum - eigene Funktion, damit Tests es setzen koennen."""
    return date.today()


def _ordner(root) -> Path:
    return Path(root) / "data" / "lernkarten"


def _slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(name or "").strip().lower()).strip("-")
    return s or "stapel"


def _pfad(root, stapel_id: str) -> Path:
    return _ordner(root) / f"{_slug(stapel_id)}.json"


def _laden(root, stapel_id: str) -> dict | None:
    try:
        return json.loads(_pfad(root, stapel_id).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return None


def _speichern(root, daten: dict) -> None:
    p = _pfad(root, daten["id"])
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(daten, ensure_ascii=False, indent=2), encoding="utf-8")


def stapel_anlegen(root, name: str, karten: list[dict]) -> dict:
    """Einen Lernstapel aus Frage/Antwort-Paaren anlegen (oder um neue Karten ergaenzen, wenn er existiert)."""
    name = str(name or "").strip()
    if not name:
        return {"ok": False, "error": "Bitte einen Namen fuer den Stapel angeben."}
    paare = []
    for k in (karten or []):
        if not isinstance(k, dict):
            continue
        frage = str(k.get("frage", "")).strip()
        antwort = str(k.get("antwort", "")).strip()
        if frage and antwort:
            paare.append((frage, antwort))
    if not paare:
        return {"ok": False, "error": "Keine gueltigen Karten (je Karte brauchen Frage UND Antwort)."}
    sid = _slug(name)
    daten = _laden(root, sid) or {"id": sid, "name": name, "karten": []}
    naechste = max([k.get("nr", 0) for k in daten["karten"]], default=0)
    heute = _heute().isoformat()
    for frage, antwort in paare:
        naechste += 1
        daten["karten"].append({"nr": naechste, "frage": frage, "antwort": antwort,
                                "box": 1, "faellig": heute, "richtig": 0, "falsch": 0})
    _speichern(root, daten)
    return {"ok": True, "id": sid, "name": daten["name"], "karten_gesamt": len(daten["karten"]),
            "neu": len(paare)}


def stapel_liste(root) -> list[dict]:
    """Alle Stapel mit Kennzahlen (gesamt, heute faellig, gelernt)."""
    ordner = _ordner(root)
    aus = []
    if not ordner.exists():
        return aus
    heute = _heute().isoformat()
    for p in sorted(ordner.glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        karten = d.get("karten", [])
        faellig = sum(1 for k in karten if k.get("faellig", heute) <= heute)
        gelernt = sum(1 for k in karten if k.get("box", 1) >= _MAX_BOX)
        aus.append({"id": d.get("id", p.stem), "name": d.get("name", p.stem),
                    "gesamt": len(karten), "faellig": faellig, "gelernt": gelernt})
    return aus


def naechste_karte(root, stapel_id: str) -> dict | None:
    """Die naechste faellige Karte (frage, antwort, nr) - oder None, wenn heute nichts faellig ist."""
    d = _laden(root, stapel_id)
    if not d:
        return None
    heute = _heute().isoformat()
    faellige = [k for k in d.get("karten", []) if k.get("faellig", heute) <= heute]
    if not faellige:
        return None
    # niedrigste Box zuerst (am wenigsten gekonnt), dann aelteste Faelligkeit
    faellige.sort(key=lambda k: (k.get("box", 1), k.get("faellig", heute), k.get("nr", 0)))
    k = faellige[0]
    return {"nr": k["nr"], "frage": k["frage"], "antwort": k["antwort"], "box": k.get("box", 1)}


def antwort_werten(root, stapel_id: str, nr: int, richtig: bool) -> dict:
    """Eine Karte als richtig/falsch verbuchen und die naechste Faelligkeit planen (Leitner)."""
    d = _laden(root, stapel_id)
    if not d:
        return {"ok": False, "error": "Stapel nicht gefunden."}
    ziel = next((k for k in d.get("karten", []) if k.get("nr") == nr), None)
    if ziel is None:
        return {"ok": False, "error": f"Karte {nr} gibt es in diesem Stapel nicht."}
    if richtig:
        ziel["box"] = min(ziel.get("box", 1) + 1, _MAX_BOX)
        ziel["richtig"] = ziel.get("richtig", 0) + 1
    else:
        ziel["box"] = 1
        ziel["falsch"] = ziel.get("falsch", 0) + 1
    naechste = _heute() + timedelta(days=_ABSTAND.get(ziel["box"], 0))
    ziel["faellig"] = naechste.isoformat()
    _speichern(root, d)
    return {"ok": True, "nr": nr, "box": ziel["box"], "richtig": bool(richtig),
            "naechste_faellig": ziel["faellig"], "gelernt": ziel["box"] >= _MAX_BOX}


def stand(root, stapel_id: str) -> dict:
    """Lernstand eines Stapels: gesamt, faellig, gelernt, Verteilung ueber die Boxen."""
    d = _laden(root, stapel_id)
    if not d:
        return {"ok": False, "error": "Stapel nicht gefunden."}
    heute = _heute().isoformat()
    karten = d.get("karten", [])
    boxen = {b: 0 for b in range(1, _MAX_BOX + 1)}
    for k in karten:
        boxen[min(max(k.get("box", 1), 1), _MAX_BOX)] += 1
    return {"ok": True, "id": d.get("id", stapel_id), "name": d.get("name", stapel_id),
            "gesamt": len(karten),
            "faellig": sum(1 for k in karten if k.get("faellig", heute) <= heute),
            "gelernt": sum(1 for k in karten if k.get("box", 1) >= _MAX_BOX),
            "boxen": boxen}


def stapel_loeschen(root, stapel_id: str) -> dict:
    """Einen Stapel loeschen (zerstoerend - der Aufrufer fragt vorher nach)."""
    p = _pfad(root, stapel_id)
    try:
        p.unlink()
        return {"ok": True, "id": _slug(stapel_id)}
    except FileNotFoundError:
        return {"ok": False, "error": "Stapel nicht gefunden."}
    except OSError as exc:
        return {"ok": False, "error": str(exc)}
