"""Nova-Briefkasten (Owner-Wunsch 18.12.2026: "eigener Briefkasten" statt ntfy.sh): Novas EIGENER Vermittler fuer
die Familien-Verbindung (assistant/familie.py). Laeuft in der Cloud-Nova (Render, eigener Server) mit - die Novas
der Familie werfen dort ihre verschluesselten Pakete ein und holen sie ab.

Spricht dieselbe kleine Teilmenge wie ntfy (darum funktioniert der Familien-Client mit beiden):
  POST <basis>/<thema>                         Text (hoechstens 4096 Bytes) einwerfen
  GET  <basis>/<thema>/json?poll=1&since=<t>   alles seit Unix-Zeit t als JSON-Zeilen {"id","time","event","topic","message"}
mit <basis> = https://<cloud-nova>/briefkasten.

Was der Briefkasten sieht: zufaellige Themen-Namen ("nova-p-...", "nova-treff-...") und verschluesselte Pakete - keine
Namen, keine Inhalte, keine Schluessel. Er braucht kein Konto und keinen Nova-Schluessel; geschuetzt ist er durch
Grenzen: nur Themen, die mit "nova-" anfangen, je Absender hoechstens 60 Einwuerfe und 240 Abrufe pro Minute,
je Thema 300 Nachrichten, insgesamt 64 MB, alles verfaellt nach 7 Tagen. Steht ein Datenordner zur Verfuegung,
ueberlebt der Inhalt einen Neustart (bei Render Free nicht - dort werfen die Novas Unquittiertes stuendlich neu ein).
"""
from __future__ import annotations

import json
import os
import re
import secrets
import threading
import time
from pathlib import Path
from typing import Callable

from .logging_setup import get_logger

logger = get_logger()

PFAD = "/briefkasten"
MAX_BYTES = 4096
HALTBAR_S = 7 * 86400
MAX_JE_THEMA = 300
MAX_GESAMT_BYTES = 64 * 1024 * 1024
MAX_THEMEN = 20000
EINWURF_PRO_MIN = 60
ABRUF_PRO_MIN = 240
SPEICHERN_ALLE_S = 30.0

_THEMA = re.compile(r"^nova-[A-Za-z0-9_-]{3,59}$")


class Voll(Exception):
    """Zu viel auf einmal (HTTP 429)."""


def aktiv() -> bool:
    """Bietet DIESE Nova den Briefkasten an? In der Cloud-Nova immer (abschaltbar mit NOVA_BRIEFKASTEN=0), sonst
    nur mit NOVA_BRIEFKASTEN=1 (eigener Server). Am PC ist er nie von aussen erreichbar - dort ergibt er keinen Sinn."""
    schalter = os.environ.get("NOVA_BRIEFKASTEN", "").strip()
    if schalter == "0":
        return False
    if schalter == "1":
        return True
    try:
        from .app.handy_server import cloud_modus

        return bool(cloud_modus())
    except Exception:  # noqa: BLE001
        return False


