"""Lokaler Webserver fuer das App-Fenster.

Nur auf 127.0.0.1 erreichbar und nur mit dem geheimen Schluessel (Token), der in
der Adresse des Fensters steckt. Zusaetzlich wird der Host-Header geprueft, damit
fremde Webseiten im Browser nicht ueber Umwege (DNS-Rebinding) Befehle schicken
koennen. Der Server spricht nur mit der eigenen Oberflaeche:
  GET  /, /static/*      Oberflaeche
  GET  /api/events       Ereignisstrom (Server-Sent Events)
  GET  /api/state, /api/history, /api/profile, /api/memory, /api/skills, /api/tutorial, /api/appearance, /api/design, /api/design/bilder, /api/fensterglas, /custom.css,
       /api/setup, /api/feedback, /api/bewertungen, /api/ollama
  GET  /api/bild/<h|e|s>/<name>?t=   Bild anzeigen: h = hochgeladen (data/bilder/hochgeladen),
                                   e = erstellt (<Arbeitsordner>/bilder), s = Spielbericht
                                   (<Arbeitsordner>/spiele/<Datum>) - nur PNG/JPEG/GIF/WebP
  POST /api/send (Text + Bilder, Warteschlange, interrupt), /api/queue, /api/gespraeche, /api/verlauf (Nachrichten loeschen), /api/afk, /api/stop,
       /api/answer, /api/voice, /api/toggle, /api/profile, /api/memory, /api/skills, /api/fehler, /api/jarvis, /api/tutorial,
       /api/setup, /api/modell, /api/stimme, /api/update, /api/feedback, /api/feedback/spaeter,
       /api/feedback/gezeigt, /api/bilder/einstellen,
       /api/ollama/laden, /api/ollama/abbrechen, /api/ollama/adresse, /api/ollama/starten,
       /api/sehen (Live-Sehen an/aus/pause/Quelle/Kamera-Meldung), /api/spiel (Spielmodus)
  POST /api/kamera/firewall  Windows-Firewall fuer die Handy-Kamera freigeben (fester Befehl, UAC)
  POST /api/kamera/bild  ein Webcam-Bild (rohe JPEG/PNG/WebP-Bytes, hoechstens 2 MB) - nur im Speicher
  App-Anruf (Vertrag mit der Handy-App: docs/APP-ANRUF.md):
  GET  /api/app-anruf?warte=        klingelt es? (Long-Poll, hoechstens 25 s)
  GET  /api/app-anruf/antwort?aid=&z=&ab=&warte=   Novas Antwort Satz fuer Satz (Long-Poll, hoechstens 20 s)
  POST /api/app-anruf {aktion: annehmen|ablehnen|sagen|auflegen|testen}
  GET  /api/geraet/auftrag          enthaelt zusaetzlich "anruf", solange es klingelt
Anfragen duerfen hoechstens 1 MB gross sein - /api/send und /api/feedback (mit Bildern) 40 MB.
"""
from __future__ import annotations

