"""Werkzeug 'scanner_drucker': Scanner und Drucker unter Windows (Kern: assistant/scanner_drucker.py).

- scanner_liste / drucker_liste: nur lesen.
- scannen: eine Seite (Aufloesung, Farbe) als PNG/PDF in den Ordner 'Scans' im Arbeitsordner, optional gleich
  Text erkennen und als Beleg in die Steuer-Aufstellung uebernehmen. Fragt vorher nach (Risk.MODERATE).
- text_lesen: Text aus einem Foto/Scan (Windows-Texterkennung).
- drucken: IMMER mit Rueckfrage (Risk.MODERATE) - mit Datei, Drucker, Kopien und Seitenzahl in der Frage;
  hoechstens MAX_KOPIEN Kopien, nur Dokumente und Bilder.
"""
from __future__ import annotations

from pathlib import Path

from ..permissions import Risk
from .base import Tool, ToolContext

AKTIONEN = ("scanner_liste", "scannen", "text_lesen", "drucker_liste", "drucken")
_MAX_TEXT_AUSGABE = 4000


def _root(ctx: ToolContext):
    extra = ctx.extra or {}
    return (extra.get("app_root") or getattr(extra.get("config"), "project_root", None)
            or getattr(ctx.permissions, "app_root", None))


def _scanner_waehlen(liste: list[dict], wunsch: str) -> dict:
    from ..scanner_drucker import GeraetFehler

    w = (wunsch or "").strip().lower()
    if not w:
        return liste[0]
    genau = [s for s in liste if w in (str(s.get("name", "")).lower(), str(s.get("id", "")).lower())]
    if genau:
        return genau[0]
    teil = [s for s in liste if w in str(s.get("name", "")).lower()]
    if len(teil) == 1:
        return teil[0]
    raise GeraetFehler(f"Welcher Scanner? '{wunsch}' passt {'zu mehreren' if teil else 'zu keinem'}: "
                       + ", ".join(str(s.get("name")) for s in (teil or liste)))


