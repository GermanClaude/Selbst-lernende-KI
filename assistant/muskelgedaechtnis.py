"""Muskelgedaechtnis (Wunschliste 1): einen PC-Ablauf macht Nova EINMAL mit KI - danach spielt sie ihn als festen
Ablauf ohne KI ab, in Millisekunden und ohne Kosten.

Ein Ablauf ist eine Liste von Schritten fuer das Werkzeug pc_ablauf (starten, klicken, eingeben, tippen, Tasten ...).
Platzhalter wie {text} oder {name} in den Schritten werden beim Abspielen mit neuen Werten gefuellt ("Schreib in den
Editor: {text}"). Optional hat ein Ablauf Ausloeser-Saetze: tippt der Mensch genau so einen Satz ("Feierabend"),
laeuft der Ablauf sofort, ganz ohne Gehirn-Runde (assistant/app/controller.py: _sofort_aktion).

Gespeichert in <root>/data/ablaeufe.json (Nutzerdaten, bleiben bei Updates). Es werden nur Schritte gespeichert -
nie Passwoerter: Schritte mit Passwort-/PIN-/TAN-Feldern oder Werten, die wie Geheimnisse aussehen, lehnt Nova ab.
"""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

MAX_ABLAEUFE = 200
MAX_SCHRITTE = 60
MAX_NAME = 60
MAX_AUSLOESER = 5
_LOCK = threading.Lock()
_PLATZHALTER = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]{0,30})\}")
_GEHEIM_FELD = re.compile(r"passw|kennwort|\bpin(?:\b|code|field|nummer|eingabe|_)|\btan\b|cvc|cvv|sicherheitscode|"
                          r"password|secret|token|api.?key", re.I)


class AblaufFehler(ValueError):
    pass


def _pfad(root) -> Path:
    return Path(root) / "data" / "ablaeufe.json"


def _schluessel(name: str) -> str:
    return " ".join(str(name or "").lower().split())


def _norm_satz(text: str) -> str:
    t = re.sub(r"^\s*(?:hey\s+|hallo\s+|ok\s+)?nova[\s,:!]+", "", str(text or ""), flags=re.I)
    t = re.sub(r"[.!?\s]+$", "", t)
    return " ".join(t.lower().split())


def laden(root) -> dict:
    try:
        daten = json.loads(_pfad(root).read_text(encoding="utf-8"))
        if isinstance(daten, dict) and isinstance(daten.get("ablaeufe"), dict):
            return daten
    except (OSError, ValueError):
        pass
    return {"ablaeufe": {}}


def _speichern(root, daten: dict) -> None:
    pfad = _pfad(root)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    tmp = pfad.with_suffix(".tmp")
    tmp.write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(pfad)


def _geheimnis_pruefen(schritte: list[dict]) -> None:
    from .geheimnisse import verschleiere

    for i, s in enumerate(schritte, 1):
        for k, v in s.items():
            if isinstance(v, str):
                if _GEHEIM_FELD.search(k) or (k in ("element", "automation_id") and _GEHEIM_FELD.search(v)):
                    raise AblaufFehler(f"Schritt {i} betrifft ein Passwort-/PIN-Feld - so etwas merke ich mir nicht "
                                       "(dafuer gibt es den Tresor).")
                if verschleiere(v) != v:
                    raise AblaufFehler(f"Schritt {i} enthaelt etwas, das wie ein Schluessel/Geheimnis aussieht - das "
                                       "speichere ich nicht.")


def platzhalter(schritte: list[dict]) -> list[str]:
    """Alle {namen} in den Schritten (fuer die Anzeige und zum Pruefen beim Abspielen)."""
    gefunden: list[str] = []
    for s in schritte:
        for v in s.values():
            for m in _PLATZHALTER.findall(json.dumps(v, ensure_ascii=False)):
                if m not in gefunden:
                    gefunden.append(m)
    return gefunden


def fuellen(schritte: list[dict], werte: dict | None) -> list[dict]:
    """Platzhalter ersetzen. Fehlt ein Wert -> AblaufFehler (lieber nachfragen als Unsinn tippen)."""
    werte = {str(k): str(v) for k, v in (werte or {}).items()}

    def ersetzen(v):
        if isinstance(v, str):
            def eins(m):
                if m.group(1) not in werte:
                    raise AblaufFehler(f"Fuer den Platzhalter {{{m.group(1)}}} fehlt ein Wert.")
                return werte[m.group(1)]
            return _PLATZHALTER.sub(eins, v)
        if isinstance(v, list):
            return [ersetzen(x) for x in v]
        if isinstance(v, dict):
            return {k: ersetzen(x) for k, x in v.items()}
        return v

    return [ersetzen(dict(s)) for s in schritte]


