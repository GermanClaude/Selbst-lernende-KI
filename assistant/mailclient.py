"""Mail-Client: echte Postfaecher per IMAP lesen UND (Stufe 2) entwerfen, senden, aufraeumen.

Stufe 1 (Lesen) ist read-only: markiert nichts als gelesen (BODY.PEEK), aendert nichts.
Stufe 2 fuegt hinzu:
  * Entwerfen + Senden per SMTP (`entwurf`, `senden`). Gesendet wird NUR, wenn der Mensch es
    ausdruecklich bestaetigt - die KI sendet nie von sich aus. `senden` ist die ausfuehrende
    Schicht; die Rueckfrage sitzt eine Ebene hoeher (Controller/Oberflaeche).
  * Aufraeumen: ausgewaehlte Mails verschieben / in den Papierkorb (`verschieben`,
    `in_papierkorb`) - ebenfalls nur nach Bestaetigung.
  * Einschaetzung je Nachricht: `werbung` (Newsletter/Massenmail) und `wichtig` (persoenlich,
    an mich, mit Signalwort wie Rechnung/Frist) - rein aus den Kopfzeilen, damit die Oberflaeche
    Werbung buendeln und Wichtiges hervorheben kann.

Konten liegen lokal in `config/mail-konten.json` (per .gitignore ausgeschlossen, nie im Repo, nie
ans Modell). Das (App-)Passwort wird nur zum Anmelden am IMAP-/SMTP-Server benutzt und nie
zurueckgegeben.

Die Logik ist so geschnitten, dass die Netz-Teile (`_verbinden`, `_smtp_verbinden`) in Tests durch
ein Fake ersetzt werden koennen; das Parsen und die Einschaetzung (Presets, Kopfzeilen, Body,
Werbung/Wichtig) sind rein.
"""
from __future__ import annotations

import email
import email.header
import email.utils
import imaplib
import json
import re
import smtplib
import ssl
import uuid
from email.message import EmailMessage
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


# -------------------------------------------------- Einschaetzung: Werbung / Wichtig ----------------
# Umlaute werden vor dem Vergleich zu ae/oe/ue/ss normalisiert (per chr-Codes, damit der Quelltext ASCII
# bleibt). Die Muster selbst sind rein ASCII und kleingeschrieben; Regex-Metazeichen mit \\ (kein Roh-String).
_UMLAUTE = {0xe4: "ae", 0xf6: "oe", 0xfc: "ue", 0xdf: "ss", 0xc4: "ae", 0xd6: "oe", 0xdc: "ue"}


def _norm(text) -> str:
    """Klein + Umlaute -> ae/oe/ue/ss, damit die ASCII-Muster auch echte Umlaut-Betreffs treffen."""
    return (text or "").translate(_UMLAUTE).lower()


_WERBE_ABSENDER = re.compile(
    "no[-_.]?reply|noreply|do[-_.]?not[-_.]?reply|newsletter|marketing|mailing|"
    "notification|werbung|news@|info@|newsletter@")
_WERBE_BETREFF = re.compile(
    "newsletter|angebot|rabatt|gutschein|gewinnspiel|sonderaktion|\\bsale\\b|\\bdeal\\b|"
    "black ?friday|cyber ?monday|jetzt sparen|nur heute|nur noch heute|abmelden|unsubscribe|"
    "\\d+ ?%|prozent")
_WICHTIG_BETREFF = re.compile(
    "rechnung|mahnung|zahlung|ueberweisung|frist|termin|dringend|wichtig|vertrag|kuendigung|"
    "bewerbung|inkasso|sperrung|gesperrt|sicherheit|passwort|verifizier|bestaetigung|"
    "vorstellungsgespraech")


def ist_werbung(msg) -> bool:
    """Heuristik: Massenmail / Newsletter / Werbung? Rein aus den Kopfzeilen, kein Netz."""
    if msg.get("List-Unsubscribe"):
        return True
    if _norm(msg.get("Precedence")).strip() in ("bulk", "list", "junk"):
        return True
    if _norm(msg.get("Auto-Submitted")).strip().startswith("auto"):
        return True
    if _norm(msg.get("X-Spam-Flag")).strip() == "yes":
        return True
    if _WERBE_ABSENDER.search(_norm(_dekodiere(msg.get("From")))):
        return True
    return bool(_WERBE_BETREFF.search(_norm(_dekodiere(msg.get("Subject")))))


