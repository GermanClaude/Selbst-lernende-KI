"""Nova-Browser: Nova bedient Webseiten selbst - schnell, ohne Bildschirmfoto und Maus (Prinzip wie James bei Packstart).

Warum: Bisher hat Nova Webseiten wie ein Mensch bedient (Foto machen, Bild deuten, Maus bewegen, wieder Foto). Jeder
Schritt kostete eine Bild-Runde beim Modell (Sekunden) und war ungenau. Jetzt steuert Nova einen eigenen Edge/Chrome
direkt ueber dessen Schnittstelle (Chrome DevTools Protocol, CDP):

* Lesen: Die Seite liefert eine kurze Liste der bedienbaren Elemente mit Kennung (e1, e2 ...) plus den Text - als Text,
  nicht als Bild. Das Lesen laeuft in einer eigenen, abgeschirmten "Welt" der Seite (isolated world): Die Skripte der
  Seite sehen Novas Funktionen nicht und koennen sie nicht veraendern.
* Klicken/Tippen: echte Eingaben (Input.dispatchMouseEvent / Input.insertText). Vorher steht das Ziel in der Mitte, und
  ein Treffer-Test prueft, ob dort wirklich dieses Element liegt (sonst "verdeckt", z.B. von einem Cookie-Hinweis).
* Jede Aktion antwortet sofort mit dem neuen Stand der Seite - kein extra "lesen" noetig. Mehrere Schritte gehen in
  EINEM Aufruf (schritte), z.B. drei Felder ausfuellen und abschicken: eine Modell-Runde statt sieben.
* Eigener Browser mit eigenem Profil (data/nova-browser): Anmeldungen bleiben dort gespeichert, Novas Browser sieht
  nichts von deinem normalen Browser. Ab Werk unsichtbar (diskret); auf Wunsch sichtbar zum Zuschauen oder Anmelden.

Datenschutz/Sicherheit:
* Werte von Passwort-, PIN-, TAN- und Kartenfeldern verlassen die Seite nie (auch nicht ans Modell).
* Nur http/https. Nie der eigene Rechner (localhost, 127.x, ::1) - Selbstschutz; Geraete im Heimnetz nur mit
  Einstellung. Kaufen/Bestellen/Bezahlen/Senden/Loeschen/Kuendigen-Knoepfe und Passwortfelder brauchen die Freigabe
  der hoechsten Stufe (Rueckfrage je nach Rechte-Modus).
* Kein Zusatzpaket: Der WebSocket-Teil ist hier selbst gebaut (nur Standardbibliothek).
"""
from __future__ import annotations

import base64
import hashlib
import ipaddress
import json
import os
import re
import socket
import struct
import subprocess
import threading
import time
import urllib.request
from collections import deque
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

from .logging_setup import get_logger

logger = get_logger(__name__)

WELT = "nova-browser"
LESEN_MAX = 150          # hoechstens so viele Elemente gehen ans Modell
TEXT_MAX = 4000          # ... und so viele Zeichen Seitentext (nach einer Aktion: TEXT_KURZ)
TEXT_KURZ = 1200
NACH_AKTION_MAX = 60     # Elemente im Kurz-Stand nach einer Aktion
_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


class BrowserFehler(RuntimeError):
    """Verstaendliche Fehlermeldung fuer Nova (geht so ans Modell)."""


# ------------------------------------------------------------------------------------------- Adressen pruefen
_HEIM_NAMEN = re.compile(r"(?:^|\.)(?:local|lan|home|internal|intranet|fritz\.box|home\.arpa|router)$", re.I)


# Was die Seiten auch per Link, Weiterleitung oder Skript nie erreichen (Chrome vergleicht die schon normalisierte
# Adresse - 2130706433 ist dort bereits 127.0.0.1): eigener Rechner und Heimnetz.
GESPERRTE_ZIELE = [f"*://{h}/*" for h in ("localhost", "*.localhost", "127.*", "0.0.0.0", "[::1]", "10.*", "192.168.*",
                                          "169.254.*", "[fe80*", "[fc*", "[fd*")] + [f"*://172.{n}.*" for n in range(16, 32)]
_SCHEMATA = {"http", "https", "file", "ftp", "javascript", "data", "about", "chrome", "edge", "view-source", "blob",
             "ws", "wss", "mailto", "filesystem", "chrome-extension", "intent", "vbscript"}


def _ip_wie_chrome(host: str):
    """IP-Adresse so lesen, wie Chrome sie liest - auch 2130706433, 0x7f000001, 127.1, 0177.0.0.1 (alles 127.0.0.1).
    None, wenn es ein Name ist."""
    try:
        return ipaddress.ip_address(host)
    except ValueError:
        pass
    if re.fullmatch(r"[0-9a-fx.]+", host) and not re.fullmatch(r"[a-f.]+", host):
        try:
            return ipaddress.IPv4Address(socket.inet_aton(host))
        except (OSError, ValueError):
            return ipaddress.IPv4Address("0.0.0.0")        # unlesbare Zahlen-Adresse: lieber sperren
    return None


def _navigation_erlaubt(url: str) -> bool:
    try:
        adresse_pruefen(url)
        return True
    except BrowserFehler:
        return False


