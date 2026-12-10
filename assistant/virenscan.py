"""Virenscanner - das Rundum-Paket fuer /scan: live pruefen, Funde mit Empfehlung, Quarantaene, Prozess-Jagd.

Baut auf dem lesenden Sicherheits-Check (assistant/sicherheit.py) auf und ergaenzt, was dort bewusst fehlt:

1. Live-Dateiscan mit Fortschritt (welche Datei gerade, Prozent, Tempo, Restzeit). Jede Datei wird geprueft auf
   - Fingerabdruck (SHA-256) gegen eine Liste bekannter Schadsoftware (MalwareBazaar, kostenlos, abrufbar),
   - Tarnung: Programm mit falscher Endung ("rechnung.pdf" ist in Wahrheit eine .exe), doppelte Endung,
     Windows-Name am falschen Ort, Cheat/Crack-Namen (Faustregeln aus sicherheit.py),
   - Inhalt von Skripten/Webseiten: Infostealer-Muster (Discord-Token, Browser-Passwoerter, Wallets + Versand an
     Webhook/Telegram), Nachlade-Tricks, Phishing-Seiten.
   Danach prueft Windows Defender (Microsofts staendig aktuelle Signaturen) jede auffaellige Datei gegen.
2. System-Bereiche aus dem Sicherheits-Check (Virenschutz, Autostarts, Aufgaben, Programme, hosts, Erweiterungen).
3. Je Fund eine Empfehlung: von Defender/Datenbank BESTAETIGT -> sofort loeschen; nur Faustregel -> Quarantaene
   (umkehrbar); schwach -> nur pruefen. Ausgefuehrt wird NUR auf Klick deines Menschen.
4. Entfernen ist gruendlich: alle Prozesse der Datei - auch Kopien (gleicher Fingerabdruck), Wirtsprozesse
   (rundll32/powershell mit der Datei in der Befehlszeile), der ganze Prozessbaum und ABGESPALTENE Prozesse, deren
   Elternprozess schon weg ist (aus demselben Ordner) - werden erst EINGEFROREN und dann beendet, damit sich
   Waechter-Paare nicht gegenseitig neu starten; weitere Runden fangen Neustarts. Danach verschwinden die
   Autostart-Reste (Run-Schluessel, Autostart-Ordner, geplante Aufgaben; Dienste: gestoppt + deaktiviert).
   Systemprozesse und Nova selbst werden nie angefasst, Dateien im Windows-Ordner nie.
5. Quarantaene = Datei verschluesselt (XOR) unter data/virenscan/quarantaene/ - laeuft nicht mehr, wird nicht
   erneut gemeldet und laesst sich wiederherstellen.

Alles, was den PC beruehrt (PowerShell, Defender, Prozesse, Netz), ist einsteckbar - die Regeln sind voll testbar.
"""
from __future__ import annotations

import hashlib
import json
import ntpath
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Iterator

from . import sicherheit as S
from .logging_setup import get_logger

logger = get_logger()

SCAN_ENDUNGEN = frozenset(S.ENDUNGEN) | frozenset({
    ".html", ".htm", ".shtml", ".svg", ".url", ".docm", ".xlsm", ".pptm", ".iso", ".img", ".vhd", ".vhdx",
    ".py", ".pyw", ".cpl", ".appx", ".msix", ".xll", ".one", ".chm", ".reg"})
TEXT_ENDUNGEN = frozenset({".ps1", ".bat", ".cmd", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".hta", ".py", ".pyw",
                           ".html", ".htm", ".shtml", ".svg", ".url", ".lnk", ".reg"})
PROGRAMM_ENDUNGEN = frozenset({".exe", ".dll", ".scr", ".com", ".pif", ".msi", ".cpl", ".sys", ".ocx", ".xll"})
# Nur bei DIESEN Endungen ist ein Programm-Kopf ("MZ") eine Tarnung - .tmp/.bin/.node/.pyd sind oft echt.
DOKUMENT_ENDUNGEN = frozenset({".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".rtf", ".txt", ".jpg",
                               ".jpeg", ".png", ".gif", ".bmp", ".webp", ".mp3", ".mp4", ".avi", ".mkv", ".mov",
                               ".wav", ".zip", ".rar", ".7z", ".html", ".htm", ".csv", ".odt", ".ods"})
MAX_HASH_BYTES = 64 * 1024 * 1024
MAX_TEXT_BYTES = 2 * 1024 * 1024
MAX_DATEIEN = 400_000
MAX_GEGENPROBE = 40
UEBERSPRINGEN = frozenset({"node_modules", ".git", ".venv", "venv", "site-packages", "__pycache__", "winsxs",
                           "$recycle.bin", "system volume information", "windowsapps", "steamapps", "shadercache",
                           "dxcache", "cache", "code cache", "gpucache", "crashpad", "ebwebview", "service worker",
                           "indexeddb", "installer", "softwaredistribution", "assembly"})
# Diese Prozesse werden NIE angefasst (im Windows-Ordner). Wirtsprozesse wie rundll32 schon - sie sind nur Huelle.
KRITISCH = frozenset({"system", "idle", "registry", "secure system", "memory compression", "smss.exe", "csrss.exe",
                      "wininit.exe", "winlogon.exe", "services.exe", "lsass.exe", "lsaiso.exe", "svchost.exe",
                      "fontdrvhost.exe", "dwm.exe", "msmpeng.exe", "nissrv.exe", "securityhealthservice.exe",
                      "explorer.exe", "sihost.exe", "ctfmon.exe", "taskhostw.exe"})
HASHLISTE_URL = "https://bazaar.abuse.ch/export/txt/sha256/recent/"
HASHLISTE_MAX = 3_000_000
_XOR = 0x5A
STUFEN = S.STUFEN

EMPFEHLUNGEN = {
    "loeschen": "Sofort entfernen: Prozesse beenden, Autostart-Reste loeschen, Datei loeschen.",
    "quarantaene": "In Quarantaene verschieben (Prozesse beenden, Autostart-Reste loeschen) - laesst sich wiederherstellen.",
    "pruefen": "Nur pruefen - wahrscheinlich harmlos, aber einmal ansehen.",
    "defender": "Liegt im Windows-Ordner - das soll Windows Defender bereinigen (Windows-Sicherheit, Schutzverlauf).",
    "beheben": "Einstellung pruefen und beheben (siehe Gruende).",
    "erweiterung": "Im Browser unter Erweiterungen pruefen und gegebenenfalls entfernen.",
}


# ================================================================================================ Datenmodell
@dataclass
class Befund:
    id: str
    art: str            # datei | prozess | autostart | aufgabe | erweiterung | virenschutz | hosts | netzwerk
    stufe: str          # hoch | mittel | niedrig
    titel: str
    pfad: str = ""
    gruende: list = field(default_factory=list)
    quelle: str = "Nova-Faustregel"
    sha256: str = ""
    bestaetigt: bool = False    # von Defender / Malware-Datenbank bestaetigt (nicht nur Faustregel)
    empfehlung: str = "pruefen"
    empfehlung_text: str = ""
    status: str = "offen"       # offen | quarantaene | entfernt | ignoriert | fehler
    ergebnis: str = ""
    pruefung: str = ""          # Ergebnis von "Datei pruefen" (Defender-Einzelscan, Signatur, SHA256)
    prueft: bool = False        # "Datei pruefen" laeuft gerade

    def als_dict(self, text: Callable[[str], str] = lambda t: t) -> dict:
        d = asdict(self)
        d["titel"], d["empfehlung_text"], d["ergebnis"] = text(self.titel), text(self.empfehlung_text), text(self.ergebnis)
        d["pruefung"] = text(self.pruefung)
        d["gruende"] = [text(g) for g in self.gruende]
        return d


def befund_id(art: str, pfad: str, titel: str) -> str:
    return hashlib.sha1(f"{art}|{(pfad or '').lower()}|{titel}".encode("utf-8")).hexdigest()[:12]


def _hoeher(a: str | None, b: str | None) -> str | None:
    if a is None:
        return b
    if b is None:
        return a
    return a if STUFEN.index(a) <= STUFEN.index(b) else b


def _norm(pfad: str) -> str:
    return S._norm(pfad or "")


def _unter(pfad: str, ordner: str) -> bool:
    p, o = _norm(pfad), _norm(ordner)
    return bool(p and o) and (p == o or p.startswith(o + "\\"))


def im_windows_ordner(pfad: str, orte: S.Orte) -> bool:
    """Systemdatei? C:\\Windows\\Temp zaehlt NICHT dazu (beliebter Ablageort fuer Schadsoftware)."""
    return (orte.unter(pfad, orte.windows) and not orte.unter(pfad, orte.windows + "\\temp")
            and not orte.in_temp(pfad))


