"""Shell-Werkzeug: fuehrt Systembefehle aus - streng abgesichert.

Laeuft nur, wenn Safe Mode aus ist. Jeder Befehl geht durch die Verbots- und
Erlaubnisliste des PermissionManagers und wird (ausser bei auto_confirm oder
Allowlist) bestaetigt. Mit Timeout, damit nichts haengen bleibt.

Ausgabe landet in temporaeren Dateien statt in Pipes: Programme, die der Befehl
im Hintergrund startet (z.B. 'start notepad', ein Server), erben sonst die Pipe
und das Werkzeug wuerde warten, bis sie beendet sind - also ewig. Beim Timeout
wird der ganze Prozessbaum beendet.

Die Ausgabe wird als Bytes gelesen und selbst dekodiert: Windows-Konsolenbefehle
(dir, ipconfig, ...) schreiben in der Konsolen-Codepage (z.B. cp850, dort ist 0x81
ein "ue"), manche Programme in der ANSI-Codepage cp1252, wsl.exe in UTF-16.
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
import time

from ..cancel import Abgebrochen
from ..geheimnisse import ERSATZ, NICHT_SCHREIBEN, SCHWAERZ_HINWEIS, ausgabe_schwaerzen
from .base import Tool, ToolContext

_TIMEOUT = 120
# Windows: Befehle OHNE eigenes Konsolenfenster starten - sonst blitzt bei jedem Schritt ein schwarzes Fenster
# auf und klaut den Fokus (Owner, 26.12.2026: "reisst mich beim Schreiben/Spielen jedes Mal raus"). Das Programm
# laeuft genauso, nur unsichtbar im Hintergrund.
_KEIN_FENSTER = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_MAX_OUTPUT = 20_000
_MAX_READ_BYTES = 1_000_000
_MAX_BEFEHLE = 20
_MAX_GESAMT = 40_000                 # Ausgabe aller Befehle eines Aufrufs zusammen
_PYTHON = "\x00python\x00"           # interne Marke: dieser Eintrag ist ein Skript, kein Shell-Befehl


def _windows_codepages() -> tuple[list[str], str | None]:
    """(Konsolen-Codepages, ANSI-Codepage), z.B. (['cp850'], 'cp1252')."""
    if sys.platform != "win32":
        return [], None
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        console = []
        for cp in (kernel32.GetConsoleOutputCP(), kernel32.GetOEMCP()):  # 0 = keine Konsole
            if cp and f"cp{cp}" not in console:
                console.append(f"cp{cp}")
        return console, f"cp{kernel32.GetACP()}"
    except Exception:  # noqa: BLE001
        return ["cp850"], "cp1252"


def _looks_like_utf16(data: bytes) -> bool:
    if data.startswith(b"\xff\xfe"):
        return True
    sample = data[:2000]
    odd = sample[1::2]
    return len(odd) >= 4 and odd.count(0) > 0.3 * len(odd)


def _letters(text: str) -> int:
    return sum(1 for c in text if ord(c) > 127 and c.isalpha())


def _has_box_drawing(text: str) -> bool:
    return any("\u2500" <= c <= "\u257f" for c in text)


def _strict(data: bytes, encoding: str | None) -> str | None:
    if not encoding:
        return None
    try:
        return data.decode(encoding)
    except (UnicodeDecodeError, LookupError):
        return None


def _decode(data: bytes | None) -> str:
    """Dekodiert Shell-Ausgabe robust - stuerzt nie wegen fremder Zeichen ab."""
    if not data:
        return ""
    if _looks_like_utf16(data):
        return data.decode("utf-16-le", errors="replace").lstrip("\ufeff")
    text = _strict(data, "utf-8")
    if text is not None:
        return text

    console, ansi = _windows_codepages()
    text = next((t for t in (_strict(data, cp) for cp in console) if t is not None), None)
    ansi_text = _strict(data, ansi)
    if text is None:
        if ansi_text is not None:
            return ansi_text
        return data.decode(console[0] if console else "utf-8", errors="replace")
    # Konsolen-Codepages wie cp850 akzeptieren jedes Byte - deshalb pruefen, ob die
    # ANSI-Lesart echte Buchstaben ergibt (z.B. "Groesse" aus einem Programm, das
    # cp1252 schreibt) statt Zeichensalat. Rahmenlinien (tree) sprechen fuer OEM.
    if ansi_text is not None and ansi_text != text and not _has_box_drawing(text):
        if _letters(ansi_text) > _letters(text):
            return ansi_text
    return text


def _child_env() -> dict[str, str]:
    from ..geheimnisse import umgebung_ohne_geheimnisse

    env = umgebung_ohne_geheimnisse()  # keine API-Schluessel/Tokens an Befehle der KI
    env["PYTHONIOENCODING"] = "utf-8"  # Python-Skripte geben UTF-8 aus (eindeutig lesbar)
    env["WSL_UTF8"] = "1"  # wsl.exe ebenfalls UTF-8 statt UTF-16
    return env


def _kill_tree(proc: subprocess.Popen) -> None:
    """Beendet den Befehl samt allen Programmen, die er gestartet hat."""
    try:
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=15,
                creationflags=_KEIN_FENSTER,   # auch der Abbruch darf kein Fenster aufblitzen lassen
            )
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except Exception:  # noqa: BLE001 - Prozess evtl. schon weg
        pass
    try:
        proc.kill()
    except Exception:  # noqa: BLE001
        pass


def schwaerzen_an(ctx) -> bool:
    return bool(getattr(getattr(getattr(ctx, "permissions", None), "settings", None), "ausgaben_schwaerzen", True))


def _read(fh) -> bytes:
    fh.seek(0)
    return fh.read(_MAX_READ_BYTES)


class ShellTool(Tool):
    name = "shell_befehl"
    description = (
        "Fuehrt einen Befehl in der System-Shell aus und gibt Ausgabe + Rueckgabecode "
        "zurueck. Nutze dies fuer Programme starten, Dinge herunterladen, installieren usw. "
        f"Befehle werden nach {_TIMEOUT} Sekunden abgebrochen; lang laufende Programme "
        "(Server, GUI-Programme) im Hintergrund starten (Windows: start \"\" programm). "
        "Es gibt keine Tastatureingabe: zum Warten unter Windows nicht 'timeout', sondern "
        "'ping -n 6 127.0.0.1 >nul' nutzen. PowerShell-Befehle laufen automatisch in PowerShell. "
        "TEMPO: jeder Aufruf kostet eine Runde - mehrere Befehle zusammen in 'befehle' geben (laufen der Reihe nach, "
        "alle Ausgaben auf einmal); zum Untersuchen/Auswerten/Umbauen EIN Skript in 'python' schreiben, das alles "
        "Noetige auf einmal ausgibt (mehrzeilig, ohne Anfuehrungszeichen-Tricks). Dateien lesen: datei_lesen. "
        "Erfordert, dass der Nutzer gefaehrliche Aktionen freigeschaltet hat."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "befehl": {"type": "string", "description": "Der auszufuehrende Shell-Befehl"},
            "befehle": {"type": "array", "items": {"type": "string"},
                        "description": "Statt 'befehl': mehrere Befehle in einem Aufruf"},
            "python": {"type": "string", "description": "Statt 'befehl': Python-Skript (mehrzeilig), wird direkt ausgefuehrt"},
            "arbeitsverzeichnis": {
                "type": "string",
                "description": "Optionales Verzeichnis, in dem der Befehl laeuft",
            },
        },
        "required": [],
    }

    def run(self, ctx: ToolContext, befehl: str = "", arbeitsverzeichnis: str = "", befehle: list | None = None,
            python: str = "") -> str:
        if isinstance(befehle, str):
            befehle = [befehle]
        liste = [str(b) for b in ([befehl] if befehl else []) + list(befehle or []) if str(b or "").strip()]
        if python and str(python).strip():
            liste.append(_PYTHON + str(python))
        if not liste:
            return "Bitte 'befehl', 'befehle' oder 'python' angeben."
        if len(liste) == 1:
            return self._einer(ctx, liste[0], arbeitsverzeichnis)
        if len(liste) > _MAX_BEFEHLE:
            return f"Hoechstens {_MAX_BEFEHLE} Befehle je Aufruf - teil es auf oder nimm ein 'python'-Skript."
        teile, platz = [], _MAX_GESAMT
        for i, b in enumerate(liste, 1):
            aus = self._einer(ctx, b, arbeitsverzeichnis)
            kopf = "Python-Skript" if b.startswith(_PYTHON) else " ".join(b.split())[:120]
            if len(aus) > max(2000, platz):
                aus = aus[:max(2000, platz)] + "\n...(gekuerzt)"
            platz -= len(aus)
            teile.append(f"### {i}) {kopf}\n{aus}")
        return "\n".join(teile)

    def _einer(self, ctx: ToolContext, befehl: str, arbeitsverzeichnis: str = "") -> str:
        from .. import shell_start

        skript = befehl[len(_PYTHON):] if befehl.startswith(_PYTHON) else ""
        if ERSATZ in befehl:
            return NICHT_SCHREIBEN
        if skript:
            befehl = f'py -3 -c "{skript}"'        # so sieht es die Rechte-Pruefung (und der Mensch in der Rueckfrage)
        cwd = None
        if arbeitsverzeichnis:
            cwd = str(ctx.permissions.resolve_path(arbeitsverzeichnis, must_exist=True))
        else:
            # Ohne Angabe laufen Befehle im Arbeitsordner (wie bei einem Projektordner), nicht
            # dort, wo die KI.exe zufaellig gestartet wurde.
            basis = getattr(ctx.permissions, "workspace_root", None)
            if basis and os.path.isdir(str(basis)):
                cwd = str(basis)
        decision = ctx.permissions.check_shell(befehl, cwd=cwd)
        if not decision.allowed:
            return f"Nicht ausgefuehrt: {decision.reason}"
        # Folgenabschaetzung: vor Eingriffen in den Windows-Start erst einen Wiederherstellungspunkt anlegen.
        from ..folgen import befehl_einschaetzen, vorsorge

        folge = befehl_einschaetzen(befehl)
        notiz = ""
        if (folge is not None and folge.vorsorge
                and bool(getattr(getattr(ctx.permissions, "settings", None), "folgen_warnen", True))):
            notiz = vorsorge(folge.titel)

        extra = {"creationflags": _KEIN_FENSTER} if sys.platform == "win32" else {"start_new_session": True}
        timed_out = False
        start = shell_start.python_code(skript, cwd) if skript else shell_start.vorbereiten(befehl, cwd)
        if start is None:
            return "Auf diesem PC ist kein Python installiert - nimm PowerShell oder installiere es (nach Rueckfrage)."
        with tempfile.TemporaryFile() as out_fh, tempfile.TemporaryFile() as err_fh:
            try:
                proc = subprocess.Popen(
                    start.befehl,
                    shell=start.shell,
                    stdin=subprocess.DEVNULL,  # Befehle, die auf Eingabe warten, haengen nicht
                    stdout=out_fh,
                    stderr=out_fh if start.stderr_mit else err_fh,
                    cwd=start.cwd,
                    env=_child_env(),
                    **extra,
                )
            except OSError as exc:
                start.aufraeumen()
                return f"Ging nicht: {exc}"
            cancel = ctx.extra.get("cancel_event")
            deadline = time.monotonic() + _TIMEOUT
            while True:
                try:
                    proc.wait(timeout=0.25)
                    break
                except subprocess.TimeoutExpired:
                    if cancel is not None and cancel.is_set():  # Stopp-Knopf der App
                        _kill_tree(proc)
                        start.aufraeumen()
                        raise Abgebrochen()
                    if time.monotonic() >= deadline:
                        timed_out = True
                        _kill_tree(proc)
                        try:
                            proc.wait(timeout=10)
                        except subprocess.TimeoutExpired:
                            pass
                        break
            out, err = _decode(_read(out_fh)), _decode(_read(err_fh))
        geheim = 0
        if schwaerzen_an(ctx):           # mit Rand schwaerzen, DANN kuerzen - sonst bliebe ein halber Schluessel stehen
            (out, a), (err, b) = (ausgabe_schwaerzen(t[:_MAX_OUTPUT + 5000], befehl) for t in (out, err))
            geheim = a + b
        out, err = out[:_MAX_OUTPUT], err[:_MAX_OUTPUT]
        start.aufraeumen()

        if timed_out:
            parts = [f"Abgebrochen: Befehl lief laenger als {_TIMEOUT} Sekunden und wurde beendet."]
        else:
            parts = [f"Rueckgabecode: {proc.returncode}"]
        if notiz:
            parts.insert(0, notiz)
        if out:
            parts.append(f"Ausgabe:\n{out}")
        if err:
            parts.append(f"Fehlerausgabe:\n{err}")
        if not out and not err and not timed_out:
            parts.append("(keine Ausgabe)")
        return "\n".join(parts) + (SCHWAERZ_HINWEIS.format(n=geheim) if geheim else "")


def register(registry) -> None:
    registry.register(ShellTool())
