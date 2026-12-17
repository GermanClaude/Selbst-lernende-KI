"""Jede App bedienen - fuer JEDES KI-Modell, auch ohne Bildverstaendnis (z.B. DeepSeek).

Statt Bildschirmfotos (nur fuer Modelle, die Bilder sehen) liest Nova Fenster und Bedienelemente als TEXT:
- Windows-Bedienungshilfen (UI Automation): Fenster, Knoepfe, Felder, Menues - mit Namen; klicken, Text
  eintragen, lesen, ausklappen. Funktioniert in fast allen Programmen (Office, Browser, Explorer, Einstellungen).
- Texterkennung des Bildschirms (Windows.Media.Ocr) mit Koordinaten - fuer Apps ohne Bedienungshilfen
  (Spiele, manche Java-/Electron-Apps): "klick auf den Text 'Weiter'".
- Programme nach Namen starten (Startmenue + Store-Apps), Zwischenablage, Prozesse, Maus.

Alles ueber die Windows PowerShell 5.1, die bei jedem Windows dabei ist - keine Zusatzpakete. Die Angaben der
KI gehen als JSON in einer Umgebungsvariable hinein (nie in den Skripttext) - so kann nichts eingeschleust werden.
Das eigene Fenster von Nova (und ihr Prozess) ist tabu: Sonst koennte sie sich ueber ihre Einstellungen selbst
mehr Rechte geben.
"""
from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import tempfile

TIMEOUT = 45.0
# Das Skript selbst steht in NOVA_SKRIPT (Umgebung, bis ~32 000 Zeichen), auf der Befehlszeile nur dieser kleine
# Lader - sonst sprengen grosse Skripte die Windows-Grenze fuer Befehlszeilen (WinError 206 "zu lang").
_LADER = ". ([scriptblock]::Create($env:NOVA_SKRIPT))"


class SteuerFehler(RuntimeError):
    pass


def verfuegbar() -> bool:
    return sys.platform == "win32"


