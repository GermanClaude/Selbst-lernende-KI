"""Mail-Client Stufe 1: echte Postfaecher per IMAP LESEN (mehrere Konten, App-Passwort).

Bewusst **nur Lesen** - diese Stufe loescht nichts, verschiebt nichts, sendet nichts und markiert
auch nichts als gelesen (alle Zugriffe mit BODY.PEEK). Senden/Aufraeumen kommt in einer spaeteren
Stufe und fragt dann jedes Mal vorher nach.

Konten liegen lokal in `config/mail-konten.json` (per .gitignore ausgeschlossen, nie im Repo, nie
ans Modell). Das App-Passwort wird nur zum Anmelden am IMAP-Server benutzt und nie zurueckgegeben.

Die Logik ist so geschnitten, dass die Netz-Teile (`_verbinden`) in Tests durch ein Fake-IMAP
ersetzt werden koennen; das Parsen (Presets, Kopfzeilen, Body) ist rein.
"""
from __future__ import annotations

import email
import email.header
import email.utils
import imaplib
import json
import re
import ssl
import uuid
from pathlib import Path

_DATEI = "mail-konten.json"
_TIMEOUT = 15

# Bekannte Anbieter: aus der E-Mail-Adresse IMAP/SMTP vorbelegen (Port 993 IMAP-SSL, 587 SMTP-STARTTLS).
# SMTP wird in Stufe 1 nur gespeichert, noch nicht benutzt.
_PRESETS = {
    "gmx.de": ("imap.gmx.net", "mail.gmx.net"), "gmx.net": ("imap.gmx.net", "mail.gmx.net"),
    "gmx.com": ("imap.gmx.com", "mail.gmx.com"), "gmx.at": ("imap.gmx.net", "mail.gmx.net"),
    "gmx.ch": ("imap.gmx.net", "mail.gmx.net"),
    "web.de": ("imap.web.de", "smtp.web.de"),
    "gmail.com": ("imap.gmail.com", "smtp.gmail.com"), "googlemail.com": ("imap.gmail.com", "smtp.gmail.com"),
    "outlook.com": ("outlook.office365.com", "smtp.office365.com"),
    "outlook.de": ("outlook.office365.com", "smtp.office365.com"),
    "hotmail.com": ("outlook.office365.com", "smtp.office365.com"),
    "hotmail.de": ("outlook.office365.com", "smtp.office365.com"),
    "live.com": ("outlook.office365.com", "smtp.office365.com"),
    "live.de": ("outlook.office365.com", "smtp.office365.com"),
    "yahoo.com": ("imap.mail.yahoo.com", "smtp.mail.yahoo.com"),
    "yahoo.de": ("imap.mail.yahoo.com", "smtp.mail.yahoo.com"),
    "icloud.com": ("imap.mail.me.com", "smtp.mail.me.com"), "me.com": ("imap.mail.me.com", "smtp.mail.me.com"),
    "t-online.de": ("secureimap.t-online.de", "securesmtp.t-online.de"),
    "mailbox.org": ("imap.mailbox.org", "smtp.mailbox.org"),
    "posteo.de": ("posteo.de", "posteo.de"),
}


def preset_fuer(adresse: str) -> dict:
    """IMAP/SMTP-Server aus der Adresse raten. Unbekannt -> imap.<domain>/smtp.<domain>."""
    adresse = (adresse or "").strip().lower()
    domain = adresse.split("@", 1)[1] if "@" in adresse else ""
    imap, smtp = _PRESETS.get(domain, (f"imap.{domain}" if domain else "", f"smtp.{domain}" if domain else ""))
    return {"host": imap, "port": 993, "smtp_host": smtp, "smtp_port": 587}


# -------------------------------------------------- Konten laden/speichern (lokal) ------------------
def _pfad(root: Path) -> Path:
    return Path(root) / "config" / _DATEI


def konten_laden(root: Path) -> list[dict]:
    try:
        roh = _pfad(root).read_text(encoding="utf-8")
        daten = json.loads(roh)
        konten = daten.get("konten") if isinstance(daten, dict) else daten
        return [k for k in konten if isinstance(k, dict)] if isinstance(konten, list) else []
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return []


def _speichern(root: Path, konten: list[dict]) -> None:
    p = _pfad(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"konten": konten}, ensure_ascii=False, indent=2), encoding="utf-8")


def oeffentlich(konto: dict) -> dict:
    """Konto OHNE Passwort (fuer Anzeige/Transport zur Oberflaeche)."""
    return {k: v for k, v in konto.items() if k != "passwort"}


def konto_finden(root: Path, konto_id: str) -> dict | None:
    for k in konten_laden(root):
        if k.get("id") == konto_id:
            return k
    return None


