"""Werkzeug 'rechnung_lesen': eine Rechnung lesen und die wichtigen Felder herausziehen.

Zahlt NICHTS und stoesst keine Zahlung an - es fasst die Rechnung nur zusammen (Betrag, faellig am,
IBAN, Verwendungszweck ...). Eine Ueberweisung macht und bestaetigt der Mensch selbst (Owner-Wunsch:
jede Zahlung einzeln bestaetigt, keine Auto-Zahlung).

Auf Wunsch kann es zusaetzlich an die Faelligkeit ERINNERN: dann legt es eine Notiz im Zeitplan an
(erinnern=true, nur wenn der Mensch das moechte - mit Rueckfrage). Das ist nur eine Erinnerung; es
wird weiterhin nichts gezahlt.

Den Rechnungstext liefert die KI selbst (z.B. per Bilderkennung 'sehen' aus einem Foto erkannt) als
'text' - oder einen Pfad zu einer .pdf- bzw. .txt-Datei: Text-PDFs liest das Werkzeug selbst
(assistant/pdf_text.py, ohne Zusatz-Bibliothek); bei Scans ohne Text verweist es auf 'sehen'.
"""
from __future__ import annotations

from pathlib import Path

from .base import Tool, ToolContext

_MAX = 200_000   # so viel Text lesen wir hoechstens aus einer Datei


