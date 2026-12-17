"""Nova-Telefon mit eigener SIM-Karte: eine ECHTE Telefonnummer ueber einen USB-LTE-Stick mit Sprachfunktion -
ganz ohne Telefonie-Dienste wie Vonage oder Bland (Owner-Wunsch 15.12.2026: "eigene Nummer, alles selber").

Die Nummer kommt von der SIM-Karte (Netzbetreiber - ohne den gibt es keine Telefonnummer). Alles andere macht Nova
selbst auf dem PC: waehlen, abnehmen, zuhoeren (eigene Spracherkennung), antworten (eigene Stimme), auflegen.

Unterstuetzte Sticks (Sprache ueber USB):
- SIMCom SIM7600 (z.B. "Waveshare SIM7600G-H 4G Dongle"): AT+CPCMREG=1 schickt den Ton als PCM (8 kHz, 16 Bit,
  mono) ueber den eigenen "Audio"-COM-Port des Sticks.
- Quectel EC25/EG25: AT+QPCMV=1,0 schickt den Ton ueber einen zweiten COM-Port ("NMEA"-Port) im selben Format.

Bausteine:
1. Seriell (Windows, ohne Zusatzpaket): COM-Ports per PowerShell/WMI finden (Name verraet AT- und Audio-Port),
   Port ueber ctypes (CreateFileW/SetCommState) oeffnen. pyserial wird genommen, falls es da ist.
2. Modem: AT-Befehle mit Antwort-Erkennung, ein Lese-Faden verteilt die unaufgeforderten Meldungen
   (RING, +CLIP, VOICE CALL: BEGIN/END, NO CARRIER, BUSY, NO ANSWER) als Ereignisse.
3. Sprachkanal: 20-ms-Rahmen (320 Byte) lesen/schreiben, Sprechpausen-Erkennung ueber die Lautstaerke, Umrechnen
   8 <-> 16 kHz fuer Spracherkennung und Stimme.
4. Gespraech (SimGespraech): dieselbe Schnittstelle wie das Vonage-Gespraech (anruf_gespraech.Gespraech) - sagen,
   fragen, darf_ich, auflegen, beendet - damit der Controller seinen Ablauf (Auftrag -> Werkzeuge -> Antwort
   vorlesen, Rueckfragen am Telefon) unveraendert benutzen kann.
5. Schutzregeln: Sonderrufnummern/Notruf/Ausland gesperrt, fremde Nummern nur nach Rueckfrage, eingehend bekommen
   nur die eigenen Nummern Nova (und nur mit lesenden Werkzeugen, weil Rufnummern faelschbar sind), alle anderen
   je nach Einstellung "fremde" den Anrufbeantworter, die Sekretaerin (assistant/sekretaerin.py: fragt nach Name
   und Anliegen, wimmelt Werbung/Betrug ab, meldet Dringendes sofort, schreibt Anrufnotizen - ohne Werkzeuge)
   oder gar nichts. Die SIM-PIN steht nur in der .env (TELEFON_SIM_PIN) und geht nie an die KI.
6. Simulator: ein gespielter Stick fuer Tests (und zum Ausprobieren ohne Hardware).

NOCH NICHT AM ECHTEN STICK GETESTET - gebaut nach den AT-Handbuechern von SIMCom und Quectel.
"""
from __future__ import annotations

import array
import json
import math
import os
import queue
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .logging_setup import get_logger

logger = get_logger()

RATE = 8000                 # Telefon-Ton: 8 kHz, 16 Bit, mono
RAHMEN_BYTES = 320          # 20 ms
RAHMEN_SEK = 0.02
MAX_PRO_TAG = 10
STANDARD_MINUTEN = 10

# ================================================================================ Schutzregeln
_SPERREN = (
    (re.compile(r"^\+49(900|137|138|180|118|700|12\d|19[0-4]|1180|1181)"), "Sonder- oder Mehrwertnummer"),
    (re.compile(r"^\+?(110|112|115|116\d{3})$"), "Notruf/Sondernummer"),
)
NOTRUF = re.compile(r"^(?:\+49)?(?:110|112)$")


def nummer_normalisieren(text: str) -> str | None:
    from .anruf import normalisiere_nummer

    roh = re.sub(r"[\s()/.\-]", "", str(text or ""))
    if re.fullmatch(r"\+?\d{3,6}", roh) and not roh.startswith(("0", "+")):
        return roh                                          # Kurz-/Notrufnummern bleiben, wie sie sind
    return normalisiere_nummer(text)


def nummer_pruefen(nummer: str, *, ausland: bool = False) -> tuple[bool, str]:
    """Darf Nova diese Nummer waehlen? -> (ok, Grund). Gesperrt: Notruf, Sonder-/Mehrwertnummern, Ausland
    (nur mit Einstellung), Unfug."""
    n = nummer_normalisieren(nummer)
    if not n:
        return False, "keine gueltige Telefonnummer"
    if NOTRUF.match(n) or re.fullmatch(r"\d{3,6}", n):
        return False, "Notruf- und Kurznummern waehlt Nova nie selbst - bitte selbst anrufen"
    for muster, grund in _SPERREN:
        if muster.match(n):
            return False, f"{grund} (kostet extra) - gesperrt"
    if not n.startswith("+49") and not ausland:
        return False, "Auslandsnummer - in den Telefon-Einstellungen erst erlauben"
    return True, ""


def besitzer_nummern(einstellung: str = "", env: dict | None = None) -> set[str]:
    """Die eigenen Nummern deines Menschen: Einstellung (Komma-Liste) + ANRUF_NUMMER aus der .env."""
    env = env if env is not None else os.environ
    roh = [x.strip() for x in re.split(r"[,;]+", str(einstellung or "")) if x.strip()]
    if env.get("ANRUF_NUMMER"):
        roh.append(env["ANRUF_NUMMER"])
    return {n for n in (nummer_normalisieren(x) for x in roh) if n}


FREMDE_ROLLEN = ("anrufbeantworter", "sekretaerin", "ablehnen")


def eingehend_rolle(nummer: str | None, besitzer: set[str], modus: str, fremde: str = "anrufbeantworter") -> str:
    """Wer darf mit Nova sprechen? -> 'nova' (Gespraech, nur lesende Werkzeuge) | fuer alle anderen die Einstellung
    `fremde`: 'anrufbeantworter' (Standard) | 'sekretaerin' | 'ablehnen'."""
    modus = (modus or "besitzer").lower()
    if modus == "aus":
        return "ablehnen"
    n = nummer_normalisieren(nummer or "") if nummer else None
    if modus == "alle" or (n and n in besitzer):
        return "nova"
    fremde = str(fremde or "").strip().lower()
    return fremde if fremde in FREMDE_ROLLEN else "anrufbeantworter"


