"""Bildschirmfotos zum Verschicken (z.B. per Telegram ans Handy): ganzer Bildschirm, ein Monitor, ein Fenster,
ein Ausschnitt oder der Bereich rund um einen Punkt - als PNG-Bytes.

Aufgenommen wird mit mss (schnell, alle Monitore), sonst mit Pillow. Ein Fenster holt Nova mit PrintWindow direkt
aus dem Fenster - das klappt auch, wenn gerade ein anderes Fenster darueber liegt (z.B. waehrend du spielst), und
ohne das Fenster nach vorne zu holen. Liefert das nur Schwarz (manche Spiele/Videos), nimmt Nova stattdessen den
sichtbaren Bildschirmbereich des Fensters.

Koordinaten sind immer echte Bildschirm-Pixel (wie bei maus_klick); mehrere Monitore bilden zusammen einen grossen
"virtuellen" Bildschirm (links/oben koennen auch negative Werte haben).
"""
from __future__ import annotations

import io
import sys
from dataclasses import dataclass
from typing import Callable

PUNKT_GROESSE = 700      # Kantenlaenge (Pixel) des Ausschnitts rund um einen Punkt
MIN_KANTE = 16           # kleinere Ausschnitte sind fast sicher ein Rechenfehler
MAX_KANTE = 20_000       # Schutz gegen Unsinn (Speicher)
_VORNE = {"", "vorne", "aktiv", "aktuell", "aktives fenster", "vordergrund", "dieses", "das hier"}
# Kein "Fenster" im Sinne des Menschen: Desktop-Hintergrund und Taskleiste (sonst waere "explorer" der ganze Desktop).
_KEINE_FENSTER = {"progman", "workerw", "shell_traywnd", "shell_secondarytraywnd"}


class FotoFehler(RuntimeError):
    """Kein Foto moeglich (Text fuer den Menschen)."""


@dataclass
class Foto:
    png: bytes
    breite: int
    hoehe: int
    was: str              # fuer den Menschen: "ganzer Bildschirm", "Monitor 2", "Fenster ..." usw.


# -- Aufnahme-Wege (unter Windows echt, in Tests austauschbar) -------------------------------------------------------
def _mss():  # pragma: no cover - echter Bildschirm
    import mss

    klasse = getattr(mss, "MSS", None) or mss.mss
    return klasse()


def _monitore() -> list[dict]:  # pragma: no cover - echter Bildschirm
    """[0] = alle Monitore zusammen, [1..] = je ein Monitor: {"left", "top", "width", "height"}."""
    try:
        with _mss() as sct:
            return [{k: int(m[k]) for k in ("left", "top", "width", "height")} for m in sct.monitors]
    except ImportError:
        pass
    if sys.platform == "win32":
        import ctypes

        u = ctypes.windll.user32
        gesamt = {"left": u.GetSystemMetrics(76), "top": u.GetSystemMetrics(77),
                  "width": u.GetSystemMetrics(78), "height": u.GetSystemMetrics(79)}
        return [gesamt, dict(gesamt)]
    from PIL import ImageGrab

    breite, hoehe = ImageGrab.grab().size
    gesamt = {"left": 0, "top": 0, "width": breite, "height": hoehe}
    return [gesamt, dict(gesamt)]


def _grab(left: int, top: int, breite: int, hoehe: int) -> bytes:  # pragma: no cover - echter Bildschirm
    """PNG des Bereichs in Bildschirm-Pixeln."""
    try:
        import mss.tools

        with _mss() as sct:
            shot = sct.grab({"left": left, "top": top, "width": breite, "height": hoehe})
            return mss.tools.to_png(shot.rgb, shot.size)
    except ImportError:
        pass
    from PIL import ImageGrab

    bild = ImageGrab.grab(bbox=(left, top, left + breite, top + hoehe), all_screens=True)
    puffer = io.BytesIO()
    bild.save(puffer, "PNG")
    return puffer.getvalue()


