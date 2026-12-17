"""Zugangs-Tresor: Logins (Dienst, Benutzer, Passwort) verschluesselt und NUR auf diesem Geraet.

Damit kann Nova sich fuer dich bei Diensten anmelden (Instagram, E-Mail, ...), ohne dass irgendwer an die
Passwoerter kommt. Sicherheitsgrundsaetze:

  * Alles liegt verschluesselt in data/tresor.bin (PBKDF2-SHA256 + HMAC, wie der Gedaechtnis-Abgleich),
    entschluesselbar NUR mit deinem Haupt-Passwort. Das Haupt-Passwort wird nie gespeichert und verlaesst
    das Geraet nie - es bleibt nur im Arbeitsspeicher, solange der Tresor offen ist.
  * Der Tresor gibt Passwoerter NIE als Text an das KI-Modell (und damit nie an den KI-Anbieter) heraus.
    Die KI kann einen Login nur ANSTOSSEN ('einloggen') - das Passwort wandert dann direkt in das Loginfeld,
    nicht durch den Chat. `eintrag()` (Klartext) ist bewusst nur fuer die App-/Terminal-Seite, nicht fuer ein
    Werkzeug.
  * data/tresor.bin ist fuer alle Werkzeuge gesperrt (permissions), damit kein eingeschleuster Befehl die
    Datei lesen oder kopieren kann. Selbst wer die Datei stiehlt, hat ohne das Haupt-Passwort nichts.

Warum ein anderer Nova-Nutzer NICHT an deine Passwoerter kommt: Jede Installation hat ihre eigene lokale
tresor.bin, verschluesselt mit DEINEM Haupt-Passwort. Es gibt keinen gemeinsamen Server, auf dem Passwoerter
liegen - es gibt nichts zentral abzugreifen.

Zusaetzlicher Schutz (Wunschliste 2, 17.12.2026):
  * Windows-Huelle (DPAPI): Unter Windows liegt um die verschluesselte Datei noch eine Huelle, die nur DEIN
    Windows-Konto auf DIESEM PC oeffnen kann. Alte Dateien bleiben lesbar und werden beim naechsten Speichern
    umhuellt. Fuer einen Umzug auf einen neuen PC: tragbare_kopie_schreiben() (nur Haupt-Passwort-Schutz).
  * Der Tresor schliesst sich, sobald Windows gesperrt wird (Win+L, Bildschirmsperre, Benutzerwechsel) und
    nach 30 Minuten ohne Nutzung.
  * Nach 5 falschen Haupt-Passwoertern ist das Oeffnen 15 Minuten gesperrt (data/tresor.sperre + im RAM).
  Ehrlich: Gegen andere Menschen an DEINEM Windows-Konto hilft das, solange der Tresor zu ist (Haupt-Passwort
  noetig, Raten gebremst, Datei auf anderem Konto/PC wertlos) - sitzt aber jemand an deinem ENTSPERRTEN PC,
  waehrend der Tresor offen ist, oder laeuft dort Schadsoftware unter deinem Konto, kann er die Logins benutzen
  bzw. abgreifen (das gilt fuer jeden Passwort-Manager); die DPAPI-Huelle schuetzt nur gegen fremde Konten,
  andere PCs und gestohlene Dateien, nicht gegen dein eigenes angemeldetes Konto.
"""
from __future__ import annotations

import json
import re
import sys
import threading
import time
from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit

from .abgleich import AbgleichFehler, entschluesseln, verschluesseln
from .logging_setup import get_logger

logger = get_logger()

DATEI = "tresor.bin"
SPERR_DATEI = "tresor.sperre"
MIN_HAUPT = 8                 # Mindestlaenge Haupt-Passwort
_offen: dict[str, tuple[str, float, dict]] = {}   # root -> (haupt_passwort, bis_wann, daten) - nur im RAM
AUTO_ZU = 30 * 60            # nach 30 Minuten ohne Nutzung wieder abschliessen
FEHL_MAX = 5                 # so viele falsche Haupt-Passwoerter hintereinander ...
FEHL_SPERRE = 15 * 60        # ... dann so lange keine weiteren Versuche
WAECHTER_TAKT = 2.0          # so oft prueft der Waechter, ob Windows gesperrt ist (nur solange der Tresor offen ist)


class TresorFehler(RuntimeError):
    pass


class _FalschesPasswort(TresorFehler):
    """Nur das zaehlt als Fehlversuch (nicht: Datei fehlt, gehoert zu anderem Windows-Konto ...)."""


def _pfad(root) -> Path:
    return Path(root) / "data" / DATEI


def existiert(root) -> bool:
    return _pfad(root).exists()


def _schluessel(root) -> str:
    return str(Path(root).resolve())


def _testlauf() -> bool:
    try:
        from .feedback import testlauf_ohne_netz

        return testlauf_ohne_netz()
    except Exception:  # noqa: BLE001
        return False


# -- Windows-Huelle (DPAPI) -------------------------------------------------------------------------
_DPAPI_KOPF = b"NOVA-TRESOR-DPAPI-1\n"
_DPAPI_ZUSATZ = b"Nova-Tresor/v1"      # Zusatz-Entropie: ein anderes Programm desselben Kontos oeffnet die Huelle
                                       # nicht einfach mit CryptUnprotectData ohne diesen Wert.
_dpapi_ersatz: tuple | None = None     # (schuetzen, oeffnen) - im Test einspeisbar; (None, None) = aus


def dpapi_setzen(schuetzen: Callable[[bytes], bytes] | None, oeffnen_fn: Callable[[bytes], bytes] | None) -> None:
    """Windows-Huelle ersetzen (Tests) oder mit (None, None) abschalten. dpapi_zuruecksetzen() = Standard."""
    global _dpapi_ersatz
    _dpapi_ersatz = (schuetzen, oeffnen_fn)


