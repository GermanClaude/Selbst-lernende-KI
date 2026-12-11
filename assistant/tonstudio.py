"""Ein echtes Musikstudio (LMMS) per Werkzeug bedienen - schnell, ohne Mausklick pro Note.

Nova baut das Studio-Projekt (.mmp) direkt: Spuren, Instrumente (die eigenen Presets und Samples
von LMMS), Noten und Schlagzeug-Muster. LMMS selbst erzeugt daraus den Klang (Rendern ueber die
Kommandozeile) und oeffnet das Projekt auf Wunsch, damit der Mensch im Studio weiterarbeiten kann.
Das ist KEINE KI-Musik: die Noten kommen aus der Komposition, der Klang aus dem Studio.

Reine Logik (testbar ohne LMMS): `song_aus_dict`, `projekt_xml`, `instrument_finden`,
`schlag_parsen`, `dauer_sekunden`. IO: `finde_lmms`, `rendern`, `oeffnen`, `installiere`,
`speichern`/`laden`.

LMMS-Eckdaten (1.2): 192 Ticks pro 4/4-Takt (48 je Viertel); Tonhoehe `key` = MIDI-Nummer - 12
(key 57 = A4 = 440 Hz bei basenote 57); Lautstaerke 0..200 (100 = normal)."""
from __future__ import annotations

import gzip
import json
import math
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
import zlib
from array import array
from dataclasses import asdict, dataclass, field
from pathlib import Path

TICKS_VIERTEL = 48
TICKS_SCHRITT = 12          # ein Schritt im Schlagzeug-Muster = Sechzehntel
GRUNDTON = 57               # LMMS-basenote: key 57 klingt als A4
MAX_SPUREN = 24
MAX_TAKTE = 400
WINGET_ID = "LMMS.LMMS"
DOWNLOAD_URL = "https://lmms.io/download"
FORMATE = ("wav", "mp3", "ogg")   # FLAC kann LMMS 1.2 ueber die Kommandozeile nicht


class StudioFehler(Exception):
    """Verstaendliche Fehlermeldung fuer den Menschen."""


# ---------------------------------------------------------------------------------------------
# Instrumente: freundlicher Name -> Quelle in den LMMS-Daten.
#   "zyn:<Bank>/<Datei>.xiz"   ZynAddSubFX-Preset (klingt am natuerlichsten)
#   "xpf:<Plugin>/<Datei>.xpf" LMMS-Instrument-Preset
#   "sample:<pfad>.ogg"        Sample (fuer Schlagzeug: spielt einmal ganz ab)
# ---------------------------------------------------------------------------------------------
INSTRUMENTE: dict[str, tuple[str, str]] = {
    # Tasten
    "klavier": ("Klavier (weich)", "zyn:Collection/0112-Soft Piano1.xiz"),
    "klavier_hell": ("Klavier (heller, Analog)", "zyn:SynthPiano/0033-Analog Piano 1.xiz"),
    "e_piano": ("E-Piano (Rhodes)", "zyn:Rhodes/0001-DX Rhodes 1.xiz"),
    "e_piano_weich": ("E-Piano weich", "zyn:Rhodes/0041-Soft Rhodes.xiz"),
    "orgel": ("Orgel", "zyn:Organ/0001-Organ 1.xiz"),
    "kirchenorgel": ("Kirchenorgel", "zyn:Organ/0037-Church Organ 1.xiz"),
    "akkordeon": ("Akkordeon", "zyn:Organ/0101-Accordion 1.xiz"),
    "cembalo": ("Cembalo", "xpf:Vibed/Harpsichord.xpf#-12"),
    "spielzeugklavier": ("Spielzeugklavier", "xpf:BitInvader/toy_piano.xpf"),
    "mundharmonika": ("Mundharmonika", "zyn:Organ/0101-Accordion 1.xiz"),
    "celesta": ("Celesta", "xpf:TripleOscillator/Bell.xpf"),
    "glockenspiel": ("Glockenspiel", "xpf:TripleOscillator/Bell.xpf"),
    "marimba": ("Marimba", "zyn:Collection/0001-Xylophone.xiz"),
    # Streicher, Choere, Flaechen
    "streicher": ("Streicher", "zyn:Strings/0033-Strings1.xiz"),
    "streicher_dunkel": ("Streicher dunkel", "zyn:Strings/0034-Dark Strings.xiz"),
    "geige": ("Geige (Synth-Violine)", "zyn:Strings/0050-Synth Violin 1.xiz"),
    "bratsche": ("Bratsche", "zyn:Strings/0033-Strings1.xiz"),
    "cello": ("Cello", "zyn:Strings/0034-Dark Strings.xiz"),
    "kontrabass": ("Kontrabass (gestrichen)", "zyn:Strings/0034-Dark Strings.xiz"),
    "chor": ("Chor (Ahh)", "zyn:ChoirAndVoice/0001-AHH Choir 1.xiz"),
    "chor_ooh": ("Chor (Ooh)", "zyn:ChoirAndVoice/0004-Voice OOH.xiz"),
    "flaeche": ("Weiche Flaeche (Pad)", "zyn:Pads/0065-Soft Pad.xiz"),
    "flaeche_analog": ("Analog-Pad", "zyn:Pads/0003-Analog Pad 1.xiz"),
    # Blaeser
    "floete": ("Floete", "zyn:ReedAndWind/0001-Flute 1.xiz"),
    "panfloete": ("Panfloete", "zyn:Collection/0103-Pan Pipe.xiz"),
    "klarinette": ("Klarinette", "zyn:ReedAndWind/0006-Clarinet.xiz"),
    "blech": ("Blechblaeser", "zyn:Brass/0065-Simple Brass.xiz"),
    "trompete": ("Trompete (FM)", "zyn:Brass/0001-FM Thrumpet.xiz"),
    "posaune": ("Posaune", "zyn:Brass/0065-Simple Brass.xiz"),
    "horn": ("Waldhorn", "zyn:Brass/0065-Simple Brass.xiz"),
    "tuba": ("Tuba", "zyn:Brass/0065-Simple Brass.xiz"),
    "saxophon": ("Saxophon", "zyn:ReedAndWind/0006-Clarinet.xiz"),
    "tenorsaxophon": ("Tenorsaxophon", "zyn:ReedAndWind/0006-Clarinet.xiz"),
    "oboe": ("Oboe", "zyn:ReedAndWind/0006-Clarinet.xiz"),
    "fagott": ("Fagott", "zyn:ReedAndWind/0006-Clarinet.xiz"),
    # Saiten
    "gitarre": ("Gitarre (clean)", "zyn:Guitar/0065-Clean Guitar1.xiz"),
    "e_gitarre": ("E-Gitarre", "zyn:Guitar/0066-Electric Guitar.xiz"),
    "verzerrte_gitarre": ("Verzerrte Gitarre", "zyn:Guitar/0001-Dist Guitar 1.xiz#-12"),
    "nylon_gitarre": ("Nylon-Gitarre", "zyn:Collection/0108-Nylon Guitar.xiz"),
    "jazz_gitarre": ("Jazzgitarre", "zyn:Guitar/0065-Clean Guitar1.xiz"),
    "angezerrte_gitarre": ("Angezerrte Gitarre (Overdrive)", "zyn:Guitar/0001-Dist Guitar 1.xiz#-12"),
    "banjo": ("Banjo", "zyn:Plucked/0001-Plucked 1.xiz"),
    "sitar": ("Sitar", "zyn:Plucked/0001-Plucked 1.xiz"),
    "zupf": ("Gezupft (Pluck)", "zyn:Plucked/0001-Plucked 1.xiz"),
    "pizzicato": ("Streicher gezupft (Pizzicato)", "zyn:Collection/0026-Pizzicato Strings.xiz"),
    "harfe": ("Harfe", "xpf:OpulenZ/Harp.xpf"),
    # Bass
    "bass": ("Bass", "zyn:Bass/0001-Bass 1.xiz"),
    "bass_gepickt": ("E-Bass (Plektrum)", "zyn:Bass/0001-Bass 1.xiz"),
    "akustikbass": ("Akustik-Bass (Kontrabass gezupft)", "zyn:Bass/0001-Bass 1.xiz"),
    "fretless": ("Bundloser Bass", "zyn:Bass/0001-Bass 1.xiz"),
    "slap_bass": ("Slap-Bass", "zyn:Bass/0001-Bass 1.xiz"),
    "bass_analog": ("Analog-Bass", "zyn:Bass/0006-Analogue Bass.xiz#-12"),
    "synth_bass": ("Synth-Bass (Pluck)", "xpf:TripleOscillator/PluckBass.xpf"),
    "acid_bass": ("Acid-Bass (303)", "xpf:LB302/AcidLead.xpf"),
    "sub_bass": ("Sub-Bass", "xpf:BitInvader/subbass.xpf"),
    # Synth / Elektronik
    "synth_lead": ("Synth-Lead", "xpf:Watsyn/Epic_lead.xpf"),
    "synth_pad": ("Synth-Pad", "xpf:TripleOscillator/HiPad.xpf"),
    "glocke": ("Glocke", "xpf:TripleOscillator/Bell.xpf"),
    "vibraphon": ("Vibraphon", "xpf:OpulenZ/Vibraphone.xpf"),
    "xylophon": ("Xylophon", "zyn:Collection/0001-Xylophone.xiz"),
    "chiptune": ("8-Bit (Chiptune)", "xpf:Nescaline/Detune_lead.xpf"),
    # Schlagzeug (Samples, spielen je Schlag einmal ganz ab)
    "kick": ("Bassdrum (Kick)", "sample:drums/kick01.ogg"),
    "kick_hart": ("Bassdrum hart", "sample:drums/kick_hard01.ogg"),
    "kick_hiphop": ("Bassdrum Hip-Hop", "sample:drums/kick_hiphop01.ogg"),
    "kick_akustisch": ("Bassdrum akustisch", "sample:drums/bassdrum_acoustic01.ogg"),
    "snare": ("Snare", "sample:drums/snare01.ogg"),
    "snare_hiphop": ("Snare Hip-Hop", "sample:drums/snare_hiphop01.ogg"),
    "snare_akustisch": ("Snare akustisch", "sample:drums/snare_acoustic01.ogg"),
    "clap": ("Klatschen (Clap)", "sample:drums/clap01.ogg"),
    "hihat": ("Hi-Hat geschlossen", "sample:drums/hihat_closed01.ogg"),
    "hihat_offen": ("Hi-Hat offen", "sample:drums/hihat_opened01.ogg"),
    "hihat_pedal": ("Hi-Hat Fuss", "sample:drums/hihat_foot_pedal01.ogg"),
    "ride": ("Ride-Becken", "sample:drums/ride01.ogg"),
    "crash": ("Crash-Becken", "sample:drums/crash01.ogg"),
    "tom_hoch": ("Tom hoch", "sample:drums/tom_hi01.ogg"),
    "tom_mittel": ("Tom mittel", "sample:drums/tom_mid01.ogg"),
    "tom_tief": ("Tom tief", "sample:drums/tom_low01.ogg"),
    "rim": ("Rimshot", "sample:drums/rim01.ogg"),
    "shaker": ("Shaker", "sample:drums/shaker01.ogg"),
    "tamburin": ("Tamburin", "sample:drums/shaker02.ogg"),
    "cowbell": ("Kuhglocke", "sample:drums/wood01.ogg"),
}

