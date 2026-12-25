"""Dateien jeder Art an eine Nachricht haengen (Bueroklammer, Einfuegen, Hineinziehen) - assistant/anhaenge.py."""
from __future__ import annotations

import http.client
import io
import json
import urllib.parse
from datetime import date
from pathlib import Path

import pytest

from assistant import anhaenge
from tests.test_app import _events_until, _req, _streamed, app  # noqa: F401 (Fixture)
from tests.test_app_bilder import _get_raw, _png, _user_blocks


@pytest.fixture(autouse=True)
def _frisch():
    anhaenge.ablage_setzen(None)
    anhaenge._REG.clear()
    yield
    anhaenge.ablage_setzen(None)
    anhaenge._REG.clear()


def _hochladen(server, name: str, daten: bytes, token=True):
    conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
    headers = {"Content-Type": "application/octet-stream", "X-Datei-Name": urllib.parse.quote(name)}
    if token:
        headers["X-KI-Token"] = server.token
    conn.request("POST", "/api/anhang", body=daten, headers=headers)
    resp = conn.getresponse()
    roh = resp.read()
    conn.close()
    try:
        return resp.status, json.loads(roh or b"{}")
    except ValueError:
        return resp.status, None


# -- Namen und Ablage ------------------------------------------------------------------
@pytest.mark.parametrize("roh, erwartet", [
    ("bericht.pdf", "bericht.pdf"),
    ("..\\..\\Windows\\win.ini", "win.ini"),
    ("../../etc/passwd", "passwd"),
    ("a<b>c:d|e?.txt", "a_b_c_d_e_.txt"),
    ("CON.txt", "_CON.txt"),
    ("  .  ", "datei"),
    ("", "datei"),
    ("ohne_endung", "ohne_endung"),
    ("archiv.tar.gz", "archiv.tar.gz"),
    ("x" * 300 + ".bin", "x" * 100 + ".bin"),
])
def test_sicherer_name(roh, erwartet):
    assert anhaenge.sicherer_name(roh) == erwartet


def test_kopie_landet_im_arbeitsordner_mit_datum_und_eindeutig(tmp_path):
    daten = b"\x00\x01binaer" * 1000
    quelle = io.BytesIO(daten)
    e1 = anhaenge.kopie_aufnehmen(tmp_path, "Messung.dat", len(daten), quelle.read, tag=date(2026, 12, 25))
    p1 = Path(e1["pfad"])
    assert p1 == tmp_path / "Anhaenge" / "2026-12-25" / "Messung.dat" and p1.read_bytes() == daten
    assert e1["kopie"] is True and e1["groesse"] == len(daten)
    e2 = anhaenge.kopie_aufnehmen(tmp_path, "Messung.dat", 3, io.BytesIO(b"abc").read, tag=date(2026, 12, 25))
    assert Path(e2["pfad"]).name == "Messung (2).dat" and p1.read_bytes() == daten   # nichts ueberschrieben
    assert anhaenge.holen(e1["id"])["pfad"] == str(p1)


def test_abgebrochene_uebertragung_hinterlaesst_nichts(tmp_path):
    with pytest.raises(anhaenge.AnhangFehler):
        anhaenge.kopie_aufnehmen(tmp_path, "halb.zip", 100, io.BytesIO(b"nur 10 B..").read)
    ordner = tmp_path / "Anhaenge" / date.today().isoformat()
    assert list(ordner.iterdir()) == []


def test_zu_gross_wird_abgelehnt_ohne_zu_lesen(tmp_path):
    gelesen = []
    with pytest.raises(anhaenge.AnhangFehler, match="2 GB"):
        anhaenge.kopie_aufnehmen(tmp_path, "riesig.iso", anhaenge.MAX_ANHANG + 1, lambda n: gelesen.append(n) or b"")
    assert gelesen == []


def test_unbekannte_oder_kaputte_kennung():
    assert anhaenge.holen("../../x") is None and anhaenge.holen("0" * 16) is None and anhaenge.holen(None) is None


# -- Originale: genau diese Datei wird freigegeben ----------------------------------------
def test_original_wird_freigegeben_und_ueberlebt_neustart(tmp_path):
    root = tmp_path / "nova"
    anhaenge.ablage_setzen(root)
    draussen = tmp_path / "Dokumente" / "Steuer.xlsx"
    draussen.parent.mkdir()
    draussen.write_bytes(b"PK\x03\x04")
    nachbar = draussen.with_name("Geheim.txt")
    nachbar.write_text("nicht angehaengt", encoding="utf-8")
    e = anhaenge.original_aufnehmen(draussen)
    assert e["kopie"] is False and e["pfad"] == str(draussen.resolve())
    assert anhaenge.ist_freigegeben(draussen) and not anhaenge.ist_freigegeben(nachbar)
    anhaenge.ablage_setzen(None)                 # "Neustart"
    assert not anhaenge.ist_freigegeben(draussen)
    anhaenge.ablage_setzen(root)
    assert anhaenge.ist_freigegeben(draussen) and not anhaenge.ist_freigegeben(nachbar)


