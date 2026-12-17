"""Handy-Fernzugriff: Nova per Telegram vom Smartphone steuern - ohne eigenen Server.

Warum Telegram? Telegram hostet die Nachrichten kostenlos. Dein PC verbindet sich nur nach
aussen (Long-Poll auf https://api.telegram.org) und wartet auf neue Nachrichten - es muss also
KEIN Port freigegeben, KEIN Server gemietet und KEINE feste Adresse eingerichtet werden. Das
laeuft hinter Router und Firewall.

Einrichtung (einmalig): in Telegram den Bot "@BotFather" anschreiben -> /newbot -> Namen
vergeben -> du bekommst einen Token wie "123456:ABC-DEF...". Diesen Token legt Nova in der
.env als TELEGRAM_BOT_TOKEN ab (nie im Repo!). Danach schreibst du deinem eigenen Bot vom
Handy - die erste Nachricht legt fest, WER Nova fernsteuern darf.

Sicherheit:
- Nova gehorcht nur EINER Chat-ID (deiner). Alle anderen Absender werden ignoriert - selbst
  wenn jemand den Bot findet, kann er Nova nicht steuern.
- Der Token ist ein Geheimnis und steht nur lokal in der .env (die .gitignore schuetzt sie).
- Rueckfragen vor heiklen Aktionen gehen ans Handy ("ja"/"nein") - genau wie am PC.
"""
from __future__ import annotations

import json
import logging
import queue
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

logger = logging.getLogger(__name__)

_API = "https://api.telegram.org/bot{token}/{method}"
_DATEI_URL = "https://api.telegram.org/file/bot{token}/{pfad}"
MAX_LEN = 3900  # Telegram erlaubt 4096 Zeichen je Nachricht - mit etwas Reserve.
MAX_DATEI = 20 * 1024 * 1024  # Bot-API: getFile liefert hoechstens 20 MB (Sprachnachricht ~ 80 Minuten)
MAX_FOTO = 10 * 1024 * 1024    # Bot-API sendPhoto: hoechstens 10 MB (Telegram verkleinert Fotos selbst)
MAX_DOKUMENT = 50 * 1024 * 1024  # Bot-API sendDocument: hoechstens 50 MB (volle Qualitaet)
MAX_BILDTEXT = 1024             # Bildunterschrift (caption) - Telegram erlaubt 1024 Zeichen

# Wann zuletzt etwas an das Handy ging (Text oder Bild) - prozessweit, ueber alle HandyRelay-Objekte
# (das Werkzeug "telegram" baut sich sein eigenes). Damit merkt die App, ob Nova eine eingeworfene Handy-
# Nachricht schon selbst beantwortet hat (sonst schickt sie das Ergebnis der Aufgabe hinterher).
_zuletzt_gesendet = 0.0


def zuletzt_gesendet() -> float:
    return _zuletzt_gesendet


def _gesendet_merken() -> None:
    global _zuletzt_gesendet
    _zuletzt_gesendet = time.time()

# Antworten auf eine Rueckfrage ("Darf ich ...?").
_JA = {"ja", "j", "jo", "jep", "jupp", "yes", "y", "ok", "okay", "klar", "mach", "machs",
       "mach es", "los", "go", "passt", "gerne", "sicher", "stimmt"}
_NEIN = {"nein", "n", "nee", "ne", "no", "lass", "lass es", "stopp", "stop", "abbrechen",
         "nicht", "bloss nicht", "auf keinen fall"}
# Den Fernzugriff per Handy-Nachricht beenden.
_STOP = {"stop", "stopp", "/stop", "/stopp", "/ende", "/beenden", "/aus", "aus", "ende", "beenden",
         "stop handy", "handy aus", "fernzugriff aus", "fernzugriff beenden", "feierabend", "schluss"}


class TelegramFehler(RuntimeError):
    """Etwas mit der Telegram-Verbindung stimmt nicht (Token falsch, offline ...)."""


@dataclass
class Nachricht:
    update_id: int
    chat_id: int
    text: str
    von: str = ""        # Vorname des Absenders (nur fuer die Begruessung)
    zeit: int = 0        # wann geschrieben (Unix-Zeit von Telegram)
    bild_id: str = ""    # Foto (groesste Fassung) - Telegram-file_id, "" = keins
    sprach_id: str = ""  # Sprachnachricht/Audio - Telegram-file_id, "" = keine
    sprach_sekunden: int = 0

    @property
    def anzeige(self) -> str:
        """Fuer Anzeige/Rueckstand: Text plus Hinweis auf Foto/Sprachnachricht."""
        teile = []
        if self.sprach_id:
            m, s = divmod(int(self.sprach_sekunden or 0), 60)
            teile.append(f"[Sprachnachricht {m}:{s:02d}]")
        if self.bild_id:
            teile.append("[Foto]")
        if self.text:
            teile.append(self.text)
        return " ".join(teile)