def empfehlung(b: Befund, orte: S.Orte | None = None) -> tuple[str, str]:
    """Was rat Nova bei diesem Fund? -> (Schluessel, Text). Ausgefuehrt wird nur auf Klick."""
    orte = orte or S.Orte.aus_umgebung()
    if b.art in ("virenschutz", "hosts", "netzwerk") and not (b.pfad and b.bestaetigt):
        k = "beheben"
    elif b.art == "erweiterung":
        k = "erweiterung"
    elif b.pfad and im_windows_ordner(b.pfad, orte):
        k = "defender"
    elif b.bestaetigt and b.pfad:
        k = "loeschen"
    elif b.stufe in ("hoch", "mittel") and b.pfad:
        k = "quarantaene"
    else:
        k = "pruefen"
    return k, EMPFEHLUNGEN[k]


# ================================================================================ Inhalts-Faustregeln (rein)
_STEALER_QUELLEN = [
    (re.compile(r"discord(canary|ptb|development)?[\\/]{1,2}local storage[\\/]{1,2}leveldb", re.I),
     "Discord-Anmeldung (Token)"),
    (re.compile(r"(google[\\/]{1,2}chrome|microsoft[\\/]{1,2}edge|bravesoftware|opera software|yandex|vivaldi)"
                r"[\\/]{1,2}.{0,60}(login data|web data|cookies|local state)", re.I), "gespeicherte Browser-Passwoerter/Cookies"),
    (re.compile(r"\b(encrypted_key|cryptunprotectdata|win32crypt)\b", re.I), "entschluesselt Browser-Passwoerter"),
    (re.compile(r"wallet\.dat|exodus[\\/]|electrum[\\/]|atomic[\\/]|metamask|nkbihfbeogaeaoehlefnkodbefgpgknn|"
                r"ethereum[\\/]{1,2}keystore", re.I), "Krypto-Wallets"),
    (re.compile(r"telegram desktop[\\/]{1,2}tdata", re.I), "Telegram-Sitzung (tdata)"),
    (re.compile(r"steam[\\/]{1,2}(config[\\/]{1,2}loginusers|ssfn)", re.I), "Steam-Anmeldung"),
]
_VERSAND = [
    (re.compile(r"discord(app)?\.com/api/webhooks/", re.I), "einen Discord-Webhook"),
    (re.compile(r"api\.telegram\.org/bot", re.I), "einen Telegram-Bot"),
    (re.compile(r"\b(pastebin\.com|transfer\.sh|anonfiles|gofile\.io|file\.io|webhook\.site|ngrok)", re.I),
     "einen Upload-/Tunnel-Dienst"),
]
_SKRIPT_ENDUNGEN = frozenset({".ps1", ".bat", ".cmd", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".hta", ".py", ".pyw",
                              ".lnk", ".reg"})
_HTML_ENDUNGEN = frozenset({".html", ".htm", ".shtml", ".svg"})
_PASSWORTFELD = re.compile(r"<input[^>]+type\s*=\s*['\"]?password", re.I)
_FORM_EXTERN = re.compile(r"<form[^>]+action\s*=\s*['\"]?https?://", re.I)
_VERSTECKTE_SEITE = re.compile(r"data:text/html;base64,|atob\(\s*['\"][A-Za-z0-9+/=]{200,}", re.I)
_SVG_SKRIPT = re.compile(r"<script\b", re.I)
_URL_ZIEL = re.compile(r"^\s*url\s*=\s*(\S+)", re.I | re.M)


# Aus sicherheit._GEFAEHRLICHE_BEFEHLE: diese drei kommen auch in ganz normalen Installations-/Entwickler-Skripten
# vor - allein reichen sie nur fuer "niedrig". Die uebrigen (verschluesselter Befehl, Invoke-Expression, Base64,
# verstecktes Fenster, mshta/regsvr32/rundll32/certutil/bitsadmin-Tricks) sind starke Hinweise.
SCHWACHE_BEFEHLE = frozenset({"laedt etwas aus dem Internet nach", "umgeht die Skript-Sperre (ExecutionPolicy Bypass)",
                              "laedt mit curl/wget aus dem Internet"})


def inhalt_pruefen(name: str, text: str, *, web: bool = True) -> tuple[str | None, list[str]]:
    """Faustregeln fuer den Inhalt von Skripten, Verknuepfungen und Webseiten. -> (Stufe oder None, Gruende).
    `web` = Phishing-Regeln fuer Webseiten/.url anwenden (nur dort, wo solche Dateien ankommen: Downloads,
    Desktop, Dokumente, Temp - nicht in installierten Programmen mit eigenen Anmeldeseiten)."""
    endung = Path(name).suffix.lower()
    stufe: str | None = None
    gruende: list[str] = []
    if not text:
        return None, []
    quellen = [t for m, t in _STEALER_QUELLEN if m.search(text)]
    versand = [t for m, t in _VERSAND if m.search(text)]
    if quellen and versand:
        stufe = _hoeher(stufe, "hoch")
        gruende.append(f"Infostealer-Muster: liest {', '.join(quellen)} und schickt Daten an {', '.join(versand)}")
    elif len(quellen) >= 2:
        stufe = _hoeher(stufe, "mittel")
        gruende.append(f"greift auf mehrere Anmelde-Speicher zu ({', '.join(quellen)})")
    elif quellen:
        stufe = _hoeher(stufe, "niedrig")
        gruende.append(f"greift auf {quellen[0]} zu")
    elif versand and endung in _SKRIPT_ENDUNGEN:
        stufe = _hoeher(stufe, "niedrig")
        gruende.append(f"schickt Daten an {versand[0]}")
    if endung in _SKRIPT_ENDUNGEN:
        befehle = [t for m, t in S._GEFAEHRLICHE_BEFEHLE if m.search(text)]
        stark = [t for t in befehle if t not in SCHWACHE_BEFEHLE]
        if len(stark) >= 2:
            stufe = _hoeher(stufe, "hoch")
            gruende.append("Nachlade-/Tarn-Tricks: " + "; ".join(befehle[:4]))
        elif stark:
            stufe = _hoeher(stufe, "mittel")
            gruende.append("; ".join(befehle[:3]))
        elif befehle:
            stufe = _hoeher(stufe, "niedrig")
            gruende.append("; ".join(befehle[:2]))
    if not web:
        return stufe, gruende
    if endung in _HTML_ENDUNGEN:
        if _PASSWORTFELD.search(text) and (_FORM_EXTERN.search(text) or _VERSTECKTE_SEITE.search(text)):
            stufe = _hoeher(stufe, "mittel")
            gruende.append("Verdacht auf Phishing: Passwort-Formular, das an eine fremde Adresse sendet")
        elif _VERSTECKTE_SEITE.search(text):
            stufe = _hoeher(stufe, "niedrig")
            gruende.append("versteckter (verschluesselter) Seiteninhalt")
        if endung == ".svg" and _SVG_SKRIPT.search(text):
            stufe = _hoeher(stufe, "mittel")
            gruende.append("SVG-Bild mit eingebettetem Skript (beliebter Phishing-Trick)")
    if endung == ".url":
        m = _URL_ZIEL.search(text)
        ziel = (m.group(1) if m else "").lower()
        if ziel.startswith(("file:", "\\\\")):
            stufe = _hoeher(stufe, "mittel")
            gruende.append("Verknuepfung auf eine Netzwerk-Freigabe (kann Anmeldedaten abgreifen)")
        elif re.match(r"https?://\d{1,3}(\.\d{1,3}){3}", ziel):
            stufe = _hoeher(stufe, "niedrig")
            gruende.append("Verknuepfung auf eine nackte IP-Adresse")
    return stufe, gruende


