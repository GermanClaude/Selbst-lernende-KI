"""Werkzeuge fuer den Charakter "Musikmacher": eine vorgesungene/-gesummte Melodie erkennen
und als Noten/MIDI festhalten, sowie ein echtes Musikstudio (DAW) finden und oeffnen.

Technik in `assistant/melodie.py` (Musikerkennung) und `assistant/musikstudio.py` (DAW finden).
Das eigentliche Komponieren zu MIDI macht das vorhandene `assistant/musik.py`."""
from __future__ import annotations

from pathlib import Path

from ..permissions import Risk
from .base import Tool, ToolContext


class MelodieErkennenTool(Tool):
    name = "melodie_erkennen"
    description = (
        "Hoert sich eine AUFNAHME an, in der jemand eine Melodie SUMMT oder SINGT (keine Sprache!), und "
        "macht daraus Noten - und gleich ein abspielbares MIDI-Stueck. quelle: Pfad zu einer Audiodatei "
        "im Arbeitsordner (z.B. .wav/.mp3/.m4a - so eine Aufnahme kann dein Mensch mit dem Handy/Mikro "
        "machen). tempo: Grundtempo in BPM (Standard 120). titel: Name des Stuecks. Ergebnis: die erkannte "
        "Notenfolge + eine MIDI-Datei unter musik/, die du mit beliebigen Instrumenten abspielen oder im "
        "Musikstudio weiterverwenden kannst. Am besten klappt es mit ruhigem, deutlichem Summen auf 'laaa' "
        "nah am Mikro. Nutze es, wenn dein Mensch dir eine Melodie vorsingt/-summt und du sie zu Musik "
        "machen sollst."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "quelle": {"type": "string", "description": "Pfad zur Summ-/Gesangs-Aufnahme im Arbeitsordner"},
            "tempo": {"type": "integer", "description": "Grundtempo in BPM (Standard 120)"},
            "titel": {"type": "string", "description": "Name des Stuecks (wird der Dateiname)"},
        },
        "required": ["quelle"],
    }

    def run(self, ctx: ToolContext, quelle: str, tempo: int = 120, titel: str = "") -> str:
        from .. import melodie, musik

        ws = getattr(ctx.permissions, "workspace_root", None)
        if not ws:
            return "Es gibt gerade keinen Arbeitsordner, in den ich das Stueck legen koennte."
        try:
            src = ctx.permissions.resolve_path(quelle, must_exist=True)
        except Exception as exc:  # noqa: BLE001
            return f"Die Aufnahme finde ich nicht: {exc}"
        try:
            noten = melodie.erkenne_datei(str(src), tempo=tempo or 120)
        except melodie.MelodieFehler as exc:
            return str(exc)
        except ModuleNotFoundError:
            return ("Fuer die Musikerkennung fehlt numpy. Einmalig: pip install numpy  "
                    "(ffmpeg holt der Filmemacher mit 'filmemacher_einrichten').")
        except Exception as exc:  # noqa: BLE001
            return f"Das Erkennen der Melodie ging schief: {exc}"
        try:
            pfad = musik.komponieren(ws, noten, tempo=tempo or 120, titel=titel or "vorgesummt")
        except Exception as exc:  # noqa: BLE001
            return f"Erkannt habe ich: {noten}\n(Das MIDI-Speichern ging schief: {exc})"
        name = Path(pfad).name if pfad else "?"
        return (f"Erkannte Melodie: {noten}\n"
                f"Als MIDI gespeichert: musik/{name} - abspielbar mit beliebigen Instrumenten oder im "
                "Musikstudio weiter bearbeitbar. Wenn etwas nicht stimmt, sag mir die Stelle, dann "
                "passe ich die Noten an.")


