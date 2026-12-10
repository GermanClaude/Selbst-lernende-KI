"""Nova malt in Windows-Paint - wirklich mit der Maus, Strich fuer Strich (Bleistift, 20 Paint-Farben).

Ablauf: leere weisse Leinwand als PNG in bilder/ anlegen -> mit Paint oeffnen -> Fenster maximieren ->
ueber Windows UI Automation die Leinwand, den Bleistift, "Farbe 1" und die 20 Farbfelder finden (sprach-
unabhaengig: AutomationId bzw. Lage) -> Striche aus assistant/malen.py mit SendInput malen -> Strg+S
(speichert in dieselbe PNG) -> Ergebnis mit dem erwarteten Bild vergleichen ("Treffer").

Sicherheit (der Mensch behaelt die Kontrolle):
  * vor jedem Strich: Paint muss vorne sein, sonst sofort Schluss,
  * bewegt der Mensch die Maus (Zeiger nicht dort, wo Nova ihn hingesetzt hat) -> sofort Schluss,
  * Stopp-Knopf (cancel_event) und eine Zeitgrenze, Maustaste wird am Ende immer losgelassen.
Die Windows-Teile stecken in WindowsPaint; Tests nehmen ein Ersatz-Objekt mit denselben Methoden.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

from . import malen
from .logging_setup import get_logger

logger = get_logger()

MAX_SEKUNDEN = 240
ZEIGER_TOLERANZ = 3


class PaintFehler(Exception):
    """Malen in Paint ging nicht (Text fuer Nova/den Menschen)."""


class Abgebrochen(PaintFehler):
    """Der Mensch hat uebernommen oder gestoppt."""


@dataclass
class PaintFlaeche:
    """Lage der Bedienelemente in Bildschirm-Pixeln (links, oben, rechts, unten)."""
    hwnd: int
    leinwand: tuple[int, int, int, int]
    bleistift: tuple[int, int, int, int] | None = None
    farbe1: tuple[int, int, int, int] | None = None
    palette: list[tuple[tuple[int, int, int, int], tuple[int, int, int]]] = field(default_factory=list)


def mitte(rechteck) -> tuple[int, int]:
    links, oben, rechts, unten = rechteck
    return (links + rechts) // 2, (oben + unten) // 2


def leinwand_groesse(z: dict, bildschirm_b: int, bildschirm_h: int, skala: float = 1.0,
                     max_b: int = 1100, max_h: int = 760) -> tuple[int, int]:
    """Leinwand so gross wie der Plan, aber so, dass Paint sie bei 100 % ganz zeigt (Werkzeugleiste oben,
    Rand) - und nicht riesig (Malzeit). skala = Anzeige-Skalierung von Windows (1.5 bei 150 %)."""
    platz_b = int(bildschirm_b / max(1.0, skala) * 0.62)
    platz_h = int(bildschirm_h / max(1.0, skala)) - 330
    grenze_b, grenze_h = max(160, min(max_b, platz_b)), max(120, min(max_h, platz_h))
    f = min(1.0, grenze_b / z["breite"], grenze_h / z["hoehe"])
    return max(64, int(z["breite"] * f)), max(64, int(z["hoehe"] * f))


def skaliert(z: dict, b: int, h: int) -> dict:
    """Kopie der Zeichnung in der Groesse b x h (fuer die Vorschau/den Vergleich der Leinwand)."""
    fx, fy = b / z["breite"], h / z["hoehe"]
    neu = dict(z, breite=b, hoehe=h, elemente=[])
    for el in z["elemente"]:
        e = dict(el, dicke=max(1, round(el["dicke"] * min(fx, fy))))
        if "x" in e:
            e["x"], e["y"] = el["x"] * fx, el["y"] * fy
        for k, f in (("b", fx), ("h", fy), ("rx", fx), ("ry", fy)):
            if k in e:
                e[k] = el[k] * f
        if "punkte" in e:
            e["punkte"] = [(x * fx, y * fy) for x, y in el["punkte"]]
        neu["elemente"].append(e)
    return neu


def treffer(ist, soll, toleranz: int = 40) -> float:
    """Anteil der Pixel (0..1), die zum erwarteten Bild passen (gleiche Groesse noetig)."""
    if ist.size != soll.size:
        ist = ist.resize(soll.size)
    a, b = ist.convert("RGB").tobytes(), soll.convert("RGB").tobytes()
    gleich = sum(1 for i in range(0, len(a), 3)
                 if abs(a[i] - b[i]) <= toleranz and abs(a[i + 1] - b[i + 1]) <= toleranz
                 and abs(a[i + 2] - b[i + 2]) <= toleranz)
    return gleich / max(1, len(a) // 3)


def sicherer_start(punkte: list[tuple[int, int]], b: int, h: int, griff_abstand: float = 12.0,
                   rand: int = 4) -> tuple[int, tuple[int, int]] | None:
    """Wo darf Nova die Maustaste druecken? Nie auf einem der 8 Groessen-Griffe der Leinwand (Ecken und
    Kantenmitten) - ein Druck dort zieht die Leinwand groesser/kleiner, statt zu malen. Sucht den ersten
    Punkt ENTLANG des Strichs, der weit genug weg ist (am liebsten auch ein paar Pixel vom Rand).
    -> (Index des Abschnitts, Punkt) oder None (Strich liegt ganz an einem Griff)."""
    griffe = [(gx, gy) for gx in (0, b / 2, b) for gy in (0, h / 2, h) if (gx, gy) != (b / 2, h / 2)]

    def frei(x, y, mit_rand):
        if any((x - gx) ** 2 + (y - gy) ** 2 <= griff_abstand ** 2 for gx, gy in griffe):
            return False
        return not mit_rand or (rand <= x <= b - 1 - rand and rand <= y <= h - 1 - rand)

    pfad = punkte if len(punkte) > 1 else punkte * 2
    for mit_rand in (True, False):
        for i, ((ax, ay), (bx, by)) in enumerate(zip(pfad, pfad[1:])):
            schritte = max(1, int(max(abs(bx - ax), abs(by - ay)) // 2))
            for s in range(schritte + 1):
                x, y = round(ax + (bx - ax) * s / schritte), round(ay + (by - ay) * s / schritte)
                if frei(x, y, mit_rand):
                    return i, (x, y)
    return None


def mal_pfad(punkte: list[tuple[int, int]], b: int, h: int) -> list[tuple[int, int]] | None:
    """Reihenfolge der Mauspunkte fuer einen Strich: Druck am sicheren Punkt, zurueck zum Anfang, dann den
    ganzen Strich entlang (doppelt Gemaltes ist egal - es bleibt auf dem eigenen Strich)."""
    start = sicherer_start(punkte, b, h)
    if start is None:
        return None
    i, punkt = start
    if punkt == punkte[0]:
        return list(punkte)
    return [punkt] + list(reversed(punkte[:i + 1])) + list(punkte[1:])


def dauer_schaetzen(liste: list[malen.Strich], pause: float = 0.002) -> float:
    punkte = sum(len(s.punkte) for s in liste)
    farben = sum(1 for i, s in enumerate(liste) if i == 0 or s.farbe != liste[i - 1].farbe)
    return 6.0 + punkte * (pause + 0.0012) + len(liste) * 0.035 + farben * 0.2


class Maler:
    """Malt eine Zeichnung ueber `ui` (WindowsPaint oder ein Ersatz in Tests)."""

    def __init__(self, ui, pause: float = 0.002, abbruch=None, fortschritt=None):
        self.ui = ui
        self.pause = pause
        self.abbruch = abbruch
        self.fortschritt = fortschritt
        self._zeiger: tuple[int, int] | None = None
        self._start = 0.0
        self.hwnd = 0

    # -- Waechter ----------------------------------------------------------------------
    def _pruefen(self) -> None:
        if self.abbruch is not None and self.abbruch.is_set():
            raise Abgebrochen("Gestoppt - ich habe aufgehoert zu malen.")
        if time.monotonic() - self._start > MAX_SEKUNDEN:
            raise Abgebrochen("Das Malen hat zu lange gedauert - ich habe aufgehoert.")
        if self.ui.vorne() != self.hwnd:
            raise Abgebrochen("Paint ist nicht mehr vorne - ich habe sofort aufgehoert (nichts anderes angeklickt).")
        self._zeiger_pruefen()

    def _zeiger_pruefen(self) -> None:
        """Steht der Zeiger noch dort, wo Nova ihn hingesetzt hat? Sonst hat der Mensch die Maus bewegt."""
        if self._zeiger is not None:
            jetzt = self.ui.cursor()
            if jetzt is None or abs(jetzt[0] - self._zeiger[0]) > ZEIGER_TOLERANZ or \
                    abs(jetzt[1] - self._zeiger[1]) > ZEIGER_TOLERANZ:
                raise Abgebrochen("Du hast die Maus bewegt - ich habe sofort aufgehoert, du hast wieder die Kontrolle.")

    def _bewegen(self, x: int, y: int) -> None:
        self.ui.bewegen(x, y)
        self._zeiger = (x, y)

    def _klick(self, rechteck, warte: float = 0.15) -> None:
        self._pruefen()
        x, y = mitte(rechteck)
        self._bewegen(x, y)
        self.ui.warten(0.03)
        self.ui.knopf(True)
        self.ui.warten(0.03)
        self.ui.knopf(False)
        self.ui.warten(warte)

    # -- Malen -----------------------------------------------------------------------------
    def malen(self, z: dict, pfad: Path) -> dict:
        """Ganze Zeichnung malen. -> {"datei", "striche", "farben", "sekunden", "treffer", "groesse"}"""
        from PIL import Image

        bs_b, bs_h, skala = self.ui.bildschirm()
        b, h = leinwand_groesse(z, bs_b, bs_h, skala)
        pfad = Path(pfad)
        pfad.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (b, h), (255, 255, 255)).save(pfad)
        self.hwnd = self.ui.starten(pfad)
        self._start = time.monotonic()
        self.ui.vorbereiten(self.hwnd)
        fl = self.ui.flaeche(self.hwnd)
        links, oben, rechts, unten = fl.leinwand
        sx, sy = (rechts - links) / b, (unten - oben) / h
        if sx < 0.97 or sy < 0.97:
            raise PaintFehler("Paint zeigt die Leinwand verkleinert an - so wuerde das Bild lueckenhaft. Bitte "
                              "Paint-Fenster groesser machen oder ein kleineres Bild malen lassen.")
        palette = [farbe for _, farbe in fl.palette] or list(malen.PAINT_PALETTE)
        feld = {farbe: rechteck for rechteck, farbe in fl.palette}
        liste = malen.striche(z, b, h, palette=tuple(palette))
        if fl.farbe1:
            self._klick(fl.farbe1)
        if fl.bleistift:
            self._klick(fl.bleistift, 0.25)

        def bildschirm(px: int, py: int) -> tuple[int, int]:
            return links + int((px + 0.5) * sx), oben + int((py + 0.5) * sy)

        aktuell = None
        farbwechsel = 0
        ausgelassen = 0
        try:
            for nr, strich in enumerate(liste):
                if strich.farbe != aktuell:
                    rechteck = feld.get(strich.farbe)
                    if rechteck is None:
                        raise PaintFehler("Ein Farbfeld in Paint habe ich nicht gefunden.")
                    self._klick(rechteck, 0.12)
                    aktuell = strich.farbe
                    farbwechsel += 1
                self._pruefen()
                weg = mal_pfad(strich.punkte, b, h)
                if weg is None:           # liegt ganz auf einem Groessen-Griff: lieber auslassen
                    ausgelassen += 1
                    continue
                punkte = [bildschirm(px, py) for px, py in weg]
                self._bewegen(*punkte[0])
                self.ui.warten(0.006)
                self.ui.knopf(True)
                self.ui.warten(0.012)
                for i, (x, y) in enumerate(punkte[1:] or punkte[:1], 1):
                    if i % 40 == 0:
                        self._pruefen()
                    else:
                        self._zeiger_pruefen()   # vor JEDER Bewegung: hat der Mensch die Maus genommen?
                    self._bewegen(x, y)
                    self.ui.warten(self.pause)
                self.ui.warten(0.008)
                self.ui.knopf(False)
                if self.fortschritt and nr % 25 == 0:
                    self.fortschritt(nr + 1, len(liste))
        finally:
            try:
                self.ui.knopf(False)   # Maustaste nie gedrueckt lassen
            except Exception:  # noqa: BLE001
                pass
        self._pruefen()
        self.ui.speichern()
        self.ui.warten(1.2)
        wert = None
        try:
            ist = self.ui.bild(fl.leinwand)
            soll = malen.als_bild(skaliert(z, b, h), palette=tuple(palette))
            wert = round(treffer(ist, soll), 3)
        except Exception as exc:  # noqa: BLE001 - nur zur Kontrolle
            logger.info("Paint-Vergleich ging nicht: %s", exc)
        return {"datei": pfad, "striche": len(liste), "farben": farbwechsel, "ausgelassen": ausgelassen,
                "sekunden": round(time.monotonic() - self._start, 1), "treffer": wert, "groesse": (b, h)}


class WindowsPaint:  # pragma: no cover - echtes Windows (Paint, UI Automation, SendInput)
    """Die echte Anbindung: Paint starten, Bedienelemente per UI Automation finden, Maus per SendInput."""

    def __init__(self):
        import ctypes

        from .spiel import windows as w

        if not w.ist_windows():
            raise PaintFehler("Malen in Paint geht nur unter Windows.")
        self._ctypes = ctypes
        self._u = ctypes.WinDLL("user32", use_last_error=True)
        try:   # nur dieser Thread rechnet in echten Bildschirm-Pixeln (das App-Fenster bleibt unberuehrt)
            self._u.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
            self._u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
        except Exception:  # noqa: BLE001
            pass
        self._w = w
        self._tasten = w.SendInputTasten()

    def bildschirm(self) -> tuple[int, int, float]:
        g = self._u.GetSystemMetrics
        try:
            dpi = int(self._u.GetDpiForSystem())
        except Exception:  # noqa: BLE001
            dpi = 96
        return int(g(0)), int(g(1)), max(1.0, dpi / 96)

    def starten(self, pfad: Path) -> int:
        import shutil
        import subprocess

        exe = shutil.which("mspaint") or "mspaint.exe"
        try:
            subprocess.Popen([exe, str(pfad)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, close_fds=True)
        except OSError as exc:
            raise PaintFehler(f"Paint liess sich nicht starten ({exc}).") from exc
        ende = time.monotonic() + 25
        stamm = pfad.stem.lower()
        while time.monotonic() < ende:
            for f in self._w.fenster_liste():
                titel = str(f.get("titel") or "").lower()
                if stamm in titel and "paint" in titel:
                    return int(f["hwnd"])
            time.sleep(0.25)
        raise PaintFehler("Paint hat sich nicht geoeffnet (nach 25 Sekunden kein Fenster).")

    def _nach_vorne(self, hwnd: int) -> None:
        """Windows sperrt SetForegroundWindow fuer Hintergrund-Prozesse: kurz an den Eingabe-Thread des
        vorderen Fensters haengen (AttachThreadInput), dann klappt es - ohne Tastendruck."""
        u = self._u
        vorne = u.GetForegroundWindow()
        ihr = u.GetWindowThreadProcessId(vorne, None) if vorne else 0
        mein = self._ctypes.windll.kernel32.GetCurrentThreadId()
        haengt = bool(ihr and ihr != mein and u.AttachThreadInput(mein, ihr, True))
        try:
            u.BringWindowToTop(hwnd)
            u.SetForegroundWindow(hwnd)
        finally:
            if haengt:
                u.AttachThreadInput(mein, ihr, False)

    def vorbereiten(self, hwnd: int) -> None:
        self._u.ShowWindow(hwnd, 3)            # SW_MAXIMIZE
        self._nach_vorne(hwnd)
        time.sleep(1.4)                         # Paint baut die Oberflaeche auf
        if self.vorne() != hwnd:
            self._u.ShowWindow(hwnd, 6)        # SW_MINIMIZE, dann wieder maximiert = aktiviert
            time.sleep(0.2)
            self._u.ShowWindow(hwnd, 3)
            self._nach_vorne(hwnd)
            time.sleep(0.6)
        if self.vorne() != hwnd:
            raise PaintFehler("Paint kam nicht nach vorne - bitte einmal auf das Paint-Fenster klicken und neu fragen.")

    def flaeche(self, hwnd: int) -> PaintFlaeche:
        import comtypes
        import comtypes.client

        try:
            comtypes.CoInitialize()
        except OSError:
            pass
        comtypes.client.GetModule("UIAutomationCore.dll")
        from comtypes.gen import UIAutomationClient as uia_mod  # type: ignore[import-not-found]

        uia = comtypes.client.CreateObject("{ff48dba4-60ef-4201-aa87-54103eef594e}",
                                           interface=uia_mod.IUIAutomation)
        alle = uia.ElementFromHandle(hwnd).FindAll(uia_mod.TreeScope_Descendants, uia.CreateTrueCondition())
        elemente = []
        for i in range(alle.Length):
            e = alle.GetElement(i)
            try:
                r = e.CurrentBoundingRectangle
                elemente.append({"id": e.CurrentAutomationId or "", "klasse": e.CurrentClassName or "",
                                 "typ": int(e.CurrentControlType), "r": (r.left, r.top, r.right, r.bottom)})
            except Exception:  # noqa: BLE001
                continue
        return flaeche_aus_elementen(hwnd, elemente, self.bild)

    def vorne(self) -> int:
        return int(self._u.GetForegroundWindow() or 0)

    def cursor(self):
        return self._tasten.cursor()

    def bewegen(self, x: int, y: int) -> None:
        self._tasten.maus_absolut(int(x), int(y))

    def knopf(self, runter: bool) -> None:
        self._tasten.maus_knopf("links", runter)

    def speichern(self) -> None:
        self._tasten.taste(0x11, True)          # Strg
        self._tasten.taste(0x53, True)          # S
        self._tasten.taste(0x53, False)
        self._tasten.taste(0x11, False)

    def bild(self, rechteck):
        from PIL import ImageGrab

        return ImageGrab.grab(bbox=tuple(rechteck), all_screens=True)

    def warten(self, sekunden: float) -> None:
        time.sleep(max(0.0, sekunden))


GRIDVIEWITEM = 50007


def flaeche_aus_elementen(hwnd: int, elemente: list[dict], bild_holen=None) -> PaintFlaeche:
    """Aus der UI-Automation-Liste (id, klasse, typ, r) die Bedienelemente bestimmen - sprachunabhaengig:
    Leinwand = AutomationId 'image', Bleistift = 'PencilTool', Farbe 1 = oberster RadioButton, Farbfelder =
    Raster-Eintraege rechts neben 'Farbe 1'. Die echte Farbe jedes Feldes wird vom Bildschirm abgelesen."""
    def groesse(r):
        return r[2] - r[0], r[3] - r[1]

    leinwand = next((e["r"] for e in elemente if e["id"] == "image" and min(groesse(e["r"])) > 10), None)
    if leinwand is None:
        raise PaintFehler("Die Leinwand in Paint habe ich nicht gefunden.")
    bleistift = next((e["r"] for e in elemente if e["id"] == "PencilTool"), None)
    radios = sorted((e["r"] for e in elemente if e["klasse"] == "RadioButton" and min(groesse(e["r"])) > 8),
                    key=lambda r: (r[1], r[0]))
    farbe1 = radios[0] if radios else None
    felder = [e["r"] for e in elemente if e["typ"] == GRIDVIEWITEM and 12 <= min(groesse(e["r"])) <= 48]
    if farbe1:
        felder = [r for r in felder if r[0] >= farbe1[2] - 2 and r[1] < farbe1[3] + 90 and r[3] > farbe1[1] - 10]
    felder = sorted(set(felder), key=lambda r: (r[1], r[0]))[:30]
    if bleistift is None or len(felder) < 10:
        raise PaintFehler("Bleistift oder Farbfelder in Paint habe ich nicht gefunden (andere Paint-Version?).")
    palette = []
    bild = None
    if bild_holen is not None:
        try:
            links, oben = min(r[0] for r in felder), min(r[1] for r in felder)
            rechts, unten = max(r[2] for r in felder), max(r[3] for r in felder)
            bild = bild_holen((links, oben, rechts, unten)).convert("RGB")
        except Exception:  # noqa: BLE001
            bild = None
    for i, r in enumerate(felder):
        farbe = None
        if bild is not None:
            x, y = mitte(r)
            try:
                farbe = bild.getpixel((x - links, y - oben))
            except Exception:  # noqa: BLE001
                farbe = None
        if farbe is None:
            farbe = malen.PAINT_PALETTE[i] if i < len(malen.PAINT_PALETTE) else None
        if farbe is not None and all(farbe != p for _, p in palette):
            palette.append((r, tuple(farbe)))
    return PaintFlaeche(hwnd=hwnd, leinwand=leinwand, bleistift=bleistift, farbe1=farbe1, palette=palette)
