"""Werkzeug: Nova sieht sich ein Video an (als Ganzes, ueber Gemini) und beantwortet eine Aufgabe dazu."""
from __future__ import annotations

from .base import Tool, ToolContext


class VideoAnsehenTool(Tool):
    name = "video_ansehen"
    description = (
        "Sieht sich ein VIDEO an und beantwortet eine Aufgabe dazu - das Video wird als GANZES verstanden "
        "(nicht Bild fuer Bild). quelle: ein YouTube-Link ODER der Pfad zu einer kleinen Videodatei "
        "(< ~19 MB) im Arbeitsordner. aufgabe: was du herausfinden sollst, z.B. 'Fasse das Video zusammen', "
        "'Was wird hier erklaert?' oder 'Ist das ein Betrug/Scam? Begruende kurz'. Braucht einen (kostenlosen) "
        "Gemini-Schluessel - der funktioniert unabhaengig davon, welches Gehirn gerade aktiv ist. Nutze es, "
        "wenn dein Mensch dir ein Video oder einen Video-Link schickt und moechte, dass du es dir ansiehst."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "quelle": {"type": "string", "description": "YouTube-Link oder Pfad zu einer Videodatei"},
            "aufgabe": {"type": "string", "description": "Was du am Video herausfinden/beantworten sollst"},
        },
        "required": ["quelle"],
    }

    def run(self, ctx: ToolContext, quelle: str, aufgabe: str = "") -> str:
        from .. import video

        config = ctx.extra.get("config")
        key = getattr(config, "gemini_api_key", None)
        modell = getattr(getattr(config, "gemini", None), "model", "") or "gemini-2.0-flash"
        q = (quelle or "").strip()
        if not q.lower().startswith(("http://", "https://")):
            try:   # lokale Datei: im Arbeitsordner aufloesen (Berechtigungen gelten)
                q = str(ctx.permissions.resolve_path(q, must_exist=True))
            except Exception as exc:  # noqa: BLE001
                return f"Die Videodatei finde ich nicht: {exc}"
        try:
            return video.analysiere(key, q, aufgabe or "", modell=modell)
        except video.VideoFehler as exc:
            return str(exc)
        except Exception as exc:  # noqa: BLE001
            return f"Die Video-Analyse ging schief: {exc}"


def register(registry) -> None:
    registry.register(VideoAnsehenTool())
