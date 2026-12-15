"""Sicherheits-Check: sucht Spuren von Malware, Spyware, Trojanern und Infostealern.

Nur lesen - hier wird nie etwas geloescht, verschoben oder veraendert. Ablauf:

  1. sammeln()   - ein PowerShell-Skript sammelt Rohdaten (Windows-Defender-Status und -Funde,
                   Autostarts, geplante Aufgaben, laufende Programme, neue Programmdateien,
                   Netzwerkverbindungen, hosts-Datei, Browser-Erweiterungen)
  2. signaturen()- prueft bei verdaechtigen Kandidaten die digitale Signatur
  3. bewerten()  - Faustregeln machen daraus nummerierte Funde (hoch / mittel / niedrig)
  4. bericht()   - Text fuer Nova und fuer dich; Nova bewertet die Funde danach fachlich

datei_pruefen() prueft eine einzelne Datei (Signatur, SHA256, Windows Defender ohne Bereinigen).
Die Faustregeln sind bewusst vorsichtig: Sie liefern Hinweise, keine Urteile.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from .logging_setup import get_logger

logger = get_logger()

STUFEN = ("hoch", "mittel", "niedrig")
STUFE_TEXT = {"hoch": "HOCH", "mittel": "MITTEL", "niedrig": "niedrig"}

# Programmdateien und Skripte, die bei neuen Dateien interessant sind.
ENDUNGEN = (".exe", ".dll", ".scr", ".com", ".pif", ".bat", ".cmd", ".ps1", ".vbs", ".vbe", ".js", ".jse",
            ".wsf", ".hta", ".lnk", ".msi", ".jar")
_PROGRAMM_ENDUNGEN = (".exe", ".dll", ".scr", ".com", ".pif", ".msi")

# Echte Windows-Programme - liegen sie woanders, ist das eine bekannte Tarnung.
_SYSTEM_NAMEN = {"svchost.exe", "lsass.exe", "csrss.exe", "winlogon.exe", "services.exe", "smss.exe",
                 "wininit.exe", "explorer.exe", "rundll32.exe", "dllhost.exe", "conhost.exe", "taskhostw.exe",
                 "spoolsv.exe", "lsm.exe", "dwm.exe", "sihost.exe", "ctfmon.exe", "runtimebroker.exe",
                 "searchindexer.exe", "wuauclt.exe", "msmpeng.exe"}
_SKRIPT_HOSTS = {"wscript.exe", "cscript.exe", "mshta.exe", "powershell.exe", "pwsh.exe", "cmd.exe",
                 "regsvr32.exe", "rundll32.exe"}

# Typische Muster in Autostarts von Schadsoftware (versteckte/verschluesselte Befehle, Nachladen aus dem Netz).
_GEFAEHRLICHE_BEFEHLE = [
    (re.compile(r"-e(nc(odedcommand)?)?\s+[A-Za-z0-9+/=]{20,}", re.I), "verschluesselter PowerShell-Befehl"),
    (re.compile(r"\b(iex|invoke-expression)\b", re.I), "fuehrt nachgeladenen Code aus (Invoke-Expression)"),
    (re.compile(r"downloadstring|downloadfile|invoke-webrequest|\biwr\b|net\.webclient|start-bitstransfer",
                re.I), "laedt etwas aus dem Internet nach"),
    (re.compile(r"frombase64string", re.I), "entschluesselt versteckten Inhalt (Base64)"),
    (re.compile(r"-w(indowstyle)?\s+h(idden)?\b", re.I), "startet unsichtbar (verstecktes Fenster)"),
    (re.compile(r"-ex(ecutionpolicy)?\s+bypass", re.I), "umgeht die Skript-Sperre (ExecutionPolicy Bypass)"),
    (re.compile(r"mshta(\.exe)?\s+\S*(https?:|javascript:|vbscript:)", re.I), "mshta mit Internet-/Skript-Code"),
    (re.compile(r"regsvr32(\.exe)?.*(/i:\s*https?:|scrobj)", re.I), "regsvr32-Trick (laedt Code aus dem Netz)"),
    (re.compile(r"rundll32(\.exe)?.*javascript:", re.I), "rundll32 mit Skript-Code"),
    (re.compile(r"certutil(\.exe)?.*-(urlcache|decode)", re.I), "certutil zum Herunterladen/Entschluesseln"),
    (re.compile(r"bitsadmin(\.exe)?.*/transfer", re.I), "bitsadmin zum Herunterladen"),
    (re.compile(r"\b(curl|wget)(\.exe)?\b.*https?://", re.I), "laedt mit curl/wget aus dem Internet"),
]
# Namen, hinter denen sich oft Schadsoftware versteckt (Cheats, Cracks, "kostenlose" Extras). Verglichen werden
# GANZE Wortteile des Namens (getrennt an Zeichen, Ziffern und Gross-/Kleinschreibung) - "libraryloader.dll",
# "Nova-Codegenerator.exe" oder "valuegenerator" sind keine Treffer mehr (vorher hunderte Fehlalarme).
_TARN_WOERTER = {"crack": "Crack", "cracked": "Crack", "keygen": "Keygen", "kmspico": "KMSpico", "kms": "KMS-Aktivierer",
                 "activator": "Aktivierer", "spoofer": "Spoofer", "aimbot": "Aimbot", "wallhack": "Wallhack",
                 "executor": "Executor", "cheat": "Cheat", "cheats": "Cheat", "hack": "Hack", "hacks": "Hack",
                 "hacked": "Hack", "injector": "Injector", "trainer": "Trainer",
                 "modmenu": "Mod-Men\u00fc", "robux": "Robux", "vbucks": "V-Bucks", "nitrogen": "Nitro-Generator"}
# Nur zusammen mit "free"/"nitro"/"robux" verdaechtig - allein sind das normale Programmnamen (Mod-Loader, Unlocker).
_TARN_ZUSATZ = {"loader", "generator", "gen", "unlocker", "bypass"}
# Nur Programme (keine Skripte/Bibliotheken: "suche_injector.ps1", "javax.inject.jar" sind Werkzeuge/Quelltext).
_TARN_ENDUNGEN = (".exe", ".scr", ".com", ".pif", ".msi", ".jar")
_WORTTEIL = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])")


def tarn_wort(name: str) -> str | None:
    """Das Tarnwort im Dateinamen (z.B. 'Crack', 'Robux') - oder None."""
    stamm = Path(name.replace("\\", "/")).stem
    teile = [t.lower() for t in _WORTTEIL.findall(stamm)]
    paare = [a + b for a, b in zip(teile, teile[1:])]
    for t in teile + paare:
        if t in _TARN_WOERTER:
            return _TARN_WOERTER[t]
    if "free" in teile and any(t in teile for t in ("nitro", "vbuck", "gems", "skins")):
        return "Free-Nitro/Skins"
    if "nitro" in teile and _TARN_ZUSATZ & set(teile):
        return "Nitro-Generator"
    return None


# Echte Windows-Programme, die AUSSER im Windows-Ordner auch hier legitim liegen (Defender aktualisiert sich
# z.B. nach ProgramData\Microsoft\Windows Defender\Platform\<Version>).
_SYSTEM_AUSNAHMEN = {"msmpeng.exe": ("\\programdata\\microsoft\\windows defender\\platform\\",
                                     "\\program files\\windows defender\\")}
_SYSTEM_ROLLE = {"svchost.exe": "startet Windows-Dienste", "lsass.exe": "verwaltet Anmeldungen und Passw\u00f6rter",
                 "csrss.exe": "Windows-Kernprozess", "winlogon.exe": "Windows-Anmeldung",
                 "services.exe": "Dienst-Verwaltung", "smss.exe": "Sitzungs-Start", "wininit.exe": "Windows-Start",
                 "explorer.exe": "Explorer und Taskleiste", "rundll32.exe": "startet Funktionen aus DLL-Dateien",
                 "dllhost.exe": "COM-Hilfsprozess", "conhost.exe": "Konsolenfenster",
                 "taskhostw.exe": "geplante Aufgaben", "spoolsv.exe": "Druckwarteschlange",
                 "dwm.exe": "Fenster-Darstellung", "msmpeng.exe": "Windows Defender",
                 "searchindexer.exe": "Windows-Suche", "runtimebroker.exe": "App-Berechtigungen"}
_DOPPEL_ART = {"pdf": "ein PDF-Dokument", "doc": "ein Word-Dokument", "docx": "ein Word-Dokument",
               "xls": "eine Excel-Tabelle", "xlsx": "eine Excel-Tabelle", "ppt": "eine Pr\u00e4sentation",
               "pptx": "eine Pr\u00e4sentation", "jpg": "ein Bild", "jpeg": "ein Bild", "png": "ein Bild", "gif": "ein Bild",
               "txt": "eine Textdatei", "mp3": "ein Musikst\u00fcck", "mp4": "ein Video", "avi": "ein Video",
               "mkv": "ein Video", "zip": "ein Archiv", "rar": "ein Archiv", "7z": "ein Archiv"}
_DOPPEL_ZIEL = {"exe": "ein Programm", "scr": "ein Programm", "com": "ein Programm", "pif": "ein Programm",
                "bat": "ein Befehlsskript", "cmd": "ein Befehlsskript", "lnk": "eine Verkn\u00fcpfung (kann jeden Befehl starten)"}
_DOPPELTE_ENDUNG = re.compile(r"\.(pdf|docx?|xlsx?|pptx?|jpe?g|png|gif|txt|mp3|mp4|avi|mkv|zip|rar|7z)"
                              r"\s*\.(exe|scr|com|pif|bat|cmd|js|jse|vbs|vbe|hta|lnk)$", re.I)
_HEX_NAME = re.compile(r"^(?=.*\d)[a-f0-9]{12,}$", re.I)


def zufalls_name(stamm: str) -> bool:
    """Wirkt der Name ausgewuerfelt (z.B. 'x7k2m9p4q1', 'a3f9c0e1b2d4')? Normale Namen mit einer
    Versionsnummer ('vcruntime140', 'python314') zaehlen nicht."""
    s = stamm.lower()
    if _HEX_NAME.match(s):
        return True
    if len(s) < 8 or not s.isalnum():
        return False
    wechsel = sum(1 for a, b in zip(s, s[1:]) if a.isdigit() != b.isdigit())
    return wechsel >= 4
# Geheimnisse in Befehlszeilen (Tokens, Passwoerter) nie an die KI.
_GEHEIM = [
    (re.compile(r"(?i)((?:pass(?:word|wort)?|pwd|token|secret|api[-_]?key|key)\s*[=:]\s*)\S+"), r"\1…"),
    (re.compile(r"(?<![A-Za-z0-9+/_\-])[A-Za-z0-9+/_\-]{40,}={0,2}"), "…"),
]
_SPEICHER_ORDNER = "sicherheit"


@dataclass
class Fund:
    stufe: str                 # "hoch" | "mittel" | "niedrig"
    bereich: str               # "Virenschutz", "Autostart", "Aufgabe", "Programm", "Datei", "Netzwerk", "hosts", "Browser"
    titel: str
    pfad: str = ""
    gruende: list[str] = field(default_factory=list)

    def zeilen(self, nummer: int) -> list[str]:
        kopf = f"[{nummer}] {STUFE_TEXT.get(self.stufe, self.stufe)} - {self.bereich}: {self.titel}"
        aus = [kopf]
        if self.pfad and self.pfad not in self.titel:
            aus.append(f"     Ort: {self.pfad}")
        aus += [f"     - {g}" for g in self.gruende]
        return aus


# ---------------------------------------------------------------------------
#  Hilfen
# ---------------------------------------------------------------------------
def geheimnisse_entfernen(text: str) -> str:
    text = text or ""
    for muster, ersatz in _GEHEIM:
        text = muster.sub(ersatz, text)
    return text


def _kurz(text: str, laenge: int = 220) -> str:
    text = geheimnisse_entfernen(" ".join((text or "").split()))
    return text if len(text) <= laenge else text[: laenge - 1] + "…"


def programm_aus_befehl(befehl: str) -> str:
    """'"C:\\x\\a.exe" --flag' -> 'C:\\x\\a.exe'; auch ohne Anfuehrungszeichen und mit Leerzeichen im Pfad."""
    befehl = (befehl or "").strip()
    if not befehl:
        return ""
    if befehl.startswith('"'):
        ende = befehl.find('"', 1)
        return befehl[1:ende] if ende > 0 else befehl[1:]
    treffer = re.match(r"(.+?\.(exe|com|bat|cmd|vbs|js|ps1|scr|lnk))(\s|$)", befehl, re.I)
    if treffer:
        return treffer.group(1)
    return befehl.split()[0]


def _env_pfad(pfad: str) -> str:
    pfad = os.path.expandvars(pfad or "").strip().strip('"')
    return pfad[4:] if pfad.startswith(("\\\\?\\", "\\??\\")) else pfad  # \\?\C:\... -> C:\...


def _norm(pfad: str) -> str:
    return _env_pfad(pfad).replace("/", "\\").lower().rstrip("\\")


@dataclass
class Orte:
    """Wichtige Ordner (klein geschrieben, ohne \\ am Ende). Im Test frei vorgebbar."""

    windows: str = "c:\\windows"
    benutzer: str = ""
    temp: list[str] = field(default_factory=list)
    beschreibbar: list[str] = field(default_factory=list)  # Ordner, in die jedes Programm schreiben kann
    downloads: str = ""

    @classmethod
    def aus_umgebung(cls) -> Orte:
        profil = _norm(os.environ.get("USERPROFILE", ""))
        temp = [_norm(p) for p in (os.environ.get("TEMP", ""), os.environ.get("TMP", ""), "C:\\Windows\\Temp") if p]
        beschreibbar = [p for p in (profil, _norm(os.environ.get("ProgramData", "C:\\ProgramData")),
                                    _norm(os.environ.get("PUBLIC", "C:\\Users\\Public")), *temp) if p]
        return cls(windows=_norm(os.environ.get("SystemRoot", "C:\\Windows")), benutzer=profil,
                   temp=sorted(set(temp)), beschreibbar=sorted(set(beschreibbar)),
                   downloads=profil + "\\downloads" if profil else "")

    def unter(self, pfad: str, ordner: str) -> bool:
        p = _norm(pfad)
        return bool(ordner) and (p == ordner or p.startswith(ordner + "\\"))

    def in_temp(self, pfad: str) -> bool:
        return any(self.unter(pfad, t) for t in self.temp)

    def im_benutzerordner(self, pfad: str) -> bool:
        return any(self.unter(pfad, b) for b in self.beschreibbar)


def _signiert(sig: dict | None) -> bool | None:
    """True = gueltig signiert, False = nicht/ungueltig signiert, None = unbekannt."""
    if not sig:
        return None
    status = str(sig.get("status", ""))
    if status == "Valid":
        return True
    if status in ("NotSigned", "HashMismatch", "NotTrusted", "Incompatible", "UnknownError"):
        return False
    return None


def _signatur_text(sig: dict | None) -> str:
    if not sig:
        return ""
    status = str(sig.get("status", ""))
    if status == "Valid":
        return f"digital signiert von {sig.get('signer') or 'unbekannt'}"
    return {"NotSigned": "nicht digital signiert", "HashMismatch": "Signatur passt nicht zur Datei (veraendert!)",
            "NotTrusted": "Signatur nicht vertrauenswuerdig",
            # Windows kann bei dieser Datei gar keine Signatur lesen (z.B. Text/PDF/kaputter Programm-Kopf)
            "UnknownError": "Signatur nicht pruefbar (Dateiart kann keine Signatur tragen oder ist beschaedigt)",
            "NotSupportedFileFormat": "Signatur nicht pruefbar (Dateiart kann keine Signatur tragen)",
            "Incompatible": "Signatur nicht pruefbar (Dateiart kann keine Signatur tragen)",
            }.get(status, f"Signatur: {status}")


# ---------------------------------------------------------------------------
#  1) Sammeln (PowerShell, nur lesen)
# ---------------------------------------------------------------------------
_SAMMEL_SKRIPT = r"""
$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$tage = [int]$env:NOVA_TAGE; $tiefe = [int]$env:NOVA_TIEFE; $budget = [int]$env:NOVA_SEKUNDEN
$seit = (Get-Date).AddDays(-$tage)
$r = [ordered]@{}