def _fenster_liste() -> list[dict]:  # pragma: no cover - nur unter Windows
    """Sichtbare Fenster mit Titel: {"hwnd", "titel", "exe", "minimiert", "vorne", "rechteck"}."""
    if sys.platform != "win32":
        return []
    import ctypes
    from ctypes import wintypes as w

    from .sehen import windows as SW

    u = SW._user32()
    u.IsIconic.argtypes = [w.HWND]
    try:
        dwm = ctypes.WinDLL("dwmapi")
    except OSError:
        dwm = None
    vorne = u.GetForegroundWindow()
    vorne = int(vorne) if vorne else 0
    liste: list[dict] = []
    PROC = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)

    def sammeln(hwnd, _lparam):
        try:
            if not hwnd or not u.IsWindowVisible(hwnd) or u.GetWindowTextLengthW(hwnd) <= 0:
                return True
            if dwm is not None:   # unsichtbar "versteckte" Fenster (z.B. App-Huellen) auslassen
                versteckt = w.DWORD(0)
                if dwm.DwmGetWindowAttribute(w.HWND(hwnd), 14, ctypes.byref(versteckt), 4) == 0 and versteckt.value:
                    return True
            info = SW.fenster_info(hwnd, u)
            if info and info.get("titel") and str(info.get("klasse", "")).lower() not in _KEINE_FENSTER:
                info["minimiert"] = bool(u.IsIconic(hwnd))
                info["vorne"] = int(hwnd) == vorne
                liste.append(info)
        except Exception:  # noqa: BLE001 - ein seltsames Fenster darf die Suche nie abbrechen
            pass
        return True

    u.EnumWindows(PROC(sammeln), 0)
    return liste