# Andere Schreibweisen (englisch, mit Umlaut-Ersatz, Synonyme) -> Katalog-Schluessel.
ALIASE = {
    "piano": "klavier", "e-piano": "e_piano", "epiano": "e_piano", "rhodes": "e_piano", "organ": "orgel",
    "strings": "streicher", "violine": "geige", "violin": "geige", "choir": "chor", "pad": "flaeche",
    "fläche": "flaeche", "flute": "floete", "flöte": "floete", "brass": "blech", "trumpet": "trompete",
    "guitar": "gitarre", "e-gitarre": "e_gitarre", "pluck": "zupf", "harp": "harfe", "lead": "synth_lead",
    "bell": "glocke", "glocken": "glocke", "8bit": "chiptune", "8-bit": "chiptune", "bassdrum": "kick",
    "kickdrum": "kick", "clap": "clap", "klatschen": "clap", "hi-hat": "hihat", "hh": "hihat",
    "open_hihat": "hihat_offen", "hihat_open": "hihat_offen", "becken": "crash", "cymbal": "crash",
    "tom": "tom_mittel", "rimshot": "rim", "harpsichord": "cembalo", "accordion": "akkordeon",
    "akustikgitarre": "gitarre", "keyboard": "klavier", "synth": "synth_lead",
    "westerngitarre": "gitarre", "konzertgitarre": "nylon_gitarre", "spanische_gitarre": "nylon_gitarre",
    "acoustic_guitar": "gitarre", "nylon": "nylon_gitarre", "fluegel": "klavier", "flügel": "klavier",
    "grand_piano": "klavier", "e-bass": "bass", "ebass": "bass", "violoncello": "cello", "viola": "bratsche",
    "double_bass": "akustikbass", "upright_bass": "akustikbass", "sax": "saxophon", "saxophone": "saxophon",
    "trombone": "posaune", "french_horn": "horn", "waldhorn": "horn", "harmonica": "mundharmonika",
    "tambourine": "tamburin", "kuhglocke": "cowbell", "overdrive": "angezerrte_gitarre",
    "jazzgitarre": "jazz_gitarre", "slap": "slap_bass", "spieluhr": "spielzeugklavier",
}

# ---------------------------------------------------------------------------------------------
# Echte Instrumente: eine General-MIDI-SoundFont (MuseScore General, MIT-Lizenz, ~216 MB). Ist sie da,
# spielen die akustischen Instrumente ECHTE AUFNAHMEN statt Synthesizer (Klavier, Gitarren, Streicher,
# Blaeser, Schlagzeug ...). Reine Synth-Klaenge (synth_lead, acid_bass, chiptune ...) bleiben bewusst
# Synthesizer. Ohne SoundFont gilt der Katalog oben (ZynAddSubFX/LMMS-Presets).
# ---------------------------------------------------------------------------------------------
SOUNDFONT_DATEI = "MuseScore_General.sf2"
SOUNDFONT_URL = "https://ftp.osuosl.org/pub/musescore/soundfont/MuseScore_General/MuseScore_General.sf2"
SOUNDFONT_MB = 216
SF2_ANSCHLAG = 96            # MIDI-Anschlag bei Notenlautstaerke 100 (LMMS rechnet vol * basis / 100)

# Katalog-Schluessel -> (General-MIDI-Programm 0..127, Anzeigename)
GM_INSTRUMENTE: dict[str, tuple[int, str]] = {
    "klavier": (0, "Konzertfluegel"), "klavier_hell": (1, "Klavier (hell)"),
    "e_piano": (4, "E-Piano (Rhodes)"), "e_piano_weich": (5, "E-Piano (weich)"),
    "orgel": (16, "Orgel (Hammond)"), "kirchenorgel": (19, "Kirchenorgel"), "akkordeon": (21, "Akkordeon"),
    "mundharmonika": (22, "Mundharmonika"), "cembalo": (6, "Cembalo"), "spielzeugklavier": (10, "Spieluhr"),
    "celesta": (8, "Celesta"), "glockenspiel": (9, "Glockenspiel"), "vibraphon": (11, "Vibraphon"),
    "marimba": (12, "Marimba"), "xylophon": (13, "Xylophon"), "glocke": (14, "Roehrenglocken"),
    "streicher": (48, "Streicher"), "streicher_dunkel": (49, "Streicher (weich)"), "geige": (40, "Geige"),
    "bratsche": (41, "Bratsche"), "cello": (42, "Cello"), "kontrabass": (43, "Kontrabass (gestrichen)"),
    "pizzicato": (45, "Streicher gezupft (Pizzicato)"), "harfe": (46, "Harfe"),
    "chor": (52, "Chor (Aah)"), "chor_ooh": (53, "Chor (Ooh)"), "flaeche": (89, "Warme Flaeche (Pad)"),
    "floete": (73, "Floete"), "panfloete": (75, "Panfloete"), "klarinette": (71, "Klarinette"),
    "oboe": (68, "Oboe"), "fagott": (70, "Fagott"), "saxophon": (65, "Altsaxophon"),
    "tenorsaxophon": (66, "Tenorsaxophon"), "trompete": (56, "Trompete"), "posaune": (57, "Posaune"),
    "tuba": (58, "Tuba"), "horn": (60, "Waldhorn"), "blech": (61, "Blechblaeser-Satz"),
    "gitarre": (25, "Akustikgitarre (Stahlsaiten)"), "nylon_gitarre": (24, "Konzertgitarre (Nylon)"),
    "e_gitarre": (27, "E-Gitarre (clean)"), "jazz_gitarre": (26, "Jazzgitarre"),
    "angezerrte_gitarre": (29, "Angezerrte Gitarre (Overdrive)"), "verzerrte_gitarre": (30, "Verzerrte Gitarre"),
    "banjo": (105, "Banjo"), "sitar": (104, "Sitar"),
    "bass": (33, "E-Bass (Finger)"), "bass_gepickt": (34, "E-Bass (Plektrum)"),
    "akustikbass": (32, "Akustik-Bass (Kontrabass gezupft)"), "fretless": (35, "Bundloser Bass"),
    "slap_bass": (36, "Slap-Bass"),
}
# Schlagzeug: Katalog-Schluessel -> Note im General-MIDI-Schlagzeug (Bank 128, Set 0 = Standard-Set)
GM_SCHLAGZEUG: dict[str, int] = {
    "kick": 36, "kick_hart": 36, "kick_hiphop": 36, "kick_akustisch": 35, "snare": 38, "snare_hiphop": 40,
    "snare_akustisch": 38, "clap": 39, "rim": 37, "hihat": 42, "hihat_pedal": 44, "hihat_offen": 46,
    "ride": 51, "crash": 49, "tom_hoch": 50, "tom_mittel": 47, "tom_tief": 45, "shaker": 82,
    "tamburin": 54, "cowbell": 56,
}
_NACHKLANG_LANG = {49, 51, 46, 57, 52, 55}   # Becken/offene Hi-Hat duerfen lange ausklingen
# Saiteninstrumente: Akkorde werden wie mit der Hand angeschlagen (Saiten minimal nacheinander)
_ANGESCHLAGEN = {"gitarre", "nylon_gitarre", "e_gitarre", "jazz_gitarre", "angezerrte_gitarre",
                 "verzerrte_gitarre", "banjo", "sitar", "harfe", "cembalo"}


def soundfont_ordner() -> Path:
    """Ablage der SoundFont: %LOCALAPPDATA%/Nova/soundfonts (Linux/macOS: ~/.local/share/Nova/soundfonts)."""
    basis = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    return Path(basis) / "Nova" / "soundfonts"


