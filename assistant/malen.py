"""Nova malt selbst: eine Zeichnung als Plan (Formen + Farben) -> fertiges Bild oder Striche fuer Paint.

Die Zeichnung beschreibt das Modell als kleines JSON (kein fremder Dienst, nichts verlaesst den PC):
  {"breite": 800, "hoehe": 600, "hintergrund": "himmelblau",
   "elemente": [{"form": "rechteck", "x": 0, "y": 420, "b": 800, "h": 180, "farbe": "gruen"},
                {"form": "kreis", "x": 640, "y": 120, "r": 60, "farbe": "gelb"},
                {"form": "vieleck", "punkte": [[300, 420], [400, 300], [500, 420]], "farbe": "braun"},
                {"form": "linie", "punkte": [[0, 0], [100, 50]], "farbe": "schwarz", "dicke": 3}]}
Formen: rechteck (x, y, b, h), kreis (x, y, r), ellipse (x, y, rx, ry), vieleck (punkte), linie (punkte, dicke).
"gefuellt": false malt nur den Umriss. Spaetere Elemente liegen ueber frueheren (wie beim echten Malen).

  als_png(zeichnung)        -> PNG-Bytes in genau diesen Farben (PIL)
  striche(zeichnung, ...)   -> Bleistift-Striche fuer Windows-Paint (app/paint_maler.py malt sie mit der Maus):
                               Flaechen zeilenweise ausgemalt, jede Farbe auf die naechste der 20 Paint-Farben
"""
from __future__ import annotations

import io
import json
import math
import re
import unicodedata
from dataclasses import dataclass, field

MAX_SEITE = 1600
MIN_SEITE = 32
MAX_ELEMENTE = 300
MAX_PUNKTE = 4000          # alle Punkte aller Vielecke/Linien zusammen
MAX_DICKE = 12
FORMEN = ("rechteck", "kreis", "ellipse", "vieleck", "linie")

# Die 20 Grundfarben von Windows-Paint (Reihenfolge wie in der Palette: obere Reihe, untere Reihe).
PAINT_PALETTE: tuple[tuple[int, int, int], ...] = (
    (0, 0, 0), (127, 127, 127), (136, 0, 21), (237, 28, 36), (255, 127, 39),
    (255, 242, 0), (34, 177, 76), (0, 162, 232), (63, 72, 204), (163, 73, 164),
    (255, 255, 255), (195, 195, 195), (185, 122, 87), (255, 174, 201), (255, 201, 14),
    (239, 228, 176), (181, 230, 29), (153, 217, 234), (112, 146, 190), (200, 191, 231),
)

FARBNAMEN = {
    "schwarz": "#000000", "weiss": "#ffffff", "grau": "#7f7f7f", "hellgrau": "#c3c3c3", "dunkelgrau": "#404040",
    "silber": "#c0c0c0", "rot": "#ed1c24", "dunkelrot": "#880015", "orange": "#ff7f27", "gelb": "#fff200",
    "gold": "#ffc90e", "hellgelb": "#efe4b0", "beige": "#f5deb3", "creme": "#fff8e1", "gruen": "#22b14c",
    "hellgruen": "#b5e61d", "limone": "#b5e61d", "dunkelgruen": "#0b6623", "olive": "#808000",
    "tuerkis": "#00a2e8", "hellblau": "#99d9ea", "himmelblau": "#87ceeb", "blau": "#3f48cc",
    "dunkelblau": "#1a237e", "marine": "#000080", "blaugrau": "#7092be", "lila": "#a349a4", "violett": "#8b00ff",
    "flieder": "#c8bfe7", "rosa": "#ffaec9", "pink": "#ff69b4", "magenta": "#ff00ff", "braun": "#b97a57",
    "dunkelbraun": "#5c3a21", "haut": "#f2c9a0", "sand": "#e8d39b", "nacht": "#0b1026",
}
_HEX = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


@dataclass
class Strich:
    """Ein Bleistift-Strich in Leinwand-Pixeln: Maus runter am ersten Punkt, ueber alle Punkte, hoch."""
    farbe: tuple[int, int, int]
    punkte: list[tuple[int, int]] = field(default_factory=list)


def _schluessel(text: str) -> str:
    t = str(text or "").strip().lower().replace("\u00df", "ss")
    t = t.replace("\u00e4", "ae").replace("\u00f6", "oe").replace("\u00fc", "ue")
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z]", "", t)


