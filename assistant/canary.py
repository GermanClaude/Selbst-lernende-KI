"""Koeder-Modus (Canarytoken): eine Koeder-Datei auf dem Desktop, die beim OEFFNEN Alarm schlaegt.

Idee (klassischer Canarytoken, aber komplett lokal/selbst gehostet): Nova legt eine harmlos
aussehende, verlockend benannte Datei auf den Desktop (z.B. "Passwoerter-privat.html"). Oeffnet
jemand sie, laedt die Seite im Browser still einen winzigen unsichtbaren Punkt (1x1-Pixel) von
Novas eigenem kleinen Horchdienst. Nova protokolliert dann Datum, Uhrzeit, die IP des oeffnenden
Geraets und die Browser-Kennung - und schickt, falls eingerichtet, eine Alarm-Mail an den Nutzer.

Grenzen (ehrlich): Zuverlaessig faellt der Alarm nur bei Formaten, die beim Oeffnen etwas aus dem
Netz nachladen - darum eine .html-Datei (oeffnet im Browser). Auf DEMSELBEN PC geoeffnet ist die
IP die lokale (127.0.0.1); der Alarm selbst (WANN geoeffnet) ist trotzdem das Wichtige. Auf einem
anderen Geraet im selben Netz meldet der Treffer dessen echte IP, sofern der Horchdienst erreichbar
ist. Der Koeder tut dem Oeffnenden nichts - er meldet nur.
"""
from __future__ import annotations

import base64
import json
import logging
import secrets
import socket
import threading
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

STANDARD_PORT = 8787
STANDARD_NAME = "Passwoerter-privat.html"
_MAX_TREFFER = 50

# 1x1 transparentes GIF (Base64 -> keine heiklen Byte-Escapes im Quelltext).
_GIF = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7")

_lock = threading.Lock()
_server = None          # laufender Horchdienst (ThreadingHTTPServer) oder None

_HTML = '''<!DOCTYPE html><html lang="de"><head><meta charset="utf-8">
<title>__NAME__</title>
<style>body{font-family:Segoe UI,Arial,sans-serif;background:#f4f4f4;color:#222;margin:0;padding:48px}
.k{max-width:620px;margin:40px auto;background:#fff;padding:32px;border-radius:8px;box-shadow:0 1px 6px rgba(0,0,0,.12)}
h1{font-size:19px}p{color:#555}</style></head>
<body><div class="k"><h1>Vertrauliches Dokument</h1>
<p>Dieses Dokument wird geladen ... Falls nichts erscheint, bitte erneut oeffnen.</p>
<img src="__URL__" width="1" height="1" alt="" style="position:absolute;left:-9999px"></div></body></html>'''


def _pfad(root) -> Path:
    return Path(root) / "data" / "canary.json"


def laden(root) -> dict:
    try:
        daten = json.loads(_pfad(root).read_text(encoding="utf-8"))
        return daten if isinstance(daten, dict) else {}
    except (OSError, ValueError):
        return {}


def speichern(root, daten: dict) -> None:
    p = _pfad(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(daten, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def _lokale_ip() -> str:
    """Best effort die eigene LAN-IP (ohne echten Datenverkehr). Fallback 127.0.0.1."""
    s = None
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))   # UDP verbindet nicht wirklich - verraet nur das Interface
        return s.getsockname()[0] or "127.0.0.1"
    except OSError:
        return "127.0.0.1"
    finally:
        if s is not None:
            try:
                s.close()
            except OSError:
                pass


def pixel_url(daten: dict) -> str:
    host = daten.get("host") or "127.0.0.1"
    port = int(daten.get("port") or STANDARD_PORT)
    return f"http://{host}:{port}/{daten.get('token') or ''}.png"


def baue_html(daten: dict) -> str:
    """Harmlos aussehende Seite mit unsichtbarem 1x1-Punkt, der Novas Horchdienst anpingt."""
    return _HTML.replace("__NAME__", daten.get("name") or STANDARD_NAME).replace("__URL__", pixel_url(daten))