# Virenschutz
try {
  $s = Get-MpComputerStatus -ErrorAction Stop
  $r.defender = [ordered]@{ aktiv = [bool]$s.AntivirusEnabled; echtzeit = [bool]$s.RealTimeProtectionEnabled;
    manipulationsschutz = [bool]$s.IsTamperProtected; signaturen = [string]$s.AntivirusSignatureLastUpdated.ToString('s');
    schnellscan = $(if ($s.QuickScanEndTime) { $s.QuickScanEndTime.ToString('s') } else { '' });
    vollscan = $(if ($s.FullScanEndTime) { $s.FullScanEndTime.ToString('s') } else { '' }) }
} catch { $r.defender = $null }
$namen = @{}; Get-MpThreat | ForEach-Object { $namen[[string]$_.ThreatID] = @{ n = [string]$_.ThreatName; a = [bool]$_.IsActive; x = [bool]$_.DidThreatExecute } }
$r.defender_funde = @(Get-MpThreatDetection | Where-Object { $_.InitialDetectionTime -gt (Get-Date).AddDays(-30) } |
  Sort-Object InitialDetectionTime -Descending | Select-Object -First 40 | ForEach-Object {
    $t = $namen[[string]$_.ThreatID]
    $dateien = @($_.Resources | Where-Object { $_ -like 'file:_*' } | ForEach-Object { $_.Substring(6) })
    [ordered]@{ zeit = $_.InitialDetectionTime.ToString('s'); name = $(if ($t) { $t.n } else { [string]$_.ThreatID });
      aktiv = $(if ($t) { $t.a } else { $false }); ausgefuehrt = $(if ($t) { $t.x } else { $false });
      erfolg = [bool]$_.ActionSuccess; dateien = $dateien;
      noch_da = @($dateien | Where-Object { Test-Path -LiteralPath $_ }) } })

