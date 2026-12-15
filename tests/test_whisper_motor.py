"""Whisper-Motor (Phase 1 der besseren Spracherkennung): GPU mit sauberem CPU-Rueckfall, turbo als Stufe
'beste', Namensliste (hotwords) + gelernte Begriffe, ein geteiltes Modell. Ohne Netz, ohne GPU, ohne
faster-whisper - alles mit Attrappen."""
from types import SimpleNamespace

import pytest

from assistant import whisper_motor as W

_ECHTER_HF_CACHE = W._hf_cache   # conftest blendet den echten Cache aus; dieser Test prueft genau ihn


@pytest.fixture(autouse=True)
def _sauber(monkeypatch):
    W._zuruecksetzen_fuer_tests()
    yield
    W._zuruecksetzen_fuer_tests()


def _einst(**kw):
    basis = dict(whisper_modell="large-v3-turbo", whisper_geraet="auto", sprache="de", erkennung="auto")
    basis.update(kw)
    return SimpleNamespace(**basis)


class FakeModell:
    def __init__(self, name, device="cpu", compute_type="int8", fehler_beim_erkennen=None, protokoll=None):
        self.name, self.device, self.compute_type = name, device, compute_type
        self.fehler = fehler_beim_erkennen
        self.protokoll = protokoll if protokoll is not None else []

    def transcribe(self, audio, **kw):
        self.protokoll.append((self.device, kw))

        def segmente():
            if self.fehler and self.device == "cuda":
                raise RuntimeError(self.fehler)   # wie CTranslate2: Fehler erst beim Rechnen (Generator)
            yield SimpleNamespace(text=" Hallo Nova, ")
            yield SimpleNamespace(text=" wie geht's? ")

        return segmente(), None


def test_stufe_beste_ist_turbo_und_quelle_wird_aufgeloest():
    assert W.modell_fuer_stufe("beste") == "large-v3-turbo"
    assert W.modell_fuer_stufe("maximal") == "large-v3"
    assert W.modell_normalisieren("turbo") == "large-v3-turbo"
    assert W.modell_quelle("large-v3-turbo") == "mobiuslabsgmbh/faster-whisper-large-v3-turbo"
    assert W.modell_quelle("base") == "base"
    assert W.modell_normalisieren("../../boese") == "base"


def test_ohne_gpu_cpu_int8(monkeypatch):
    monkeypatch.setattr(W, "gpu_anzahl", lambda: 0)
    assert W.geraet_waehlen(_einst()) == ("cpu", "int8")


def test_mit_gpu_und_bibliotheken_cuda_int8_float16(monkeypatch):
    monkeypatch.setattr(W, "gpu_anzahl", lambda: 1)
    monkeypatch.setattr(W, "cuda_bibliotheken_laden", lambda lader=None: (True, ""))
    monkeypatch.setattr(W, "gpu_rechenart", lambda: "int8_float16")
    assert W.geraet_waehlen(_einst()) == ("cuda", "int8_float16")
    assert W.geraet_waehlen(_einst(whisper_geraet="cpu")) == ("cpu", "int8")   # ausdruecklich CPU


def test_gpu_rechenart_halber_grafikspeicher_wenn_moeglich(monkeypatch):
    """int8_float16 (halber Grafikspeicher, gleich genau) - auf Karten ohne int8 weiter float16."""
    import sys
    from types import SimpleNamespace as NS

    monkeypatch.setitem(sys.modules, "ctranslate2", NS(get_supported_compute_types=lambda d: {"float16", "int8_float16"}))
    assert W.gpu_rechenart() == "int8_float16"
    W._zuruecksetzen_fuer_tests()
    monkeypatch.setitem(sys.modules, "ctranslate2", NS(get_supported_compute_types=lambda d: {"float32", "float16"}))
    assert W.gpu_rechenart() == "float16"
    W._zuruecksetzen_fuer_tests()
    monkeypatch.setitem(sys.modules, "ctranslate2", NS())   # Frage geht schief: sicherer Standard
    assert W.gpu_rechenart() == "float16"


