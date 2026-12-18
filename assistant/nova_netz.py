"""Nova-Netz: mehrere Novas (PCs, USB-Stick, Handy mit Nova, Server) finden sich im WLAN, koppeln sich per Code,
teilen das Gedaechtnis und schicken sich Auftraege (Owner-Wunsch 17.12.2026).

Owner: "eine Nova-Version auf mehreren PCs, die dasselbe Gedaechtnis hat und sich vernetzen kann, uebers Internet
oder WLAN ... auf einem dritten PC treffen sich beide und koordinieren ... mit saemtlicher Hardware, ein ganzes
Nova-Netzwerk ... im WLAN erkennen, dass dort Nova laeuft, dann einen Authentifizierungscode eingeben, so eine Art
Party." - Eigenbau, ohne Zusatzpakete.

Aufbau (nur im eigenen Netz - Anfragen von oeffentlichen Adressen werden immer abgewiesen):
  * Erkennen: jede sichtbare Nova ruft alle 5 s per UDP-Rundruf (Port 8768) "Hier bin ich" (Kennung, Name, Art,
    Version, Port) - kein Geheimnis darin. Andere Novas sammeln das in "gesehen".
  * Koppeln mit SPAKE2 (passwortgestuetzter Schluesseltausch, RFC 9382 - hier ueber der 2048-Bit-Gruppe aus RFC 3526):
      1. A (wo der Mensch "Koppeln" drueckt) -> B: "ich will koppeln". B wuerfelt einen 6-stelligen Code, ZEIGT ihn
         und schickt S = g^y * N^w (w aus dem Code).
      2. Der Mensch tippt den Code bei A ein. A schickt T = g^x * M^w und einen Beweis HMAC(K, "A").
      3. B rechnet K aus, prueft den Beweis (falscher Code: nach 3 Versuchen ist der Code verbrannt) und antwortet mit
         HMAC(K, "B") - A prueft das. Beide merken sich einen aus K abgeleiteten Schluessel.
    Wer mithoert oder sich dazwischen schaltet, lernt nichts ueber den Code und hat pro Versuch genau EINEN Rateversuch
    (1 : 1 000 000); wer den Bildschirm von B nicht sieht, kann sich nicht still ankoppeln.
  * Danach ist jede Nachricht verschluesselt (HMAC-SHA256 im Zaehlermodus) und signiert (HMAC-SHA256), mit Zeit und
    Einmal-Wert gegen Wiederholung. Schluessel liegen in data/netz/partner.json (am PC mit Windows-DPAPI umhuellt).
  * Nachrichten: "hallo" (Stand), "sync" (Gedaechtnis + Auftragsliste tauschen, gleiches Format wie der Abgleich),
    "auftrag" (Text, den die andere Nova als Nachricht "Aus dem Nova-Netz (Name): ..." bearbeitet; die Rechte dort
    gelten wie immer), "antwort".
Alles Netz/Zeit ist einsteckbar (sender/uhr) - die Tests laufen ohne echtes Netz.
"""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import socket
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable

from .logging_setup import get_logger

logger = get_logger()

PORT_TCP = 8767
PORT_UDP = 8768
RUF_ALLE_S = 5.0
GESEHEN_GUELTIG_S = 20.0
KOPPELN_GUELTIG_S = 180.0
ZEITFENSTER_S = 120.0
MAX_NACHRICHT = 20 * 1024 * 1024
MAX_VERSUCHE = 10
ARTEN = ("pc", "usb", "handy", "server")


# ======================================================================================= Kryptografie (Eigenbau)
# RFC 3526, Gruppe 14: sichere Primzahl P = 2Q + 1 (2048 Bit); g = 2 erzeugt die Untergruppe der Ordnung Q.
_P = int(
    "FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD129024E088A67CC74020BBEA63B139B22514A08798E3404DD"
    "EF9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7ED"
    "EE386BFB5A899FA5AE9F24117C4B1FE649286651ECE45B3DC2007CB8A163BF0598DA48361C55D39A69163FA8FD24CF5F"
    "83655D23DCA3AD961C62F356208552BB9ED529077096966D670C354E4ABC9804F1746C08CA18217C32905E462E36CE3B"
    "E39E772C180E86039B2783A2EC07A28FB5C55DF06F4C52C9DE2BCBF6955817183995497CEA956AE515D2261898FA0510"
    "15728E5A8AACAA68FFFFFFFFFFFFFFFF", 16)
