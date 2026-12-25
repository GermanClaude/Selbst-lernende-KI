"""Teil-Update der Ordner-Installation (ab 3.1, Owner-Wunsch 25.12.2026: "nur das Update und nicht die gesamte App"):
signiertes Verzeichnis, gleiche Dateien lokal, geaenderte per HTTP-Range, grosse exe blockweise (auch verschoben).
Jede Datei wird gegen das signierte Verzeichnis geprueft; geht etwas schief, nimmt der Updater das ganze Zip."""
import hashlib
import importlib.util
import json
import random
import sys
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from assistant import ordnerinstallation as O
from assistant import premium as _premium
from assistant import programm_delta as D
from assistant.config import UpdateSettings
from assistant.updater import Updater
from tests.test_updater import REPO, TEST_E, TEST_N, FakeFetch, _sig_datei

WURZEL = Path(__file__).resolve().parent.parent
STARTER = b"MZ-starter" + b"\0" * 1_100_000


def _packer():
    spec = importlib.util.spec_from_file_location("programm_packen", WURZEL / "packaging" / "programm_packen.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


@pytest.fixture(autouse=True)
def _testschluessel(monkeypatch):
    echt = _premium.signatur_ok

    def test_ok(daten, sig, n=None, e=TEST_E):
        return echt(daten, sig, TEST_N, e)

    monkeypatch.setattr(_premium, "signatur_ok", test_ok)
    import assistant.updater as _upd

    monkeypatch.setattr(_upd, "signatur_ok", test_ok, raising=False)
    monkeypatch.setattr(O, "OEFFENTLICH_N", TEST_N)


def _zufall(n: int, saat: int) -> bytes:
    return random.Random(saat).randbytes(n)


def _alt_inhalt() -> dict[str, bytes]:
    code = _zufall(1_300_000, 1)                     # "Python-Code" in beiden exe
    return {"KI-App.exe": b"MZ-app" + _zufall(40_000, 2) + code + b"TOC-alt" * 300,
            "KI.exe": b"MZ-term" + _zufall(37_000, 3) + code + b"TOC-alt" * 300,
            "_internal/python.dll": _zufall(300_000, 4),
            "_internal/assistant/app/static/app.js": b"console.log('alt');\n" * 2000,
            "_internal/weg.txt": b"faellt weg",
            "_internal/leer.txt": b""}


def _neu_inhalt() -> dict[str, bytes]:
    alt = _zufall(1_300_000, 1)
    code = alt[:700_000] + b"NEUES MODUL " * 40 + alt[700_000:]       # mitten drin eingefuegt -> alles verschoben
    inhalt = _alt_inhalt()
    inhalt.update({"KI-App.exe": b"MZ-app" + _zufall(40_000, 2) + code + b"TOC-neu" * 300,
                   "KI.exe": b"MZ-term" + _zufall(37_000, 3) + code + b"TOC-neu" * 300,
                   "_internal/assistant/app/static/app.js": b"console.log('neu');\n" * 2000,
                   "_internal/neu.txt": b"ganz neu"})
    del inhalt["_internal/weg.txt"]
    return inhalt


def _zip_bauen(tmp_path: Path, inhalt: dict[str, bytes], name: str) -> Path:
    dist = tmp_path / name
    ordner = dist / "Nova-Programm"
    for rel, daten in inhalt.items():
        (ordner / rel).parent.mkdir(parents=True, exist_ok=True)
        (ordner / rel).write_bytes(daten)
    return _packer().packen(dist)


@pytest.fixture
def lage(tmp_path):
    """Installiert: 1.200.0 im Programmordner. Neu: 1.201.0 als Zip + signiertes Verzeichnis."""
    wurzel = tmp_path / "programm"
    O.entpacken(_zip_bauen(tmp_path, _alt_inhalt(), "alt"), "1.200.0", wurzel)
    neu_zip = _zip_bauen(tmp_path, _neu_inhalt(), "neu")
    verzeichnis = D.verzeichnis_erstellen(neu_zip, "1.201.0", starter={"KI-App.exe": hashlib.sha256(STARTER).hexdigest()})
    roh = D.verzeichnis_bytes(verzeichnis)
    return {"wurzel": wurzel, "zip": neu_zip, "zipdaten": neu_zip.read_bytes(), "roh": roh,
            "sig": _sig_datei(roh, "1.201.0"), "verzeichnis": verzeichnis}


def _ordner_inhalt(ordner: Path) -> dict[str, bytes]:
    return {p.relative_to(ordner).as_posix(): p.read_bytes() for p in ordner.rglob("*")
            if p.is_file() and p.name != O.MARKER}


# -- Bausteine ----------------------------------------------------------------------------------------------------
def test_fenster_schluessel_passt_zu_block_schluessel():
    np = pytest.importorskip("numpy")
    daten = _zufall(5000, 7) + b"\0" * 3000 + b"\xff" * 3000
    w = 1024
    alle = D._fenster_schluessel(np.frombuffer(daten, dtype=np.uint8), w)
    assert len(alle) == len(daten) - w + 1
    for k in (0, 1, 999, 4999, 5000, 7000, len(daten) - w):
        assert int(alle[k]) == D.block_schluessel(daten[k:k + w])


def test_bloecke_werden_auch_verschoben_gefunden():
    pytest.importorskip("numpy")
    w = 4096
    alt = _zufall(200_000, 8)
    neu = alt[:50_000] + b"eingefuegt" + alt[50_000:]
    bloecke = D.bloecke_berechnen(neu, w)
    offen: dict = {}
    for j, (schwach, stark) in enumerate(bloecke):
        offen.setdefault(schwach, []).append((j, stark))
    gefunden: dict = {}
    D.bloecke_suchen(alt, offen, w, gefunden, "alt")
    assert len(bloecke) - len(gefunden) <= 2                  # nur der Block mit der Einfuegung fehlt
    for j, (quelle, stelle) in gefunden.items():
        assert alt[stelle:stelle + w] == neu[j * w:(j + 1) * w]


def test_bereiche_zusammenfassen_und_teilen():
    assert D.bereiche_bilden([(100, 200), (0, 50), (210, 300)], luecke=20) == [(0, 50), (100, 300)]
    assert D.bereiche_bilden([(0, 25)], luecke=0, stueck_max=10) == [(0, 10), (10, 20), (20, 25)]
    assert D.bereiche_bilden([(5, 5)]) == []


def test_packen_legt_exe_unkomprimiert_ab(lage):
    with zipfile.ZipFile(lage["zip"]) as zf:
        arten = {i.filename: i.compress_type for i in zf.infolist()}
    assert arten["KI-App.exe"] == arten["KI.exe"] == zipfile.ZIP_STORED
    assert arten["_internal/python.dll"] == zipfile.ZIP_DEFLATED
    mit_bloecken = [e["pfad"] for e in lage["verzeichnis"]["dateien"] if e.get("bloecke")]
    assert sorted(mit_bloecken) == ["KI-App.exe", "KI.exe"]


# -- Teil-Update --------------------------------------------------------------------------------------------------
def _teilupdate(lage, holen=None, bloecke=None):
    zipdaten = lage["zipdaten"]
    abrufe = []

    def standard(s, e):
        abrufe.append((s, e))
        return zipdaten[s:e]

    ziel = lage["wurzel"] / "1.201.0.neu-test"
    ziel.mkdir()
    t = D.Teilupdate(lage["verzeichnis"], lage["wurzel"] / "1.200.0", ziel, holen or standard, bloecke=bloecke)
    return t, ziel, abrufe


def test_teilupdate_baut_genau_die_neue_version(lage):
    pytest.importorskip("numpy")
    t, ziel, abrufe = _teilupdate(lage)
    t.vergleichen()
    assert len(t.gleich) == 2 and len(t.block) == 2           # python.dll + leer.txt gleich, die exe blockweise
    t.planen()
    t.bauen()
    t.kopieren()
    fertig = O.fertig_machen(ziel, "1.201.0", lage["wurzel"])
    assert _ordner_inhalt(fertig) == _neu_inhalt()            # bitgenau, weg.txt ist weg, neu.txt da
    assert O.ist_fertig(fertig)
    groesse = len(lage["zipdaten"])
    assert t.geladen < groesse * 0.1, (t.geladen, groesse)    # statt des ganzen Zips nur ein kleiner Teil
    assert sum(e - s for s, e in abrufe) == t.geladen


def test_ohne_numpy_kommen_die_exe_ganz(lage, monkeypatch):
    monkeypatch.setattr(D, "MAX_ANTEIL", 1.0)                # im Testzip sind die exe fast alles
    t, ziel, _ = _teilupdate(lage, bloecke=False)
    t.vergleichen()
    assert not t.block
    t.planen()
    t.bauen()
    t.kopieren()
    assert _ordner_inhalt(O.fertig_machen(ziel, "1.201.0", lage["wurzel"])) == _neu_inhalt()


def test_falsche_daten_aus_dem_netz_fallen_auf(lage, monkeypatch):
    monkeypatch.setattr(D, "MAX_ANTEIL", 1.0)
    zipdaten = bytearray(lage["zipdaten"])
    for e in lage["verzeichnis"]["dateien"]:
        if e["pfad"] == "_internal/assistant/app/static/app.js":
            zipdaten[e["start"] + 5] ^= 0xFF                  # ein Byte im Netz veraendert
    t, ziel, _ = _teilupdate(lage, holen=lambda s, e: bytes(zipdaten[s:e]), bloecke=False)
    t.vergleichen()
    t.planen()
    with pytest.raises(D.TeilFehler):
        t.bauen()
    t.schliessen()


def test_zu_viel_geaendert_lohnt_nicht(lage):
    t, ziel, _ = _teilupdate(lage, bloecke=False)
    t.vergleichen()
    t.gleich, t.ganz = [], list(range(len(t.dateien)))        # als waere lokal nichts brauchbar
    with pytest.raises(D.TeilFehler, match="zu viel"):
        t.planen()


# -- Verzeichnis ----------------------------------------------------------------------------------------------------
def test_verzeichnis_nur_mit_gueltiger_signatur(lage):
    assert D.verzeichnis_lesen(lage["roh"], lage["sig"], "1.201.0")["version"] == "1.201.0"
    with pytest.raises(D.TeilFehler, match="nicht vertrauenswuerdig"):
        D.verzeichnis_lesen(lage["roh"] + b" ", lage["sig"], "1.201.0")
    with pytest.raises(D.TeilFehler, match="nicht vertrauenswuerdig"):
        D.verzeichnis_lesen(lage["roh"], lage["sig"], "1.202.0")


@pytest.mark.parametrize("boese", ["../ausbruch.exe", "C:/Windows/x.dll", "/etc/x"])
def test_verzeichnis_mit_boesem_pfad_wird_abgelehnt(lage, boese):
    v = json.loads(lage["roh"])
    v["dateien"][-1]["pfad"] = boese
    roh = D.verzeichnis_bytes(v)
    with pytest.raises(D.TeilFehler, match="ungueltig"):
        D.verzeichnis_lesen(roh, _sig_datei(roh, "1.201.0"), "1.201.0")


# -- HTTP-Range ---------------------------------------------------------------------------------------------------
class _Server:
    """Kleiner Server auf 127.0.0.1 (nur Loopback): liefert eine Datei mit oder ohne Range-Unterstuetzung."""

    def __init__(self, daten: bytes, range_ok: bool = True):
        daten_ = daten

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                bereich = self.headers.get("Range", "")
                if range_ok and bereich.startswith("bytes="):
                    s, e = (int(x) for x in bereich[6:].split("-"))
                    teil = daten_[s:e + 1]
                    self.send_response(206)
                    self.send_header("Content-Range", f"bytes {s}-{e}/{len(daten_)}")
                    self.send_header("Content-Length", str(len(teil)))
                    self.end_headers()
                    self.wfile.write(teil)
                    return
                self.send_response(200)
                self.send_header("Content-Length", str(len(daten_)))
                self.end_headers()
                try:
                    self.wfile.write(daten_)
                except OSError:
                    pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}/Nova-Programm.zip"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def test_http_range_holt_genau_den_abschnitt():
    pytest.importorskip("requests")
    daten = _zufall(300_000, 9)
    server = _Server(daten)
    try:
        lader = D.BereichLader(server.url)
        assert lader(1000, 1500) == daten[1000:1500]
        assert lader(299_990, 300_000) == daten[299_990:]
    finally:
        server.stop()


