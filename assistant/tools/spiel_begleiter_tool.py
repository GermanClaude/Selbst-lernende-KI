"""Werkzeug 'spiel_begleiter': Nova schaut beim Spielen live mit und bietet Hilfe an (assistant/spiel_begleiter.py,
Wunschliste 12).

Der Begleiter sieht nur lokal zu (10-20 Bilder pro Sekunde, nichts wird gespeichert, keine Bilder an die KI) und
meldet sich von selbst, wenn der Mensch nicht weiterkommt - jedes Mal anders formuliert, mit Abkuehlzeit, nie mitten
in viel Action. Er greift NIE ins Spiel ein (keine Taste, keine Maus).
Einschalten ('an') nur, wenn der Mensch es ausdruecklich will - dafuer gibt es zusaetzlich die Rueckfrage.
"""
from __future__ import annotations

from ..permissions import Risk
from .base import Tool, ToolContext


def _begleiter(ctx: ToolContext):
    """Der Begleiter der App (oder eine Fabrik, die ihn beim ersten Mal baut)."""
    from ..spiel_begleiter import SpielBegleiter

    b = ctx.extra.get("spiel_begleiter")
    if b is not None and not isinstance(b, SpielBegleiter) and callable(b):
        try:
            b = b()
        except Exception:  # noqa: BLE001
            return None
    return b if isinstance(b, SpielBegleiter) else None


class SpielBegleiterTool(Tool):
    name = "spiel_begleiter"
    liefert_fremdinhalt = True   # 'status' zeigt das letzte Angebot - entstanden aus Text vom Bildschirm (wie live_sehen)
    description = (
        "Spiel-Begleiter: Nova schaut beim Spielen live mit (10-20 Bilder/s, nur lokal, nichts gespeichert, keine "
        "Bilder an die KI) und bietet VON SELBST kurz Hilfe an, wenn dein Mensch nicht weiterkommt (immer anders "
        "formuliert, hoechstens alle paar Minuten, nie mitten in viel Action). Greift NIE ins Spiel ein. "
        "aktion 'an' NUR wenn dein Mensch es ausdruecklich will (spiel = Name des Spiels, optional - noetig, wenn es "
        "im Fenster statt im Vollbild laeuft; vorlesen = Angebote laut sagen), 'aus', 'status' (zeigt auch das "
        "letzte Angebot und die erkannte Situation - nutze das, wenn er auf ein Angebot antwortet, und hilf ihm dann "
        "normal, z.B. mit web_suche), 'ruhe' (minuten: so lange keine Angebote, z.B. bei 'lass mich mal').")
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["an", "aus", "status", "ruhe"]},
            "spiel": {"type": "string", "description": "Name des Spiels (optional)"},
            "vorlesen": {"type": "boolean", "description": "Angebote laut vorlesen (Standard: an)"},
            "minuten": {"type": "integer", "description": "fuer ruhe (Standard 30)"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, spiel: str = "", vorlesen: bool | None = None,
            minuten: int = 0) -> str:
        begleiter = _begleiter(ctx)
        if begleiter is None:
            return "Den Spiel-Begleiter gibt es hier nicht (nur in der Nova-App bzw. im Terminal unter Windows)."
        aktion = str(aktion or "").strip().lower()
        if aktion == "status":
            return begleiter.status_text()
        if aktion == "aus":
            ctx.permissions.require(Risk.SAFE, "Spiel-Begleiter ausschalten")
            return begleiter.stoppen("aus")
        if aktion == "ruhe":
            ctx.permissions.require(Risk.SAFE, "Spiel-Begleiter: eine Weile keine Hilfe anbieten")
            return begleiter.ruhe(minuten or 30)
        if aktion == "an":
            session = ctx.extra.get("afk_session")
            if session is not None and not getattr(session, "ended", ""):
                return "Waehrend dein Mensch weg ist, schaltest du den Spiel-Begleiter nicht ein."
            sitzung = ctx.extra.get("spiel_sitzung")
            if sitzung is not None and getattr(sitzung, "laeuft", False):
                return ("Gerade spielst du selbst (Spielmodus) - der Spiel-Begleiter ist fuer Spiele, die dein Mensch "
                        "spielt.")
            if begleiter.aktiv:
                return begleiter.status_text()
            ctx.permissions.require(
                Risk.MODERATE,
                "Spiel-Begleiter einschalten: Nova schaut beim Spielen live auf den Bildschirm (nur lokal, keine "
                "Bilder an die KI, nichts gespeichert) und bietet von sich aus Hilfe an. Sie greift nie ins Spiel ein."
                + (f" Spiel: {str(spiel)[:60]}" if spiel else ""))
            return begleiter.starten(str(spiel or ""), vorlesen)
        return f"Unbekannte aktion '{aktion}'. Moeglich: an, aus, status, ruhe."


def register(registry) -> None:
    registry.register(SpielBegleiterTool())
