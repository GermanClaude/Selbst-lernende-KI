"""Werkzeug 'scam_pruefen' (Sicherheitsbeauftragter): eine Nachricht grob auf Betrug/Phishing ansehen.

NUR warnen - aendert nichts, ruft nichts im Netz ab, klickt/antwortet nichts. Heuristik (bekannte
Maschen), KEINE Garantie. Den Text (Mail/SMS/DM/Chat) liefert die KI selbst (z.B. aus dem Postfach
oder was der Nutzer einfuegt).
"""
from __future__ import annotations

from .base import Tool, ToolContext

_KOPF = {
    "ok": "Unauffaellig (keine Garantie)",
    "verdaechtig": "VERDAECHTIG - vorsichtig sein",
    "warnung": "WARNUNG - sieht nach Betrug/Phishing aus",
}


class ScamPruefenTool(Tool):
    name = "scam_pruefen"
    description = (
        "Sicherheitsbeauftragter: eine Nachricht (E-Mail/SMS/DM/Chat) grob auf Betrugs- und "
        "Phishing-Maschen pruefen - Zeitdruck/Drohung, Abfrage von Passwort/Code/Zahlungsdaten, "
        "Gutschein-/Krypto-Zahlung, Gewinn-/Erbe-Masche, gefaelschte Absender und auffaellige Links "
        "(auch Kurz-URLs/IP-Adressen). Gib den Nachrichtentext als 'text'. NUR warnen - nichts wird "
        "angeklickt, geoeffnet oder beantwortet; es ist eine Einschaetzung, KEINE Garantie."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "text": {"type": "string",
                     "description": "Der Nachrichtentext (E-Mail/SMS/Chat), der geprueft werden soll."},
        },
        "required": ["text"],
    }

    def run(self, ctx: ToolContext, text: str = "") -> str:
        from .. import scam_warnung

        if not (text or "").strip():
            return "Bitte den Nachrichtentext angeben (text)."
        e = scam_warnung.pruefe(text)
        zeilen = [f"{_KOPF.get(e['stufe'], e['stufe'])}  (Signale: {e['punkte']})"]
        if e["signale"]:
            zeilen.append("Aufgefallen:")
            zeilen += [f"  - {s['erklaerung']}" for s in e["signale"]]
        if e["links"]:
            zeilen.append("Links:")
            for link in e["links"]:
                wort = {"gut": "wirkt unauffaellig", "unklar": "unklar", "vorsicht": "VORSICHT"}.get(
                    link["stufe"], link["stufe"])
                zeilen.append(f"  - {link['domain']}: {wort}")
        if e["tipps"]:
            zeilen.append("Tipps:")
            zeilen += [f"  - {t}" for t in e["tipps"]]
        zeilen.append(e["rat"])
        return "\n".join(zeilen)


def register(registry) -> None:
    registry.register(ScamPruefenTool())
