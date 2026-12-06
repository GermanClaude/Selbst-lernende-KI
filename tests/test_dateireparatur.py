"""Datei-Reparatur (best effort): reine Verfahren fuer Text/JSON/ZIP + die Datei-Orchestrierung.
Das Original darf NIE veraendert werden; es entsteht immer nur eine reparierte Kopie."""
from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest

from assistant import dateireparatur as R


def test_erkenne_typ():
    assert R.erkenne_typ(b"PK\x03\x04rest", ".zip") == "zip"
    assert R.erkenne_typ(b"\x89PNG\r\n\x1a\nxxxx", ".png") == "bild"
    assert R.erkenne_typ(b"\xff\xd8\xff\xe0", ".jpg") == "bild"
    assert R.erkenne_typ(b"%PDF-1.7", ".pdf") == "pdf"
    assert R.erkenne_typ(b"Hallo Welt, alles Text.\n", ".txt") == "text"
    assert R.erkenne_typ(b"\x00\x01\x02\x03\xff\xfe", ".bin") == "unbekannt"


def test_text_kodierung_und_steuerzeichen():
    roh = "Gruesse\x00 über cp1252: ß".encode("cp1252")   # enthaelt NUL + ue/ss (cp1252)
    neu, aenderungen = R._reparatur_text(roh)
    assert neu.decode("utf-8") == "Gruesse über cp1252: ß"
    assert any("cp1252" in a for a in aenderungen)
    assert any("Steuerzeichen" in a for a in aenderungen)


def test_text_schon_sauber_keine_aenderung():
    neu, aenderungen = R._reparatur_text("sauberer UTF-8 Text\n".encode("utf-8"))
    assert aenderungen == [] and neu == "sauberer UTF-8 Text\n".encode("utf-8")


def test_json_reparatur_haengende_kommas_und_muell():
    kaputt = b'{"a": 1, "b": [1, 2,], }   MUELL DAHINTER'
    neu, aenderungen = R._reparatur_json(kaputt)
    import json
    assert json.loads(neu) == {"a": 1, "b": [1, 2]}
    assert aenderungen and any("Komma" in a for a in aenderungen)


def test_json_unreparierbar_bleibt_original():
    kaputt = b'{"a": 1'          # einfach abgeschnitten, kein sinnvoller Fix
    neu, aenderungen = R._reparatur_json(kaputt)
    assert neu == kaputt and aenderungen == []


def _zip_mit_kaputtem_eintrag() -> bytes:
    """Eine ZIP mit zwei Dateien bauen und die Inhaltsbytes der ersten verfaelschen (CRC kaputt)."""
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_STORED) as z:
        z.writestr("kaputt.txt", b"X" * 64)
        z.writestr("heil.txt", b"voellig heile Datei")
    roh = bytearray(puffer.getvalue())
    stelle = roh.find(b"X" * 64)
    roh[stelle] = ord("Y")       # ein Byte kippen -> CRC der ersten Datei passt nicht mehr
    return bytes(roh)


def test_zip_rettet_heile_eintraege():
    neu, aenderungen = R._reparatur_zip(_zip_mit_kaputtem_eintrag())
    assert aenderungen and "1 heile" in aenderungen[0]
    with zipfile.ZipFile(io.BytesIO(neu)) as z:
        assert z.namelist() == ["heil.txt"]
        assert z.read("heil.txt") == b"voellig heile Datei"


def test_zip_voellig_unlesbar():
    neu, aenderungen = R._reparatur_zip(b"PK\x03\x04 total kaputt, kein echtes ZIP")
    assert neu == b"PK\x03\x04 total kaputt, kein echtes ZIP"
    assert aenderungen and "nicht automatisch reparierbar" in aenderungen[0]


def test_reparieren_schreibt_kopie_und_laesst_original(tmp_path):
    original = tmp_path / "notiz.txt"
    roh = "kaputt\x00\x07 aber lesbar".encode("utf-8")
    original.write_bytes(roh)
    r = R.reparieren(str(original))
    assert r["ok"] and r["ziel"]
    ziel = Path(r["ziel"])
    assert ziel.exists() and ziel != original
    assert original.read_bytes() == roh                       # Original unangetastet
    assert b"\x00" not in ziel.read_bytes()                   # in der Kopie bereinigt
    assert ziel.name == "notiz.repariert.txt"


def test_reparieren_nichts_zu_tun(tmp_path):
    original = tmp_path / "ok.txt"
    original.write_text("alles gut\n", encoding="utf-8")
    r = R.reparieren(str(original))
    assert r["ok"] and r["ziel"] is None and r["aenderungen"] == []


def test_reparieren_fehlende_datei(tmp_path):
    r = R.reparieren(str(tmp_path / "gibtsnicht.txt"))
    assert r["ok"] is False and "gibt es nicht" in r["bericht"]


def test_reparieren_json_kopie(tmp_path):
    import json
    original = tmp_path / "config.json"
    original.write_bytes(b'{"x": 1,}')
    r = R.reparieren(str(original))
    assert r["ok"] and r["ziel"]
    assert json.loads(Path(r["ziel"]).read_bytes()) == {"x": 1}


def test_bild_reparatur_wenn_pillow_da(tmp_path):
    Image = pytest.importorskip("PIL.Image")
    p = tmp_path / "bild.png"
    Image.new("RGB", (8, 8), (10, 20, 30)).save(p)
    roh = p.read_bytes()
    kaputt = roh[: len(roh) - 6]        # Ende abschneiden (abgeschnittenes PNG)
    neu, aenderungen = R._reparatur_bild(kaputt, ".png")
    assert aenderungen and ("neu" in aenderungen[0].lower() or "pillow" in aenderungen[0].lower())


def test_werkzeug_registriert_und_pfad_noetig(tmp_path):
    from assistant.config import load_config
    from assistant.permissions import PermissionManager
    from assistant.tools import build_registry
    from assistant.tools.base import ToolContext

    registry = build_registry(include_computer=False, include_agents=False)
    assert "datei_reparieren" in registry.names()
    pm = PermissionManager(load_config().permissions, tmp_path, confirm_fn=lambda m, r: True)
    ctx = ToolContext(permissions=pm, extra={"config": load_config(tmp_path)})
    out, err = registry.execute(ctx, "datei_reparieren", {"aktion": "reparieren", "pfad": ""})
    assert not err and "pfad" in out