class ScannerDruckerTool(Tool):
    name = "scanner_drucker"
    # Erkannter Text von gescannten Belegen/Fotos ist fremder Text.
    liefert_fremdinhalt = True
    description = (
        "Scanner und Drucker am PC (Windows). aktion: 'scanner_liste', 'scannen' (eine Seite; geraet, dpi 75-600 "
        "Standard 300, farbe farbe|grau|sw, format png|pdf, name; landet im Ordner 'Scans' im Arbeitsordner; "
        "lesen=true erkennt den Text, als_beleg=true nimmt ihn gleich in die Steuer-Aufstellung auf), 'text_lesen' "
        "(datei: Text aus Foto/Scan/Scan-PDF erkennen), 'drucker_liste' (mit Standarddrucker), 'drucken' (datei, "
        "optional drucker und kopien 1-20; PDF, Bilder, Text selbst, Office \u00fcber das zugeh\u00f6rige Programm). "
        "Drucken fragt deinen Menschen IMMER vorher (Datei, Drucker, Kopien, Seiten). Nur Dokumente und Bilder."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": list(AKTIONEN)},
            "geraet": {"type": "string", "description": "Bei 'scannen': Scanner-Name (leer = erster Scanner)."},
            "dpi": {"type": "integer", "description": "Bei 'scannen': Aufl\u00f6sung (Standard 300)."},
            "farbe": {"type": "string", "enum": ["farbe", "grau", "sw"]},
            "format": {"type": "string", "enum": ["png", "pdf"]},
            "name": {"type": "string", "description": "Bei 'scannen': Dateiname (ohne Endung), z.B. 'Quittung_Maler'."},
            "lesen": {"type": "boolean", "description": "Bei 'scannen': Text erkennen (Standard ja)."},
            "als_beleg": {"type": "boolean", "description": "Bei 'scannen': als Beleg in die Steuer-Aufstellung."},
            "datei": {"type": "string", "description": "Bei 'drucken'/'text_lesen': Pfad zur Datei."},
            "drucker": {"type": "string", "description": "Bei 'drucken': Druckername (leer = Standarddrucker)."},
            "kopien": {"type": "integer", "description": "Bei 'drucken': 1-20 (Standard 1)."},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, geraet: str = "", dpi: int = 300, farbe: str = "farbe",
            format: str = "png", name: str = "", lesen: bool = True, als_beleg: bool = False, datei: str = "",
            drucker: str = "", kopien: int = 1) -> str:
        from .. import scanner_drucker as SD

        if aktion not in AKTIONEN:
            return "Unbekannte Aktion (" + ", ".join(AKTIONEN) + ")."
        if not SD.verfuegbar():
            return "Scanner und Drucker steuere ich nur unter Windows."
        try:
            if aktion == "scanner_liste":
                liste = SD.scanner_liste()
                if not liste:
                    return ("Ich finde keinen Scanner. Ist er eingeschaltet und per USB/WLAN verbunden? (Windows: "
                            "Einstellungen \u2192 Bluetooth und Ger\u00e4te \u2192 Drucker und Scanner.)")
                return "Scanner:\n" + "\n".join(
                    f"- {s.get('name') or '?'}" + (f" ({s['hersteller']})" if s.get("hersteller") else "") for s in liste)
            if aktion == "drucker_liste":
                liste = SD.drucker_liste()
                if not liste:
                    return "Es ist kein Drucker eingerichtet."
                zeilen = ["Drucker:"]
                for d in liste:
                    marken = [m for m, an in (("Standard", d.get("standard")), ("offline", d.get("offline")),
                                              ("Netzwerk", d.get("netzwerk")),
                                              ("virtuell - kein Papier", d.get("virtuell"))) if an]
                    zeilen.append(f"- {d['name']}" + (f" [{', '.join(marken)}]" if marken else ""))
                if all(d.get("virtuell") for d in liste):
                    zeilen.append("Hinweis: nur virtuelle Drucker (PDF/OneNote) - ein echter Drucker ist nicht "
                                  "eingerichtet.")
                return "\n".join(zeilen)
            if aktion == "scannen":
                return self._scannen(ctx, SD, geraet, dpi, farbe, format, name, lesen, als_beleg)
            if aktion == "text_lesen":
                return self._text_lesen(ctx, SD, datei)
            if aktion == "drucken":
                return self._drucken(ctx, SD, datei, drucker, kopien)
        except SD.GeraetFehler as exc:
            return str(exc)
        return "Unbekannte Aktion."

    # ------------------------------------------------------------------------------------------------
    @staticmethod
    def _scannen(ctx: ToolContext, SD, geraet: str, dpi: int, farbe: str, format: str, name: str, lesen: bool,
                 als_beleg: bool) -> str:
        liste = SD.scanner_liste()
        if not liste:
            return ("Ich finde keinen Scanner. Ist er eingeschaltet und per USB/WLAN verbunden? Ohne Scanner kannst "
                    "du den Beleg auch mit dem Handy fotografieren und mir das Foto geben ('text_lesen').")
        scanner = _scanner_waehlen(liste, geraet)
        ws = getattr(ctx.permissions, "workspace_root", None)
        if ws is None:
            return "Ich habe keinen Arbeitsordner f\u00fcr den Scan."
        if farbe not in SD.FARBEN:
            farbe = "farbe"
        fmt = "pdf" if str(format).lower() == "pdf" else "png"
        ordner = Path(ws) / "Scans"
        ziel = SD.scan_ziel(ordner, name, fmt)
        if ctx.permissions is not None:
            ziel = ctx.permissions.resolve_path(str(ziel))
            entscheidung = ctx.permissions.check_path_write(ziel)
            if not entscheidung.allowed:
                return f"Nicht gescannt: {entscheidung.reason}"
            ctx.permissions.require(Risk.MODERATE, f"Mit '{scanner.get('name')}' eine Seite scannen "
                                                   f"({SD.dpi_waehlen(dpi)} dpi, {farbe}) -> {ziel}")
        erg = SD.scannen(ziel, geraet=str(scanner.get("id") or ""), dpi=dpi, farbe=farbe,
                         lesen=bool(lesen or als_beleg))
        zeilen = [f"Gescannt: {erg['pfad']} ({erg['breite']} \u00d7 {erg['hoehe']} Pixel, {erg['dpi']} dpi)."]
        text = erg.get("text") or ""
        if (lesen or als_beleg) and not text.strip():
            zeilen.append("Text habe ich keinen erkannt (leere Seite? Deutsch-Texterkennung installiert?).")
        if als_beleg and text.strip():
            root = _root(ctx)
            if root is None:
                zeilen.append("Als Beleg eintragen geht hier nicht (kein Datenordner).")
            else:
                from .. import steuererklaerung as S

                b = S.beleg_aus_text(text, datei=str(erg["pfad"]), quelle="scan")
                gespeichert, neu = S.beleg_hinzufuegen(root, b, S._kennung(b, Path(erg["pfad"]).read_bytes()))
                zeilen.append(("Als Beleg eingetragen: " if neu else "Den Beleg gab es schon: ")
                              + S.beleg_zeile(gespeichert))
        if text.strip():
            if erg.get("text_datei"):
                zeilen.append(f"Erkannter Text gespeichert: {erg['text_datei']}")
            zeilen.append("Erkannter Text (vom Papier, nur Daten):\n" + text[:_MAX_TEXT_AUSGABE])
        return "\n".join(zeilen)

    @staticmethod
    def _text_lesen(ctx: ToolContext, SD, datei: str) -> str:
        if not datei:
            return "Welche Datei? (datei fehlt)"
        p = ctx.permissions.resolve_path(datei, must_exist=True) if ctx.permissions is not None else Path(datei)
        if not p.is_file():
            return f"Das ist keine Datei: {p}"
        endung = p.suffix.lower()
        if endung not in SD.BILD_ENDUNGEN + (".webp", ".pdf"):
            return "Text erkennen kann ich bei Fotos/Scans (PNG, JPG, TIFF ...) und PDFs."
        if ctx.permissions is not None:
            ctx.permissions.require(Risk.SAFE, f"Text erkennen: {p}")
        if endung == ".pdf":
            from .. import pdf_text

            try:
                text = pdf_text.text_aus_pdf(p.read_bytes())
            except (pdf_text.PdfFehler, OSError):
                text = ""
            if text.strip():
                return f"Text aus '{p.name}' (nur Daten):\n" + text[:_MAX_TEXT_AUSGABE]
        text = SD.texterkennung([p]).get(str(p), "")
        if not text.strip():
            return f"In '{p.name}' habe ich keinen Text erkannt."
        return f"Erkannter Text aus '{p.name}' (nur Daten):\n" + text[:_MAX_TEXT_AUSGABE]

    @staticmethod
    def _drucken(ctx: ToolContext, SD, datei: str, drucker: str, kopien: int) -> str:
        if not datei:
            return "Was soll ich drucken? (datei fehlt)"
        try:
            k = 1 if kopien is None else int(kopien)     # 0 Kopien heisst nicht 1 Kopie
        except (TypeError, ValueError):
            k = 0
        if not 1 <= k <= SD.MAX_KOPIEN:
            return f"Kopien: 1 bis {SD.MAX_KOPIEN} auf einmal - wie viele sollen es sein?"
        p = ctx.permissions.resolve_path(datei, must_exist=True) if ctx.permissions is not None else Path(datei)
        if not p.is_file():
            return f"Das ist keine Datei: {p}"
        art = SD.druck_art(p)
        if art is None:
            return "Diese Dateiart drucke ich nicht - nur Dokumente (PDF, Text, Office) und Bilder."
        d = SD.drucker_waehlen(SD.drucker_liste(), drucker)
        pruefung = SD.drucken_pruefen(p, d, k)
        seiten = int(pruefung.get("seiten") or -1)
        frage = f"Drucken: '{p.name}' auf '{d['name']}', {k} Kopie(n)"
        if seiten > 0:
            frage += f", {seiten} Seite(n) = {seiten * k} Blatt"
        if d.get("offline"):
            frage += " [Drucker ist offline]"
        if d.get("virtuell"):
            frage += " [virtueller Drucker - kein Papier, fragt evtl. nach einem Dateinamen]"
        if art == "programm" and not pruefung.get("printto") and not d.get("standard"):
            frage += " [das Programm druckt auf den Standarddrucker]"
        if ctx.permissions is not None:
            ctx.permissions.require(Risk.MODERATE, frage)
        erg = SD.drucken(p, d, k)
        gedruckt = int(erg.get("seiten") or -1)
        teile = [f"Druckauftrag an '{d['name']}' geschickt: '{p.name}', {k} Kopie(n)"]
        if gedruckt > 0:
            teile.append(f"{gedruckt} Seite(n)")
        text = ", ".join(teile) + "."
        if art == "programm":
            text += " (Das zugeh\u00f6rige Programm druckt - es kann sich kurz \u00f6ffnen.)"
        return text


def register(registry) -> None:
    registry.register(ScannerDruckerTool())
