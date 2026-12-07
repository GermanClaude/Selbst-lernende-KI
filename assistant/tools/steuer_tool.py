"""Werkzeug 'steuer': Mehrwertsteuer/Umsatzsteuer vieler Laender ausrechnen (Richtwerte).

NUR rechnen - kein Datei-/Netzzugriff, keine Zahlung. Praktisch fuer Angebote/Preise (auch fuer die
geplante Verkaufs-/Website-Seite). Die Saetze sind Richtwerte und koennen sich aendern.
"""
from __future__ import annotations

from .base import Tool, ToolContext


class SteuerTool(Tool):
    name = "steuer"
    description = (
        "Rechnet Mehrwertsteuer/Umsatzsteuer fuer viele Laender (Richtwerte, ohne Gewaehr). "
        "aktion: 'satz' (Satz eines Landes nennen; land, art 'standard'/'ermaessigt'), 'brutto' (aus netto "
        "den Bruttopreis + MwSt; betrag, land, art), 'netto' (aus brutto den Nettopreis + enthaltene MwSt; "
        "betrag, land, art), 'laender' (alle unterstuetzten Laender). land als Code (DE, AT, US ...) oder "
        "Name (Deutschland, Austria ...). Nur Rechnen - es wird nichts gezahlt."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["satz", "brutto", "netto", "laender"]},
            "land": {"type": "string", "description": "Laender-Code (DE) oder Name (Deutschland)."},
            "betrag": {"type": "number", "description": "Bei 'brutto'/'netto': der Geldbetrag."},
            "art": {"type": "string", "enum": ["standard", "ermaessigt"],
                    "description": "Standard- oder ermaessigter Satz (Standard, wenn leer)."},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, land: str = "", betrag: float = 0.0,
            art: str = "standard") -> str:
        from .. import steuer as S

        art = art or "standard"
        if aktion == "laender":
            zeilen = [f"- {e['code']} {e['name']}: {e['standard']:g} Prozent" for e in S.laender()]
            return "Unterstuetzte Laender (Standardsatz, Richtwert):\n" + "\n".join(zeilen)

        if aktion == "satz":
            satz = S.satz_fuer(land, art)
            if satz is None:
                return (f"Fuer '{land}' habe ich keinen {art}-Satz. 'laender' zeigt die unterstuetzten "
                        "(Land als Code DE/AT/US ... oder Name).")
            return f"{land}: {satz:g} Prozent ({art}, Richtwert - amtlich kann abweichen)."

        if aktion in ("brutto", "netto"):
            erg = S.brutto(betrag, land, art) if aktion == "brutto" else S.netto_aus_brutto(betrag, land, art)
            if not erg.get("ok"):
                return erg.get("error", "Ging nicht.")
            hinweis = f" Hinweis: {erg['hinweis']}." if erg.get("hinweis") else ""
            return (f"{erg['land']} ({erg['code']}), {erg['satz']:g} Prozent {art}:\n"
                    f"netto {erg['netto']:.2f} + MwSt {erg['mwst']:.2f} = brutto {erg['brutto']:.2f}."
                    f"{hinweis} (Richtwert - fuer eine echte Rechnung gilt der amtliche Satz.)")

        return "Unbekannte Aktion (satz, brutto, netto, laender)."


def register(registry) -> None:
    registry.register(SteuerTool())
