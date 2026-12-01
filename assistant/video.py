"""Video verstehen: Nova schaut sich ein Video an - als GANZES, nicht Bild fuer Bild.

Technik: Gemini versteht Video nativ (die kostenlose Stufe reicht fuer kurze Clips und YouTube-Links).
So kann JEDES Gehirn (Claude/DeepSeek/…) ein Video "ansehen", solange ein Gemini-Schluessel da ist -
Gemini macht das Sehen, das aktive Gehirn bekommt die Analyse als Text und arbeitet damit weiter.

- YouTube-Link: wird direkt an Gemini gegeben (kein Download noetig).
- Kleine lokale Videodatei (< ~14 MB): wird eingebettet mitgeschickt.
Alles ueber den vorhandenen Gemini-Schluessel; nichts Zusaetzliches kostet Geld.
"""
from __future__ import annotations

import base64
import json
import urllib.error
import urllib.request
from pathlib import Path

_API = "https://generativelanguage.googleapis.com/v1beta/models/{modell}:generateContent?key={key}"
_YOUTUBE = ("youtube.com", "youtu.be")
# Inline geht das Video als base64 in die Anfrage (~33 % groesser). Gemini begrenzt die ganze
# generateContent-Anfrage auf ~20 MB, darum die Rohdaten auf ~14 MB deckeln (base64 ~18,7 MB < 20 MB).
# Groessere Clips gehoeren in die File-API (spaeter).
_INLINE_MAX = 14_000_000
_MIME = {"mp4": "video/mp4", "mov": "video/quicktime", "webm": "video/webm",
         "avi": "video/x-msvideo", "mkv": "video/x-matroska", "mpeg": "video/mpeg", "mpg": "video/mpeg"}


class VideoFehler(Exception):
    pass


def _ist_youtube(url: str) -> bool:
    return any(h in url.lower() for h in _YOUTUBE)


def _teil_fuer_quelle(quelle: str) -> dict:
    """Macht aus einer Quelle (YouTube-Link oder lokale Datei) den passenden Gemini-Inhaltsteil."""
    q = (quelle or "").strip()
    if q.lower().startswith(("http://", "https://")):
        if _ist_youtube(q):
            return {"file_data": {"file_uri": q}}
        raise VideoFehler("Direkt gehen nur YouTube-Links. Fuer ein anderes Web-Video: erst herunterladen "
                          "und dann den Dateipfad angeben.")
    p = Path(q)
    if not p.is_file():
        raise VideoFehler(f"Video nicht gefunden: {q}")
    daten = p.read_bytes()
    if len(daten) > _INLINE_MAX:
        raise VideoFehler("Das Video ist zu gross fuer die direkte Analyse (max ~14 MB). Kuerze es, oder "
                          "nutze einen YouTube-Link.")
    mime = _MIME.get(p.suffix.lower().lstrip("."), "video/mp4")
    return {"inline_data": {"mime_type": mime, "data": base64.b64encode(daten).decode("ascii")}}


def analysiere(key: str, quelle: str, aufgabe: str, modell: str = "gemini-2.0-flash", http=None) -> str:
    """Schaut sich das Video (quelle) an und beantwortet die Aufgabe. http = (url, body_bytes)->bytes (Tests)."""
    if not key:
        raise VideoFehler("Fuer die Video-Analyse fehlt der Gemini-Schluessel (kostenlos auf aistudio.google.com) - "
                          "trag ihn in 'Gehirn & Schluessel' bzw. mit /schluessel ein.")
    teil = _teil_fuer_quelle(quelle)
    frage = (aufgabe or "").strip() or "Beschreibe dieses Video genau: was passiert, in welcher Reihenfolge, wichtige Details."
    body = {"contents": [{"parts": [{"text": frage}, teil]}]}
    url = _API.format(modell=(modell or "gemini-2.0-flash"), key=key)
    return _text_aus_antwort(_anfragen(url, body, http))


def _anfragen(url: str, body: dict, http) -> bytes:
    daten = json.dumps(body).encode("utf-8")
    try:
        if http is not None:
            return http(url, daten)
        req = urllib.request.Request(url, data=daten, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.read()
    except urllib.error.HTTPError as exc:
        roh = exc.read()[:400].decode("utf-8", "replace")
        raise VideoFehler(f"Gemini lehnte die Video-Analyse ab (HTTP {exc.code}): {roh}") from exc
    except urllib.error.URLError as exc:   # offline, DNS, Zeitueberschreitung: freundliche Meldung statt Rohfehler
        raise VideoFehler("Gemini war nicht erreichbar - bist du online? "
                          f"(Netzwerkfehler: {getattr(exc, 'reason', exc)})") from exc
    except (urllib.error.URLError, OSError) as exc:
        raise VideoFehler(f"Keine Verbindung fuer die Video-Analyse: {exc}") from exc


def _text_aus_antwort(roh: bytes) -> str:
    try:
        d = json.loads(roh)
    except (ValueError, TypeError) as exc:
        raise VideoFehler("Unverstaendliche Antwort vom Video-Dienst.") from exc
    text = ""
    try:
        parts = d["candidates"][0]["content"]["parts"]
        text = " ".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
    except (KeyError, IndexError, TypeError):
        text = ""
    if not text:
        fehler = d.get("error", {}).get("message") if isinstance(d.get("error"), dict) else None
        raise VideoFehler(fehler or "Der Video-Dienst hat nichts zurueckgegeben (Limit erreicht, Video privat "
                          "oder zu lang fuer die kostenlose Stufe?).")
    return text
