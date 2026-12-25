"""Live-Kopplung: PC-Nova und Handy-Nova sehen sich gegenseitig live zu - und man kann eingreifen.

Aufbau (nur im Heimnetz/WLAN, nur nach ausdruecklicher Kopplung):

* Der PC ist der Gastgeber. Er oeffnet ein eigenes kleines "Live-Tor" (Standard-Port 8766). Jede Anfrage dort
  braucht den Kopplungs-Schluessel (32 Zufallsbytes, steckt im Link/QR-Code); Anfragen aus dem Internet (keine
  private Adresse) werden immer abgewiesen, falsche Schluessel sperren nach 10 Versuchen fuer 10 Minuten.
* Wer den Link hat (Handy-Browser oder Nova-Handy-App), sieht die PC-Nova live - Chat, Werkzeug-Schritte und
  auf Wunsch den Bildschirm - und kann ihr schreiben (auch "sofort", dann unterbricht sie) oder sie stoppen.
* Laeuft auf dem Handy eine eigene Nova (Termux), verbindet sie sich als Gast (GastBruecke): Sie schickt ihre
  Ereignisse an den PC (dort sieht man "Handy live") und holt Auftraege ab, die am PC fuer das Handy getippt
  wurden. Umgekehrt zeigt sie auf dem Handy die PC-Ereignisse an.

Rueckfragen ("Darf ich ...?") beantwortet man nur auf dem Geraet, auf dem die Nova laeuft - aus der Ferne sieht
man sie nur. Eine fremde Nachricht beginnt immer mit "Vom Handy:" / "Vom PC:", darum gibt es aus der Ferne auch
keine /Befehle.
"""
from __future__ import annotations

import base64
import hmac
import io
import ipaddress
import json
import queue
import secrets
import socket
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlencode, urlsplit

from .logging_setup import get_logger

logger = get_logger(__name__)

STANDARD_PORT = 8766
PORT_VERSUCHE = 10              # ist 8766 belegt: die naechsten Ports probieren
DATEI = "live_kopplung.json"    # in <Projekt>/data (Nutzerdaten - ein Update fasst sie nie an)
MAX_KOERPER = 64 * 1024
MAX_TEXT = 4000
MAX_STAPEL = 200                # so viele Ereignisse schickt der Gast hoechstens auf einmal
SPERRE_VERSUCHE = 10
SPERRE_FENSTER = 600.0
BILD_TAKT = 1.5                 # Sekunden zwischen zwei Bildschirm-Bildern
BILD_KANTE = 1280
GAST_FRISCH = 40.0              # so lange gilt der Gast nach dem letzten Lebenszeichen als verbunden
AUFTRAG_WARTEN = 25.0           # Long-Poll fuer Auftraege an den Gast

VOM_HANDY = "\U0001F4F1 Vom Handy: "
VOM_PC = "\U0001F4BB Vom PC: "

_DIR = Path(__file__).resolve().parent / "app" / "static"


class KopplungFehler(Exception):
    """Verstaendliche Fehlermeldung fuer die Oberflaeche."""


# ----------------------------------------------------------------------------- Hilfen
def _kurz(text: Any, grenze: int) -> str:
    text = str(text or "")
    return text if len(text) <= grenze else text[: grenze - 1] + "\u2026"


