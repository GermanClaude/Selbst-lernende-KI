"""Waechter / Ausloeser (Roadmap CZ, Stufe 1 - sicher): Nova schaut im Hintergrund auf ein paar Dinge
am PC und MELDET sich von selbst, wenn ein von DIR gesetzter Ausloeser zutrifft (z. B. CPU zu hoch,
Akku niedrig, eine neue .exe im Download-Ordner, ein bestimmter Prozess laeuft).

Bewusst NUR beobachten + melden - kein Anrufen/Senden/Handeln nach aussen (das bliebe an die
Sicherheitsregeln gebunden und ist eine spaetere, eigene Stufe). Standardmaessig AUS. Alles lokal in
data/waechter.json. Die Ausloeser definierst DU; Nova erfindet sich keine.

Dieses Modul ist die reine Logik (CRUD + 'welche Regel feuert bei diesem Schnappschuss') - gut testbar.
Den Schnappschuss (CPU/RAM/Akku/Speicher/neue EXE/Prozesse) baut der Controller.
"""
from __future__ import annotations

import json
import os
import secrets
import time
from pathlib import Path

# typ -> (Anzeigename, Richtung, Standard-Schwelle, Einheit). Richtung 'ueber' feuert bei >= Schwelle,
# 'unter' bei <= Schwelle; 'text'/'ereignis' brauchen keine Zahl.
TYPEN = {
    "cpu":         ("CPU-Auslastung zu hoch",          "ueber",  90,  "%"),
    "ram":         ("Arbeitsspeicher zu voll",         "ueber",  90,  "%"),
    "akku":        ("Akku niedrig",                    "unter",  20,  "%"),
    "akku_voll":   ("Akku voll (Ladegeraet ziehen)",   "ueber",  80,  "%"),
    "speicher":    ("Wenig freier Speicher",           "unter",  10,  "GB"),
    "neue_exe":    ("Neue .exe (Downloads/Desktop)",   "ereignis", 0, ""),
    "prozess":     ("Bestimmter Prozess laeuft",       "text",   0,   ""),
    "prozess_weg": ("Bestimmter Prozess NICHT mehr da", "text",  0,   ""),
}
MAX_REGELN = 40
MAX_ALARME = 50
STANDARD_COOLDOWN_MIN = 30


def _pfad(root) -> Path:
    return Path(root) / "data" / "waechter.json"


def laden(root) -> dict:
    try:
        d = json.loads(_pfad(root).read_text(encoding="utf-8"))
        if isinstance(d, dict):
            d.setdefault("an", False)
            d.setdefault("regeln", [])
            d.setdefault("alarme", [])
            d.setdefault("gesehen_exe", [])
            if isinstance(d["regeln"], list):
                return d
    except (OSError, ValueError):
        pass
    return {"an": False, "regeln": [], "alarme": [], "gesehen_exe": []}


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
    return {"an": bool(d.get("an")), "regeln": list(d.get("regeln") or []),
            "alarme": list(d.get("alarme") or [])[-MAX_ALARME:], "typen": _typen_info()}


def _typen_info() -> list[dict]:
    return [{"typ": t, "name": v[0], "richtung": v[1], "standard": v[2], "einheit": v[3]}
            for t, v in TYPEN.items()]


def an_ist(root) -> bool:
    return bool(laden(root).get("an"))


def an_setzen(root, an: bool) -> dict:
    d = laden(root)
    d["an"] = bool(an)
    _speichern(root, d)
    return zustand(root)


def hinzufuegen(root, typ: str, schwelle=None, wert: str = "", cooldown_min: int = STANDARD_COOLDOWN_MIN,
                aktion: str = "") -> dict:
    typ = (str(typ or "")).strip().lower()
    if typ not in TYPEN:
        return {}
    d = laden(root)
    if len(d.get("regeln") or []) >= MAX_REGELN:
        return {}
    try:
        sch = float(schwelle) if schwelle not in (None, "") else float(TYPEN[typ][2])
    except (TypeError, ValueError):
        sch = float(TYPEN[typ][2])
    try:
        cd = max(1, min(1440, int(cooldown_min)))
    except (TypeError, ValueError):
        cd = STANDARD_COOLDOWN_MIN
    # 'aktion' (optional): ein in eigenen Worten beschriebener Auftrag, den Nova beim Ausloesen VORSCHLAEGT
    # (nicht selbst ausfuehrt) - bewusst freigabepflichtig: nichts laeuft unbeaufsichtigt.
    regel = {"id": secrets.token_hex(4), "typ": typ, "schwelle": sch,
             "wert": (str(wert or "")).strip()[:80], "aktiv": True, "cooldown_min": cd, "letzte": 0.0,
             "aktion": (str(aktion or "")).strip()[:200]}
    d["regeln"] = list(d.get("regeln") or []) + [regel]
    _speichern(root, d)
    return regel


def entfernen(root, regel_id: str) -> int:
    d = laden(root)
    vorher = len(d.get("regeln") or [])
    d["regeln"] = [r for r in (d.get("regeln") or []) if r.get("id") != str(regel_id)]
    weg = vorher - len(d["regeln"])
    if weg:
        _speichern(root, d)
    return weg


def umschalten(root, regel_id: str) -> dict:
    d = laden(root)
    for r in d.get("regeln") or []:
        if r.get("id") == str(regel_id):
            r["aktiv"] = not r.get("aktiv", True)
    _speichern(root, d)
    return zustand(root)