def _fenster_foto(info: dict) -> bytes | None:  # pragma: no cover - nur unter Windows
    """PNG direkt aus dem Fenster (PrintWindow) - None, wenn es nicht geht oder nur Schwarz liefert."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes as w

    u = ctypes.WinDLL("user32", use_last_error=True)
    g = ctypes.WinDLL("gdi32")
    hwnd = w.HWND(int(info["hwnd"]))
    alt_kontext = None
    try:   # in echten Pixeln rechnen (sonst passt das Rechteck bei 125/150 % Skalierung nicht)
        u.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        u.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        alt_kontext = u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:  # noqa: BLE001 - aelteres Windows
        pass
    hdc = mem = bmp = alt_obj = None
    try:
        u.GetWindowRect.argtypes = [w.HWND, ctypes.POINTER(w.RECT)]
        aussen = w.RECT()
        if not u.GetWindowRect(hwnd, ctypes.byref(aussen)):
            return None
        bw, bh = aussen.right - aussen.left, aussen.bottom - aussen.top
        if bw < MIN_KANTE or bh < MIN_KANTE or bw > MAX_KANTE or bh > MAX_KANTE:
            return None
        rahmen = w.RECT()
        try:   # sichtbarer Rahmen ohne den unsichtbaren Schatten-Rand (DWMWA_EXTENDED_FRAME_BOUNDS)
            ok = ctypes.WinDLL("dwmapi").DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rahmen),
                                                                 ctypes.sizeof(rahmen)) == 0
        except Exception:  # noqa: BLE001
            ok = False
        if not ok:
            rahmen = aussen
        u.GetWindowDC.argtypes = [w.HWND]
        u.GetWindowDC.restype = w.HDC
        u.ReleaseDC.argtypes = [w.HWND, w.HDC]
        u.PrintWindow.argtypes = [w.HWND, w.HDC, w.UINT]
        g.CreateCompatibleDC.argtypes = [w.HDC]
        g.CreateCompatibleDC.restype = w.HDC
        g.CreateCompatibleBitmap.argtypes = [w.HDC, ctypes.c_int, ctypes.c_int]
        g.CreateCompatibleBitmap.restype = w.HBITMAP
        g.SelectObject.argtypes = [w.HDC, w.HGDIOBJ]
        g.SelectObject.restype = w.HGDIOBJ
        g.GetDIBits.argtypes = [w.HDC, w.HBITMAP, w.UINT, w.UINT, ctypes.c_void_p, ctypes.c_void_p, w.UINT]
        g.DeleteObject.argtypes = [w.HGDIOBJ]
        g.DeleteDC.argtypes = [w.HDC]
        hdc = u.GetWindowDC(hwnd)
        if not hdc:
            return None
        mem = g.CreateCompatibleDC(hdc)
        bmp = g.CreateCompatibleBitmap(hdc, bw, bh)
        if not mem or not bmp:
            return None
        alt_obj = g.SelectObject(mem, bmp)
        if not u.PrintWindow(hwnd, mem, 2):          # PW_RENDERFULLCONTENT: auch Browser/moderne Apps
            return None

        class _Kopf(ctypes.Structure):
            _fields_ = [("biSize", w.DWORD), ("biWidth", w.LONG), ("biHeight", w.LONG), ("biPlanes", w.WORD),
                        ("biBitCount", w.WORD), ("biCompression", w.DWORD), ("biSizeImage", w.DWORD),
                        ("biXPelsPerMeter", w.LONG), ("biYPelsPerMeter", w.LONG), ("biClrUsed", w.DWORD),
                        ("biClrImportant", w.DWORD)]

        kopf = _Kopf()
        kopf.biSize = ctypes.sizeof(_Kopf)
        kopf.biWidth, kopf.biHeight = bw, -bh       # negativ = Zeilen von oben nach unten
        kopf.biPlanes, kopf.biBitCount, kopf.biCompression = 1, 32, 0
        puffer = ctypes.create_string_buffer(bw * bh * 4)
        if g.GetDIBits(mem, bmp, 0, bh, puffer, ctypes.byref(kopf), 0) != bh:
            return None
        from PIL import Image

        bild = Image.frombuffer("RGB", (bw, bh), puffer.raw, "raw", "BGRX", 0, 1)
        links = max(0, rahmen.left - aussen.left)
        oben = max(0, rahmen.top - aussen.top)
        rechts = min(bw, rahmen.right - aussen.left)
        unten = min(bh, rahmen.bottom - aussen.top)
        if rechts - links >= MIN_KANTE and unten - oben >= MIN_KANTE:
            bild = bild.crop((links, oben, rechts, unten))
        if all(hoch <= 8 for _tief, hoch in bild.getextrema()):
            return None                              # nur Schwarz: das Fenster gibt sein Bild so nicht heraus
        ausgabe = io.BytesIO()
        bild.save(ausgabe, "PNG")
        return ausgabe.getvalue()
    except Exception:  # noqa: BLE001 - dann eben der sichtbare Bildschirmbereich
        return None
    finally:
        try:
            if alt_obj is not None and mem:
                g.SelectObject(mem, alt_obj)
            if bmp:
                g.DeleteObject(bmp)
            if mem:
                g.DeleteDC(mem)
            if hdc:
                u.ReleaseDC(hwnd, hdc)
        except Exception:  # noqa: BLE001
            pass
        if alt_kontext:
            try:
                u.SetThreadDpiAwarenessContext(ctypes.c_void_p(alt_kontext))
            except Exception:  # noqa: BLE001
                pass


def _png_groesse(png: bytes) -> tuple[int, int]:
    """Breite/Hoehe aus dem PNG-Kopf (ohne Pillow)."""
    if len(png) >= 24 and png[:8] == b"\x89PNG\r\n\x1a\n":
        return int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")
    return 0, 0


# -- Auswahl und Zuschnitt (reine Logik, getestet) -------------------------------------------------------------------
def zuschneiden(x: int, y: int, breite: int, hoehe: int, gesamt: dict) -> tuple[int, int, int, int]:
    """Bereich auf den (virtuellen) Bildschirm begrenzen. Wirft FotoFehler, wenn nichts davon sichtbar ist."""
    links, oben = int(gesamt["left"]), int(gesamt["top"])
    rechts, unten = links + int(gesamt["width"]), oben + int(gesamt["height"])
    x0, y0 = max(int(x), links), max(int(y), oben)
    x1, y1 = min(int(x) + int(breite), rechts), min(int(y) + int(hoehe), unten)
    if x1 - x0 < MIN_KANTE or y1 - y0 < MIN_KANTE:
        raise FotoFehler(f"Der Bereich ({x}, {y}, {breite}x{hoehe}) liegt (fast) ganz ausserhalb des Bildschirms "
                         f"({links}, {oben} bis {rechts}, {unten}). Koordinaten sind echte Bildschirm-Pixel - "
                         "notfalls erst ein bildschirmfoto machen und umrechnen.")
    return x0, y0, x1 - x0, y1 - y0


def um_punkt(x: int, y: int, groesse: int, gesamt: dict) -> tuple[int, int, int, int]:
    """Quadrat rund um einen Punkt - am Rand verschoben statt abgeschnitten, damit es moeglichst gross bleibt."""
    groesse = max(MIN_KANTE * 4, min(int(groesse or PUNKT_GROESSE), MAX_KANTE))
    links, oben = int(gesamt["left"]), int(gesamt["top"])
    breite, hoehe = min(groesse, int(gesamt["width"])), min(groesse, int(gesamt["height"]))
    x0 = min(max(int(x) - breite // 2, links), links + int(gesamt["width"]) - breite)
    y0 = min(max(int(y) - hoehe // 2, oben), oben + int(gesamt["height"]) - hoehe)
    if not (links <= int(x) < links + int(gesamt["width"]) and oben <= int(y) < oben + int(gesamt["height"])):
        raise FotoFehler(f"Der Punkt ({x}, {y}) liegt ausserhalb des Bildschirms.")
    return x0, y0, breite, hoehe


def fenster_waehlen(liste: list[dict], titel: str) -> dict | None:
    """Das gemeinte Fenster: leer/"vorne" = das vordere; sonst genauer Titel, dann Teil des Titels, dann der
    Programmname (z.B. "discord" -> Discord.exe). Bei mehreren: nicht minimiert, vorne, dann das groesste."""
    t = " ".join(str(titel or "").casefold().split())
    if t in _VORNE:
        return next((f for f in liste if f.get("vorne")), None)
    exakt = [f for f in liste if " ".join(str(f.get("titel", "")).casefold().split()) == t]
    teil = [f for f in liste if t in str(f.get("titel", "")).casefold()]
    programm = [f for f in liste if t in str(f.get("exe", "")).casefold().removesuffix(".exe")]
    kandidaten = exakt or teil or programm
    if not kandidaten:
        return None

    def flaeche(f: dict) -> int:
        r = f.get("rechteck") or (0, 0, 0, 0)
        return int(r[2]) * int(r[3])

    return sorted(kandidaten, key=lambda f: (bool(f.get("minimiert")), not f.get("vorne"), -flaeche(f)))[0]


def _kurz(text: str, n: int = 60) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[: n - 1] + "\u2026"


class Aufnahme:
    """Bildschirmfotos machen. Alle Wege zum echten Bildschirm sind austauschbar (Tests laufen ohne Bildschirm)."""

    def __init__(self, monitore: Callable[[], list[dict]] | None = None,
                 grab: Callable[[int, int, int, int], bytes] | None = None,
                 fenster_liste: Callable[[], list[dict]] | None = None,
                 fenster_foto: Callable[[dict], bytes | None] | None = None):
        self._monitore = monitore or _monitore
        self._grab = grab or _grab
        self._fenster_liste = fenster_liste or _fenster_liste
        self._fenster_foto = fenster_foto or _fenster_foto

    def _alle(self) -> list[dict]:
        try:
            monitore = self._monitore()
        except Exception as exc:  # noqa: BLE001
            raise FotoFehler(f"Ich komme gerade nicht an den Bildschirm ({type(exc).__name__}). Ist er gesperrt?") \
                from exc
        if not monitore:
            raise FotoFehler("Ich finde keinen Bildschirm.")
        return monitore

    def _foto(self, x: int, y: int, b: int, h: int, was: str) -> Foto:
        try:
            png = self._grab(int(x), int(y), int(b), int(h))
        except Exception as exc:  # noqa: BLE001
            raise FotoFehler(f"Das Bildschirmfoto ging nicht ({type(exc).__name__}). Ist der Bildschirm gesperrt?") \
                from exc
        breite, hoehe = _png_groesse(png)
        return Foto(png, breite or int(b), hoehe or int(h), was)

    def bildschirm(self, monitor: int = 0) -> Foto:
        """monitor 0 = alle Monitore zusammen, 1.. = nur dieser Monitor."""
        monitore = self._alle()
        monitor = int(monitor or 0)
        if monitor < 0 or monitor >= len(monitore):
            anzahl = len(monitore) - 1
            raise FotoFehler(f"Monitor {monitor} gibt es nicht - hier {'ist' if anzahl == 1 else 'sind'} "
                             f"{anzahl} Monitor{'' if anzahl == 1 else 'e'} (0 = alle zusammen).")
        m = monitore[monitor]
        if monitor == 0:
            was = "ganzer Bildschirm" + (f" (alle {len(monitore) - 1} Monitore)" if len(monitore) > 2 else "")
        else:
            was = f"Monitor {monitor}"
        return self._foto(m["left"], m["top"], m["width"], m["height"], was)

    def ausschnitt(self, x: int, y: int, breite: int, hoehe: int) -> Foto:
        x0, y0, b, h = zuschneiden(x, y, breite, hoehe, self._alle()[0])
        return self._foto(x0, y0, b, h, f"Ausschnitt {b}x{h} bei ({x0}, {y0})")

    def punkt(self, x: int, y: int, groesse: int = PUNKT_GROESSE) -> Foto:
        x0, y0, b, h = um_punkt(x, y, groesse, self._alle()[0])
        return self._foto(x0, y0, b, h, f"Bereich um ({int(x)}, {int(y)})")

    def fenster(self, titel: str = "") -> Foto:
        try:
            liste = self._fenster_liste()
        except Exception as exc:  # noqa: BLE001
            raise FotoFehler(f"Ich komme gerade nicht an die Fensterliste ({type(exc).__name__}).") from exc
        info = fenster_waehlen(liste, titel)
        if info is None:
            namen = sorted({_kurz(f.get("titel", ""), 40) for f in liste if f.get("titel")})[:12]
            raise FotoFehler(f"Kein Fenster passt zu \u201e{_kurz(titel)}\u201c." +
                             (" Offen sind: " + "; ".join(namen) if namen else ""))
        name = _kurz(info.get("titel", ""))
        if info.get("minimiert"):
            raise FotoFehler(f"Das Fenster \u201e{name}\u201c ist minimiert - davon gibt es gerade kein Bild. "
                             "Erst wiederherstellen (fenster-Werkzeug), dann nochmal.")
        was = f"Fenster \u201e{name}\u201c"
        try:
            png = self._fenster_foto(info)
        except Exception:  # noqa: BLE001
            png = None
        if png:
            breite, hoehe = _png_groesse(png)
            return Foto(png, breite, hoehe, was)
        x, y, b, h = info.get("rechteck") or (0, 0, 0, 0)    # Rueckfall: der sichtbare Bereich des Fensters
        x0, y0, b, h = zuschneiden(x, y, b, h, self._alle()[0])
        foto = self._foto(x0, y0, b, h, was)
        if not info.get("vorne"):
            foto.was += " (so wie es gerade auf dem Bildschirm zu sehen ist)"
        return foto


def als_jpeg(png: bytes, qualitaet: int = 88) -> bytes | None:
    """PNG -> JPEG (kleiner, fuer Telegram-Fotos ueber 10 MB). None, wenn Pillow fehlt oder es nicht geht."""
    try:
        from PIL import Image

        bild = Image.open(io.BytesIO(png)).convert("RGB")
        ausgabe = io.BytesIO()
        bild.save(ausgabe, "JPEG", quality=int(qualitaet), optimize=True)
        return ausgabe.getvalue()
    except Exception:  # noqa: BLE001
        return None