def test_server_ohne_range_bricht_sofort_ab():
    pytest.importorskip("requests")
    server = _Server(_zufall(300_000, 10), range_ok=False)
    try:
        with pytest.raises(D.TeilFehler, match="keine Teilstuecke"):
            D.BereichLader(server.url)(0, 100)
    finally:
        server.stop()


# -- im Updater ---------------------------------------------------------------------------------------------------
def _updater(tmp_path, lage, *, bereich=None, starter_neu=STARTER, mit_verzeichnis=True):
    if starter_neu != STARTER:          # das Verzeichnis nennt den Starter, der wirklich im Release liegt
        v = dict(lage["verzeichnis"], starter={"KI-App.exe": hashlib.sha256(starter_neu).hexdigest()})
        lage = dict(lage, roh=D.verzeichnis_bytes(v))
        lage["sig"] = _sig_datei(lage["roh"], "1.201.0")
    root = tmp_path / "Desktop"
    root.mkdir()
    starter = root / "KI-App.exe"
    starter.write_bytes(STARTER)
    assets = [{"name": "KI-App.exe", "browser_download_url": "https://x/v1.201.0/KI-App.exe"},
              {"name": "update.sig", "browser_download_url": "starter.sig"},
              {"name": O.ZIP_NAME, "browser_download_url": "zip"},
              {"name": O.SIG_NAME, "browser_download_url": "zip.sig"}]
    if mit_verzeichnis:
        assets += [{"name": D.DATEIEN_NAME, "browser_download_url": "dateien"},
                   {"name": D.DATEIEN_SIG, "browser_download_url": "dateien.sig"}]
    routes = {f"https://api.github.com/repos/{REPO}/releases/latest": json.dumps({"tag_name": "v1.201.0",
                                                                                   "assets": assets}),
              "https://x/v1.201.0/KI-App.exe": starter_neu, "starter.sig": _sig_datei(starter_neu, "1.201.0"),
              "zip": lage["zipdaten"], "zip.sig": _sig_datei(lage["zipdaten"], "1.201.0"),
              "dateien": lage["roh"], "dateien.sig": lage["sig"]}
    geladen = []

    def standard(url, s, e, timeout):
        assert url == "zip"
        geladen.append(e - s)
        return lage["zipdaten"][s:e], url

    up = Updater(UpdateSettings(), root, fetch=FakeFetch(routes), current_version="1.200.0", frozen=True,
                 exe_path=starter, inplace=False, ordner=True, programm_wurzel=lage["wurzel"],
                 bereich_holen=bereich or standard)
    return up, root, starter, geladen


