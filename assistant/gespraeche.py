"""Mehrere Gespraeche nebeneinander: jeder Faden ist ein eigener Verlauf auf der Platte.

Nova hat bisher genau EIN Gespraech; /neu setzt es zurueck. Hier kommt die Moeglichkeit dazu,
mehrere benannte Gespraeche ("Faeden") zu fuehren und zwischen ihnen umzuschalten - wie mehrere
Chats. Der gerade nicht aktive Faden bleibt vollstaendig erhalten (Modell-Verlauf UND Anzeige).

Dieses Modul ist reiner Speicher: es kennt den lebenden Provider nicht. Der Controller nimmt vor
dem Umschalten einen Abzug (provider.messages + die Anzeige) und uebergibt ihn hier zum Sichern;
beim Zurueckwechseln laedt er den gesicherten Stand und setzt ihn wieder ein.

Alles liegt lokal unter data/gespraeche/ - nichts geht ins Netz, und ein Update fasst data/ nie an.

Dateien:
  data/gespraeche/index.json   {"aktiv": id, "liste": [{id, titel, provider, erstellt, zuletzt}]}
  data/gespraeche/<id>.json    {"provider": name, "messages": [...], "anzeige": [...]}
"""
from __future__ import annotations

import json
import secrets
import time
from pathlib import Path
from typing import Any

MAX_FAEDEN = 50          # mehr braucht niemand - bremst versehentliches Zumuellen
_TITEL_MAX = 80          # Laenge eines Gespraechs-Titels
_ID_ZEICHEN = set("0123456789abcdef")


# ---------------------------------------------------------------- Pfade & kleine Helfer
def _ordner(root) -> Path:
    return Path(root) / "data" / "gespraeche"


def _index_pfad(root) -> Path:
    return _ordner(root) / "index.json"


def _faden_pfad(root, fid: str) -> Path:
    return _ordner(root) / f"{fid}.json"


def gueltige_id(fid: Any) -> str | None:
    """Nur was wir selbst vergeben: 1..16 Hex-Zeichen. Schuetzt vor Pfad-Tricks ueber /api."""
    s = str(fid or "")
    return s if 0 < len(s) <= 16 and all(c in _ID_ZEICHEN for c in s) else None


def _lese_json(pfad: Path, standard):
    try:
        return json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return standard