def ist_ja(text: str) -> bool:
    return (text or "").strip().lower().rstrip("!.") in _JA


def ist_nein(text: str) -> bool:
    return (text or "").strip().lower().rstrip("!.") in _NEIN


def ist_stopp(text: str) -> bool:
    return (text or "").strip().lower().rstrip("!.") in _STOP


def _urllib_laden(url: str, timeout: float, max_bytes: int) -> bytes:
    """Datei von Telegram herunterladen (Foto, Sprachnachricht) - hoechstens max_bytes."""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            daten = resp.read(max_bytes + 1)
    except (urllib.error.URLError, OSError) as exc:
        raise TelegramFehler(f"Datei liess sich nicht laden ({type(exc).__name__}). Internet da?") from exc
    if len(daten) > max_bytes:
        raise TelegramFehler("Die Datei ist zu gross (Telegram-Bots duerfen hoechstens 20 MB laden).")
    return daten


def _urllib_transport(token: str, method: str, params: dict, timeout: float) -> dict:
    """Standard-Transport ueber urllib (keine Zusatzpakete noetig)."""
    url = _API.format(token=token, method=method)
    data = urllib.parse.urlencode(params).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            roh = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="replace")
            beschreibung = json.loads(body).get("description", "")
        except Exception:  # noqa: BLE001
            beschreibung = body
        if exc.code in (401, 404):
            raise TelegramFehler("Der Bot-Token stimmt nicht (von @BotFather neu holen).") from exc
        raise TelegramFehler(f"Telegram meldet einen Fehler: {beschreibung or exc}") from exc
    except (urllib.error.URLError, OSError) as exc:
        raise TelegramFehler(f"Keine Verbindung zu Telegram ({exc}). Internet da?") from exc
    try:
        antwort = json.loads(roh)
    except ValueError as exc:
        raise TelegramFehler("Telegram hat etwas Unverstaendliches geschickt.") from exc
    if not antwort.get("ok"):
        raise TelegramFehler(f"Telegram: {antwort.get('description', 'unbekannter Fehler')}")
    return antwort.get("result")


def multipart(felder: dict, datei_feld: str, dateiname: str, inhalt: bytes,
              typ: str = "application/octet-stream") -> tuple[bytes, str]:
    """multipart/form-data von Hand (ohne Zusatz-Bibliothek) -> (Daten, Content-Type)."""
    import secrets

    grenze = "----nova" + secrets.token_hex(12)
    teile: list[bytes] = []
    for name, wert in felder.items():
        teile.append(f"--{grenze}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n".encode("utf-8"))
        teile.append(str(wert).encode("utf-8") + b"\r\n")
    sicher = "".join(c for c in (dateiname or "bild.png") if c.isalnum() or c in "._-") or "bild.png"
    teile.append(f"--{grenze}\r\nContent-Disposition: form-data; name=\"{datei_feld}\"; filename=\"{sicher}\"\r\n"
                 f"Content-Type: {typ}\r\n\r\n".encode("utf-8"))
    teile.append(bytes(inhalt) + b"\r\n")
    teile.append(f"--{grenze}--\r\n".encode("utf-8"))
    return b"".join(teile), f"multipart/form-data; boundary={grenze}"


def _urllib_hochladen(token: str, method: str, felder: dict, datei_feld: str, dateiname: str, inhalt: bytes,
                      timeout: float) -> dict:
    """Datei an die Bot-API schicken (sendPhoto/sendDocument) - wie _urllib_transport, nur als multipart."""
    url = _API.format(token=token, method=method)
    typ = _BILD_TYP.get(Path(dateiname or "").suffix.lower(), "application/octet-stream")
    daten, content_type = multipart(felder, datei_feld, dateiname, inhalt, typ)
    req = urllib.request.Request(url, data=daten, method="POST", headers={"Content-Type": content_type})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            roh = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        beschreibung = ""
        try:
            beschreibung = json.loads(exc.read().decode("utf-8", errors="replace")).get("description", "")
        except Exception:  # noqa: BLE001
            pass
        if exc.code in (401, 404):
            raise TelegramFehler("Der Bot-Token stimmt nicht (von @BotFather neu holen).") from exc
        raise TelegramFehler(f"Telegram meldet einen Fehler: {beschreibung or exc}") from exc
    except (urllib.error.URLError, OSError) as exc:
        raise TelegramFehler(f"Keine Verbindung zu Telegram ({type(exc).__name__}). Internet da?") from exc
    try:
        antwort = json.loads(roh)
    except ValueError as exc:
        raise TelegramFehler("Telegram hat etwas Unverstaendliches geschickt.") from exc
    if not antwort.get("ok"):
        raise TelegramFehler(f"Telegram: {antwort.get('description', 'unbekannter Fehler')}")
    return antwort.get("result")


