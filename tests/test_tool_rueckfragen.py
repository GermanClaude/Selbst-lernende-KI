"""Vereinheitlichte Rueckfragen maechtiger Werkzeuge: 3D-Programm und Musikstudio fragen - wie die
Geraete-Werkzeuge (geraete.py) und programm_starten (apps.py) - VOR dem Oeffnen/Installieren nach."""
from assistant import drucken3d, musikstudio
from assistant.config import PermissionSettings
from assistant.permissions import PermissionManager
from assistant.tools import ToolContext, build_registry


def _ctx(tmp_path, confirm=lambda m, r: True, safe=False):
    pm = PermissionManager(PermissionSettings(safe_mode=safe, auto_confirm=False), tmp_path, confirm_fn=confirm)
    return ToolContext(permissions=pm, memory=None, extra={"app_root": tmp_path})


# ---------------------------------------------------------------- 3D-Programm (Slicer)
def test_3d_programm_oeffnen_fragt_vorher(tmp_path, monkeypatch):
    monkeypatch.setattr(drucken3d, "finde_programme", lambda: [("OpenSCAD", "C:/x/openscad.exe")])
    geoeffnet = []
    monkeypatch.setattr(drucken3d, "oeffne", lambda p: geoeffnet.append(p))
    gefragt = []
    reg = build_registry()

    # Abgelehnt -> nicht geoeffnet
    out, err = reg.execute(_ctx(tmp_path, confirm=lambda m, r: gefragt.append(m) or False),
                           "modell_3d", {"aktion": "slicer", "slicer_aktion": "oeffnen"})
    assert gefragt and "OpenSCAD" in gefragt[0] and "ffne" in gefragt[0]   # "oeffnen"
    assert geoeffnet == []

    # Erlaubt -> geoeffnet
    out, err = reg.execute(_ctx(tmp_path, confirm=lambda m, r: True),
                           "modell_3d", {"aktion": "slicer", "slicer_aktion": "oeffnen"})
    assert geoeffnet == ["C:/x/openscad.exe"] and "geoeffnet" in out


def test_3d_programm_installieren_fragt_vorher(tmp_path, monkeypatch):
    installiert = []
    monkeypatch.setattr(drucken3d, "installiere", lambda name: installiert.append(name) or (True, f"{name} installiert"))
    gefragt = []
    reg = build_registry()

    out, err = reg.execute(_ctx(tmp_path, confirm=lambda m, r: gefragt.append(m) or False),
                           "modell_3d", {"aktion": "slicer", "slicer_aktion": "installieren", "programm": "OpenSCAD"})
    assert gefragt and "installier" in gefragt[0].lower() and "OpenSCAD" in gefragt[0]
    assert installiert == []   # abgelehnt -> nichts installiert


# ---------------------------------------------------------------- Musikstudio (DAW)
def test_musikstudio_oeffnen_fragt_vorher(tmp_path, monkeypatch):
    monkeypatch.setattr(musikstudio, "finde_studios", lambda: [("LMMS", "C:/x/lmms.exe")])
    geoeffnet = []
    monkeypatch.setattr(musikstudio, "oeffne", lambda p: geoeffnet.append(p))
    gefragt = []
    reg = build_registry()

    # Abgelehnt -> nicht geoeffnet
    out, err = reg.execute(_ctx(tmp_path, confirm=lambda m, r: gefragt.append(m) or False),
                           "musikstudio_oeffnen", {})
    assert gefragt and "LMMS" in gefragt[0]
    assert geoeffnet == []

    # Erlaubt -> geoeffnet
    out, err = reg.execute(_ctx(tmp_path, confirm=lambda m, r: True), "musikstudio_oeffnen", {})
    assert geoeffnet == ["C:/x/lmms.exe"] and "geoeffnet" in out


def test_safe_mode_erlaubt_harmlose_suche(tmp_path, monkeypatch):
    # Suchen/auflisten ist harmlos und soll NICHT durch die Rueckfrage blockiert werden.
    monkeypatch.setattr(drucken3d, "finde_programme", lambda: [("OpenSCAD", "C:/x/openscad.exe")])
    reg = build_registry()
    out, err = reg.execute(_ctx(tmp_path, confirm=lambda m, r: False), "modell_3d",
                           {"aktion": "slicer", "slicer_aktion": "suchen"})
    assert "OpenSCAD" in out and not err