def wichtigkeit(msg, meine: str = "") -> int:
    """Grobe Punktzahl: hoeher = wahrscheinlich persoenlich/dringend. Werbung zieht ab."""
    score = 0
    if ist_werbung(msg):
        score -= 3
    if _WICHTIG_BETREFF.search(_norm(_dekodiere(msg.get("Subject")))):
        score += 3
    if meine and _norm(meine) in _norm(_dekodiere(msg.get("To"))):
        score += 2                                   # direkt an mich (nicht nur Massen-Verteiler)
    von_roh = _dekodiere(msg.get("From"))
    name, _addr = email.utils.parseaddr(von_roh)
    if name and not _WERBE_ABSENDER.search(_norm(von_roh)):
        score += 1                                   # echter Absendername, kein noreply
    return score


def ist_wichtig(msg, meine: str = "") -> bool:
    return (not ist_werbung(msg)) and wichtigkeit(msg, meine) >= 3


def _parse_liste(resp: list, meine: str = "") -> list[dict]:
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
            "werbung": ist_werbung(msg),
            "wichtig": ist_wichtig(msg, meine),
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
        typ, resp = conn.uid("FETCH", satz, "(FLAGS BODY.PEEK[HEADER.FIELDS "
                             "(FROM SUBJECT DATE TO LIST-UNSUBSCRIBE PRECEDENCE AUTO-SUBMITTED X-SPAM-FLAG)])")
        liste = _parse_liste(resp or [], konto.get("email", ""))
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


def _ordner_namen(conn) -> list[str]:
    """Ordnernamen aus einer offenen Verbindung lesen (geteilt von ordner() und dem Aufraeumen)."""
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


def ordner(konto: dict, verbinden=None) -> list[str]:
    """Die Postfach-Ordner (Namen). Fehlerhafte Zeilen werden uebersprungen."""
    conn = (verbinden or _verbinden)(konto)
    try:
        return _ordner_namen(conn)
    finally:
        try:
            conn.logout()
        except Exception:  # noqa: BLE001
            pass


def papierkorb_name(namen: list[str]) -> str:
    """Aus den Ordnernamen den Papierkorb erkennen (Trash/Papierkorb/Deleted/...)."""
    for n in namen:
        low = _norm(n)
        if any(w in low for w in ("trash", "papierkorb", "deleted", "geloescht", "bin")):
            return n
    return "Trash"


# -------------------------------------------------- Stufe 2: Entwerfen / Senden (SMTP) -------------
def _adressliste(wert) -> list[str]:
    """Komma-/Semikolon-getrennte Empfaenger zu einer Liste reiner Adressen (nur mit @)."""
    if not wert:
        return []
    roh: list[str] = []
    for teil in (wert if isinstance(wert, (list, tuple)) else [wert]):
        roh += re.split(r"[;,]", str(teil))
    aus = []
    for teil in roh:
        _name, addr = email.utils.parseaddr(teil.strip())
        if addr and "@" in addr and addr not in aus:
            aus.append(addr)
    return aus


def _smtp_verbinden(konto: dict):
    """Angemeldete SMTP-Verbindung (STARTTLS auf 587, SSL auf 465). In Tests ersetzbar.

    Mit ausdruecklichem ssl_context (Zertifikat + Hostname geprueft) - sonst koennte im offenen
    WLAN jemand den Mailserver spielen und beim Login das Passwort abgreifen."""
    host = (konto.get("smtp_host") or konto.get("host") or "").strip()
    port = int(konto.get("smtp_port") or 587)
    ctx = ssl.create_default_context()
    if port == 465:
        conn = smtplib.SMTP_SSL(host, port, context=ctx, timeout=_TIMEOUT)
    else:
        conn = smtplib.SMTP(host, port, timeout=_TIMEOUT)
        conn.ehlo()
        conn.starttls(context=ctx)
        conn.ehlo()
    conn.login(konto.get("user") or konto.get("email"), konto.get("passwort"))
    return conn


def entwurf(konto: dict, an, betreff: str = "", text: str = "", *, cc="") -> dict:
    """Einen Entwurf zum ANSEHEN bauen (nichts gesendet). Fuer die Bestaetigung vor dem Senden."""
    return {
        "von": konto.get("email", ""),
        "an": _adressliste(an),
        "cc": _adressliste(cc),
        "betreff": (betreff or "").strip(),
        "text": text or "",
    }