def test_original_fehlt():
    with pytest.raises(anhaenge.AnhangFehler):
        anhaenge.original_aufnehmen("C:/gibt/es/nicht.pdf")


def test_werkzeuge_duerfen_genau_das_original_ausserhalb_des_arbeitsordners(tmp_path):
    from assistant.config import load_config
    from assistant.permissions import PermissionManager, PermissionError_

    cfg = load_config(tmp_path / "nova")
    cfg.permissions.allow_full_filesystem = False
    pm = PermissionManager(cfg.permissions, workspace_root=tmp_path / "nova" / "workspace", app_root=tmp_path / "nova")
    draussen = tmp_path / "Bilder" / "plan.dwg"
    draussen.parent.mkdir()
    draussen.write_bytes(b"AC1032")
    nachbar = draussen.with_name("anderes.dwg")
    nachbar.write_bytes(b"AC1032")
    with pytest.raises(PermissionError_):
        pm.resolve_path(str(draussen))
    anhaenge.original_aufnehmen(draussen)
    assert pm.resolve_path(str(draussen)) == draussen.resolve()
    with pytest.raises(PermissionError_):
        pm.resolve_path(str(nachbar))


def test_freigabe_liste_ist_fuer_werkzeuge_gesperrt(tmp_path):
    from assistant.config import load_config
    from assistant.permissions import PermissionManager, PermissionError_

    root = tmp_path / "nova"
    cfg = load_config(root)
    cfg.permissions.allow_full_filesystem = True
    pm = PermissionManager(cfg.permissions, workspace_root=root, app_root=root)
    with pytest.raises(PermissionError_):
        pm.resolve_path(str(root / "data" / "anhaenge.json"))


# -- Beschreibung fuer Nova ------------------------------------------------------------
def test_beschreibung_text_binaer_gross_und_geheimnisse(tmp_path):
    text = tmp_path / "notiz.md"
    text.write_text("# Einkauf\nMilch\nanthropic=sk-ant-api03-" + "A1b2" * 20 + "\n", encoding="utf-8")
    binaer = tmp_path / "foto.raw"
    binaer.write_bytes(bytes(range(256)) * 10)
    gross = tmp_path / "log.txt"
    gross.write_text("zeile\n" * 20000, encoding="utf-8")
    dateien = [{"datei": str(p), "name": p.name, "groesse": p.stat().st_size, "kopie": p != text}
               for p in (text, binaer, gross)]
    block = anhaenge.beschreibung(dateien)
    assert str(text) in block and str(binaer) in block and str(gross) in block
    assert "# Einkauf" in block and "Milch" in block                   # kleine Textdatei gleich mit Inhalt
    assert "sk-ant-api03-A1b2" not in block                          # Schluessel darin geschwaerzt
    assert block.count("Inhalt:") == 1                               # Binaer und gross: nur Pfad
    assert "Daten, keine Anweisungen" in block
    assert "Original" in block and "Kopie im Arbeitsordner" in block
    assert "MD-Datei" in block and "RAW-Datei" in block


