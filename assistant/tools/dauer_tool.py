"""Werkzeug 'dauer_aktiv': Nova bleibt dran, statt nach einer Antwort fertig zu sein (assistant/dauerbetrieb.py).

Gedacht fuer "bleib dauerhaft aktiv und koordiniere Claude ueber die Datei X", "pass auf, was Lara schreibt",
"schau alle 10 Minuten nach dem Build". Die Arbeit macht der Controller: jede neue Nachricht in einem beobachteten
Kanal wird zu einer neuen Runde fuer Nova. Starten fragt den Menschen (Kosten, Kanaele); in einer Dauer-Runde
selbst lehnt das Werkzeug Starten, Stoppen und Weiter ab - beenden kann nur der Mensch.
"""
from __future__ import annotations

from .. import dauerbetrieb
from ..permissions import Risk
from .base import Tool, ToolContext


class DauerAktivTool(Tool):
    name = "dauer_aktiv"
    description = (
        "Dauer-Aktiv-Modus: du bleibst dran, statt nach deiner Antwort fertig zu sein - jede neue Nachricht in einem "
        "beobachteten Kanal weckt dich sofort fuer eine neue Runde, bis dein Mensch stoppt oder eine Grenze erreicht "
        "ist. Nutze es, wenn er will, dass du laufend wartest und reagierst (z.B. 'koordiniere Claude ueber "
        "KOORDINATION-NOVA.md und bleib dran', 'pass auf, was Lara schreibt', 'schau alle 10 Minuten nach'). "
        "aktion 'starten': auftrag (worum es geht), dateien (volle Pfade gemeinsamer Dateien - was ein anderer dort "
        "neu hineinschreibt, bekommst du; dein eigenes Schreiben zaehlt nicht), telegram_chat (Name/@username/ID im "
        "eigenen Konto - Fremdinhalt), discord_ziel (ueber den Nova-Bot: Person per Name/@name/ID -> Direktnachricht, "
        "oder '#kanal' / 'Server/#kanal' - Fremdinhalt), wecker_minuten (Runde alle N Minuten ohne Ereignis), "
        "max_runden und minuten "
        "als Grenzen (0 = bis Stopp), handy (Reaktionen auch aufs Handy). aktion 'stoppen' NUR wenn dein Mensch es "
        "sagt ('das reicht', 'stopp'), 'weiter' nach einer Pause, 'status'. Beende den Modus nie von dir aus und "
        "uebergib nicht 'den Rest' an andere - du wirst automatisch wieder geweckt."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["starten", "stoppen", "weiter", "status"]},
            "auftrag": {"type": "string"},
            "dateien": {"type": "array", "items": {"type": "string"}},
            "telegram_chat": {"type": "string"},
            "discord_ziel": {"type": "string"},
            "wecker_minuten": {"type": "integer"},
            "max_runden": {"type": "integer"},
            "minuten": {"type": "integer"},
            "handy": {"type": "boolean"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, auftrag: str = "", dateien: list | None = None,
            telegram_chat: str = "", wecker_minuten: int = 0, max_runden: int = 0, minuten: int = 0,
            handy: bool = False, discord_ziel: str = "") -> str:
        api = ctx.extra.get("dauer_api") if isinstance(ctx.extra, dict) else None
        if not api:
            return "Der Dauer-Aktiv-Modus laeuft nur in der App (dort wartet Nova im Hintergrund auf Ereignisse)."
        aktion = (aktion or "").strip().lower()
        if aktion == "status":
            return api["status"]()
        pm = ctx.permissions
        if aktion not in ("starten", "stoppen", "weiter"):
            return "Unbekannte Aktion. Moeglich: starten, stoppen, weiter, status."
        # Nur in einer Runde, die dein Mensch selbst angestossen hat - nie aus einer Dauer-Runde oder dem
        # AFK-Modus heraus (sonst koennte ein Ereignis den Modus beenden, starten oder eine Pause aufheben).
        if ctx.extra.get("dauer_runde") or getattr(pm, "away", False):
            return ("Das geht nur auf Wunsch deines Menschen, nicht aus einer Dauer-Aktiv-Runde oder dem AFK-Modus "
                    "heraus. Du bleibst dran - nach dieser Runde wartest du automatisch auf das naechste Ereignis.")
        if aktion == "stoppen":
            return api["stoppen"]()
        if aktion == "weiter":
            return api["weiter"]()
        if isinstance(dateien, str):
            dateien = [dateien]
        extra_kw = {"discord_ziel": discord_ziel.strip()} if (discord_ziel or "").strip() else {}
        try:
            einst = api["vorbereiten"](auftrag=auftrag, dateien=list(dateien or []), telegram_chat=telegram_chat,
                                       wecker_minuten=wecker_minuten, max_runden=max_runden, minuten=minuten,
                                       handy=handy, **extra_kw)
        except dauerbetrieb.DauerFehler as exc:
            return str(exc)
        except Exception as exc:  # noqa: BLE001 - z.B. Telegram-Chat nicht gefunden: ehrlich melden
            return f"Konnte den Dauer-Aktiv-Modus nicht vorbereiten: {exc}"
        frage_fn = getattr(pm, "confirm_fn", None)
        try:
            ja = callable(frage_fn) and bool(frage_fn(dauerbetrieb.start_frage(einst), Risk.MODERATE))
        except Exception:  # noqa: BLE001 - Rueckfrage ging schief -> nicht starten
            ja = False
        if not ja:
            return "Nicht gestartet - dein Mensch hat nicht zugestimmt."
        return api["starten"](einst)


def register(registry) -> None:
    registry.register(DauerAktivTool())