_BILD_TYP = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
             ".webp": "image/webp", ".bmp": "image/bmp"}


@dataclass
class HandyRelay:
    """Minimaler Telegram-Bot-Client: verbinden, Nachrichten holen, antworten.

    transport(token, method, params, timeout) -> result  ist fuer Tests austauschbar."""
    token: str
    chat_id: int | None = None          # erlaubte Chat-ID; None = erste Nachricht legt sie fest
    transport: Callable[..., object] = _urllib_transport
    offset: int = 0                     # letzte verarbeitete update_id + 1
    bot_name: str = ""
    laden: Callable[[str, float, int], bytes] = _urllib_laden   # Datei-Download (fuer Tests austauschbar)
    hochladen: Callable[..., object] = _urllib_hochladen        # Bild/Datei senden (fuer Tests austauschbar)

    def _call(self, method: str, params: dict | None = None, timeout: float = 35.0):
        return self.transport(self.token, method, params or {}, timeout)

    def datei_holen(self, file_id: str) -> bytes:
        """Laedt ein Foto / eine Sprachnachricht herunter (getFile -> Download). Wirft TelegramFehler."""
        info = self._call("getFile", {"file_id": file_id}, timeout=20.0) or {}
        pfad = info.get("file_path") if isinstance(info, dict) else None
        if not pfad:
            raise TelegramFehler("Telegram gibt die Datei nicht heraus (zu gross oder abgelaufen).")
        if int(info.get("file_size") or 0) > MAX_DATEI:
            raise TelegramFehler("Die Datei ist zu gross (Telegram-Bots duerfen hoechstens 20 MB laden).")
        return self.laden(_DATEI_URL.format(token=self.token, pfad=pfad), 60.0, MAX_DATEI)

    def pruefe(self) -> str:
        """Prueft den Token und merkt sich den Bot-Namen. Wirft TelegramFehler, wenn er nicht geht."""
        info = self._call("getMe", timeout=15.0) or {}
        self.bot_name = info.get("username") or info.get("first_name") or "Bot"
        return self.bot_name

    def sende(self, text: str, chat_id: int | None = None) -> None:
        """Schickt Text ans Handy (lange Texte werden in mehrere Nachrichten geteilt)."""
        ziel = chat_id if chat_id is not None else self.chat_id
        if ziel is None:
            return
        text = (text or "").strip() or "(leer)"
        for stueck in _stuecke(text, MAX_LEN):
            self._call("sendMessage", {"chat_id": ziel, "text": stueck}, timeout=20.0)
        _gesendet_merken()

    def sende_bild(self, daten: bytes, text: str = "", dateiname: str = "bild.png", als_datei: bool = False,
                   chat_id: int | None = None) -> str:
        """Schickt ein Bild ans Handy. Normal als Foto (Telegram zeigt es gleich an, verkleinert es aber);
        als_datei=True - oder wenn es als Foto nicht geht (zu gross, extremes Format) - als Datei in voller
        Qualitaet. Gibt "foto" oder "datei" zurueck. Wirft TelegramFehler."""
        ziel = chat_id if chat_id is not None else self.chat_id
        if ziel is None:
            raise TelegramFehler("Noch kein Handy gekoppelt - schreib deinem Bot einmal vom Handy.")
        daten = bytes(daten or b"")
        if not daten:
            raise TelegramFehler("Das Bild ist leer.")
        if len(daten) > MAX_DOKUMENT:
            raise TelegramFehler("Das Bild ist zu gross fuer Telegram (hoechstens 50 MB).")
        felder = {"chat_id": ziel}
        unterschrift = (text or "").strip()
        if unterschrift:
            felder["caption"] = unterschrift[:MAX_BILDTEXT]
        if not als_datei and len(daten) <= MAX_FOTO:
            try:
                self.hochladen(self.token, "sendPhoto", felder, "photo", dateiname, daten, 60.0)
                _gesendet_merken()
                return "foto"
            except TelegramFehler as exc:
                text_fehler = str(exc).lower()
                # Zu gross/zu breit fuer ein Foto -> als Datei. Andere Fehler (Token, offline) gleich melden.
                if not any(w in text_fehler for w in ("photo", "dimension", "too big", "too large", "invalid")):
                    raise
                logger.info("Handy: Foto ging nicht (%s) - schicke es als Datei.", exc)
        self.hochladen(self.token, "sendDocument", felder, "document", dateiname, daten, 120.0)
        _gesendet_merken()
        return "datei"

    def tippt(self, chat_id: int | None = None) -> None:
        """Zeigt am Handy 'tippt ...' an (nett, aber nicht kritisch)."""
        ziel = chat_id if chat_id is not None else self.chat_id
        if ziel is None:
            return
        try:
            self._call("sendChatAction", {"chat_id": ziel, "action": "typing"}, timeout=10.0)
        except TelegramFehler:
            pass

    def hole(self, timeout: float = 30.0) -> list[Nachricht]:
        """Holt neue Text-Nachrichten (Long-Poll). Nur die der erlaubten Chat-ID - ist noch keine
        festgelegt, kommen alle (der Aufrufer legt dann die erste als Besitzer fest)."""
        result = self._call("getUpdates",
                             {"offset": self.offset, "timeout": int(timeout),
                              "allowed_updates": json.dumps(["message"])},
                             timeout=timeout + 10.0) or []
        return self._auswerten(result)

    def _auswerten(self, result: list) -> list[Nachricht]:
        nachrichten: list[Nachricht] = []
        for update in result:
            uid = int(update.get("update_id", 0))
            if uid < self.offset:          # schon gesehen (Telegram schickt bei Webhooks auch mal doppelt)
                continue
            self.offset = uid + 1
            msg = update.get("message") or {}
            text = msg.get("text") or msg.get("caption") or ""
            chat = msg.get("chat") or {}
            cid = chat.get("id")
            # Fotos (groesste Fassung) und Sprachnachrichten/Audios kommen mit - nicht mehr still verworfen.
            fotos = [f for f in (msg.get("photo") or []) if isinstance(f, dict) and f.get("file_id")]
            bild_id = max(fotos, key=lambda f: int(f.get("width") or 0) * int(f.get("height") or 0)
                          )["file_id"] if fotos else ""
            if not bild_id and isinstance(msg.get("document"), dict) and \
                    str(msg["document"].get("mime_type") or "").startswith("image/"):
                bild_id = msg["document"].get("file_id") or ""     # als Datei geschicktes Foto
            ton = msg.get("voice") or msg.get("audio") or msg.get("video_note") or {}
            sprach_id = ton.get("file_id", "") if isinstance(ton, dict) else ""
            if (not text and not bild_id and not sprach_id) or cid is None:
                continue
            if self.chat_id is not None and int(cid) != int(self.chat_id):
                logger.info("Handy: Nachricht von fremder Chat-ID %s ignoriert", cid)
                continue
            try:
                zeit = int(msg.get("date") or 0)
            except (TypeError, ValueError):
                zeit = 0
            try:
                sekunden = int(ton.get("duration") or 0) if isinstance(ton, dict) else 0
            except (TypeError, ValueError):
                sekunden = 0
            nachrichten.append(Nachricht(update_id=uid, chat_id=int(cid), text=text,
                                         von=chat.get("first_name") or chat.get("username") or "", zeit=zeit,
                                         bild_id=bild_id, sprach_id=sprach_id, sprach_sekunden=sekunden))
        return nachrichten

    def naechste(self, timeout: float = 30.0) -> Nachricht | None:
        """Die naechste einzelne Nachricht (oder None, wenn in der Zeit nichts kam)."""
        nachrichten = self.hole(timeout=timeout)
        return nachrichten[0] if nachrichten else None

    def leeren(self) -> None:
        """Alte, vor dem Start liegengebliebene Nachrichten ueberspringen (nicht abarbeiten)."""
        result = self._call("getUpdates", {"offset": -1, "timeout": 0}, timeout=15.0) or []
        for update in result:
            uid = int(update.get("update_id", 0))
            if uid >= self.offset:
                self.offset = uid + 1


