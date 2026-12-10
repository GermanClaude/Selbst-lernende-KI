"""Tests fuer das echte Musikstudio (tonstudio.py + Werkzeug 'tonstudio').

Kein LMMS, kein Netz: LMMS-Daten (Presets/Samples) werden als Mini-Ordner nachgebaut, das Rendern
uebernimmt ein Fake-Runner, der WAV-Dateien mit bekannter Lautstaerke schreibt."""
from __future__ import annotations

import gzip
import math
import struct
import xml.etree.ElementTree as ET
from array import array
from pathlib import Path

import pytest

from assistant import tonstudio as ts
from assistant.config import PermissionSettings
from assistant.permissions import PermissionManager
from assistant.tools import ToolContext, build_registry


@pytest.fixture(autouse=True)
def _keine_echte_soundfont(monkeypatch):
    # Tests sehen nie die echte SoundFont auf dem Rechner (sonst klaenge jeder PC anders).
    monkeypatch.setattr(ts, "soundfont_finden", lambda ordner=None: None)

_XIZ = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE ZynAddSubFX-data>
<ZynAddSubFX-data version-major="1" version-minor="1">
<INSTRUMENT><INFO><string name="name">Test</string></INFO><INSTRUMENT_KIT/></INSTRUMENT>
</ZynAddSubFX-data>"""

_XPF = """<?xml version="1.0"?>
<!DOCTYPE lmms-project>
<lmms-project version="1.0" creator="LMMS" type="instrumenttracksettings">
  <head/>
  <instrumenttracksettings muted="0" type="0" name="PluckBass" solo="0">
    <instrumenttrack pan="0" fxch="0" pitchrange="1" pitch="0" basenote="81" vol="150">
      <instrument name="tripleoscillator"><tripleoscillator vol0="33"/></instrument>
      <eldata fres="1" ftype="7" fcut="1" fwet="1"/>
    </instrumenttrack>
  </instrumenttracksettings>
