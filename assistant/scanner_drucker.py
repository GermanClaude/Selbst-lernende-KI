"""Scanner und Drucker unter Windows - ohne Zusatzprogramme.

- Scanner: Windows-Bilderfassung (WIA) - Scanner auflisten, eine Seite scannen (Aufloesung, Farbe) als PNG
  oder PDF. Das PDF baut Nova selbst (JPEG im PDF, ohne Bibliothek).
- Texterkennung: Windows.Media.Ocr - fuer gescannte Belege, Fotos und Scan-PDFs (Seiten per Windows.Data.Pdf).
- Drucker: auflisten, Standarddrucker, Datei drucken. Bilder, PDFs und Text druckt Nova selbst
  (System.Drawing.Printing + Windows.Data.Pdf), Office-Dateien ueber das Druck-Verb des zugehoerigen Programms.

Sicherheit wie in windows_steuerung: es laufen nur die festen Skripte unten (SKRIPTE); die Angaben gehen als
JSON in einer Umgebungsvariable hinein (NOVA_ARGS) - nie in den Skripttext, so kann nichts eingeschleust
werden. Drucken fragt immer nach (Werkzeug, Risk.MODERATE), Kopien sind begrenzt, druckbar sind nur Dokumente
und Bilder. Nichts geht ins Netz.
"""
from __future__ import annotations

import base64
import json
import re
import subprocess
import sys
import time
from pathlib import Path

MAX_KOPIEN = 20
MAX_SEITEN = 200                 # mehr Seiten druckt Nova nicht in einem Auftrag
OCR_MAX_PDF_SEITEN = 5           # Scan-PDFs: so viele Seiten lesen
DPI_ERLAUBT = (75, 100, 150, 200, 300, 600)
FARBEN = {"farbe": 1, "grau": 2, "sw": 4}            # WIA "Current Intent": Farbe, Graustufen, Text (s/w)
TEXT_ENDUNGEN = (".txt", ".csv", ".log", ".md")
BILD_ENDUNGEN = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff")
# Office ueber das Druck-Verb des zugehoerigen Programms - ohne die alten Formate mit Makros (.doc/.xls/.ppt).
PROGRAMM_ENDUNGEN = (".docx", ".odt", ".rtf", ".xlsx", ".ods", ".pptx", ".odp")
_VIRTUELL = re.compile(r"pdf|xps|onenote|fax|send to|senden an", re.IGNORECASE)
_LADER = ". ([scriptblock]::Create($env:NOVA_SKRIPT))"


class GeraetFehler(RuntimeError):
    pass


def verfuegbar() -> bool:
    return sys.platform == "win32"