def datei_bewerten(pfad: str, orte: S.Orte, *, sha256: str = "", hashliste: frozenset | set = frozenset(),
                   kopf: bytes = b"", text: str = "", regeln: bool = True, web: bool = True) -> Befund | None:
    """Ein Fund fuer diese Datei - oder None. `regeln` = Namens-/Ort-Regeln anwenden (nur in Ordnern, in die
    jedes Programm schreiben kann - in installierter Software meldeten sie zu viel)."""
    p = str(pfad)
    name = Path(p.replace("\\", "/")).name
    endung = Path(name).suffix.lower()
    stufe: str | None = None
    gruende: list[str] = []
    quelle = "Nova-Faustregel"
    bestaetigt = False
    if sha256 and sha256.lower() in hashliste:
        stufe, bestaetigt, quelle = "hoch", True, "Malware-Datenbank (MalwareBazaar)"
        gruende.append("Fingerabdruck (SHA-256) steht in der Liste bekannter Schadsoftware")
    if kopf[:2] == b"MZ" and endung in DOKUMENT_ENDUNGEN:
        stufe = _hoeher(stufe, "hoch")
        gruende.append(f"ist in Wahrheit ein Programm (.exe), traegt aber die Endung {endung} - klassische Tarnung")
    if regeln:
        r_stufe, r_gruende = S._datei_regeln(p, orte, None)
        nur_zufall = r_stufe == "niedrig" and all("zufaellig" in g for g in r_gruende)
        if r_stufe and not nur_zufall:
            stufe = _hoeher(stufe, r_stufe)
            gruende += r_gruende
    i_stufe, i_gruende = inhalt_pruefen(name, text, web=web)
    if i_stufe:
        stufe = _hoeher(stufe, i_stufe)
        gruende += i_gruende
    if stufe is None:
        return None
    return Befund(id=befund_id("datei", p, name), art="datei", stufe=stufe, titel=name, pfad=p, gruende=gruende,
                  quelle=quelle, sha256=(sha256 or "").lower(), bestaetigt=bestaetigt)


# ======================================================================================= Malware-Datenbank
def _ordner(root) -> Path:
    return Path(root) / "data" / "virenscan"


def _db_pfad(root) -> Path:
    return _ordner(root) / "hashes.txt"


def hashes_aus_text(text: str) -> set:
    return set(re.findall(r"\b[a-f0-9]{64}\b", (text or "").lower()))


def hashliste_laden(root) -> frozenset:
    try:
        return frozenset(hashes_aus_text(_db_pfad(root).read_text(encoding="utf-8", errors="ignore")))
    except OSError:
        return frozenset()


def hashliste_info(root) -> dict:
    p = _db_pfad(root)
    try:
        st = p.stat()
    except OSError:
        return {"anzahl": 0, "stand": 0}
    try:
        with p.open("rb") as f:
            anzahl = sum(1 for z in f if len(z.strip()) == 64)
    except OSError:
        anzahl = 0
    return {"anzahl": anzahl, "stand": st.st_mtime}


def _http_holen(url: str, timeout: float = 25.0) -> str:
    anfrage = urllib.request.Request(url, headers={"User-Agent": "Nova-Virenscanner"})
    with urllib.request.urlopen(anfrage, timeout=timeout) as antwort:   # noqa: S310 - feste https-Adresse
        return antwort.read(60 * 1024 * 1024).decode("utf-8", errors="ignore")


def hashliste_aktualisieren(root, holen: Callable[[str], str] | None = None) -> dict:
    """Neueste Fingerabdruecke bekannter Schadsoftware holen und mit der lokalen Liste zusammenfuehren."""
    try:
        neu = hashes_aus_text((holen or _http_holen)(HASHLISTE_URL))
    except Exception as exc:  # noqa: BLE001 - ohne Netz scannt Nova trotzdem (Defender + Faustregeln)
        return {"ok": False, "error": f"Malware-Datenbank nicht erreichbar ({exc})."}
    if not neu:
        return {"ok": False, "error": "Die Malware-Datenbank lieferte keine Fingerabdruecke."}
    alt = set(hashliste_laden(root))
    gesamt = sorted(alt | neu)[-HASHLISTE_MAX:]
    p = _db_pfad(root)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text("\n".join(gesamt) + "\n", encoding="utf-8")
        os.replace(tmp, p)
    except OSError as exc:
        return {"ok": False, "error": f"Konnte die Liste nicht speichern ({exc})."}
    return {"ok": True, "neu": len(neu - alt), "anzahl": len(gesamt)}


# ================================================================================================ Dateien
@dataclass
class Ziel:
    wurzel: Path
    tiefe: int
    alle: bool          # True = jede Datei ansehen (auch Tarnung per falscher Endung); False = nur SCAN_ENDUNGEN


def feste_laufwerke() -> list[Path]:
    if sys.platform != "win32":
        return [Path("/")]
    try:
        import ctypes

        laufwerke = os.listdrives() if hasattr(os, "listdrives") else [f"{c}:\\" for c in "CDEFGHIJ"]
        return [Path(d) for d in laufwerke if ctypes.windll.kernel32.GetDriveTypeW(str(d)) == 3]
    except Exception:  # noqa: BLE001
        return [Path(os.environ.get("SystemDrive", "C:") + "\\")]


