"""Tests fuer die Plattform-/OS-Kompatibilitaet (assistant/plattform.py) und das Werkzeug 'plattform'.

Nova soll auf moeglichst JEDEM OS laufen (oder ehrlich sagen, wenn nicht). erkennen() ist mit
injizierten Werten testbar, ohne das echte Testsystem zu betreffen.
"""
from __future__ import annotations

import types

from assistant import plattform as P
from assistant.tools.base import ToolContext
from assistant.tools.plattform_tool import PlattformTool


def _ctx():
    return ToolContext(permissions=None, extra={"config": types.SimpleNamespace(project_root=".")})


def test_windows_voll():
    i = P.erkennen(system="Windows", release="11", env={})
    assert i["system"] == "Windows" and i["grad"] == P.VOLL and i["gui_moeglich"] is True


def test_macos_gut():
    i = P.erkennen(system="Darwin", release="23.0.0", env={})
    assert i["system"] == "macOS" and i["grad"] == P.GUT and i["gui_moeglich"] is True


def test_linux_mit_display_gut_ohne_terminal():
    mit = P.erkennen(system="Linux", release="6.1", env={"DISPLAY": ":0"})
    ohne = P.erkennen(system="Linux", release="6.1", env={})
    assert mit["grad"] == P.GUT and mit["gui_moeglich"] is True
    assert ohne["grad"] == P.TEILWEISE and ohne["gui_moeglich"] is False


def test_termux_wird_als_android_erkannt():
    i = P.erkennen(system="Linux", release="6.1", env={"TERMUX_VERSION": "0.118"})
    assert i["system"] == "Android" and i["variante"] == "Termux"
    assert i["grad"] == P.TEILWEISE and i["termux"] is True and i["paket"] == "termux"


def test_wsl_hinweis():
    i = P.erkennen(system="Linux", release="5.15.0-microsoft-standard-WSL2", env={"DISPLAY": ":0"})
    assert i["wsl"] is True
    assert any("WSL" in h for h in i["hinweise"])


def test_bsd_und_haiku_und_unbekannt():
    assert P.erkennen(system="FreeBSD", release="14", env={})["grad"] == P.TEILWEISE
    assert P.erkennen(system="Haiku", release="1", env={})["system"] == "Haiku"
    unbek = P.erkennen(system="QuatschOS", release="1", env={})
    assert unbek["grad"] == P.EXPERIMENTELL and unbek["gui_moeglich"] is False


def test_container_schaltet_fenster_aus():
    i = P.erkennen(system="Linux", release="6.1", env={"DISPLAY": ":0", "container": "docker"})
    assert i["gui_moeglich"] is False and i["grad"] in (P.GUT, P.TEILWEISE)


def test_erkennen_stuerzt_nie_ab():
    # Auch bei Unsinn kommt ein brauchbares Ergebnis zurueck.
    i = P.erkennen(system=None, release=None, env={})
    assert i["grad"] in (P.VOLL, P.GUT, P.TEILWEISE, P.EXPERIMENTELL)


def test_urteil_fuer_appliance_ist_nur_fern():
    for n in ("Dell ThinOS", "TempleOS", "Smart TV Tizen", "PlayStation 5", "Arduino"):
        assert P.urteil_fuer(n)["grad"] == P.NUR_FERN


def test_urteil_fuer_ios_ehrlich():
    u = P.urteil_fuer("iOS")
    assert u["grad"] == P.NUR_FERN and "Apple" in u["notiz"]


def test_urteil_fuer_bekannte_systeme():
    assert P.urteil_fuer("Windows 11")["grad"] == P.VOLL
    assert P.urteil_fuer("Ubuntu")["grad"] == P.GUT
    assert P.urteil_fuer("macOS Sonoma")["grad"] == P.GUT
    assert P.urteil_fuer("Android")["grad"] == P.TEILWEISE


def test_urteil_fuer_unbekannt_ist_experimentell():
    assert P.urteil_fuer("VoellichNeuesOS 2031")["grad"] == P.EXPERIMENTELL


def test_faehigkeiten_pc_steuern_nur_windows():
    win = P.faehigkeiten(P.erkennen(system="Windows", release="11", env={}))
    lin = P.faehigkeiten(P.erkennen(system="Linux", release="6.1", env={"DISPLAY": ":0"}))
    assert win["pc_steuern"] is True and lin["pc_steuern"] is False
    assert win["cloud_gehirn"] is True and lin["cloud_gehirn"] is True


def test_bericht_nennt_system_und_grad():
    t = P.bericht(P.erkennen(system="Windows", release="11", env={}))
    assert "Windows" in t and "Kompatibilitaet" in t


def test_werkzeug_ohne_system_meldet_aktuelles():
    out = PlattformTool().run(_ctx())
    assert "Nova laeuft auf" in out


def test_werkzeug_mit_system_urteilt():
    out = PlattformTool().run(_ctx(), system="Haiku")
    assert "Haiku" in out
    out2 = PlattformTool().run(_ctx(), system="iOS")
    assert "woanders" in out2 or "Apple" in out2