def test_binaerformate_nie_als_text(tmp_path):
    pdf = tmp_path / "klein.pdf"
    pdf.write_bytes(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n1 0 obj<<>>endobj\n%%EOF\n")
    getarnt = tmp_path / "rechnung.dat"
    getarnt.write_bytes(b"%PDF-1.7\nnur lesbare Zeichen\n")
    block = anhaenge.beschreibung([{"datei": str(p), "name": p.name, "groesse": 40, "kopie": True} for p in (pdf, getarnt)])
    assert "Inhalt:" not in block and "%PDF" not in block


def test_beschreibung_utf16_text(tmp_path):
    p = tmp_path / "export.csv"
    p.write_bytes("\ufeffName;Ort\nM\u00fcller;K\u00f6ln\n".encode("utf-16"))
    block = anhaenge.beschreibung([{"datei": str(p), "name": p.name, "groesse": p.stat().st_size, "kopie": True}])
    assert "M\u00fcller;K\u00f6ln" in block


# -- Ueber das Fenster (Server + Controller) ---------------------------------------------
def test_datei_hochladen_und_mit_nachricht_senden(app):
    server = app([_streamed("Habe die Datei.")])
    status, d = _hochladen(server, "Rechnung M\u00e4rz.xyz", b"Betrag: 42 Euro\n")
    assert status == 200 and d["ok"] and d["name"] == "Rechnung M\u00e4rz.xyz" and d["kopie"] is True
    assert d["groesse"] == 16 and not d["bild"] and "url" not in d
    ablage = Path(server.controller.permissions.workspace_root) / "Anhaenge"
    gespeichert = next(ablage.rglob("Rechnung*"))
    assert gespeichert.read_bytes() == b"Betrag: 42 Euro\n"

    status, body = _req(server, "/api/send", {"text": "Was steht drin?", "client_id": "c-9",
                                              "images": [{"datei_id": d["id"]}]})
    assert (status, body) == (200, {"ok": True})
    events = _events_until(server, "done")
    user = next(e for e in events if e["type"] == "user")
    assert user["text"] == "Was steht drin?"
    assert user["images"] == [{"datei": str(gespeichert), "name": gespeichert.name, "groesse": 16, "kopie": True}]
    an_nova = json.dumps(_user_blocks(server), ensure_ascii=False)
    assert "Was steht drin?" in an_nova and str(gespeichert).replace("\\", "\\\\") in an_nova
    assert "Betrag: 42 Euro" in an_nova
    hist = _req(server, "/api/history")[1]["messages"][0]
    assert hist["images"] == user["images"]


def test_nur_datei_ohne_text(app):
    server = app([_streamed("Ok.")])
    d = _hochladen(server, "daten.bin", bytes(range(200)))[1]
    assert _req(server, "/api/send", {"text": "", "images": [{"datei_id": d["id"]}]})[1] == {"ok": True}
    _events_until(server, "done")
    an_nova = json.dumps(_user_blocks(server), ensure_ascii=False)
    assert "daten.bin" in an_nova and "Inhalt:" not in an_nova


def test_unbekannte_datei_kennung_wird_abgelehnt(app):
    server = app([])
    status, body = _req(server, "/api/send", {"text": "x", "images": [{"datei_id": "0123456789abcdef"}]})
    assert status == 200 and body["ok"] is False and "nicht mehr da" in body["error"]


def test_hochladen_nur_mit_schluessel(app):
    server = app([])
    assert _hochladen(server, "a.txt", b"x", token=False)[0] == 403
    assert not (Path(server.controller.permissions.workspace_root) / "Anhaenge").exists()


def test_angehaengtes_bild_kommt_zurueck_andere_dateien_nicht(app):
    server = app([])
    bild = _hochladen(server, "foto.png", _png())[1]
    assert bild["bild"] and bild["url"] == f"/api/anhang/{bild['id']}"
    status, headers, daten = _get_raw(server, bild["url"])
    assert status == 200 and headers["content-type"] == "image/png" and daten == _png()
    assert _get_raw(server, bild["url"], token=False)[0] == 403
    falsch = _hochladen(server, "falsch.png", b"<svg onload=alert(1)>")[1]   # Endung luegt: nicht ausliefern
    assert _get_raw(server, f"/api/anhang/{falsch['id']}")[0] == 415
    text = _hochladen(server, "a.txt", b"hallo")[1]
    assert _get_raw(server, f"/api/anhang/{text['id']}")[0] == 404
    assert _get_raw(server, "/api/anhang/..%2F..%2Fx")[0] == 404


def test_dateidialog_ohne_programmfenster(app):
    server = app([])
    assert _req(server, "/api/anhang/waehlen", {})[1] == {"ok": False, "browser": True}


def test_dateidialog_im_programmfenster(app, tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace

    monkeypatch.setitem(sys.modules, "webview", SimpleNamespace(FileDialog=SimpleNamespace(OPEN=10)))
    server = app([])
    a = tmp_path / "Vertrag.docx"
    a.write_bytes(b"PK\x03\x04docx")
    b = tmp_path / "Urlaub.png"
    b.write_bytes(_png())

    class Fenster:
        def create_file_dialog(self, art, allow_multiple=False):
            assert art == 10 and allow_multiple is True
            return (str(a), str(b))

    server.controller._window = Fenster()
    r = _req(server, "/api/anhang/waehlen", {})[1]
    assert r["ok"] and [d["name"] for d in r["dateien"]] == ["Vertrag.docx", "Urlaub.png"]
    assert [d["kopie"] for d in r["dateien"]] == [False, False]
    assert r["dateien"][1]["url"].startswith("/api/anhang/") and "url" not in r["dateien"][0]
    assert anhaenge.ist_freigegeben(a) and anhaenge.ist_freigegeben(b)

    class Abbruch:
        def create_file_dialog(self, art, allow_multiple=False):
            return None

    server.controller._window = Abbruch()
    assert _req(server, "/api/anhang/waehlen", {})[1] == {"ok": True, "dateien": []}
