"""Tests fuer das 3D-Druck-Grundgeruest (drucken3d.py) - Charakter "3D-Macher".

OpenSCAD und der Finder werden ueber Fakes ersetzt; keine 3D-Software noetig.
"""
from __future__ import annotations

import pytest

from assistant import drucken3d


# -- SCAD-Erzeugung (rein) ---------------------------------------------------

def test_scad_grundkoerper():
    assert "cube([20, 10, 5]" in drucken3d.scad_quader(20, 10, 5)
    z = drucken3d.scad_zylinder(20, 8)
    assert "cylinder(" in z and "r=10" in z and "h=8" in z
    assert "sphere(r=5" in drucken3d.scad_kugel(10)


def test_scad_text_maskiert():
    s = drucken3d.scad_text('Hallo "Welt"', hoehe=12, dicke=4)
    assert "linear_extrude(height=4)" in s
    assert 'text("Hallo \\"Welt\\""' in s
    assert "size=12" in s


def test_scad_relief_hat_surface_und_resize():
    s = drucken3d.scad_relief(r"C:\bilder\foto.png", 100, 80, 3)
    assert "surface(file=" in s
    assert "C:/bilder/foto.png" in s      # Backslashes zu Slashes
    assert "resize([100, 80, 3])" in s


def test_scad_resize_import():
    s = drucken3d.scad_resize_import(r"C:\m\teil.stl", 50, 0, 0)
    assert 'import("C:/m/teil.stl")' in s
    assert "resize([50, 0, 0])" in s      # 0 = frei/proportional


# -- Finder ------------------------------------------------------------------

def test_finde_programme_mit_injiziertem_sucher():
    def fake(muster):
        return [muster] if "openscad.exe" in muster.lower() else []

    gefunden = drucken3d.finde_programme(sucher=fake)
    assert any(n == "OpenSCAD" for n, _ in gefunden)


def test_finde_openscad_ueber_programme(monkeypatch):
    monkeypatch.setattr(drucken3d.shutil, "which", lambda name: None)
    treffer = drucken3d.finde_openscad(sucher=lambda m: [m] if "openscad.exe" in m.lower() else [])
    assert treffer and "openscad.exe" in treffer.lower()


def test_vorschlag_text_nennt_openscad():
    assert "OpenSCAD" in drucken3d.vorschlag_text()


# -- Installer ---------------------------------------------------------------

class _FakeProc:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def test_installiere_openscad_winget_id():
    gesehen = {}

    def fake_run(args):
        gesehen["args"] = args
        return _FakeProc(0)

    ok, _ = drucken3d.installiere("OpenSCAD", run=fake_run)
    assert ok
    assert "OpenSCAD.OpenSCAD" in gesehen["args"]


def test_installiere_fehler():
    ok, text = drucken3d.installiere("PrusaSlicer", run=lambda a: _FakeProc(1, stderr="x"))
    assert not ok
    assert "PrusaSlicer" in text


# -- STL ausgeben ------------------------------------------------------------

def test_export_stl_ruft_openscad(tmp_path):
    aufrufe = {}

    def fake_lauf(args):
        aufrufe["args"] = args
        from pathlib import Path
        Path(args[-2 if "-o" in args else -1])  # kein Effekt, nur Zugriff
        # Zieldatei (nach -o) anlegen
        ziel = args[args.index("-o") + 1]
        Path(ziel).write_text("solid\nendsolid\n", encoding="utf-8")

    ziel = tmp_path / "modell.stl"
    ergebnis = drucken3d.export_stl("cube([10,10,10]);", str(ziel),
                                    openscad="openscad", lauf=fake_lauf, arbeitsordner=str(tmp_path))
    assert ergebnis == str(ziel)
    assert ziel.exists()
    assert "openscad" in aufrufe["args"][0]
    assert "-o" in aufrufe["args"]
    # Die .scad-Datei wurde geschrieben
    assert (tmp_path / "modell.scad").exists()


def test_export_stl_ohne_openscad_meldet_sich(tmp_path, monkeypatch):
    monkeypatch.setattr(drucken3d, "finde_openscad", lambda *a, **k: None)
    with pytest.raises(drucken3d.Drucken3dFehler):
        drucken3d.export_stl("cube();", str(tmp_path / "x.stl"), openscad=None, lauf=lambda a: None)


# -- Werkzeug & Charakter ----------------------------------------------------

def test_modell_3d_tool_registriert():
    from assistant.tools import build_registry
    reg = build_registry(include_computer=False, include_agents=False)
    assert "modell_3d" in set(reg.names())


def test_drucker3d_charakter_existiert():
    from assistant import profil
    c = profil.character("drucker3d")
    assert c is not None
    assert "3d" in c.text.lower() or "modell" in c.text.lower()