def farbe_lesen(wert, hinweise: list[str] | None = None, standard=(0, 0, 0)) -> tuple[int, int, int]:
    """'#22b14c', '#fff', 'gruen', [r, g, b] -> (r, g, b). Unbekannt -> standard (+ Hinweis)."""
    if isinstance(wert, (list, tuple)) and len(wert) == 3:
        try:
            return tuple(max(0, min(255, int(x))) for x in wert)  # type: ignore[return-value]
        except (TypeError, ValueError):
            pass
    text = str(wert or "").strip()
    m = _HEX.match(text)
    if m:
        s = m.group(1)
        if len(s) == 3:
            s = "".join(c * 2 for c in s)
        return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
    name = _schluessel(text)
    if name in FARBNAMEN:
        return farbe_lesen(FARBNAMEN[name])
    if hinweise is not None and text:
        hinweise.append(f"Farbe '{text[:30]}' kenne ich nicht - nehme stattdessen eine Standardfarbe.")
    return standard


def naechste_farbe(farbe: tuple[int, int, int], palette=PAINT_PALETTE) -> tuple[int, int, int]:
    """Naechste Palettenfarbe (gewichteter Abstand, nah an der Wahrnehmung)."""
    r, g, b = farbe

    def abstand(p):
        rm = (r + p[0]) / 2
        return ((2 + rm / 256) * (r - p[0]) ** 2 + 4 * (g - p[1]) ** 2 + (2 + (255 - rm) / 256) * (b - p[2]) ** 2)

    return min(palette, key=abstand)


def _zahl(wert, name: str, nr: int) -> float:
    try:
        z = float(wert)
    except (TypeError, ValueError):
        raise ValueError(f"Element {nr}: '{name}' muss eine Zahl sein.") from None
    if math.isnan(z) or math.isinf(z):
        raise ValueError(f"Element {nr}: '{name}' muss eine Zahl sein.")
    return z


def _punkte(wert, nr: int, mindestens: int, b: int, h: int) -> list[tuple[float, float]]:
    if not isinstance(wert, list) or len(wert) < mindestens:
        raise ValueError(f"Element {nr}: 'punkte' braucht mindestens {mindestens} Punkte wie [[x, y], ...].")
    aus = []
    for p in wert:
        if isinstance(p, dict):
            p = [p.get("x"), p.get("y")]
        if not isinstance(p, (list, tuple)) or len(p) != 2:
            raise ValueError(f"Element {nr}: jeder Punkt ist [x, y].")
        aus.append((max(-b, min(2 * b, _zahl(p[0], "x", nr))), max(-h, min(2 * h, _zahl(p[1], "y", nr)))))
    return aus


def zeichnung_lesen(daten) -> dict:
    """Plan pruefen und vereinheitlichen -> {"breite", "hoehe", "hintergrund", "elemente", "hinweise"}.
    Wirft ValueError mit einer verstaendlichen Meldung (fuer das Modell)."""
    if isinstance(daten, str):
        try:
            daten = json.loads(daten)
        except json.JSONDecodeError:
            raise ValueError("Die Zeichnung ist kein gueltiges JSON.") from None
    if not isinstance(daten, dict):
        raise ValueError("Die Zeichnung muss ein Objekt mit 'elemente' sein.")
    hinweise: list[str] = []
    try:
        b = int(round(float(daten.get("breite", 800))))
        h = int(round(float(daten.get("hoehe", 600))))
    except (TypeError, ValueError):
        raise ValueError("'breite' und 'hoehe' muessen Zahlen sein.") from None
    b, h = max(MIN_SEITE, min(MAX_SEITE, b)), max(MIN_SEITE, min(MAX_SEITE, h))
    hg = daten.get("hintergrund")
    hintergrund = farbe_lesen(hg, hinweise, standard=(255, 255, 255)) if hg not in (None, "") else (255, 255, 255)
    roh = daten.get("elemente")
    if not isinstance(roh, list) or not roh:
        raise ValueError("'elemente' fehlt - eine Liste von Formen (rechteck, kreis, ellipse, vieleck, linie).")
    if len(roh) > MAX_ELEMENTE:
        raise ValueError(f"Hoechstens {MAX_ELEMENTE} Elemente pro Bild.")
    elemente, punkte_gesamt = [], 0
    for nr, e in enumerate(roh, 1):
        if not isinstance(e, dict):
            raise ValueError(f"Element {nr} ist kein Objekt.")
        form = _schluessel(e.get("form") or e.get("typ") or "")
        form = {"rechtecke": "rechteck", "quadrat": "rechteck", "polygon": "vieleck", "dreieck": "vieleck",
                "kreise": "kreis", "oval": "ellipse", "strich": "linie", "linien": "linie"}.get(form, form)
        if form not in FORMEN:
            raise ValueError(f"Element {nr}: unbekannte form '{e.get('form')}' - erlaubt: {', '.join(FORMEN)}.")
        el = {"form": form, "farbe": farbe_lesen(e.get("farbe", "schwarz"), hinweise),
              "gefuellt": bool(e.get("gefuellt", form != "linie")),
              "dicke": max(1, min(MAX_DICKE, int(round(_zahl(e.get("dicke", 2), "dicke", nr)))))}
        if form == "rechteck":
            el.update(x=_zahl(e.get("x", 0), "x", nr), y=_zahl(e.get("y", 0), "y", nr),
                      b=abs(_zahl(e.get("b", e.get("breite", 0)), "b", nr)),
                      h=abs(_zahl(e.get("h", e.get("hoehe", 0)), "h", nr)))
        elif form == "kreis":
            r = abs(_zahl(e.get("r", e.get("radius", 0)), "r", nr))
            el.update(form="ellipse", x=_zahl(e.get("x", 0), "x", nr), y=_zahl(e.get("y", 0), "y", nr), rx=r, ry=r)
        elif form == "ellipse":
            el.update(x=_zahl(e.get("x", 0), "x", nr), y=_zahl(e.get("y", 0), "y", nr),
                      rx=abs(_zahl(e.get("rx", 0), "rx", nr)), ry=abs(_zahl(e.get("ry", 0), "ry", nr)))
        else:
            el["punkte"] = _punkte(e.get("punkte"), nr, 3 if form == "vieleck" else 2, b, h)
            punkte_gesamt += len(el["punkte"])
            if punkte_gesamt > MAX_PUNKTE:
                raise ValueError(f"Zu viele Punkte (hoechstens {MAX_PUNKTE} insgesamt).")
        elemente.append(el)
    return {"breite": b, "hoehe": h, "hintergrund": hintergrund, "elemente": elemente, "hinweise": hinweise}


