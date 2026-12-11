"""Novas eigene Stimme (Phase 2): Laufzeit + Stimme laden (Pruefsumme, Fortschritt), Motor-Protokoll ueber
eine Pipe, Satz-fuer-Satz-Ausgabe, zentrale Auswahl in build_speaker. Ohne Netz, ohne Lautsprecher."""
import hashlib
import io
import json
import sys
import textwrap
import threading
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from assistant import ladehelfer, nova_stimme, voice


# -- Hilfen ---------------------------------------------------------------------------------------------------
class FakeAntwort(io.BytesIO):
    def __init__(self, daten: bytes):
        super().__init__(daten)
        self.headers = {"Content-Length": str(len(daten))}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fake_netz(dateien: dict):
    """urlopen-Ersatz: URL -> Bytes. Merkt sich, was abgerufen wurde."""
    abgerufen = []

    def urlopen(req, timeout=None):  # noqa: ARG001
        url = getattr(req, "full_url", req)
        abgerufen.append(url)
        if url not in dateien:
            raise OSError(f"kein Netz fuer {url}")
        return FakeAntwort(dateien[url])

    urlopen.abgerufen = abgerufen
    return urlopen


def zip_bytes(inhalt: dict) -> bytes:
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as z:
        for name, daten in inhalt.items():
            z.writestr(name, daten)
    return puffer.getvalue()


def eintrag(name, art, daten, url):
    return {"name": name, "art": art, "url": url, "groesse": len(daten),
            "sha256": hashlib.sha256(daten).hexdigest(), "lizenz": "Test"}


@pytest.fixture
def stimm_ordner(monkeypatch, tmp_path):
    from assistant import stimme_lokal

    monkeypatch.setattr(stimme_lokal, "stimme_dir", lambda: tmp_path / ".nova-stimme")
    monkeypatch.setattr(nova_stimme.sys, "platform", "win32")
    nova_stimme.beenden()
    yield tmp_path / ".nova-stimme" / "nova"
    nova_stimme.beenden()


# -- ladehelfer -----------------------------------------------------------------------------------------------
def test_laden_mit_pruefsumme_und_fortschritt(tmp_path):
    daten = b"x" * 3_000_000
    netz = fake_netz({"https://beispiel/datei": daten})
    gesehen = []
    ziel = ladehelfer.laden("https://beispiel/datei", tmp_path / "d.bin", sha256=hashlib.sha256(daten).hexdigest(),
                            groesse=len(daten), fortschritt=lambda *a: gesehen.append(a), urlopen=netz)
    assert ziel.read_bytes() == daten
    assert gesehen[-1] == ("d.bin", len(daten), len(daten))
    # schon da und richtig -> kein zweiter Abruf
    ladehelfer.laden("https://beispiel/datei", ziel, sha256=hashlib.sha256(daten).hexdigest(), urlopen=netz)
    assert len(netz.abgerufen) == 1


def test_falsche_pruefsumme_hinterlaesst_nichts(tmp_path):
    netz = fake_netz({"https://x/u": b"boese"})
    with pytest.raises(ladehelfer.LadeFehler, match="Pruefsumme"):
        ladehelfer.laden("https://x/u", tmp_path / "d.bin", sha256="0" * 64, urlopen=netz)
    assert list(tmp_path.iterdir()) == []


def test_unvollstaendig_wird_verworfen(tmp_path):
    netz = fake_netz({"https://x/u": b"abc"})
    with pytest.raises(ladehelfer.LadeFehler, match="unvollstaendig"):
        ladehelfer.laden("https://x/u", tmp_path / "d.bin", groesse=10, urlopen=netz)
    assert not (tmp_path / "d.bin").exists() and not (tmp_path / "d.bin.teil").exists()


def test_kein_netz_verstaendliche_meldung(tmp_path):
    with pytest.raises(ladehelfer.LadeFehler, match="ging nicht"):
        ladehelfer.laden("https://x/u", tmp_path / "d.bin", urlopen=fake_netz({}))


# -- Reine Logik ----------------------------------------------------------------------------------------------
def test_saetze_teilen():
    assert nova_stimme.saetze("Hallo. Wie geht's? Gut!\nNeue Zeile") == ["Hallo.", "Wie geht's?", "Gut!", "Neue Zeile"]
    lang = "wort " * 200
    teile = nova_stimme.saetze(lang, max_laenge=100)
    assert all(len(t) <= 100 for t in teile) and " ".join(teile).split() == lang.split()
    assert nova_stimme.saetze("") == []


