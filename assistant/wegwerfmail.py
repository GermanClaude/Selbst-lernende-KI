"""Wegwerf-E-Mail-Postfach: eine temporaere Adresse fuer Anmeldungen, ohne die echte Adresse herzugeben.

Nutzt kostenlose, SCHLUESSELLOSE Dienste (keine Anmeldung, kein API-Key): mail.tm, bei Drosselung/
Ausfall weicht Nova automatisch auf den baugleichen Dienst mail.gw aus, und wenn beide (gleicher
Betreiber) keine Domain frei haben oder tot sind, auf den unabhaengigen Dienst Guerrilla Mail. Ablauf:
  1. erzeuge()        - legt ein Wegwerf-Postfach an und gibt {adresse, token, passwort, server} zurueck
  2. nachrichten(tok) - listet die eingegangenen Mails (neueste zuerst)
  3. nachricht(tok,id)- holt eine Mail im Volltext

Alles bleibt lokal: es wird NUR eine Wegwerf-Adresse angelegt (keine echten Nutzerdaten gehen raus).
Ein Postfach lebt immer auf GENAU EINEM Server (Adresse/Token sind serverspezifisch) - deshalb merkt
sich das Postfach seinen `server`, und `nachrichten`/`nachricht` fragen genau dort nach.

Der HTTP-Zugriff ist ueber `http` austauschbar, damit Tests ohne Netz laufen.
  http(method, pfad, token=None, body=None) -> (status:int, roh:bytes)

Hinweis zur Ehrlichkeit: Eine Wegwerf-Mail MUSS Post von aussen empfangen koennen, dafuer braucht es
zwingend einen Mailserver im Internet. Ganz ohne externen Dienst geht das technisch nicht - aber ohne
jede Anmeldung und ohne Schluessel, und alles Weitere passiert in der App.
"""
from __future__ import annotations

import json
import secrets
import string
import time
import urllib.error
import urllib.request

# Schluessellose, anmeldungsfreie Wegwerf-Mail-Dienste mit gleicher API (Hydra/JSON-LD).
# Reihenfolge = Vorzug; mail.gw ist der Ausweichserver, falls mail.tm drosselt oder down ist.
_SERVER = ("https://api.mail.tm", "https://api.mail.gw")
_BASE = _SERVER[0]        # Standardserver (auch rueckwaertskompatibel fuer alte, serverlose Postfaecher)

_MAX_VERSUCHE = 2         # je Server: so oft bei Drosselung (429/503) erneut versuchen
_MAX_WARTEN = 2.0        # Sekunden, Obergrenze fuer eine einzelne Wartezeit


class WegwerfFehler(Exception):
    pass


class _Drossel(WegwerfFehler):
    """Intern: der Dienst drosselt gerade (HTTP 429/503). Fuehrt zum Ausweichen auf den naechsten Server."""


def _retry_after(exc) -> float | None:
    """Liest den 'Retry-After'-Hinweis des Servers (Sekunden), falls vorhanden."""
    try:
        kopf = getattr(exc, "headers", None)
        wert = kopf.get("Retry-After") if kopf else None
        return float(wert) if wert else None
    except (TypeError, ValueError):
        return None


def _einmal(method: str, url: str, token: str | None = None, body: dict | None = None):
    """Genau ein HTTP-Aufruf. Gibt (status, roh) zurueck; HTTPError wird zu (code, body), URLError fliegt."""
    daten = json.dumps(body).encode("utf-8") if body is not None else None
    # Gezielt JSON-LD (Hydra) anfordern: mail.tm liefert bei "application/json" seit Ende 2026 eine nackte
    # Liste statt des Objekts mit "hydra:member" - mit ld+json kommt zuverlaessig das Objekt. _mitglieder
    # versteht zur Sicherheit beide Formen.
    headers = {"Accept": "application/ld+json, application/json"}
    if daten is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, data=daten, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=20) as r:
        return getattr(r, "status", 200), r.read()