_Q = (_P - 1) // 2
_G = 2
_LAENGE = 256


def _gruppen_element(name: bytes) -> int:
    """Fester Punkt der Gruppe, dessen Logarithmus niemand kennt (Hash -> quadrieren)."""
    roh = b"".join(hashlib.sha512(b"nova-netz-spake2|" + name + bytes([i])).digest() for i in range(5))
    return pow(int.from_bytes(roh, "big") % _P, 2, _P)


_M = _gruppen_element(b"M")
_N = _gruppen_element(b"N")


def _zahl(x: int) -> str:
    return format(x, "x")


def _element(text) -> int:
    """Empfangenen Wert pruefen: muss in der Untergruppe liegen (sonst koennte ein Angreifer Bits abfischen)."""
    try:
        x = int(str(text), 16)
    except (TypeError, ValueError) as exc:
        raise PermissionError("kaputt") from exc
    if not 1 < x < _P - 1 or pow(x, _Q, _P) != 1:
        raise PermissionError("ungueltiger Wert")
    return x


def code_zu_w(code: str, id_a: str, id_b: str) -> int:
    h = hashlib.sha512(f"nova-netz-code|{code}|{id_a}|{id_b}".encode()).digest()
    return int.from_bytes(h, "big") % _Q


def spake_start(w: int, seite: str) -> tuple[int, int]:
    """(geheim, oeffentlich) - Seite 'a' maskiert mit M, Seite 'b' mit N."""
    x = secrets.randbelow(_Q - 2) + 1
    return x, pow(_G, x, _P) * pow(_M if seite == "a" else _N, w, _P) % _P


def spake_schluessel(w: int, geheim: int, fremd: int, seite: str, id_a: str, id_b: str, t: int, s: int) -> bytes:
    maske = _N if seite == "a" else _M            # die Maske der ANDEREN Seite wieder herausrechnen
    z = pow(fremd * pow(maske, -w, _P) % _P, geheim, _P)
    teile = [b"nova-netz-spake2", id_a.encode(), id_b.encode()] + [
        v.to_bytes(_LAENGE, "big") for v in (t, s, z, w)]
    return hashlib.sha256(b"|".join(teile)).digest()


def beweis(k: bytes, seite: str) -> str:
    return hmac.new(k, b"bestaetigt-" + seite.encode(), hashlib.sha256).hexdigest()


def neuer_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _hkdf(schluessel: bytes, info: bytes, laenge: int = 32) -> bytes:
    prk = hmac.new(b"nova-netz-v1", schluessel, hashlib.sha256).digest()
    aus, t, i = b"", b"", 1
    while len(aus) < laenge:
        t = hmac.new(prk, t + info + bytes([i]), hashlib.sha256).digest()
        aus += t
        i += 1
    return aus[:laenge]