def test_updater_laedt_nur_die_aenderungen(tmp_path, lage):
    pytest.importorskip("numpy")
    up, root, starter, geladen = _updater(tmp_path, lage)
    info = up.check()
    assert info.dateien_url == "dateien" and info.dateien_sig_url == "dateien.sig"
    meldungen = []
    up.install(info, say=meldungen.append)
    assert O.zeiger_lesen(root) == "1.201.0"
    assert _ordner_inhalt(lage["wurzel"] / "1.201.0") == _neu_inhalt()
    assert "zip" not in up.fetch.calls                         # das ganze Zip wurde NICHT geladen
    assert "https://x/v1.201.0/KI-App.exe" not in up.fetch.calls   # Starter laut Verzeichnis gleich: nicht geladen
    assert 0 < sum(geladen) < len(lage["zipdaten"]) * 0.1 and up.zuletzt_geladen == sum(geladen)
    assert any("nur die \u00c4nderungen" in m for m in meldungen)
    assert starter.read_bytes() == STARTER


def test_updater_faellt_aufs_ganze_zip_zurueck(tmp_path, lage):
    def kaputt(url, s, e, timeout):
        raise D.TeilFehler("Der Server liefert keine Teilstuecke")

    up, root, starter, _ = _updater(tmp_path, lage, bereich=kaputt)
    meldungen = []
    up.install(up.check(), say=meldungen.append)
    assert "zip" in up.fetch.calls
    assert _ordner_inhalt(lage["wurzel"] / "1.201.0") == _neu_inhalt()
    assert O.zeiger_lesen(root) == "1.201.0"
    assert any("ganze Programm" in m for m in meldungen)
    assert not [p for p in lage["wurzel"].iterdir() if ".neu-" in p.name]     # kein Rest liegen geblieben