class WebhookRelay(HandyRelay):
    """Fuer die Cloud: Telegram SCHICKT die Nachrichten (Webhook) statt dass Nova fragt (getUpdates).
    So weckt eine Nachricht eine schlafende Cloud-Nova auf (z.B. Render: schlaeft nach 15 Min. ohne Besuch).
    Die Webhook-Route des Servers wirft die Updates mit einwerfen() hier ein; die Fernzugriffs-Schleife
    holt sie wie gewohnt mit naechste() ab."""
    kein_rueckstand = True               # nichts "fuer spaeter" ablegen - in der Cloud wird gleich geantwortet
    still = True                         # keine Begruessung bei jedem Aufwachen

    def __init__(self, token: str, chat_id: int | None = None, transport=_urllib_transport):
        super().__init__(token, chat_id=chat_id, transport=transport)
        self._eingang: queue.Queue = queue.Queue(maxsize=200)
        self.wecken: Callable[[], None] | None = None   # Fernzugriff starten, falls er gerade nicht laeuft

    def webhook_setzen(self, url: str, geheim: str) -> None:
        self._call("setWebhook", {"url": url, "secret_token": geheim,
                                  "allowed_updates": json.dumps(["message"])}, timeout=20.0)

    def einwerfen(self, update: dict) -> None:
        for n in self._auswerten([update] if isinstance(update, dict) else []):
            try:
                self._eingang.put_nowait(n)
            except queue.Full:
                logger.warning("Handy: zu viele Nachrichten auf einmal - eine verworfen")
        if self.wecken is not None:
            try:
                self.wecken()
            except Exception:  # noqa: BLE001
                logger.exception("Handy: Fernzugriff liess sich nicht starten")

    def hole(self, timeout: float = 30.0) -> list[Nachricht]:
        try:
            erste = self._eingang.get(timeout=timeout) if timeout > 0 else self._eingang.get_nowait()
        except queue.Empty:
            return []
        alle = [erste]
        while True:
            try:
                alle.append(self._eingang.get_nowait())
            except queue.Empty:
                return alle

    def naechste(self, timeout: float = 30.0) -> Nachricht | None:
        try:
            return self._eingang.get(timeout=timeout)
        except queue.Empty:
            return None

    def leeren(self) -> None:
        while not self._eingang.empty():
            self._eingang.get_nowait()


