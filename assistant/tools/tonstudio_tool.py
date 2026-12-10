"""Werkzeug 'tonstudio': Nova arbeitet in einem echten Musikstudio (LMMS) - schnell, ohne Mausklick pro Note.

Nova schreibt Spuren, Instrumente und Noten direkt ins Studio-Projekt; LMMS erzeugt daraus den Klang,
Nova mischt automatisch ab. Das Projekt laesst sich jederzeit in LMMS oeffnen und von Hand weiterbearbeiten.
Technik in `assistant/tonstudio.py`."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from ..permissions import Risk
from .base import Tool, ToolContext

_SPUR = {
    "type": "object",
    "properties": {
        "name": {"type": "string", "description": "Name der Spur, z.B. 'Klavier' oder 'Beat'"},
        "instrument": {"type": "string",
                       "description": "Instrument aus dem Katalog (z.B. klavier, e_piano, streicher, bass, "
                                      "gitarre, floete, synth_lead, kick, snare, hihat) oder ein LMMS-Preset"},
        "noten": {"type": "string",
                  "description": "Noten: 'Ton/Dauer' (Dauer in Vierteln), Akkord mit +, Pause R. "
                                 "Z.B. 'C4+E4+G4/4 A3+C4+E4/4' oder 'E4/1 G4/0.5 A4/0.5 R/2'"},
        "schlag": {"type": "string",
                   "description": "Fuer EIN Schlagzeug-Instrument: Muster in Sechzehnteln, x = Schlag, "
                                  "X = betont, g = leise, . = Pause. 1 Takt = takt x 4 Zeichen: 4/4 -> 16, "
                                  "3/4 (Walzer) -> 12. Z.B. 4/4 'x...x...x...x...', 3/4 'x...x...x...'"},
        "schlagzeug": {"type": "object",
                       "description": "Ganzes Schlagzeug auf einmal: {klang: muster}, Musterlaenge wie bei "
                                      "'schlag' (4/4: 16 Zeichen, 3/4: 12). Z.B. 4/4 {\"kick\": "
                                      "\"x.......x.x.....\", \"snare\": \"....x.......x...\", \"hihat\": "
                                      "\"x.x.x.x.x.x.x.x.\"}; 3/4-Walzer {\"kick\": \"x...........\", "
                                      "\"snare\": \"....x...x...\", \"hihat\": \"x.x.x.x.x.x.\"}"},
        "wiederholen": {"type": "integer", "description": "Wie oft das Muster hintereinander laeuft (Standard 1)"},
        "ab_takt": {"type": "integer", "description": "In welchem Takt die Spur einsetzt (1 = sofort)"},
        "lautstaerke": {"type": "integer",
                        "description": "100 = normal (Nova mischt automatisch ab), 50 = leiser, 150 = lauter"},
        "panorama": {"type": "integer", "description": "-100 links .. 0 Mitte .. 100 rechts"},
        "effekte": {"type": "string",
                    "description": "Effekte im Kanalzug, mit Komma, Staerke optional 0-100: hall (Raum), echo "
                                   "(im Takt), breit (Stereo), warm (weiche Hoehen). Z.B. 'hall' oder "
                                   "'hall:50, echo:20'. Typisch: Klavier/Streicher/Gesangsmelodie 'hall', "
                                   "Lead-Gitarre 'echo, hall', Flaechen 'breit, hall'; Bass und Kick ohne Hall."},
    },
}


class TonstudioTool(Tool):
    name = "tonstudio"
    description = (
        "Arbeitet in einem ECHTEN Musikstudio (LMMS, kostenlos) und macht daraus fertige Musikstuecke - "
        "KEINE KI-Musik: du komponierst die Noten, das Studio spielt sie mit seinen Instrumenten, Nova mischt "
        "automatisch ab (Lautstaerken gestaffelt, nichts uebersteuert). Schnell: ein ganzer Song mit allen "
        "Spuren in einem Aufruf, fertig in Sekunden. "
        "Aktionen: 'song' = neues Stueck (titel, tempo, takt, spuren) bauen und als Audio rendern; "
        "'spur' = eine Spur hinzufuegen oder ersetzen (gleicher Name) in einem bestehenden Song; "
        "'spur_entfernen' (name); 'aendern' (tempo/takt); 'rendern' (format wav/mp3/ogg); "
        "'oeffnen' = Projekt sichtbar in LMMS oeffnen, damit dein Mensch im Studio weitermachen kann; "
        "'anhoeren' = fertiges Stueck im Audio-Player abspielen - NUR wenn dein Mensch das ausdruecklich will "
        "(oeffnet ein Fenster); 'instrumente' (optional suche) = Katalog/Presets; "
        "'liste' = vorhandene Songs; 'status'; 'installieren' = LMMS und die ECHTEN INSTRUMENTE (SoundFont mit "
        "aufgenommenen Klaengen, kostenlos) einrichten (fragt vorher). Mit SoundFont klingen Klavier, Gitarren, "
        "Cembalo, Streicher, Blaeser und Schlagzeug wie echt; 'gm:<0-127>' waehlt jedes General-MIDI-Instrument. "
        "So schreibst du Spuren: noten 'Ton/Dauer' mit Dauer in Vierteln (C4 = mittleres C, # und b fuer "
        "Vorzeichen), Akkorde mit + ('C4+E4+G4/4'), Pause 'R/1'. Schlagzeug mit 'schlagzeug': {kick, snare, "
        "hihat, ...: Muster} in Sechzehnteln, x = Schlag - 1 Takt = takt x 4 Zeichen (4/4: 16, 3/4: 12). "
        "'wiederholen' wiederholt ein Muster, 'ab_takt' setzt Spuren spaeter ein (Aufbau: Intro, Strophe, "
        "Refrain). Jedes Muster sollte volle Takte dauern (Noten-Dauern zusammen = Vielfaches von takt). "
        "Fuer Studio-Klang je Spur 'effekte' setzen (hall/echo/breit/warm) - etwas Hall auf Melodie und "
        "Begleitung macht es lebendig, Bass und Kick bleiben trocken. "
        "Beispiel spuren: [{\"name\": \"Klavier\", \"instrument\": \"klavier\", \"noten\": \"C4+E4+G4/4 "
        "A3+C4+E4/4 F3+A3+C4/4 G3+B3+D4/4\", \"wiederholen\": 2}, {\"name\": \"Bass\", \"instrument\": "
        "\"bass\", \"noten\": \"C2/4 A1/4 F1/4 G1/4\", \"wiederholen\": 2}, {\"name\": \"Beat\", "
        "\"schlagzeug\": {\"kick\": \"x.......x.x.....\", \"snare\": \"....x.......x...\", \"hihat\": "
        "\"x.x.x.x.x.x.x.x.\"}, \"wiederholen\": 8}]. "
        "Komponiere VOLLSTAENDIG und musikalisch: passende Tonart, Akkordfolge, Bass auf den Grundtoenen, "
        "eine Melodie mit Anfang und Schluss, Schlagzeug passend zum Stil. Damit es nach Band klingt und nicht "
        "nach Computer: Begleitung rhythmisch spielen (gebrochene Akkorde/Arpeggien, Anschlaege) statt Akkorde "
        "taktlang auszuhalten; lange Flaechen nur leise und sparsam; Abschnitte abwechseln (Intro, Strophe, "
        "Refrain, Schluss) mit 'ab_takt'. Ein Song dauert normalerweise 1:30 bis 3 Minuten - nur eine kurze "
        "Skizze, wenn dein Mensch das will. Ergebnis: Audio unter musik/ und das Studio-Projekt unter "
        "musik/studio/. Danach NICHT von selbst abspielen - sag, wo die Datei liegt."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string",
                       "enum": ["song", "spur", "spur_entfernen", "aendern", "rendern", "oeffnen", "anhoeren",
                                "instrumente", "liste", "status", "installieren"]},
            "titel": {"type": "string", "description": "Titel des Songs (auch zum Wiederfinden)"},
            "tempo": {"type": "integer", "description": "Tempo in BPM (Standard 120)"},
            "takt": {"type": "integer", "description": "Viertel pro Takt (Standard 4 = 4/4-Takt, 3 = Walzer)"},
            "spuren": {"type": "array", "description": "Bei 'song': alle Spuren", "items": _SPUR},
            "spur": dict(_SPUR, description="Bei 'spur': die neue oder geaenderte Spur"),
            "name": {"type": "string", "description": "Bei 'spur_entfernen': Name der Spur"},
            "format": {"type": "string", "enum": ["wav", "mp3", "ogg"],
                       "description": "Audioformat (Standard wav)"},
            "suche": {"type": "string", "description": "Bei 'instrumente': Suchwort fuer LMMS-Presets/Samples"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, titel: str = "", tempo: int | None = None,
            takt: int | None = None, spuren=None, spur=None, name: str = "", format: str = "wav",
            suche: str = "") -> str:
        from .. import tonstudio as ts

        aktion = (aktion or "").strip().lower()
        fmt = (format or "wav").lower()
        ws = getattr(ctx.permissions, "workspace_root", None)
        try:
            if aktion == "installieren":
                return self._installieren(ctx, ts)
            if aktion == "instrumente":
                return self._instrumente(ts, suche)
            if aktion == "status":
                return self._status(ts, ws)
            if not ws:
                return "Es gibt gerade keinen Arbeitsordner, in dem ich das Studio-Projekt ablegen koennte."
            ws = Path(ws)
            if aktion == "liste":
                return self._liste(ts, ws)
            exe = ts.finde_lmms()
            if exe is None:
                return ("Das Musikstudio LMMS ist noch nicht installiert. Mit aktion='installieren' richte ich "
                        "es ein (kostenlos, ca. 35 MB) - danach kann ich sofort loslegen.")
            daten = ts.daten_ordner(exe)
            sf2 = ts.soundfont_finden()
            if aktion == "song":
                song = ts.song_aus_dict({"titel": titel, "tempo": tempo or 120, "takt": takt or 4,
                                         "spuren": spuren})
                return self._fertig(ts, ts.produzieren(exe, daten, song, ws, fmt, sf2=sf2), song, "gebaut", sf2)
            if aktion in ("spur", "spur_entfernen", "aendern"):
                song = ts.laden(ws, titel)
                if aktion == "spur":
                    was = self._spur_setzen(ts, song, spur)
                elif aktion == "spur_entfernen":
                    was = self._spur_entfernen(ts, song, name)
                else:
                    was = self._aendern(ts, song, tempo, takt)
                return self._fertig(ts, ts.produzieren(exe, daten, song, ws, fmt, sf2=sf2), song, was, sf2)
            mmp, _js = ts.projekt_pfade(ws, titel)
            if not mmp.is_file():
                ts.laden(ws, titel)     # wirft mit Liste der vorhandenen Songs
            if aktion == "rendern":
                ziel = ts.rendern(exe, mmp, ws / "musik" / f"{ts.dateiname(titel)}.{fmt}", fmt)
                return f"Neu gerendert: musik/{ziel.name}"
            if aktion == "oeffnen":
                ctx.permissions.require(Risk.MODERATE, f"Musikstudio LMMS mit dem Song '{titel}' oeffnen")
                ts.oeffnen(exe, mmp)
                return (f"LMMS ist offen mit '{titel}' - alle Spuren liegen im Song-Editor, die Noten im "
                        "Piano-Roll (Doppelklick auf einen Block). Aenderungen dort bitte in LMMS speichern; "
                        "wenn ich danach wieder etwas aendere, baue ich das Projekt aus meiner Fassung neu.")
            if aktion == "anhoeren":
                return self._anhoeren(ts, ws, titel)
            return f"Unbekannte Aktion '{aktion}'."
        except ts.StudioFehler as exc:
            return str(exc)

    # ------------------------------------------------------------------ Aktionen
    @staticmethod
    def _installieren(ctx: ToolContext, ts) -> str:
        teile = []
        if ts.finde_lmms() is None:
            ctx.permissions.require(Risk.MODERATE,
                                    "Das kostenlose Musikstudio LMMS (ca. 35 MB, offizielles winget-Paket) "
                                    "herunterladen und installieren")
            ok, text = ts.installiere()
            if not (ok and ts.finde_lmms() is not None):
                return text
            teile.append(text)
        else:
            teile.append("LMMS ist schon installiert.")
        if ts.soundfont_finden() is None:
            ctx.permissions.require(Risk.MODERATE,
                                    f"Echte Instrumente fuer das Studio herunterladen: SoundFont 'MuseScore General' "
                                    f"(ca. {ts.SOUNDFONT_MB} MB, MIT-Lizenz, offizieller MuseScore-Server)")
            pfad = ts.soundfont_laden()
            teile.append(f"Echte Instrumente geladen ({pfad.name}) - Klavier, Gitarren, Streicher, Blaeser und "
                         "Schlagzeug klingen jetzt wie aufgenommen.")
        else:
            teile.append("Die echten Instrumente (SoundFont) sind auch schon da.")
        return " ".join(teile) + " Ich kann jetzt Songs bauen (aktion='song')."

    @staticmethod
    def _instrumente(ts, suche: str) -> str:
        text = "Instrumente im Studio (Name fuer 'instrument'):\n" + ts.katalog_text()
        text += ("\nSchlagzeug-Klaenge gehen in 'schlagzeug' oder einzeln mit 'schlag'. Ausserdem geht jedes "
                 "LMMS-Preset/Sample direkt, z.B. 'ZynAddSubFX/Strings/0065-Simple Strings' oder "
                 "'drums/snare_hiphop02'.")
        if suche:
            exe = ts.finde_lmms()
            daten = ts.daten_ordner(exe)
            if daten is None:
                return text + "\n(Zum Durchsuchen der Presets muss LMMS installiert sein.)"
            treffer = ts.presets_suchen(daten, suche)
            text += (f"\nPresets/Samples zu '{suche}':\n" + "\n".join(treffer)) if treffer else \
                f"\nZu '{suche}' habe ich kein Preset gefunden."
        return text

    @staticmethod
    def _status(ts, ws) -> str:
        exe = ts.finde_lmms()
        if exe is None:
            return "LMMS ist nicht installiert (aktion='installieren' richtet es ein)."
        zeilen = [f"LMMS ist bereit: {exe}"]
        sf2 = ts.soundfont_finden()
        zeilen.append(f"Echte Instrumente: {sf2.name}" if sf2 else
                      "Echte Instrumente fehlen noch - es klingt nach Synthesizer. aktion='installieren' laedt sie.")
        if ws:
            zeilen.append(TonstudioTool._liste(ts, Path(ws)))
        return "\n".join(zeilen)

    @staticmethod
    def _liste(ts, ws: Path) -> str:
        songs = ts.songs_auflisten(ws)
        if not songs:
            return "Noch keine Songs im Studio."
        return "Songs im Studio: " + ", ".join(songs)

    @staticmethod
    def _spur_setzen(ts, song, spur) -> str:
        if not isinstance(spur, dict):
            raise ts.StudioFehler("Bei aktion='spur' fehlt das Objekt 'spur' (name, instrument, noten ...).")
        neue = ts.spuren_aus_dict(spur)
        name = (spur.get("name") or neue[0].name).strip().lower()
        if isinstance(spur.get("schlagzeug"), dict):
            alte = [s for s in song.spuren if s.name.lower().startswith(name + ":")]
        else:
            alte = [s for s in song.spuren if s.name.lower() == name]
        if alte:
            index = song.spuren.index(alte[0])
            song.spuren = [s for s in song.spuren if s not in alte]
            song.spuren[index:index] = neue
            return f"Spur '{neue[0].name.split(':')[0]}' ersetzt"
        if len(song.spuren) + len(neue) > ts.MAX_SPUREN:
            raise ts.StudioFehler(f"Mehr als {ts.MAX_SPUREN} Spuren gehen nicht.")
        song.spuren.extend(neue)
        return f"Spur '{neue[0].name.split(':')[0]}' hinzugefuegt"

    @staticmethod
    def _spur_entfernen(ts, song, name: str) -> str:
        n = (name or "").strip().lower()
        weg = [s for s in song.spuren if s.name.lower() == n or s.name.lower().startswith(n + ":")]
        if not n or not weg:
            vorhanden = ", ".join(s.name for s in song.spuren)
            raise ts.StudioFehler(f"Eine Spur '{name}' gibt es nicht. Vorhanden: {vorhanden}")
        song.spuren = [s for s in song.spuren if s not in weg]
        return f"Spur '{name}' entfernt"

    @staticmethod
    def _aendern(ts, song, tempo, takt) -> str:
        teile = []
        if tempo:
            song.tempo = max(20, min(300, int(tempo)))
            teile.append(f"Tempo {song.tempo} BPM")
        if takt:
            song.takt = max(1, min(16, int(takt)))
            teile.append(f"{song.takt}/4-Takt")
        if not teile:
            raise ts.StudioFehler("Bei aktion='aendern' bitte tempo und/oder takt angeben.")
        return "Geaendert: " + ", ".join(teile)

    @staticmethod
    def _anhoeren(ts, ws: Path, titel: str) -> str:
        name = ts.dateiname(titel)
        for endung in ("mp3", "wav", "ogg"):
            datei = ws / "musik" / f"{name}.{endung}"
            if datei.is_file():
                if sys.platform == "win32":
                    os.startfile(str(datei))  # noqa: S606 - bewusst: Abspielen im Standard-Player
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", str(datei)])
                else:
                    subprocess.Popen(["xdg-open", str(datei)])
                return f"Spiele musik/{datei.name} ab."
        return f"Zu '{titel}' gibt es noch keine Audiodatei - erst aktion='song' oder 'rendern'."

    @staticmethod
    def _fertig(ts, info: dict, song, was: str, sf2=None) -> str:
        sek = int(round(info["sekunden"]))
        spuren = ", ".join(f"{s.name} ({ts.instrument_anzeige(s.instrument, sf2)})" for s in song.spuren)
        kopf = "Fertig gebaut im Studio" if was == "gebaut" else was
        text = (f"{kopf}: '{song.titel}' - {len(song.spuren)} Spuren, "
                f"{info['takte']} Takte, {song.tempo} BPM, Laenge {sek // 60}:{sek % 60:02d}.\n"
                f"Spuren: {spuren}\n"
                f"Audio: musik/{Path(info['audio']).name}  |  Studio-Projekt: musik/studio/{Path(info['mmp']).name}\n"
                "Abgemischt: Lautstaerken automatisch gestaffelt, Summe ohne Uebersteuerung. "
                "Nur auf Wunsch deines Menschen: vorspielen mit aktion='anhoeren', im Studio zeigen mit "
                "aktion='oeffnen'.")
        if sf2 is None:
            text += ("\nKlang: Synthesizer - fuer echte aufgenommene Instrumente einmal aktion='installieren' "
                     "(laedt die kostenlose SoundFont, fragt vorher).")
        if info.get("hinweise"):
            text += "\nHinweis: " + " ".join(info["hinweise"])
        return text


def register(registry) -> None:
    registry.register(TonstudioTool())