def soundfont_finden(ordner: Path | None = None) -> Path | None:
    """Die SoundFont fuer echte Instrumente (MuseScore General bevorzugt, sonst irgendeine .sf2) oder None."""
    ordner = Path(ordner) if ordner else soundfont_ordner()
    kandidaten = [ordner / SOUNDFONT_DATEI] + (sorted(ordner.glob("*.sf2")) if ordner.is_dir() else [])
    for p in kandidaten:
        try:
            if p.is_file() and p.stat().st_size > 1_000_000:
                return p
        except OSError:
            continue
    return None


def soundfont_laden(ordner: Path | None = None, holen=None) -> Path:
    """Laedt MuseScore General (MIT-Lizenz) vom offiziellen MuseScore-Server. holen(url, ziel) injizierbar
    (Tests). Erst als .teil, dann umbenannt - ein abgebrochener Download gilt nie als fertig."""
    ordner = Path(ordner) if ordner else soundfont_ordner()
    ordner.mkdir(parents=True, exist_ok=True)
    ziel = ordner / SOUNDFONT_DATEI
    teil = ordner / (SOUNDFONT_DATEI + ".teil")
    if holen is None:
        def holen(url, pfad):
            import urllib.request

            anfrage = urllib.request.Request(url, headers={"User-Agent": "Nova-Tonstudio"})
            with urllib.request.urlopen(anfrage, timeout=60) as antwort, open(pfad, "wb") as f:  # noqa: S310
                shutil.copyfileobj(antwort, f, 1024 * 1024)
    try:
        holen(SOUNDFONT_URL, teil)
        with open(teil, "rb") as f:
            kopf = f.read(12)
        if kopf[:4] != b"RIFF" or kopf[8:12] != b"sfbk" or teil.stat().st_size < 1_000_000:
            raise StudioFehler("Der Download der Instrumente war unvollstaendig - bitte spaeter noch einmal.")
        teil.replace(ziel)
    finally:
        teil.unlink(missing_ok=True)
    return ziel


def _gm_programm(roh: str) -> int | None:
    """'gm:71' / 'gm 71' / 'gm71' -> 71 (jedes der 128 General-MIDI-Instrumente direkt)."""
    m = re.fullmatch(r"\s*gm\s*[:_ -]?\s*(\d{1,3})\s*", (roh or "").lower())
    if m and 0 <= int(m.group(1)) <= 127:
        return int(m.group(1))
    return None


def _schluessel(name: str) -> str:
    s = (name or "").strip().lower().replace(" ", "_")
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    return s


def instrument_finden(name: str, daten: Path | None = None, sf2: Path | None = None) -> tuple[str, str]:
    """Freundlicher Name / Alias / Preset-Pfad -> (Anzeigename, Quelle). Wirft StudioFehler.

    Mit SoundFont (sf2) spielen die akustischen Katalog-Instrumente echte Aufnahmen ('sf2:0/<programm>',
    Schlagzeug 'sf2:128/0@<note>'); 'gm:<0..127>' waehlt jedes General-MIDI-Instrument direkt.
    Ausser dem Katalog geht auch jedes LMMS-Preset oder Sample direkt, z.B.
    'TripleOscillator/PluckBass', 'ZynAddSubFX/Strings/0065-Simple Strings' oder
    'drums/snare_hiphop02' - dafuer wird `daten` (LMMS-Datenordner) gebraucht."""
    roh = (name or "").strip()
    if not roh:
        raise StudioFehler("Bei einer Spur fehlt das Instrument (z.B. 'klavier', 'bass', 'kick').")
    programm = _gm_programm(roh)
    if programm is not None:
        if sf2 is None:
            raise StudioFehler(f"'{roh}' braucht die echten Instrumente (SoundFont) - aktion='installieren' "
                               "laedt sie (kostenlos).")
        return f"General-MIDI-Instrument {programm}", f"sf2:0/{programm}"
    s = _schluessel(roh)
    s = ALIASE.get(s, ALIASE.get(roh.strip().lower(), s))
    if s not in INSTRUMENTE and s.replace("-", "_") in INSTRUMENTE:
        s = s.replace("-", "_")
    if s in INSTRUMENTE:
        if sf2 is not None and s in GM_INSTRUMENTE:
            programm, anzeige = GM_INSTRUMENTE[s]
            return anzeige, f"sf2:0/{programm}"
        if sf2 is not None and s in GM_SCHLAGZEUG:
            return INSTRUMENTE[s][0], f"sf2:128/0@{GM_SCHLAGZEUG[s]}"
        return INSTRUMENTE[s]
    if daten is not None:
        quelle = _datei_suchen(roh, Path(daten))
        if quelle:
            return Path(quelle.split(":", 1)[1]).stem, quelle
    raise StudioFehler(f"Das Instrument '{roh}' kenne ich nicht. Mit aktion='instrumente' zeige ich alle.")


def _datei_suchen(roh: str, daten: Path) -> str | None:
    """Sucht ein Preset (.xiz/.xpf) oder Sample (.ogg/.wav) in den LMMS-Daten."""
    rel = roh.replace("\\", "/").strip("/")
    stem = rel.rsplit(".", 1)[0] if re.search(r"\.(xiz|xpf|ogg|wav)$", rel, re.I) else rel
    kandidaten = []
    for endung, art, basis in ((".xiz", "zyn", daten / "presets" / "ZynAddSubFX"),
                               (".xpf", "xpf", daten / "presets"),
                               (".ogg", "sample", daten / "samples"),
                               (".wav", "sample", daten / "samples")):
        for praefix in ("", "ZynAddSubFX/", "presets/", "samples/", "presets/ZynAddSubFX/"):
            teil = stem[len(praefix):] if praefix and stem.lower().startswith(praefix.lower()) else stem
            p = basis / (teil + endung)
            if p.is_file():
                return f"{art}:{p.relative_to(basis).as_posix()}"
        kandidaten.append((endung, art, basis))
    # Unscharf: Dateiname enthaelt den Suchbegriff (erste Fundstelle, stabile Reihenfolge).
    such = _schluessel(Path(stem).name).replace("_", "")
    if len(such) < 3:
        return None
    for endung, art, basis in kandidaten:
        if not basis.is_dir():
            continue
        for p in sorted(basis.rglob("*" + endung)):
            if such in _schluessel(p.stem).replace("_", "").replace("-", ""):
                return f"{art}:{p.relative_to(basis).as_posix()}"
    return None


# ---------------------------------------------------------------------------------------------
# Song-Modell
# ---------------------------------------------------------------------------------------------
@dataclass
class Spur:
    name: str
    instrument: str
    noten: str = ""            # Notenschrift wie musik.noten_parsen: 'C4/1 E4+G4/2 R/1'
    schlag: str = ""           # Schlagzeug-Muster in Sechzehnteln: 'x...x...x...x...' (X = betont)
    wiederholen: int = 1
    ab_takt: int = 1           # 1 = gleich am Anfang
    lautstaerke: int = 100     # 0..200
    panorama: int = 0          # -100 (links) .. 100 (rechts)
    effekte: dict = field(default_factory=dict)   # {'hall': 35, 'echo': 30} - Staerke 0..100


@dataclass
class Song:
    titel: str
    tempo: int = 120
    takt: int = 4              # Schlaege (Viertel) pro Takt
    spuren: list[Spur] = field(default_factory=list)


def _ganzzahl(wert, standard: int, lo: int, hi: int) -> int:
    try:
        n = int(round(float(wert)))
    except (TypeError, ValueError):
        return standard
    return max(lo, min(hi, n))


# Effekte je Spur - die eingebauten Effekt-Geraete von LMMS (wie im echten Studio im Kanalzug).
# name -> (Beschreibung, Standard-Staerke 0..100). Reihenfolge = Reihenfolge in der Effektkette.
EFFEKTE = {
    "warm": ("warmer, weicher Klang (nimmt scharfe Hoehen weg)", 50),
    "breit": ("Stereo-Breite (Spur klingt raeumlich breiter)", 50),
    "echo": ("Echo im Takt des Songs (punktierte Achtel)", 30),
    "hall": ("Hall/Raum (Konzertsaal-Gefuehl)", 35),
}
_EFFEKT_ALIASE = {"reverb": "hall", "raum": "hall", "raumhall": "hall", "halle": "hall", "nachhall": "hall",
                  "delay": "echo", "verzoegerung": "echo", "stereo": "breit", "weit": "breit",
                  "stereobreite": "breit", "weich": "warm", "dumpf": "warm", "tiefpass": "warm",
                  "lowpass": "warm"}


def effekte_parsen(roh) -> dict[str, int]:
    """'hall' / 'hall:60, echo' / ['hall', 'echo:20'] / {'hall': 60} -> {'hall': 60, 'echo': 30}.
    Staerke 0..100 (0 = aus). Unbekanntes -> StudioFehler mit den moeglichen Effekten."""
    if not roh:
        return {}
    eintraege: list[tuple[str, object]] = []
    if isinstance(roh, dict):
        eintraege = list(roh.items())
    else:
        teile = re.split(r"[,;]+", roh) if isinstance(roh, str) else list(roh)
        for teil in teile:
            if isinstance(teil, dict):
                eintraege.extend(teil.items())
                continue
            text = str(teil or "").strip()
            if not text:
                continue
            name, _, wert = text.partition(":")
            if not wert and "=" in name:
                name, _, wert = name.partition("=")
            eintraege.append((name, wert.strip() or None))
    aus: dict[str, int] = {}
    for name, wert in eintraege:
        k = _schluessel(str(name))
        k = _EFFEKT_ALIASE.get(k, k)
        if k not in EFFEKTE:
            raise StudioFehler(f"Effekt '{name}' kenne ich nicht - moeglich: {', '.join(EFFEKTE)} "
                               "(Staerke optional, z.B. 'hall:40').")
        staerke = EFFEKTE[k][1] if wert in (None, "", True) else _ganzzahl(wert, EFFEKTE[k][1], 0, 100)
        if staerke > 0:
            aus[k] = staerke
    return aus