def pin_aus_env(env: dict | None = None) -> str:
    """SIM-PIN nur aus der .env/Umgebung - nie aus settings.toml, nie an die KI, nie ins Protokoll."""
    pin = str((env if env is not None else os.environ).get("TELEFON_SIM_PIN", "")).strip()
    return pin if re.fullmatch(r"\d{4,8}", pin) else ""


# ================================================================================ Seriell
class SeriellFehler(RuntimeError):
    pass


def ports_finden(ps: Callable | None = None) -> list[dict]:
    """COM-Ports mit Anzeigenamen (z.B. 'SimTech HS-USB AT Port 9001 (COM5)'). [] ohne Windows/Fehler."""
    skript = ("Get-CimInstance Win32_PnPEntity | Where-Object { $_.Name -match '\\(COM\\d+\\)' } | "
              "ForEach-Object { [pscustomobject]@{ name = $_.Name } } | ConvertTo-Json -Compress")
    try:
        if ps is None:
            from .sicherheit import _powershell as ps
        roh = ps(skript, {}, 20) or ""
        daten = json.loads(roh) if roh.strip() else []
    except Exception:  # noqa: BLE001
        return []
    if isinstance(daten, dict):
        daten = [daten]
    aus = []
    for d in daten or []:
        name = str((d or {}).get("name") or "")
        m = re.search(r"\((COM\d+)\)", name)
        if m:
            aus.append({"port": m.group(1), "name": name})
    return aus


def ports_zuordnen(ports: list[dict]) -> dict:
    """Welcher Port ist der AT-Port, welcher der Ton-Port? -> {'at', 'audio', 'art'} (art: sim7600|quectel|'')."""
    at = audio = ""
    art = ""
    for p in ports:
        name = p["name"].lower()
        if "simtech" in name or "sim7600" in name or "simcom" in name:
            art = art or "sim7600"
            if "audio" in name:
                audio = p["port"]
            elif "at port" in name and not at:
                at = p["port"]
        elif "quectel" in name:
            art = art or "quectel"
            if "nmea" in name:
                audio = p["port"]
            elif "at port" in name and not at:
                at = p["port"]
    return {"at": at, "audio": audio, "art": art}


class WinSeriell:
    """Ein COM-Port unter Windows ueber die Win32-API (ohne pyserial)."""

    def __init__(self, port: str, baud: int = 115200):
        import ctypes
        from ctypes import wintypes

        self._k = ctypes.windll.kernel32
        self._ct = ctypes
        self._wt = wintypes
        pfad = port if port.startswith("\\\\.\\") else "\\\\.\\" + port
        self._k.CreateFileW.restype = wintypes.HANDLE      # 64-Bit-Handles nicht abschneiden
        self._k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        h = self._k.CreateFileW(pfad, 0xC0000000, 0, None, 3, 0, None)   # GENERIC_READ|WRITE, OPEN_EXISTING
        if not h or h == ctypes.c_void_p(-1).value:
            raise SeriellFehler(f"{port} laesst sich nicht oeffnen (belegt oder nicht da)")
        self._h = wintypes.HANDLE(h)        # immer als HANDLE uebergeben (sonst schneidet ctypes auf 32 Bit ab)

        class DCB(ctypes.Structure):
            _fields_ = [("DCBlength", wintypes.DWORD), ("BaudRate", wintypes.DWORD), ("flags", wintypes.DWORD),
                        ("wReserved", wintypes.WORD), ("XonLim", wintypes.WORD), ("XoffLim", wintypes.WORD),
                        ("ByteSize", ctypes.c_ubyte), ("Parity", ctypes.c_ubyte), ("StopBits", ctypes.c_ubyte),
                        ("XonChar", ctypes.c_char), ("XoffChar", ctypes.c_char), ("ErrorChar", ctypes.c_char),
                        ("EofChar", ctypes.c_char), ("EvtChar", ctypes.c_char), ("wReserved1", wintypes.WORD)]

        class TIMEOUTS(ctypes.Structure):
            _fields_ = [(n, wintypes.DWORD) for n in ("ReadIntervalTimeout", "ReadTotalTimeoutMultiplier",
                                                      "ReadTotalTimeoutConstant", "WriteTotalTimeoutMultiplier",
                                                      "WriteTotalTimeoutConstant")]

        dcb = DCB()
        dcb.DCBlength = ctypes.sizeof(DCB)
        self._k.GetCommState(self._h, ctypes.byref(dcb))
        dcb.BaudRate, dcb.ByteSize, dcb.Parity, dcb.StopBits = baud, 8, 0, 0
        dcb.flags = 0x1 | 0x10 | 0x1000            # fBinary, DTR an, RTS an
        if not self._k.SetCommState(self._h, ctypes.byref(dcb)):
            self.close()
            raise SeriellFehler(f"{port}: Einstellungen nicht setzbar")
        self._TIMEOUTS = TIMEOUTS
        self._timeout_ms = -1

    def _timeout(self, sek: float) -> None:
        ms = max(1, int(sek * 1000))
        if ms == self._timeout_ms:
            return
        t = self._TIMEOUTS(0xFFFFFFFF, 0xFFFFFFFF, ms, 0, 2000)   # kommt was an: sofort zurueck
        self._k.SetCommTimeouts(self._h, self._ct.byref(t))
        self._timeout_ms = ms

    def read(self, n: int, timeout: float = 0.2) -> bytes:
        self._timeout(timeout)
        puffer = self._ct.create_string_buffer(n)
        gelesen = self._wt.DWORD(0)
        if not self._k.ReadFile(self._h, puffer, n, self._ct.byref(gelesen), None):
            raise SeriellFehler("Lesen vom Stick ging nicht (abgezogen?)")
        return puffer.raw[:gelesen.value]

    def write(self, daten: bytes) -> None:
        geschrieben = self._wt.DWORD(0)
        if not self._k.WriteFile(self._h, daten, len(daten), self._ct.byref(geschrieben), None):
            raise SeriellFehler("Schreiben zum Stick ging nicht (abgezogen?)")

    def close(self) -> None:
        h, self._h = getattr(self, "_h", None), None
        if h:
            self._k.CloseHandle(h)


def port_oeffnen(port: str):
    """pyserial, falls vorhanden - sonst die eigene Win32-Anbindung."""
    try:
        import serial  # type: ignore

        s = serial.Serial(port, 115200, timeout=0.2)

        class _Pys:
            def read(self, n: int, timeout: float = 0.2) -> bytes:
                s.timeout = timeout
                return s.read(n)

            def write(self, daten: bytes) -> None:
                s.write(daten)

            def close(self) -> None:
                s.close()

        return _Pys()
    except ImportError:
        return WinSeriell(port)
    except Exception as exc:  # noqa: BLE001
        raise SeriellFehler(f"{port}: {exc}") from exc


