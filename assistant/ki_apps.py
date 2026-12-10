"""Andere KI-Apps auf dem PC mitarbeiten lassen (Claude, OpenCode, FreeBuff, Codex, Gemini CLI, ChatGPT ...).

1. Suchen (nur wenn der Mensch es will): Startmenue-Eintraege und Befehle im PATH werden mit einer Liste
   bekannter KI-Apps verglichen; unbekannte Namen mit 'AI', 'GPT', 'LLM' ... gelten als 'vermutet'.
   Gelesen wird nur die Liste - es wird nichts gestartet oder veraendert.
2. Erlauben: der Mensch hakt an, welche Apps Nova oeffnen und benutzen darf. Nur diese.
3. Oeffnen: alle erlaubten Apps starten und ihre Fenster gleich gross nebeneinander anordnen.
4. Mitarbeiten: Apps mit einem Kommandozeilen-Modus (z.B. `claude -p`, `opencode run`, `codex exec`) werden
   Mitglieder des Entwickler-Teams ('app:<id>'). Jede bekommt ihren Teil der Arbeit in einem EIGENEN, leeren
   Arbeitsordner (sie kommt nicht an deine Projekte), die Ergebnisse setzt das Team zusammen wie ein Puzzle.
   Auf Wunsch laeuft je App ein Fenster mit, in dem man live zusieht.

Sicherheit: Der Auftrag geht als Datei AUFTRAG.md in den Arbeitsordner, auf der Kommandozeile steht nur ein
fester Satz - so kann kein Text aus dem Auftrag als Befehl ausgefuehrt werden (wichtig bei .cmd-Programmen).
Novas eigene Schluessel (..._API_KEY, Tokens, Passwoerter) bekommen die Apps nicht - sie nutzen ihre eigene
Anmeldung. Vor jedem Start prueft Nova die Systemlast und wartet, wenn der PC am Anschlag ist.
"""
from __future__ import annotations

import json
import logging
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from . import systemlast

logger = logging.getLogger(__name__)

DATEI = "ki_apps.json"
PREFIX = "app:"
FENSTER_TITEL = "Nova-App: "
AUFTRAG_DATEI = "AUFTRAG.md"
# Fester, harmloser Satz fuer die Kommandozeile (keine Sonderzeichen - sicher auch fuer .cmd-Programme).
AUFTRAG_SATZ = ("Lies die Datei AUFTRAG.md in diesem Ordner und erledige die Aufgabe darin vollstaendig. "
                "Antworte am Ende mit dem fertigen Ergebnis")
MAX_AUFTRAG = 200_000
ZEITLIMIT = 900.0          # Sekunden je Auftrag
MAX_GLEICHZEITIG = 4       # so viele App-Auftraege hoechstens gleichzeitig
LAST_WARTEN = 90.0         # so lange wartet Nova hoechstens, bis der PC wieder Luft hat
_ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
_SCHLUESSEL_MUSTER = re.compile(r"(API_?KEY|TOKEN|SECRET|PASSWORT|PASSWORD|PRIVATE_KEY)", re.I)
_VERMUTET = re.compile(r"(\bai\b|\bki\b|gpt|\bllm\b|copilot|agent|chatbot|\bchat\b)", re.I)
_NIE = re.compile(r"(uninstall|deinstall|entfernen|readme|hilfe|help|documentation|dokumentation|website|"
                  r"release notes|\bki-app\b|\bnova\b|edge|outlook|teams|whatsapp|telegram|discord|signal)", re.I)


@dataclass(frozen=True)
class KiApp:
    id: str
    name: str
    muster: tuple[str, ...] = ()        # Woerter im Startmenue-Namen (klein, als ganzes Wort)
    befehle: tuple[str, ...] = ()       # Kommandozeilen-Programme im PATH
    kopflos: tuple[str, ...] = ()       # Aufruf ohne Fenster; "{auftrag}" wird durch AUFTRAG_SATZ ersetzt
    staerken: tuple[str, ...] = ("allgemein",)
    prozesse: tuple[str, ...] = ()      # Prozessnamen ihrer Fenster (ohne .exe)
    beilagen: tuple[str, ...] = ()      # mitgelieferte Kommandozeilen-Programme der Desktop-App (Muster, %VAR%)
    # Zusatz-Umgebung beim selbststaendigen Mitarbeiten: KEINE Shell-Befehle, nichts ausserhalb des eigenen Ordners.
    umgebung: tuple[tuple[str, str], ...] = ()
    # Schalter, die nur dazukommen, wenn die installierte Version sie kennt (steht in '<befehl> <unterbefehl> --help').
    wenn_moeglich: tuple[str, ...] = ()
    # Eigene, abgeschottete Konfiguration (Dateien unter XDG_CONFIG_HOME im Arbeitsordner): ohne die MCP-Server und
    # Zusatzregeln des Menschen, mit gesperrter Shell. Die Anmeldung der App bleibt dieselbe.
    xdg_konfig: tuple[tuple[str, str], ...] = ()