def merken(root, name: str, schritte: list[dict], beschreibung: str = "", ausloeser: list[str] | None = None,
           dauer_ms: int = 0) -> dict:
    name = " ".join(str(name or "").split())[:MAX_NAME]
    if not name:
        raise AblaufFehler("Der Ablauf braucht einen Namen.")
    if not isinstance(schritte, list) or not schritte:
        raise AblaufFehler("Keine Schritte zum Merken.")
    if len(schritte) > MAX_SCHRITTE:
        raise AblaufFehler(f"Hoechstens {MAX_SCHRITTE} Schritte je Ablauf.")
    schritte = [dict(s) for s in schritte if isinstance(s, dict)]
    _geheimnis_pruefen(schritte)
    saetze = []
    for a in (ausloeser or [])[:MAX_AUSLOESER]:
        n = _norm_satz(a)
        if 2 <= len(n) <= 80 and n not in saetze:
            saetze.append(n)
    with _LOCK:
        daten = laden(root)
        alle = daten["ablaeufe"]
        key = _schluessel(name)
        if key not in alle and len(alle) >= MAX_ABLAEUFE:
            raise AblaufFehler(f"Schon {MAX_ABLAEUFE} Ablaeufe gespeichert - loesch erst alte.")
        # ein Ausloeser gehoert genau einem Ablauf
        for k, a in alle.items():
            if k != key:
                a["ausloeser"] = [s for s in a.get("ausloeser") or [] if s not in saetze]
        alt = alle.get(key) or {}
        eintrag = {"name": name, "schritte": schritte, "beschreibung": str(beschreibung or alt.get("beschreibung") or
                                                                         "")[:300],
                   "ausloeser": saetze or alt.get("ausloeser") or [], "erstellt": alt.get("erstellt") or time.time(),
                   "geaendert": time.time(), "abgespielt": int(alt.get("abgespielt") or 0),
                   "dauer_ms": int(dauer_ms or alt.get("dauer_ms") or 0)}
        alle[key] = eintrag
        _speichern(root, daten)
    return eintrag


def holen(root, name: str) -> dict | None:
    alle = laden(root)["ablaeufe"]
    key = _schluessel(name)
    if key in alle:
        return alle[key]
    teil = [a for k, a in alle.items() if key and key in k]
    return teil[0] if len(teil) == 1 else None


def liste(root) -> list[dict]:
    return sorted(laden(root)["ablaeufe"].values(), key=lambda a: -float(a.get("geaendert") or 0))


def loeschen(root, name: str) -> bool:
    with _LOCK:
        daten = laden(root)
        key = _schluessel(name)
        if key not in daten["ablaeufe"]:
            a = holen(root, name)
            if a is None:
                return False
            key = _schluessel(a["name"])
        daten["ablaeufe"].pop(key, None)
        _speichern(root, daten)
    return True


def abgespielt(root, name: str, dauer_ms: int) -> None:
    with _LOCK:
        daten = laden(root)
        a = daten["ablaeufe"].get(_schluessel(name))
        if a is None:
            return
        a["abgespielt"] = int(a.get("abgespielt") or 0) + 1
        a["zuletzt"] = time.time()
        a["dauer_ms"] = int(dauer_ms)
        _speichern(root, daten)


def ausloeser_finden(root, text: str) -> dict | None:
    """Passt der Satz des Menschen GENAU zu einem Ausloeser (ohne Platzhalter)? -> der Ablauf."""
    n = _norm_satz(text)
    if not n or len(n) > 80:
        return None
    for a in laden(root)["ablaeufe"].values():
        if n in (a.get("ausloeser") or []) and not platzhalter(a.get("schritte") or []):
            return a
    return None


def kurz(a: dict) -> str:
    teile = [f"\"{a['name']}\" ({len(a.get('schritte') or [])} Schritte"]
    if a.get("dauer_ms"):
        teile.append(f", zuletzt {a['dauer_ms']} ms")
    teile.append(")")
    p = platzhalter(a.get("schritte") or [])
    if p:
        teile.append(" - Werte: " + ", ".join(p))
    if a.get("ausloeser"):
        teile.append(" - Ausloeser: " + ", ".join(f"\"{s}\"" for s in a["ausloeser"]))
    if a.get("beschreibung"):
        teile.append(f" - {a['beschreibung']}")
    return "".join(teile)
