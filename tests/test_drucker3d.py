"""3D-Druck ohne Klicken: Slicen per Befehlszeile (PrusaSlicer/SuperSlicer) und der Drucker im Heimnetz
(OctoPrint / Klipper-Moonraker). Kein echter Slicer, kein echter Drucker: der Slicer ist eingespeist, der
Drucker ein Schein-Server auf 127.0.0.1."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from assistant import drucken3d as D
from assistant import drucker3d as P
from assistant.app import controller as C
from assistant.tools.drucken3d_tool import Modell3dTool
from assistant.tools.drucker3d_tool import Drucker3dTool


# -- Slicen ------------------------------------------------------------------------------------
def test_slice_befehl_grenzen_und_stuetzen():
    a = D.slice_befehl("ps.exe", "m.stl", "m.gcode", schichthoehe="0,28", fuellung="35%", stuetzen="ja",
                       profil="mein.ini")
    assert a[:4] == ["ps.exe", "--export-gcode", "--output", "m.gcode"]
    assert a[a.index("--load") + 1] == "mein.ini"
    assert a[a.index("--layer-height") + 1] == "0.28" and a[a.index("--fill-density") + 1] == "35%"
    assert "--support-material" in a and a[-1] == "m.stl"
    b = D.slice_befehl("ps.exe", "m.stl", "m.gcode", schichthoehe=9, fuellung=-5, stuetzen="nein")
    assert b[b.index("--layer-height") + 1] == "1" and b[b.index("--fill-density") + 1] == "0%"
    assert "--support-material" not in b and "--load" not in b
    c = D.slice_befehl("ps.exe", "m.stl", "m.gcode", schichthoehe="quatsch", fuellung=None)
    assert c[c.index("--layer-height") + 1] == "0.2" and c[c.index("--fill-density") + 1] == "20%"


def test_slicer_finden_path_und_installort():
    assert D.finde_slicer_cli(sucher=lambda m: [], which=lambda b: None) is None
    name, pfad = D.finde_slicer_cli(sucher=lambda m: [], which=lambda b: "C:/x/" + b if b == "superslicer_console" else None)
    assert name == "SuperSlicer" and pfad.endswith("superslicer_console")
    name, _ = D.finde_slicer_cli(sucher=lambda m: [m] if "prusa-slicer-console" in m else [], which=lambda b: None)
    assert name == "PrusaSlicer"


def test_slicen_mit_schein_slicer_liest_druckzeit(tmp_path):
    stl = tmp_path / "halter.stl"
    stl.write_text("solid x\nendsolid x\n", encoding="ascii")
    ziel = tmp_path / "out" / "halter.gcode"
    gesehen = {}

    def lauf(args):
        gesehen["args"] = args
        ziel.write_text("G1 X0\n; filament used [g] = 12.34\n; estimated printing time (normal mode) = 1h 5m 3s\n",
                        encoding="utf-8")
        return type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()

    r = D.slicen(str(stl), str(ziel), 0.2, 15, "", slicer=("PrusaSlicer", "ps.exe"), lauf=lauf)
    assert r["ok"] and r["druckzeit"] == "1h 5m 3s" and r["filament_g"] == "12.34"
    assert "Druckzeit ca. 1h 5m 3s" in r["bericht"] and "Profil" in r["bericht"]
    assert gesehen["args"][0] == "ps.exe" and gesehen["args"][-1] == str(stl)


def test_slicen_ehrliche_fehler(tmp_path):
    assert D.slicen(str(tmp_path / "fehlt.stl"), str(tmp_path / "x.gcode"))["ok"] is False
    stl = tmp_path / "a.stl"
    stl.write_text("solid\n", encoding="ascii")
    ohne = D.slicen(str(stl), str(tmp_path / "x.gcode"), slicer=None, lauf=None) if D.finde_slicer_cli() is None else None
    if ohne is not None:
        assert ohne["ok"] is False and "PrusaSlicer" in ohne["bericht"]
    kaputt = D.slicen(str(stl), str(tmp_path / "x.gcode"), slicer=("PrusaSlicer", "ps.exe"),
                      lauf=lambda a: type("R", (), {"returncode": 1, "stdout": "", "stderr": "Objekt zu gross"})())
    assert kaputt["ok"] is False and "Objekt zu gross" in kaputt["bericht"]
    falsch = tmp_path / "a.txt"
    falsch.write_text("x", encoding="ascii")
    assert D.slicen(str(falsch), str(tmp_path / "x.gcode"))["ok"] is False


class _PM:
    def __init__(self, ws, antwort=True):
        self.workspace_root = ws
        self.fragen = []
        self.antwort = antwort

    def resolve_path(self, p, must_exist=False):
        from pathlib import Path
        q = Path(p)
        q = q if q.is_absolute() else self.workspace_root / q
        if must_exist and not q.exists():
            raise FileNotFoundError(str(q))
        return q

    def require(self, risk, text, zerstoerend=False):
        self.fragen.append((risk, text))
        if not self.antwort:
            from assistant.permissions import PermissionError_
            raise PermissionError_("abgelehnt")


def _ctx(ws, antwort=True):
    from assistant.tools import ToolContext
    return ToolContext(permissions=_PM(ws, antwort))


def test_werkzeug_slicen_fragt_und_legt_gcode_in_modelle(tmp_path, monkeypatch):
    (tmp_path / "modelle").mkdir()
    (tmp_path / "modelle" / "halter.stl").write_text("solid\n", encoding="ascii")

    def schein(stl, ziel, *a, **k):
        from pathlib import Path
        Path(ziel).write_text("; ok\n", encoding="utf-8")
        return {"ok": True, "gcode": ziel, "bericht": "G-Code fertig (PrusaSlicer): halter.gcode."}

    monkeypatch.setattr(D, "slicen", schein)
    ctx = _ctx(tmp_path)
    out = Modell3dTool().run(ctx, aktion="slicen", quelle="modelle/halter.stl")
    assert "G-Code fertig" in out and "drucker_3d" in out
    assert (tmp_path / "modelle" / "halter.gcode").exists()
    assert ctx.permissions.fragen and "slicen" in ctx.permissions.fragen[0][1]
    assert "quelle" in Modell3dTool().run(ctx, aktion="slicen")


# -- Drucker: reine Logik --------------------------------------------------------------------
def test_url_pruefen():
    assert P.url_pruefen("192.168.1.50") == "http://192.168.1.50"
    assert P.url_pruefen("http://octopi.local/") == "http://octopi.local"
    for boese in ("ftp://x", "http://nutzer:pw@x", "http://x/?a=1", "", "javascript:alert(1)"):
        with pytest.raises(P.DruckerFehler):
            P.url_pruefen(boese)


def test_status_texte():
    t = P.status_text_octoprint({"state": "Printing", "job": {"file": {"name": "a.gcode"}},
                                 "progress": {"completion": 42.4, "printTimeLeft": 3900}})
    assert "Printing" in t and "a.gcode" in t and "42 %" in t and "1 h 5 min" in t
    m = P.status_text_moonraker({"result": {"status": {"print_stats": {"state": "printing", "filename": "b.gcode"},
                                                       "display_status": {"progress": 0.5},
                                                       "extruder": {"temperature": 210.2},
                                                       "heater_bed": {"temperature": 60}}}})
    assert "printing" in m and "50 %" in m and "210" in m and "60" in m


def test_multipart_saeubert_dateinamen():
    daten, typ = P.multipart({"print": "true"}, "file", 'bo"se\r\nname.gcode', b"G1 X0")
    assert typ.startswith("multipart/form-data; boundary=")
    assert b'filename="bosename.gcode"' in daten and b"G1 X0" in daten and b'name="print"' in daten


# -- Drucker: Schein-Server auf 127.0.0.1 ----------------------------------------------------
class _ScheinDrucker:
    def __init__(self, art, key=""):
        self.art, self.key, self.anfragen = art, key, []
        aussen = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _antwort(self, code, daten):
                roh = json.dumps(daten).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(roh)))
                self.end_headers()
                self.wfile.write(roh)

            def _ok_key(self):
                return not aussen.key or self.headers.get("X-Api-Key") == aussen.key

            def do_GET(self):
                aussen.anfragen.append(("GET", self.path, b""))
                if not self._ok_key():
                    return self._antwort(403, {})
                if aussen.art == "moonraker" and self.path == "/server/info":
                    return self._antwort(200, {"result": {"klippy_state": "ready"}})
                if aussen.art == "moonraker" and self.path.startswith("/printer/objects/query"):
                    return self._antwort(200, {"result": {"status": {"print_stats": {"state": "standby"}}}})
                if aussen.art == "octoprint" and self.path == "/api/version":
                    return self._antwort(200, {"server": "1.10"})
                if aussen.art == "octoprint" and self.path == "/api/job":
                    return self._antwort(200, {"state": "Operational", "progress": {}})
                return self._antwort(404, {})

            def do_POST(self):
                laenge = int(self.headers.get("Content-Length") or 0)
                koerper = self.rfile.read(laenge)
                aussen.anfragen.append(("POST", self.path, koerper))
                if not self._ok_key():
                    return self._antwort(403, {})
                return self._antwort(201, {"done": True})

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def stop(self):
        self.srv.shutdown()
        self.srv.server_close()


@pytest.fixture
def octo():
    d = _ScheinDrucker("octoprint", key="GEHEIM")
    yield d
    d.stop()


@pytest.fixture
def moon():
    d = _ScheinDrucker("moonraker")
    yield d
    d.stop()


def test_octoprint_status_upload_und_druck(octo, tmp_path):
    assert P.art_erkennen(octo.url, "GEHEIM") == "octoprint"
    assert "Operational" in P.status(octo.url, "GEHEIM")
    with pytest.raises(P.DruckerFehler, match="Schluessel"):
        P.status(octo.url, "FALSCH", art="octoprint")
    g = tmp_path / "teil.gcode"
    g.write_bytes(b"G28\nG1 X10\n")
    txt = P.hochladen(octo.url, str(g), "GEHEIM", "octoprint", drucken=False)
    assert "noch nichts" in txt
    post = [a for a in octo.anfragen if a[0] == "POST"][-1]
    assert post[1] == "/api/files/local" and b"G28" in post[2] and b'name="print"' not in post[2]
    txt = P.hochladen(octo.url, str(g), "GEHEIM", "octoprint", drucken=True)
    assert "startet" in txt
    post = [a for a in octo.anfragen if a[0] == "POST"][-1]
    assert b'name="print"\r\n\r\ntrue' in post[2] and b'name="select"' in post[2]


def test_moonraker_ohne_schluessel(moon, tmp_path):
    assert P.art_erkennen(moon.url) == "moonraker"
    assert "standby" in P.status(moon.url)
    g = tmp_path / "teil.gcode"
    g.write_bytes(b"G28\n")
    assert "startet" in P.hochladen(moon.url, str(g), drucken=True)
    post = [a for a in moon.anfragen if a[0] == "POST"][-1]
    assert post[1] == "/server/files/upload" and b'name="root"\r\n\r\ngcodes' in post[2]
    with pytest.raises(P.DruckerFehler, match="G-Code"):
        P.hochladen(moon.url, str(tmp_path / "teil.stl"))


def test_nicht_erreichbar_ist_verstaendlich():
    with pytest.raises(P.DruckerFehler, match="erreiche"):
        P.status("http://127.0.0.1:1", art="octoprint")


def test_werkzeug_drucken_fragt_immer_gefaehrlich(octo, tmp_path, monkeypatch):
    monkeypatch.setenv("DRUCKER_URL", octo.url)
    monkeypatch.setenv("DRUCKER_API_KEY", "GEHEIM")
    monkeypatch.setenv("DRUCKER_ART", "octoprint")
    (tmp_path / "teil.gcode").write_bytes(b"G28\n")
    from assistant.permissions import Risk
    ctx = _ctx(tmp_path, antwort=False)                   # Mensch sagt Nein
    with pytest.raises(Exception):
        Drucker3dTool().run(ctx, aktion="drucken", datei="teil.gcode")
    assert ctx.permissions.fragen[-1][0] == Risk.DANGEROUS and "STARTEN" in ctx.permissions.fragen[-1][1]
    assert not [a for a in octo.anfragen if a[0] == "POST"]   # nichts hochgeladen, nichts gestartet
    ctx = _ctx(tmp_path, antwort=True)
    assert "startet" in Drucker3dTool().run(ctx, aktion="drucken", datei="teil.gcode")
    assert "Operational" in Drucker3dTool().run(ctx, aktion="status")


def test_werkzeug_ohne_einrichtung(monkeypatch, tmp_path):
    monkeypatch.delenv("DRUCKER_URL", raising=False)
    out = Drucker3dTool().run(_ctx(tmp_path), aktion="status")
    assert "=drucker" in out


def test_einrichtung_menue_und_verdeckter_schluessel():
    assert C.einrichtung_umschreiben("=drucker http://octopi.local ABC") == "/drucker http://octopi.local ABC"
    _t, anzeige = C._mask_key("/drucker http://octopi.local GEHEIMKEY123")
    assert anzeige and "GEHEIMKEY123" not in anzeige