def _baue_mail(konto: dict, an, betreff: str, text: str, cc, antwort_auf) -> EmailMessage:
    msg = EmailMessage()
    absender = (konto.get("email") or "").strip()
    name = (konto.get("name") or "").strip()
    msg["From"] = email.utils.formataddr((name, absender)) if name and name != absender else absender
    msg["To"] = ", ".join(_adressliste(an))
    cc_list = _adressliste(cc)
    if cc_list:
        msg["Cc"] = ", ".join(cc_list)
    msg["Subject"] = (betreff or "").strip()
    msg["Date"] = email.utils.formatdate(localtime=True)
    domain = absender.split("@")[-1] if "@" in absender else None
    msg["Message-ID"] = email.utils.make_msgid(domain=domain)
    if antwort_auf:
        mid = antwort_auf.get("message_id") if isinstance(antwort_auf, dict) else str(antwort_auf)
        if mid:
            msg["In-Reply-To"] = mid
            msg["References"] = mid
    msg.set_content(text or "")
    return msg


def senden(konto: dict, an, betreff: str = "", text: str = "", *, cc="", antwort_auf=None, verbinden=None) -> dict:
    """Eine Mail senden. Ausfuehrende Schicht - wird NUR nach ausdruecklicher Bestaetigung aufgerufen.
    Gibt nie das Passwort zurueck."""
    empfaenger = _adressliste(an)
    if not empfaenger:
        return {"ok": False, "error": "Keine gueltige Empfaengeradresse."}
    if not (konto.get("smtp_host") or konto.get("host")):
        return {"ok": False, "error": "Fuer dieses Konto ist kein Postausgang (SMTP) hinterlegt."}
    msg = _baue_mail(konto, empfaenger, betreff, text, cc, antwort_auf)
    try:
        conn = (verbinden or _smtp_verbinden)(konto)
    except Exception as exc:  # noqa: BLE001 - Login/Netz
        return {"ok": False, "error": _fehlertext(exc)}
    try:
        conn.send_message(msg)
    except Exception as exc:  # noqa: BLE001 - Senden/Netz
        return {"ok": False, "error": _fehlertext(exc)}
    finally:
        try:
            conn.quit()
        except Exception:  # noqa: BLE001
            pass
    return {"ok": True, "an": empfaenger, "cc": _adressliste(cc), "betreff": msg["Subject"]}


# -------------------------------------------------- Stufe 2: Aufraeumen (verschieben/loeschen) -----
def _verschieben(conn, uids: list[str], ziel: str, quelle: str) -> int:
    conn.select(quelle)                      # NICHT readonly - wir veraendern das Postfach
    satz = ",".join(uids)
    conn.uid("COPY", satz, ziel)
    conn.uid("STORE", satz, "+FLAGS", r"(\Deleted)")
    conn.expunge()
    return len(uids)


def verschieben(konto: dict, uids, ziel: str, *, quelle: str = "INBOX", verbinden=None) -> dict:
    """Ausgewaehlte Mails (per UID) in einen anderen Ordner verschieben. Nur nach Bestaetigung."""
    uids = [str(u).strip() for u in (uids or []) if str(u).strip()]
    if not uids:
        return {"ok": True, "verschoben": 0}
    conn = (verbinden or _verbinden)(konto)
    try:
        n = _verschieben(conn, uids, ziel, quelle or "INBOX")
        return {"ok": True, "verschoben": n, "ziel": ziel}
    finally:
        try:
            conn.logout()
        except Exception:  # noqa: BLE001
            pass


def in_papierkorb(konto: dict, uids, *, quelle: str = "INBOX", verbinden=None) -> dict:
    """Ausgewaehlte Mails (z.B. als Werbung erkannte) in den Papierkorb verschieben. Nur nach Bestaetigung."""
    uids = [str(u).strip() for u in (uids or []) if str(u).strip()]
    if not uids:
        return {"ok": True, "verschoben": 0}
    conn = (verbinden or _verbinden)(konto)
    try:
        ziel = papierkorb_name(_ordner_namen(conn))
        n = _verschieben(conn, uids, ziel, quelle or "INBOX")
        return {"ok": True, "verschoben": n, "ziel": ziel}
    finally:
        try:
            conn.logout()
        except Exception:  # noqa: BLE001
            pass


