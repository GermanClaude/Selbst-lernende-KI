"""Eigene Reiter oben in der App (wie 'Chat' und 'Code' oben in Claude): angeheftete Anwendungen und eigene
Reiter mit Namen und Symbol. Der Mensch legt sie in der Reiterleiste an, Nova mit dem Werkzeug 'reiter'.

Gespeichert in data/reiter.json (Update fasst data/ nie an). Ein Reiter zeigt entweder auf eine Anwendung der App
('modus:<name>', z.B. modus:kirat) oder auf einen eigenen parallelen Chat ('chat').
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

DATEI = "reiter.json"
MAX_REITER = 16
MAX_NAME = 30
# Symbole, die die Oberflaeche zeichnen kann (Namen aus ICONS in app.js).
SYMBOLE = ("bot", "chat", "code", "scale", "users", "music", "mic", "globe", "shield", "bug", "cpu", "sparkles",
           "mail", "sun", "cap", "activity", "refresh", "palette", "smartphone", "sliders", "bell", "star",
           "folder", "image", "search", "zap", "book")
# Anwendungen der App, die ein Reiter oeffnen kann (Namen aus MODI in app.js).
ANWENDUNGEN = ("entwicklerteam", "kirat", "proben", "musik", "automaton", "mitschnitt", "werkstatt", "webcrawler",
               "virenscan", "adblocker", "lernen", "geraete", "dauer", "waechter", "zugaenge", "mail", "tagesbrief",
               "modi", "strata", "einstellungen", "aktivitaet", "farben", "design", "wegwerfmail", "kopplung", "schutz",
               "discord", "telefon")


class ReiterFehler(ValueError):
    pass


def _datei(root) -> Path:
    return Path(root) / "data" / DATEI


def laden(root) -> list[dict]:
    try:
        d = json.loads(_datei(root).read_text(encoding="utf-8"))
        return [r for r in d if isinstance(r, dict) and r.get("id")] if isinstance(d, list) else []
    except Exception:  # noqa: BLE001
        return []


def _speichern(root, liste: list[dict]) -> None:
    p = _datei(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(liste, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def _sauber(name: str) -> str:
    name = re.sub(r"[\x00-\x1f<>]", "", str(name or "")).strip()
    return name[:MAX_NAME]


def anlegen(root, name: str, symbol: str = "", ziel: str = "chat", von: str = "mensch") -> dict:
    """Neuer Reiter. ziel = 'chat' (eigener paralleler Chat) oder 'modus:<anwendung>'."""
    name = _sauber(name)
    if not name:
        raise ReiterFehler("Der Reiter braucht einen Namen.")
    ziel = str(ziel or "chat").strip().lower()
    if ziel != "chat":
        modus = ziel.split(":", 1)[1] if ziel.startswith("modus:") else ziel
        if modus not in ANWENDUNGEN:
            raise ReiterFehler(f"Unbekannte Anwendung '{modus}'. Moeglich: chat oder " + ", ".join(ANWENDUNGEN))
        ziel = "modus:" + modus
    symbol = str(symbol or "").strip().lower()
    if symbol not in SYMBOLE:
        symbol = "chat" if ziel == "chat" else "sparkles"
    liste = laden(root)
    if len(liste) >= MAX_REITER:
        raise ReiterFehler(f"Mehr als {MAX_REITER} eigene Reiter gehen nicht - erst einen entfernen.")
    if ziel != "chat" and any(r.get("ziel") == ziel for r in liste):
        raise ReiterFehler("Diese Anwendung hat schon einen Reiter.")
    reiter = {"id": f"r{int(time.time() * 1000) % 10_000_000_000}", "name": name, "symbol": symbol, "ziel": ziel,
              "von": "nova" if von == "nova" else "mensch"}
    while any(r["id"] == reiter["id"] for r in liste):
        reiter["id"] += "x"
    liste.append(reiter)
    _speichern(root, liste)
    return reiter


def entfernen(root, rid: str) -> bool:
    liste = laden(root)
    rest = [r for r in liste if r.get("id") != rid]
    if len(rest) == len(liste):
        return False
    _speichern(root, rest)
    return True


def aendern(root, rid: str, name: str | None = None, symbol: str | None = None) -> dict:
    liste = laden(root)
    for r in liste:
        if r.get("id") == rid:
            if name is not None:
                n = _sauber(name)
                if not n:
                    raise ReiterFehler("Der Reiter braucht einen Namen.")
                r["name"] = n
            if symbol is not None and str(symbol).lower() in SYMBOLE:
                r["symbol"] = str(symbol).lower()
            _speichern(root, liste)
            return r
    raise ReiterFehler("Diesen Reiter gibt es nicht (mehr).")


def aktion(root, body: dict) -> dict:
    """POST /api/reiter: {aktion: anlegen|entfernen|aendern, ...} -> {ok, reiter: [...]}."""
    b = body if isinstance(body, dict) else {}
    akt = str(b.get("aktion") or "")
    try:
        if akt == "anlegen":
            neu = anlegen(root, b.get("name"), b.get("symbol"), b.get("ziel") or "chat")
            return {"ok": True, "neu": neu, "reiter": laden(root)}
        if akt == "entfernen":
            return {"ok": entfernen(root, str(b.get("id") or "")), "reiter": laden(root)}
        if akt == "aendern":
            aendern(root, str(b.get("id") or ""), b.get("name"), b.get("symbol"))
            return {"ok": True, "reiter": laden(root)}
    except ReiterFehler as exc:
        return {"ok": False, "error": str(exc), "reiter": laden(root)}
    return {"ok": False, "error": "Unbekannte Aktion.", "reiter": laden(root)}