def _regel_text(regel: dict, snapshot: dict) -> str:
    typ = regel.get("typ")
    name = TYPEN.get(typ, (typ,))[0]
    if typ == "cpu":
        return f"{name}: jetzt {snapshot.get('cpu')} % (Grenze {int(regel.get('schwelle', 0))} %)."
    if typ == "ram":
        return f"{name}: jetzt {snapshot.get('ram')} % (Grenze {int(regel.get('schwelle', 0))} %)."
    if typ == "akku":
        return f"{name}: jetzt {snapshot.get('akku')} % (Grenze {int(regel.get('schwelle', 0))} %)."
    if typ == "akku_voll":
        return f"{name}: jetzt {snapshot.get('akku')} % und am Netz - du kannst das Ladegeraet ziehen."
    if typ == "speicher":
        return f"{name}: nur noch {snapshot.get('speicher_gb')} GB frei (Grenze {int(regel.get('schwelle', 0))} GB)."
    if typ == "neue_exe":
        namen = ", ".join((snapshot.get("neue_exe") or [])[:6])
        return f"{name}: {namen}"
    if typ == "prozess":
        return f"{name}: '{regel.get('wert')}' laeuft gerade."
    if typ == "prozess_weg":
        return f"{name}: '{regel.get('wert')}' laeuft nicht (mehr)."
    return name


def feuert(regel: dict, snapshot: dict) -> bool:
    """Trifft die Bedingung der Regel JETZT zu (ohne Cooldown)? snapshot: cpu/ram/akku (%),
    speicher_gb, am_netz, neue_exe (Liste), prozesse (Menge kleingeschriebener Namen)."""
    if not regel.get("aktiv", True):
        return False
    typ = regel.get("typ")
    sch = regel.get("schwelle", 0)

    def num(k):
        v = snapshot.get(k)
        return float(v) if isinstance(v, (int, float)) else None

    if typ == "cpu":
        v = num("cpu"); return v is not None and v >= sch
    if typ == "ram":
        v = num("ram"); return v is not None and v >= sch
    if typ == "akku":
        v = num("akku")
        return v is not None and v <= sch and not snapshot.get("am_netz")   # am Netz ist niedrig egal
    if typ == "akku_voll":
        v = num("akku")
        return v is not None and v >= sch and bool(snapshot.get("am_netz"))  # voll UND noch am Netz
    if typ == "speicher":
        v = num("speicher_gb"); return v is not None and v <= sch
    if typ == "neue_exe":
        return bool(snapshot.get("neue_exe"))
    if typ == "prozess":
        w = (regel.get("wert") or "").strip().lower()
        return bool(w) and w in {str(p).lower() for p in (snapshot.get("prozesse") or [])}
    if typ == "prozess_weg":
        # Nur bei vorhandener (nicht-leerer) Prozessliste; leere Liste = Lesefehler, kein Fehlalarm.
        w = (regel.get("wert") or "").strip().lower()
        procs = snapshot.get("prozesse")
        return bool(w) and bool(procs) and w not in {str(p).lower() for p in procs}
    return False


def pruefen(regeln: list, snapshot: dict, jetzt: float | None = None) -> list[dict]:
    """Welche Regeln feuern JETZT (Bedingung erfuellt UND Cooldown vorbei)? Gibt [{id, typ, text}]
    zurueck. Aendert nichts - der Aufrufer merkt sich 'letzte' fuer die gefeuerten Regeln."""
    jetzt = jetzt if jetzt is not None else time.time()
    aus = []
    for r in regeln or []:
        if not feuert(r, snapshot):
            continue
        cd = max(1, int(r.get("cooldown_min") or STANDARD_COOLDOWN_MIN)) * 60
        if jetzt - float(r.get("letzte") or 0) < cd:
            continue
        aus.append({"id": r.get("id"), "typ": r.get("typ"), "text": _regel_text(r, snapshot),
                    "aktion": (r.get("aktion") or "")})
    return aus


def gefeuert_merken(root, ids: list, jetzt: float | None = None, alarm_texte: list | None = None,
                    alarm_aktionen: list | None = None) -> None:
    """'letzte' der gefeuerten Regeln setzen + die Meldungen ins Alarm-Protokoll (fuer die UI).
    'alarm_aktionen' (parallel zu den Texten): der vorgeschlagene Schritt - die App zeigt dazu einen
    Knopf, der ihn als normale Chat-Nachricht an Nova gibt (ausgefuehrt wird nie von selbst)."""
    jetzt = jetzt if jetzt is not None else time.time()
    d = laden(root)
    ids = set(ids or [])
    for r in d.get("regeln") or []:
        if r.get("id") in ids:
            r["letzte"] = jetzt
    aktionen = list(alarm_aktionen or [])
    for i, text in enumerate(alarm_texte or []):
        eintrag = {"zeit": int(jetzt), "text": text}
        aktion = str(aktionen[i] if i < len(aktionen) else "").strip()
        if aktion:
            eintrag["aktion"] = aktion[:200]
        d["alarme"] = (list(d.get("alarme") or []) + [eintrag])[-MAX_ALARME:]
    _speichern(root, d)


def gesehen_exe(root) -> set:
    return {str(x) for x in (laden(root).get("gesehen_exe") or [])}


def gesehen_exe_setzen(root, pfade) -> None:
    d = laden(root)
    d["gesehen_exe"] = sorted({str(p) for p in pfade})[-2000:]
    _speichern(root, d)