def _spur_aus_dict(d: dict, nummer: int) -> list[Spur]:
    if not isinstance(d, dict):
        raise StudioFehler(f"Spur {nummer} ist kein Objekt (erwartet z.B. {{'instrument': 'klavier', 'noten': '...'}}).")
    gemeinsam = dict(
        wiederholen=_ganzzahl(d.get("wiederholen", 1), 1, 1, MAX_TAKTE),
        ab_takt=_ganzzahl(d.get("ab_takt", 1), 1, 1, MAX_TAKTE),
        lautstaerke=_ganzzahl(d.get("lautstaerke", 100), 100, 0, 200),
        panorama=_ganzzahl(d.get("panorama", 0), 0, -100, 100),
    )
    effekte = effekte_parsen(d.get("effekte"))
    name = str(d.get("name") or "").strip()
    kit = d.get("schlagzeug")
    if isinstance(kit, dict) and kit:
        # Ein ganzes Schlagzeug: je Klang eine eigene Spur (so arbeitet man auch im Studio).
        spuren = []
        for klang, muster in kit.items():
            spuren.append(Spur(name=f"{name or 'Beat'}: {klang}", instrument=str(klang),
                               schlag=str(muster or ""), effekte=dict(effekte), **gemeinsam))
        return spuren
    instrument = str(d.get("instrument") or "").strip()
    noten = str(d.get("noten") or "").strip()
    schlag = str(d.get("schlag") or "").strip()
    if not noten and not schlag:
        raise StudioFehler(f"Spur {nummer} ({name or instrument or '?'}) hat weder 'noten' noch 'schlag'.")
    return [Spur(name=name or instrument or f"Spur {nummer}", instrument=instrument,
                 noten=noten, schlag=schlag, effekte=effekte, **gemeinsam)]


def song_aus_dict(d: dict) -> Song:
    """Wandelt die Werkzeug-Eingabe in ein Song-Objekt. Wirft StudioFehler mit klarem Hinweis."""
    if not isinstance(d, dict):
        raise StudioFehler("Der Song muss ein Objekt sein (titel, tempo, spuren).")
    titel = str(d.get("titel") or "").strip() or "Stueck"
    roh = d.get("spuren")
    if isinstance(roh, str):
        try:
            roh = json.loads(roh)
        except ValueError as exc:
            raise StudioFehler(f"'spuren' ist kein gueltiges JSON: {exc}") from exc
    if not isinstance(roh, list) or not roh:
        raise StudioFehler("Der Song braucht mindestens eine Spur in 'spuren'.")
    spuren: list[Spur] = []
    for i, s in enumerate(roh, 1):
        spuren.extend(_spur_aus_dict(s, i))
    if len(spuren) > MAX_SPUREN:
        raise StudioFehler(f"Zu viele Spuren ({len(spuren)}) - hoechstens {MAX_SPUREN}.")
    return Song(titel=titel, tempo=_ganzzahl(d.get("tempo", 120), 120, 20, 300),
                takt=_ganzzahl(d.get("takt", 4), 4, 1, 16), spuren=spuren)


def spuren_aus_dict(d: dict) -> list[Spur]:
    """Eine Spur-Eingabe (auch ein ganzes Schlagzeug) -> Spuren."""
    return _spur_aus_dict(d, 1)


def instrument_anzeige(name: str, sf2: Path | None = None) -> str:
    k = katalog_schluessel(name)
    if sf2 is not None and k in GM_INSTRUMENTE:
        return GM_INSTRUMENTE[k][1]
    if sf2 is not None and _gm_programm(name) is not None:
        return f"General-MIDI-Instrument {_gm_programm(name)}"
    return INSTRUMENTE[k][0] if k else (name or "?")


def song_als_dict(song: Song) -> dict:
    return asdict(song)


def song_aus_gespeichert(d: dict) -> Song:
    """Laedt einen mit `song_als_dict` gespeicherten Song (Spuren sind schon aufgeloest)."""
    spuren = [Spur(**{k: v for k, v in s.items() if k in Spur.__dataclass_fields__}) for s in d.get("spuren", [])]
    for spur in spuren:
        try:
            spur.effekte = effekte_parsen(spur.effekte)
        except StudioFehler:
            spur.effekte = {}
    return Song(titel=d.get("titel") or "Stueck", tempo=int(d.get("tempo") or 120),
                takt=int(d.get("takt") or 4), spuren=spuren)


# ---------------------------------------------------------------------------------------------
# Noten -> Ticks
# ---------------------------------------------------------------------------------------------
def schlag_parsen(muster: str) -> list[tuple[int, int]]:
    """'x..xX...' -> [(schritt, lautstaerke)]. x/o = Schlag (100), X/O = betont (130),
    g = leise Geisternote (60); . - _ = Pause; | und Leerzeichen trennen nur optisch."""
    out = []
    schritt = 0
    for z in muster or "":
        if z in "| \t\n,":
            continue
        if z in "xo*":
            out.append((schritt, 100))
        elif z in "XO#":
            out.append((schritt, 130))
        elif z in "g":
            out.append((schritt, 60))
        schritt += 1
    return out


def _schritte(muster: str) -> int:
    return sum(1 for z in muster or "" if z not in "| \t\n,")


def _takt_ticks(song: Song) -> int:
    return song.takt * TICKS_VIERTEL


def spur_noten(spur: Spur) -> tuple[list[tuple[int, int, int, int]], int]:
    """Noten einer Spur als [(key, pos_ticks, len_ticks, vol)] fuer EIN Muster + Musterlaenge in Ticks
    (noch nicht auf volle Takte gerundet). Schlagzeug: len -192 = Sample ganz abspielen."""
    if spur.schlag:
        noten = [(GRUNDTON, s * TICKS_SCHRITT, -192, v) for s, v in schlag_parsen(spur.schlag)]
        return noten, _schritte(spur.schlag) * TICKS_SCHRITT
    from . import musik

    noten = []
    ende = 0
    for nummer, start, dauer, _vel in musik.noten_parsen(spur.noten):
        key = nummer - 12
        if not 0 <= key <= 119:
            continue
        pos = int(round(start * TICKS_VIERTEL))
        laenge = max(1, int(round(dauer * TICKS_VIERTEL)))
        noten.append((key, pos, laenge, 100))
        ende = max(ende, pos + laenge)
    # Pausen am Ende zaehlen mit (z.B. 'C4/1 R/3' = ein voller Takt).
    gesamt = 0.0
    for teil in (spur.noten or "").replace(",", " ").replace("|", " ").split():
        try:
            gesamt += float(teil.rsplit("/", 1)[1]) if "/" in teil else 1.0
        except ValueError:
            gesamt += 1.0
    return noten, max(ende, int(round(gesamt * TICKS_VIERTEL)))


def _muster_ticks(song: Song, roh_ticks: int) -> int:
    takt = _takt_ticks(song)
    return max(1, math.ceil(max(1, roh_ticks) / takt)) * takt


def song_takte(song: Song) -> int:
    """Laenge des ganzen Stuecks in Takten."""
    takt = _takt_ticks(song)
    ende = 0
    for spur in song.spuren:
        _noten, roh = spur_noten(spur)
        laenge = _muster_ticks(song, roh)
        ende = max(ende, (spur.ab_takt - 1) * takt + laenge * spur.wiederholen)
    return math.ceil(ende / takt) if ende else 0


def dauer_sekunden(song: Song) -> float:
    return song_takte(song) * song.takt * 60.0 / max(1, song.tempo)


def muster_hinweise(song: Song) -> list[str]:
    """Muster, die nicht in volle Takte passen (z.B. 16er-Schlagzeug im 3/4-Takt): sie werden auf volle Takte
    aufgefuellt, dazwischen entsteht Stille. Der Hinweis sagt der KI, wie sie es richtig schreibt."""
    hinweise = []
    schritte_takt = song.takt * TICKS_VIERTEL // TICKS_SCHRITT
    takt = _takt_ticks(song)
    for spur in song.spuren:
        if spur.schlag:
            n = _schritte(spur.schlag)
            if n % schritte_takt:
                hinweise.append(f"Spur '{spur.name}': Muster hat {n} Schritte, ein {song.takt}/4-Takt hat "
                                f"{schritte_takt} - es entsteht eine Luecke. Bitte {schritte_takt} (oder ein "
                                f"Vielfaches) Zeichen schreiben.")
        elif spur.noten:
            _noten, roh = spur_noten(spur)
            if roh % takt:
                viertel = roh / TICKS_VIERTEL
                hinweise.append(f"Spur '{spur.name}': Noten dauern {viertel:g} Viertel - kein voller "
                                f"{song.takt}/4-Takt, der Rest bis zum Taktende bleibt bei jeder Wiederholung still.")
    # Spuren, die lange vor dem Schluss aufhoeren (z.B. Schlagzeug nur im ersten Drittel) - oft ein
    # Rechenfehler bei 'wiederholen'. Nur ein Hinweis: ein bewusst kurzes Intro ist erlaubt.
    gesamt = song_takte(song)
    for spur in song.spuren:
        _noten, roh = spur_noten(spur)
        ende = (spur.ab_takt - 1) + _muster_ticks(song, roh) // takt * spur.wiederholen
        if gesamt >= 8 and ende <= gesamt * 0.75 and ende < gesamt - 4:
            hinweise.append(f"Spur '{spur.name}' hoert schon nach Takt {ende} auf, der Song geht bis Takt "
                            f"{gesamt} - gewollt? Sonst 'wiederholen' erhoehen.")
    return hinweise