def test_umrechnen_auf_telefon_rate():
    from array import array

    pcm = array("h", [0, 1000, 2000, 3000] * 5512).tobytes()      # ~1 s bei 22050 Hz
    neu = nova_stimme.umrechnen(pcm, 22050, 16000)
    assert abs(len(neu) // 2 - 16000) <= 2
    assert nova_stimme.umrechnen(pcm, 16000, 16000) == pcm


def test_wav_hin_und_zurueck():
    pcm = bytes(range(200)) * 10
    pcm2, rate = nova_stimme.wav_lesen(nova_stimme.wav_bauen(pcm, 22050))
    assert pcm2 == pcm and rate == 22050


def test_stimm_namen():
    assert nova_stimme.stimm_name("") == "kerstin"
    assert nova_stimme.stimm_name("Thorsten") == "thorsten"
    assert nova_stimme.stimm_name("de_DE-thorsten-medium") == "thorsten"
    assert nova_stimme.stimm_name("cedar") == "kerstin"        # Name einer anderen Stimme -> Standard


def test_nur_lizenzen_fuer_kommerziellen_einsatz():
    # Nova wird verkauft: keine "NC"-Lizenz bei Stimmen und Bauteilen.
    texte = [s["lizenz"] for s in nova_stimme.STIMMEN.values()] + [e["lizenz"] for e in nova_stimme.LAUFZEIT]
    assert not any("NC" in t.replace("NCE", "") for t in texte)
    assert all(len(e["sha256"]) == 64 and e["url"].startswith("https://") for e in nova_stimme.LAUFZEIT)
    assert all(len(s["onnx"][1]) == 64 and len(s["json"][1]) == 64 for s in nova_stimme.STIMMEN.values())


# -- Einrichten -----------------------------------------------------------------------------------------------
def _fake_laufzeit(monkeypatch):
    py = zip_bytes({"python.exe": b"MZ", "python314.zip": b"PK", "python314._pth": "python314.zip\n.\n"})
    whl = zip_bytes({"piper/__init__.py": "", "piper_tts-1.9.1.dist-info/METADATA": "x",
                     "../boese.txt": "nie ausserhalb schreiben"})
    teile = [eintrag("python-embed.zip", "python", py, "https://py/emb.zip"),
             eintrag("piper.whl", "wheel", whl, "https://pypi/piper.whl")]
    monkeypatch.setattr(nova_stimme, "LAUFZEIT", teile)
    return {"https://py/emb.zip": py, "https://pypi/piper.whl": whl}


def test_laufzeit_einrichten(monkeypatch, stimm_ordner):
    dateien = _fake_laufzeit(monkeypatch)
    gesehen = []
    ok, meldung = nova_stimme.laufzeit_einrichten(fortschritt=lambda *a: gesehen.append(a[0]),
                                                  urlopen=fake_netz(dateien))
    assert ok, meldung
    lz = stimm_ordner / "laufzeit"
    assert (lz / "python" / "python.exe").is_file()
    assert (lz / "python" / "Lib" / "site-packages" / "piper" / "__init__.py").is_file()
    assert (lz / "python" / "python314._pth").read_text() == "python314.zip\n.\nLib\\site-packages\n"
    assert "piper1-gpl" in (lz / "LIZENZEN.txt").read_text(encoding="utf-8")
    assert "PiperVoice" in (lz / "nova_piper_dienst.py").read_text(encoding="utf-8")
    assert not (stimm_ordner / "boese.txt").exists() and not (lz / "python" / "Lib" / "boese.txt").exists()
    assert not (stimm_ordner / "_downloads").exists()        # Downloads danach aufgeraeumt
    assert nova_stimme.laufzeit_da()
    assert "python-embed.zip" in gesehen


def test_laufzeit_mit_falscher_pruefsumme_bleibt_unvollstaendig(monkeypatch, stimm_ordner):
    dateien = _fake_laufzeit(monkeypatch)
    dateien["https://pypi/piper.whl"] = b"veraendert"
    ok, meldung = nova_stimme.laufzeit_einrichten(urlopen=fake_netz(dateien))
    assert not ok and "Laufzeit" in meldung
    assert not nova_stimme.laufzeit_da() and not (stimm_ordner / "laufzeit").exists()


def test_neuer_nova_stand_baut_laufzeit_neu(monkeypatch, stimm_ordner):
    dateien = _fake_laufzeit(monkeypatch)
    assert nova_stimme.laufzeit_einrichten(urlopen=fake_netz(dateien))[0]
    teile = list(nova_stimme.LAUFZEIT)
    teile[1] = dict(teile[1], sha256="f" * 64)               # anderes Bauteil im neuen Nova-Stand
    monkeypatch.setattr(nova_stimme, "LAUFZEIT", teile)
    assert not nova_stimme.laufzeit_da()


def test_stimme_laden_und_bereit(monkeypatch, stimm_ordner):
    onnx, konfig = b"o" * 2048, b'{"audio": {"sample_rate": 22050}}'
    s = dict(nova_stimme.STIMMEN["kerstin"], onnx=(len(onnx), hashlib.sha256(onnx).hexdigest()),
             json=(len(konfig), hashlib.sha256(konfig).hexdigest()))
    monkeypatch.setitem(nova_stimme.STIMMEN, "kerstin", s)
    basis = nova_stimme._HF + s["pfad"] + s["datei"]
    ok, _ = nova_stimme.stimme_laden("kerstin", urlopen=fake_netz({basis + ".onnx": onnx, basis + ".onnx.json": konfig}))
    assert ok and nova_stimme.stimme_da("kerstin") and not nova_stimme.stimme_da("thorsten")
    assert not nova_stimme.bereit("kerstin", "piper")         # Piper-Motor: Laufzeit fehlt noch
    assert nova_stimme.zustand("kerstin", "piper")["download_mb"] > 0
    # eigener Motor: nur die Stimme noetig (onnxruntime steckt in Nova)
    monkeypatch.setattr("assistant.nova_sprachmotor.onnx_da", lambda: True)
    assert nova_stimme.bereit("kerstin", "eigen") and nova_stimme.download_mb("kerstin", "eigen") == 0
    assert (onnx_pfad := nova_stimme.stimm_dateien("kerstin")[0]).with_name("LIZENZEN.txt").is_file()
    assert "Cori Samuel" in onnx_pfad.with_name("LIZENZEN.txt").read_text(encoding="utf-8")


def test_nur_windows(monkeypatch, stimm_ordner):
    monkeypatch.setattr(nova_stimme.sys, "platform", "linux")
    ok, meldung = nova_stimme.laufzeit_einrichten(urlopen=fake_netz({}))
    assert not ok and "Windows" in meldung


# -- Motor: echtes Protokoll ueber eine Pipe (mit einem Ersatz-Dienst statt Piper) ------------------------------
ERSATZ_DIENST = textwrap.dedent('''
    import json, sys, wave
    print(json.dumps({"bereit": True, "rate": 22050}), flush=True)
    for zeile in sys.stdin:
        auftrag = json.loads(zeile)
        if auftrag["text"] == "kaputt":
            print("FEHLER Text unlesbar", flush=True)
            continue
        with wave.open(auftrag["output_file"], "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
            w.writeframes(b"\\x01\\x00" * (100 * len(auftrag["text"])))
        print(auftrag["output_file"], flush=True)
''')


def test_motor_protokoll_ueber_pipe(tmp_path):
    skript = tmp_path / "dienst.py"
    skript.write_text(ERSATZ_DIENST, encoding="utf-8")
    m = nova_stimme.Motor([sys.executable, "-I", str(skript)], tmp_path, start_timeout=30)
    try:
        assert m.rate == 22050 and m.lebt()
        pcm, rate = nova_stimme.wav_lesen(m.wav("Hallo \u00e4\u00f6\u00fc"))   # Umlaute gehen als \\u-Escapes
        assert rate == 22050 and len(pcm) == 2 * 100 * len("Hallo \u00e4\u00f6\u00fc")
        with pytest.raises(nova_stimme.MotorFehler, match="unlesbar"):
            m.wav("kaputt")
        assert m.wav("noch einer")                            # nach einem Fehler geht es weiter
        assert not list((tmp_path / "temp").iterdir())        # WAV-Dateien werden aufgeraeumt
    finally:
        m.beenden()


def test_motor_der_nicht_startet(tmp_path):
    skript = tmp_path / "dienst.py"
    skript.write_text("print('Traceback: piper fehlt')", encoding="utf-8")
    with pytest.raises(nova_stimme.MotorFehler, match="startet nicht"):
        nova_stimme.Motor([sys.executable, "-I", str(skript)], tmp_path, start_timeout=30)


# -- NovaSpeaker: zentrale Stimme fuer alle Modi ----------------------------------------------------------------
class FakeMotor:
    def __init__(self):
        self.texte = []
        self.rate = 22050

    def lebt(self):
        return True

    def wav(self, text):
        self.texte.append(text)
        return nova_stimme.wav_bauen(b"\x00\x00" * 10, 22050)

    def beenden(self):
        pass


def test_nova_speaker_spricht_satz_fuer_satz(stimm_ordner):
    motor = FakeMotor()
    spk = voice.NovaSpeaker(SimpleNamespace(stimme="nova", stimme_name="thorsten", stimme_tempo=1.0),
                            http=lambda *a: b"", motor_fabrik=lambda name, laenge: motor)
    assert spk.available
    spk.say("Erster Satz. Zweiter Satz! **Fett** und `Code`.")
    assert spk.wait(5)
    assert motor.texte == ["Erster Satz.", "Zweiter Satz!", "Fett und Code."]
    assert spk.completed == 1                     # ein say() = eine Einheit fuer den Live-Modus
    assert spk._voice_id == "thorsten"


def test_stop_bricht_ab(stimm_ordner):
    halt = threading.Event()

    class Langsam(FakeMotor):
        def wav(self, text):
            halt.wait(2)
            return super().wav(text)

    motor = Langsam()
    spk = voice.NovaSpeaker(SimpleNamespace(stimme="nova", stimme_name="", stimme_tempo=1.0),
                            http=lambda *a: b"", motor_fabrik=lambda n, l: motor)
    spk.say("Eins. Zwei. Drei. Vier.")
    spk.stop()
    halt.set()
    assert spk.wait(5)
    import time

    time.sleep(0.3)
    assert len(motor.texte) <= 2


def test_build_speaker_nova_faellt_ohne_download_auf_frei(stimm_ordner):
    spk = voice.build_speaker(SimpleNamespace(stimme="nova", stimme_name="", stimme_tempo=1.0))
    assert isinstance(spk, voice.Speaker)


def test_build_speaker_nova_wenn_bereit(monkeypatch, stimm_ordner):
    monkeypatch.setattr(nova_stimme, "bereit", lambda name="", art=None: True)
    spk = voice.build_speaker(SimpleNamespace(stimme="nova", stimme_name="", stimme_tempo=1.0), http=lambda *a: b"")
    assert isinstance(spk, voice.NovaSpeaker)


def test_lokal_nimmt_nova_vor_altem_piper(monkeypatch, stimm_ordner):
    from assistant import stimme_lokal

    monkeypatch.setattr(stimme_lokal, "beste_stufe", lambda: "piper")
    monkeypatch.setattr(nova_stimme, "bereit", lambda name="", art=None: True)
    spk = voice.build_speaker(SimpleNamespace(stimme="lokal", stimme_name="", stimme_tempo=1.0), http=lambda *a: b"")
    assert isinstance(spk, voice.NovaSpeaker)


def test_nova_steht_in_der_auswahl():
    info = voice.stimme_info("nova")
    assert info["id"] == "nova" and info["kostenlos"]
    assert voice.stimme_info("gibtsnicht")["id"] == "frei"


def test_motor_wird_geteilt_und_bei_tempowechsel_neu(stimm_ordner):
    gebaut = []

    def fabrik(name, laenge):
        gebaut.append((name, laenge))
        return FakeMotor()

    a = nova_stimme.motor("kerstin", 1.0, fabrik=fabrik)
    b = nova_stimme.motor("kerstin", 1.0, fabrik=fabrik)
    c = nova_stimme.motor("kerstin", 1.25, fabrik=fabrik)
    assert a is b and c is not a
    assert gebaut == [("kerstin", 1.0), ("kerstin", 0.8)]


def test_sprechen_wav_fuer_telefon(stimm_ordner):
    nova_stimme.motor("kerstin", 1.0, fabrik=lambda n, l: FakeMotor())
    daten = nova_stimme.sprechen_wav("Hallo", rate=16000)
    _pcm, rate = nova_stimme.wav_lesen(daten)
    assert rate == 16000


def test_manifest_json(stimm_ordner, monkeypatch):
    dateien = _fake_laufzeit(monkeypatch)
    nova_stimme.laufzeit_einrichten(urlopen=fake_netz(dateien))
    m = json.loads((stimm_ordner / "laufzeit" / "manifest-nova.json").read_text(encoding="utf-8"))
    assert m["bauteile"] == [e["sha256"] for e in nova_stimme.LAUFZEIT]
    assert Path(nova_stimme.dienst_pfad()).is_file()
