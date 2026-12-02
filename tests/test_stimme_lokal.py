"""Lokale Stimme (Stufe A Chatterbox -> B Piper -> C frei). Netz-/Modell-freie Teile: Integritaet
(echte SHA-256 + Manifest), Stufen-Auswahl, Download-Ablauf (Fake-Snapshot), Installations-Logik."""
from pathlib import Path

from assistant import stimme_lokal as SL


def _tmp_dir(monkeypatch, tmp_path):
    """stimme_dir() auf einen Testordner umbiegen (statt ~/.nova-stimme)."""
    d = tmp_path / "stimme"
    monkeypatch.setattr(SL, "stimme_dir", lambda: d)
    return d


# -- Integritaet: echte Hashes, Manifest, Pruefung --------------------------------
def test_sha256_und_manifest_roundtrip(monkeypatch, tmp_path):
    d = _tmp_dir(monkeypatch, tmp_path)
    cb = SL.chatterbox_dir()
    cb.mkdir(parents=True)
    f1 = cb / "model.safetensors"
    f1.write_bytes(b"ABC" * 1000)
    f2 = cb / "config.json"
    f2.write_text("{}", encoding="utf-8")
    SL.manifest_schreiben(cb, "rev123", [f1, f2])
    m = SL.manifest_lesen(cb)
    assert m["revision"] == "rev123" and len(m["dateien"]) == 2
    assert SL.pruefe_manifest(cb)[0] is True
    assert SL.chatterbox_modell_da() is True


def test_pruefe_manifest_findet_schaden(monkeypatch, tmp_path):
    d = _tmp_dir(monkeypatch, tmp_path)
    cb = SL.chatterbox_dir()
    cb.mkdir(parents=True)
    f = cb / "model.safetensors"
    f.write_bytes(b"X" * 500)
    SL.manifest_schreiben(cb, "r", [f])
    assert SL.pruefe_manifest(cb)[0] is True
    f.write_bytes(b"Y" * 500)                    # gleiche Groesse, anderer Inhalt -> Hash kippt
    ok, grund = SL.pruefe_manifest(cb)
    assert ok is False and "summe" in grund.lower()
    f.unlink()                                   # Datei weg -> fehlt
    assert SL.pruefe_manifest(cb)[0] is False


def test_ohne_manifest_nicht_bereit(monkeypatch, tmp_path):
    _tmp_dir(monkeypatch, tmp_path)
    assert SL.chatterbox_modell_da() is False
    assert SL.pruefe_manifest(SL.chatterbox_dir())[0] is False


# -- Beste Stufe (A -> B -> C) ----------------------------------------------------
def test_beste_stufe_waehlt_reihenfolge(monkeypatch):
    monkeypatch.setattr(SL, "chatterbox_bereit", lambda: True)
    monkeypatch.setattr(SL, "piper_bereit", lambda: True)
    assert SL.beste_stufe() == "chatterbox"
    monkeypatch.setattr(SL, "chatterbox_bereit", lambda: False)
    assert SL.beste_stufe() == "piper"
    monkeypatch.setattr(SL, "piper_bereit", lambda: False)
    assert SL.beste_stufe() == "frei"


def test_stufen_status_form(monkeypatch, tmp_path):
    _tmp_dir(monkeypatch, tmp_path)
    monkeypatch.setattr(SL, "chatterbox_paket_da", lambda: False)
    monkeypatch.setattr(SL, "gpu_da", lambda: False)
    monkeypatch.setattr(SL, "piper_bereit", lambda: False)
    s = SL.stufen_status()
    assert s["beste"] == "frei"
    assert s["frei"]["bereit"] is True
    assert s["chatterbox"]["bereit"] is False and s["chatterbox"]["ungefaehr_mb"] == SL.CHATTERBOX_UNGEFAEHR_MB


def test_referenz_wav_optional(monkeypatch, tmp_path):
    d = _tmp_dir(monkeypatch, tmp_path)
    assert SL.referenz_wav() is None            # ohne Datei: neutrale Standardstimme (kein Klonen)
    d.mkdir(parents=True)
    (d / "referenz.wav").write_bytes(b"RIFF....WAVE")
    assert SL.referenz_wav() == d / "referenz.wav"


# -- Download (Fake-Snapshot statt echtem ~1-GB-Download) -------------------------
def _fake_snapshot(repo, revision, local_dir):
    p = Path(local_dir)
    p.mkdir(parents=True, exist_ok=True)
    (p / "t3_v3.safetensors").write_bytes(b"MODELL" * 1000)
    (p / "config.json").write_text('{"v": 3}', encoding="utf-8")
    return str(p)


def test_lade_chatterbox_schreibt_manifest(monkeypatch, tmp_path):
    _tmp_dir(monkeypatch, tmp_path)
    schritte = []
    ok, msg = SL.lade_chatterbox(fortschritt=lambda n, d, t: schritte.append((n, d, t)),
                                 snapshot=_fake_snapshot)
    assert ok is True and "lokal" in msg.lower()
    assert SL.chatterbox_modell_da() is True     # Manifest + Hashes passen zum Download
    assert schritte and schritte[-1][1] == schritte[-1][2]   # Fortschritt bis 100 %


def test_lade_chatterbox_ohne_dateien_meldet_fehler(monkeypatch, tmp_path):
    _tmp_dir(monkeypatch, tmp_path)
    ok, msg = SL.lade_chatterbox(snapshot=lambda repo, rev, d: str(d))   # schreibt nichts
    assert ok is False and "fehlen" in msg.lower()


# -- Installieren: Paket + GPU-Bedingungen ---------------------------------------
def test_installiere_ohne_gpu_nimmt_piper(monkeypatch, tmp_path):
    _tmp_dir(monkeypatch, tmp_path)
    monkeypatch.setattr(SL, "chatterbox_paket_da", lambda: True)   # Paket da, aber keine GPU
    monkeypatch.setattr(SL, "gpu_da", lambda: False)
    ok, msg = SL.installiere(run=lambda cmd: None)
    assert ok is False and ("gpu" in msg.lower() or "grafikkarte" in msg.lower())


def test_installiere_happy_path(monkeypatch, tmp_path):
    _tmp_dir(monkeypatch, tmp_path)
    monkeypatch.setattr(SL, "chatterbox_paket_da", lambda: True)
    monkeypatch.setattr(SL, "gpu_da", lambda: True)
    ok, msg = SL.installiere(snapshot=_fake_snapshot)
    assert ok is True and SL.chatterbox_modell_da() is True