def _strom(k: bytes, nonce: bytes, laenge: int) -> bytes:
    bloecke = []
    for i in range((laenge + 31) // 32):
        bloecke.append(hmac.new(k, nonce + i.to_bytes(8, "big"), hashlib.sha256).digest())
    return b"".join(bloecke)[:laenge]


def versiegeln(k: bytes, daten: dict, jetzt: float) -> dict:
    """Verschluesseln + signieren (Encrypt-then-MAC). Zeit und Einmal-Wert stecken im signierten Teil."""
    k_enc, k_mac = _hkdf(k, b"enc"), _hkdf(k, b"mac")
    nonce = secrets.token_bytes(16)
    roh = json.dumps(daten, ensure_ascii=False).encode("utf-8")
    ct = bytes(a ^ b for a, b in zip(roh, _strom(k_enc, nonce, len(roh))))
    zeit = str(int(jetzt)).encode()
    mac = hmac.new(k_mac, nonce + zeit + ct, hashlib.sha256).hexdigest()
    return {"nonce": nonce.hex(), "zeit": int(jetzt), "ct": ct.hex(), "mac": mac}


def oeffnen(k: bytes, paket: dict, jetzt: float, gesehen: set | None = None,
            fenster: float = ZEITFENSTER_S) -> dict:
    """Pruefen + entschluesseln. fenster = wie alt (oder wie weit in der Zukunft) ein Paket sein darf - im WLAN
    2 Minuten, ueber den Briefkasten der Familien-Verbindung bis 8 Tage (dort schuetzt der Einmal-Wert)."""
    k_enc, k_mac = _hkdf(k, b"enc"), _hkdf(k, b"mac")
    try:
        nonce = bytes.fromhex(paket["nonce"])
        ct = bytes.fromhex(paket["ct"])
        zeit = int(paket["zeit"])
    except (KeyError, ValueError, TypeError) as exc:
        raise PermissionError("Nachricht kaputt") from exc
    soll = hmac.new(k_mac, nonce + str(zeit).encode() + ct, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(soll, str(paket.get("mac", ""))):
        raise PermissionError("Signatur falsch")
    if abs(jetzt - zeit) > fenster:
        raise PermissionError("zu alt")
    if gesehen is not None:
        if nonce in gesehen:
            raise PermissionError("Wiederholung")
        gesehen.add(nonce)
        if len(gesehen) > 5000:
            gesehen.clear()
    roh = bytes(a ^ b for a, b in zip(ct, _strom(k_enc, nonce, len(ct))))
    return json.loads(roh.decode("utf-8"))


_EIGENE_NETZE = tuple(ipaddress.ip_network(n) for n in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8", "169.254.0.0/16", "100.64.0.0/10",
    "::1/128", "fc00::/7", "fe80::/10"))


def _port(*werte) -> int:
    for w in werte:
        try:
            p = int(w)
        except (TypeError, ValueError):
            continue
        if 0 < p < 65536:
            return p
    return PORT_TCP


def privat(adresse: str) -> bool:
    """Nur Heim-/Firmennetz (RFC 1918, Loopback, Link-Local, CGNAT, IPv6-ULA) - keine Doku- oder Internet-Adressen."""
    try:
        ip = ipaddress.ip_address(str(adresse).split("%")[0])
    except ValueError:
        return False
    if getattr(ip, "ipv4_mapped", None):
        ip = ip.ipv4_mapped
    return any(ip in n for n in _EIGENE_NETZE if n.version == ip.version)


# ======================================================================================= Ablage
def _schuetzer(tragbar: bool):
    """(schuetzen, oeffnen) mit Windows-DPAPI - nicht auf dem USB-Stick (der soll an jedem PC laufen)."""
    if tragbar:
        return None
    try:
        from .tresor import _dpapi_paar

        return _dpapi_paar()
    except Exception:  # noqa: BLE001
        return None


_ICH_LOCK = threading.Lock()


class Ablage:
    def __init__(self, root: Path | None, tragbar: bool = False):
        self.ordner = (Path(root) / "data" / "netz") if root else None
        self._paar = _schuetzer(tragbar)

    def _lesen(self, name: str) -> dict:
        if self.ordner is None:
            return {}
        p = self.ordner / name
        try:
            roh = p.read_bytes()
        except OSError:
            return {}
        if roh.startswith(b"DPAPI\n") and self._paar:
            try:
                roh = self._paar[1](roh[6:])
            except OSError:
                return {}
        try:
            d = json.loads(roh.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return {}
        return d if isinstance(d, dict) else {}

    def _schreiben(self, name: str, daten: dict, geheim: bool = False) -> None:
        if self.ordner is None:
            return
        self.ordner.mkdir(parents=True, exist_ok=True)
        roh = json.dumps(daten, ensure_ascii=False, indent=1).encode("utf-8")
        if geheim and self._paar:
            roh = b"DPAPI\n" + self._paar[0](roh)
        tmp = self.ordner / (name + ".tmp")
        tmp.write_bytes(roh)
        tmp.replace(self.ordner / name)

    def ich(self, name_vorschlag: str, art: str) -> dict:
        # Nova-Netz und Familien-Verbindung fragen beim ersten Start gleichzeitig - nur EINE Kennung anlegen.
        with _ICH_LOCK:
            d = self._lesen("ich.json")
            if not d.get("id"):
                d = {"id": uuid.uuid4().hex[:16], "name": name_vorschlag[:40] or "Nova", "art": art}
                self._schreiben("ich.json", d)
        return d

    def partner(self) -> dict:
        return self._lesen("partner.json")

    def partner_speichern(self, partner: dict) -> None:
        self._schreiben("partner.json", partner, geheim=True)


# ======================================================================================= Netz
class NovaNetz:
    """Eine Nova im Netz. hooks: ereignis(dict), sync_export() -> dict, sync_import(dict), auftrag(von, text) -> str.
    sender(adresse, port, pfad, body, timeout) -> dict ist fuer Tests ersetzbar (sonst echtes HTTP)."""

    def __init__(self, root, *, name: str = "", art: str = "pc", version: str = "", port: int = PORT_TCP,
                 udp_port: int = PORT_UDP, tragbar: bool = False, ereignis: Callable[[dict], None] | None = None,
                 sync_export: Callable[[], dict] | None = None, sync_import: Callable[[dict], dict] | None = None,
                 auftrag: Callable[[str, str], str] | None = None, sender: Callable | None = None,
                 uhr: Callable[[], float] = time.time):
        self.ablage = Ablage(root, tragbar)
        ich = self.ablage.ich(name or socket.gethostname(), art if art in ARTEN else "pc")
        self.id, self.name, self.art = ich["id"], (name or ich["name"])[:40], art if art in ARTEN else ich["art"]
        self.version = version
        self.port, self.udp_port = int(port), int(udp_port)
        self._ereignis = ereignis
        self._sync_export, self._sync_import, self._auftrag = sync_export, sync_import, auftrag
        self._sender = sender or self._http_senden
        self._uhr = uhr
        self._lock = threading.RLock()
        self.gesehen: dict[str, dict] = {}
        self.partner: dict[str, dict] = self.ablage.partner()
        self._kopplungen: dict[str, dict] = {}       # laufende Kopplungen (beide Seiten)
        self._fehlversuche: dict[str, list] = {}
        self._einmal: set = set()
        self._stop = threading.Event()
        self._http: ThreadingHTTPServer | None = None
        self.laeuft = False

    # ------------------------------------------------------------------ Hilfen
    def _melde(self, art: str, **kw) -> None:
        if self._ereignis is not None:
            try:
                self._ereignis({"type": "netz", "art": art, **kw})
            except Exception:  # noqa: BLE001
                pass

    def steckbrief(self) -> dict:
        return {"nova": 1, "id": self.id, "name": self.name, "art": self.art, "version": self.version,
                "port": self.port}

    def _schluessel(self, pid: str) -> bytes:
        p = self.partner.get(pid)
        if not p:
            raise PermissionError("nicht gekoppelt")
        return bytes.fromhex(p["schluessel"])

    def _gesperrt(self, adresse: str) -> bool:
        jetzt = self._uhr()
        liste = [t for t in self._fehlversuche.get(adresse, []) if jetzt - t < 600]
        self._fehlversuche[adresse] = liste
        return len(liste) >= MAX_VERSUCHE

    def _fehlversuch(self, adresse: str) -> None:
        self._fehlversuche.setdefault(adresse, []).append(self._uhr())

    # ------------------------------------------------------------------ Erkennen (UDP)
    def ruf_empfangen(self, daten: bytes, adresse: str) -> dict | None:
        if not privat(adresse) or len(daten) > 2048:
            return None
        try:
            d = json.loads(daten.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None
        if not isinstance(d, dict) or d.get("nova") != 1 or not d.get("id") or d["id"] == self.id:
            return None
        eintrag = {"id": str(d["id"])[:32], "name": str(d.get("name") or "Nova")[:40],
                   "art": str(d.get("art") or "pc")[:10], "version": str(d.get("version") or "")[:20],
                   "adresse": adresse, "port": _port(d.get("port")), "zuletzt": self._uhr()}
        with self._lock:
            neu = eintrag["id"] not in self.gesehen
            if neu and len(self.gesehen) >= 200:           # gefaelschte Rundrufe sollen den Speicher nicht fuellen
                jetzt = self._uhr()
                for alt_id in [g for g, v in self.gesehen.items() if jetzt - v["zuletzt"] > GESEHEN_GUELTIG_S]:
                    self.gesehen.pop(alt_id, None)
                if len(self.gesehen) >= 200:
                    return None
            self.gesehen[eintrag["id"]] = eintrag
            if eintrag["id"] in self.partner:
                self.partner[eintrag["id"]].update(adresse=adresse, port=eintrag["port"], name=eintrag["name"])
        if neu:
            self._melde("gesehen", geraet=eintrag)
        return eintrag

    def _ruf_schleife(self) -> None:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        except OSError as exc:
            logger.info("Nova-Netz: Rundruf geht nicht: %s", exc)
            return
        try:
            while True:
                try:
                    s.sendto(json.dumps(self.steckbrief()).encode(), ("255.255.255.255", self.udp_port))
                except OSError:
                    pass
                if self._stop.wait(RUF_ALLE_S):
                    break
        finally:
            s.close()

    def _hoer_schleife(self) -> None:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(("", self.udp_port))
            s.settimeout(1.0)
        except OSError as exc:
            logger.info("Nova-Netz: Hoeren geht nicht: %s", exc)
            return
        try:
            while not self._stop.is_set():
                try:
                    daten, (adr, _p) = s.recvfrom(4096)
                except socket.timeout:
                    continue
                except OSError:
                    break
                self.ruf_empfangen(daten, adr)
        finally:
            s.close()

    def sichtbare(self) -> list[dict]:
        jetzt = self._uhr()
        with self._lock:
            liste = [dict(g, gekoppelt=g["id"] in self.partner) for g in self.gesehen.values()
                     if jetzt - g["zuletzt"] < GESEHEN_GUELTIG_S]
            for pid, p in self.partner.items():
                if pid not in self.gesehen or jetzt - self.gesehen[pid]["zuletzt"] >= GESEHEN_GUELTIG_S:
                    liste.append({"id": pid, "name": p.get("name", "Nova"), "art": p.get("art", "pc"),
                                  "adresse": p.get("adresse", ""), "port": p.get("port", PORT_TCP),
                                  "gekoppelt": True, "offline": True})
        return sorted(liste, key=lambda g: (not g["gekoppelt"], g["name"]))

    # ------------------------------------------------------------------ Koppeln: Seite A (wer den Code eintippt)
    def koppeln_start(self, pid: str) -> dict:
        ziel = self.gesehen.get(pid)
        if ziel is None:
            raise ValueError("Diese Nova ist gerade nicht zu sehen.")
        r = self._sender(ziel["adresse"], ziel["port"], "/netz/koppeln/1",
                         {"id": self.id, "name": self.name, "art": self.art, "port": self.port}, 10)
        if not r.get("ok"):
            raise ValueError(r.get("error") or "Die andere Nova will gerade nicht koppeln.")
        try:
            s = _element(r.get("s"))
        except PermissionError as exc:
            raise ValueError("Die andere Nova hat Unsinn geantwortet.") from exc
        with self._lock:
            self._kopplungen[pid] = {"rolle": "a", "s": s, "seit": self._uhr(), "name": ziel["name"],
                                     "art": ziel["art"], "adresse": ziel["adresse"], "port": ziel["port"]}
        self._melde("kopplung_wartet", id=pid, name=ziel["name"])
        return {"ok": True, "hinweis": f"Auf \u201e{ziel['name']}\u201c steht jetzt ein 6-stelliger Code \u2013 tippe ihn hier ein."}

    def koppeln_code(self, pid: str, code: str) -> dict:
        with self._lock:
            k = self._kopplungen.get(pid)
        if not k or k["rolle"] != "a" or self._uhr() - k["seit"] > KOPPELN_GUELTIG_S:
            raise ValueError("Keine laufende Kopplung \u2013 bitte neu starten.")
        eingabe = "".join(c for c in str(code) if c.isdigit())
        if len(eingabe) != 6:
            raise ValueError("Der Code hat 6 Ziffern.")
        w = code_zu_w(eingabe, self.id, pid)
        x, t = spake_start(w, "a")
        schluessel = spake_schluessel(w, x, k["s"], "a", self.id, pid, t, k["s"])
        r = self._sender(k["adresse"], k["port"], "/netz/koppeln/2",
                         {"id": self.id, "t": _zahl(t), "beweis": beweis(schluessel, "a")}, 10)
        if not r.get("ok"):
            if r.get("verbrannt"):
                with self._lock:
                    self._kopplungen.pop(pid, None)
                raise ValueError("Dreimal falsch \u2013 Kopplung abgebrochen. Bitte neu koppeln (es gibt einen neuen Code).")
            raise ValueError(r.get("error") or "Kopplung abgelehnt.")
        if not hmac.compare_digest(str(r.get("beweis") or ""), beweis(schluessel, "b")):
            with self._lock:
                self._kopplungen.pop(pid, None)
            raise ValueError("Die Gegenseite konnte sich nicht ausweisen \u2013 Kopplung abgebrochen.")
        self._partner_merken(pid, dict(k, k=_hkdf(schluessel, b"partner")))
        return {"ok": True, "name": k["name"]}

    def _partner_merken(self, pid: str, k: dict) -> None:
        with self._lock:
            self._kopplungen.pop(pid, None)
            self.partner[pid] = {"name": k["name"], "art": k.get("art", "pc"), "schluessel": k["k"].hex(),
                                 "adresse": k.get("adresse", ""), "port": k.get("port", PORT_TCP),
                                 "seit": self._uhr(), "gedaechtnis_teilen": True}
            self.ablage.partner_speichern(self.partner)
        self._melde("gekoppelt", id=pid, name=k["name"])

    def trennen(self, pid: str) -> None:
        with self._lock:
            self.partner.pop(pid, None)
            self.ablage.partner_speichern(self.partner)
        self._melde("getrennt", id=pid)

    def einstellen(self, pid: str, gedaechtnis_teilen: bool) -> None:
        with self._lock:
            if pid in self.partner:
                self.partner[pid]["gedaechtnis_teilen"] = bool(gedaechtnis_teilen)
                self.ablage.partner_speichern(self.partner)

    # ------------------------------------------------------------------ Koppeln: Seite B (zeigt den Code)
    def anfrage(self, pfad: str, body: dict, adresse: str) -> dict:
        """Eingang (HTTP oder Test). Nur aus dem eigenen Netz."""
        if not privat(adresse):
            return {"ok": False, "error": "nur im eigenen Netz"}
        if self._gesperrt(adresse):
            return {"ok": False, "error": "zu viele Fehlversuche \u2013 10 Minuten Pause"}
        pid = str(body.get("id") or "")[:32]
        if not pid or pid == self.id:
            return {"ok": False, "error": "Kennung fehlt"}
        if pfad == "/netz/koppeln/1":
            code = neuer_code()
            w = code_zu_w(code, pid, self.id)
            y, s = spake_start(w, "b")
            with self._lock:
                offen = [x for q, x in self._kopplungen.items() if x["rolle"] == "b" and q != pid
                         and self._uhr() - x["seit"] < KOPPELN_GUELTIG_S]
                if len(offen) >= 5:
                    return {"ok": False, "error": "zu viele gleichzeitige Kopplungen"}
                self._kopplungen[pid] = {"rolle": "b", "code": code, "w": w, "y": y, "s": s, "seit": self._uhr(),
                                         "name": str(body.get("name") or "Nova")[:40],
                                         "art": str(body.get("art") or "pc")[:10], "adresse": adresse,
                                         "port": _port(body.get("port"), (self.gesehen.get(pid) or {}).get("port"))}
            self._melde("kopplung_code", id=pid, name=str(body.get("name") or "Nova")[:40], code=code, adresse=adresse)
            return {"ok": True, "s": _zahl(s), "name": self.name}
        if pfad == "/netz/koppeln/2":
            with self._lock:
                k = self._kopplungen.get(pid)
            if not k or k["rolle"] != "b" or k["adresse"] != adresse or self._uhr() - k["seit"] > KOPPELN_GUELTIG_S:
                return {"ok": False, "error": "keine Kopplung offen"}
            try:
                t = _element(body.get("t"))
            except PermissionError:
                self._fehlversuch(adresse)
                return {"ok": False, "error": "kaputt"}
            schluessel = spake_schluessel(k["w"], k["y"], t, "b", pid, self.id, t, k["s"])
            if not hmac.compare_digest(str(body.get("beweis") or ""), beweis(schluessel, "a")):
                self._fehlversuch(adresse)
                k["fehler"] = k.get("fehler", 0) + 1
                if k["fehler"] >= 3:
                    with self._lock:
                        self._kopplungen.pop(pid, None)
                    self._melde("kopplung_abgebrochen", id=pid, name=k["name"])
                    return {"ok": False, "verbrannt": True, "error": "Code dreimal falsch"}
                return {"ok": False, "error": "Der Code stimmt nicht."}
            self._partner_merken(pid, dict(k, k=_hkdf(schluessel, b"partner")))
            return {"ok": True, "beweis": beweis(schluessel, "b")}
        if pfad == "/netz/nachricht":
            try:
                d = oeffnen(self._schluessel(pid), body.get("paket") or {}, self._uhr(), self._einmal)
            except PermissionError as exc:
                self._fehlversuch(adresse)
                return {"ok": False, "error": str(exc)}
            antwort = self._bearbeiten(pid, d)
            with self._lock:
                if pid in self.partner:
                    self.partner[pid].update(adresse=adresse, port=_port(body.get("port"), self.partner[pid].get("port")),
                                             zuletzt=self._uhr())
            return {"ok": True, "paket": versiegeln(self._schluessel(pid), antwort, self._uhr())}
        return {"ok": False, "error": "unbekannt"}

    # ------------------------------------------------------------------ Nachrichten
    def _bearbeiten(self, pid: str, d: dict) -> dict:
        art = d.get("art")
        name = self.partner.get(pid, {}).get("name", "Nova")
        if art == "hallo":
            return {"art": "hallo", "name": self.name, "version": self.version}
        if art == "sync":
            if not self.partner.get(pid, {}).get("gedaechtnis_teilen", True):
                return {"art": "sync", "aus": True}
            ergebnis = {}
            if self._sync_import is not None and isinstance(d.get("daten"), dict):
                try:
                    ergebnis = self._sync_import(d["daten"]) or {}
                except Exception as exc:  # noqa: BLE001
                    logger.info("Nova-Netz: Import ging nicht: %s", exc)
            eigene = self._sync_export() if self._sync_export is not None else {}
            self._melde("sync", id=pid, name=name, ergebnis=ergebnis)
            return {"art": "sync", "daten": eigene}
        if art == "auftrag":
            text = str(d.get("text") or "")[:8000]
            self._melde("auftrag_rein", id=pid, name=name, text=text[:200])
            antwort = ""
            if self._auftrag is not None:
                try:
                    antwort = str(self._auftrag(name, text) or "")
                except Exception as exc:  # noqa: BLE001
                    antwort = f"Ging nicht: {exc}"[:300]
            return {"art": "antwort", "text": antwort[:20000]}
        return {"art": "unbekannt"}

    def senden(self, pid: str, daten: dict, timeout: float = 20) -> dict:
        p = self.partner.get(pid)
        if not p:
            raise ValueError("Mit dieser Nova bist du nicht gekoppelt.")
        k = bytes.fromhex(p["schluessel"])
        g = self.gesehen.get(pid) or {}
        adresse, port = g.get("adresse") or p.get("adresse"), g.get("port") or p.get("port") or PORT_TCP
        if not adresse:
            raise ValueError(f"\u201e{p['name']}\u201c ist gerade nicht im Netz zu sehen.")
        r = self._sender(adresse, port, "/netz/nachricht",
                         {"id": self.id, "port": self.port, "paket": versiegeln(k, daten, self._uhr())}, timeout)
        if not r.get("ok"):
            raise ValueError(r.get("error") or "Die andere Nova hat nicht geantwortet.")
        return oeffnen(k, r["paket"], self._uhr())

    def abgleichen(self, pid: str) -> dict:
        """Gedaechtnis (+ Auftragsliste) mit einem Partner tauschen."""
        if not self.partner.get(pid, {}).get("gedaechtnis_teilen", True):
            return {"ok": True, "aus": True}
        eigene = self._sync_export() if self._sync_export is not None else {}
        d = self.senden(pid, {"art": "sync", "daten": eigene}, timeout=60)
        ergebnis = {}
        if self._sync_import is not None and isinstance(d.get("daten"), dict):
            ergebnis = self._sync_import(d["daten"]) or {}
        return {"ok": True, "ergebnis": ergebnis}

    def auftrag_senden(self, pid: str, text: str, timeout: float = 600) -> str:
        d = self.senden(pid, {"art": "auftrag", "text": str(text)[:8000]}, timeout=timeout)
        return str(d.get("text") or "")

    # ------------------------------------------------------------------ Start/Stopp (echtes Netz)
    def starten(self, bind: str = "0.0.0.0", rundruf: bool = True) -> bool:
        """Tor (HTTP) + Rundruf/Hoeren + Abgleich alle 2 Minuten. Tests: bind='127.0.0.1', rundruf=False."""
        if self.laeuft:
            return True
        netz = self

        class _Tor(BaseHTTPRequestHandler):
            def log_message(self, *a):  # noqa: D401
                pass

            def do_POST(self):  # noqa: N802
                adresse = self.client_address[0]
                laenge = int(self.headers.get("Content-Length") or 0)
                if not privat(adresse) or not 0 < laenge <= MAX_NACHRICHT:
                    self.send_response(403)
                    self.end_headers()
                    return
                try:
                    body = json.loads(self.rfile.read(laenge).decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    body = {}
                antwort = netz.anfrage(self.path, body if isinstance(body, dict) else {}, adresse)
                roh = json.dumps(antwort).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(roh)))
                self.end_headers()
                self.wfile.write(roh)

        try:
            self._http = ThreadingHTTPServer((bind, self.port), _Tor)
        except OSError as exc:
            logger.info("Nova-Netz: Port %s belegt: %s", self.port, exc)
            return False
        self._http.daemon_threads = True
        self._stop.clear()
        self.laeuft = True
        if self.port == 0:
            self.port = self._http.server_address[1]
        arbeiter = [(self._http.serve_forever, "netz-tor"), (self._sync_schleife, "netz-sync")]
        if rundruf:
            arbeiter += [(self._ruf_schleife, "netz-ruf"), (self._hoer_schleife, "netz-hoeren")]
        for ziel, name in arbeiter:
            threading.Thread(target=ziel, name=name, daemon=True).start()
        return True

    def stoppen(self) -> None:
        self._stop.set()
        self.laeuft = False
        if self._http is not None:
            try:
                self._http.shutdown()
                self._http.server_close()
            except OSError:
                pass
            self._http = None

    def _sync_schleife(self, alle_s: float = 120.0) -> None:
        while not self._stop.wait(alle_s):
            for pid in list(self.partner):
                if pid in self.gesehen and self._uhr() - self.gesehen[pid]["zuletzt"] < GESEHEN_GUELTIG_S:
                    try:
                        self.abgleichen(pid)
                    except Exception as exc:  # noqa: BLE001
                        logger.info("Nova-Netz: Abgleich mit %s ging nicht: %s", pid, exc)

    @staticmethod
    def _http_senden(adresse: str, port: int, pfad: str, body: dict, timeout: float) -> dict:
        import urllib.request

        if not privat(adresse):
            return {"ok": False, "error": "nur im eigenen Netz"}
        anfrage = urllib.request.Request(f"http://{adresse}:{int(port)}{pfad}", data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(anfrage, timeout=timeout) as r:   # noqa: S310 - nur private Adressen
                return json.loads(r.read(MAX_NACHRICHT).decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": f"nicht erreichbar ({exc})"[:200]}

    def zustand(self) -> dict:
        with self._lock:
            offen = [{"id": pid, "name": k["name"], "rolle": k["rolle"], "code": k.get("code") if k["rolle"] == "b" else ""}
                     for pid, k in self._kopplungen.items() if self._uhr() - k["seit"] < KOPPELN_GUELTIG_S]
        return {"ich": {"id": self.id, "name": self.name, "art": self.art}, "laeuft": self.laeuft,
                "geraete": self.sichtbare(), "kopplungen": offen,
                "partner": [{"id": pid, "name": p["name"], "art": p.get("art", "pc"),
                             "gedaechtnis_teilen": p.get("gedaechtnis_teilen", True)} for pid, p in self.partner.items()]}


def os_name() -> str:
    try:
        return os.environ.get("COMPUTERNAME") or socket.gethostname()
    except Exception:  # noqa: BLE001
        return "Nova"