def adresse_pruefen(roh: str, heimnetz: bool = False) -> str:
    """Gibt die geoeffnete Adresse zurueck (https:// wird ergaenzt) oder wirft BrowserFehler."""
    text = str(roh or "").strip()
    if not text:
        raise BrowserFehler("Die Adresse fehlt.")
    if len(text) > 4000 or re.search(r"[\x00-\x1f]", text):
        raise BrowserFehler("Das ist keine g\u00fcltige Adresse.")
    m = re.match(r"^([a-zA-Z][a-zA-Z0-9+.-]*):", text)
    if not m or not (text[m.end():].startswith("//") or m.group(1).lower() in _SCHEMATA):
        text = "https://" + text          # "example.com:8080/x" ist eine Adresse, kein Schema "example.com"
    teile = urlsplit(text)
    if teile.scheme.lower() not in ("http", "https"):
        raise BrowserFehler("Nur Webseiten (http/https) - keine Dateien oder Browser-Innenseiten.")
    vorne = text.split("//", 1)[1].split("/", 1)[0] if "//" in text else ""
    if "\\" in vorne or "@" in vorne or "%" in vorne:
        # Chrome liest "\\" wie "/" und entschluesselt %-Folgen im Namen - so liesse sich ein anderer Rechner tarnen.
        raise BrowserFehler("Diese Adresse ist ungew\u00f6hnlich geschrieben (\\, @ oder % im Namen) - so \u00f6ffne ich sie nicht.")
    host = (teile.hostname or "").strip(".").lower()
    if not host:
        raise BrowserFehler("Die Adresse hat keinen Namen.")
    if host == "localhost" or host.endswith(".localhost"):
        raise BrowserFehler("Den eigenen Rechner \u00f6ffnet der Nova-Browser nicht (Selbstschutz).")
    ip = _ip_wie_chrome(host)
    if ip is not None:
        if getattr(ip, "ipv4_mapped", None):
            ip = ip.ipv4_mapped
        if ip.is_loopback or ip.is_unspecified:
            raise BrowserFehler("Den eigenen Rechner \u00f6ffnet der Nova-Browser nicht (Selbstschutz).")
        if (ip.is_private or ip.is_link_local) and not heimnetz:
            raise BrowserFehler("Ger\u00e4te im Heimnetz (Router, NAS) \u00f6ffnet der Nova-Browser nicht.")
        if ip.is_multicast or ip.is_reserved:
            raise BrowserFehler("Diese Adresse ist gesperrt.")
    elif _HEIM_NAMEN.search(host) and not heimnetz:
        raise BrowserFehler("Ger\u00e4te im Heimnetz (Router, NAS) \u00f6ffnet der Nova-Browser nicht.")
    return text


# Knoepfe mit Folgen ausserhalb (Geld, Nachrichten, Loeschen): hoechste Freigabestufe.
_FOLGEN = re.compile(
    r"kauf|bestell|bezahl|zahlungspflichtig|zur kasse|checkout|\bbuy\b|\border\b|\bpay\b|purchase|"
    r"\u00fcberweis|ueberweis|k\u00fcndig|kuendig|l\u00f6sch|loesch|\bdelete\b|\bremove account|abonnier|subscribe|"
    r"ver\u00f6ffentlich|veroeffentlich|publish|\bposten\b|absenden|abschicken|\bsenden\b|\bsend\b|spenden|donate|"
    r"vertrag abschlie|jetzt buchen|verbindlich|zahlen\b|zahlung|\bpayment|kostenpflichtig|buchung abschlie|\bbook\b|"
    r"\bentfernen\b|\bremove\b|\bpost\b|\btweet|\bantworten\b|\breply\b|\bsubmit order|\bconfirm\b|best\u00e4tigen und|"
    r"geb\u00fchrenpflichtig|abonnement abschlie|\bunsubscribe|account l\u00f6schen|konto l\u00f6schen|\btransfer\b",
    re.I,
)


def hat_folgen(text: str) -> bool:
    """Klick auf so etwas hat Folgen ausserhalb (Kauf, Zahlung, Nachricht, Loeschen, Kuendigung)?"""
    return bool(_FOLGEN.search(str(text or "")))