class RechnungLesenTool(Tool):
    name = "rechnung_lesen"
    description = (
        "Liest eine Rechnung und zieht die wichtigen Felder heraus: Betrag + Waehrung, faellig am, "
        "Rechnungsnummer/-datum, IBAN/BIC, Verwendungszweck. Es wird NICHTS gezahlt; eine Ueberweisung "
        "bestaetigt/macht der Mensch immer selbst. Gib den Rechnungstext als 'text' ODER einen Pfad zu einer "
        "PDF- oder .txt-Datei als 'datei' - Text-PDFs (aus Rechnungsprogrammen) liest das Werkzeug selbst. "
        "Bilder und gescannte PDFs ohne Text: Text vorher mit 'sehen' erkennen und als 'text' geben. Will dein Mensch an die Faelligkeit erinnert werden, setze "
        "erinnern=true (legt eine Notiz im Zeitplan an, optional 'tage_vorher' davor und 'uhrzeit'); das "
        "ist nur eine Erinnerung - es wird trotzdem nichts gezahlt."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "text": {"type": "string", "description": "Der Rechnungstext (bevorzugt)."},
            "datei": {"type": "string", "description": "Alternativ: Pfad zu einer .pdf- oder .txt-Datei mit der Rechnung."},
            "erinnern": {"type": "boolean",
                         "description": "Nur wenn dein Mensch es moechte: an die Faelligkeit erinnern "
                                        "(legt eine Zeitplan-Notiz an). Standard: nein."},
            "tage_vorher": {"type": "integer",
                            "description": "Mit erinnern: so viele Tage VOR der Faelligkeit erinnern (0 = am Tag)."},
            "uhrzeit": {"type": "string", "description": "Mit erinnern: Uhrzeit, z.B. '09:00' (Standard 09:00)."},
        },
        "required": [],
    }

    def run(self, ctx: ToolContext, text: str = "", datei: str = "", erinnern: bool = False,
            tage_vorher: int = 0, uhrzeit: str = "09:00") -> str:
        from .. import rechnung_lesen as R

        inhalt = text or ""
        quelle_pdf = ""
        if not inhalt.strip() and datei:
            endung = Path(datei).suffix.lower()
            if endung in (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp"):
                return (f"'{Path(datei).name}' ist ein Bild ({endung[1:].upper()}) - das kann ich hier nicht direkt "
                        "lesen. Erkenne den Text zuerst (z.B. mit dem Werkzeug 'sehen') und gib ihn mir als 'text'.")
            try:
                if ctx.permissions is not None:
                    p = ctx.permissions.resolve_path(datei, must_exist=True)
                else:
                    p = Path(datei)
                    if not p.exists():
                        raise FileNotFoundError(datei)
            except FileNotFoundError:
                return f"Die Datei finde ich nicht: {datei}"
            if endung == ".pdf":
                from .. import pdf_text
                try:
                    inhalt = pdf_text.text_aus_pdf(p.read_bytes())
                except pdf_text.PdfFehler as exc:
                    return f"'{p.name}': {exc} Erkenne den Text sonst mit 'sehen' und gib ihn als 'text'."
                except OSError as exc:
                    return f"Konnte '{p.name}' nicht lesen: {exc}"
                if not inhalt.strip():
                    return (f"In '{p.name}' steht kein lesbarer Text - vermutlich ein Scan (nur ein Bild). Erkenne den "
                            "Text mit dem Werkzeug 'sehen' und gib ihn mir als 'text'.")
                quelle_pdf = p.name
            else:
                try:
                    inhalt = p.read_text(encoding="utf-8", errors="replace")[:_MAX]
                except OSError as exc:
                    return f"Konnte '{datei}' nicht lesen: {exc}"

        if not inhalt.strip():
            return ("Kein Rechnungstext da. Gib den Text als 'text' an (z.B. per 'sehen' aus einem Bild "
                    "erkannt) oder eine .txt-Datei als 'datei'.")

        daten = R.lesen(inhalt)
        bericht = R.zusammenfassung(daten)
        if quelle_pdf:
            bericht = f"(Text aus dem PDF '{quelle_pdf}' gelesen.)\n" + bericht

        if not erinnern:
            # Nur lesen (wie bisher). Wenn eine Faelligkeit da ist, auf die Erinnerung HINWEISEN.
            if daten.get("faellig_am"):
                bericht += ("\n\nTipp: Ich kann dich an die Faelligkeit erinnern - sag z.B. "
                            "'erinnere mich 3 Tage vorher'.")
            return bericht

        # Erinnern: nur eine Notiz im Zeitplan - es wird weiterhin NICHTS gezahlt.
        vorschlag = R.erinnerung_vorschlag(daten, tage_vorher=tage_vorher, uhrzeit=uhrzeit)
        if not vorschlag:
            return bericht + "\n\nErinnern geht nicht: In der Rechnung habe ich kein Faelligkeitsdatum gefunden."
        root = (ctx.extra or {}).get("app_root")
        if root is None:
            return bericht + "\n\nErinnern geht hier nicht (kein Datenordner)."
        from .. import zeitplan as Z
        from ..permissions import Risk

        try:
            ziel = Z.zeit_verstehen(vorschlag["wann"])
        except Z.ZeitplanFehler as exc:
            return bericht + (f"\n\nErinnern ging nicht: {exc} (Jetzt ist {Z.jetzt():%d.%m.%Y %H:%M}. "
                              "Liegt die Faelligkeit vielleicht schon in der Vergangenheit?)")
        # Nachfragen: eine geplante Aufgabe laeuft spaeter ohne Aufsicht - genau wie beim Zeitplan-Werkzeug.
        if ctx.permissions is not None:
            ctx.permissions.require(Risk.MODERATE,
                                    f"An Rechnung erinnern: {ziel:%d.%m. %H:%M} - {vorschlag['auftrag'][:120]}")
        try:
            e = Z.planen(root, vorschlag["wann"], vorschlag["auftrag"])
        except Z.ZeitplanFehler as exc:
            return bericht + f"\n\nErinnern ging nicht: {exc}"
        return bericht + (f"\n\nErinnerung geplant [{e['id']}]: {e['wann']} - ich melde mich dann. "
                          "(Nur eine Erinnerung - gezahlt wird nichts; die Ueberweisung machst du selbst.)")


def register(registry) -> None:
    registry.register(RechnungLesenTool())