def _http(method: str, pfad: str, token: str | None = None, body: dict | None = None, server: str | None = None):
    """Ein Aufruf an EINEN Server (Standard: mail.tm), mit Wiederholung bei Drosselung (429/503).
    Gibt (status, roh) zurueck. Ist der Server nicht erreichbar (offline/DNS), wirft es WegwerfFehler."""
    basis = server or _BASE
    pfad = pfad if pfad.startswith("/") else "/" + pfad
    status, roh = 503, b""
    for versuch in range(_MAX_VERSUCHE):
        try:
            status, roh = _einmal(method, basis + pfad, token, body)
            retry = None
        except urllib.error.HTTPError as exc:
            status, roh, retry = exc.code, exc.read(), _retry_after(exc)
        except urllib.error.URLError as exc:
            raise WegwerfFehler("Der Wegwerf-Mail-Dienst war nicht erreichbar - bist du online? "
                                f"({getattr(exc, 'reason', exc)})") from exc
        if status in (429, 503) and versuch < _MAX_VERSUCHE - 1:
            time.sleep(min(retry or 0.6 * (versuch + 1), _MAX_WARTEN))
            continue
        break
    return status, roh


def _json(roh: bytes) -> dict:
    try:
        d = json.loads(roh or b"{}")
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def _mitglieder(roh: bytes) -> list:
    try:
        d = json.loads(roh or b"[]")
    except ValueError:
        return []
    if isinstance(d, list):          # mail.tm liefert bei "application/json" eine nackte Liste
        return d
    if not isinstance(d, dict):
        return []
    m = d.get("hydra:member")
    if not isinstance(m, list):
        m = d.get("member")      # neuere JSON-LD-Variante schreibt nur "member"
    return m if isinstance(m, list) else []


_AUSGELASTET = ("Der Wegwerf-Mail-Dienst ist gerade stark ausgelastet (zu viele Anfragen in kurzer Zeit). "
                "Bitte einen kurzen Moment warten und noch einmal versuchen.")


def _erzeuge_flow(call) -> dict:
    """Legt ein Postfach ueber EINEN Server an. Wirft _Drossel bei 429/503 (zum Ausweichen)."""
    status, roh = call("GET", "/domains")
    if status in (429, 503):
        raise _Drossel(_AUSGELASTET)
    domain = next((d.get("domain") for d in _mitglieder(roh)
                   if d.get("domain") and d.get("isActive", True)), None)
    if not domain:
        raise WegwerfFehler("Gerade ist kein Wegwerf-Mail-Server frei. Bitte spaeter noch einmal.")
    nutzer = "".join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(12))
    passwort = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(16))
    adresse = f"{nutzer}@{domain}"
    status, _ = call("POST", "/accounts", None, {"address": adresse, "password": passwort})
    if status in (429, 503):
        raise _Drossel(_AUSGELASTET)
    if status not in (200, 201):
        raise WegwerfFehler("Konnte gerade kein Postfach anlegen (Dienst ueberlastet?). Spaeter erneut.")
    status, roh = call("POST", "/token", None, {"address": adresse, "password": passwort})
    if status in (429, 503):
        raise _Drossel(_AUSGELASTET)
    token = _json(roh).get("token")
    if not token:
        raise WegwerfFehler("Konnte das neue Postfach nicht oeffnen. Bitte noch einmal versuchen.")
    return {"adresse": adresse, "token": str(token), "passwort": passwort}


def erzeuge(http=None) -> dict:
    """Legt ein neues Wegwerf-Postfach an. Gibt {adresse, token, passwort, server} zurueck.

    Ohne `http` (echter Betrieb) wird mail.tm versucht und bei Drosselung/Ausfall mail.gw - das Postfach
    merkt sich im Feld `server`, wo es lebt. Mit `http` (Tests) wird genau dieser eine Zugang genutzt."""
    if http is not None:
        pf = _erzeuge_flow(http)
        pf.setdefault("server", _BASE)
        return pf
    fehler: WegwerfFehler | None = None
    for basis in _SERVER:
        def call(method, pfad, token=None, body=None, _b=basis):
            return _http(method, pfad, token, body, server=_b)
        try:
            pf = _erzeuge_flow(call)
        except WegwerfFehler as exc:     # Drossel, nicht erreichbar oder "kein Server frei" -> naechsten probieren
            fehler = exc
            continue
        pf["server"] = basis
        return pf
    try:                                 # mail.tm/mail.gw beide aus (z.B. keine Domain frei) -> Guerrilla Mail
        return _guerrilla_erzeuge()
    except WegwerfFehler as exc:
        fehler = fehler or exc
    raise fehler or WegwerfFehler("Gerade ist kein Wegwerf-Mail-Server frei. Bitte spaeter noch einmal.")


