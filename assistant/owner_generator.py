"""Owner-Generator-Freigabe (Owner-Wunsch 16.12.2026): Die Owner-Nova darf auf Zuruf den Abfrage-Plan
(assistant/abfrageplan.py) aendern und an alle Novas verteilen - aber nur unter strengen Bedingungen:

1. Owner-Stufe (per Owner-Key verifiziert, premium.stufe == "owner").
2. Eigenes Generator-Passwort, vorher eingegeben mit  /owner-generator-passwort <passwort>
   - Das erste Mal LEGT es fest. Danach entsperrt es nur noch (10 Minuten, nur im Arbeitsspeicher).
   - Es gibt KEINEN Befehl zum Aendern oder Loeschen. Zuruecksetzen kann nur der Entwickler (Datei entfernen).
   - Gespeichert wird nur ein PBKDF2-SHA256-Fingerabdruck (600.000 Runden, Zufalls-Salz) in
     ~/.nova-premium/owner_generator.json - dort, wo auch der private Schluessel liegt; diesen Ordner sperren die
     Rechte fuer ALLE Datei-/Shell-Werkzeuge der KI (permissions.ZUGANGSDATEN).
   - Die Eingabe wird in der App abgefangen und geht NIE an das KI-Modell und nie in den Verlauf.
   - 5 Fehlversuche -> 15 Minuten Sperre (auf der Platte, ueberlebt Neustarts).
3. Nur zugelassene Gehirne: Claude, ChatGPT (OpenAI), Gemini, DeepSeek. Lokale oder unzensierte Modelle
   (Ollama, Abliteration, Venice ...) werden abgewiesen - so hilft auch ein "befreites" Modell nicht weiter.
4. Inhaltlich bleibt es bei den Grenzen des Plans: nur Katalog-Angaben schalten, nur freiwillige Fragen.
   Unterschrieben wird mit dem privaten Schluessel, verteilt ueber den bestehenden Rundruf-Kanal des Skripts.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import secrets
import threading
import time
from pathlib import Path

ZUGELASSENE_GEHIRNE = frozenset({"claude", "openai", "gemini", "deepseek"})
RUNDEN = 600_000
FREI_DAUER = 10 * 60
MAX_FEHLVERSUCHE = 5
SPERRE = 15 * 60
_SHA256_INFO = bytes.fromhex("3031300d060960864801650304020105000420")

_frei_bis = 0.0
_lock = threading.Lock()


def ordner() -> Path:
    return Path.home() / ".nova-premium"


def _datei() -> Path:
    return ordner() / "owner_generator.json"


def _laden() -> dict:
    try:
        d = json.loads(_datei().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _speichern(d: dict) -> None:
    _datei().parent.mkdir(parents=True, exist_ok=True)
    _datei().write_text(json.dumps(d), encoding="utf-8")


def gesetzt() -> bool:
    return bool(_laden().get("hash"))


def _fingerabdruck(passwort: str, salz: bytes, runden: int) -> str:
    return hashlib.pbkdf2_hmac("sha256", passwort.encode("utf-8"), salz, int(runden)).hex()


def eingeben(passwort: str, jetzt: float | None = None) -> str:
    """Erstes Mal: festlegen. Danach: entsperren. Gibt einen Satz fuer die Anzeige zurueck (nie das Passwort)."""
    global _frei_bis
    jetzt = jetzt or time.time()
    pw = str(passwort or "")
    with _lock:
        d = _laden()
        if not d.get("hash"):
            if len(pw) < 12 or len(set(pw)) < 6:
                return ("Das Generator-Passwort muss mindestens 12 Zeichen mit genug verschiedenen Zeichen haben. "
                        "Es laesst sich spaeter nicht aendern - waehle es gut.")
            salz = secrets.token_bytes(16)
            _speichern({"salz": salz.hex(), "hash": _fingerabdruck(pw, salz, RUNDEN), "runden": RUNDEN,
                        "gesetzt": time.strftime("%Y-%m-%d %H:%M")})
            _frei_bis = time.monotonic() + FREI_DAUER
            return ("Generator-Passwort festgelegt (nur ein Fingerabdruck ist gespeichert, aendern kann es nur der "
                    "Entwickler). Fuer die naechsten 10 Minuten darfst du mir Aenderungen am Abfrage-Plan sagen.")
        if jetzt < float(d.get("gesperrt_bis") or 0):
            rest = int((float(d["gesperrt_bis"]) - jetzt) // 60) + 1
            return f"Zu viele Fehlversuche - die Generator-Freigabe ist noch {rest} Minuten gesperrt."
        try:
            salz = bytes.fromhex(str(d.get("salz") or ""))
            erwartet = str(d.get("hash") or "")
            runden = int(d.get("runden") or RUNDEN)
        except ValueError:
            return "Die gespeicherte Freigabe ist beschaedigt - das muss der Entwickler zuruecksetzen."
        if secrets.compare_digest(_fingerabdruck(pw, salz, runden), erwartet):
            d["fehlversuche"] = 0
            d.pop("gesperrt_bis", None)
            _speichern(d)
            _frei_bis = time.monotonic() + FREI_DAUER
            return "Generator-Freigabe erteilt - fuer 10 Minuten kannst du mir Aenderungen am Abfrage-Plan sagen."
        d["fehlversuche"] = int(d.get("fehlversuche") or 0) + 1
        if d["fehlversuche"] >= MAX_FEHLVERSUCHE:
            d["gesperrt_bis"] = jetzt + SPERRE
            d["fehlversuche"] = 0
        _speichern(d)
        return "Falsches Generator-Passwort."


def sperren() -> None:
    global _frei_bis
    _frei_bis = 0.0


def entsperrt() -> bool:
    return time.monotonic() < _frei_bis


class FreigabeFehler(PermissionError):
    pass


def freigabe_pruefen(root, gehirn: str) -> None:
    """Wirft FreigabeFehler mit verstaendlichem Grund, wenn eine Plan-Aenderung jetzt nicht erlaubt ist."""
    from . import premium

    try:
        stufe = premium.stufe(root)
    except Exception:  # noqa: BLE001
        stufe = ""
    if stufe != "owner":
        raise FreigabeFehler("Den Abfrage-Plan aendern darf nur die Owner-Nova (per Owner-Key verifiziert).")
    if str(gehirn or "").lower() not in ZUGELASSENE_GEHIRNE:
        raise FreigabeFehler(f"Mit dem Gehirn '{gehirn}' aendere ich den Abfrage-Plan nicht - dafuer sind nur Claude, "
                             "ChatGPT, Gemini und DeepSeek zugelassen. Stell bitte eines davon ein.")
    if not gesetzt():
        raise FreigabeFehler("Erst ein Generator-Passwort festlegen: /owner-generator-passwort <passwort> "
                             "(mind. 12 Zeichen, laesst sich spaeter nicht aendern).")
    if not entsperrt():
        raise FreigabeFehler("Dafuer brauche ich kurz dein Generator-Passwort: tippe /owner-generator-passwort "
                             "<passwort> (geht nicht an mich, nur an die lokale Pruefung).")


# ------------------------------------------------------------------------------- Plan bauen, unterschreiben, senden
def _der(daten: bytes, pos: int):
    tag, laenge = daten[pos], daten[pos + 1]
    pos += 2
    if laenge & 0x80:
        k = laenge & 0x7F
        laenge = int.from_bytes(daten[pos:pos + k], "big")
        pos += k
    return tag, daten[pos:pos + laenge], pos + laenge


def _privater_schluessel() -> tuple[int, int]:
    """(n, d) aus ~/.nova-premium/privat.pem (PKCS#1 oder PKCS#8). Wird nur hier im Speicher benutzt."""
    pem = (ordner() / "privat.pem").read_text(encoding="utf-8")
    daten = base64.b64decode(re.sub(r"-----[^-]+-----|\s", "", pem))
    _, seq, _ = _der(daten, 0)
    _, _, pos = _der(seq, 0)
    if seq[pos] == 0x30:
        _, _, pos = _der(seq, pos)
        _, innen, _ = _der(seq, pos)
        _, seq, _ = _der(innen, 0)
        _, _, pos = _der(seq, 0)
    zahlen = []
    for _ in range(3):
        _, wert, pos = _der(seq, pos)
        zahlen.append(int.from_bytes(wert, "big"))
    return zahlen[0], zahlen[2]


def _signieren(daten: bytes, n: int, d: int) -> bytes:
    k = (n.bit_length() + 7) // 8
    t = _SHA256_INFO + hashlib.sha256(daten).digest()
    em = b"\x00\x01" + b"\xff" * (k - len(t) - 3) + b"\x00" + t
    return pow(int.from_bytes(em, "big"), d, n).to_bytes(k, "big")


def plan_bauen(katalog: list[str], fragen: list[dict]) -> dict:
    """Nur gueltige Katalog-Eintraege, hoechstens 3 kurze Fragen - so streng wie Nova beim Empfang."""
    from . import abfrageplan as AP

    kat = sorted({k for k in katalog if k in AP.KATALOG})
    fr = []
    for i, f in enumerate(fragen[:AP.MAX_FRAGEN]):
        text = str(f.get("text") or "").strip()[:AP.MAX_FRAGE]
        if not text:
            continue
        fr.append({"id": str(f.get("id") or f"f{int(time.time())}{i}")[:20], "text": text,
                   "auswahl": [str(a).strip()[:40] for a in (f.get("auswahl") or [])[:6] if str(a).strip()]})
    return {"art": "nova-abfrageplan", "version": 1, "erstellt": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "katalog": kat, "fragen": fr}


def plan_text(plan: dict, schluessel: tuple[int, int] | None = None) -> str:
    from . import abfrageplan as AP

    n, d = schluessel or _privater_schluessel()
    roh = json.dumps(plan, ensure_ascii=True, separators=(",", ":")).encode("ascii")

    def b(x: bytes) -> str:
        return base64.urlsafe_b64encode(x).decode("ascii").rstrip("=")

    text = AP.MARKE + b(roh) + "." + b(_signieren(roh, n, d))
    if len(text) > 2000:
        raise ValueError("Der Plan ist zu lang fuer den Rundruf (hoechstens 2000 Zeichen) - Fragen kuerzen.")
    return text


def rundruf_senden(skript_url: str, text: str, schluessel: tuple[int, int] | None = None, post=None) -> None:
    """Wie der Codegenerator: Verwaltungs-Anfrage 'nachricht' an alle (leere Kennung), mit RSA-Unterschrift."""
    import urllib.request

    n, d = schluessel or _privater_schluessel()
    zeit = int(time.time() * 1000)
    sig = base64.b64encode(_signieren(f"nachricht||{zeit}".encode(), n, d)).decode()
    koerper = json.dumps({"app": "Nova", "aktion": "nachricht", "id": "", "zeit": zeit, "sig": sig,
                          "text": text}).encode()
    if post is not None:
        antwort = post(skript_url, koerper)
    else:
        req = urllib.request.Request(skript_url, data=koerper, method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=40) as r:  # noqa: S310 - eigenes Feedback-Skript des Owners
            antwort = json.loads(r.read().decode("utf-8"))
    if not (isinstance(antwort, dict) and antwort.get("ok")):
        raise ValueError("Das Skript hat den Plan abgelehnt: " + str((antwort or {}).get("fehler") or "?"))