# ------------------------------------------------------------------ fertiges Bild (PIL)
def _farbe_fuer(farbe, palette):
    return naechste_farbe(farbe, palette) if palette else farbe


def als_bild(z: dict, palette=None):
    """PIL-Bild der Zeichnung. palette = Farben auf diese Palette abbilden (Vorschau des Paint-Ergebnisses)."""
    from PIL import Image, ImageDraw

    bild = Image.new("RGB", (z["breite"], z["hoehe"]), _farbe_fuer(z["hintergrund"], palette))
    malen = ImageDraw.Draw(bild)
    for el in z["elemente"]:
        farbe = _farbe_fuer(el["farbe"], palette)
        voll = el["gefuellt"]
        d = el["dicke"]
        if el["form"] == "rechteck":
            kasten = [el["x"], el["y"], el["x"] + max(1.0, el["b"]) - 1, el["y"] + max(1.0, el["h"]) - 1]
            malen.rectangle(kasten, fill=farbe if voll else None, outline=None if voll else farbe,
                            width=1 if voll else d)
        elif el["form"] == "ellipse":
            kasten = [el["x"] - el["rx"], el["y"] - el["ry"], el["x"] + el["rx"], el["y"] + el["ry"]]
            malen.ellipse(kasten, fill=farbe if voll else None, outline=None if voll else farbe,
                          width=1 if voll else d)
        elif el["form"] == "vieleck":
            if voll:
                malen.polygon(el["punkte"], fill=farbe)
            else:
                malen.line(el["punkte"] + [el["punkte"][0]], fill=farbe, width=d, joint="curve")
        else:
            malen.line(el["punkte"], fill=farbe, width=d, joint="curve")
    return bild


def als_png(z: dict, palette=None) -> bytes:
    puffer = io.BytesIO()
    als_bild(z, palette).save(puffer, "PNG", optimize=True)
    return puffer.getvalue()


# ------------------------------------------------------------------ Striche fuer Paint
def _umriss(el: dict) -> list[tuple[float, float]]:
    """Form als geschlossenes Vieleck (Rechteck, Ellipse als Vieleck mit genug Ecken)."""
    if el["form"] == "rechteck":
        x, y, b, h = el["x"], el["y"], max(1.0, el["b"]), max(1.0, el["h"])
        return [(x, y), (x + b - 1, y), (x + b - 1, y + h - 1), (x, y + h - 1)]
    if el["form"] == "ellipse":
        rx, ry = max(0.5, el["rx"]), max(0.5, el["ry"])
        n = int(max(24, min(160, (rx + ry) * 0.9)))
        return [(el["x"] + rx * math.cos(2 * math.pi * i / n), el["y"] + ry * math.sin(2 * math.pi * i / n))
                for i in range(n)]
    return list(el["punkte"])