def test_updater_ohne_verzeichnis_wie_bisher(tmp_path, lage):
    up, root, starter, geladen = _updater(tmp_path, lage, mit_verzeichnis=False)
    up.install(up.check(), say=lambda m: None)
    assert "zip" in up.fetch.calls and not geladen
    assert _ordner_inhalt(lage["wurzel"] / "1.201.0") == _neu_inhalt()


def test_geaenderter_starter_kommt_trotzdem(tmp_path, lage):
    neu = b"MZ-starter-2" + b"\0" * 1_100_000
    up, root, starter, _ = _updater(tmp_path, lage, starter_neu=neu)
    up.install(up.check(), say=lambda m: None)
    assert starter.read_bytes() == neu and "zip" not in up.fetch.calls


def test_falsche_starter_signatur_bricht_ab_ohne_ganzes_zip(tmp_path, lage):
    from assistant.updater import UpdateError

    neu = b"MZ-starter-2" + b"\0" * 1_100_000
    up, root, starter, _ = _updater(tmp_path, lage, starter_neu=neu)
    up.fetch.routes["starter.sig"] = _sig_datei(b"anderes", "1.201.0")
    with pytest.raises(UpdateError):
        up.install(up.check(), say=lambda m: None)
    assert "zip" not in up.fetch.calls                         # Sicherheitsfehler: kein zweiter Weg
    assert O.zeiger_lesen(root) is None and O.installierte(lage["wurzel"]) == ["1.200.0"]
    assert starter.read_bytes() == STARTER