def ereignis_fuer_partner(ev: dict) -> dict | None:
    """Was das andere Geraet sehen darf - klein und ohne lokale Pfade/Adressen. None = nicht weitergeben.
    Nur die Haupt-Spur (parallele Spuren bleiben privat), keine Gedanken, keine Zustands-Interna."""
    if not isinstance(ev, dict):
        return None
    if ev.get("spur") not in (None, "", "haupt"):
        return None
    art = ev.get("type")
    if art == "user":
        bilder = ev.get("images") if isinstance(ev.get("images"), list) else []
        # angehaengte Dateien (assistant/anhaenge.py) sind keine Bilder - und ihre Pfade bleiben auf diesem Geraet
        dateien = sum(1 for b in bilder if isinstance(b, dict) and b.get("datei"))
        aus = {"type": "user", "text": _kurz(ev.get("text"), 2000), "bilder": len(bilder) - dateien}
        if dateien:
            aus["dateien"] = dateien
        return aus
    if art == "chunk":
        return {"type": "chunk", "text": _kurz(ev.get("text"), 2000)}
    if art == "tool":
        return {"type": "tool", "name": _kurz(ev.get("name"), 80), "detail": _kurz(ev.get("detail"), 300)}
    if art in ("start", "done", "stopped"):
        return {"type": art}
    if art == "notice":
        return {"type": "notice", "text": _kurz(ev.get("text"), 500)}
    if art == "error":
        return {"type": "error", "text": _kurz(ev.get("text"), 500)}
    if art == "ask":
        return {"type": "ask", "text": _kurz(ev.get("text"), 600)}
    if art == "image":
        return {"type": "image", "text": _kurz(ev.get("titel") or ev.get("prompt") or ev.get("beschreibung"), 200),
                "anbieter": _kurz(ev.get("anbieter"), 60)}
    if art == "bildschirm" and str(ev.get("bild", "")).startswith("data:image/jpeg;base64,"):
        return {"type": "bildschirm", "bild": ev["bild"]}
    return None


def erlaubter_absender(ip: str) -> bool:
    """Nur Geraete im eigenen Netz (privat/Loopback/link-lokal) - nie das offene Internet."""
    try:
        adresse = ipaddress.ip_address((ip or "").split("%", 1)[0])
    except ValueError:
        return False
    if getattr(adresse, "ipv4_mapped", None):
        adresse = adresse.ipv4_mapped
    return bool(adresse.is_private or adresse.is_loopback or adresse.is_link_local)