def dpapi_zuruecksetzen() -> None:
    global _dpapi_ersatz
    _dpapi_ersatz = None


def _dpapi_win(daten: bytes, schuetzen: bool) -> bytes:
    """CryptProtectData/CryptUnprotectData (an das angemeldete Windows-Konto gebunden, ohne Rueckfrage-Fenster)."""
    import ctypes
    from ctypes import wintypes

    class _Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    fn = crypt32.CryptProtectData if schuetzen else crypt32.CryptUnprotectData
    fn.argtypes = [ctypes.POINTER(_Blob), ctypes.c_void_p, ctypes.POINTER(_Blob), ctypes.c_void_p, ctypes.c_void_p,
                   wintypes.DWORD, ctypes.POINTER(_Blob)]
    fn.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    puffer = ctypes.create_string_buffer(daten, len(daten))
    ein = _Blob(len(daten), ctypes.cast(puffer, ctypes.POINTER(ctypes.c_char)))
    zpuffer = ctypes.create_string_buffer(_DPAPI_ZUSATZ, len(_DPAPI_ZUSATZ))
    zusatz = _Blob(len(_DPAPI_ZUSATZ), ctypes.cast(zpuffer, ctypes.POINTER(ctypes.c_char)))
    aus = _Blob()
    if not fn(ctypes.byref(ein), None, ctypes.byref(zusatz), None, None, 0x01, ctypes.byref(aus)):  # UI_FORBIDDEN
        raise OSError(ctypes.get_last_error(), "DPAPI")
    try:
        return ctypes.string_at(aus.pbData, aus.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(aus.pbData, ctypes.c_void_p))


def _dpapi_paar() -> tuple | None:
    if _dpapi_ersatz is not None:
        return _dpapi_ersatz if _dpapi_ersatz[0] and _dpapi_ersatz[1] else None
    if sys.platform != "win32" or _testlauf():
        return None
    return (lambda d: _dpapi_win(d, True), lambda d: _dpapi_win(d, False))


def ist_umhuellt(root) -> bool:
    try:
        with open(_pfad(root), "rb") as f:
            return f.read(len(_DPAPI_KOPF)) == _DPAPI_KOPF
    except OSError:
        return False


def _lesen_roh(root) -> bytes:
    roh = _pfad(root).read_bytes()
    if not roh.startswith(_DPAPI_KOPF):
        return roh                       # alte Datei (nur Haupt-Passwort) - wird beim naechsten Speichern umhuellt
    paar = _dpapi_paar()
    if paar is None:
        raise TresorFehler("Die Tresor-Datei ist zusaetzlich an ein Windows-Konto gebunden und laesst sich hier "
                           "nicht oeffnen.")
    try:
        return paar[1](roh[len(_DPAPI_KOPF):])
    except Exception as exc:  # noqa: BLE001 - keine Einzelheiten
        raise TresorFehler("Die Tresor-Datei gehoert zu einem anderen Windows-Konto oder PC (Windows-Schutz). "
                           "Auf dem alten PC eine tragbare Kopie machen (/zugang kopie).") from exc


# -- Fehlversuche (5 falsch -> 15 Min. Sperre) ------------------------------------------------------
_sperre_ram: dict[str, tuple[int, float]] = {}    # root -> (fehlversuche, gesperrt_bis)


def _sperr_pfad(root) -> Path:
    return Path(root) / "data" / SPERR_DATEI


def _sperre_lesen(root) -> tuple[int, float]:
    fehl, bis = _sperre_ram.get(_schluessel(root), (0, 0.0))
    try:
        d = json.loads(_sperr_pfad(root).read_text(encoding="utf-8"))
        fehl, bis = max(fehl, int(d.get("fehl") or 0)), max(bis, float(d.get("bis") or 0.0))
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    jetzt = time.time()
    if bis > jetzt + FEHL_SPERRE:        # Uhr zurueckgedreht: nie laenger als eine Sperrdauer
        bis = jetzt + FEHL_SPERRE
    return fehl, bis


def _sperre_schreiben(root, fehl: int, bis: float) -> None:
    _sperre_ram[_schluessel(root)] = (fehl, bis)
    p = _sperr_pfad(root)
    try:
        if not fehl and not bis:
            p.unlink(missing_ok=True)
            return
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"fehl": fehl, "bis": bis}), encoding="utf-8")
    except OSError:
        pass


def gesperrt_noch(root) -> int:
    """Sekunden, die das Oeffnen nach zu vielen Fehlversuchen noch gesperrt ist (0 = frei)."""
    _fehl, bis = _sperre_lesen(root)
    return max(0, int(bis - time.time() + 0.999))


# -- Windows gesperrt? -> Tresor zu ------------------------------------------------------------------
_gesperrt_ersatz: Callable[[], bool] | None = None
_sperr_pruefen: dict[str, bool] = {}     # root -> Sperr-Erkennung fuer diese Oeffnung aktiv?
_waechter: threading.Thread | None = None
_waechter_lock = threading.Lock()


def sperr_pruefung_setzen(fn: Callable[[], bool] | None) -> None:
    """Pruefung 'ist Windows gesperrt?' ersetzen (Tests). None = Standard."""
    global _gesperrt_ersatz
    _gesperrt_ersatz = fn