def _ruf(server: str | None, http):
    """Baut die Aufruf-Funktion: entweder der Test-`http`, oder der echte `_http` fest auf `server`."""
    if http is not None:
        return http

    def call(method, pfad, token=None, body=None):
        return _http(method, pfad, token, body, server=server)
    return call


# ---------------------------------------------------------------- Ausweich-Anbieter: Guerrilla Mail
# Unabhaengig von mail.tm/mail.gw (anderer Betreiber, andere API) - greift, wenn beide oben keine Domain
# frei haben oder nicht erreichbar sind. Ebenfalls schluessellos und ohne Anmeldung. Zustand ueber sid_token.
GUERRILLA = "guerrilla"
_GUERRILLA_API = "https://api.guerrillamail.com/ajax.php"


def _guerrilla_roh(params: dict) -> bytes:
    """Ein GET gegen die Guerrilla-Mail-API (ueberschreibbar in Tests). Wirft WegwerfFehler bei Netzfehler."""
    from urllib.parse import urlencode
    req = urllib.request.Request(_GUERRILLA_API + "?" + urlencode(params),
                                 headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read()
    except urllib.error.HTTPError as exc:
        return exc.read() or b"{}"
    except urllib.error.URLError as exc:
        raise WegwerfFehler("Der Wegwerf-Mail-Dienst war nicht erreichbar - bist du online? "
                            f"({getattr(exc, 'reason', exc)})") from exc


def _guerrilla(params: dict) -> dict:
    return _json(_guerrilla_roh(params))


def _enttagge(html: str) -> str:
    """Grobe HTML->Text-Umwandlung fuer Guerrilla-Mailtexte (die kommen als HTML)."""
    import re
    text = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html or "")
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)</(p|div|tr|li|h[1-6])>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    import html as _h
    text = _h.unescape(text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _guerrilla_erzeuge() -> dict:
    d = _guerrilla({"f": "get_email_address"})
    adresse, sid = d.get("email_addr"), d.get("sid_token")
    if not adresse or not sid:
        raise WegwerfFehler("Gerade ist kein Wegwerf-Mail-Server frei. Bitte spaeter noch einmal.")
    return {"adresse": str(adresse), "token": str(sid), "passwort": "", "server": GUERRILLA}


def _guerrilla_nachrichten(sid: str) -> list:
    d = _guerrilla({"f": "get_email_list", "offset": 0, "sid_token": sid})
    out = []
    for m in (d.get("list") or []):
        if not isinstance(m, dict):
            continue
        out.append({"id": str(m.get("mail_id")),
                    "von": m.get("mail_from") or "?",
                    "betreff": m.get("mail_subject") or "(kein Betreff)",
                    "intro": m.get("mail_excerpt") or "",
                    "datum": m.get("mail_date") or m.get("mail_timestamp") or "",
                    "gesehen": bool(int(m.get("mail_read") or 0))})
    return out


def _guerrilla_nachricht(sid: str, mid: str) -> dict:
    d = _guerrilla({"f": "fetch_email", "email_id": str(mid), "sid_token": sid})
    if not d.get("mail_id"):
        raise WegwerfFehler("Diese Nachricht gibt es nicht mehr.")
    return {"id": str(d.get("mail_id")),
            "von": d.get("mail_from") or "?",
            "betreff": d.get("mail_subject") or "(kein Betreff)",
            "datum": d.get("mail_date") or "",
            "text": _enttagge(d.get("mail_body") or "")}


def nachrichten(token: str, http=None, server: str | None = None) -> list:
    """Eingegangene Mails (neueste zuerst): [{id, von, betreff, intro, datum, gesehen}]."""
    if server == GUERRILLA and http is None:
        return _guerrilla_nachrichten(token)
    call = _ruf(server, http)
    status, roh = call("GET", "/messages", token)
    if status in (429, 503):
        raise WegwerfFehler(_AUSGELASTET)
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


def nachricht(token: str, mid: str, http=None, server: str | None = None) -> dict:
    """Eine Mail im Volltext: {id, von, betreff, datum, text}."""
    if server == GUERRILLA and http is None:
        return _guerrilla_nachricht(token, mid)
    call = _ruf(server, http)
    status, roh = call("GET", f"/messages/{mid}", token)
    if status in (429, 503):
        raise WegwerfFehler(_AUSGELASTET)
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
