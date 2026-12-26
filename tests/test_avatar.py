"""Novas Avatar / Begleiter: Avatar-Arten (Gesicht, Figur, eigenes Bild), das update-feste
Avatar-Bild und die Design-Anbindung. Kein Test geht ins Netz."""
from __future__ import annotations

import pytest

from assistant import aussehen, updater

# Ein winziges, gueltiges PNG (1x1), damit erkenne_typ/PIL es als Bild nimmt.
PNG_1x1 = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4"
    "890000000d49444154789c636060606000000005000157a5d5c20000000049454e44ae426082"
)


def _cfg(tmp_path):
    (tmp_path / "config").mkdir()
    return tmp_path


# -- Avatar-Arten in den Einstellungen ------------------------------------------------
def test_neue_avatar_arten_sind_erlaubt():
    for art in ("sphaere", "gesicht", "figur", "bild", "buchstabe"):
        assert aussehen.validate({"avatar": art}) == {"avatar": art}


def test_unbekannte_avatar_art_abgelehnt():
    with pytest.raises(ValueError):
        aussehen.validate({"avatar": "anime"})


def test_gefuehle_schalter():
    assert aussehen.validate({"gefuehle": "an"}) == {"gefuehle": "an"}
    assert aussehen.validate({"gefuehle": "aus"}) == {"gefuehle": "aus"}
    assert aussehen.validate({"gefuehle": ""}) == {"gefuehle": None}
    with pytest.raises(ValueError):
        aussehen.validate({"gefuehle": "vielleicht"})


# -- Avatar-Bild setzen / lesen / entfernen -------------------------------------------
def test_avatar_bild_setzen_speichert_und_waehlt_bild(tmp_path):
    root = _cfg(tmp_path)
    cur = aussehen.set_avatar_bild(root, PNG_1x1, "png")
    assert cur["avatar_bild"]["datei"] == "app-avatar.png"
    assert cur["avatar"] == "bild"                 # Bild setzen stellt die Art automatisch auf "bild"
    assert (root / "config" / "app-avatar.png").read_bytes() == PNG_1x1
    assert aussehen.avatar_bild_pfad(root).name == "app-avatar.png"


def test_avatar_bild_entfernen_faellt_auf_gesicht_zurueck(tmp_path):
    root = _cfg(tmp_path)
    aussehen.set_avatar_bild(root, PNG_1x1, "png")
    cur = aussehen.clear_avatar_bild(root)
    assert "avatar_bild" not in cur
    assert cur["avatar"] == "gesicht"              # war "bild" -> zurueck auf Sphaere mit Gesicht
    assert aussehen.avatar_bild_pfad(root) is None
    assert not (root / "config" / "app-avatar.png").exists()


def test_avatar_bild_entfernen_laesst_andere_art_in_ruhe(tmp_path):
    root = _cfg(tmp_path)
    aussehen.set_avatar_bild(root, PNG_1x1, "png")
    aussehen.save(root, {"avatar": "figur"})       # Mensch waehlt danach bewusst die Figur
    cur = aussehen.clear_avatar_bild(root)
    assert cur["avatar"] == "figur"


def test_avatar_bild_nur_bildformate(tmp_path):
    root = _cfg(tmp_path)
    with pytest.raises(ValueError):
        aussehen.set_avatar_bild(root, PNG_1x1, "txt")
    with pytest.raises(ValueError):
        aussehen.set_avatar_bild(root, b"x" * (5 * 1024 * 1024), "png")   # zu gross


def test_altes_avatar_bild_wird_ersetzt(tmp_path):
    root = _cfg(tmp_path)
    aussehen.set_avatar_bild(root, PNG_1x1, "png")
    aussehen.set_avatar_bild(root, PNG_1x1, "jpg")
    dateien = sorted(p.name for p in (root / "config").glob("app-avatar.*"))
    assert dateien == ["app-avatar.jpg"]           # kein Rest vom alten PNG


def test_zuruecksetzen_loescht_auch_das_avatar_bild(tmp_path):
    root = _cfg(tmp_path)
    aussehen.set_avatar_bild(root, PNG_1x1, "png")
    aussehen.reset(root)
    assert not any((root / "config").glob("app-avatar.*"))


def test_avatar_bild_pfad_ohne_bild(tmp_path):
    root = _cfg(tmp_path)
    assert aussehen.avatar_bild_pfad(root) is None


# -- Updates fassen das Avatar-Bild nie an --------------------------------------------
def test_updates_fassen_das_avatar_bild_nie_an():
    for rel in ("config/app-avatar.png", "config/app-avatar.jpg", "config/app-avatar.webp"):
        assert updater._is_protected(rel) is True


# -- Vorschau (nur mit PIL) ----------------------------------------------------------
def test_avatar_vorschau_data_url(tmp_path):
    pytest.importorskip("PIL")
    root = _cfg(tmp_path)
    aussehen.set_avatar_bild(root, PNG_1x1, "png")
    vor = aussehen.avatar_bild_vorschau(root)
    assert vor.startswith("data:image/")