def _windows_gesperrt_echt() -> bool:
    """True, wenn der Eingabe-Desktop nicht der normale ist (Sperrbildschirm, Anmeldung, anderer Benutzer).
    Gesperrt ist der Eingabe-Desktop 'Winlogon' und fuer normale Programme gar nicht zu oeffnen."""
    import ctypes
    from ctypes import wintypes

    u32 = ctypes.WinDLL("user32", use_last_error=True)
    u32.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    u32.OpenInputDesktop.restype = wintypes.HANDLE
    u32.GetUserObjectInformationW.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                              ctypes.POINTER(wintypes.DWORD)]
    u32.GetUserObjectInformationW.restype = wintypes.BOOL
    u32.CloseDesktop.argtypes = [wintypes.HANDLE]
    h = u32.OpenInputDesktop(0, False, 0x0001)          # DESKTOP_READOBJECTS
    if not h:
        return True
    try:
        puffer = ctypes.create_unicode_buffer(256)
        noetig = wintypes.DWORD()
        if not u32.GetUserObjectInformationW(h, 2, puffer, ctypes.sizeof(puffer), ctypes.byref(noetig)):  # UOI_NAME
            return False
        return puffer.value.strip().lower() != "default"
    finally:
        u32.CloseDesktop(h)


def windows_gesperrt() -> bool:
    if _gesperrt_ersatz is not None:
        try:
            return bool(_gesperrt_ersatz())
        except Exception:  # noqa: BLE001
            return False
    if sys.platform != "win32" or _testlauf():
        return False
    try:
        return _windows_gesperrt_echt()
    except Exception:  # noqa: BLE001
        return False


def _sperr_erkennung_moeglich() -> bool:
    return _gesperrt_ersatz is not None or (sys.platform == "win32" and not _testlauf())


def waechter_runde() -> None:
    """Einmal pruefen: Windows gesperrt -> alle offenen Tresore zu; abgelaufene (30 Min.) ebenfalls."""
    if not _offen:
        return
    gesperrt = None
    for k in list(_offen):
        if _sperr_pruefen.get(k):
            if gesperrt is None:
                gesperrt = windows_gesperrt()
            if gesperrt:
                _zu(k)
                logger.info("Tresor: Windows gesperrt - Tresor geschlossen")
                continue
        e = _offen.get(k)
        if e is not None and e[1] < time.time():
            _zu(k)


def _waechter_lauf() -> None:
    global _waechter
    try:
        while _offen:
            time.sleep(WAECHTER_TAKT)
            try:
                waechter_runde()
            except Exception:  # noqa: BLE001
                pass
    finally:
        with _waechter_lock:
            _waechter = None


def _waechter_starten() -> None:
    global _waechter
    if not _sperr_erkennung_moeglich() or _gesperrt_ersatz is not None:
        return                     # Tests pruefen ueber waechter_runde()/Zugriffe, ohne Hintergrund-Faden
    with _waechter_lock:
        if _waechter is not None and _waechter.is_alive():
            return
        _waechter = threading.Thread(target=_waechter_lauf, name="tresor-waechter", daemon=True)
        _waechter.start()


def _als_offen_merken(root, haupt: str, daten: dict) -> None:
    k = _schluessel(root)
    _offen[k] = (haupt, time.time() + AUTO_ZU, daten)
    # Sperr-Erkennung nur, wenn sie JETZT (beim Oeffnen, Mensch am PC) "entsperrt" meldet - sonst (z.B. Nova
    # laeuft ohne eigenen Desktop) wuerde sie den Tresor sofort wieder schliessen.
    _sperr_pruefen[k] = _sperr_erkennung_moeglich() and not windows_gesperrt()
    _waechter_starten()


def _schluessel_vergessen(haupt: str) -> None:
    """Die aus dem Haupt-Passwort abgeleiteten Schluessel nicht laenger als noetig im Speicher halten."""
    try:
        from . import abgleich as _A

        roh = haupt.encode("utf-8")
        for k in [k for k in list(_A._schluessel_cache) if k and k[0] == roh]:
            _A._schluessel_cache.pop(k, None)
    except Exception:  # noqa: BLE001
        pass


def _zu(k: str) -> None:
    e = _offen.pop(k, None)
    _sperr_pruefen.pop(k, None)
    if e is not None:
        _schluessel_vergessen(e[0])


# -- Laden / Speichern -------------------------------------------------------------------------------
def _laden(root, haupt: str) -> dict:
    p = _pfad(root)
    if not p.exists():
        return {"dienste": {}}
    roh = _lesen_roh(root)
    try:
        d = entschluesseln(roh, haupt)
    except AbgleichFehler as exc:
        raise _FalschesPasswort("Falsches Haupt-Passwort - oder die Tresor-Datei wurde veraendert.") from exc
    return d if isinstance(d, dict) and isinstance(d.get("dienste"), dict) else {"dienste": {}}