def konto_hinzufuegen(root: Path, adresse: str, passwort: str, *, name: str = "", host: str = "",
                      port: int = 993, user: str = "", smtp_host: str = "", smtp_port: int = 587) -> dict:
    """Ein Konto anlegen (App-Passwort). Fehlt der Server, wird er aus der Adresse geraten."""
    adresse = (adresse or "").strip()
    if not adresse or "@" not in adresse:
        raise ValueError("Bitte eine gueltige E-Mail-Adresse angeben.")
    if not (passwort or "").strip():
        raise ValueError("Bitte das (App-)Passwort angeben.")
    p = preset_fuer(adresse)
    konto = {
        "id": uuid.uuid4().hex[:8],
        "name": (name or "").strip() or adresse,
        "email": adresse,
        "host": (host or "").strip() or p["host"],
        "port": int(port or 993),
        "user": (user or "").strip() or adresse,
        "passwort": passwort,
        "smtp_host": (smtp_host or "").strip() or p["smtp_host"],
        "smtp_port": int(smtp_port or 587),
    }
    konten = konten_laden(root)
    konten.append(konto)
    _speichern(root, konten)
    return konto


def konto_entfernen(root: Path, konto_id: str) -> bool:
    konten = konten_laden(root)
    neu = [k for k in konten if k.get("id") != konto_id]
    if len(neu) == len(konten):
        return False
    _speichern(root, neu)
    return True


# -------------------------------------------------- IMAP (nur lesen) --------------------------------
def _verbinden(konto: dict):
    """Angemeldete IMAP-SSL-Verbindung. Wird in Tests durch ein Fake ersetzt.

    Mit ausdruecklichem ssl_context: sonst nimmt imaplib in neueren Python-Versionen einen Kontext OHNE
    Zertifikatspruefung - dann koennte sich im offenen WLAN jemand als der Mailserver ausgeben und bekaeme
    beim Login das App-Passwort im Klartext. create_default_context() prueft Zertifikat UND Hostname."""
    ctx = ssl.create_default_context()
    conn = imaplib.IMAP4_SSL(konto["host"], int(konto.get("port") or 993), ssl_context=ctx, timeout=_TIMEOUT)
    conn.login(konto["user"] or konto["email"], konto["passwort"])
    return conn


def test_verbindung(konto: dict, verbinden=None) -> dict:
    """Anmeldung pruefen. {ok: True} oder {ok: False, error: ...}."""
    try:
        conn = (verbinden or _verbinden)(konto)
    except Exception as exc:  # noqa: BLE001 - Login/Netz
        return {"ok": False, "error": _fehlertext(exc)}
    try:
        conn.logout()
    except Exception:  # noqa: BLE001
        pass
    return {"ok": True}


def _fehlertext(exc: Exception) -> str:
    s = str(exc)
    if "AUTHENTICATIONFAILED" in s or "Invalid credentials" in s or "LOGIN failed" in s.upper():
        return "Anmeldung abgelehnt - stimmen E-Mail und (App-)Passwort? Viele Anbieter verlangen ein App-Passwort."
    if "getaddrinfo" in s or "Name or service" in s or "nodename" in s:
        return "Server nicht gefunden - stimmt die IMAP-Adresse?"
    if "timed out" in s or "timeout" in s.lower():
        return "Zeitueberschreitung - Server nicht erreichbar."
    return f"Verbindung fehlgeschlagen ({type(exc).__name__})."


def _dekodiere(roh) -> str:
    """Einen Mail-Kopf (Betreff/Von) in lesbaren Text wandeln."""
    if roh is None:
        return ""
    if isinstance(roh, bytes):
        roh = roh.decode("utf-8", "replace")
    teile = []
    for text, kodierung in email.header.decode_header(roh):
        if isinstance(text, bytes):
            try:
                teile.append(text.decode(kodierung or "utf-8", "replace"))
            except (LookupError, TypeError):
                teile.append(text.decode("utf-8", "replace"))
        else:
            teile.append(text)
    return "".join(teile).strip()


def _datum(roh: str) -> str:
    try:
        dt = email.utils.parsedate_to_datetime(roh)
        return dt.strftime("%d.%m.%Y %H:%M")
    except (TypeError, ValueError):
        return (roh or "").strip()


_META = re.compile(rb"UID\s+(\d+)", re.I)
_FLAGS = re.compile(rb"FLAGS\s*\(([^)]*)\)", re.I)