def lan_adresse() -> str:
    """Die eigene Adresse im Heimnetz. UDP-'connect' legt nur die Route fest - es wird nichts gesendet."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            ip = s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    return ip if erlaubter_absender(ip) else "127.0.0.1"


def link_lesen(link: str) -> tuple[str, str]:
    """'http://192.168.1.20:8766/?k=...' -> (basis, schluessel). Nur http im eigenen Netz."""
    link = (link or "").strip()
    teile = urlsplit(link)
    if teile.scheme != "http" or not teile.hostname:
        raise KopplungFehler("Das ist kein Kopplungs-Link. Er sieht so aus: http://192.168.\u2026:8766/?k=\u2026")
    if not erlaubter_absender(teile.hostname):
        raise KopplungFehler("Der Link zeigt nicht ins eigene WLAN \u2013 gekoppelt wird nur im Heimnetz.")
    schluessel = (parse_qs(teile.query).get("k") or [""])[0]
    if len(schluessel) < 32:
        raise KopplungFehler("Im Link fehlt der Schl\u00fcssel (\u2026?k=\u2026). Kopiere ihn bitte ganz.")
    port = teile.port or STANDARD_PORT
    return f"http://{teile.hostname}:{port}", schluessel


# ----------------------------------------------------------------------------- Speicher
def laden(root: Path) -> dict:
    pfad = Path(root) / "data" / DATEI
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return daten if isinstance(daten, dict) and daten.get("rolle") in ("gastgeber", "gast") else {}


def speichern(root: Path, daten: dict) -> None:
    pfad = Path(root) / "data" / DATEI
    pfad.parent.mkdir(parents=True, exist_ok=True)
    tmp = pfad.with_suffix(".tmp")
    tmp.write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(pfad)


def loeschen(root: Path) -> None:
    try:
        (Path(root) / "data" / DATEI).unlink()
    except OSError:
        pass


# ----------------------------------------------------------------------------- Bildschirm
def bildschirm_jpeg(kante: int = BILD_KANTE, qualitaet: int = 55) -> bytes:
    """Ein verkleinertes Bild des Hauptbildschirms (nur auf ausdruecklichen Wunsch, siehe LiveTor)."""
    from PIL import ImageGrab  # noqa: PLC0415

    bild = ImageGrab.grab().convert("RGB")
    bild.thumbnail((kante, kante))
    puffer = io.BytesIO()
    bild.save(puffer, "JPEG", quality=qualitaet, optimize=True)
    return puffer.getvalue()


# ----------------------------------------------------------------------------- Gastgeber (PC)
class _Zuschauer:
    def __init__(self, bild: bool):
        self.q: queue.Queue = queue.Queue(maxsize=2000)
        self.bild = bild


class LiveTor:
    """Das Live-Tor des Gastgebers: eigener kleiner Webserver im Heimnetz, nur mit Kopplungs-Schluessel."""

    def __init__(self, schluessel: str, *, name: str = "PC", host: str = "0.0.0.0", port: int = STANDARD_PORT,
                 auf_nachricht: Callable[[str, bool], Any] | None = None,
                 auf_stopp: Callable[[], Any] | None = None,
                 auf_gast_ereignis: Callable[[dict], Any] | None = None,
                 zustand: Callable[[], dict] | None = None,
                 bild_quelle: Callable[[], bytes] | None = bildschirm_jpeg,
                 auf_aenderung: Callable[[], Any] | None = None):
        if len(schluessel or "") < 32:
            raise ValueError("Schluessel zu kurz")
        self.schluessel = schluessel
        self.name = name
        self.auf_nachricht = auf_nachricht
        self.auf_stopp = auf_stopp
        self.auf_gast_ereignis = auf_gast_ereignis
        self.zustand_fn = zustand
        self.bild_quelle = bild_quelle
        self.auf_aenderung = auf_aenderung
        self.zuschauer: list[_Zuschauer] = []
        self.auftraege: queue.Queue = queue.Queue(maxsize=100)
        self.gast_zuletzt = 0.0
        self.gast_name = ""
        self.bildschirm_an = False
        self._lock = threading.Lock()
        self._fehl: dict[str, list[float]] = {}
        self._stopp = threading.Event()
        self.httpd = self._binden(host, port)
        self.port = self.httpd.server_address[1]

    def _binden(self, host: str, port: int) -> ThreadingHTTPServer:
        handler = self._handler_klasse()
        letzter: OSError | None = None
        versuche = [port] if port == 0 else list(range(port, port + PORT_VERSUCHE))
        for p in versuche:
            try:
                httpd = ThreadingHTTPServer((host, p), handler)
                httpd.daemon_threads = True
                return httpd
            except OSError as exc:
                letzter = exc
        raise KopplungFehler(f"Kein freier Port f\u00fcr das Live-Tor ({port}\u2013{port + PORT_VERSUCHE - 1}): {letzter}")

    # -- Lebenszyklus ------------------------------------------------------------------
    def starten(self) -> None:
        threading.Thread(target=self.httpd.serve_forever, name="live-tor", daemon=True).start()
        threading.Thread(target=self._bild_schleife, name="live-tor-bild", daemon=True).start()

    def stoppen(self) -> None:
        self._stopp.set()
        with self._lock:
            for z in self.zuschauer:
                try:
                    z.q.put_nowait(None)
                except queue.Full:
                    pass
        try:
            self.httpd.shutdown()
            self.httpd.server_close()
        except Exception:  # noqa: BLE001
            pass

    # -- Zustand -----------------------------------------------------------------------
    @property
    def gast_verbunden(self) -> bool:
        return self.gast_zuletzt > 0 and time.monotonic() - self.gast_zuletzt < GAST_FRISCH

    @property
    def zuschauer_zahl(self) -> int:
        with self._lock:
            return len(self.zuschauer)

    def bildschirm(self, an: bool) -> None:
        self.bildschirm_an = bool(an) and self.bild_quelle is not None
        self._melden()

    def _melden(self) -> None:
        if self.auf_aenderung:
            try:
                self.auf_aenderung()
            except Exception:  # noqa: BLE001
                logger.debug("Live-Tor: Aenderung melden ging nicht", exc_info=True)

    # -- Verteilen -----------------------------------------------------------------------
    def verteilen(self, ev: dict) -> None:
        """Ein Ereignis der eigenen Nova an alle Zuschauer (gefiltert)."""
        klein = ereignis_fuer_partner(ev)
        if klein is None:
            return
        self._an_zuschauer(klein)

    def _an_zuschauer(self, klein: dict) -> None:
        daten = json.dumps(klein, ensure_ascii=False)
        bild = klein.get("type") == "bildschirm"
        with self._lock:
            ziele = [z for z in self.zuschauer if z.bild or not bild]
        for z in ziele:
            try:
                z.q.put_nowait(daten)
            except queue.Full:
                pass

    def _bild_schleife(self) -> None:
        while not self._stopp.wait(BILD_TAKT):
            if not self.bildschirm_an or self.bild_quelle is None:
                continue
            with self._lock:
                jemand = any(z.bild for z in self.zuschauer)
            if not jemand:
                continue
            try:
                jpeg = self.bild_quelle()
            except Exception as exc:  # noqa: BLE001
                logger.info("Live-Tor: Bildschirmbild ging nicht: %s", exc)
                continue
            self._an_zuschauer({"type": "bildschirm",
                                "bild": "data:image/jpeg;base64," + base64.b64encode(jpeg).decode("ascii")})

    def auftrag_an_gast(self, auftrag: dict) -> None:
        try:
            self.auftraege.put_nowait(auftrag)
        except queue.Full:
            raise KopplungFehler("Das Handy holt gerade keine Auftr\u00e4ge ab \u2013 ist die Handy-Nova offen?") from None

    # -- Schutz ------------------------------------------------------------------------
    def _gesperrt(self, ip: str) -> bool:
        with self._lock:
            zeiten = [z for z in self._fehl.get(ip, []) if time.monotonic() - z < SPERRE_FENSTER]
            self._fehl[ip] = zeiten
            return len(zeiten) >= SPERRE_VERSUCHE

    def _fehlversuch(self, ip: str) -> None:
        with self._lock:
            if len(self._fehl) > 5000:
                self._fehl.clear()
            self._fehl.setdefault(ip, []).append(time.monotonic())

    def _schluessel_ok(self, gegeben: str) -> bool:
        return bool(gegeben) and hmac.compare_digest(gegeben.encode("utf-8"), self.schluessel.encode("utf-8"))

    # -- HTTP ----------------------------------------------------------------------------
    def _handler_klasse(self):
        tor = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "NovaLive/1"
            protocol_version = "HTTP/1.1"

            def log_message(self, fmt, *args):  # noqa: D401 - leise
                return

            # Antworten
            def _senden(self, code: int, daten: bytes, art: str = "application/json; charset=utf-8",
                        kopf: dict | None = None) -> None:
                self.send_response(code)
                self.send_header("Content-Type", art)
                self.send_header("Content-Length", str(len(daten)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("X-Content-Type-Options", "nosniff")
                for k, v in (kopf or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(daten)

            def _json(self, code: int, obj: dict) -> None:
                self._senden(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

            def _pruefen(self) -> bool:
                ip = self.client_address[0]
                if not erlaubter_absender(ip):
                    self._json(403, {"ok": False, "fehler": "Nur im eigenen WLAN."})
                    return False
                if tor._gesperrt(ip):
                    self._json(429, {"ok": False, "fehler": "Zu viele falsche Schl\u00fcssel \u2013 bitte 10 Minuten warten."})
                    return False
                gegeben = self.headers.get("X-Live-Schluessel") or \
                    (parse_qs(urlsplit(self.path).query).get("k") or [""])[0]
                if not tor._schluessel_ok(gegeben):
                    tor._fehlversuch(ip)
                    self._json(403, {"ok": False, "fehler": "Falscher oder alter Kopplungs-Schl\u00fcssel."})
                    return False
                return True

            def _koerper(self) -> dict | None:
                try:
                    laenge = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    laenge = -1
                if laenge < 0 or laenge > MAX_KOERPER:
                    self._json(413, {"ok": False, "fehler": "Zu gro\u00df."})
                    return None
                try:
                    obj = json.loads(self.rfile.read(laenge) or b"{}")
                except ValueError:
                    self._json(400, {"ok": False, "fehler": "Kein JSON."})
                    return None
                if not isinstance(obj, dict):
                    self._json(400, {"ok": False, "fehler": "Kein JSON-Objekt."})
                    return None
                return obj

            # GET
            def do_GET(self):  # noqa: N802
                pfad = urlsplit(self.path).path
                if pfad in ("/kopplung.js", "/kopplung.css"):   # Seite selbst: ohne Schluessel (kein Inhalt)
                    if not erlaubter_absender(self.client_address[0]):
                        return self._json(403, {"ok": False})
                    art = "text/javascript; charset=utf-8" if pfad.endswith(".js") else "text/css; charset=utf-8"
                    return self._senden(200, (_DIR / pfad.lstrip("/")).read_bytes(), art)
                if not self._pruefen():
                    return None
                if pfad == "/":
                    html = (_DIR / "kopplung.html").read_bytes()
                    return self._senden(200, html, "text/html; charset=utf-8", {
                        "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self'; "
                                                   "script-src 'self'; connect-src 'self'; frame-ancestors 'none'"})
                if pfad == "/zustand":
                    return self._json(200, {"ok": True, **tor._zustand()})
                if pfad == "/ereignisse":
                    bild = (parse_qs(urlsplit(self.path).query).get("bild") or ["0"])[0] == "1"
                    return self._strom(bild)
                if pfad == "/gast/auftrag":
                    tor.gast_zuletzt = time.monotonic()
                    try:
                        auftrag = tor.auftraege.get(timeout=AUFTRAG_WARTEN)
                    except queue.Empty:
                        auftrag = None
                    tor.gast_zuletzt = time.monotonic()
                    return self._json(200, {"ok": True, "auftrag": auftrag})
                return self._json(404, {"ok": False})

            def _strom(self, bild: bool) -> None:
                z = _Zuschauer(bild)
                with tor._lock:
                    tor.zuschauer.append(z)
                tor._melden()
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Accel-Buffering", "no")
                    self.end_headers()
                    hallo = json.dumps({"type": "hallo", **tor._zustand()}, ensure_ascii=False)
                    self.wfile.write(f"data: {hallo}\n\n".encode("utf-8"))
                    self.wfile.flush()
                    while not tor._stopp.is_set():
                        try:
                            daten = z.q.get(timeout=15)
                        except queue.Empty:
                            self.wfile.write(b": ping\n\n")
                        else:
                            if daten is None:
                                break
                            self.wfile.write(f"data: {daten}\n\n".encode("utf-8"))
                        self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass
                finally:
                    with tor._lock:
                        if z in tor.zuschauer:
                            tor.zuschauer.remove(z)
                    tor._melden()
                    self.close_connection = True

            # POST
            def do_POST(self):  # noqa: N802
                if not self._pruefen():
                    return None
                obj = self._koerper()
                if obj is None:
                    return None
                pfad = urlsplit(self.path).path
                if pfad == "/senden":
                    text = str(obj.get("text") or "").strip()[:MAX_TEXT]
                    if not text:
                        return self._json(400, {"ok": False, "fehler": "Leere Nachricht."})
                    if tor.auf_nachricht is None:
                        return self._json(503, {"ok": False, "fehler": "Nova ist noch nicht bereit."})
                    try:
                        tor.auf_nachricht(text, bool(obj.get("unterbrechen")))
                    except Exception as exc:  # noqa: BLE001
                        return self._json(500, {"ok": False, "fehler": str(exc)[:300]})
                    return self._json(200, {"ok": True})
                if pfad == "/stopp":
                    if tor.auf_stopp:
                        tor.auf_stopp()
                    return self._json(200, {"ok": True})
                if pfad == "/bildschirm":
                    tor.bildschirm(bool(obj.get("an")))
                    return self._json(200, {"ok": True, "bildschirm": tor.bildschirm_an})
                if pfad == "/gast/ereignisse":
                    tor.gast_zuletzt = time.monotonic()
                    neu_name = _kurz(obj.get("name") or "Handy", 40)
                    if neu_name != tor.gast_name:
                        tor.gast_name = neu_name
                        tor._melden()
                    liste = obj.get("ereignisse") or []
                    if not isinstance(liste, list):
                        return self._json(400, {"ok": False})
                    for ev in liste[:MAX_STAPEL]:
                        klein = ereignis_fuer_partner(ev) if isinstance(ev, dict) else None
                        if klein and klein.get("type") != "bildschirm" and tor.auf_gast_ereignis:
                            tor.auf_gast_ereignis(klein)
                    return self._json(200, {"ok": True})
                return self._json(404, {"ok": False})

        return Handler

    def _zustand(self) -> dict:
        basis = {"name": self.name, "bildschirm": self.bildschirm_an, "bildschirm_moeglich": self.bild_quelle is not None}
        if self.zustand_fn:
            try:
                basis.update(self.zustand_fn() or {})
            except Exception:  # noqa: BLE001
                pass
        return basis


# ----------------------------------------------------------------------------- Gast (Handy)
class GastBruecke:
    """Die Gast-Seite: verbindet die eigene Nova (z.B. auf dem Handy) mit dem Live-Tor des PCs."""

    def __init__(self, link: str, *, name: str = "Handy",
                 auf_partner_ereignis: Callable[[dict], Any] | None = None,
                 auf_auftrag: Callable[[dict], Any] | None = None,
                 auf_aenderung: Callable[[], Any] | None = None,
                 oeffnen: Callable[..., Any] = urllib.request.urlopen):
        self.basis, self.schluessel = link_lesen(link)
        self.link = link.strip()
        self.name = name
        self.auf_partner_ereignis = auf_partner_ereignis
        self.auf_auftrag = auf_auftrag
        self.auf_aenderung = auf_aenderung
        self._oeffnen = oeffnen
        self._raus: queue.Queue = queue.Queue(maxsize=3000)
        self._stopp = threading.Event()
        self.verbunden = False
        self.fehler = ""
        self.partner_name = ""
        self.bildschirm_an = False

    # -- Lebenszyklus ------------------------------------------------------------------
    def starten(self) -> None:
        for ziel, name in ((self._lesen, "live-gast-lesen"), (self._abholen, "live-gast-auftrag"),
                           (self._schicken, "live-gast-schicken")):
            threading.Thread(target=ziel, name=name, daemon=True).start()

    def stoppen(self) -> None:
        self._stopp.set()

    def _status(self, verbunden: bool, fehler: str = "") -> None:
        if verbunden != self.verbunden or fehler != self.fehler:
            self.verbunden, self.fehler = verbunden, fehler
            if self.auf_aenderung:
                try:
                    self.auf_aenderung()
                except Exception:  # noqa: BLE001
                    pass

    # -- Netz --------------------------------------------------------------------------
    def _anfrage(self, pfad: str, obj: dict | None = None, timeout: float = 10.0):
        kopf = {"X-Live-Schluessel": self.schluessel}
        daten = None
        if obj is not None:
            daten = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            kopf["Content-Type"] = "application/json"
        req = urllib.request.Request(self.basis + pfad, data=daten, headers=kopf, method="POST" if obj is not None else "GET")
        return self._oeffnen(req, timeout=timeout)

    def _post(self, pfad: str, obj: dict) -> dict:
        try:
            with self._anfrage(pfad, obj) as antwort:
                return json.loads(antwort.read() or b"{}")
        except urllib.error.HTTPError as exc:
            try:
                fehler = json.loads(exc.read() or b"{}").get("fehler")
            except ValueError:
                fehler = None
            raise KopplungFehler(fehler or f"Der PC lehnt ab ({exc.code}).") from None
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raise KopplungFehler(f"PC nicht erreichbar ({exc}). Gleiches WLAN? Ist Nova am PC offen?") from None

    def senden(self, text: str, unterbrechen: bool = False) -> None:
        self._post("/senden", {"text": str(text)[:MAX_TEXT], "unterbrechen": bool(unterbrechen)})

    def stopp(self) -> None:
        self._post("/stopp", {})

    def bildschirm(self, an: bool) -> None:
        erg = self._post("/bildschirm", {"an": bool(an)})
        self.bildschirm_an = bool(erg.get("bildschirm"))

    # -- Schleifen -----------------------------------------------------------------------
    def _warte(self, versuch: int) -> None:
        self._stopp.wait(min(30.0, 1.5 * (2 ** min(versuch, 5))))

    def _lesen(self) -> None:
        versuch = 0
        while not self._stopp.is_set():
            try:
                with self._anfrage("/ereignisse?bild=1", timeout=40) as strom:
                    versuch = 0
                    for roh in strom:
                        if self._stopp.is_set():
                            return
                        zeile = roh.decode("utf-8", "replace").rstrip("\r\n")
                        if not zeile.startswith("data: "):
                            continue
                        try:
                            ev = json.loads(zeile[6:])
                        except ValueError:
                            continue
                        if ev.get("type") == "hallo":
                            self.partner_name = _kurz(ev.get("name") or "PC", 40)
                            self.bildschirm_an = bool(ev.get("bildschirm"))
                            self._status(True)
                            continue
                        klein = ereignis_fuer_partner(ev)
                        if klein and self.auf_partner_ereignis:
                            self.auf_partner_ereignis(klein)
                self._status(False, "Verbindung zum PC getrennt \u2013 verbinde neu \u2026")
            except urllib.error.HTTPError as exc:
                self._status(False, "Der PC kennt diesen Schl\u00fcssel nicht mehr \u2013 bitte neu koppeln." if exc.code == 403
                             else f"Der PC antwortet mit Fehler {exc.code}.")
            except (urllib.error.URLError, OSError, ValueError) as exc:
                self._status(False, f"PC nicht erreichbar ({_kurz(exc, 120)}) \u2013 gleiches WLAN? Nova am PC offen?")
            versuch += 1
            self._warte(versuch)

    def _abholen(self) -> None:
        versuch = 0
        while not self._stopp.is_set():
            try:
                with self._anfrage("/gast/auftrag", timeout=AUFTRAG_WARTEN + 10) as antwort:
                    auftrag = json.loads(antwort.read() or b"{}").get("auftrag")
                versuch = 0
                if isinstance(auftrag, dict) and self.auf_auftrag:
                    self.auf_auftrag(auftrag)
            except (urllib.error.URLError, OSError, ValueError):
                versuch += 1
                self._warte(versuch)

    def verteilen(self, ev: dict) -> None:
        """Ein Ereignis der eigenen Nova fuer den PC vormerken (gefiltert, ohne Bildschirm)."""
        klein = ereignis_fuer_partner(ev)
        if klein is None or klein.get("type") == "bildschirm":
            return
        try:
            self._raus.put_nowait(klein)
        except queue.Full:
            pass

    def _schicken(self) -> None:
        zuletzt = 0.0
        while not self._stopp.is_set():
            stapel: list[dict] = []
            try:
                stapel.append(self._raus.get(timeout=10))
            except queue.Empty:
                pass
            self._stopp.wait(0.3)                       # kurz sammeln: Antwort-Stueckchen buendeln
            while len(stapel) < MAX_STAPEL:
                try:
                    stapel.append(self._raus.get_nowait())
                except queue.Empty:
                    break
            if not stapel and time.monotonic() - zuletzt < 20:
                continue
            try:                                         # auch leer alle 20 s: "ich bin noch da"
                self._post("/gast/ereignisse", {"name": self.name, "ereignisse": _buendeln(stapel)})
                zuletzt = time.monotonic()
            except KopplungFehler:
                self._stopp.wait(3)


def _buendeln(stapel: list[dict]) -> list[dict]:
    """Aufeinanderfolgende Antwort-Stueckchen zu einem zusammenfassen (weniger, groessere Pakete)."""
    raus: list[dict] = []
    for ev in stapel:
        if ev.get("type") == "chunk" and raus and raus[-1].get("type") == "chunk" and len(raus[-1]["text"]) < 1800:
            raus[-1] = {"type": "chunk", "text": raus[-1]["text"] + ev.get("text", "")}
        else:
            raus.append(dict(ev))
    return raus


def gastgeber_link(port: int, schluessel: str, ip: str | None = None) -> str:
    return f"http://{ip or lan_adresse()}:{port}/?{urlencode({'k': schluessel})}"