# ---------------------------------------------------------------------------------------------
# Projekt-XML
# ---------------------------------------------------------------------------------------------
_HUELLKURVE = ('lspd_denominator="4" sustain="0.5" pdel="0" userwavefile="" dec="0.5" lamt="0" latt="0" '
               'rel="0.1" amt="0" x100="0" att="0" lpdel="0" hold="0.5" lspd_syncmode="0" lshp="0" lspd="0.1" '
               'ctlenvamt="0" lspd_numerator="4"')
_STANDARD_TEILE = (
    '<eldata fres="0.5" ftype="0" fcut="14000" fwet="0">'
    f'<elvol {_HUELLKURVE}/><elcut {_HUELLKURVE}/><elres {_HUELLKURVE}/></eldata>'
    '<chordcreator chord="0" chordrange="1" chord-enabled="0"/>'
    '<arpeggiator arptime="100" arprange="1" arpskip="0" arptime_denominator="4" arptime_syncmode="0" '
    'arpmode="0" arpcycle="0" arp-enabled="0" arp="0" arptime_numerator="4" arpdir="0" arpmiss="0" arpgate="100"/>'
    '<midiport inputcontroller="0" fixedoutputvelocity="-1" inputchannel="0" outputcontroller="0" writable="0" '
    'outputchannel="1" fixedinputvelocity="-1" fixedoutputnote="-1" outputprogram="1" basevelocity="63" readable="0"/>'
    '<fxchain numofeffects="0" enabled="0"/>'
)
_TRIPLEOSC = ('<tripleoscillator phoffset2="0" userwavefile0="" finer0="0" userwavefile1="" finer1="0" '
              'userwavefile2="" finer2="0" coarse0="0" coarse1="-12" coarse2="-24" finel0="0" finel1="0" '
              'modalgo1="2" modalgo2="2" finel2="0" pan0="0" modalgo3="2" pan1="0" stphdetun0="0" pan2="0" '
              'stphdetun1="0" wavetype0="0" stphdetun2="0" wavetype1="0" wavetype2="0" vol0="33" vol1="33" '
              'phoffset0="0" phoffset1="0" vol2="33"/>')
_ZYN_ATTR = {"portamento": "0", "filterfreq": "64", "filterq": "64", "bandwidth": "64", "fmgain": "127",
             "rescenterfreq": "64", "resbandwidth": "64", "forwardmidicc": "1", "modifiedcontrollers": ""}


def _instrumenttrack_basis(vol: int, pan: int) -> ET.Element:
    it = ET.Element("instrumenttrack", {
        "pan": str(pan), "fxch": "0", "usemasterpitch": "1", "pitchrange": "1", "pitch": "0",
        "basenote": str(GRUNDTON), "vol": str(vol)})
    return it


def _standard_teile() -> list[ET.Element]:
    return list(ET.fromstring(f"<x>{_STANDARD_TEILE}</x>"))


def _zyn_instrument(xiz: Path) -> ET.Element:
    """ZynAddSubFX mit dem Instrument aus einer .xiz-Datei (gzip-XML) in Teil 0."""
    roh = xiz.read_bytes()
    try:
        text = gzip.decompress(roh).decode("utf-8", "replace")
    except OSError:
        text = roh.decode("utf-8", "replace")
    text = re.sub(r"<\?xml[^>]*\?>|<!DOCTYPE[^>]*>", "", text)
    quelle = ET.fromstring(text.strip())
    instrument = quelle.find("INSTRUMENT")
    if instrument is None:
        raise StudioFehler(f"Im Preset {xiz.name} fehlt das Instrument.")
    zyn = ET.Element("zynaddsubfx", dict(_ZYN_ATTR))
    daten = ET.SubElement(zyn, "ZynAddSubFX-data", {
        "version-major": "2", "version-minor": "4", "version-revision": "1",
        "ZynAddSubFX-author": "Nasca Octavian Paul"})
    master = ET.SubElement(daten, "MASTER")
    # Zyn-Lautstaerke: 96 = 0 dB, 127 = +13 dB. Etwas lauter als Zyn-Standard, damit leise Presets
    # (Streicher, Chor) beim Abmischen nicht an die LMMS-Obergrenze 200 % stossen.
    ET.SubElement(master, "par", {"name": "volume", "value": "96"})
    teil = ET.SubElement(master, "PART", {"id": "0"})
    ET.SubElement(teil, "par_bool", {"name": "enabled", "value": "yes"})
    ET.SubElement(teil, "par", {"name": "volume", "value": "110"})
    ET.SubElement(teil, "par", {"name": "min_key", "value": "0"})
    ET.SubElement(teil, "par", {"name": "max_key", "value": "127"})
    teil.append(instrument)
    hulle = ET.Element("instrument", {"name": "zynaddsubfx"})
    hulle.append(zyn)
    return hulle


def _xpf_instrumenttrack(xpf: Path, faktor: float, pan: int, tonal: bool) -> ET.Element:
    """Instrument-Spur aus einem LMMS-Preset. Tonal: Grundton auf A4 (Noten klingen wie geschrieben);
    fuer Schlagzeug bleibt der Grundton des Presets (er gehoert zum Klang, z.B. Kicker-Trommeln)."""
    wurzel = ET.fromstring(xpf.read_text(encoding="utf-8", errors="replace").split("?>", 1)[-1]
                           .split("<!DOCTYPE lmms-project>", 1)[-1].strip())
    it = wurzel.find(".//instrumenttrack")
    if it is None:
        raise StudioFehler(f"Das Preset {xpf.name} hat keine Instrument-Daten.")
    preset_vol = _ganzzahl(it.get("vol", 100), 100, 0, 200)
    it.set("vol", str(_vol(preset_vol * faktor)))
    it.set("pan", str(pan))
    if tonal:
        it.set("basenote", str(GRUNDTON))
    it.set("fxch", "0")
    it.set("usemasterpitch", "1")
    return it


def _vol(wert: float) -> int:
    return max(0, min(200, int(round(wert))))


def quelle_zerlegen(quelle: str) -> tuple[str, str, int]:
    """'zyn:Bank/Datei.xiz#-12' -> ('zyn', 'Bank/Datei.xiz', -12). Die Zahl hinter # gleicht Presets aus,
    die eine Oktave daneben klingen (gemessen), damit jede Note so klingt, wie sie geschrieben ist."""
    art, _, rest = quelle.partition(":")
    rel, _, korr = rest.partition("#")
    try:
        halbtoene = int(korr) if korr else 0
    except ValueError:
        halbtoene = 0
    return art, rel, halbtoene


def _sf2_instrument(sf2: Path, bank: int, programm: int, schlagzeug: bool) -> ET.Element:
    """LMMS-SoundFont-Player mit einer echten Aufnahme. Etwas Raumhall (wie ein Zimmer, nicht wie eine
    Kirche) - trockene Samples klingen sonst nach Computer; Schlagzeug bekommt weniger davon."""
    hulle = ET.Element("instrument", {"name": "sf2player"})
    ET.SubElement(hulle, "sf2player", {
        "src": Path(sf2).as_posix(), "bank": str(bank), "patch": str(programm), "gain": "1",
        "reverbOn": "1", "reverbRoomSize": "0.35" if schlagzeug else "0.5", "reverbDamping": "0.5",
        "reverbWidth": "0.8", "reverbLevel": "0.2" if schlagzeug else "0.35",
        "chorusOn": "0", "chorusNum": "3", "chorusLevel": "2", "chorusSpeed": "0.3", "chorusDepth": "8"})
    return hulle


def sf2_quelle(quelle: str) -> tuple[int, int, int | None] | None:
    """'sf2:0/24' -> (0, 24, None); 'sf2:128/0@36' -> (128, 0, 36); sonst None."""
    m = re.fullmatch(r"sf2:(\d+)/(\d+)(?:@(\d+))?", quelle or "")
    if not m:
        return None
    return int(m.group(1)), int(m.group(2)), (int(m.group(3)) if m.group(3) else None)


