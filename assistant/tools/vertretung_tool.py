"""Werkzeug 'vertretung': Nova antwortet im EIGENEN Telegram deines Menschen einer bestimmten Person laufend
fuer ihn ("antworte Lara fuer mich - 10 Nachrichten / 1 Stunde / bis ich Stopp sage").

Die eigentliche Arbeit macht der Waechter im Hintergrund (assistant/vertretung.py): Antworten schreibt dort ein
Modell OHNE Werkzeuge, gesendet wird nur nach fester Pruefung. Dieses Werkzeug startet, stoppt und zeigt den
Stand. Der Start wird IMMER ausdruecklich bestaetigt (auch bei Vollzugriff) - die Rueckfrage zeigt, WEM genau
geantwortet wird (ein Name kann mehrdeutig sein) und mit welchen Grenzen.
"""
from __future__ import annotations

from .. import vertretung
from ..permissions import Risk
from .base import Tool, ToolContext


class VertretungTool(Tool):
    name = "vertretung"
    description = (
        "Antwort-Vertretung im EIGENEN Telegram-Konto deines Menschen: du antwortest einer bestimmten Person laufend "
        "fuer ihn - im Hintergrund, bis eine Grenze erreicht ist oder er stoppt. Nur wenn ER es ausdruecklich will "
        "('antworte Lara fuer mich', 'schreib ihr die naechste Stunde fuer mich'). aktion 'starten' (chat = Name, "
        "@username oder ID; anweisung = was/wie geantwortet werden soll; max_antworten und minuten als Grenzen, "
        "beide 0 = bis Stopp), 'stoppen' (chat; leer = alle), 'status'. Er bestaetigt den Start selbst. Die "
        "einzelnen Antworten schreibst NICHT du ueber telegram_konto - das erledigt die Vertretung."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["starten", "stoppen", "status"]},
            "chat": {"type": "string"},
            "anweisung": {"type": "string"},
            "max_antworten": {"type": "integer"},
            "minuten": {"type": "integer"},
            "kennzeichnen": {"type": "boolean"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, chat: str = "", anweisung: str = "",
            max_antworten: int = vertretung.STANDARD_MAX_ANTWORTEN, minuten: int = vertretung.STANDARD_MINUTEN,
            kennzeichnen: bool = True) -> str:
        api = ctx.extra.get("vertretung_api") if isinstance(ctx.extra, dict) else None
        if not api:
            return "Die Antwort-Vertretung laeuft nur in der App (sie arbeitet dort im Hintergrund weiter)."
        aktion = (aktion or "").strip().lower()
        if aktion == "status":
            return api["status"]()
        if aktion == "stoppen":
            namen = api["stoppen"](chat or "")
            return ("Vertretung beendet fuer: " + ", ".join(namen)) if namen else "Es lief keine passende Vertretung."
        if aktion != "starten":
            return "Unbekannte Aktion. Moeglich: starten, stoppen, status."
        problem = api["bereit"]()
        if problem:
            return problem
        if not (chat or "").strip():
            return "Wem soll ich antworten? (chat = Name, @username oder ID - aktion 'chats' bei telegram_konto zeigt sie)"
        pm = ctx.permissions
        if getattr(pm, "away", False):
            return "Im AFK-Modus starte ich keine Vertretung - das muss dein Mensch selbst bestaetigen."
        try:
            chat_id, name = api["vorschau"](chat)
        except Exception as exc:  # noqa: BLE001 - z.B. Gruppe/Bot/nicht gefunden: ehrlich melden
            return f"Telegram-Konto: {exc}"
        frage = vertretung.start_frage(name, chat_id, anweisung, max_antworten, minuten, kennzeichnen)
        frage_fn = getattr(pm, "confirm_fn", None)
        try:
            ja = callable(frage_fn) and bool(frage_fn(frage, Risk.DANGEROUS))
        except Exception:  # noqa: BLE001 - Rueckfrage ging schief -> nicht starten
            ja = False
        if not ja:
            return "Nicht gestartet - dein Mensch hat nicht zugestimmt."
        v = api["starten"](chat_id=chat_id, name=name, anweisung=anweisung, max_antworten=max_antworten,
                           minuten=minuten, kennzeichnen=kennzeichnen)
        return (f"Vertretung fuer {v.name} laeuft ({vertretung.grenzen_text(v)}). Neue Nachrichten von {v.name} "
                f"beantworte ich ab jetzt im Hintergrund; schreibt dein Mensch selbst in den Chat, pausiere ich. "
                f"Stoppen: aktion 'stoppen'.")


def register(registry) -> None:
    registry.register(VertretungTool())