# Autostarts
$auto = New-Object System.Collections.ArrayList
foreach ($k in 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run','HKCU:\Software\Microsoft\Windows\CurrentVersion\RunOnce',
               'HKLM:\Software\Microsoft\Windows\CurrentVersion\Run','HKLM:\Software\Microsoft\Windows\CurrentVersion\RunOnce',
               'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run') {
  $p = Get-ItemProperty -LiteralPath $k
  if ($p) { $p.PSObject.Properties | Where-Object { $_.Name -notlike 'PS*' } | ForEach-Object {
    [void]$auto.Add([ordered]@{ art = 'registry'; name = $_.Name; befehl = [string]$_.Value; ort = $k }) } }
}
$wl = Get-ItemProperty -LiteralPath 'HKLM:\Software\Microsoft\Windows NT\CurrentVersion\Winlogon'
if ($wl) { [void]$auto.Add([ordered]@{ art = 'winlogon'; name = 'Shell'; befehl = [string]$wl.Shell; ort = 'Winlogon' })
           [void]$auto.Add([ordered]@{ art = 'winlogon'; name = 'Userinit'; befehl = [string]$wl.Userinit; ort = 'Winlogon' }) }
$sh = New-Object -ComObject WScript.Shell
foreach ($d in [Environment]::GetFolderPath('Startup'), [Environment]::GetFolderPath('CommonStartup')) {
  if ($d -and (Test-Path -LiteralPath $d)) { Get-ChildItem -LiteralPath $d -File -Force | Where-Object { $_.Name -ne 'desktop.ini' } | ForEach-Object {
    $b = $_.FullName
    if ($_.Extension -ieq '.lnk') { $l = $sh.CreateShortcut($_.FullName); $b = ('"' + $l.TargetPath + '" ' + $l.Arguments).Trim() }
    [void]$auto.Add([ordered]@{ art = 'ordner'; name = $_.Name; befehl = $b; ort = $d }) } }
}
Get-ScheduledTask | Where-Object { $_.TaskPath -notlike '\Microsoft\*' } | ForEach-Object {
  $t = $_
  foreach ($a in $t.Actions) { if ($a.Execute) {
    [void]$auto.Add([ordered]@{ art = 'aufgabe'; name = ($t.TaskPath + $t.TaskName); befehl = ([string]$a.Execute + ' ' + [string]$a.Arguments).Trim();
      ort = [string]$t.State }) } }
}
$r.autostart = @($auto)

# Laufende Programme
$r.prozesse = @(Get-CimInstance Win32_Process | ForEach-Object {
  $c = [string]$_.CommandLine; if ($c.Length -gt 500) { $c = $c.Substring(0, 500) }
  [ordered]@{ pid = [int]$_.ProcessId; eltern = [int]$_.ParentProcessId; name = [string]$_.Name; pfad = [string]$_.ExecutablePath; befehl = $c } })

# Netzwerk
$r.netz = @(Get-NetTCPConnection -State Listen, Established | Select-Object -First 600 | ForEach-Object {
  [ordered]@{ pid = [int]$_.OwningProcess; lokal = [string]$_.LocalAddress; port = [int]$_.LocalPort;
    gegen = [string]$_.RemoteAddress; gport = [int]$_.RemotePort; zustand = [string]$_.State } })

# hosts-Datei
$h = Join-Path $env:SystemRoot 'System32\drivers\etc\hosts'
$r.hosts = @(Get-Content -LiteralPath $h | Where-Object { $_.Trim() -and -not $_.Trim().StartsWith('#') } | Select-Object -First 200)