class Briefkasten:
    def __init__(self, ordner: Path | None = None, uhr: Callable[[], float] = time.time):
        self._uhr = uhr
        self._lock = threading.Lock()
        self._themen: dict[str, list[dict]] = {}
        self._bytes = 0
        self._zaehler: dict[tuple[str, str], list[float]] = {}
        self._datei = (Path(ordner) / "data" / "briefkasten.json") if ordner else None
        self._geaendert = False
        self._zuletzt_gespeichert = 0.0
        self._laden()

    # ------------------------------------------------------------------ Grenzen
    def _bremse(self, art: str, absender: str, grenze: int) -> None:
        jetzt = self._uhr()
        schluessel = (art, absender or "?")
        liste = [t for t in self._zaehler.get(schluessel, []) if jetzt - t < 60]
        if len(liste) >= grenze:
            self._zaehler[schluessel] = liste
            raise Voll("Zu viele Anfragen \u2013 bitte kurz warten.")
        liste.append(jetzt)
        self._zaehler[schluessel] = liste
        if len(self._zaehler) > 50000:          # Speicher begrenzen
            self._zaehler = {k: v for k, v in self._zaehler.items() if v and jetzt - v[-1] < 60}

    @staticmethod
    def thema_ok(thema: str) -> bool:
        return bool(_THEMA.match(str(thema or "")))

    # ------------------------------------------------------------------ Einwerfen / Abholen
    def einwerfen(self, thema: str, text: str, absender: str = "") -> dict:
        if not self.thema_ok(thema):
            raise ValueError("unbekanntes Thema")
        roh = str(text).encode("utf-8")
        if not roh or len(roh) > MAX_BYTES:
            raise ValueError("Nachricht leer oder zu gross")
        with self._lock:
            self._bremse("ein", absender, EINWURF_PRO_MIN)
            self._aufraeumen()
            liste = self._themen.get(thema)
            if liste is None:
                if len(self._themen) >= MAX_THEMEN:
                    raise Voll("Briefkasten voll")
                liste = self._themen[thema] = []
            if self._bytes + len(roh) > MAX_GESAMT_BYTES:
                raise Voll("Briefkasten voll")
            eintrag = {"id": secrets.token_urlsafe(9), "time": int(self._uhr()), "event": "message", "topic": thema,
                       "message": str(text)}
            liste.append(eintrag)
            self._bytes += len(roh)
            while len(liste) > MAX_JE_THEMA:
                weg = liste.pop(0)
                self._bytes -= len(weg["message"].encode("utf-8"))
            self._geaendert = True
        self._vielleicht_speichern()
        return {k: eintrag[k] for k in ("id", "time", "event", "topic")}

    def abholen(self, thema: str, seit: int = 0, absender: str = "") -> list[dict]:
        if not self.thema_ok(thema):
            raise ValueError("unbekanntes Thema")
        with self._lock:
            self._bremse("ab", absender, ABRUF_PRO_MIN)
            grenze = self._uhr() - HALTBAR_S
            return [dict(m) for m in self._themen.get(thema, []) if m["time"] >= int(seit) and m["time"] >= grenze]

    def json_zeilen(self, thema: str, seit: int = 0, absender: str = "") -> bytes:
        zeilen = [json.dumps(m, ensure_ascii=False) for m in self.abholen(thema, seit, absender)]
        return ("\n".join(zeilen) + ("\n" if zeilen else "")).encode("utf-8")

    def _aufraeumen(self) -> None:
        grenze = self._uhr() - HALTBAR_S
        for thema in list(self._themen):
            liste = self._themen[thema]
            while liste and liste[0]["time"] < grenze:
                self._bytes -= len(liste.pop(0)["message"].encode("utf-8"))
                self._geaendert = True
            if not liste:
                del self._themen[thema]

    def zahlen(self) -> dict:
        with self._lock:
            return {"themen": len(self._themen), "nachrichten": sum(len(v) for v in self._themen.values()),
                    "bytes": self._bytes}

    # ------------------------------------------------------------------ Ablage (wenn es einen Datenordner gibt)
    def _laden(self) -> None:
        if self._datei is None:
            return
        try:
            daten = json.loads(self._datei.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(daten, dict):
            return
        for thema, liste in daten.items():
            if self.thema_ok(thema) and isinstance(liste, list):
                gut = [m for m in liste if isinstance(m, dict) and isinstance(m.get("message"), str)
                       and isinstance(m.get("time"), int) and m.get("id")][-MAX_JE_THEMA:]
                if gut:
                    self._themen[thema] = gut
                    self._bytes += sum(len(m["message"].encode("utf-8")) for m in gut)
        with self._lock:
            self._aufraeumen()

    def _vielleicht_speichern(self, sofort: bool = False) -> None:
        if self._datei is None:
            return
        with self._lock:
            if not self._geaendert or (not sofort and self._uhr() - self._zuletzt_gespeichert < SPEICHERN_ALLE_S):
                return
            roh = json.dumps(self._themen, ensure_ascii=False).encode("utf-8")
            self._geaendert = False
            self._zuletzt_gespeichert = self._uhr()
        try:
            self._datei.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._datei.with_suffix(".tmp")
            tmp.write_bytes(roh)
            tmp.replace(self._datei)
        except OSError as exc:
            logger.info("Briefkasten: Speichern ging nicht: %s", exc)

    def speichern(self) -> None:
        self._vielleicht_speichern(sofort=True)