def _zeilen(ecken: list[tuple[float, float]], b: int, h: int) -> dict[int, list[tuple[int, int]]]:
    """Scanline-Fuellung (gerade/ungerade): je Pixelzeile die Abschnitte [x1, x2] innerhalb der Form."""
    zeilen: dict[int, list[tuple[int, int]]] = {}
    if len(ecken) < 3:
        return zeilen
    ys = [p[1] for p in ecken]
    y0, y1 = max(0, math.floor(min(ys))), min(h - 1, math.ceil(max(ys)))
    kanten = list(zip(ecken, ecken[1:] + ecken[:1]))
    for y in range(y0, y1 + 1):
        mitte = y + 0.5
        xs = []
        for (ax, ay), (bx, by) in kanten:
            if (ay <= mitte < by) or (by <= mitte < ay):
                xs.append(ax + (mitte - ay) * (bx - ax) / (by - ay))
        xs.sort()
        stuecke = []
        for i in range(0, len(xs) - 1, 2):
            xa, xb = math.ceil(xs[i] - 0.5), math.floor(xs[i + 1] - 0.5)
            xa, xb = max(0, xa), min(b - 1, xb)
            if xa <= xb:
                stuecke.append((xa, xb))
        if stuecke:
            zeilen[y] = stuecke
    return zeilen


def _flaeche_striche(farbe, zeilen: dict[int, list[tuple[int, int]]], max_punkte: int) -> list[Strich]:
    """Zeilen im Zickzack zu wenigen langen Strichen verbinden (Zeilen mit genau einem Abschnitt), sonst je
    Abschnitt ein eigener Strich - so malt Paint die Flaeche luckenlos mit wenig Absetzen."""
    aus: list[Strich] = []
    aktuell: Strich | None = None
    vorige_y = None
    rechts = False
    for y in sorted(zeilen):
        stuecke = zeilen[y]
        if len(stuecke) == 1 and aktuell is not None and vorige_y == y - 1 and len(aktuell.punkte) < max_punkte:
            xa, xb = stuecke[0]
            aktuell.punkte += [(xb, y), (xa, y)] if rechts else [(xa, y), (xb, y)]
            rechts = not rechts
        else:
            aktuell = None
            for xa, xb in stuecke:
                aus.append(Strich(farbe, [(xa, y), (xb, y)]))
            if len(stuecke) == 1:
                aktuell, rechts = aus[-1], True
        vorige_y = y
    return aus


def _linien_striche(farbe, punkte, dicke: int, geschlossen: bool) -> list[Strich]:
    pts = [(round(x), round(y)) for x, y in punkte]
    if geschlossen:
        pts.append(pts[0])
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    eher_waagrecht = (max(xs) - min(xs)) >= (max(ys) - min(ys))
    aus = []
    for k in range(-(dicke - 1) // 2, dicke // 2 + 1):
        dx, dy = (0, k) if eher_waagrecht else (k, 0)
        aus.append(Strich(farbe, [(x + dx, y + dy) for x, y in pts]))
    return aus


def striche(z: dict, breite: int | None = None, hoehe: int | None = None, palette=PAINT_PALETTE,
            max_punkte: int = 240) -> list[Strich]:
    """Alle Striche (in Mal-Reihenfolge) fuer eine Leinwand breite x hoehe (Standard: Groesse der Zeichnung).
    Farben schon auf die Palette abgebildet; Flaechen zeilenweise, Linien als parallele Bleistift-Striche."""
    b, h = breite or z["breite"], hoehe or z["hoehe"]
    fx, fy = b / z["breite"], h / z["hoehe"]
    aus: list[Strich] = []
    grund = naechste_farbe(z["hintergrund"], palette)
    if grund != (255, 255, 255):          # die Leinwand ist weiss - erst grundieren
        aus += _flaeche_striche(grund, _zeilen([(0, 0), (b, 0), (b, h), (0, h)], b, h), max_punkte)
    for el in z["elemente"]:
        farbe = naechste_farbe(el["farbe"], palette)
        dicke = max(1, round(el["dicke"] * min(fx, fy)))
        ecken = [(x * fx, y * fy) for x, y in _umriss(el)]
        if el["form"] == "linie":
            aus += _linien_striche(farbe, ecken, dicke, geschlossen=False)
        elif el["gefuellt"]:
            if el["form"] == "rechteck":   # Rechteck: ganze Pixelzeilen von x bis x+b
                x0, y0 = el["x"] * fx, el["y"] * fy
                x1, y1 = x0 + max(1.0, el["b"] * fx), y0 + max(1.0, el["h"] * fy)
                ecken = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            aus += _flaeche_striche(farbe, _zeilen(ecken, b, h), max_punkte)
        else:
            aus += _linien_striche(farbe, ecken, dicke, geschlossen=True)
    return [s for s in aus if s.punkte]


def zusammenfassung(z: dict) -> str:
    formen: dict[str, int] = {}
    for el in z["elemente"]:
        formen[el["form"]] = formen.get(el["form"], 0) + 1
    return f"{z['breite']}x{z['hoehe']}, " + ", ".join(f"{n}x {f}" for f, n in sorted(formen.items()))
