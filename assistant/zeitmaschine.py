"""Zeitmaschine fuer den PC: Nova merkt sich, was sich geaendert hat - und macht es auf Wunsch rueckgaengig.

Drei Teile. Reine, gut testbare Logik; alles mit Seiteneffekten (Registry lesen/schreiben, Programme starten)
ist einspeisbar:

1. Zeitpunkte (Schnappschuesse): installierte Programme (Registry-Uninstall-Schluessel HKLM/HKCU inkl.
   WOW6432Node), Autostart-Eintraege (Run/RunOnce + Autostart-Ordner) und ein paar harmlose Einstellungen
   (Standard-Browser, Energieplan, Hell/Dunkel, Proxy, hosts-Datei ...). Hier wird NUR gelesen. Gespeichert als
   JSON unter <root>/data/zeitmaschine/zeitpunkte/. Der Leser ist eine einspeisbare Funktion -> Tests laufen
   ohne echte Registry.
2. Datei-Sicherung: sichern_vor_aenderung() kopiert eine Datei, BEVOR Novas Werkzeuge sie ueberschreiben oder
   loeschen, nach <root>/data/zeitmaschine/sicherungen/ und schreibt ein Journal (journal.jsonl). Grenzen: eine
   Datei hoechstens 50 MB, alle Sicherungen zusammen hoechstens 2 GB, Sicherungen aelter als 30 Tage werden
   aufgeraeumt. Geheimnisse (.env, privat.pem, .nova-premium, Schluessel ...) werden NIE kopiert.
3. Vergleichen + Rueckgaengig: was ist seit einem Zeitpunkt neu/weg/anders (Text fuer Laien); eine Datei aus der
   Sicherung zurueckholen (der jetzige Stand wird vorher selbst gesichert -> auch das Rueckgaengig ist
   umkehrbar); einen Autostart-Eintrag entfernen/wiederherstellen (Schreiber einspeisbar); bei einem NEUEN
   Programm nur das Deinstallationsprogramm des Herstellers sichtbar starten (Starter einspeisbar) - nie still,
   nie automatisch.

Rechte-Rueckfragen macht das Werkzeug (assistant/tools/zeitmaschine_tool.py), nicht dieses Modul.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable

ORDNER = ("data", "zeitmaschine")
MAX_DATEI_BYTES = 50 * 1024 * 1024        # groessere Dateien werden nicht gesichert (nur protokolliert)
MAX_GESAMT_BYTES = 2 * 1024 ** 3          # alle Sicherungen zusammen
MAX_ALTER_TAGE = 30                       # aeltere Sicherungen/Journal-Eintraege werden aufgeraeumt
MAX_ZEITPUNKTE = 60                       # so viele Schnappschuesse bleiben (aelteste fliegen raus)
MAX_ORDNER_INHALT = 256 * 1024            # Autostart-Verknuepfungen bis zu dieser Groesse kommen in den Zeitpunkt
TAG = 86400
_MAX_LISTE = 30                           # so viele Zeilen je Abschnitt im Vergleichstext

_SPERRE = threading.RLock()               # Journal + Sicherungen: ein Schreiber zur Zeit (Werkzeuge laufen parallel)
_NR_CACHE: dict[str, tuple[int, int, int]] = {}   # Journal-Pfad -> (mtime_ns, groesse, hoechste nr)
_ID_MUSTER = re.compile(r"^\d{8}-\d{6}(?:-\d{1,3})?$")
_SICHERUNG_NAME = re.compile(r"^\d{10,16}_[A-Za-z0-9._-]{1,200}$")
_SICHERUNG_ZEIT = re.compile(r"^(\d{10,16})_")
_STEUERZEICHEN = re.compile(r"[\x00-\x1f\x7f]+")
# Schalter, mit denen ein Deinstallationsprogramm ohne Fenster/Rueckfrage laufen wuerde -> nie benutzen.
_STILL = re.compile(r"(?i)(?:^|\s)(?:/|-{1,2})(?:quiet|qn[+-]?|qb[!+-]*|q|s|silent|verysilent|suppressmsgboxes|"
                    r"passive|uninstall-silent)(?=\s|$)")

DATEI_ARTEN = ("geaendert", "geloescht", "neu")


class ZeitmaschineFehler(Exception):
    """Verstaendliche Meldung fuer den Menschen (wird vom Werkzeug als Text zurueckgegeben)."""


# ============================================================ Pfade + kleine Helfer
def ordner(root) -> Path:
    return Path(root).joinpath(*ORDNER)


def _zeitpunkte_dir(root) -> Path:
    return ordner(root) / "zeitpunkte"


def _sicherungen_dir(root) -> Path:
    return ordner(root) / "sicherungen"


def _journal_pfad(root) -> Path:
    return ordner(root) / "journal.jsonl"


def _zeit_text(t) -> str:
    try:
        return time.strftime("%d.%m.%Y %H:%M", time.localtime(float(t)))
    except (TypeError, ValueError, OverflowError, OSError):
        return "?"


def _mb(n) -> str:
    return f"{float(n or 0) / (1024 * 1024):.1f} MB"


def _text(wert, laenge: int = 200) -> str:
    """Registry-/Fremdwerte als kurze, einzeilige Zeichenkette (ohne Steuerzeichen)."""
    if wert is None:
        return ""
    return _STEUERZEICHEN.sub(" ", str(wert)).strip()[:laenge]


def _abs(p) -> str:
    return os.path.abspath(str(p))


def _pfad_schluessel(p) -> str:
    return os.path.normcase(_abs(p))


def _innerhalb(p, basis) -> bool:
    a, b = _pfad_schluessel(p), _pfad_schluessel(basis).rstrip("\\/")
    return a == b or a.startswith(b + os.sep)


def _sha_datei(pfad: Path) -> str:
    h = hashlib.sha256()
    with Path(pfad).open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _json_schreiben(pfad: Path, daten) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    tmp = pfad.with_name(pfad.name + ".tmp")
    tmp.write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, pfad)


def _loeschen(pfad) -> bool:
    try:
        os.remove(pfad)
        return True
    except OSError:
        return False


def _fehler(text: str) -> dict:
    return {"ok": False, "error": text}


# ============================================================ Geschuetzte Dateien (nie kopieren)
_GESCHUETZT_NAMEN = frozenset({
    "privat.pem", "pins.json", "tresor.bin", "tresor.tmp", "server_token", "geraet.id", "owner_generator.json",
    "generator.json", "codewort.json", "premium.json", "id_rsa", "id_ed25519", "id_ecdsa", "id_dsa",
    ".git-credentials", ".netrc", ".pypirc", ".npmrc",
})
_GESCHUETZT_ENDUNGEN = (".pem", ".key", ".pfx", ".p12", ".keystore", ".jks", ".kdbx", ".session", ".ppk")
_GESCHUETZT_ORDNER = frozenset({".nova-premium", ".ssh", ".gnupg", ".aws", ".azure", ".kube", ".journal",
                                ".papierkorb"})


def _nova_gesperrt(root, p) -> bool:
    """Liegt p im Nova-Ordner auf der Sperrliste der Datei-Werkzeuge (Einstellungen, Tresor, Gedaechtnis ...)?"""
    if not _innerhalb(p, root):
        return False
    basis = _pfad_schluessel(root).rstrip("\\/")
    rel = _pfad_schluessel(p)[len(basis) + 1:].replace("\\", "/").lower()
    try:
        from .permissions import PermissionManager as PM
    except Exception:  # noqa: BLE001 - ohne Sperrliste gelten nur die eigenen Regeln unten
        return False
    return rel in PM.GESPERRT or rel.startswith(PM.GESPERRT_PRAEFIXE)


def ist_geschuetzt(root, pfad) -> bool:
    """Schluessel, Passwoerter und Novas eigene Geheimnisse - die kopiert und ueberschreibt die Zeitmaschine nie.
    Geprueft werden der Pfad selbst und (bei Verknuepfungen) das echte Ziel."""
    kandidaten = [Path(_abs(pfad))]
    try:
        kandidaten.append(Path(pfad).resolve())
    except (OSError, RuntimeError, ValueError):
        pass
    for p in kandidaten:
        name = p.name.lower()
        if name == ".env" or name.startswith(".env.") or name in _GESCHUETZT_NAMEN or name.endswith(_GESCHUETZT_ENDUNGEN):
            return True
        if any(teil.lower() in _GESCHUETZT_ORDNER for teil in p.parts):
            return True
        if any("nova-premium" in teil.lower() for teil in p.parts):
            return True
        if _innerhalb(p, ordner(root)) or _nova_gesperrt(root, p):
            return True
    return False


# ============================================================ Journal
def journal(root) -> list[dict]:
    """Alle Eintraege, aelteste zuerst. Kaputte/untergeschobene Zeilen werden uebersprungen."""
    try:
        text = _journal_pfad(root).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    aus: list[dict] = []
    for zeile in text.splitlines():
        zeile = zeile.strip()
        if not zeile:
            continue
        try:
            e = json.loads(zeile)
        except ValueError:
            continue
        if (isinstance(e, dict) and type(e.get("nr")) is int and isinstance(e.get("zeit"), (int, float))
                and not isinstance(e.get("zeit"), bool)):
            aus.append(e)
    return aus


def _hoechste_nr(root) -> int:
    """Hoechste vergebene Nummer. Schnell ueber einen Zwischenspeicher, solange nur wir das Journal schreiben;
    hat sich die Datei anders geaendert, wird neu gezaehlt."""
    pfad = _journal_pfad(root)
    try:
        st = pfad.stat()
    except OSError:
        return 0
    schluessel = _pfad_schluessel(pfad)
    gemerkt = _NR_CACHE.get(schluessel)
    if gemerkt and gemerkt[0] == st.st_mtime_ns and gemerkt[1] == st.st_size:
        return gemerkt[2]
    hoechste = max((e["nr"] for e in journal(root)), default=0)
    _NR_CACHE[schluessel] = (st.st_mtime_ns, st.st_size, hoechste)
    return hoechste


def _journal_eintrag(root, eintrag: dict, jetzt: float) -> dict:
    with _SPERRE:
        nr = _hoechste_nr(root) + 1
        e = {"nr": nr, "zeit": float(jetzt), **{k: v for k, v in eintrag.items() if v is not None}}
        pfad = _journal_pfad(root)
        pfad.parent.mkdir(parents=True, exist_ok=True)
        with pfad.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")
        try:
            st = pfad.stat()
            _NR_CACHE[_pfad_schluessel(pfad)] = (st.st_mtime_ns, st.st_size, nr)
        except OSError:
            pass
        return e


def _journal_nr(root, nr) -> dict | None:
    try:
        nr = int(nr)
    except (TypeError, ValueError):
        return None
    return next((e for e in reversed(journal(root)) if e["nr"] == nr), None)


# ============================================================ Datei-Sicherung
def _sicherer_name(name: str) -> str:
    sauber = re.sub(r"[^A-Za-z0-9._-]+", "_", str(name or "datei"))[:80].strip("._") or "datei"
    return sauber


def _sicherung_zeit(name: str, ersatz: float) -> float:
    m = _SICHERUNG_ZEIT.match(name)
    return int(m.group(1)) / 1000.0 if m else float(ersatz)


def _sicherung_pfad(root, name) -> Path | None:
    """Pfad einer Sicherung - nur, wenn der Name harmlos ist und sie wirklich im Sicherungsordner liegt."""
    name = str(name or "")
    if not _SICHERUNG_NAME.match(name):
        return None
    p = _sicherungen_dir(root) / name
    return p if _innerhalb(p, _sicherungen_dir(root)) else None


def _sicherungen_aufraeumen(root, jetzt: float, *, max_alter_tage: float = MAX_ALTER_TAGE,
                            max_gesamt: int | None = None, platz_fuer: int = 0) -> dict:
    """Sicherungen aelter als max_alter_tage loeschen; dann die aeltesten, bis platz_fuer Bytes unter die
    Gesamtgrenze passen. Halb kopierte Reste (.teil) nach einer Stunde weg."""
    max_gesamt = MAX_GESAMT_BYTES if max_gesamt is None else int(max_gesamt)
    grenze = jetzt - max_alter_tage * TAG
    geloescht, frei = 0, 0
    dateien: list[tuple[float, int, str]] = []
    try:
        eintraege = list(os.scandir(_sicherungen_dir(root)))
    except OSError:
        eintraege = []
    for e in eintraege:
        try:
            if not e.is_file(follow_symlinks=False):
                continue
            st = e.stat(follow_symlinks=False)
        except OSError:
            continue
        if e.name.endswith(".teil"):
            if st.st_mtime < jetzt - 3600:
                _loeschen(e.path)
            continue
        dateien.append((_sicherung_zeit(e.name, st.st_mtime), st.st_size, e.path))
    dateien.sort()
    behalten: list[tuple[float, int, str]] = []
    for zeit, groesse, pfad in dateien:
        if zeit < grenze and _loeschen(pfad):
            geloescht, frei = geloescht + 1, frei + groesse
        else:
            behalten.append((zeit, groesse, pfad))
    gesamt = sum(g for _z, g, _p in behalten)
    while behalten and gesamt + max(0, int(platz_fuer)) > max_gesamt:
        _zeit, groesse, pfad = behalten.pop(0)
        if _loeschen(pfad):
            geloescht, frei, gesamt = geloescht + 1, frei + groesse, gesamt - groesse
    return {"geloescht": geloescht, "frei_bytes": frei, "gesamt_bytes": gesamt, "anzahl": len(behalten)}


def _sichern(root, pfad, grund: str, art: str | None, jetzt: float, rueckgaengig_von: int | None = None) -> dict | None:
    p = Path(_abs(pfad))
    if _innerhalb(p, ordner(root)):
        return None                       # eigene Sicherungen/Zeitpunkte nie sichern (sonst endlos)
    with _SPERRE:
        da = p.exists()
        if art not in DATEI_ARTEN:
            art = "geaendert" if da else "neu"
        eintrag: dict[str, Any] = {"typ": "datei", "art": art, "pfad": str(p), "grund": _text(grund, 200),
                                   "sicherung": None, "rueckgaengig_von": rueckgaengig_von}
        hinweis = ""
        if not da:
            if art != "neu":
                hinweis = "Datei gab es nicht"
        elif ist_geschuetzt(root, p):
            hinweis = "geschuetzt (Schluessel/Geheimnis) - wird nie gesichert"
        elif p.is_dir():
            hinweis = "Ordner - wird nicht einzeln gesichert"
        elif not p.is_file():
            hinweis = "keine normale Datei"
        else:
            groesse = p.stat().st_size
            eintrag["groesse"] = groesse
            if groesse > MAX_DATEI_BYTES:
                hinweis = f"zu gross ({_mb(groesse)}, Grenze {MAX_DATEI_BYTES // (1024 * 1024)} MB) - nicht gesichert"
            else:
                _sicherungen_aufraeumen(root, jetzt, platz_fuer=groesse)
                sdir = _sicherungen_dir(root)
                sdir.mkdir(parents=True, exist_ok=True)
                ziel = sdir / f"{int(jetzt * 1000):013d}_{secrets.token_hex(3)}_{_sicherer_name(p.name)}"
                tmp = ziel.with_name(ziel.name + ".teil")
                try:
                    shutil.copyfile(p, tmp)
                    sha = _sha_datei(tmp)
                    os.replace(tmp, ziel)
                    eintrag.update(sicherung=ziel.name, sha=sha, groesse=ziel.stat().st_size)
                    try:
                        eintrag["mtime"] = p.stat().st_mtime
                    except OSError:
                        pass
                except OSError as exc:
                    _loeschen(tmp)
                    hinweis = f"konnte nicht kopiert werden ({exc.__class__.__name__})"
        if hinweis:
            eintrag["hinweis"] = hinweis
        return _journal_eintrag(root, eintrag, jetzt)


def sichern_vor_aenderung(root, pfad, grund: str = "", *, art: str | None = None, jetzt: float | None = None,
                          rueckgaengig_von: int | None = None) -> dict | None:
    """Vor dem Ueberschreiben/Loeschen durch Novas Werkzeuge aufrufen: kopiert die Datei versioniert in die
    Zeitmaschine und schreibt einen Journal-Eintrag (Zeit, Pfad, Art geaendert/geloescht/neu, Sicherung).

    art: None = automatisch ("geaendert", wenn die Datei da ist, sonst "neu"); "geloescht" vor dem Loeschen.
    Gibt den Journal-Eintrag zurueck - 'sicherung' ist None, wenn nichts kopiert wurde (Grund in 'hinweis': zu
    gross, geschuetzt, Ordner ...). Wirft NIE: ein Fehler hier darf die eigentliche Dateiaktion nicht aufhalten
    (dann None)."""
    try:
        return _sichern(root, pfad, grund, art, time.time() if jetzt is None else float(jetzt), rueckgaengig_von)
    except Exception:  # noqa: BLE001 - Sicherung ist Beiwerk, nie der Grund fuer einen Abbruch
        return None


def datei_aenderungen(root, seit: float | None = None, bis: float | None = None, pfad: str = "") -> list[dict]:
    """Datei-Eintraege aus dem Journal (aelteste zuerst), optional ab/bis Zeit und fuer einen Pfad."""
    schluessel = _pfad_schluessel(pfad) if pfad else ""
    aus = []
    for e in journal(root):
        if e.get("typ") != "datei":
            continue
        if seit is not None and e["zeit"] < float(seit):
            continue
        if bis is not None and e["zeit"] > float(bis):
            continue
        if schluessel and _pfad_schluessel(e.get("pfad") or "") != schluessel:
            continue
        aus.append(e)
    return aus


def datei_eintrag_finden(root, nr: int | None = None, pfad: str = "") -> dict | None:
    """Ein Datei-Eintrag per Nummer - oder der neueste fuer einen Pfad."""
    if nr:
        e = _journal_nr(root, nr)
        return e if e and e.get("typ") == "datei" else None
    if pfad:
        passende = datei_aenderungen(root, pfad=pfad)
        return passende[-1] if passende else None
    return None


def datei_wiederherstellen(root, nr: int, *, jetzt: float | None = None) -> dict:
    """Holt den Stand VOR Journal-Eintrag `nr` zurueck. Der jetzige Stand wird vorher selbst gesichert (neuer
    Eintrag mit rueckgaengig_von) - so laesst sich auch das Rueckgaengig wieder rueckgaengig machen. War die Datei
    von Nova neu angelegt, wird sie (gesichert) wieder entfernt."""
    jetzt = time.time() if jetzt is None else float(jetzt)
    with _SPERRE:
        e = datei_eintrag_finden(root, nr=nr)
        if e is None:
            return _fehler(f"Keinen Datei-Eintrag Nr. {nr} in der Zeitmaschine gefunden.")
        nr = e["nr"]
        roh = str(e.get("pfad") or "")
        if not roh or not os.path.isabs(roh):
            return _fehler("Dieser Eintrag hat keinen gueltigen Pfad.")
        ziel = Path(roh)
        if ist_geschuetzt(root, ziel):
            return _fehler("Das ist eine geschuetzte Datei (Schluessel/Geheimnis/Nova-Daten) - die fasst die "
                           "Zeitmaschine nicht an.")
        wann = _zeit_text(e["zeit"])
        if e.get("sicherung"):
            return _aus_sicherung(root, e, ziel, nr, wann, jetzt)
        if e.get("art") == "neu":
            if not ziel.exists():
                return {"ok": True, "unveraendert": True,
                        "text": f"{ziel.name} gibt es schon nicht mehr - nichts zu tun."}
            if not ziel.is_file():
                return _fehler(f"An der Stelle von {ziel.name} liegt jetzt ein Ordner - nichts geaendert.")
            vorab = _sichern(root, ziel, f"Rueckgaengig von #{nr}: Datei war neu", "geloescht", jetzt, nr)
            if not vorab or not vorab.get("sicherung"):
                return _fehler("Den jetzigen Stand konnte ich nicht sichern (" + str((vorab or {}).get("hinweis")
                               or "unbekannter Fehler") + ") - darum nichts entfernt.")
            ziel.unlink()
            return {"ok": True, "nr": vorab["nr"], "pfad": str(ziel),
                    "text": (f"{ziel.name} hatte Nova am {wann} neu angelegt - die Datei ist jetzt wieder weg. "
                             f"Sie ist gesichert (Nr. {vorab['nr']}), falls du sie doch brauchst.")}
        return _fehler(f"Von Aenderung #{nr} gibt es keine Sicherung ({e.get('hinweis') or 'unbekannt'}).")


def _aus_sicherung(root, e: dict, ziel: Path, nr: int, wann: str, jetzt: float) -> dict:
    quelle = _sicherung_pfad(root, e.get("sicherung"))
    if quelle is None:
        return _fehler("Die Sicherung dieses Eintrags liegt nicht im Zeitmaschinen-Ordner - nicht zurueckgeholt.")
    if not quelle.is_file():
        return _fehler(f"Die Sicherung von #{nr} gibt es nicht mehr (aelter als {MAX_ALTER_TAGE} Tage oder wegen "
                       "der Speichergrenze aufgeraeumt).")
    if ziel.is_dir():
        return _fehler(f"An der Stelle von {ziel.name} liegt jetzt ein Ordner - nicht ueberschrieben.")
    erwartet = e.get("sha")
    if ziel.is_file() and erwartet:
        try:
            if _sha_datei(ziel) == erwartet:
                return {"ok": True, "unveraendert": True,
                        "text": f"{ziel.name} ist schon auf dem Stand vor Aenderung #{nr} - nichts zu tun."}
        except OSError:
            pass
    # Erst die Sicherung neben das Ziel kopieren und pruefen, DANN den jetzigen Stand sichern (das Aufraeumen
    # dabei koennte sonst genau diese Sicherung entfernen), dann austauschen.
    ziel.parent.mkdir(parents=True, exist_ok=True)
    tmp = ziel.with_name(f"{ziel.name}.zm-{secrets.token_hex(3)}.teil")
    try:
        shutil.copyfile(quelle, tmp)
        if erwartet and _sha_datei(tmp) != erwartet:
            _loeschen(tmp)
            return _fehler(f"Die Sicherung von #{nr} wurde veraendert - nicht zurueckgeholt.")
        if ziel.exists():
            vorab = _sichern(root, ziel, f"Stand vor Rueckgaengig von #{nr}", "geaendert", jetzt, nr)
            if not vorab or not vorab.get("sicherung"):
                _loeschen(tmp)
                return _fehler("Den jetzigen Stand konnte ich nicht sichern (" + str((vorab or {}).get("hinweis")
                               or "unbekannter Fehler") + ") - darum nichts ueberschrieben.")
        else:
            vorab = _sichern(root, ziel, f"Rueckgaengig von #{nr}: Datei wiederhergestellt", "neu", jetzt, nr)
        os.replace(tmp, ziel)
    except OSError as exc:
        _loeschen(tmp)
        return _fehler(f"Zurueckholen ging nicht: {exc}")
    if isinstance(e.get("mtime"), (int, float)):
        try:
            os.utime(ziel, (time.time(), float(e["mtime"])))
        except (OSError, ValueError, OverflowError):
            pass
    nachweis = f" Der Stand davor ist gesichert (Nr. {vorab['nr']}) - auch das laesst sich rueckgaengig machen." \
        if vorab else ""
    return {"ok": True, "nr": vorab["nr"] if vorab else None, "pfad": str(ziel),
            "text": f"{ziel.name} ist wieder auf dem Stand vor Aenderung #{nr} ({wann}).{nachweis}"}


# ============================================================ PC-Zustand lesen (nur lesen)
_UNINSTALL = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUNONCE = r"Software\Microsoft\Windows\CurrentVersion\RunOnce"
# Programme: (Kurzname, Wurzel, Ansicht) - Ansicht "32" = WOW6432Node
_PROGRAMM_QUELLEN = (("hklm64", "HKLM", "64"), ("hklm32", "HKLM", "32"), ("hkcu", "HKCU", ""))
# Autostart in der Registry: quelle -> (Wurzel, Schluessel, Ansicht)
AUTOSTART_REGISTRY = {
    "hkcu_run": ("HKCU", _RUN, ""),
    "hkcu_runonce": ("HKCU", _RUNONCE, ""),
    "hklm_run": ("HKLM", _RUN, "64"),
    "hklm_runonce": ("HKLM", _RUNONCE, "64"),
    "hklm_run32": ("HKLM", _RUN, "32"),
    "hklm_runonce32": ("HKLM", _RUNONCE, "32"),
}
AUTOSTART_ORDNER = ("ordner_benutzer", "ordner_alle")
QUELLE_TEXT = {
    "hkcu_run": "Registry, nur du", "hkcu_runonce": "Registry, einmalig, nur du",
    "hklm_run": "Registry, alle Benutzer", "hklm_runonce": "Registry, einmalig, alle Benutzer",
    "hklm_run32": "Registry 32-Bit, alle Benutzer", "hklm_runonce32": "Registry 32-Bit, einmalig, alle Benutzer",
    "ordner_benutzer": "Autostart-Ordner, nur du", "ordner_alle": "Autostart-Ordner, alle Benutzer",
}
EINSTELLUNG_NAMEN = {
    "standard_browser": "Standard-Browser", "standard_mail": "Standard-Mailprogramm",
    "standard_pdf": "Standard-Programm fuer PDF", "design_apps": "Farbmodus der Apps",
    "design_windows": "Farbmodus von Windows", "dateiendungen": "Dateiendungen im Explorer",
    "taskleiste": "Taskleiste ausgerichtet", "benutzerkontensteuerung": "Benutzerkontensteuerung (UAC)",
    "hintergrundbild": "Hintergrundbild", "proxy": "Proxy fuers Internet", "energieplan": "Energieplan",
    "hosts_datei": "hosts-Datei (Adressen-Sperrliste)",
}
_ADVANCED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced"
_PERSONALIZE = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
# (schluessel, Wurzel, Pfad, Wertname, Umwandlung)
_EINSTELLUNGEN = (
    ("standard_browser", "HKCU", r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice",
     "ProgId", "progid"),
    ("standard_mail", "HKCU", r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\mailto\UserChoice",
     "ProgId", "progid"),
    ("standard_pdf", "HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\.pdf\UserChoice",
     "ProgId", "progid"),
    ("design_apps", "HKCU", _PERSONALIZE, "AppsUseLightTheme", "hell"),
    ("design_windows", "HKCU", _PERSONALIZE, "SystemUsesLightTheme", "hell"),
    ("dateiendungen", "HKCU", _ADVANCED, "HideFileExt", "endungen"),
    ("taskleiste", "HKCU", _ADVANCED, "TaskbarAl", "taskleiste"),
    ("benutzerkontensteuerung", "HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System", "EnableLUA",
     "an_aus"),
    ("hintergrundbild", "HKCU", r"Control Panel\Desktop", "WallPaper", "dateiname"),
)
_PROGID_NAMEN = (("MSEdge", "Microsoft Edge"), ("ChromeHTML", "Google Chrome"), ("ChromePDF", "Google Chrome"),
                 ("Firefox", "Firefox"), ("BraveHTML", "Brave"), ("BravePDF", "Brave"),
                 ("OperaGXStable", "Opera GX"), ("OperaStable", "Opera"), ("VivaldiHTM", "Vivaldi"),
                 ("AcroExch", "Adobe Acrobat"), ("Acrobat", "Adobe Acrobat"), ("Outlook", "Outlook"),
                 ("Thunderbird", "Thunderbird"), ("SumatraPDF", "SumatraPDF"))


def _wurzel(wr, name: str):
    return wr.HKEY_LOCAL_MACHINE if name == "HKLM" else wr.HKEY_CURRENT_USER


def _ansicht(wr, ansicht: str) -> int:
    if ansicht == "64":
        return int(getattr(wr, "KEY_WOW64_64KEY", 0))
    if ansicht == "32":
        return int(getattr(wr, "KEY_WOW64_32KEY", 0))
    return 0


def _wert(wr, schluessel, name):
    try:
        return wr.QueryValueEx(schluessel, name)[0]
    except OSError:
        return None


def _programm_eintrag(wr, unter, pid: str) -> dict | None:
    name = _text(_wert(wr, unter, "DisplayName"), 160)
    if not name:
        return None
    if _wert(wr, unter, "SystemComponent") in (1, "1") or _wert(wr, unter, "ParentKeyName"):
        return None                       # Windows-Bestandteile und Teil-Updates auslassen
    if str(_wert(wr, unter, "ReleaseType") or "") in ("Security Update", "Update", "Hotfix"):
        return None
    return {"id": pid, "name": name, "version": _text(_wert(wr, unter, "DisplayVersion"), 60),
            "herausgeber": _text(_wert(wr, unter, "Publisher"), 100),
            "datum": _text(_wert(wr, unter, "InstallDate"), 20),
            "deinstallieren": _text(_wert(wr, unter, "UninstallString"), 1000)}


def programme_lesen(wr) -> list[dict]:
    """Installierte Programme aus den Uninstall-Schluesseln (HKLM 64/32-Bit, HKCU). Nur lesen."""
    gefunden: list[dict] = []
    gesehen: set = set()
    for ast, wurzel, ansicht in _PROGRAMM_QUELLEN:
        flag = _ansicht(wr, ansicht)
        try:
            k = wr.OpenKey(_wurzel(wr, wurzel), _UNINSTALL, 0, wr.KEY_READ | flag)
        except OSError:
            continue
        try:
            i = 0
            while True:
                try:
                    unter_name = wr.EnumKey(k, i)
                except OSError:
                    break
                i += 1
                try:
                    unter = wr.OpenKey(k, unter_name, 0, wr.KEY_READ | flag)
                except OSError:
                    continue
                try:
                    p = _programm_eintrag(wr, unter, f"{ast}|{unter_name}")
                finally:
                    wr.CloseKey(unter)
                if p is None:
                    continue
                signatur = (p["name"].casefold(), p["version"], p["deinstallieren"])
                if signatur in gesehen:   # 32-Bit-Windows: beide Ansichten zeigen denselben Schluessel
                    continue
                gesehen.add(signatur)
                gefunden.append(p)
        finally:
            wr.CloseKey(k)
    return sorted(gefunden, key=lambda p: (p["name"].casefold(), p["id"]))


def autostart_ordner(quelle: str) -> Path | None:
    """Echter Autostart-Ordner (nur du / alle Benutzer)."""
    if quelle == "ordner_benutzer":
        basis = os.environ.get("APPDATA")
        return Path(basis) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" if basis else None
    if quelle == "ordner_alle":
        basis = os.environ.get("PROGRAMDATA") or r"C:\ProgramData"
        return Path(basis) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "StartUp"
    return None


def _ordner_eintraege(quelle: str, verzeichnis) -> list[dict]:
    if not verzeichnis:
        return []
    try:
        dateien = sorted(Path(verzeichnis).iterdir(), key=lambda p: p.name.lower())
    except OSError:
        return []
    aus = []
    for p in dateien:
        try:
            if not p.is_file() or p.name.lower() == "desktop.ini":
                continue
            e: dict[str, Any] = {"id": f"{quelle}|{p.name}", "quelle": quelle, "name": p.name,
                                 "befehl": str(p), "pfad": str(p)}
            groesse = p.stat().st_size
            if groesse <= MAX_ORDNER_INHALT:
                daten = p.read_bytes()
                e["sha"] = hashlib.sha256(daten).hexdigest()
                e["inhalt_b64"] = base64.b64encode(daten).decode("ascii")
            else:
                e["groesse"] = groesse
        except OSError:
            continue
        aus.append(e)
    return aus


def autostart_lesen(wr, ordner_fn: Callable[[str], Any] | None = None) -> list[dict]:
    """Autostart-Eintraege: Run/RunOnce (HKCU, HKLM 64/32-Bit) und die beiden Autostart-Ordner. Nur lesen."""
    aus: list[dict] = []
    gesehen_hklm: set = set()
    for quelle, (wurzel, pfad, ansicht) in AUTOSTART_REGISTRY.items():
        try:
            k = wr.OpenKey(_wurzel(wr, wurzel), pfad, 0, wr.KEY_READ | _ansicht(wr, ansicht))
        except OSError:
            continue
        try:
            i = 0
            while True:
                try:
                    name, wert, typ = wr.EnumValue(k, i)
                except OSError:
                    break
                i += 1
                if not name:
                    continue              # (Standard)-Wert
                befehl = _text(wert, 2000)
                art = quelle.replace("32", "")
                if wurzel == "HKLM":      # 32-Bit-Windows: beide Ansichten sind derselbe Schluessel
                    if quelle.endswith("32") and (art, name, befehl) in gesehen_hklm:
                        continue
                    gesehen_hklm.add((art, name, befehl))
                aus.append({"id": f"{quelle}|{name}", "quelle": quelle, "name": _text(name, 200), "befehl": befehl,
                            "typ": typ if isinstance(typ, int) and not isinstance(typ, bool) else 1})
        finally:
            wr.CloseKey(k)
    fn = ordner_fn or autostart_ordner
    for quelle in AUTOSTART_ORDNER:
        aus.extend(_ordner_eintraege(quelle, fn(quelle)))
    return aus


def _progid_name(prog: str) -> str:
    prog = _text(prog, 80)
    return next((anzeige for praefix, anzeige in _PROGID_NAMEN if prog.startswith(praefix)), prog)


def _umwandeln(art: str, wert) -> str | None:
    if wert is None:
        return None
    if art == "progid":
        return _progid_name(wert) or None
    if art == "dateiname":
        name = Path(_text(wert, 400)).name
        return name or "(keins)"
    zahl = None
    try:
        zahl = int(wert)
    except (TypeError, ValueError):
        return _text(wert, 80)
    tabelle = {"hell": {1: "hell", 0: "dunkel"}, "endungen": {1: "ausgeblendet", 0: "sichtbar"},
               "taskleiste": {0: "links", 1: "mittig"}, "an_aus": {1: "an", 0: "AUS"}}.get(art, {})
    return tabelle.get(zahl, str(zahl))


def _hosts_standard() -> Path:
    return Path(os.environ.get("SystemRoot") or r"C:\Windows") / "System32" / "drivers" / "etc" / "hosts"


def _energieplan_standard() -> str | None:
    from .optimierung import System

    e = System().energieplaene()
    aktiv = e.get("aktiv")
    return next((p.get("name") for p in e.get("plaene") or [] if p.get("guid") == aktiv), None)


def einstellungen_lesen(wr, energieplan_fn: Callable[[], Any] | None = None, hosts_pfad=None) -> dict:
    """Ein paar harmlose Einstellungen, nur lesen. Was nicht lesbar ist, fehlt einfach."""
    aus: dict[str, str] = {}
    for schluessel, wurzel, pfad, wertname, art in _EINSTELLUNGEN:
        try:
            with wr.OpenKey(_wurzel(wr, wurzel), pfad, 0, wr.KEY_READ) as k:
                wert = _umwandeln(art, _wert(wr, k, wertname))
        except OSError:
            continue
        if wert is not None:
            aus[schluessel] = wert
    try:
        with wr.OpenKey(wr.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Internet Settings", 0,
                        wr.KEY_READ) as k:
            an = _wert(wr, k, "ProxyEnable") in (1, "1")
            server = _text(_wert(wr, k, "ProxyServer"), 80)
        aus["proxy"] = f"an ({server})" if an and server else ("an" if an else "aus")
    except OSError:
        pass
    try:
        plan = (energieplan_fn or _energieplan_standard)()
        if plan:
            aus["energieplan"] = _text(plan, 80)
    except Exception:  # noqa: BLE001 - powercfg fehlt/klemmt -> ohne Energieplan
        pass
    try:
        daten = Path(hosts_pfad or _hosts_standard()).read_bytes()
        zeilen = [z.strip() for z in daten.decode("utf-8", "replace").splitlines()]
        aktiv = sum(1 for z in zeilen if z and not z.startswith("#"))
        aus["hosts_datei"] = f"{aktiv} Eintraege (Pruefsumme {hashlib.sha256(daten).hexdigest()[:10]})"
    except OSError:
        pass
    return aus


def system_lesen(wr=None, *, ordner_fn=None, energieplan_fn=None, hosts_pfad=None) -> dict:
    """Der echte PC-Zustand (nur lesen). `wr` = winreg-Modul (einspeisbar fuer Tests). Faellt ein Teil aus,
    steht er in 'fehler' ("programme: ...") und wird beim Vergleichen uebersprungen statt "alles weg" zu melden."""
    if wr is None:
        if sys.platform != "win32":
            return {"programme": [], "autostart": [], "einstellungen": {},
                    "fehler": ["Programme, Autostart und Einstellungen liest die Zeitmaschine nur unter Windows."]}
        import winreg as wr  # noqa: PLC0415
    teile: dict[str, Any] = {}
    fehler: list[str] = []
    for teil, fn in (("programme", lambda: programme_lesen(wr)),
                     ("autostart", lambda: autostart_lesen(wr, ordner_fn)),
                     ("einstellungen", lambda: einstellungen_lesen(wr, energieplan_fn, hosts_pfad))):
        try:
            teile[teil] = fn()
        except Exception as exc:  # noqa: BLE001
            teile[teil] = {} if teil == "einstellungen" else []
            fehler.append(f"{teil}: {_text(exc, 150)}")
    teile["fehler"] = fehler
    return teile


def _standard_leser() -> Callable[[], dict]:
    try:
        from .feedback import testlauf_ohne_netz

        testlauf = testlauf_ohne_netz()
    except Exception:  # noqa: BLE001
        testlauf = False
    if testlauf:   # automatische Tests lesen nie den echten PC ("teil:"-Fehler -> Vergleich ueberspringt ihn)
        return lambda: {"programme": [], "autostart": [], "einstellungen": {},
                        "fehler": ["programme: Testlauf, der echte PC wird nicht gelesen",
                                   "autostart: Testlauf, der echte PC wird nicht gelesen"]}
    return system_lesen


def _normalisieren(roh) -> dict:
    roh = roh if isinstance(roh, dict) else {}

    def liste(schluessel: str) -> list[dict]:
        aus = []
        for e in roh.get(schluessel) or []:
            if isinstance(e, dict) and e.get("id") and e.get("name"):
                e = dict(e)
                e["id"], e["name"] = str(e["id"]), str(e["name"])
                aus.append(e)
        return aus

    einst = roh.get("einstellungen")
    einst = {str(k): str(v) for k, v in einst.items() if v is not None} if isinstance(einst, dict) else {}
    fehler = [str(f)[:200] for f in (roh.get("fehler") or []) if f][:20]
    return {"programme": liste("programme"), "autostart": liste("autostart"), "einstellungen": einst,
            "fehler": fehler}


def zustand_lesen(leser: Callable[[], dict] | None = None) -> dict:
    """Aktueller PC-Zustand ueber den Leser (Standard: echtes System; im Testlauf leer)."""
    fn = leser if callable(leser) else _standard_leser()
    try:
        roh = fn()
    except Exception as exc:  # noqa: BLE001
        raise ZeitmaschineFehler(f"Konnte den PC-Zustand nicht lesen: {_text(exc, 150)}") from exc
    return _normalisieren(roh)


# ============================================================ Zeitpunkte
def zeitpunkt_anlegen(root, leser: Callable[[], dict] | None = None, *, jetzt: float | None = None,
                      art: str = "manuell", notiz: str = "") -> dict:
    """Liest den PC-Zustand und speichert ihn als Zeitpunkt. Gibt den Zeitpunkt (mit id) zurueck."""
    jetzt = time.time() if jetzt is None else float(jetzt)
    zustand = zustand_lesen(leser)
    with _SPERRE:
        zdir = _zeitpunkte_dir(root)
        basis = time.strftime("%Y%m%d-%H%M%S", time.localtime(jetzt))
        zid, i = basis, 1
        while (zdir / f"{zid}.json").exists() and i < 999:
            i += 1
            zid = f"{basis}-{i}"
        zp = {"id": zid, "zeit": jetzt, "art": "auto" if art == "auto" else "manuell", "notiz": _text(notiz, 200),
              **zustand}
        _json_schreiben(zdir / f"{zid}.json", zp)
        _zeitpunkte_begrenzen(root)
    return zp


def zeitpunkt_ids(root) -> list[str]:
    """Ids aller gespeicherten Zeitpunkte, aelteste zuerst (die id ist Datum-Uhrzeit)."""
    try:
        namen = [p.stem for p in _zeitpunkte_dir(root).glob("*.json")]
    except OSError:
        return []
    return sorted(n for n in namen if _ID_MUSTER.match(n))


def zeitpunkt_laden(root, zid: str) -> dict | None:
    zid = str(zid or "").strip()
    if not _ID_MUSTER.match(zid):
        return None                       # nie beliebige Pfade ("../..") oeffnen
    try:
        d = json.loads((_zeitpunkte_dir(root) / f"{zid}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict):
        return None
    try:
        zeit = float(d.get("zeit") or 0)
    except (TypeError, ValueError):
        zeit = 0.0
    return {**_normalisieren(d), "id": zid, "zeit": zeit, "art": str(d.get("art") or ""),
            "notiz": _text(d.get("notiz"), 200)}


def zeitpunkte(root) -> list[dict]:
    """Kurzinfo aller Zeitpunkte (aelteste zuerst)."""
    aus = []
    for zid in zeitpunkt_ids(root):
        zp = zeitpunkt_laden(root, zid)
        if zp:
            aus.append({"id": zid, "zeit": zp["zeit"], "art": zp["art"], "notiz": zp["notiz"],
                        "programme": len(zp["programme"]), "autostart": len(zp["autostart"]),
                        "einstellungen": len(zp["einstellungen"])})
    return aus


def _tag_von(angabe: str, jetzt: float) -> str | None:
    """'heute'/'gestern'/'vorgestern', '17.12.2026' oder '2026-12-17' -> 'YYYYMMDD'."""
    a = angabe.strip().lower()
    rueck = {"heute": 0, "gestern": 1, "vorgestern": 2}.get(a)
    if rueck is not None:
        return time.strftime("%Y%m%d", time.localtime(jetzt - rueck * TAG))
    m = re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", a)
    if m:
        return f"{int(m.group(3)):04d}{int(m.group(2)):02d}{int(m.group(1)):02d}"
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", a)
    if m:
        return f"{int(m.group(1)):04d}{int(m.group(2)):02d}{int(m.group(3)):02d}"
    return None


def zeitpunkt_finden(root, angabe: str = "", *, jetzt: float | None = None) -> dict | None:
    """'' / 'letzter' = neuester, 'erster' = aeltester, eine id, oder ein Tag ('gestern', '17.12.2026'): dann der
    erste Zeitpunkt dieses Tages bzw. - wenn es an dem Tag keinen gab - der letzte davor."""
    ids = zeitpunkt_ids(root)
    if not ids:
        return None
    a = str(angabe or "").strip()
    if a.lower() in ("", "letzter", "neuester", "zuletzt"):
        return zeitpunkt_laden(root, ids[-1])
    if a.lower() in ("erster", "aeltester"):
        return zeitpunkt_laden(root, ids[0])
    if a in ids:
        return zeitpunkt_laden(root, a)
    tag = _tag_von(a, time.time() if jetzt is None else float(jetzt))
    if tag:
        am_tag = [i for i in ids if i[:8] == tag]
        if am_tag:
            return zeitpunkt_laden(root, am_tag[0])
        davor = [i for i in ids if i[:8] < tag]
        return zeitpunkt_laden(root, davor[-1]) if davor else None
    return None


def _zeitpunkte_begrenzen(root, max_anzahl: int | None = None) -> int:
    max_anzahl = MAX_ZEITPUNKTE if max_anzahl is None else int(max_anzahl)
    ids = zeitpunkt_ids(root)
    weg = 0
    for zid in ids[:max(0, len(ids) - max_anzahl)]:
        if _loeschen(_zeitpunkte_dir(root) / f"{zid}.json"):
            weg += 1
    return weg


def aufraeumen(root, jetzt: float | None = None) -> dict:
    """Sicherungen und Journal-Eintraege aelter als 30 Tage weg, Gesamtgrenze einhalten, Zeitpunkte begrenzen.
    Die juengste Journal-Zeile bleibt immer (damit die Nummern weiterzaehlen)."""
    jetzt = time.time() if jetzt is None else float(jetzt)
    with _SPERRE:
        stand = _sicherungen_aufraeumen(root, jetzt)
        grenze = jetzt - MAX_ALTER_TAGE * TAG
        eintraege = journal(root)
        alt = [e for e in eintraege[:-1] if e["zeit"] < grenze]
        if alt:
            rest = [e for e in eintraege[:-1] if e["zeit"] >= grenze] + eintraege[-1:]
            pfad = _journal_pfad(root)
            tmp = pfad.with_name(pfad.name + ".tmp")
            tmp.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in rest), encoding="utf-8")
            os.replace(tmp, pfad)
        stand["journal_entfernt"] = len(alt)
        stand["zeitpunkte_entfernt"] = _zeitpunkte_begrenzen(root)
        return stand


def vielleicht_zeitpunkt(root, jetzt: float | None = None, leser: Callable[[], dict] | None = None) -> str | None:
    """Fuer den Hintergrund: legt hoechstens einmal pro Kalendertag automatisch einen Zeitpunkt an (und raeumt
    dabei auf). Gibt die neue id zurueck, sonst None. Im Testlauf und ausserhalb von Windows ohne eigenen Leser
    passiert nichts. Wirft nie."""
    try:
        if leser is None:
            from .feedback import testlauf_ohne_netz

            if testlauf_ohne_netz() or sys.platform != "win32":
                return None
        jetzt = time.time() if jetzt is None else float(jetzt)
        heute = time.strftime("%Y%m%d", time.localtime(jetzt))
        if any(zid.startswith(heute) for zid in zeitpunkt_ids(root)):
            return None
        zp = zeitpunkt_anlegen(root, leser, jetzt=jetzt, art="auto")
        try:
            aufraeumen(root, jetzt)
        except Exception:  # noqa: BLE001
            pass
        return zp["id"]
    except Exception:  # noqa: BLE001 - Hintergrund: nie stoeren
        return None


# ============================================================ Vergleichen
def _nach_id(eintraege) -> dict[str, dict]:
    return {e["id"]: e for e in eintraege or [] if isinstance(e, dict) and e.get("id")}


def _name_schluessel(p: dict) -> str:
    """Name ohne Versionsnummern - 'Python 3.13.1 (64-bit)' und 'Python 3.14.0 (64-bit)' gelten als gleich."""
    return " ".join(re.sub(r"[\d.]+", " ", str(p.get("name") or "")).casefold().split())


def _teil_fehlt(zustand: dict, teil: str) -> bool:
    return any(str(f).startswith(teil + ":") for f in (zustand or {}).get("fehler") or [])


def _sortiert(eintraege: list[dict]) -> list[dict]:
    return sorted(eintraege, key=lambda e: (str(e.get("name") or "").casefold(), str(e.get("id"))))


def _autostart_gleich(a: dict | None, b: dict | None) -> bool:
    if a is None or b is None:
        return a is b
    return str(a.get("befehl") or "") == str(b.get("befehl") or "") and a.get("sha") == b.get("sha")


def vergleichen(alt: dict, neu: dict) -> dict:
    """Was ist zwischen zwei Zustaenden (Zeitpunkt oder 'jetzt') neu, weg oder anders?"""
    alt = alt if isinstance(alt, dict) else {}
    neu = neu if isinstance(neu, dict) else {}
    hinweise: list[str] = []
    ergebnis: dict[str, Any] = {"programme_neu": [], "programme_entfernt": [], "programme_aktualisiert": [],
                                "autostart_neu": [], "autostart_entfernt": [], "autostart_geaendert": [],
                                "einstellungen": [], "hinweise": hinweise}

    if _teil_fehlt(alt, "programme") or _teil_fehlt(neu, "programme"):
        hinweise.append("Die Programmliste war einmal nicht lesbar - Programme werden diesmal nicht verglichen.")
    else:
        ap, np_ = _nach_id(alt.get("programme")), _nach_id(neu.get("programme"))
        neu_liste = [np_[i] for i in np_.keys() - ap.keys()]
        weg_liste = [ap[i] for i in ap.keys() - np_.keys()]
        aktualisiert = [(ap[i], np_[i]) for i in ap.keys() & np_.keys()
                        if str(ap[i].get("version") or "") != str(np_[i].get("version") or "")]
        # Updates bekommen oft eine neue Kennung (MSI): gleicher Name weg + neu = aktualisiert
        weg_nach_name: dict[str, list[dict]] = {}
        for p in _sortiert(weg_liste):
            weg_nach_name.setdefault(_name_schluessel(p), []).append(p)
        rest_neu = []
        for p in _sortiert(neu_liste):
            kandidaten = weg_nach_name.get(_name_schluessel(p))
            if kandidaten:
                aktualisiert.append((kandidaten.pop(0), p))
            else:
                rest_neu.append(p)
        ergebnis["programme_neu"] = rest_neu
        ergebnis["programme_entfernt"] = _sortiert([p for liste in weg_nach_name.values() for p in liste])
        ergebnis["programme_aktualisiert"] = sorted(aktualisiert, key=lambda ab: str(ab[1].get("name")).casefold())

    if _teil_fehlt(alt, "autostart") or _teil_fehlt(neu, "autostart"):
        hinweise.append("Der Autostart war einmal nicht lesbar - er wird diesmal nicht verglichen.")
    else:
        aa, na = _nach_id(alt.get("autostart")), _nach_id(neu.get("autostart"))
        ergebnis["autostart_neu"] = _sortiert([na[i] for i in na.keys() - aa.keys()])
        ergebnis["autostart_entfernt"] = _sortiert([aa[i] for i in aa.keys() - na.keys()])
        ergebnis["autostart_geaendert"] = sorted(
            [(aa[i], na[i]) for i in aa.keys() & na.keys() if not _autostart_gleich(aa[i], na[i])],
            key=lambda ab: str(ab[1].get("name")).casefold())

    ae, ne = alt.get("einstellungen") or {}, neu.get("einstellungen") or {}
    if isinstance(ae, dict) and isinstance(ne, dict):
        for k in sorted(ae.keys() & ne.keys()):
            if ae[k] is not None and ne[k] is not None and str(ae[k]) != str(ne[k]):
                ergebnis["einstellungen"].append({"schluessel": k, "name": EINSTELLUNG_NAMEN.get(k, k),
                                                  "vorher": str(ae[k]), "nachher": str(ne[k])})
    ergebnis["leer"] = not any(ergebnis[k] for k in ergebnis if k != "hinweise")
    return ergebnis


def _programm_zeile(p: dict) -> str:
    teile = [_text(p.get("name"), 80)]
    if p.get("version"):
        teile.append(_text(p.get("version"), 30))
    zeile = " ".join(teile)
    if p.get("herausgeber"):
        zeile += f" ({_text(p.get('herausgeber'), 50)})"
    return zeile


def _autostart_zeile(a: dict) -> str:
    return (f"{_text(a.get('name'), 80)} [{QUELLE_TEXT.get(str(a.get('quelle')), str(a.get('quelle')))}]: "
            f"{_text(a.get('befehl'), 140)}")


def _datei_zeile(e: dict) -> str:
    art = {"geaendert": "geaendert", "geloescht": "geloescht", "neu": "neu angelegt"}.get(str(e.get("art")),
                                                                                       str(e.get("art")))
    zusatz = "Sicherung da" if e.get("sicherung") else (e.get("hinweis") or ("keine Sicherung noetig"
                                                                              if e.get("art") == "neu" else "ohne Sicherung"))
    rueck = f", Rueckgaengig von #{e['rueckgaengig_von']}" if e.get("rueckgaengig_von") else ""
    return f"#{e['nr']} {_zeit_text(e['zeit'])} {art}: {_text(e.get('pfad'), 260)} ({zusatz}{rueck})"


def _abschnitt(zeilen: list[str], titel: str, eintraege: list, fmt: Callable[[Any], str]) -> None:
    if not eintraege:
        return
    zeilen.append(f"{titel} ({len(eintraege)}):")
    zeilen.extend(f"- {fmt(e)}" for e in eintraege[:_MAX_LISTE])
    if len(eintraege) > _MAX_LISTE:
        zeilen.append(f"- ... und {len(eintraege) - _MAX_LISTE} weitere")


def vergleich_text(diff: dict, *, von: str = "", bis: str = "jetzt", dateien: list[dict] | None = None) -> str:
    """Verstaendlicher Text fuer Laien aus vergleichen() (+ Dateiaenderungen aus dem Journal)."""
    zeilen = [f"Vergleich: {von or 'frueher'} -> {bis}"]
    _abschnitt(zeilen, "Neu installiert", diff.get("programme_neu") or [], _programm_zeile)
    _abschnitt(zeilen, "Deinstalliert (nicht mehr da)", diff.get("programme_entfernt") or [], _programm_zeile)
    _abschnitt(zeilen, "Aktualisiert", diff.get("programme_aktualisiert") or [],
               lambda ab: f"{_text(ab[1].get('name'), 80)}: {_text(ab[0].get('version'), 30) or '?'} -> "
                          f"{_text(ab[1].get('version'), 30) or '?'}")
    _abschnitt(zeilen, "Startet jetzt neu automatisch mit Windows", diff.get("autostart_neu") or [], _autostart_zeile)
    _abschnitt(zeilen, "Startet nicht mehr automatisch", diff.get("autostart_entfernt") or [], _autostart_zeile)
    _abschnitt(zeilen, "Autostart-Eintrag geaendert", diff.get("autostart_geaendert") or [],
               lambda ab: f"{_text(ab[1].get('name'), 80)}: vorher {_text(ab[0].get('befehl'), 100)} -> jetzt "
                          f"{_text(ab[1].get('befehl'), 100)}")
    _abschnitt(zeilen, "Einstellungen geaendert", diff.get("einstellungen") or [],
               lambda e: f"{e['name']}: {e['vorher']} -> {e['nachher']}")
    dateien = list(dateien or [])
    _abschnitt(zeilen, "Dateien, die Nova geaendert hat (neueste zuerst)", list(reversed(dateien)), _datei_zeile)
    for h in diff.get("hinweise") or []:
        zeilen.append(f"Hinweis: {h}")
    if diff.get("leer") and not dateien:
        zeilen.append("Seitdem hat sich nichts Erkennbares geaendert (Programme, Autostart, Einstellungen, "
                      "Dateien durch Nova).")
        return "\n".join(zeilen)
    zeilen.append("Rueckgaengig machen: art='datei' mit nr; art='autostart' mit name (stellt den Stand des "
                  "Zeitpunkts her); art='programm' mit name eines NEU installierten Programms (startet nur das "
                  "Deinstallationsprogramm des Herstellers, mit Rueckfrage). Entfernte Programme kann die "
                  "Zeitmaschine nicht neu installieren.")
    return "\n".join(zeilen)


def bericht(root, von: str = "", bis: str = "", leser: Callable[[], dict] | None = None) -> str:
    """Vergleich 'von' (Zeitpunkt, Standard: neuester) -> 'bis' (Zeitpunkt, Standard: jetzt) als Text."""
    alt = zeitpunkt_finden(root, von)
    if alt is None:
        if not zeitpunkt_ids(root):
            return ("Noch kein Zeitpunkt gespeichert. Leg mit aktion='zeitpunkt' den ersten an (sonst passiert "
                    "das automatisch einmal am Tag) - ab dann kann ich vergleichen.")
        return f"Einen Zeitpunkt '{_text(von, 40)}' gibt es nicht. 'liste' zeigt alle."
    if str(bis or "").strip():
        neu = zeitpunkt_finden(root, bis)
        if neu is None:
            return f"Einen Zeitpunkt '{_text(bis, 40)}' gibt es nicht. 'liste' zeigt alle."
        bis_text, bis_zeit = f"Zeitpunkt {neu['id']} ({_zeit_text(neu['zeit'])})", neu["zeit"]
    else:
        neu, bis_text, bis_zeit = zustand_lesen(leser), "jetzt", None
    diff = vergleichen(alt, neu)
    dateien = datei_aenderungen(root, seit=alt["zeit"], bis=bis_zeit)
    return vergleich_text(diff, von=f"Zeitpunkt {alt['id']} ({_zeit_text(alt['zeit'])})", bis=bis_text,
                          dateien=dateien)


def zeitpunkt_text(zp: dict) -> str:
    text = (f"Zeitpunkt {zp['id']} gemerkt ({_zeit_text(zp['zeit'])}): {len(zp.get('programme') or [])} Programme, "
            f"{len(zp.get('autostart') or [])} Autostart-Eintraege, {len(zp.get('einstellungen') or {})} "
            "Einstellungen.")
    if zp.get("fehler"):
        text += " Nicht alles war lesbar: " + "; ".join(zp["fehler"][:3])
    return text


def speicher_stand(root) -> dict:
    anzahl, groesse = 0, 0
    try:
        for e in os.scandir(_sicherungen_dir(root)):
            if e.is_file(follow_symlinks=False) and not e.name.endswith(".teil"):
                anzahl += 1
                groesse += e.stat(follow_symlinks=False).st_size
    except OSError:
        pass
    return {"anzahl": anzahl, "bytes": groesse}


def liste_text(root, grenze: int = 20) -> str:
    alle = zeitpunkte(root)
    stand = speicher_stand(root)
    sicherungen = (f"Dateisicherungen: {stand['anzahl']} ({_mb(stand['bytes'])}; Grenze "
                   f"{MAX_GESAMT_BYTES // 1024 ** 3} GB, aelter als {MAX_ALTER_TAGE} Tage wird aufgeraeumt).")
    if not alle:
        return "Noch kein Zeitpunkt gespeichert (passiert automatisch einmal am Tag). " + sicherungen
    zeilen = [f"Gespeicherte Zeitpunkte ({len(alle)}, neueste zuerst):"]
    for z in list(reversed(alle))[:grenze]:
        art = "automatisch" if z["art"] == "auto" else "von Hand"
        notiz = f" - {z['notiz']}" if z["notiz"] else ""
        zeilen.append(f"- {z['id']} ({_zeit_text(z['zeit'])}, {art}): {z['programme']} Programme, "
                      f"{z['autostart']} Autostart-Eintraege{notiz}")
    if len(alle) > grenze:
        zeilen.append(f"- ... und {len(alle) - grenze} aeltere")
    zeilen.append(sicherungen)
    return "\n".join(zeilen)


def dateien_text(root, seit: str = "", pfad: str = "", grenze: int = 40) -> str:
    seit_zeit = None
    if str(seit or "").strip():
        zp = zeitpunkt_finden(root, seit)
        if zp is None:
            return f"Einen Zeitpunkt '{_text(seit, 40)}' gibt es nicht. 'liste' zeigt alle."
        seit_zeit = zp["zeit"]
    liste = datei_aenderungen(root, seit=seit_zeit, pfad=pfad)
    if not liste:
        return "Keine Dateiaenderungen durch Nova " + ("in diesem Zeitraum." if seit_zeit else "gespeichert.")
    neueste = list(reversed(liste))
    zeilen = [f"Dateiaenderungen durch Nova ({len(liste)}, neueste zuerst):"]
    zeilen.extend(f"- {_datei_zeile(e)}" for e in neueste[:grenze])
    if len(liste) > grenze:
        zeilen.append(f"- ... und {len(liste) - grenze} aeltere")
    zeilen.append("Rueckgaengig: aktion='rueckgaengig', art='datei', nr=<Nummer> (holt den Stand VOR dieser "
                  "Aenderung zurueck; der jetzige Stand wird vorher gesichert).")
    return "\n".join(zeilen)


# ============================================================ Autostart rueckgaengig
class SystemSchreiber:
    """Das echte Windows: Autostart-Eintraege in der Registry bzw. im Autostart-Ordner setzen/entfernen.
    `wr` (winreg) und `ordner_fn` sind fuer Tests einspeisbar."""

    def __init__(self, wr=None, ordner_fn: Callable[[str], Any] | None = None):
        self._wr_modul = wr
        self._ordner_fn = ordner_fn or autostart_ordner

    def _wr(self):
        if self._wr_modul is None:
            if sys.platform != "win32":
                raise OSError("Autostart aendern geht nur unter Windows.")
            import winreg  # noqa: PLC0415

            self._wr_modul = winreg
        return self._wr_modul

    def reg_setzen(self, quelle: str, name: str, befehl: str, typ: int = 1) -> None:
        wurzel, pfad, ansicht = AUTOSTART_REGISTRY[quelle]
        wr = self._wr()
        typ = typ if typ in (wr.REG_SZ, wr.REG_EXPAND_SZ) else wr.REG_SZ
        with wr.CreateKeyEx(_wurzel(wr, wurzel), pfad, 0, wr.KEY_SET_VALUE | _ansicht(wr, ansicht)) as k:
            wr.SetValueEx(k, name, 0, typ, str(befehl))

    def reg_entfernen(self, quelle: str, name: str) -> None:
        wurzel, pfad, ansicht = AUTOSTART_REGISTRY[quelle]
        wr = self._wr()
        with wr.OpenKey(_wurzel(wr, wurzel), pfad, 0, wr.KEY_SET_VALUE | _ansicht(wr, ansicht)) as k:
            wr.DeleteValue(k, name)

    def _datei(self, quelle: str, name: str) -> Path:
        verzeichnis = self._ordner_fn(quelle)
        if not verzeichnis or not _einfacher_name(name):
            raise OSError("Ungueltiger Autostart-Eintrag.")
        return Path(verzeichnis) / name

    def ordner_anlegen(self, quelle: str, name: str, daten: bytes) -> None:
        ziel = self._datei(quelle, name)
        ziel.parent.mkdir(parents=True, exist_ok=True)
        tmp = ziel.with_name(f"{ziel.name}.zm-{secrets.token_hex(3)}.teil")
        tmp.write_bytes(daten)
        os.replace(tmp, ziel)

    def ordner_entfernen(self, quelle: str, name: str) -> None:
        self._datei(quelle, name).unlink()


def _einfacher_name(name: str) -> bool:
    name = str(name or "")
    return bool(name) and name not in (".", "..") and Path(name).name == name and not any(
        z in name for z in ':\\/') and not _STEUERZEICHEN.search(name)


def _autostart_passend(eintraege: list[dict], name: str) -> list[dict]:
    ziel = str(name or "").strip().casefold()
    if not ziel:
        return []
    exakt = [e for e in eintraege if e["id"].casefold() == ziel or e["name"].casefold() == ziel
             or Path(e["name"]).stem.casefold() == ziel]
    return exakt or [e for e in eintraege if ziel in e["name"].casefold()]


def _plan(eid: str, aktuell: dict | None, ziel: dict | None, **extra) -> dict:
    eintrag = ziel or aktuell or {}
    name = _text(eintrag.get("name"), 80)
    wo = QUELLE_TEXT.get(str(eintrag.get("quelle")), str(eintrag.get("quelle")))
    if _autostart_gleich(aktuell, ziel):
        return {"ok": True, "unveraendert": True, "id": eid, "aktuell": aktuell, "ziel": ziel,
                "text": f"Der Autostart-Eintrag '{name}' ist schon auf diesem Stand - nichts zu tun.", **extra}
    if ziel is None:
        aktion, text = "entfernen", f"'{name}' ({wo}) aus dem Autostart entfernen"
    elif aktuell is None:
        aktion, text = "anlegen", f"'{name}' ({wo}) wieder in den Autostart eintragen"
    else:
        aktion, text = "aendern", f"Autostart-Eintrag '{name}' ({wo}) auf den alten Befehl zuruecksetzen"
    return {"ok": True, "id": eid, "aktion": aktion, "aktuell": aktuell, "ziel": ziel, "text": text, **extra}


def autostart_plan(root, *, name: str = "", zeitpunkt: str = "", nr: int | None = None,
                   leser: Callable[[], dict] | None = None) -> dict:
    """Was ist zu tun, damit ein Autostart-Eintrag wieder so ist wie frueher?
    - mit nr: einen Autostart-Schritt der Zeitmaschine (Journal) umkehren;
    - sonst: Eintrag `name` auf den Stand von `zeitpunkt` (Standard: neuester) bringen.
    Aendert nichts - anwenden mit autostart_anwenden()."""
    jetzt_z = zustand_lesen(leser)
    if _teil_fehlt(jetzt_z, "autostart"):
        return _fehler("Der Autostart ist gerade nicht lesbar - ich aendere lieber nichts.")
    aktuell = _nach_id(jetzt_z["autostart"])
    if nr:
        e = _journal_nr(root, nr)
        if e is None or e.get("typ") != "autostart" or not e.get("id"):
            return _fehler(f"Keinen Autostart-Schritt Nr. {nr} in der Zeitmaschine gefunden.")
        ziel = e.get("vorher") if isinstance(e.get("vorher"), dict) else None
        return _plan(str(e["id"]), aktuell.get(str(e["id"])), ziel, rueckgaengig_von=e["nr"])
    if not str(name or "").strip():
        return _fehler("Welcher Autostart-Eintrag? Gib 'name' an ('vergleichen' zeigt die Aenderungen).")
    zp = zeitpunkt_finden(root, zeitpunkt)
    if zp is None:
        return _fehler("Dazu gibt es keinen gespeicherten Zeitpunkt. 'liste' zeigt alle; mit aktion='zeitpunkt' "
                       "legst du einen an.")
    if _teil_fehlt(zp, "autostart"):
        return _fehler("In diesem Zeitpunkt war der Autostart nicht lesbar - nimm einen anderen.")
    damals = _nach_id(zp["autostart"])
    alle = {**damals, **aktuell}
    treffer = _autostart_passend(list(alle.values()), name)
    if not treffer:
        return _fehler(f"Keinen Autostart-Eintrag '{_text(name, 60)}' gefunden (weder jetzt noch zum Zeitpunkt "
                       f"{zp['id']}).")
    geaendert = [e for e in treffer if not _autostart_gleich(damals.get(e["id"]), aktuell.get(e["id"]))]
    if not geaendert:
        return {"ok": True, "unveraendert": True,
                "text": f"'{_text(treffer[0]['name'], 60)}' ist seit dem Zeitpunkt {zp['id']} unveraendert."}
    if len(geaendert) > 1:
        return _fehler("Mehrere Eintraege passen - bitte genauer: " + "; ".join(
            f"{_text(e['name'], 60)} [{QUELLE_TEXT.get(e.get('quelle'), e.get('quelle'))}]" for e in geaendert[:8]))
    eid = geaendert[0]["id"]
    return _plan(eid, aktuell.get(eid), damals.get(eid), zeitpunkt=zp["id"])


def autostart_anwenden(root, plan: dict, schreiber=None, *, jetzt: float | None = None) -> dict:
    """Setzt einen Plan aus autostart_plan() um und schreibt den Schritt ins Journal (mit vorher/nachher - so
    laesst er sich mit nr wieder umkehren)."""
    if not plan.get("ok") or plan.get("unveraendert"):
        return plan if not plan.get("ok") else {"ok": True, "unveraendert": True, "text": plan.get("text", "")}
    jetzt = time.time() if jetzt is None else float(jetzt)
    aktuell, ziel = plan.get("aktuell"), plan.get("ziel")
    eintrag = ziel or aktuell or {}
    quelle, name = str(eintrag.get("quelle") or ""), str(eintrag.get("name") or "")
    if quelle not in AUTOSTART_REGISTRY and quelle not in AUTOSTART_ORDNER:
        return _fehler("Unbekannter Autostart-Ort - nichts geaendert.")
    if not name or _STEUERZEICHEN.search(name) or (quelle in AUTOSTART_ORDNER and not _einfacher_name(name)):
        return _fehler("Ungueltiger Name des Autostart-Eintrags - nichts geaendert.")
    schreiber = schreiber or SystemSchreiber()
    try:
        if ziel is None:
            if quelle in AUTOSTART_REGISTRY:
                schreiber.reg_entfernen(quelle, name)
            else:
                schreiber.ordner_entfernen(quelle, name)
            art = "entfernt"
        else:
            if quelle in AUTOSTART_REGISTRY:
                typ = ziel.get("typ")
                typ = typ if typ in (1, 2) and not isinstance(typ, bool) else 1   # REG_SZ / REG_EXPAND_SZ
                schreiber.reg_setzen(quelle, name, str(ziel.get("befehl") or ""), typ)
            else:
                b64 = ziel.get("inhalt_b64")
                if not b64:
                    return _fehler(f"Den Inhalt von '{_text(name, 60)}' hat die Zeitmaschine nicht gespeichert "
                                   "(zu gross) - nicht wiederherstellbar.")
                try:
                    daten = base64.b64decode(str(b64), validate=True)
                except ValueError:
                    return _fehler("Der gespeicherte Inhalt ist beschaedigt - nichts geaendert.")
                if ziel.get("sha") and hashlib.sha256(daten).hexdigest() != ziel.get("sha"):
                    return _fehler("Der gespeicherte Inhalt passt nicht zur Pruefsumme - nichts geaendert.")
                schreiber.ordner_anlegen(quelle, name, daten)
            art = "angelegt" if aktuell is None else "geaendert"
    except PermissionError:
        return _fehler("Dafuer braucht es Administratorrechte (der Eintrag gilt fuer alle Benutzer). Starte Nova "
                       "als Administrator oder aendere es im Task-Manager unter 'Autostart'.")
    except FileNotFoundError:
        return _fehler(f"'{_text(name, 60)}' ist schon nicht mehr da - nichts zu tun.")
    except OSError as exc:
        return _fehler(f"Autostart aendern ging nicht: {_text(exc, 150)}")
    e = _journal_eintrag(root, {"typ": "autostart", "art": art, "id": str(plan.get("id") or eintrag.get("id")),
                                "quelle": quelle, "name": name, "vorher": aktuell, "nachher": ziel,
                                "rueckgaengig_von": plan.get("rueckgaengig_von")}, jetzt)
    wort = {"entfernt": "aus dem Autostart entfernt", "angelegt": "wieder in den Autostart eingetragen",
            "geaendert": "auf den alten Autostart-Befehl zurueckgesetzt"}[art]
    return {"ok": True, "art": art, "nr": e["nr"],
            "text": (f"'{_text(name, 60)}' {wort}. Rueckgaengig machen geht mit art='autostart', nr={e['nr']}.")}


# ============================================================ Programme rueckgaengig (nur Deinstallationsprogramm)
def ist_still(befehl: str) -> bool:
    """Enthaelt der Befehl Schalter fuer eine stille Deinstallation (/quiet, /qn, /S, /silent ...)?"""
    return bool(_STILL.search(str(befehl or "")))


def befehl_teilen(befehl: str) -> tuple[str, str]:
    """'"C:\\x\\uninst.exe" /x' -> ('C:\\x\\uninst.exe', '/x'); auch ohne Anfuehrungszeichen mit Leerzeichen."""
    s = str(befehl or "").strip()
    if s.startswith('"'):
        ende = s.find('"', 1)
        if ende > 0:
            return s[1:ende], s[ende + 1:].strip()
        return s.strip('"'), ""
    teile = s.split(" ")
    for i in range(len(teile), 0, -1):
        kandidat = " ".join(teile[:i])
        if kandidat.lower().endswith(".exe"):
            return kandidat, " ".join(teile[i:]).strip()
    return teile[0], " ".join(teile[1:]).strip()


def programm_starter(befehl: str) -> None:
    """Startet das Deinstallationsprogramm SICHTBAR (Nova wartet nicht und klickt nichts). Verlangt es
    Adminrechte, fragt Windows selbst (UAC)."""
    try:
        from .feedback import testlauf_ohne_netz

        if testlauf_ohne_netz():
            raise OSError("Im Testlauf wird nichts gestartet.")
    except ImportError:
        pass
    if sys.platform != "win32":
        raise OSError("Deinstallieren geht nur unter Windows.")
    befehl = os.path.expandvars(str(befehl).strip())
    try:
        subprocess.Popen(befehl, close_fds=True)  # noqa: S603 - Befehl stammt aus der Registry (UninstallString)
    except OSError as exc:
        if getattr(exc, "winerror", None) != 740:      # 740 = braucht Adminrechte
            raise
        import ctypes  # noqa: PLC0415

        exe, argumente = befehl_teilen(befehl)
        code = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, argumente or None, None, 1)
        if code <= 32:
            raise OSError(f"Windows hat den Start abgelehnt (Code {code}).") from exc


def programm_plan(root, name: str, *, zeitpunkt: str = "", leser: Callable[[], dict] | None = None) -> dict:
    """Ein seit `zeitpunkt` NEU installiertes Programm finden und seinen Deinstallations-Befehl ermitteln.
    Der Befehl kommt aus dem JETZIGEN Registry-Stand (nie aus einer gespeicherten Datei)."""
    ziel = str(name or "").strip().casefold()
    if not ziel:
        return _fehler("Welches Programm? Gib 'name' an ('vergleichen' zeigt, was neu ist).")
    zp = zeitpunkt_finden(root, zeitpunkt)
    if zp is None:
        return _fehler("Dazu gibt es keinen gespeicherten Zeitpunkt - ohne ihn weiss ich nicht, was neu ist. "
                       "'liste' zeigt alle; mit aktion='zeitpunkt' legst du einen an.")
    jetzt_z = zustand_lesen(leser)
    if _teil_fehlt(jetzt_z, "programme") or _teil_fehlt(zp, "programme"):
        return _fehler("Die Programmliste ist gerade nicht lesbar - ich starte lieber nichts.")
    diff = vergleichen(zp, jetzt_z)

    def passt(p: dict) -> bool:
        n = str(p.get("name") or "").casefold()
        return n == ziel or ziel in n

    treffer = [p for p in diff["programme_neu"] if passt(p)]
    exakt = [p for p in treffer if str(p.get("name") or "").casefold() == ziel]
    treffer = exakt or treffer
    if len(treffer) > 1:
        return _fehler("Mehrere neue Programme passen - bitte genauer: "
                       + "; ".join(_programm_zeile(p) for p in treffer[:8]))
    if not treffer:
        if any(passt(neu) for _alt, neu in diff["programme_aktualisiert"]):
            return _fehler(f"'{_text(name, 60)}' wurde seit {zp['id']} nur aktualisiert, nicht neu installiert - "
                           "ein Zurueck auf die alte Version kann die Zeitmaschine nicht.")
        if any(passt(p) for p in diff["programme_entfernt"]):
            return _fehler(f"'{_text(name, 60)}' wurde seit {zp['id']} deinstalliert. Neu installieren kann die "
                           "Zeitmaschine nicht - dafuer das Installationsprogramm vom Hersteller nehmen.")
        if any(passt(p) for p in jetzt_z["programme"]):
            return _fehler(f"'{_text(name, 60)}' war zum Zeitpunkt {zp['id']} schon installiert - das waere kein "
                           "Rueckgaengig. Deinstallieren geht ueber Windows: Einstellungen > Apps.")
        return _fehler(f"Kein seit {zp['id']} neu installiertes Programm passt zu '{_text(name, 60)}'.")
    p = treffer[0]
    befehl = str(p.get("deinstallieren") or "").strip()
    if not befehl:
        return _fehler(f"'{_text(p['name'], 60)}' hat keinen Deinstallations-Befehl hinterlegt. Bitte ueber "
                       "Windows: Einstellungen > Apps.")
    if ist_still(befehl):
        return _fehler(f"Der hinterlegte Befehl von '{_text(p['name'], 60)}' wuerde still deinstallieren - das "
                       "macht Nova nie. Bitte ueber Windows: Einstellungen > Apps.")
    return {"ok": True, "programm": p, "befehl": befehl, "zeitpunkt": zp["id"],
            "text": f"'{_programm_zeile(p)}' ist seit {zp['id']} neu. Deinstallations-Befehl: {_text(befehl, 300)}"}


def deinstallation_starten(root, plan: dict, starter: Callable[[str], Any] | None = None, *,
                           jetzt: float | None = None) -> dict:
    """Startet NUR das Deinstallationsprogramm (sichtbar) - die Entscheidung trifft der Mensch in dessen Fenster."""
    if not plan.get("ok"):
        return plan
    befehl = str(plan.get("befehl") or "").strip()
    p = plan.get("programm") or {}
    if not befehl or ist_still(befehl):
        return _fehler("Kein gueltiger (sichtbarer) Deinstallations-Befehl - nichts gestartet.")
    try:
        (starter or programm_starter)(befehl)
    except OSError as exc:
        return _fehler(f"Konnte das Deinstallationsprogramm nicht starten: {_text(exc, 150)}")
    e = _journal_eintrag(root, {"typ": "programm", "art": "deinstallation_gestartet", "id": p.get("id"),
                                "name": _text(p.get("name"), 160), "version": p.get("version"),
                                "befehl": befehl}, time.time() if jetzt is None else float(jetzt))
    return {"ok": True, "nr": e["nr"],
            "text": (f"Das Deinstallationsprogramm von '{_text(p.get('name'), 80)}' ist gestartet - sein Fenster ist "
                     "jetzt offen. Dein Mensch entscheidet dort selbst; klick dich NICHT selbst hindurch.")}
