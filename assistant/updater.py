"""Automatische Updates aus dem GitHub-Repo - alte Versionen bleiben erhalten.

Ablauf:
  1. pruefen(): liest __version__ aus assistant/__init__.py im Repo (Branch aus
     [update]) und vergleicht sie mit der eigenen. Nur eine echte NEUERE Version
     zaehlt - ein Rueckschritt wird nie installiert.
  2. Die Neuerungen stehen in CHANGELOG.md (alle Abschnitte zwischen alter und
     neuer Version); die KI erklaert sie dann in eigenen Worten.
  3. installieren(): sichert die laufende Version nach versionen/, laedt das Repo
     als Zip, ersetzt die Programmdateien und installiert neue Pakete. Deine Daten
     und Einstellungen (.env, settings.toml, persona.md, werte.md, data/,
     workspace/ ...) werden nie angefasst.
  4. Neustart: Rueckgabecode 42 -> start.bat / start.sh starten die KI neu.

Als KI.exe kommt die neue Version aus den GitHub-Releases (Datei KI.exe).

Sicherheit: Jede heruntergeladene Datei wird VOR dem Einspielen kryptografisch geprueft
(update.sig, RSA-3072/SHA-256 gegen den oeffentlichen Schluessel des Entwicklers). Fehlt die
Signatur oder passt sie nicht, wird nichts geaendert. Damit kann auch ein uebernommenes
GitHub-Konto kein fremdes Update einschleusen. Erzeugt wird die Signatur mit
packaging/update_signieren.py (privater Schluessel, nur beim Entwickler).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable
from urllib.parse import quote, unquote, urlparse

from . import __version__
from . import ordnerinstallation as O
from . import programm_delta as D
from .logging_setup import get_logger
from .premium import signatur_ok   # RSA-Pruefung der Update-Signatur (derselbe Schluessel wie Premium)

logger = get_logger()

RESTART_EXIT_CODE = 42
BACKUP_DIR = "versionen"

# Ordner/Dateien, die ein Update NIE anfasst (deine Daten und Einstellungen).
_PROTECTED_DIRS = {
    ".env", ".git", ".venv", "venv", "data", "logs", "workspace", BACKUP_DIR,
    "dist", "build", "__pycache__",
}
_PROTECTED_FILES = {"config/settings.toml", "config/permissions.toml", "config/ueber_mich.json",
                    "config/app-anpassung.json", "config/app-anpassung.css", "config/app-designs.json",
                    "config/skills.json",
                    "config/geraete.json", "config/anruf_persona.txt",
                    "config/plugins.json"}
# Nur anlegen, wenn sie fehlen - hier "erziehst" du deine KI.
_CREATE_ONLY = {"config/persona.md", "config/werte.md"}
# Hier duerfen veraltete Dateien entfernt werden (sie liegen ja in der Sicherung).
_CODE_DIRS = ("assistant/", "tests/", "packaging/")

QUELLE_REPO = "GermanClaude/Nova-Quellcode"   # privat; der oeffentliche Kanal heisst weiter wie frueher
OEFFENTLICHES_REPO = "GermanClaude/Selbst-lernende-KI"   # sichere Rueckfall-Quelle (= Standard in config)

# Quelle-Pinning: Updates NUR von Repos dieses GitHub-Kontos. Schuetzt davor, dass eine umgebogene
# Quelle (Umgebungsvariable NOVA_QUELLE_REPO oder update.repo in der Config) ein untergeschobenes
# "Update" liefert, das z.B. Premium freischaltet oder Code ausfuehrt.
VERTRAUTER_EIGENTUEMER = "germanclaude"

# --- Signaturpruefung der heruntergeladenen Update-Dateien (Stufe 2) ------------------------------
# Das Pinning oben schuetzt nur, solange das GitHub-Konto GermanClaude sicher ist: wer es uebernimmt,
# koennte sonst ein Update ausliefern, das Premium fuer ALLE freischaltet oder fremden Code startet.
# Deshalb prueft der Updater jede heruntergeladene Datei kryptografisch gegen den OEFFENTLICHEN
# Schluessel des Entwicklers (denselben, der schon Premium-Codes, Sperrliste und Paket signiert).
# Signiert wird ueber den SHA-256 der Datei - so bleibt die Signatur klein (RSA-3072, 384 Byte) und
# passt als Text in eine Datei neben der Version.
#
# Ablage (eine der beiden Formen, erste gefundene gilt):
#   update.sig        im Repo-Wurzelverzeichnis (Branch) bzw. als Release-Asset neben der .exe
#                     Inhalt: {"version": "1.96.0", "sha256": "<hex>", "sig": "<base64>"}
#   update.sig.json   dito (falls der Host .sig nicht mag)
# Fehlt die Signatur, wird NICHTS installiert (fail closed) - ausser der Entwickler hat in
# data/update.json ausdruecklich "signatur_aus": true gesetzt (Notfall, nur fuer ihn gedacht).
# Format-Version 1. Aeltere Nova-Staende kennen die Datei nicht und installieren weiter wie bisher -
# die Pruefung wirkt also ab dieser Version.
SIG_DATEIEN = ("update.sig", "update.sig.json")
# Jede .exe hat ihre eigene Signatur: ihre Bytes unterscheiden sich, also auch ihr SHA-256. Eine
# einzige update.sig kann daher immer nur EINE der beiden Fassungen abdecken. KI-App.exe (die
# Haupt-/App-Fassung, die die meisten laufen lassen) nutzt weiter update.sig - so aktualisieren auch
# Staende vor 1.117, die nur diesen Namen kennen, zuverlaessig. KI.exe (die Terminal-Fassung) bekommt
# ab 1.117 ihre eigene update-terminal.sig; ein Rueckfall auf update.sig waere die falsche Signatur
# (andere Datei) und wird bewusst NICHT gemacht (dann lieber "keine Signatur" = fail closed).
SIG_TERMINAL_DATEIEN = ("update-terminal.sig", "update-terminal.sig.json")
SIG_FORMAT = 1


_REPO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+$")


def _quelle_vertraut(repo: str) -> bool:
    """Gehoert 'owner/name' dem vertrauten Konto? Nur EIN Schraegstrich, keine '..' - sonst koennte
    'germanclaude/../../fremd/evil' trotz Pinning als vertraut gelten und die raw-/API-URL auf ein
    fremdes Repo zeigen (Pfad-Ausbruch loest urllib/requests im Pfad auf)."""
    repo = (repo or "").strip()
    if ".." in repo or not _REPO_RE.match(repo):
        return False
    besitzer = repo.split("/", 1)[0].lower()
    return besitzer == VERTRAUTER_EIGENTUEMER


def _github_holen(url: str, token: str, timeout: float) -> bytes:
    import urllib.request

    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}",
                                               "Accept": "application/vnd.github.raw+json",
                                               "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


_VERSION_RE = re.compile(r"""__version__\s*=\s*["']([^"']+)["']""")
_PFLICHT_RE = re.compile(r"""__pflicht_ab__\s*=\s*["']([^"']*)["']""")


class UpdateError(Exception):
    """Ein Update konnte nicht installiert werden (mit verstaendlicher Meldung)."""


Fetch = Callable[..., bytes]


@dataclass
class UpdateInfo:
    current: str
    new: str
    notes: str           # Neuerungen (Auszug aus CHANGELOG.md bzw. Release-Text)
    download_url: str
    kind: str            # "quelle" oder "exe"
    signatur: object = None   # Inhalt von update.sig, falls schon beim Pruefen mitgekommen
    pflicht: bool = False     # True = Pflicht-Update: installierte Version liegt unter __pflicht_ab__
    programm_url: str = ""    # Ordner-Installation (ab 1.171): Nova-Programm.zip dieses Releases
    programm_sig_url: str = ""  # ... und seine Signatur programm.sig
    signatur_url: str = ""      # update.sig/update-terminal.sig GENAU dieses Releases (nie "das neueste")
    download_groesse: int = 0   # Bytes laut Release (fuer Fortschritt und Restzeit; 0 = unbekannt)
    programm_groesse: int = 0
    dateien_url: str = ""       # Teil-Update (ab 3.1): signiertes Verzeichnis programm-dateien.json ...
    dateien_sig_url: str = ""   # ... und seine Signatur programm-dateien.sig


@dataclass
class Backup:
    name: str
    version: str
    path: Path


def parse_version(text: str) -> tuple[int, ...]:
    """'0.2.10' -> (0, 2, 10). Alles nach '-' oder '+' zaehlt nicht."""
    core = re.split(r"[-+ ]", text.strip().lstrip("vV"), maxsplit=1)[0]
    return tuple(int(n) for n in re.findall(r"\d+", core)) or (0,)


def exe_flavor(path) -> str:
    """'app' fuer KI-App.exe, 'terminal' fuer KI.exe - auch wenn Windows die Datei beim
    Herunterladen umbenannt hat ('KI-App (1).exe', 'KI (2).exe')."""
    stem = re.sub(r"\s*\(\d+\)$", "", Path(str(path)).stem).strip().lower()
    return "app" if stem.endswith("app") else "terminal"


def own_exe_flavor(path) -> str:
    """Art der laufenden .exe aus ihrem Programmkopf: Windows-Programm ohne Konsole = 'app'.
    (Sicherer als der Name - bei ausgeblendeten Endungen heisst sie schnell 'KI-App.exe.exe'.)"""
    try:
        with open(path, "rb") as fh:
            head = fh.read(4096)
        pe = int.from_bytes(head[0x3C:0x40], "little")
        if head[pe:pe + 4] == b"PE\0\0":
            subsystem = int.from_bytes(head[pe + 0x5C:pe + 0x5E], "little")
            if subsystem in (2, 3):
                return "app" if subsystem == 2 else "terminal"
    except (OSError, ValueError):
        pass
    return exe_flavor(path)


def is_newer(candidate: str, current: str) -> bool:
    return parse_version(candidate) > parse_version(current)


def read_version(init_text: str) -> str | None:
    match = _VERSION_RE.search(init_text)
    return match.group(1) if match else None


def read_pflicht_ab(init_text: str) -> str:
    """Liest __pflicht_ab__ aus assistant/__init__.py (Mindest-Stand fuer ein Pflicht-Update).
    Leer, wenn der Eintrag fehlt (aeltere Staende) oder leer ist - dann wird nie etwas erzwungen."""
    match = _PFLICHT_RE.search(init_text)
    return (match.group(1).strip() if match else "")


def changelog_between(changelog: str, old: str, new: str) -> str:
    """Alle Abschnitte '## <version>' mit  old < version <= new."""
    parts = []
    for section in re.split(r"(?m)^##\s+", changelog)[1:]:
        head = section.splitlines()[0] if section.strip() else ""
        match = re.match(r"v?(\d+(?:\.\d+)*)", head.strip())
        if match and parse_version(old) < parse_version(match.group(1)) <= parse_version(new):
            parts.append("## " + section.strip())
    return "\n\n".join(parts)


def changelog_summary(changelog: str, version: str) -> str:
    """Kurz, was eine bestimmte Version gebracht hat: die fett gedruckte Titelzeile unter
    '## <version>' (sonst der erste Stichpunkt). "" wenn nichts gefunden."""
    for section in re.split(r"(?m)^##\s+", changelog or "")[1:]:
        lines = [ln for ln in section.strip().splitlines()]
        if not lines:
            continue
        head = re.match(r"v?(\d+(?:\.\d+)*)", lines[0].strip())
        if not head or parse_version(head.group(1)) != parse_version(version):
            continue
        for line in lines[1:]:
            s = line.strip()
            if not s:
                continue
            fett = re.match(r"\*\*(.+?)\*\*", s)  # fette Titelzeile des Abschnitts
            if fett:
                return fett.group(1).strip()
            if s[:2] in ("- ", "* "):
                s = s[2:].strip()
                fett = re.match(r"\*\*(.+?)\*\*", s)   # "- **Titel.** Erklaerung" -> nur der Titel
                if fett:
                    return fett.group(1).strip()
                return s.strip("*").strip()
            return s.strip("*").strip()
    return ""


def sha256_hex(daten: bytes) -> str:
    """SHA-256 als Hex - genau die Form, die in update.sig steht."""
    import hashlib

    return hashlib.sha256(daten).hexdigest()


def sig_pruefen(daten: bytes, huelle, version: str | None = None) -> tuple[bool, str]:
    """Prueft eine heruntergeladene Update-Datei gegen ihre Signatur.

    'huelle' ist der Inhalt von update.sig (dict, JSON-Text oder bytes). Gibt (ok, grund) zurueck -
    'grund' ist eine kurze, verstaendliche Meldung fuer den Fall, dass es NICHT passt.
    Geprueft wird zweierlei: der SHA-256 der Datei muss zur Angabe passen UND die Angabe muss vom
    Entwickler unterschrieben sein (RSA-3072/SHA-256). Nur die zweite Pruefung allein wuerde reichen,
    aber so faellt ein abgebrochener Download sofort mit klarer Meldung auf.
    """
    import base64

    if huelle is None:
        return False, "keine Signatur gefunden"
    try:
        if isinstance(huelle, (bytes, bytearray)):
            huelle = json.loads(bytes(huelle).decode("utf-8", "replace"))
        elif isinstance(huelle, str):
            huelle = json.loads(huelle)
    except (ValueError, UnicodeDecodeError):
        return False, "Signaturdatei ist unlesbar"
    if not isinstance(huelle, dict):
        return False, "Signaturdatei hat ein unbekanntes Format"
    if int(huelle.get("format") or SIG_FORMAT) != SIG_FORMAT:
        return False, "Signaturdatei hat eine neuere Format-Version"
    erwartet = str(huelle.get("sha256") or "").strip().lower()
    if len(erwartet) != 64:
        return False, "Signaturdatei enthaelt keinen gueltigen SHA-256"
    if version and str(huelle.get("version") or "").strip() not in ("", str(version)):
        return False, (f"Signatur gilt fuer Version {huelle.get('version')}, "
                       f"heruntergeladen wurde {version}")
    try:
        signatur = base64.b64decode(str(huelle.get("sig") or ""), validate=False)
    except (ValueError, TypeError):
        return False, "Signatur ist kein gueltiges Base64"
    # Unterschrieben ist der SHA-256 der Datei (als Text) - so ist die Signatur an genau diese Bytes gebunden.
    if not signatur_ok(erwartet.encode("ascii"), signatur):
        return False, "Signatur ist nicht vom Entwickler (oder die Datei wurde veraendert)"
    if sha256_hex(daten) != erwartet:
        return False, "SHA-256 der heruntergeladenen Datei passt nicht zur Signatur (Download beschaedigt?)"
    return True, ""


def _groesse(asset) -> int:
    try:
        return max(0, int((asset or {}).get("size") or 0))
    except (TypeError, ValueError, AttributeError):
        return 0


def _http_get(url: str, timeout: float = 15, fortschritt: Callable[[int, int], None] | None = None) -> bytes:
    """Datei holen. fortschritt(geladen, gesamt): stueckweise laden und mitzaehlen (Update-Ladebildschirm)."""
    import requests

    headers = {"User-Agent": "Selbst-lernende-KI-Updater"}
    stueckweise = fortschritt is not None
    resp = requests.get(url, headers=headers, timeout=timeout, stream=stueckweise)
    # Ein Schluessel ist nur fuer private Repos noetig - und nur dann wird er gesendet
    # (ein fuer andere Programme gesetzter GITHUB_TOKEN wuerde sonst stoeren).
    token = os.environ.get("KI_GITHUB_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token and resp.status_code in (401, 403, 404):
        resp.close()
        resp = requests.get(url, headers={**headers, "Authorization": f"Bearer {token}"}, timeout=timeout,
                            stream=stueckweise)
    resp.raise_for_status()
    if not stueckweise:
        return resp.content
    try:
        gesamt = int(resp.headers.get("Content-Length") or 0)
    except ValueError:
        gesamt = 0
    puffer = bytearray()
    fortschritt(0, gesamt)
    for stueck in resp.iter_content(1 << 18):
        if stueck:
            puffer.extend(stueck)
            fortschritt(len(puffer), gesamt)
    return bytes(puffer)


def _is_protected(rel: str) -> bool:
    parts = rel.split("/")
    # config/app-hintergrund.* (Hintergrundbild) und config/app-avatar.* (Avatar-Bild) nie anfassen.
    if rel.startswith("config/app-hintergrund.") or rel.startswith("config/app-avatar."):
        return True
    return parts[0] in _PROTECTED_DIRS or "__pycache__" in parts or rel in _PROTECTED_FILES or rel.endswith(".pyc")


def program_files(folder: Path) -> set[str]:
    """Alle Programmdateien (relativ, mit '/'), ohne Daten und Einstellungen."""
    files: set[str] = set()
    if not folder.is_dir():
        return files
    for path in folder.rglob("*"):
        if path.is_file():
            rel = path.relative_to(folder).as_posix()
            if not _is_protected(rel):
                files.add(rel)
    return files


def inhalt_hash(root: Path) -> bytes:
    """Deterministische Kennung des PROGRAMM-INHALTS eines Update-Standes - unabhaengig vom Zip-Container.

    Der GitHub-Zipball ist NICHT byte-genau vorhersagbar (GitHub packt den obersten Ordner mit
    Commit-Kuerzel), der Inhalt schon. Darum signiert der Entwickler Quellcode-Updates ueber diesen
    Inhalts-Hash (update_signieren.py --art inhalt) und der Updater prueft dagegen. MUSS Byte fuer Byte
    zu packaging/update_signieren.py._inhalt_hash passen - ein Test in test_update_signieren.py wacht
    darueber (sonst wuerde die Signaturpruefung von Quellcode-Updates stillschweigend fehlschlagen).

    Genau die Dateien, die ein Update einspielt: alles unter assistant/, tests/, packaging/ plus die
    Dateien im Wurzelverzeichnis mit Code-/Text-Endung - sortiert, je Datei 'pfad<TAB>sha256'.
    """
    import hashlib

    ordner = ("assistant", "tests", "packaging")
    zeilen = []
    for ordner_name in ordner:
        basis = root / ordner_name
        if not basis.is_dir():
            continue
        for datei in basis.rglob("*"):
            if datei.is_file() and "__pycache__" not in datei.parts and datei.suffix != ".pyc":
                rel = datei.relative_to(root).as_posix()
                zeilen.append(f"{rel}\t{hashlib.sha256(datei.read_bytes()).hexdigest()}")
    for datei in root.iterdir():
        if datei.is_file() and datei.suffix in (".py", ".txt", ".md", ".toml", ".bat", ".sh", ".spec"):
            zeilen.append(f"{datei.name}\t{hashlib.sha256(datei.read_bytes()).hexdigest()}")
    zeilen.sort()
    return ("\n".join(zeilen) + "\n").encode("utf-8")


class Updater:
    def __init__(
        self,
        settings,
        root: Path,
        fetch: Fetch = _http_get,
        current_version: str = __version__,
        frozen: bool | None = None,
        exe_path: Path | None = None,
        run: Callable[..., subprocess.CompletedProcess] = subprocess.run,
        now: Callable[[], datetime] = datetime.now,
        inplace: bool | None = None,
        ordner: bool | None = None,
        programm_wurzel: Path | None = None,
        bereich_holen: Callable | None = None,
    ):
        self.settings = settings
        self.root = Path(root)
        self.fetch = fetch
        self.current = current_version
        self.frozen = getattr(sys, "frozen", False) if frozen is None else frozen
        # Ordner-Installation: aktualisiert wird das PROGRAMM (Zip in den Programmordner); die Datei, die
        # man startet (und die ggf. ersetzt wird), ist der Starter - nie die versionierte exe im Programmordner.
        self.ordner = O.laeuft_als_programm() if ordner is None else bool(ordner)
        self.programm_wurzel = Path(programm_wurzel) if programm_wurzel is not None else O.programm_wurzel()
        # Teil-Update: Abschnitte des Programm-Zips per HTTP-Range (url, start, ende, timeout) -> (daten, endadresse);
        # None = echtes HTTP (programm_delta._http_bereich). Austauschbar fuer Tests.
        self.bereich_holen = bereich_holen
        self.zuletzt_geladen: int | None = None   # Bytes des letzten Programm-Updates (Teil-Update) - fuer Meldungen
        self.exe_path = Path(exe_path or O.starter_exe())
        if self.exe_path.suffix.lower() == ".alt":
            proper = self.exe_path.with_suffix("")  # laeuft als .alt: Updates gehen an die .exe
            if proper.is_file() or not self.exe_path.exists():
                self.exe_path = proper
        # Windows: neue .exe beim Neustart IN die bestehende Datei schreiben (Verknuepfungen
        # bleiben gueltig, siehe austausch.py). Sonst (Tests, andere Systeme): gleich ersetzen.
        self.inplace = sys.platform == "win32" if inplace is None else bool(inplace)
        self.pending_exe: Path | None = None
        self.current_before_install = current_version
        self._paused_before = False  # Stand von automatik_pausiert vor install()/restore()
        self._target_version: str | None = None  # welche neue Version gerade eingesetzt wird
        self._retry_hint = "/update"  # womit man es nach einem Fehlschlag nochmal versucht
        self.run = run
        self.now = now
        self.state_path = self.root / "data" / "update.json"
        self.last_error: str | None = None
        # Update-Ladebildschirm: on_fortschritt(stand) bekommt waehrend install() laufend Schritt, Bytes und Restzeit
        # (assistant/update_fortschritt.py). None = keine Anzeige (Terminal, Tests).
        self.on_fortschritt: Callable[[dict], None] | None = None
        self.fortschritt = None

    # -- Zustand ------------------------------------------------------------
    @property
    def enabled(self) -> bool:
        return (self.settings.modus or "").strip().lower() in ("automatisch", "fragen")

    @property
    def automatic(self) -> bool:
        return (self.settings.modus or "").strip().lower() == "automatisch"

    def _state(self) -> dict:
        try:
            return json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save_state(self, **changes) -> None:
        state = self._state()
        state.update(changes)
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")

    @property
    def is_git_checkout(self) -> bool:
        return not self.frozen and (self.root / ".git").exists()

    @property
    def paused(self) -> bool:
        """Nach /zurueck: keine automatischen Updates, bis du /update eingibst."""
        return bool(self._state().get("automatik_pausiert"))

    def due(self) -> bool:
        """Ist es Zeit fuer die regelmaessige Pruefung?"""
        if not self.enabled:
            return False
        last = self._state().get("letzte_pruefung")
        if not last:
            return True
        try:
            last_dt = datetime.fromisoformat(last)
        except ValueError:
            return True
        hours = max(1, int(self.settings.pruefen_alle_stunden or 24))
        return self.now() - last_dt >= timedelta(hours=hours)

    # -- Pruefen ------------------------------------------------------------
    def check(self) -> UpdateInfo | None:
        """Schaut nach einer neueren Version. Netzwerkfehler -> None (still)."""
        self.last_error = None
        self.last_seen = None
        try:
            info = self._check_exe() if self.frozen else self._check_source()
        except Exception as exc:  # noqa: BLE001 - offline, Repo weg, ...
            logger.info("Update-Pruefung nicht moeglich: %s", exc)
            self.last_error = friendly_check_error(exc)
            return None
        latest = info.new if info else (self.last_seen or self.current)
        self._save_state(letzte_pruefung=self.now().isoformat(timespec="seconds"), neueste=latest)
        return info

    def status(self) -> dict:
        """Fuer die Anzeige 'auf dem neuesten Stand?' -> state: aktuell | neu | unbekannt | aus."""
        data = self._state()
        checked, latest = data.get("letzte_pruefung"), data.get("neueste")
        if latest and is_newer(str(latest), self.current):
            state = "neu"  # auch bei ausgeschalteten automatischen Updates zeigen, was es gibt
        elif not self.enabled:
            state = "aus"
        elif checked:
            state = "aktuell"  # gespeichert wird nur nach erfolgreicher Pruefung
        else:
            state = "unbekannt"
        return {"state": state, "current": self.current, "latest": latest or None, "checked": checked,
                "error": getattr(self, "last_error", None)}

    def _ref(self) -> str:
        ref = (self.settings.branch or "").strip()
        if not ref:
            return ""
        # Kein Pfad-Ausbruch ueber den Branch: sonst zeigt z.B. "../../../fremd/evil/zipball" in der
        # raw-URL auf ein fremdes Repo. Nur harmlose Branch-Zeichen, kein '..'-Segment.
        if ".." in ref.split("/") or not re.match(r"^[A-Za-z0-9._/-]+$", ref):
            logger.warning("update.branch ist ungueltig (%s) - ignoriert, nutze den Standard-Branch", ref)
            return ""
        return ref

    def _privat(self) -> tuple[str, str] | None:
        """Quellcode liegt seit 0.44 in einem privaten Repo: mit NOVA_UPDATE_TOKEN (nur Lesen) bekommen eigene
        Quellcode-Installationen (Cloud, Termux, PC) weiter Updates. Ohne Token: der oeffentliche Kanal."""
        token = os.environ.get("NOVA_UPDATE_TOKEN", "").strip()
        if not token:
            return None
        override = os.environ.get("NOVA_QUELLE_REPO", "").strip()
        if override and not _quelle_vertraut(override):   # umgebogene Quelle ignorieren
            logger.warning("NOVA_QUELLE_REPO zeigt auf eine fremde Quelle (%s) - ignoriert, nutze %s",
                           override, QUELLE_REPO)
            override = ""
        return (override or QUELLE_REPO), token

    def _sichere_repo(self) -> str:
        """Die Update-Quelle aus der Config - aber nur, wenn sie dem vertrauten Konto gehoert;
        sonst Rueckfall auf die offizielle oeffentliche Quelle (Quelle-Pinning)."""
        repo = (self.settings.repo or "").strip()
        if _quelle_vertraut(repo):
            return repo
        if repo:
            logger.warning("update.repo zeigt auf eine fremde Quelle (%s) - ignoriert, nutze %s",
                           repo, OEFFENTLICHES_REPO)
        return OEFFENTLICHES_REPO

    def _ist_pflicht(self, pflicht_ab: str) -> bool:
        """Pflicht-Update? Nur wenn ein Mindest-Stand veroeffentlicht ist UND die installierte
        Version darunter liegt. Leerer Mindest-Stand (aeltere Releases) -> nie erzwungen."""
        return bool(pflicht_ab) and is_newer(pflicht_ab, self.current)

    def _check_source(self) -> UpdateInfo | None:
        privat = self._privat()
        if privat is not None:
            return self._check_source_privat(*privat)
        repo = self._sichere_repo()
        ref = self._ref() or "HEAD"  # HEAD = Standard-Branch
        base = f"https://raw.githubusercontent.com/{repo}/{quote(ref, safe='/')}/"
        init_text = self.fetch(base + "assistant/__init__.py", timeout=8).decode("utf-8", "replace")
        remote = read_version(init_text)
        self.last_seen = remote
        if not remote or not is_newer(remote, self.current):
            return None
        try:
            changelog = self.fetch(base + "CHANGELOG.md", timeout=8).decode("utf-8", "replace")
        except Exception:  # noqa: BLE001
            changelog = ""
        zip_ref = f"/{quote(self._ref(), safe='/')}" if self._ref() else ""
        return UpdateInfo(
            current=self.current,
            new=remote,
            notes=changelog_between(changelog, self.current, remote),
            download_url=f"https://api.github.com/repos/{repo}/zipball{zip_ref}",
            kind="quelle",
            pflicht=self._ist_pflicht(read_pflicht_ab(init_text)),
        )

    def _check_source_privat(self, repo: str, token: str) -> UpdateInfo | None:
        ref = self._ref()
        suffix = f"?ref={quote(ref, safe='')}" if ref else ""
        api = f"https://api.github.com/repos/{repo}"
        init_text = _github_holen(f"{api}/contents/assistant/__init__.py{suffix}", token, 10).decode("utf-8", "replace")
        remote = read_version(init_text)
        self.last_seen = remote
        if not remote or not is_newer(remote, self.current):
            return None
        try:
            changelog = _github_holen(f"{api}/contents/CHANGELOG.md{suffix}", token, 10).decode("utf-8", "replace")
        except Exception:  # noqa: BLE001
            changelog = ""
        zip_ref = f"/{quote(ref, safe='/')}" if ref else ""
        return UpdateInfo(current=self.current, new=remote, notes=changelog_between(changelog, self.current, remote),
                          download_url=f"token:{api}/zipball{zip_ref}", kind="quelle",
                          pflicht=self._ist_pflicht(read_pflicht_ab(init_text)))

    def _check_exe(self) -> UpdateInfo | None:
        repo = self._sichere_repo()
        release = json.loads(self.fetch(f"https://api.github.com/repos/{repo}/releases/latest", timeout=8))
        remote = str(release.get("tag_name", "")).lstrip("vV")
        self.last_seen = remote
        if not remote or not is_newer(remote, self.current):
            return None
        assets = release.get("assets", [])
        # Jedes Programm holt sich SEINE Datei (KI.exe bzw. KI-App.exe) - auch wenn es lokal
        # "KI-App (1).exe" heisst. Ersetzt wird immer die eigene Datei (Name bleibt).
        flavor = own_exe_flavor(self.exe_path)
        asset = next((a for a in assets if str(a.get("name", "")).lower().endswith(".exe")
                      and exe_flavor(a.get("name", "")) == flavor), None)
        if asset is None:
            return None
        namen = {str(a.get("name", "")): a for a in assets}
        programm, programm_sig = namen.get(O.ZIP_NAME), namen.get(O.SIG_NAME)
        dateien, dateien_sig = namen.get(D.DATEIEN_NAME), namen.get(D.DATEIEN_SIG)
        klein = {k.lower(): a for k, a in namen.items()}
        wunsch = SIG_TERMINAL_DATEIEN if flavor == "terminal" else SIG_DATEIEN
        sig_asset = next((klein[n] for n in wunsch if n in klein), None)
        notes = release.get("body") or ""
        tag = quote(str(release.get("tag_name")), safe="")
        try:  # alle uebersprungenen Versionen erklaeren, nicht nur die neueste
            changelog = self.fetch(f"https://raw.githubusercontent.com/{repo}/{tag}/CHANGELOG.md", timeout=8)
            notes = changelog_between(changelog.decode("utf-8", "replace"), self.current, remote) or notes
        except Exception:  # noqa: BLE001
            pass
        pflicht_ab = ""
        try:  # Mindest-Stand fuer ein Pflicht-Update aus __init__.py der neuen Version
            init_text = self.fetch(f"https://raw.githubusercontent.com/{repo}/{tag}/assistant/__init__.py",
                                   timeout=8).decode("utf-8", "replace")
            pflicht_ab = read_pflicht_ab(init_text)
        except Exception:  # noqa: BLE001 - nicht erreichbar -> kein Zwang (sicherer Standard)
            pass
        return UpdateInfo(
            current=self.current,
            new=remote,
            notes=notes,
            download_url=asset["browser_download_url"],
            kind="exe",
            pflicht=self._ist_pflicht(pflicht_ab),
            programm_url=str((programm or {}).get("browser_download_url") or ""),
            programm_sig_url=str((programm_sig or {}).get("browser_download_url") or ""),
            signatur_url=str((sig_asset or {}).get("browser_download_url") or ""),
            download_groesse=_groesse(asset),
            programm_groesse=_groesse(programm),
            dateien_url=str((dateien or {}).get("browser_download_url") or ""),
            dateien_sig_url=str((dateien_sig or {}).get("browser_download_url") or ""),
        )

    # -- Signatur -----------------------------------------------------------
    @property
    def signatur_pflicht(self) -> bool:
        """Signaturpruefung aktiv? Standard JA. Nur ein ausdrueckliches "signatur_aus": true in
        data/update.json schaltet sie ab (Notfall - der Entwickler weiss, was er tut)."""
        return not bool(self._state().get("signatur_aus"))

    def _signatur_holen(self, info: UpdateInfo) -> object:
        """Holt update.sig zu genau dieser Version. None = nirgends gefunden."""
        if info.signatur is not None:          # schon beim Pruefen mitgekommen (z.B. Release-Asset)
            return info.signatur
        if info.kind == "exe":
            # Neben der .exe als Release-Asset - aus GENAU DEM Release dieser Version. Frueher kam sie immer aus
            # "dem neuesten" Release: war seit dem Pruefen eine neuere Version erschienen, passte die Signatur nicht
            # mehr ("Signatur gilt fuer Version 1.191.0, heruntergeladen wurde 1.186.0" - Owner, 17.12.2026).
            # Die zur laufenden Fassung passende Signatur: KI.exe -> update-terminal.sig, KI-App.exe -> update.sig.
            if info.signatur_url:
                try:
                    return self.fetch(info.signatur_url, timeout=15)
                except Exception:  # noqa: BLE001 - unten ueber das Release dieser Version
                    pass
            wunsch = SIG_TERMINAL_DATEIEN if own_exe_flavor(self.exe_path) == "terminal" else SIG_DATEIEN
            repo = self._sichere_repo()
            for tag in (f"v{info.new}", info.new):
                try:
                    release = json.loads(self.fetch(
                        f"https://api.github.com/repos/{repo}/releases/tags/{quote(tag, safe='')}", timeout=8))
                except Exception:  # noqa: BLE001 - offline/kein solches Release: naechste Schreibweise
                    continue
                namen = {str(a.get("name", "")).lower(): a for a in release.get("assets", [])}
                for name in wunsch:
                    asset = namen.get(name)
                    if asset:
                        try:
                            return self.fetch(asset["browser_download_url"], timeout=15)
                        except Exception:  # noqa: BLE001
                            continue
            return None
        repo = self._sichere_repo()
        privat = self._privat()
        if privat is not None:
            repo = privat[0]
        ref = self._ref() or "HEAD"
        for name in SIG_DATEIEN:
            try:
                return self.fetch(f"https://raw.githubusercontent.com/{repo}/{quote(ref, safe='/')}/{name}",
                                  timeout=8)
            except Exception:  # noqa: BLE001 - 404: naechste Form probieren
                continue
        return None

    def _signatur_erzwingen(self, daten: bytes, info: UpdateInfo) -> None:
        """Bricht ab, wenn die Datei nicht signiert ist. Wird VOR jedem Eingriff ins Programm gerufen."""
        if not self.signatur_pflicht:
            logger.warning("Update-Signaturpruefung ist abgeschaltet (data/update.json: signatur_aus) - "
                           "es wird ungeprueft installiert.")
            return
        huelle = self._signatur_holen(info)
        ok, grund = sig_pruefen(daten, huelle, info.new)
        if not ok:
            raise UpdateError(
                f"Update abgebrochen: {grund}. Es wurde nichts geaendert. "
                "(Diese Nova prueft Updates kryptografisch - ein untergeschobenes Update kommt so nicht durch.)"
            )

    # -- Installieren -------------------------------------------------------
    def install(self, info: UpdateInfo, say: Callable[[str], None] = print) -> str:
        self.current_before_install = self.current
        self._paused_before = self.paused
        self._retry_hint = "/update"
        self._target_version = info.new
        self._fortschritt_start(info)
        try:
            if info.kind == "exe":
                message = self._install_exe(info, say)
            else:
                message = self._install_source(info, say)
        except BaseException as exc:
            if self.fortschritt is not None:
                self.fortschritt.fehlgeschlagen(str(exc) or type(exc).__name__)
                self.fortschritt = None
            raise
        self._phase("neustart")          # alles drin - jetzt fehlt nur noch der Neustart
        self._zeiten_merken()
        state = self._state()
        state.pop("fehlgeschlagen_version", None)  # neuer Versuch - scheitert er, merkt sie es neu
        state.update(automatik_pausiert=False, installiert=info.new)
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
        self.current = info.new  # falls ohne Neustart weitergemacht wird (z.B. /zurueck)
        self._prune()
        return message

    # -- Update-Ladebildschirm -----------------------------------------------------------------------------------
    def _fortschritt_start(self, info: UpdateInfo, ganz: bool = False) -> None:
        if self.on_fortschritt is None:
            self.fortschritt = None
            return
        from .update_fortschritt import Fortschritt

        if info.kind == "exe" and self.ordner and info.programm_url and info.dateien_url and not ganz:
            gesamt = 0      # Teil-Update: wie viel zu laden ist, steht erst nach dem Vergleich fest
        elif info.kind == "exe" and self.ordner and info.programm_url:
            gesamt = int(info.programm_groesse or 0) + int(info.download_groesse or 0)
        else:
            gesamt = int(info.download_groesse or 0)
        self.fortschritt = Fortschritt(self.on_fortschritt, self.current, info.new, gesamt,
                                       zeiten=self._state().get("dauer"))
        mb = 1024 * 1024
        if info.kind == "exe" and self.ordner and info.programm_url:
            self.fortschritt.entpacken_mb = int(info.programm_groesse or 0) / mb or 220.0
        elif info.kind == "exe":
            self.fortschritt.entpacken_mb = 0.0           # einzelne .exe: nichts zu entpacken
        else:
            self.fortschritt.entpacken_mb = int(info.download_groesse or 0) / mb or 20.0
        self.fortschritt._senden(erzwingen=True)

    def _phase(self, phase: str) -> None:
        if self.fortschritt is not None:
            self.fortschritt.phase_setzen(phase)

    def _laden(self, url: str, timeout: float, datei: str) -> bytes:
        """Wie fetch - mit Fortschritt, wenn der Ladebildschirm zuschaut (und der Abrufweg es kann)."""
        f = self.fortschritt
        if f is None:
            return self.fetch(url, timeout=timeout)
        import inspect

        try:
            kann = "fortschritt" in inspect.signature(self.fetch).parameters
        except (TypeError, ValueError):
            kann = False
        if kann:
            return self.fetch(url, timeout=timeout, fortschritt=lambda g, t: f.bytes(datei, g, t))
        daten = self.fetch(url, timeout=timeout)
        f.bytes(datei, len(daten), len(daten))
        return daten

    def _zeiten_merken(self) -> None:
        """Was dieses Update gedauert hat - die naechste Restzeit-Schaetzung wird damit genauer."""
        f = self.fortschritt
        if f is None or not f.gemessen:
            return
        from .update_fortschritt import mitteln

        try:
            dauer = dict(self._state().get("dauer") or {})
            for k, v in f.gemessen.items():
                dauer[k] = mitteln(dauer.get(k), v)
            self._save_state(dauer=dauer)
        except Exception as exc:  # noqa: BLE001 - nur fuer die Schaetzung
            logger.info("Update-Dauer nicht gespeichert: %s", exc)

    def neustart_merken(self) -> None:
        """Kurz vor dem Neustart nach einem Update: Zeit merken - die neue Version misst, wie lange es gedauert hat."""
        if not self._target_version:
            return
        try:
            self._save_state(neustart_beginn=time.time(), neustart_ziel=self._target_version)
        except Exception:  # noqa: BLE001
            pass

    def neustart_messen(self) -> float | None:
        """Beim ersten Start der neuen Version: wie lange der Neustart dauerte (Sekunden) - einmalig; merkt es
        sich fuer die naechste Restzeit-Schaetzung. None = es gab keinen Update-Neustart."""
        state = self._state()
        beginn, ziel = state.get("neustart_beginn"), state.get("neustart_ziel")
        if beginn is None:
            return None
        state.pop("neustart_beginn", None)
        state.pop("neustart_ziel", None)
        dauer = None
        try:
            sekunden = time.time() - float(beginn)
            if ziel == self.current and 0 < sekunden < 900:
                from .update_fortschritt import mitteln

                dauer = round(sekunden, 1)
                zeiten = dict(state.get("dauer") or {})
                zeiten["neustart_s"] = mitteln(zeiten.get("neustart_s"), sekunden)
                state["dauer"] = zeiten
        except (TypeError, ValueError):
            pass
        try:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            self.state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass
        return dauer

    def _install_source(self, info: UpdateInfo, say: Callable[[str], None]) -> str:
        if (self.root / ".git").exists():
            raise UpdateError(
                "Dieser Ordner ist ein Git-Checkout - bitte mit 'git pull' aktualisieren."
            )
        say(f"Lade Version {info.new} herunter …")
        if info.download_url.startswith("token:"):
            privat = self._privat()
            if privat is None:
                raise UpdateError("Fuer dieses Update fehlt NOVA_UPDATE_TOKEN.")
            data = _github_holen(info.download_url[len("token:"):], privat[1], 180)
        else:
            data = self._laden(info.download_url, 180, "quelle")
        self._phase("entpacken")
        with tempfile.TemporaryDirectory() as tmp:
            new_root = _extract_zip(data, Path(tmp))   # Zip-Slip-Schutz greift hier, vor allem anderen
            new_version = read_version(
                (new_root / "assistant" / "__init__.py").read_text(encoding="utf-8", errors="replace")
            )
            if not new_version or not is_newer(new_version, self.current):
                raise UpdateError("Die heruntergeladene Version ist nicht neuer - nichts geaendert.")
            # Schutz: ein Stand ohne Programmcode (z.B. der reine Update-Kanal) darf nie die Dateien hier loeschen.
            neu_code = [p for p in program_files(new_root) if p.startswith("assistant/") and p.endswith(".py")]
            alt_code = [p for p in program_files(self.root) if p.startswith("assistant/") and p.endswith(".py")]
            if len(neu_code) <= 1 < len(alt_code):
                raise UpdateError("Dieses Update enthaelt keinen vollstaendigen Programmcode - nichts geaendert. "
                                  "(Der Quellcode ist privat; Updates fuer Quellcode-Installationen brauchen "
                                  "NOVA_UPDATE_TOKEN - sonst die KI.exe bzw. die Cloud nutzen.)")
            # Signatur gegen den INHALT des Updates pruefen (der GitHub-Zipball ist nicht byte-genau
            # vorhersagbar, der Inhalt schon) - immer noch BEVOR etwas an der Installation veraendert wird.
            # Nur das Entpacken in einen Temp-Ordner (oben, mit Zip-Slip-Schutz) geht voraus.
            self._signatur_erzwingen(inhalt_hash(new_root), info)
            backup = self._backup_source(program_files(new_root))
            say(f"Alte Version {self.current} gesichert in {backup.relative_to(self.root).as_posix()}/")
            old_requirements = _read_bytes(self.root / "requirements.txt")
            self._replace_or_rollback(new_root, backup)
            if _read_bytes(self.root / "requirements.txt") != old_requirements:
                self._pip_install(say)
        return f"Version {new_version} ist installiert."

    def _install_programm(self, info: UpdateInfo, say: Callable[[str], None]) -> str:
        """Ordner-Installation: das neue Programm in einen eigenen Programmordner bringen und den Zeiger
        (data/programm.json) umstellen. Den Starter nur ersetzen, wenn das Release einen ANDEREN hat (selten).
        Ab 3.1 zuerst als Teil-Update (programm_delta: nur Geaendertes laden, Owner-Wunsch 25.12.2026); geht das
        nicht, wie bisher das ganze signierte Zip. Alles wird VOR dem ersten Eingriff geprueft - bei einem Fehler
        bleibt alles, wie es war."""
        ergebnis = None
        self.zuletzt_geladen = None
        if info.dateien_url and info.dateien_sig_url and info.programm_url:
            try:
                ergebnis = self._programm_teilweise(info, say)
            except UpdateError:
                raise                     # Sicherheitsfehler (z.B. Starter-Signatur): nicht auf anderem Weg weiter
            except Exception as exc:  # noqa: BLE001 - alles andere: ganzes Zip (es ist noch nichts veraendert)
                logger.warning("Teil-Update ging nicht (%s) - lade das ganze Programm.", exc)
                say(f"Nur die \u00c4nderungen zu laden ging nicht ({exc}) \u2013 ich lade das ganze Programm.")
                if self.fortschritt is not None:
                    self._fortschritt_start(info, ganz=True)   # Anzeige von vorn: jetzt kommt das ganze Zip
        ziel, neuer_starter = ergebnis if ergebnis is not None else self._programm_ganz(info, say)
        O.zeiger_setzen(self.root, info.new)
        say(f"Nova {info.new} liegt in {ziel}")
        if neuer_starter is not None:
            new_exe = self.exe_path.with_name(self.exe_path.name + ".neu")
            new_exe.write_bytes(neuer_starter)
            self._swap_exe(new_exe)
        return f"Nova {info.new} ist installiert - sie startet beim Neustart."

    def _programm_ganz(self, info: UpdateInfo, say: Callable[[str], None]) -> tuple[Path, bytes | None]:
        """Der bisherige Weg: das ganze signierte Programm-Zip laden, pruefen und entpacken."""
        say(f"Lade Nova {info.new} herunter \u2026")
        data = self._laden(info.programm_url, 900, "programm")
        neuer_starter_roh = None
        try:   # den (kleinen) Starter gleich mitladen - dann laeuft die Anzeige "Herunterladen" in einem Stueck
            neuer_starter_roh = self._laden(info.download_url, 300, "starter") if info.download_url else b""
        except Exception as exc:  # noqa: BLE001 - ohne neuen Starter laeuft das neue Programm genauso
            logger.warning("Starter nicht geladen: %s", exc)
        self._phase("pruefen")
        if self.signatur_pflicht:
            try:
                huelle = self.fetch(info.programm_sig_url, timeout=30) if info.programm_sig_url else None
            except Exception:  # noqa: BLE001 - nicht erreichbar = keine Signatur
                huelle = None
            ok, grund = O.sig_pruefen(data, huelle, info.new) if huelle is not None else (False, "keine Signatur gefunden")
            if not ok:
                raise UpdateError(f"Update abgebrochen: {grund}. Es wurde nichts geaendert. (Diese Nova prueft "
                                  "Updates kryptografisch - ein untergeschobenes Update kommt so nicht durch.)")
        else:
            logger.warning("Update-Signaturpruefung ist abgeschaltet (data/update.json: signatur_aus).")
        neuer_starter = self._starter_pruefen(neuer_starter_roh, info)
        say(f"Entpacke Nova {info.new} \u2026")
        self._phase("entpacken")
        f = self.fortschritt
        try:
            ziel = O.entpacken(data, info.new, self.programm_wurzel,
                               fortschritt=(f.entpacken_anteil if f is not None else None))
        except (OSError, ValueError) as exc:
            raise UpdateError(f"Das neue Programm liess sich nicht entpacken ({exc}) - die bisherige Version "
                              "bleibt.") from exc
        return ziel, neuer_starter

    def _starter_pruefen(self, roh: bytes | None, info: UpdateInfo) -> bytes | None:
        """Den geladenen Starter nur nehmen, wenn er sich wirklich geaendert hat und die Signatur stimmt
        (gleiche Pruefung wie frueher die exe). Signatur falsch -> UpdateError; sonst ohne neuen Starter weiter."""
        try:
            kandidat = roh or b""
            if kandidat[:2] == b"MZ" and self.exe_path.is_file() and \
                    O.sha256_datei(kandidat) != O.sha256_datei(self.exe_path):
                self._signatur_erzwingen(kandidat, info)
                return kandidat
        except UpdateError:
            raise
        except Exception as exc:  # noqa: BLE001 - ohne neuen Starter laeuft das neue Programm genauso
            logger.warning("Starter nicht aktualisiert: %s", exc)
        return None

    def _programm_alt(self, neu: str) -> Path | None:
        """Der installierte Programmordner, mit dem das Teil-Update vergleicht (der laufende, sonst der neueste)."""
        kandidaten = [self.current, O.zeiger_lesen(self.root)] + O.installierte(self.programm_wurzel)
        for v in kandidaten:
            if v and v != neu and O._ist_versionsname(v) and O.ist_fertig(self.programm_wurzel / v):
                return self.programm_wurzel / v
        return None

    def _starter_gleich(self, info: UpdateInfo, verzeichnis: dict) -> bool:
        """Steht im signierten Verzeichnis, dass der Starter dieses Releases genau unser Starter ist? Dann muss er
        gar nicht erst geladen werden."""
        name = unquote(Path(urlparse(info.download_url or "").path).name)
        soll = str((verzeichnis.get("starter") or {}).get(name) or "")
        try:
            return bool(soll) and self.exe_path.is_file() and O.sha256_datei(self.exe_path) == soll
        except OSError:
            return False

    def _programm_teilweise(self, info: UpdateInfo, say: Callable[[str], None]) -> tuple[Path, bytes | None]:
        """Teil-Update: signiertes Verzeichnis holen, mit dem installierten Programmordner vergleichen, nur
        Geaendertes per HTTP-Range laden (assistant/programm_delta.py). Jeder Fehler ausser UpdateError -> der
        Aufrufer nimmt das ganze Zip."""
        alt = self._programm_alt(info.new)
        if alt is None:
            raise D.TeilFehler("kein installierter Programmordner zum Vergleichen")
        roh = self.fetch(info.dateien_url, timeout=60)
        huelle = self.fetch(info.dateien_sig_url, timeout=30)
        verzeichnis = D.verzeichnis_lesen(roh, huelle, info.new)
        f = self.fortschritt
        if f is not None:
            f.laden_messen = False                      # Vergleichen gehoert nicht ins gemessene Ladetempo
            f.gesamt_erwartet = 0                       # Groesse erst nach dem Vergleich bekannt (nicht ~245 MB zeigen)
        tmp = self.programm_wurzel / f"{info.new}.neu-{os.getpid()}"
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        lader = D.BereichLader(info.programm_url, holen=self.bereich_holen)
        starter_bytes = [0]

        def melde(geladen: int, gesamt: int) -> None:
            f.gesamt_erwartet = gesamt + starter_bytes[0]   # die Schaetzung wird beim Bauen genauer
            f.bytes("programm", geladen, gesamt)

        teil = D.Teilupdate(verzeichnis, alt, tmp, lader, melde_bytes=melde if f is not None else None,
                            melde_kopieren=(f.entpacken_anteil if f is not None else None))
        try:
            say(f"Vergleiche Nova {info.new} mit der installierten Version \u2026")
            teil.vergleichen()
            geschaetzt = teil.planen()
            starter_laden = bool(info.download_url) and not self._starter_gleich(info, verzeichnis)
            starter_bytes[0] = int(info.download_groesse or 0) if starter_laden else 0
            if f is not None:
                melde(0, geschaetzt)
            mb = 1024 * 1024
            say(f"Lade nur die \u00c4nderungen: {max(0.1, geschaetzt / mb):.1f} MB statt "
                f"{int(verzeichnis['zip']['groesse']) // mb} MB \u2026")
            teil.bauen()
            neuer_starter_roh = None
            if starter_laden:
                try:
                    neuer_starter_roh = self._laden(info.download_url, 300, "starter")
                except Exception as exc:  # noqa: BLE001 - ohne neuen Starter laeuft das neue Programm genauso
                    logger.warning("Starter nicht geladen: %s", exc)
            self._phase("pruefen")                      # jede gebaute Datei ist schon gegen das Verzeichnis geprueft
            neuer_starter = self._starter_pruefen(neuer_starter_roh, info)
            say(f"Setze Nova {info.new} zusammen \u2026")
            self._phase("entpacken")
            teil.kopieren()
            ziel = O.fertig_machen(tmp, info.new, self.programm_wurzel)
        finally:
            teil.schliessen()
            shutil.rmtree(tmp, ignore_errors=True)
        self.zuletzt_geladen = teil.geladen
        logger.info("Teil-Update %s: %d Bytes geladen (%d Abrufe), %d Dateien gleich, %d geaendert", info.new,
                    teil.geladen, lader.abrufe, len(teil.gleich), len(teil.ganz) + len(teil.block))
        return ziel, neuer_starter

    def _install_exe(self, info: UpdateInfo, say: Callable[[str], None]) -> str:
        if self.ordner and info.programm_url:
            return self._install_programm(info, say)
        exe = self.exe_path
        say(f"Lade KI.exe {info.new} herunter …")
        data = self._laden(info.download_url, 600, "exe")
        self._phase("pruefen")
        self._signatur_erzwingen(data, info)      # kryptografisch pruefen, BEVOR etwas ersetzt wird
        if not data.startswith(b"MZ") or len(data) < 1_000_000:
            raise UpdateError("Die heruntergeladene Datei ist keine gueltige KI.exe - nichts geaendert.")
        new_exe = exe.with_name(exe.name + ".neu")
        new_exe.write_bytes(data)
        backup = self._swap_exe(new_exe)
        say(f"Alte Version {self.current} gesichert in {backup.relative_to(self.root).as_posix()}/")
        if self.pending_exe is not None:
            return f"{exe.name} {info.new} ist bereit - sie wird beim Neustart eingesetzt."
        return f"KI.exe {info.new} ist installiert."

    def _swap_exe(self, new_exe: Path) -> Path:
        """Die laufende .exe als KOPIE sichern und die neue einsetzen.

        Windows: Eine laufende .exe darf man nicht ueberschreiben. Die neue Version wird
        deshalb erst beim Neustart von einem Helfer IN dieselbe Datei geschrieben
        (austausch.py) - so bleibt sie fuer Windows dieselbe Datei und Verknuepfungen auf dem
        Desktop oder in der Taskleiste zeigen weiter auf die richtige Version (frueher wanderten
        sie mit der alten Datei in den Sicherungsordner). Anderswo: gleich ersetzen.
        """
        exe = self.exe_path
        try:  # z.B. vom Virenscanner gleich in Quarantaene genommen?
            ok = new_exe.is_file() and new_exe.read_bytes()[:2] == b"MZ"
        except OSError:
            ok = False
        if not ok:
            raise UpdateError("Die neue Version ist nicht mehr da (Virenscanner?) - die bisherige bleibt.")
        latest = self.backups()[:1]
        if latest and latest[0].version == self.current and (latest[0].path / exe.name).is_file():
            backup = latest[0].path  # dieselbe Version ist schon gesichert (z.B. zweiter Versuch)
        else:
            backup = self._new_backup_dir(self.current)
            try:
                shutil.copy2(exe, backup / exe.name)
            except OSError as exc:
                shutil.rmtree(backup, ignore_errors=True)
                raise UpdateError(f"Die alte Version liess sich nicht sichern ({exc}) - nichts geaendert.") from exc
        if self.inplace:
            self.pending_exe = new_exe
            return backup
        try:
            _retry(lambda: os.replace(new_exe, exe))
        except OSError as exc:
            shutil.rmtree(backup, ignore_errors=True)
            raise UpdateError(f"Die neue KI.exe konnte nicht eingesetzt werden ({exc}) - alte Version bleibt.") from exc
        return backup

    def take_install_failure(self) -> str | None:
        """Hat der Update-Helfer die neue Version nicht einsetzen koennen? Meldung (einmalig).
        Die Version merkt sie sich: die wird dann nicht wieder von selbst installiert (sonst
        Endlosschleife aus Download, Neustart, Fehlschlag) - /update versucht es erneut."""
        state = self._state()
        message = state.pop("einspielen_fehlgeschlagen", None)
        failed_exe = state.pop("fehlgeschlagen_exe", None)
        if message:
            tried = state.get("installiert")
            ours = not failed_exe or str(failed_exe).lower() == self.exe_path.name.lower()
            if ours and tried and is_newer(str(tried), self.current):
                state["fehlgeschlagen_version"] = str(tried)
            elif ours and tried and is_newer(self.current, str(tried)):
                # /zurueck auf eine aeltere Version ging schief: du hast weiter die neuere - die
                # Automatik nicht still pausiert lassen.
                state["automatik_pausiert"] = False
                message = str(message).replace("/update", "/zurueck")
            if ours:
                state["installiert"] = self.current
            self.state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
        return message or None

    def failed_before(self, version: str) -> bool:
        """Ist genau diese Version zuletzt beim Einspielen gescheitert?"""
        failed = self._state().get("fehlgeschlagen_version")
        return bool(failed) and str(failed) == str(version)

    def _undo_install(self) -> None:
        """Die neue Version kam doch nicht zum Einsatz: wieder die bisherige Nummer/Einstellung.
        Die gescheiterte Version wird gemerkt - nicht taeglich neu laden (nur /update)."""
        self.current = self.current_before_install
        changes = {"installiert": self.current, "automatik_pausiert": bool(self._paused_before)}
        if self._target_version and is_newer(self._target_version, self.current):
            changes["fehlgeschlagen_version"] = self._target_version
        self._save_state(**changes)

    def _new_backup_dir(self, version: str) -> Path:
        stamp = self.now().strftime("%Y-%m-%d_%H%M%S")
        path = self.root / BACKUP_DIR / f"{_safe(version)}_{stamp}"
        suffix = 1
        while path.exists():
            suffix += 1
            path = self.root / BACKUP_DIR / f"{_safe(version)}_{stamp}-{suffix}"
        path.mkdir(parents=True)
        return path

    def _backup_source(self, incoming: set[str]) -> Path:
        """Sichert alle Programmdateien, die das Update/die Wiederherstellung beruehrt."""
        dest = self._new_backup_dir(self.current)
        for rel in sorted(program_files(self.root)):
            if not (rel.startswith(_CODE_DIRS) or rel in incoming):
                continue  # eigene Dateien im Programmordner bleiben ohnehin unangetastet
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(self.root / rel, target)
        return dest

    def _replace_or_rollback(self, new_root: Path, backup: Path) -> None:
        """Dateien ersetzen; bricht das mittendrin ab, wird die Sicherung zurueckgespielt."""
        try:
            self._replace_files(new_root)
        except Exception as exc:
            try:
                self._replace_files(backup)
            except Exception:  # noqa: BLE001
                logger.exception("Zuruecksetzen nach fehlgeschlagenem Update")
                raise UpdateError(
                    f"Update abgebrochen ({exc}). Die alte Version liegt in "
                    f"{backup.relative_to(self.root).as_posix()}/ - /zurueck 1 stellt sie wieder her."
                ) from exc
            shutil.rmtree(backup, ignore_errors=True)
            raise UpdateError(f"Update abgebrochen ({exc}) - die bisherige Version ist unveraendert.") from exc

    def _replace_files(self, new_root: Path) -> None:
        old_files = program_files(self.root)
        new_files = program_files(new_root)
        for rel in sorted(new_files):
            target = self.root / rel
            if rel in _CREATE_ONLY and target.exists():
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(new_root / rel, target)
        for rel in sorted(old_files - new_files):
            if rel.startswith(_CODE_DIRS):
                (self.root / rel).unlink(missing_ok=True)

    def _pip_install(self, say: Callable[[str], None]) -> None:
        if self.frozen:
            return
        say("Installiere neue Pakete (requirements.txt) …")
        result = self.run(
            [sys.executable, "-m", "pip", "install", "-r", str(self.root / "requirements.txt")],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if result.returncode != 0:
            tail = "\n".join((result.stdout or "").splitlines()[-5:] + (result.stderr or "").splitlines()[-5:])
            say("Achtung: Beim Installieren der Pakete gab es einen Fehler:\n" + tail)

    def _prune(self) -> None:
        if self.ordner:
            # Programmordner: Zeiger-Version, laufende, neueste und ein paar fuer /zurueck behalten.
            behalten = min(3, max(1, int(self.settings.alte_versionen_behalten or 1)))
            O.aufraeumen(self.root, behalten, self.programm_wurzel, laufend=self.current_before_install)
            return
        keep = max(1, int(self.settings.alte_versionen_behalten or 1))
        for old in self.backups()[keep:]:
            shutil.rmtree(old.path, ignore_errors=True)

    # -- Alte Versionen -----------------------------------------------------
    def backups(self) -> list[Backup]:
        """Gesicherte Versionen, neueste zuerst."""
        if self.ordner:
            # Ordner-Installation: die anderen fertig entpackten Programmversionen sind die Sicherungen.
            aktiv = O.zeiger_lesen(self.root) or self.current
            vorhanden = [Backup(name=v, version=v, path=self.programm_wurzel / v)
                         for v in O.installierte(self.programm_wurzel) if v != aktiv]
            if vorhanden:
                return vorhanden
        folder = self.root / BACKUP_DIR
        if not folder.is_dir():
            return []
        result = []
        for path in folder.iterdir():
            if path.is_dir():
                version = _backup_version(path) or path.name.split("_", 1)[0]
                result.append(Backup(name=path.name, version=version, path=path))
        return sorted(result, key=lambda b: b.name.split("_", 1)[-1], reverse=True)

    def restore(self, choice: str, say: Callable[[str], None] = print) -> str:
        """Stellt eine gesicherte Version wieder her (die jetzige wird vorher gesichert)."""
        backups = self.backups()
        chosen = None
        if choice.strip().isdigit() and 1 <= int(choice) <= len(backups):
            chosen = backups[int(choice) - 1]
        else:
            chosen = next((b for b in backups if b.name == choice.strip() or b.version == choice.strip()), None)
        if chosen is None:
            raise UpdateError(f"Keine gesicherte Version '{choice}' gefunden. /versionen zeigt alle.")

        self.current_before_install = self.current
        self._paused_before = self.paused
        self._retry_hint = "/zurueck"
        self._target_version = None
        if self.ordner and O.ist_fertig(chosen.path):
            O.zeiger_setzen(self.root, chosen.version)       # der Starter nimmt beim Neustart diese Version
            self._save_state(automatik_pausiert=True, installiert=chosen.version)
            return (f"Version {chosen.version} ist wiederhergestellt (startet beim Neustart). Automatische "
                    "Updates sind pausiert, bis du /update eingibst.")
        if self.frozen:
            old_exe = chosen.path / self.exe_path.name
            if not old_exe.is_file():
                raise UpdateError("In dieser Sicherung liegt keine KI.exe.")
            new_exe = self.exe_path.with_name(self.exe_path.name + ".neu")
            shutil.copy2(old_exe, new_exe)
            backup = self._swap_exe(new_exe)
        else:
            if (self.root / ".git").exists():
                raise UpdateError("Dieser Ordner ist ein Git-Checkout - bitte mit git zurueckwechseln.")
            if not (chosen.path / "assistant" / "__init__.py").is_file():
                raise UpdateError("Diese Sicherung ist unvollstaendig.")
            backup = self._backup_source(program_files(chosen.path))
            self._replace_or_rollback(chosen.path, backup)
        say(f"Version {self.current} gesichert in {backup.relative_to(self.root).as_posix()}/")
        # Sonst wuerde die automatische Pruefung gleich wieder auf die neueste wechseln.
        self._save_state(automatik_pausiert=True, installiert=chosen.version)
        self._prune()
        return (
            f"Version {chosen.version} ist wiederhergestellt. Automatische Updates sind "
            "pausiert, bis du /update eingibst."
        )

    # -- Neustart -----------------------------------------------------------
    def restart_exe(self, extra_args: list[str] | None = None) -> None:
        """Startet die (neue) KI.exe in einem neuen Fenster (z.B. mit --app). Wartet eine neue
        Version aufs Einsetzen, macht das ein Helfer, sobald diese KI beendet ist."""
        self.neustart_merken()
        if self.pending_exe is not None:
            from .austausch import replace_by_moving, start_helper

            pending, self.pending_exe = self.pending_exe, None
            if not pending.is_file():  # z.B. Virenscanner: nicht so tun, als kaeme die neue Version
                self._undo_install()
                raise UpdateError("Die neue Version ist verschwunden (Virenscanner?) - die bisherige "
                                  f"laeuft weiter. Versuch es spaeter mit {self._retry_hint} noch einmal.")
            try:
                start_helper(self.exe_path, pending, extra_args, root=self.root)
                return
            except OSError as exc:
                logger.warning("Update-Helfer startet nicht (%s) - setze die neue Version direkt ein.", exc)
                if not replace_by_moving(pending, self.exe_path):
                    self._undo_install()
                    raise UpdateError("Die neue Version liess sich nicht einsetzen - die bisherige "
                                      f"laeuft weiter. Versuch es spaeter mit {self._retry_hint} "
                                      "noch einmal.") from exc
        flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
        # Ohne das haelt PyInstaller (>= 6.9) den neuen Prozess fuer einen Helfer der
        # alten KI.exe und nutzt deren entpackte Dateien - die gleich geloescht werden.
        env = {k: v for k, v in os.environ.items() if not k.startswith("_PYI_")}
        env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        env["KI_NEUSTART_VON"] = str(os.getpid())  # die neue KI wartet, bis diese sich beendet
        subprocess.Popen([str(self.exe_path), *(extra_args or [])], cwd=str(self.exe_path.parent),
                         creationflags=flags, env=env)


def _retry(action: Callable[[], None], attempts: int = 5, delay: float = 0.5) -> None:
    """Windows: Virenscanner sperren frische Dateien oft kurz - ein paar Mal versuchen."""
    import time

    for attempt in range(attempts):
        try:
            action()
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(delay)


def _safe(text: str) -> str:
    return re.sub(r"[^0-9A-Za-z.\-]+", "-", text).strip("-") or "unbekannt"


def _read_bytes(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except OSError:
        return None


def _backup_version(path: Path) -> str | None:
    init = path / "assistant" / "__init__.py"
    if init.is_file():
        return read_version(init.read_text(encoding="utf-8", errors="replace"))
    return None


def _extract_zip(data: bytes, tmp: Path) -> Path:
    """Entpackt das GitHub-Zip (oberster Ordner 'owner-repo-sha/') nach tmp/neu."""
    import io

    target = tmp / "neu"
    target.mkdir()
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise UpdateError("Der Download ist kein gueltiges Zip - nichts geaendert.") from exc
    with archive:
        for member in archive.infolist():
            parts = member.filename.replace("\\", "/").split("/")[1:]  # obersten Ordner weglassen
            if not parts or not parts[-1] or member.is_dir():
                continue
            # Zip-Slip: keine leeren/".."-Teile und in KEINEM Teil ein ":" (Laufwerk C:, Datenstrom datei:x).
            if any(p in ("", "..") for p in parts) or any(":" in p for p in parts):
                raise UpdateError("Unsicherer Pfad im Update-Zip - abgebrochen.")
            dest = target.joinpath(*parts)
            try:                                  # Sicherheitsnetz: Ziel MUSS unter target bleiben
                dest.resolve().relative_to(target.resolve())
            except ValueError:
                raise UpdateError("Unsicherer Pfad im Update-Zip - abgebrochen.")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as src, dest.open("wb") as out:
                shutil.copyfileobj(src, out)
            mode = (member.external_attr >> 16) & 0o777
            if member.create_system == 3 and mode & 0o111:  # ausfuehrbar (start.sh)
                os.chmod(dest, dest.stat().st_mode | 0o111)
    if not (target / "assistant" / "__init__.py").is_file():
        raise UpdateError("Im Download fehlt das Programm (assistant/) - nichts geaendert.")
    return target


def friendly_check_error(exc: Exception) -> str:
    """Fehler beim Nachschauen in verstaendlichen Worten (die App zeigt sie an)."""
    text = str(exc).lower()
    status = getattr(exc, "code", None) or getattr(exc, "status", None)
    if status in (403, 429) or "rate limit" in text:
        return "GitHub laesst gerade keine Abfrage zu (zu viele Anfragen) - spaeter nochmal versuchen."
    if status == 404 or "not found" in text:
        return "Die Update-Quelle wurde nicht gefunden (Repo oder Branch falsch eingestellt?)."
    if "timed out" in text or "timeout" in text:
        return "GitHub hat nicht rechtzeitig geantwortet - spaeter nochmal versuchen."
    if "base_library.zip" in text or "_mei" in text:
        # Kein Netzfehler: Windows hat die entpackten Programm-Dateien im Temp-Ordner geloescht,
        # waehrend Nova lief (Datentraegerbereinigung/Storage Sense oder ein Virenscanner). Nach
        # einem Neustart entpackt sie sich neu und alles geht wieder.
        return ("Windows hat Novas Programm-Dateien im Temp-Ordner geloescht, waehrend sie lief "
                "(meist die Datentraegerbereinigung/Storage Sense oder ein Virenscanner). Bitte Nova "
                "einmal ganz schliessen und neu starten - dann geht es wieder. Dauerhaft hilft: den "
                "Temp-Ordner nicht automatisch leeren lassen oder Nova beim Virenscanner ausnehmen.")
    if any(word in text for word in ("getaddrinfo", "name or service", "errno -3", "errno 11001",
                                     "network is unreachable", "connection refused", "urlopen error")):
        return "Keine Internetverbindung - bitte pruefen und nochmal versuchen."
    if "certificate" in text or "ssl" in text:
        return "Die sichere Verbindung zu GitHub ging nicht (Zertifikat/Virenscanner?)."
    return f"Nachschauen ging nicht: {str(exc)[:160]}"
