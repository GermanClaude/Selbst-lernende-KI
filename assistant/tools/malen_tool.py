"""Werkzeug: Nova malt selbst - als fertiges Bild (sofort) oder live in Windows-Paint (mit der Maus).

Kein fremder Dienst: Nova beschreibt das Bild als Plan aus Formen und Farben (assistant/malen.py).
'bild'  -> PNG in bilder/ (genaue Farben), die App zeigt es im Chat; auf Wunsch gleich als Hintergrund.
'paint' -> oeffnet Paint und malt Strich fuer Strich (assistant/paint_maler.py). Steuert Maus und Tastatur,
           eng begrenzt: nur im selbst geoeffneten Paint-Fenster (vor jedem Strich muss es vorne sein), Schluss
           sobald der Mensch die Maus bewegt. Darum MODERATE (fragt vorher wie andere Aenderungen) statt der
           allgemeinen Maussteuerung (DANGEROUS) - und nie im AFK-Modus.
"""
from __future__ import annotations

from pathlib import Path

from .. import aussehen, bildgenerator, malen
from ..permissions import Risk
from .base import Tool, ToolContext
from .bild_tools import _freier_stamm, _sicher

_BEISPIEL = ('{"breite": 800, "hoehe": 600, "hintergrund": "himmelblau", "elemente": ['
             '{"form": "rechteck", "x": 0, "y": 430, "b": 800, "h": 170, "farbe": "gruen"}, '
             '{"form": "kreis", "x": 650, "y": 110, "r": 55, "farbe": "gelb"}, '
             '{"form": "rechteck", "x": 300, "y": 300, "b": 180, "h": 140, "farbe": "rot"}, '
             '{"form": "vieleck", "punkte": [[280, 300], [390, 210], [500, 300]], "farbe": "braun"}, '
             '{"form": "linie", "punkte": [[100, 430], [130, 380], [160, 430]], "farbe": "dunkelgruen", "dicke": 4}]}')