def _parse_liste(resp: list) -> list[dict]:
    """Aus einer IMAP-FETCH-Antwort (FLAGS + Kopfzeilen) Nachrichten-Koepfe lesen."""
    aus = []
    for teil in resp:
        if not isinstance(teil, tuple) or len(teil) < 2:
            continue
        meta, kopf = teil[0], teil[1]
        m = _META.search(meta or b"")
        uid = m.group(1).decode() if m else ""
        f = _FLAGS.search(meta or b"")
        gelesen = b"\\Seen" in (f.group(1) if f else b"")
        msg = email.message_from_bytes(kopf or b"")
        aus.append({
            "uid": uid,
            "von": _dekodiere(msg.get("From")),
            "betreff": _dekodiere(msg.get("Subject")) or "(kein Betreff)",
            "datum": _datum(msg.get("Date") or ""),
            "gelesen": gelesen,
        })
    return aus


def nachrichten(konto: dict, ordner: str = "INBOX", anzahl: int = 25, verbinden=None) -> list[dict]:
    """Die neuesten Nachrichten eines Ordners (Kopfzeilen, ohne etwas zu veraendern). Neueste zuerst."""
    conn = (verbinden or _verbinden)(konto)
    try:
        conn.select(ordner, readonly=True)   # readonly: nie als gelesen markieren
        typ, data = conn.uid("SEARCH", None, "ALL")
        uids = (data[0] or b"").split()
        if not uids:
            return []
        letzte = uids[-max(1, min(int(anzahl or 25), 100)):]
        satz = b",".join(letzte)
        typ, resp = conn.uid("FETCH", satz, "(FLAGS BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
        liste = _parse_liste(resp or [])
        liste.reverse()   # neueste zuerst
        return liste
    finally:
        try:
            conn.logout()
        except Exception:  # noqa: BLE001
            pass


def _body_text(msg) -> str:
    """Den lesbaren Text einer Mail holen (text/plain bevorzugt, sonst HTML grob entschlacken)."""
    def entschluessle(part) -> str:
        roh = part.get_payload(decode=True) or b""
        lad = part.get_content_charset() or "utf-8"
        try:
            return roh.decode(lad, "replace")
        except (LookupError, TypeError):
            return roh.decode("utf-8", "replace")

    if msg.is_multipart():
        html = ""
        for part in msg.walk():
            ct = part.get_content_type()
            if part.get("Content-Disposition", "").startswith("attachment"):
                continue
            if ct == "text/plain":
                return entschluessle(part).strip()
            if ct == "text/html" and not html:
                html = entschluessle(part)
        return _html_zu_text(html) if html else ""
    if msg.get_content_type() == "text/html":
        return _html_zu_text(entschluessle(msg))
    return entschluessle(msg).strip()


def _html_zu_text(html: str) -> str:
    html = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html or "")
    html = re.sub(r"(?i)<br\s*/?>", "\n", html)
    html = re.sub(r"(?i)</p>", "\n", html)
    text = re.sub(r"<[^>]+>", " ", html)
    text = (text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<")
                .replace("&gt;", ">").replace("&quot;", '"').replace("&#39;", "'"))
    return re.sub(r"[ \t]+\n", "\n", re.sub(r"\n{3,}", "\n\n", text)).strip()


def nachricht(konto: dict, uid: str, ordner: str = "INBOX", verbinden=None) -> dict:
    """Eine Mail im Volltext lesen - ohne sie als gelesen zu markieren (BODY.PEEK)."""
    conn = (verbinden or _verbinden)(konto)
    try:
        conn.select(ordner, readonly=True)
        typ, data = conn.uid("FETCH", str(uid).encode(), "(BODY.PEEK[])")
        roh = b""
        for teil in data or []:
            if isinstance(teil, tuple) and len(teil) >= 2:
                roh = teil[1]
                break
        msg = email.message_from_bytes(roh or b"")
        return {
            "uid": str(uid),
            "von": _dekodiere(msg.get("From")),
            "an": _dekodiere(msg.get("To")),
            "betreff": _dekodiere(msg.get("Subject")) or "(kein Betreff)",
            "datum": _datum(msg.get("Date") or ""),
            "text": _body_text(msg),
        }
    finally:
        try:
            conn.logout()
        except Exception:  # noqa: BLE001
            pass


def ordner(konto: dict, verbinden=None) -> list[str]:
    """Die Postfach-Ordner (Namen). Fehlerhafte Zeilen werden uebersprungen."""
    conn = (verbinden or _verbinden)(konto)
    try:
        typ, data = conn.list()
        namen = []
        for zeile in data or []:
            if isinstance(zeile, bytes):
                zeile = zeile.decode("utf-8", "replace")
            # Format: (\HasNoChildren) "/" "INBOX"  -> letzter Anfuehrungszeichen-Teil ist der Name
            m = re.search(r'"([^"]*)"\s*$', zeile) or re.search(r'([^"\s]+)\s*$', zeile)
            if m and m.group(1):
                namen.append(m.group(1))
        return namen or ["INBOX"]
    finally:
        try:
            conn.logout()
        except Exception:  # noqa: BLE001
            pass