def kopplungs_code() -> str:
    """6-stelliger Code, den nur du am PC siehst - wer ihn dem Bot schickt, ist der Besitzer."""
    import secrets

    return f"{secrets.randbelow(10 ** 6):06d}"


def ist_kopplung(text: str, code: str) -> bool:
    """True nur, wenn die Nachricht GENAU der Code ist (nur Leerzeichen werden entfernt). KEIN
    Teilstring-Treffer: sonst koennte ein Fremder mit einer einzigen langen Ziffernkette (die sehr
    viele moegliche 6-stellige Codes enthaelt) die Kopplung mit wenigen Nachrichten erraten und sich so
    als Besitzer eintragen."""
    if not code:
        return False
    return "".join(str(text or "").split()) == str(code).strip()


# -- Nachrichten, die ankamen, waehrend der PC/Nova aus war --------------------------------------
# Telegram hebt Nachrichten an den Bot rund 24 Stunden auf. Beim naechsten Start holt Nova sie ab,
# legt sie hier lokal ab (bleiben auch, wenn du "spaeter" sagst oder das Fenster schliesst) und fragt
# nach, ob sie sie umsetzen soll. Nur Nachrichten der festgelegten Chat-ID (siehe HandyRelay.hole).
MAX_OFFEN = 50
MAX_OFFEN_TEXT = 2000


def rueckstand_holen(relay: HandyRelay, max_runden: int = 20) -> list[Nachricht]:
    """Holt alle liegengebliebenen Nachrichten (ohne zu warten). Der letzte, leere Abruf bestaetigt sie
    bei Telegram - sie kommen also nicht noch einmal. Ohne festgelegte Chat-ID: nichts (sonst kaemen
    auch Fremde durch)."""
    if relay.chat_id is None or getattr(relay, "kein_rueckstand", False):
        return []
    alle: list[Nachricht] = []
    for _ in range(max_runden):
        neu = relay.hole(timeout=0)
        if not neu:
            break
        alle.extend(neu)
    return alle


def _offen_pfad(root) -> Path:
    return Path(root) / "data" / "handy_offen.json"