def instrumenttrack(quelle: str, daten: Path | None, faktor: float = 1.0, panorama: int = 0,
                    tonal: bool = True, sf2: Path | None = None) -> ET.Element:
    """Baut das <instrumenttrack>-Element fuer eine Quelle ('sf2:', 'zyn:', 'xpf:', 'sample:').
    faktor = Lautstaerke-Faktor (1.0 = normal)."""
    art, rel, korrektur = quelle_zerlegen(quelle)
    faktor = max(0.0, float(faktor))
    gm = sf2_quelle(quelle)
    if gm is not None and sf2 is not None:
        # LMMS rechnet fuer die SoundFont die MIDI-Note aus der Frequenz: Grundton 57 = A4 = Note 69,
        # also klingt jede Note wie geschrieben.
        bank, programm, _note = gm
        it = _instrumenttrack_basis(_vol(100 * faktor), panorama)
        it.append(_sf2_instrument(sf2, bank, programm, bank == 128))
        it.extend(_standard_teile())
        port = it.find("midiport")
        if port is not None:
            port.set("basevelocity", str(SF2_ANSCHLAG))
        return it
    if art == "xpf" and daten is not None and (daten / "presets" / rel).is_file():
        it = _xpf_instrumenttrack(daten / "presets" / rel, faktor, panorama, tonal)
        if tonal and korrektur:
            it.set("basenote", str(GRUNDTON + korrektur))
        return it
    it = _instrumenttrack_basis(_vol(100 * faktor), panorama)
    if art == "zyn" and daten is not None and (daten / "presets" / "ZynAddSubFX" / rel).is_file():
        # LMMS 1.2 reicht ZynAddSubFX die Taste eine Oktave zu tief weiter (gemessen: A4 -> 220 Hz).
        # Grundton 45 statt 57 gleicht das aus, die Noten bleiben im Piano-Roll wie geschrieben.
        it.set("basenote", str(GRUNDTON - 12 + korrektur))
        it.append(_zyn_instrument(daten / "presets" / "ZynAddSubFX" / rel))
    elif art == "sample":
        inst = ET.SubElement(it, "instrument", {"name": "audiofileprocessor"})
        ET.SubElement(inst, "audiofileprocessor", {
            "src": rel, "amp": "100", "stutter": "0", "interp": "1", "reversed": "0", "looped": "0",
            "sframe": "0", "lframe": "0", "eframe": "1"})
    else:
        # Preset fehlt (andere LMMS-Version?) -> einfacher Grundklang statt Abbruch.
        inst = ET.SubElement(it, "instrument", {"name": "tripleoscillator"})
        inst.append(ET.fromstring(_TRIPLEOSC))
    it.extend(_standard_teile())
    return it


def _effekt_element(art: str, staerke: int, tempo: int) -> ET.Element:
    """Ein LMMS-Effekt-Geraet als <effect>. autoquit 8000 ms: Hall/Echo duerfen ausklingen, statt
    abgeschnitten zu werden, sobald die Spur still ist."""
    s = max(0, min(100, int(staerke))) / 100.0
    attr = {"name": "", "on": "1", "wet": "1", "gate": "0", "autoquit": "8000", "autoquit_numerator": "4",
            "autoquit_denominator": "4", "syncmode": "0"}
    if art == "hall":
        # Ausgang = (1-wet) * trocken + wet * Hall -> wet ist der Hall-Anteil.
        attr.update(name="reverbsc", wet=f"{0.08 + 0.5 * s:.3f}")
        el = ET.Element("effect", attr)
        ET.SubElement(el, "ReverbSCControls", {"input_gain": "0", "size": f"{0.72 + 0.22 * s:.3f}",
                                               "color": "10000", "output_gain": "0"})
    elif art == "echo":
        zeit = 60.0 / max(20, int(tempo or 120)) * 0.75          # punktierte Achtel - klingt im Takt
        attr.update(name="delay", wet=f"{0.08 + 0.4 * s:.3f}")
        el = ET.Element("effect", attr)
        ET.SubElement(el, "Delay", {
            "DelayTimeSamples": f"{zeit:.4f}", "DelayTimeSamples_numerator": "4",
            "DelayTimeSamples_denominator": "4", "FeebackAmount": f"{0.15 + 0.45 * s:.3f}",
            "LfoFrequency": "2", "LfoFrequency_numerator": "4", "LfoFrequency_denominator": "4",
            "LfoAmount": "0", "LfoAmount_numerator": "4", "LfoAmount_denominator": "4",
            "OutGain": "0", "syncmode": "0"})
    elif art == "breit":
        attr.update(name="stereoenhancer")
        el = ET.Element("effect", attr)
        ET.SubElement(el, "stereoenhancercontrols", {"width": str(round(40 + 140 * s))})
    elif art == "warm":
        attr.update(name="dualfilter")
        el = ET.Element("effect", attr)
        ET.SubElement(el, "DualFilterControls", {      # Filter 1 = Tiefpass, nur Filter 1 hoerbar (mix -1)
            "filter1": "0", "cut1": str(round(9000 - 7000 * s)), "res1": "0.5", "gain1": "100",
            "enabled1": "1", "filter2": "0", "cut2": "7000", "res2": "0.5", "gain2": "100",
            "enabled2": "0", "mix": "-1"})
    else:
        raise StudioFehler(f"Effekt '{art}' kenne ich nicht.")
    ET.SubElement(el, "key")
    return el


def effektkette_setzen(it: ET.Element, effekte: dict[str, int], tempo: int) -> None:
    """Haengt die Effekte (Reihenfolge wie im Studio: Klang -> Breite -> Echo -> Hall) an die
    Effektkette der Instrument-Spur - vorhandene Effekte eines Presets bleiben davor erhalten."""
    if not effekte:
        return
    kette = it.find("fxchain")
    if kette is None:
        kette = ET.SubElement(it, "fxchain", {"numofeffects": "0", "enabled": "0"})
    for art in EFFEKTE:
        if effekte.get(art):
            kette.append(_effekt_element(art, effekte[art], tempo))
    kette.set("numofeffects", str(len(kette.findall("effect"))))
    kette.set("enabled", "1")


def _lebendig(noten: list, spur: Spur, takt: int, angeschlagen: bool) -> list:
    """Macht gespielte Noten menschlicher: Betonung nach Taktschwerpunkt (Eins am staerksten, Nachschlaege
    leiser), kleine Schwankung im Anschlag und - bei Saiteninstrumenten - Akkorde wie mit der Hand
    angeschlagen (jede Saite ein paar Millisekunden spaeter). Gleiche Spur = gleiches Ergebnis."""
    zufall = random.Random(zlib.crc32(f"{spur.name}|{spur.instrument}".encode("utf-8")))
    aus = []
    akkord_index: dict[int, int] = {}
    for key, pos, laenge, vol in noten:
        if pos % takt == 0:
            betonung = 1.08
        elif pos % TICKS_VIERTEL == 0:
            betonung = 1.0
        else:
            betonung = 0.92
        neu_vol = _vol(vol * betonung * (1.0 + zufall.uniform(-0.07, 0.07)))
        versatz = 0
        if angeschlagen and laenge > 6:
            versatz = akkord_index.get(pos, 0)
            akkord_index[pos] = versatz + 1
        aus.append((key, pos + versatz, laenge - versatz if laenge > 0 else laenge, max(1, neu_vol)))
    return aus


def projekt_xml(song: Song, daten: Path | None = None, pegel: list[float] | None = None,
                mastervol: int = 100, nur_spur: int | None = None, sf2: Path | None = None) -> str:
    """Das komplette LMMS-Projekt (.mmp) als Text.

    pegel: Lautstaerke-Faktor je Spur aus dem automatischen Abmischen (Standard 1.0).
    nur_spur: nur diese Spur (Index) - fuer Messungen.
    sf2: SoundFont fuer echte Instrumente (None = Synthesizer/LMMS-Presets)."""
    wurzel = ET.Element("lmms-project", {"version": "1.0", "creator": "LMMS", "creatorversion": "1.2.2",
                                         "type": "song"})
    ET.SubElement(wurzel, "head", {"timesig_numerator": str(song.takt), "timesig_denominator": "4",
                                    "bpm": str(song.tempo), "mastervol": str(_vol(mastervol)),
                                    "masterpitch": "0"})
    song_el = ET.SubElement(wurzel, "song")
    tc = ET.SubElement(song_el, "trackcontainer", {"type": "song", "visible": "1", "x": "5", "y": "5",
                                                   "width": "720", "height": "380", "maximized": "0",
                                                   "minimized": "0"})
    takt = _takt_ticks(song)
    for index, spur in enumerate(song.spuren):
        if nur_spur is not None and index != nur_spur:
            continue
        _anzeige, quelle = instrument_finden(spur.instrument, daten, sf2)
        faktor = spur.lautstaerke / 100.0 * (pegel[index] if pegel and index < len(pegel) else 1.0)
        it = instrumenttrack(quelle, daten, faktor, spur.panorama, tonal=not spur.schlag, sf2=sf2)
        effektkette_setzen(it, spur.effekte, song.tempo)
        track = ET.SubElement(tc, "track", {"type": "0", "name": spur.name[:60], "muted": "0", "solo": "0"})
        track.append(it)
        noten, roh = spur_noten(spur)
        gm = sf2_quelle(quelle) if sf2 is not None else None
        if spur.schlag and gm is not None and gm[2] is not None:
            # General-MIDI-Schlagzeug: jede Trommel ist eine Taste (Note = MIDI - 12, Grundton 57).
            # Feste Laenge statt "Sample ganz": Becken klingen lang, Trommeln kurz aus.
            taste = gm[2] - 12
            dauer = 4 * TICKS_VIERTEL if gm[2] in _NACHKLANG_LANG else TICKS_VIERTEL
            noten = [(taste, pos, dauer, vol) for _k, pos, _l, vol in noten]
        elif spur.schlag:
            # Schlagzeug spielt auf dem Grundton seines Instruments (Sample/Trommel unverstimmt).
            grund = _ganzzahl(it.get("basenote", GRUNDTON), GRUNDTON, 0, 119)
            noten = [(grund, pos, laenge, vol) for _k, pos, laenge, vol in noten]
        if gm is not None:
            noten = _lebendig(noten, spur, takt, katalog_schluessel(spur.instrument) in _ANGESCHLAGEN)
        laenge = _muster_ticks(song, roh)
        for i in range(spur.wiederholen):
            pos = (spur.ab_takt - 1) * takt + i * laenge
            muster = ET.SubElement(track, "pattern", {
                "type": "1", "name": spur.name[:60], "pos": str(pos), "len": str(laenge),
                "steps": "16", "muted": "0"})
            for key, npos, nlen, vol in noten:
                ET.SubElement(muster, "note", {"key": str(key), "pos": str(npos), "len": str(nlen),
                                               "vol": str(vol), "pan": "0"})
    ET.SubElement(song_el, "timeline", {"lp0pos": "0", "lp1pos": str(max(1, song_takte(song)) * takt),
                                        "lpstate": "0"})
    ET.indent(wurzel, space=" ")
    return ('<?xml version="1.0"?>\n<!DOCTYPE lmms-project>\n'
            + ET.tostring(wurzel, encoding="unicode") + "\n")