_VORSPANN = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$A = $env:NOVA_ARGS | ConvertFrom-Json
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class NovaU32 {
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, int d, UIntPtr e);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern IntPtr GetAncestor(IntPtr h, uint f);
  [DllImport("user32.dll")] public static extern void SwitchToThisWindow(IntPtr h, bool alt);
  [DllImport("user32.dll")] public static extern void keybd_event(byte k, byte s, uint f, UIntPtr e);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] public static extern IntPtr WindowFromPoint(POINT p);
  [DllImport("user32.dll")] public static extern bool ScreenToClient(IntPtr h, ref POINT p);
  [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X; public int Y; }
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern short VkKeyScanW(char c);
  [StructLayout(LayoutKind.Sequential)] public struct MAUS { public int dx; public int dy; public uint d; public uint f; public uint t; public IntPtr e; }
  [StructLayout(LayoutKind.Sequential)] public struct TASTE { public ushort vk; public ushort scan; public uint f; public uint t; public IntPtr e; }
  [StructLayout(LayoutKind.Explicit)] public struct EINS { [FieldOffset(0)] public MAUS m; [FieldOffset(0)] public TASTE k; }
  [StructLayout(LayoutKind.Sequential)] public struct EINGABE { public uint typ; public EINS u; }
  [DllImport("user32.dll")] static extern uint SendInput(uint n, EINGABE[] p, int groesse);
  // Zeichen ohne eigene Taste im Tastaturlayout (z.B. Gedankenstrich, Pfeile, Emojis) direkt als Unicode senden.
  public static uint Unicode(string s) {
    var e = new EINGABE[s.Length * 2]; int i = 0;
    foreach (char c in s) {
      e[i].typ = 1; e[i].u.k.scan = c; e[i].u.k.f = 4; i++;
      e[i].typ = 1; e[i].u.k.scan = c; e[i].u.k.f = 6; i++;
    }
    return SendInput((uint)e.Length, e, Marshal.SizeOf(typeof(EINGABE)));
  }
}
'@
[void][NovaU32]::SetProcessDPIAware()
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
# Klassische Windows-Bedienelemente (Win32/WinForms) brauchen die Client-Proxies - sonst ist alles nur "Pane".
try {
  Add-Type -AssemblyName UIAutomationClientsideProviders
  [System.Windows.Automation.ClientSettings]::RegisterClientSideProviderAssembly([UIAutomationClientsideProviders.UIAutomationClientSideProviders].Assembly.GetName())
} catch {}
$EigenTitel = @($A.eigen_titel)
function IstEigen($w) {
  try { return ($w.Current.ProcessId -eq [int]$A.eigen_pid) -or ($EigenTitel -contains $w.Current.Name) } catch { return $false }
}
function EigeneRechtecke {
  $alle = [System.Windows.Automation.AutomationElement]::RootElement.FindAll([System.Windows.Automation.TreeScope]::Children, [System.Windows.Automation.Condition]::TrueCondition)
  foreach ($w in $alle) { if (IstEigen $w) { $w.Current.BoundingRectangle } }
}
function Aus($o) { $o | ConvertTo-Json -Depth 6 -Compress }
# SendKeys kann Zeichen ohne eigene Taste nicht (VkKeyScan = -1): es drueckt dann Umschalt+Strg+Alt mit -
# Alt+Leertaste oeffnet das Fenstermenue, ein 'N' danach minimiert das Fenster. Solche Zeichen gehen als Unicode raus.
function TextTippen([string]$text, [switch]$OhneEnter) {
  Add-Type -AssemblyName System.Windows.Forms
  $text = $text -replace "`r`n", "`n"
  $lauf = New-Object System.Text.StringBuilder; $uni = $false
  foreach ($c in $text.ToCharArray()) {
    $u = ($c -ne "`n") -and ([NovaU32]::VkKeyScanW($c) -eq -1)
    if ($lauf.Length -gt 0 -and $u -ne $uni) { TeilSenden $lauf.ToString() $uni $OhneEnter.IsPresent; [void]$lauf.Clear() }
    $uni = $u; [void]$lauf.Append($c)
  }
  if ($lauf.Length -gt 0) { TeilSenden $lauf.ToString() $uni $OhneEnter.IsPresent }
}
function TeilSenden([string]$s, [bool]$uni, [bool]$ohneEnter) {
  if ($uni) { [void][NovaU32]::Unicode($s); Start-Sleep -Milliseconds 20; return }
  $t = $s -replace '([+^%~(){}\[\]])', '{$1}'
  if (-not $ohneEnter) { $t = $t -replace "`n", '{ENTER}' }
  [System.Windows.Forms.SendKeys]::SendWait($t)
}
function Klick([int]$x, [int]$y, [string]$knopf = 'links', [int]$mal = 1) {
  foreach ($r in @(EigeneRechtecke)) {
    if (-not $r.IsEmpty -and $x -ge $r.Left -and $x -le $r.Right -and $y -ge $r.Top -and $y -le $r.Bottom) {
      throw 'Das ist Novas eigenes Fenster - dort klicke ich nicht (Einstellungen aendert nur dein Mensch).'
    }
  }
  [void][NovaU32]::SetCursorPos($x, $y); Start-Sleep -Milliseconds 60
  $ab = 0x2; $auf = 0x4
  if ($knopf -eq 'rechts') { $ab = 0x8; $auf = 0x10 } elseif ($knopf -eq 'mitte') { $ab = 0x20; $auf = 0x40 }
  for ($i = 0; $i -lt $mal; $i++) { [NovaU32]::mouse_event($ab,0,0,0,[UIntPtr]::Zero); [NovaU32]::mouse_event($auf,0,0,0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 70 }
}
"""

_UIA = r"""
$AE = [System.Windows.Automation.AutomationElement]
$Root = $AE::RootElement
$Eigen = [int]$A.eigen_pid
function Typ($e) { ($e.Current.ControlType.ProgrammaticName -replace '^ControlType\.', '') }
function FensterListe {
  $alle = $Root.FindAll([System.Windows.Automation.TreeScope]::Children, [System.Windows.Automation.Condition]::TrueCondition)
  foreach ($w in $alle) {
    try { if ($w.Current.Name -and -not (IstEigen $w) -and -not $w.Current.IsOffscreen) { $w } } catch {}
  }
}
function ProzessName([int]$p) { try { (Get-Process -Id $p -ErrorAction Stop).ProcessName } catch { '' } }
function FindeFenster {
  $liste = @(FensterListe)
  if ($A.fenster -match '^\d+$') {
    $h = [int]$A.fenster
    foreach ($w in $liste) { if ($w.Current.NativeWindowHandle -eq $h) { return $w } }
  }
  $t = [string]$A.fenster
  if (-not $t) {
    $fg = [NovaU32]::GetForegroundWindow().ToInt64()
    foreach ($w in $liste) { if ($w.Current.NativeWindowHandle -eq $fg) { return $w } }
    throw 'Kein Fenster angegeben und das Fenster im Vordergrund gehoert Nova selbst (oder ist keins).'
  }
  foreach ($w in $liste) { if ($w.Current.Name -ieq $t) { return $w } }
  foreach ($w in $liste) { if ($w.Current.Name -like "*$t*") { return $w } }
  foreach ($w in $liste) { if ((ProzessName $w.Current.ProcessId) -like "*$t*") { return $w } }
  throw "Kein Fenster gefunden, das '$t' heisst (aktion 'liste' zeigt alle)."
}
function Elemente($fenster, [int]$max) {
  $walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
  $aus = New-Object System.Collections.ArrayList
  $warte = New-Object System.Collections.Queue
  $warte.Enqueue(@($fenster, 0))
  while ($warte.Count -gt 0 -and $aus.Count -lt $max) {
    $paar = $warte.Dequeue(); $e = $paar[0]; $tiefe = $paar[1]
    $k = $walker.GetFirstChild($e)
    while ($k -ne $null -and $aus.Count -lt $max) {
      try {
        if (-not $k.Current.IsOffscreen) { [void]$aus.Add($k) }
        if ($tiefe -lt 25) { $warte.Enqueue(@($k, $tiefe + 1)) }
      } catch {}
      $k = $walker.GetNextSibling($k)
    }
  }
  ,$aus
}
function Beschreibe($e, [int]$nr) {
  $c = $e.Current
  $d = [ordered]@{ nr = $nr; typ = (Typ $e); name = $c.Name }
  if ($c.AutomationId) { $d.id = $c.AutomationId }
  if (-not $c.IsEnabled) { $d.aus = $true }
  if ($c.IsPassword) { $d.passwort = $true }
  else {
    $vp = $null
    if ($e.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern, [ref]$vp)) {
      $v = $vp.Current.Value; if ($v) { $d.wert = $v.Substring(0, [Math]::Min(200, $v.Length)) }
    }
  }
  $d
}
function Passend($e) {
  $c = $e.Current
  if ($A.typ -and (Typ $e) -ne $A.typ) { return $false }
  if ($A.automation_id -and $c.AutomationId -ne $A.automation_id) { return $false }
  if ($A.element) {
    $n = [string]$c.Name; $s = [string]$A.element
    if (-not ($n -ieq $s -or $n -like "*$s*")) { return $false }
  }
  return $true
}
function FindeElement($fenster) {
  $alle = Elemente $fenster 3000
  if ($A.nr -and -not $A.element -and -not $A.automation_id) {
    $i = [int]$A.nr
    if ($i -lt 1 -or $i -gt $alle.Count) { throw "Kein Element Nr. $i (es gibt $($alle.Count))." }
    return $alle[$i - 1]
  }
  $treffer = @($alle | Where-Object { Passend $_ })
  $exakt = @($treffer | Where-Object { $_.Current.Name -ieq [string]$A.element })
  if ($exakt.Count -gt 0) { $treffer = $exakt + @($treffer | Where-Object { $exakt -notcontains $_ }) }
  if ($treffer.Count -eq 0) { throw "Kein passendes Bedienelement gefunden (aktion 'elemente' zeigt alle)." }
  $welches = if ($A.welches) { [int]$A.welches } else { 1 }
  if ($welches -gt $treffer.Count) { throw "Nur $($treffer.Count) passende Elemente." }
  $treffer[$welches - 1]
}
function Mitte($e) {
  $r = $e.Current.BoundingRectangle
  if ($r.IsEmpty) { throw 'Das Element hat keine Position auf dem Bildschirm.' }
  @([int]($r.X + $r.Width / 2), [int]($r.Y + $r.Height / 2))
}
# Hintergrund-Modus Stufe 2: Klicks und Text als Fenster-Nachricht (PostMessage) direkt an das Bedienelement -
# die echte Maus bleibt stehen, kein Fenster kommt nach vorne, die Tastatur des Menschen bleibt frei.
function ZielHwnd($e, [int]$x, [int]$y) {
  $h = [IntPtr]$e.Current.NativeWindowHandle
  if ($h -ne [IntPtr]::Zero) { return $h }
  $p = New-Object NovaU32+POINT; $p.X = $x; $p.Y = $y
  [NovaU32]::WindowFromPoint($p)
}
function StillKlick($e, $w, [string]$knopf = 'links', [int]$mal = 1) {
  $m = Mitte $e
  foreach ($r in @(EigeneRechtecke)) {
    if (-not $r.IsEmpty -and $m[0] -ge $r.Left -and $m[0] -le $r.Right -and $m[1] -ge $r.Top -and $m[1] -le $r.Bottom) {
      throw 'Das ist Novas eigenes Fenster - dort klicke ich nicht (Einstellungen aendert nur dein Mensch).'
    }
  }
  $h = ZielHwnd $e $m[0] $m[1]
  if ($h -eq [IntPtr]::Zero) { throw 'Im Hintergrund-Modus nicht moeglich: das Element hat kein eigenes Fenster.' }
  $p = New-Object NovaU32+POINT; $p.X = $m[0]; $p.Y = $m[1]
  [void][NovaU32]::ScreenToClient($h, [ref]$p)
  $lp = [IntPtr](($p.Y -shl 16) -bor ($p.X -band 0xFFFF))
  $ab = 0x201; $auf = 0x202; $dbl = 0x203; $taste = 1
  if ($knopf -eq 'rechts') { $ab = 0x204; $auf = 0x205; $dbl = 0x206; $taste = 2 }
  [void][NovaU32]::PostMessage($h, 0x200, [IntPtr]::Zero, $lp)
  for ($i = 0; $i -lt $mal; $i++) {
    $art = if ($i -eq 1) { $dbl } else { $ab }
    [void][NovaU32]::PostMessage($h, $art, [IntPtr]$taste, $lp)
    [void][NovaU32]::PostMessage($h, $auf, [IntPtr]::Zero, $lp)
  }
}
function StillText($e, [string]$text) {
  $h = [IntPtr]$e.Current.NativeWindowHandle
  if ($h -eq [IntPtr]::Zero) { throw 'Im Hintergrund-Modus nicht moeglich: dieses Feld nimmt nur echte Tastatur an.' }
  foreach ($z in $text.ToCharArray()) { [void][NovaU32]::PostMessage($h, 0x102, [IntPtr][int]$z, [IntPtr]1) }
}
function StillEnter($e, $w) {
  $h = [IntPtr]$e.Current.NativeWindowHandle
  if ($h -eq [IntPtr]::Zero) { $h = [IntPtr]$w.Current.NativeWindowHandle }
  [void][NovaU32]::PostMessage($h, 0x100, [IntPtr]0x0D, [IntPtr]1)
  [void][NovaU32]::PostMessage($h, 0x102, [IntPtr]0x0D, [IntPtr]1)
  [void][NovaU32]::PostMessage($h, 0x101, [IntPtr]0x0D, [IntPtr]0xC0000001L)
}
function Vorne($w) {
  if ($A.hintergrund) { throw 'Hintergrund-Modus: ich hole kein Fenster nach vorne.' }
  $h = [IntPtr]$w.Current.NativeWindowHandle
  if ([NovaU32]::IsIconic($h)) { [void][NovaU32]::ShowWindow($h, 9) }
  if (IstVorne $h) { return }       # schon vorne: nichts druecken (sonst landen die naechsten Tasten im Menue)
  # Windows erlaubt SetForegroundWindow nur dem, der die letzte Eingabe gemacht hat. Frueher kurz Alt gedrueckt -
  # das Alt kam aber oft erst im NEUEN Fenster an und oeffnete dort die Menueleiste (erstes Zeichen weg, Enter
  # oeffnete 'Datei'). Jetzt: Mausbewegung um 0 Pixel - zaehlt als Eingabe, der Zeiger bleibt, kein Menue.
  [NovaU32]::mouse_event(0x1, 0, 0, 0, [UIntPtr]::Zero)
  [void][NovaU32]::SetForegroundWindow($h)
  Start-Sleep -Milliseconds 120
  if (-not (IstVorne $h)) { try { $w.SetFocus() } catch {}; Start-Sleep -Milliseconds 100 }
}
function IstVorne([IntPtr]$h) {
  $fg = [NovaU32]::GetForegroundWindow()
  if ($fg -eq [IntPtr]::Zero) { return $false }
  return ($fg -eq $h) -or ([NovaU32]::GetAncestor($fg, 2) -eq $h) -or ([NovaU32]::GetAncestor($fg, 3) -eq $h)
}
# Wie Vorne, aber ehrlich: klappt es nicht, gibt es einen Fehler - sonst landen folgende Tasten im falschen Fenster.
function VorneSicher($w) {
  Vorne $w
  $h = [IntPtr]$w.Current.NativeWindowHandle
  for ($i = 0; $i -lt 3; $i++) {
    if (IstVorne $h) { return }
    [NovaU32]::SwitchToThisWindow($h, $true); Start-Sleep -Milliseconds 200
  }
  if (IstVorne $h) { return }
  throw 'Windows laesst das Fenster gerade nicht nach vorne holen (z.B. weil gar kein Fenster aktiv ist) - Tasten wuerden im falschen Fenster landen. app_bedienen (klicken/text_eingeben) geht trotzdem.'
}
"""

SKRIPTE: dict[str, str] = {}

SKRIPTE["fenster"] = _UIA + r"""
switch ($A.aktion) {
  'liste' {
    $out = foreach ($w in FensterListe) {
      $c = $w.Current
      [ordered]@{ fenster = $c.Name; handle = $c.NativeWindowHandle; programm = (ProzessName $c.ProcessId) }
    }
    Aus @($out); break
  }
  default {
    $w = FindeFenster
    $wp = $null; [void]$w.TryGetCurrentPattern([System.Windows.Automation.WindowPattern]::Pattern, [ref]$wp)
    switch ($A.aktion) {
      'fokus' { VorneSicher $w }
      'minimieren' { $wp.SetWindowVisualState('Minimized') }
      'maximieren' { $wp.SetWindowVisualState('Maximized') }
      'wiederherstellen' { $wp.SetWindowVisualState('Normal') }
      'schliessen' {
        $pn = (ProzessName $w.Current.ProcessId).ToLower()
        if (@('explorer','shellexperiencehost','startmenuexperiencehost','searchhost','sihost','claude') -contains $pn) { throw "Das Fenster von '$pn' schliesse ich nicht (Windows-Taskleiste/Shell bzw. Claude)." }
        if ($wp) { $wp.Close() } else { throw 'Dieses Fenster laesst sich nicht so schliessen.' }
      }
      default { throw "Unbekannte Aktion '$($A.aktion)'." }
    }
    Aus @{ ok = $true; fenster = $w.Current.Name }
  }
}
"""

SKRIPTE["bedienen"] = _UIA + r"""
$w = FindeFenster
switch ($A.aktion) {
  'elemente' {
    $alle = Elemente $w ([int]$A.max)
    $out = New-Object System.Collections.ArrayList
    for ($i = 0; $i -lt $alle.Count; $i++) {
      $e = $alle[$i]
      if (($A.element -or $A.typ) -and -not (Passend $e)) { continue }
      $d = Beschreibe $e ($i + 1)
      if (-not $d.name -and -not $d.wert -and -not $d.id -and @('Pane','Group','Custom','Separator') -contains $d.typ) { continue }
      [void]$out.Add($d)
    }
    Aus @{ fenster = $w.Current.Name; elemente = @($out); gesamt = $alle.Count }; break
  }
  'lesen' {
    $e = if ($A.element -or $A.automation_id -or $A.nr) { FindeElement $w } else { $w }
    if ($e.Current.IsPassword) { throw 'Das ist ein Passwortfeld - das lese ich nicht.' }
    $text = $null; $tp = $null; $vp = $null
    if ($e.TryGetCurrentPattern([System.Windows.Automation.TextPattern]::Pattern, [ref]$tp)) { $text = $tp.DocumentRange.GetText(30000) }
    elseif ($e.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern, [ref]$vp)) { $text = $vp.Current.Value }
    if (-not $text) {
      $teile = foreach ($k in (Elemente $e 1500)) { $n = $k.Current.Name; if ($n -and -not $k.Current.IsPassword) { $n } }
      $text = (@($e.Current.Name) + @($teile)) -join "`n"
    }
    Aus @{ element = $e.Current.Name; text = $text }; break
  }
  default {
    $e = FindeElement $w
    $c = $e.Current
    $wie = ''
    switch ($A.aktion) {
      'klicken' {
        $p = $null
        $mal = $(if ($A.doppelt) {2} else {1})
        if ($A.hintergrund -and ($A.knopf -and $A.knopf -ne 'links' -or $A.doppelt)) { StillKlick $e $w ([string]$A.knopf) $mal; $wie = 'nachricht' }
        elseif ($A.knopf -and $A.knopf -ne 'links' -or $A.doppelt) { Vorne $w; $m = Mitte $e; Klick $m[0] $m[1] ([string]$A.knopf) $mal; $wie = 'maus' }
        elseif ($e.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern, [ref]$p)) { $p.Invoke(); $wie = 'invoke' }
        elseif ($e.TryGetCurrentPattern([System.Windows.Automation.TogglePattern]::Pattern, [ref]$p)) { $p.Toggle(); $wie = 'umschalten' }
        elseif ($e.TryGetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern, [ref]$p)) { $p.Select(); $wie = 'auswaehlen' }
        elseif ($e.TryGetCurrentPattern([System.Windows.Automation.ExpandCollapsePattern]::Pattern, [ref]$p)) { $p.Expand(); $wie = 'ausklappen' }
        elseif ($A.hintergrund) { StillKlick $e $w; $wie = 'nachricht' }
        else { Vorne $w; $m = Mitte $e; Klick $m[0] $m[1]; $wie = 'maus' }
      }
      'text_eingeben' {
        if ($c.IsPassword) { throw 'Das ist ein Passwortfeld - Passwoerter gibt dein Mensch selbst ein.' }
        $vp = $null
        if ($e.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern, [ref]$vp) -and -not $vp.Current.IsReadOnly) {
          $vp.SetValue([string]$A.text); $wie = 'wert'
        } elseif ($A.hintergrund) {
          StillText $e ([string]$A.text); $wie = 'nachricht'
        } else {
          Vorne $w; try { $e.SetFocus() } catch { $m = Mitte $e; Klick $m[0] $m[1] }
          TextTippen ([string]$A.text) -OhneEnter; $wie = 'tippen'
        }
        if ($A.enter -and $A.hintergrund) { StillEnter $e $w }
        elseif ($A.enter) { Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.SendKeys]::SendWait('{ENTER}') }
      }
      'fokus' { Vorne $w; $e.SetFocus(); $wie = 'fokus' }
      'ausklappen' {
        $p = $null
        if ($e.TryGetCurrentPattern([System.Windows.Automation.ExpandCollapsePattern]::Pattern, [ref]$p)) {
          if ($p.Current.ExpandCollapseState -eq 'Expanded') { $p.Collapse(); $wie = 'eingeklappt' } else { $p.Expand(); $wie = 'ausgeklappt' }
        } else { throw 'Das laesst sich nicht ausklappen.' }
      }
      default { throw "Unbekannte Aktion '$($A.aktion)'." }
    }
    Aus @{ ok = $true; element = $c.Name; typ = (Typ $e); wie = $wie }
  }
}
"""

SKRIPTE["starten"] = r"""
$ziel = [string]$A.ziel
if ($A.aktion -eq 'liste') {
  $apps = @(Get-StartApps | Where-Object { -not $ziel -or $_.Name -like "*$ziel*" } | Select-Object -First 80 | ForEach-Object { $_.Name })
  Aus @{ apps = $apps }; return
}
if ($ziel -match '^(https?|mailto|ms-settings|steam|spotify|discord|zoommtg|tel):' -or (Test-Path -LiteralPath $ziel)) {
  Start-Process -FilePath $ziel; Aus @{ ok = $true; gestartet = $ziel; wie = 'oeffnen' }; return
}
$apps = @(Get-StartApps)
$app = $apps | Where-Object { $_.Name -ieq $ziel } | Select-Object -First 1
if (-not $app) { $app = $apps | Where-Object { $_.Name -like "$ziel*" } | Select-Object -First 1 }
if (-not $app) { $app = $apps | Where-Object { $_.Name -like "*$ziel*" } | Select-Object -First 1 }
if ($app) {
  Start-Process -FilePath ('shell:AppsFolder\' + $app.AppID)
  Aus @{ ok = $true; gestartet = $app.Name; wie = 'startmenue' }; return
}
try { Start-Process -FilePath $ziel; Aus @{ ok = $true; gestartet = $ziel; wie = 'befehl' } }
catch { throw "Kein Programm '$ziel' gefunden (aktion 'liste' zeigt die installierten Apps)." }
"""

SKRIPTE["ocr"] = r"""
Add-Type -AssemblyName System.Drawing, System.Windows.Forms, System.Runtime.WindowsRuntime
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.IRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Warte($op, [Type]$typ) { $t = $asTask.MakeGenericMethod($typ).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
$x0 = $b.X; $y0 = $b.Y
if ($A.bereich) { $x0 = [int]$A.bereich[0]; $y0 = [int]$A.bereich[1]; $bw = [int]$A.bereich[2]; $bh = [int]$A.bereich[3] } else { $bw = $b.Width; $bh = $b.Height }
if ($A.bildpfad) {
  # Das Bild wurde schon mit mss (Python) aufgenommen - kein GDI-CopyFromScreen (Defender-AMSI-Fehlalarm).
  $bytes = [System.IO.File]::ReadAllBytes([string]$A.bildpfad)
  $ms = New-Object System.IO.MemoryStream (,$bytes)
} else {
  $bmp = New-Object System.Drawing.Bitmap $bw, $bh
  $g = [System.Drawing.Graphics]::FromImage($bmp); $g.CopyFromScreen($x0, $y0, 0, 0, $bmp.Size); $g.Dispose()
  $ms = New-Object System.IO.MemoryStream; $bmp.Save($ms, [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
}
$ms.Position = 0
$stream = [System.IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($ms)
$dec = Warte ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$sb = Warte ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = $null
try { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('de-DE')) } catch {}
if (-not $engine) { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
if (-not $engine) { throw 'Keine Sprache fuer die Windows-Texterkennung installiert.' }
$res = Warte ($engine.RecognizeAsync($sb)) ([Windows.Media.Ocr.OcrResult])
$zeilen = foreach ($z in $res.Lines) {
  $ws = @($z.Words)
  $l = ($ws | ForEach-Object { $_.BoundingRect.X } | Measure-Object -Minimum).Minimum
  $o = ($ws | ForEach-Object { $_.BoundingRect.Y } | Measure-Object -Minimum).Minimum
  $r = ($ws | ForEach-Object { $_.BoundingRect.X + $_.BoundingRect.Width } | Measure-Object -Maximum).Maximum
  $u = ($ws | ForEach-Object { $_.BoundingRect.Y + $_.BoundingRect.Height } | Measure-Object -Maximum).Maximum
  $woerter = foreach ($wd in $ws) { @{ t = $wd.Text; x = [int]($x0 + $wd.BoundingRect.X + $wd.BoundingRect.Width / 2); y = [int]($y0 + $wd.BoundingRect.Y + $wd.BoundingRect.Height / 2) } }
  [ordered]@{ text = $z.Text; x = [int]($x0 + ($l + $r) / 2); y = [int]($y0 + ($o + $u) / 2); woerter = @($woerter) }
}
$zeilen = @($zeilen)
if ($A.aktion -eq 'klicken') {
  $s = [string]$A.text
  $kand = New-Object System.Collections.ArrayList
  foreach ($z in $zeilen) {
    if ($z.text -ieq $s) { [void]$kand.Add(@($z.x, $z.y, $z.text)); continue }
    $ws = @($z.woerter)
    for ($i = 0; $i -lt $ws.Count; $i++) {
      $teil = ''
      for ($j = $i; $j -lt $ws.Count; $j++) {
        $teil = ($teil + ' ' + $ws[$j].t).Trim()
        if ($teil -ieq $s) { [void]$kand.Add(@([int](($ws[$i].x + $ws[$j].x) / 2), [int](($ws[$i].y + $ws[$j].y) / 2), $teil)); break }
      }
    }
  }
  if ($kand.Count -eq 0) { foreach ($z in $zeilen) { if ($z.text -like "*$s*") { [void]$kand.Add(@($z.x, $z.y, $z.text)) } } }
  if ($kand.Count -eq 0) { throw "Den Text '$s' sehe ich nicht auf dem Bildschirm." }
  $welches = if ($A.welches) { [int]$A.welches } else { 1 }
  if ($welches -gt $kand.Count) { throw "Nur $($kand.Count) Stellen mit '$s'." }
  $k = $kand[$welches - 1]
  Klick $k[0] $k[1] ([string]$(if ($A.knopf) { $A.knopf } else { 'links' })) $(if ($A.doppelt) { 2 } else { 1 })
  Aus @{ ok = $true; text = $k[2]; x = $k[0]; y = $k[1]; treffer = $kand.Count }; return
}
Aus @{ zeilen = @($zeilen | ForEach-Object { [ordered]@{ text = $_.text; x = $_.x; y = $_.y } }) }
"""

SKRIPTE["maus"] = r"""
$x = [int]$A.x; $y = [int]$A.y
switch ($A.aktion) {
  'bewegen' { [void][NovaU32]::SetCursorPos($x, $y) }
  'klicken' { Klick $x $y ([string]$(if ($A.knopf) { $A.knopf } else { 'links' })) $(if ($A.doppelt) { 2 } else { 1 }) }
  'ziehen' {
    [void][NovaU32]::SetCursorPos($x, $y); Start-Sleep -Milliseconds 80
    [NovaU32]::mouse_event(0x2,0,0,0,[UIntPtr]::Zero)
    $schritte = 15
    for ($i = 1; $i -le $schritte; $i++) { [void][NovaU32]::SetCursorPos([int]($x + ($A.x2 - $x) * $i / $schritte), [int]($y + ($A.y2 - $y) * $i / $schritte)); Start-Sleep -Milliseconds 25 }
    [NovaU32]::mouse_event(0x4,0,0,0,[UIntPtr]::Zero)
  }
  'scrollen' {
    if ($A.x -or $A.y) { [void][NovaU32]::SetCursorPos($x, $y) }
    $n = if ($A.menge) { [int]$A.menge } else { 3 }
    $richtung = if ($A.richtung -eq 'hoch') { 120 } else { -120 }
    for ($i = 0; $i -lt [Math]::Abs($n); $i++) { [NovaU32]::mouse_event(0x800,0,0,$richtung,[UIntPtr]::Zero); Start-Sleep -Milliseconds 30 }
  }
  default { throw "Unbekannte Aktion '$($A.aktion)'." }
}
Aus @{ ok = $true }
"""

SKRIPTE["tasten"] = r"""
$VK = @{ ctrl=0x11; strg=0x11; control=0x11; alt=0x12; shift=0x10; umschalt=0x10; win=0x5B; windows=0x5B;
  enter=0x0D; return=0x0D; tab=0x09; esc=0x1B; escape=0x1B; space=0x20; leertaste=0x20; backspace=0x08;
  delete=0x2E; entf=0x2E; insert=0x2D; home=0x24; pos1=0x24; end=0x23; ende=0x23; pageup=0x21; pagedown=0x22;
  left=0x25; links=0x25; up=0x26; hoch=0x26; right=0x27; rechts=0x27; down=0x28; runter=0x28;
  printscreen=0x2C; druck=0x2C; volumeup=0xAF; volumedown=0xAE; volumemute=0xAD; playpause=0xB3;
  nexttrack=0xB0; prevtrack=0xB1; capslock=0x14; menu=0x5D; apps=0x5D }
for ($i = 1; $i -le 12; $i++) { $VK["f$i"] = 0x6F + $i }
if ($A.aktion -eq 'tippen') {
  TextTippen ([string]$A.text); Aus @{ ok = $true }; return
}
$codes = foreach ($k in @($A.tasten)) {
  $n = ([string]$k).ToLower()
  if ($VK.ContainsKey($n)) { $VK[$n] } elseif ($n.Length -eq 1) { [int][char]$n.ToUpper() } else { throw "Unbekannte Taste '$k'." }
}
foreach ($c in $codes) { [NovaU32]::keybd_event([byte]$c, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 30 }
[array]::Reverse($codes)
foreach ($c in $codes) { [NovaU32]::keybd_event([byte]$c, 0, 2, [UIntPtr]::Zero); Start-Sleep -Milliseconds 30 }
Aus @{ ok = $true }
"""

SKRIPTE["zwischenablage"] = r"""
if ($A.aktion -eq 'schreiben') { Set-Clipboard -Value ([string]$A.text); Aus @{ ok = $true } }
else { $t = Get-Clipboard -Raw; if ($t -eq $null) { $t = '' }; Aus @{ text = [string]$t } }
"""

SKRIPTE["prozesse"] = r"""
if ($A.aktion -eq 'beenden') {
  $p = Get-Process -Id ([int]$A.pid) -ErrorAction Stop
  # Windows selbst, die Taskleiste/Shell (explorer & Co.) und Nova/Claude beende ich NIE -
  # explorer zu beenden liess z.B. die ganze Taskleiste verschwinden.
  $tabu = @('csrss','wininit','winlogon','lsass','services','smss','system','idle','svchost','dwm','fontdrvhost','lsaiso','registry','memory compression','explorer','shellexperiencehost','startmenuexperiencehost','searchhost','searchapp','sihost','ctfmon','claude')
  if ($p.Id -eq [int]$A.eigen_pid -or $tabu -contains $p.ProcessName.ToLower()) { throw "'$($p.ProcessName)' beende ich nicht (Windows/Taskleiste, Nova oder Claude)." }
  Stop-Process -Id $p.Id -Force -ErrorAction Stop
  Aus @{ ok = $true; name = $p.ProcessName }; return
}
$f = [string]$A.filter
$liste = Get-Process | Where-Object { -not $f -or $_.ProcessName -like "*$f*" -or $_.MainWindowTitle -like "*$f*" } |
  Sort-Object WorkingSet64 -Descending | Select-Object -First 60 | ForEach-Object {
    [ordered]@{ pid = $_.Id; name = $_.ProcessName; mb = [int]($_.WorkingSet64 / 1MB); fenster = $_.MainWindowTitle }
  }
Aus @(@($liste))
"""


def eigene_titel(ki_name: str = "Nova") -> list[str]:
    """Fenstertitel von Novas eigener Oberflaeche (Programmfenster, Browser-Ersatz)."""
    name = (ki_name or "Nova").strip() or "Nova"
    return [name, f"{name} (sieht zu)", "KI"]


def _fenster_info(hwnd) -> tuple[int, str]:
    import ctypes
    from ctypes import wintypes

    u32 = ctypes.windll.user32
    pid = wintypes.DWORD()
    u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    puffer = ctypes.create_unicode_buffer(512)
    u32.GetWindowTextW(hwnd, puffer, 512)
    return int(pid.value), puffer.value


def ist_eigenes_fenster(hwnd, ki_name: str = "Nova") -> bool:
    if not hwnd:
        return False
    pid, titel = _fenster_info(hwnd)
    return pid == os.getpid() or titel in eigene_titel(ki_name)


def eigenes_fenster_vorne(ki_name: str = "Nova") -> bool:
    """Ist gerade Novas eigenes Fenster vorne? Dann darf die KI nicht hineintippen (sonst koennte sie sich
    z.B. per '/stuetzraeder alles' selbst Rechte geben)."""
    if not verfuegbar():
        return False
    try:
        import ctypes

        return ist_eigenes_fenster(ctypes.windll.user32.GetForegroundWindow(), ki_name)
    except Exception:  # noqa: BLE001
        return False


def punkt_im_eigenen_fenster(x: int, y: int, ki_name: str = "Nova") -> bool:
    if not verfuegbar():
        return False
    try:
        import ctypes
        from ctypes import wintypes

        u32 = ctypes.windll.user32
        hwnd = u32.WindowFromPoint(wintypes.POINT(int(x), int(y)))
        wurzel = u32.GetAncestor(hwnd, 2) if hwnd else 0          # GA_ROOT
        return ist_eigenes_fenster(wurzel or hwnd, ki_name)
    except Exception:  # noqa: BLE001
        return False


def _mss_screenshot_png(bereich: list | None) -> tuple[str, list] | None:
    """Bildschirm mit mss aufnehmen und als PNG-Datei ablegen. Ersetzt den PowerShell-GDI-Weg
    (`CopyFromScreen`), der bei Windows Defender einen AMSI-Fehlalarm ausloest ("EmpireGetScreenshot").

    Gibt (pfad, [x0, y0, breite, hoehe]) zurueck - x0/y0 ist der Ursprung der Aufnahme (fuer die
    Koordinaten-Umrechnung), oder None, wenn mss fehlt oder die Aufnahme nicht klappt. Dann faellt der
    Aufrufer auf den bisherigen PowerShell-Weg zurueck, damit die App auch ohne mss weiterlaeuft.
    """
    try:
        import mss as _mss            # noqa: PLC0415 - optionales Paket, nur wenn installiert
        import mss.tools as _mtools    # noqa: PLC0415
    except ModuleNotFoundError:
        return None
    try:
        with _mss.MSS() as sct:        # mss.MSS() (mss.mss() ist veraltet)
            if bereich and len(bereich) >= 4:
                x0, y0 = int(bereich[0]), int(bereich[1])
                mon = {"left": x0, "top": y0, "width": int(bereich[2]), "height": int(bereich[3])}
            else:
                mon = sct.monitors[0]  # ganzer virtueller Bildschirm, inkl. negativer Koordinaten
                x0, y0 = int(mon["left"]), int(mon["top"])
            bild = sct.grab(mon)
            fd, pfad = tempfile.mkstemp(prefix="nova_ocr_", suffix=".png")
            os.close(fd)
            _mtools.to_png(bild.rgb, bild.size, output=pfad)
        return pfad, [x0, y0, int(bild.size.width), int(bild.size.height)]
    except Exception:  # noqa: BLE001 - jede mss-/Datei-Panne -> PowerShell-Rueckfall
        return None


# --- Dauerhafter Helfer (Tempo) -----------------------------------------------------------------------------------
# Frueher startete JEDE Aktion eine neue PowerShell (Start + C#-Teil uebersetzen + Bedienungshilfen laden: 0,5-1 s).
# Jetzt laeuft EINE PowerShell weiter und nimmt die Skripte nacheinander ueber ihre Eingabe an (ein paar Millisekunden
# je Aktion). Klappt der Helfer nicht (Start, Absturz, Zeit um), geht es wie frueher mit einer einzelnen PowerShell.
_ARBEITER_SKRIPT = r"""
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$u8 = [System.Text.Encoding]::UTF8
while ($true) {
  $zeile = [Console]::In.ReadLine()
  if ($null -eq $zeile) { break }
  $ende = ''
  try {
    $auftrag = $u8.GetString([Convert]::FromBase64String($zeile)) | ConvertFrom-Json
    $env:NOVA_ARGS = $auftrag.args
    $erg = & ([scriptblock]::Create($auftrag.skript))
    $letzte = [string](@($erg | ForEach-Object { "$_" }) | Select-Object -Last 1)
    $ende = 'OK ' + [Convert]::ToBase64String($u8.GetBytes($letzte))
  } catch {
    $ende = 'ERR ' + [Convert]::ToBase64String($u8.GetBytes([string]$_.Exception.Message))
  }
  [Console]::Out.WriteLine('@@NOVA@@ ' + $ende)
  [Console]::Out.Flush()
}
"""
_ENDE_MARKE = "@@NOVA@@ "


class _HelferNichtBereit(Exception):
    """Der Helfer hat das Skript gar nicht erst angenommen (Start ging nicht, belegt) - dann darf es wie frueher in
    einer einzelnen PowerShell laufen. NICHT von SteuerFehler/RuntimeError abgeleitet: Ein echter Skriptfehler oder eine
    Zeitueberschreitung darf nie zu einem zweiten Lauf derselben Aktion fuehren (Review 16.12.2026: Klick doppelt)."""


class _Arbeiter:
    """Eine dauerhaft laufende PowerShell (nur eigener Prozess; wird beim Beenden von Nova mit geschlossen)."""

    def __init__(self):
        import queue
        import threading

        self.lock = threading.Lock()
        self.proc = None
        self.zeilen: "queue.Queue[str | None]" = queue.Queue()
        self.kaputt_bis = 0.0
        self._atexit = False

    def _starten(self) -> None:
        import atexit
        import threading

        from .geheimnisse import umgebung_ohne_geheimnisse

        kodiert = base64.b64encode(_ARBEITER_SKRIPT.encode("utf-16-le")).decode("ascii")
        self.proc = subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-STA", "-ExecutionPolicy", "Bypass",
             "-EncodedCommand", kodiert],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=umgebung_ohne_geheimnisse(),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        proc, zeilen = self.proc, self.zeilen

        def lesen():
            for roh in proc.stdout:
                zeilen.put(roh.decode("utf-8", errors="replace").rstrip("\r\n"))
            zeilen.put(None)

        threading.Thread(target=lesen, daemon=True, name="nova-ps-helfer").start()
        if not self._atexit:
            atexit.register(self.beenden)
            self._atexit = True

    def beenden(self) -> None:
        proc, self.proc = self.proc, None
        if proc is None:
            return
        if proc.poll() is None:
            try:
                proc.kill()
            except OSError:
                pass
        for rohr in (proc.stdin, proc.stdout):
            try:
                if rohr is not None:
                    rohr.close()
            except OSError:
                pass

    def ausfuehren(self, text: str, args_json: str, timeout: float) -> str:
        """Ergebnis-Zeile (JSON-Text). SteuerFehler bei Skriptfehlern, Zeitueberschreitung oder Absturz MITTEN im Lauf
        (dann nie ein zweiter Lauf - die Aktion koennte schon passiert sein); _HelferNichtBereit nur, wenn das Skript
        gar nicht angenommen wurde."""
        import queue
        import time

        if not self.lock.acquire(timeout=3):
            raise _HelferNichtBereit("Helfer belegt")
        try:
            try:
                if self.proc is None or self.proc.poll() is not None:
                    self.beenden()
                    self.zeilen = queue.Queue()
                    self._starten()
                auftrag = json.dumps({"skript": text, "args": args_json}, ensure_ascii=False)
                self.proc.stdin.write(base64.b64encode(auftrag.encode("utf-8")) + b"\n")
                self.proc.stdin.flush()
            except (OSError, ValueError) as exc:
                self.beenden()
                raise _HelferNichtBereit(f"Helfer nicht bereit ({exc})") from exc
            ende = time.monotonic() + timeout
            while True:
                rest = ende - time.monotonic()
                if rest <= 0:
                    self.beenden()
                    raise SteuerFehler(f"Windows hat nicht rechtzeitig geantwortet ({int(timeout)} s).")
                try:
                    zeile = self.zeilen.get(timeout=rest)
                except queue.Empty:
                    continue
                if zeile is None:
                    self.beenden()
                    self.kaputt_bis = time.monotonic() + 60
                    raise SteuerFehler("Der Windows-Helfer ist mitten in der Aktion abgest\u00fcrzt - pr\u00fcf kurz, "
                                       "ob sie trotzdem passiert ist, bevor du es nochmal versuchst.")
                if not zeile.startswith(_ENDE_MARKE):
                    continue   # Nebenausgaben ignorieren
                art, _, daten = zeile[len(_ENDE_MARKE):].partition(" ")
                wert = base64.b64decode(daten or "").decode("utf-8", errors="replace")
                if art == "ERR":
                    raise SteuerFehler(wert[:400] or "Das ging nicht.")
                return wert
        finally:
            self.lock.release()


_ARBEITER = _Arbeiter()


_VORWAERMEN_LOCK = None


def vorwaermen() -> bool:
    """Den dauerhaften PowerShell-Helfer schon starten (im Hintergrund), waehrend das Gehirn noch nachdenkt - der
    allererste Aufruf kostet sonst ~0,7 s (PowerShell + Bedienungshilfen laden), jeder weitere nur ~50 ms.
    Liest nichts und tut nichts am PC. True = Vorwaermen angestossen."""
    import threading

    global _VORWAERMEN_LOCK
    if not verfuegbar() or not _arbeiter_nutzen(subprocess.run):
        return False
    if _ARBEITER.proc is not None and _ARBEITER.proc.poll() is None:
        return False
    if _VORWAERMEN_LOCK is None:
        _VORWAERMEN_LOCK = threading.Lock()
    if not _VORWAERMEN_LOCK.acquire(blocking=False):
        return False

    def los():
        try:
            args = json.dumps({"eigen_pid": os.getpid(), "eigen_titel": []})
            _ARBEITER.ausfuehren(_VORSPANN + _UIA + "\nAus @{ok = $true}\n", args, 20)
        except Exception:  # noqa: BLE001 - nur Tempo, nie ein Fehler fuer den Menschen
            pass
        finally:
            _VORWAERMEN_LOCK.release()

    threading.Thread(target=los, name="nova-ps-vorwaermen", daemon=True).start()
    return True


def _arbeiter_nutzen(lauf) -> bool:
    import time

    if lauf is not subprocess.run or os.environ.get("NOVA_PS_HELFER", "1") == "0":
        return False
    if time.monotonic() < _ARBEITER.kaputt_bis:
        return False
    from .feedback import testlauf_ohne_netz

    return not testlauf_ohne_netz()


def ausfuehren(skript: str, argumente: dict, timeout: float = TIMEOUT, lauf=subprocess.run,
               ki_name: str = "Nova") -> object:
    """Fuehrt ein Steuer-Skript aus. Die Angaben gehen als JSON in NOVA_ARGS - nie in den Skripttext."""
    if not verfuegbar():
        raise SteuerFehler("Das geht nur unter Windows.")
    from .geheimnisse import umgebung_ohne_geheimnisse

    # Bildschirmaufnahme fuer die Texterkennung mit mss statt PowerShell-GDI (Defender-AMSI-Fehlalarm).
    # Klappt mss nicht, bleibt bildpfad leer und das Skript nutzt wie bisher CopyFromScreen.
    argumente = dict(argumente)
    temp_png = None
    if skript == "ocr":
        shot = _mss_screenshot_png(argumente.get("bereich"))
        if shot:
            temp_png, argumente["bereich"] = shot[0], shot[1]
            argumente["bildpfad"] = temp_png
    try:
        text = _VORSPANN + SKRIPTE[skript]
        env = umgebung_ohne_geheimnisse()
        env["NOVA_ARGS"] = json.dumps({"eigen_pid": os.getpid(), "eigen_titel": eigene_titel(ki_name), **argumente},
                                      ensure_ascii=False)
        if _arbeiter_nutzen(lauf):
            import time

            try:
                aus = _ARBEITER.ausfuehren(text, env["NOVA_ARGS"], timeout).strip()
                try:
                    return json.loads(aus.splitlines()[-1]) if aus else None
                except ValueError as exc:
                    raise SteuerFehler(f"Unerwartete Antwort von Windows: {aus[:200]}") from exc
            except _HelferNichtBereit:
                _ARBEITER.kaputt_bis = time.monotonic() + 60   # eine Minute lang wie frueher, dann neu versuchen
        env["NOVA_SKRIPT"] = text
        kodiert = base64.b64encode(_LADER.encode("utf-16-le")).decode("ascii")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            r = lauf(["powershell.exe", "-NoProfile", "-NonInteractive", "-STA", "-ExecutionPolicy", "Bypass",
                      "-EncodedCommand", kodiert], capture_output=True, timeout=timeout, env=env, creationflags=flags)
        except subprocess.TimeoutExpired as exc:
            raise SteuerFehler(f"Windows hat nicht rechtzeitig geantwortet ({int(timeout)} s).") from exc
        except OSError as exc:
            raise SteuerFehler(f"PowerShell liess sich nicht starten ({exc}).") from exc
        aus = (r.stdout or b"").decode("utf-8", errors="replace").strip()
        if r.returncode != 0 or not aus:
            fehler = (r.stderr or b"").decode("utf-8", errors="replace")
            # PowerShell schreibt Fehler als CLIXML/mehrzeilig - die eigentliche Meldung herausziehen
            import re

            meldung = re.findall(r"<S S=\"Error\">(.*?)</S>", fehler)
            text = " ".join(meldung).replace("_x000D__x000A_", " ") if meldung else fehler
            text = re.split(r"\s(?:In Zeile:|At line:|Bei Zeile:)", text)[0]   # PowerShell-Fundstelle weglassen
            text = re.sub(r"\s+", " ", text).strip()
            raise SteuerFehler(text[:400] or "Das ging nicht.")
        try:
            return json.loads(aus.splitlines()[-1])
        except ValueError as exc:
            raise SteuerFehler(f"Unerwartete Antwort von Windows: {aus[:200]}") from exc
    finally:
        if temp_png:
            try:
                os.remove(temp_png)
            except OSError:
                pass