def scan_ziele(umfang: str, ordner: str = "") -> list[Ziel]:
    if umfang == "ordner":
        return [Ziel(Path(ordner), 40, True)] if ordner else []
    env = os.environ.get
    profil = Path(env("USERPROFILE") or str(Path.home()))
    appdata = Path(env("APPDATA") or profil / "AppData" / "Roaming")
    programdata = Path(env("ProgramData") or "C:\\ProgramData")
    liste = [Ziel(profil / "Downloads", 5, True), Ziel(profil / "Desktop", 4, True),
             Ziel(profil / "OneDrive" / "Desktop", 4, True), Ziel(Path(env("TEMP") or tempfile.gettempdir()), 4, True),
             Ziel(appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup", 1, True),
             Ziel(programdata / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "StartUp", 1, True),
             Ziel(appdata, 6, False), Ziel(Path(env("LOCALAPPDATA") or profil / "AppData" / "Local"), 5, False),
             Ziel(programdata, 4, False), Ziel(Path(env("PUBLIC") or "C:\\Users\\Public"), 4, False),
             Ziel(profil / "Documents", 3, False)]
    if umfang == "voll":
        liste += [Ziel(lw, 60, False) for lw in feste_laufwerke()]
    return liste


def dateien_finden(ziele: list[Ziel], *, abbrechen: Callable[[], bool] = lambda: False,
                   ausnahmen: tuple = (), erlaubt: tuple = (),
                   max_dateien: int = MAX_DATEIEN) -> Iterator[tuple[Path, bool]]:
    """Alle zu pruefenden Dateien (ohne Doppelte, ohne Verknuepfungs-Schleifen, ohne Ausnahmen).
    `erlaubt` sind Unterordner, die trotz einer Ausnahme geprueft werden (z.B. C:\\Windows\\Temp)."""
    ordner_gesehen: set[str] = set()
    datei_gesehen: set[str] = set()
    ausnahmen_n = [a for a in (_norm(str(x)) for x in ausnahmen) if a]
    erlaubt_n = [a for a in (_norm(str(x)) for x in erlaubt) if a]

    def ausgenommen(s: str) -> bool:
        if any(s == e or s.startswith(e + "\\") for e in erlaubt_n):
            return False
        return any(s == a or s.startswith(a + "\\") for a in ausnahmen_n)

    for z in ziele:
        if not z.wurzel or not Path(z.wurzel).is_dir():
            continue
        stapel = [(str(z.wurzel), z.tiefe)]
        while stapel:
            if abbrechen():
                return
            ordner, tiefe = stapel.pop()
            schluessel = _norm(ordner)
            if schluessel in ordner_gesehen:
                continue
            nur_durchgehen = ausgenommen(schluessel)   # ausgenommen, fuehrt aber evtl. zu einem erlaubten Unterordner
            if nur_durchgehen and not any(e.startswith(schluessel + "\\") for e in erlaubt_n):
                continue
            ordner_gesehen.add(schluessel)
            try:
                eintraege = list(os.scandir(ordner))
            except OSError:
                continue
            for e in eintraege:
                try:
                    if e.is_symlink() or (hasattr(e, "is_junction") and e.is_junction()):
                        continue
                    if e.is_dir(follow_symlinks=False):
                        if tiefe > 0 and e.name.lower() not in UEBERSPRINGEN:
                            stapel.append((e.path, tiefe - 1))
                        continue
                    if nur_durchgehen or not e.is_file(follow_symlinks=False):
                        continue
                except OSError:
                    continue
                if not z.alle and os.path.splitext(e.name)[1].lower() not in SCAN_ENDUNGEN:
                    continue
                k = _norm(e.path)
                if k in datei_gesehen:
                    continue
                datei_gesehen.add(k)
                yield Path(e.path), z.alle
                if len(datei_gesehen) >= max_dateien:
                    return


def datei_lesen(pfad: Path, *, text_lesen: bool) -> tuple[str, bytes, str]:
    """(sha256, die ersten Bytes, Text) - grosse Dateien ohne Fingerabdruck, Text nur bei Skripten/Seiten."""
    sha = hashlib.sha256()
    kopf = b""
    roh_text = b""
    gross = False
    try:
        gross = pfad.stat().st_size > MAX_HASH_BYTES
    except OSError:
        pass
    with pfad.open("rb") as f:
        erster = True
        while True:
            block = f.read(1024 * 1024)
            if not block:
                break
            if erster:
                kopf = block[:64]
                erster = False
            if text_lesen and len(roh_text) < MAX_TEXT_BYTES:
                roh_text += block[:MAX_TEXT_BYTES - len(roh_text)]
            if gross:
                if not text_lesen or len(roh_text) >= MAX_TEXT_BYTES:
                    break
                continue
            sha.update(block)
    text = ""
    if roh_text:
        text = roh_text.decode("utf-8", errors="ignore")
        if pfad.suffix.lower() == ".lnk":      # Verknuepfungen speichern Pfade/Argumente als UTF-16
            text += "\n" + roh_text.decode("utf-16-le", errors="ignore")
    return ("" if gross else sha.hexdigest()), kopf, text


# ===================================================================================== Defender (Gegenprobe)
def defender_pruefen(pfad: str, lauf=subprocess.run) -> tuple[bool | None, str]:
    """Windows Defender prueft EINE Datei (ohne selbst zu bereinigen). -> (True=Bedrohung | False | None, Name)."""
    if sys.platform != "win32":
        return None, ""
    mp = S._mpcmdrun()
    if mp is None:
        return None, ""
    try:
        proc = lauf([str(mp), "-Scan", "-ScanType", "3", "-File", str(pfad), "-DisableRemediation"],
                    capture_output=True, timeout=180, stdin=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (subprocess.TimeoutExpired, OSError):
        return None, ""
    if proc.returncode == 2:
        ausgabe = proc.stdout.decode("utf-8", errors="replace") if isinstance(proc.stdout, bytes) else str(proc.stdout)
        m = re.search(r"(?:Threat|Bedrohung)\s*:\s*(.+)", ausgabe)
        return True, (m.group(1).strip() if m else "Bedrohung")
    if proc.returncode == 0:
        return False, ""
    return None, ""


# ============================================================================== System-Bereiche (sicherheit.py)
_ART = {"Virenschutz": "virenschutz", "Autostart": "autostart", "Aufgabe": "aufgabe", "Programm": "prozess",
        "Datei": "datei", "Netzwerk": "netzwerk", "hosts": "hosts", "Browser": "erweiterung"}


def aus_fund(f: S.Fund) -> Befund:
    art = _ART.get(f.bereich, "system")
    bestaetigt = f.bereich == "Virenschutz" and f.titel.startswith("Defender-Fund") and bool(f.pfad)
    return Befund(id=befund_id(art, f.pfad, f.titel), art=art, stufe=f.stufe, titel=f.titel, pfad=f.pfad,
                  gruende=list(f.gruende), quelle="Windows Defender" if bestaetigt else "System-Check",
                  bestaetigt=bestaetigt)


def system_pruefen() -> list[Befund]:
    """Virenschutz, Autostarts, Aufgaben, laufende Programme, hosts, Browser-Erweiterungen (sicherheit.py).
    Dateien prueft der Live-Scan selbst - darum bekommt der Sammler kaum Zeit fuer seinen eigenen Dateigang."""
    if sys.platform != "win32":
        return []
    skript = S._SAMMEL_SKRIPT.replace("'__ENDUNGEN__'", ",".join(f"'{e}'" for e in S.ENDUNGEN))
    roh = S._powershell(skript, {"NOVA_TAGE": "7", "NOVA_TIEFE": "0", "NOVA_SEKUNDEN": "1"}, timeout=240)
    daten = json.loads(roh) if roh else {}
    if not isinstance(daten, dict):
        return []
    daten["dateien"] = []
    orte = S.Orte.aus_umgebung()
    sigs = S.signaturen(S.kandidaten(daten, orte))
    return [aus_fund(f) for f in S.bewerten(daten, sigs, orte, S._eigene_dateien())]


# ================================================================================================ Scan-Job
_STANDARD = object()   # "die echte Funktion" - erst zur Laufzeit nachgeschlagen (im Test ersetzbar)


class ScanJob:
    """Ein Scan-Durchgang. lauf() arbeitet synchron (im Test direkt), starten() im Hintergrund-Faden."""

    PHASEN = {"start": "Startet \u2026", "zaehlen": "Dateien werden gezaehlt \u2026", "dateien": "Dateien werden geprueft \u2026",
              "system": "Autostarts, laufende Programme, Browser-Erweiterungen \u2026",
              "gegenprobe": "Windows Defender prueft auffaellige Dateien gegen \u2026", "fertig": "Fertig",
              "abgebrochen": "Abgebrochen"}

    def __init__(self, umfang: str = "schnell", ordner: str = "", *, orte: S.Orte | None = None,
                 hashliste: frozenset | set = frozenset(), melden: Callable[[dict], None] | None = None,
                 fund_melden: Callable[[Befund], None] | None = None,
                 defender=_STANDARD, system=_STANDARD, ausnahmen: tuple = (),
                 ziele: list[Ziel] | None = None, uhr: Callable[[], float] = time.monotonic,
                 ignoriert: set | None = None):
        self.umfang = umfang if umfang in ("schnell", "voll", "ordner") else "schnell"
        self.ordner = ordner
        self.orte = orte or S.Orte.aus_umgebung()
        self.hashliste = hashliste
        self._melden_fn = melden
        self._fund_fn = fund_melden
        self.defender = defender_pruefen if defender is _STANDARD else defender
        self.system = system_pruefen if system is _STANDARD else system
        self.ziele = ziele if ziele is not None else scan_ziele(self.umfang, ordner)
        self.ausnahmen = tuple(ausnahmen)
        self.erlaubt: tuple = ()
        if self.umfang == "voll":   # Systemdateien prueft Defender; nur C:\Windows\Temp (beliebter Ablageort) zusaetzlich
            self.ausnahmen += (self.orte.windows,)
            self.erlaubt = (self.orte.windows + "\\temp",)
            if ziele is None:
                self.ziele.append(Ziel(Path(self.orte.windows) / "Temp", 4, True))
        self.uhr = uhr
        self.ignoriert = ignoriert or set()
        profil = self.orte.benutzer
        # Hier kommen Webseiten/Verknuepfungen von aussen an (Mail-Anhaenge, Downloads) -> Phishing-Regeln.
        self._ankunft = [o for o in (self.orte.downloads, profil + "\\desktop" if profil else "",
                                     profil + "\\onedrive\\desktop" if profil else "",
                                     profil + "\\documents" if profil else "", *self.orte.temp) if o]
        self.befunde: list[Befund] = []
        self._nova_cache: dict[str, bool] = {}
        self._ids: set[str] = set()
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._zuletzt = 0.0
        self._t0 = uhr()
        self._ende: float | None = None   # ab Ende steht die Dauer still
        self._z = {"phase": "start", "gesamt": 0, "geprueft": 0, "aktuell": "", "tempo": 0.0, "eta": None,
                   "laeuft": True, "fehler": "", "umfang": self.umfang}

    # -- Zustand ---------------------------------------------------------------------------------
    def abbrechen(self) -> None:
        self._stop.set()

    def zustand(self) -> dict:
        with self._lock:
            z = dict(self._z)
            zaehler = {s: sum(1 for b in self.befunde if b.stufe == s) for s in STUFEN}
        z["text"] = self.PHASEN.get(z["phase"], "")
        z["prozent"] = round(100.0 * z["geprueft"] / z["gesamt"], 1) if z["gesamt"] else (100.0 if z["phase"] == "fertig" else 0.0)
        z["dauer"] = round((self._ende if self._ende is not None else self.uhr()) - self._t0, 1)
        z["funde"] = zaehler
        return z

    def _melden(self, sofort: bool = False) -> None:
        jetzt = self.uhr()
        if not sofort and jetzt - self._zuletzt < 0.3:
            return
        self._zuletzt = jetzt
        if self._melden_fn:
            try:
                self._melden_fn(self.zustand())
            except Exception:  # noqa: BLE001 - die Anzeige darf den Scan nie stoeren
                logger.debug("Virenscan: melden ging nicht", exc_info=True)

    def _phase(self, name: str) -> None:
        with self._lock:
            self._z["phase"] = name
        self._melden(sofort=True)

    def _fund(self, b: Befund) -> None:
        if b.id in self._ids or b.id in self.ignoriert:
            return
        b.empfehlung, b.empfehlung_text = empfehlung(b, self.orte)
        with self._lock:
            self._ids.add(b.id)
            self.befunde.append(b)
        if self._fund_fn:
            try:
                self._fund_fn(b)
            except Exception:  # noqa: BLE001
                logger.debug("Virenscan: Fund melden ging nicht", exc_info=True)

    # -- Ablauf ----------------------------------------------------------------------------------
    def starten(self) -> threading.Thread:
        t = threading.Thread(target=self.lauf, name="virenscan", daemon=True)
        t.start()
        return t

    def _nova_quelle(self, pfad: Path) -> bool:
        """Liegt die Datei in einem Nova-Quellcode-Ordner? Dessen Erkennungsregeln enthalten genau die Woerter, nach
        denen gesucht wird (z.B. 'downloadstring') - die Inhalts-Regeln wuerden Nova selbst melden. Fingerabdruck,
        Tarnung und Defender pruefen dort trotzdem."""
        for d in list(pfad.parents)[:8]:
            k = str(d).lower()
            if k not in self._nova_cache:
                a = d / "assistant"
                self._nova_cache[k] = (a / "virenscan.py").is_file() and (a / "sicherheit.py").is_file()
            if self._nova_cache[k]:
                return True
        return False

    def _datei(self, pfad: Path, alle: bool) -> Befund | None:
        endung = pfad.suffix.lower()
        text_lesen = endung in TEXT_ENDUNGEN and not self._nova_quelle(pfad)
        try:
            sha, kopf, text = datei_lesen(pfad, text_lesen=text_lesen)
        except OSError:
            return None   # gesperrt (z.B. gerade von Defender in Arbeit) oder schon weg
        if not alle and endung not in SCAN_ENDUNGEN:
            return None
        p = str(pfad)
        return datei_bewerten(p, self.orte, sha256=sha, hashliste=self.hashliste, kopf=kopf, text=text,
                              regeln=self.orte.im_benutzerordner(p) or self.umfang == "ordner",
                              web=self.umfang == "ordner" or any(_unter(p, o) for o in self._ankunft))

    def lauf(self) -> None:
        try:
            self._phase("zaehlen")
            liste: list[tuple[Path, bool]] = []
            for eintrag in dateien_finden(self.ziele, abbrechen=self._stop.is_set, ausnahmen=self.ausnahmen,
                                          erlaubt=self.erlaubt):
                liste.append(eintrag)
                if len(liste) % 500 == 0:
                    with self._lock:
                        self._z["gesamt"] = len(liste)
                    self._melden()
            with self._lock:
                self._z["gesamt"] = len(liste)
            self._phase("dateien")
            t0 = self.uhr()
            for i, (pfad, alle) in enumerate(liste, 1):
                if self._stop.is_set():
                    break
                with self._lock:
                    self._z["aktuell"] = str(pfad)
                b = self._datei(pfad, alle)
                if b is not None:
                    self._fund(b)
                tempo = i / max(self.uhr() - t0, 1e-6)
                with self._lock:
                    self._z["geprueft"] = i
                    self._z["tempo"] = round(tempo, 1)
                    self._z["eta"] = round((len(liste) - i) / tempo) if i >= 20 else None
                self._melden()
            if not self._stop.is_set() and self.umfang != "ordner" and self.system is not None:
                self._phase("system")
                try:
                    for b in self.system():
                        self._fund(b)
                except Exception as exc:  # noqa: BLE001 - der Datei-Teil bleibt gueltig
                    with self._lock:
                        self._z["fehler"] = f"System-Bereiche nicht pruefbar: {exc}"
            if not self._stop.is_set() and self.defender is not None:
                kandidaten = [b for b in self.befunde if b.art == "datei" and b.pfad and not b.bestaetigt
                              and b.stufe in ("hoch", "mittel")][:MAX_GEGENPROBE]
                if kandidaten:
                    self._phase("gegenprobe")
                for b in kandidaten:
                    if self._stop.is_set():
                        break
                    with self._lock:
                        self._z["aktuell"] = b.pfad
                    treffer, name = self.defender(b.pfad)
                    if treffer:
                        b.stufe, b.bestaetigt, b.quelle = "hoch", True, f"Windows Defender: {name}"
                        b.gruende.insert(0, f"Windows Defender erkennt: {name}")
                    elif treffer is False:
                        b.gruende.append("Windows Defender: nichts gefunden (die Faustregel bleibt ein Hinweis)")
                    b.empfehlung, b.empfehlung_text = empfehlung(b, self.orte)
                    if self._fund_fn:
                        self._fund_fn(b)   # aktualisierte Karte
                    self._melden()
        except Exception as exc:  # noqa: BLE001 - ein Fehler beendet den Scan sauber statt haengen zu bleiben
            logger.exception("Virenscan")
            with self._lock:
                self._z["fehler"] = str(exc)
        finally:
            with self._lock:
                self.befunde.sort(key=lambda b: (STUFEN.index(b.stufe) if b.stufe in STUFEN else 9, not b.bestaetigt))
                self._z["laeuft"] = False
                self._z["aktuell"] = ""
                self._z["eta"] = 0
                self._z["phase"] = "abgebrochen" if self._stop.is_set() else "fertig"
                self._ende = self.uhr()
            self._melden(sofort=True)


# ============================================================================================ Prozess-Jagd
_SNAPSHOT_SKRIPT = r"""
$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$aus = @(Get-CimInstance Win32_Process | ForEach-Object {
  $s = 0; if ($_.CreationDate) { $s = [double]([DateTimeOffset]$_.CreationDate).ToUnixTimeMilliseconds() / 1000 }
  [ordered]@{ pid = [int]$_.ProcessId; eltern = [int]$_.ParentProcessId; name = [string]$_.Name;
    pfad = [string]$_.ExecutablePath; befehl = [string]$_.CommandLine; start = $s } })
ConvertTo-Json -InputObject $aus -Depth 3 -Compress
"""


def prozess_snapshot() -> list:
    if sys.platform != "win32":
        return []
    roh = S._powershell(_SNAPSHOT_SKRIPT, {}, timeout=90)
    daten = json.loads(roh) if roh else []
    return daten if isinstance(daten, list) else ([daten] if isinstance(daten, dict) else [])


def _start(p: dict | None) -> float:
    try:
        return float((p or {}).get("start") or 0)
    except (TypeError, ValueError):
        return 0.0


def eigene_prozesse(snapshot: list, ich: int | None = None) -> set:
    """Nova selbst und ihre Vorfahren (Starter) - die werden nie beendet."""
    nach_pid = {int(p.get("pid") or 0): p for p in snapshot}
    aktuell = int(ich if ich is not None else os.getpid())
    raus = {aktuell, os.getppid() if ich is None else -1}
    while aktuell in nach_pid and len(raus) < 50:
        eltern = int(nach_pid[aktuell].get("eltern") or 0)
        if eltern in raus or eltern <= 4:
            break
        raus.add(eltern)
        aktuell = eltern
    return {p for p in raus if p > 0}


def _gemeinsame_ordner(orte: S.Orte) -> set:
    env = os.environ.get
    profil = orte.benutzer
    return {o for o in (orte.downloads, profil, profil + "\\desktop" if profil else "", _norm(env("APPDATA", "")),
                        _norm(env("LOCALAPPDATA", "")), *orte.temp, *orte.beschreibbar) if o}


def ziele_finden(snapshot: list, ziel: str, *, sha256: str = "", hash_fn: Callable[[str], str] | None = None,
                 eigene_pids: set | frozenset = frozenset(), orte: S.Orte | None = None) -> dict:
    """Alle Prozesse, die zu einer Schad-Datei gehoeren -> {pid: Grund}. Reine Funktion (testbar).

    1. laeuft direkt aus der Datei   2. Wirtsprozess mit der Datei in der Befehlszeile (rundll32, powershell ...)
    3. Kopie mit gleichem Fingerabdruck an anderem Ort   4. der ganze Baum darunter (keine wiederverwendeten PIDs)
    5. ABGESPALTENE Prozesse: Elternprozess weg/ersetzt, Programm liegt im selben (eigenen) Ordner wie die Datei
    """
    orte = orte or S.Orte.aus_umgebung()
    ziel_n = _norm(ziel)
    ordner_n = _norm(ntpath.dirname(ziel.replace("/", "\\"))) if ziel_n else ""
    eigener_ordner = bool(ordner_n) and ordner_n not in _gemeinsame_ordner(orte)
    nach_pid = {int(p.get("pid") or 0): p for p in snapshot}

    def tabu(p: dict) -> bool:
        pid = int(p.get("pid") or 0)
        name = (p.get("name") or "").lower()
        if pid in (0, 4) or pid in eigene_pids:
            return True
        return name in KRITISCH and (not p.get("pfad") or orte.unter(p.get("pfad"), orte.windows))

    treffer: dict = {}
    for p in snapshot:
        if tabu(p):
            continue
        pid = int(p.get("pid") or 0)
        pf = _norm(p.get("pfad") or "")
        befehl = os.path.expandvars(p.get("befehl") or "").replace("/", "\\").lower()
        if pf and pf == ziel_n:
            treffer[pid] = "laeuft direkt aus der Datei"
        elif ziel_n and ziel_n in befehl:
            treffer[pid] = f"benutzt die Datei ({p.get('name') or '?'} hat sie in der Befehlszeile)"
        elif sha256 and hash_fn and pf and orte.im_benutzerordner(pf):
            try:
                if hash_fn(p.get("pfad")) == sha256:
                    treffer[pid] = "Kopie derselben Datei an anderem Ort (gleicher Fingerabdruck)"
            except OSError:
                pass

    def baum() -> None:
        geaendert = True
        while geaendert:
            geaendert = False
            for p in snapshot:
                pid = int(p.get("pid") or 0)
                if pid in treffer or tabu(p):
                    continue
                eltern = nach_pid.get(int(p.get("eltern") or 0))
                if eltern is not None and int(eltern.get("pid") or 0) in treffer and _start(eltern) <= _start(p):
                    treffer[pid] = f"Unterprozess von {eltern.get('name') or '?'} (PID {eltern.get('pid')})"
                    geaendert = True

    baum()
    if treffer and eigener_ordner:
        for p in snapshot:
            pid = int(p.get("pid") or 0)
            if pid in treffer or tabu(p):
                continue
            eltern = nach_pid.get(int(p.get("eltern") or 0))
            verwaist = eltern is None or _start(eltern) > _start(p)
            if verwaist and _unter(p.get("pfad") or "", ordner_n):
                treffer[pid] = "abgespaltener Prozess aus demselben Ordner (sein Elternprozess ist schon weg)"
        baum()
    return treffer


def _einfrieren(pid: int) -> bool:
    if sys.platform != "win32":
        return False
    import ctypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = ctypes.c_void_p
    k32.OpenProcess.argtypes = (ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32)
    k32.CloseHandle.argtypes = (ctypes.c_void_p,)
    nt = ctypes.WinDLL("ntdll")
    nt.NtSuspendProcess.argtypes = (ctypes.c_void_p,)
    h = k32.OpenProcess(0x0800, 0, int(pid))      # PROCESS_SUSPEND_RESUME
    if not h:
        return False
    try:
        return nt.NtSuspendProcess(h) == 0
    finally:
        k32.CloseHandle(h)


def _beenden(pid: int) -> bool:
    if sys.platform != "win32":
        return False
    import ctypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = ctypes.c_void_p
    k32.OpenProcess.argtypes = (ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32)
    k32.TerminateProcess.argtypes = (ctypes.c_void_p, ctypes.c_uint)
    k32.CloseHandle.argtypes = (ctypes.c_void_p,)
    h = k32.OpenProcess(0x0001, 0, int(pid))      # PROCESS_TERMINATE
    if h:
        try:
            if k32.TerminateProcess(h, 1):
                return True
        finally:
            k32.CloseHandle(h)
    try:   # Rueckfall (z.B. anderer Benutzer): taskkill
        return subprocess.run(["taskkill", "/F", "/PID", str(int(pid))], capture_output=True, timeout=20,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def sha256_datei(pfad: str) -> str:
    h = hashlib.sha256()
    with open(pfad, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def prozesse_jagen(ziel: str, sha256: str = "", *, snapshot_fn: Callable[[], list] = prozess_snapshot,
                   einfrieren: Callable[[int], bool] = _einfrieren, beenden: Callable[[int], bool] = _beenden,
                   warten: Callable[[float], None] = time.sleep, runden: int = 3, orte: S.Orte | None = None,
                   ich: int | None = None) -> list:
    """Erst ALLE zugehoerigen Prozesse einfrieren, dann alle beenden - mehrere Runden gegen Neustarts."""
    bericht: list = []
    for runde in range(1, runden + 1):
        snap = snapshot_fn()
        ziele = ziele_finden(snap, ziel, sha256=sha256, hash_fn=sha256_datei if sha256 else None,
                             eigene_pids=eigene_prozesse(snap, ich), orte=orte)
        if not ziele:
            break
        namen = {int(p.get("pid") or 0): p.get("name") or "?" for p in snap}
        for pid in ziele:
            einfrieren(pid)
        for pid, grund in ziele.items():
            bericht.append({"pid": pid, "name": namen.get(pid, "?"), "grund": grund, "beendet": bool(beenden(pid)),
                            "runde": runde})
        warten(1.0)
    return bericht


# ============================================================================================ Autostart-Reste
_PERSISTENZ_SKRIPT = r"""
$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$aus = New-Object System.Collections.ArrayList
foreach ($k in 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run','HKCU:\Software\Microsoft\Windows\CurrentVersion\RunOnce',
               'HKLM:\Software\Microsoft\Windows\CurrentVersion\Run','HKLM:\Software\Microsoft\Windows\CurrentVersion\RunOnce',
               'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run',
               'HKCU:\Software\Microsoft\Windows\CurrentVersion\Policies\Explorer\Run',
               'HKLM:\Software\Microsoft\Windows\CurrentVersion\Policies\Explorer\Run') {
  $p = Get-ItemProperty -LiteralPath $k
  if ($p) { $p.PSObject.Properties | Where-Object { $_.Name -notlike 'PS*' } | ForEach-Object {
    [void]$aus.Add([ordered]@{ art = 'registry'; schluessel = $k; name = $_.Name; befehl = [string]$_.Value }) } }
}
$sh = New-Object -ComObject WScript.Shell
foreach ($d in [Environment]::GetFolderPath('Startup'), [Environment]::GetFolderPath('CommonStartup')) {
  if ($d -and (Test-Path -LiteralPath $d)) { Get-ChildItem -LiteralPath $d -File -Force | Where-Object { $_.Name -ne 'desktop.ini' } | ForEach-Object {
    $b = $_.FullName; if ($_.Extension -ieq '.lnk') { $l = $sh.CreateShortcut($_.FullName); $b = ('"' + $l.TargetPath + '" ' + $l.Arguments).Trim() }
    [void]$aus.Add([ordered]@{ art = 'ordner'; datei = $_.FullName; name = $_.Name; befehl = $b }) } }
}
Get-ScheduledTask | ForEach-Object { $t = $_; foreach ($a in $t.Actions) { if ($a.Execute) {
  [void]$aus.Add([ordered]@{ art = 'aufgabe'; pfad = [string]$t.TaskPath; name = [string]$t.TaskName;
    befehl = ([string]$a.Execute + ' ' + [string]$a.Arguments).Trim() }) } } }
Get-CimInstance Win32_Service | ForEach-Object {
  [void]$aus.Add([ordered]@{ art = 'dienst'; name = [string]$_.Name; anzeige = [string]$_.DisplayName; befehl = [string]$_.PathName }) }
ConvertTo-Json -InputObject @($aus) -Depth 3 -Compress
"""

# Werte kommen als JSON ueber die Umgebung - so kann ein boeswillig benannter Eintrag nie Code einschleusen.
_ENTFERNEN_SKRIPT = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$liste = $env:NOVA_EINTRAEGE | ConvertFrom-Json
$aus = @()
foreach ($e in @($liste)) {
  $ok = $true; $fehler = ''
  try {
    switch ($e.art) {
      'registry' { Remove-ItemProperty -LiteralPath $e.schluessel -Name $e.name }
      'ordner'   { Remove-Item -LiteralPath $e.datei -Force }
      'aufgabe'  { Unregister-ScheduledTask -TaskPath $e.pfad -TaskName $e.name -Confirm:$false }
      'dienst'   { Stop-Service -Name $e.name -Force -ErrorAction SilentlyContinue; Set-Service -Name $e.name -StartupType Disabled }
      default    { throw 'unbekannte Art' }
    }
  } catch { $ok = $false; $fehler = [string]$_.Exception.Message }
  $aus += [ordered]@{ art = [string]$e.art; name = [string]$e.name; ok = $ok; fehler = $fehler }
}
ConvertTo-Json -InputObject @($aus) -Depth 3 -Compress
"""


def persistenz_sammeln(ps: Callable = S._powershell) -> list:
    if sys.platform != "win32":
        return []
    roh = ps(_PERSISTENZ_SKRIPT, {}, 120)
    daten = json.loads(roh) if roh else []
    return daten if isinstance(daten, list) else ([daten] if isinstance(daten, dict) else [])


def _befehl_norm(befehl: str) -> str:
    return os.path.expandvars(befehl or "").replace("/", "\\").replace('"', "").lower()


def persistenz_treffer(eintraege: list, ziel: str) -> list:
    """Autostart-Eintraege, die genau diese Datei starten oder in der Befehlszeile tragen. Reine Funktion."""
    ziel_n = _norm(ziel)
    if not ziel_n:
        return []
    raus = []
    for e in eintraege or []:
        befehl = e.get("befehl") or ""
        programm = _norm(S.programm_aus_befehl(befehl))
        if programm == ziel_n or ziel_n in _befehl_norm(befehl):
            raus.append(e)
    return raus


def persistenz_entfernen(treffer: list, ps: Callable = S._powershell) -> list:
    if not treffer or sys.platform != "win32":
        return []
    roh = ps(_ENTFERNEN_SKRIPT, {"NOVA_EINTRAEGE": json.dumps(treffer, ensure_ascii=False)}, 120)
    try:
        daten = json.loads(roh) if roh else []
    except json.JSONDecodeError:
        return [{"art": e.get("art"), "name": e.get("name"), "ok": False, "fehler": "keine Antwort"} for e in treffer]
    return daten if isinstance(daten, list) else [daten]


def autostarts_aufraeumen(ziel: str, *, sammeln: Callable[[], list] = persistenz_sammeln,
                          entfernen: Callable[[list], list] = persistenz_entfernen) -> list:
    """Findet und entfernt alle Autostart-Reste dieser Datei. -> Liste mit Eintrag + Ergebnis (fuer die Sicherung)."""
    treffer = persistenz_treffer(sammeln(), ziel)
    ergebnisse = entfernen(treffer) if treffer else []
    raus = []
    for i, e in enumerate(treffer):
        r = ergebnisse[i] if i < len(ergebnisse) and isinstance(ergebnisse[i], dict) else {}
        raus.append({**e, "ok": bool(r.get("ok")), "fehler": r.get("fehler") or ""})
    return raus


# ============================================================================================== Quarantaene
def _q_ordner(root) -> Path:
    return _ordner(root) / "quarantaene"


def _xor_kopieren(quelle: Path, ziel: Path, schluessel: int = _XOR) -> None:
    with quelle.open("rb") as fi, ziel.open("wb") as fo:
        while True:
            block = fi.read(1024 * 1024)
            if not block:
                break
            maske = bytes([schluessel]) * len(block)
            fo.write((int.from_bytes(block, "little") ^ int.from_bytes(maske, "little")).to_bytes(len(block), "little"))


def sperre(pfad: str, orte: S.Orte, eigene: tuple = ()) -> str:
    """'' = darf behandelt werden, sonst warum nicht."""
    if not pfad or not Path(pfad).is_file():
        return "Die Datei gibt es nicht (mehr)."
    if im_windows_ordner(pfad, orte):
        return "Die Datei liegt im Windows-Ordner - das soll Windows Defender bereinigen, nicht Nova."
    if any(_unter(pfad, str(e)) for e in eigene if e):
        return "Die Datei gehoert zu Nova selbst."
    return ""


def _zusammenfassung(prozesse: list, autostarts: list) -> str:
    teile = []
    beendet = sum(1 for p in prozesse if p.get("beendet"))
    if prozesse:
        teile.append(f"{beendet} von {len(prozesse)} Prozess(en) beendet")
    weg = sum(1 for a in autostarts if a.get("ok"))
    if autostarts:
        teile.append(f"{weg} von {len(autostarts)} Autostart-Eintrag/Eintraegen entfernt")
    return ", ".join(teile) or "keine laufenden Prozesse oder Autostarts gefunden"


def behandeln(root, b: Befund, *, endgueltig: bool, orte: S.Orte | None = None, eigene: tuple = (),
              jagen: Callable[..., list] = prozesse_jagen,
              aufraeumen: Callable[[str], list] = autostarts_aufraeumen) -> dict:
    """Quarantaene (endgueltig=False) oder sofort loeschen (True): Prozesse jagen, Autostarts weg, Datei weg."""
    orte = orte or S.Orte.aus_umgebung()
    grund = sperre(b.pfad, orte, eigene)
    if grund:
        return {"ok": False, "error": grund}
    pfad = Path(b.pfad)
    try:
        aktuell = sha256_datei(str(pfad))
    except OSError as exc:
        return {"ok": False, "error": f"Datei nicht lesbar ({exc})."}
    if b.sha256 and aktuell != b.sha256:
        return {"ok": False, "error": "Die Datei hat sich seit dem Scan geaendert - bitte neu scannen."}
    prozesse = jagen(str(pfad), aktuell)
    autostarts = aufraeumen(str(pfad))
    qid = ""
    if not endgueltig:
        qid = f"{int(time.time())}-{b.id}"
        qd = _q_ordner(root) / qid
        qd.mkdir(parents=True, exist_ok=True)
        _xor_kopieren(pfad, qd / "inhalt.bin")
        info = {"id": qid, "original": str(pfad), "name": pfad.name, "sha256": aktuell, "zeit": time.time(),
                "titel": b.titel, "gruende": b.gruende, "quelle": b.quelle, "prozesse": prozesse, "autostarts": autostarts}
        (qd / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        pfad.unlink()
        rest = ""
    except OSError as exc:
        rest = f" Die Datei selbst liess sich noch nicht loeschen ({exc}) - nach einem Neustart erneut versuchen."
    was = "in Quarantaene verschoben" if not endgueltig else "geloescht"
    return {"ok": True, "qid": qid, "prozesse": prozesse, "autostarts": autostarts, "noch_da": bool(rest),
            "text": f"{pfad.name} {was} - {_zusammenfassung(prozesse, autostarts)}.{rest}"}


def quarantaene_liste(root) -> list:
    raus = []
    try:
        ordner = sorted(_q_ordner(root).iterdir(), reverse=True)
    except OSError:
        return []
    for qd in ordner:
        try:
            info = json.loads((qd / "info.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        raus.append({k: info.get(k) for k in ("id", "original", "name", "zeit", "titel", "quelle")})
    return raus


def _q_finden(root, qid: str) -> Path | None:
    if not re.fullmatch(r"[0-9]+-[0-9a-f]{12}", qid or ""):
        return None
    qd = _q_ordner(root) / qid
    return qd if (qd / "info.json").is_file() else None


def wiederherstellen(root, qid: str) -> dict:
    qd = _q_finden(root, qid)
    if qd is None:
        return {"ok": False, "error": "Diesen Quarantaene-Eintrag gibt es nicht."}
    info = json.loads((qd / "info.json").read_text(encoding="utf-8"))
    ziel = Path(info["original"])
    if ziel.exists():
        ziel = ziel.with_name(f"{ziel.stem} (wiederhergestellt){ziel.suffix}")
    ziel.parent.mkdir(parents=True, exist_ok=True)
    _xor_kopieren(qd / "inhalt.bin", ziel)
    shutil.rmtree(qd, ignore_errors=True)
    hinweis = ""
    if info.get("autostarts"):
        hinweis = " Entfernte Autostart-Eintraege stellt Nova nicht automatisch wieder her."
    return {"ok": True, "text": f"Wiederhergestellt: {ziel}.{hinweis}", "pfad": str(ziel),
            "original": info.get("original", "")}


def endgueltig_loeschen(root, qid: str) -> dict:
    qd = _q_finden(root, qid)
    if qd is None:
        return {"ok": False, "error": "Diesen Quarantaene-Eintrag gibt es nicht."}
    try:
        original = json.loads((qd / "info.json").read_text(encoding="utf-8")).get("original", "")
    except (OSError, ValueError):
        original = ""
    shutil.rmtree(qd, ignore_errors=True)
    return {"ok": True, "text": "Endgueltig geloescht.", "original": original}


# ================================================================================================ Zentrale
def ist_admin() -> bool:
    if sys.platform != "win32":
        return hasattr(os, "geteuid") and os.geteuid() == 0
    try:
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:  # noqa: BLE001
        return False


def _ignoriert_pfad(root) -> Path:
    return _ordner(root) / "ignoriert.json"


def defender_signaturen_aktualisieren() -> str:
    """Windows Defender holt die neuesten Signaturen (Microsofts Datenbank). -> Ergebnis-Satz ('' = kein Defender)."""
    mp = S._mpcmdrun() if sys.platform == "win32" else None
    if mp is None:
        return ""
    try:
        proc = subprocess.run([str(mp), "-SignatureUpdate"], capture_output=True, timeout=600, stdin=subprocess.DEVNULL,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        return "Defender-Update hat zu lange gedauert"
    return ("Windows-Defender-Signaturen aktualisiert" if proc.returncode == 0
            else f"Defender-Update nicht moeglich (Code {proc.returncode})")


class Virenscanner:
    """Haelt den laufenden Scan, die Funde und fuehrt die Aktionen aus (fuer Controller + Reiter)."""

    def __init__(self, root, melden: Callable[[dict], None], *, text: Callable[[str], str] = lambda t: t,
                 eigene: tuple = (), job_fabrik: Callable[..., ScanJob] = ScanJob,
                 behandeln_fn: Callable[..., dict] = behandeln, holen: Callable[[str], str] | None = None,
                 defender_update: Callable[[], str] | None = defender_signaturen_aktualisieren,
                 pruefen_fn: Callable[[str], str] = S.datei_pruefen):
        self.root = Path(root)
        self.pruefen_fn = pruefen_fn
        self.defender_update = defender_update
        self.melden = melden
        self.text = text
        self.eigene = tuple(eigene) + (str(_ordner(root)),)
        self.job_fabrik = job_fabrik
        self.behandeln_fn = behandeln_fn
        self.holen = holen
        self.job: ScanJob | None = None
        self.befunde: dict[str, Befund] = {}
        self._lock = threading.RLock()
        self._db_meldung = ""
        self._db_laeuft = False
        try:
            self.ignoriert = set(json.loads(_ignoriert_pfad(root).read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            self.ignoriert = set()

    # -- Lesen -----------------------------------------------------------------------------------
    def _fortschritt(self) -> dict | None:
        return self.job.zustand() if self.job is not None else None

    def zustand(self) -> dict:
        with self._lock:
            liste = [b for b in self.befunde.values() if b.id not in self.ignoriert]
        liste.sort(key=lambda b: (b.status != "offen", STUFEN.index(b.stufe) if b.stufe in STUFEN else 9))
        fortschritt = self._fortschritt()
        return {"ok": True, "laeuft": bool(fortschritt and fortschritt.get("laeuft")), "fortschritt": fortschritt,
                "befunde": [b.als_dict(self.text) for b in liste], "quarantaene": quarantaene_liste(self.root),
                "datenbank": {**hashliste_info(self.root), "laeuft": self._db_laeuft, "meldung": self._db_meldung},
                "admin": ist_admin(), "defender": bool(sys.platform == "win32" and S._mpcmdrun())}

    # -- Scan ------------------------------------------------------------------------------------
    def starten(self, umfang: str = "schnell", ordner: str = "") -> dict:
        with self._lock:
            if self.job is not None and self.job.zustand().get("laeuft"):
                return {"ok": False, "error": "Es laeuft schon ein Scan."}
            if umfang == "ordner" and not (ordner and Path(ordner).is_dir()):
                return {"ok": False, "error": "Diesen Ordner gibt es nicht."}
            self.befunde = {k: b for k, b in self.befunde.items() if b.status != "offen"}   # Erledigtes bleibt sichtbar
            self.job = self.job_fabrik(umfang, ordner, hashliste=hashliste_laden(self.root),
                                       melden=self._job_melden, fund_melden=self._job_fund,
                                       ausnahmen=self.eigene, ignoriert=set(self.ignoriert))
            job = self.job
        job.starten()
        return self.zustand()

    def stoppen(self) -> dict:
        if self.job is not None:
            self.job.abbrechen()
        return self.zustand()

    def _job_melden(self, z: dict) -> None:
        aktuell = z.get("aktuell") or ""
        self.melden({"type": "virenscan", **z, "aktuell": aktuell[-180:]})

    def _job_fund(self, b: Befund) -> None:
        with self._lock:
            self.befunde[b.id] = b
        self.melden({"type": "virenscan_fund", "fund": b.als_dict(self.text)})

    # -- Aktionen --------------------------------------------------------------------------------
    def aktion(self, aktion: str, ziel_id: str = "") -> dict:
        aktion = (aktion or "").strip().lower()
        if aktion in ("wiederherstellen", "endgueltig"):
            r = (wiederherstellen if aktion == "wiederherstellen" else endgueltig_loeschen)(self.root, ziel_id)
            if r.get("ok") and r.get("original"):   # die zugehoerige Fund-Karte nachziehen
                with self._lock:
                    for b in self.befunde.values():
                        if b.status == "quarantaene" and _norm(b.pfad) == _norm(r["original"]):
                            b.status = "wiederhergestellt" if aktion == "wiederherstellen" else "entfernt"
                            b.ergebnis = r.get("text") or ""
            return {**r, "zustand": self.zustand()}
        with self._lock:
            b = self.befunde.get(ziel_id)
        if b is None:
            return {"ok": False, "error": "Diesen Fund gibt es nicht mehr - bitte neu scannen."}
        if aktion == "ignorieren":
            self.ignoriert.add(b.id)
            try:
                _ignoriert_pfad(self.root).parent.mkdir(parents=True, exist_ok=True)
                _ignoriert_pfad(self.root).write_text(json.dumps(sorted(self.ignoriert)), encoding="utf-8")
            except OSError:
                pass
            return {"ok": True, "text": "Wird nicht mehr gemeldet.", "zustand": self.zustand()}
        if aktion == "pruefen":
            return self._datei_pruefen(b)
        if aktion not in ("quarantaene", "loeschen"):
            return {"ok": False, "error": "Unbekannte Aktion."}
        if self.job is not None and self.job.zustand().get("laeuft"):
            return {"ok": False, "error": "Bitte warte, bis der Scan fertig ist."}
        r = self.behandeln_fn(self.root, b, endgueltig=(aktion == "loeschen"), eigene=self.eigene)
        b.status = ("entfernt" if aktion == "loeschen" else "quarantaene") if r.get("ok") else "fehler"
        b.ergebnis = r.get("text") or r.get("error") or ""
        self.melden({"type": "virenscan_fund", "fund": b.als_dict(self.text)})
        return {**r, "zustand": self.zustand()}

    def _datei_pruefen(self, b: Befund) -> dict:
        """'Datei pruefen' auf einer Fund-Karte: nur lesen (Defender-Einzelscan ohne Behandlung, Signatur,
        SHA256 fuer VirusTotal) - im Hintergrund, das Ergebnis kommt live in die Karte."""
        if not b.pfad or not os.path.isfile(S._env_pfad(b.pfad)):
            return {"ok": False, "error": "Zu diesem Fund gibt es keine Datei, die ich pruefen koennte."}
        with self._lock:
            if b.prueft:
                return {"ok": False, "error": "Die Pruefung laeuft schon."}
            b.prueft = True
            b.pruefung = ""

        def los() -> None:
            try:
                ergebnis = self.pruefen_fn(b.pfad)
            except Exception as exc:  # noqa: BLE001 - Ergebnis statt Absturz in die Karte
                ergebnis = f"Pruefung nicht moeglich: {exc}"
            with self._lock:
                b.pruefung = (ergebnis or "").strip() or "Keine Angaben."
                b.prueft = False
            self.melden({"type": "virenscan_fund", "fund": b.als_dict(self.text)})

        threading.Thread(target=los, daemon=True, name="virenscan-datei-pruefen").start()
        self.melden({"type": "virenscan_fund", "fund": b.als_dict(self.text)})
        return {"ok": True, "text": "Ich pruefe die Datei ...", "zustand": self.zustand()}

    def datenbank_aktualisieren(self) -> dict:
        if self._db_laeuft:
            return {"ok": False, "error": "Die Aktualisierung laeuft schon."}
        self._db_laeuft = True
        self._db_meldung = ""

        def los() -> None:
            teile = []
            r = hashliste_aktualisieren(self.root, self.holen)
            teile.append(f"Malware-Datenbank: {r['neu']} neue, {r['anzahl']} insgesamt" if r.get("ok") else r.get("error", ""))
            if self.defender_update is not None:
                try:
                    teile.append(self.defender_update())
                except Exception as exc:  # noqa: BLE001
                    teile.append(f"Defender-Update ging nicht ({exc})")
            self._db_meldung = ". ".join(t for t in teile if t) + "."
            self._db_laeuft = False
            self.melden({"type": "virenscan", **(self._fortschritt() or {"laeuft": False, "phase": ""}),
                         "datenbank": True})

        threading.Thread(target=los, name="virenscan-db", daemon=True).start()
        return {"ok": True, "zustand": self.zustand()}