# Browser-Erweiterungen (Chromium: Chrome/Edge/Brave/Vivaldi/Opera) - nur lesen.
$ext = New-Object System.Collections.ArrayList
# Von einem Programm/einer Richtlinie erzwungene oder extern registrierte Erweiterungen (haeufiger Adware-Trick).
$forced = @{}
foreach ($hive in 'HKLM:', 'HKCU:') {
  foreach ($prod in 'Google\Chrome', 'Microsoft\Edge', 'BraveSoftware\Brave') {
    try { (Get-ItemProperty -LiteralPath ($hive + '\SOFTWARE\Policies\' + $prod + '\ExtensionInstallForcelist')).PSObject.Properties |
      Where-Object { $_.Name -notlike 'PS*' } | ForEach-Object {
        $id = ([string]$_.Value -split ';')[0].Trim(); if ($id) { $forced[$id] = $true } } } catch {}
  }
  foreach ($prod in 'Google\Chrome\Extensions', 'Microsoft\Edge\Extensions', 'Wow6432Node\Google\Chrome\Extensions') {
    try { Get-ChildItem -LiteralPath ($hive + '\SOFTWARE\' + $prod) | ForEach-Object { $forced[$_.PSChildName] = $true } } catch {}
  }
}
function Lies-Manifest($mfPfad, $browser, $profil, $id, $extern) {
  try { $m = Get-Content -LiteralPath $mfPfad -Raw -Encoding UTF8 | ConvertFrom-Json } catch { return }
  $name = [string]$m.name
  if ($name -like '__MSG_*') {
    $key = ($name -replace '^__MSG_', '') -replace '__$', ''
    $loc = [string]$m.default_locale; if (-not $loc) { $loc = 'en' }
    $dir = Split-Path $mfPfad
    foreach ($l in @($loc, 'en', 'en_US')) {
      $msgs = Join-Path $dir ('_locales\' + $l + '\messages.json')
      if (Test-Path -LiteralPath $msgs) {
        try { $mj = Get-Content -LiteralPath $msgs -Raw -Encoding UTF8 | ConvertFrom-Json
          $eintrag = $mj.$key; if ($eintrag -and $eintrag.message) { $name = [string]$eintrag.message; break } } catch {}
      }
    }
  }
  $perm = @(); if ($m.permissions) { $perm = @($m.permissions | Where-Object { $_ -is [string] }) }
  $wirte = @(); if ($m.host_permissions) { $wirte = @([string[]]$m.host_permissions) }
  $wirte += @($perm | Where-Object { $_ -match '://' -or $_ -eq '<all_urls>' })
  [void]$ext.Add([ordered]@{ browser = $browser; profil = $profil; id = $id; name = $name;
    version = [string]$m.version;
    berechtigungen = @($perm | Where-Object { $_ -notmatch '://' -and $_ -ne '<all_urls>' });
    host_rechte = @($wirte); extern = [bool]$extern })
}
$basen = @(
  @{ b = 'Chrome';   p = (Join-Path $env:LOCALAPPDATA 'Google\Chrome\User Data') },
  @{ b = 'Edge';     p = (Join-Path $env:LOCALAPPDATA 'Microsoft\Edge\User Data') },
  @{ b = 'Brave';    p = (Join-Path $env:LOCALAPPDATA 'BraveSoftware\Brave-Browser\User Data') },
  @{ b = 'Vivaldi';  p = (Join-Path $env:LOCALAPPDATA 'Vivaldi\User Data') },
  @{ b = 'Opera';    p = (Join-Path $env:APPDATA 'Opera Software\Opera Stable') },
  @{ b = 'Opera GX'; p = (Join-Path $env:APPDATA 'Opera Software\Opera GX Stable') })
foreach ($base in $basen) {
  if (-not (Test-Path -LiteralPath $base.p)) { continue }
  $profs = @(Get-ChildItem -LiteralPath $base.p -Directory | Where-Object { $_.Name -eq 'Default' -or $_.Name -like 'Profile *' })
  if (-not $profs) { $profs = @(Get-Item -LiteralPath $base.p) }
  foreach ($pf in $profs) {
    $extDir = Join-Path $pf.FullName 'Extensions'
    if (-not (Test-Path -LiteralPath $extDir)) { continue }
    foreach ($idDir in (Get-ChildItem -LiteralPath $extDir -Directory)) {
      if ($idDir.Name -eq 'Temp') { continue }
      $ver = Get-ChildItem -LiteralPath $idDir.FullName -Directory | Sort-Object Name | Select-Object -Last 1
      if (-not $ver) { continue }
      $mf = Join-Path $ver.FullName 'manifest.json'
      if (Test-Path -LiteralPath $mf) { Lies-Manifest $mf $base.b $pf.Name $idDir.Name ($forced.ContainsKey($idDir.Name)) }
    }
  }
}
$r.erweiterungen = @($ext)

# Neue Programmdateien (mit Zeitbudget)
$endungen = @('__ENDUNGEN__')
$ueberspringen = @('node_modules','.git','.venv','venv','site-packages','__pycache__','cache','code cache','gpucache',
  'packages','windowsapps','steamapps','shadercache','dxcache','nvidia','crashpad','ebwebview','service worker','indexeddb')
$uhr = [Diagnostics.Stopwatch]::StartNew()
$funde = New-Object System.Collections.ArrayList
$gesehen = @{}
function Lauf([string]$d, [int]$t) {
  if ($uhr.Elapsed.TotalSeconds -gt $budget -or $funde.Count -ge 800) { return }
  if ($gesehen.ContainsKey($d.ToLower())) { return }; $gesehen[$d.ToLower()] = 1
  try { foreach ($f in [IO.Directory]::EnumerateFiles($d)) {
    $e = [IO.Path]::GetExtension($f).ToLower()
    if ($endungen -contains $e) { $i = New-Object IO.FileInfo $f
      if ($i.CreationTime -gt $seit -or $i.LastWriteTime -gt $seit) {
        [void]$funde.Add([ordered]@{ pfad = $f; groesse = [int64]$i.Length; erstellt = $i.CreationTime.ToString('s');
          versteckt = [bool]($i.Attributes -band [IO.FileAttributes]::Hidden) }) } } } } catch {}
  if ($t -le 0) { return }
  try { foreach ($s in [IO.Directory]::EnumerateDirectories($d)) {
    if ($ueberspringen -contains ([IO.Path]::GetFileName($s)).ToLower()) { continue }
    if (([IO.File]::GetAttributes($s)) -band [IO.FileAttributes]::ReparsePoint) { continue }
    Lauf $s ($t - 1) } } catch {}
}
$profil = $env:USERPROFILE
foreach ($z in @(@((Join-Path $profil 'Downloads'), ($tiefe + 1)), @([Environment]::GetFolderPath('Desktop'), $tiefe),
                 @($env:TEMP, $tiefe), @($env:APPDATA, $tiefe), @($env:LOCALAPPDATA, $tiefe),
                 @($env:ProgramData, ($tiefe - 1)), @($env:PUBLIC, $tiefe))) {
  if ($z[0] -and (Test-Path -LiteralPath $z[0])) { Lauf $z[0] $z[1] }
}
$r.dateien = @($funde)
$r.dateien_abgebrochen = ($uhr.Elapsed.TotalSeconds -gt $budget)
$r | ConvertTo-Json -Depth 6 -Compress
"""

_SIGNATUR_SKRIPT = r"""
$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$aus = @{}
foreach ($p in (Get-Content -LiteralPath $env:NOVA_LISTE -Encoding UTF8 | ConvertFrom-Json)) {
  if (Test-Path -LiteralPath $p) { $s = Get-AuthenticodeSignature -LiteralPath $p
    $n = ''; if ($s.SignerCertificate) { $n = ($s.SignerCertificate.Subject -replace '^CN=("?)([^,"]+)\1.*', '$2') }
    $aus[$p] = @{ status = [string]$s.Status; signer = $n } } else { $aus[$p] = @{ status = 'Fehlt'; signer = '' } }
}
$aus | ConvertTo-Json -Depth 3 -Compress
"""


def _powershell(skript: str, env: dict[str, str], timeout: int) -> str:
    kodiert = base64.b64encode(skript.encode("utf-16-le")).decode("ascii")
    umgebung = {**os.environ, **env}
    proc = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                           "-EncodedCommand", kodiert],
                          capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL, env=umgebung,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    text = proc.stdout.decode("utf-8", errors="replace").strip().lstrip("\ufeff")
    # Nur die letzte Zeile ist das JSON (falls doch etwas anderes ausgegeben wurde).
    zeilen = [z for z in text.splitlines() if z.strip()]
    return zeilen[-1] if zeilen else ""


def sammeln(gruendlich: bool = False) -> dict:
    if sys.platform != "win32":
        raise RuntimeError("Der Sicherheits-Check geht (vorerst) nur unter Windows.")
    skript = _SAMMEL_SKRIPT.replace("'__ENDUNGEN__'", ",".join(f"'{e}'" for e in ENDUNGEN))
    env = {"NOVA_TAGE": "30" if gruendlich else "7", "NOVA_TIEFE": "5" if gruendlich else "3",
           "NOVA_SEKUNDEN": "150" if gruendlich else "45"}
    roh = _powershell(skript, env, timeout=300 if gruendlich else 150)
    try:
        daten = json.loads(roh)
    except json.JSONDecodeError as exc:
        logger.warning("Sicherheits-Check: Ausgabe nicht lesbar: %r", roh[:300])
        raise RuntimeError("Die Daten vom PC liessen sich nicht lesen.") from exc
    return daten if isinstance(daten, dict) else {}


MAX_SIGNATUREN = 400  # mehr dauert zu lange - die wichtigsten (Prozesse, Autostarts, .exe) zuerst


def signaturen(pfade: list[str]) -> dict[str, dict]:
    pfade = list(dict.fromkeys(p for p in pfade if p))[:MAX_SIGNATUREN]
    if not pfade or sys.platform != "win32":
        return {}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as datei:
        json.dump(pfade, datei)
        liste = datei.name
    try:
        roh = _powershell(_SIGNATUR_SKRIPT, {"NOVA_LISTE": liste}, timeout=180)
        daten = json.loads(roh) if roh else {}
        return {k.lower(): v for k, v in daten.items()} if isinstance(daten, dict) else {}
    except (json.JSONDecodeError, subprocess.TimeoutExpired):
        return {}
    finally:
        try:
            os.unlink(liste)
        except OSError:
            pass


# ---------------------------------------------------------------------------
#  2) Bewerten (Faustregeln - reine Funktionen, gut testbar)
# ---------------------------------------------------------------------------
def kandidaten(daten: dict, orte: Orte) -> list[str]:
    """Welche Dateien brauchen eine Signatur-Pruefung? Wichtigste zuerst (die Liste wird gekappt):
    laufende Programme, Autostarts, dann Programme (.exe ...), zuletzt Bibliotheken (.dll)."""
    pfade: list[str] = []
    for p in daten.get("prozesse") or []:
        if p.get("pfad") and orte.im_benutzerordner(p["pfad"]):
            pfade.append(_env_pfad(p["pfad"]))
    for a in daten.get("autostart") or []:
        ziel = _env_pfad(programm_aus_befehl(a.get("befehl", "")))
        if ziel and orte.im_benutzerordner(ziel):
            pfade.append(ziel)
    dateien = [str(d.get("pfad", "")) for d in daten.get("dateien") or []]
    pfade += [p for p in dateien if p.lower().endswith(_PROGRAMM_ENDUNGEN) and not p.lower().endswith(".dll")]
    pfade += [p for p in dateien if p.lower().endswith(".dll")]
    return pfade


def _ist_lokal(ip: str) -> bool:
    ip = (ip or "").strip()
    return (ip in ("", "0.0.0.0", "::", "::1", "*") or ip.startswith(("127.", "10.", "192.168.", "169.254.", "fe80", "fd"))
            or bool(re.match(r"172\.(1[6-9]|2\d|3[01])\.", ip)))


def _defender_funde(daten: dict) -> list[Fund]:
    funde: list[Fund] = []
    d = daten.get("defender")
    if d is None and "defender" in daten:
        funde.append(Fund("mittel", "Virenschutz", "Windows-Defender-Status nicht lesbar",
                          gruende=["Entweder ist ein anderer Virenscanner installiert oder Defender ist abgeschaltet."]))
    elif isinstance(d, dict):
        if not d.get("aktiv"):
            funde.append(Fund("hoch", "Virenschutz", "Windows-Virenschutz ist aus",
                              gruende=["Schadsoftware schaltet den Virenschutz oft als Erstes ab."]))
        elif not d.get("echtzeit"):
            funde.append(Fund("hoch", "Virenschutz", "Echtzeitschutz ist aus",
                              gruende=["Neue Dateien werden so nicht mehr automatisch geprueft."]))
        try:
            alt = datetime.now() - datetime.fromisoformat(str(d.get("signaturen")))
            if alt > timedelta(days=7):
                funde.append(Fund("mittel", "Virenschutz", f"Virendefinitionen sind {alt.days} Tage alt",
                                  gruende=["Windows Update / Defender-Update pruefen."]))
        except ValueError:
            pass
    # Dieselbe Bedrohung in derselben Datei wird oft mehrfach erkannt -> ein Fund mit Anzahl.
    gruppen: dict[tuple[str, str], list[dict]] = {}
    for f in daten.get("defender_funde") or []:
        dateien = [p for p in (f.get("dateien") or []) if p]
        gruppen.setdefault((str(f.get("name") or "unbekannt"), (dateien or [""])[0].lower()), []).append(f)
    for (name, _datei), liste in gruppen.items():
        liste.sort(key=lambda f: str(f.get("zeit", "")))
        neueste = liste[-1]
        dateien = [p for p in (neueste.get("dateien") or []) if p]
        noch_da = [p for p in (neueste.get("noch_da") or []) if p]
        zeiten = [str(f.get("zeit", ""))[:16].replace("T", " ") for f in liste]
        gruende = ([f"erkannt am {zeiten[0]}"] if len(liste) == 1
                   else [f"{len(liste)}-mal erkannt, zuerst {zeiten[0]}, zuletzt {zeiten[-1]}"])
        if any(f.get("aktiv") for f in liste):
            stufe = "hoch"
            gruende.append("Defender meldet die Bedrohung als AKTIV (nicht bereinigt).")
        elif noch_da:
            stufe = "hoch"
            gruende.append("Die erkannte Datei liegt noch auf dem PC (vielleicht von Hand zugelassen).")
        elif any(f.get("ausgefuehrt") for f in liste):
            stufe = "mittel"
            gruende.append("Die Datei wurde ausgefuehrt, bevor Defender sie entfernt hat - sie koennte "
                           "etwas hinterlassen oder Daten abgegriffen haben.")
        else:
            stufe = "niedrig"
            gruende.append("Defender hat sie entfernt, bevor sie lief.")
        funde.append(Fund(stufe, "Virenschutz", f"Defender-Fund: {name}",
                          pfad=(noch_da or dateien or [""])[0], gruende=gruende))
    return funde


def _ordner_text(pfad: str) -> str:
    """Der Ordner einer Datei, kurz genug fuer einen Satz (z.B. '...\\Downloads\\Spiele')."""
    ordner = str(Path(pfad.replace("\\", "/")).parent).replace("/", "\\")
    return ordner if len(ordner) <= 60 else "\u2026" + ordner[-59:]


def datei_regeln_mit_ids(pfad: str, orte: Orte, sig: dict | None, *, tarn: bool = True
                         ) -> tuple[str | None, list[str], list[str]]:
    """Regeln fuer jede Datei (Name/Ort/Signatur) -> (stufe oder None, Gruende, Regel-Kennungen).
    Jeder Grund nennt das Konkrete an DIESER Datei (welcher Name, welcher Ort, was Windows anzeigt) statt eines
    Textbausteins. `tarn` = Tarnwort-Regel anwenden (nur dort sinnvoll, wo Downloads ankommen)."""
    name = Path(pfad.replace("\\", "/")).name
    low = name.lower()
    gruende: list[str] = []
    ids: list[str] = []
    stufe: str | None = None

    def hoeher(neu: str) -> None:
        nonlocal stufe
        if stufe is None or STUFEN.index(neu) < STUFEN.index(stufe):
            stufe = neu

    m = _DOPPELTE_ENDUNG.search(name)
    if m:
        hoeher("hoch")
        ids.append("doppelte_endung")
        sichtbar = name[:m.start() + 1 + len(m.group(1))]
        art = _DOPPEL_ART.get(m.group(1).lower(), "ein Dokument")
        ziel = _DOPPEL_ZIEL.get(m.group(2).lower(), "ein Skript")
        gruende.append(f"doppelte Endung: Windows blendet die letzte Endung meist aus \u2013 du siehst "
                       f"\u201e{sichtbar}\u201c, also scheinbar {art}. Beim Doppelklick startet aber "
                       f"{ziel} (.{m.group(2).lower()})")
    ausnahme = any(a in "\\" + _norm(pfad) for a in _SYSTEM_AUSNAHMEN.get(low, ()))
    if low in _SYSTEM_NAMEN and not orte.unter(pfad, orte.windows) and not ausnahme:
        hoeher("hoch")
        ids.append("systemname")
        rolle = _SYSTEM_ROLLE.get(low, "Windows-Systemprogramm")
        gruende.append(f"hei\u00dft wie das Windows-Programm \u201e{name}\u201c ({rolle}). Das echte liegt nur im "
                       f"Windows-Ordner \u2013 diese Datei liegt in \u201e{_ordner_text(pfad)}\u201c. Schadsoftware "
                       "nimmt solche Namen, damit sie im Task-Manager nicht auff\u00e4llt")
    signiert = _signiert(sig)
    # Nur nachweislich unsignierte - ungeprueft (Liste gekappt) zaehlt nicht, sonst meldet jeder
    # Installer, der hunderte Dateien nach Temp entpackt, alle einzeln.
    if orte.in_temp(pfad) and low.endswith(_PROGRAMM_ENDUNGEN) and signiert is False:
        hoeher("mittel")
        ids.append("temp_programm")
        gruende.append(f"nicht signierte Programmdatei im Temp-Ordner (\u201e{_ordner_text(pfad)}\u201c) \u2013 "
                       "Installer packen dort auch aus, Schadsoftware legt sich aber besonders gern dorthin")
    wort = tarn_wort(name) if tarn and low.endswith(_TARN_ENDUNGEN) else None
    if wort:
        hoeher("mittel")
        ids.append("tarnname")
        gruende.append(f"der Name enth\u00e4lt \u201e{wort}\u201c \u2013 als Crack, Cheat oder Gratis-Extra getarnte "
                       "Downloads sind einer der h\u00e4ufigsten Wege, wie Passwort-Diebe auf den PC kommen")
    if zufalls_name(Path(low).stem) and orte.im_benutzerordner(pfad) and low.endswith(_PROGRAMM_ENDUNGEN):
        hoeher("niedrig")
        ids.append("zufallsname")
        gruende.append(f"der Name \u201e{Path(name).stem}\u201c wirkt ausgew\u00fcrfelt \u2013 so benennt Schadsoftware "
                       "gern ihre Kopien, echte Programme fast nie")
    if signiert is False and low.endswith(_PROGRAMM_ENDUNGEN):
        text = _signatur_text(sig)
        if sig and sig.get("status") == "HashMismatch":
            hoeher("hoch")
            ids.append("signatur_veraendert")
        gruende.append(text)
    return stufe, gruende, ids


def _datei_regeln(pfad: str, orte: Orte, sig: dict | None) -> tuple[str | None, list[str]]:
    """Regeln, die fuer jede Datei gelten (Name/Ort/Signatur). -> (stufe oder None, gruende)."""
    stufe, gruende, _ids = datei_regeln_mit_ids(pfad, orte, sig)
    return stufe, gruende


def _autostart_funde(daten: dict, orte: Orte, sigs: dict[str, dict]) -> list[Fund]:
    funde: list[Fund] = []
    for a in daten.get("autostart") or []:
        befehl = str(a.get("befehl", ""))
        art = a.get("art", "")
        bereich = "Aufgabe" if art == "aufgabe" else "Autostart"
        if art == "winlogon":
            soll = "explorer.exe" if a.get("name") == "Shell" else "userinit.exe"
            teile = [t.strip().strip('"').lower() for t in befehl.split(",") if t.strip()]
            fremd = [t for t in teile if not t.endswith(soll)]
            if fremd:
                funde.append(Fund("hoch", "Autostart", f"Windows-Anmeldung startet zusaetzlich: {_kurz(befehl)}",
                                  gruende=[f"Winlogon/{a.get('name')} sollte nur {soll} enthalten - ein klassischer "
                                           "Trick von Trojanern."]))
            continue
        ziel = _env_pfad(programm_aus_befehl(befehl))
        ziel_name = Path(ziel.replace("\\", "/")).name.lower()
        sig = sigs.get(ziel.lower())
        gruende: list[str] = []
        stufe: str | None = None
        for muster, grund in _GEFAEHRLICHE_BEFEHLE:
            if muster.search(befehl):
                stufe = "hoch"
                gruende.append(grund)
        if sig and sig.get("status") == "Fehlt" or (ziel and ":" in ziel and not sig and not os.path.exists(ziel)
                                                      and orte.im_benutzerordner(ziel)):
            stufe = stufe or "niedrig"
            gruende.append("das gestartete Programm gibt es nicht mehr (verwaister Eintrag)")
        elif ziel:
            d_stufe, d_gruende = _datei_regeln(ziel, orte, sig)
            if d_stufe:
                stufe = d_stufe if stufe is None or STUFEN.index(d_stufe) < STUFEN.index(stufe) else stufe
                gruende += d_gruende
            elif _signiert(sig) is False and orte.im_benutzerordner(ziel):
                stufe = stufe or "niedrig"
                gruende.append("startet ein nicht signiertes Programm aus einem Benutzerordner")
        if ziel_name in _SKRIPT_HOSTS and not gruende:
            skript = re.search(r"[A-Za-z]:\\[^\"']+?\.(vbs|vbe|js|jse|ps1|bat|cmd|hta|wsf)", befehl, re.I)
            if skript and orte.im_benutzerordner(skript.group(0)):
                stufe = "mittel" if orte.in_temp(skript.group(0)) else "niedrig"
                gruende.append(f"startet ein Skript aus einem Benutzerordner ({Path(skript.group(0)).name})")
        if stufe:
            ort = {"registry": "Registrierung", "ordner": "Autostart-Ordner", "aufgabe": "Aufgabenplanung"}.get(art, art)
            funde.append(Fund(stufe, bereich, f"{a.get('name')} ({ort})", pfad=_kurz(befehl), gruende=gruende))
    return funde


def _prozess_funde(daten: dict, orte: Orte, sigs: dict[str, dict], eigene: set[str]) -> list[Fund]:
    funde: list[Fund] = []
    netz: dict[int, list[dict]] = {}
    for n in daten.get("netz") or []:
        netz.setdefault(int(n.get("pid", 0)), []).append(n)
    gesehen: set[str] = set()
    for p in daten.get("prozesse") or []:
        pfad = _env_pfad(str(p.get("pfad") or ""))
        name = str(p.get("name") or "")
        if int(p.get("eltern") or 0) == os.getpid():
            continue  # unsere eigene PowerShell (dieser Check)
        if not pfad or pfad.lower() in eigene:
            # Ohne Pfad (Systemprozess / keine Rechte) - nur die Namens-Tarnung pruefen wir nicht blind.
            continue
        sig = sigs.get(pfad.lower())
        stufe, gruende = _datei_regeln(pfad, orte, sig)
        verbindungen = netz.get(int(p.get("pid", 0)), [])
        fremd = [v for v in verbindungen if v.get("zustand") == "Established" and not _ist_lokal(v.get("gegen", ""))]
        lauscht = [v for v in verbindungen if v.get("zustand") == "Listen" and v.get("lokal") in ("0.0.0.0", "::")]
        if _signiert(sig) is False and orte.im_benutzerordner(pfad):
            if fremd:
                ziele = ", ".join(sorted({f"{v['gegen']}:{v['gport']}" for v in fremd})[:4])
                stufe = stufe if stufe == "hoch" else "mittel"
                gruende.append(f"nicht signiert und hat Verbindungen ins Internet ({ziele})")
            elif lauscht:
                stufe = stufe or "niedrig"
                ports = ", ".join(sorted({str(v["port"]) for v in lauscht}))
                gruende.append(f"nicht signiert und wartet auf Verbindungen aus dem Netz (Port {ports})")
        if "-enc" in (p.get("befehl") or "").lower() or re.search(r"-w(indowstyle)?\s+h", p.get("befehl") or "", re.I):
            if name.lower() in ("powershell.exe", "pwsh.exe"):
                # Machen auch viele normale Programme (Entwickler-Tools) - darum "mittel".
                stufe = stufe if stufe == "hoch" else "mittel"
                gruende.append("PowerShell laeuft versteckt/verschluesselt: " + _kurz(p.get("befehl", ""), 160))
        if stufe and pfad.lower() not in gesehen:
            gesehen.add(pfad.lower())
            funde.append(Fund(stufe, "Programm", f"laeuft gerade: {name} (PID {p.get('pid')})", pfad=pfad,
                              gruende=gruende))
    return funde


def _datei_funde(daten: dict, orte: Orte, sigs: dict[str, dict], schon: set[str]) -> list[Fund]:
    funde: list[Fund] = []
    temp_skripte: list[str] = []
    for d in daten.get("dateien") or []:
        pfad = str(d.get("pfad", ""))
        if not pfad or pfad.lower() in schon:
            continue
        low = pfad.lower()
        stufe, gruende = _datei_regeln(pfad, orte, sigs.get(low))
        if not stufe and orte.in_temp(pfad) and low.endswith((".ps1", ".bat", ".cmd", ".vbs", ".vbe", ".js", ".jse",
                                                                 ".hta", ".wsf")):
            temp_skripte.append(pfad)  # meist Hilfsskripte von Programmen -> ein Sammel-Eintrag
            continue
        if low.endswith(".scr"):
            stufe = stufe or "mittel"
            gruende.append("Bildschirmschoner-Datei (.scr) - ist in Wahrheit ein Programm")
        if low.endswith((".hta", ".vbs", ".vbe", ".js", ".jse", ".wsf")) and orte.unter(pfad, orte.downloads):
            stufe = stufe or "mittel"
            gruende.append("Skript-Datei aus den Downloads - ein haeufiger Weg fuer Trojaner")
        if d.get("versteckt") and low.endswith(_PROGRAMM_ENDUNGEN):
            stufe = stufe or "niedrig"
            gruende.append("versteckte Programmdatei")
        if stufe:
            zeit = str(d.get("erstellt", ""))[:16].replace("T", " ")
            groesse = int(d.get("groesse") or 0)
            gruende.insert(0, f"neu seit {zeit}, {groesse / 1024 / 1024:.1f} MB")
            funde.append(Fund(stufe, "Datei", Path(pfad.replace("\\", "/")).name, pfad=pfad, gruende=gruende))
    if temp_skripte:
        namen = [Path(p.replace("\\", "/")).name for p in temp_skripte]
        funde.append(Fund("niedrig", "Datei", f"{len(temp_skripte)} neue Skripte im Temp-Ordner",
                          pfad=str(Path(temp_skripte[0]).parent),
                          gruende=["Meist Hilfsskripte von Programmen (z.B. Entwickler-Tools, Installer) - "
                                   "auffaellig nur, wenn sie auch im Autostart auftauchen.",
                                   "z.B. " + ", ".join(namen[:8]) + (" …" if len(namen) > 8 else "")]))
    return funde


def _hosts_funde(daten: dict) -> list[Fund]:
    umgeleitet = []
    for zeile in daten.get("hosts") or []:
        teile = str(zeile).split()
        if len(teile) >= 2 and teile[0] not in ("127.0.0.1", "0.0.0.0", "::1", "::") and not teile[0].startswith("127."):
            umgeleitet.append(" ".join(teile[:3]))
    if not umgeleitet:
        return []
    return [Fund("mittel", "hosts", f"{len(umgeleitet)} Umleitung(en) in der hosts-Datei",
                 pfad="C:\\Windows\\System32\\drivers\\etc\\hosts",
                 gruende=["Leitet Webseiten auf andere Server um - manchmal fuer Spiele/Tools gewollt, "
                          "manchmal von Schadsoftware (z.B. gefaelschte Login-Seiten)."]
                 + [f"Eintrag: {u}" for u in umgeleitet[:8]])]


# Erweiterung darf auf ALLEN Webseiten mitlesen/eingreifen (sehr weites Zugriffsrecht).
_BREITE_HOSTS = {"<all_urls>", "*://*/*", "http://*/*", "https://*/*", "*://*/", "http://*/", "https://*/",
                 "*://*", "file:///*", "file://*/*", "*://*.*/*"}
# Heikle Erweiterungs-Rechte - Klartext fuer den Bericht.
_HEIKEL_RECHTE = {
    "nativeMessaging": "darf lokale Programme auf dem PC ansprechen (nativeMessaging)",
    "proxy": "darf den gesamten Internetverkehr umleiten (proxy)",
    "debugger": "darf Webseiten fernsteuern (debugger-Schnittstelle)",
    "webRequest": "darf den Web-Verkehr mitlesen (webRequest)",
    "webRequestBlocking": "darf den Web-Verkehr abfangen und aendern (webRequestBlocking)",
    "declarativeNetRequest": "darf Web-Anfragen umschreiben oder blockieren",
    "declarativeNetRequestWithHostAccess": "darf Web-Anfragen umschreiben oder blockieren",
    "cookies": "darf Cookies lesen (Anmelde-Sitzungen)",
    "management": "darf andere Erweiterungen verwalten/abschalten",
    "privacy": "darf Datenschutz-Einstellungen des Browsers aendern",
}
# Besonders maechtige Rechte - zusammen mit Zugriff auf ALLE Seiten ernster zu nehmen.
_SEHR_HEIKEL = ("nativeMessaging", "proxy", "debugger", "webRequest", "webRequestBlocking")


def _host_breit(host: str) -> bool:
    """Gilt das Host-Muster fuer praktisch jede Webseite (Wirt ist '*')?"""
    h = (host or "").strip().lower()
    if h in _BREITE_HOSTS:
        return True
    if "://" in h:
        wirt = h.split("://", 1)[1].split("/", 1)[0]
        return wirt in ("*", "*.*", "")
    return False


def _erweiterung_funde(daten: dict) -> list[Fund]:
    """Browser-Erweiterungen mit weitreichenden Rechten oder fremder Herkunft - Hinweise, keine Urteile.
    (Viele serioese Erweiterungen - Werbeblocker, Passwort-Manager - haben zu Recht weite Rechte.)"""
    funde: list[Fund] = []
    for e in daten.get("erweiterungen") or []:
        if not isinstance(e, dict):
            continue
        rechte = [str(r) for r in (e.get("berechtigungen") or [])]
        breit = any(_host_breit(str(h)) for h in (e.get("host_rechte") or []))
        heikel = [text for recht, text in _HEIKEL_RECHTE.items() if recht in rechte]
        sehr = [r for r in _SEHR_HEIKEL if r in rechte]
        extern = bool(e.get("extern"))
        stufe: str | None = None
        gruende: list[str] = []
        if extern:
            stufe = "mittel"
            gruende.append("von einem Programm oder einer Richtlinie installiert (nicht von Hand aus dem "
                           "Browser-Store) - ein haeufiger Weg fuer unerwuenschte oder Schad-Erweiterungen")
        if breit and (sehr or "cookies" in rechte):
            stufe = stufe or "niedrig"
        if stufe is None:
            continue
        if breit:
            gruende.append("darf auf ALLEN Webseiten mitlesen und eingreifen (Zugriff auf alle Adressen)")
        gruende += heikel
        name = str(e.get("name") or e.get("id") or "Erweiterung")
        browser = str(e.get("browser") or "Browser")
        version = str(e.get("version") or "")
        titel = f"{browser}-Erweiterung: {name}" + (f" (v{version})" if version else "")
        funde.append(Fund(stufe, "Browser", titel, pfad=str(e.get("id") or ""),
                          gruende=gruende or ["auffaellige Rechte-Kombination"]))
    return funde


def bewerten(daten: dict, sigs: dict[str, dict] | None = None, orte: Orte | None = None,
             eigene: set[str] | None = None) -> list[Fund]:
    """Alle Faustregeln. Ergebnis: hoch zuerst, dann mittel, dann niedrig."""
    orte = orte or Orte.aus_umgebung()
    sigs = {k.lower(): v for k, v in (sigs or {}).items()}
    eigene = {e.lower() for e in (eigene or set())}
    funde = _defender_funde(daten)
    funde += _autostart_funde(daten, orte, sigs)
    prozesse = _prozess_funde(daten, orte, sigs, eigene)
    funde += prozesse
    funde += _ordner_zusammenfassen(_datei_funde(daten, orte, sigs, {f.pfad.lower() for f in prozesse} | eigene),
                                    orte)
    funde += _hosts_funde(daten)
    funde += _erweiterung_funde(daten)
    return sorted(funde, key=lambda f: STUFEN.index(f.stufe) if f.stufe in STUFEN else 9)


AB_SAMMELN = 4  # so viele auffaellige Dateien im selben Ordner -> ein Sammel-Eintrag


def _sammel_ordner(pfad: str, orte: Orte) -> str:
    """Wonach gesammelt wird: im Temp-Ordner nach dem obersten Unterordner (ein Installer oder
    Programm legt dort oft viele verschachtelte Ordner an), sonst nach dem Ordner der Datei."""
    p = _env_pfad(pfad).replace("/", "\\")
    for t in orte.temp:
        if orte.unter(p, t):
            rest = p[len(t):].strip("\\").split("\\")
            if len(rest) > 1:
                return p[:len(t)] + "\\" + rest[0]
    return p.rsplit("\\", 1)[0] if "\\" in p else p


def _ordner_zusammenfassen(funde: list[Fund], orte: Orte) -> list[Fund]:
    """Viele Funde im selben Ordner (z.B. ein Installer, der nach Temp entpackt) -> ein Eintrag.
    HOCH-Funde bleiben immer einzeln sichtbar."""
    gruppen: dict[str, list[Fund]] = {}
    for f in funde:
        if f.bereich == "Datei" and f.pfad and f.stufe != "hoch":
            gruppen.setdefault(_sammel_ordner(f.pfad, orte).lower(), []).append(f)
    zusammen = {k for k, liste in gruppen.items() if len(liste) >= AB_SAMMELN}
    aus: list[Fund] = []
    for f in funde:
        key = _sammel_ordner(f.pfad, orte).lower() if f.pfad else ""
        if f.bereich == "Datei" and f.stufe != "hoch" and key in zusammen:
            continue
        aus.append(f)
    for key in sorted(zusammen):
        liste = gruppen[key]
        stufe = min((f.stufe for f in liste), key=STUFEN.index)
        gruende: list[str] = []
        for f in liste:
            for g in f.gruende:
                if not g.startswith("neu seit") and g not in gruende:
                    gruende.append(g)
        namen = list(dict.fromkeys(Path(f.pfad.replace("\\", "/")).name for f in liste))
        ordner = _sammel_ordner(liste[0].pfad, orte)
        aus.append(Fund(stufe, "Datei", f"{len(liste)} auffaellige Dateien in {Path(ordner.replace(chr(92), '/')).name}",
                        pfad=ordner,
                        gruende=gruende[:4] + ["z.B. " + ", ".join(namen[:6]) + (" …" if len(namen) > 6 else ""),
                                               "Viele Dateien in einem Ordner stammen oft von einem Installer oder "
                                               "Programm - pruefe, wozu der Ordner gehoert."]))
    return aus


def _eigene_dateien() -> set[str]:
    """Nova selbst (KI-App.exe / Python) - nicht als verdaechtig melden."""
    eigene = {sys.executable.lower()}
    if getattr(sys, "frozen", False):
        from .ordnerinstallation import starter_exe

        eigene.add(str(Path(sys.executable).resolve()).lower())
        eigene.add(str(starter_exe().resolve()).lower())     # Ordner-Installation: auch der Starter ist Nova
    return eigene


# ---------------------------------------------------------------------------
#  3) Bericht
# ---------------------------------------------------------------------------
def bericht(daten: dict, funde: list[Fund], gruendlich: bool, neu: set[str] | None = None) -> str:
    zahl = {s: sum(1 for f in funde if f.stufe == s) for s in STUFEN}
    jetzt = datetime.now().strftime("%d.%m.%Y %H:%M")
    geprueft = (f"Geprueft: {len(daten.get('autostart') or [])} Autostarts/Aufgaben, "
                f"{len(daten.get('prozesse') or [])} laufende Programme, "
                f"{len(daten.get('netz') or [])} Netzwerkverbindungen, "
                f"{len(daten.get('dateien') or [])} neue Programmdateien/Skripte")
    if "erweiterungen" in daten:
        geprueft += f", {len(daten.get('erweiterungen') or [])} Browser-Erweiterungen"
    if daten.get("dateien_abgebrochen"):
        geprueft += " (Zeitlimit erreicht - nicht alle Ordner durchsucht)"
    zeilen = [f"Sicherheits-Check vom {jetzt} ({'gruendlich, 30 Tage' if gruendlich else 'schnell, 7 Tage'})",
              geprueft]
    d = daten.get("defender")
    if isinstance(d, dict):
        zeilen.append(f"Windows Defender: {'an' if d.get('aktiv') else 'AUS'}, Echtzeitschutz "
                      f"{'an' if d.get('echtzeit') else 'AUS'}, Definitionen vom {str(d.get('signaturen'))[:10]}, "
                      f"letzter Vollscan: {str(d.get('vollscan') or 'nie')[:10]}")
    zeilen.append(f"Ergebnis: {zahl['hoch']} hoch, {zahl['mittel']} mittel, {zahl['niedrig']} niedrig")
    if neu is not None:   # None = kein vorheriger Scan zum Vergleichen
        zeilen.append(f"Neu seit dem letzten Check: {len(neu)}")
    zeilen.append("")
    if not funde:
        zeilen.append("Keine Auffaelligkeiten nach den Faustregeln.")
    for i, fund in enumerate(funde, start=1):
        zs = fund.zeilen(i)
        if neu and zs and _schluessel(fund) in neu:
            zs[0] += "  (NEU seit dem letzten Check)"
        zeilen += zs
    zeilen += ["", "Hinweis: Das sind Faustregeln, keine Urteile. Viele Funde sind harmlos (z.B. eigene oder "
                   "unsignierte Hobby-Programme). Nichts wurde geloescht oder veraendert."]
    return "\n".join(zeilen)


MAX_IM_CHAT = 25  # so viele Funde zeigt der Bericht im Chat; der Rest steht in der gespeicherten Datei


def kurzfassung(text: str, max_eintraege: int = MAX_IM_CHAT, datei: Path | str | None = None) -> str:
    """Bericht fuer den Chat: hoechstens max_eintraege Funde (die wichtigsten stehen oben)."""
    zeilen = text.splitlines()
    koepfe = [i for i, z in enumerate(zeilen) if re.match(r"^\[\d+\] ", z)]
    if len(koepfe) <= max_eintraege:
        return text
    schnitt = koepfe[max_eintraege]
    ende = next((i for i in range(schnitt, len(zeilen)) if zeilen[i].startswith("Hinweis: Das sind Faustregeln")),
                len(zeilen))
    rest = [zeilen[i] for i in koepfe[max_eintraege:]]
    zahl = {s: sum(1 for z in rest if f" {STUFE_TEXT[s]} - " in z) for s in STUFEN}
    teile = ", ".join(f"{n} {s}" for s, n in zahl.items() if n)
    wo = f" Vollstaendige Liste: {datei}" if datei else " Vollstaendige Liste: /scan letzter"
    return "\n".join(zeilen[:schnitt] + ["", f"… und {len(rest)} weitere Funde ({teile}).{wo}", ""]
                     + zeilen[ende:])


def _schluessel(fund: Fund) -> str:
    """Woran ein Fund beim naechsten Scan wiedererkannt wird (fuer 'ignorieren')."""
    return (fund.pfad or f"{fund.bereich}: {fund.titel}").strip().lower()


def speichern(text: str, ordner: Path, funde: list[Fund] | None = None) -> Path | None:
    try:
        ziel = Path(ordner) / _SPEICHER_ORDNER
        ziel.mkdir(parents=True, exist_ok=True)
        datei = ziel / f"scan-{datetime.now().strftime('%Y-%m-%d_%H%M')}.txt"
        datei.write_text(text, encoding="utf-8")
        if funde is not None:  # damit "ignorieren 3" weiss, was Nr. 3 war
            liste = [{"nr": i, "titel": f.titel, "schluessel": _schluessel(f)} for i, f in enumerate(funde, start=1)]
            (ziel / _LETZTE_FUNDE).write_text(json.dumps(liste, ensure_ascii=False, indent=1), encoding="utf-8")
        return datei
    except OSError:
        logger.exception("Sicherheits-Bericht nicht gespeichert")
        return None


_IGNORIERT = "ignoriert.json"
_LETZTE_FUNDE = "letzte-funde.json"


def _letzte_schluessel(ordner: Path) -> set[str] | None:
    """Die Schluessel der Funde aus dem VORIGEN Scan (fuer 'neu seit dem letzten Check').
    None = es gab noch keinen vorherigen Scan - dann wird nichts als neu markiert."""
    try:
        roh = (Path(ordner) / _SPEICHER_ORDNER / _LETZTE_FUNDE).read_text(encoding="utf-8")
    except OSError:
        return None
    try:
        liste = json.loads(roh)
    except json.JSONDecodeError:
        return None
    if not isinstance(liste, list):
        return None
    return {str(e.get("schluessel", "")).strip().lower() for e in liste if isinstance(e, dict)}


def ignoriert_laden(ordner: Path) -> dict[str, str]:
    """{schluessel: titel} - Funde, die du als harmlos markiert hast."""
    try:
        daten = json.loads((Path(ordner) / _SPEICHER_ORDNER / _IGNORIERT).read_text(encoding="utf-8"))
        return {str(k).lower(): str(v) for k, v in daten.items()} if isinstance(daten, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def ignorieren(ordner: Path, auswahl: str) -> str:
    """auswahl: Nummern aus dem letzten Bericht ("1 3" / "1, 3") oder ein Pfad. -> Meldung."""
    ziel = Path(ordner) / _SPEICHER_ORDNER
    liste = ignoriert_laden(ordner)
    auswahl = (auswahl or "").strip().strip('"')
    if not auswahl:
        return "Was soll ich ignorieren? Nummern aus dem letzten Bericht (z.B. 1 3) oder einen Pfad."
    neu: dict[str, str] = {}
    if re.fullmatch(r"[\d,;\s]+", auswahl):
        try:
            letzte = json.loads((ziel / _LETZTE_FUNDE).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return "Ich finde keinen letzten Bericht mit Nummern - bitte erst einen Scan machen."
        nach_nr = {int(e["nr"]): e for e in letzte if isinstance(e, dict) and "nr" in e}
        for nr in (int(n) for n in re.findall(r"\d+", auswahl)):
            if nr not in nach_nr:
                return f"Nr. {nr} gibt es im letzten Bericht nicht."
            neu[nach_nr[nr]["schluessel"]] = nach_nr[nr]["titel"]
    else:
        neu[_norm(auswahl)] = auswahl
    liste.update(neu)
    try:
        ziel.mkdir(parents=True, exist_ok=True)
        (ziel / _IGNORIERT).write_text(json.dumps(liste, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError as exc:
        return f"Konnte die Liste nicht speichern: {exc}"
    return ("Wird ab jetzt nicht mehr als Fund gemeldet: " + "; ".join(neu.values())
            + f" (Liste: {ziel / _IGNORIERT})")


def ignorierte_entfernen(funde: list[Fund], ignoriert: dict[str, str]) -> tuple[list[Fund], int]:
    ordner = [k for k in ignoriert if ":" in k]  # ignorierter Ordner -> alles darin auch

    def weg(f: Fund) -> bool:
        p = _norm(f.pfad)
        return (_schluessel(f) in ignoriert or p in ignoriert
                or bool(p) and any(p.startswith(o + "\\") for o in ordner))

    rest = [f for f in funde if not weg(f)]
    return rest, len(funde) - len(rest)


def letzter_bericht(ordner: Path, ganz: bool = False) -> str | None:
    """Der zuletzt gespeicherte Bericht - fuer den Chat gekuerzt (ganz=True: vollstaendig)."""
    ziel = Path(ordner) / _SPEICHER_ORDNER
    berichte = sorted(ziel.glob("scan-*.txt")) if ziel.is_dir() else []
    if not berichte:
        return None
    text = berichte[-1].read_text(encoding="utf-8")
    return text if ganz else kurzfassung(text, datei=berichte[-1])


def pc_scannen(gruendlich: bool = False, ordner: Path | None = None) -> tuple[str, list[Fund]]:
    """Kompletter Check. -> (Bericht, Funde). Speichert den Bericht in <ordner>/sicherheit/."""
    daten = sammeln(gruendlich)
    orte = Orte.aus_umgebung()
    sigs = signaturen(kandidaten(daten, orte))
    funde = bewerten(daten, sigs, orte, _eigene_dateien())
    weg = 0
    vorher = None
    if ordner is not None:
        funde, weg = ignorierte_entfernen(funde, ignoriert_laden(ordner))
        vorher = _letzte_schluessel(ordner)   # VOR dem Speichern lesen - speichern() ueberschreibt die Datei
    neu = None if vorher is None else {_schluessel(f) for f in funde if _schluessel(f) not in vorher}
    text = bericht(daten, funde, gruendlich, neu)
    if weg:
        text += f"\n{weg} Fund(e) auf deinen Wunsch ignoriert (Liste: sicherheit/{_IGNORIERT} im Arbeitsordner)."
    gespeichert = speichern(text, ordner, funde) if ordner is not None else None
    text = kurzfassung(text, datei=gespeichert)  # im Chat nur die wichtigsten Funde
    if gespeichert:
        text += f"\nGespeichert: {gespeichert}"
    return text, funde


# ---------------------------------------------------------------------------
#  Einzelne Datei pruefen
# ---------------------------------------------------------------------------
def _mpcmdrun() -> Path | None:
    plattform = Path(os.environ.get("ProgramData", "C:\\ProgramData")) / "Microsoft" / "Windows Defender" / "Platform"
    kandidaten_ = sorted(plattform.glob("*/MpCmdRun.exe")) if plattform.is_dir() else []
    if kandidaten_:
        return kandidaten_[-1]
    alt = Path(os.environ.get("ProgramFiles", "C:\\Program Files")) / "Windows Defender" / "MpCmdRun.exe"
    return alt if alt.is_file() else None


def datei_pruefen(pfad: str) -> str:
    datei = Path(_env_pfad(pfad))
    if not datei.exists():
        return f"Die Datei gibt es nicht: {datei}"
    if datei.is_dir():
        return "Das ist ein Ordner - bitte eine einzelne Datei angeben (oder den ganzen PC scannen)."
    info = datei.stat()
    sha = hashlib.sha256()
    with datei.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            sha.update(block)
    hash_ = sha.hexdigest()
    zeilen = [f"Datei: {datei}", f"Groesse: {info.st_size / 1024 / 1024:.2f} MB",
              f"Erstellt: {datetime.fromtimestamp(info.st_ctime):%d.%m.%Y %H:%M}, "
              f"geaendert: {datetime.fromtimestamp(info.st_mtime):%d.%m.%Y %H:%M}",
              f"SHA256: {hash_}",
              f"Bei VirusTotal nachschlagen (von Hand im Browser): https://www.virustotal.com/gui/file/{hash_}"]
    sig = signaturen([str(datei)]).get(str(datei).lower()) if sys.platform == "win32" else None
    if sig:
        text_ = _signatur_text(sig)
        zeilen.append(text_[:1].upper() + text_[1:])   # nicht capitalize(): das macht "Microsoft" klein
    stufe, gruende = _datei_regeln(str(datei), Orte.aus_umgebung(), sig)
    if gruende:
        zeilen.append(f"Faustregeln ({stufe or 'info'}): " + "; ".join(gruende))
    try:   # Programme zerlegen: was wirklich drinsteckt, was es kann, welche Adressen - mit Belegen
        from .programm_analyse import analysieren, kurzbefund

        zeilen += kurzbefund(analysieren(datei))
    except Exception:  # noqa: BLE001 - die uebrige Pruefung bleibt gueltig
        logger.debug("Zerlegen in datei_pruefen ging nicht", exc_info=True)
    mp = _mpcmdrun() if sys.platform == "win32" else None
    if mp is None:
        zeilen.append("Windows Defender: nicht verfuegbar.")
    else:
        try:
            proc = subprocess.run([str(mp), "-Scan", "-ScanType", "3", "-File", str(datei), "-DisableRemediation"],
                                  capture_output=True, timeout=300, stdin=subprocess.DEVNULL,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            ausgabe = proc.stdout.decode("utf-8", errors="replace")
            treffer = [z.strip() for z in ausgabe.splitlines() if "Threat" in z or "Bedrohung" in z]
            if proc.returncode == 0:
                zeilen.append("Windows Defender: nichts gefunden.")
            elif proc.returncode == 2:
                zeilen.append("Windows Defender: BEDROHUNG GEFUNDEN. " + " | ".join(treffer[:4]))
            else:
                zeilen.append(f"Windows Defender: Pruefung nicht moeglich (Code {proc.returncode}).")
        except subprocess.TimeoutExpired:
            zeilen.append("Windows Defender: Pruefung hat zu lange gedauert.")
    return "\n".join(zeilen)


def defender_schnellscan(timeout: int = 1200) -> str:
    """Stoesst einen Windows-Defender-Schnellscan an und wartet auf das Ergebnis (nur Windows).
    Defender selbst entscheidet ueber einen Fund (ggf. Quarantaene) - Nova loescht/veraendert nichts."""
    if sys.platform != "win32":
        return "Der Defender-Schnellscan geht nur unter Windows."
    mp = _mpcmdrun()
    if mp is None:
        return ("Windows Defender (MpCmdRun) ist auf diesem PC nicht verfuegbar - vielleicht ist ein anderer "
                "Virenscanner installiert. Einen Schnellscan kannst du in der Windows-Sicherheit von Hand starten.")
    try:
        proc = subprocess.run([str(mp), "-Scan", "-ScanType", "1"], capture_output=True, timeout=timeout,
                              stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        return ("Der Windows-Defender-Schnellscan laeuft noch (er hat hier das Zeitlimit erreicht). Das Ergebnis "
                "siehst du spaeter in der Windows-Sicherheit unter 'Schutzverlauf'.")
    ausgabe = proc.stdout.decode("utf-8", errors="replace")
    treffer = [z.strip() for z in ausgabe.splitlines() if z.strip() and ("Threat" in z or "Bedrohung" in z)]
    if proc.returncode == 0:
        return "Windows-Defender-Schnellscan fertig: keine Bedrohung gefunden."
    if proc.returncode == 2:
        return ("Windows-Defender-Schnellscan fertig: BEDROHUNG GEFUNDEN. Defender hat sie behandelt "
                "(Details in der Windows-Sicherheit unter 'Schutzverlauf'). " + " | ".join(treffer[:6])).strip()
    return (f"Windows-Defender-Schnellscan nicht moeglich (Code {proc.returncode}). "
            "Starte ihn notfalls von Hand in der Windows-Sicherheit.")