def _sichern(root, haupt: str, daten: dict) -> None:
    p = _pfad(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    blob = verschluesseln(daten, haupt)
    paar = _dpapi_paar()
    if paar is not None:
        try:
            blob = _DPAPI_KOPF + paar[0](blob)
        except Exception:  # noqa: BLE001
            logger.warning("Tresor: Windows-Huelle (DPAPI) nicht moeglich - nur mit Haupt-Passwort verschluesselt")
    tmp = p.with_suffix(".tmp")
    tmp.write_bytes(blob)
    tmp.replace(p)


def tragbare_kopie_schreiben(root, ziel) -> Path:
    """Kopie NUR mit Haupt-Passwort-Schutz (ohne Windows-Huelle) - fuer den Umzug auf einen neuen PC.
    Auf dem neuen PC als data/tresor.bin ablegen und mit dem Haupt-Passwort oeffnen (wird dann neu umhuellt)."""
    haupt, daten = _fordere_offen(root)
    z = Path(ziel)
    if z.is_dir():
        z = z / "tresor-tragbar.bin"
    z.parent.mkdir(parents=True, exist_ok=True)
    z.write_bytes(verschluesseln(daten, haupt))
    return z


def _aktiv(root) -> tuple[str, dict] | None:
    k = _schluessel(root)
    eintrag = _offen.get(k)
    if eintrag is None:
        return None
    haupt, bis, daten = eintrag
    if bis < time.time():
        zusperren(root)
        return None
    if _sperr_pruefen.get(k) and windows_gesperrt():
        zusperren(root)
        logger.info("Tresor: Windows gesperrt - Tresor geschlossen")
        return None
    return haupt, daten


def ist_offen(root) -> bool:
    return _aktiv(root) is not None


def einrichten(root, haupt: str) -> str:
    """Den Tresor zum ersten Mal mit einem Haupt-Passwort anlegen."""
    if existiert(root):
        raise TresorFehler("Es gibt schon einen Tresor. Zum Oeffnen das Haupt-Passwort eingeben.")
    if len(haupt or "") < MIN_HAUPT:
        raise TresorFehler(f"Das Haupt-Passwort braucht mindestens {MIN_HAUPT} Zeichen.")
    _sichern(root, haupt, {"dienste": {}, "angelegt": time.time()})
    _als_offen_merken(root, haupt, _laden(root, haupt))
    return "Tresor angelegt und geoeffnet. Merk dir dein Haupt-Passwort gut - ohne es kommt niemand an die Daten, auch du nicht."


def oeffnen(root, haupt: str) -> str:
    """Tresor mit dem Haupt-Passwort entsperren (fuer diese Sitzung). Nach FEHL_MAX falschen Versuchen
    hintereinander ist das Oeffnen FEHL_SPERRE Sekunden gesperrt (es wird dann gar nicht erst geprueft)."""
    if not existiert(root):
        raise TresorFehler("Es gibt noch keinen Tresor. Erst mit einem Haupt-Passwort einrichten.")
    fehl, bis = _sperre_lesen(root)
    if bis > time.time():
        minuten = max(1, int((bis - time.time() + 59) // 60))
        raise TresorFehler(f"Zu viele falsche Haupt-Passwoerter - der Tresor laesst sich noch {minuten} Min. "
                           "nicht oeffnen.")
    try:
        daten = _laden(root, haupt)          # wirft bei falschem Passwort
    except _FalschesPasswort:
        fehl += 1
        if fehl >= FEHL_MAX:
            _sperre_schreiben(root, 0, time.time() + FEHL_SPERRE)
            logger.warning("Tresor: %d falsche Haupt-Passwoerter - Oeffnen 15 Min. gesperrt", FEHL_MAX)
            raise TresorFehler(f"Falsches Haupt-Passwort - das war der {FEHL_MAX}. Fehlversuch. Der Tresor ist "
                               f"jetzt {FEHL_SPERRE // 60} Minuten gesperrt.") from None
        _sperre_schreiben(root, fehl, 0.0)
        raise TresorFehler(f"Falsches Haupt-Passwort - oder die Tresor-Datei wurde veraendert. (Noch "
                           f"{FEHL_MAX - fehl} Versuch(e), dann {FEHL_SPERRE // 60} Min. Sperre.)") from None
    if fehl or bis:
        _sperre_schreiben(root, 0, 0.0)
    _als_offen_merken(root, haupt, daten)
    if not ist_umhuellt(root) and _dpapi_paar() is not None:
        try:
            _sichern(root, haupt, daten)     # alte Datei gleich mit der Windows-Huelle versehen
        except OSError:
            pass
    return f"Tresor offen ({len(daten.get('dienste') or {})} Eintraege). Schliesst nach 30 Min. von selbst."


def zusperren(root) -> None:
    _zu(_schluessel(root))


def alle_zusperren() -> None:
    for k in list(_offen):
        _zu(k)


def _fordere_offen(root) -> tuple[str, dict]:
    a = _aktiv(root)
    if a is None:
        raise TresorFehler("Der Tresor ist zu. Erst mit dem Haupt-Passwort oeffnen.")
    # Nutzung verlaengert die Offen-Zeit
    haupt, daten = a
    _offen[_schluessel(root)] = (haupt, time.time() + AUTO_ZU, daten)
    return haupt, daten


def liste(root) -> list[dict]:
    """Nur Dienstname + Benutzer + Notiz - NIEMALS das Passwort."""
    _haupt, daten = _fordere_offen(root)
    out = []
    for name, e in sorted((daten.get("dienste") or {}).items()):
        out.append({"dienst": name, "benutzer": e.get("benutzer", ""), "notiz": e.get("notiz", ""),
                    "url": e.get("url", ""), "hat_passwort": bool(e.get("passwort"))})
    return out


def eintrag(root, dienst: str, benutzer: str = "", passwort: str = "", notiz: str = "", url: str = "") -> str:
    """Einen Login speichern/aktualisieren. NUR von der App-/Terminal-Seite aufrufen (Klartext-Passwort) -
    nie aus einem KI-Werkzeug, damit das Passwort nicht durch den Chat laeuft."""
    haupt, daten = _fordere_offen(root)
    dienst = " ".join((dienst or "").split())[:80]
    if not dienst:
        raise TresorFehler("Fuer welchen Dienst? (Name fehlt)")
    dienste = daten.setdefault("dienste", {})
    e = dienste.get(dienst, {})
    if benutzer:
        e["benutzer"] = benutzer[:200]
    if passwort:
        e["passwort"] = passwort[:500]
    if notiz:
        e["notiz"] = notiz[:300]
    if url:
        e["url"] = url[:300]
    e["geaendert"] = time.strftime("%Y-%m-%d %H:%M")
    dienste[dienst] = e
    _sichern(root, haupt, daten)
    return f"'{dienst}' gespeichert."


def entfernen(root, dienst: str) -> bool:
    haupt, daten = _fordere_offen(root)
    dienste = daten.get("dienste") or {}
    if dienst not in dienste:
        # auch gross/klein-unabhaengig
        treffer = [k for k in dienste if k.lower() == (dienst or "").strip().lower()]
        if not treffer:
            return False
        dienst = treffer[0]
    dienste.pop(dienst, None)
    _sichern(root, haupt, daten)
    return True


def _finde(daten: dict, dienst: str) -> tuple[str, dict] | None:
    dienste = daten.get("dienste") or {}
    if dienst in dienste:
        return dienst, dienste[dienst]
    for k, v in dienste.items():
        if k.lower() == (dienst or "").strip().lower():
            return k, v
    return None


def geheimnis_fuer_login(root, dienst: str) -> dict:
    """NUR fuer die Anmelde-/Ausfuell-Schicht (App/Browser/Computer-Steuerung): gibt Benutzer + Passwort
    zurueck, damit sie direkt ins Loginfeld getippt werden. Dieses Ergebnis darf NICHT in den Chat/an das
    Modell gelangen - der Aufrufer tippt es und meldet nur Erfolg zurueck."""
    _haupt, daten = _fordere_offen(root)
    gefunden = _finde(daten, dienst)
    if gefunden is None:
        raise TresorFehler(f"Fuer '{dienst}' ist nichts im Tresor.")
    name, e = gefunden
    if not e.get("passwort"):
        raise TresorFehler(f"Fuer '{name}' ist kein Passwort hinterlegt.")
    return {"dienst": name, "benutzer": e.get("benutzer", ""), "passwort": e["passwort"], "url": e.get("url", "")}


# -- Passenden Login zu einer Seite/URL finden (browser-aehnliches Ausfuellen) ----------------------
# Mehrteilige oeffentliche Suffixe, damit "login.example.co.uk" und "example.co.uk" dieselbe
# Hauptdomain ergeben (sonst waere "co.uk" die Domain). Kleine, pragmatische Liste - kein voller
# Public-Suffix-Datensatz noetig.
_MEHRTEILIGE_TLD = {
    "co.uk", "org.uk", "me.uk", "ltd.uk", "plc.uk", "net.uk", "sch.uk", "ac.uk", "gov.uk",
    "com.au", "net.au", "org.au", "edu.au", "gov.au", "id.au",
    "co.nz", "net.nz", "org.nz", "govt.nz",
    "co.jp", "or.jp", "ne.jp", "ac.jp", "go.jp",
    "com.br", "com.cn", "com.mx", "com.tr", "com.sg", "com.hk", "com.tw", "com.ar", "com.co",
    "co.in", "co.za", "co.kr", "co.il", "com.ua", "com.pl",
    # Geteilte Hoster: Hier gehoert jede Unter-Adresse jemand anderem (x.github.io ist nicht y.github.io) -
    # sonst fuellte Nova den Login einer Seite auf der Seite eines Fremden aus.
    "github.io", "gitlab.io", "herokuapp.com", "vercel.app", "netlify.app", "pages.dev", "workers.dev",
    "web.app", "firebaseapp.com", "appspot.com", "azurewebsites.net", "cloudfront.net", "blogspot.com",
    "wordpress.com", "onrender.com", "glitch.me", "repl.co", "ngrok.io", "ngrok-free.app", "fly.dev",
    "surge.sh", "neocities.org", "wixsite.com", "weebly.com", "webflow.io", "framer.app", "translate.goog",
    "s3.amazonaws.com", "codeberg.page", "carrd.co", "myshopify.com", "duckdns.org", "no-ip.org", "ddns.net",
}


def _host(s: str) -> str:
    """Aus einer URL oder einem blanken Host den reinen Hostnamen ziehen (klein, ohne Schema/Pfad/
    Port/Benutzerteil, ohne fuehrendes 'www.'). Umlaut-Domains in der ASCII-Form (xn--...), wie der Browser sie
    meldet - so faellt ein nachgemachtes 'paypal' mit kyrillischem 'a' nicht auf das echte herein."""
    s = (s or "").strip().lower()
    if "://" in s:
        s = s.split("://", 1)[1]
    s = s.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    if "@" in s:
        s = s.split("@", 1)[1]
    s = s.split(":", 1)[0].strip(".")
    if s and not s.isascii():
        try:
            s = s.encode("idna").decode("ascii")
        except (UnicodeError, ValueError):
            pass
    if s.startswith("www."):
        s = s[4:]
    return s


def _domain(host: str) -> str:
    """Die registrierbare Hauptdomain eines Hosts (z.B. 'login.example.co.uk' -> 'example.co.uk')."""
    teile = [t for t in (host or "").split(".") if t]
    if len(teile) <= 2:
        return ".".join(teile)
    for n in (3, 2):                       # laengste bekannte Endung zuerst (s3.amazonaws.com vor amazonaws.com)
        if len(teile) > n and ".".join(teile[-n:]) in _MEHRTEILIGE_TLD:
            return ".".join(teile[-(n + 1):])
    return ".".join(teile[-2:])


def _passende_eintraege(daten: dict, seite: str) -> list[tuple[int, str, dict]]:
    """Alle zu einer Seite/URL passenden Eintraege als (rang, name, eintrag), bester Treffer zuerst.
    Rein - arbeitet nur auf dem schon entschluesselten 'daten'-Woerterbuch. Rang: 0 = gleicher Host,
    1 = gleiche Hauptdomain, 2 = Treffer ueber den Dienstnamen."""
    ziel_host = _host(seite)
    ziel_dom = _domain(ziel_host)
    ziel_label = ziel_dom.split(".")[0] if ziel_dom else ""
    treffer: list[tuple[int, str, dict]] = []
    for name, e in (daten.get("dienste") or {}).items():
        e_host = _host(e.get("url", "")) if e.get("url") else ""
        e_dom = _domain(e_host) if e_host else ""
        name_norm = " ".join((name or "").split()).lower()
        rang = None
        if ziel_host and e_host and ziel_host == e_host:
            rang = 0
        elif ziel_dom and e_dom and ziel_dom == e_dom:
            rang = 1
        elif ziel_label and len(ziel_label) >= 3 and ziel_label in name_norm:
            rang = 2
        elif name_norm and ((name_norm == ziel_host) or (ziel_dom and name_norm == ziel_dom)):
            rang = 2
        if rang is not None:
            treffer.append((rang, name, e))
    treffer.sort(key=lambda t: (t[0], t[1].lower()))
    return treffer


def passend_fuer(root, seite: str) -> list[dict]:
    """Welche gespeicherten Logins passen zu dieser Seite/URL? NUR Dienst/Benutzer/URL - NIE das Passwort.
    Zum ANBIETEN gedacht ('ich habe hier einen Login - soll ich ihn einsetzen?')."""
    _haupt, daten = _fordere_offen(root)
    return [{"dienst": name, "benutzer": e.get("benutzer", ""), "url": e.get("url", ""),
             "hat_passwort": bool(e.get("passwort"))} for _r, name, e in _passende_eintraege(daten, seite)]


def geheimnis_fuer_seite(root, seite: str) -> dict:
    """Wie geheimnis_fuer_login, aber ueber die Seite/URL statt den Dienstnamen - fuer die Ausfuell-Schicht.
    Es zaehlen nur Eintraege MIT Passwort; gibt es mehrere gleich gute, entscheidet der Mensch (TresorFehler
    nennt die Namen). Das Ergebnis darf NICHT zurueck an die KI - der Aufrufer tippt es und meldet nur Erfolg."""
    _haupt, daten = _fordere_offen(root)
    treffer = [(r, name, e) for r, name, e in _passende_eintraege(daten, seite) if e.get("passwort")]
    if not treffer:
        raise TresorFehler(f"Fuer '{seite}' habe ich keinen passenden Login mit Passwort im Tresor.")
    beste = treffer[0][0]
    top = [(name, e) for r, name, e in treffer if r == beste]
    if len(top) > 1:
        namen = ", ".join(n for n, _ in top)
        raise TresorFehler(f"Mehrere passende Logins ({namen}). Welchen? Nenne den Dienstnamen beim Einloggen.")
    name, e = top[0]
    return {"dienst": name, "benutzer": e.get("benutzer", ""), "passwort": e["passwort"], "url": e.get("url", "")}


# -- Streng: Ausfuellen im Nova-Browser nur auf der ECHTEN Adresse ----------------------------------
def adresse_fuer_tresor_grund(url: str) -> str:
    """Leer = auf dieser Seite darf der Tresor ausfuellen/speichern. Sonst der Grund (fuer Mensch und KI).
    Nur https, nie blanke IP-Adressen, nie der eigene Rechner oder Namen ohne Punkt (Heimnetz)."""
    try:
        teile = urlsplit(str(url or "").strip())
    except ValueError:
        return "Die Adresse der Seite ist nicht lesbar."
    if teile.scheme.lower() != "https":
        return "Passwoerter trage ich nur auf sicheren Seiten (https) ein."
    host = (teile.hostname or "").strip(".").lower()
    if not host or host == "localhost" or host.endswith(".localhost") or "." not in host:
        return "Auf dem eigenen Rechner oder Heimnetz-Namen trage ich keine Passwoerter ein."
    letzter = host.rsplit(".", 1)[-1]
    if ":" in host or host.startswith("[") or letzter.isdigit() or re.fullmatch(r"0x[0-9a-f]*", letzter):
        # wie der Browser: endet der Name auf eine Zahl, ist es eine IP-Adresse (auch 2130706433, 0x7f.1 ...)
        return "Auf blanken IP-Adressen trage ich keine Passwoerter ein."
    return ""


def _strenge_treffer(daten: dict, url: str) -> list[tuple[int, str, dict]]:
    """Nur Eintraege, deren gespeicherte Adresse wirklich zur Seite gehoert: gleicher Host (0) oder gleiche
    registrierbare Domain (1). Ein Treffer nur ueber den Dienstnamen zaehlt hier NICHT (paypal.co ist nicht
    paypal.com, paypal.com.evil.de schon gar nicht)."""
    ziel_host = _host(url)
    ziel_dom = _domain(ziel_host)
    if not ziel_host:
        return []
    out = []
    for name, e in (daten.get("dienste") or {}).items():
        if not e.get("url"):
            continue
        e_host = _host(e.get("url", ""))
        if not e_host:
            continue
        if e_host == ziel_host:
            out.append((0, name, e))
        elif ziel_dom and _domain(e_host) == ziel_dom:
            out.append((1, name, e))
    out.sort(key=lambda t: (t[0], t[1].lower()))
    return out


def _daten_ohne_verlaengern(root) -> dict | None:
    a = _aktiv(root)
    return a[1] if a else None


def logins_fuer_adresse(root, url: str) -> list[dict]:
    """Passende Logins (streng) - NIE das Passwort. Leer, wenn der Tresor zu ist. Verlaengert die Offen-Zeit nicht."""
    daten = _daten_ohne_verlaengern(root)
    if daten is None or adresse_fuer_tresor_grund(url):
        return []
    return [{"dienst": n, "benutzer": e.get("benutzer", ""), "url": e.get("url", ""),
             "hat_passwort": bool(e.get("passwort")), "rang": r} for r, n, e in _strenge_treffer(daten, url)]


def nur_namens_treffer(root, url: str) -> list[str]:
    """Eintraege, die nur ueber den Namen passen (keine oder andere Adresse) - fuer einen Hinweis, nie zum Ausfuellen."""
    daten = _daten_ohne_verlaengern(root)
    if daten is None:
        return []
    streng = {n for _r, n, _e in _strenge_treffer(daten, url)}
    return [n for r, n, _e in _passende_eintraege(daten, url) if r == 2 and n not in streng]


def login_fuer_adresse(root, url: str, dienst: str = "") -> dict:
    """NUR fuer die Ausfuell-Schicht des Nova-Browsers: Benutzer + Passwort fuer GENAU diese Seite (streng).
    Das Ergebnis darf nie an die KI - der Aufrufer setzt es direkt ins Feld und meldet nur den Dienstnamen."""
    grund = adresse_fuer_tresor_grund(url)
    if grund:
        raise TresorFehler(grund)
    _haupt, daten = _fordere_offen(root)
    treffer = [(r, n, e) for r, n, e in _strenge_treffer(daten, url) if e.get("passwort") or e.get("benutzer")]
    if dienst:
        wahl = [(r, n, e) for r, n, e in treffer if n.lower() == dienst.strip().lower()]
        if not wahl and treffer:
            raise TresorFehler(f"'{dienst}' gehoert laut Tresor nicht zu dieser Seite ({_host(url)}) - zur Sicherheit "
                               "trage ich ihn hier nicht ein.")
        treffer = wahl
    if not treffer:
        raise TresorFehler(f"Fuer {_host(url) or 'diese Seite'} ist kein Login mit passender Adresse im Tresor.")
    beste = treffer[0][0]
    top = [(n, e) for r, n, e in treffer if r == beste]
    if len(top) > 1:
        raise TresorFehler("Mehrere passende Logins (" + ", ".join(n for n, _ in top) + "). Welchen? Nenne den "
                           "Dienstnamen.")
    name, e = top[0]
    return {"dienst": name, "benutzer": e.get("benutzer", ""), "passwort": e.get("passwort", ""), "url": e.get("url", "")}


def speichern_vorschlag(root, url: str, benutzer: str, passwort: str) -> dict | None:
    """Nach einer Anmeldung des Menschen im Nova-Browser: Was waere zu speichern? None = nichts (Tresor zu,
    unsichere Seite, schon genau so gespeichert). Sonst {art: neu|aktualisieren, dienst, benutzer, url} -
    NIE das Passwort (das bleibt beim Aufrufer und geht nach dem Ja direkt in zugang_uebernehmen)."""
    if not passwort or adresse_fuer_tresor_grund(url):
        return None
    daten = _daten_ohne_verlaengern(root)
    if daten is None:
        return None
    benutzer = (benutzer or "").strip()[:200]
    host = _host(url)
    treffer = _strenge_treffer(daten, url)
    gleich = [(n, e) for _r, n, e in treffer if (e.get("benutzer") or "").strip().lower() == benutzer.lower()]
    if not gleich and not benutzer and len(treffer) == 1:
        gleich = [(treffer[0][1], treffer[0][2])]
    if gleich:
        name, e = gleich[0]
        if e.get("passwort") == passwort:
            return None
        return {"art": "aktualisieren", "dienst": name, "benutzer": benutzer or e.get("benutzer", ""),
                "url": e.get("url") or f"https://{host}"}
    dienste = daten.get("dienste") or {}
    name = _domain(host) or host
    if name in dienste:
        name = f"{name} ({benutzer})" if benutzer else f"{name} (2)"
    n = 2
    basis = name
    while name in dienste:
        n += 1
        name = f"{basis} {n}"
    return {"art": "neu", "dienst": name[:80], "benutzer": benutzer, "url": f"https://{host}"}


def zugang_uebernehmen(root, url: str, benutzer: str, passwort: str, dienst: str) -> str:
    """Zugangsdaten aus dem Nova-Browser in den Tresor (nur mit offenem Tresor, nur https). Das Passwort geht
    direkt hierher - nie an die KI, nie ins Log. Rueckgabe ohne Passwort."""
    grund = adresse_fuer_tresor_grund(url)
    if grund:
        raise TresorFehler(grund)
    _haupt, daten = _fordere_offen(root)
    alt = (daten.get("dienste") or {}).get(dienst) or {}
    return eintrag(root, dienst, benutzer=benutzer, passwort=passwort, url="" if alt.get("url") else f"https://{_host(url)}")


def hat(root, dienst: str) -> bool:
    a = _aktiv(root)
    if a is None:
        return False
    return _finde(a[1], dienst) is not None


def vordergrund_titel() -> str:
    """Titel des Fensters vorne (nur lesen, fuer die Rueckfrage 'wohin wird getippt?'). Leer im Testlauf."""
    if sys.platform != "win32" or _testlauf():
        return ""
    try:
        import ctypes
        from ctypes import wintypes

        u32 = ctypes.WinDLL("user32", use_last_error=True)
        u32.GetForegroundWindow.restype = wintypes.HWND
        u32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        puffer = ctypes.create_unicode_buffer(256)
        u32.GetWindowTextW(u32.GetForegroundWindow(), puffer, 256)
        return puffer.value.strip()[:120]
    except Exception:  # noqa: BLE001
        return ""


# -- Rueckfall: blind ins Vordergrundfenster tippen (nur in ein ausgewaehltes Passwortfeld) ---------
_FOKUS_SKRIPT = r"""
$f = $null
try { $f = [System.Windows.Automation.AutomationElement]::FocusedElement } catch {}
if ($f -eq $null) { Aus @{ ok = $false }; return }
$c = $f.Current
$typ = ($c.ControlType.ProgrammaticName -replace '^ControlType\.', '')
$nurLesen = $false; $vp = $null
try { if ($f.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern, [ref]$vp)) { $nurLesen = [bool]$vp.Current.IsReadOnly } } catch {}
$fg = [NovaU32]::GetForegroundWindow().ToInt64()
$titel = ''
try { $titel = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]$fg).Current.Name } catch {}
Aus @{ ok = $true; passwort = [bool]$c.IsPassword; typ = $typ; pid = [int]$c.ProcessId; eigen = ([int]$c.ProcessId -eq [int]$A.eigen_pid); fenster = $fg; titel = [string]$titel; nur_lesen = $nurLesen; aktiv = [bool]$c.IsEnabled }
"""


def _fokus_lesen(W, ki_name: str) -> dict | None:
    """Was hat gerade den Tastatur-Fokus? (Windows-Bedienungshilfe UIA, nur lesen). None = nicht pruefbar."""
    try:
        skripte = getattr(W, "SKRIPTE", None)
        if isinstance(skripte, dict):
            skripte.setdefault("tresor_fokus", _FOKUS_SKRIPT)
        r = W.ausfuehren("tresor_fokus", {}, ki_name=ki_name)
    except Exception:  # noqa: BLE001
        return None
    return r if isinstance(r, dict) and r.get("ok") else None


def blind_ziel(ki_name: str = "Nova", steuerung=None) -> dict:
    """Vorab-Pruefung fuer das blinde Tippen: wohin ginge es? {ok, grund, titel}. Tippt nichts."""
    try:
        W = steuerung
        if W is None:
            from . import windows_steuerung as W  # noqa: N811
    except ImportError:
        return {"ok": False, "grund": "Blind tippen geht nur unter Windows.", "titel": ""}
    if not W.verfuegbar():
        return {"ok": False, "grund": "Blind tippen geht nur unter Windows.", "titel": ""}
    if W.eigenes_fenster_vorne(ki_name):
        return {"ok": False, "grund": "Vorne ist Novas eigenes Fenster - dort tippe ich kein Passwort. Klick erst in das "
                                      "Passwortfeld der Login-Seite.", "titel": ""}
    f = _fokus_lesen(W, ki_name)
    if f is None:
        return {"ok": False, "grund": "Ich kann gerade nicht sicher pruefen, ob ein Passwortfeld ausgewaehlt ist - "
                                      "deshalb tippe ich nichts.", "titel": ""}
    if f.get("eigen"):
        return {"ok": False, "grund": "Der Fokus liegt in Novas eigenem Fenster - dort tippe ich kein Passwort.",
                "titel": ""}
    if not f.get("passwort") or f.get("nur_lesen") or f.get("aktiv") is False:
        return {"ok": False, "grund": "Ausgewaehlt ist kein Passwortfeld. Klick bitte zuerst in das PASSWORT-Feld der "
                                      "Login-Seite - blind tippe ich nur dort hinein.", "titel": str(f.get("titel") or "")}
    return {"ok": True, "grund": "", "titel": str(f.get("titel") or ""), "fokus": f}


def tippe_login(daten: dict, ki_name: str = "Nova", steuerung=None) -> bool:
    """Rueckfall ohne Nova-Browser: tippt in das Vordergrundfenster - aber NUR, wenn dort ein Passwortfeld
    ausgewaehlt ist und es kein Nova-Fenster ist (sonst TresorFehler mit Grund). Der Benutzername kommt per
    Umschalt+Tab ins Feld davor, wenn das ein normales Textfeld ist; danach muss wieder das Passwortfeld den
    Fokus haben, sonst wird das Passwort NICHT getippt. Nie Enter/Absenden. Gibt True bei Erfolg zurueck."""
    W = steuerung
    if W is None:
        try:
            from . import windows_steuerung as W  # noqa: N811
        except ImportError:
            return False
    if not W.verfuegbar():
        return False
    passwort = str(daten.get("passwort") or "")
    benutzer = str(daten.get("benutzer") or "")
    if not passwort:
        raise TresorFehler("Fuer diesen Login ist kein Passwort hinterlegt.")
    if any(z in passwort + benutzer for z in "\r\n"):
        raise TresorFehler("Der gespeicherte Login enthaelt einen Zeilenumbruch - den tippe ich nicht (wuerde absenden).")
    vorab = blind_ziel(ki_name, W)
    if not vorab["ok"]:
        raise TresorFehler(vorab["grund"])
    start = vorab["fokus"]

    def gleiches_fenster(f: dict | None) -> bool:
        return bool(f) and f.get("fenster") == start.get("fenster") and f.get("pid") == start.get("pid") \
            and not f.get("eigen")

    try:
        if benutzer:
            W.ausfuehren("tasten", {"aktion": "tasten", "tasten": ["shift", "tab"]}, ki_name=ki_name)
            f = _fokus_lesen(W, ki_name)
            if gleiches_fenster(f) and not f.get("passwort") and f.get("typ") in ("Edit", "ComboBox") \
                    and not f.get("nur_lesen"):
                W.ausfuehren("tasten", {"aktion": "tasten", "tasten": ["ctrl", "a"]}, ki_name=ki_name)
                W.ausfuehren("tasten", {"aktion": "tippen", "text": benutzer}, ki_name=ki_name)
            W.ausfuehren("tasten", {"aktion": "tasten", "tasten": ["tab"]}, ki_name=ki_name)
            f = _fokus_lesen(W, ki_name)
            if not (gleiches_fenster(f) and f.get("passwort")):
                raise TresorFehler("Nach dem Benutzernamen war das Passwortfeld nicht mehr ausgewaehlt - das Passwort "
                                   "habe ich NICHT getippt. Klick ins Passwortfeld und versuch es nochmal.")
        W.ausfuehren("tasten", {"aktion": "tippen", "text": passwort}, ki_name=ki_name)
        return True
    except TresorFehler:
        raise
    except Exception:  # noqa: BLE001 - nie Einzelheiten (koennten das Passwort betreffen)
        logger.warning("Tresor: Login-Eingabe fehlgeschlagen")
        return False


def status_text(root) -> str:
    if not existiert(root):
        return "Kein Tresor angelegt."
    if not ist_offen(root):
        return "Tresor vorhanden, aber zu (Haupt-Passwort noetig)."
    a = _aktiv(root)
    return f"Tresor offen - {len(a[1].get('dienste') or {})} Eintraege."