KATALOG: tuple[KiApp, ...] = (
    # Claude Code: ohne Shell und ohne die MCP-Server des Menschen (die koennten den PC steuern).
    KiApp("claude", "Claude", ("claude",), ("claude",),
          ("claude", "-p", "{auftrag}", "--strict-mcp-config", "--disallowedTools", "Bash"),
          ("code", "logik", "lang", "allgemein"), ("claude",)),
    KiApp("opencode", "OpenCode", ("opencode",), ("opencode", "opencode-cli"), ("opencode", "run", "{auftrag}"),
          ("code", "logik", "allgemein"), ("opencode",),
          (r"%LOCALAPPDATA%\Programs\ai.opencode.desktop\resources\opencode-cli.exe",
           r"%APPDATA%\ai.opencode.desktop\cli\*\opencode-cli.exe"),
          (),
          # eigener privater Dienst (sonst gelten Ordner und Sperren nicht) + nicht in deiner Sitzungsliste
          ("--standalone", "--archived"),
          (("opencode/opencode.json", json.dumps({
              "$schema": "https://opencode.ai/config.json",
              "permission": {"bash": "deny", "external_directory": "deny", "edit": "allow", "webfetch": "allow"}})),)),
    KiApp("codex", "Codex", ("codex",), ("codex",), ("codex", "exec", "--skip-git-repo-check", "{auftrag}"),
          ("code", "logik"), ("codex",)),
    KiApp("gemini", "Gemini CLI", ("gemini cli",), ("gemini",), ("gemini", "-p", "{auftrag}"),
          ("lang", "kreativ", "allgemein"), ()),
    KiApp("qwen", "Qwen Code", ("qwen",), ("qwen",), ("qwen", "-p", "{auftrag}"), ("code",), ()),
    KiApp("goose", "Goose", ("goose",), ("goose",), ("goose", "run", "-t", "{auftrag}"), ("code", "allgemein"),
          ("goose",), umgebung=(("GOOSE_MODE", "chat"),)),                    # chat = ohne Werkzeuge/Shell
    # Crush und Cursor Agent: ihr Kommandozeilen-Modus darf Befehle ausfuehren -> nur als Fenster.
    KiApp("crush", "Crush", ("crush",), ("crush",), (), ("code",), ()),
    KiApp("amp", "Amp", (), ("amp",), ("amp", "-x", "{auftrag}"), ("code", "logik"), ()),
    KiApp("cursor-agent", "Cursor Agent", (), ("cursor-agent",), (), ("code",), ()),
    KiApp("copilot-cli", "GitHub Copilot CLI", (), ("copilot",), ("copilot", "-p", "{auftrag}"), ("code",), ()),
    KiApp("aider", "Aider", ("aider",), ("aider",),
          ("aider", "--no-git", "--no-suggest-shell-commands", "--yes-always", "--message", "{auftrag}"), ("code",), ()),
    KiApp("freebuff", "FreeBuff", ("freebuff",), ("freebuff",), (), ("code",), ("freebuff",)),
    KiApp("codebuff", "Codebuff", ("codebuff",), ("codebuff",), (), ("code",), ("codebuff",)),
    KiApp("chatgpt", "ChatGPT", ("chatgpt",), (), (), ("allgemein", "kreativ"), ("chatgpt",)),
    KiApp("copilot", "Microsoft Copilot", ("copilot",), (), (), ("allgemein",), ("copilot",)),
    KiApp("cursor", "Cursor", ("cursor",), ("cursor",), (), ("code",), ("cursor",)),
    KiApp("windsurf", "Windsurf", ("windsurf",), ("windsurf",), (), ("code",), ("windsurf",)),
    KiApp("trae", "Trae", ("trae",), ("trae",), (), ("code",), ("trae",)),
    KiApp("kiro", "Kiro", ("kiro",), ("kiro",), (), ("code",), ("kiro",)),
    KiApp("zed", "Zed", ("zed",), ("zed",), (), ("code",), ("zed",)),
    KiApp("warp", "Warp", ("warp",), ("warp",), (), ("code",), ("warp",)),
    KiApp("lmstudio", "LM Studio", ("lm studio",), ("lms",), (), ("allgemein",), ("lm studio",)),
    KiApp("jan", "Jan", ("jan",), (), (), ("allgemein",), ("jan",)),
    KiApp("gpt4all", "GPT4All", ("gpt4all",), (), (), ("allgemein",), ("chat", "gpt4all")),
    KiApp("msty", "Msty", ("msty",), (), (), ("allgemein",), ("msty",)),
    KiApp("anythingllm", "AnythingLLM", ("anythingllm", "anything llm"), (), (), ("allgemein",), ("anythingllm",)),
    KiApp("perplexity", "Perplexity", ("perplexity",), (), (), ("allgemein", "lang"), ("perplexity",)),
    KiApp("mammouth", "Mammouth AI", ("mammouth", "mammoth"), (), (), ("allgemein",), ("mammouth",)),
    KiApp("strata", "Strata", ("strata",), ("strata",), (), ("allgemein",), ("strata",)),
    KiApp("morphe", "Morphe", ("morphe",), ("morphe",), (), ("allgemein",), ("morphe",)),
    KiApp("pinokio", "Pinokio", ("pinokio",), (), (), ("allgemein",), ("pinokio",)),
    KiApp("deepseek-app", "DeepSeek", ("deepseek",), (), (), ("code", "logik"), ("deepseek",)),
    KiApp("grok-app", "Grok", ("grok",), (), (), ("logik",), ("grok",)),
    KiApp("lechat", "Le Chat (Mistral)", ("le chat", "mistral"), (), (), ("allgemein",), ()),
)
_NACH_ID = {a.id: a for a in KATALOG}


