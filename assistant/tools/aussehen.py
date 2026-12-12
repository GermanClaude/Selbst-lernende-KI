"""Werkzeug: Nova passt das Aussehen der App an (nur Aussehen, kein Programm-Code)."""
from __future__ import annotations

from pathlib import Path

from .. import aussehen
from ..permissions import Risk
from .base import Tool, ToolContext


class AppAnpassenTool(Tool):
    name = "app_anpassen"
    description = (
        "Passt das Aussehen der App an die Wuensche deines Menschen an - Aenderungen erscheinen "
        "sofort im App-Fenster. Alles bleibt bei Updates erhalten (ein Update aendert das Design nie). "
        "aktion: 'anzeigen' (aktuellen Stand zeigen), 'vorlage' (fertige Design-Vorlage - vorlage: "
        "hacker | mitternacht | dracula | retro | fjord | wald | papier | pastell | sonne, oder 'aus' = wieder "
        "Standard; setzt den ganzen Look inkl. Farben um), 'hintergrund' (ein Hintergrundbild setzen - "
        "datei = Pfad zu einem Bild PNG/JPG/WebP/GIF, z.B. ein selbst erzeugtes Bild aus bilder/ (Werkzeug "
        "'malen' oder 'bild_erstellen'); deckkraft 0..0.9 = wie stark das Bild abgedunkelt wird, damit Text "
        "lesbar bleibt; bereich app = hinter der ganzen App, chat = nur hinter dem Chat-Verlauf - ohne datei "
        "aendert bereich nur, wo das vorhandene Bild liegt), "
        "'hintergrund_aus' (Hintergrundbild entfernen), 'setzen' (einfache Einstellungen: akzentfarbe "
        "als Hex wie #22c55e, schriftgroesse 80-140 Prozent, ecken eckig|normal|rund, dichte "
        "kompakt|normal|luftig, begruessung (Text auf dem Startbildschirm), beispiele (Beispiel-Fragen), "
        "avatar sphaere|buchstabe (dein Gesicht in der App), sphaere_farbe als Hex, bewegung "
        "ruhig|normal|lebhaft, stil cockpit|neon|einfach|klassisch = der ganze Stil der App: cockpit = "
        "serioes mit Systemstatus, neon = dunkel/cool mit Leuchten, einfach = ganz reduziert, klassisch = "
        "Chat-Blasen, farben = einzelne Grundfarben als Objekt Name -> Hex (bg, bg-sidebar, surface, "
        "surface-2, surface-3, border, border-strong, text, text-2, text-3), schriftart standard|modern|"
        "technisch|serif|mono|handschrift, calminium an|aus = ruhiger Glas-Modus (durchscheinende, "
        "weichgezeichnete Flaechen ueber einem ruhigen Farbverlauf oder dem Hintergrundbild; glas_deckkraft "
        "0.2-0.95, glas_unschaerfe 0-40 px), Aufbau: seitenleiste links|rechts, leistenbreite schmal|normal|breit, "
        "chatbreite schmal|normal|breit|voll (wie breit der Chat-Verlauf wird), nachrichten blasen|schlicht "
        "(schlicht = deine Antworten ohne Kasten), meine_seite rechts|links (wo die Nachrichten deines Menschen "
        "stehen), antwort_gesicht zeigen|aus (dein Gesicht neben jeder Antwort), animationen an|aus, "
        "fensterglas aus|mica|acryl = echtes Windows-11-Glas fuer das "
        "ganze App-Fenster (mica = ruhiger Schimmer aus dem Desktop-Hintergrund, acryl = milchiges Glas, durch das "
        "man verschwommen sieht, was dahinter liegt; nur im App-Fenster unter Windows 11)), 'design_import' (quelle = ein Nova-Design-Code, ein Theme als "
        "Text oder eine https-Adresse zu einer Theme-Datei: VS-Code-Theme, Windows-Terminal-Schema, Base16; "
        "wird erst auf Lesbarkeit geprueft, dann uebernommen - nur Farben/Werte, nie CSS), 'design_teilen' "
        "(name, optional autor/beschreibung: prueft das aktuelle Design streng und gibt einen Teilen-Code "
        "'NOVA-DESIGN-1:...', den andere bei sich einfuegen koennen), 'css_zeigen' (dein bisheriges eigenes "
        "CSS lesen - vor Aenderungen daran), 'css_ersetzen' / 'css_anhaengen' (eigenes CSS: damit kannst du die "
        "GANZE Oberflaeche umgestalten, alles was die Einstellungen nicht abdecken - Formen, Abstaende, "
        "Schatten, Rahmen, Verlaeufe, Animationen, Ausblenden. Karte der Oberflaeche: .sidebar (Seitenleiste), "
        ".sb-btn / .sb-heading (Knoepfe und Ueberschriften dort), .topbar (Kopfzeile), #chat-scroll (Chat-"
        "Bereich), .msg.user .bubble / .msg.ai .bubble (Nachrichten), .composer (Eingabefeld), .btn / "
        ".btn.primary (Knoepfe), .werkzeug (geoeffnetes Werkzeug), .wz-sec / .wz-h (Abschnitte darin), "
        ".dlg-head (Dialoge), #splash (Startbildschirm). CSS-Variablen: --accent, --bg, --bg-sidebar, "
        "--surface, --text, --text-2, --border, --radius, --font-scale. Nie den Inhalt verstecken, den dein "
        "Mensch zum Bedienen braucht), 'zuruecksetzen' (Original-Aussehen, loescht auch Hintergrundbild). "
        "Leerer Wert bei 'setzen' = diese Einstellung zuruecksetzen."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["anzeigen", "vorlage", "hintergrund", "hintergrund_aus",
                                                  "setzen", "design_import", "design_teilen", "css_zeigen",
                                                  "css_ersetzen", "css_anhaengen", "zuruecksetzen"]},
            "vorlage": {"type": "string"},
            "datei": {"type": "string"},
            "deckkraft": {"type": "number"},
            "bereich": {"type": "string", "enum": ["app", "chat"]},
            "akzentfarbe": {"type": "string"},
            "schriftgroesse": {"type": "integer"},
            "ecken": {"type": "string"},
            "dichte": {"type": "string"},
            "begruessung": {"type": "string"},
            "beispiele": {"type": "array", "items": {"type": "string"}},
            "avatar": {"type": "string"},
            "sphaere_farbe": {"type": "string"},
            "bewegung": {"type": "string"},
            "stil": {"type": "string", "enum": ["cockpit", "neon", "einfach", "klassisch"]},
            "farben": {"type": "object", "additionalProperties": {"type": "string"}},
            "schriftart": {"type": "string", "enum": ["standard", "modern", "technisch", "serif", "mono",
                                                      "handschrift"]},
            "calminium": {"type": "string", "enum": ["an", "aus"]},
            "glas_deckkraft": {"type": "number"},
            "fensterglas": {"type": "string", "enum": ["aus", "mica", "acryl"]},
            "glas_unschaerfe": {"type": "number"},
            "seitenleiste": {"type": "string", "enum": ["links", "rechts"]},
            "leistenbreite": {"type": "string", "enum": ["schmal", "normal", "breit"]},
            "chatbreite": {"type": "string", "enum": ["schmal", "normal", "breit", "voll"]},
            "nachrichten": {"type": "string", "enum": ["blasen", "schlicht"]},
            "meine_seite": {"type": "string", "enum": ["rechts", "links"]},
            "antwort_gesicht": {"type": "string", "enum": ["zeigen", "aus"]},
            "animationen": {"type": "string", "enum": ["an", "aus"]},
            "quelle": {"type": "string"},
            "name": {"type": "string"},
            "autor": {"type": "string"},
            "beschreibung": {"type": "string"},
            "css": {"type": "string"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, css: str = "", vorlage: str = "", datei: str = "",
            deckkraft: float = 0.35, quelle: str = "", name: str = "", autor: str = "",
            beschreibung: str = "", glas_deckkraft: float | None = None, glas_unschaerfe: float | None = None,
            bereich: str = "", **settings) -> str:
        root = Path(ctx.extra.get("app_root") or ctx.permissions.app_root or ".")
        if aktion == "anzeigen":
            return aussehen.describe(root)
        if aktion == "css_zeigen":     # liest nur
            text = aussehen.css(root)
            return ("Dein eigenes CSS:\n" + text) if text else "Noch kein eigenes CSS."
        if aktion == "design_teilen":   # liest nur und erzeugt einen Code - aendert nichts
            from .. import design

            erg = design.teilen(root, name, autor, beschreibung)
            if not erg["ok"]:
                return "Nicht teilbar: " + " ".join(erg["pruefung"]["fehler"])
            hinweise = erg["pruefung"]["hinweise"]
            return ("Geprueft und bereit zum Teilen. Dieser Code enthaelt nur Farben und Einstellungen:\n"
                    + erg["code"] + ("\nHinweise: " + " ".join(hinweise) if hinweise else ""))
        ctx.permissions.require(Risk.MODERATE, f"Aussehen der App aendern ({aktion})")
        if "calminium" in settings or glas_deckkraft is not None or glas_unschaerfe is not None:
            settings["calminium"] = self._calminium(root, settings.get("calminium", "an"), glas_deckkraft,
                                                    glas_unschaerfe)
        if aktion == "design_import":
            fehler = self._import(root, quelle)
            if fehler.startswith("Nicht"):
                return fehler
            notify = ctx.extra.get("on_appearance")
            if notify:
                notify()
            return fehler + "\n" + aussehen.describe(root)
        if isinstance(settings.get("farben"), dict):
            settings["farben"] = aussehen.farben_mischen(root, settings["farben"])
        if aktion == "setzen":
            if not settings:
                return "Nichts angegeben - z.B. akzentfarbe='#22c55e' oder schriftgroesse=115."
            try:
                aussehen.save(root, settings)
            except (ValueError, TypeError) as exc:
                return f"Nicht geaendert: {exc}"
        elif aktion == "vorlage":
            try:
                aussehen.set_thema(root, vorlage)
            except ValueError as exc:
                return f"Nicht geaendert: {exc}"
        elif aktion == "hintergrund":
            if not str(datei).strip() and bereich:
                try:
                    aussehen.set_hintergrund_bereich(root, bereich)
                except ValueError as exc:
                    return f"Nicht geaendert: {exc}"
            else:
                fehler = self._set_hintergrund(ctx, root, datei, deckkraft, bereich or None)
                if fehler:
                    return fehler
        elif aktion == "hintergrund_aus":
            aussehen.clear_hintergrund(root)
        elif aktion in ("css_ersetzen", "css_anhaengen"):
            aussehen.set_css(root, css, append=aktion == "css_anhaengen")
        elif aktion == "zuruecksetzen":
            aussehen.reset(root)
        else:
            return f"Unbekannte aktion '{aktion}'."
        notify = ctx.extra.get("on_appearance")
        if notify:
            notify()
            return "Erledigt - das App-Fenster zeigt es schon an.\n" + aussehen.describe(root)
        return "Gespeichert - sichtbar beim naechsten Start der App.\n" + aussehen.describe(root)

    @staticmethod
    def _calminium(root: Path, wert, deckkraft, unschaerfe):
        """Calminium-Wunsch des Modells robust deuten: "an"/"aus", eine Zahl (= Deckkraft), ein Objekt,
        oder nur glas_deckkraft/glas_unschaerfe (= an). Nicht genannte Werte bleiben wie bisher."""
        if isinstance(wert, dict):
            deckkraft = wert.get("deckkraft", deckkraft)
            unschaerfe = wert.get("unschaerfe", unschaerfe)
            wert = "an"
        text = str(wert).strip().lower()
        if text in ("aus", "false", "0", "off", "nein", ""):
            return False
        try:
            zahl = float(text.rstrip("%"))
            if deckkraft is None:
                deckkraft = zahl / 100 if zahl > 1 else zahl
        except ValueError:
            pass
        bisher = aussehen.load(root).get("calminium")
        basis = bisher if isinstance(bisher, dict) else aussehen.CALMINIUM_STANDARD
        return {"deckkraft": basis.get("deckkraft", 0.62) if deckkraft is None else deckkraft,
                "unschaerfe": basis.get("unschaerfe", 18) if unschaerfe is None else unschaerfe}

    @staticmethod
    def _import(root: Path, quelle: str) -> str:
        """Design aus Code/Text/Adresse pruefen und uebernehmen -> Ergebnis-Text ("Nicht ..." = Fehler)."""
        from .. import design

        quelle = str(quelle or "").strip()
        try:
            if quelle.lower().startswith(("https://", "http://")):
                neu, art, _ = design.aus_dem_web(quelle)
            else:
                neu, art = design.umwandeln(quelle)
            erg = design.anwenden(root, neu)
        except ValueError as exc:
            return f"Nicht uebernommen: {exc}"
        hinweise = erg["hinweise"]
        return (f"{art} '{erg['design'].get('name', 'ohne Namen')}' geprueft und uebernommen."
                + (" Hinweise: " + " ".join(hinweise) if hinweise else ""))

    def _set_hintergrund(self, ctx: ToolContext, root: Path, datei: str, deckkraft: float,
                         bereich: str | None = None) -> str:
        """Liest das Bild und setzt es als Hintergrund. Gibt "" zurueck (ok) oder eine Fehlermeldung."""
        if not str(datei).strip():
            return "Fuer 'hintergrund' brauche ich 'datei' - den Pfad zu einem Bild."
        p = Path(str(datei)).expanduser()
        if not p.is_absolute():
            base = getattr(ctx.permissions, "workspace_root", None)
            p = (Path(base) / p) if base else p
        try:
            daten = p.read_bytes()
        except OSError:
            return f"Das Bild finde ich nicht: {datei}"
        daten, endung = aussehen.hintergrund_vorbereiten(daten, p.suffix)
        try:
            aussehen.set_hintergrund(root, daten, endung, deckkraft, bereich=bereich)
        except ValueError as exc:
            return f"Nicht geaendert: {exc}"
        return ""


def register(registry) -> None:
    registry.register(AppAnpassenTool())
