"""Werkzeug "auftragsliste": Novas Strichliste fuer Auftraege (siehe assistant/auftragsliste.py)."""
from __future__ import annotations

from ..auftragsliste import AuftragFehler, Auftragsliste
from ..permissions import Risk
from .base import Tool, ToolContext


class AuftragslisteTool(Tool):
    name = "auftragsliste"
    description = (
        "Deine dauerhafte Auftragsliste mit Strichliste - sie ueberlebt Neustarts, AFK-Naechte und lange Chats. "
        "Lege JEDEN groesseren oder laengeren Auftrag hier an (aktion 'anlegen', titel + punkte = die Teilschritte), "
        "besonders wenn dein Mensch mehrere Auftraege auf einmal gibt oder ueber Nacht arbeiten laesst. Waehrend "
        "der Arbeit: 'punkt_status' (punkt = Nummer/Text, status in_arbeit|erledigt|geplant|offen), 'punkt_dazu' "
        "fuer neue Teilschritte, 'stand' (kurzer Zwischenstand in 1-2 Saetzen - geht an deinen Menschen, wenn er "
        "Zwischenstaende eingeschaltet hat), 'streichen' (punkt oder ganzer auftrag, mit grund - nur wenn er "
        "wirklich unnoetig ist), 'fertig' (Auftrag erledigt), 'liste' (alles Offene ansehen). Was dein Mensch "
        "gestrichen hat, nimmst du NIE wieder auf. auftrag = Kennung oder Titel (leer, wenn es nur einen offenen gibt)."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["anlegen", "punkt_dazu", "punkt_status", "stand", "streichen",
                                                  "fertig", "liste", "wieder_oeffnen"]},
            "auftrag": {"type": "string", "description": "Kennung oder Titel des Auftrags"},
            "titel": {"type": "string", "description": "Titel beim Anlegen"},
            "punkte": {"type": "array", "items": {"type": "string"}, "description": "Teilschritte beim Anlegen"},
            "beschreibung": {"type": "string"},
            "punkt": {"type": "string", "description": "Nummer (1, 2, ...) oder Text des Punkts"},
            "status": {"type": "string", "enum": ["offen", "in_arbeit", "erledigt", "geplant"]},
            "text": {"type": "string", "description": "Text fuer punkt_dazu oder stand"},
            "grund": {"type": "string"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, auftrag: str = "", titel: str = "", punkte: list | None = None,
            beschreibung: str = "", punkt: str = "", status: str = "", text: str = "", grund: str = "") -> str:
        liste: Auftragsliste | None = ctx.extra.get("auftragsliste")
        if liste is None:
            return "Die Auftragsliste ist hier nicht verf\u00fcgbar."
        aus_fn = ctx.extra.get("auftragsliste_aus")
        if callable(aus_fn) and aus_fn():
            return ("Dein Mensch hat die Auftragsliste ausgeschaltet (Einstellungen). Arbeite ohne sie und sag es ihm, "
                    "falls du sie brauchst.")
        ctx.permissions.require(Risk.SAFE, "Auftragsliste")
        faden = str((ctx.extra.get("faden_fn") or (lambda: ""))() or "") if callable(ctx.extra.get("faden_fn")) else ""
        try:
            if aktion == "anlegen":
                a = liste.anlegen(titel or text or auftrag, punkte or [], beschreibung,
                                  quelle=str(ctx.extra.get("quelle", "chat")), faden=faden)
                return f"Angelegt: \u201e{a['titel']}\u201c (Kennung {a['id']})\n{liste.strichliste(a)}"
            if aktion == "punkt_dazu":
                p = liste.punkt_dazu(auftrag, text or punkt, status or "offen")
                return f"Punkt aufgenommen: {p['text']}"
            if aktion == "punkt_status":
                if not status:
                    return "Bitte status angeben (in_arbeit, erledigt, geplant oder offen)."
                p = liste.punkt_setzen(auftrag, punkt, status)
                a = liste._auftrag(auftrag or "") if auftrag else None
                rest = ""
                if a is not None and a["status"] == "erledigt":
                    rest = " \u2013 damit ist der ganze Auftrag erledigt."
                return f"{p['text']}: {status}{rest}"
            if aktion == "stand":
                a = liste.stand(auftrag, text)
                return f"Zwischenstand zu \u201e{a['titel']}\u201c festgehalten."
            if aktion == "streichen":
                if punkt:
                    p = liste.punkt_setzen(auftrag, punkt, "gestrichen", von="nova", grund=grund)
                    return f"Gestrichen: {p['text']}"
                a = liste.auftrag_setzen(auftrag, "gestrichen", von="nova", grund=grund)
                return f"Auftrag gestrichen: {a['titel']}"
            if aktion == "fertig":
                a = liste.auftrag_setzen(auftrag, "erledigt", von="nova")
                offen = [p["text"] for p in a["punkte"] if p["status"] in ("offen", "in_arbeit")]
                if offen:
                    return (f"Als erledigt markiert: \u201e{a['titel']}\u201c. Achtung, diese Punkte sind noch offen "
                            f"\u2013 sag deinem Menschen, was davon fehlt: {'; '.join(offen)}")
                return f"Erledigt: \u201e{a['titel']}\u201c"
            if aktion == "wieder_oeffnen":
                a = liste.auftrag_setzen(auftrag, "offen", von="nova")
                return f"Wieder offen: {a['titel']}"
            if aktion == "liste":
                return liste.hinweis_text(max_auftraege=30) or "Keine offenen Auftr\u00e4ge."
        except AuftragFehler as exc:
            return str(exc)
        return f"Unbekannte aktion '{aktion}'."


def register(registry) -> None:
    registry.register(AuftragslisteTool())
