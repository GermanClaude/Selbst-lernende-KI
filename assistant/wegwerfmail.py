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


# ---------------------------------------------------------------- Tageslimit fuer NEUE Postfaecher
# Auf Besitzer-Wunsch ist die Wegwerf-Mail fuer alle frei - begrenzt wird NUR das Neu-Anlegen pro Tag.
# Bestehende Postfaecher bleiben jederzeit nutzbar (wechseln, lesen, loeschen).
#   frei (kein Premium): 2/Tag · Premium: 10/Tag · Premium Max/Allrounder/Entwickler/Owner: unbegrenzt.
_UNBEGRENZT = ("max", "allrounder", "dev", "owner")


def heute() -> str:
    """Heutiges Datum (Ortszeit) als 'JJJJ-MM-TT' - der Zaehler wird pro Kalendertag gefuehrt."""
    from datetime import date
    return date.today().isoformat()


def tageslimit(stufe: str | None) -> int | None:
    """Wie viele NEUE Postfaecher pro Tag erlaubt sind. None = unbegrenzt."""
    if stufe in _UNBEGRENZT:
        return None
    if stufe == "premium":
        return 10
    return 2


def zaehler_fuer_tag(daten, heute_: str) -> int:
    """Wie viele heute schon angelegt wurden (bei Tageswechsel 0 - robust gegen altes Datum)."""
    if isinstance(daten, dict) and daten.get("datum") == heute_:
        try:
            return max(0, int(daten.get("neu") or 0))
        except (TypeError, ValueError):
            return 0
    return 0


def darf_anlegen(daten, stufe: str | None, heute_: str) -> tuple[bool, int | None, int]:
    """Darf heute noch ein Postfach angelegt werden? -> (erlaubt, limit_oder_None, schon_benutzt)."""
    limit = tageslimit(stufe)
    benutzt = zaehler_fuer_tag(daten, heute_)
    return (limit is None or benutzt < limit), limit, benutzt


def nach_anlegen(daten, heute_: str) -> dict:
    """Den Tageszaehler nach einem erfolgreichen Anlegen hochzaehlen (mit Tageswechsel-Reset)."""
    return {"datum": heute_, "neu": zaehler_fuer_tag(daten, heute_) + 1}


def limit_meldung(stufe: str | None, limit: int | None) -> str:
    """Freundliche, ehrliche Meldung wenn das Tageslimit erreicht ist - mit Premium-Hinweis,
    aber OHNE den Freischalt-Befehl zu nennen (Besitzer-Wunsch)."""
    if limit is None:
        return "Fuer heute ist das Tageslimit erreicht."
    if stufe == "premium":
        return (f"Fuer heute sind deine {limit} Wegwerf-Adressen angelegt. "
                "Premium Max hebt das Limit ganz auf - dann sind es beliebig viele pro Tag.")
    return (f"Fuer heute sind deine {limit} kostenlosen Wegwerf-Adressen angelegt. "
            "Premium schaltet 10 pro Tag frei, Premium Max unbegrenzt.")
