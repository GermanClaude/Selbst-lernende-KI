"""Shell-Befehle so starten, wie sie gemeint sind (Tempo-Befund 19.12.2026, gemessen an Novas echten Gespraechen).

73 % aller Arbeitsschritte sind Shell-Befehle - und viele liefen ins Leere, weil cmd.exe sie anders versteht:
  * Mehrzeiliges: cmd.exe hoert am ersten Zeilenumbruch auf. 'py -c "<Zeile 1>\n<Zeile 2>"' lief als leeres Programm
    und meldete Erfolg ohne Ausgabe; von zwei Befehlszeilen lief nur die erste. Nova hat dann herumprobiert.
  * PowerShell-Befehle (Get-ChildItem | Select-Object ...) landeten in cmd: "falsch geschrieben".
  * 'python' ist auf vielen PCs nur der Platzhalter vom Microsoft Store; der echte Starter heisst 'py'.
vorbereiten() uebersetzt das in einen Start, der genau den geschriebenen Befehl ausfuehrt. Die Rechte-Pruefung laeuft
vorher und auf dem VOLLSTAENDIGEN Originaltext (shell.py) - hier wird nichts ergaenzt, was sie nicht gesehen hat.
Nur Windows; anderswo bleibt der Befehl, wie er ist.
"""
from __future__ import annotations

import os
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Start:
    befehl: str | list[str]
    shell: bool = True
    cwd: str | None = None
    stderr_mit: bool = False                        # "2>&1" abgetrennt: Fehlerausgabe in die Ausgabe
    temp: list[str] = field(default_factory=list)   # danach loeschen

    def aufraeumen(self) -> None:
        for p in self.temp:
            try:
                os.unlink(p)
            except OSError:
                pass


# ------------------------------------------------------------------------------------------ Python finden
def _ist_platzhalter(pfad: str | None) -> bool:
    return not pfad or "windowsapps" in pfad.lower()


def python_start() -> list[str] | None:
    """Das echte Python dieses Rechners: ["py", "-3"], ein echtes python.exe - oder None."""
    if sys.platform != "win32":
        p = shutil.which("python3") or shutil.which("python")
        return [p] if p else None
    if shutil.which("py"):
        return ["py", "-3"]
    for name in ("python", "python3"):
        p = shutil.which(name)
        if not _ist_platzhalter(p):
            return [str(p)]
    return None


_PYTHON_WORT = re.compile(r"(^|[&|(]\s*)python3?(?:\.exe)?(?=\s)", re.I)


def python_ersetzen(befehl: str) -> str:
    """'python ...' -> 'py -3 ...', wenn 'python' hier nur der Store-Platzhalter ist."""
    if not _PYTHON_WORT.search(befehl) or not _ist_platzhalter(shutil.which("python")):
        return befehl
    start = python_start()
    if not start:
        return befehl
    ersatz = " ".join(f'"{t}"' if " " in t else t for t in start)
    return _PYTHON_WORT.sub(lambda m: m.group(1) + ersatz, befehl)


# ------------------------------------------------------------------------------------------ Text zerlegen
def _aussen(text: str):
    """(Index, Zeichen) aller Stellen AUSSERHALB von Anfuehrungszeichen (\\" zaehlt nicht als Ende)."""
    drin = False
    for i, c in enumerate(text):
        if c == '"' and not (drin and i and text[i - 1] == "\\"):
            drin = not drin
            continue
        if not drin:
            yield i, c


def _cd_abtrennen(befehl: str, cwd: str | None) -> tuple[str, str | None]:
    """'cd /d "X" && rest' -> (rest, X). Nur wenn es den Ordner gibt - sonst soll der Befehl selbst meckern."""
    m = re.match(r'\s*cd\s+(?:/d\s+)?(?:"([^"\r\n]+)"|([^\s&|<>"]+))\s*(?:&&|&|;|\r?\n)\s*', befehl, re.I)
    if not m:
        return befehl, cwd
    ziel = Path(os.path.expandvars(m.group(1) or m.group(2)))
    if not ziel.is_absolute() and cwd:
        ziel = Path(cwd) / ziel
    return (befehl[m.end():], str(ziel)) if ziel.is_dir() and befehl[m.end():].strip() else (befehl, cwd)


_UMGEBUNG = re.compile(r"%([^%\s=:]+)%")


def _umgebung_einsetzen(text: str) -> str:
    """%NAME% wie cmd: nur vorhandene Variablen, alles andere (z.B. Python '%d %s') bleibt stehen."""
    return _UMGEBUNG.sub(lambda m: os.environ.get(m.group(1), m.group(0)), text)


def _zeilen_verketten(befehl: str) -> str:
    """Mehrere Befehlszeilen (Umbruch ausserhalb von Anfuehrungszeichen) zu einer cmd-Zeile mit &."""
    umbrueche = [i for i, c in _aussen(befehl) if c == "\n"]
    zeilen, ab = [], 0
    for i in umbrueche + [len(befehl)]:
        zeilen.append(befehl[ab:i].strip("\r\n \t"))
        ab = i + 1
    aus = ""
    for z in zeilen:
        if not z or re.match(r"(rem\b|::)", z, re.I):
            continue
        if not aus:
            aus = z
        elif aus.endswith("^"):
            aus = aus[:-1] + " " + z
        elif aus.endswith(("(", "&", "|")) or z.startswith((")", "&", "|")):
            aus += " " + z
        else:
            aus += " & " + z
    return aus


