"""App-Symbol fuer die zweite Oberflaeche "Nova Grand".

Zurueckhaltender HUD-Stil: dunkles Navy-Glas, duenner tuerkiser Ring mit ein paar
Bogenstuecken und Markierungen, leichter Schein, in der Mitte ein Monogramm "N" aus
klaren Strichen. Alles wird mit Pillow gezeichnet (4x gross, dann LANCZOS verkleinert),
es braucht keine fertigen Bilddateien.

Bis 32 px entfallen Markierungen und Schein: dann nur Ring + kraeftiges N, damit das
Symbol auch in 16x16 (Titelleiste, Taskleiste klein) lesbar bleibt.

Dazu zwei kleine Laufzeit-Helfer:
    fenster_icon_setzen  - Symbol eines offenen Fensters setzen (WM_SETICON, nur Windows)
    desktop_verknuepfung - "Nova Grand.lnk" auf dem Desktop anlegen (WScript.Shell)

Erzeugen der Dateien in assistant/app/static/:
    py -m assistant.oberflaeche_icon
"""
from __future__ import annotations

import math
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

# --- Farben ---------------------------------------------------------------------
HINTERGRUND_OBEN = (15, 27, 43)     # #0F1B2B
HINTERGRUND_UNTEN = (10, 17, 28)    # #0A111C
TUERKIS = (62, 224, 242)            # #3EE0F2 - HUD-Linien
MONOGRAMM = (226, 248, 252)         # fast weiss, leicht kuehl

# --- Zeichnen ---------------------------------------------------------------------
_FAKTOR = 4                          # 4x zeichnen, dann verkleinern (Kantenglaettung)
_KLEIN_BIS = 32                      # bis hier: nur Ring + kraeftiges N
_FEINE_STRICHE_AB = 96               # feiner Markierungskranz erst ab dieser Groesse

STANDARD_GROESSEN = (16, 24, 32, 48, 64, 128, 256)

STATIC_ORDNER = Path(__file__).resolve().parent / "app" / "static"
ICO_DATEI = "nova-grand.ico"
PNG_DATEI = "nova-grand.png"

# --- Windows-Konstanten -------------------------------------------------------------
WM_SETICON = 0x0080
ICON_KLEIN = 0                       # ICON_SMALL: Titelleiste
ICON_GROSS = 1                       # ICON_BIG: Alt+Tab, Taskleiste
IMAGE_ICON = 1
LR_LOADFROMFILE = 0x0010
LR_DEFAULTSIZE = 0x0040
SM_CXSMICON = 49

# Umgebungsvariablen fuer das Verknuepfungs-Skript (Pfade nie in den Skripttext).
_ENV_ZIEL = "NOVA_GRAND_ZIEL"
_ENV_ICON = "NOVA_GRAND_ICON"
_ENV_ARBEIT = "NOVA_GRAND_ARBEIT"
_ENV_NAME = "NOVA_GRAND_NAME"
_ENV_ORDNER = "NOVA_GRAND_ORDNER"


def _ist_windows() -> bool:
    return sys.platform == "win32"


def _ebene(s: int, farbe=(0, 0, 0)) -> Image.Image:
    """Leere, durchsichtige Zeichenebene. Die Farbe steckt schon in den unsichtbaren
    Pixeln, damit Weichzeichnen keine dunklen Raender hineinzieht."""
    return Image.new("RGBA", (s, s), tuple(farbe) + (0,))


def _kreis(d: ImageDraw.ImageDraw, c: float, r: float, breite: float, farbe) -> None:
    """Ring mit Mittellinie auf Radius r (PIL zeichnet die Linienbreite nach innen)."""
    b = max(1, int(round(breite)))
    a = r + b / 2
    d.ellipse((c - a, c - a, c + a, c + a), outline=farbe, width=b)


def _bogen(d: ImageDraw.ImageDraw, c: float, r: float, breite: float,
           start: float, ende: float, farbe) -> None:
    b = max(1, int(round(breite)))
    a = r + b / 2
    d.arc((c - a, c - a, c + a, c + a), start, ende, fill=farbe, width=b)


