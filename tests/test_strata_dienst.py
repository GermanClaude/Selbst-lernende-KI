"""Strata-Hintergrunddienst + Leistungs-Profil (Auftrag 3): Profil->Parameter und Hardware-Erkennung sind
reine, testbare Logik. Start/Stop fassen das System an und werden hier nicht ausgefuehrt."""
import types

from assistant import hardware, strata_dienst
from assistant.config import load_config


def test_profil_parameter_stufen():
    hw = {"vram_gb": 8, "ram_gb": 16, "kerne": 8}
    assert strata_dienst.profil_parameter("aus", hw)["aktiv"] is False
    mi = strata_dienst.profil_parameter("minimal", hw)
    assert mi["aktiv"] and mi["prioritaet"] == "niedrig" and mi["kontext"] == 4096 and mi["threads"] == 4
    au = strata_dienst.profil_parameter("auto", hw)
    assert au["prioritaet"] == "normal" and au["kontext"] == 8192
    ma = strata_dienst.profil_parameter("maximal", hw)
    assert ma["prioritaet"] == "hoch" and ma["kontext"] == 32768 and ma["threads"] == 8
    assert strata_dienst.profil_parameter("quatsch", hw)["profil"] == "auto"   # Unsinn -> auto


def test_auto_passt_sich_der_hardware_an():
    assert strata_dienst.profil_parameter("auto", {"vram_gb": 24, "ram_gb": 64, "kerne": 16})["kontext"] == 16384
    assert strata_dienst.profil_parameter("auto", {"vram_gb": 12, "ram_gb": 24, "kerne": 8})["kontext"] == 12288
    assert strata_dienst.profil_parameter("auto", {"vram_gb": 6, "ram_gb": 16, "kerne": 4})["kontext"] == 8192


def test_profil_normalisieren():
    assert strata_dienst.profil_normalisieren("MAXIMAL") == "maximal"
    assert strata_dienst.profil_normalisieren("") == "auto"
    assert strata_dienst.profil_normalisieren("bloedsinn") == "auto"


def test_hardware_messen(monkeypatch):
    monkeypatch.setattr(hardware, "_nvidia", lambda: ("GeForce RTX 4060", 8.0))
    monkeypatch.setattr(hardware, "_ram_gb", lambda: 16.0)
    monkeypatch.setattr(hardware, "_physische_kerne", lambda: 8)
    hw = hardware.messen()
    assert hw["gpu"] == "GeForce RTX 4060" and hw["vram_gb"] == 8.0 and hw["ram_gb"] == 16.0 and hw["kerne"] == 8


def test_hardware_laden_cacht(tmp_path, monkeypatch):
    calls = {"n": 0}

    def fake_messen():
        calls["n"] += 1
        return {"gpu": "Test-GPU", "vram_gb": 8.0, "ram_gb": 16.0, "kerne": 8, "zeit": 1.0}

    monkeypatch.setattr(hardware, "messen", fake_messen)
    a = hardware.laden(tmp_path)            # misst + speichert
    b = hardware.laden(tmp_path)            # aus dem Cache
    assert a["gpu"] == "Test-GPU" and b["gpu"] == "Test-GPU" and calls["n"] == 1
    hardware.laden(tmp_path, neu=True)      # erzwingt frische Messung
    assert calls["n"] == 2


def test_config_profil_default_und_normalisieren(tmp_path):
    from assistant import modelle

    cfg = load_config(tmp_path)
    assert cfg.strata.profil == "auto"
    s = types.SimpleNamespace(model="x", base_url="https://a/v1", max_tokens=8192, temperature=0.7,
                              denken="aus", kontext=16384, profil="quatsch")
    modelle.normalisiere_strata(s)
    assert s.profil == "auto"


def test_controller_zustand(tmp_path, monkeypatch):
    from assistant import hardware as hw_mod
    from assistant.app.controller import AppController

    monkeypatch.setattr(hw_mod, "laden",
                        lambda root, neu=False: {"gpu": "Test", "vram_gb": 8.0, "ram_gb": 16.0, "kerne": 8})
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    ctl = AppController(cfg, lambda *_: None)
    try:
        z = ctl.strata_dienst_zustand()
        assert z["ok"] and z["profil"] == "auto" and z["hardware"]["gpu"] == "Test"
        assert set(z["profile"]) == {"aus", "minimal", "auto", "maximal"}
        assert "parameter" in z and "status" in z
    finally:
        ctl.shutdown()


def test_cpu_mathe_befehlssaetze(monkeypatch):
    """Der 'Mathe-Support' (SIMD-Befehlssaetze wie AVX/AVX2/FMA) kommt aus numpy und landet im Steckbrief -
    wichtig fuer den Herausgeber, um einzuschaetzen, wie schnell Novas lokale KI laeuft (Owner 26.12.2026)."""
    import types
    gefakte = {"SSE2": True, "SSE42": True, "AVX": True, "FMA3": True, "AVX2": True,
               "AVX512F": False, "NEON": False}
    monkeypatch.setitem(__import__("sys").modules, "numpy._core._multiarray_umath",
                        types.SimpleNamespace(__cpu_features__=gefakte))
    assert hardware._cpu_mathe() == ["SSE2", "SSE4.2", "AVX", "FMA", "AVX2"]   # AVX-512 aus -> fehlt


def test_cpu_mathe_ohne_numpy_leer(monkeypatch):
    import builtins
    echt = builtins.__import__

    def ohne_numpy(name, *a, **k):
        if name.startswith("numpy"):
            raise ImportError("kein numpy")
        return echt(name, *a, **k)
    monkeypatch.setattr(builtins, "__import__", ohne_numpy)
    assert hardware._cpu_mathe() == []