class KiAppsFehler(RuntimeError):
    pass


def _wort(muster: str, text: str) -> bool:
    return re.search(r"(?<![a-z0-9])" + re.escape(muster) + r"(?![a-z0-9])", text.lower()) is not None


def _slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return ("x-" + s)[:40] if s else "x-app"


# -- Suchen ------------------------------------------------------------------------------------------------

def startmenue_apps(lauf=subprocess.run) -> list[dict]:
    """Alle Startmenue-Apps [{"Name", "AppID"}] (nur lesen). Leere Liste, wenn es nicht geht."""
    if sys.platform != "win32":
        return []
    befehl = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
              "[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
              "Get-StartApps | Select-Object Name, AppID | ConvertTo-Json -Compress"]
    try:
        r = lauf(befehl, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=40,
                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        daten = json.loads(r.stdout or "[]")
    except Exception:  # noqa: BLE001
        logger.debug("Startmenue-Liste ging nicht", exc_info=True)
        return []
    if isinstance(daten, dict):
        daten = [daten]
    return [d for d in daten if isinstance(d, dict) and d.get("Name")]


def beilage_finden(muster: str) -> str:
    """Pfad eines mitgelieferten Programms ('' wenn nicht da). Bei mehreren Versionen die neueste."""
    import glob

    voll = os.path.expandvars(muster)
    if "%" in voll:                       # Umgebungsvariable gibt es nicht
        return ""
    treffer = sorted(glob.glob(voll), key=lambda p: os.path.getmtime(p) if os.path.exists(p) else 0, reverse=True)
    return treffer[0] if treffer else ""


def scannen(start_apps: list[dict] | None = None, which=None, beilage_fn=None) -> list[dict]:
    """Findet KI-Apps: [{"id", "name", "app_id", "befehl", "kopflos", "vermutet"}] (sortiert nach Name)."""
    which = which or shutil.which
    beilage_fn = beilage_fn or beilage_finden
    if start_apps is None:
        start_apps = startmenue_apps()
    gefunden: dict[str, dict] = {}
    for eintrag in start_apps:
        name = str(eintrag.get("Name") or "").strip()
        if not name or _NIE.search(name):
            continue
        app = next((a for a in KATALOG if any(_wort(m, name) for m in a.muster)), None)
        if app is not None:
            ziel = gefunden.setdefault(app.id, {"id": app.id, "name": app.name, "app_id": "", "befehl": "",
                                                "kopflos": False, "vermutet": False, "eintrag": name})
            if not ziel["app_id"]:
                ziel["app_id"], ziel["eintrag"] = str(eintrag.get("AppID") or ""), name
        elif _VERMUTET.search(name):
            sid = _slug(name)
            gefunden.setdefault(sid, {"id": sid, "name": name, "app_id": str(eintrag.get("AppID") or ""),
                                      "befehl": "", "kopflos": False, "vermutet": True, "eintrag": name})
    for app in KATALOG:
        pfad = next((p for p in (which(b) for b in app.befehle) if p), "")
        if not pfad and app.id in gefunden:          # Desktop-App da: bringt sie ihr Kommandozeilen-Programm mit?
            pfad = next((p for p in (beilage_fn(m) for m in app.beilagen) if p), "")
        if not pfad:
            continue
        ziel = gefunden.setdefault(app.id, {"id": app.id, "name": app.name, "app_id": "", "befehl": "",
                                            "kopflos": False, "vermutet": False, "eintrag": ""})
        ziel["befehl"] = str(pfad)
        # Kopflos nur, wenn es wirklich das Programm mit dem Kommandozeilen-Modus ist (nicht z.B. 'lms' von LM Studio).
        stamm = Path(str(pfad)).stem.lower()
        ziel["kopflos"] = bool(app.kopflos) and (stamm == app.kopflos[0] or stamm.startswith(app.kopflos[0] + "-cli"))
    return sorted(gefunden.values(), key=lambda a: (a["vermutet"], a["name"].lower()))


# -- Speichern ---------------------------------------------------------------------------------------------

def _datei(root: Path) -> Path:
    return Path(root) / "data" / DATEI


def laden(root: Path) -> dict:
    try:
        d = json.loads(_datei(root).read_text(encoding="utf-8"))
        if isinstance(d, dict):
            return {"gefunden": list(d.get("gefunden") or []), "erlaubt": [str(x) for x in d.get("erlaubt") or []],
                    "gescannt": d.get("gescannt") or 0}
    except Exception:  # noqa: BLE001
        pass
    return {"gefunden": [], "erlaubt": [], "gescannt": 0}


def speichern(root: Path, daten: dict) -> None:
    p = _datei(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def suchen_und_merken(root: Path, **kw) -> dict:
    d = laden(root)
    d["gefunden"] = scannen(**kw)
    ids = {a["id"] for a in d["gefunden"]}
    d["erlaubt"] = [i for i in d["erlaubt"] if i in ids]
    d["gescannt"] = int(time.time())
    speichern(root, d)
    return d


def erlauben(root: Path, ids) -> dict:
    d = laden(root)
    bekannt = {a["id"] for a in d["gefunden"]}
    d["erlaubt"] = [i for i in dict.fromkeys(str(x) for x in (ids or [])) if i in bekannt]
    speichern(root, d)
    return d


def erlaubte(root: Path) -> list[dict]:
    d = laden(root)
    return [a for a in d["gefunden"] if a["id"] in set(d["erlaubt"])]


def team_mitglieder(root: Path) -> list[str]:
    """Erlaubte Apps, die selbststaendig (ohne Fenster) mitarbeiten koennen, als Team-Namen 'app:<id>'."""
    return [PREFIX + a["id"] for a in erlaubte(root) if a.get("kopflos") and a.get("befehl")]


def label(gehirn: str) -> str:
    gid = str(gehirn or "")[len(PREFIX):]
    app = _NACH_ID.get(gid)
    return f"{app.name if app else gid} (App)"


def staerken(gehirn: str) -> list[str]:
    app = _NACH_ID.get(str(gehirn or "")[len(PREFIX):])
    return list(app.staerken) if app else ["allgemein"]


# -- Fenster: finden und nebeneinander anordnen ------------------------------------------------------------

def raster(n: int, bereich: tuple[int, int, int, int], luecke: int = 6) -> list[tuple[int, int, int, int]]:
    """n gleich grosse Felder (x, y, breite, hoehe) im Bereich (x, y, breite, hoehe). Bis 3 nebeneinander,
    darueber ein moeglichst quadratisches Raster."""
    if n <= 0:
        return []
    x0, y0, b, h = bereich
    spalten = n if n <= 3 else math.ceil(math.sqrt(n))
    zeilen = math.ceil(n / spalten)
    fb = (b - luecke * (spalten + 1)) // spalten
    fh = (h - luecke * (zeilen + 1)) // zeilen
    felder = []
    for i in range(n):
        z, s = divmod(i, spalten)
        felder.append((x0 + luecke + s * (fb + luecke), y0 + luecke + z * (fh + luecke), max(200, fb), max(150, fh)))
    return felder


def arbeitsbereich() -> tuple[int, int, int, int]:
    """Bildschirmflaeche ohne Taskleiste (Hauptmonitor)."""
    try:
        import ctypes
        from ctypes import wintypes as w

        r = w.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0):  # SPI_GETWORKAREA
            return r.left, r.top, r.right - r.left, r.bottom - r.top
    except Exception:  # noqa: BLE001
        pass
    return 0, 0, 1920, 1040


def fenster_liste() -> list[dict]:
    """Sichtbare Hauptfenster mit Titel: [{"hwnd", "titel", "exe"}]."""
    if sys.platform != "win32":
        return []
    try:
        import ctypes
        from ctypes import wintypes as w

        from .sehen import windows as sw

        u = sw._user32()
        aus: list[dict] = []
        proto = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)

        def je(hwnd, _):
            try:
                if u.IsWindowVisible(hwnd) and u.GetWindowTextLengthW(hwnd) > 0 and u.GetAncestor(hwnd, 3) == hwnd:
                    info = sw.fenster_info(hwnd, u)
                    if info and info["rechteck"][2] > 120 and info["rechteck"][3] > 80:
                        aus.append({"hwnd": info["hwnd"], "titel": info["titel"], "exe": info["exe"]})
            except Exception:  # noqa: BLE001
                pass
            return True

        ctypes.windll.user32.EnumWindows(proto(je), 0)
        return aus
    except Exception:  # noqa: BLE001
        logger.debug("Fensterliste ging nicht", exc_info=True)
        return []