import hmac
import ipaddress
import json
import mimetypes
import os
import queue
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class _LeiserServer(ThreadingHTTPServer):
    """Wie ThreadingHTTPServer - nur ohne Fehlerbericht, wenn der Gegenueber einfach die Verbindung trennt (Handy
    wechselt das Netz waehrend einer Long-Poll-Abfrage, Browser schliesst den Reiter). Das ist normal und fuellte sonst
    das Protokoll (z.B. in der Cloud) mit langen Tracebacks. Echte Fehler werden weiter gemeldet."""

    def handle_error(self, request, client_address):  # noqa: D401
        import sys as _sys

        if isinstance(_sys.exc_info()[1], (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

from ..logging_setup import get_logger

logger = get_logger()

STATIC_DIR = Path(__file__).resolve().parent / "static"
_MAX_BODY = 1_000_000
_MAX_BODY_BILDER = 40 * 1024 * 1024           # /api/send und /api/feedback (Bilder als data:-URL)
_GROSSE_ANFRAGEN = ("/api/send", "/api/feedback", "/api/blank", "/api/labor",
                    "/api/appearance/hintergrund", "/api/avatar/bild")  # Bilder/Dateien als data:-URL
# Schutz gegen langsame Verbindungen (Slowloris): jede einzelne Lese-/Schreib-Operation am Socket darf
# hoechstens so lange haengen. Eine Verbindung, die nur tropfenweise Bytes schickt (oder nach einer Antwort
# untaetig offen bleibt), wird danach geschlossen - der Browser baut einfach eine neue auf. Der Ereignisstrom
# (/api/events) schreibt alle 15 s ein Lebenszeichen und das Handy-Abholen wartet hoechstens 25 s - beide
# bleiben weit darunter.
_SOCKET_TIMEOUT = 60
# /api/toggle: diese Regler haben mehrere Stufen und bekommen ihren Text-Wert (alle anderen ein Ja/Nein).
TEXT_SCHALTER = frozenset({"rechte_modus", "schutzschild"})
_MAX_VERWERFEN = 64 * 1024 * 1024             # zu grosse Anfrage bis hierhin noch lesen (sauberes 413)
_MAX_BILD_DATEI = 30 * 1024 * 1024            # groesser liefert /api/bild nichts aus
_BILD_ARTEN = ("h", "e", "s")                 # hochgeladen | erstellt | Spielbericht
_MAX_KAMERA_BILD = 2 * 1024 * 1024            # /api/kamera/bild: ein Webcam-Bild
_KAMERA_TYPEN = ("image/jpeg", "image/png", "image/webp")
_ZU_GROSS = ("Die Nachricht ist zu gro\u00df (h\u00f6chstens 40 MB). Bitte weniger oder kleinere "
             "Bilder anh\u00e4ngen.")

# Freundliche Seite statt rohem {"ok":false,...}, wenn ein BROWSER eine veraltete Adresse oeffnet
# (z.B. ein altes Ersatz-Fenster nach einem Neustart) - sonst steht da nur "nicht erlaubt".
_VERALTET_HTML = (
    "<!doctype html><html lang=de><head><meta charset=utf-8>"
    "<meta name=viewport content='width=device-width,initial-scale=1'><title>Nova</title>"
    "<style>body{font-family:system-ui,-apple-system,'Segoe UI',sans-serif;background:#111318;color:#e6e8ee;"
    "display:grid;place-items:center;min-height:100vh;margin:0;text-align:center;padding:24px}"
    ".box{max-width:430px}h1{font-size:20px;margin:0 0 10px}p{color:#9aa0ac;line-height:1.55}</style></head>"
    "<body><div class=box><h1>Diese Adresse ist veraltet</h1>"
    "<p>Dieses Fenster geh\u00f6rt zu einer fr\u00fcheren Sitzung von Nova. Bitte schlie\u00dfe es und starte "
    "Nova neu \u2013 dann \u00f6ffnet sich das aktuelle Fenster von selbst.</p></div></body></html>"
).encode("utf-8")


def _zahl_abfrage(query: dict, name: str) -> int:
    try:
        return max(0, int((query.get(name) or ["0"])[0] or 0))
    except (ValueError, TypeError):
        return 0


def _abfrage(query: dict, name: str) -> str:
    """Ein Wert aus der Adresse (?name=...) - leer, wenn er fehlt."""
    return str((query.get(name) or [""])[0] or "")[:100]


def _auf_handy() -> bool:
    """Laeuft diese Nova auf einem Handy (Termux/Android)?"""
    import sys
    return sys.platform == "android" or bool(os.environ.get("ANDROID_ROOT")) or "com.termux" in os.environ.get("PREFIX", "")


class EventHub:
    """Verteilt Ereignisse an alle offenen Fenster (jedes hat eine eigene Warteschlange)."""

    def __init__(self):
        self._clients: list[queue.Queue] = []
        self._lock = threading.Lock()
        self.last_seen = time.monotonic()
        self.ever_connected = False
        self.mithoerer: list = []      # weitere Empfaenger (z.B. Live-Kopplung) - zaehlen nicht als Fenster

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=5000)
        with self._lock:
            self._clients.append(q)
            self.ever_connected = True
            self.last_seen = time.monotonic()
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self._lock:
            if q in self._clients:
                self._clients.remove(q)
            self.last_seen = time.monotonic()

    @property
    def connected(self) -> int:
        with self._lock:
            return len(self._clients)

    def broadcast(self, event: dict) -> None:
        for hoerer in list(self.mithoerer):
            try:
                hoerer(event)
            except Exception:  # noqa: BLE001 - ein Mithoerer darf die KI nie aufhalten
                logger.debug("Mithoerer-Fehler", exc_info=True)
        data = json.dumps(event, ensure_ascii=False)
        with self._lock:
            clients = list(self._clients)
        for q in clients:
            try:
                q.put_nowait(data)
            except queue.Full:  # Fenster haengt - nicht die KI aufhalten
                pass


class AppServer:
    def __init__(self, controller_factory, host: str = "127.0.0.1", port: int = 0, token: str | None = None,
                 hosts: str | set | None = None):
        # token: fester Schluessel (Handy-Version: die APK merkt sich die Adresse) - sonst bei jedem Start neu
        # hosts: zusaetzlich erlaubte Host-Namen (Cloud: deine Adresse) oder "*" = jeder (dann schuetzt der
        #        Schluessel allein - nur fuer die Cloud hinter https, siehe handy_server.run_server).
        self.token = token if token and len(token) >= 24 else secrets.token_urlsafe(24)
        self.hosts = hosts if hosts == "*" else {h.strip().lower() for h in (hosts or ()) if h.strip()}
        self.telegram = None             # Cloud: (geheimer Pfad, Geheimnis, WebhookRelay) - siehe handy_server
        self._fehlversuche: dict[str, list[float]] = {}   # Absender -> Zeiten falscher Schluessel
        self._fehl_lock = threading.Lock()
        self.hub = EventHub()
        self.controller = None       # = die Haupt-Spur (Rueckwaertskompatibilitaet)
        self._briefkasten = None     # Nova-Briefkasten (assistant/briefkasten.py) - nur Cloud/eigener Server
        self.lanes: dict = {}        # spur-id -> Controller (parallele Chat-Spuren)
        self._factory = controller_factory
        self.httpd = _LeiserServer((host, port), self._handler_class())
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        self.stopping = threading.Event()

    SPERRE_VERSUCHE = 10      # so viele falsche Schluessel ...
    SPERRE_FENSTER = 600.0    # ... in 10 Minuten -> 10 Minuten gesperrt (Raten zwecklos)
    # hoechstens so viele parallele Chats (Haupt + 5: KI-Rat, Proben, eigene Reiter ...). Neben-Novas ("neben-...",
    # assistant/neben_novas.py) zaehlen extra - ihre Grenze (10) haelt das Team selbst.
    MAX_SPUREN = 6

    # -- Wer darf X-Forwarded-For setzen? -----------------------------------------
    # Standard: nur Loopback (lokaler Proxy auf demselben Rechner). In der Cloud (Render & Co.) kommt die
    # Anfrage von einer anderen IP - dort traegt man die Proxy-Adressen in NOVA_TRUSTED_PROXIES ein
    # (Komma-getrennt, z.B. "10.0.0.0/8,172.16.0.0/12"). "*" = jedem glauben (nur hinter einem Proxy,
    # den man selbst kontrolliert - sonst laesst sich die Sperre umgehen).
    def _proxy_vertrauenswuerdig(self, ip: str) -> bool:
        if not hasattr(self, "_proxy_netze"):
            self._proxy_netze = self._proxy_netze_lesen()
        if self._proxy_netze == "*":
            return True
        try:
            adresse = ipaddress.ip_address(ip)
        except ValueError:
            return False
        return any(adresse in netz for netz in self._proxy_netze)

    @staticmethod
    def _proxy_netze_lesen():
        roh = (os.environ.get("NOVA_TRUSTED_PROXIES") or "").strip()
        if roh == "*":
            return "*"
        netze = [ipaddress.ip_network("127.0.0.0/8"), ipaddress.ip_network("::1/128")]
        for stueck in roh.replace(";", ",").split(","):
            stueck = stueck.strip()
            if not stueck:
                continue
            try:
                netze.append(ipaddress.ip_network(stueck, strict=False))
            except ValueError:
                logger.warning("NOVA_TRUSTED_PROXIES: %r ist keine IP/kein Netz - ignoriert", stueck)
        return netze

    def _absender_aus_kopf(self, kopf: str, tcp: str) -> str:
        """Wer ist der Absender? X-Forwarded-For zaehlt nur, wenn die Anfrage von einem vertrauenswuerdigen
        Proxy kommt (Loopback oder NOVA_TRUSTED_PROXIES) - sonst ist der Kopf frei erfunden und es gilt die
        echte TCP-Adresse. In der Kette wird von HINTEN gelesen: alles, was ein Proxy angehaengt hat, ist
        glaubwuerdig; der erste Eintrag, der kein vertrauenswuerdiger Proxy ist, ist der Absender."""
        # Reihenfolge wichtig: erst pruefen, ob ueberhaupt ein Kopf da ist. Ohne Kopf ist die TCP-Adresse
        # der Absender - auch dann, wenn sie (Test/Proxy) selbst vertrauenswuerdig waere.
        teile = [t.strip() for t in (kopf or "").split(",") if t.strip()]
        if not teile:
            return tcp
        if not self._proxy_vertrauenswuerdig(tcp):
            return tcp
        # Von hinten: der erste Eintrag, der KEIN vertrauenswuerdiger Proxy ist, ist der Absender.
        for kandidat in reversed(teile):
            if not self._proxy_vertrauenswuerdig(kandidat):
                return kandidat
        # Alle Eintraege sind vertrauenswuerdige Proxies -> der Absender ist der erste davor.
        return teile[0]

    def _nur_loopback_vertraut(self) -> bool:
        """True, wenn KEIN echter (nicht-Loopback) Proxy konfiguriert ist. Dann ist X-Forwarded-For frei
        faelschbar (jeder lokale Client schickt ihn selbst) und darf die Fehlversuch-Sperre NICHT steuern."""
        if not hasattr(self, "_proxy_netze"):
            self._proxy_netze = self._proxy_netze_lesen()
        if self._proxy_netze == "*":
            return False
        loopback = {ipaddress.ip_network("127.0.0.0/8"), ipaddress.ip_network("::1/128")}
        return all(netz in loopback for netz in self._proxy_netze)

    def _absender_fuer_sperre(self, kopf: str, tcp: str) -> str:
        """Absender fuer die Fehlversuch-Sperre. Wie _absender_aus_kopf - ABER solange nur Loopback vertraut
        wird (kein echter Proxy in NOVA_TRUSTED_PROXIES), zaehlt die ECHTE TCP-Adresse. Sonst koennte ein
        lokaler Client die Sperre per X-Forwarded-For umgehen (jede Anfrage neue Adresse) oder eine fremde IP
        einsperren. Steht ein echter Proxy, wird die Kette wie gewohnt gelesen (dann ist der Kopf belastbar)."""
        if self._nur_loopback_vertraut():
            return tcp
        return self._absender_aus_kopf(kopf, tcp)

    def gesperrt(self, absender: str) -> bool:
        with self._fehl_lock:
            zeiten = [z for z in self._fehlversuche.get(absender, []) if time.monotonic() - z < self.SPERRE_FENSTER]
            self._fehlversuche[absender] = zeiten
            return len(zeiten) >= self.SPERRE_VERSUCHE

    def fehlversuch(self, absender: str) -> None:
        with self._fehl_lock:
            if len(self._fehlversuche) > 10000:   # Speicher begrenzen
                self._fehlversuche.clear()
            self._fehlversuche.setdefault(absender, []).append(time.monotonic())

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/?t={self.token}"

    def start(self) -> None:
        self.controller = self._factory(self.hub.broadcast)   # Haupt-Spur: Events ungetaggt (wie bisher)
        try:
            self.controller.spur = "haupt"
            self.controller.spur_name = "Haupt"
        except Exception:  # noqa: BLE001 - z.B. ein Test-Dummy ohne diese Felder
            pass
        self.lanes = {"haupt": self.controller}
        from ..neben_novas import Team

        self.team = Team(self)   # Neben-Novas (parallele Spuren) - nur die Haupt-Nova darf sie steuern
        try:
            self.controller.tool_ctx.extra["neben_novas"] = self.team
            self.controller.tool_ctx.extra["team_fenster"] = self.controller.team_fenster_oeffnen
        except Exception:  # noqa: BLE001 - Test-Dummy ohne tool_ctx
            pass
        self.gehirne_call = self._call_zentrale()
        self.uebersetzer = self._uebersetzer_zentrale()
        from ..preisfinder import fuer_server as _preisfinder

        self.preisfinder = _preisfinder(self)   # Preisfinder (Wunschliste 17): Spur "preisfinder", Fenster /preisfinder
        from ..dechiffrier_labor import fuer_server as _labor

        self.labor = _labor(self)               # Dechiffrier-Labor (nur Owner), Fenster /labor
        threading.Thread(target=self.httpd.serve_forever, name="app-server", daemon=True).start()
        self._kopplung_vorbereiten()
        self._schutz_vorbereiten()

    # -- Live-Kopplung (Handy <-> PC im Heimnetz) -------------------------------------
    def _kopplung_vorbereiten(self) -> None:
        """Dienst anlegen und eine gespeicherte Kopplung wieder starten (ohne Kopplung passiert nichts)."""
        self.kopplung = None
        try:
            from .kopplung_dienst import KopplungDienst
            root = getattr(getattr(self.controller, "config", None), "project_root", None)
            if root is None:
                return
            self.kopplung = KopplungDienst(root, self.hub.broadcast, lambda: self.controller,
                                           name="Handy" if _auf_handy() else "PC")
            self.hub.mithoerer.append(self.kopplung.mithoeren)
            threading.Thread(target=self.kopplung.autostart, name="kopplung-start", daemon=True).start()
        except Exception:  # noqa: BLE001
            logger.warning("Live-Kopplung nicht verfuegbar", exc_info=True)

    def _schutz_vorbereiten(self) -> None:
        """Schutzwaechter starten (Last, Schadensgefahr, Schadsoftware) - erste Messung erst nach 20 s."""
        self.schutz = None
        try:
            from pathlib import Path as _P

            from .. import ki_apps, schutzwaechter, virenscan
            ctl = self.controller
            root = getattr(getattr(ctl, "config", None), "project_root", None)
            if root is None:
                return
            eigene = (str(root), str(_P(__file__).resolve().parents[2]))          # Nova selbst nie anfassen
            self.schutz = schutzwaechter.Schutzwaechter(
                root, lambda: ctl.config.schutz, self.hub.broadcast,
                behandeln_fn=lambda b: virenscan.behandeln(root, b, endgueltig=False, eigene=eigene),
                hashliste_fn=lambda: virenscan.hashliste_laden(root),
                last_abwerfen_fn=ki_apps.alle_beenden, eigene=eigene)
            self.schutz.starten()
        except Exception:  # noqa: BLE001
            logger.warning("Schutzwaechter nicht verfuegbar", exc_info=True)

    def briefkasten_holen(self):
        """Der Nova-Briefkasten dieser Nova - None, wenn sie keinen anbietet (am PC nie)."""
        from .. import briefkasten as B

        if not B.aktiv():
            return None
        with self._fehl_lock:
            if self._briefkasten is None:
                root = getattr(getattr(self.controller, "config", None), "project_root", None)
                self._briefkasten = B.Briefkasten(root)
            return self._briefkasten

    def stop(self) -> None:
        self.stopping.set()
        if self._briefkasten is not None:
            try:
                self._briefkasten.speichern()
            except Exception:  # noqa: BLE001
                pass
        if getattr(self, "schutz", None) is not None:
            try:
                self.schutz.stoppen()
            except Exception:  # noqa: BLE001
                pass
        if getattr(self, "uebersetzer", None) is not None:
            try:
                self.uebersetzer.stoppen()
            except Exception:  # noqa: BLE001
                pass
        self.hub.broadcast({"type": "bye"})
        if getattr(self, "kopplung", None) is not None:
            try:
                self.kopplung.beenden()
            except Exception:  # noqa: BLE001
                pass
        for spur in [s for s in getattr(self, "lanes", {}) if s != "haupt"]:
            try:
                self.lane_schliessen(spur)
            except Exception:  # noqa: BLE001
                pass
        try:
            self.httpd.shutdown()
            self.httpd.server_close()
        except Exception:  # noqa: BLE001
            pass

    # -- Parallele Chat-Spuren ----------------------------------------------------
    # Jede Spur ist ein eigener Controller (eigener Provider, busy, Warteschlange, Arbeits-Thread,
    # Gespraechsfaden) -> echte Parallelitaet. Die Haupt-Spur bleibt server.controller; globale
    # Hintergrund-Dienste laufen nur dort (startup vs. startup_nebenspur).
    def lane(self, spur):
        """Controller einer Spur; leer/unbekannt -> Haupt-Spur (so bleibt alles Alte unveraendert)."""
        return self.lanes.get(spur) or self.controller

    def _lane_broadcast(self, spur):
        hub = self.hub
        def bc(ev):
            hub.broadcast(ev if ev.get("spur") else dict(ev, spur=spur))
        return bc

    def lane_neu(self, spur, name=""):
        if not spur or spur == "haupt":
            return self.controller
        if spur in self.lanes:
            return self.lanes[spur]
        normale = [s for s in self.lanes if not str(s).startswith("neben-")]
        if not str(spur).startswith("neben-") and len(normale) >= self.MAX_SPUREN:
            return None   # Limit erreicht: nicht beliebig viele Spuren gleichzeitig
        ctl = self._factory(self._lane_broadcast(spur))
        ctl.primary = False
        ctl.spur = spur
        ctl.spur_name = name or spur
        try:
            ctl.startup_nebenspur()
        except Exception:  # noqa: BLE001 - eine Neben-Spur darf den Server nie stoppen
            logger.exception("Neben-Spur %s konnte nicht starten", spur)
        self.lanes[spur] = ctl
        return ctl

    def lane_liste(self):
        return [{"id": s, "name": getattr(c, "spur_name", "") or s, "busy": bool(getattr(c, "busy", False))}
                for s, c in self.lanes.items()]

    def lane_schliessen(self, spur):
        ctl = self.lanes.pop(spur, None) if spur != "haupt" else None
        if ctl is not None and ctl is not self.controller:
            try:
                ctl.shutdown()
            except Exception:  # noqa: BLE001
                logger.exception("Neben-Spur %s schliessen", spur)

    def _call_zentrale(self):
        """Gehirne-Call (Wunschliste 6): EIN Call zur Zeit, gesteuert vom Call-Fenster und vom Werkzeug."""
        from ..gehirne_call import CallZentrale

        ctl = self.controller
        extra = getattr(getattr(ctl, "tool_ctx", None), "extra", None)
        nutzung = extra.get("nutzung_dazu") if isinstance(extra, dict) else None
        root = getattr(getattr(ctl, "config", None), "project_root", None)

        def hoeren(pcm: bytes) -> str:
            """Dazwischenreden im Call: Aufnahme des Fensters -> Text (eingestellte Spracherkennung)."""
            from ..voice import VoiceCapture

            cap = VoiceCapture(ctl.config.voice, root=ctl.config.project_root)
            if cap.backend() is None:
                raise RuntimeError("Die Spracheingabe ist noch nicht eingerichtet")
            if len(pcm) < 2 * 16000 // 3:
                return ""
            return cap.transcribe(pcm)

        def vorwaermen() -> None:
            """Stimme und Spracherkennung schon laden, bevor der erste Beitrag kommt (kurze Reaktionszeit)."""
            from ..feedback import testlauf_ohne_netz

            if testlauf_ohne_netz():
                return
            from .. import nova_stimme, whisper_motor

            v = ctl.config.voice
            try:
                art = nova_stimme.motor_art(getattr(v, "stimme_motor", "") or "eigen")
                name = nova_stimme.stimm_name(getattr(v, "stimme_name", "") or "")
                if nova_stimme.bereit(name, art):
                    nova_stimme.vorwaermen(name, 1.0, art=art)
            except Exception:  # noqa: BLE001
                pass
            try:
                whisper_motor.vorladen(v)
            except Exception:  # noqa: BLE001
                pass

        zentrale = CallZentrale(lambda: ctl.config, root=root, fabrik=getattr(ctl, "_call_fabrik", None),
                                on_nutzung=nutzung, hoeren_fn=hoeren if hasattr(ctl, "config") else None,
                                vorwaermen_fn=vorwaermen if hasattr(ctl, "config") else None)
        if isinstance(extra, dict):
            extra["gehirne_call"] = zentrale
            fenster = getattr(ctl, "call_fenster_oeffnen", None)
            if fenster is not None:
                extra["call_fenster"] = fenster
        return zentrale

    def _uebersetzer_zentrale(self):
        """Live-Uebersetzer (Wunschliste 14): EIN Lauf zur Zeit, gesteuert vom Fenster /uebersetzer und vom Werkzeug."""
        from ..live_uebersetzer import UebersetzerZentrale

        ctl = self.controller
        extra = getattr(getattr(ctl, "tool_ctx", None), "extra", None)
        nutzung = extra.get("nutzung_dazu") if isinstance(extra, dict) else None
        root = getattr(getattr(ctl, "config", None), "project_root", None)
        zentrale = UebersetzerZentrale(lambda: ctl.config, root=root, fabrik=getattr(ctl, "_call_fabrik", None),
                                       on_nutzung=nutzung)
        if isinstance(extra, dict):
            extra["live_uebersetzer"] = zentrale
            fenster = getattr(ctl, "uebersetzer_fenster_oeffnen", None)
            if fenster is not None:
                extra["uebersetzer_fenster"] = fenster
        return zentrale

    def team_aktion(self, body):
        """Nova-Team-Fenster (Klick = Zustimmung des Menschen): neue Neben-Nova, an eine schreiben, eine schliessen."""
        aktion = str((body or {}).get("aktion") or "")
        team = self.team
        if aktion == "neu":
            return team.starten(str(body.get("auftrag") or ""), str(body.get("name") or ""), von_mensch=True)
        if aktion == "senden":
            return team.senden(str(body.get("spur") or ""), str(body.get("text") or ""), images=body.get("images"))
        if aktion == "schliessen":
            return team.schliessen(str(body.get("spur") or ""))
        return {"ok": False, "error": "Unbekannte Aktion."}

    def spur_aktion(self, body):
        aktion = str((body or {}).get("action") or "liste")
        if aktion == "liste":
            return {"ok": True, "spuren": self.lane_liste()}
        if aktion == "neu":
            spur = str((body or {}).get("spur") or "") or ("spur-" + secrets.token_hex(3))
            ctl = self.lane_neu(spur, str((body or {}).get("name") or ""))
            if ctl is None:
                return {"ok": False, "error": f"Mehr als {self.MAX_SPUREN} Spuren gehen nicht gleichzeitig "
                                               "(Speicher/Kosten). Schliesse zuerst eine."}
            return {"ok": True, "spur": spur, "spuren": self.lane_liste(),
                    "state": ctl.state() if hasattr(ctl, "state") else None}
        if aktion == "schliessen":
            spur = str((body or {}).get("spur") or "")
            if spur in ("", "haupt"):
                return {"ok": False, "error": "Die Haupt-Spur bleibt bestehen."}
            self.lane_schliessen(spur)
            return {"ok": True, "spuren": self.lane_liste()}
        return {"ok": False, "error": "Unbekannte Aktion."}

    # -- Anfragen -----------------------------------------------------------------
    def _handler_class(self):
        server = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            timeout = _SOCKET_TIMEOUT      # StreamRequestHandler.setup -> connection.settimeout (Slowloris)

            def log_message(self, fmt, *args):  # nichts auf die (evtl. fehlende) Konsole
                logger.debug("app: " + fmt, *args)

            # Schutz: nur unser Host, nur mit Schluessel
            def _host_ok(self) -> bool:
                host = (self.headers.get("Host") or "").lower()
                if host in (f"127.0.0.1:{server.port}", f"localhost:{server.port}"):
                    return True
                if server.hosts == "*":
                    return True
                return host in server.hosts or host.split(":")[0] in server.hosts

            def _absender(self) -> str:
                # X-Forwarded-For ist eine BEHAUPTUNG des Absenders: jeder kann sie faelschen und damit
                # die Sperre umgehen (jede Anfrage mit neuer Adresse) oder einen Unschuldigen sperren.
                # Darum gilt sie nur, wenn die Anfrage wirklich von einem vertrauenswuerdigen Proxy kommt
                # (Loopback oder in NOVA_TRUSTED_PROXIES eingetragen). Sonst zaehlt die echte TCP-Adresse.
                # Regel steht in AppServer._absender_fuer_sperre: ohne echten (nicht-Loopback) Proxy zaehlt
                # die echte TCP-Adresse (ein lokaler Client kann X-Forwarded-For sonst frei faelschen); mit
                # konfiguriertem Proxy wird die Kette von hinten gelesen (_absender_aus_kopf).
                return server._absender_fuer_sperre(self.headers.get("X-Forwarded-For") or "",
                                                    self.client_address[0])

            def _token_ok(self, query: dict) -> bool:
                # Bremse nur, wenn Nova von aussen erreichbar ist (Cloud) - am PC wuerde sie sonst alte,
                # nach einem Neustart ungueltige Fenster und damit dich selbst aussperren.
                bremse = bool(server.hosts)
                absender = self._absender()
                if bremse and server.gesperrt(absender):
                    return False
                given = self.headers.get("X-KI-Token") or (query.get("t") or [""])[0]
                # Ein "+" im Schluessel (z.B. von Render erzeugt) wird in Adressen zu einem Leerzeichen.
                ok = hmac.compare_digest(given.replace(" ", "+").encode(), server.token.encode())
                if not ok and bremse:
                    server.fehlversuch(absender)
                return ok

            def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None) -> None:
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                for key, value in (extra or {}).items():
                    self.send_header(key, value)
                self.end_headers()
                self.wfile.write(body)

            def _json(self, data: dict, code: int = 200) -> None:
                self._send(code, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

            def _extern_bridge(self) -> None:
                # Fremd-App-Zugang (Roadmap AC). Eigene, strenge Auth - NICHT der UI-Token:
                #  - nur lokal (127.0.0.1); - Webseiten raus (ein Origin-Header kommt nur vom Browser);
                #  - eigener App-Schluessel im Header X-Nova-App-Key; - Scopes je Schluessel (der Controller
                #    prueft sie): 'fragen', 'chat', Stufe 2/3 'arbeitsordner'/'pc_steuern' (aktion 'auftrag').
                if not self._host_ok():
                    return self._deny()
                if (self.headers.get("Origin") or "").strip():
                    return self._json({"ok": False, "error": "Webseiten duerfen diese Schnittstelle nicht nutzen."}, 403)
                key = (self.headers.get("X-Nova-App-Key") or "").strip()
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                    if not 0 <= length <= _MAX_BODY:
                        raise ValueError("Content-Length")
                    body = json.loads(self.rfile.read(length) or b"{}") if length else {}
                except (ValueError, json.JSONDecodeError):
                    self.close_connection = True
                    return self._json({"ok": False, "error": "ungueltige Anfrage"}, 400)
                if not isinstance(body, dict):
                    return self._json({"ok": False, "error": "ungueltige Anfrage"}, 400)
                akt = str(body.get("aktion") or "").strip().lower()
                if akt in ("chat", "werkstatt"):       # in der KI-Werkstatt mitreden (Scope 'chat')
                    return self._json(server.controller.extern_chat(
                        key, str(body.get("text") or body.get("nachricht") or "")))
                if akt == "lesen":                     # neue Werkstatt-Nachrichten abholen
                    return self._json(server.controller.extern_chat_lesen(key, body.get("seit")))
                if akt == "auftrag":                   # Stufe 2/3: Auftrag MIT Werkzeugen (Scope arbeitsordner/pc_steuern)
                    return self._json(server.controller.extern_auftrag(key, str(body.get("aufgabe") or "")))
                return self._json(server.controller.extern_fragen(key, str(body.get("aufgabe") or "")))

            def _deny(self, code: int = 403) -> None:
                # Oeffnet ein BROWSER eine veraltete Adresse, eine verstaendliche Seite statt rohem JSON.
                if "text/html" in (self.headers.get("Accept") or "").lower():
                    return self._send(code, _VERALTET_HTML, "text/html; charset=utf-8")
                self._json({"ok": False, "error": "nicht erlaubt"}, code)

            def do_GET(self):  # noqa: N802
                url = urlparse(self.path)
                query = parse_qs(url.query)
                if url.path == "/gesund":  # fuer den Cloud-Anbieter: laeuft Nova? (verraet sonst nichts)
                    return self._send(200, b"ok", "text/plain; charset=utf-8")
                if url.path == "/lizenz/sperrliste":   # Lizenzserver (nur Cloud des Entwicklers, sonst 404)
                    return self._lizenz_sperrliste()
                if url.path == "/lizenz/freischaltung":  # No-Code-Upgrade: vom Entwickler vergebene Stufen
                    return self._lizenz_freischaltung()
                if url.path.startswith("/briefkasten/"):  # Nova-Briefkasten (nur Cloud, ohne Schluessel, gebremst)
                    return self._briefkasten_abholen(url, query)
                if not self._host_ok():
                    return self._deny()
                if url.path in ("/", "/index.html"):
                    if not self._token_ok(query):
                        return self._send(403, _VERALTET_HTML, "text/html; charset=utf-8")
                    # /custom.css braucht den Schluessel - die (schon gepruefte) Seite bekommt ihn in den Link.
                    return self._static("index.html", ersetzen=(
                        b'href="/custom.css"', b'href="/custom.css?t=' + quote(server.token, safe="").encode() + b'"'))
                if url.path == "/team":            # Nova-Team: alle Neben-Novas in EINEM eigenen Fenster
                    if not self._token_ok(query):
                        return self._send(403, _VERALTET_HTML, "text/html; charset=utf-8")
                    return self._static("team.html")
                if url.path == "/call":            # Gehirne-Call: die Gehirne reden miteinander (eigenes Fenster)
                    if not self._token_ok(query):
                        return self._send(403, _VERALTET_HTML, "text/html; charset=utf-8")
                    return self._static("call.html")
                if url.path == "/uebersetzer":     # Live-Uebersetzer: eigenes Fenster / Untertitel (?klein=1)
                    if not self._token_ok(query):
                        return self._send(403, _VERALTET_HTML, "text/html; charset=utf-8")
                    return self._static("uebersetzer.html")
                if url.path == "/marktplatz":      # Marktplatz: Skills/Ablaeufe anderer Nutzer (eigenes Fenster/Tab)
                    if not self._token_ok(query):
                        return self._send(403, _VERALTET_HTML, "text/html; charset=utf-8")
                    return self._static("marktplatz.html")
                if url.path == "/netz":            # Nova-Netz: Novas im WLAN, Kopplung per Code, USB-Stick
                    if not self._token_ok(query):
                        return self._send(403, _VERALTET_HTML, "text/html; charset=utf-8")
                    return self._static("netz.html")
                if url.path == "/labor":           # Dechiffrier-Labor (nur Owner; die Seite fragt den Zustand ab)
                    if not self._token_ok(query):
                        return self._send(403, _VERALTET_HTML, "text/html; charset=utf-8")
                    return self._static("labor.html")
                if url.path == "/preisfinder":     # Preisfinder: eigener Chat fuer Preisvergleiche (eigenes Fenster)
                    if not self._token_ok(query):
                        return self._send(403, _VERALTET_HTML, "text/html; charset=utf-8")
                    return self._static("preisfinder.html")
                if url.path == "/blank":           # Blanke KI als eigenes Fenster (eigene, schlanke Seite)
                    if not self._token_ok(query):
                        return self._send(403, _VERALTET_HTML, "text/html; charset=utf-8")
                    return self._static("blank.html")
                if url.path == "/live":            # Live-Fenster (Premium): eigenes Fenster, 2 Modi
                    if not self._token_ok(query):
                        return self._send(403, _VERALTET_HTML, "text/html; charset=utf-8")
                    return self._static("live.html")
                if url.path.startswith("/static/"):
                    return self._static(url.path[len("/static/"):])
                if not self._token_ok(query):
                    return self._deny()
                if url.path == "/custom.css":  # Aussehen, das Nova angepasst hat - nur mit Schluessel
                    return self._send(200, server.controller.custom_css().encode("utf-8"), "text/css; charset=utf-8")
                ctl = server.lane((query.get("spur") or [""])[0])   # parallele Spuren; fehlt spur -> Haupt
                if url.path == "/api/netz":            # Nova-Netz: Geraete, Kopplungen, USB-Stick
                    return self._json(ctl.netz_zustand())
                if url.path == "/api/familie":         # Familien-Verbindung: Kontakte, Einladungen, Anfragen
                    return self._json(ctl.familie_zustand())
                if url.path == "/api/labor":           # Dechiffrier-Labor (nur mit Schluessel, wie alle APIs)
                    return self._json(server.labor.zustand(_abfrage(query, "id"), _zahl_abfrage(query, "seit")))
                if url.path == "/api/labor/bild":
                    bild = server.labor.bild(_abfrage(query, "id"), _abfrage(query, "name"))
                    if bild is None:
                        return self._deny(404)
                    return self._send(200, bild, "image/png")
                if url.path == "/api/events":
                    return self._events()
                if url.path == "/api/geraet/auftrag":   # die Handy-App holt Auftraege ab (wartet bis zu 25 s)
                    from ..app_anruf import DIENST
                    from ..handy_app import KANAL

                    info = {k: (v or [""])[0] for k, v in query.items() if k != "t"}
                    # App-Anruf (docs/APP-ANRUF.md): klingelt es neu, endet das Warten sofort; "anruf" ist
                    # gesetzt, solange es klingelt.
                    auftrag = KANAL.abholen(info, sofort_zurueck=lambda: DIENST.neu_fuer("geraet"))
                    return self._json({"ok": True, "auftrag": auftrag, "anruf": DIENST.klingelnd(kanal="geraet")})
                if url.path == "/api/app-anruf":        # App-Anruf: klingelt es? (Long-Poll, warte <= 25 s)
                    return self._json(server.controller.app_anruf_abrufen(_abfrage(query, "warte")))
                if url.path == "/api/app-anruf/antwort":   # App-Anruf: Novas Antwort Satz fuer Satz (<= 20 s)
                    return self._json(server.controller.app_anruf_abrufen(
                        _abfrage(query, "warte"), aid=_abfrage(query, "aid"), z=_abfrage(query, "z"),
                        ab=_abfrage(query, "ab")))
                if url.path == "/api/state":
                    return self._json(ctl.state())
                if url.path == "/api/einstellungen":   # Einstellungen-Panel: aktuelle Werte lesen
                    return self._json(ctl.einstellungen_lesen())
                if url.path == "/api/wegwerfmail":     # Wegwerf-Mail-Seite: Adresse + eingegangene Mails
                    return self._json(ctl.wegwerfmail_zustand())
                if url.path == "/api/discord-sicherung":   # Discord-Sicherung: Uebersicht / Kanal / Suche
                    q = parse_qs(url.query)
                    return self._json(ctl.discord_sicherung_zustand((q.get("kanal") or [""])[0][:30],
                                                                    (q.get("suche") or [""])[0][:200]))
                if url.path == "/api/werkstatt":       # KI-Werkstatt: gemeinsamer Chatraum lesen
                    return self._json(ctl.werkstatt_zustand())
                if url.path == "/api/zugaenge":        # Geteilte Werkzeuge: externe App-Zugaenge lesen
                    return self._json(ctl.zugaenge_zustand())
                if url.path == "/api/waechter":        # Waechter/Ausloeser: Zustand lesen
                    return self._json(ctl.waechter_zustand())
                if url.path == "/api/virenscan":       # Virenscanner-Reiter: Fortschritt, Funde, Quarantaene
                    return self._json(ctl.virenscan_zustand())
                if url.path == "/api/telefon":         # Nova-Telefon (SIM-Stick): Stand, Anrufliste
                    return self._json(ctl.telefon_zustand())
                if url.path == "/api/entwicklerteam":  # Entwickler-Team-Reiter: Rollen, Gehirne, laufendes Team
                    return self._json(ctl.entwicklerteam_zustand())
                if url.path == "/api/webcrawler":      # Webcrawler-Reiter: laufender Crawl live, Funde
                    return self._json(ctl.webcrawler_zustand())
                if url.path == "/api/adblocker":       # Adblocker-Reiter: an/aus, Anzahl, Erlaubnisliste
                    return self._json(ctl.adblocker_zustand())
                if url.path == "/api/lernen":          # Lernen-Reiter: Stapel + Spielarten
                    return self._json(ctl.lernen_zustand())
                if url.path == "/api/geraete":         # Geraetemanager-Reiter: Zustand, Autostart, Energieplan
                    return self._json(ctl.geraete_zustand())
                if url.path == "/api/mitschnitte":     # Mitschnitt-Seite: gespeicherte Transkripte
                    return self._json(ctl.mitschnitte_liste())
                if url.path == "/api/dauer":           # Dauer-Aktiv-Reiter: Kanaele, Runden, Protokoll
                    return self._json(ctl.dauer_zustand())
                if url.path == "/api/blank":           # Blanke KI: Zustand (aktiv? Katalog, Verlauf)
                    return self._json(ctl.blank_zustand())
                if url.path == "/api/team":            # Nova-Team-Fenster: alle Neben-Novas mit Verlauf
                    return self._json({"ok": True, "novas": server.team.liste()})
                if url.path == "/api/call":            # Gehirne-Call: Zustand (nur Neues ab ?seit=)
                    try:
                        seit = int((query.get("seit") or ["0"])[0] or 0)
                    except ValueError:
                        seit = 0
                    return self._json(server.gehirne_call.zustand(seit))
                if url.path == "/api/marktplatz":      # Marktplatz: gepruefter Katalog, Installiertes, Einreichungen
                    from .. import marktplatz

                    return self._json(marktplatz.zustand(ctl.config))
                if url.path == "/api/uebersetzer":     # Live-Uebersetzer: Neues ab ?seit=, wartet bis ?warten= s darauf
                    try:
                        seit = int((query.get("seit") or ["0"])[0] or 0)
                        warten = float((query.get("warten") or ["0"])[0] or 0)
                    except ValueError:
                        seit, warten = 0, 0.0
                    return self._json(server.uebersetzer.zustand(seit, warten))
                if url.path == "/api/preisfinder":     # Preisfinder: Zustand (?seit=stand, ?id=suche)
                    try:
                        seit = int(_abfrage(query, "seit") or 0)
                    except ValueError:
                        seit = 0
                    return self._json(server.preisfinder.zustand(seit, _abfrage(query, "id")))
                if url.path == "/api/preisfinder/bild":   # Produktbild ueber den eigenen Server (CSP img-src 'self')
                    try:
                        nr = int(_abfrage(query, "nr") or -1)
                    except ValueError:
                        nr = -1
                    bild = server.preisfinder.bild(_abfrage(query, "id"), nr)
                    if bild is None:
                        return self._deny(404)
                    return self._send(200, bild[0], bild[1], {"Content-Security-Policy": "default-src 'none'; sandbox"})
                if url.path == "/api/call/probe":      # Gehirne-Call: Probe hoeren (fester Satz, gewaehlte Stimme)
                    from ..gehirne_call import probe_wav

                    try:
                        lage = float((query.get("ton") or ["0"])[0] or 0) or None
                    except ValueError:
                        lage = None
                    wav = probe_wav(ctl.config, (query.get("stimme") or [""])[0], lage)
                    if not wav:
                        return self._json({"ok": False, "error": "Novas Stimme ist nicht bereit."}, 404)
                    return self._send(200, wav, "audio/wav")
                if url.path == "/api/call/ton":        # Gehirne-Call: ein Beitrag als WAV in Novas Stimme
                    from ..gehirne_call import ton_wav

                    c = server.gehirne_call.call((query.get("id") or [""])[0])
                    try:
                        nr = int((query.get("nr") or ["0"])[0] or 0)
                        lage = float((query.get("ton") or ["0"])[0] or 0) or None
                    except ValueError:
                        nr, lage = 0, None
                    wav = ton_wav(c, nr, text=(query.get("text") or [""])[0], stimme=(query.get("stimme") or [""])[0],
                                  ton=lage) if c is not None else None
                    if not wav:
                        return self._json({"ok": False, "error": "Novas Stimme ist nicht bereit."}, 404)
                    return self._send(200, wav, "audio/wav")
                if url.path == "/api/strata":          # Strata-Hintergrunddienst: Profil/Hardware/Status
                    return self._json(ctl.strata_dienst_zustand())
                if url.path == "/api/tagesbrief":      # Tagesbrief: Zeit/Datum/Wetter/Tagesregeln
                    return self._json(ctl.tagesbrief_zustand())
                if url.path == "/api/mail":            # Mail-Client: Konten (ohne Passwort)
                    return self._json(ctl.mail_zustand())
                if url.path == "/api/show/plan":       # Show-Modus: Rundgang-Plan + Werkzeugliste + Dauer
                    return self._json(ctl.show_plan())
                if url.path == "/api/rollen":          # Themen-Modi-Reiter: alle Rollen + die aktive
                    return self._json(ctl.rollen_zustand())
                if url.path == "/api/aktivitaet":      # Aktivitaets-Reiter: Verlauf gefiltert lesen
                    typen = [t for t in (query.get("typ") or []) if t]
                    seit = (query.get("seit") or [""])[0]
                    limit = (query.get("limit") or [""])[0]
                    return self._json(ctl.aktivitaet_lesen(
                        typen=typen or None,
                        seit=(seit or None),
                        limit=int(limit) if limit.isdigit() else 300))
                if url.path == "/api/system":          # Status-Deck: CPU/RAM/Akku (billig, zwischengespeichert)
                    from ..systemstatus import messen

                    return self._json(messen())
                if url.path == "/api/history":
                    return self._json({"messages": ctl.verlauf_anzeige()})
                if url.path == "/api/profile":
                    return self._json(ctl.profile())
                if url.path == "/api/memory":
                    return self._json(ctl.memory_facts())
                if url.path == "/api/auftraege":       # Auftragsliste (Strichliste) fuer den Reiter
                    return self._json(ctl.auftraege_zustand())
                if url.path == "/api/skills":
                    return self._json(ctl.skills_info())
                if url.path == "/api/tutorial":
                    return self._json(ctl.tutorial(ausfuehrlich=(query.get("detail") or [""])[0] == "1"))
                if url.path == "/api/appearance":
                    return self._json(ctl.appearance())
                if url.path == "/api/design":              # Design-Seite: alles am Aussehen
                    return self._json(ctl.design_zustand())
                if url.path == "/api/fensterglas":         # echtes Windows-11-Glas (Mica/Acryl)
                    return self._json(ctl.fensterglas_zustand())
                if url.path == "/api/design/bilder":       # Novas Bilder (Arbeitsordner/bilder) fuer den Hintergrund
                    return self._json(ctl.design_bilder())
                if url.path == "/api/avatar/bild":         # eigenes Avatar-Bild ausliefern (Avatar-Art "bild")
                    return self._avatar_bild()
                if url.path == "/api/reiter":              # eigene Reiter oben (angeheftete Anwendungen, eigene Chats)
                    from .. import reiter as _reiter
                    laufend = []
                    try:
                        if ctl._entwicklerteam().laeuft:
                            laufend.append("entwicklerteam")
                    except Exception:  # noqa: BLE001 - Leiste soll auch ohne Team-Stand gehen
                        pass
                    return self._json({"ok": True, "reiter": _reiter.laden(ctl.config.project_root),
                                       "laufend": laufend})
                if url.path == "/api/schutz":              # Schutzwaechter: Last, Gefahr, letzte Ereignisse
                    if getattr(server, "schutz", None) is None:
                        return self._json({"ok": False, "error": "Der Schutzw\u00e4chter l\u00e4uft hier nicht."})
                    return self._json({"ok": True, **server.schutz.zustand()})
                if url.path == "/api/kopplung":            # Live-Kopplung Handy <-> PC
                    if getattr(server, "kopplung", None) is None:
                        return self._json({"ok": False, "error": "Live-Kopplung ist hier nicht verf\u00fcgbar."})
                    return self._json({"ok": True, **server.kopplung.zustand()})
                if url.path == "/api/setup":
                    return self._json(ctl.setup_info())
                if url.path == "/api/feedback":
                    return self._json(ctl.feedback_status())
                if url.path == "/api/premium/uebersicht":   # alle Stufen + Funktionen (aktive hervorgehoben)
                    return self._json(ctl.premium_uebersicht())
                if url.path == "/api/konnektoren":           # Katalog + aktive Konnektoren (MCP)
                    return self._json(ctl.konnektoren_info())
                if url.path == "/api/bewertungen":
                    return self._json(ctl.bewertungen())
                if url.path == "/api/ollama":
                    return self._json(ctl.ollama_info())
                if url.path == "/api/umfrage":          # freiwillige Frage des Herausgebers (abfrageplan.py)
                    return self._json(ctl.umfrage_stand())
                if url.path == "/api/kontolos":
                    return self._json(ctl.kontolos_info())
                if url.path.startswith("/api/bild/"):
                    return self._bild(url.path[len("/api/bild/"):])
                if url.path.startswith("/api/anhang/"):
                    return self._anhang_bild(url.path[len("/api/anhang/"):])
                return self._deny(404)

            def _bild(self, rest: str) -> None:
                """Ein Bild aus einem der beiden Bilder-Ordner - nie ein anderer Pfad, nie SVG."""
                from ..bilder import erkenne_typ
                from ..bildgenerator import DATEINAME_MUSTER

                kind, _, name = rest.partition("/")
                if kind not in _BILD_ARTEN or not DATEINAME_MUSTER.match(name):
                    return self._deny(404)
                ordner = server.controller.bild_ordner(kind, name)
                if ordner is None:
                    return self._deny(404)
                try:
                    ordner = Path(ordner).resolve()
                    pfad = ordner / name
                    # Auch ein Verweis (Symlink) im Ordner darf nicht nach draussen zeigen.
                    if pfad.resolve().parent != ordner or not pfad.is_file():
                        return self._deny(404)
                    if pfad.stat().st_size > _MAX_BILD_DATEI:
                        return self._deny(404)
                    data = pfad.read_bytes()
                except OSError:
                    return self._deny(404)
                mime = erkenne_typ(data)  # Typ an den Bytes, nicht am Namen (nie HTML/SVG ausliefern)
                if mime is None:
                    return self._deny(415)
                self._send(200, data, mime, {"Content-Disposition": f'inline; filename="{name}"',
                                             "Content-Security-Policy": "default-src 'none'; sandbox"})

            def _avatar_bild(self) -> None:
                """Das selbst hochgeladene Avatar-Bild (config/app-avatar.*) ausliefern - Typ an den
                Bytes, nie HTML/SVG, und sandboxed wie /api/bild."""
                from .. import aussehen
                from ..bilder import erkenne_typ

                try:
                    pfad = aussehen.avatar_bild_pfad(server.controller.config.project_root)
                    if pfad is None or pfad.stat().st_size > _MAX_BILD_DATEI:
                        return self._deny(404)
                    data = pfad.read_bytes()
                except OSError:
                    return self._deny(404)
                mime = erkenne_typ(data)
                if mime is None:
                    return self._deny(415)
                self._send(200, data, mime, {"Cache-Control": "no-store",
                                             "Content-Security-Policy": "default-src 'none'; sandbox"})

            def _verwerfen(self, length: int) -> None:
                """Zu grosse Anfrage: den Rest lesen und wegwerfen (sonst haelt die Gegenseite die
                Antwort nie in der Hand) und danach die Verbindung schliessen - die ungelesenen
                Bytes duerfen nie als naechste Anfrage gelten."""
                self.close_connection = True
                if length > _MAX_VERWERFEN:
                    return
                try:
                    self.connection.settimeout(10)
                    rest = length
                    while rest > 0:
                        stueck = self.rfile.read(min(rest, 1 << 20))
                        if not stueck:
                            break
                        rest -= len(stueck)
                except OSError:
                    pass

            def _telegram_webhook(self) -> None:
                """Telegram schickt eine Nachricht (Cloud). Geschuetzt durch geheimen Pfad UND Kopfzeile."""
                _pfad, geheim, relay = server.telegram
                kopf = self.headers.get("X-Telegram-Bot-Api-Secret-Token") or ""
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if not hmac.compare_digest(kopf.encode(), geheim.encode()) or not 0 < length <= _MAX_BODY:
                    self.close_connection = True
                    return self._deny()
                try:
                    update = json.loads(self.rfile.read(length) or b"{}")
                except ValueError:
                    return self._json({"ok": False}, 400)
                self._json({"ok": True})             # sofort quittieren, die Antwort kommt per sendMessage
                relay.einwerfen(update)

            def _vonage_webhook(self, pfad: str) -> None:
                from ..anruf_vonage import webhook_bearbeiten

                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if not 0 <= length <= 65536:
                    self.close_connection = True
                    return self._deny(404)
                try:
                    nutzlast = json.loads(self.rfile.read(length) or b"{}") if length else {}
                except ValueError:
                    nutzlast = {}
                antwort = webhook_bearbeiten(pfad, nutzlast)
                if antwort is None:
                    return self._deny(404)
                return self._send(200, antwort, "application/json")

            def do_POST(self):  # noqa: N802
                url = urlparse(self.path)
                if server.telegram is not None and url.path == server.telegram[0]:
                    return self._telegram_webhook()
                if url.path.startswith("/vonage/"):   # laufender Anruf (Cloud) - geschuetzt durch geheimen Pfad
                    return self._vonage_webhook(url.path)
                if url.path == "/lizenz/paket":       # Lizenzserver: Paket nur gegen gueltigen Code
                    return self._lizenz_paket()
                if url.path.startswith("/briefkasten/"):   # Nova-Briefkasten: verschluesseltes Paket einwerfen
                    return self._briefkasten_einwerfen(url)
                if url.path == "/api/extern":         # Fremd-App-Zugang (eigener App-Schluessel, NICHT der UI-Token)
                    return self._extern_bridge()
                if not self._host_ok() or not self._token_ok({}):
                    self.close_connection = True  # Inhalt ungelesen -> nicht weiter auf dieser Verbindung
                    return self._deny()
                if url.path == "/api/kamera/bild":
                    return self._kamera_bild()
                if url.path == "/api/anhang":          # Datei jeder Art als Anhang (roh, gestreamt - assistant/anhaenge.py)
                    return self._anhang_hochladen(url)
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                    if length < 0:
                        raise ValueError("Content-Length")
                    grenze = _MAX_BODY_BILDER if url.path in _GROSSE_ANFRAGEN else _MAX_BODY
                    if length > grenze:
                        self._verwerfen(length)
                        return self._send(413, json.dumps({"ok": False, "error": _ZU_GROSS}, ensure_ascii=False)
                                          .encode("utf-8"), "application/json; charset=utf-8",
                                          {"Connection": "close"})
                    body = json.loads(self.rfile.read(length) or b"{}") if length else {}
                except (ValueError, json.JSONDecodeError):
                    self.close_connection = True
                    return self._json({"ok": False, "error": "ungueltige Anfrage"}, 400)
                if not isinstance(body, dict):
                    return self._json({"ok": False, "error": "ungueltige Anfrage"}, 400)
                try:
                    return self._post(url, body)
                except (TypeError, ValueError, AttributeError, KeyError) as exc:  # kaputte Anfrage
                    return self._json({"ok": False, "error": f"ungueltige Anfrage: {exc}"}, 400)
                except Exception as exc:  # noqa: BLE001 - Antwort statt abgebrochener Verbindung
                    logger.exception("Fehler bei %s", url.path)
                    return self._json({"ok": False, "error": str(exc)}, 500)

            # -- Nova-Briefkasten (assistant/briefkasten.py): ohne NOVA_TOKEN, aber mit Grenzen -----------
            def _briefkasten_abholen(self, url, query) -> None:
                from .. import briefkasten as B

                kasten = server.briefkasten_holen()
                teile = url.path[len(B.PFAD) + 1:].split("/")
                if kasten is None or len(teile) != 2 or teile[1] != "json":
                    return self._deny(404)
                try:
                    seit = int((query.get("since") or ["0"])[0])
                except ValueError:
                    seit = 0                       # "all" & Co.: alles, was noch da ist
                try:
                    roh = kasten.json_zeilen(teile[0], seit, self._absender())
                except B.Voll as exc:
                    return self._json({"ok": False, "error": str(exc)}, 429)
                except ValueError:
                    return self._deny(404)
                return self._send(200, roh, "application/x-ndjson; charset=utf-8", {"Cache-Control": "no-store"})

            def _briefkasten_einwerfen(self, url) -> None:
                from .. import briefkasten as B

                kasten = server.briefkasten_holen()
                if kasten is None:
                    self.close_connection = True
                    return self._deny(404)
                try:
                    laenge = int(self.headers.get("Content-Length") or 0)
                    if laenge <= 0 or laenge > B.MAX_BYTES:
                        raise ValueError("Laenge")
                    text = self.rfile.read(laenge).decode("utf-8")
                    return self._json(kasten.einwerfen(url.path[len(B.PFAD) + 1:], text, self._absender()))
                except B.Voll as exc:
                    return self._json({"ok": False, "error": str(exc)}, 429)
                except (ValueError, UnicodeDecodeError):
                    self.close_connection = True
                    return self._json({"ok": False, "error": "ungueltig"}, 400)

            # -- Lizenzserver (assistant/lizenzserver.py): ohne NOVA_TOKEN, aber mit Bremse --------------
            def _lizenz_bremse(self) -> bool:
                """True = dieser Absender hat zu oft Falsches geschickt -> erstmal Pause."""
                return server.gesperrt("lizenz:" + self._absender())

            def _lizenz_sperrliste(self) -> None:
                from .. import lizenzserver as L

                if not L.aktiv():
                    return self._deny(404)
                if self._lizenz_bremse():
                    return self._json({"ok": False, "meldung": "Zu viele Versuche - bitte spaeter."}, 429)
                try:
                    return self._send(200, L.sperrliste_roh(), "application/json")
                except L.LizenzFehler as exc:
                    return self._json({"ok": False, "grund": str(exc)}, 404 if str(exc) == "nicht_gefunden" else 503)
                except Exception:  # noqa: BLE001
                    logger.warning("Lizenzserver: Sperrliste nicht lesbar")
                    return self._json({"ok": False, "grund": "repo_fehler"}, 503)

            def _lizenz_freischaltung(self) -> None:
                from .. import lizenzserver as L

                if not L.aktiv():
                    return self._deny(404)
                if self._lizenz_bremse():
                    return self._json({"ok": False, "meldung": "Zu viele Versuche - bitte spaeter."}, 429)
                try:
                    return self._send(200, L.freischaltliste_roh(), "application/json")
                except L.LizenzFehler as exc:
                    return self._json({"ok": False, "grund": str(exc)}, 404 if str(exc) == "nicht_gefunden" else 503)
                except Exception:  # noqa: BLE001
                    logger.warning("Lizenzserver: Freischaltliste nicht lesbar")
                    return self._json({"ok": False, "grund": "repo_fehler"}, 503)

            def _lizenz_paket(self) -> None:
                from .. import lizenzserver as L

                if not L.aktiv():
                    self.close_connection = True
                    return self._deny(404)
                absender = "lizenz:" + self._absender()
                if server.gesperrt(absender):
                    self.close_connection = True
                    return self._json({"ok": False, "meldung": "Zu viele Versuche - bitte spaeter nochmal."}, 429)
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                    if length <= 0 or length > 8192:          # ein Code ist klein - mehr ist kein Code
                        raise ValueError("Laenge")
                    body = json.loads(self.rfile.read(length))
                    code, kenn = str(body.get("code") or ""), str(body.get("kennung") or "")
                except (ValueError, AttributeError, json.JSONDecodeError):
                    self.close_connection = True
                    server.fehlversuch(absender)
                    return self._json({"ok": False, "meldung": "Ungueltige Anfrage."}, 400)
                try:
                    return self._json(L.paket_fuer_code(code, kenn))
                except L.LizenzFehler as exc:
                    grund = str(exc)
                    if grund in ("ungueltig", "anderes_geraet", "keine_stufe"):
                        server.fehlversuch(absender)    # Raten/Durchprobieren bremsen
                    code_http = 503 if grund in ("repo_fehler", "nicht_gefunden", "paket_unsigniert") else 403
                    return self._json({"ok": False, "grund": grund, "meldung": L.MELDUNGEN.get(grund, grund)},
                                      code_http)
                except Exception:  # noqa: BLE001 - nie Einzelheiten (oder gar den Token) nach aussen
                    logger.exception("Lizenzserver: Fehler")
                    return self._json({"ok": False, "meldung": "Fehler beim Lizenzserver."}, 500)

            def _kamera_bild(self) -> None:
                """Webcam-Bild aus dem Fenster (rohe Bytes). Typ an den Bytes geprueft, nie gespeichert."""
                from ..bilder import erkenne_typ

                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if length <= 0:
                    self.close_connection = True
                    return self._json({"ok": False, "error": "ungueltige Anfrage"}, 400)
                if length > _MAX_KAMERA_BILD:
                    self._verwerfen(length)
                    return self._send(413, json.dumps({"ok": False, "error": "Bild zu gro\u00df"}).encode("utf-8"),
                                      "application/json; charset=utf-8", {"Connection": "close"})
                try:
                    data = self.rfile.read(length)
                except OSError:
                    self.close_connection = True
                    return None
                if len(data) != length or erkenne_typ(data) not in _KAMERA_TYPEN:
                    return self._json({"ok": False, "error": "kein Bild"}, 415)
                return self._json(server.controller.kamera_bild(data))

            def _anhang_hochladen(self, url) -> None:
                """Inhalt einer angehaengten Datei (rohe Bytes, ?name=...) gestreamt in den Arbeitsordner ablegen."""
                from .. import anhaenge

                try:
                    laenge = int(self.headers.get("Content-Length") or -1)
                except ValueError:
                    laenge = -1
                name = unquote(self.headers.get("X-Datei-Name") or "") or (parse_qs(url.query).get("name") or ["datei"])[0]
                if laenge < 0 or laenge > anhaenge.MAX_ANHANG:
                    if laenge > 0:
                        self._verwerfen(laenge)
                    self.close_connection = True
                    return self._json({"ok": False, "error": "Die Datei ist zu gro\u00df (h\u00f6chstens 2 GB) oder kam "
                                                             "nicht richtig an."}, 413 if laenge > 0 else 400)
                try:
                    eintrag = anhaenge.kopie_aufnehmen(server.controller.permissions.workspace_root, name, laenge,
                                                       self.rfile.read)
                except anhaenge.AnhangFehler as exc:
                    self.close_connection = True
                    return self._json({"ok": False, "error": str(exc)}, 400)
                except OSError as exc:
                    self.close_connection = True
                    logger.warning("Anhang nicht gespeichert: %s", type(exc).__name__)
                    return self._json({"ok": False, "error": "Die Datei lie\u00df sich nicht ablegen (Festplatte voll?)."},
                                      500)
                return self._json({"ok": True, **anhaenge.fuer_fenster(eintrag)})

            def _anhang_bild(self, aid: str) -> None:
                """Ein angehaengtes Bild zurueck ans Fenster (damit Nova es SIEHT) - nur echte Bilder, hoechstens 30 MB."""
                from .. import anhaenge
                from ..bilder import erkenne_typ

                e = anhaenge.holen(aid)
                if e is None or not anhaenge.ist_bild(e["name"]) or e["groesse"] > 30 * 1024 * 1024:
                    return self._deny(404)
                try:
                    daten = Path(e["pfad"]).read_bytes()
                except OSError:
                    return self._deny(404)
                typ = erkenne_typ(daten)
                if typ not in ("image/png", "image/jpeg", "image/gif", "image/webp"):
                    return self._deny(415)
                return self._send(200, daten, typ, {"Cache-Control": "no-store"})

            def _post(self, url, body: dict):
                spur = str((body or {}).get("spur") or "")
                if url.path == "/api/spur":            # parallele Chat-Spuren: neu / liste / schliessen
                    return self._json(server.spur_aktion(body))
                ctl = server.lane(spur)                # fehlt spur -> Haupt-Spur
                if url.path == "/api/frage":           # Sprachbefehl vom Handy: wartet auf die Antwort
                    return self._json(ctl.frage(str(body.get("text") or "")))
                if url.path == "/api/aufwachen":       # Wachwort gehoert (assistant/wachwort.py)
                    return self._json(ctl.aufwachen())
                if url.path == "/api/geraet/ergebnis":
                    from ..handy_app import KANAL

                    return self._json({"ok": KANAL.ergebnis(str(body.get("id") or ""), body)})
                if url.path == "/api/app-anruf":       # App-Anruf: annehmen/ablehnen/sagen/auflegen/testen
                    return self._json(server.controller.app_anruf_aktion(body))
                if url.path == "/api/premium/anfrage":
                    return self._json(ctl.premium_anfrage(str(body.get("stufe") or ""), body.get("tage"),
                                                          body.get("betrag"), str(body.get("notiz") or "")))
                if url.path == "/api/telemetrie/einwilligung":
                    return self._json(ctl.telemetrie_einwilligung(bool(body.get("an"))))
                if url.path == "/api/alter":
                    return self._json(ctl.alter_setzen(str(body.get("alter") or "")))
                if url.path == "/api/zeitkapsel/gesehen":
                    return self._json(ctl.zeitkapseln_gesehen(body.get("ids") or []))
                if url.path == "/api/konnektoren":     # Konnektor hinzufuegen/entfernen/an-aus/vertrauen
                    return self._json(ctl.konnektoren_aktion(body))
                if url.path == "/api/send":
                    return self._json(ctl.submit(str(body.get("text") or ""), bool(body.get("interrupt")),
                                                 images=body.get("images"), client_id=body.get("client_id")))
                if url.path == "/api/feedback":
                    return self._json(ctl.feedback_send(body))
                if url.path in ("/api/feedback/spaeter", "/api/feedback/gezeigt"):
                    return self._json(ctl.feedback_seen(url.path.rsplit("/", 1)[-1]))
                if url.path == "/api/bilder/einstellen":
                    return self._json(ctl.bilder_einstellen(body))
                if url.path == "/api/queue":
                    return self._json(ctl.queue_action(str(body.get("action", "")), body.get("id"),
                                                       body.get("text")))
                if url.path == "/api/anhang/waehlen":   # Bueroklammer: Windows-Dateidialog -> Originale anhaengen
                    return self._json(ctl.anhang_waehlen())
                if url.path == "/api/verlauf":      # einzelne Nachrichten loeschen (auch aus dem Gedaechtnis)
                    return self._json(ctl.verlauf_loeschen(body))
                if url.path == "/api/gespraeche":   # mehrere Gespraeche: neu/wechseln/umbenennen/loeschen
                    return self._json(ctl.gespraeche_aktion(body))
                if url.path == "/api/einstellungen":   # Einstellungen-Panel: eine Einstellung setzen
                    return self._json(ctl.einstellungen_setzen(body))
                if url.path == "/api/werkstatt":       # KI-Werkstatt: an/aus, leeren, Mensch schreibt
                    return self._json(ctl.werkstatt_aktion(body or {}))
                if url.path == "/api/zugaenge":        # Geteilte Werkzeuge: Zugang widerrufen
                    return self._json(ctl.zugaenge_aktion(body or {}))
                if url.path == "/api/waechter":        # Waechter: an/aus, Ausloeser hinzufuegen/entfernen
                    return self._json(ctl.waechter_aktion(body or {}))
                if url.path == "/api/virenscan":       # Virenscanner: starten/stoppen/Quarantaene/... (nur per Klick)
                    return self._json(ctl.virenscan_aktion(body or {}))
                if url.path == "/api/telefon":         # Nova-Telefon: suchen / Testanruf / auflegen (nur per Klick)
                    return self._json(ctl.telefon_aktion(body or {}))
                if url.path == "/api/umfrage":          # Antwort auf eine freiwillige Frage (oder "Nein danke")
                    return self._json(ctl.umfrage_antwort(body or {}))
                if url.path == "/api/oberflaeche":      # Oberflaeche Version 1 / Nova Grand: Fenster-Symbol, Desktop-Symbol
                    return self._json(ctl.oberflaeche_aktion(body or {}))
                if url.path == "/api/entwicklerteam":  # Entwickler-Team: Rollen laden, starten, stoppen, uebergeben
                    return self._json(ctl.entwicklerteam_aktion(body or {}))
                if url.path == "/api/webcrawler":      # Webcrawler: starten/stoppen/an Nova geben (nur per Klick)
                    return self._json(ctl.webcrawler_aktion(body or {}))
                if url.path == "/api/adblocker":       # Adblocker: an/aus/Liste/erlauben/sperren (Klick), pruefen/test
                    return self._json(ctl.adblocker_aktion(body or {}))
                if url.path == "/api/lernen":          # Lernspiele: Runde, pruefen, werten, anlegen, loeschen
                    return self._json(ctl.lernen_aktion(body or {}))
                if url.path == "/api/geraete":         # Geraetemanager: Autostart/Energieplan/TEMP (Klick), rueckgaengig
                    return self._json(ctl.geraete_aktion(body or {}))
                if url.path == "/api/mitschnitte":     # Mitschnitt-Seite: lesen / Ordner zeigen (Klick)
                    return self._json(ctl.mitschnitte_aktion(body or {}))
                if url.path == "/api/dauer":           # Dauer-Aktiv: start/stopp/weiter
                    return self._json(ctl.dauer_aktion(body or {}))
                if url.path == "/api/team":            # Nova-Team-Fenster: neu / senden / schliessen
                    return self._json(server.team_aktion(body or {}))
                if url.path == "/api/marktplatz":      # Marktplatz: auffrischen/installieren/entfernen/pruefen/einreichen
                    from .. import marktplatz

                    if (body or {}).get("aktion") == "fenster":
                        oeffnen = getattr(ctl, "marktplatz_fenster_oeffnen", None)
                        return self._json(oeffnen() if callable(oeffnen) else {"ok": True, "fenster": "browser"})
                    return self._json(marktplatz.aktion(ctl.config, body or {}))
                if url.path == "/api/uebersetzer":     # Live-Uebersetzer: starten/stoppen/einstellen/spricht/mitschrift/...
                    if (body or {}).get("aktion") == "fenster":
                        oeffnen = getattr(ctl, "uebersetzer_fenster_oeffnen", None)
                        return self._json(oeffnen(bool((body or {}).get("klein"))) if callable(oeffnen)
                                          else {"ok": True, "fenster": "browser"})
                    return self._json(server.uebersetzer.aktion(body or {}))
                if url.path == "/api/preisfinder":     # suchen/filtern/nachfragen/empfehlung/oeffnen/stopp/loeschen/fenster
                    return self._json(server.preisfinder.aktion(body or {}))
                if url.path == "/api/call":            # Gehirne-Call: starten / sagen / gehoert / fazit / auflegen
                    if (body or {}).get("aktion") == "fenster":
                        oeffnen = getattr(ctl, "call_fenster_oeffnen", None)
                        return self._json(oeffnen() if callable(oeffnen) else {"ok": True, "fenster": "browser"})
                    return self._json(server.gehirne_call.aktion(body or {}))
                if url.path == "/api/blank":           # Blanke KI: starten / senden / schliessen
                    akt = str((body or {}).get("aktion") or "")
                    if akt == "start":
                        return self._json(ctl.blank_start((body or {}).get("provider"),
                                                          (body or {}).get("modell"), (body or {}).get("key")))
                    if akt == "senden":
                        return self._json(ctl.blank_senden(str((body or {}).get("text") or ""),
                                                           (body or {}).get("images")))
                    if akt == "schliessen":
                        return self._json(ctl.blank_schliessen())
                    if akt == "fenster":   # als eigenes Programmfenster oeffnen (nicht als Seitenreiter)
                        return self._json(ctl.blank_fenster_oeffnen())
                    return self._json({"ok": False, "error": "Unbekannte Aktion."})
                if url.path == "/api/strata":          # Strata-Dienst: Profil setzen / starten / stoppen / neu messen
                    akt = str((body or {}).get("aktion") or "")
                    if akt == "profil":
                        return self._json(ctl.strata_profil_setzen((body or {}).get("profil")))
                    if akt == "starten":
                        return self._json(ctl.strata_dienst_starten())
                    if akt == "stoppen":
                        return self._json(ctl.strata_dienst_stoppen())
                    if akt == "neu_messen":
                        return self._json(ctl.strata_dienst_zustand(hardware_neu=True))
                    return self._json({"ok": False, "error": "Unbekannte Aktion."})
                if url.path == "/api/tagesbrief":      # Tagesbrief: Ort/Regeln/Wetter speichern
                    b = body or {}
                    return self._json(ctl.tagesbrief_setzen(
                        ort=b.get("ort"), regeln=b.get("regeln"), wetter_an=b.get("wetter_an")))
                if url.path == "/api/mail":            # Mail-Client: Konto/Ordner/Nachrichten (nur lesen)
                    b = body or {}
                    akt = str(b.get("aktion") or "")
                    if akt == "hinzufuegen":
                        return self._json(ctl.mail_konto_hinzufuegen(
                            adresse=b.get("adresse", ""), passwort=b.get("passwort", ""), name=b.get("name", ""),
                            host=b.get("host", ""), port=b.get("port", 993), user=b.get("user", ""),
                            smtp_host=b.get("smtp_host", ""), smtp_port=b.get("smtp_port", 587)))
                    if akt == "entfernen":
                        return self._json(ctl.mail_konto_entfernen(b.get("id")))
                    if akt == "test":
                        return self._json(ctl.mail_test(b.get("id")))
                    if akt == "ordner":
                        return self._json(ctl.mail_ordner(b.get("id")))
                    if akt == "nachrichten":
                        return self._json(ctl.mail_nachrichten(b.get("id"), b.get("ordner", "INBOX"), b.get("anzahl", 25)))
                    if akt == "nachricht":
                        return self._json(ctl.mail_nachricht(b.get("id"), b.get("uid"), b.get("ordner", "INBOX")))
                    if akt == "entwurf":   # Entwurf zum Ansehen bauen (nichts gesendet)
                        return self._json(ctl.mail_entwurf(b.get("id"), b.get("an", ""), b.get("betreff", ""),
                                                           b.get("text", ""), b.get("cc", "")))
                    if akt == "senden":    # NUR nach Bestaetigung im Fenster
                        return self._json(ctl.mail_senden(b.get("id"), b.get("an", ""), b.get("betreff", ""),
                                                          b.get("text", ""), b.get("cc", "")))
                    if akt in ("ordner_anlegen", "ordner_umbenennen", "ordner_loeschen"):   # Loeschen nur bestaetigt
                        return self._json(ctl.mail_ordner_aktion(b))
                    if akt == "aufraeumen":   # als Werbung erkannte Mails in den Papierkorb (nach Bestaetigung)
                        return self._json(ctl.mail_aufraeumen(b.get("id"), b.get("uids") or [],
                                                              b.get("ordner", "INBOX"), b.get("ziel")))
                    return self._json({"ok": False, "error": "Unbekannte Aktion."})
                if url.path == "/api/show":            # Show-Modus: starten / beenden / echte Demo-Aktion
                    akt = str((body or {}).get("action") or "")
                    if akt == "start":
                        return self._json(ctl.show_start((body or {}).get("dauer")))
                    if akt == "stop":
                        return self._json(ctl.show_stop())
                    if akt == "demo":
                        return self._json(ctl.show_demo())
                    return self._json({"ok": False, "error": "Unbekannte Aktion."})
                if url.path == "/api/rollen":          # Themen-Modi: Modus setzen / abschalten
                    akt = str((body or {}).get("action") or "")
                    if akt == "setzen":
                        return self._json(ctl.rollen_setzen(str((body or {}).get("schluessel") or "")))
                    if akt == "aus":
                        return self._json(ctl.rollen_aus())
                    return self._json({"ok": False, "error": "Unbekannte Aktion."})
                if url.path == "/api/aktivitaet/leeren":   # Aktivitaets-Reiter: Verlauf leeren
                    return self._json(ctl.aktivitaet_leeren())
                if url.path == "/api/discord-sicherung":   # Jetzt pruefen / Auto-Check einstellen / DM dazunehmen
                    return self._json(ctl.discord_sicherung_aktion(body or {}))
                if url.path == "/api/wegwerfmail":     # Wegwerf-Mail: neues Postfach / Mail im Volltext
                    akt = str((body or {}).get("action") or "")
                    if akt == "neu":
                        return self._json(ctl.wegwerfmail_neu())
                    if akt == "lesen":
                        return self._json(ctl.wegwerfmail_lesen((body or {}).get("id")))
                    return self._json({"ok": False, "error": "Unbekannte Aktion."})
                if url.path == "/api/appearance":      # Farben-Panel: Nachrichten-Farben direkt setzen
                    return self._json(ctl.appearance_setzen(body))
                if url.path == "/api/design":          # Design-Seite: Farben, Schrift, Calminium, Import, Teilen
                    return self._json(ctl.design_aktion(body))
                if url.path == "/api/fenster":         # Werkzeug als eigenes Programmfenster (Solo-Modus)
                    b = body or {}
                    return self._json(ctl.werkzeug_fenster_oeffnen(str(b.get("werkzeug") or ""),
                                                                   str(b.get("titel") or "")))
                if url.path == "/api/reiter":          # eigene Reiter anlegen / entfernen / aendern
                    from .. import reiter as _reiter
                    r = _reiter.aktion(ctl.config.project_root, body or {})
                    if r.get("ok"):
                        server.hub.broadcast({"type": "reiter"})
                    return self._json(r)
                if url.path == "/api/schutz":          # Schutzwaechter: jetzt pruefen / Herunterfahren abbrechen
                    w = getattr(server, "schutz", None)
                    if w is None:
                        return self._json({"ok": False, "error": "Der Schutzw\u00e4chter l\u00e4uft hier nicht."})
                    akt = str((body or {}).get("aktion") or "")
                    if akt == "abbrechen":
                        return self._json(w.abbrechen())
                    if akt == "pruefen":
                        w.pruefen()
                        return self._json({"ok": True, **w.zustand()})
                    return self._json({"ok": False, "error": "Unbekannte Aktion."})
                if url.path == "/api/kopplung":        # Live-Kopplung: koppeln, verbinden, senden, stoppen, Bildschirm
                    if getattr(server, "kopplung", None) is None:
                        return self._json({"ok": False, "error": "Live-Kopplung ist hier nicht verf\u00fcgbar."})
                    return self._json(server.kopplung.aktion(body or {}))
                if url.path == "/api/fensterglas":     # Fenster-Glas setzen / nach Laden oder Hell-Dunkel neu anwenden
                    return self._json(ctl.fensterglas_aktion(body))
                if url.path == "/api/appearance/hintergrund":   # Hintergrundbild setzen (Bild als data:-URL)
                    return self._json(ctl.hintergrundbild_setzen((body or {}).get("bild"),
                                                                 (body or {}).get("deckkraft", 0.35),
                                                                 (body or {}).get("bereich")))
                if url.path == "/api/appearance/hintergrund-weg":   # Hintergrundbild entfernen
                    return self._json(ctl.hintergrundbild_entfernen())
                if url.path == "/api/avatar/bild":     # eigenes Avatar-Bild setzen (Bild als data:-URL)
                    return self._json(ctl.avatarbild_setzen((body or {}).get("bild")))
                if url.path == "/api/avatar/bild-weg":  # eigenes Avatar-Bild entfernen
                    return self._json(ctl.avatarbild_entfernen())
                if url.path == "/api/assistenz":    # Assistenzmodus: status/profil/briefing/dienst (lokal)
                    return self._json(ctl.assistenz_aktion(body))
                if url.path == "/api/afk":
                    return self._json(ctl.afk(body))
                if url.path == "/api/sehen":
                    return self._json(ctl.sehen_api(body))
                if url.path == "/api/spiel":
                    return self._json(ctl.spiel_api(body))
                if url.path == "/api/kamera/firewall":  # Handy-Kamera: Windows-Firewall freigeben (UAC)
                    return self._json(ctl.handy_firewall())
                if url.path == "/api/stop":
                    ctl.stop()
                    return self._json({"ok": True})
                if url.path == "/api/answer":
                    return self._json({"ok": ctl.answer(str(body.get("id", "")), str(body.get("value", "")))})
                if url.path == "/api/voice":
                    return self._json(ctl.voice(str(body.get("action", ""))))
                if url.path == "/api/toggle":
                    name, wert = str(body.get("name", "")), body.get("value")
                    # Mehrstufige Regler bekommen ihren Text-Wert (z.B. "alles"), alle anderen ein Ja/Nein.
                    # Frueher wurde auch hier bool() genommen - dann kam "alles" als True an und der
                    # Rechte-Regler aenderte in der Oberflaeche gar nichts.
                    if name in TEXT_SCHALTER and isinstance(wert, str):
                        ctl.toggle(name, wert)
                    else:
                        ctl.toggle(name, bool(wert))
                    return self._json({"ok": True, "state": ctl.state()})
                if url.path == "/api/profile":
                    try:
                        return self._json({"ok": True, "profile": ctl.save_profile(body)})
                    except (ValueError, OSError) as exc:
                        return self._json({"ok": False, "error": str(exc)})
                if url.path == "/api/memory":
                    return self._json(ctl.memory_action(body))
                if url.path == "/api/netz":            # Nova-Netz: sichtbar/koppeln/code/auftrag/usb ...
                    return self._json(ctl.netz_aktion(body or {}))
                if url.path == "/api/familie":         # Familien-Verbindung: einladen/beitreten/nachricht/rechte ...
                    return self._json(ctl.familie_aktion(body or {}))
                if url.path == "/api/labor":           # Dechiffrier-Labor: start/stopp/ki/schluessel/fenster
                    return self._json(server.labor.aktion(body or {}))
                if url.path == "/api/auftraege":       # abhaken/streichen/Punkt dazu/... durch den Menschen
                    return self._json(ctl.auftraege_aktion(body))
                if url.path == "/api/skills":
                    return self._json(ctl.skills_action(body))
                if url.path == "/api/fehler":
                    return self._json(ctl.fehler_melden(body))
                if url.path == "/api/jarvis":
                    return self._json(ctl.jarvis(str(body.get("action", "")), str(body.get("tts", "client")),
                                                 body.get("turn"), body.get("seq"), bool(body.get("progress"))))
                if url.path == "/api/tutorial":
                    return self._json(ctl.tutorial_action(str(body.get("action", ""))))
                if url.path == "/api/setup":
                    return self._json(ctl.setup_save(body))
                if url.path == "/api/modell":
                    return self._json(ctl.choose_model(body))
                if url.path == "/api/stimme":
                    return self._json(ctl.stimme_api(body))
                if url.path == "/api/update":
                    return self._json(ctl.check_update_now())
                if url.path == "/api/journal":         # Aenderungsjournal: liste / zuruecknehmen (P1.4)
                    return self._json(ctl.journal_aktion(body or {}))
                if url.path == "/api/freigaben":       # Freigaben mit Ablauf: liste/geben/weg (P2.1)
                    return self._json(ctl.freigaben_aktion(body or {}))
                if url.path == "/api/kontingent":      # Kosten-Warnschwelle setzen (P2.3)
                    return self._json(ctl.kontingent_aktion(body or {}))
                if url.path == "/api/ollama/laden":
                    return self._json(ctl.ollama_laden(body))
                if url.path == "/api/ollama/abbrechen":
                    return self._json(ctl.ollama_abbrechen())
                if url.path == "/api/ollama/adresse":
                    return self._json(ctl.ollama_adresse(body))
                if url.path == "/api/ollama/starten":
                    return self._json(ctl.ollama_starten())
                return self._deny(404)

            def _static(self, name: str, ersetzen: tuple[bytes, bytes] | None = None) -> None:
                path = (STATIC_DIR / name).resolve()
                if STATIC_DIR not in path.parents or not path.is_file():
                    return self._deny(404)
                ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
                if ctype.startswith("text/") or ctype in ("application/javascript",):
                    ctype += "; charset=utf-8"
                csp = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                       "img-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'none'; "
                       "frame-ancestors 'none'")
                daten = path.read_bytes()
                if ersetzen:
                    daten = daten.replace(*ersetzen)
                self._send(200, daten, ctype, {"Content-Security-Policy": csp})

            def _events(self) -> None:
                q = server.hub.subscribe()
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Connection", "keep-alive")
                    self.end_headers()
                    hello = json.dumps({"type": "hello", "state": server.controller.state()}, ensure_ascii=False)
                    self.wfile.write(f"data: {hello}\n\n".encode("utf-8"))
                    # Offene Rueckfragen erneut zeigen (neu geladenes oder zweites Fenster) - sonst
                    # wartet die KI auf eine Antwort, die niemand mehr geben kann.
                    for ask in server.controller.open_asks():
                        self.wfile.write(f"data: {json.dumps(ask, ensure_ascii=False)}\n\n".encode("utf-8"))
                    wach = server.controller.aufwachen_abholen()   # vom Wachwort gestartet: Spracheingabe an
                    if wach:
                        self.wfile.write(f"data: {json.dumps(wach, ensure_ascii=False)}\n\n".encode("utf-8"))
                    fertig = server.controller.update_fertig_abholen()   # erster Start nach einem Update
                    if fertig:
                        self.wfile.write(f"data: {json.dumps(fertig, ensure_ascii=False)}\n\n".encode("utf-8"))
                    self.wfile.flush()
                    while not server.stopping.is_set():
                        try:
                            data = q.get(timeout=15)
                            self.wfile.write(f"data: {data}\n\n".encode("utf-8"))
                        except queue.Empty:
                            self.wfile.write(b": ping\n\n")  # Verbindung lebt
                        self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass
                finally:
                    server.hub.unsubscribe(q)
                    self.close_connection = True

        return Handler
