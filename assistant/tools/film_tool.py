"""Werkzeuge fuer den Charakter "Filmemacher": Videos umwandeln, zusammenschneiden,
Tonspuren bearbeiten - und die noetigen Hilfsprogramme bei Bedarf selbst einrichten.

Die eigentliche Technik steckt in `assistant/medien.py` (ffmpeg + yt-dlp). Hier nur die
Anbindung an Nova (Pfade im Arbeitsordner aufloesen, verstaendliche Rueckmeldung)."""
from __future__ import annotations

from pathlib import Path

from .base import Tool, ToolContext


def _arbeits_ordner(ctx: ToolContext):
    ws = getattr(ctx.permissions, "workspace_root", None)
    if not ws:
        return None
    ordner = Path(ws) / "filme"
    ordner.mkdir(parents=True, exist_ok=True)
    return ordner


class MedienUmwandelnTool(Tool):
    name = "medien_umwandeln"
    description = (
        "Wandelt ein Video oder Audio in ein anderes Format um - z.B. nach mp3 oder mp4. Die quelle "
        "ist entweder der Pfad zu einer Datei im Arbeitsordner ODER ein LINK zu (fast) jeder Plattform "
        "(YouTube, Vimeo, TikTok, Instagram, SoundCloud, direkte Video-Links ...); bei einem Link laedt "
        "Nova das Video selbst herunter und wandelt es um. format: 'mp3' (nur Ton) oder 'mp4' (Video); "
        "auch wav, m4a, flac, webm, mkv moeglich. Ergebnis landet im Arbeitsordner unter filme/. "
        "Ehrlich: yt-dlp kann sehr viele Seiten, aber nicht ausnahmslos jede - kopiergeschuetzte Dienste "
        "(Netflix, Disney+ ...) gehen technisch nicht, und fuer Downloads ist dein Mensch fuer "
        "Urheberrecht/AGB selbst verantwortlich. Nutze es, wenn dein Mensch ein Video/Audio umwandeln "
        "oder von einem Link als mp3/mp4 haben moechte."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "quelle": {"type": "string", "description": "Dateipfad im Arbeitsordner ODER ein Web-Link"},
            "format": {"type": "string", "description": "Zielformat, z.B. 'mp3' oder 'mp4'"},
        },
        "required": ["quelle", "format"],
    }

    def run(self, ctx: ToolContext, quelle: str, format: str = "mp4") -> str:  # noqa: A002
        from .. import medien

        ordner = _arbeits_ordner(ctx)
        if ordner is None:
            return "Es gibt gerade keinen Arbeitsordner, in den ich das Ergebnis legen koennte."
        q = (quelle or "").strip()
        fmt = medien.norm_format(format)
        try:
            if medien.ist_link(q):
                pfad = medien.herunterladen(q, fmt, ordner)
                woher = "vom Link geladen und "
            else:
                src = ctx.permissions.resolve_path(q, must_exist=True)
                ziel = ordner / (Path(src).stem + "." + fmt)
                pfad = medien.umwandeln(str(src), str(ziel))
                woher = ""
        except medien.MedienFehler as exc:
            return str(exc)
        except FileNotFoundError:
            return f"Die Datei finde ich nicht: {q}"
        except Exception as exc:  # noqa: BLE001
            return f"Das Umwandeln ging schief: {exc}"
        return f"Fertig - {woher}als {fmt} gespeichert: filme/{Path(pfad).name}"