# ---------------------------------------------------------------------------------------------
# LMMS finden, installieren, rendern, oeffnen
# ---------------------------------------------------------------------------------------------
def finde_lmms(sucher=None) -> Path | None:
    """Pfad zu lmms.exe (oder None). `sucher(muster)->Treffer` injizierbar (Tests)."""
    from . import musikstudio

    for name, pfad in musikstudio.finde_studios(sucher):
        if name == "LMMS":
            return Path(pfad)
    if sucher is None:
        for p in (Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "LMMS" / "lmms.exe",):
            if p.is_file():
                return p
        gefunden = shutil.which("lmms")
        if gefunden:
            return Path(gefunden)
    return None


def daten_ordner(exe: Path | None) -> Path | None:
    if exe is None:
        return None
    for kandidat in (exe.parent / "data", exe.parent.parent / "share" / "lmms"):
        if (kandidat / "presets").is_dir():
            return kandidat
    return None


def installiere(run=None) -> tuple[bool, str]:
    """LMMS per winget installieren. `run(args)->CompletedProcess` injizierbar. -> (ok, Text)."""
    runner = run or (lambda args: subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=900))
    if run is None and sys.platform == "win32" and not shutil.which("winget"):
        return False, f"Zum Installieren brauche ich 'winget'. LMMS gibt es sonst hier: {DOWNLOAD_URL}"
    try:
        r = runner(["winget", "install", "-e", "--id", WINGET_ID, "--accept-package-agreements",
                    "--accept-source-agreements", "--disable-interactivity", "--silent"])
    except Exception as exc:  # noqa: BLE001
        return False, f"Das Installieren von LMMS ging schief: {exc}. Manuell: {DOWNLOAD_URL}"
    text = ((getattr(r, "stdout", "") or "") + (getattr(r, "stderr", "") or "")).strip()
    if getattr(r, "returncode", 1) == 0 or "already installed" in text.lower() or "bereits installiert" in text.lower():
        return True, "LMMS ist installiert."
    return False, f"Das Installieren von LMMS ging schief (winget). Manuell: {DOWNLOAD_URL}\n{text[-400:]}"