# -- Signieren ----------------------------------------------------------------------------------------------------
def test_signieren_schreibt_das_verzeichnis(tmp_path, lage):
    import subprocess

    from tests.test_update_signieren import _pem_schreiben
    from tests.test_updater import TEST_D

    pem = tmp_path / "test.pem"
    _pem_schreiben(pem, TEST_N, TEST_E, TEST_D)
    dist = lage["zip"].parent
    (dist / "KI-App.exe").write_bytes(STARTER)
    ergebnis = subprocess.run([sys.executable, str(WURZEL / "packaging/update_signieren.py"), "--release", str(dist),
                               "--schluessel", str(pem), "--version", "1.201.0"], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    assert ergebnis.returncode == 0, ergebnis.stderr
    assert "PRIVATE" not in ergebnis.stdout
    roh = (dist / D.DATEIEN_NAME).read_bytes()
    v = D.verzeichnis_lesen(roh, (dist / D.DATEIEN_SIG).read_bytes(), "1.201.0")
    assert v["starter"]["KI-App.exe"] == hashlib.sha256(STARTER).hexdigest()
    assert v["zip"]["sha256"] == hashlib.sha256(lage["zipdaten"]).hexdigest()
    assert D.DATEIEN_NAME in ergebnis.stdout and D.DATEIEN_SIG in ergebnis.stdout