# ------------------------------------------------------------------------------------------ PowerShell erkennen
_VERBEN = ("get|set|new|remove|select|where|foreach|sort|start|stop|test|copy|move|write|out|convertto|convertfrom|"
           "convert|invoke|import|export|add|clear|measure|format|join|split|resolve|expand|compress|rename|restart|"
           "enable|disable|wait|group|compare|unblock|register|unregister|update|install|uninstall|save|find|show|"
           "push|pop|read|receive|suspend|resume|tee|checkpoint|mount|dismount|debug|trace|limit|reset|repair")
_CMDLET = re.compile(rf"(?:^|[|;&({{]\s*|\n\s*|=\s*)(?:{_VERBEN})-[a-z][a-z]+\b", re.I)
_PS_ANFANG = re.compile(r"^\s*(?:\$[\w:]+\s*=|\$env:|\[[\w.]+\]::|@\(|foreach\s*\(\$|if\s*\(\$)", re.I)
_PS_AUFRUF = re.compile(r"^\s*(?:powershell|pwsh)(?:\.exe)?\b", re.I)


def ist_powershell(befehl: str) -> bool:
    """PowerShell-Befehl ohne 'powershell' davor? Cmdlets zaehlen nur ausserhalb von Anfuehrungszeichen."""
    if _PS_AUFRUF.match(befehl) or re.match(r"\s*cmd(?:\.exe)?\s", befehl, re.I):
        return False
    aussen = "".join(c for _i, c in _aussen(befehl))
    return bool(_PS_ANFANG.match(befehl) or _CMDLET.search(aussen))


def _fuer_powershell(befehl: str) -> str:
    t = re.sub(r"2>\s*nul\b", "2>$null", befehl, flags=re.I)
    t = re.sub(r">\s*nul\b", ">$null", t, flags=re.I)
    t = re.sub(r"(^|[|;&]\s*)dir\s+/", r"\1cmd /c dir /", t, flags=re.I)
    stellen = [i for i, c in _aussen(t) if c == "&" and t[i:i + 2] == "&&"]
    for i in reversed(stellen):
        t = t[:i] + "; if (-not $?) { exit 1 };" + t[i + 2:]
    return "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + _umgebung_einsetzen(t)


# ------------------------------------------------------------------------------------------ Vorbereiten
def _python_datei(code: str) -> str:
    fd, pfad = tempfile.mkstemp(prefix="nova_", suffix=".py")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(code)
    return pfad


def python_code(code: str, cwd: str | None = None) -> Start | None:
    """Ein Python-Skript direkt starten: keine Anfuehrungszeichen-Fallen, keine Laengengrenze. None = kein Python."""
    start = python_start()
    if not start:
        return None
    pfad = _python_datei(code)
    # ueber exec statt als Datei: der Arbeitsordner bleibt der Import-Ordner - wie bei 'python -c'
    lader = f"exec(compile(open({pfad!r},encoding='utf-8').read(),'<skript>','exec'))"
    return Start([*start, "-c", lader], shell=False, cwd=cwd, temp=[pfad])


_PY_C = re.compile(r'((?:^|[&|(]\s*)(?:py|python3?)(?:\.exe)?(?:\s+-[^\sc"][^\s"]*)*\s+)-c\s+"((?:\\.|[^"\\])*)"', re.I | re.S)


def vorbereiten(befehl: str, cwd: str | None = None) -> Start:
    if sys.platform != "win32":
        return Start(befehl, cwd=cwd)
    befehl = python_ersetzen(befehl.strip())
    if ist_powershell(_cd_abtrennen(befehl, cwd)[0]):
        rest, ordner = _cd_abtrennen(befehl, cwd)
        return Start(["powershell", "-NoProfile", "-NonInteractive", "-Command", _fuer_powershell(rest)],
                     shell=False, cwd=ordner)
    if "\n" not in befehl:
        return Start(befehl, cwd=cwd)
    befehl = befehl.replace("\r\n", "\n")
    if any(c == "\n" for _i, c in _aussen(befehl)):
        befehl = _zeilen_verketten(befehl)
        if "\n" not in befehl:
            return Start(befehl, cwd=cwd)
    # Ab hier steckt der Umbruch IN Anfuehrungszeichen (py -c "...", git commit -m "...", powershell -Command "...").
    rest, ordner = _cd_abtrennen(befehl, cwd)
    rest, mit = (rest[:-4].rstrip(), True) if rest.rstrip().endswith("2>&1") else (rest, False)
    rest = rest.strip()
    programm = re.match(r'"([^"\n]+)"|(\S+)', rest)
    ziel = shutil.which((programm.group(1) or programm.group(2)) if programm else "") if programm else None
    if not any(c in "&|<>^" for _i, c in _aussen(rest)) and ziel and ziel.lower().endswith(".exe"):
        return Start(_umgebung_einsetzen(rest), shell=False, cwd=ordner, stderr_mit=mit)   # ohne cmd: Umbruch bleibt
    temp: list[str] = []

    def auslagern(m: re.Match) -> str:
        if "\n" not in m.group(2):
            return m.group(0)
        pfad = _python_datei(_umgebung_einsetzen(m.group(2).replace('\\"', '"')))
        temp.append(pfad)
        return m.group(1) + "-c \"exec(compile(open(r'" + pfad + "',encoding='utf-8').read(),'<skript>','exec'))\""

    return Start(_PY_C.sub(auslagern, befehl), cwd=cwd, temp=temp)