def test_gpu_ohne_cuda_bibliotheken_faellt_auf_cpu(monkeypatch):
    monkeypatch.setattr(W, "gpu_anzahl", lambda: 1)
    monkeypatch.setattr(W, "cuda_bibliotheken_laden", lambda lader=None: (False, "cublas fehlt"))
    assert W.geraet_waehlen(_einst()) == ("cpu", "int8")


def test_cuda_bibliotheken_laden_meldet_fehlende_dll(monkeypatch, tmp_path):
    monkeypatch.setattr(W.sys, "platform", "win32")
    monkeypatch.setattr(W, "_cuda_kandidaten", lambda: [])
    monkeypatch.setenv("PATH", "")

    def lader(name):
        if "cublasLt" in name:
            raise OSError("nicht gefunden")

    ok, grund = W.cuda_bibliotheken_laden(lader=lader)
    assert not ok and "cublasLt64_12.dll" in grund and "CPU" in grund


def test_cuda_bibliotheken_mit_vollem_pfad_vorgeladen(monkeypatch, tmp_path):
    monkeypatch.setattr(W.sys, "platform", "win32")
    for name in W.CUDA_DLLS:
        (tmp_path / name).write_bytes(b"MZ")
    monkeypatch.setattr(W, "_cuda_kandidaten", lambda: [tmp_path])
    monkeypatch.setattr(W.os, "add_dll_directory", lambda p: None, raising=False)
    monkeypatch.setenv("PATH", "")
    geladen = []
    ok, _ = W.cuda_bibliotheken_laden(lader=geladen.append)
    assert ok and geladen == [str(tmp_path / n) for n in W.CUDA_DLLS]
    assert str(tmp_path) in W.os.environ["PATH"]


def test_gpu_ladefehler_faellt_auf_cpu_zurueck(monkeypatch):
    monkeypatch.setattr(W, "gpu_anzahl", lambda: 1)
    monkeypatch.setattr(W, "cuda_bibliotheken_laden", lambda lader=None: (True, ""))

    def fabrik(name, device, compute_type):
        if device == "cuda":
            raise RuntimeError("CUDA failed with error out of memory")
        return FakeModell(name, device, compute_type)

    modell, geraet = W.modell_holen(_einst(), fabrik=fabrik)
    assert geraet == "cpu" and modell.compute_type == "int8"
    assert "out of memory" in W.zustand()["gpu_problem"]
    # danach bleibt es fuer diesen Lauf bei der CPU (kein erneuter GPU-Versuch je Aufnahme)
    assert W.geraet_waehlen(_einst()) == ("cpu", "int8")


def test_gpu_fehler_beim_erkennen_wiederholt_auf_cpu(monkeypatch):
    monkeypatch.setattr(W, "gpu_anzahl", lambda: 1)
    monkeypatch.setattr(W, "cuda_bibliotheken_laden", lambda lader=None: (True, ""))
    protokoll = []

    def fabrik(name, device, compute_type):
        return FakeModell(name, device, compute_type, fehler_beim_erkennen="Library cublas64_12.dll is not found",
                          protokoll=protokoll)

    text = W.transkribieren([0.0] * 1600, _einst(), fabrik=fabrik)
    assert text == "Hallo Nova, wie geht's?"
    assert [p[0] for p in protokoll] == ["cuda", "cpu"]
    assert W.zustand()["geraet"] == "cpu"


def test_anderer_fehler_wird_nicht_verschluckt(monkeypatch):
    monkeypatch.setattr(W, "gpu_anzahl", lambda: 0)

    class Kaputt(FakeModell):
        def transcribe(self, audio, **kw):
            raise ValueError("Audio unlesbar")

    with pytest.raises(ValueError):
        W.transkribieren([0.0], _einst(), fabrik=lambda n, device, compute_type: Kaputt(n, device, compute_type))


