"""Wegwerf-E-Mail-Postfach: eine temporaere Adresse fuer Anmeldungen, ohne die echte Adresse herzugeben.

Nutzt den kostenlosen, schluessellosen Dienst mail.tm (REST-API). Ablauf:
  1. erzeuge()        - legt ein Wegwerf-Postfach an und gibt {adresse, token, passwort} zurueck
  2. nachrichten(tok) - listet die eingegangenen Mails (neueste zuerst)
  3. nachricht(tok,id)- holt eine Mail im Volltext

Alles bleibt lokal: es wird NUR eine Wegwerf-Adresse angelegt (keine echten Nutzerdaten gehen raus).
Der HTTP-Zugriff ist ueber `http` austauschbar, damit Tests ohne Netz laufen.
  http(method, url, token=None, body=None) -> (status:int, roh:bytes)
"""
from __future__ import annotations

import json
import random
import string
import urllib.error
import urllib.request

_BASE = "https://api.mail.tm"


class WegwerfFehler(Exception):
    pass


def _http(method: str, url: str, token: str | None = None, body: dict | None = None):
    daten = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Accept": "application/json"}
    if daten is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, data=daten, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return getattr(r, "status", 200), r.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()
    except urllib.error.URLError as exc:
        raise WegwerfFehler("Der Wegwerf-Mail-Dienst war nicht erreichbar - bist du online? "
                            f"({getattr(exc, 'reason', exc)})") from exc


def _json(roh: bytes) -> dict:
    try:
        d = json.loads(roh or b"{}")
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def _mitglieder(roh: bytes) -> list:
    d = _json(roh)
    m = d.get("hydra:member")
    return m if isinstance(m, list) else []


def erzeuge(http=None) -> dict:
    """Legt ein neues Wegwerf-Postfach an. Gibt {adresse, token, passwort} zurueck."""
    call = http or _http
    status, roh = call("GET", _BASE + "/domains")
    domain = next((d.get("domain") for d in _mitglieder(roh)
                   if d.get("domain") and d.get("isActive", True)), None)
    if not domain:
        raise WegwerfFehler("Gerade ist kein Wegwerf-Mail-Server frei. Bitte spaeter noch einmal.")
    nutzer = "".join(random.choices(string.ascii_lowercase + string.digits, k=12))
    passwort = "".join(random.choices(string.ascii_letters + string.digits, k=16))
    adresse = f"{nutzer}@{domain}"
    status, _ = call("POST", _BASE + "/accounts", None, {"address": adresse, "password": passwort})
    if status not in (200, 201):
        raise WegwerfFehler("Konnte gerade kein Postfach anlegen (Dienst ueberlastet?). Spaeter erneut.")
    status, roh = call("POST", _BASE + "/token", None, {"address": adresse, "password": passwort})
    token = _json(roh).get("token")
    if not token:
        raise WegwerfFehler("Konnte das neue Postfach nicht oeffnen. Bitte noch einmal versuchen.")
    return {"adresse": adresse, "token": str(token), "passwort": passwort}


def nachrichten(token: str, http=None) -> list:
    """Eingegangene Mails (neueste zuerst): [{id, von, betreff, intro, datum, gesehen}]."""
    call = http or _http
    status, roh = call("GET", _BASE + "/messages", token)
    if status == 401:
        raise WegwerfFehler("Das Postfach ist abgelaufen - bitte ein neues anlegen.")
    out = []
    for m in _mitglieder(roh):
        von = m.get("from") or {}
        out.append({"id": m.get("id"),
                    "von": von.get("address") or von.get("name") or "?",
                    "betreff": m.get("subject") or "(kein Betreff)",
                    "intro": m.get("intro") or "",
                    "datum": m.get("createdAt") or "",
                    "gesehen": bool(m.get("seen"))})
    return out


def nachricht(token: str, mid: str, http=None) -> dict:
    """Eine Mail im Volltext: {id, von, betreff, datum, text}."""
    call = http or _http
    status, roh = call("GET", f"{_BASE}/messages/{mid}", token)
    if status == 404:
        raise WegwerfFehler("Diese Nachricht gibt es nicht mehr.")
    m = _json(roh)
    von = m.get("from") or {}
    text = m.get("text") or ""
    if not text and isinstance(m.get("html"), list):
        text = "\n".join(str(t) for t in m["html"])
    return {"id": m.get("id"),
            "von": von.get("address") or von.get("name") or "?",
            "betreff": m.get("subject") or "(kein Betreff)",
            "datum": m.get("createdAt") or "",
            "text": text}