</lmms-project>"""


def _daten(tmp_path: Path) -> Path:
    """Mini-LMMS-Datenordner mit den Presets, die der Katalog fuer die Tests braucht."""
    d = tmp_path / "lmms" / "data"
    for rel in ("ZynAddSubFX/Collection/0112-Soft Piano1.xiz", "ZynAddSubFX/Bass/0001-Bass 1.xiz",
                "ZynAddSubFX/Strings/0033-Strings1.xiz", "ZynAddSubFX/Guitar/0001-Dist Guitar 1.xiz"):
        p = d / "presets" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(gzip.compress(_XIZ.encode("utf-8")))
    xpf = d / "presets" / "TripleOscillator" / "PluckBass.xpf"
    xpf.parent.mkdir(parents=True, exist_ok=True)
    xpf.write_text(_XPF, encoding="utf-8")
    for name in ("kick01", "snare01", "hihat_closed01"):
        s = d / "samples" / "drums" / f"{name}.ogg"
        s.parent.mkdir(parents=True, exist_ok=True)
        s.write_bytes(b"OggS")
    return d


def _wav_schreiben(pfad: Path, abschnitte, rate=8000, gleitkomma=True):
    """abschnitte = [(sekunden, amplitude)] -> Stereo-WAV mit Sinus (440 Hz) in dieser Lautstaerke."""
    werte = array("f" if gleitkomma else "h")
    for dauer, amp in abschnitte:
        for i in range(int(dauer * rate)):
            v = amp * math.sin(2 * math.pi * 440 * i / rate)
            werte.extend([v, v] if gleitkomma else [int(v * 32767)] * 2)
    daten = werte.tobytes()
    tag, bits = (3, 32) if gleitkomma else (1, 16)
    fmt = struct.pack("<HHIIHH", tag, 2, rate, rate * 2 * bits // 8, 2 * bits // 8, bits)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_bytes(b"RIFF" + struct.pack("<I", 36 + len(daten)) + b"WAVE" + b"fmt " + struct.pack("<I", 16)
                     + fmt + b"data" + struct.pack("<I", len(daten)) + daten)


class FakeLmms:
    """Ersetzt LMMS: schreibt fuer 'render' eine WAV. Die Messung bekommt je Spur-Fenster eine feste
    Lautstaerke (Spur i -> amps[i]); der Probemix hat Spitze `mix_spitze`."""

    def __init__(self, amps, mix_spitze=1.6):
        self.amps = amps
        self.mix_spitze = mix_spitze
        self.aufrufe = []

    def __call__(self, args):
        self.aufrufe.append(args)
        mmp, ziel = Path(args[2]), Path(args[4])
        if ziel.suffix != ".wav":
            ziel.write_bytes(b"ID3" + b"\0" * 2000)
        elif mmp.name == "messung.mmp":
            wurzel = ET.fromstring(mmp.read_text(encoding="utf-8").split("<!DOCTYPE lmms-project>", 1)[1])
            tempo = int(wurzel.find("head").get("bpm"))
            abschnitte, ende = [], 0.0
            for i, muster in enumerate(wurzel.iter("pattern")):
                von = int(muster.get("pos")) / 48 * 60 / tempo
                bis = von + int(muster.get("len")) / 48 * 60 / tempo
                if von > ende:
                    abschnitte.append((von - ende, 0.0))
                abschnitte.append((bis - von, self.amps[i]))
                ende = bis
            _wav_schreiben(ziel, abschnitte)
        elif mmp.name == "mix.mmp":
            _wav_schreiben(ziel, [(0.5, self.mix_spitze)])
        else:
            _wav_schreiben(ziel, [(0.5, 0.5)], gleitkomma=False)

        class R:
            returncode, stdout, stderr = 0, "", ""
        return R()


def _song(**extra):
    d = {"titel": "Test Lied", "tempo": 120, "spuren": [
        {"name": "Klavier", "instrument": "klavier", "noten": "C4+E4+G4/4"},
        {"name": "Bass", "instrument": "bass", "noten": "C2/2 G1/2", "wiederholen": 2},
        {"name": "Beat", "schlagzeug": {"kick": "x...x...x...x...", "snare": "....x.......x..."},
         "wiederholen": 2}]}
    d.update(extra)
    return ts.song_aus_dict(d)


# ------------------------------------------------------------------ Modell & Noten
def test_song_aus_dict_loest_schlagzeug_in_spuren_auf():
    song = _song()
    assert [s.name for s in song.spuren] == ["Klavier", "Bass", "Beat: kick", "Beat: snare"]
    assert song.spuren[2].schlag == "x...x...x...x..." and song.spuren[2].wiederholen == 2


def test_song_aus_dict_fehler_sind_verstaendlich():
    with pytest.raises(ts.StudioFehler, match="mindestens eine Spur"):
        ts.song_aus_dict({"titel": "x", "spuren": []})
    with pytest.raises(ts.StudioFehler, match="weder 'noten' noch 'schlag'"):
        ts.song_aus_dict({"titel": "x", "spuren": [{"instrument": "klavier"}]})
    # spuren als JSON-Text (manche Modelle schicken das so) geht auch
    song = ts.song_aus_dict({"titel": "x", "spuren": '[{"instrument": "bass", "noten": "C2/4"}]'})
    assert song.spuren[0].instrument == "bass"


def test_werte_werden_begrenzt():
    song = ts.song_aus_dict({"titel": "x", "tempo": 9999, "takt": 0, "spuren": [
        {"instrument": "klavier", "noten": "C4/1", "lautstaerke": 900, "panorama": -500, "wiederholen": 0}]})
    assert song.tempo == 300 and song.takt == 1
    s = song.spuren[0]
    assert s.lautstaerke == 200 and s.panorama == -100 and s.wiederholen == 1


def test_schlag_parsen():
    assert ts.schlag_parsen("x..X|g.-o") == [(0, 100), (3, 130), (4, 60), (7, 100)]


def test_spur_noten_lmms_tonhoehe_und_ticks():
    noten, laenge = ts.spur_noten(ts.Spur(name="m", instrument="klavier", noten="A4/1 C5/0.5 R/2.5"))
    # LMMS: key = MIDI - 12 (A4 = 57), 48 Ticks je Viertel; Pause am Ende zaehlt zur Laenge
    assert noten == [(57, 0, 48, 100), (60, 48, 24, 100)]
    assert laenge == 4 * 48


def test_takte_und_dauer():
    song = _song()
    # Beat: 1 Takt x 2, Bass: 1 Takt x 2, Klavier 1 Takt -> 2 Takte; 120 BPM 4/4 -> 4 s
    assert ts.song_takte(song) == 2
    assert ts.dauer_sekunden(song) == pytest.approx(4.0)
    spaet = ts.song_aus_dict({"titel": "x", "spuren": [{"instrument": "floete", "noten": "C5/4", "ab_takt": 5}]})
    assert ts.song_takte(spaet) == 5


# ------------------------------------------------------------------ Instrumente
def test_instrument_finden_katalog_alias_und_umlaut():
    assert ts.instrument_finden("Klavier")[1].startswith("zyn:")
    assert ts.instrument_finden("piano") == ts.INSTRUMENTE["klavier"]
    assert ts.instrument_finden("Flöte") == ts.INSTRUMENTE["floete"]
    assert ts.instrument_finden("hi-hat") == ts.INSTRUMENTE["hihat"]
    with pytest.raises(ts.StudioFehler, match="kenne ich nicht"):
        ts.instrument_finden("dudelsack9")


def test_instrument_finden_preset_pfad(tmp_path):
    d = _daten(tmp_path)
    assert ts.instrument_finden("TripleOscillator/PluckBass", d)[1] == "xpf:TripleOscillator/PluckBass.xpf"
    assert ts.instrument_finden("ZynAddSubFX/Strings/0033-Strings1", d)[1] == "zyn:Strings/0033-Strings1.xiz"
    assert ts.instrument_finden("drums/snare01", d)[1] == "sample:drums/snare01.ogg"
    assert "Strings1" in ts.instrument_finden("strings1", d)[1]          # unscharf
    assert ts.presets_suchen(d, "pluck") == ["TripleOscillator/PluckBass"]


def test_quelle_zerlegen_mit_oktav_korrektur():
    assert ts.quelle_zerlegen("zyn:Guitar/0001-Dist Guitar 1.xiz#-12") == ("zyn", "Guitar/0001-Dist Guitar 1.xiz", -12)
    assert ts.quelle_zerlegen("sample:drums/kick01.ogg") == ("sample", "drums/kick01.ogg", 0)


# ------------------------------------------------------------------ Projekt-XML
def _xml(song, daten=None, **kw):
    text = ts.projekt_xml(song, daten, **kw)
    assert text.startswith('<?xml version="1.0"?>\n<!DOCTYPE lmms-project>')
    return ET.fromstring(text.split("<!DOCTYPE lmms-project>", 1)[1])


def test_projekt_xml_aufbau(tmp_path):
    d = _daten(tmp_path)
    wurzel = _xml(_song(), d)
    assert wurzel.tag == "lmms-project" and wurzel.get("type") == "song"
    assert wurzel.find("head").get("bpm") == "120"
    spuren = wurzel.findall("./song/trackcontainer[@type='song']/track")
    assert [t.get("name") for t in spuren] == ["Klavier", "Bass", "Beat: kick", "Beat: snare"]
    # Bass: Muster 1 Takt (192 Ticks), zweimal hintereinander
    bass = spuren[1].findall("pattern")
    assert [(p.get("pos"), p.get("len")) for p in bass] == [("0", "192"), ("192", "192")]
    # jede Note hat vol (sonst waere sie in LMMS stumm)
    assert all(n.get("vol") for n in wurzel.iter("note"))


def test_zyn_spur_eingebettet_und_oktave_ausgeglichen(tmp_path):
    d = _daten(tmp_path)
    it = _xml(_song(), d).findall(".//track")[0].find("instrumenttrack")
    assert it.find("instrument").get("name") == "zynaddsubfx"
    teil = it.find("instrument/zynaddsubfx/ZynAddSubFX-data/MASTER/PART")
    assert teil.get("id") == "0" and teil.find("INSTRUMENT/INFO/string").text == "Test"
    assert it.find("instrument/zynaddsubfx").get("modifiedcontrollers") == ""
    # LMMS 1.2 gibt Zyn die Taste eine Oktave zu tief -> Grundton 45
    assert it.get("basenote") == "45"


def test_oktav_korrektur_wirkt_auf_grundton(tmp_path):
    d = _daten(tmp_path)
    song = ts.song_aus_dict({"titel": "x", "spuren": [{"instrument": "verzerrte_gitarre", "noten": "E2/4"}]})
    it = _xml(song, d).find(".//instrumenttrack")
    assert it.get("basenote") == "33"          # 45 - 12: Preset klingt sonst eine Oktave zu tief


def test_xpf_preset_grundton_lautstaerke_und_pegel(tmp_path):
    d = _daten(tmp_path)
    song = ts.song_aus_dict({"titel": "x", "spuren": [
        {"instrument": "synth_bass", "noten": "C2/4", "lautstaerke": 50}]})
    it = _xml(song, d, pegel=[2.0]).find(".//instrumenttrack")
    assert it.get("basenote") == "57"           # tonal: Noten klingen wie geschrieben
    assert it.get("vol") == "150"               # Preset 150 x 0.5 (Lautstaerke) x 2.0 (Pegel)
    assert it.find("eldata") is not None        # Preset-Klang bleibt erhalten


def test_schlagzeug_sample_ganz_abspielen(tmp_path):
    d = _daten(tmp_path)
    spuren = _xml(_song(), d).findall(".//track")
    kick = spuren[2]
    afp = kick.find("instrumenttrack/instrument/audiofileprocessor")
    assert afp.get("src") == "drums/kick01.ogg"
    noten = kick.find("pattern").findall("note")
    assert [n.get("pos") for n in noten] == ["0", "48", "96", "144"]
    assert {n.get("len") for n in noten} == {"-192"} and {n.get("key") for n in noten} == {"57"}


def test_mastervol_und_nur_spur(tmp_path):
    wurzel = _xml(_song(), _daten(tmp_path), mastervol=250, nur_spur=1)
    assert wurzel.find("head").get("mastervol") == "200"
    assert [t.get("name") for t in wurzel.findall(".//track")] == ["Bass"]


def test_ohne_lmms_daten_grundklang_statt_absturz():
    it = _xml(_song()).find(".//instrumenttrack")
    assert it.find("instrument").get("name") == "tripleoscillator"


# ------------------------------------------------------------------ Messen & Abmischen
def test_wav_lesen_und_pegel(tmp_path):
    p = tmp_path / "a.wav"
    _wav_schreiben(p, [(0.5, 0.0), (0.5, 0.5)])
    werte, skala, rate, kanaele = ts.wav_lesen(p)
    rms, spitze = ts.pegel_messen(werte, skala, rate, kanaele)
    assert spitze == pytest.approx(0.5, abs=0.01)
    assert rms == pytest.approx(0.5 / math.sqrt(2), rel=0.05)      # Stille zaehlt nicht mit
    p16 = tmp_path / "b.wav"
    _wav_schreiben(p16, [(0.3, 0.25)], gleitkomma=False)
    assert ts.pegel_messen(*ts.wav_lesen(p16))[1] == pytest.approx(0.25, abs=0.01)
    with pytest.raises(ts.StudioFehler):
        (tmp_path / "x.wav").write_bytes(b"nix")
        ts.wav_lesen(tmp_path / "x.wav")


def test_spur_rolle():
    assert ts.spur_rolle(ts.Spur("k", "kick", schlag="x")) == "kick"
    assert ts.spur_rolle(ts.Spur("b", "bass", noten="C2/4")) == "bass"
    assert ts.spur_rolle(ts.Spur("s", "streicher", noten="C4/4")) == "flaeche"
    assert ts.spur_rolle(ts.Spur("m", "klavier", noten="E5/1 D5/1 C5/2")) == "melodie"
    assert ts.spur_rolle(ts.Spur("a", "klavier", noten="C4+E4+G4/4")) == "begleitung"


def test_abmischen_staffelt_nach_rolle(tmp_path):
    d = _daten(tmp_path)
    song = _song()
    fake = FakeLmms(amps=[0.05, 0.5, 0.9, 0.2])
    pegel, hinweise = ts.abmischen(Path("lmms.exe"), song, d, tmp_path / "arbeit", run=fake)
    assert hinweise == []
    # gemessener RMS eines Sinus = amp/sqrt(2); Faktor = Ziel / gemessen
    for faktor, amp, spur in zip(pegel, fake.amps, song.spuren):
        ziel = ts.ZIEL_RMS[ts.spur_rolle(spur)]
        assert faktor == pytest.approx(ziel / (amp / math.sqrt(2)), rel=0.08)
    # Messung = EIN Probelauf in Gleitkomma
    assert len(fake.aufrufe) == 1 and fake.aufrufe[0][1] == "render" and "-a" in fake.aufrufe[0]


def test_abmischen_meldet_stumme_spur(tmp_path):
    fake = FakeLmms(amps=[0.0, 0.5, 0.9, 0.2])
    pegel, hinweise = ts.abmischen(Path("lmms.exe"), _song(), _daten(tmp_path), tmp_path / "a", run=fake)
    assert pegel[0] == 1.0 and "Klavier" in hinweise[0] and "stumm" in hinweise[0]


def test_produzieren_schreibt_projekt_und_audio(tmp_path):
    d = _daten(tmp_path)
    ws = tmp_path / "ws"
    fake = FakeLmms(amps=[0.1, 0.5, 0.9, 0.2], mix_spitze=1.78)
    info = ts.produzieren(Path("lmms.exe"), d, _song(), ws, "mp3", run=fake)
    assert info["audio"] == ws / "musik" / "Test_Lied.mp3" and info["audio"].is_file()
    assert info["mmp"] == ws / "musik" / "studio" / "Test_Lied.mmp"
    wurzel = ET.fromstring(info["mmp"].read_text(encoding="utf-8").split("<!DOCTYPE lmms-project>", 1)[1])
    # Probemix hatte Spitze 1.78 -> Master auf 0.89/1.78 = 50 %
    assert wurzel.find("head").get("mastervol") == "50"
    # Arbeitsdateien sind wieder weg, Song-Daten zum Weiterbearbeiten sind da
    assert not (ws / "musik" / "studio" / ".arbeit").exists()
    geladen = ts.laden(ws, "Test Lied")
    assert [s.name for s in geladen.spuren] == [s.name for s in _song().spuren]
    assert [a[1] for a in fake.aufrufe] == ["render", "render", "render"]   # Messung, Probemix, Endfassung
    assert fake.aufrufe[-1][-1] == "mp3"


def test_rendern_ohne_ergebnis_gibt_klaren_fehler(tmp_path):
    class Leer:
        def __call__(self, args):
            class R:
                returncode, stdout, stderr = 1, "", "The project is empty, aborting!"
            return R()
    with pytest.raises(ts.StudioFehler, match="keine Audiodatei"):
        ts.rendern(Path("lmms.exe"), tmp_path / "a.mmp", tmp_path / "a.wav", run=Leer())
    with pytest.raises(ts.StudioFehler, match="Format"):
        ts.rendern(Path("lmms.exe"), tmp_path / "a.mmp", tmp_path / "a.flac", "flac", run=Leer())


def test_laden_nennt_vorhandene_songs(tmp_path):
    (tmp_path / "musik" / "studio").mkdir(parents=True)
    (tmp_path / "musik" / "studio" / "Alt.song.json").write_text('{"titel": "Alt", "spuren": []}', encoding="utf-8")
    with pytest.raises(ts.StudioFehler, match="Vorhanden: Alt"):
        ts.laden(tmp_path, "Neu")
    assert ts.songs_auflisten(tmp_path) == ["Alt"]


def test_installiere_ueber_winget():
    aufrufe = []

    def run(args):
        aufrufe.append(args)

        class R:
            returncode, stdout, stderr = 0, "Successfully installed", ""
        return R()
    ok, text = ts.installiere(run=run)
    assert ok and aufrufe[0][:5] == ["winget", "install", "-e", "--id", "LMMS.LMMS"]


def test_finde_lmms_mit_sucher():
    treffer = ts.finde_lmms(sucher=lambda m: [m] if m.lower().endswith(r"lmms\lmms.exe") else [])
    assert treffer is not None and treffer.name.lower() == "lmms.exe"
    assert ts.finde_lmms(sucher=lambda m: []) is None


# ------------------------------------------------------------------ Werkzeug
def _ctx(tmp_path, confirm=lambda m, r: True):
    pm = PermissionManager(PermissionSettings(safe_mode=False, auto_confirm=False), tmp_path, confirm_fn=confirm)
    return ToolContext(permissions=pm, memory=None, extra={"app_root": tmp_path})


@pytest.fixture
def studio(tmp_path, monkeypatch):
    d = _daten(tmp_path)
    exe = tmp_path / "lmms" / "lmms.exe"
    monkeypatch.setattr(ts, "finde_lmms", lambda sucher=None: exe)
    fake = FakeLmms(amps=[0.1, 0.5, 0.9, 0.2, 0.3, 0.3])
    echt = ts.produzieren
    monkeypatch.setattr(ts, "produzieren", lambda e, dd, song, ws, fmt="wav", run=None, sf2=None:
                        echt(e, dd, song, ws, fmt, run=fake, sf2=sf2))
    assert ts.daten_ordner(exe) == d
    return fake


def test_werkzeug_song_spur_entfernen_aendern(tmp_path, studio):
    reg = build_registry()
    ctx = _ctx(tmp_path)
    spuren = [{"name": "Klavier", "instrument": "klavier", "noten": "C4+E4+G4/4", "wiederholen": 2},
              {"name": "Beat", "schlagzeug": {"kick": "x...x...x...x...", "snare": "....x.......x..."}}]
    out, err = reg.execute(ctx, "tonstudio", {"aktion": "song", "titel": "Mein Lied", "tempo": 90, "spuren": spuren})
    assert not err and "Fertig gebaut im Studio" in out and "musik/Mein_Lied.wav" in out
    assert (tmp_path / "musik" / "studio" / "Mein_Lied.mmp").is_file()

    out, err = reg.execute(ctx, "tonstudio", {"aktion": "spur", "titel": "Mein Lied",
                                              "spur": {"name": "Bass", "instrument": "bass", "noten": "C2/4"}})
    assert "hinzugefuegt" in out and "3 Spuren" not in out and "4 Spuren" in out
    # gleiches Schlagzeug-Namen ersetzt alle Klaenge des alten Beats
    out, err = reg.execute(ctx, "tonstudio", {"aktion": "spur", "titel": "Mein Lied", "spur": {
        "name": "Beat", "schlagzeug": {"kick": "x.......", "hihat": "x.x.x.x."}}})
    song = ts.laden(tmp_path, "Mein Lied")
    assert [s.name for s in song.spuren] == ["Klavier", "Beat: kick", "Beat: hihat", "Bass"]

    out, err = reg.execute(ctx, "tonstudio", {"aktion": "spur_entfernen", "titel": "Mein Lied", "name": "Beat"})
    assert "entfernt" in out
    assert [s.name for s in ts.laden(tmp_path, "Mein Lied").spuren] == ["Klavier", "Bass"]

    out, err = reg.execute(ctx, "tonstudio", {"aktion": "aendern", "titel": "Mein Lied", "tempo": 70})
    assert "Tempo 70 BPM" in out and ts.laden(tmp_path, "Mein Lied").tempo == 70

    out, err = reg.execute(ctx, "tonstudio", {"aktion": "spur_entfernen", "titel": "Mein Lied", "name": "Gibtsnicht"})
    assert "gibt es nicht" in out and "Klavier" in out


def test_werkzeug_oeffnen_fragt_vorher(tmp_path, studio, monkeypatch):
    reg = build_registry()
    reg.execute(_ctx(tmp_path), "tonstudio", {"aktion": "song", "titel": "Lied", "spuren": [
        {"instrument": "klavier", "noten": "C4/4"}]})
    geoeffnet = []
    monkeypatch.setattr(ts, "oeffnen", lambda exe, mmp: geoeffnet.append(mmp))
    gefragt = []
    out, err = reg.execute(_ctx(tmp_path, confirm=lambda m, r: gefragt.append(m) or False),
                           "tonstudio", {"aktion": "oeffnen", "titel": "Lied"})
    assert gefragt and "LMMS" in gefragt[0] and geoeffnet == []
    out, err = reg.execute(_ctx(tmp_path), "tonstudio", {"aktion": "oeffnen", "titel": "Lied"})
    assert geoeffnet and geoeffnet[0].name == "Lied.mmp" and "LMMS ist offen" in out


def test_werkzeug_installieren_fragt_vorher(tmp_path, monkeypatch):
    monkeypatch.setattr(ts, "finde_lmms", lambda sucher=None: None)
    installiert = []
    monkeypatch.setattr(ts, "installiere", lambda run=None: installiert.append(1) or (True, "LMMS ist installiert."))
    gefragt = []
    reg = build_registry()
    out, err = reg.execute(_ctx(tmp_path, confirm=lambda m, r: gefragt.append(m) or False),
                           "tonstudio", {"aktion": "installieren"})
    assert gefragt and "LMMS" in gefragt[0] and "installier" in gefragt[0].lower()
    assert installiert == []


def test_werkzeug_ohne_lmms_sagt_wie_es_weitergeht(tmp_path, monkeypatch):
    monkeypatch.setattr(ts, "finde_lmms", lambda sucher=None: None)
    out, err = build_registry().execute(_ctx(tmp_path), "tonstudio", {"aktion": "song", "titel": "x", "spuren": [
        {"instrument": "klavier", "noten": "C4/4"}]})
    assert "nicht installiert" in out and "installieren" in out


def test_werkzeug_instrumente_und_registrierung():
    reg = build_registry()
    tool = reg.get("tonstudio")
    assert tool is not None and "song" in tool.input_schema["properties"]["aktion"]["enum"]
    out, err = reg.execute(_ctx(Path(".")), "tonstudio", {"aktion": "instrumente"})
    assert "klavier" in out and "kick" in out and "Schlagzeug" in out


# ------------------------------------------------------------------ Echte Instrumente (SoundFont)
_SF2 = Path("C:/Nova/soundfonts/MuseScore_General.sf2")


def test_mit_soundfont_echte_aufnahmen_statt_synthesizer():
    assert ts.instrument_finden("klavier", sf2=_SF2) == ("Konzertfluegel", "sf2:0/0")
    assert ts.instrument_finden("Konzertgitarre", sf2=_SF2)[1] == "sf2:0/24"
    assert ts.instrument_finden("cembalo", sf2=_SF2)[1] == "sf2:0/6"
    assert ts.instrument_finden("kick", sf2=_SF2)[1] == "sf2:128/0@36"
    assert ts.instrument_finden("crash", sf2=_SF2)[1] == "sf2:128/0@49"
    # Synth-Klaenge bleiben bewusst Synthesizer, ohne SoundFont gilt der alte Katalog
    assert ts.instrument_finden("synth_lead", sf2=_SF2)[1].startswith("xpf:")
    assert ts.instrument_finden("klavier")[1].startswith("zyn:")
    # jedes General-MIDI-Instrument direkt - aber nur mit SoundFont
    assert ts.instrument_finden("gm:71", sf2=_SF2)[1] == "sf2:0/71"
    assert ts.instrument_finden("GM 105", sf2=_SF2)[1] == "sf2:0/105"
    with pytest.raises(ts.StudioFehler, match="installieren"):
        ts.instrument_finden("gm:71")
    with pytest.raises(ts.StudioFehler):
        ts.instrument_finden("gm:300", sf2=_SF2)


def test_neue_instrumente_haben_rueckfall_ohne_soundfont(tmp_path):
    for key in ts.GM_INSTRUMENTE:
        assert key in ts.INSTRUMENTE, key
    for key in ts.GM_SCHLAGZEUG:
        assert key in ts.INSTRUMENTE, key
    assert ts.instrument_anzeige("cello", _SF2) == "Cello" and ts.instrument_anzeige("cello") == "Cello"
    assert ts.instrument_anzeige("klavier", _SF2) == "Konzertfluegel"


def test_sf2_spur_im_projekt(tmp_path):
    song = ts.song_aus_dict({"titel": "Echt", "tempo": 100, "spuren": [
        {"name": "Gitarre", "instrument": "gitarre", "noten": "C4+E4+G4/2 R/2"},
        {"name": "Beat", "schlagzeug": {"kick": "x...", "crash": "x..."}}]})
    wurzel = _xml(song, sf2=_SF2)
    spuren = wurzel.findall(".//track")
    sf = spuren[0].find(".//sf2player")
    assert sf is not None and sf.get("src") == "C:/Nova/soundfonts/MuseScore_General.sf2"
    assert (sf.get("bank"), sf.get("patch"), sf.get("reverbOn")) == ("0", "25", "1")
    assert spuren[0].find(".//instrumenttrack").get("basenote") == "57"
    assert spuren[0].find(".//midiport").get("basevelocity") == str(ts.SF2_ANSCHLAG)
    # Gitarrenakkord wie mit der Hand angeschlagen: Saiten minimal nacheinander, Tonhoehen bleiben
    noten = spuren[0].findall(".//note")
    assert [n.get("pos") for n in noten] == ["0", "1", "2"]
    assert [n.get("key") for n in noten] == ["48", "52", "55"]
    assert all(1 <= int(n.get("vol")) <= 200 for n in noten)
    # Schlagzeug: Taste = GM-Note - 12; Trommel kurz, Becken lang
    kick, crash = spuren[1], spuren[2]
    assert kick.find(".//sf2player").get("bank") == "128"
    assert {n.get("key") for n in kick.iter("note")} == {"24"}
    assert {n.get("len") for n in kick.iter("note")} == {"48"}
    assert {n.get("key") for n in crash.iter("note")} == {"37"}
    assert {n.get("len") for n in crash.iter("note")} == {"192"}


def test_anschlag_lebendig_aber_gleichbleibend():
    song = ts.song_aus_dict({"titel": "L", "spuren": [
        {"name": "Klavier", "instrument": "klavier", "noten": "C4/1 D4/1 E4/1 F4/1 G4/0.5 A4/0.5", "wiederholen": 2}]})
    a = ts.projekt_xml(song, sf2=_SF2)
    assert a == ts.projekt_xml(song, sf2=_SF2)                    # gleiche Spur -> gleiches Ergebnis
    vols = [int(n.get("vol")) for n in _xml(song, sf2=_SF2).iter("note")]
    assert len(set(vols)) > 2                                     # nicht alle gleich laut
    assert vols[0] > vols[-1]                                     # Eins betont, Nachschlag leiser
    # ohne SoundFont bleibt alles wie bisher (keine Aenderung an den Synth-Projekten)
    assert {n.get("vol") for n in _xml(song).iter("note")} == {"100"}


_ORIGINAL_FINDEN = ts.soundfont_finden     # vor dem autouse-Fixture gemerkt: die echte Funktion


def test_soundfont_finden(tmp_path):
    ordner = tmp_path / "sf"
    ordner.mkdir()
    (ordner / "klein.sf2").write_bytes(b"x" * 10)
    assert _ORIGINAL_FINDEN(ordner) is None                        # zu klein = kaputt/unvollstaendig
    (ordner / "MuseScore_General.sf2").write_bytes(b"RIFF" + b"\0" * 1_000_100)
    assert _ORIGINAL_FINDEN(ordner) == ordner / "MuseScore_General.sf2"
    assert _ORIGINAL_FINDEN(tmp_path / "gibtsnicht") is None
    assert ts.soundfont_ordner().name == "soundfonts"


def test_soundfont_laden_nur_vollstaendig(tmp_path):
    def gut(url, pfad):
        assert url == ts.SOUNDFONT_URL
        Path(pfad).write_bytes(b"RIFF\0\0\0\0sfbk" + b"\0" * 1_000_100)

    ziel = ts.soundfont_laden(tmp_path, holen=gut)
    assert ziel == tmp_path / ts.SOUNDFONT_DATEI and ziel.is_file()
    assert not list(tmp_path.glob("*.teil"))

    def kaputt(url, pfad):
        Path(pfad).write_bytes(b"<html>Fehler</html>")

    with pytest.raises(ts.StudioFehler, match="unvollstaendig"):
        ts.soundfont_laden(tmp_path / "neu", holen=kaputt)
    assert not list((tmp_path / "neu").iterdir())


def test_produzieren_reicht_soundfont_durch(tmp_path):
    d = _daten(tmp_path)
    fake = FakeLmms(amps=[0.1, 0.5, 0.9, 0.2])
    info = ts.produzieren(Path("lmms.exe"), d, _song(), tmp_path / "ws", run=fake, sf2=_SF2)
    text = info["mmp"].read_text(encoding="utf-8")
    assert text.count("<sf2player") == 4                           # Klavier, Bass, Kick, Snare


def test_werkzeug_laedt_echte_instrumente_nur_mit_erlaubnis(tmp_path, monkeypatch):
    monkeypatch.setattr(ts, "finde_lmms", lambda sucher=None: tmp_path / "lmms.exe")
    geladen = []
    monkeypatch.setattr(ts, "soundfont_laden", lambda ordner=None, holen=None: geladen.append(1) or _SF2)
    gefragt = []
    reg = build_registry()
    out, err = reg.execute(_ctx(tmp_path, confirm=lambda m, r: gefragt.append(m) or False),
                           "tonstudio", {"aktion": "installieren"})
    assert gefragt and "MuseScore" in gefragt[0] and "MB" in gefragt[0] and geladen == []
    out, err = reg.execute(_ctx(tmp_path), "tonstudio", {"aktion": "installieren"})
    assert geladen == [1] and "Echte Instrumente geladen" in out


def test_werkzeug_sagt_wenn_es_nach_synthesizer_klingt(tmp_path, studio):
    out, err = build_registry().execute(_ctx(tmp_path), "tonstudio", {"aktion": "song", "titel": "S", "spuren": [
        {"instrument": "klavier", "noten": "C4/4"}]})
    assert "Synthesizer" in out and "installieren" in out
    out, err = build_registry().execute(_ctx(tmp_path), "tonstudio", {"aktion": "status"})
    assert "Echte Instrumente fehlen" in out


def test_muster_hinweise_bei_schiefem_takt():
    walzer = ts.song_aus_dict({"titel": "W", "takt": 3, "spuren": [
        {"name": "Cembalo", "instrument": "cembalo", "noten": "A3/1 C4/1 E4/1"},          # genau 1 Takt
        {"name": "Melodie", "instrument": "floete", "noten": "E5/1 D5/1"},               # 2 von 3 Vierteln
        {"name": "Beat", "schlagzeug": {"kick": "x...........", "hihat": "x.x.x.x.x.x.x.x."}}]})
    hinweise = ts.muster_hinweise(walzer)
    assert len(hinweise) == 2
    assert "Melodie" in hinweise[0] and "2 Viertel" in hinweise[0]
    assert "Beat: hihat" in hinweise[1] and "16 Schritte" in hinweise[1] and "12" in hinweise[1]
    assert ts.muster_hinweise(_song()) == []


def test_werkzeug_beschreibung_fuehrt_zu_ganzen_songs():
    tool = build_registry().get("tonstudio")
    beschreibung = tool.description
    assert "3/4: 12" in beschreibung and "NICHT von selbst abspielen" in beschreibung
    assert "1:30 bis 3 Minuten" in beschreibung


def test_taktstriche_sind_nur_optisch():
    from assistant import musik

    mit = musik.noten_parsen("G4/1 D5/1 B4/1 | A4/1 B4/1 C5/1|")
    ohne = musik.noten_parsen("G4/1 D5/1 B4/1 A4/1 B4/1 C5/1")
    assert mit == ohne and [e[1] for e in mit] == [0, 1, 2, 3, 4, 5]
    spur = ts.Spur(name="M", instrument="cembalo", noten="G4/1 D5/1 B4/1 | A4/1 B4/1 C5/1")
    assert ts.spur_noten(spur)[1] == 6 * ts.TICKS_VIERTEL
    walzer = ts.Song(titel="W", takt=3, spuren=[spur])
    assert ts.muster_hinweise(walzer) == [] and ts.song_takte(walzer) == 2


def test_hinweis_wenn_spur_frueh_aufhoert():
    song = ts.song_aus_dict({"titel": "Lang", "takt": 3, "spuren": [
        {"name": "Cembalo", "instrument": "cembalo", "noten": "G4/1 D5/1 B4/1", "wiederholen": 40},
        {"name": "Beat", "schlagzeug": {"kick": "x..........."}, "wiederholen": 12}]})
    hinweise = ts.muster_hinweise(song)
    assert len(hinweise) == 1 and "Beat: kick" in hinweise[0] and "Takt 12" in hinweise[0] and "40" in hinweise[0]


# -- Effekte je Spur (Hall, Echo, Breite, warm) -------------------------------------------------
def test_effekte_parsen_formen_aliase_und_staerke():
    assert ts.effekte_parsen(None) == {} and ts.effekte_parsen("") == {}
    assert ts.effekte_parsen("hall") == {"hall": 35}
    assert ts.effekte_parsen("Hall:60, Delay") == {"hall": 60, "echo": 30}
    assert ts.effekte_parsen(["reverb=20", "stereo"]) == {"hall": 20, "breit": 50}
    assert ts.effekte_parsen({"warm": 150, "echo": 0}) == {"warm": 100}     # begrenzt, 0 = aus
    with pytest.raises(ts.StudioFehler) as fehler:
        ts.effekte_parsen("verzerrer")
    assert "hall" in str(fehler.value) and "echo" in str(fehler.value)


def test_effektkette_im_projekt(tmp_path):
    d = _daten(tmp_path)
    song = ts.song_aus_dict({"titel": "x", "tempo": 100, "spuren": [
        {"name": "Klavier", "instrument": "klavier", "noten": "C4/4", "effekte": "hall:40, echo, warm, breit"},
        {"name": "Bass", "instrument": "bass", "noten": "C2/4"},
        {"name": "Beat", "schlagzeug": {"kick": "x...", "snare": "..x."}, "effekte": "hall:10"}]})
    assert song.spuren[2].effekte == song.spuren[3].effekte == {"hall": 10}
    assert song.spuren[2].effekte is not song.spuren[3].effekte
    spuren = _xml(song, d).findall("./song/trackcontainer[@type='song']/track")
    kette = spuren[0].find("instrumenttrack/fxchain")
    assert kette.get("enabled") == "1" and kette.get("numofeffects") == "4"
    # Reihenfolge wie im Studio: Klang -> Breite -> Echo -> Hall (Hall zuletzt)
    assert [e.get("name") for e in kette.findall("effect")] == ["dualfilter", "stereoenhancer", "delay",
                                                                 "reverbsc"]
    hall = kette.find("effect[@name='reverbsc']")
    assert hall.get("autoquit") == "8000" and 0.2 < float(hall.get("wet")) < 0.4
    assert hall.find("ReverbSCControls") is not None and hall.find("key") is not None
    echo = kette.find("effect[@name='delay']/Delay")
    assert echo.get("DelayTimeSamples") == "0.4500"          # punktierte Achtel bei 100 BPM
    filt = kette.find("effect[@name='dualfilter']/DualFilterControls")
    assert filt.get("filter1") == "0" and filt.get("mix") == "-1" and int(filt.get("cut1")) == 5500
    # Bass ohne Effekte bleibt unberuehrt
    bass = spuren[1].find("instrumenttrack/fxchain")
    assert bass.get("enabled") == "0" and not bass.findall("effect")


def test_effekte_werden_gespeichert_und_alte_songs_laden_ohne(tmp_path):
    song = ts.song_aus_dict({"titel": "x", "spuren": [
        {"instrument": "klavier", "noten": "C4/4", "effekte": "hall:50"}]})
    zurueck = ts.song_aus_gespeichert(ts.song_als_dict(song))
    assert zurueck.spuren[0].effekte == {"hall": 50}
    alt = {"titel": "alt", "spuren": [{"name": "K", "instrument": "klavier", "noten": "C4/4"}]}
    assert ts.song_aus_gespeichert(alt).spuren[0].effekte == {}
    kaputt = {"titel": "k", "spuren": [{"name": "K", "instrument": "klavier", "noten": "C4/4",
                                        "effekte": {"unbekannt": 3}}]}
    assert ts.song_aus_gespeichert(kaputt).spuren[0].effekte == {}


def test_werkzeug_kennt_effekte():
    from assistant.tools.tonstudio_tool import TonstudioTool

    feld = TonstudioTool.input_schema["properties"]["spuren"]["items"]["properties"]["effekte"]
    assert "hall" in feld["description"] and "echo" in feld["description"]
    assert "effekte" in TonstudioTool.description
