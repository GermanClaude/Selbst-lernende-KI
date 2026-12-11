"""Jede Design-Vorlage hat eine helle UND eine dunkle Fassung - der Hell/Dunkel-Schalter wirkt ueberall."""
from __future__ import annotations

import re

import pytest

from assistant import aussehen


@pytest.mark.parametrize("name", list(aussehen.THEMES))
def test_jede_vorlage_hat_beide_fassungen_gut_lesbar(name):
    pal = aussehen.thema_paletten(name)
    assert set(pal) == {"hell", "dunkel"}
    assert pal[aussehen.thema_modus(name)] == aussehen.THEMES[name]["vars"]     # Original bleibt unveraendert
    for modus, farben in pal.items():
        assert set(farben) == set(aussehen.FARB_VARS)
        dunkel = aussehen._leuchtdichte(farben["bg"]) < 0.3
        assert dunkel == (modus == "dunkel")
        for rolle, mindest in (("text", 4.5), ("text-2", 4.5), ("text-3", 3.0)):
            assert aussehen.kontrast(farben[rolle], farben["surface"]) >= mindest, (name, modus, rolle)


def test_modus_der_vorlagen():
    assert aussehen.thema_modus("pastell") == "hell" and aussehen.thema_modus("hacker") == "dunkel"
    assert aussehen.thema_modus("") == "" and aussehen.thema_modus("gibtsnicht") == ""


def test_css_schaltet_per_data_theme():
    css = aussehen._thema_css("pastell")
    hell = re.search(r':root,:root\[data-theme="light"\]\{([^}]*)\}', css).group(1)
    dunkel = re.search(r':root\[data-theme="dark"\]\{([^}]*)\}', css).group(1)
    assert "--bg:#fdf5f8" in hell and "color-scheme:light" in hell
    assert "--bg:#fdf5f8" not in dunkel and "color-scheme:dark" in dunkel and "--input-bg:" in dunkel
    assert "prefers-color-scheme: dark" in css


def test_appearance_meldet_den_modus_der_vorlage(tmp_path):
    from types import SimpleNamespace

    from assistant.app.controller_oberflaeche import OberflaecheMixin

    aussehen.set_thema(tmp_path, "pastell")
    ctl = SimpleNamespace(config=SimpleNamespace(project_root=tmp_path))
    r = OberflaecheMixin.appearance(ctl)
    assert r["settings"]["thema"] == "pastell" and r["thema_modus"] == "hell"