def passt(app: dict, fenster: dict) -> bool:
    """Gehoert dieses Fenster zu dieser App? (Titel der Live-Ansicht, Prozessname oder Name im Titel)"""
    titel = str(fenster.get("titel") or "")
    if titel.startswith(FENSTER_TITEL):
        return titel[len(FENSTER_TITEL):].strip().lower() == str(app.get("name") or "").lower()
    exe = str(fenster.get("exe") or "").lower().removesuffix(".exe")
    k = _NACH_ID.get(str(app.get("id") or ""))
    namen = list(k.prozesse) if k else []
    if exe and any(exe == p or exe.startswith(p) for p in namen):
        return True
    name = str(app.get("name") or "").lower()
    return bool(name) and len(name) >= 4 and _wort(name, titel)


def anordnen(hwnds: list[int], bereich: tuple[int, int, int, int] | None = None, user32=None) -> int:
    """Fenster gleich gross nebeneinander legen. Gibt zurueck, wie viele es geklappt hat."""
    if not hwnds:
        return 0
    try:
        import ctypes

        u = user32 or ctypes.windll.user32
    except Exception:  # noqa: BLE001
        return 0
    n = 0
    for hwnd, (x, y, b, h) in zip(hwnds, raster(len(hwnds), bereich or arbeitsbereich())):
        try:
            u.ShowWindow(hwnd, 9)                                   # SW_RESTORE (auch aus Vollbild/Minimiert)
            if u.SetWindowPos(hwnd, 0, int(x), int(y), int(b), int(h), 0x0004 | 0x0010):  # NOZORDER|NOACTIVATE
                n += 1
        except Exception:  # noqa: BLE001
            pass
    return n