# ---------------------------------------------------------------------------------------------- Skripte
# Jeder Fehler im Skript kommt als {ok:false, fehler, code} zurueck (code = HRESULT, z.B. 80210003 = kein Papier).
_VORSPANN = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$A = $env:NOVA_ARGS | ConvertFrom-Json
function Aus($o) { $o | ConvertTo-Json -Depth 6 -Compress }
try {
#KOERPER#
} catch {
  $h = 0
  try { $h = $_.Exception.HResult } catch {}
  try { if ($_.Exception.InnerException) { $h = $_.Exception.InnerException.HResult } } catch {}
  Aus @{ ok = $false; fehler = [string]$_.Exception.Message; code = ('{0:X8}' -f $h) }
}
"""

# WinRT-Helfer: auf asynchrone Windows-Aufrufe warten, PDF-Seiten als Bild rendern.
_WINRT = r"""
Add-Type -AssemblyName System.Drawing, System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.InMemoryRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime]
$WrtMethoden = [System.WindowsRuntimeSystemExtensions].GetMethods()
$AsTaskOp = ($WrtMethoden | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
$AsTaskAkt = ($WrtMethoden | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' })[0]
function Warte($op, [Type]$typ) { $t = $AsTaskOp.MakeGenericMethod($typ).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
function WarteAktion($op) { $t = $AsTaskAkt.Invoke($null, @($op)); $t.Wait(-1) | Out-Null }
function PdfLaden([string]$pfad) {
  $datei = Warte ([Windows.Storage.StorageFile]::GetFileFromPathAsync($pfad)) ([Windows.Storage.StorageFile])
  Warte ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($datei)) ([Windows.Data.Pdf.PdfDocument])
}
function PdfSeiteBild($pdf, [int]$nr, [int]$dpi) {
  $seite = $pdf.GetPage([uint32]$nr)
  try {
    $opt = New-Object Windows.Data.Pdf.PdfPageRenderOptions
    $opt.DestinationWidth = [uint32][Math]::Max(1, [Math]::Round($seite.Size.Width / 96.0 * $dpi))
    $strom = New-Object Windows.Storage.Streams.InMemoryRandomAccessStream
    WarteAktion ($seite.RenderToStreamAsync($strom, $opt))
    $netz = [System.IO.WindowsRuntimeStreamExtensions]::AsStream($strom)
    $netz.Position = 0
    $ms = New-Object System.IO.MemoryStream
    $netz.CopyTo($ms); $ms.Position = 0
    $roh = [System.Drawing.Image]::FromStream($ms)
    $bmp = New-Object System.Drawing.Bitmap $roh
    $roh.Dispose(); $ms.Dispose(); $netz.Dispose(); $strom.Dispose()
    $bmp.SetResolution($dpi, $dpi)
    return ,$bmp
  } finally { $seite.Dispose() }
}
"""

SKRIPTE: dict[str, str] = {}

SKRIPTE["scanner_liste"] = r"""
try { $dm = New-Object -ComObject WIA.DeviceManager } catch { Aus @{ ok = $true; scanner = @(); wia = $false }; return }
$liste = New-Object System.Collections.ArrayList
foreach ($info in $dm.DeviceInfos) {
  try {
    if ([int]$info.Type -ne 1) { continue }
    $name = ''; $hersteller = ''
    foreach ($p in $info.Properties) {
      if ($p.Name -eq 'Name') { $name = [string]$p.Value } elseif ($p.Name -eq 'Manufacturer') { $hersteller = [string]$p.Value }
    }
    [void]$liste.Add([ordered]@{ id = [string]$info.DeviceID; name = $name; hersteller = $hersteller })
  } catch {}
}
Aus @{ ok = $true; scanner = @($liste); wia = $true }
"""

SKRIPTE["scannen"] = r"""
$dm = New-Object -ComObject WIA.DeviceManager
$info = $null; $name = ''
foreach ($i in $dm.DeviceInfos) {
  if ([int]$i.Type -ne 1) { continue }
  $n = ''; foreach ($p in $i.Properties) { if ($p.Name -eq 'Name') { $n = [string]$p.Value } }
  $wunsch = [string]$A.geraet
  if (-not $wunsch -or [string]$i.DeviceID -eq $wunsch -or $n -eq $wunsch) { $info = $i; $name = $n; break }
}
if (-not $info) { Aus @{ ok = $false; fehler = 'kein_scanner'; code = 'KEIN' }; return }
$dev = $info.Connect()
$item = $dev.Items.Item(1)
function Setze($obj, [int]$id, $wert) { foreach ($p in $obj.Properties) { if ($p.PropertyID -eq $id) { try { $p.Value = $wert } catch {}; return } } }
function Maximal($obj, [int]$id) { foreach ($p in $obj.Properties) { if ($p.PropertyID -eq $id) { try { $p.Value = $p.SubTypeMax } catch {}; return } } }
# 6146 Absicht (Farbe/Grau/Text), 6147/6148 Aufloesung, 6149/6150 Startpunkt, 6151/6152 Ausdehnung
Setze $item 6146 ([int]$A.intent)
Setze $item 6147 ([int]$A.dpi)
Setze $item 6148 ([int]$A.dpi)
Setze $item 6149 0; Setze $item 6150 0
Maximal $item 6151; Maximal $item 6152
$PNG = '{B96B3CAF-0728-11D3-9D7B-0000F81EF32E}'
$JPG = '{B96B3CAE-0728-11D3-9D7B-0000F81EF32E}'
try { $bild = $item.Transfer($PNG) } catch { $bild = $item.Transfer() }
function Umwandeln($b, [string]$format, [int]$qualitaet) {
  $ip = New-Object -ComObject WIA.ImageProcess
  $ip.Filters.Add($ip.FilterInfos.Item('Convert').FilterID)
  $ip.Filters.Item(1).Properties.Item('FormatID').Value = $format
  if ($qualitaet -gt 0) { try { $ip.Filters.Item(1).Properties.Item('Quality').Value = $qualitaet } catch {} }
  return $ip.Apply($b)
}
if ($bild.FormatID -ne $PNG) { $bild = Umwandeln $bild $PNG 0 }
$bild.SaveFile([string]$A.pfad)
if ($A.jpeg_pfad) { (Umwandeln $bild $JPG 85).SaveFile([string]$A.jpeg_pfad) }
Aus @{ ok = $true; pfad = [string]$A.pfad; breite = [int]$bild.Width; hoehe = [int]$bild.Height; geraet = $name }
"""

SKRIPTE["texterkennung"] = _WINRT + r"""
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$engine = $null
try { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('de-DE')) } catch {}
if (-not $engine) { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
if (-not $engine) { Aus @{ ok = $false; fehler = 'keine_ocr_sprache'; code = 'OCR' }; return }
$max = 2000
try { $max = [int][Windows.Media.Ocr.OcrEngine]::MaxImageDimension } catch {}
function BildText($bmp) {
  if ($bmp.Width -gt $max -or $bmp.Height -gt $max) {
    $f = [Math]::Min($max / $bmp.Width, $max / $bmp.Height)
    $klein = New-Object System.Drawing.Bitmap $bmp, ([int]($bmp.Width * $f)), ([int]($bmp.Height * $f))
    $bmp.Dispose(); $bmp = $klein
  }
  $ms = New-Object System.IO.MemoryStream
  $bmp.Save($ms, [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose(); $ms.Position = 0
  $strom = [System.IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($ms)
  $dec = Warte ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($strom)) ([Windows.Graphics.Imaging.BitmapDecoder])
  $sb = Warte ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
  $res = Warte ($engine.RecognizeAsync($sb)) ([Windows.Media.Ocr.OcrResult])
  $sb.Dispose(); $ms.Dispose()
  return ((@($res.Lines) | ForEach-Object { $_.Text }) -join "`n")
}
$texte = @{}; $fehler = @{}
foreach ($pfad in @($A.pfade)) {
  $pfad = [string]$pfad
  try {
    if ($pfad.ToLower().EndsWith('.pdf')) {
      $pdf = PdfLaden $pfad
      $teile = @()
      $n = [Math]::Min([int]$pdf.PageCount, [int]$A.max_pdf_seiten)
      for ($s = 0; $s -lt $n; $s++) { $teile += (BildText (PdfSeiteBild $pdf $s 200)) }
      $texte[$pfad] = ($teile -join "`n`n")
    } else {
      $roh = [System.Drawing.Image]::FromFile($pfad)
      $bmp = New-Object System.Drawing.Bitmap $roh
      $roh.Dispose()
      $texte[$pfad] = (BildText $bmp)
    }
  } catch { $texte[$pfad] = ''; $fehler[$pfad] = [string]$_.Exception.Message }
}
Aus @{ ok = $true; texte = $texte; fehler = $fehler }
"""

SKRIPTE["drucker_liste"] = r"""
$liste = New-Object System.Collections.ArrayList
try {
  foreach ($p in @(Get-CimInstance -ClassName Win32_Printer -ErrorAction Stop)) {
    [void]$liste.Add([ordered]@{ name = [string]$p.Name; standard = [bool]$p.Default; offline = [bool]$p.WorkOffline; netzwerk = [bool]$p.Network })
  }
} catch {
  Add-Type -AssemblyName System.Drawing
  $std = (New-Object System.Drawing.Printing.PrinterSettings).PrinterName
  foreach ($n in [System.Drawing.Printing.PrinterSettings]::InstalledPrinters) {
    [void]$liste.Add([ordered]@{ name = [string]$n; standard = ($n -eq $std); offline = $false; netzwerk = $false })
  }
}
Aus @{ ok = $true; drucker = @($liste) }
"""

SKRIPTE["drucken"] = _WINRT + r"""
$pfad = [string]$A.pfad; $art = [string]$A.art; $kopien = [int]$A.kopien; $name = [string]$A.drucker
$ps = New-Object System.Drawing.Printing.PrinterSettings
$ps.PrinterName = $name
if (-not $ps.IsValid) { Aus @{ ok = $false; fehler = 'drucker_ungueltig'; code = 'DRUCKER' }; return }
$Z = @{ nr = 0; seiten = 0; rest = ''; text = ''; bild = $null; pdf = $null }
$printto = $false
if ($art -eq 'pdf') {
  $Z.pdf = PdfLaden $pfad; $Z.seiten = [int]$Z.pdf.PageCount
} elseif ($art -eq 'bild') {
  $Z.bild = [System.Drawing.Image]::FromFile($pfad)
  try { $Z.seiten = [int]$Z.bild.GetFrameCount([System.Drawing.Imaging.FrameDimension]::Page) } catch { $Z.seiten = 1 }
} elseif ($art -eq 'text') {
  $kod = if ($A.kodierung -eq 'cp1252') { [System.Text.Encoding]::GetEncoding(1252) } else { [System.Text.Encoding]::UTF8 }
  $Z.text = ([System.IO.File]::ReadAllText($pfad, $kod)) -replace "`t", '    '
  $Z.seiten = -1
} elseif ($art -eq 'programm') {
  $verben = @((New-Object System.Diagnostics.ProcessStartInfo $pfad).Verbs)
  if (-not ($verben -contains 'print' -or $verben -contains 'printto')) { Aus @{ ok = $false; fehler = 'kein_druckprogramm'; code = 'VERB' }; return }
  $printto = ($verben -contains 'printto')
  $Z.seiten = -1
} else { Aus @{ ok = $false; fehler = 'art_unbekannt'; code = 'ART' }; return }
if ($Z.seiten -gt [int]$A.max_seiten) { Aus @{ ok = $false; fehler = 'zu_viele_seiten'; code = 'SEITEN'; seiten = $Z.seiten }; return }
if ($A.nur_pruefen) {
  if ($Z.bild) { $Z.bild.Dispose() }
  Aus @{ ok = $true; seiten = $Z.seiten; drucker = $name; max_kopien = [int]$ps.MaximumCopies; printto = $printto; geprueft = $true }; return
}
if ($art -eq 'programm') {
  for ($i = 0; $i -lt $kopien; $i++) {
    if ($printto) { Start-Process -FilePath $pfad -Verb PrintTo -ArgumentList ('"' + $name + '"') -WindowStyle Hidden }
    else { Start-Process -FilePath $pfad -Verb Print -WindowStyle Hidden }
    Start-Sleep -Milliseconds 800
  }
  Aus @{ ok = $true; seiten = -1; drucker = $name; kopien = $kopien; printto = $printto }; return
}
$doc = New-Object System.Drawing.Printing.PrintDocument
$doc.PrinterSettings = $ps
$doc.DocumentName = 'Nova - ' + [System.IO.Path]::GetFileName($pfad)
$doc.DefaultPageSettings.Margins = New-Object System.Drawing.Printing.Margins 40, 40, 40, 40
$doc.PrintController = New-Object System.Drawing.Printing.StandardPrintController
$schrift = New-Object System.Drawing.Font 'Consolas', 10
$format = New-Object System.Drawing.StringFormat
if ($art -eq 'text') {
  $doc.add_PrintPage({
    param($s, $e)
    $r = $e.MarginBounds
    $zeichen = 0; $zeilen = 0
    [void]$e.Graphics.MeasureString($Z.rest, $schrift, (New-Object System.Drawing.SizeF ([single]$r.Width), ([single]$r.Height)), $format, [ref]$zeichen, [ref]$zeilen)
    if ($zeichen -le 0) { $e.HasMorePages = $false; return }
    $e.Graphics.DrawString($Z.rest.Substring(0, $zeichen), $schrift, [System.Drawing.Brushes]::Black, (New-Object System.Drawing.RectangleF ([single]$r.Left), ([single]$r.Top), ([single]$r.Width), ([single]$r.Height)), $format)
    $Z.rest = $Z.rest.Substring($zeichen); $Z.nr++
    $e.HasMorePages = ($Z.rest.Length -gt 0 -and $Z.nr -lt [int]$A.max_seiten)
  })
} else {
  $doc.add_PrintPage({
    param($s, $e)
    if ($Z.pdf) { $bild = PdfSeiteBild $Z.pdf $Z.nr 200 } else {
      if ($Z.seiten -gt 1) { [void]$Z.bild.SelectActiveFrame([System.Drawing.Imaging.FrameDimension]::Page, $Z.nr) }
      $bild = $Z.bild
    }
    $r = $e.MarginBounds
    $hx = if ($bild.HorizontalResolution -gt 0) { $bild.HorizontalResolution } else { 96 }
    $hy = if ($bild.VerticalResolution -gt 0) { $bild.VerticalResolution } else { 96 }
    $bw = $bild.Width / $hx * 100.0; $bh = $bild.Height / $hy * 100.0
    $f = [Math]::Min(1.0, [Math]::Min($r.Width / $bw, $r.Height / $bh))
    $w = $bw * $f; $h = $bh * $f
    $e.Graphics.DrawImage($bild, [single]($r.Left + ($r.Width - $w) / 2), [single]$r.Top, [single]$w, [single]$h)
    if ($Z.pdf) { $bild.Dispose() }
    $Z.nr++
    $e.HasMorePages = ($Z.nr -lt $Z.seiten)
  })
}
$laeufe = 1
if ($kopien -le [int]$ps.MaximumCopies) { $ps.Copies = [int16]$kopien; $ps.Collate = $true } else { $ps.Copies = 1; $laeufe = $kopien }
for ($i = 0; $i -lt $laeufe; $i++) { $Z.nr = 0; $Z.rest = $Z.text; $doc.Print() }
if ($Z.bild) { $Z.bild.Dispose() }
Aus @{ ok = $true; seiten = $(if ($art -eq 'text') { $Z.nr } else { $Z.seiten }); drucker = $name; kopien = $kopien }
"""

_FEHLER = {
    "80210002": "Papierstau im Scanner.",
    "80210003": "Kein Papier im Einzug - leg das Blatt auf das Glas oder in den Einzug.",
    "80210004": "Problem mit dem Papier im Scanner.",
    "80210005": "Der Scanner ist offline - ist er eingeschaltet und verbunden?",
    "80210006": "Der Scanner ist gerade besch\u00e4ftigt - kurz warten und nochmal.",
    "80210007": "Der Scanner w\u00e4rmt sich noch auf - gleich nochmal versuchen.",
    "80210008": "Der Scanner braucht deine Hilfe (Anzeige am Ger\u00e4t ansehen).",
    "8021000A": "Keine Verbindung zum Scanner (Kabel/WLAN pr\u00fcfen).",
    "8021000C": "Die Einstellung passt nicht zum Scanner - andere Aufl\u00f6sung/Farbe versuchen.",
    "8021000D": "Der Scanner ist gesperrt (Verriegelung am Ger\u00e4t l\u00f6sen).",
    "80210015": "Kein Scanner gefunden - ist er eingeschaltet und verbunden?",
    "80210016": "Der Scannerdeckel ist offen.",
    "80210017": "Die Scannerlampe ist aus.",
    "KEIN": "Kein Scanner gefunden - ist er eingeschaltet und per USB/WLAN verbunden?",
    "OCR": ("Die Windows-Texterkennung hat keine Sprache. Einstellungen \u2192 Zeit und Sprache \u2192 Sprache \u2192 "
            "Deutsch \u2192 Sprachoptionen \u2192 \u201eOptische Zeichenerkennung\u201c nachinstallieren."),
    "DRUCKER": "Diesen Drucker kennt Windows nicht (mehr).",
    "VERB": ("F\u00fcr diese Dateiart ist kein Programm zum Drucken eingerichtet. \u00d6ffne die Datei und drucke dort "
             "mit Strg+P - oder speichere sie als PDF, das drucke ich selbst."),
    "SEITEN": f"Zu viele Seiten - mehr als {MAX_SEITEN} drucke ich nicht in einem Auftrag.",
}


def fehlertext(code: str, meldung: str = "") -> str:
    code = (code or "").upper()
    if code in _FEHLER:
        return _FEHLER[code]
    meldung = re.sub(r"\s+", " ", meldung or "").strip()
    return (meldung[:300] or "Das ging nicht.") + (f" (Code {code})" if code and code != "00000000" else "")


def _powershell(skript: str, argumente: dict, timeout: float = 60.0, lauf=None) -> dict:
    """Fuehrt eines der festen Skripte aus. Angaben als JSON in NOVA_ARGS - nie im Skripttext."""
    if skript not in SKRIPTE:
        raise GeraetFehler(f"Unbekanntes Skript: {skript}")
    if not verfuegbar():
        raise GeraetFehler("Scanner und Drucker steuere ich nur unter Windows.")
    from .geheimnisse import umgebung_ohne_geheimnisse

    lauf = lauf or subprocess.run
    env = umgebung_ohne_geheimnisse()
    env["NOVA_ARGS"] = json.dumps(argumente, ensure_ascii=True)
    env["NOVA_SKRIPT"] = _VORSPANN.replace("#KOERPER#", SKRIPTE[skript])
    kodiert = base64.b64encode(_LADER.encode("utf-16-le")).decode("ascii")
    try:
        r = lauf(["powershell.exe", "-NoProfile", "-NonInteractive", "-STA", "-ExecutionPolicy", "Bypass",
                  "-EncodedCommand", kodiert], capture_output=True, timeout=timeout, env=env,
                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired as exc:
        raise GeraetFehler(f"Windows hat nicht rechtzeitig geantwortet ({int(timeout)} s).") from exc
    except OSError as exc:
        raise GeraetFehler(f"PowerShell lie\u00df sich nicht starten ({exc}).") from exc
    aus = (r.stdout or b"").decode("utf-8", errors="replace").strip()
    try:
        daten = json.loads(aus.splitlines()[-1]) if aus else None
    except ValueError:
        daten = None
    if not isinstance(daten, dict):
        fehler = (r.stderr or b"").decode("utf-8", errors="replace")
        meldung = re.findall(r"<S S=\"Error\">(.*?)</S>", fehler)
        text = " ".join(meldung).replace("_x000D__x000A_", " ") if meldung else fehler
        raise GeraetFehler(re.sub(r"\s+", " ", text).strip()[:300] or "Unerwartete Antwort von Windows.")
    if not daten.get("ok"):
        raise GeraetFehler(fehlertext(str(daten.get("code") or ""), str(daten.get("fehler") or "")))
    return daten


def _ps(ps):
    return ps or _powershell


# ---------------------------------------------------------------------------------------------- Scanner
def scanner_liste(ps=None) -> list[dict]:
    """[{id, name, hersteller}] - leer, wenn kein Scanner da ist (oder WIA fehlt)."""
    erg = _ps(ps)("scanner_liste", {}, 30.0)
    return [s for s in (erg.get("scanner") or []) if isinstance(s, dict)]


def dpi_waehlen(dpi) -> int:
    """Naechste erlaubte Aufloesung (75 ... 600)."""
    try:
        d = int(dpi)
    except (TypeError, ValueError):
        return 300
    return min(DPI_ERLAUBT, key=lambda x: (abs(x - d), x))


def _sicherer_name(name: str) -> str:
    s = re.sub(r"[^A-Za-z0-9_\-]+", "_", (name or "").strip())[:40].strip("_")
    return s


def _freier_pfad(ordner: Path, stamm: str, endung: str) -> Path:
    p = ordner / f"{stamm}{endung}"
    n = 2
    while p.exists():
        p = ordner / f"{stamm}_{n}{endung}"
        n += 1
    return p


def scan_ziel(ordner: Path, name: str = "", format: str = "png") -> Path:
    """Dateiname fuer einen neuen Scan (nie eine vorhandene Datei ueberschreiben)."""
    stamm = time.strftime("scan_%Y-%m-%d_%H-%M-%S")
    eigen = _sicherer_name(name)
    if eigen:
        stamm = f"{eigen}_{time.strftime('%Y-%m-%d')}"
    return _freier_pfad(Path(ordner), stamm, ".pdf" if format == "pdf" else ".png")


def scannen(ziel: Path, *, geraet: str = "", dpi: int = 300, farbe: str = "farbe", lesen: bool = False,
            ps=None) -> dict:
    """Eine Seite scannen nach `ziel` (.png oder .pdf). Mit lesen=True danach Texterkennung; der Text landet
    zusaetzlich als gleichnamige .txt daneben (so findet ihn das Beleg-Einlesen spaeter).

    Rueckgabe: {pfad, breite, hoehe, dpi, geraet, text, text_datei}."""
    ziel = Path(ziel)
    if farbe not in FARBEN:
        raise GeraetFehler("farbe: farbe, grau oder sw.")
    als_pdf = ziel.suffix.lower() == ".pdf"
    dpi = dpi_waehlen(dpi)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    png = ziel if not als_pdf else _freier_pfad(ziel.parent, "." + ziel.stem + ".scan", ".png")
    jpeg = _freier_pfad(ziel.parent, "." + ziel.stem + ".scan", ".jpg") if als_pdf else None
    lauf = _ps(ps)
    try:
        erg = lauf("scannen", {"geraet": geraet or "", "dpi": dpi, "intent": FARBEN[farbe], "pfad": str(png),
                               "jpeg_pfad": str(jpeg) if jpeg else ""}, 180.0)
        if not png.exists():
            raise GeraetFehler("Der Scanner hat kein Bild geliefert.")
        if als_pdf:
            if jpeg is None or not jpeg.exists():
                raise GeraetFehler("Das PDF lie\u00df sich nicht bauen (kein JPEG vom Scanner).")
            ziel.write_bytes(pdf_aus_jpegs([(jpeg.read_bytes(), float(dpi))]))
        text = ""
        text_datei = None
        if lesen:
            texte = texterkennung([png], ps=lauf)
            text = texte.get(str(png), "")
            if text.strip():
                text_datei = ziel.with_suffix(".txt")
                text_datei.write_text(text, encoding="utf-8")
    finally:
        for temp in ((png, jpeg) if als_pdf else (jpeg,)):
            if temp is not None:
                try:
                    temp.unlink()
                except OSError:
                    pass
    return {"pfad": ziel, "breite": int(erg.get("breite") or 0), "hoehe": int(erg.get("hoehe") or 0), "dpi": dpi,
            "geraet": str(erg.get("geraet") or ""), "text": text, "text_datei": text_datei}


def texterkennung(pfade, ps=None) -> dict[str, str]:
    """Text aus Bildern/Scan-PDFs (Windows-Texterkennung) -> {str(pfad): text}. In Bloecken, damit viele
    Belege nicht Minuten dauern."""
    pfade = [Path(p) for p in pfade]
    aus: dict[str, str] = {}
    lauf = _ps(ps)
    for start in range(0, len(pfade), 25):
        block = pfade[start:start + 25]
        erg = lauf("texterkennung", {"pfade": [str(p) for p in block], "max_pdf_seiten": OCR_MAX_PDF_SEITEN},
                   30.0 + 8.0 * len(block))
        texte = erg.get("texte") or {}
        for p in block:
            aus[str(p)] = str(texte.get(str(p)) or "")
    return aus


# ---------------------------------------------------------------------------------------------- PDF
def jpeg_masse(daten: bytes) -> tuple[int, int, int]:
    """(breite, hoehe, farbkanaele) aus dem SOF-Kopf eines JPEG."""
    if daten[:2] != b"\xff\xd8":
        raise GeraetFehler("Kein JPEG.")
    i = 2
    while i + 9 < len(daten):
        if daten[i] != 0xFF:
            i += 1
            continue
        marker = daten[i + 1]
        if marker == 0xFF:
            i += 1
            continue
        if marker in (0x01, 0xD8) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        laenge = int.from_bytes(daten[i + 2:i + 4], "big")
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            hoehe = int.from_bytes(daten[i + 5:i + 7], "big")
            breite = int.from_bytes(daten[i + 7:i + 9], "big")
            return breite, hoehe, daten[i + 9]
        if marker == 0xDA or laenge < 2:
            break
        i += 2 + laenge
    raise GeraetFehler("JPEG ohne Bildgr\u00f6\u00dfe.")


def pdf_aus_jpegs(seiten: list[tuple[bytes, float]]) -> bytes:
    """Ein PDF aus JPEG-Seiten bauen (je Seite (jpeg_bytes, dpi)); Seitengroesse = echte Groesse des Scans."""
    if not seiten:
        raise GeraetFehler("Keine Seiten.")
    objekte: dict[int, bytes] = {}
    kinder = []
    nr = 3
    for daten, dpi in seiten:
        breite, hoehe, kanaele = jpeg_masse(daten)
        farbraum = {1: b"/DeviceGray", 3: b"/DeviceRGB", 4: b"/DeviceCMYK"}.get(kanaele)
        if farbraum is None:
            raise GeraetFehler("Unbekanntes JPEG-Farbformat.")
        dpi = float(dpi) if dpi and dpi > 0 else 300.0
        w, h = breite * 72.0 / dpi, hoehe * 72.0 / dpi
        seite, bild, inhalt = nr, nr + 1, nr + 2
        nr += 3
        kinder.append(seite)
        zeichnen = f"q {w:.2f} 0 0 {h:.2f} 0 0 cm /Im0 Do Q".encode("ascii")
        objekte[seite] = (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {w:.2f} {h:.2f}] /Resources << /XObject "
                          f"<< /Im0 {bild} 0 R >> >> /Contents {inhalt} 0 R >>").encode("ascii")
        dekodieren = b" /Decode [1 0 1 0 1 0 1 0]" if kanaele == 4 else b""
        objekte[bild] = (b"<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace %s "
                         b"/BitsPerComponent 8 /Filter /DCTDecode%s /Length %d >>\nstream\n"
                         % (breite, hoehe, farbraum, dekodieren, len(daten)) + daten + b"\nendstream")
        objekte[inhalt] = b"<< /Length %d >>\nstream\n" % len(zeichnen) + zeichnen + b"\nendstream"
    objekte[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objekte[2] = ("<< /Type /Pages /Kids [" + " ".join(f"{k} 0 R" for k in kinder)
                  + f"] /Count {len(kinder)} >>").encode("ascii")
    aus = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    stellen = {}
    for i in range(1, nr):
        stellen[i] = len(aus)
        aus += b"%d 0 obj\n" % i + objekte[i] + b"\nendobj\n"
    xref = len(aus)
    aus += b"xref\n0 %d\n0000000000 65535 f \n" % nr
    aus += b"".join(b"%010d 00000 n \n" % stellen[i] for i in range(1, nr))
    aus += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (nr, xref)
    return bytes(aus)


# ---------------------------------------------------------------------------------------------- Drucker
def drucker_liste(ps=None) -> list[dict]:
    """[{name, standard, offline, netzwerk, virtuell}] - virtuell = PDF/XPS/OneNote/Fax (kein Papier)."""
    erg = _ps(ps)("drucker_liste", {}, 30.0)
    aus = []
    for d in erg.get("drucker") or []:
        if isinstance(d, dict) and d.get("name"):
            d = dict(d)
            d["virtuell"] = bool(_VIRTUELL.search(str(d["name"])))
            aus.append(d)
    return aus


def standarddrucker(liste: list[dict]) -> dict | None:
    for d in liste:
        if d.get("standard"):
            return d
    return None


def drucker_waehlen(liste: list[dict], wunsch: str = "") -> dict:
    """Den gewuenschten Drucker aus der echten Liste waehlen (genau, sonst eindeutiger Teil des Namens);
    ohne Wunsch den Standarddrucker. Nur Namen aus dieser Liste gehen an Windows weiter."""
    if not liste:
        raise GeraetFehler("Kein Drucker eingerichtet (Windows-Einstellungen \u2192 Bluetooth und Ger\u00e4te "
                           "\u2192 Drucker und Scanner).")
    w = (wunsch or "").strip().lower()
    if not w:
        d = standarddrucker(liste)
        if d is None:
            raise GeraetFehler("Es ist kein Standarddrucker eingestellt - sag mir, welcher Drucker es sein soll.")
        return d
    genau = [d for d in liste if str(d["name"]).lower() == w]
    if genau:
        return genau[0]
    teil = [d for d in liste if w in str(d["name"]).lower()]
    if len(teil) == 1:
        return teil[0]
    namen = ", ".join(str(d["name"]) for d in (teil or liste))
    raise GeraetFehler(f"Welcher Drucker? '{wunsch}' passt {'zu mehreren' if teil else 'zu keinem'}: {namen}")


def druck_art(pfad: Path) -> str | None:
    endung = Path(pfad).suffix.lower()
    if endung == ".pdf":
        return "pdf"
    if endung in BILD_ENDUNGEN:
        return "bild"
    if endung in TEXT_ENDUNGEN:
        return "text"
    if endung in PROGRAMM_ENDUNGEN:
        return "programm"
    return None


def _kodierung(pfad: Path) -> str:
    try:
        Path(pfad).read_bytes()[:2_000_000].decode("utf-8")
        return "utf8"
    except UnicodeDecodeError:
        return "cp1252"
    except OSError:
        return "utf8"


def _druck_argumente(pfad: Path, drucker: dict, kopien: int, nur_pruefen: bool) -> dict:
    art = druck_art(pfad)
    if art is None:
        raise GeraetFehler("Diese Dateiart drucke ich nicht - nur Dokumente (PDF, Text, Office) und Bilder.")
    name = str(drucker.get("name") or "")
    if not name or '"' in name:
        raise GeraetFehler("Dieser Druckername geht nicht.")
    k = int(kopien)
    if not 1 <= k <= MAX_KOPIEN:
        raise GeraetFehler(f"Kopien: 1 bis {MAX_KOPIEN} auf einmal.")
    argumente = {"pfad": str(pfad), "art": art, "kopien": k, "drucker": name, "max_seiten": MAX_SEITEN,
                 "nur_pruefen": bool(nur_pruefen)}
    if art == "text":
        argumente["kodierung"] = _kodierung(pfad)
    return argumente


def drucken_pruefen(pfad: Path, drucker: dict, kopien: int = 1, ps=None) -> dict:
    """Alles pruefen, ohne zu drucken: Datei lesbar, Drucker gueltig, Seitenzahl (-1 = unbekannt)."""
    return _ps(ps)("drucken", _druck_argumente(Path(pfad), drucker, kopien, True), 60.0)


def drucken(pfad: Path, drucker: dict, kopien: int = 1, ps=None) -> dict:
    """Wirklich drucken. Die Rueckfrage beim Menschen macht das Werkzeug VORHER."""
    return _ps(ps)("drucken", _druck_argumente(Path(pfad), drucker, kopien, False), 180.0)