class VideoSchneidenTool(Tool):
    name = "video_schneiden"
    description = (
        "Fuegt mehrere Video-Clips der Reihe nach zu EINEM Video zusammen (zusammenschneiden). Lege die "
        "Clips in einen Ordner und nenne hier den ordner - Nova nimmt alle Videos darin in natuerlicher "
        "Reihenfolge (teil1, teil2, ... teil10). Alternativ dateien: eine genaue Liste von Pfaden in der "
        "gewuenschten Reihenfolge. name: wie das fertige Video heissen soll (Standard 'zusammenschnitt'). "
        "Das Ergebnis landet im Arbeitsordner unter filme/ und ist breit abspielbar (mp4). Nutze es, wenn "
        "dein Mensch aus mehreren Videos einen Zusammenschnitt moechte."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "ordner": {"type": "string", "description": "Ordner mit den Clips (alle Videos darin, der Reihe nach)"},
            "dateien": {"type": "array", "items": {"type": "string"},
                        "description": "Alternativ: genaue Liste von Clip-Pfaden in Wunsch-Reihenfolge"},
            "name": {"type": "string", "description": "Name des fertigen Videos (ohne Endung)"},
        },
        "required": [],
    }

    def run(self, ctx: ToolContext, ordner: str = "", dateien=None, name: str = "") -> str:
        from .. import medien

        ziel_ordner = _arbeits_ordner(ctx)
        if ziel_ordner is None:
            return "Es gibt gerade keinen Arbeitsordner, in den ich das Ergebnis legen koennte."
        try:
            clips = []
            if dateien:
                for d in dateien:
                    clips.append(str(ctx.permissions.resolve_path(str(d), must_exist=True)))
            elif ordner:
                quell = ctx.permissions.resolve_path(ordner, must_exist=True)
                if not Path(quell).is_dir():
                    return f"'{ordner}' ist kein Ordner. Gib einen Ordner mit Clips oder eine Dateiliste an."
                clips = medien.videos_im_ordner(quell)
            else:
                return "Sag mir entweder einen ordner mit Clips oder eine Liste dateien."
            if not clips:
                return "In dem Ordner sind keine Videodateien, die ich zusammenfuegen koennte."
            ziel = ziel_ordner / ((name.strip() or "zusammenschnitt") + ".mp4")
            pfad = medien.zusammenschneiden(clips, str(ziel), arbeits_ordner=ziel_ordner)
        except medien.MedienFehler as exc:
            return str(exc)
        except FileNotFoundError as exc:
            return f"Eine Datei finde ich nicht: {exc}"
        except Exception as exc:  # noqa: BLE001
            return f"Das Zusammenschneiden ging schief: {exc}"
        return (f"Fertig - {len(clips)} Clips zusammengeschnitten: filme/{Path(pfad).name}. "
                "Sag Bescheid, wenn ich es dir zeigen/abspielen soll.")


class TonspurBearbeitenTool(Tool):
    name = "tonspur_bearbeiten"
    description = (
        "Bearbeitet die Tonspur einer Video-/Audiodatei. aktion: 'nur_ton' = den Ton als mp3 herausziehen; "
        "'ton_raus' = das Video stumm machen (Bild bleibt, Ton weg); 'stimme_entfernen' = Gesang/Stimme "
        "aus der Mitte herausrechnen (Karaoke-Trick, klappt nur bei echtem Stereo und nicht perfekt). "
        "quelle: Pfad zu einer Datei im Arbeitsordner. Ergebnis landet unter filme/. Nutze es, wenn dein "
        "Mensch Ton/Stimmen aus einer Datei ziehen oder entfernen moechte."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "quelle": {"type": "string", "description": "Pfad zur Video-/Audiodatei im Arbeitsordner"},
            "aktion": {"type": "string",
                       "description": "'nur_ton', 'ton_raus' oder 'stimme_entfernen'"},
        },
        "required": ["quelle", "aktion"],
    }

    def run(self, ctx: ToolContext, quelle: str, aktion: str) -> str:
        from .. import medien

        ordner = _arbeits_ordner(ctx)
        if ordner is None:
            return "Es gibt gerade keinen Arbeitsordner, in den ich das Ergebnis legen koennte."
        try:
            src = ctx.permissions.resolve_path(quelle, must_exist=True)
        except Exception as exc:  # noqa: BLE001
            return f"Die Datei finde ich nicht: {exc}"
        stamm = Path(src).stem
        a = (aktion or "").strip().lower()
        if a.startswith("nur"):
            ziel = ordner / (stamm + "_ton.mp3")
        elif "stimme" in a or "gesang" in a or "karaoke" in a:
            ziel = ordner / (stamm + "_ohne_stimme" + Path(src).suffix)
        else:
            ziel = ordner / (stamm + "_stumm" + Path(src).suffix)
        try:
            pfad = medien.tonspur(str(src), aktion, str(ziel))
        except medien.MedienFehler as exc:
            return str(exc)
        except Exception as exc:  # noqa: BLE001
            return f"Das Bearbeiten der Tonspur ging schief: {exc}"
        return f"Fertig - gespeichert: filme/{Path(pfad).name}"


class FilmemacherEinrichtenTool(Tool):
    name = "filmemacher_einrichten"
    description = (
        "Richtet die Medien-Werkzeuge des Filmemachers ein (ffmpeg + yt-dlp), falls sie noch fehlen - "
        "Nova installiert sie selbst per pip. Nutze es, wenn ein anderes Film-Werkzeug meldet, dass "
        "ffmpeg oder yt-dlp fehlt, oder wenn dein Mensch 'Filmemacher einrichten' sagt."
    )
    input_schema = {"type": "object", "properties": {}, "required": []}

    def run(self, ctx: ToolContext) -> str:
        from .. import medien

        bereit, _ = medien.werkzeuge_bereit()
        if bereit:
            return "Die Medien-Werkzeuge (ffmpeg + yt-dlp) sind schon da - du kannst direkt loslegen."
        ok, text = medien.installiere()
        return text


def register(registry) -> None:
    registry.register(MedienUmwandelnTool())
    registry.register(VideoSchneidenTool())
    registry.register(TonspurBearbeitenTool())
    registry.register(FilmemacherEinrichtenTool())