def _alarm_text(daten: dict, ereignis: dict):
    name = daten.get("name") or STANDARD_NAME
    betreff = f"Koeder-Alarm: '{name}' wurde geoeffnet"
    text = (
        "Achtung: Deine Koeder-Datei wurde geoeffnet.\n\n"
        f"Datei: {name}\n"
        f"Datum: {ereignis['datum']}\n"
        f"Uhrzeit: {ereignis['uhrzeit']}\n"
        f"IP des oeffnenden Geraets: {ereignis['ip']}\n"
        f"Browser-Kennung: {ereignis['ua'] or 'unbekannt'}\n\n"
        "Hinweis: Wurde die Datei auf deinem eigenen PC geoeffnet, ist die IP 127.0.0.1 (lokal). "
        "Hast du gerade selbst NICHT draufgeklickt, hat sich jemand an deinen Dateien zu schaffen gemacht.\n"
        "- Nova (Koeder-Modus)"
    )
    return betreff, text


def _sende_alarm(root, daten: dict, ereignis: dict, senden=None):
    """Alarm-Mail verschicken. 'senden' (an, betreff, text)->dict ist in Tests ersetzbar."""
    email = (daten.get("email") or "").strip()
    konto_id = (daten.get("konto_id") or "").strip()
    if not email:
        return False, "keine Alarm-Mail eingerichtet"
    betreff, text = _alarm_text(daten, ereignis)
    try:
        if senden is not None:
            r = senden(email, betreff, text)
        else:
            from . import mailclient
            if not konto_id:
                return False, "kein Mail-Konto gewaehlt"
            konto = mailclient.konto_finden(root, konto_id)
            if not konto:
                return False, "Mail-Konto nicht gefunden"
            r = mailclient.senden(konto, email, betreff, text)
    except Exception as exc:  # noqa: BLE001 - Alarm darf den Horchdienst nie zum Absturz bringen
        logger.info("Koeder-Alarm-Mail fehlgeschlagen: %s", exc)
        return False, str(exc)
    ok = bool(isinstance(r, dict) and r.get("ok"))
    return ok, ("" if ok else (r.get("error") if isinstance(r, dict) else "unbekannt"))


def verarbeite_treffer(root, ip: str = "", user_agent: str = "", jetzt: datetime | None = None,
                       senden=None) -> dict:
    """Ein Oeffnen der Koeder-Datei verbuchen (Protokoll + Alarm-Mail). Rein und testbar."""
    daten = laden(root)
    if not daten.get("aktiv"):
        return {"ok": False, "ignoriert": True, "grund": "kein aktiver Koeder"}
    jetzt = jetzt or datetime.now()
    ereignis = {
        "zeit": jetzt.strftime("%Y-%m-%d %H:%M:%S"),
        "datum": jetzt.strftime("%Y-%m-%d"),
        "uhrzeit": jetzt.strftime("%H:%M:%S"),
        "ip": (ip or "").strip() or "unbekannt",
        "ua": (user_agent or "").strip()[:300],
    }
    treffer = list(daten.get("treffer") or [])
    treffer.append(ereignis)
    daten["treffer"] = treffer[-_MAX_TREFFER:]
    daten["letzter_treffer"] = ereignis
    speichern(root, daten)
    gemeldet, fehler = _sende_alarm(root, daten, ereignis, senden=senden)
    return {"ok": True, "ereignis": ereignis, "gemeldet": gemeldet, "fehler": fehler}


def aktiv() -> bool:
    """Laeuft gerade ein Horchdienst?"""
    with _lock:
        return _server is not None