def test_ein_geteiltes_modell(monkeypatch):
    monkeypatch.setattr(W, "gpu_anzahl", lambda: 0)
    erzeugt = []

    def fabrik(name, device, compute_type):
        erzeugt.append(name)
        return FakeModell(name, device, compute_type)

    a, _ = W.modell_holen(_einst(), fabrik=fabrik)
    b, _ = W.modell_holen(_einst(), fabrik=fabrik)
    assert a is b and erzeugt == ["mobiuslabsgmbh/faster-whisper-large-v3-turbo"]
    assert W.modell_geladen(_einst()) and not W.modell_geladen(_einst(whisper_modell="base"))
    W.modell_holen(_einst(whisper_modell="base"), fabrik=fabrik)   # Wechsel: altes Modell wird freigegeben
    assert erzeugt[-1] == "base" and not W.modell_geladen(_einst())


def test_hotwords_namen_und_vad(monkeypatch):
    monkeypatch.setattr(W, "gpu_anzahl", lambda: 0)
    monkeypatch.setattr(W, "_spitzname", lambda root: "Chef")
    monkeypatch.setattr(W, "initial_prompt", lambda root: "Claude, Vonage")
    protokoll = []
    W.transkribieren([0.0], _einst(), root="egal", ki_name="Nova",
                     fabrik=lambda n, device, compute_type: FakeModell(n, device, compute_type, protokoll=protokoll))
    kw = protokoll[0][1]
    assert kw["hotwords"] == "Nova, Chef"
    assert kw["initial_prompt"] == "Claude, Vonage"
    assert kw["vad_filter"] is True and kw["language"] == "de"
    assert kw["condition_on_previous_text"] is False


def test_altes_faster_whisper_ohne_hotwords(monkeypatch):
    monkeypatch.setattr(W, "gpu_anzahl", lambda: 0)
    monkeypatch.setattr(W, "_spitzname", lambda root: "")
    monkeypatch.setattr(W, "initial_prompt", lambda root: "Claude")
    gesehen = []

    class Alt(FakeModell):
        def transcribe(self, audio, **kw):
            if "hotwords" in kw:
                raise TypeError("transcribe() got an unexpected keyword argument 'hotwords'")
            gesehen.append(kw)
            return iter([SimpleNamespace(text="ok")]), None

    assert W.transkribieren([0.0], _einst(), root="x", fabrik=lambda n, device, compute_type: Alt(n, device, compute_type)) == "ok"
    assert gesehen[0]["initial_prompt"] == "Claude, Nova."


def test_hotwords_ohne_doppelte_namen():
    # nur EIN Name: mit Punkt - "Nova" allein brachte large-v3-turbo aus dem Tritt (37,9 % statt 5,2 % Fehler)
    assert W.hotwords(None, "Nova") == "Nova."
    assert W.hotwords(None, "") == "Nova."
    assert W.hotwords(None, "Jarvis!") == "Jarvis!"


def test_modell_heruntergeladen_schaut_in_den_hf_cache(monkeypatch, tmp_path):
    monkeypatch.setattr(W, "_hf_cache", _ECHTER_HF_CACHE)
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path))
    assert not W.modell_heruntergeladen("large-v3-turbo")
    snap = tmp_path / "models--mobiuslabsgmbh--faster-whisper-large-v3-turbo" / "snapshots" / "abc"
    snap.mkdir(parents=True)
    (snap / "model.bin").write_bytes(b"x")
    assert W.modell_heruntergeladen("large-v3-turbo")
    basis = tmp_path / "models--Systran--faster-whisper-base" / "snapshots" / "1"
    basis.mkdir(parents=True)
    (basis / "model.bin").write_bytes(b"x")
    assert W.modell_heruntergeladen("base")


def test_vorladen_ohne_faster_whisper_tut_nichts(monkeypatch):
    import importlib.util

    monkeypatch.setattr(importlib.util, "find_spec", lambda name: None)
    assert W.vorladen(_einst()) is None


def test_vorladen_im_hintergrund(monkeypatch):
    monkeypatch.setattr(W, "gpu_anzahl", lambda: 0)
    t = W.vorladen(_einst(), fabrik=lambda n, device, compute_type: FakeModell(n, device, compute_type))
    t.join(5)
    assert W.modell_geladen(_einst())
    assert W.vorladen(_einst()) is None   # schon da -> nichts zu tun