# -------------------------------------------------- Stufe 2: Ordner anlegen / umbenennen / loeschen --
# IMAP-Mailboxen (Ordner) verwalten. Logische Fehler (leerer Name, INBOX schuetzen, schon da / nicht da)
# geben ein klares {ok: False, error: ...} zurueck; echte Netz-/Login-Fehler lassen wir hochblubbern,
# damit sie eine Ebene hoeher (Controller) ueber _fehlertext verstaendlich werden. Loeschen ist
# zerstoerend und wird - wie Verschieben/Senden - nur nach ausdruecklicher Bestaetigung aufgerufen.
def _ordner_name_ok(name: str) -> str | None:
    """Ordnernamen saeubern; None, wenn er unbrauchbar ist (leer oder mit Zeilenumbruch/Anfuehrungszeichen)."""
    name = (name or "").strip()
    if not name or any(c in name for c in '"\r\n'):
        return None
    return name


def _imap_ok(ergebnis) -> bool:
    """IMAP-Antwort (typ, data) -> True bei 'OK' (robust, falls ein Fake nur den Typ liefert)."""
    typ = ergebnis[0] if isinstance(ergebnis, (list, tuple)) else ergebnis
    return str(typ).upper() == "OK"


def ordner_anlegen(konto: dict, name: str, verbinden=None) -> dict:
    """Einen neuen Postfach-Ordner anlegen. Gibt es ihn schon, passiert nichts (ok, schon_da=True)."""
    name = _ordner_name_ok(name)
    if not name:
        return {"ok": False, "error": "Bitte einen Ordnernamen ohne Zeilenumbruch/Anfuehrungszeichen angeben."}
    conn = (verbinden or _verbinden)(konto)
    try:
        if name in _ordner_namen(conn):
            return {"ok": True, "schon_da": True, "ordner": name}
        if not _imap_ok(conn.create(name)):
            return {"ok": False, "error": "Der Server hat das Anlegen des Ordners abgelehnt."}
        return {"ok": True, "schon_da": False, "ordner": name}
    finally:
        try:
            conn.logout()
        except Exception:  # noqa: BLE001
            pass


def ordner_umbenennen(konto: dict, alt: str, neu: str, verbinden=None) -> dict:
    """Einen Ordner umbenennen. Der Posteingang (INBOX) bleibt unangetastet."""
    alt = _ordner_name_ok(alt)
    neu = _ordner_name_ok(neu)
    if not alt or not neu:
        return {"ok": False, "error": "Bitte alten UND neuen Ordnernamen (ohne Sonderzeichen) angeben."}
    if alt.upper() == "INBOX":
        return {"ok": False, "error": "Den Posteingang (INBOX) kann man nicht umbenennen."}
    conn = (verbinden or _verbinden)(konto)
    try:
        vorhanden = _ordner_namen(conn)
        if alt not in vorhanden:
            return {"ok": False, "error": "Diesen Ordner gibt es nicht: " + alt}
        if neu in vorhanden:
            return {"ok": False, "error": "Es gibt schon einen Ordner mit dem Namen: " + neu}
        if not _imap_ok(conn.rename(alt, neu)):
            return {"ok": False, "error": "Der Server hat das Umbenennen abgelehnt."}
        return {"ok": True, "alt": alt, "neu": neu}
    finally:
        try:
            conn.logout()
        except Exception:  # noqa: BLE001
            pass


def ordner_loeschen(konto: dict, name: str, verbinden=None) -> dict:
    """Einen Ordner loeschen (zerstoerend - nur nach Bestaetigung). Posteingang und Papierkorb bleiben."""
    name = _ordner_name_ok(name)
    if not name:
        return {"ok": False, "error": "Bitte einen Ordnernamen angeben."}
    if name.upper() == "INBOX":
        return {"ok": False, "error": "Den Posteingang (INBOX) kann man nicht loeschen."}
    conn = (verbinden or _verbinden)(konto)
    try:
        vorhanden = _ordner_namen(conn)
        if name not in vorhanden:
            return {"ok": False, "error": "Diesen Ordner gibt es nicht: " + name}
        if name == papierkorb_name(vorhanden):
            return {"ok": False, "error": "Den Papierkorb loesche ich nicht - da liegen geloeschte Mails."}
        if not _imap_ok(conn.delete(name)):
            return {"ok": False, "error": "Der Server hat das Loeschen abgelehnt."}
        return {"ok": True, "ordner": name}
    finally:
        try:
            conn.logout()
        except Exception:  # noqa: BLE001
            pass