def starten(root) -> bool:
    """Horchdienst starten (einmalig). True, wenn er laeuft. Nur bei aktivem Koeder."""
    global _server
    daten = laden(root)
    if not daten.get("aktiv"):
        return False
    with _lock:
        if _server is not None:
            return True
    port = int(daten.get("port") or STANDARD_PORT)
    wurzel = Path(root)
    try:
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class _H(BaseHTTPRequestHandler):
            def log_message(self, *a):   # keine Konsolen-Logs
                pass

            def do_GET(self):
                ip = self.client_address[0] if self.client_address else ""
                ua = self.headers.get("User-Agent", "")
                token = (laden(wurzel) or {}).get("token") or ""
                if token and token in self.path:
                    try:
                        verarbeite_treffer(wurzel, ip=ip, user_agent=ua)
                    except Exception:  # noqa: BLE001
                        logger.debug("Koeder: Treffer nicht verarbeitet", exc_info=True)
                    self._antwort("image/gif", _GIF)
                else:
                    self._antwort("text/html; charset=utf-8", baue_html(laden(wurzel)).encode("utf-8"))

            def _antwort(self, typ: str, body: bytes):
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", typ)
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(body)
                except OSError:
                    pass

        srv = ThreadingHTTPServer(("0.0.0.0", port), _H)
    except OSError as exc:
        logger.info("Koeder-Horchdienst konnte nicht starten (Port %s): %s", port, exc)
        return False
    threading.Thread(target=srv.serve_forever, name="koeder-listener", daemon=True).start()
    with _lock:
        _server = srv
    return True


def stoppen() -> None:
    """Horchdienst schliessen (falls einer laeuft)."""
    global _server
    with _lock:
        s, _server = _server, None
    if s is not None:
        try:
            s.shutdown()
            s.server_close()
        except Exception:  # noqa: BLE001
            pass


def starten_wenn_aktiv(root) -> bool:
    """Beim App-Start aufrufen: war der Koeder aktiv, laeuft der Horchdienst wieder."""
    try:
        if laden(root).get("aktiv"):
            return starten(root)
    except Exception:  # noqa: BLE001
        logger.debug("Koeder-Autostart uebersprungen", exc_info=True)
    return False


def aktivieren(root, *, email="", konto_id="", name=None, port=STANDARD_PORT, host=None,
               ziel_ordner=None, mit_listener=True) -> dict:
    """Koeder anlegen: Datei auf den Desktop, Zustand speichern, Horchdienst starten."""
    name = (name or STANDARD_NAME).strip() or STANDARD_NAME
    if not name.lower().endswith(".html"):
        name += ".html"
    if ziel_ordner is None:
        from .deinstallieren import desktop
        ziel_ordner = desktop()
    daten = {
        "aktiv": True,
        "token": secrets.token_hex(8),
        "name": name,
        "email": (email or "").strip(),
        "konto_id": (konto_id or "").strip(),
        "host": host or _lokale_ip(),
        "port": int(port or STANDARD_PORT),
        "erstellt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "treffer": [],
    }
    ziel = Path(ziel_ordner) / name
    try:
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text(baue_html(daten), encoding="utf-8")
        daten["datei"] = str(ziel)
    except OSError as exc:
        return {"ok": False, "error": f"Konnte die Koeder-Datei nicht anlegen: {exc}"}
    speichern(root, daten)
    gestartet = starten(root) if mit_listener else False
    return {"ok": True, "datei": daten["datei"], "name": name, "url": pixel_url(daten),
            "listener": gestartet, "email": daten["email"], "konto_id": daten["konto_id"],
            "host": daten["host"], "port": daten["port"]}


def deaktivieren(root, *, datei_loeschen=True) -> dict:
    """Koeder abschalten: Horchdienst stoppen, Datei entfernen, Zustand merken."""
    stoppen()
    daten = laden(root)
    datei = daten.get("datei")
    weg = False
    if datei_loeschen and datei:
        try:
            Path(datei).unlink()
            weg = True
        except OSError:
            weg = False
    daten["aktiv"] = False
    speichern(root, daten)
    return {"ok": True, "datei_geloescht": weg, "datei": datei}


def status(root) -> dict:
    """Kurzer Zustand fuer Anzeige/Werkzeug (ohne Geheimnisse)."""
    daten = laden(root)
    return {
        "aktiv": bool(daten.get("aktiv")),
        "name": daten.get("name"),
        "datei": daten.get("datei"),
        "email": daten.get("email") or "",
        "konto_id": daten.get("konto_id") or "",
        "url": pixel_url(daten) if daten.get("token") else "",
        "treffer": len(daten.get("treffer") or []),
        "letzter_treffer": daten.get("letzter_treffer"),
        "listener_laeuft": aktiv(),
    }