def app_starten(app: dict, ordner: Path, popen=subprocess.Popen) -> None:
    """Startet eine App sichtbar: Startmenue-App ueber ihre AppID, Kommandozeilen-App in einem eigenen Fenster."""
    if app.get("app_id"):
        popen(["explorer.exe", "shell:AppsFolder\\" + str(app["app_id"])])
        return
    befehl = str(app.get("befehl") or "")
    if not befehl:
        raise KiAppsFehler(f"{app.get('name')}: weder Startmenue-Eintrag noch Befehl bekannt.")
    ordner.mkdir(parents=True, exist_ok=True)
    popen(["powershell.exe", "-NoExit", "-NoProfile", "-NoLogo", "-Command",
           _ps_titel(FENSTER_TITEL + str(app.get("name") or "")) + f"; & {_ps_text(befehl)}"],
          cwd=str(ordner), creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))


def _ps_text(text: str) -> str:
    """Text als PowerShell-Zeichenkette in einfachen Anfuehrungszeichen (nichts darin wird ausgefuehrt)."""
    return "'" + str(text).replace("'", "''") + "'"


def _ps_titel(titel: str) -> str:
    return "$host.UI.RawUI.WindowTitle = " + _ps_text(titel)


def oeffnen(root: Path, ids: list[str] | None = None, *, nebeneinander: bool = True, warten: float = 15.0,
            starter=app_starten, fenster_fn=fenster_liste, anordnen_fn=anordnen, schlafen=time.sleep) -> dict:
    """Erlaubte Apps (oder die genannten, sofern erlaubt) oeffnen und nebeneinander anordnen."""
    apps = erlaubte(root)
    if ids:
        wunsch = {str(i) for i in ids}
        apps = [a for a in apps if a["id"] in wunsch]
    if not apps:
        raise KiAppsFehler("Keine erlaubte KI-App ausgewaehlt. Erst suchen und im Entwickler-Team anhaken, "
                           "welche Apps Nova oeffnen darf.")
    vorher = {f["hwnd"] for f in fenster_fn()}
    fehler: list[str] = []
    gestartet: list[dict] = []
    for a in apps:
        try:
            starter(a, Path(root) / "data" / "ki_apps" / "fenster" / a["id"])
            gestartet.append(a)
        except Exception as exc:  # noqa: BLE001
            fehler.append(f"{a['name']}: {exc}")
    zuordnung: dict[str, int] = {}
    ende = time.monotonic() + max(0.0, warten)
    while gestartet:
        offen = fenster_fn()
        for a in gestartet:
            if a["id"] in zuordnung:
                continue
            neu = [f for f in offen if passt(a, f) and f["hwnd"] not in zuordnung.values()]
            neu.sort(key=lambda f: f["hwnd"] in vorher)        # neue Fenster zuerst, sonst schon offene
            if neu:
                zuordnung[a["id"]] = neu[0]["hwnd"]
        if len(zuordnung) == len(gestartet) or time.monotonic() >= ende:
            break
        schlafen(0.5)
    hwnds = [zuordnung[a["id"]] for a in gestartet if a["id"] in zuordnung]
    angeordnet = anordnen_fn(hwnds) if (nebeneinander and hwnds) else 0
    return {"ok": True, "geoeffnet": [a["name"] for a in gestartet], "angeordnet": angeordnet,
            "ohne_fenster": [a["name"] for a in gestartet if a["id"] not in zuordnung], "fehler": fehler}