def _lmms(exe: Path, args: list, run=None, timeout: int = 600):
    runner = run or (lambda a: subprocess.run(
        a, capture_output=True, text=True, errors="replace", timeout=timeout,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
    try:
        return runner([str(exe)] + [str(x) for x in args])
    except subprocess.TimeoutExpired as exc:
        raise StudioFehler(f"LMMS hat zu lange gebraucht (ueber {timeout} s) - Stueck kuerzer machen?") from exc
    except OSError as exc:
        raise StudioFehler(f"LMMS liess sich nicht starten: {exc}") from exc


def rendern(exe: Path, mmp: Path, ziel: Path, fmt: str = "wav", run=None, timeout: int = 600,
            gleitkomma: bool = False) -> Path:
    """Laesst LMMS das Projekt zu einer Audiodatei abmischen. Wirft StudioFehler."""
    fmt = (fmt or "wav").lower()
    if fmt not in FORMATE:
        raise StudioFehler(f"Format '{fmt}' kann ich nicht - moeglich: {', '.join(FORMATE)}.")
    ziel = Path(ziel)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    if ziel.exists():
        ziel.unlink()
    # -o muss NACH der Projektdatei stehen; LMMS ersetzt die Endung durch die von -f.
    args = ["render", mmp, "-o", ziel, "-f", fmt] + (["-a"] if gleitkomma else [])
    r = _lmms(exe, args, run, timeout)
    if not ziel.is_file() or ziel.stat().st_size < 1000:
        text = ((getattr(r, "stdout", "") or "") + (getattr(r, "stderr", "") or "")).strip()
        raise StudioFehler("LMMS hat keine Audiodatei erzeugt." + (f"\n{text[-300:]}" if text else ""))
    return ziel


# ---------------------------------------------------------------------------------------------
# Automatisch abmischen: jede Spur einmal messen, Lautstaerken staffeln, Summe nicht uebersteuern
# ---------------------------------------------------------------------------------------------
# Ziel-Lautheit (RMS der klingenden Stellen) je Rolle - grobe Staffelung wie beim Tontechniker.
ZIEL_RMS = {"kick": 0.24, "snare": 0.16, "tom": 0.13, "becken": 0.07, "hihat": 0.07,
            "bass": 0.15, "melodie": 0.12, "begleitung": 0.10, "flaeche": 0.08}
ZIEL_SPITZE = 0.89          # Summe: etwa -1 dB unter Vollaussteuerung
ROLLEN = {
    "kick": "kick", "kick_hart": "kick", "kick_hiphop": "kick", "kick_akustisch": "kick",
    "snare": "snare", "snare_hiphop": "snare", "snare_akustisch": "snare", "clap": "snare", "rim": "snare",
    "tom_hoch": "tom", "tom_mittel": "tom", "tom_tief": "tom", "crash": "becken", "ride": "becken",
    "hihat": "hihat", "hihat_offen": "hihat", "shaker": "hihat", "hihat_pedal": "hihat", "tamburin": "hihat",
    "cowbell": "hihat",
    "bass": "bass", "bass_analog": "bass", "synth_bass": "bass", "acid_bass": "bass", "sub_bass": "bass",
    "bass_gepickt": "bass", "akustikbass": "bass", "fretless": "bass", "slap_bass": "bass", "tuba": "bass",
    "saxophon": "melodie", "tenorsaxophon": "melodie", "oboe": "melodie", "mundharmonika": "melodie",
    "angezerrte_gitarre": "melodie",
    "floete": "melodie", "panfloete": "melodie", "klarinette": "melodie", "trompete": "melodie",
    "geige": "melodie", "synth_lead": "melodie", "chiptune": "melodie", "e_gitarre": "melodie",
    "verzerrte_gitarre": "melodie",
    "streicher": "flaeche", "streicher_dunkel": "flaeche", "chor": "flaeche", "chor_ooh": "flaeche",
    "flaeche": "flaeche", "flaeche_analog": "flaeche", "synth_pad": "flaeche", "kirchenorgel": "flaeche",
}


def katalog_schluessel(name: str) -> str | None:
    s = _schluessel(name)
    s = ALIASE.get(s, ALIASE.get((name or "").strip().lower(), s))
    for k in (s, s.replace("-", "_")):
        if k in INSTRUMENTE:
            return k
    return None


def spur_rolle(spur: Spur) -> str:
    """Rolle im Mix: aus dem Katalog; einstimmige, hohe Begleit-Instrumente spielen die Melodie."""
    rolle = ROLLEN.get(katalog_schluessel(spur.instrument) or "")
    if rolle:
        return rolle
    if spur.schlag:
        return "snare"
    if "+" not in (spur.noten or ""):
        from . import musik

        hoehen = [n for n, _s, _d, _v in musik.noten_parsen(spur.noten)]
        if hoehen and sum(hoehen) / len(hoehen) >= 60:
            return "melodie"
    return "begleitung"


def wav_lesen(pfad: Path) -> tuple[array, float, int, int]:
    """WAV (16/32 Bit Ganzzahl oder 32 Bit Gleitkomma) -> (Samples verschraenkt, Skala, Rate, Kanaele)."""
    roh = Path(pfad).read_bytes()
    if roh[:4] != b"RIFF" or roh[8:12] != b"WAVE":
        raise StudioFehler(f"{Path(pfad).name} ist keine WAV-Datei.")
    pos, fmt, daten = 12, None, b""
    while pos + 8 <= len(roh):
        cid = roh[pos:pos + 4]
        groesse = struct.unpack("<I", roh[pos + 4:pos + 8])[0]
        inhalt = roh[pos + 8:pos + 8 + groesse]
        if cid == b"fmt ":
            fmt = struct.unpack("<HHIIHH", inhalt[:16])
            if fmt[0] == 0xFFFE and len(inhalt) >= 26:          # WAVE_FORMAT_EXTENSIBLE
                fmt = (struct.unpack("<H", inhalt[24:26])[0],) + fmt[1:]
        elif cid == b"data":
            daten = inhalt
        pos += 8 + groesse + (groesse & 1)
    if fmt is None:
        raise StudioFehler(f"{Path(pfad).name}: WAV ohne Formatangabe.")
    tag, kanaele, rate, _bps, _align, bits = fmt
    if tag == 3 and bits == 32:
        werte, skala = array("f"), 1.0
    elif tag == 1 and bits == 16:
        werte, skala = array("h"), 1 / 32768
    elif tag == 1 and bits == 32:
        werte, skala = array("i"), 1 / 2147483648
    else:
        raise StudioFehler(f"{Path(pfad).name}: WAV-Format {tag}/{bits} Bit kann ich nicht messen.")
    werte.frombytes(daten[:len(daten) - len(daten) % werte.itemsize])
    if sys.byteorder != "little":
        werte.byteswap()
    return werte, skala, rate, max(1, kanaele)


def pegel_messen(werte, skala: float, rate: int, kanaele: int, von: float = 0.0,
                 bis: float | None = None) -> tuple[float, float]:
    """(RMS der klingenden Stellen, Spitze) im Zeitfenster [von, bis) Sekunden. Klingend = 50-ms-Bloecke
    hoechstens 30 dB unter dem lautesten Block."""
    a = int(von * rate) * kanaele
    e = len(werte) if bis is None else min(len(werte), int(bis * rate) * kanaele)
    if e <= a:
        return 0.0, 0.0
    block = max(kanaele, int(0.05 * rate) * kanaele)
    energien = []
    spitze = 0.0
    for i in range(a, e, block):
        stueck = werte[i:min(e, i + block)]
        if not stueck:
            continue
        spitze = max(spitze, max(stueck), -min(stueck))
        energien.append(math.sumprod(stueck, stueck) / len(stueck))
    if not energien:
        return 0.0, 0.0
    grenze = max(energien) * 1e-3
    aktiv = [x for x in energien if x > grenze] or energien
    return math.sqrt(sum(aktiv) / len(aktiv)) * skala, float(spitze) * skala


def _sekunden(song: Song, ticks: int) -> float:
    return ticks / TICKS_VIERTEL * 60.0 / max(1, song.tempo)


def abmischen(exe: Path, song: Song, daten: Path | None, arbeit: Path, run=None,
              sf2: Path | None = None) -> tuple[list[float], list[str]]:
    """Misst jede Spur (je EIN Muster, alle nacheinander in einem einzigen Probelauf) und gibt Faktoren
    zurueck, mit denen die Spuren zueinander passen. -> (pegel je Spur, Hinweise)."""
    takt = _takt_ticks(song)
    mess_spuren, fenster = [], []
    start_takt = 1
    for spur in song.spuren:
        _noten, roh = spur_noten(spur)
        takte = _muster_ticks(song, roh) // takt
        kopie = Spur(**{**asdict(spur), "wiederholen": 1, "ab_takt": start_takt, "lautstaerke": 100,
                        "panorama": 0})
        mess_spuren.append(kopie)
        von = (start_takt - 1) * takt
        fenster.append((_sekunden(song, von), _sekunden(song, von + takte * takt)))
        start_takt += takte + 1          # ein Takt Luft, damit Nachklang nicht in die naechste Messung faellt
    messung = Song(titel=song.titel, tempo=song.tempo, takt=song.takt, spuren=mess_spuren)
    arbeit.mkdir(parents=True, exist_ok=True)
    mmp = arbeit / "messung.mmp"
    mmp.write_text(projekt_xml(messung, daten, sf2=sf2), encoding="utf-8")
    wav = rendern(exe, mmp, arbeit / "messung.wav", "wav", run, gleitkomma=True)
    werte, skala, rate, kanaele = wav_lesen(wav)
    pegel, hinweise = [], []
    for spur, (von, bis) in zip(song.spuren, fenster):
        rms, _spitze = pegel_messen(werte, skala, rate, kanaele, von, bis)
        if rms < 1e-5:
            hinweise.append(f"Spur '{spur.name}' ist stumm - liegen die Noten im hoerbaren Bereich (C0-B8)?")
            pegel.append(1.0)
            continue
        pegel.append(max(0.02, min(50.0, ZIEL_RMS[spur_rolle(spur)] / rms)))
    return pegel, hinweise


def produzieren(exe: Path, daten: Path | None, song: Song, ws: Path, fmt: str = "wav",
                run=None, sf2: Path | None = None) -> dict:
    """Projekt bauen, automatisch abmischen, speichern und mit LMMS fertig rendern.
    sf2: SoundFont fuer echte Instrumente (None = Synthesizer/LMMS-Presets).
    -> {'mmp', 'audio', 'takte', 'sekunden', 'hinweise'}"""
    if not song.spuren:
        raise StudioFehler("Der Song hat keine Spuren mehr.")
    mmp, js = projekt_pfade(ws, song.titel)
    arbeit = mmp.parent / ".arbeit"
    try:
        pegel, hinweise = abmischen(exe, song, daten, arbeit, run, sf2)
        probe = arbeit / "mix.mmp"
        probe.write_text(projekt_xml(song, daten, pegel, sf2=sf2), encoding="utf-8")
        mix = rendern(exe, probe, arbeit / "mix.wav", "wav", run, gleitkomma=True)
        _rms, spitze = pegel_messen(*wav_lesen(mix))
        master = max(5, min(200, int(round(100 * ZIEL_SPITZE / spitze)))) if spitze > 1e-4 else 100
        mmp.parent.mkdir(parents=True, exist_ok=True)
        mmp.write_text(projekt_xml(song, daten, pegel, master, sf2=sf2), encoding="utf-8")
        gespeichert = {**song_als_dict(song), "pegel": [round(x, 4) for x in pegel], "master": master}
        js.write_text(json.dumps(gespeichert, ensure_ascii=False, indent=1), encoding="utf-8")
        audio = rendern(exe, mmp, Path(ws) / "musik" / f"{dateiname(song.titel)}.{fmt}", fmt, run)
    finally:
        shutil.rmtree(arbeit, ignore_errors=True)
    return {"mmp": mmp, "audio": audio, "takte": song_takte(song), "sekunden": dauer_sekunden(song),
            "hinweise": muster_hinweise(song) + hinweise}


def oeffnen(exe: Path, mmp: Path) -> None:
    """Das Projekt sichtbar in LMMS oeffnen."""
    subprocess.Popen([str(exe), str(mmp)])  # noqa: S603 - bewusst: Studio starten


# ---------------------------------------------------------------------------------------------
# Ablage im Arbeitsordner: musik/studio/<name>.mmp + <name>.song.json, Audio unter musik/
# ---------------------------------------------------------------------------------------------
def dateiname(titel: str) -> str:
    sicher = "".join(c for c in (titel or "") if c.isalnum() or c in " -_").strip()[:50] or "stueck"
    return sicher.replace(" ", "_")


def projekt_pfade(ws: Path, titel: str) -> tuple[Path, Path]:
    ordner = Path(ws) / "musik" / "studio"
    name = dateiname(titel)
    return ordner / f"{name}.mmp", ordner / f"{name}.song.json"


def speichern(ws: Path, song: Song, daten: Path | None) -> Path:
    mmp, js = projekt_pfade(ws, song.titel)
    mmp.parent.mkdir(parents=True, exist_ok=True)
    mmp.write_text(projekt_xml(song, daten), encoding="utf-8")
    js.write_text(json.dumps(song_als_dict(song), ensure_ascii=False, indent=1), encoding="utf-8")
    return mmp


def laden(ws: Path, titel: str) -> Song:
    _mmp, js = projekt_pfade(ws, titel)
    if not js.is_file():
        vorhanden = sorted(p.name[:-len(".song.json")] for p in js.parent.glob("*.song.json")) if js.parent.is_dir() else []
        extra = f" Vorhanden: {', '.join(vorhanden)}." if vorhanden else ""
        raise StudioFehler(f"Einen Song '{titel}' gibt es noch nicht.{extra}")
    return song_aus_gespeichert(json.loads(js.read_text(encoding="utf-8")))


def katalog_text() -> str:
    gruppen = {"Tasten": [], "Streicher/Chor/Flaechen": [], "Blaeser": [], "Saiten": [], "Bass": [],
               "Synth": [], "Schlagzeug": []}
    reihenfolge = list(gruppen)
    grenzen = {"klavier": 0, "streicher": 1, "floete": 2, "gitarre": 3, "bass": 4, "synth_lead": 5, "kick": 6}
    aktuell = 0
    for key, (anzeige, _q) in INSTRUMENTE.items():
        aktuell = grenzen.get(key, aktuell)
        gruppen[reihenfolge[aktuell]].append(f"{key} ({anzeige})")
    return "\n".join(f"{g}: " + ", ".join(e) for g, e in gruppen.items() if e)


def songs_auflisten(ws: Path) -> list[str]:
    ordner = Path(ws) / "musik" / "studio"
    if not ordner.is_dir():
        return []
    return sorted(p.name[:-len(".song.json")] for p in ordner.glob("*.song.json"))


def presets_suchen(daten: Path, suche: str, grenze: int = 40) -> list[str]:
    """LMMS-Presets (.xiz/.xpf) und Samples (.ogg/.wav), deren Pfad das Suchwort enthaelt."""
    such = _schluessel(suche).replace("_", "")
    if not such:
        return []
    treffer = []
    for basis, muster in ((daten / "presets", "*.x*"), (daten / "samples", "*.ogg"), (daten / "samples", "*.wav")):
        if not basis.is_dir():
            continue
        for p in sorted(basis.rglob(muster)):
            rel = p.relative_to(basis).with_suffix("").as_posix()
            if such in _schluessel(rel).replace("_", "").replace("-", ""):
                treffer.append(rel)
                if len(treffer) >= grenze:
                    return treffer
    return treffer