class MusikstudioOeffnenTool(Tool):
    name = "musikstudio_oeffnen"
    description = (
        "Findet ein Musikstudio (DAW) auf dem PC und oeffnet es, damit du darin ein Stueck komponieren "
        "kannst (du bedienst es danach sichtbar am Bildschirm mit deiner PC-Steuerung). Erkennt u.a. FL "
        "Studio, Ableton, Reaper, LMMS, Cakewalk, Studio One, MuseScore, Audacity, Cubase, Bitwig. name: "
        "optional ein Wunschprogramm; sonst nimmt Nova das erste gefundene. Ist keins installiert, nennt "
        "Nova kostenlose zum Nachinstallieren. Fuer fertige Stuecke ist das Werkzeug 'tonstudio' (LMMS, "
        "ganzer Song in einem Aufruf) VIEL schneller - dieses hier nur, wenn dein Mensch ein bestimmtes "
        "anderes Programm sichtbar bedient haben will."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Optional: Wunsch-Programm, z.B. 'LMMS' oder 'Reaper'"},
        },
        "required": [],
    }

    def run(self, ctx: ToolContext, name: str = "") -> str:
        from .. import musikstudio

        gefunden = musikstudio.finde_studios()
        if not gefunden:
            return musikstudio.vorschlag_text()
        wunsch = (name or "").strip().lower()
        ziel = None
        if wunsch:
            for n, p in gefunden:
                if wunsch in n.lower():
                    ziel = (n, p)
                    break
            if ziel is None:
                liste = ", ".join(n for n, _ in gefunden)
                return f"'{name}' habe ich nicht gefunden. Da ist aber: {liste}. Welches soll ich oeffnen?"
        else:
            ziel = gefunden[0]
        # Ein externes Programm (DAW) starten - wie programm_starten (apps.py) vorher nachfragen.
        ctx.permissions.require(Risk.MODERATE, f"Musikstudio oeffnen: {ziel[0]}")
        try:
            musikstudio.oeffne(ziel[1])
        except Exception as exc:  # noqa: BLE001
            return f"Ich habe {ziel[0]} gefunden, konnte es aber nicht oeffnen: {exc}"
        andere = [n for n, _ in gefunden if n != ziel[0]]
        extra = f" (ausserdem gefunden: {', '.join(andere)})" if andere else ""
        return (f"{ziel[0]} ist geoeffnet.{extra} Ich kann es jetzt am Bildschirm bedienen - sag mir, was "
                "fuer ein Stueck du moechtest (Stil, Stimmung, Instrumente), dann baue ich es auf.")


class GesangErzeugenTool(Tool):
    name = "gesang_erzeugen"
    description = (
        "EXPERIMENTELL: macht aus einer Melodie (Notenschrift wie 'C4/1 E4/1 G4/2', Dauer in Vierteln) "
        "und einem Text einen einfachen, ROBOTERHAFTEN Gesang - die Computerstimme spricht Silbe fuer "
        "Silbe und wird je Note auf die Tonhoehe gezogen. Das ist ein Grundgeruest, KEIN echter Gesangs-"
        "Synthesizer (sag das ehrlich dazu). melodie: die Notenfolge. text: der Liedtext (Silben werden "
        "auf die Noten verteilt; leer = 'la la la'). bpm: Tempo (Standard 100). titel: Dateiname. "
        "Ergebnis: eine .wav unter gesang/. Braucht ffmpeg (holt der Filmemacher mit "
        "'filmemacher_einrichten') und die lokale Sprachstimme."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "melodie": {"type": "string", "description": "Notenfolge, z.B. 'C4/1 E4/1 G4/2 C5/2'"},
            "text": {"type": "string", "description": "Liedtext (Silben werden auf die Noten verteilt); leer = 'la'"},
            "bpm": {"type": "integer", "description": "Tempo in BPM (Standard 100)"},
            "titel": {"type": "string", "description": "Name der Datei (ohne Endung)"},
        },
        "required": ["melodie"],
    }

    def run(self, ctx: ToolContext, melodie: str, text: str = "", bpm: int = 100, titel: str = "") -> str:
        from .. import gesang

        ws = getattr(ctx.permissions, "workspace_root", None)
        if not ws:
            return "Es gibt gerade keinen Arbeitsordner, in den ich den Gesang legen koennte."
        ziel_ordner = Path(ws) / "gesang"
        ziel_ordner.mkdir(parents=True, exist_ok=True)
        sicher = "".join(c for c in (titel or "gesang") if c.isalnum() or c in " _-").strip() or "gesang"
        ziel = ziel_ordner / f"{sicher}.wav"
        try:
            gesang.singe(melodie, text or "", str(ziel), bpm=bpm or 100)
        except gesang.GesangFehler as exc:
            return str(exc)
        except ModuleNotFoundError:
            return ("Fuer die Sprachstimme fehlt pyttsx3. Einmalig: pip install pyttsx3  "
                    "(ffmpeg holt der Filmemacher mit 'filmemacher_einrichten').")
        except Exception as exc:  # noqa: BLE001
            return f"Der Gesang ging schief: {exc}"
        return (f"Gesang erzeugt: gesang/{ziel.name}\n{gesang.HINWEIS}\n"
                "Wenn der Text/die Silben nicht gut auf die Noten passen, sag mir die Stelle - "
                "oder gib Text mit Bindestrichen zwischen den Silben vor, dann wird es sauberer.")


def register(registry) -> None:
    registry.register(MelodieErkennenTool())
    registry.register(MusikstudioOeffnenTool())
    registry.register(GesangErzeugenTool())