# ------------------------------------------------------------------------------------------- WebSocket (selbst)
def _maskieren(daten: bytes, maske: bytes) -> bytes:
    n = len(daten)
    if not n:
        return b""
    schluessel = (maske * (n // 4 + 1))[:n]
    return (int.from_bytes(daten, "little") ^ int.from_bytes(schluessel, "little")).to_bytes(n, "little")


class WebSocket:
    """Kleiner WebSocket-Client (RFC 6455) fuer die CDP-Leitung zu 127.0.0.1 - nur Text-Nachrichten."""

    def __init__(self, host: str, port: int, pfad: str, timeout: float = 10.0, verbinden=socket.create_connection):
        self.sock = verbinden((host, port), timeout)
        schluessel = base64.b64encode(os.urandom(16)).decode()
        anfrage = (f"GET {pfad} HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                   f"Sec-WebSocket-Key: {schluessel}\r\nSec-WebSocket-Version: 13\r\n\r\n")
        self.sock.sendall(anfrage.encode("ascii"))
        roh = b""
        while b"\r\n\r\n" not in roh:
            stueck = self.sock.recv(4096)
            if not stueck:
                raise ConnectionError("WebSocket: Verbindung beim Aufbau geschlossen")
            roh += stueck
            if len(roh) > 65536:
                raise ConnectionError("WebSocket: Antwortkopf zu gross")
        kopf, self._puffer = roh.split(b"\r\n\r\n", 1)
        zeilen = kopf.decode("latin-1").split("\r\n")
        if " 101" not in zeilen[0]:
            raise ConnectionError(f"WebSocket: kein Upgrade ({zeilen[0][:60]})")
        erwartet = base64.b64encode(hashlib.sha1((schluessel + _GUID).encode()).digest()).decode()
        felder = {z.split(":", 1)[0].strip().lower(): z.split(":", 1)[1].strip() for z in zeilen[1:] if ":" in z}
        if felder.get("sec-websocket-accept") != erwartet:
            raise ConnectionError("WebSocket: falsche Bestaetigung")
        self._senden_lock = threading.Lock()
        self._teile: list[bytes] = []

    def _fuellen(self, n: int) -> None:
        """Puffer auf mindestens n Bytes bringen - ohne etwas herauszunehmen (eine Zeitgrenze verliert nichts)."""
        while len(self._puffer) < n:
            stueck = self.sock.recv(max(65536, n - len(self._puffer)))
            if not stueck:
                raise ConnectionError("WebSocket geschlossen")
            self._puffer += stueck

    def _genau(self, n: int) -> bytes:
        while len(self._puffer) < n:
            stueck = self.sock.recv(max(65536, n - len(self._puffer)))
            if not stueck:
                raise ConnectionError("WebSocket geschlossen")
            self._puffer += stueck
        daten, self._puffer = self._puffer[:n], self._puffer[n:]
        return daten

    def _rahmen_senden(self, opcode: int, daten: bytes) -> None:
        n = len(daten)
        if n < 126:
            kopf = struct.pack("!BB", 0x80 | opcode, 0x80 | n)
        elif n < 65536:
            kopf = struct.pack("!BBH", 0x80 | opcode, 0x80 | 126, n)
        else:
            kopf = struct.pack("!BBQ", 0x80 | opcode, 0x80 | 127, n)
        maske = os.urandom(4)
        with self._senden_lock:
            self.sock.sendall(kopf + maske + _maskieren(daten, maske))

    def senden(self, text: str) -> None:
        self._rahmen_senden(0x1, text.encode("utf-8"))

    def empfangen(self, timeout: float | None = None) -> str:
        """Naechste ganze Text-Nachricht. Ping wird beantwortet; Close -> ConnectionError; Zeit um -> TimeoutError."""
        self.sock.settimeout(timeout)
        teile = self._teile
        try:
            while True:
                # Erst den GANZEN Rahmen im Puffer haben, dann herausnehmen - sonst verliert eine Zeitgrenze mitten im
                # Rahmen den Kopf, und alles danach wird falsch gelesen (Review 16.12.2026).
                self._fuellen(2)
                b1, b2 = self._puffer[0], self._puffer[1]
                fin, opcode, laenge = b1 & 0x80, b1 & 0x0F, b2 & 0x7F
                kopf = 2
                if laenge == 126:
                    self._fuellen(4)
                    (laenge,) = struct.unpack("!H", self._puffer[2:4])
                    kopf = 4
                elif laenge == 127:
                    self._fuellen(10)
                    (laenge,) = struct.unpack("!Q", self._puffer[2:10])
                    kopf = 10
                if b2 & 0x80:
                    kopf += 4
                self._fuellen(kopf + laenge)
                rahmen = self._genau(kopf + laenge)
                maske = rahmen[kopf - 4:kopf] if b2 & 0x80 else b""
                daten = rahmen[kopf:]
                if maske:
                    daten = _maskieren(daten, maske)
                if opcode == 0x8:
                    raise ConnectionError("WebSocket vom Browser geschlossen")
                if opcode == 0x9:
                    self._rahmen_senden(0xA, daten)
                    continue
                if opcode == 0xA:
                    continue
                if opcode in (0x0, 0x1, 0x2):
                    teile.append(daten)
                    if fin:
                        ganz = b"".join(teile)
                        teile.clear()
                        return ganz.decode("utf-8", "replace")
        except socket.timeout as exc:
            raise TimeoutError("Browser antwortet nicht") from exc

    def schliessen(self) -> None:
        try:
            self._rahmen_senden(0x8, b"")
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass


class CdpFehler(RuntimeError):
    pass


class Cdp:
    """Befehle an eine Seite schicken und die passende Antwort abwarten; Ereignisse dazwischen werden gesammelt."""

    def __init__(self, ws):
        self.ws = ws
        self._id = 0
        self._lock = threading.RLock()
        self.ereignisse: deque = deque(maxlen=300)
        self.dialoge: list[dict] = []        # Dialoge der Seite (confirm/alert ...) - beantwortet, fuers Modell gemerkt
        self.url_erlaubt = None              # Pruefung fuer Seiten-Navigationen (Fetch, nur Dokumente)
        self.gesperrt: list[str] = []        # abgewiesene Navigationen, fuers Modell gemerkt

    def _ereignis(self, nachricht: dict) -> None:
        """Ereignis merken. Ein JS-Dialog wuerde die Seite blockieren: sofort beantworten, ohne auf die Antwort zu
        warten (confirm/prompt: abbrechen - sicher; alert: OK; beforeunload: Seite verlassen erlaubt)."""
        if nachricht.get("method") == "Page.javascriptDialogOpening":
            p = nachricht.get("params") or {}
            art = str(p.get("type") or "")
            annehmen = art in ("alert", "beforeunload")
            self._id += 1
            try:
                self.ws.senden(json.dumps({"id": self._id, "method": "Page.handleJavaScriptDialog",
                                           "params": {"accept": annehmen}}))
            except OSError:
                pass
            self.dialoge.append({"art": art, "text": str(p.get("message") or "")[:300], "angenommen": annehmen})
            return
        if nachricht.get("method") == "Fetch.requestPaused":
            # Jede Seiten-Navigation (auch per Link, Weiterleitung, Skript, iframe) laeuft hier durch: eigener Rechner und
            # Heimnetz nie (Network.setBlockedURLs greift fuer Navigationen nicht - gemessen 16.12.2026).
            p = nachricht.get("params") or {}
            url = str((p.get("request") or {}).get("url") or "")
            pruefen = self.url_erlaubt
            frei = True
            if pruefen is not None and url.lower().startswith(("http:", "https:")):
                try:
                    frei = bool(pruefen(url))
                except Exception:  # noqa: BLE001
                    frei = False
            self._id += 1
            befehl = ({"id": self._id, "method": "Fetch.continueRequest", "params": {"requestId": p.get("requestId")}}
                      if frei else
                      {"id": self._id, "method": "Fetch.failRequest",
                       "params": {"requestId": p.get("requestId"), "errorReason": "BlockedByClient"}})
            try:
                self.ws.senden(json.dumps(befehl))
            except OSError:
                pass
            if not frei:
                self.gesperrt.append(url[:200])
            return
        self.ereignisse.append(nachricht)

    def befehl(self, methode: str, params: dict | None = None, timeout: float = 15.0) -> dict:
        with self._lock:
            self._id += 1
            mid = self._id
            self.ws.senden(json.dumps({"id": mid, "method": methode, "params": params or {}}))
            ende = time.monotonic() + timeout
            while True:
                rest = ende - time.monotonic()
                if rest <= 0:
                    raise TimeoutError(f"Browser antwortet nicht ({methode})")
                nachricht = json.loads(self.ws.empfangen(rest))
                if nachricht.get("id") == mid:
                    if "error" in nachricht:
                        raise CdpFehler(str((nachricht.get("error") or {}).get("message") or "Fehler"))
                    return nachricht.get("result") or {}
                if "method" in nachricht:
                    self._ereignis(nachricht)

    def warte_auf(self, methoden: tuple[str, ...], timeout: float, passt=None) -> dict | None:
        """Wartet auf eines der Ereignisse (auch schon gesammelte). None, wenn die Zeit um ist.
        passt(ereignis) -> bool: nur passende zaehlen (z.B. nur der Hauptrahmen, nicht ein iframe)."""
        with self._lock:
            ende = time.monotonic() + timeout
            while True:
                for e in list(self.ereignisse):
                    if e.get("method") in methoden and (passt is None or passt(e)):
                        self.ereignisse.remove(e)
                        return e
                rest = ende - time.monotonic()
                if rest <= 0:
                    return None
                try:
                    nachricht = json.loads(self.ws.empfangen(rest))
                except TimeoutError:
                    return None
                if "method" in nachricht:
                    self._ereignis(nachricht)


# ------------------------------------------------------------------------------------------- Seiten-Helfer (JS)
# Laeuft in der abgeschirmten Welt der Seite. Kennungen (e1, e2 ...) bleiben fuer dasselbe Dokument gleich; "doc" ist
# eine Zufallskennung des Dokuments - nach einem Seitenwechsel passt sie nicht mehr (Kennung veraltet).
HELFER_JS = r"""
(function(){
if (window.__nova) return window.__nova;
const refs = new Map(), ids = new WeakMap(); let zaehler = 0;
const doc = Math.random().toString(36).slice(2, 8);
const ZIELE = 'a[href],button,input:not([type=hidden]),select,textarea,summary,label,[role=button],[role=link],' +
  '[role=checkbox],[role=radio],[role=tab],[role=menuitem],[role=menuitemcheckbox],[role=option],[role=switch],' +
  '[role=combobox],[role=textbox],[role=searchbox],[role=slider],[contenteditable=""],[contenteditable=true],[onclick]';
function sichtbar(el){
  const r = el.getBoundingClientRect();
  if (r.width < 2 || r.height < 2) return false;
  const s = getComputedStyle(el);
  return s.visibility !== 'hidden' && s.display !== 'none' && parseFloat(s.opacity || '1') > 0.05;
}
function ref(el){ let r = ids.get(el); if (!r){ r = 'e' + (++zaehler); ids.set(el, r); refs.set(r, new WeakRef(el)); } return r; }
function kurz(t, n){ t = String(t || '').replace(/\s+/g, ' ').trim(); return t.length > n ? t.slice(0, n - 1) + '\u2026' : t; }
function geheim(el){
  const t = (el.type || '').toLowerCase(), a = (el.autocomplete || '').toLowerCase();
  const n = ((el.name || '') + ' ' + (el.id || '') + ' ' + (el.getAttribute('aria-label') || '')).toLowerCase();
  return t === 'password' || a.indexOf('cc-') === 0 || a === 'one-time-code' || a === 'current-password' ||
    a === 'new-password' || /(^|[^a-z])(pin|cvc|cvv|tan|iban|kartennummer|cardnumber|card-number|ccnum|securitycode)([^a-z]|$)/.test(n);
}
function name(el){
  const a = el.getAttribute('aria-label'); if (a) return kurz(a, 80);
  const lb = el.getAttribute('aria-labelledby');
  if (lb){ const t = lb.split(/\s+/).map(i => { const x = document.getElementById(i); return x ? x.innerText : ''; }).join(' '); if (t.trim()) return kurz(t, 80); }
  if (el.labels && el.labels.length) return kurz(Array.from(el.labels).map(l => l.innerText).join(' '), 80);
  const tag = el.tagName.toLowerCase();
  if (tag === 'input' && /^(submit|button|reset)$/i.test(el.type || '')) return kurz(el.value, 80);
  const txt = (tag === 'input' || tag === 'textarea' || tag === 'select') ? '' : el.innerText;
  if (txt && txt.trim()) return kurz(txt, 80);
  const img = el.querySelector && el.querySelector('img[alt],svg[aria-label]');
  return kurz(el.getAttribute('placeholder') || el.getAttribute('title') || el.getAttribute('alt') ||
    (img && (img.getAttribute('alt') || img.getAttribute('aria-label'))) || el.getAttribute('name') || '', 80);
}
function rolle(el){
  const r = el.getAttribute('role'); if (r) return r;
  const tag = el.tagName.toLowerCase();
  if (tag === 'a') return 'link';
  if (tag === 'button' || tag === 'summary') return 'button';
  if (tag === 'select') return 'auswahl';
  if (tag === 'textarea') return 'textfeld';
  if (tag === 'label') return 'label';
  if (tag === 'input'){
    const t = (el.type || 'text').toLowerCase();
    if (t === 'checkbox' || t === 'radio') return t;
    if (/^(submit|button|reset|image)$/.test(t)) return 'button';
    return t === 'search' ? 'suchfeld' : 'textfeld';
  }
  if (el.isContentEditable) return 'textfeld';
  return 'klickbar';
}
function sammeln(wurzel, aus){
  for (const el of wurzel.querySelectorAll('*')){
    if (el.matches(ZIELE)) aus.push(el);
    if (el.shadowRoot) sammeln(el.shadowRoot, aus);
  }
}
function drin(el, t){
  if (!t) return false;
  if (t === el || el.contains(t) || t.contains(el)) return true;
  let n = el;
  for (;;){ const w = n.getRootNode(); if (!w || !w.host) return false; if (w.host === t) return true; n = w.host; }
}
function beschreiben(t){
  if (!t) return 'nichts';
  return kurz((t.tagName || '').toLowerCase() + ' ' + (name(t) || (t.innerText || '')), 70);
}
function eintrag(el, vh, vw){
  const r = el.getBoundingClientRect();
  const e = {ref: ref(el), rolle: rolle(el), name: name(el)};
  e.sicht = r.bottom > 0 && r.top < vh && r.right > 0 && r.left < vw;
  const tag = el.tagName.toLowerCase();
  if (tag === 'a'){ const h = el.getAttribute('href') || ''; e.ziel = kurz(h.indexOf('javascript:') === 0 ? '' : h, 90); }
  if (tag === 'input' || tag === 'textarea' || el.isContentEditable){
    const t = (el.type || '').toLowerCase();
    if (t === 'checkbox' || t === 'radio') e.an = !!el.checked;
    else if (geheim(el)){ e.geheim = true; e.gefuellt = !!el.value; }
    else if (!/^(submit|button|reset|image)$/.test(t)) e.wert = kurz(el.isContentEditable ? el.innerText : el.value, 60);
  }
  if (tag === 'select'){
    const o = el.options[el.selectedIndex]; e.wert = o ? kurz(o.text, 40) : '';
    e.optionen = Array.from(el.options).slice(0, 12).map(x => kurz(x.text, 30));
  }
  if (el.disabled || el.getAttribute('aria-disabled') === 'true') e.aus = true;
  if (el.getAttribute('aria-expanded')) e.offen = el.getAttribute('aria-expanded') === 'true';
  return e;
}
function enterZiel(el){
  // Was Enter in diesem Feld ausloest: der Absende-Knopf des Formulars - oder (ohne Formular, mehrzeilig/frei editierbar)
  // vermutlich "Nachricht senden" wie in Chats und Web-Mail.
  const f = el.form || (el.closest && el.closest('form'));
  if (f){
    const k = f.querySelector('[type=submit], button:not([type=button]):not([type=reset])');
    return k ? (name(k) || 'Absenden') : 'Formular absenden';
  }
  if (el.isContentEditable || el.tagName === 'TEXTAREA' || /textbox/.test(el.getAttribute('role') || '')) return 'Nachricht senden';
  return '';
}
function element(r, d){
  if (d && d !== doc) return {fehler: 'ref_alt'};
  const w = refs.get(r), el = w && w.deref();
  if (!el || !el.isConnected) return {fehler: 'ref_weg'};
  return {el: el};
}
function seitentext(max){
  const b = document.querySelector('main,[role=main],article') || document.body;
  if (!b) return '';
  const t = (b.innerText || '').replace(/[ \t]+/g, ' ').replace(/\n\s*\n+/g, '\n').trim();
  return t.length > max ? t.slice(0, max) + '\u2026' : t;
}
window.__nova = {
  doc: doc,
  lesen: function(suche, max, textMax, nurSicht, start){
    if (zaehler === 0 && start > 0) zaehler = start;   // Kennungen wiederholen sich nie (auch nicht auf neuen Seiten)
    const els = []; sammeln(document, els);
    const vh = innerHeight, vw = innerWidth, liste = [];
    const s = String(suche || '').toLowerCase();
    for (const el of els){
      if (el.tagName === 'LABEL' && !(el.control && !sichtbar(el.control))) continue;
      if (!sichtbar(el)) continue;
      const e = eintrag(el, vh, vw);
      if (s && (e.name + ' ' + (e.ziel || '') + ' ' + (e.wert || '')).toLowerCase().indexOf(s) < 0) continue;
      if (nurSicht && !e.sicht) continue;
      liste.push(e);
    }
    const sicht = liste.filter(e => e.sicht), rest = liste.filter(e => !e.sicht);
    const alle = sicht.concat(rest);
    return {doc: doc, titel: document.title, url: location.href, elemente: alle.slice(0, max), zaehler: zaehler,
      weitere: Math.max(0, alle.length - max), text: textMax > 0 ? seitentext(textMax) : '',
      scroll: {y: Math.round(scrollY), h: document.documentElement.scrollHeight, vh: vh}};
  },
  ziel: function(r, d){
    const x = element(r, d); if (x.fehler) return x;
    const el = x.el;
    el.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'});
    const b = el.getBoundingClientRect();
    const px = b.left + Math.min(b.width / 2, Math.max(4, b.width - 4)), py = b.top + b.height / 2;
    const t = document.elementFromPoint(px, py);
    const ok = drin(el, t);
    return {x: px, y: py, ok: ok, verdeckt: ok ? '' : beschreiben(t), name: name(el), rolle: rolle(el),
      geheim: (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') && geheim(el), aus: !!el.disabled};
  },
  fokus: function(r, d, ersetzen){
    const x = element(r, d); if (x.fehler) return x;
    const el = x.el;
    el.scrollIntoView({block: 'center', behavior: 'instant'});
    el.focus();
    if (ersetzen){
      if (el.select && /^(INPUT|TEXTAREA)$/.test(el.tagName)) el.select();
      else if (el.isContentEditable){ const g = document.createRange(); g.selectNodeContents(el); const s = getSelection(); s.removeAllRanges(); s.addRange(g); }
    }
    const a = document.activeElement;
    return {ok: a === el || el.contains(a) || (a && a.shadowRoot && drin(el, a)), name: name(el), rolle: rolle(el),
      geheim: (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') && geheim(el), enter: enterZiel(el)};
  },
  waehlen: function(r, d, wert){
    const x = element(r, d); if (x.fehler) return x;
    const el = x.el;
    if (el.tagName !== 'SELECT') return {fehler: 'keine_auswahl'};
    const w = String(wert || '').toLowerCase().trim();
    const opts = Array.from(el.options);
    const o = opts.find(o => o.text.toLowerCase().trim() === w || o.value.toLowerCase() === w) ||
      opts.find(o => o.text.toLowerCase().indexOf(w) >= 0);
    if (!o) return {fehler: 'option_fehlt', optionen: opts.slice(0, 20).map(o => kurz(o.text, 30))};
    el.value = o.value;
    el.dispatchEvent(new Event('input', {bubbles: true}));
    el.dispatchEvent(new Event('change', {bubbles: true}));
    return {ok: true, gewaehlt: kurz(o.text, 40), name: name(el)};
  },
  scrollen: function(richtung){
    const f = richtung === 'hoch' ? -0.8 : richtung === 'oben' ? -1e9 : richtung === 'unten' ? 1e9 : 0.8;
    window.scrollBy(0, f * innerHeight);
    return {y: Math.round(scrollY)};
  },
  aktiv: function(){
    const a = document.activeElement;
    if (!a || a === document.body) return {name: '', enter: ''};
    const tag = a.tagName;
    const feld = tag === 'INPUT' || tag === 'TEXTAREA' || a.isContentEditable;
    return {name: name(a), rolle: rolle(a), enter: feld ? enterZiel(a) : (name(a) || '')};
  },
  textDa: function(t){ return (document.body && document.body.innerText || '').toLowerCase().indexOf(String(t).toLowerCase()) >= 0; }
};
return window.__nova;
})()
"""

_TASTEN = {
    "enter": ("Enter", "Enter", 13, "\r"), "tab": ("Tab", "Tab", 9, ""), "escape": ("Escape", "Escape", 27, ""),
    "esc": ("Escape", "Escape", 27, ""), "backspace": ("Backspace", "Backspace", 8, ""),
    "delete": ("Delete", "Delete", 46, ""), "arrowdown": ("ArrowDown", "ArrowDown", 40, ""),
    "arrowup": ("ArrowUp", "ArrowUp", 38, ""), "arrowleft": ("ArrowLeft", "ArrowLeft", 37, ""),
    "arrowright": ("ArrowRight", "ArrowRight", 39, ""), "pagedown": ("PageDown", "PageDown", 34, ""),
    "pageup": ("PageUp", "PageUp", 33, ""), "home": ("Home", "Home", 36, ""), "end": ("End", "End", 35, ""),
    "space": (" ", "Space", 32, " "),
}


# ------------------------------------------------------------------------------------------- Darstellung
def _zeile(e: dict) -> str:
    rollen = {"link": "Link", "button": "Knopf", "textfeld": "Textfeld", "suchfeld": "Suchfeld", "auswahl": "Auswahl",
              "checkbox": "H\u00e4kchen", "radio": "Option", "label": "Schalter", "klickbar": "Klickbar"}
    teile = [f"[{e.get('ref')}]", rollen.get(str(e.get("rolle")), str(e.get("rolle") or "")),
             json.dumps(str(e.get("name") or ""), ensure_ascii=False)]
    if e.get("geheim"):
        teile.append("(geheim, " + ("ausgef\u00fcllt" if e.get("gefuellt") else "leer") + ")")
    elif "wert" in e and e.get("rolle") != "auswahl":
        teile.append("= " + json.dumps(str(e.get("wert") or ""), ensure_ascii=False))
    if e.get("rolle") == "auswahl":
        teile.append("= " + json.dumps(str(e.get("wert") or ""), ensure_ascii=False))
        if e.get("optionen"):
            teile.append("{" + " | ".join(str(o) for o in e["optionen"]) + "}")
    if "an" in e:
        teile.append("[x]" if e.get("an") else "[ ]")
    if e.get("ziel"):
        teile.append("-> " + str(e["ziel"]))
    if e.get("aus"):
        teile.append("(gesperrt)")
    if "offen" in e:
        teile.append("(offen)" if e.get("offen") else "(zu)")
    return " ".join(t for t in teile if t)


def darstellen(stand: dict, hinweis: str = "") -> str:
    """Kurzer Text-Stand der Seite fuer das Modell."""
    if not isinstance(stand, dict):
        return hinweis or "(kein Stand)"
    zeilen = []
    if hinweis:
        zeilen.append(hinweis)
    zeilen.append(f"Seite: {stand.get('titel') or '(ohne Titel)'} \u2013 {stand.get('url') or ''}")
    elemente = stand.get("elemente") or []
    sichtbar = [e for e in elemente if e.get("sicht")]
    weiter_unten = [e for e in elemente if not e.get("sicht")]
    for e in sichtbar:
        zeilen.append(_zeile(e))
    if weiter_unten:
        zeilen.append("-- weiter unten/au\u00dferhalb:")
        zeilen.extend(_zeile(e) for e in weiter_unten)
    if stand.get("weitere"):
        zeilen.append(f"(+{stand['weitere']} weitere Elemente - 'lesen' mit suche oder 'scrollen')")
    sc = stand.get("scroll") or {}
    if sc.get("h") and sc.get("vh") and sc["h"] > sc["vh"] * 1.2:
        prozent = min(100, round((sc.get("y", 0) + sc["vh"]) * 100 / max(1, sc["h"])))
        zeilen.append(f"(Seite zu {prozent} % gesehen)")
    if stand.get("text"):
        zeilen.append("Text:\n" + str(stand["text"]))
    return "\n".join(zeilen)


# ------------------------------------------------------------------------------------------- Der Browser
def _browser_finden() -> str | None:
    from .app.launcher import find_browser

    return find_browser()


class NovaBrowser:
    """Ein eigener Edge/Chrome (eigenes Profil) und die Leitung zur aktuellen Seite."""

    def __init__(self, profil: Path, browser_exe: Callable[[], str | None] = _browser_finden,
                 starten: Callable[..., Any] = subprocess.Popen, http_holen: Callable[[str], str] | None = None,
                 verbinden: Callable[[str], Any] | None = None):
        self.profil = Path(profil)
        self._browser_exe = browser_exe
        self._starten = starten
        self._http = http_holen or self._http_standard
        self._verbinden = verbinden or self._ws_verbinden
        self.proc = None
        self.port: int | None = None
        self.sichtbar = False
        self.cdp: Cdp | None = None
        self.ziel_id = ""
        self.haupt_frame = ""
        self.bekannte_seiten: set[str] = set()
        self._kontext: int | None = None
        self.doc = ""
        self._ref_max = 0
        self.lock = threading.RLock()

    # -- Start / Verbindung ------------------------------------------------------------------------------------
    @staticmethod
    def _http_standard(url: str) -> str:
        with urllib.request.urlopen(url, timeout=5) as r:  # noqa: S310 - nur 127.0.0.1 (DevTools des eigenen Browsers)
            return r.read().decode("utf-8")

    @staticmethod
    def _ws_verbinden(ws_url: str):
        teile = urlsplit(ws_url)
        return WebSocket(teile.hostname or "127.0.0.1", int(teile.port or 80), teile.path or "/")

    def laeuft(self) -> bool:
        """Steht die Leitung? (Edge/Chrome starten ueber einen kurzen Zwischenprozess - dessen Ende sagt nichts.)"""
        if self.cdp is None or not self.port:
            return False
        try:
            self._http(f"http://127.0.0.1:{self.port}/json/version")
            return True
        except Exception:  # noqa: BLE001
            return False

    def _alten_schliessen(self, aktiv: Path) -> None:
        """Laeuft noch ein Nova-Browser mit diesem Profil (z.B. nach einem Absturz)? Dann sauber schliessen -
        sonst wuerde der neue Start nur an ihn weitergereicht."""
        try:
            port = int(aktiv.read_text(encoding="utf-8").split()[0])
            info = json.loads(self._http(f"http://127.0.0.1:{port}/json/version"))
            alt = Cdp(self._verbinden(str(info["webSocketDebuggerUrl"])))
            try:
                alt.befehl("Browser.close", timeout=3)
            finally:
                alt.ws.schliessen()
            time.sleep(0.4)
        except Exception:  # noqa: BLE001 - keiner da
            pass

    def starten(self, sichtbar: bool = False) -> None:
        if self.laeuft() and self.sichtbar == bool(sichtbar):
            return
        letzte_url = ""
        if self.laeuft():
            try:
                letzte_url = str(self.js("location.href") or "")
            except Exception:  # noqa: BLE001
                letzte_url = ""
        self.beenden()
        exe = self._browser_exe()
        if not exe:
            raise BrowserFehler("Kein Edge oder Chrome gefunden - der Nova-Browser braucht einen davon.")
        self.profil.mkdir(parents=True, exist_ok=True)
        aktiv = self.profil / "DevToolsActivePort"
        self._alten_schliessen(aktiv)
        try:
            aktiv.unlink()
        except OSError:
            pass
        argumente = [exe, f"--user-data-dir={self.profil}", "--remote-debugging-port=0", "--no-first-run",
                     "--no-default-browser-check", "--disable-features=Translate,msEdgeShopping",
                     "--window-size=1280,900", "about:blank"]
        if not sichtbar:
            argumente.insert(1, "--headless=new")
        self.proc = self._starten(argumente, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.sichtbar = bool(sichtbar)
        ende = time.monotonic() + 15
        while time.monotonic() < ende:
            try:
                zeilen = aktiv.read_text(encoding="utf-8").split()
                if zeilen and zeilen[0].isdigit():
                    self.port = int(zeilen[0])
                    break
            except OSError:
                pass
            code = self.proc.poll()
            if code not in (None, 0) and time.monotonic() > ende - 12:
                raise BrowserFehler(f"Der Browser hat sich gleich wieder beendet (Code {code}).")
            time.sleep(0.05)
        else:
            self.beenden()
            raise BrowserFehler("Der Browser startet nicht (keine Steuer-Leitung).")
        self._seite_verbinden()
        if letzte_url and letzte_url.startswith("http"):
            self.navigieren(letzte_url)

    def _seiten(self) -> list[dict]:
        roh = json.loads(self._http(f"http://127.0.0.1:{self.port}/json/list"))
        return [z for z in roh if isinstance(z, dict) and z.get("type") == "page" and z.get("webSocketDebuggerUrl")]

    def _seite_verbinden(self, ziel: dict | None = None) -> None:
        if ziel is None:
            seiten = self._seiten()
            if not seiten:
                raise BrowserFehler("Der Browser hat keine Seite offen.")
            ziel = seiten[0]
        if self.cdp is not None:
            try:
                self.cdp.ws.schliessen()
            except Exception:  # noqa: BLE001
                pass
        self.cdp = Cdp(self._verbinden(str(ziel["webSocketDebuggerUrl"])))
        self.ziel_id = str(ziel.get("id") or "")
        self._kontext = None
        self.doc = ""
        self.cdp.befehl("Page.enable")
        try:
            baum = self.cdp.befehl("Page.getFrameTree")
            self.haupt_frame = str(baum["frameTree"]["frame"]["id"])
        except (CdpFehler, TimeoutError, KeyError, TypeError):
            self.haupt_frame = ""
        try:
            # Auch was die Seite selbst ansteuert (Links, Weiterleitungen, Skripte), kommt nie an den eigenen Rechner
            # oder ins Heimnetz (Review 16.12.2026: adresse_pruefen allein deckte nur 'oeffnen' ab).
            self.cdp.befehl("Network.enable", {"maxTotalBufferSize": 0, "maxResourceBufferSize": 0})
            self.cdp.befehl("Network.setBlockedURLs", {"urls": GESPERRTE_ZIELE})
        except (CdpFehler, TimeoutError):
            pass
        self.bekannte_seiten = {self.ziel_id}
        if not self.sichtbar:
            # Unsichtbar steuert nur Nova: jede Seiten-Navigation wird vorher geprueft. (Sichtbar bedient evtl. der Mensch
            # selbst - dort keine Unterbrechung; nachgeladene Inhalte sperrt setBlockedURLs oben trotzdem.)
            try:
                self.cdp.url_erlaubt = _navigation_erlaubt
                self.cdp.befehl("Fetch.enable", {"patterns": [{"urlPattern": "*", "resourceType": "Document",
                                                                "requestStage": "Request"}]})
            except (CdpFehler, TimeoutError):
                self.cdp.url_erlaubt = None
            # Unsichtbar meldet sich Chrome als "HeadlessChrome" - manche Seiten sperren das. Normale Kennung setzen.
            try:
                ua = str(self.cdp.befehl("Browser.getVersion").get("userAgent") or "")
                if "Headless" in ua:
                    self.cdp.befehl("Emulation.setUserAgentOverride", {"userAgent": ua.replace("HeadlessChrome", "Chrome")})
            except (CdpFehler, TimeoutError):
                pass

    def beenden(self) -> None:
        cdp, proc, port = self.cdp, self.proc, self.port
        self.cdp, self.proc, self._kontext, self.doc, self.port = None, None, None, "", None
        if cdp is not None:
            try:
                cdp.befehl("Browser.close", timeout=3)
            except Exception:  # noqa: BLE001
                pass
            try:
                cdp.ws.schliessen()
            except Exception:  # noqa: BLE001
                pass
        elif port:
            self._alten_schliessen(self.profil / "DevToolsActivePort")
        if proc is not None and proc.poll() is None:
            try:
                proc.wait(timeout=3)
            except Exception:  # noqa: BLE001
                try:
                    proc.terminate()
                except OSError:
                    pass

    # -- Skript in der abgeschirmten Welt ----------------------------------------------------------------------
    def _welt(self) -> int:
        if self._kontext is None:
            baum = self.cdp.befehl("Page.getFrameTree")
            frame = baum["frameTree"]["frame"]["id"]
            self._kontext = int(self.cdp.befehl("Page.createIsolatedWorld", {
                "frameId": frame, "worldName": WELT, "grantUniveralAccess": False})["executionContextId"])
        return self._kontext

    def js(self, ausdruck: str, timeout: float = 10.0) -> Any:
        """Ausdruck in Novas Welt auswerten; `N` ist dort der Seiten-Helfer."""
        quelle = f"(function(){{const N = {HELFER_JS.strip()}; return ({ausdruck});}})()"
        for versuch in (1, 2):
            try:
                r = self.cdp.befehl("Runtime.evaluate", {"expression": quelle, "contextId": self._welt(),
                                                         "returnByValue": True, "awaitPromise": True}, timeout)
            except CdpFehler as exc:
                if versuch == 1 and "context" in str(exc).lower():
                    self._kontext = None
                    continue
                raise BrowserFehler(f"Seite nicht lesbar ({exc}).") from exc
            if r.get("exceptionDetails"):
                d = r["exceptionDetails"]
                text = (d.get("exception") or {}).get("description") or d.get("text") or "Skriptfehler"
                raise BrowserFehler(f"Seite nicht lesbar ({str(text)[:160]}).")
            return (r.get("result") or {}).get("value")
        raise BrowserFehler("Seite nicht lesbar.")

    # -- Warten ------------------------------------------------------------------------------------------------
    def _laden_abwarten(self, start_frist: float = 0.0, max_s: float = 12.0) -> None:
        """Nach Klick/Navigation: Wenn eine Navigation beginnt, bis DOMContentLoaded warten; sonst kurz ruhen lassen."""
        if start_frist > 0:
            haupt = self.haupt_frame

            def hauptrahmen(e: dict) -> bool:   # ein iframe (Captcha, Zahlung, Werbung) ist keine Navigation der Seite
                fid = str((e.get("params") or {}).get("frameId") or "")
                return not haupt or not fid or fid == haupt

            e = self.cdp.warte_auf(("Page.frameStartedLoading", "Page.frameRequestedNavigation",
                                    "Page.navigatedWithinDocument"), start_frist, passt=hauptrahmen)
            if e is None:
                time.sleep(0.12)   # nur DOM-Aenderung (Menue, Dialog): kurz Zeit zum Zeichnen
                return
            if e.get("method") == "Page.navigatedWithinDocument":
                time.sleep(0.25)
                return
        self.cdp.warte_auf(("Page.domContentEventFired", "Page.loadEventFired"), max_s)
        self._kontext = None
        time.sleep(0.2)            # Seiten mit Skript-Aufbau (React & Co.) brauchen einen Moment

    def navigieren(self, url: str) -> None:
        self.cdp.ereignisse.clear()
        r = self.cdp.befehl("Page.navigate", {"url": url}, timeout=20)
        if r.get("errorText"):
            raise BrowserFehler(f"Seite nicht erreichbar ({r['errorText']}).")
        self._laden_abwarten()

    def neue_seite_pruefen(self) -> bool:
        """Hat ein Klick einen neuen Tab geoeffnet? Dann dorthin wechseln."""
        try:
            seiten = self._seiten()
        except Exception:  # noqa: BLE001
            return False
        neu = [s for s in seiten if str(s.get("id")) not in self.bekannte_seiten]
        self.bekannte_seiten |= {str(s.get("id")) for s in seiten}
        if neu:
            bekannt = set(self.bekannte_seiten)
            self._seite_verbinden(neu[0])
            self.bekannte_seiten |= bekannt
            self._laden_abwarten(max_s=8)
            return True
        return False

    # -- Lesen / Handeln ---------------------------------------------------------------------------------------
    def lesen(self, suche: str = "", kurz: bool = False) -> dict:
        stand = self.js(f"N.lesen({json.dumps(str(suche or ''))}, {NACH_AKTION_MAX if kurz else LESEN_MAX}, "
                        f"{TEXT_KURZ if kurz else TEXT_MAX}, {'true' if kurz else 'false'}, {self._ref_max})")
        if isinstance(stand, dict):
            self.doc = str(stand.get("doc") or "")
            try:
                self._ref_max = max(self._ref_max, int(stand.get("zaehler") or 0))
            except (TypeError, ValueError):
                pass
        return stand if isinstance(stand, dict) else {}

    def ziel(self, ref: str) -> dict:
        return self.js(f"N.ziel({json.dumps(str(ref))}, {json.dumps(self.doc)})") or {}

    def maus_klick(self, x: float, y: float) -> None:
        for typ in ("mouseMoved", "mousePressed", "mouseReleased"):
            p = {"type": typ, "x": x, "y": y, "button": "left" if typ != "mouseMoved" else "none",
                 "clickCount": 1 if typ != "mouseMoved" else 0}
            self.cdp.befehl("Input.dispatchMouseEvent", p)

    def fokus(self, ref: str, ersetzen: bool = True) -> dict:
        return self.js(f"N.fokus({json.dumps(str(ref))}, {json.dumps(self.doc)}, {'true' if ersetzen else 'false'})") or {}

    def text_einfuegen(self, text: str) -> None:
        self.cdp.befehl("Input.insertText", {"text": str(text)})

    def taste(self, name: str) -> None:
        schluessel = _TASTEN.get(str(name or "").replace(" ", "").lower())
        if schluessel is None:
            raise BrowserFehler(f"Unbekannte Taste '{name}'. M\u00f6glich: " + ", ".join(sorted(_TASTEN)))
        key, code, vk, text = schluessel
        unten = {"type": "keyDown" if text else "rawKeyDown", "key": key, "code": code, "windowsVirtualKeyCode": vk,
                 "nativeVirtualKeyCode": vk}
        if text:
            unten.update({"text": text, "unmodifiedText": text})
        self.cdp.befehl("Input.dispatchKeyEvent", unten)
        self.cdp.befehl("Input.dispatchKeyEvent", {"type": "keyUp", "key": key, "code": code,
                                                   "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk})

    def foto(self) -> bytes:
        r = self.cdp.befehl("Page.captureScreenshot", {"format": "jpeg", "quality": 60}, timeout=20)
        return base64.b64decode(r.get("data") or "")


# ------------------------------------------------------------------------------------------- Ein Browser je Nova
_BROWSER: NovaBrowser | None = None
_BROWSER_LOCK = threading.Lock()


def browser_fuer(root) -> NovaBrowser:
    global _BROWSER
    with _BROWSER_LOCK:
        if _BROWSER is None:
            _BROWSER = NovaBrowser(Path(root) / "data" / "nova-browser")
            import atexit

            atexit.register(_BROWSER.beenden)
        return _BROWSER