def _strich(d: ImageDraw.ImageDraw, c: float, winkel: float, r_innen: float,
            r_aussen: float, breite: float, farbe) -> None:
    """Radiale Markierung; Winkel wie bei PIL: 0 = rechts, im Uhrzeigersinn."""
    w = math.radians(winkel)
    cos, sin = math.cos(w), math.sin(w)
    d.line([(c + r_innen * cos, c + r_innen * sin), (c + r_aussen * cos, c + r_aussen * sin)],
           fill=farbe, width=max(1, int(round(breite))))


def _hintergrund(s: int, klein: bool) -> tuple[Image.Image, Image.Image]:
    """Abgerundetes Quadrat mit senkrechtem Navy-Verlauf. Gibt (Flaeche, Maske) zurueck;
    die Maske wird am Ende auf das fertige Bild gelegt (saubere Ecken)."""
    verlauf = Image.linear_gradient("L").resize((s, s), Image.Resampling.BILINEAR)  # 0 oben, 255 unten
    oben = Image.new("RGBA", (s, s), HINTERGRUND_OBEN + (255,))
    unten = Image.new("RGBA", (s, s), HINTERGRUND_UNTEN + (255,))
    flaeche = Image.composite(unten, oben, verlauf)

    maske = Image.new("L", (s, s), 0)
    radius = s * (0.20 if klein else 0.22)
    ImageDraw.Draw(maske).rounded_rectangle((0, 0, s - 1, s - 1), radius=radius, fill=255)

    if not klein:
        # Glas: oben ein Hauch heller (laeuft bis zur Mitte aus) ...
        glanz = _ebene(s, (255, 255, 255))
        glanz.putalpha(verlauf.point(lambda v: max(0, 16 - (v * 16) // 128)))
        flaeche.alpha_composite(glanz)
        # ... und ein sehr leiser tuerkiser Innenrand.
        rand = _ebene(s, TUERKIS)
        einzug = s * 0.012
        ImageDraw.Draw(rand).rounded_rectangle(
            (einzug, einzug, s - 1 - einzug, s - 1 - einzug), radius=radius - einzug,
            outline=TUERKIS + (46,), width=max(1, int(round(s * 0.006))))
        flaeche.alpha_composite(rand)
    return flaeche, maske


def _n_zeichnen(d: ImageDraw.ImageDraw, x0: float, y0: float, x1: float, y1: float,
                strich: float, farbe) -> None:
    """Monogramm N aus drei Strichen: zwei Senkrechte und die Diagonale
    von oben links nach unten rechts (gleich dick wie die Senkrechten)."""
    rechts, unten = x1 - 1, y1 - 1                       # PIL fuellt inklusive Endpunkt
    d.rectangle((x0, y0, x0 + strich - 1, unten), fill=farbe)
    d.rectangle((x1 - strich, y0, rechts, unten), fill=farbe)
    dx, dy = (x1 - x0) - strich, (y1 - y0)
    waagrecht = strich * math.hypot(dx, dy) / dy         # waagrechte Breite der Schraege
    d.polygon([(x0, y0), (x0 + waagrecht, y0), (rechts, unten), (rechts - waagrecht, unten)],
              fill=farbe)


def _klein_zeichnen(bild: Image.Image, g: int, f: int) -> None:
    """16-32 px: nur Ring + kraeftiges, am Pixelraster ausgerichtetes N."""
    s = g * f
    c = s / 2
    ring = _ebene(s, TUERKIS)
    ring_breite = max(1.15, 0.05 * g) * f
    ring_r = 0.44 if g <= 16 else 0.42                   # 16 px: Ring etwas weiter, mehr Luft ums N
    _kreis(ImageDraw.Draw(ring), c, ring_r * s, ring_breite, TUERKIS + (255,))
    bild.alpha_composite(ring)

    # N in ganzen Zielpixeln planen, dann hochrechnen -> scharfe Senkrechte bei 16 px.
    n_hoehe = round(g * 0.50)
    n_breite = round(g * (0.50 if g <= 16 else 0.40))    # 16 px: breiter, sonst laeuft die Schraege zu
    if (g - n_breite) % 2:
        n_breite += 1                                    # genau mittig auf ganzen Pixeln
    strich = max(2, round(g * 0.13))
    x0 = (g - n_breite) // 2
    y0 = (g - n_hoehe) // 2
    n = _ebene(s, MONOGRAMM)
    _n_zeichnen(ImageDraw.Draw(n), x0 * f, y0 * f, (x0 + n_breite) * f, (y0 + n_hoehe) * f,
                strich * f, MONOGRAMM + (255,))
    bild.alpha_composite(n)


def _gross_zeichnen(bild: Image.Image, g: int, f: int) -> None:
    """Ab 33 px: Ring, Bogenstuecke, Markierungen, leichter Schein, schlankeres N."""
    s = g * f
    c = s / 2

    def breite(anteil: float, minimum_px: float) -> float:
        # Linienbreite in Zielpixeln (mit Untergrenze), umgerechnet auf die 4x-Flaeche
        return max(anteil * g, minimum_px) * f

    # Ganz leiser Kern-Schein hinter dem Monogramm.
    kern = _ebene(s, TUERKIS)
    a = 0.26 * s
    ImageDraw.Draw(kern).ellipse((c - a, c - a, c + a, c + a), fill=TUERKIS + (34,))
    bild.alpha_composite(kern.filter(ImageFilter.GaussianBlur(0.07 * s)))

    # HUD-Linien
    linien = _ebene(s, TUERKIS)
    d = ImageDraw.Draw(linien)
    _kreis(d, c, 0.34 * s, breite(0.016, 1.0), TUERKIS + (255,))
    for start, ende in ((20, 70), (110, 160), (200, 250), (290, 340)):
        _bogen(d, c, 0.415 * s, breite(0.009, 0.7), start, ende, TUERKIS + (165,))
    for winkel in (0, 90, 180, 270):                     # Markierungen in den Bogenluecken
        _strich(d, c, winkel, 0.385 * s, 0.445 * s, breite(0.011, 0.8), TUERKIS + (220,))
    if g >= _FEINE_STRICHE_AB:
        for winkel in range(0, 360, 15):                 # feiner Kranz innen am Ring
            _strich(d, c, winkel, 0.293 * s, 0.308 * s, breite(0.005, 0.5), TUERKIS + (90,))

    # Schein: Alpha der Linien weichzeichnen und etwas verstaerken.
    schein = _ebene(s, TUERKIS)
    schein.putalpha(linien.getchannel("A").filter(ImageFilter.GaussianBlur(0.018 * s))
                    .point(lambda v: min(255, int(v * 1.3))))
    bild.alpha_composite(schein)
    bild.alpha_composite(linien)

    # Monogramm mit zartem tuerkisem Schimmer
    n = _ebene(s, MONOGRAMM)
    n_hoehe, n_breite = 0.36 * s, 0.29 * s
    x0, y0 = c - n_breite / 2, c - n_hoehe / 2
    _n_zeichnen(ImageDraw.Draw(n), x0, y0, x0 + n_breite, y0 + n_hoehe, 0.06 * s,
                MONOGRAMM + (255,))
    n_schein = _ebene(s, TUERKIS)
    n_schein.putalpha(n.getchannel("A").filter(ImageFilter.GaussianBlur(0.02 * s))
                      .point(lambda v: int(v * 0.45)))
    bild.alpha_composite(n_schein)
    bild.alpha_composite(n)


def zeichnen(groesse: int) -> Image.Image:
    """Zeichnet das Nova-Grand-Symbol in groesse x groesse Pixeln (RGBA)."""
    g = int(groesse)
    if g < 8 or g > 1024:
        raise ValueError(f"Symbolgr\u00f6\u00dfe {g} au\u00dferhalb von 8..1024")
    f = _FAKTOR
    s = g * f
    klein = g <= _KLEIN_BIS
    bild, maske = _hintergrund(s, klein)
    if klein:
        _klein_zeichnen(bild, g, f)
    else:
        _gross_zeichnen(bild, g, f)
    # Abgerundete Ecken zum Schluss: nichts (auch kein Schein) ragt hinaus.
    bild.putalpha(ImageChops.multiply(bild.getchannel("A"), maske))
    return bild.resize((g, g), Image.Resampling.LANCZOS)


def ico_speichern(pfad, groessen=STANDARD_GROESSEN) -> Path:
    """Schreibt eine .ico mit allen Groessen; jede Groesse ist eigens gezeichnet
    (die kleinen also in der vereinfachten, lesbaren Fassung)."""
    pfad = Path(pfad)
    liste = sorted({int(x) for x in groessen if 8 <= int(x) <= 256})
    if not liste:
        raise ValueError("keine g\u00fcltigen Symbolgr\u00f6\u00dfen (8..256)")
    bilder = [zeichnen(x) for x in liste]
    pfad.parent.mkdir(parents=True, exist_ok=True)
    bilder[-1].save(pfad, format="ICO", sizes=[(x, x) for x in liste], append_images=bilder[:-1])
    return pfad


def png_speichern(pfad, groesse: int = 256) -> Path:
    pfad = Path(pfad)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    zeichnen(groesse).save(pfad, format="PNG", optimize=True)
    return pfad


def assets_erzeugen(ordner=None) -> dict:
    """Schreibt nova-grand.ico und nova-grand.png (256 px), standardmaessig nach
    assistant/app/static/."""
    ordner = Path(ordner) if ordner is not None else STATIC_ORDNER
    return {"ico": ico_speichern(ordner / ICO_DATEI), "png": png_speichern(ordner / PNG_DATEI, 256)}


# --- Laufzeit: Fenster-Symbol -----------------------------------------------------------

def _user32_laden():
    """Eigene user32-Instanz mit sauberen 64-Bit-Typen (beruehrt ctypes.windll nicht)."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.WinDLL("user32", use_last_error=True)
    u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    u.FindWindowW.restype = wintypes.HWND
    u.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                             ctypes.c_int, ctypes.c_int, wintypes.UINT]
    u.LoadImageW.restype = wintypes.HANDLE
    u.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    u.SendMessageW.restype = wintypes.LPARAM
    u.GetSystemMetrics.argtypes = [ctypes.c_int]
    u.GetSystemMetrics.restype = ctypes.c_int
    u.DestroyIcon.argtypes = [wintypes.HICON]
    u.DestroyIcon.restype = wintypes.BOOL
    return u


def _shell32_laden():
    """Eigene shell32-Instanz: ExtractIconW liefert ein HICON (64 Bit) - ctypes.windll bliebe unberuehrt."""
    import ctypes
    from ctypes import wintypes
    s = ctypes.WinDLL("shell32", use_last_error=True)
    s.ExtractIconW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT]
    s.ExtractIconW.restype = wintypes.HICON
    return s


# Symbole, die WIR geladen und einem Fenster gesetzt haben (hwnd -> Handles). WM_SETICON uebernimmt sie nicht:
# Sie muessen leben, solange sie gesetzt sind, und danach freigegeben werden - sonst bleibt bei jedem Wechsel der
# Oberflaeche ein Satz Symbole liegen. Fremde Symbole (z.B. das, mit dem das Fenster entstand) gehoeren uns nicht.
_eigene_icons: dict[int, set[int]] = {}
_icons_sperre = threading.Lock()


def _freigeben(user32, handles) -> None:
    """DestroyIcon fuer jedes Handle. Wirft nie (Attrappe ohne DestroyIcon: nichts zu tun)."""
    zerstoeren = getattr(user32, "DestroyIcon", None)
    if zerstoeren is None:
        return
    for h in handles:
        try:
            zerstoeren(h)
        except Exception:
            pass


def _gesetzt_merken(user32, hwnd, neue, ersetzt: bool = True) -> None:
    """Nach dem Setzen: die neuen Symbole merken und die vorher von uns gesetzten freigeben - nie eines, das
    gerade (wieder) gesetzt ist. ersetzt=False (Setzen ging nur halb): nur dazumerken, nichts freigeben - die
    alten koennten noch gesetzt sein; der naechste vollstaendige Wechsel gibt dann alle frei. Wirft nie."""
    try:
        schluessel = int(hwnd)
        neu = {int(h) for h in neue if h}
        with _icons_sperre:
            alt = _eigene_icons.get(schluessel, set())
            _eigene_icons[schluessel] = neu if ersetzt else (alt | neu)
        if ersetzt:
            _freigeben(user32, sorted(alt - neu))
    except Exception:
        pass


def _klein_px(user32) -> int:
    """Groesse des kleinen Symbols (16 bei 100 %, mehr bei DPI-bewusster Skalierung)."""
    try:
        wert = int(user32.GetSystemMetrics(SM_CXSMICON))
    except Exception:   # Attrappe ohne GetSystemMetrics o.ae.
        return 16
    return wert if 16 <= wert <= 256 else 16


def fenster_icon_setzen(titel: str, ico_pfad, user32=None) -> bool:
    """Setzt das Symbol (gross + klein) des Fensters mit genau diesem Titel.

    False, wenn nicht Windows, die .ico fehlt, das Fenster nicht gefunden wird oder das
    Laden scheitert. Rein kosmetisch - wirft nie. Die geladenen Symbole bleiben bestehen, solange
    sie gesetzt sind (WM_SETICON kopiert sie nicht); beim naechsten Wechsel werden die vorher von
    uns gesetzten freigegeben (DestroyIcon).
    """
    if not titel:
        return False
    pfad = Path(ico_pfad)
    if not pfad.is_file():
        return False
    if user32 is None:
        if not _ist_windows():
            return False
        try:
            user32 = _user32_laden()
        except Exception:
            return False
    hwnd, neue, gesendet = None, [], False
    try:
        hwnd = user32.FindWindowW(None, str(titel))
        if not hwnd:
            return False
        gross = user32.LoadImageW(None, str(pfad), IMAGE_ICON, 0, 0,
                                  LR_LOADFROMFILE | LR_DEFAULTSIZE)
        if not gross:
            return False
        neue.append(gross)
        px = _klein_px(user32)
        klein = user32.LoadImageW(None, str(pfad), IMAGE_ICON, px, px, LR_LOADFROMFILE) or gross
        neue.append(klein)
        gesendet = True
        user32.SendMessageW(hwnd, WM_SETICON, ICON_GROSS, gross)
        user32.SendMessageW(hwnd, WM_SETICON, ICON_KLEIN, klein)
        _gesetzt_merken(user32, hwnd, neue)
        return True
    except Exception:
        if gesendet:
            _gesetzt_merken(user32, hwnd, neue, ersetzt=False)   # evtl. schon gesetzt: nur merken
        else:
            _freigeben(user32, sorted({int(h) for h in neue if h}))   # nie gesetzt: gleich wieder freigeben
        return False


def fenster_icon_zuruecksetzen(titel: str, exe_pfad, user32=None, shell32=None) -> bool:
    """Zurueck zum normalen Symbol (Oberflaeche "Version 1"): das erste Symbol aus der laufenden .exe holen
    (ExtractIconW) und wieder als grosses und kleines Fenster-Symbol setzen. Wirft nie.
    Die vorher von uns gesetzten Symbole (z.B. Nova Grand) werden danach freigegeben; das Symbol aus der .exe
    erst, wenn es selbst wieder ersetzt ist."""
    if not titel or not exe_pfad:
        return False
    if user32 is None or shell32 is None:
        if not _ist_windows():
            return False
        try:
            user32 = user32 or _user32_laden()
            shell32 = shell32 or _shell32_laden()
        except Exception:
            return False
    hwnd, hicon, gesendet = None, None, False
    try:
        hwnd = user32.FindWindowW(None, str(titel))
        if not hwnd:
            return False
        hicon = shell32.ExtractIconW(None, str(exe_pfad), 0)
        if not hicon or hicon == 1:          # 1 = Datei ist kein Programm mit Symbol
            return False
        gesendet = True
        user32.SendMessageW(hwnd, WM_SETICON, ICON_GROSS, hicon)
        user32.SendMessageW(hwnd, WM_SETICON, ICON_KLEIN, hicon)
        _gesetzt_merken(user32, hwnd, [hicon])
        return True
    except Exception:
        if gesendet:
            _gesetzt_merken(user32, hwnd, [hicon], ersetzt=False)
        return False


# --- Laufzeit: Desktop-Verknuepfung -----------------------------------------------------

# Das Skript enthaelt keine Pfade: alles kommt aus Umgebungsvariablen
# (Apostrophe, $(...), Leerzeichen im Pfad koennen so nichts anrichten).
_LNK_SKRIPT = (
    "$ErrorActionPreference = 'Stop'; "
    f"$ordner = $env:{_ENV_ORDNER}; "
    "if (-not $ordner) { $ordner = [Environment]::GetFolderPath('Desktop') }; "
    f"$lnk = Join-Path $ordner ($env:{_ENV_NAME} + '.lnk'); "
    "$s = New-Object -ComObject WScript.Shell; "
    "$l = $s.CreateShortcut($lnk); "
    f"$l.TargetPath = $env:{_ENV_ZIEL}; "
    f"$l.WorkingDirectory = $env:{_ENV_ARBEIT}; "
    f"$l.IconLocation = $env:{_ENV_ICON} + ',0'; "
    f"$l.Description = $env:{_ENV_NAME}; "
    "$l.Save(); "
    "Write-Output $lnk"
)


def _sicherer_name(name: str) -> str:
    """Dateiname ohne Pfadtrenner/verbotene Zeichen (kein ..\\ aus dem Desktop heraus)."""
    sauber = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(name or "")).strip().rstrip(". ")
    return sauber or "Nova Grand"


def desktop_verknuepfung(ziel_exe, ico_pfad, name: str = "Nova Grand", desktop=None,
                         lauf=None) -> dict:
    """Legt <name>.lnk auf dem Desktop an (Ziel = ziel_exe, Symbol = ico_pfad,
    Arbeitsordner = Ordner der exe). desktop ueberschreibt den Desktop-Ordner,
    lauf ersetzt subprocess.run (Tests).

    Rueckgabe: {"ok": True, "pfad": ...} oder {"ok": False, "error": ...}.
    """
    if lauf is None:
        if not _ist_windows():
            return {"ok": False, "error": "Verkn\u00fcpfungen gibt es nur unter Windows."}
        lauf = subprocess.run
    ziel = Path(ziel_exe)
    ico = Path(ico_pfad)
    if not ziel.is_file():
        return {"ok": False, "error": f"Programm nicht gefunden: {ziel}"}
    if not ico.is_file():
        return {"ok": False, "error": f"Symbol nicht gefunden: {ico}"}
    if desktop is not None and not Path(desktop).is_dir():
        return {"ok": False, "error": f"Desktop-Ordner nicht gefunden: {desktop}"}
    name = _sicherer_name(name)

    env = dict(os.environ)
    env[_ENV_ZIEL] = str(ziel)
    env[_ENV_ICON] = str(ico)
    env[_ENV_ARBEIT] = str(ziel.parent)
    env[_ENV_NAME] = name
    if desktop is not None:
        env[_ENV_ORDNER] = str(Path(desktop))
    else:
        env.pop(_ENV_ORDNER, None)

    befehl = ["powershell", "-NoProfile", "-NonInteractive", "-Command", _LNK_SKRIPT]
    try:
        proc = lauf(befehl, capture_output=True, text=True, errors="replace", timeout=30,
                    stdin=subprocess.DEVNULL, env=env,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "Zeit\u00fcberschreitung beim Anlegen der Verkn\u00fcpfung."}
    except OSError as e:
        return {"ok": False, "error": f"PowerShell nicht startbar: {e}"}

    if getattr(proc, "returncode", 1) != 0:
        fehler = (getattr(proc, "stderr", "") or "").strip()
        zeile = fehler.splitlines()[-1] if fehler else "unbekannter Fehler"
        return {"ok": False, "error": f"Verkn\u00fcpfung fehlgeschlagen: {zeile[:300]}"}

    ausgabe = [z.strip() for z in (getattr(proc, "stdout", "") or "").splitlines() if z.strip()]
    if ausgabe and ausgabe[-1].lower().endswith(".lnk"):
        pfad = ausgabe[-1]
    else:
        ordner = Path(desktop) if desktop is not None else Path.home() / "Desktop"
        pfad = str(ordner / f"{name}.lnk")
    return {"ok": True, "pfad": pfad}


if __name__ == "__main__":
    for art, datei in assets_erzeugen().items():
        print(f"{art}: {datei}")


# --- Laufzeit: Fensterleiste passend zur App (Owner-Wunsch 16.12.2026: "die weisse Leiste stoert") ----------------
# Statt der weissen Windows-Titelleiste: Leiste in der Hintergrundfarbe der App, dunkle Knoepfe bei dunklem Design,
# ohne Titeltext und Fenstersymbol (Nova steht ja schon oben in der App). Minimieren/Maximieren/Schliessen bleiben
# die echten Windows-Knoepfe - Andocken (Win+Pfeil), Groesse ziehen und Doppelklick funktionieren wie gewohnt.
DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36
_WTA_NONCLIENT = 1
_WTNCA_NODRAWCAPTION = 0x1
_WTNCA_NODRAWICON = 0x2


def _farbref(hexwert: str) -> int | None:
    m = re.fullmatch(r"#?([0-9a-fA-F]{2})([0-9a-fA-F]{2})([0-9a-fA-F]{2})", str(hexwert or "").strip())
    if not m:
        return None
    r, g, b = (int(x, 16) for x in m.groups())
    return r | (g << 8) | (b << 16)          # COLORREF = 0x00BBGGRR


def fensterleiste_faerben(titel: str, hintergrund: str, text: str | None = None, dunkel: bool = True,
                          ohne_titel: bool = True, user32=None, dwm=None, uxtheme=None) -> bool:
    """Faerbt die Titelleiste des Fensters mit genau diesem Titel. Windows 11 kann Farben; Windows 10 nur dunkel.
    Wirft nie; False, wenn nichts ging."""
    if not titel:
        return False
    if user32 is None or dwm is None or uxtheme is None:
        if not _ist_windows():
            return False
        try:
            import ctypes

            user32 = user32 or _user32_laden()
            dwm = dwm or ctypes.windll.dwmapi
            uxtheme = uxtheme or ctypes.windll.uxtheme
        except Exception:
            return False
    try:
        import ctypes

        hwnd = user32.FindWindowW(None, str(titel))
        if not hwnd:
            return False
        ok = False
        wert = ctypes.c_int(1 if dunkel else 0)
        ok |= dwm.DwmSetWindowAttribute(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.byref(wert), 4) == 0
        farbe = _farbref(hintergrund)
        if farbe is not None:
            f = ctypes.c_uint(farbe)
            ok |= dwm.DwmSetWindowAttribute(hwnd, DWMWA_CAPTION_COLOR, ctypes.byref(f), 4) == 0
        tf = _farbref(text or "")
        if tf is not None:
            t = ctypes.c_uint(tf)
            dwm.DwmSetWindowAttribute(hwnd, DWMWA_TEXT_COLOR, ctypes.byref(t), 4)
        if ohne_titel:
            class _Opt(ctypes.Structure):
                _fields_ = [("flags", ctypes.c_uint), ("maske", ctypes.c_uint)]

            o = _Opt(_WTNCA_NODRAWCAPTION | _WTNCA_NODRAWICON, _WTNCA_NODRAWCAPTION | _WTNCA_NODRAWICON)
            uxtheme.SetWindowThemeAttribute(hwnd, _WTA_NONCLIENT, ctypes.byref(o), ctypes.sizeof(o))
        return bool(ok)
    except Exception:
        return False
