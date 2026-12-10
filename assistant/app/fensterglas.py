"""Fenster-Glas: echte Windows-11-Transparenz fuer das App-Fenster (Mica oder Acryl).

Calminium (assistant/aussehen.py) ist Glas INNERHALB der Seite. Fenster-Glas geht weiter: das ganze
App-Fenster bekommt den Hintergrund von Windows selbst -
  mica  = ruhiger, getoenter Schimmer aus dem Desktop-Hintergrundbild (zeigt keine anderen Fenster)
  acryl = milchiges Glas, durch das man die Fenster dahinter verschwommen sieht
  aus   = normales, deckendes Fenster
So geht es (alles am laufenden Fenster, ohne Neustart):
  1. die WebView2-Flaeche bekommt einen durchsichtigen Grundton, das Formular Schwarz
     (Schwarz zeigt Windows im erweiterten Rahmen als "durchsichtig" an),
  2. DwmExtendFrameIntoClientArea(-1) - der Rahmen reicht ueber das ganze Fenster,
  3. DwmSetWindowAttribute(DWMWA_SYSTEMBACKDROP_TYPE) = Mica/Acryl, dazu hell/dunkel (DWMWA_USE_IMMERSIVE_DARK_MODE).
Die Seite macht ihre Hintergruende erst DANN durchsichtig, wenn das hier geklappt hat (data-fensterglas),
damit nie ein schwarzes oder leeres Fenster entsteht. Braucht Windows 11 ab 22H2 (Build 22621).
"""
from __future__ import annotations

import ctypes
import sys

from ..logging_setup import get_logger

logger = get_logger()

ARTEN = ("aus", "mica", "acryl")
_BACKDROP = {"aus": 0, "mica": 2, "acryl": 3}      # DWM_SYSTEMBACKDROP_TYPE: 0 Windows-Standard, 2 Mica, 3 Acryl
DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_SYSTEMBACKDROP_TYPE = 38
MIN_BUILD = 22621


class _Margins(ctypes.Structure):
    _fields_ = [("links", ctypes.c_int), ("rechts", ctypes.c_int), ("oben", ctypes.c_int), ("unten", ctypes.c_int)]


def windows_build() -> int:
    if sys.platform != "win32":
        return 0
    try:
        return int(sys.getwindowsversion().build)
    except Exception:  # noqa: BLE001
        return 0


def unterstuetzt(build: int | None = None) -> bool:
    return (windows_build() if build is None else build) >= MIN_BUILD


def dwm_setzen(hwnd: int, art: str, dunkel: bool, dwm=None) -> None:
    """Nur der Windows-Teil (fuer Tests austauschbar): Rahmen erweitern, hell/dunkel, Glas-Art."""
    if dwm is None:
        dwm = ctypes.windll.dwmapi
    rand = -1 if art != "aus" else 0
    ergebnis = dwm.DwmExtendFrameIntoClientArea(ctypes.c_void_p(hwnd), ctypes.byref(_Margins(rand, rand, rand, rand)))
    if ergebnis:
        raise OSError(f"DwmExtendFrameIntoClientArea: {ergebnis:#x}")
    wert = ctypes.c_int(1 if dunkel else 0)
    dwm.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.byref(wert),
                              ctypes.sizeof(wert))
    typ = ctypes.c_int(_BACKDROP[art])
    ergebnis = dwm.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), DWMWA_SYSTEMBACKDROP_TYPE, ctypes.byref(typ),
                                         ctypes.sizeof(typ))
    if ergebnis:
        raise OSError(f"DwmSetWindowAttribute(Backdrop): {ergebnis:#x}")


def _hex_argb(hex_farbe: str) -> tuple[int, int, int]:
    s = str(hex_farbe or "#111318").lstrip("#")
    if len(s) != 6:
        s = "111318"
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def anwenden(window, art: str, dunkel: bool = True, grundfarbe: str = "#111318", dwm=None) -> tuple[bool, str]:
    """Glas am laufenden pywebview-Fenster ein-/ausschalten. -> (ok, Meldung). Wirft nie."""
    if art not in ARTEN:
        return False, "Unbekannte Art - moeglich: aus, mica, acryl."
    if art != "aus" and not unterstuetzt():
        return False, "Fenster-Glas braucht Windows 11 (ab Version 22H2)."
    form = getattr(window, "native", None)
    if form is None or getattr(form, "webview", None) is None:
        return False, "Fenster-Glas geht nur im App-Fenster (nicht im Browser oder auf dem Handy)."
    fehler: list[str] = []

    def im_fenster() -> None:
        try:
            from System.Drawing import Color  # type: ignore[import-not-found]  # pythonnet (nur im App-Fenster)

            if art == "aus":
                r, g, b = _hex_argb(grundfarbe)
                farbe = Color.FromArgb(255, r, g, b)
                form.webview.DefaultBackgroundColor = farbe
                form.BackColor = farbe
            else:
                form.webview.DefaultBackgroundColor = Color.Transparent
                form.BackColor = Color.Black
            dwm_setzen(int(form.Handle.ToInt64()), art, dunkel, dwm=dwm)
        except Exception as exc:  # noqa: BLE001 - Fenster-Glas darf die App nie stoeren
            fehler.append(f"{type(exc).__name__}: {exc}")

    try:
        if getattr(form, "InvokeRequired", False):
            from System import Action  # type: ignore[import-not-found]

            form.Invoke(Action(im_fenster))
        else:
            im_fenster()
    except Exception as exc:  # noqa: BLE001
        fehler.append(f"{type(exc).__name__}: {exc}")
    if fehler:
        logger.info("Fenster-Glas (%s) ging nicht: %s", art, fehler[0])
        return False, "Fenster-Glas ging gerade nicht (" + fehler[0][:120] + ")."
    return True, {"aus": "Fenster-Glas ist aus.", "mica": "Fenster-Glas: Mica ist an.",
                  "acryl": "Fenster-Glas: Acryl ist an."}[art]
