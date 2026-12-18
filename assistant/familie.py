"""Familien-Verbindung (Owner-Wunsch 18.12.2026): Novas VERSCHIEDENER Menschen - Familie, Freunde - verbinden sich
per Einladungscode, auch ueber das Internet (anderes Haus, andere Stadt), und koennen sich dann Nachrichten schicken,
gegenseitig Erinnerungen und Termine eintragen und - wenn der Mensch es erlaubt - der anderen Nova Auftraege geben
("stell bei Oma den Ton lauter").

Owner: "Novas von verschiedenen Nutzern, egal welche Version, egal wie veraltet ... mit einem Code ... miteinander
kommunizieren ... Termine stellen, an irgendwas erinnern, Sachen auf dem PC einstellen, wenn man ihnen die
Berechtigung gibt ... familienuebergreifend."

Unterschied zum Nova-Netz (nova_netz.py): dort koppelt EIN Mensch SEINE Geraete im WLAN (gleiches Gedaechtnis).
Hier sind es verschiedene Menschen - kein Gedaechtnis-Teilen, jede Person bekommt eigene Rechte.

Aufbau:
  * Briefkasten: Novas EIGENER Vermittler (assistant/briefkasten.py) in der Cloud-Nova (Owner-Wunsch: kein fremder
    Dienst). Gefunden wird er ueber [familie] briefkasten, sonst ueber die eigene Cloud-Nova (Lizenzserver-Adresse),
    sonst ueber eine angenommene Einladung. ntfy.sh (gleiches Protokoll) nur, wenn der Mensch es ausdruecklich
    einstellt. Der Briefkasten sieht NUR verschluesselte Pakete und zufaellige Postfach-Namen - keine Inhalte, Namen
    oder Rechte. Keine Portfreigabe noetig, geht hinter jedem Router.
  * Einladung: "4821-3307-9516 @ nova-ab12" - Code plus Briefkasten (Kurzform: ohne Punkt = <name>.onrender.com,
    sonst Rechnername; "ntfy.sh" = ntfy). Wer schon denselben Briefkasten hat, braucht nur den Code; wer noch
    keinen hat, uebernimmt den aus der Einladung (so landet die ganze Familie im selben Briefkasten).
  * Einladen: A zeigt einen 12-stelligen Code "4821-3307-9516" (24 h gueltig, einmal verwendbar). Die ersten
    4 Ziffern waehlen den Treffpunkt im Briefkasten, die letzten 8 sind das Passwort fuer SPAKE2 (gleiche Gruppe
    wie im Nova-Netz). Wer mitliest, lernt nichts; wer sich dazwischen schaltet, hat pro Versuch EINEN Rateversuch
    (1 : 100 000 000); nach 5 Versuchen ist der Code verbrannt.
      B (tippt den Code) -> Treffpunkt: k1 {T}
      A (zeigt den Code) -> Treffpunkt: k2 {S, Beweis A, versiegelt: Name, Postfach, Version}
      B prueft -> k3 {Beweis B, versiegelt: Name, Postfach, Version} (wiederholt, bis k4 kommt)
      A prueft, merkt sich B -> k4; B merkt sich A.
  * Danach hat jede Nova ein geheimes Postfach (zufaelliger Name). Pakete sind verschluesselt + signiert
    (nova_netz.versiegeln), bis 8 Tage gueltig und werden nur einmal angenommen (Einmal-Wert). Was die Gegenseite
    nicht quittiert, wird neu eingeworfen (eigener Briefkasten: stuendlich, er kann bei Render neu starten; ntfy:
    alle 10 h, er haelt 12 h), bis 7 Tage lang. Wechselt der Briefkasten, sagt die Nova es allen Kontakten (hallo
    mit Postfach + Briefkasten) und liest den alten noch 7 Tage mit.
  * Versionsfest: jedes Paket traegt die Protokoll-Version, unbekannte Felder werden ignoriert, unbekannte Arten
    beantwortet die Gegenseite mit "kenne ich noch nicht" statt sie zu verschlucken. So verstehen sich alte und neue
    Novas ab dieser Version dauerhaft. Novas vor 2.97 holen sich die Funktion mit /update.
  * Rechte je Person (aendert nur der Mensch, im Fenster - data/netz/ ist fuer Werkzeuge gesperrt): Erinnerungen/
    Termine eintragen (Standard: erlaubt), Auftraege an diese Nova, z.B. Einstellungen am PC (Standard: nachfragen).
    Nachrichten kommen immer an.
Netz und Zeit sind einsteckbar (briefkasten/uhr) - die Tests laufen ohne Internet.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import threading
import time
from typing import Callable

from .logging_setup import get_logger
from .nova_netz import _Q, Ablage, _element, _hkdf, _zahl, beweis, oeffnen, spake_schluessel, spake_start, versiegeln

logger = get_logger()

NTFY = "https://ntfy.sh"
BRIEFKASTEN = NTFY                    # alt (2.97): Standard war ntfy.sh - nur noch fuer aeltere Gegenstellen
BRIEFKASTEN_PFAD = "/briefkasten"     # so heisst der eigene Briefkasten auf jeder Nova (assistant/briefkasten.py)
PROTOKOLL = 1
KANN = ("hallo", "nachricht", "erinnerung", "auftrag", "antwort", "quittung", "tschuess")
STUFEN = ("aus", "nachfragen", "erlaubt")
RECHTE_STANDARD = {"erinnerung": "erlaubt", "auftrag": "nachfragen"}
EINLADUNG_GUELTIG_S = 24 * 3600
EINLADUNG_VERSUCHE = 5
MAX_EINLADUNGEN = 3
BEITRITT_GUELTIG_S = 12 * 3600       # so lange wartet B auf A (der Briefkasten haelt k1 12 h)
K3_WIEDERHOLEN_S = 20.0
K3_GUELTIG_S = 600.0
FERTIG_HALTEN_S = 1800.0
PAKET_GUELTIG_S = 8 * 86400
ZUSTELLEN_S = 7 * 86400
NEU_EINWERFEN_S = 10 * 3600          # ntfy.sh haelt 12 h
NEU_EINWERFEN_EIGEN_S = 3600          # eigener Briefkasten (Render Free startet mal neu und vergisst dann)
ALT_LESEN_S = 7 * 86400               # nach einem Briefkasten-Wechsel den alten noch so lange mitlesen
MAX_STUECK = 3000                     # Zeichen je Einwurf (ntfy nimmt hoechstens 4096 Bytes als Nachricht)
MAX_STUECKE = 40
RUNDE_S = 15.0
SCHNELL_S = 4.0
TREFF_ABRUF_S = 30.0
TREFF_FRISCH_S = 12.0                 # in den ersten 15 Minuten nach dem Einladen (Code wird gerade weitergegeben)
FRISCH_S = 900.0
EILIG_S = 180.0                       # waehrend eine Kopplung laeuft: Treffpunkt in jeder (schnellen) Runde abholen
MAX_KONTAKTE = 50
MAX_ANFRAGEN = 30
MAX_REIN_PRO_STUNDE = 60
MAX_VERLAUF = 100

_THEMA = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_GEHEIM = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|[A-Za-z0-9_+/=-]{32,})")


# ======================================================================================= Code + Hilfen
def neuer_einladungscode() -> str:
    z = f"{secrets.randbelow(10 ** 12):012d}"
    return f"{z[:4]}-{z[4:8]}-{z[8:]}"


def code_lesen(code) -> tuple[str, str]:
    """'4821-3307-9516' (Leerzeichen/Striche egal, ein '@ briefkasten' dahinter wird ignoriert) ->
    (Treffpunkt-Ziffern, Passwort-Ziffern)."""
    ziffern = "".join(c for c in str(code or "").split("@")[0] if c.isdigit())
    if len(ziffern) != 12:
        raise ValueError("Der Einladungscode hat 12 Ziffern, z. B. 4821-3307-9516.")
    return ziffern[:4], ziffern[4:]


def code_anzeige(platz: str, pw: str) -> str:
    return f"{platz}-{pw[:4]}-{pw[4:]}"


def treffpunkt(platz: str) -> str:
    """Thema im Briefkasten, an dem sich A und B treffen - haengt NUR an den ersten 4 Ziffern (verraet kein Passwort)."""
    return "nova-treff-" + hashlib.sha256(f"nova-familie-treff|{platz}".encode()).hexdigest()[:24]


def familien_w(platz: str, pw: str) -> int:
    h = hashlib.sha512(f"nova-familie-code|{platz}|{pw}".encode()).digest()
    return int.from_bytes(h, "big") % _Q


def schwaerzen(text) -> str:
    """Was an eine ANDERE Person zurueckgeht: lange Zeichenketten, die nach Schluessel/Token aussehen, schwaerzen."""
    return _GEHEIM.sub("[\u2026]", str(text or ""))


def pruefe_server(server) -> str:
    s = str(server or "").strip().rstrip("/")
    if not s:
        raise ValueError("Kein Briefkasten angegeben.")
    if s.startswith("https://") or s.startswith("http://127.0.0.1") or s.startswith("http://localhost"):
        return s
    raise ValueError("Der Briefkasten braucht eine https-Adresse.")


_HOST = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*(:\d{1,5})?$")


def briefkasten_adresse(eingabe) -> str:
    """Was ein Mensch (oder eine Einladung) als Briefkasten angibt -> volle Adresse.
    'nova-ab12' -> https://nova-ab12.onrender.com/briefkasten, 'mein.server.de' -> https://mein.server.de/briefkasten,
    'ntfy.sh' -> https://ntfy.sh, volle https-Adresse ohne Pfad bekommt /briefkasten. '' -> ''."""
    t = str(eingabe or "").strip().rstrip("/")
    if not t:
        return ""
    if "://" in t:
        s = pruefe_server(t)
        schema, rest = s.split("://", 1)
        host, _, pfad = rest.partition("/")
        if host.lower() == "ntfy.sh":
            return NTFY
        return s if pfad else s + BRIEFKASTEN_PFAD
    t = t.lower()
    if t == "ntfy.sh":
        return NTFY
    if not _HOST.match(t):
        raise ValueError("Das ist keine Briefkasten-Adresse (z. B. nova-ab12 oder mein-server.de).")
    if "." not in t.split(":")[0]:
        t += ".onrender.com"
    return f"https://{t}{BRIEFKASTEN_PFAD}"