# -- Mitarbeiten: eine App als Team-Mitglied ---------------------------------------------------------------

_gleichzeitig = threading.BoundedSemaphore(MAX_GLEICHZEITIG)
_sicht_lock = threading.Lock()
_laufende: set = set()            # gerade arbeitende App-Prozesse (fuer den Schutzwaechter)
_laufende_lock = threading.Lock()


def alle_beenden() -> int:
    """Alle gerade arbeitenden App-Prozesse beenden (Schutzwaechter bei kritischer Ueberlast). Gibt die Zahl zurueck."""
    with _laufende_lock:
        procs = list(_laufende)
    n = 0
    for p in procs:
        try:
            if p.poll() is None:
                _beenden(p)
                n += 1
        except Exception:  # noqa: BLE001
            pass
    return n


def sichere_umgebung(umgebung: dict | None = None, app: dict | None = None) -> dict:
    """Umgebung ohne Novas Schluessel/Tokens/Passwoerter - die Apps nutzen ihre eigene Anmeldung. Dazu die
    Sperren der jeweiligen App (keine Shell-Befehle, nichts ausserhalb des eigenen Ordners)."""
    quelle = dict(os.environ if umgebung is None else umgebung)
    env = {k: v for k, v in quelle.items() if not _SCHLUESSEL_MUSTER.search(k)}
    for weg in ("PWD", "OLDPWD"):             # sonst nehmen manche Apps den Ordner, aus dem Nova gestartet wurde
        env.pop(weg, None)
    k = _NACH_ID.get(str((app or {}).get("id") or ""))
    if k is not None:
        env.update(dict(k.umgebung))
    return env


KONFIG_ORDNER = ".nova-konfig"


def konfig_anlegen(app: dict, ordner: Path, env: dict) -> None:
    """Abgeschottete Konfiguration der App in den Arbeitsordner legen und per XDG_CONFIG_HOME darauf zeigen."""
    k = _NACH_ID.get(str(app.get("id") or ""))
    if k is None or not k.xdg_konfig:
        return
    basis = Path(ordner) / KONFIG_ORDNER
    for rel, inhalt in k.xdg_konfig:
        ziel = basis / rel
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text(inhalt, encoding="utf-8")
    env["XDG_CONFIG_HOME"] = str(basis)


_hilfe_cache: dict[str, str] = {}