def offen_laden(root) -> list[dict]:
    try:
        roh = json.loads(_offen_pfad(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for e in roh if isinstance(roh, list) else []:
        if isinstance(e, dict) and str(e.get("text", "")).strip():
            try:
                zeit = int(e.get("zeit") or 0)
            except (TypeError, ValueError):
                zeit = 0
            out.append({"text": str(e["text"])[:MAX_OFFEN_TEXT], "zeit": zeit})
    return out[-MAX_OFFEN:]


def offen_hinzufuegen(root, nachrichten: list[Nachricht]) -> int:
    """Haengt neue Nachrichten an die gespeicherte Liste (Stopwoerter nicht). Gibt die Anzahl neuer zurueck."""
    neu = [{"text": n.anzeige.strip()[:MAX_OFFEN_TEXT], "zeit": int(n.zeit or 0)}
           for n in nachrichten if n.anzeige.strip() and (n.bild_id or n.sprach_id or not ist_stopp(n.text))]
    if not neu:
        return 0
    liste = (offen_laden(root) + neu)[-MAX_OFFEN:]
    pfad = _offen_pfad(root)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(liste, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(neu)


def offen_leeren(root) -> None:
    try:
        _offen_pfad(root).unlink()
    except OSError:
        pass


def offen_entfernen(root, erledigt: list[dict]) -> None:
    """Entfernt genau diese Eintraege (was waehrend der Nachfrage neu dazukam, bleibt)."""
    rest = offen_laden(root)
    for e in erledigt:
        for i, r in enumerate(rest):
            if r["text"] == e.get("text") and r["zeit"] == e.get("zeit", 0):
                del rest[i]
                break
    if not rest:
        offen_leeren(root)
        return
    _offen_pfad(root).write_text(json.dumps(rest, ensure_ascii=False, indent=2), encoding="utf-8")


def _wann(zeit: int) -> str:
    if not zeit:
        return ""
    try:
        return time.strftime("%d.%m. %H:%M", time.localtime(zeit))
    except (OverflowError, OSError, ValueError):
        return ""


def offen_frage(liste: list[dict]) -> str:
    """Text fuer die Nachfrage beim Start (kurz gefasst)."""
    zeilen = []
    for e in liste[:10]:
        wann = _wann(e.get("zeit", 0))
        text = e["text"] if len(e["text"]) <= 300 else e["text"][:300] + " ..."
        zeilen.append(f"- {wann + ': ' if wann else ''}{text}")
    if len(liste) > 10:
        zeilen.append(f"- ... und {len(liste) - 10} weitere")
    eins = len(liste) == 1
    return ("Waehrend ich aus war, hast du mir vom Handy " + ("eine Nachricht" if eins else f"{len(liste)} Nachrichten")
            + " geschickt:\n\n" + "\n".join(zeilen) + "\n\nSoll ich " + ("das" if eins else "das alles")
            + " jetzt umsetzen?")


def offen_auftrag(liste: list[dict]) -> str:
    """Der Auftrag an die KI, wenn du "ja" sagst (alle Nachrichten in einer Runde, in Reihenfolge)."""
    zeilen = []
    for i, e in enumerate(liste, 1):
        wann = _wann(e.get("zeit", 0))
        zeilen.append(f"{i}) {'[' + wann + '] ' if wann else ''}{e['text']}")
    return ("\U0001F4F1 Vom Handy, waehrend du (der PC) aus warst:\n" + "\n".join(zeilen)
            + "\n\nSetz das jetzt bitte um. Ist etwas unklar oder inzwischen ueberholt, frag kurz nach.")


def _stuecke(text: str, grenze: int) -> list[str]:
    """Teilt langen Text moeglichst an Zeilengrenzen in Stuecke <= grenze."""
    if len(text) <= grenze:
        return [text]
    stuecke: list[str] = []
    rest = text
    while len(rest) > grenze:
        schnitt = rest.rfind("\n", 0, grenze)
        if schnitt <= 0:
            schnitt = grenze
        stuecke.append(rest[:schnitt].rstrip("\n"))
        rest = rest[schnitt:].lstrip("\n")
    if rest:
        stuecke.append(rest)
    return stuecke


BEGRUESSUNG = (
    "Hallo! Ich bin {name} und hoere jetzt auf dein Handy. Schreib mir, was ich am PC tun soll - "
    "du kannst mir auch Sprachnachrichten und Fotos schicken.\n"
    "Bildschirmfoto sofort: /bild (nur Monitor 2: /bild 2, ein Fenster: /fenster discord).\n"
    "Zum Beenden: schreib \"stop\" (oder am PC Strg+C)."
)

# Sofort-Befehle vom Handy: laufen OHNE Gehirn und auch, waehrend Nova gerade an etwas anderem arbeitet.
SCHNELLBEFEHLE = ("/bild", "/screenshot", "/bildschirm", "/fenster")
LISTEN_BEFEHLE = ("/liste", "/auftraege", "/auftr\u00e4ge", "/todo", "/stand")   # offene Auftraege (Strichliste)


@dataclass
class Schnellbild:
    ok: bool
    text: str      # ok: was fotografiert wurde; sonst die Erklaerung fuer das Handy


def schnellbild_senden(relay: "HandyRelay", text: str, root=None, aufnahme=None) -> Schnellbild | None:
    """/bild [Monitor] bzw. /fenster <Titel>: Bildschirmfoto machen und sofort ans Handy schicken - ohne Gehirn.
    None = kein Sofort-Befehl. Das Codewort (Sperre) gilt auch hier."""
    befehl = schnellbefehl(text)
    if befehl is None or befehl[0] == "liste":
        return None
    from . import bildschirm_foto as BF
    from . import codewort

    if not codewort.frei(root):
        return Schnellbild(False, codewort.SPERR_HINWEIS)
    art, rest = befehl
    aufnahme = aufnahme or BF.Aufnahme()
    try:
        if art == "fenster":
            foto = aufnahme.fenster(rest)
        else:
            foto = aufnahme.bildschirm(int(rest) if rest.isdigit() else 0)
    except BF.FotoFehler as exc:
        return Schnellbild(False, str(exc))
    daten, name = foto.png, "bildschirm.png"
    if len(daten) > MAX_FOTO:
        kleiner = BF.als_jpeg(daten)
        if kleiner and len(kleiner) <= MAX_FOTO:
            daten, name = kleiner, "bildschirm.jpg"
    try:
        relay.sende_bild(daten, text=foto.was, dateiname=name)
    except TelegramFehler as exc:
        return Schnellbild(False, f"Das Bild kam nicht an: {exc}")
    return Schnellbild(True, foto.was)


def schnellbefehl(text: str) -> tuple[str, str] | None:
    """'/bild 2' -> ("bild", "2"); '/fenster Discord' -> ("fenster", "Discord"); sonst None."""
    teile = (text or "").strip().split(maxsplit=1)
    if not teile:
        return None
    kopf = teile[0].lower().split("@", 1)[0]     # Telegram haengt in Gruppen "@botname" an
    if kopf in LISTEN_BEFEHLE:
        return "liste", ""
    if kopf not in SCHNELLBEFEHLE:
        return None
    rest = teile[1].strip() if len(teile) > 1 else ""
    return ("fenster" if kopf == "/fenster" else "bild"), rest

HILFE = (
    "Fernzugriff per Telegram - Nova vom Handy steuern, ohne eigenen Server.\n"
    "So richtest du es EINMAL ein:\n"
    "  1) In Telegram den Bot \"@BotFather\" anschreiben, dann /newbot, und einen Namen vergeben.\n"
    "  2) Du bekommst einen Token wie 123456:ABC-DEF... . Den gibst du Nova so:\n"
    "       /handy token 123456:ABC-DEF...\n"
    "  3) Danach nochmal /handy: schreib deinem Bot vom Handy aus - die erste Nachricht legt\n"
    "     fest, dass NUR du Nova fernsteuern darfst. Alle anderen Absender werden ignoriert.\n"
    "Bildschirmfoto aufs Handy: schreib dem Bot /bild (Monitor 2: /bild 2, ein Fenster: /fenster discord).\n"
    "Offene Auftraege mit Strichliste: /liste\n"
    "Beenden: /handy aus (oder im Terminal Strg+C). Der Token bleibt lokal in der .env."
)


_SPRACH_HINWEIS = "[Sprachnachricht vom Handy, per Spracherkennung - kann Hoerfehler haben]: "

# Rueckgabe von beantworte(): "Nova antwortet selbst" (die Nachricht ging als Einwurf in eine laufende Aufgabe).
STILL = "\x00still\x00"


def medien_beantworten(relay: HandyRelay, msg: Nachricht, beantworte: Callable[[str], str],
                       hoeren: Callable[[bytes], str] | None = None,
                       bild_antwort: Callable[[str, list[bytes]], str] | None = None) -> str:
    """Eine Handy-Nachricht beantworten - auch Sprachnachrichten (erst in Text umwandeln) und Fotos
    (an das Gehirn mitgeben). Ohne passenden Helfer eine freundliche Erklaerung statt Stille."""
    text = (msg.text or "").strip()
    gehoert = ""
    if msg.sprach_id:
        if hoeren is None:
            return "Sprachnachrichten kann ich hier noch nicht anhoeren - schreib es mir bitte kurz."
        try:
            gehoert = (hoeren(relay.datei_holen(msg.sprach_id)) or "").strip()
        except Exception as exc:  # noqa: BLE001 - lieber erklaeren als schweigen
            logger.warning("Handy: Sprachnachricht nicht verstanden: %s", exc)
            return f"Deine Sprachnachricht konnte ich nicht anhoeren ({exc}). Schreib es mir bitte."
        if not gehoert:
            return "In deiner Sprachnachricht habe ich nichts verstanden - sprich sie nochmal oder schreib es mir."
        text = (text + "\n" if text else "") + _SPRACH_HINWEIS + gehoert
    if msg.bild_id:
        if bild_antwort is None:
            return "Fotos kann ich hier noch nicht ansehen - beschreib mir bitte, was drauf ist."
        try:
            bild = relay.datei_holen(msg.bild_id)
        except TelegramFehler as exc:
            return f"Das Foto konnte ich nicht laden ({exc})."
        antwort = bild_antwort(text or "Schau dir das Foto an und sag mir kurz, was du siehst.", [bild])
    else:
        antwort = beantworte(text)
    if gehoert and antwort != STILL:   # zur Kontrolle: was Nova verstanden hat (Hoerfehler fallen so sofort auf)
        kurz = gehoert if len(gehoert) <= 300 else gehoert[:300] + " \u2026"
        antwort = f"\U0001F3A4 Verstanden: \u201e{kurz}\u201c\n\n{(antwort or '').strip()}"
    return antwort


def relais_schleife(relay: HandyRelay,
                    beantworte: Callable[[str], str],
                    stop_event,
                    melde: Callable[[str, str], None] | None = None,
                    poll_timeout: float = 30.0,
                    hoeren: Callable[[bytes], str] | None = None,
                    bild_antwort: Callable[[str, list[bytes]], str] | None = None,
                    befehl: Callable[[str], str | None] | None = None) -> str:
    """Die eigentliche Fernzugriffs-Schleife (fuer Terminal UND App gleich).

    beantworte(text) -> Antworttext (ruft die KI auf). Rueckfragen vor heiklen Aktionen laufen
        NICHT hier, sondern ueber den beim Start gesetzten confirm_fn des Berechtigungssystems.
    stop_event: threading.Event - gesetzt = aufhoeren.
    melde(richtung, text): optionale Anzeige am PC ('rein' = vom Handy, 'raus' = Antwort).
    hoeren(audio-bytes) -> Text: Sprachnachrichten anhoeren (None = freundlich ablehnen).
    bild_antwort(text, [bild-bytes]) -> Antworttext: Fotos ansehen (None = freundlich ablehnen).
    befehl(text) -> Antworttext oder None: Sofort-Befehle (z.B. /bild) ohne Gehirn; None = kein Befehl.
        Antworttext "" = schon erledigt (z.B. das Bild ist da), nichts mehr schicken.
    antwort == STILL: Nova beantwortet die Nachricht selbst (Einwurf in die laufende Aufgabe) - nichts schicken.
    Gibt den Grund der Rueckkehr zurueck ('handy', 'pc', 'fehler')."""
    def _melde(richtung: str, text: str) -> None:
        if melde:
            try:
                melde(richtung, text)
            except Exception:  # noqa: BLE001
                pass

    try:
        while not stop_event.is_set():
            try:
                msg = relay.naechste(timeout=poll_timeout)
            except TelegramFehler as exc:
                logger.warning("Handy: %s", exc)
                # "Conflict": ein zweiter Nova (z.B. in der Cloud) liest denselben Bot - laenger warten.
                time.sleep(30.0 if "conflict" in str(exc).lower() else 5.0)
                continue
            if msg is None:
                continue
            if not msg.sprach_id and not msg.bild_id and ist_stopp(msg.text):
                relay.sende("Alles klar, ich hoere auf dein Handy jetzt nicht mehr. Bis spaeter!")
                return "handy"
            _melde("rein", msg.anzeige)
            if befehl is not None and not msg.sprach_id and not msg.bild_id and schnellbefehl(msg.text):
                try:
                    kurz = befehl(msg.text)
                except Exception as exc:  # noqa: BLE001 - ein Fehler darf den Fernzugriff nicht beenden
                    logger.warning("Handy: Sofort-Befehl ging nicht: %s", exc)
                    kurz = f"Das ging nicht: {exc}"
                if kurz is not None:
                    if kurz:
                        _melde("raus", kurz)
                        try:
                            relay.sende(kurz)
                        except TelegramFehler as exc:
                            logger.warning("Handy: Antwort kam nicht an (%s)", exc)
                    continue
            relay.tippt()
            try:
                antwort = medien_beantworten(relay, msg, beantworte, hoeren, bild_antwort)
            except Exception as exc:  # noqa: BLE001 - ein Fehler darf den Fernzugriff nicht beenden
                logger.exception("Handy: Fehler bei der Antwort")
                relay.sende(f"Da ist etwas schiefgegangen: {exc}. Versuch es nochmal.")
                continue
            if antwort == STILL:      # als Einwurf in die laufende Aufgabe gegeben - Nova antwortet selbst
                continue
            antwort = (antwort or "").strip() or "(keine Antwort)"
            _melde("raus", antwort)
            try:
                relay.sende(antwort)
            except TelegramFehler as exc:
                logger.warning("Handy: Antwort kam nicht an (%s)", exc)
    except KeyboardInterrupt:
        return "pc"
    return "pc" if stop_event.is_set() else "fehler"