def briefkasten_kurz(url) -> str:
    """Kurzform fuer Einladungen und Anzeige - die Umkehrung von briefkasten_adresse."""
    u = str(url or "").strip().rstrip("/")
    if not u:
        return ""
    if u == NTFY:
        return "ntfy.sh"
    if u.startswith("https://") and u.endswith(BRIEFKASTEN_PFAD):
        host = u[len("https://"):-len(BRIEFKASTEN_PFAD)]
        if "/" not in host:
            return host[:-len(".onrender.com")] if host.endswith(".onrender.com") else host
    return u


def einladung_lesen(text) -> tuple[str, str, str]:
    """'4821-3307-9516 @ nova-ab12' -> (Treffpunkt, Passwort, Briefkasten-Adresse oder '')."""
    platz, pw = code_lesen(text)
    _, at, rest = str(text or "").partition("@")
    return platz, pw, (briefkasten_adresse(rest) if at and rest.strip() else "")


def ist_ntfy(server) -> bool:
    return "://ntfy.sh" in str(server or "")


def _text(wert, laenge: int) -> str:
    return " ".join(str(wert or "").split())[:laenge] if laenge <= 200 else str(wert or "")[:laenge]


# ======================================================================================= Briefkaesten
class NtfyBriefkasten:
    """ntfy-Protokoll: POST <server>/<thema> wirft ein, GET <server>/<thema>/json?poll=1&since=<zeit> holt ab."""

    def __init__(self, server: str, oeffner: Callable | None = None, timeout: float = 15.0):
        self.server = pruefe_server(server)
        self._oeffner = oeffner
        self.timeout = timeout

    def _oeffnen(self, anfrage):
        if self._oeffner is not None:
            return self._oeffner(anfrage, self.timeout)
        import urllib.request

        from .feedback import testlauf_ohne_netz

        if testlauf_ohne_netz() and not self.server.startswith(("http://127.0.0.1", "http://localhost")):
            raise OSError("Testlauf: kein Internet")

        return urllib.request.urlopen(anfrage, timeout=self.timeout)  # noqa: S310 - nur https / eigener Rechner

    def einwerfen(self, thema: str, text: str) -> None:
        import urllib.request

        if not _THEMA.match(str(thema)):
            raise ValueError("ungueltiges Postfach")
        roh = str(text).encode("utf-8")
        if len(roh) > 4000:
            raise ValueError("Paket zu gross")
        anfrage = urllib.request.Request(
            f"{self.server}/{thema}", data=roh, method="POST",
            headers={"X-Firebase": "no", "Content-Type": "text/plain; charset=utf-8", "User-Agent": "Nova"})
        with self._oeffnen(anfrage) as r:
            r.read(65536)

    def abholen(self, thema: str, seit: int) -> list[dict]:
        import urllib.request

        if not _THEMA.match(str(thema)):
            return []
        anfrage = urllib.request.Request(f"{self.server}/{thema}/json?poll=1&since={max(0, int(seit))}",
                                         headers={"User-Agent": "Nova"})
        with self._oeffnen(anfrage) as r:
            roh = r.read(5 * 1024 * 1024)
        aus = []
        for zeile in roh.decode("utf-8", "replace").splitlines():
            try:
                d = json.loads(zeile)
            except ValueError:
                continue
            if isinstance(d, dict) and d.get("event") == "message" and isinstance(d.get("message"), str):
                aus.append({"id": str(d.get("id") or "")[:40], "zeit": int(d.get("time") or 0), "text": d["message"]})
        return aus


class SpeicherBriefkasten:
    """Briefkasten im Speicher (Tests/Probe) - verhaelt sich wie ntfy: Themen, Zeit in Sekunden, Kennungen."""

    def __init__(self, uhr: Callable[[], float] = time.time):
        self.themen: dict[str, list[dict]] = {}
        self._uhr = uhr
        self._n = 0
        self.aus = False                      # True = "kein Internet"
        self._lock = threading.Lock()

    def einwerfen(self, thema: str, text: str) -> None:
        if self.aus:
            raise OSError("kein Internet")
        if len(str(text).encode("utf-8")) > 4096:
            raise ValueError("zu gross")
        with self._lock:
            self._n += 1
            self.themen.setdefault(thema, []).append({"id": f"m{self._n}", "zeit": int(self._uhr()), "text": text})

    def abholen(self, thema: str, seit: int) -> list[dict]:
        if self.aus:
            raise OSError("kein Internet")
        with self._lock:
            return [dict(m) for m in self.themen.get(thema, []) if m["zeit"] >= int(seit)]


