"""Transkription "auto" (1.180.0): mit Grafikkarte large-v3-turbo, wenn es schon da ist (gemessen 5,6 % statt
10,4 % Fehler bei small, gleich schnell), sonst das genaueste vorhandene kleine Modell - nie ein grosser
Download ohne Wunsch. Das alte Vorlagen-"small" wird einmal auf "auto" umgestellt. Whisper laedt schon beim
Druecken der Sprechtaste. Ohne Netz, ohne GPU, ohne echtes Mikrofon."""
import json
import threading
from types import SimpleNamespace

import pytest

from assistant import voice as V
from assistant import whisper_motor as W


@pytest.fixture(autouse=True)
def _sauber():
    W._zuruecksetzen_fuer_tests()
    yield
    W._zuruecksetzen_fuer_tests()


def _da(monkeypatch, *modelle, gpu=True):
    monkeypatch.setattr(W, "modell_heruntergeladen", lambda m: m in modelle)
    monkeypatch.setattr(W, "gpu_bereit", lambda settings: gpu)


def _einst(modell="auto", **kw):
    return SimpleNamespace(whisper_modell=modell, whisper_geraet="auto", sprache="de", erkennung="auto", **kw)


def test_auto_mit_grafikkarte_und_turbo_nimmt_turbo(monkeypatch):
    _da(monkeypatch, "large-v3-turbo", "small")
    assert W.modell_name(_einst()) == "large-v3-turbo"


def test_auto_ohne_grafikkarte_nimmt_nie_turbo(monkeypatch):
    _da(monkeypatch, "large-v3-turbo", "small", gpu=False)
    assert W.modell_name(_einst()) == "small"


def test_auto_ohne_turbo_laedt_nichts_grosses(monkeypatch):
    _da(monkeypatch, "base")
    assert W.modell_name(_einst()) == "base"      # das genaueste schon vorhandene kleine Modell
    _da(monkeypatch)
    assert W.modell_name(_einst()) == "small"     # gar nichts da: wie die alte Vorlage


def test_feste_einstellung_bleibt(monkeypatch):
    _da(monkeypatch, "large-v3-turbo")
    assert W.modell_name(_einst("small")) == "small"
    assert W.modell_name(_einst("turbo")) == "large-v3-turbo"
    assert W.modell_name(_einst("")) == "base"
    assert W.modell_name(_einst("small"), name="auto") == "large-v3-turbo"   # Mitschnitt reicht 'auto' durch


def test_modell_holen_laedt_das_aufgeloeste_modell(monkeypatch):
    _da(monkeypatch, "large-v3-turbo")
    monkeypatch.setattr(W, "geraet_waehlen", lambda settings: ("cuda", "float16"))
    geladen = []

    def fabrik(quelle, device, compute_type):
        geladen.append(quelle)
        return SimpleNamespace()

    W.modell_holen(_einst(), fabrik=fabrik)
    assert geladen == ["mobiuslabsgmbh/faster-whisper-large-v3-turbo"]
    assert W.modell_geladen(_einst())


def test_stufe_und_status_kennen_auto(monkeypatch):
    _da(monkeypatch, "large-v3-turbo")
    monkeypatch.setattr(W, "gpu_anzahl", lambda: 0)
    assert W.stufe_fuer_modell("auto") == "automatisch"
    assert W.modell_fuer_stufe("auto") == "auto"
    st = W.status(_einst())
    assert st["einstellung"] == "auto" and st["modell"] == "large-v3-turbo"


def _projekt(tmp_path, modell="small"):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "settings.toml").write_text(
        f'[voice]\nerkennung = "auto"\nwhisper_modell = "{modell}"\nsprache = "de"\n', encoding="utf-8")
    return tmp_path


def test_vorlagen_small_wird_einmal_auto(tmp_path):
    root = _projekt(tmp_path)
    einst = _einst("small")
    assert W.standard_umstellen(root, einst) is True
    assert einst.whisper_modell == "auto"
    assert 'whisper_modell = "auto"' in (root / "config" / "settings.toml").read_text(encoding="utf-8")
    marke = json.loads((root / "data" / "whisper_auto.json").read_text(encoding="utf-8"))
    assert marke["vorher"] == "small" and marke["umgestellt"] is True
    # wer danach bewusst wieder small waehlt, behaelt es
    einst.whisper_modell = "small"
    assert W.standard_umstellen(root, einst) is False
    assert einst.whisper_modell == "small"


@pytest.mark.parametrize("modell", ["base", "medium", "large-v3-turbo", "auto"])
def test_andere_einstellung_bleibt_unberuehrt(tmp_path, modell):
    root = _projekt(tmp_path, modell)
    einst = _einst(modell)
    assert W.standard_umstellen(root, einst) is False
    assert einst.whisper_modell == modell
    assert f'whisper_modell = "{modell}"' in (root / "config" / "settings.toml").read_text(encoding="utf-8")
    assert (root / "data" / "whisper_auto.json").exists()