def _hilfe(befehl: list[str], lauf=subprocess.run) -> str:
    schluessel = "\0".join(befehl)
    if schluessel not in _hilfe_cache:
        try:
            r = lauf(befehl + ["--help"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                     timeout=30, stdin=subprocess.DEVNULL, env=sichere_umgebung(),
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            _hilfe_cache[schluessel] = (r.stdout or "") + (r.stderr or "")
        except Exception:  # noqa: BLE001
            _hilfe_cache[schluessel] = ""
    return _hilfe_cache[schluessel]


def befehl_fuer(app: dict, hilfe_fn=None) -> list[str]:
    k = _NACH_ID.get(str(app.get("id") or ""))
    if not k or not k.kopflos or not app.get("befehl"):
        raise KiAppsFehler(f"{app.get('name')} kann nicht selbststaendig mitarbeiten (kein Kommandozeilen-Modus).")
    teile = [t for t in k.kopflos[1:]]
    if k.wenn_moeglich:
        vor = [str(app["befehl"])] + [t for t in teile if t != "{auftrag}"]
        text = (hilfe_fn or _hilfe)(vor)
        zusatz = [f for f in k.wenn_moeglich if re.search(r"(?<![\w-])" + re.escape(f) + r"(?![\w-])", text)]
        teile = [t for t in teile if t != "{auftrag}"] + zusatz + ["{auftrag}"]
    return [str(app["befehl"])] + [AUFTRAG_SATZ if t == "{auftrag}" else t for t in teile]


def auf_luft_warten(cancel_event=None, lage_fn=None, schlafen=time.sleep, max_warten: float = LAST_WARTEN) -> str:
    """Wartet, bis der PC nicht mehr am Anschlag ist (hoechstens max_warten). Gibt den letzten Grund zurueck."""
    lage_fn = lage_fn or (lambda: systemlast.lage(0.3))
    ende = time.monotonic() + max_warten
    grund = ""
    while True:
        try:
            grund = systemlast.zu_voll(lage_fn())
        except Exception:  # noqa: BLE001
            grund = ""
        if not grund:
            from . import schutzwaechter

            if schutzwaechter.gedrosselt():
                grund = "der Schutzwaechter hat gedrosselt"
        if not grund or time.monotonic() >= ende or (cancel_event is not None and cancel_event.is_set()):
            return grund
        schlafen(2.0)


class AppGehirn:
    """Eine KI-App als Team-Mitglied: respond() schreibt den Auftrag in einen eigenen leeren Ordner, startet die
    App ohne Fenster und liefert ihre Antwort (plus eine Liste der Dateien, die sie dort angelegt hat)."""

    def __init__(self, app: dict, ordner: Path, system_prompt: str = "", *, sichtbar: bool = False,
                 zeitlimit: float = ZEITLIMIT, popen=subprocess.Popen, lage_fn=None, schlafen=time.sleep,
                 beenden=None):
        self.app, self.ordner, self.system_prompt = app, Path(ordner), system_prompt or ""
        self.sichtbar, self.zeitlimit, self._popen = sichtbar, zeitlimit, popen
        self._beenden = beenden or _beenden
        self._lage_fn, self._schlafen = lage_fn, schlafen
        self.cancel_event = None
        self.last_text = ""
        self.quota_erschoepft = False
        self.usage = None

    def _auftrag_schreiben(self, text: str) -> None:
        self.ordner.mkdir(parents=True, exist_ok=True)
        teile = []
        if self.system_prompt.strip():
            teile.append("# Deine Rolle\n\n" + self.system_prompt.strip())
        teile.append("# Auftrag\n\n" + (text or "").strip())
        teile.append("# Hinweise\n\nDu arbeitest als Teil eines KI-Teams. Arbeite nur in diesem Ordner. Antworte "
                     "auf Deutsch. Gib am Ende das fertige Ergebnis aus (bei Code den vollstaendigen Code).")
        inhalt = "\n\n".join(teile)
        if len(inhalt) > MAX_AUFTRAG:
            inhalt = inhalt[:MAX_AUFTRAG] + "\n[... gekuerzt]"
        (self.ordner / AUFTRAG_DATEI).write_text(inhalt, encoding="utf-8")

    def _zuschauen(self, protokoll: Path):
        """Fenster, in dem man live mitliest, was die App schreibt (wird danach wieder geschlossen)."""
        if not self.sichtbar or sys.platform != "win32":
            return None
        skript = (_ps_titel(FENSTER_TITEL + str(self.app.get("name") or ""))
                  + f"; Get-Content -LiteralPath {_ps_text(protokoll)} -Wait -Encoding UTF8")
        try:
            p = self._popen(["powershell.exe", "-NoProfile", "-NoLogo", "-Command", skript],
                            creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
        except Exception:  # noqa: BLE001
            return None
        threading.Thread(target=_zuschauer_anordnen, name="ki-apps-anordnen", daemon=True).start()
        return p

    def respond(self, text, max_tool_rounds=None, announce_limit=True, allow_tools=True, **kw) -> str:
        cancel = self.cancel_event
        befehl = befehl_fuer(self.app)
        self._auftrag_schreiben(str(text or ""))
        grund = auf_luft_warten(cancel, self._lage_fn, self._schlafen)
        if grund:
            logger.info("KI-App %s startet trotz Last (%s)", self.app.get("id"), grund)
        protokoll = self.ordner / "ausgabe.txt"
        with _gleichzeitig:
            if cancel is not None and cancel.is_set():
                return ""
            zuschauer = None
            with open(protokoll, "w", encoding="utf-8", errors="replace") as log:
                env = sichere_umgebung(app=self.app)
                env["PWD"] = str(self.ordner)
                konfig_anlegen(self.app, self.ordner, env)
                try:
                    proc = self._popen(befehl, cwd=str(self.ordner), env=env,
                                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                except OSError as exc:
                    raise KiAppsFehler(f"{self.app.get('name')} liess sich nicht starten: {exc}") from exc
                with _laufende_lock:
                    _laufende.add(proc)
                zuschauer = self._zuschauen(protokoll)
                teile: list[str] = []

                def lesen():
                    for zeile in iter(proc.stdout.readline, b""):
                        t = zeile.decode("utf-8", errors="replace")
                        teile.append(t)
                        log.write(t)
                        log.flush()

                leser = threading.Thread(target=lesen, name="ki-app-lesen", daemon=True)
                leser.start()
                start = time.monotonic()
                abbruch = ""
                try:
                    while proc.poll() is None:
                        if cancel is not None and cancel.is_set():
                            abbruch = "abgebrochen"
                        elif time.monotonic() - start > self.zeitlimit:
                            abbruch = f"Zeitlimit ({int(self.zeitlimit)} s) erreicht"
                        if abbruch:
                            self._beenden(proc)
                            break
                        self._schlafen(0.3)
                    leser.join(timeout=5)
                finally:
                    with _laufende_lock:
                        _laufende.discard(proc)
                    if zuschauer is not None:
                        try:
                            zuschauer.terminate()
                        except Exception:  # noqa: BLE001
                            pass
        ausgabe = _ANSI.sub("", "".join(teile)).replace("\r\n", "\n").strip()
        if abbruch == "abgebrochen":
            return ""
        if abbruch:
            raise KiAppsFehler(f"{self.app.get('name')}: {abbruch}.")
        if proc.returncode not in (0, None) and not ausgabe:
            raise KiAppsFehler(f"{self.app.get('name')} ist mit Code {proc.returncode} ausgestiegen (angemeldet?).")
        neu = sorted(p.name for p in self.ordner.iterdir()
                     if p.name not in (AUFTRAG_DATEI, protokoll.name, KONFIG_ORDNER)) if self.ordner.exists() else []
        if neu:
            ausgabe += (f"\n\n[Dateien von {self.app.get('name')} im Arbeitsordner {self.ordner}: "
                        + ", ".join(neu[:30]) + (" ..." if len(neu) > 30 else "") + "]")
        self.last_text = ausgabe
        return ausgabe


def _beenden(proc) -> None:
    """Prozess samt Kindern beenden (Kommandozeilen-Apps starten oft node/python als Kinder)."""
    try:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, timeout=15,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        else:
            proc.kill()
    except Exception:  # noqa: BLE001
        try:
            proc.kill()
        except Exception:  # noqa: BLE001
            pass


def _zuschauer_anordnen() -> None:
    """Alle offenen Live-Fenster der Apps gleich gross nebeneinander legen (kurz nach dem Oeffnen)."""
    time.sleep(1.5)
    with _sicht_lock:
        hwnds = [f["hwnd"] for f in fenster_liste() if str(f.get("titel") or "").startswith(FENSTER_TITEL)]
        anordnen(hwnds)


_einstellungen = {"sichtbar": False}


def sichtbar_setzen(an: bool) -> None:
    """Sollen App-Mitglieder ihre Arbeit live in Fenstern zeigen? (gilt fuer den naechsten Lauf)"""
    _einstellungen["sichtbar"] = bool(an)


def gehirn_fabrik(config, system_prompt, registry, tool_ctx, client=None, provider_name=None):
    """Wie providers.build_provider - aber fuer 'app:<id>'."""
    root = Path(getattr(config, "project_root", ".") or ".")
    gid = str(provider_name or "")[len(PREFIX):]
    app = next((a for a in erlaubte(root) if a["id"] == gid), None)
    if app is None:
        raise KiAppsFehler(f"Die App '{gid}' ist nicht (mehr) erlaubt.")
    ordner = root / "data" / "ki_apps" / "arbeit" / time.strftime("%Y%m%d-%H%M%S") / f"{gid}-{uuid.uuid4().hex[:6]}"
    return AppGehirn(app, ordner, system_prompt, sichtbar=_einstellungen["sichtbar"])