# ======================================================================================= Familie
class Familie:
    """Hooks: ereignis(dict); erinnerung(von_name, wann 'YYYY-MM-DD HH:MM', text, wiederholen) -> Beschreibung
    (ValueError = ging nicht); auftrag(kontakt_id, von_name, text, mid, freigegeben) - arbeitet im Hintergrund und
    ruft spaeter antworten(kontakt_id, mid, status, text)."""

    def __init__(self, root, *, name_fn: Callable[[], str] | None = None, version: str = "", art: str = "pc",
                 tragbar: bool = False, server: str = "", briefkasten=None,
                 ereignis: Callable[[dict], None] | None = None,
                 erinnerung: Callable[[str, str, str, str], str] | None = None,
                 auftrag: Callable[[str, str, str, str, bool], None] | None = None,
                 uhr: Callable[[], float] = time.time):
        self.ablage = Ablage(root, tragbar)
        self._name_fn = name_fn or (lambda: "Nova")
        self.id = self.ablage.ich((self._name_fn() or "Nova"), art)["id"]
        self.version = str(version or "")
        self._server_cfg = self._server_ok(server)    # eingestellt oder eigene Cloud-Nova ('' = keiner)
        self._fest = briefkasten                       # eingesteckt (Tests): gilt fuer alle Server
        self._kaesten: dict[str, object] = {}
        self._ereignis, self._erinnerung_fn, self._auftrag_fn = ereignis, erinnerung, auftrag
        self._uhr = uhr
        self._lock = threading.RLock()
        self._z = self._laden()
        self._beitritt: dict | None = None
        self._stuecke: dict[tuple, dict] = {}
        self._rein: dict[str, list] = {}
        self._raus: list[tuple] = []                   # (server, thema, text) - sofort einwerfen, ohne Quittung
        self._letzter_abruf: dict[str, float] = {}
        self._stop = threading.Event()
        self._wecker = threading.Event()
        self._thread: threading.Thread | None = None
        self._alles = False
        self.fehler = ""

    # ------------------------------------------------------------------ Ablage
    def _laden(self) -> dict:
        z = self.ablage._lesen("familie.json")
        for schluessel, leer in (("ich", {}), ("kontakte", {}), ("einladungen", {}), ("fertig", {}),
                                 ("ausgang", []), ("anfragen", []), ("verlauf", {}), ("gesehen", {}), ("abruf", {})):
            if not isinstance(z.get(schluessel), type(leer)):
                z[schluessel] = leer
        if not _THEMA.match(str(z["ich"].get("postfach") or "")):
            z["ich"] = {"postfach": "nova-p-" + secrets.token_hex(16), "seit": int(self._uhr())}
            self.ablage._schreiben("familie.json", z, geheim=True)
        if z["kontakte"] and not z["ich"].get("server_gemeldet"):
            # Verbindungen aus 2.97 liefen ueber ntfy.sh - dort weiterlesen, bis alle vom neuen Briefkasten wissen
            z["ich"]["server_gemeldet"] = NTFY
            z["ich"].setdefault("briefkasten", NTFY)
        return z

    def _speichern(self) -> None:
        """Nur schreiben, wenn sich etwas geaendert hat (die Runde alle 15 s soll die Platte nicht dauernd anfassen)."""
        with self._lock:
            stand = hashlib.sha256(json.dumps(self._z, sort_keys=True, default=str).encode("utf-8")).digest()
            if stand == getattr(self, "_gespeichert", None):
                return
            self.ablage._schreiben("familie.json", self._z, geheim=True)
            self._gespeichert = stand

    @property
    def name(self) -> str:
        try:
            return (str(self._name_fn() or "").strip() or "Nova")[:40]
        except Exception:  # noqa: BLE001
            return "Nova"

    @staticmethod
    def _server_ok(server) -> str:
        try:
            return pruefe_server(server)
        except ValueError:
            return ""

    @property
    def server(self) -> str:
        """Der Briefkasten DIESER Nova: eingestellt/eigene Cloud, sonst der aus einer angenommenen Einladung."""
        return self._server_cfg or self._server_ok(self._z["ich"].get("briefkasten"))

    def briefkasten_setzen(self, server: str) -> None:
        """Neuer eingestellter Briefkasten (Fenster/Einstellungen). Den Kontakten sagt es starten()/runde()."""
        with self._lock:
            self._server_cfg = self._server_ok(server)
            self._briefkasten_wechsel()
        self.wecken()

    def _briefkasten_wechsel(self) -> None:
        """Unter Sperre: hat sich der eigene Briefkasten geaendert? Dann allen Kontakten Postfach + Briefkasten neu
        sagen und den alten noch ALT_LESEN_S mitlesen (dorthin schicken die Kontakte, bis sie es wissen)."""
        ich = self._z["ich"]
        alt, neu = str(ich.get("server_gemeldet") or ""), self.server
        if not neu or alt == neu:
            return
        if alt:
            pf = ich["postfach"]
            if pf in self._z["abruf"]:
                self._z["abruf"][f"{pf}@{alt}"] = dict(self._z["abruf"][pf])
            liste = [x for x in (ich.get("alte_server") or []) if isinstance(x, dict) and x.get("server") != neu]
            liste.append({"server": alt, "bis": self._uhr() + ALT_LESEN_S})
            ich["alte_server"] = liste[-5:]
            for cid in list(self._z["kontakte"]):
                try:
                    self._verschicken(cid, {"art": "hallo", **self._hallo()})
                except ValueError:
                    pass
        ich["server_gemeldet"] = neu
        self._speichern()

    def _kasten(self, server: str | None = None):
        if self._fest is not None:
            return self._fest
        s = server or self.server
        if not s:
            raise OSError("Kein Briefkasten eingerichtet")
        if s not in self._kaesten:
            self._kaesten[s] = NtfyBriefkasten(s)
        return self._kaesten[s]

    def _melde(self, art: str, **kw) -> None:
        if self._ereignis is not None:
            try:
                self._ereignis({"type": "familie", "art": art, **kw})
            except Exception:  # noqa: BLE001
                logger.debug("Familie: Ereignis ging nicht", exc_info=True)

    def _info(self) -> dict:
        return {"v": PROTOKOLL, "name": self.name, "postfach": self._z["ich"]["postfach"], "server": self.server,
                "version": self.version, "kann": list(KANN)}

    def anzeigename(self, cid: str) -> str:
        k = self._z["kontakte"].get(cid) or {}
        return str(k.get("eigener_name") or k.get("name") or "Nova")[:40]

    def finden(self, name: str) -> str:
        """Kontakt-Kennung zu einem Namen (genau, sonst Teil davon). ValueError, wenn keiner passt."""
        n = str(name or "").strip().lower()
        with self._lock:
            ks = self._z["kontakte"]
            genau = [c for c in ks if n in (self.anzeigename(c).lower(), str(ks[c].get("name", "")).lower())]
            teil = [c for c in ks if n and (n in self.anzeigename(c).lower() or n in str(ks[c].get("name", "")).lower())]
        treffer = genau or teil
        if not treffer:
            raise ValueError(f"Mit \u201e{name}\u201c ist diese Nova nicht verbunden.")
        return treffer[0]

    # ------------------------------------------------------------------ Einladen (A) / Beitreten (B)
    def einladen(self) -> dict:
        with self._lock:
            jetzt = self._uhr()
            if not self.server:
                raise ValueError("Noch kein Briefkasten eingerichtet \u2013 trag oben die Adresse deiner Cloud-Nova ein "
                                 "(oder nimm die Einladung von jemandem an, der schon einen hat).")
            self._aufraeumen(jetzt)
            if len(self._z["einladungen"]) >= MAX_EINLADUNGEN:
                raise ValueError("Schon 3 offene Einladungen \u2013 erst eine abbrechen.")
            if len(self._z["kontakte"]) >= MAX_KONTAKTE:
                raise ValueError(f"Schon {MAX_KONTAKTE} Verbindungen \u2013 mehr gehen nicht.")
            while True:
                platz, pw = code_lesen(neuer_einladungscode())
                if platz not in self._z["einladungen"]:
                    break
            self._z["einladungen"][platz] = {"pw": pw, "erstellt": jetzt, "versuche": 0, "sitzungen": {},
                                             "server": self.server}
            self._z["abruf"][treffpunkt(platz)] = {"seit": int(jetzt) - 5, "ids": []}
            self._speichern()
        self.wecken()
        code = code_anzeige(platz, pw)
        return {"ok": True, "code": code, "einladung": f"{code} @ {briefkasten_kurz(self.server)}",
                "bis": jetzt + EINLADUNG_GUELTIG_S}

    def einladung_abbrechen(self, code: str) -> None:
        platz = "".join(c for c in str(code or "") if c.isdigit())[:4]
        with self._lock:
            if self._z["einladungen"].pop(platz, None) is not None:
                self._z["abruf"].pop(treffpunkt(platz), None)
                self._speichern()

    def beitreten(self, code: str) -> dict:
        platz, pw, server = einladung_lesen(code)
        server = server or self.server
        if not server:
            raise ValueError("Zu der Einladung geh\u00f6rt ein Briefkasten \u2013 bitte alles eingeben, was die andere "
                             "Person bekommen hat, z. B. 4821-3307-9516 @ nova-ab12.")
        with self._lock:
            if platz in self._z["einladungen"] and self._z["einladungen"][platz]["pw"] == pw:
                raise ValueError("Das ist dein eigener Einladungscode \u2013 den tippt die ANDERE Person bei sich ein.")
            if len(self._z["kontakte"]) >= MAX_KONTAKTE:
                raise ValueError(f"Schon {MAX_KONTAKTE} Verbindungen \u2013 mehr gehen nicht.")
        w = familien_w(platz, pw)
        x, t = spake_start(w, "a")
        sitzung = secrets.token_hex(8)
        treff = treffpunkt(platz)
        jetzt = self._uhr()
        k1 = {"typ": "k1", "v": PROTOKOLL, "sitzung": sitzung, "id": self.id, "t": _zahl(t)}
        try:
            self._kasten(server).einwerfen(treff, json.dumps(k1, separators=(",", ":")))
        except (OSError, ValueError) as exc:
            raise ValueError(f"Der Briefkasten ist gerade nicht erreichbar \u2013 Internet da? ({exc})"[:200]) from exc
        with self._lock:
            self._beitritt = {"phase": "k1", "w": w, "x": x, "t": t, "sitzung": sitzung, "treff": treff,
                              "seit": jetzt, "fehler": "", "server": server}
            self._z["abruf"][treff] = {"seit": int(jetzt) - 5, "ids": []}
        self.wecken()
        return {"ok": True, "hinweis": "Code angekommen \u2013 jetzt meldet sich die andere Nova (sie muss "
                                       "eingeschaltet sein). Das kann ein paar Sekunden dauern."}

    def beitritt_abbrechen(self) -> None:
        with self._lock:
            self._beitritt = None

    def _kontakt_anlegen(self, cid: str, info: dict, kk: bytes) -> str:
        postfach = str(info.get("postfach") or "")
        if not _THEMA.match(postfach) or not cid or cid == self.id:
            raise PermissionError("Postfach fehlt")
        try:
            server = pruefe_server(info.get("server") or NTFY)
        except ValueError as exc:
            raise PermissionError("Briefkasten fehlt") from exc
        alt = self._z["kontakte"].get(cid) or {}
        jetzt = self._uhr()
        self._z["kontakte"][cid] = {
            "name": _text(info.get("name") or "Nova", 40), "eigener_name": alt.get("eigener_name", ""),
            "postfach": postfach, "server": server, "schluessel": kk.hex(),
            "version": _text(info.get("version"), 20), "kann": [_text(x, 20) for x in (info.get("kann") or [])][:30],
            "rechte": dict(alt.get("rechte") or RECHTE_STANDARD), "seit": jetzt, "zuletzt": jetzt}
        self._z["verlauf"].setdefault(cid, [])
        return self._z["kontakte"][cid]["name"]

    def _treff_einladung(self, platz: str, inv: dict, treff: str, d: dict) -> None:
        """A: Nachricht am Treffpunkt einer eigenen Einladung (unter Sperre)."""
        typ, sitzung = d.get("typ"), str(d.get("sitzung") or "")[:32]
        jetzt = self._uhr()
        if typ == "k1" and sitzung:
            alt = inv["sitzungen"].get(sitzung)
            if alt is not None:                         # doppelt angekommen: gleiche Antwort noch einmal
                self._raus.append((inv.get("server") or self.server, treff, alt["k2"]))
                return
            jid = str(d.get("id") or "")[:32]
            if not jid or jid == self.id or inv["versuche"] >= EINLADUNG_VERSUCHE:
                return
            try:
                t = _element(d.get("t"))
            except PermissionError:
                return
            inv["versuche"] += 1
            w = familien_w(platz, inv["pw"])
            y, s = spake_start(w, "b")
            k = spake_schluessel(w, y, t, "b", jid, self.id, t, s)
            k2 = json.dumps({"typ": "k2", "v": PROTOKOLL, "sitzung": sitzung, "id": self.id, "s": _zahl(s),
                             "beweis": beweis(k, "b"),
                             "paket": versiegeln(_hkdf(k, b"familie"), self._info(), jetzt)}, separators=(",", ":"))
            inv["sitzungen"][sitzung] = {"jid": jid, "k": k.hex(), "zeit": jetzt, "k2": k2}
            self._raus.append((inv.get("server") or self.server, treff, k2))
            self._speichern()
        elif typ == "k3" and sitzung in inv["sitzungen"]:
            s = inv["sitzungen"][sitzung]
            k = bytes.fromhex(s["k"])
            if not hmac.compare_digest(str(d.get("beweis") or ""), beweis(k, "a")):
                return                                  # falscher Code: B hat das schon bei k2 gemerkt
            kk = _hkdf(k, b"familie")
            try:
                info = oeffnen(kk, d.get("paket") or {}, jetzt, fenster=PAKET_GUELTIG_S)
                name = self._kontakt_anlegen(s["jid"], info, kk)
            except PermissionError:
                return
            k4 = json.dumps({"typ": "k4", "sitzung": sitzung, "beweis": beweis(k, "fertig")}, separators=(",", ":"))
            self._z["einladungen"].pop(platz, None)
            self._z["fertig"][sitzung] = {"treff": treff, "k4": k4, "zeit": jetzt,
                                          "server": inv.get("server") or self.server}
            self._raus.append((inv.get("server") or self.server, treff, k4))
            self._speichern()
            self._melde("verbunden", id=s["jid"], name=name)

    def _treff_beitritt(self, d: dict) -> None:
        """B: Antwort von A am Treffpunkt (unter Sperre)."""
        b = self._beitritt
        if not b or str(d.get("sitzung") or "") != b["sitzung"]:
            return
        jetzt = self._uhr()
        if d.get("typ") == "k2" and b["phase"] == "k1":
            iid = str(d.get("id") or "")[:32]
            try:
                s = _element(d.get("s"))
            except PermissionError:
                return
            k = spake_schluessel(b["w"], b["x"], s, "a", self.id, iid, b["t"], s)
            if not iid or not hmac.compare_digest(str(d.get("beweis") or ""), beweis(k, "b")):
                b.update(phase="fehler", fehler="Der Code stimmt nicht (oder er ist abgelaufen). Bitte die andere "
                                                "Person um einen neuen Code.")
                self._melde("beitritt_fehler")
                return
            kk = _hkdf(k, b"familie")
            try:
                info = oeffnen(kk, d.get("paket") or {}, jetzt, fenster=PAKET_GUELTIG_S)
            except PermissionError:
                return
            if not self.server:                     # noch kein eigener Briefkasten: den der Familie uebernehmen
                self._z["ich"]["briefkasten"] = b["server"]
                self._z["ich"]["server_gemeldet"] = b["server"]
            k3 = json.dumps({"typ": "k3", "v": PROTOKOLL, "sitzung": b["sitzung"], "id": self.id,
                             "beweis": beweis(k, "a"), "paket": versiegeln(kk, self._info(), jetzt)},
                            separators=(",", ":"))
            b.update(phase="k3", k=k, iid=iid, info=info, k3=k3, k3_seit=jetzt, k3_zuletzt=jetzt,
                     name=_text(info.get("name") or "Nova", 40))
            self._raus.append((b["server"], b["treff"], k3))
        elif d.get("typ") == "k4" and b["phase"] == "k3":
            if not hmac.compare_digest(str(d.get("beweis") or ""), beweis(b["k"], "fertig")):
                return
            try:
                name = self._kontakt_anlegen(b["iid"], b["info"], _hkdf(b["k"], b"familie"))
            except PermissionError:
                b.update(phase="fehler", fehler="Die andere Nova hat kein Postfach geschickt.")
                return
            self._z["abruf"].pop(b["treff"], None)
            self._speichern()
            self._beitritt = {"phase": "fertig", "name": name, "seit": jetzt}
            self._melde("verbunden", id=b["iid"], name=name)

    # ------------------------------------------------------------------ Senden
    def _zerlegen(self, env: str) -> list[str]:
        if len(env.encode("utf-8")) <= MAX_STUECK:
            return [env]
        gid = secrets.token_hex(6)
        teile = [env[i:i + 2400] for i in range(0, len(env), 2400)]
        if len(teile) > MAX_STUECKE:
            raise ValueError("Das ist zu lang f\u00fcr eine Nachricht.")
        return [json.dumps({"nf": PROTOKOLL, "von": self.id, "gid": gid, "teil": i, "teile": len(teile), "d": t},
                           separators=(",", ":")) for i, t in enumerate(teile)]

    def _verschicken(self, cid: str, daten: dict, quittieren: bool = True, kurz: str = "") -> str:
        """Unter Sperre: versiegeln und in den Ausgang legen (quittieren) bzw. gleich einwerfen lassen."""
        k = self._z["kontakte"].get(cid)
        if not k:
            raise ValueError("Mit dieser Person ist diese Nova nicht (mehr) verbunden.")
        jetzt = self._uhr()
        daten = dict(daten, v=PROTOKOLL)
        daten.setdefault("mid", secrets.token_hex(8))
        paket = versiegeln(bytes.fromhex(k["schluessel"]), daten, jetzt)
        texte = self._zerlegen(json.dumps({"nf": PROTOKOLL, "von": self.id, "paket": paket}, separators=(",", ":")))
        if quittieren:
            self._z["ausgang"].append({"mid": daten["mid"], "an": cid, "texte": texte, "erstellt": jetzt,
                                       "gesendet": 0, "naechst": 0, "fehlschlaege": 0, "art": daten.get("art"),
                                       "kurz": kurz[:120]})
        else:
            for t in texte:
                self._raus.append((k["server"], k["postfach"], t))
        return daten["mid"]

    def _verlauf(self, cid: str, rein: bool, art: str, text: str, mid: str, status: str = "", **extra) -> None:
        liste = self._z["verlauf"].setdefault(cid, [])
        liste.append({"zeit": self._uhr(), "rein": rein, "art": art, "text": str(text)[:4000], "mid": mid,
                      "status": status, **extra})
        del liste[:-MAX_VERLAUF]

    def _verlauf_setzen(self, cid: str, mid: str, rein: bool, **neu) -> dict | None:
        for e in reversed(self._z["verlauf"].get(cid, [])):
            if e.get("mid") == mid and e.get("rein") == rein:
                e.update(neu)
                return e
        return None

    def _senden_mit_verlauf(self, cid: str, daten: dict, anzeige: str) -> str:
        with self._lock:
            mid = self._verschicken(cid, daten, kurz=anzeige)
            self._verlauf(cid, False, daten["art"], anzeige, mid, "unterwegs")
            self._speichern()
        self.wecken()
        return mid

    def nachricht_senden(self, cid: str, text: str) -> str:
        text = str(text or "").strip()[:4000]
        if not text:
            raise ValueError("Was m\u00f6chtest du schreiben?")
        return self._senden_mit_verlauf(cid, {"art": "nachricht", "text": text}, text)

    def erinnerung_senden(self, cid: str, wann: str, text: str, wiederholen: str = "") -> str:
        from . import zeitplan as Z

        text = _text(text, 500)
        if not text:
            raise ValueError("Woran soll erinnert werden?")
        wdh = str(wiederholen or "").strip().lower()
        if wdh not in Z.WIEDERHOLUNGEN:
            raise ValueError("Wiederholen geht: taeglich, werktags, woechentlich (oder leer = einmal).")
        try:
            ziel = Z.zeit_verstehen(wann)
        except Z.ZeitplanFehler as exc:
            raise ValueError(str(exc)) from exc
        stempel = ziel.strftime("%Y-%m-%d %H:%M")
        anzeige = f"{ziel:%d.%m. %H:%M}{', ' + wdh if wdh else ''}: {text}"
        return self._senden_mit_verlauf(cid, {"art": "erinnerung", "wann": stempel, "text": text,
                                              "wiederholen": wdh}, anzeige)

    def auftrag_senden(self, cid: str, text: str) -> str:
        text = str(text or "").strip()[:2000]
        if not text:
            raise ValueError("Was soll die andere Nova tun?")
        return self._senden_mit_verlauf(cid, {"art": "auftrag", "text": text}, text)

    def pruefen(self, cid: str) -> None:
        with self._lock:
            self._verschicken(cid, {"art": "hallo", "frage": True, **self._hallo()}, quittieren=False)
        self.wecken()

    def _hallo(self) -> dict:
        return {"name": self.name, "version": self.version, "kann": list(KANN),
                "postfach": self._z["ich"]["postfach"], "server": self.server}

    def antworten(self, cid: str, zu: str, status: str, text: str) -> None:
        """Antwort auf eine Bitte (auch spaeter aus dem Controller, wenn ein Auftrag fertig ist)."""
        with self._lock:
            if cid not in self._z["kontakte"]:
                return
            sauber = schwaerzen(text)[:3000]
            self._verschicken(cid, {"art": "antwort", "zu": str(zu)[:32], "status": str(status)[:20],
                                    "text": sauber}, kurz=f"Antwort: {sauber[:80]}")
            self._verlauf_setzen(cid, zu, True, status=status, antwort=sauber[:600])
            self._speichern()
        self.wecken()

    # ------------------------------------------------------------------ Verwalten (nur der Mensch, im Fenster)
    def rechte_setzen(self, cid: str, art: str, stufe: str) -> None:
        if art not in RECHTE_STANDARD or stufe not in STUFEN:
            raise ValueError("Unbekanntes Recht.")
        with self._lock:
            k = self._z["kontakte"].get(cid)
            if not k:
                raise ValueError("Unbekannte Verbindung.")
            k.setdefault("rechte", dict(RECHTE_STANDARD))[art] = stufe
            self._speichern()

    def umbenennen(self, cid: str, name: str) -> None:
        with self._lock:
            k = self._z["kontakte"].get(cid)
            if not k:
                raise ValueError("Unbekannte Verbindung.")
            k["eigener_name"] = _text(name, 40)
            self._speichern()

    def trennen(self, cid: str) -> None:
        with self._lock:
            if cid not in self._z["kontakte"]:
                return
            try:
                self._verschicken(cid, {"art": "tschuess"}, quittieren=False)
            except ValueError:
                pass
            self._kontakt_weg(cid)
            self._speichern()
        self.wecken()

    def _kontakt_weg(self, cid: str) -> None:
        self._z["kontakte"].pop(cid, None)
        self._z["verlauf"].pop(cid, None)
        self._z["ausgang"] = [e for e in self._z["ausgang"] if e.get("an") != cid]
        self._z["anfragen"] = [a for a in self._z["anfragen"] if a.get("kontakt") != cid]

    def entscheiden(self, aid: str, ja: bool, immer: bool = False) -> dict:
        with self._lock:
            a = next((x for x in self._z["anfragen"] if x.get("id") == aid), None)
            if a is None:
                raise ValueError("Diese Anfrage gibt es nicht mehr.")
            self._z["anfragen"].remove(a)
            cid = a["kontakt"]
            if cid not in self._z["kontakte"]:
                self._speichern()
                return {"ok": True}
            if not ja:
                self._speichern()
                self.antworten(cid, a["mid"], "abgelehnt", f"{self.name} m\u00f6chte das gerade nicht.")
                return {"ok": True, "hinweis": "Abgelehnt \u2013 die andere Person bekommt Bescheid."}
            if immer:
                self._z["kontakte"][cid].setdefault("rechte", dict(RECHTE_STANDARD))[a["art"]] = "erlaubt"
            self._speichern()
        if a["art"] == "erinnerung":
            return self._erinnerung_eintragen(cid, a)
        self._auftrag_starten(cid, a["text"], a["mid"], freigegeben=True)
        return {"ok": True, "hinweis": "Freigegeben \u2013 Nova k\u00fcmmert sich darum."}

    # ------------------------------------------------------------------ Eingang
    def _rein_erlaubt(self, cid: str) -> bool:
        jetzt = self._uhr()
        liste = [t for t in self._rein.get(cid, []) if jetzt - t < 3600]
        if len(liste) >= MAX_REIN_PRO_STUNDE:
            self._rein[cid] = liste
            return False
        liste.append(jetzt)
        self._rein[cid] = liste
        return True

    def _postfach_rein(self, text: str) -> None:
        try:
            env = json.loads(text)
        except ValueError:
            return
        if not isinstance(env, dict):
            return
        if "gid" in env:                                # Teil einer langen Nachricht
            von, gid = str(env.get("von") or "")[:32], str(env.get("gid") or "")[:16]
            try:
                teil, teile = int(env.get("teil")), int(env.get("teile"))
            except (TypeError, ValueError):
                return
            if von not in self._z["kontakte"] or not 0 <= teil < teile <= MAX_STUECKE:
                return
            puffer = self._stuecke.setdefault((von, gid), {"teile": teile, "d": {}, "zeit": self._uhr()})
            puffer["d"][teil] = str(env.get("d") or "")
            if len(puffer["d"]) < puffer["teile"]:
                return
            self._stuecke.pop((von, gid), None)
            try:
                env = json.loads("".join(puffer["d"][i] for i in range(puffer["teile"])))
            except (ValueError, KeyError):
                return
            if not isinstance(env, dict):
                return
        self._paket_rein(env)

    def _paket_rein(self, env: dict) -> None:
        von = str(env.get("von") or "")[:32]
        k = self._z["kontakte"].get(von)
        paket = env.get("paket")
        if not k or not isinstance(paket, dict) or not self._rein_erlaubt(von):
            return
        jetzt = self._uhr()
        try:
            d = oeffnen(bytes.fromhex(k["schluessel"]), paket, jetzt, fenster=PAKET_GUELTIG_S)
            if int(paket.get("zeit") or 0) > jetzt + 86400:
                return
        except (PermissionError, ValueError):
            return
        if not isinstance(d, dict):
            return
        nonce = str(paket.get("nonce") or "")
        art = str(d.get("art") or "")
        mid = str(d.get("mid") or nonce)[:32]
        k["zuletzt"] = jetzt
        if art not in ("quittung", "tschuess"):
            self._verschicken(von, {"art": "quittung", "zu": mid}, quittieren=False)
        if nonce in self._z["gesehen"]:
            return
        self._z["gesehen"][nonce] = jetzt
        self._bearbeiten(von, k, art, d, mid)

    def _bearbeiten(self, cid: str, k: dict, art: str, d: dict, mid: str) -> None:
        name = self.anzeigename(cid)
        if art == "quittung":
            zu = str(d.get("zu") or "")
            self._z["ausgang"] = [e for e in self._z["ausgang"] if e.get("mid") != zu]
            e = self._verlauf_setzen(cid, zu, False)
            if e is not None and e.get("status") == "unterwegs":
                e["status"] = "zugestellt"
            self._melde("zugestellt", id=cid)
            return
        if art == "hallo":
            k.update(name=_text(d.get("name") or k.get("name"), 40), version=_text(d.get("version"), 20),
                     kann=[_text(x, 20) for x in (d.get("kann") or [])][:30])
            server, postfach = self._server_ok(d.get("server")), str(d.get("postfach") or "")
            if server and _THEMA.match(postfach):    # die andere Nova ist umgezogen (anderer Briefkasten)
                k.update(server=server, postfach=postfach)
            if d.get("frage"):
                self._verschicken(cid, {"art": "hallo", **self._hallo()}, quittieren=False)
            self._melde("hallo", id=cid, name=name, version=k["version"])
            return
        if art == "tschuess":
            self._kontakt_weg(cid)
            self._melde("getrennt", id=cid, name=name)
            return
        if art == "nachricht":
            text = str(d.get("text") or "")[:4000]
            self._verlauf(cid, True, art, text, mid)
            self._melde("nachricht", id=cid, name=name, text=text)
            return
        if art == "antwort":
            zu, status = str(d.get("zu") or "")[:32], _text(d.get("status"), 20)
            text = str(d.get("text") or "")[:3000]
            e = self._verlauf_setzen(cid, zu, False, status=status, antwort=text[:600])
            self._melde("antwort", id=cid, name=name, status=status, text=text,
                        bitte=(e or {}).get("text", "")[:200], bitte_art=(e or {}).get("art", ""))
            return
        if art in ("erinnerung", "auftrag"):
            a = {"id": secrets.token_hex(4), "kontakt": cid, "art": art, "mid": mid, "zeit": self._uhr(),
                 "text": _text(d.get("text"), 500) if art == "erinnerung" else str(d.get("text") or "")[:2000],
                 "wann": _text(d.get("wann"), 20), "wiederholen": _text(d.get("wiederholen"), 20)}
            if not a["text"]:
                return
            anzeige = (f"{a['wann']}: {a['text']}" if art == "erinnerung" else a["text"])
            stufe = (k.get("rechte") or {}).get(art, RECHTE_STANDARD[art])
            self._verlauf(cid, True, art, anzeige, mid, stufe)
            if stufe == "aus":
                was = "Erinnerungen" if art == "erinnerung" else "Auftr\u00e4ge"
                self.antworten(cid, mid, "abgelehnt", f"{self.name} nimmt gerade keine {was} von dir an.")
                return
            if stufe == "nachfragen":
                if len(self._z["anfragen"]) >= MAX_ANFRAGEN:
                    self.antworten(cid, mid, "abgelehnt", "Zu viele offene Anfragen \u2013 bitte sp\u00e4ter.")
                    return
                self._z["anfragen"].append(a)
                self.antworten(cid, mid, "wartet", f"Wartet darauf, dass {self.name} es erlaubt.")
                self._melde("anfrage", id=cid, name=name, bitte_art=art, text=anzeige[:300])
                return
            if art == "erinnerung":
                self._erinnerung_eintragen(cid, a)
            else:
                self._auftrag_starten(cid, a["text"], mid, freigegeben=False)
            return
        self.antworten(cid, mid, "unbekannt", f"Diese Nova (Version {self.version or '?'}) kennt \u201e{art}\u201c "
                                              "noch nicht \u2013 nach einem /update klappt es.")

    def _erinnerung_eintragen(self, cid: str, a: dict) -> dict:
        name = self.anzeigename(cid)
        if self._erinnerung_fn is None:
            self.antworten(cid, a["mid"], "fehler", "Diese Nova kann gerade keine Erinnerungen eintragen.")
            return {"ok": False, "error": "Erinnerungen gehen hier nicht."}
        try:
            beschreibung = self._erinnerung_fn(name, a["wann"], a["text"], a.get("wiederholen", ""))
        except ValueError as exc:
            self.antworten(cid, a["mid"], "fehler", f"Nicht eingetragen: {exc}")
            return {"ok": False, "error": str(exc)}
        self.antworten(cid, a["mid"], "erledigt", f"Eingetragen bei {self.name}: {beschreibung}")
        self._melde("erinnerung", id=cid, name=name, text=f"{a['wann']}: {a['text']}")
        return {"ok": True, "hinweis": f"Erinnerung eingetragen: {beschreibung}"}

    def _auftrag_starten(self, cid: str, text: str, mid: str, freigegeben: bool) -> None:
        name = self.anzeigename(cid)
        if self._auftrag_fn is None:
            self.antworten(cid, mid, "fehler", "Diese Nova kann gerade keine Auftr\u00e4ge annehmen.")
            return
        try:
            self._auftrag_fn(cid, name, text, mid, freigegeben)
        except Exception as exc:  # noqa: BLE001
            self.antworten(cid, mid, "fehler", f"Ging nicht: {exc}"[:300])

    # ------------------------------------------------------------------ Runde (Abholen, Bearbeiten, Einwerfen)
    def _start_seit(self, thema: str) -> int:
        """Ab wann ein Thema gelesen wird, das noch nie abgeholt wurde: das eigene Postfach ab seiner Anlage (sonst
        ginge verloren, was zwischen Verbinden und erstem Abholen ankam), alles andere ab jetzt."""
        if thema == self._z["ich"].get("postfach"):
            return int(self._z["ich"].get("seit") or self._uhr()) - 5
        return int(self._uhr()) - 5

    def _abholen(self, server: str, thema: str, stand_schluessel: str = "") -> list[dict]:
        """Neue Nachrichten eines Themas (ausserhalb der Sperre aufrufen). stand_schluessel: eigener Abruf-Stand
        (z.B. das eigene Postfach im ALTEN Briefkasten)."""
        k = stand_schluessel or thema
        with self._lock:
            stand = dict(self._z["abruf"].get(k) or {"seit": self._start_seit(thema), "ids": []})
        neu = self._kasten(server).abholen(thema, max(0, int(stand.get("seit", 0)) - 1))
        with self._lock:
            stand = self._z["abruf"].setdefault(k, {"seit": self._start_seit(thema), "ids": []})
            bekannt = set(stand.get("ids") or [])
            frisch = [m for m in neu if m.get("id") not in bekannt]
            if frisch:
                stand["seit"] = max([int(stand.get("seit", 0))] + [int(m.get("zeit") or 0) for m in frisch])
                ids = list(stand.get("ids") or []) + [m["id"] for m in frisch if m.get("id")]
                stand["ids"] = ids[-200:]
        return frisch

    def _themen(self, jetzt: float, alles: bool) -> list[tuple[str, str, str, str]]:
        """(art, thema, schluessel, briefkasten) - was diese Runde abgeholt wird."""
        themen = []
        pf = self._z["ich"]["postfach"]
        if self._z["kontakte"] and self.server:
            themen.append(("postfach", pf, "", self.server))
        for x in self._z["ich"].get("alte_server") or []:
            if isinstance(x, dict) and x.get("server") and x["server"] != self.server and jetzt < x.get("bis", 0):
                themen.append(("postfach", pf, f"{pf}@{x['server']}", x["server"]))
        for platz, e in self._z["einladungen"].items():
            t = treffpunkt(platz)
            abstand = 0.0 if self._einladung_eilig(e, jetzt) else \
                TREFF_FRISCH_S if jetzt - e["erstellt"] < FRISCH_S else TREFF_ABRUF_S
            if alles or jetzt - self._letzter_abruf.get(t, 0) >= abstand:
                themen.append(("einladung", t, platz, e.get("server") or self.server))
        for sitzung, f in self._z["fertig"].items():
            abstand = 0.0 if jetzt - f["zeit"] < EILIG_S else TREFF_ABRUF_S
            if alles or jetzt - self._letzter_abruf.get(f["treff"], 0) >= abstand:
                themen.append(("fertig", f["treff"], sitzung, f.get("server") or self.server))
        b = self._beitritt
        if b and b.get("phase") in ("k1", "k3"):
            themen.append(("beitritt", b["treff"], "", b["server"]))
        return [t for t in themen if t[3]]

    def _neu_einwerfen_s(self, cid: str) -> float:
        server = (self._z["kontakte"].get(cid) or {}).get("server", "")
        return NEU_EINWERFEN_S if ist_ntfy(server) else NEU_EINWERFEN_EIGEN_S

    @staticmethod
    def _einladung_eilig(e: dict, jetzt: float) -> bool:
        return any(jetzt - s.get("zeit", 0) < EILIG_S for s in (e.get("sitzungen") or {}).values())

    def _eilig(self, jetzt: float) -> bool:
        """Laeuft gerade eine Kopplung? Dann alle paar Sekunden statt alle 15 s nachsehen."""
        b = self._beitritt
        if b and b.get("phase") in ("k1", "k3") and jetzt - b.get("seit", 0) < EILIG_S:
            return True
        with self._lock:
            return any(self._einladung_eilig(e, jetzt) for e in self._z["einladungen"].values()) or \
                any(jetzt - f["zeit"] < 60 for f in self._z["fertig"].values())

    def runde(self, alles: bool = False) -> None:
        jetzt = self._uhr()
        with self._lock:
            self._aufraeumen(jetzt)
            themen = self._themen(jetzt, alles)
        fehler = ""
        for art, thema, schluessel, server in themen:
            try:
                nachrichten = self._abholen(server, thema, schluessel if art == "postfach" else "")
            except Exception as exc:  # noqa: BLE001 - Netz weg: naechste Runde (andere Briefkaesten trotzdem)
                fehler = f"Briefkasten nicht erreichbar ({exc})"[:160]
                continue
            self._letzter_abruf[thema] = jetzt
            with self._lock:
                for m in nachrichten:
                    if art == "postfach":
                        self._postfach_rein(m["text"])
                        continue
                    try:
                        d = json.loads(m["text"])
                    except ValueError:
                        continue
                    if not isinstance(d, dict):
                        continue
                    if art == "einladung" and schluessel in self._z["einladungen"]:
                        self._treff_einladung(schluessel, self._z["einladungen"][schluessel], thema, d)
                    elif art == "fertig" and d.get("typ") == "k3":
                        f = self._z["fertig"].get(schluessel)
                        if f and str(d.get("sitzung") or "") == schluessel:
                            self._raus.append((server, thema, f["k4"]))
                    elif art == "beitritt":
                        self._treff_beitritt(d)
        with self._lock:
            b = self._beitritt
            if b and b.get("phase") == "k3" and jetzt - b["k3_zuletzt"] >= K3_WIEDERHOLEN_S:
                b["k3_zuletzt"] = jetzt
                self._raus.append((b["server"], b["treff"], b["k3"]))
            raus, self._raus = self._raus, []
            faellig = [e for e in self._z["ausgang"] if e.get("an") in self._z["kontakte"] and (
                (not e["gesendet"] and jetzt >= e.get("naechst", 0)) or
                (e["gesendet"] and jetzt - e["gesendet"] >= self._neu_einwerfen_s(e["an"])))]
            ziele = {e["mid"]: (self._z["kontakte"][e["an"]]["server"], self._z["kontakte"][e["an"]]["postfach"])
                     for e in faellig}
        for server, thema, text in raus:
            try:
                self._kasten(server).einwerfen(thema, text)
            except Exception as exc:  # noqa: BLE001
                fehler = f"Briefkasten nicht erreichbar ({exc})"[:160]
        for e in faellig:
            server, thema = ziele[e["mid"]]
            try:
                for t in e["texte"]:
                    self._kasten(server).einwerfen(thema, t)
                ok = True
            except Exception as exc:  # noqa: BLE001
                fehler, ok = f"Briefkasten nicht erreichbar ({exc})"[:160], False
            with self._lock:
                if ok:
                    e.update(gesendet=jetzt, fehlschlaege=0)
                else:
                    e["fehlschlaege"] = e.get("fehlschlaege", 0) + 1
                    e["naechst"] = jetzt + min(600, 15 * 2 ** min(6, e["fehlschlaege"]))
        with self._lock:
            self.fehler = fehler
            self._speichern()

    def _aufraeumen(self, jetzt: float) -> None:
        z = self._z
        for platz in [p for p, e in z["einladungen"].items() if jetzt - e["erstellt"] > EINLADUNG_GUELTIG_S
                      or e["versuche"] >= EINLADUNG_VERSUCHE and not e["sitzungen"]]:
            z["einladungen"].pop(platz, None)
            z["abruf"].pop(treffpunkt(platz), None)
        for sitzung in [s for s, f in z["fertig"].items() if jetzt - f["zeit"] > FERTIG_HALTEN_S]:
            z["abruf"].pop(z["fertig"].pop(sitzung)["treff"], None)
        b = self._beitritt
        if b and ((b["phase"] == "k1" and jetzt - b["seit"] > BEITRITT_GUELTIG_S) or
                  (b["phase"] == "k3" and jetzt - b["k3_seit"] > K3_GUELTIG_S)):
            b.update(phase="fehler", fehler="Die andere Nova hat sich nicht gemeldet \u2013 bitte den Code neu "
                                            "eingeben (oder um einen neuen bitten).")
        if b and b["phase"] in ("fehler", "fertig"):
            if b.get("treff"):
                z["abruf"].pop(b["treff"], None)
            if jetzt - b.get("seit", jetzt) > BEITRITT_GUELTIG_S + 3600:
                self._beitritt = None
        for nonce in [n for n, t in z["gesehen"].items() if jetzt - t > PAKET_GUELTIG_S + 86400]:
            z["gesehen"].pop(nonce, None)
        for (von, gid) in [s for s, p in self._stuecke.items() if jetzt - p["zeit"] > 2 * 86400]:
            self._stuecke.pop((von, gid), None)
        for e in [e for e in z["ausgang"] if jetzt - e["erstellt"] > ZUSTELLEN_S]:
            z["ausgang"].remove(e)
            v = self._verlauf_setzen(e["an"], e["mid"], False)
            if v is not None and v.get("status") == "unterwegs":
                v["status"] = "nicht zugestellt"
            if e.get("art") != "hallo":
                self._melde("nicht_zugestellt", id=e["an"], name=self.anzeigename(e["an"]), text=e.get("kurz", ""))

    # ------------------------------------------------------------------ Start/Stopp
    def starten(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        with self._lock:
            self._briefkasten_wechsel()
            alt = self._z["ich"].get("version_gemeldet")
            if self.version and alt != self.version:
                for cid in list(self._z["kontakte"]):
                    try:
                        self._verschicken(cid, {"art": "hallo", **self._hallo()}, quittieren=False)
                    except ValueError:
                        pass
                self._z["ich"]["version_gemeldet"] = self.version
                self._speichern()
        self._thread = threading.Thread(target=self._schleife, name="familie", daemon=True)
        self._thread.start()

    def stoppen(self) -> None:
        self._stop.set()
        self._wecker.set()

    def wecken(self) -> None:
        self._alles = True
        self._wecker.set()

    @property
    def laeuft(self) -> bool:
        return self._thread is not None and self._thread.is_alive() and not self._stop.is_set()

    def _schleife(self) -> None:
        while not self._stop.is_set():
            alles, self._alles = self._alles, False
            try:
                with self._lock:
                    leer = not (self._z["kontakte"] or self._z["einladungen"] or self._z["fertig"] or
                                self._beitritt or self._z["ausgang"] or self._raus)
                if not leer:
                    self.runde(alles=alles)
            except Exception:  # noqa: BLE001 - die Familien-Verbindung darf Nova nie stoppen
                logger.exception("Familien-Verbindung")
            self._wecker.wait(SCHNELL_S if self._eilig(self._uhr()) else RUNDE_S)
            self._wecker.clear()

    # ------------------------------------------------------------------ Anzeige
    def zustand(self) -> dict:
        with self._lock:
            z = self._z
            jetzt = self._uhr()
            b = self._beitritt
            unterwegs: dict[str, int] = {}
            for e in z["ausgang"]:
                unterwegs[e["an"]] = unterwegs.get(e["an"], 0) + 1
            return {
                "ok": True, "id": self.id, "name": self.name, "server": self.server, "laeuft": self.laeuft,
                "fehler": self.fehler, "briefkasten": briefkasten_kurz(self.server),
                "briefkasten_eingestellt": bool(self._server_cfg), "ntfy": ist_ntfy(self.server),
                "einladungen": [{"code": code_anzeige(p, e["pw"]), "bis": e["erstellt"] + EINLADUNG_GUELTIG_S,
                                 "einladung": f"{code_anzeige(p, e['pw'])} @ "
                                              f"{briefkasten_kurz(e.get('server') or self.server)}",
                                 "versuche": e["versuche"]} for p, e in z["einladungen"].items()],
                "beitritt": None if not b else {"phase": b["phase"], "fehler": b.get("fehler", ""),
                                                "name": b.get("name", ""), "seit": b.get("seit", jetzt)},
                "kontakte": [{"id": c, "name": self.anzeigename(c), "ihr_name": k.get("name", ""),
                              "version": k.get("version", ""), "kann": k.get("kann", []),
                              "rechte": dict(RECHTE_STANDARD, **(k.get("rechte") or {})), "seit": k.get("seit", 0),
                              "zuletzt": k.get("zuletzt", 0), "unterwegs": unterwegs.get(c, 0)}
                             for c, k in sorted(z["kontakte"].items(), key=lambda x: self.anzeigename(x[0]).lower())],
                "anfragen": [{"id": a["id"], "kontakt": a["kontakt"], "name": self.anzeigename(a["kontakt"]),
                              "art": a["art"], "text": a["text"], "wann": a.get("wann", ""),
                              "wiederholen": a.get("wiederholen", ""), "zeit": a["zeit"]} for a in z["anfragen"]],
                "verlauf": {c: [dict(e) for e in liste[-40:]] for c, liste in z["verlauf"].items()},
            }