def test_ohne_projektordner_keine_umstellung():
    einst = _einst("small")
    assert W.standard_umstellen(None, einst) is False
    assert einst.whisper_modell == "small"


def test_mitschnitt_reicht_auto_durch(tmp_path):
    from assistant.mitschnitt import Mitschnitt

    assert Mitschnitt(tmp_path, modell="auto").modell == "auto"
    assert Mitschnitt(tmp_path, modell="quatsch").modell == "base"


def test_aufnahme_start_laedt_whisper_im_hintergrund(monkeypatch):
    """Die Aufnahme startet sofort; Whisper laedt nebenher (sonst wartete die erste Erkennung 1-3 s)."""
    import sys

    class Strom:
        def __init__(self, **kw):
            self.gestartet = False

        def start(self):
            self.gestartet = True

    monkeypatch.setitem(sys.modules, "sounddevice", SimpleNamespace(RawInputStream=Strom))
    geladen = threading.Event()
    cap = V.VoiceCapture(_einst())
    monkeypatch.setattr(cap, "vorladen", lambda: geladen.set())
    cap.start()
    assert cap._stream.gestartet
    assert geladen.wait(2.0)


def test_vorladen_stellt_im_testlauf_nichts_um(monkeypatch, tmp_path):
    root = _projekt(tmp_path)
    monkeypatch.setattr(V, "_importable", lambda name: True)
    monkeypatch.setattr(W, "vorladen", lambda settings: None)
    cap = V.VoiceCapture(_einst("small", ), root=root)
    monkeypatch.setattr(cap, "_whisper_lohnt", lambda: True)
    cap.vorladen()
    assert cap.settings.whisper_modell == "small"            # Tests fassen die echte Einstellung nie an
    assert not (root / "data" / "whisper_auto.json").exists()


def test_vorladen_stellt_ausserhalb_der_tests_einmal_um(monkeypatch, tmp_path):
    from assistant import feedback

    root = _projekt(tmp_path)
    monkeypatch.setattr(feedback, "testlauf_ohne_netz", lambda: False)
    monkeypatch.setattr(V, "_importable", lambda name: True)
    aufrufe = []
    monkeypatch.setattr(W, "vorladen", lambda settings: aufrufe.append(settings.whisper_modell))
    cap = V.VoiceCapture(_einst("small"), root=root)
    monkeypatch.setattr(cap, "_whisper_lohnt", lambda: True)
    cap.vorladen()
    cap.vorladen()
    assert aufrufe == ["auto", "auto"]
    assert json.loads((root / "data" / "whisper_auto.json").read_text(encoding="utf-8"))["umgestellt"] is True


def test_einstellungsseite_bietet_auto_an():
    from assistant import einstellungen

    eintrag = next(e for e in einstellungen.SCHEMA if e[1] == "whisper_modell")
    werte = [o["wert"] for o in eintrag[4]]
    assert werte[0] == "auto" and "large-v3-turbo" in werte


def test_standard_ist_auto():
    from assistant.config import VoiceSettings

    assert VoiceSettings().whisper_modell == "auto"


def test_gpu_voll_auto_nimmt_auf_der_cpu_small(monkeypatch):
    """Zu wenig Grafikspeicher (z.B. waehrend eines Spiels): CPU-Rueckfall - und dann nicht das grosse turbo
    auf dem Prozessor (langsam), sondern small."""
    monkeypatch.setattr(W, "modell_heruntergeladen", lambda m: m in ("large-v3-turbo", "small"))
    monkeypatch.setattr(W, "gpu_anzahl", lambda: 1)
    monkeypatch.setattr(W, "cuda_bibliotheken_laden", lambda: (True, ""))
    geladen = []

    def fabrik(quelle, device, compute_type):
        geladen.append((quelle, device))
        if device == "cuda":
            raise RuntimeError("CUDA failed with error out of memory")
        return SimpleNamespace()

    _modell, geraet = W.modell_holen(_einst(), fabrik=fabrik)
    assert geraet == "cpu"
    assert geladen == [("mobiuslabsgmbh/faster-whisper-large-v3-turbo", "cuda"), ("small", "cpu")]
    assert W.modell_geladen(_einst())          # naechster Aufruf: kein Neuladen


def test_gpu_voll_feste_wahl_bleibt(monkeypatch):
    monkeypatch.setattr(W, "modell_heruntergeladen", lambda m: True)
    monkeypatch.setattr(W, "gpu_anzahl", lambda: 1)
    monkeypatch.setattr(W, "cuda_bibliotheken_laden", lambda: (True, ""))
    geladen = []

    def fabrik(quelle, device, compute_type):
        geladen.append((quelle, device))
        if device == "cuda":
            raise RuntimeError("out of memory")
        return SimpleNamespace()

    W.modell_holen(_einst("large-v3-turbo"), fabrik=fabrik)
    assert geladen[-1] == ("mobiuslabsgmbh/faster-whisper-large-v3-turbo", "cpu")
