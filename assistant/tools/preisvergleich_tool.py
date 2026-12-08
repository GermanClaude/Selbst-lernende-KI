"""Werkzeug 'preisvergleich' (Einkaeufer-Kern): Preise aus Text ziehen, eine Shop-Adresse grob auf
Serioesitaet pruefen, mehrere Angebote vergleichen.

NUR auswerten/vergleichen - kein Netzzugriff, kein Kauf. Die Serioesitaets-Einschaetzung ist eine
Heuristik (Warnsignale), KEINE Garantie - keine Haftung bei Betrug. Den Text liefert die KI selbst
(z.B. aus 'web_suche'/'web_abrufen').
"""
from __future__ import annotations

from typing import Any

from .base import Tool, ToolContext

_STUFE_WORT = {"gut": "wirkt unauffaellig", "unklar": "unklar", "vorsicht": "VORSICHT"}


class PreisvergleichTool(Tool):
    name = "preisvergleich"
    description = (
        "Einkaeufer-Helfer: Preise aus Text ziehen, Shop-Adressen grob auf Serioesitaet pruefen und "
        "Angebote vergleichen. aktion: 'preise' (alle Geldbetraege aus 'text' ziehen, guenstigster "
        "zuerst), 'finden' (aus Websuche-Treffer-'text' Angebote (Shop + Preis) ziehen UND gleich ordnen: "
        "serioeser + guenstiger zuerst - der beste Weg nach einer 'web_suche'), 'pruefen' (eine Shop-'url' "
        "auf Warnsignale ansehen), 'vergleichen' ('angebote' = Liste aus {name?, url?, preis, waehrung?} "
        "ordnen). NUR auswerten - kein Netzzugriff, kein Kauf, keine Garantie (die Websuche machst du mit "
        "'web_suche' und gibst die Treffer hier als 'text')."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["preise", "finden", "pruefen", "vergleichen"]},
            "text": {"type": "string",
                     "description": "Bei 'preise'/'finden': der Text (Preise bzw. Websuche-Treffer)."},
            "url": {"type": "string", "description": "Bei 'pruefen': die Shop-Adresse (z.B. shop.example.de)."},
            "angebote": {
                "type": "array",
                "description": "Bei 'vergleichen': die Angebote.",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "url": {"type": "string"},
                        "preis": {"type": "number"},
                        "waehrung": {"type": "string"},
                    },
                    "required": ["preis"],
                },
            },
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, text: str = "", url: str = "",
            angebote: list[dict[str, Any]] | None = None) -> str:
        from .. import preisvergleich as P

        if aktion == "preise":
            treffer = P.preise_finden(text or "")
            if not treffer:
                return "Keine Preise mit Waehrung gefunden (ein Betrag ohne €/$/EUR ... wird uebergangen)."
            zeilen = [f"- {e['preis']:.2f} {e['waehrung']}".rstrip() + f"  („{e['roh']}“)" for e in treffer]
            return f"Gefundene Preise (guenstigster zuerst, {len(treffer)}):\n" + "\n".join(zeilen)

        if aktion == "finden":
            angebote = P.angebote_aus_text(text or "")
            if not angebote:
                return ("Keine Angebote (Shop + Preis) im Text gefunden. Gib die Treffer einer 'web_suche' "
                        "mit Preisen und Shop-Adressen als 'text'.")
            rang = P.vergleichen(angebote)
            zeilen = []
            for e in rang:
                preis = f"{e['preis']:.2f} {e['waehrung']}".rstrip() if e["preis"] is not None else "kein Preis"
                stern = " ← Vorschlag" if e.get("empfehlung") else ""
                wer = e["name"] or e["url"] or "?"
                zeilen.append(f"- {preis} | {wer} | {_STUFE_WORT.get(e['vertrauen'], e['vertrauen'])}{stern}")
            return ("Gefundene Angebote (serioeser + guenstiger zuerst):\n" + "\n".join(zeilen)
                    + "\nHeuristik anhand von Preis und Adress-Warnsignalen - keine Garantie, keine Haftung "
                    "bei Betrug. Pruefe Shop (Impressum/Bewertungen) und kaufe selbst.")

        if aktion == "pruefen":
            if not (url or "").strip():
                return "Bitte eine Shop-Adresse angeben (url)."
            e = P.shop_vertrauen(url)
            kopf = f"{e['domain'] or url}: {_STUFE_WORT.get(e['stufe'], e['stufe'])}"
            gruende = "\n".join(f"  - {g}" for g in e["gruende"])
            return (f"{kopf}\n{gruende}\nNur eine grobe Einschaetzung der Adresse - keine Garantie. "
                    "Pruefe Impressum, Bewertungen und Zahlungsweg selbst.")

        if aktion == "vergleichen":
            rang = P.vergleichen(angebote or [])
            if not rang:
                return "Keine Angebote zum Vergleichen (angebote = Liste aus {preis, url?, name?, waehrung?})."
            zeilen = []
            for e in rang:
                preis = f"{e['preis']:.2f} {e['waehrung']}".rstrip() if e["preis"] is not None else "kein Preis"
                stern = " ← Vorschlag" if e.get("empfehlung") else ""
                wer = e["name"] or e["url"] or "?"
                zeilen.append(f"- {preis} | {wer} | {_STUFE_WORT.get(e['vertrauen'], e['vertrauen'])}{stern}")
            return ("Vergleich (serioeser + guenstiger zuerst):\n" + "\n".join(zeilen)
                    + "\nNur ein Vorschlag anhand von Preis und Adress-Warnsignalen - keine Garantie, "
                    "keine Haftung bei Betrug. Entscheiden und kaufen tust du selbst.")

        return "Unbekannte Aktion (preise, pruefen, vergleichen)."


def register(registry) -> None:
    registry.register(PreisvergleichTool())