class MalenTool(Tool):
    name = "malen"
    description = (
        "Du malst SELBST ein Bild - ohne fremden Dienst, nichts verlaesst den PC. Du beschreibst es als "
        "'zeichnung' aus Formen (Plan wie ein Maler: erst Hintergrund und grosse Flaechen, dann Details "
        "obendrauf - spaetere Elemente liegen ueber frueheren). Formen: rechteck (x, y, b, h), kreis (x, y, r), "
        "ellipse (x, y, rx, ry), vieleck (punkte [[x,y],...], z.B. Dreieck, Berg, Dach), linie (punkte, dicke "
        "1-12). x/y in Pixeln der Leinwand (0,0 = oben links). 'gefuellt': false = nur Umriss. Farben als Name "
        "(schwarz, weiss, grau, rot, dunkelrot, orange, gelb, gold, gruen, hellgruen, dunkelgruen, tuerkis, "
        "hellblau, himmelblau, blau, dunkelblau, lila, flieder, rosa, pink, braun, dunkelbraun, beige, haut, "
        "nacht ...) oder Hex. Male lieber mit 15-80 Elementen, damit es nach etwas aussieht. "
        "aktion 'bild' = sofort als Bild-Datei in bilder/ (genaue Farben, die App zeigt es im Chat; "
        "als_hintergrund=true setzt es gleich als Hintergrundbild der App, bereich app|chat). "
        "aktion 'paint' = oeffnet Windows-Paint und malt das Bild dort LIVE Strich fuer Strich mit der Maus - "
        "nur wenn dein Mensch das sehen will (\"mal das in Paint\"). Paint hat 20 Farben, es wird jeweils die "
        "naechste genommen. Waehrenddessen darf dein Mensch die Maus nicht bewegen - sonst hoerst du sofort "
        "auf. Danach ist das Bild in Paint gespeichert. Beispiel-zeichnung: " + _BEISPIEL
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["bild", "paint"]},
            "zeichnung": {
                "type": "object",
                "description": "Plan des Bildes: breite, hoehe (Pixel, Standard 800x600), hintergrund (Farbe), "
                               "elemente (Liste der Formen in Mal-Reihenfolge).",
                "properties": {
                    "breite": {"type": "integer"}, "hoehe": {"type": "integer"},
                    "hintergrund": {"type": "string"},
                    "elemente": {"type": "array", "items": {
                        "type": "object",
                        "properties": {
                            "form": {"type": "string", "enum": list(malen.FORMEN)},
                            "farbe": {"type": "string"},
                            "x": {"type": "number"}, "y": {"type": "number"},
                            "b": {"type": "number"}, "h": {"type": "number"},
                            "r": {"type": "number"}, "rx": {"type": "number"}, "ry": {"type": "number"},
                            "punkte": {"type": "array", "items": {"type": "array", "items": {"type": "number"}}},
                            "dicke": {"type": "integer"},
                            "gefuellt": {"type": "boolean"},
                        },
                        "required": ["form"],
                    }},
                },
                "required": ["elemente"],
            },
            "titel": {"type": "string", "description": "Kurzer Name des Bildes (fuer den Dateinamen)."},
            "als_hintergrund": {"type": "boolean"},
            "bereich": {"type": "string", "enum": ["app", "chat"]},
        },
        "required": ["aktion", "zeichnung"],
    }

    def run(self, ctx: ToolContext, aktion: str = "bild", zeichnung=None, titel: str = "",
            als_hintergrund: bool = False, bereich: str = "app") -> str:
        try:
            z = malen.zeichnung_lesen(zeichnung)
        except ValueError as exc:
            return f"Nicht gemalt: {exc}"
        permissions = ctx.permissions
        if aktion == "paint" and getattr(permissions, "away", False):
            return ("In Paint male ich nur, wenn du da bist - ich steuere dabei die Maus. Als Bild-Datei "
                    "(aktion 'bild') geht es jederzeit.")
        if aktion not in ("bild", "paint"):
            return "aktion: 'bild' (sofort als Datei) oder 'paint' (live in Windows-Paint)."
        ordner = bildgenerator.bilder_ordner(permissions.workspace_root)
        zeit, _, kurz = bildgenerator.dateistamm(titel or malen.zusammenfassung(z)).partition("_")
        stamm = _freier_stamm(ordner, f"{zeit}_{'paint' if aktion == 'paint' else 'gemalt'}-{kurz or 'bild'}"[:90])
        ziel = permissions.resolve_path(f"{bildgenerator.ORDNER}/{stamm}.png")
        decision = permissions.check_path_write(ziel)
        if not decision.allowed:
            return f"Nicht ausgefuehrt: {decision.reason}"
        hinweise = list(z["hinweise"])

        if aktion == "bild":
            ziel.parent.mkdir(parents=True, exist_ok=True)
            teil = ziel.with_name(ziel.name + ".teil")
            teil.write_bytes(malen.als_png(z))
            teil.replace(ziel)
            text = f"Gemalt und gespeichert: {bildgenerator.ORDNER}/{ziel.name} ({malen.zusammenfassung(z)})."
        else:
            from .. import paint_maler

            liste = malen.striche(z)
            sekunden = paint_maler.dauer_schaetzen(liste)
            permissions.require(
                Risk.MODERATE,
                f"Windows-Paint oeffnen und das Bild live mit der Maus malen (etwa {int(sekunden) + 1} Sekunden). "
                "Bitte waehrenddessen Maus und Tastatur nicht benutzen - bewegst du die Maus, hoert Nova sofort auf.",
            )
            try:
                maler = paint_maler.Maler(paint_maler.WindowsPaint(), abbruch=ctx.extra.get("cancel_event"))
                erg = maler.malen(z, ziel)
            except paint_maler.Abgebrochen as exc:
                return f"Abgebrochen: {exc} Das Bild bis hierhin ist noch in Paint offen (nicht gespeichert)."
            except paint_maler.PaintFehler as exc:
                return f"In Paint ging es nicht: {exc} Als Bild-Datei kann ich es trotzdem malen (aktion 'bild')."
            except Exception as exc:  # noqa: BLE001 - nie die App stoeren
                return f"In Paint ging es nicht ({type(exc).__name__}: {exc}). Als Bild-Datei geht es (aktion 'bild')."
            text = (f"In Paint gemalt ({erg['striche']} Striche, {erg['farben']} Farbwechsel, {erg['sekunden']} s) "
                    f"und dort gespeichert: {bildgenerator.ORDNER}/{ziel.name}. Paint ist noch offen - dein Mensch "
                    "kann dort selbst weitermalen.")
            if erg.get("treffer") is not None:
                text += f" Abgleich mit dem Plan: {round(erg['treffer'] * 100)} % getroffen."

        on_image = _sicher(ctx.extra.get("on_image"))
        if on_image and ziel.exists() and bildgenerator.DATEINAME_MUSTER.match(ziel.name):
            on_image({"pfad": ziel, "name": ziel.name, "prompt": titel or malen.zusammenfassung(z),
                      "anbieter": "Nova in Paint" if aktion == "paint" else "Nova (selbst gemalt)", "lokal": True})
            text += "\nDie App zeigt das Bild schon an - nicht einbetten, kein Link noetig."

        if als_hintergrund:
            root = Path(ctx.extra.get("app_root") or permissions.app_root or ".")
            permissions.require(Risk.MODERATE, "Aussehen der App aendern (gemaltes Bild als Hintergrund)")
            try:
                aussehen.set_hintergrund(root, ziel.read_bytes(), "png", 0.3,
                                         bereich=bereich if bereich in aussehen.HINTERGRUND_BEREICHE else None)
            except (ValueError, OSError) as exc:
                hinweise.append(f"Als Hintergrund ging es nicht: {exc}")
            else:
                notify = ctx.extra.get("on_appearance")
                if notify:
                    notify()
                text += "\nAls Hintergrundbild gesetzt" + (" (nur hinter dem Chat)." if bereich == "chat" else ".")
        if hinweise:
            text += "\nHinweise: " + " ".join(hinweise[:5])
        return text


def register(registry) -> None:
    registry.register(MalenTool())