# ================================================================================ Modem (AT-Befehle)
@dataclass
class Ereignis:
    art: str                # klingeln | verbunden | beendet | besetzt | keine_antwort | kein_netz
    nummer: str = ""
    text: str = ""


_URC = re.compile(r"^(RING|\+CLIP:|VOICE CALL:|NO CARRIER|BUSY|NO ANSWER|MISSED_CALL|\+CRING:|CONNECT|"
                  r"\+CPIN: NOT READY|\+QIND|\+CMTI|NO DIALTONE)")
_ENDE = re.compile(r"^(OK|ERROR|\+CME ERROR:.*|\+CMS ERROR:.*)$")


class Modem:
    """AT-Befehle an den Stick. Ein Lese-Faden trennt Antworten von unaufgeforderten Meldungen."""

    def __init__(self, port, ereignis_fn: Callable[[Ereignis], None] | None = None):
        self.port = port
        self.ereignis_fn = ereignis_fn
        self.art = ""
        self.modell = ""
        self._antworten: "queue.Queue[str]" = queue.Queue()
        self._sperre = threading.Lock()
        self._stopp = threading.Event()
        self._rest = b""
        self._klingelt_von = ""
        self._faden = threading.Thread(target=self._lesen, name="sim-modem", daemon=True)
        self._faden.start()

    # -- Lesen -----------------------------------------------------------------------------------
    def _lesen(self) -> None:
        while not self._stopp.is_set():
            try:
                daten = self.port.read(256, 0.2)
            except Exception:  # noqa: BLE001 - abgezogen
                self._melden(Ereignis("getrennt"))
                return
            if not daten:
                continue
            self._rest += daten
            while b"\n" in self._rest:
                zeile, self._rest = self._rest.split(b"\n", 1)
                text = zeile.decode("ascii", errors="replace").strip()
                if text:
                    self._zeile(text)

    def _zeile(self, text: str) -> None:
        if _URC.match(text):
            self._urc(text)
        else:
            self._antworten.put(text)

    def _urc(self, text: str) -> None:
        if text.startswith("+CLIP:"):
            m = re.search(r'\+CLIP:\s*"([^"]*)"', text)
            self._klingelt_von = m.group(1) if m else ""
            self._melden(Ereignis("klingeln", nummer=self._klingelt_von))
        elif text in ("RING",) or text.startswith("+CRING:"):
            self._melden(Ereignis("klingeln", nummer=self._klingelt_von))
        elif text.startswith("VOICE CALL: BEGIN") or text == "CONNECT":
            self._melden(Ereignis("verbunden"))
        elif text.startswith("VOICE CALL: END") or text == "NO CARRIER":
            self._klingelt_von = ""
            self._melden(Ereignis("beendet", text=text))
        elif text == "BUSY":
            self._melden(Ereignis("besetzt"))
        elif text in ("NO ANSWER", "NO DIALTONE"):
            self._melden(Ereignis("keine_antwort"))
        elif text.startswith("MISSED_CALL"):
            self._melden(Ereignis("verpasst", text=text))

    def _melden(self, e: Ereignis) -> None:
        if self.ereignis_fn:
            try:
                self.ereignis_fn(e)
            except Exception:  # noqa: BLE001
                logger.debug("Telefon-Ereignis nicht verarbeitet", exc_info=True)

    # -- Befehle ---------------------------------------------------------------------------------
    def befehl(self, cmd: str, timeout: float = 5.0, geheim: bool = False) -> list[str]:
        """Befehl senden, Antwortzeilen bis OK/ERROR sammeln. Wirft SeriellFehler bei ERROR/Zeitueberschreitung."""
        with self._sperre:
            while not self._antworten.empty():
                self._antworten.get_nowait()
            self.port.write((cmd + "\r").encode("ascii"))
            zeilen: list[str] = []
            ende = time.monotonic() + timeout
            while True:
                rest = ende - time.monotonic()
                if rest <= 0:
                    raise SeriellFehler(f"keine Antwort auf {'AT-Befehl (PIN)' if geheim else cmd}")
                try:
                    z = self._antworten.get(timeout=min(rest, 0.5))
                except queue.Empty:
                    continue
                if z == cmd or z.startswith("AT"):
                    continue                                  # Echo
                if _ENDE.match(z):
                    if z != "OK":
                        raise SeriellFehler(f"{'PIN' if geheim else cmd}: {z}")
                    return zeilen
                zeilen.append(z)

    def _wert(self, cmd: str, praefix: str, timeout: float = 5.0) -> str:
        for z in self.befehl(cmd, timeout):
            if z.startswith(praefix):
                return z[len(praefix):].strip()
        return ""

    def einrichten(self, pin: str = "") -> dict:
        """Stick vorbereiten: Echo aus, Klartext-Fehler, Hersteller, PIN, Anrufer-Nummer an."""
        self.befehl("AT", 3)
        self.befehl("ATE0", 3)
        self.befehl("AT+CMEE=2", 3)
        info = " ".join(self.befehl("ATI", 3))
        try:
            self.modell = " ".join(self.befehl("AT+CGMM", 3)).strip() or info
        except SeriellFehler:
            self.modell = info
        kennung = (info + " " + self.modell).lower()
        self.art = "sim7600" if ("simcom" in kennung or "sim7" in kennung) else (
            "quectel" if ("quectel" in kennung or re.search(r"\beg?25|ec2\d", kennung)) else "")
        sim = self._wert("AT+CPIN?", "+CPIN:")
        if sim == "SIM PIN":
            if not pin:
                raise SeriellFehler("Die SIM-Karte braucht eine PIN: TELEFON_SIM_PIN in die .env eintragen "
                                    "(oder die PIN am Handy abschalten).")
            self.befehl(f'AT+CPIN="{pin}"', 10, geheim=True)
            time.sleep(0.5)
        elif sim and sim != "READY":
            raise SeriellFehler(f"SIM-Karte nicht bereit ({sim})")
        self.befehl("AT+CLIP=1", 3)
        return self.status()

    def status(self) -> dict:
        def sicher(cmd: str, praefix: str) -> str:
            try:
                return self._wert(cmd, praefix, 4)
            except SeriellFehler:
                return ""

        csq = sicher("AT+CSQ", "+CSQ:")
        rssi = int(csq.split(",")[0]) if csq and csq.split(",")[0].isdigit() else 99
        balken = 0 if rssi in (99, 0) else min(4, 1 + rssi // 8)
        netz = sicher("AT+COPS?", "+COPS:")
        m = re.search(r'"([^"]+)"', netz)
        reg = sicher("AT+CREG?", "+CREG:") or sicher("AT+CEREG?", "+CEREG:")
        stand = reg.split(",")[-1].strip() if reg else ""
        cnum = sicher("AT+CNUM", "+CNUM:")
        eigene = re.findall(r'"(\+?\d{6,})"', cnum)
        return {"art": self.art, "modell": self.modell, "signal": balken,
                "dbm": (-113 + 2 * rssi) if rssi not in (99,) else None, "netz": m.group(1) if m else "",
                "eingebucht": stand in ("1", "5"), "roaming": stand == "5", "nummer": eigene[0] if eigene else ""}

    def anruf_stand(self) -> str:
        """Stand laut AT+CLCC: aktiv | waehlt | klingelt | eingehend | '' (kein Anruf). Fuer Sticks ohne
        'VOICE CALL'-Meldung (Quectel) wird damit 'verbunden' erkannt."""
        try:
            zeilen = self.befehl("AT+CLCC", 3)
        except SeriellFehler:
            return ""
        for z in zeilen:
            m = re.match(r"\+CLCC:\s*\d+,\d+,(\d+),", z)
            if m:
                return {"0": "aktiv", "2": "waehlt", "3": "klingelt", "4": "eingehend", "5": "wartet"}.get(
                    m.group(1), "")
        return ""

    def waehlen(self, nummer: str) -> None:
        self.befehl(f"ATD{nummer};", 15)

    def annehmen(self) -> None:
        self.befehl("ATA", 10)

    def auflegen(self) -> None:
        try:
            self.befehl("AT+CHUP", 5)
        except SeriellFehler:
            self.befehl("ATH", 5)

    def ton_an(self) -> None:
        if self.art == "quectel":
            self.befehl("AT+QPCMV=1,0", 5)
        else:
            self.befehl("AT+CPCMREG=1", 5)

    def ton_aus(self) -> None:
        try:
            self.befehl("AT+QPCMV=0" if self.art == "quectel" else "AT+CPCMREG=0", 5)
        except SeriellFehler:
            pass

    def schliessen(self) -> None:
        self._stopp.set()
        try:
            self.port.close()
        except Exception:  # noqa: BLE001
            pass


# ================================================================================ Ton
def pegel(rahmen: bytes) -> float:
    """Lautstaerke (RMS) eines 16-Bit-Rahmens, 0..32768."""
    if len(rahmen) < 2:
        return 0.0
    a = array.array("h")
    a.frombytes(rahmen[:len(rahmen) // 2 * 2])
    return math.sqrt(sum(x * x for x in a) / len(a))


class Sprechpausen:
    """Sprechpausen-Erkennung ueber die Lautstaerke: sammelt Rahmen, bis nach Sprache lange genug Stille kommt."""

    def __init__(self, schwelle: float = 500.0, stille_s: float = 0.8, max_s: float = 15.0, min_s: float = 0.25):
        self.schwelle, self.stille_s, self.max_s, self.min_s = schwelle, stille_s, max_s, min_s
        self._puffer = bytearray()
        self._sprache = 0.0
        self._stille = 0.0
        self._laeuft = False

    def rahmen(self, r: bytes) -> bytes | None:
        """Einen 20-ms-Rahmen dazu. Gibt die fertige Aeusserung (PCM 8 kHz) zurueck, sonst None."""
        laut = pegel(r) >= self.schwelle
        if not self._laeuft:
            if laut:
                self._laeuft = True
                self._puffer = bytearray(r)
                self._sprache, self._stille = RAHMEN_SEK, 0.0
            return None
        self._puffer += r
        if laut:
            self._sprache += RAHMEN_SEK
            self._stille = 0.0
        else:
            self._stille += RAHMEN_SEK
        dauer = len(self._puffer) / 2 / RATE
        if self._stille >= self.stille_s or dauer >= self.max_s:
            fertig, self._puffer, self._laeuft = bytes(self._puffer), bytearray(), False
            return fertig if self._sprache >= self.min_s else None
        return None


def pcm_umrechnen(pcm: bytes, von: int, nach: int) -> bytes:
    from .nova_stimme import umrechnen

    return umrechnen(pcm, von, nach) if von != nach else pcm


def pcm_zu_float16k(pcm8k: bytes):
    """Telefon-PCM -> float32-Array 16 kHz fuer die Spracherkennung."""
    import numpy as np

    pcm16 = pcm_umrechnen(pcm8k, RATE, 16000)
    return np.frombuffer(pcm16, dtype=np.int16).astype(np.float32) / 32768.0


class Tonkanal:
    """Der Ton des Gespraechs ueber den Audio-Port des Sticks (PCM 8 kHz/16 Bit in 20-ms-Rahmen)."""

    def __init__(self, port, uhr: Callable[[], float] = time.monotonic, schlaf: Callable[[float], None] = time.sleep):
        self.port = port
        self.uhr = uhr
        self.schlaf = schlaf
        self._schreib = threading.Lock()
        self.abbrechen = threading.Event()

    def lesen(self, timeout: float = 0.1) -> bytes:
        return self.port.read(RAHMEN_BYTES, timeout)

    def spielen(self, pcm8k: bytes) -> bool:
        """Spielt Ton in Echtzeit ab (Rahmen fuer Rahmen). False = unterbrochen."""
        with self._schreib:
            self.abbrechen.clear()
            start = self.uhr()
            for i in range(0, len(pcm8k), RAHMEN_BYTES):
                if self.abbrechen.is_set():
                    return False
                r = pcm8k[i:i + RAHMEN_BYTES]
                self.port.write(r + b"\0" * (RAHMEN_BYTES - len(r)))
                soll = start + (i // RAHMEN_BYTES + 1) * RAHMEN_SEK
                warte = soll - self.uhr() - 0.04            # leicht voraus, damit nichts stockt
                if warte > 0:
                    self.schlaf(warte)
            return True


# ================================================================================ Gespraech
from .anruf_gespraech import JA, MOMENT, NICHT_VERSTANDEN, TSCHUESS, fuer_sprache  # noqa: E402


class AnrufVorbei(RuntimeError):
    pass


@dataclass
class SimGespraech:
    """Ein laufendes Telefonat ueber den Stick - gleiche Schnittstelle wie anruf_gespraech.Gespraech."""
    modem: Modem
    ton: Tonkanal
    erkennen: Callable[[bytes], str]                  # PCM 8 kHz -> Text (Spracherkennung)
    stimme: Callable[[str], bytes]                     # Text -> PCM 8 kHz (Novas Stimme)
    nummer: str = ""
    richtung: str = "ausgehend"                        # ausgehend | eingehend
    rolle: str = "nova"                                # nova | anrufbeantworter | sekretaerin
    nur_lesen: bool = False                            # eingehend: Rufnummer faelschbar -> nur lesende Werkzeuge
    bei_text: Callable | None = None
    max_sekunden: float = STANDARD_MINUTEN * 60
    beendet: threading.Event = field(default_factory=threading.Event)
    verlauf: list = field(default_factory=list)
    antworten: list = field(default_factory=list)
    _frage: dict | None = None
    _start: float = 0.0
    _fehlversuche: int = 0
    _stille_seit: float = 0.0

    # -- Sprechen --------------------------------------------------------------------------------
    def sagen(self, text: str, zuhoeren: bool = True) -> None:  # noqa: ARG002 - Schnittstelle wie Vonage
        from .anruf import AnrufFehler

        if self.beendet.is_set():
            raise AnrufFehler("Der Anruf ist schon beendet.")
        text = fuer_sprache(text)
        self.verlauf.append(("nova", text))
        try:
            pcm = self.stimme(text)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Telefon: Stimme ging nicht: %s", exc)
            return
        self.ton.spielen(pcm)

    def fragen(self, text: str, timeout: float = 45.0) -> str:
        frage = {"fertig": threading.Event(), "antwort": ""}
        self._frage = frage
        try:
            self.sagen(text)
            frage["fertig"].wait(timeout)
            return frage["antwort"]
        finally:
            self._frage = None

    def darf_ich(self, beschreibung: str) -> bool:
        from .anruf import AnrufFehler

        try:
            antwort = self.fragen(f"Darf ich: {beschreibung[:200]}? Sag ja oder nein.")
        except AnrufFehler:
            return False
        from .app_anruf import ja_oder_nein

        # Jede Verneinung gewinnt ("Sicher nicht", "Mach das nicht") - frueher galt das als Ja (Review 16.12.2026).
        return ja_oder_nein(antwort) is True

    def auflegen(self) -> None:
        if not self.beendet.is_set():
            try:
                self.modem.ton_aus()
                self.modem.auflegen()
            except SeriellFehler:
                pass
            self.beendet.set()

    # -- Zuhoeren --------------------------------------------------------------------------------
    def _text_da(self, text: str) -> None:
        frage = self._frage
        if frage is not None:
            frage["antwort"] = text
            frage["fertig"].set()
            return
        self.antworten.append(text)
        self.verlauf.append(("du", text))
        if TSCHUESS.search(text) and len(text.split()) <= 6:
            self.sagen("Alles klar. Bis dann!")
            self.auflegen()
            return
        if self.bei_text is not None:
            threading.Thread(target=self._bearbeiten, args=(text,), name="sim-gespraech", daemon=True).start()

    def _bearbeiten(self, text: str) -> None:
        try:
            self.sagen(MOMENT)
        except Exception:  # noqa: BLE001
            pass
        self.bei_text(self, text)

    def zuhoeren(self, uhr: Callable[[], float] = time.monotonic) -> None:
        """Hauptschleife: Rahmen lesen, Aeusserungen erkennen, weitergeben - bis aufgelegt wird."""
        self._start = uhr()
        pausen = Sprechpausen()
        while not self.beendet.is_set():
            if uhr() - self._start > self.max_sekunden:
                try:
                    self.sagen("Unsere Zeit ist um. Ich lege jetzt auf. Bis dann!")
                except Exception:  # noqa: BLE001
                    pass
                self.auflegen()
                break
            try:
                r = self.ton.lesen(0.1)
            except Exception:  # noqa: BLE001 - Stick weg
                self.beendet.set()
                break
            if not r:
                continue
            fertig = pausen.rahmen(r)
            if fertig is None:
                continue
            try:
                text = (self.erkennen(fertig) or "").strip()
            except Exception as exc:  # noqa: BLE001
                logger.warning("Telefon: Spracherkennung ging nicht: %s", exc)
                text = ""
            if not text:
                self._fehlversuche += 1
                if self._fehlversuche >= 3 and self._frage is None:
                    self._fehlversuche = 0
                    self.sagen(NICHT_VERSTANDEN)
                continue
            self._fehlversuche = 0
            self._text_da(text[:2000])


def begruessung(name: str, besitzer_name: str = "", fremd: bool = False, anliegen: str = "") -> str:
    """Bei fremden Angerufenen sagt Nova klar, dass hier eine KI spricht und fuer wen."""
    if fremd:
        fuer = f" von {besitzer_name}" if besitzer_name else ""
        return (f"Hallo, hier ist {name}, die KI-Assistentin{fuer}. {anliegen}").strip()
    rest = f" {anliegen}" if anliegen else ""
    return (f"Hallo, hier ist {name}.{rest} Sag mir einfach, was ich tun soll. Zum Beenden sag tschuess.").strip()


def anrufbeantworter_text(name: str, besitzer_name: str = "") -> str:
    fuer = f"{besitzer_name} ist gerade nicht erreichbar. " if besitzer_name else ""
    return (f"Hallo, hier ist {name}, eine KI-Assistentin. {fuer}Sprich nach dem Ton deine Nachricht, "
            "ich richte sie aus. Danke!")


# ================================================================================ Anrufliste
def _liste_pfad(root) -> Path:
    return Path(root) / "data" / "telefon" / "anrufe.json"


def anrufliste(root, max_eintraege: int = 50) -> list[dict]:
    try:
        daten = json.loads(_liste_pfad(root).read_text(encoding="utf-8"))
        return list(daten)[-max_eintraege:] if isinstance(daten, list) else []
    except (OSError, ValueError):
        return []


def anruf_merken(root, eintrag: dict) -> None:
    liste = anrufliste(root, 199) + [eintrag]
    p = _liste_pfad(root)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(liste, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        logger.debug("Anrufliste nicht gespeichert", exc_info=True)


# ================================================================================ Simulator
class SimulierterStick:
    """Ein gespielter Stick (fuer Tests und zum Ausprobieren ohne Hardware): beantwortet AT-Befehle wie ein
    SIM7600 oder Quectel, kann klingeln, abnehmen/auflegen und hat einen Ton-Port mit Rahmen."""

    def __init__(self, art: str = "sim7600", pin: str = "", nummer: str = "+491701234567", netz: str = "Telekom.de"):
        self.art = art
        self.pin = pin
        self.pin_ok = not pin
        self.nummer = nummer
        self.netz = netz
        self.befehle: list[str] = []
        self._raus: "queue.Queue[bytes]" = queue.Queue()
        self.im_anruf = False
        self.ton = SimulierterTonPort()

    # -- Port-Schnittstelle ----------------------------------------------------------------------
    def write(self, daten: bytes) -> None:
        for cmd in daten.decode("ascii").split("\r"):
            if cmd.strip():
                self.befehle.append(cmd.strip())
                self._antwort(cmd.strip())

    def read(self, n: int, timeout: float = 0.2) -> bytes:
        try:
            return self._raus.get(timeout=min(timeout, 0.05))
        except queue.Empty:
            return b""

    def close(self) -> None:
        pass

    # -- Verhalten -------------------------------------------------------------------------------
    def _sag(self, *zeilen: str) -> None:
        self._raus.put(("".join(f"\r\n{z}\r\n" for z in zeilen)).encode("ascii"))

    def _antwort(self, cmd: str) -> None:
        c = cmd.upper()
        if c in ("AT", "ATE0", "AT+CMEE=2", "AT+CLIP=1"):
            self._sag("OK")
        elif c == "ATI":
            self._sag("Manufacturer: SIMCOM INCORPORATED" if self.art == "sim7600" else "Quectel", "OK")
        elif c == "AT+CGMM":
            self._sag("SIMCOM_SIM7600G-H" if self.art == "sim7600" else "EC25", "OK")
        elif c == "AT+CPIN?":
            self._sag("+CPIN: READY" if self.pin_ok else "+CPIN: SIM PIN", "OK")
        elif c.startswith("AT+CPIN="):
            if cmd.split("=", 1)[1].strip('"') == self.pin:
                self.pin_ok = True
                self._sag("OK")
            else:
                self._sag("+CME ERROR: incorrect password")
        elif c == "AT+CSQ":
            self._sag("+CSQ: 21,99", "OK")
        elif c == "AT+COPS?":
            self._sag(f'+COPS: 0,0,"{self.netz}",7', "OK")
        elif c in ("AT+CREG?", "AT+CEREG?"):
            self._sag("+CREG: 0,1", "OK")
        elif c == "AT+CNUM":
            self._sag(f'+CNUM: "","{self.nummer}",145', "OK")
        elif c.startswith("ATD"):
            self._sag("OK")
            self.im_anruf = True
            self._sag("VOICE CALL: BEGIN")
        elif c == "ATA":
            self.im_anruf = True
            self._sag("OK", "VOICE CALL: BEGIN")
        elif c in ("AT+CHUP", "ATH"):
            self.im_anruf = False
            self._sag("OK", "VOICE CALL: END: 000012")
        elif c in ("AT+CPCMREG=1", "AT+CPCMREG=0", "AT+QPCMV=1,0", "AT+QPCMV=0"):
            self._sag("OK")
        else:
            self._sag("ERROR")

    def klingeln(self, von: str) -> None:
        self._sag("RING", f'+CLIP: "{von}",145,,,,0')

    def gegenueber_legt_auf(self) -> None:
        self.im_anruf = False
        self._sag("VOICE CALL: END: 000030", "NO CARRIER")


class SimulierterTonPort:
    """Ton-Port des Simulators: liefert eingespielte Rahmen (die 'Stimme des Anrufers'), sammelt Novas Ton."""

    def __init__(self):
        self._rein: "queue.Queue[bytes]" = queue.Queue()
        self.gespielt = bytearray()

    def sprechen(self, pcm8k: bytes, stille_danach_s: float = 1.0) -> None:
        daten = pcm8k + b"\0" * int(stille_danach_s * RATE * 2)
        for i in range(0, len(daten), RAHMEN_BYTES):
            self._rein.put(daten[i:i + RAHMEN_BYTES].ljust(RAHMEN_BYTES, b"\0"))

    def read(self, n: int, timeout: float = 0.1) -> bytes:
        try:
            return self._rein.get(timeout=min(timeout, 0.02))
        except queue.Empty:
            return b""

    def write(self, daten: bytes) -> None:
        self.gespielt += daten

    def close(self) -> None:
        pass


def ton_erzeugen(sekunden: float, lautstaerke: int = 4000, hz: float = 300.0) -> bytes:
    """Ein Sinuston als PCM 8 kHz (fuer Tests: 'jemand spricht')."""
    a = array.array("h", (int(lautstaerke * math.sin(2 * math.pi * hz * i / RATE)) for i in range(int(sekunden * RATE))))
    return a.tobytes()


# ================================================================================ Telefon-Dienst
@dataclass
class TelefonEinstellungen:
    annehmen: str = "besitzer"          # aus | besitzer | alle
    besitzer: set = field(default_factory=set)
    ausland: bool = False
    max_minuten: int = STANDARD_MINUTEN
    anrufbeantworter: bool = True
    klingeln_s: float = 3.0             # so lange klingeln lassen, bevor Nova abnimmt
    name: str = "Nova"
    besitzer_name: str = ""
    fremde: str = "anrufbeantworter"    # andere Nummern: anrufbeantworter | sekretaerin | ablehnen


class TelefonDienst:
    """Haelt den Stick: finden, einrichten, eingehende Anrufe annehmen, ausgehende waehlen.

    erkennen: PCM 8 kHz -> Text; stimme: Text -> PCM 8 kHz; bei_text(gespraech, text): ein Auftrag am Telefon
    (der Controller beantwortet ihn wie eine Nachricht); melden(text, art): Hinweis in die App.
    gehirn(system, prompt) -> Text: nur fuer die Sekretaerin (Quarantaene: ohne Werkzeuge, ohne Gedaechtnis);
    None = die Sekretaerin fragt mit einer festen Abfolge (Name, Anliegen, Rueckruf)."""

    def __init__(self, root, einstellungen: Callable[[], TelefonEinstellungen], *,
                 erkennen: Callable[[bytes], str], stimme: Callable[[str], bytes],
                 bei_text: Callable | None = None, melden: Callable[[str, str], None] | None = None,
                 ports_fn: Callable[[], list] = ports_finden, oeffnen: Callable = port_oeffnen,
                 env: dict | None = None, uhr: Callable[[], float] = time.monotonic,
                 schlaf: Callable[[float], None] = time.sleep, gehirn: Callable[[str, str], str] | None = None):
        self.root = root
        self.einstellungen = einstellungen
        self.erkennen, self.stimme, self.bei_text = erkennen, stimme, bei_text
        self.gehirn = gehirn
        self.melden = melden or (lambda text, art="info": None)
        self.ports_fn, self.oeffnen = ports_fn, oeffnen
        self.env = env if env is not None else os.environ
        self.uhr, self.schlaf = uhr, schlaf
        self.modem: Modem | None = None
        self.ton: Tonkanal | None = None
        self.stand: dict = {"gefunden": False, "fehler": ""}
        self.gespraech: SimGespraech | None = None
        self._verbunden = threading.Event()
        self._ergebnis = ""
        self._klingeln_seit = 0.0
        self._eingehend_laeuft = False
        self._sperre = threading.Lock()

    # -- Stick finden ----------------------------------------------------------------------------
    def suchen(self) -> bool:
        """Stick suchen und einrichten. True = bereit."""
        if self.modem is not None:
            return True
        z = ports_zuordnen(self.ports_fn())
        if not z["at"]:
            self.stand = {"gefunden": False, "fehler": "Kein SIM-Stick mit Sprachfunktion gefunden."}
            return False
        try:
            modem = Modem(self.oeffnen(z["at"]), ereignis_fn=self._ereignis)
            info = modem.einrichten(pin_aus_env(self.env))
        except SeriellFehler as exc:
            self.stand = {"gefunden": True, "fehler": str(exc), "port": z["at"]}
            return False
        self.modem = modem
        self.modem.art = self.modem.art or z["art"]
        if z["audio"]:
            try:
                self.ton = Tonkanal(self.oeffnen(z["audio"]), uhr=self.uhr, schlaf=self.schlaf)
            except SeriellFehler as exc:
                info["ton_fehler"] = str(exc)
        self.stand = {"gefunden": True, "fehler": "" if self.ton else "Ton-Port nicht gefunden - Anrufe ohne Ton",
                      "port": z["at"], "ton_port": z["audio"], **info}
        return True

    def status(self) -> dict:
        s = dict(self.stand)
        s["im_anruf"] = bool(self.gespraech and not self.gespraech.beendet.is_set())
        if self.modem is not None and not s["im_anruf"]:
            try:
                s.update(self.modem.status())
            except SeriellFehler:
                pass
        return s

    def bereit(self) -> bool:
        return self.modem is not None and self.ton is not None

    # -- Ereignisse vom Stick --------------------------------------------------------------------
    def _ereignis(self, e: Ereignis) -> None:
        if e.art == "verbunden":
            self._verbunden.set()
        elif e.art in ("besetzt", "keine_antwort"):
            self._ergebnis = e.art
            self._verbunden.set()
        elif e.art == "beendet":
            self._ergebnis = self._ergebnis or "beendet"
            self._verbunden.set()
            g = self.gespraech
            if g is not None:
                g.beendet.set()
                frage = g._frage
                if frage is not None:
                    frage["fertig"].set()
        elif e.art == "getrennt":
            self.modem, self.ton = None, None
            self.stand = {"gefunden": False, "fehler": "Der SIM-Stick wurde abgezogen."}
        elif e.art == "klingeln" and e.nummer:
            with self._sperre:
                if self._eingehend_laeuft or (self.gespraech and not self.gespraech.beendet.is_set()):
                    return
                self._eingehend_laeuft = True
            threading.Thread(target=self._eingehend, args=(e.nummer,), name="sim-eingehend", daemon=True).start()

    # -- Eingehend -------------------------------------------------------------------------------
    def _schutzengel(self, nummer: str, text: str) -> None:
        """Schutzengel: verdaechtige Nummer bzw. Masche in der Nachricht (Enkeltrick, falscher Polizist ...) melden."""
        try:
            from . import schutzengel

            se = schutzengel.bei_neuer_nachricht(self.root, "anruf", text=text or "", nummer=nummer,
                                                 nur_neue=not text)
            if se is not None:
                self.melden(se["kurz"], "warn")
        except Exception:  # noqa: BLE001 - nie ein Anruf-Abbruch wegen der Warnung
            pass

    def _eingehend(self, nummer: str) -> None:
        try:
            e = self.einstellungen()
            rolle = eingehend_rolle(nummer, e.besitzer, e.annehmen, getattr(e, "fremde", "anrufbeantworter"))
            if rolle != "nova":
                self._schutzengel(nummer, "")
            if rolle == "anrufbeantworter" and not e.anrufbeantworter:
                rolle = "ablehnen"
            if rolle == "ablehnen" or not self.bereit():
                self.melden(f"\U0001F4DE Anruf von {nummer or 'unbekannt'} - nicht angenommen.", "info")
                return
            self.schlaf(e.klingeln_s)
            self.modem.annehmen()
            self.modem.ton_an()
            g = SimGespraech(self.modem, self.ton, self.erkennen, self.stimme, nummer=nummer, richtung="eingehend",
                             rolle=rolle, nur_lesen=True, bei_text=self.bei_text if rolle == "nova" else None,
                             max_sekunden=e.max_minuten * 60)
            self.gespraech = g
            start = time.time()
            if rolle == "sekretaerin":
                notiz = self._sekretaerin(g, e, nummer)
                anruf_merken(self.root, {"zeit": start, "richtung": "eingehend", "nummer": nummer, "rolle": rolle,
                                         "art": notiz.get("art", ""), "notiz": notiz.get("id"),
                                         "dauer": round(time.time() - start),
                                         "verlauf": notiz.get("gespraech_kurz") or []})   # nur gekuerzt
                return
            if rolle == "nova":
                g.sagen(begruessung(e.name))
                g.zuhoeren(self.uhr)
            else:
                g.sagen(anrufbeantworter_text(e.name, e.besitzer_name))
                g.ton.spielen(ton_piep())
                nachricht = self._nachricht_aufnehmen(g)
                g.verlauf.append(("anrufer", nachricht))
                self._schutzengel(nummer, nachricht)
                try:
                    g.sagen("Danke, ich richte es aus. Auf Wiederhoeren!")
                except Exception:  # noqa: BLE001
                    pass
                g.auflegen()
                self.melden(f"\U0001F4DE Nachricht von {nummer or 'unbekannt'}: {nachricht or '(nichts gesagt)'}",
                            "warn")
            g.auflegen()
            anruf_merken(self.root, {"zeit": start, "richtung": "eingehend", "nummer": nummer, "rolle": rolle,
                                     "dauer": round(time.time() - start), "verlauf": g.verlauf})
        except Exception as exc:  # noqa: BLE001 - ein Anruf darf den Dienst nie stoppen
            logger.warning("Telefon: eingehender Anruf ging schief: %s", exc)
        finally:
            self._eingehend_laeuft = False

    def _sekretaerin(self, g: SimGespraech, e: TelefonEinstellungen, nummer: str) -> dict:
        """Fremder Anrufer, Einstellung fremde = 'sekretaerin': Name + Anliegen aufnehmen, Werbung/Betrug abwimmeln,
        Dringendes sofort melden, Anrufnotiz schreiben (assistant/sekretaerin.py). Gibt die Notiz zurueck."""
        from . import sekretaerin as S

        s = S.Sekretaerin(sagen=g.sagen, hoeren=lambda max_s: self._aeusserung(g, max_s), auflegen=g.auflegen,
                          aufgelegt=g.beendet.is_set, melden=self.melden, gehirn=self.gehirn, root=self.root,
                          name=e.name, besitzer_name=e.besitzer_name, nummer=nummer or "",
                          max_s=min(float(e.max_minuten) * 60, 240.0), uhr=self.uhr)
        return s.fuehren()

    def _aeusserung(self, g: SimGespraech, max_warten_s: float = 12.0, max_sprechen_s: float = 20.0,
                    stille_s: float = 1.0) -> str:
        """Eine Aeusserung des Anrufers hoeren: bis max_warten_s auf den Beginn warten, dann bis zur Sprechpause
        (stille_s; 1 s, damit Anrufer beim Erklaeren kurz Luft holen koennen). '' = nichts gesagt oder aufgelegt."""
        pausen = Sprechpausen(stille_s=stille_s, max_s=max_sprechen_s)
        ende = self.uhr() + max_warten_s
        while not g.beendet.is_set():
            if self.uhr() > ende and not pausen._laeuft:
                return ""
            if self.uhr() > ende + max_sprechen_s + 2:
                return ""
            try:
                r = g.ton.lesen(0.1)
            except Exception:  # noqa: BLE001 - Stick weg
                g.beendet.set()
                return ""
            if not r:
                continue
            fertig = pausen.rahmen(r)
            if fertig is None:
                continue
            try:
                text = (self.erkennen(fertig) or "").strip()
            except Exception as exc:  # noqa: BLE001
                logger.warning("Telefon: Spracherkennung ging nicht: %s", exc)
                text = ""
            if text:
                return text[:2000]
        return ""

    def _nachricht_aufnehmen(self, g: SimGespraech, max_s: float = 60.0) -> str:
        pausen = Sprechpausen(stille_s=2.5, max_s=max_s)
        ende = self.uhr() + max_s + 5
        while not g.beendet.is_set() and self.uhr() < ende:
            r = g.ton.lesen(0.1)
            if not r:
                continue
            fertig = pausen.rahmen(r)
            if fertig is not None:
                try:
                    return (self.erkennen(fertig) or "").strip()
                except Exception:  # noqa: BLE001
                    return "(nicht verstaendlich)"
        return ""

    # -- Ausgehend -------------------------------------------------------------------------------
    def anrufen(self, nummer: str, anliegen: str = "", *, gespraech: bool = True, fremd: bool = False,
                warten_s: float = 45.0) -> dict:
        """Waehlt, wartet aufs Abnehmen, begruesst. gespraech=True: Hin und Her mit bei_text (im Hintergrund).
        Sonst: Anliegen sagen, EINE Antwort abwarten, auflegen. -> {'ok', 'text', 'antwort', 'gespraech'}."""
        e = self.einstellungen()
        ok, grund = nummer_pruefen(nummer, ausland=e.ausland)
        if not ok:
            return {"ok": False, "text": f"Nicht gewaehlt: {grund}."}
        if not self.bereit():
            return {"ok": False, "text": "Kein SIM-Stick mit Ton bereit (/telefon zeigt den Stand)."}
        if self.gespraech is not None and not self.gespraech.beendet.is_set():
            return {"ok": False, "text": "Es laeuft schon ein Telefonat."}
        n = nummer_normalisieren(nummer)
        self._verbunden.clear()
        self._ergebnis = ""
        try:
            self.modem.waehlen(n)
        except SeriellFehler as exc:
            return {"ok": False, "text": f"Waehlen ging nicht: {exc}"}
        ende = self.uhr() + warten_s
        while not self._verbunden.is_set() and self.uhr() < ende:
            if self.modem.art == "quectel" and self.modem.anruf_stand() == "aktiv":
                self._verbunden.set()
                break
            self._verbunden.wait(0.5)
        if not self._verbunden.is_set() or self._ergebnis in ("besetzt", "keine_antwort", "beendet"):
            grund = {"besetzt": "besetzt", "beendet": "aufgelegt"}.get(self._ergebnis, "nicht abgenommen")
            try:
                self.modem.auflegen()
            except SeriellFehler:
                pass
            self._merken(n, "ausgehend", [], grund)
            return {"ok": False, "text": f"Anruf {grund}."}
        self.modem.ton_an()
        g = SimGespraech(self.modem, self.ton, self.erkennen, self.stimme, nummer=n, richtung="ausgehend",
                         nur_lesen=False, bei_text=self.bei_text if gespraech else None,
                         max_sekunden=e.max_minuten * 60)
        self.gespraech = g
        g.sagen(begruessung(e.name, e.besitzer_name, fremd=fremd, anliegen=anliegen) if (fremd or not gespraech)
                else begruessung(e.name, anliegen=anliegen))
        if gespraech:
            def lauf() -> None:
                start = time.time()
                g.zuhoeren(self.uhr)
                g.auflegen()
                self._merken(n, "ausgehend", g.verlauf, "beendet", start)
                self.melden("\U0001F4DE Telefonat beendet.", "afk")

            threading.Thread(target=lauf, name="sim-gespraech-lauf", daemon=True).start()
            return {"ok": True, "text": "Verbunden - das Gespraech laeuft.", "gespraech": g}
        antwort = self._eine_antwort(g)
        try:
            g.sagen("Danke, ich gebe es weiter. Tschuess!")
        except Exception:  # noqa: BLE001
            pass
        g.auflegen()
        self._merken(n, "ausgehend", g.verlauf, "beendet")
        return {"ok": True, "text": "Anruf erledigt.", "antwort": antwort}

    def _eine_antwort(self, g: SimGespraech, max_s: float = 40.0) -> str:
        pausen = Sprechpausen()
        ende = self.uhr() + max_s
        while not g.beendet.is_set() and self.uhr() < ende:
            r = g.ton.lesen(0.1)
            if not r:
                continue
            fertig = pausen.rahmen(r)
            if fertig is not None:
                try:
                    text = (self.erkennen(fertig) or "").strip()
                except Exception:  # noqa: BLE001
                    text = ""
                if text:
                    g.verlauf.append(("gegenueber", text))
                    return text
        return ""

    def _merken(self, nummer: str, richtung: str, verlauf: list, ergebnis: str, start: float | None = None) -> None:
        anruf_merken(self.root, {"zeit": start or time.time(), "richtung": richtung, "nummer": nummer,
                                 "ergebnis": ergebnis, "dauer": round(time.time() - start) if start else 0,
                                 "verlauf": verlauf})

    def auflegen(self) -> None:
        g = self.gespraech
        if g is not None:
            g.auflegen()

    def schliessen(self) -> None:
        self.auflegen()
        if self.modem is not None:
            self.modem.schliessen()
        if self.ton is not None:
            try:
                self.ton.port.close()
            except Exception:  # noqa: BLE001
                pass
        self.modem = self.ton = None


def ton_piep(sekunden: float = 0.4) -> bytes:
    return ton_erzeugen(sekunden, 6000, 1000.0)
