"""Werkzeug 'rechnung_lesen': eine Rechnung lesen und die wichtigen Felder herausziehen.

NUR lesen. Dieses Werkzeug zahlt NICHTS und stoesst keine Zahlung an - es fasst die Rechnung
nur zusammen (Betrag, faellig am, IBAN, Verwendungszweck ...). Eine Ueberweisung macht und
bestaetigt der Mensch selbst (Owner-Wunsch: jede Zahlung einzeln bestaetigt, keine Auto-Zahlung).

Den Rechnungstext liefert die KI selbst: aus einem PDF gelesen oder per Bilderkennung ('sehen')
aus einem Foto erkannt und hier als 'text' uebergeben. Alternativ ein Pfad zu einer .txt-Datei.
"""
from __future__ import annotations

from pathlib import Path

from .base import Tool, ToolContext

_MAX = 200_000   # so viel Text lesen wir hoechstens aus einer Datei


class RechnungLesenTool(Tool):
    name = "rechnung_lesen"
    description = (
        "Liest eine Rechnung und zieht die wichtigen Felder heraus: Betrag + Waehrung, faellig am, "
        "Rechnungsnummer/-datum, IBAN/BIC, Verwendungszweck. NUR lesen - es wird NICHTS gezahlt; eine "
        "Ueberweisung bestaetigt/macht der Mensch immer selbst. Gib den Rechnungstext als 'text' (z.B. was "
        "du aus einem PDF gelesen oder per 'sehen' aus einem Bild erkannt hast) ODER einen Pfad zu einer "
        ".txt-Datei als 'datei'. PDF/Bild kann dieses Werkzeug nicht selbst oeffnen - erkenne den Text "
        "vorher (z.B. mit 'sehen') und gib ihn als 'text'."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "text": {"type": "string", "description": "Der Rechnungstext (bevorzugt)."},
            "datei": {"type": "string", "description": "Alternativ: Pfad zu einer .txt-Datei mit der Rechnung."},
        },
        "required": [],
    }

    def run(self, ctx: ToolContext, text: str = "", datei: str = "") -> str:
        from .. import rechnung_lesen as R

        inhalt = text or ""
        if not inhalt.strip() and datei:
            p = Path(datei)
            endung = p.suffix.lower()
            if endung in (".pdf", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp"):
                return (f"'{p.name}' ist ein {endung[1:].upper()} - das kann ich hier nicht direkt lesen. "
                        "Erkenne den Text zuerst (z.B. mit dem Werkzeug 'sehen' aus dem Bild/Scan) und gib "
                        "ihn mir dann als 'text'.")
            try:
                inhalt = p.read_text(encoding="utf-8", errors="replace")[:_MAX]
            except OSError as exc:
                return f"Konnte '{datei}' nicht lesen: {exc}"

        if not inhalt.strip():
            return ("Kein Rechnungstext da. Gib den Text als 'text' an (z.B. per 'sehen' aus einem Bild "
                    "erkannt) oder eine .txt-Datei als 'datei'.")

        daten = R.lesen(inhalt)
        return R.zusammenfassung(daten)


def register(registry) -> None:
    registry.register(RechnungLesenTool())