def _schreibe_json(pfad: Path, daten) -> None:
    """Sicher schreiben (erst daneben, dann umbenennen) - ein Absturz laesst nie eine halbe Datei zurueck.
    json.dumps ohne 'default': nicht serialisierbare Inhalte werfen hier TypeError (faengt der Controller)."""
    pfad.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(daten, ensure_ascii=False)
    tmp = pfad.with_suffix(pfad.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(pfad)


def _auto_titel(anzeige: list) -> str:
    """Titel aus der ersten eigenen Nachricht ableiten; sonst leer (die Oberflaeche zeigt dann ihren Platzhalter)."""
    for m in anzeige or []:
        if isinstance(m, dict) and m.get("role") == "user":
            t = " ".join(str(m.get("text") or "").split())
            if t:
                return t[:60]
    return ""


# ---------------------------------------------------------------- Index (Liste aller Faeden)
def _index(root) -> dict:
    daten = _lese_json(_index_pfad(root), {})
    if not isinstance(daten, dict):
        daten = {}
    sauber: list[dict] = []
    for e in daten.get("liste") or []:
        fid = gueltige_id(e.get("id")) if isinstance(e, dict) else None
        if not fid:
            continue
        jetzt = time.time()
        sauber.append({
            "id": fid,
            "titel": str(e.get("titel") or "")[:_TITEL_MAX],
            "provider": str(e.get("provider") or ""),
            "erstellt": float(e.get("erstellt") or 0) or jetzt,
            "zuletzt": float(e.get("zuletzt") or 0) or jetzt,
            # Aus Novas Chat-Gedaechtnis genommen ("vergiss den Chat X") - der Chat selbst bleibt.
            "vergessen": bool(e.get("vergessen")),
        })
    aktiv = gueltige_id(daten.get("aktiv"))
    if aktiv and not any(e["id"] == aktiv for e in sauber):
        aktiv = None
    return {"aktiv": aktiv, "liste": sauber}


def _speichere_index(root, idx: dict) -> None:
    _schreibe_json(_index_pfad(root), idx)


def _eintrag(idx: dict, fid: str) -> dict | None:
    return next((e for e in idx["liste"] if e["id"] == fid), None)


# ---------------------------------------------------------------- oeffentliche Schnittstelle
def liste(root) -> dict:
    """{"aktiv": id|None, "liste": [...]} - zuletzt benutzte zuerst."""
    idx = _index(root)
    idx["liste"].sort(key=lambda e: e["zuletzt"], reverse=True)
    return idx


def neu(root, provider_name: str, titel: str = "") -> str:
    """Legt einen neuen, leeren Faden an, macht ihn aktiv und gibt seine id zurueck."""
    idx = _index(root)
    if len(idx["liste"]) >= MAX_FAEDEN:
        raise ValueError(f"Es gibt schon {MAX_FAEDEN} Gespraeche - bitte raeume zuerst eins weg.")
    fid = secrets.token_hex(6)
    while _eintrag(idx, fid) is not None:          # extrem unwahrscheinlich, aber sicher ist sicher
        fid = secrets.token_hex(6)
    jetzt = time.time()
    idx["liste"].append({"id": fid, "titel": str(titel or "")[:_TITEL_MAX],
                         "provider": str(provider_name or ""), "erstellt": jetzt, "zuletzt": jetzt})
    idx["aktiv"] = fid
    _speichere_index(root, idx)
    _schreibe_json(_faden_pfad(root, fid), {"provider": str(provider_name or ""), "messages": [], "anzeige": []})
    return fid


def sichern(root, fid: str, provider_name: str, messages: list, anzeige: list, titel: str | None = None) -> None:
    """Stand eines Fadens schreiben. titel=None: Titel automatisch aus der ersten Nachricht, falls noch keiner."""
    fid = gueltige_id(fid)
    if not fid:
        return
    idx = _index(root)
    e = _eintrag(idx, fid)
    if e is None:
        return
    e["zuletzt"] = time.time()
    e["provider"] = str(provider_name or "")
    if titel is not None:
        e["titel"] = str(titel)[:_TITEL_MAX]
    elif not e["titel"]:
        e["titel"] = _auto_titel(anzeige)
    _speichere_index(root, idx)
    _schreibe_json(_faden_pfad(root, fid), {"provider": str(provider_name or ""),
                                            "messages": list(messages or []), "anzeige": list(anzeige or [])})


def laden(root, fid: str) -> dict | None:
    """{"provider", "messages", "anzeige"} eines Fadens, oder None wenn es ihn nicht (mehr) gibt."""
    fid = gueltige_id(fid)
    if not fid:
        return None
    daten = _lese_json(_faden_pfad(root, fid), None)
    if not isinstance(daten, dict):
        return None
    msgs = daten.get("messages")
    anz = daten.get("anzeige")
    return {"provider": str(daten.get("provider") or ""),
            "messages": msgs if isinstance(msgs, list) else [],
            "anzeige": anz if isinstance(anz, list) else []}


def aktiv_setzen(root, fid: str) -> None:
    idx = _index(root)
    e = _eintrag(idx, fid)
    if e is not None:
        idx["aktiv"] = fid
        e["zuletzt"] = time.time()
        _speichere_index(root, idx)


def umbenennen(root, fid: str, titel: str) -> bool:
    idx = _index(root)
    e = _eintrag(idx, fid)
    if e is None:
        return False
    neuer = " ".join(str(titel or "").split())[:_TITEL_MAX]
    e["titel"] = neuer      # leer erlaubt: die Oberflaeche zeigt dann wieder ihren Platzhalter
    _speichere_index(root, idx)
    return True


def vergessen_setzen(root, fid: str, vergessen: bool = True) -> bool:
    """Chat aus Novas Chat-Gedaechtnis nehmen (bzw. wieder aufnehmen). Der Chat selbst bleibt sichtbar."""
    idx = _index(root)
    e = _eintrag(idx, fid)
    if e is None:
        return False
    e["vergessen"] = bool(vergessen)
    _speichere_index(root, idx)
    return True


def loeschen(root, fid: str) -> bool:
    """Faden aus der Liste nehmen und seine Datei entfernen. Gibt False, wenn es ihn nicht gab."""
    idx = _index(root)
    e = _eintrag(idx, fid)
    if e is None:
        return False
    idx["liste"] = [x for x in idx["liste"] if x["id"] != fid]
    if idx.get("aktiv") == fid:
        idx["aktiv"] = None
    _speichere_index(root, idx)
    try:
        _faden_pfad(root, fid).unlink()
    except OSError:
        pass
    return True
