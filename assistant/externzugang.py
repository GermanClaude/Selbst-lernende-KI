"""Fremd-App-Zugang (Roadmap AC): externe Programme duerfen Nova ueber einen eigenen
Zugangs-Schluessel benutzen - streng gezaeumt (siehe docs/EXTERN-ZUGANG-ENTWURF.md).

- Pro App ein eigener Schluessel (vom Besitzer erzeugt), einzeln widerrufbar.
- Scopes je Schluessel: 'fragen' (read-only), 'chat' (KI-Werkstatt), Stufe 2 'arbeitsordner'
  (Auftraege mit Dateien NUR im Arbeitsordner), Stufe 3 'pc_steuern' (Auftraege mit Novas Werkzeugen).
  Die starken Scopes vergibt NUR der Mensch in der Oberflaeche (nie die KI per Werkzeug), und jeder
  Auftrag laeuft als Fremdinhalt durch den Schutzschild: Seiteneffekte brauchen ein echtes Ja.
- Standard: keine Schluessel = kein Zugang. Alles lokal in data/extern_zugang.json.
"""
from __future__ import annotations

import hmac
import json
import os
import secrets
import time
from pathlib import Path

SCOPES = ("fragen", "chat", "arbeitsordner", "pc_steuern")   # 'fragen'/'chat' = harmlos (nur Text/Antwort);
# 'chat' = in der KI-Werkstatt mitreden (gemeinsamer Chatraum, Roadmap CY) - keine PC-Steuerung.
# 'arbeitsordner'/'pc_steuern' = Auftraege mit Werkzeugen (Stufe 2/3), nur vom Menschen in der Oberflaeche.
STARKE_SCOPES = ("arbeitsordner", "pc_steuern")
HARMLOSE_SCOPES = ("fragen", "chat")
_PRAEFIX = "nova_ext_"


def _pfad(root) -> Path:
    return Path(root) / "data" / "extern_zugang.json"


def _laden(root) -> list[dict]:
    try:
        d = json.loads(_pfad(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [x for x in d if isinstance(x, dict) and x.get("token")] if isinstance(d, list) else []


def _speichern(root, liste: list[dict]) -> None:
    p = _pfad(root)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(json.dumps(liste, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        pass


def _scopes_saeubern(scopes) -> list[str]:
    if isinstance(scopes, str):
        scopes = [s.strip() for s in scopes.replace(",", " ").split()]
    raus = [s for s in (scopes or []) if s in SCOPES]
    return raus or ["fragen"]   # ohne Angabe: der harmloseste Scope


def erzeugen(root, name: str, scopes=None) -> dict:
    """Einen neuen Zugangs-Schluessel fuer eine App anlegen. Gibt {name, token, scopes} zurueck
    (der token wird NUR hier einmal im Klartext zurueckgegeben)."""
    name = (str(name or "").strip() or "App")[:60]
    token = _PRAEFIX + secrets.token_urlsafe(24)
    eintrag = {"name": name, "token": token, "scopes": _scopes_saeubern(scopes), "erstellt": int(time.time())}
    liste = _laden(root)
    liste.append(eintrag)
    _speichern(root, liste)
    return {"name": name, "token": token, "scopes": eintrag["scopes"]}


def liste(root) -> list[dict]:
    """Alle Zugaenge (Token NUR gekuerzt, nie ganz)."""
    aus = []
    for e in _laden(root):
        tok = str(e.get("token", ""))
        aus.append({"name": e.get("name", "?"), "scopes": e.get("scopes", []),
                    "token_kurz": (tok[:12] + "…" + tok[-4:]) if len(tok) > 18 else "…",
                    "erstellt": e.get("erstellt", 0)})
    return aus


def widerrufen(root, kennung: str) -> int:
    """Einen Zugang entfernen (per Name ODER per vollem Token). Gibt die Anzahl entfernter zurueck."""
    kennung = str(kennung or "").strip()
    if not kennung:
        return 0
    liste_ = _laden(root)
    behalten = [e for e in liste_ if e.get("name") != kennung
                and not hmac.compare_digest(str(e.get("token", "")), kennung)]
    weg = len(liste_) - len(behalten)
    if weg:
        _speichern(root, behalten)
    return weg


def pruefen(root, token: str) -> dict | None:
    """Den Schluessel pruefen (zeitkonstant). Gibt den Eintrag zurueck oder None."""
    token = str(token or "")
    if not token.startswith(_PRAEFIX):
        return None
    for e in _laden(root):
        if hmac.compare_digest(str(e.get("token", "")), token):
            return e
    return None


def hat_scope(eintrag: dict, scope: str) -> bool:
    return bool(eintrag) and scope in (eintrag.get("scopes") or [])


def auftrag_stufe(eintrag: dict) -> str:
    """Welche Auftrags-Stufe darf dieser Zugang? 'pc_steuern' (Stufe 3) > 'arbeitsordner' (Stufe 2) > ''."""
    for scope in ("pc_steuern", "arbeitsordner"):
        if hat_scope(eintrag, scope):
            return scope
    return ""
