"""Ordner-Installation (assistant/ordnerinstallation.py): Programmversionen, Zeiger, sicheres Entpacken,
Aufraeumen, Datenordner-Regel, Signatur und die Umgebung fuer das Programm. Rein lokal, kein Netz."""
import base64
import hashlib
import io
import json
import zipfile
from pathlib import Path

import pytest

from assistant import ordnerinstallation as O
from assistant import premium
from tests.test_updater import TEST_D, TEST_N


def _zip(dateien: dict[str, bytes], oberordner: str = "") -> bytes:
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, inhalt in dateien.items():
            zf.writestr(oberordner + name, inhalt)
    return puffer.getvalue()


PROGRAMM = {"KI-App.exe": b"MZ app", "KI.exe": b"MZ term", "_internal/base_library.zip": b"x" * 100}


def _version_anlegen(wurzel: Path, version: str, fertig: bool = True) -> Path:
    ordner = wurzel / version
    ordner.mkdir(parents=True)
    (ordner / "KI-App.exe").write_bytes(b"MZ")
    (ordner / "KI.exe").write_bytes(b"MZ")
    if fertig:
        (ordner / O.MARKER).write_text("{}")
    return ordner


def test_schluessel_wie_premium():
    assert O.OEFFENTLICH_N == premium.OEFFENTLICH_N and O.OEFFENTLICH_E == premium.OEFFENTLICH_E
    assert O._SHA256_INFO == premium._SHA256_INFO


def test_installierte_und_waehlen(tmp_path):
    wurzel, daten = tmp_path / "programm", tmp_path / "daten"
    for v in ("1.170.0", "1.171.0", "1.169.0"):
        _version_anlegen(wurzel, v)
    _version_anlegen(wurzel, "1.172.0", fertig=False)          # halb entpackt: zaehlt nicht
    (wurzel / "1.173.0.neu-123").mkdir()                       # Rest einer Entpackung: zaehlt nicht
    assert O.installierte(wurzel) == ["1.171.0", "1.170.0", "1.169.0"]
    assert O.waehlen(daten, "1.170.0", wurzel) == "1.170.0"   # ohne Zeiger: die eigene Version
    assert O.waehlen(daten, "9.9.9", wurzel) == "1.171.0"     # eigene fehlt: die neueste
    O.zeiger_setzen(daten, "1.169.0")                          # /zurueck
    assert O.zeiger_lesen(daten) == "1.169.0"
    assert O.waehlen(daten, "1.171.0", wurzel) == "1.169.0"
    O.zeiger_setzen(daten, "1.172.0")                          # Zeiger auf Unfertiges -> ignoriert
    assert O.waehlen(daten, "1.171.0", wurzel) == "1.171.0"
    assert O.waehlen(daten, "1.171.0", tmp_path / "leer") is None
    with pytest.raises(ValueError):
        O.zeiger_setzen(daten, "../../b\u00f6se")


def test_entpacken_aus_bytes_und_datei(tmp_path):
    wurzel = tmp_path / "programm"
    ziel = O.entpacken(_zip(PROGRAMM), "1.171.0", wurzel)
    assert ziel == wurzel / "1.171.0" and O.ist_fertig(ziel)
    assert (ziel / "_internal" / "base_library.zip").read_bytes() == b"x" * 100
    paket = tmp_path / "paket.zip"
    paket.write_bytes(_zip(PROGRAMM, oberordner="Nova-Programm/"))  # mit oberstem Ordner
    ziel2 = O.entpacken(paket, "1.172.0", wurzel)
    assert (ziel2 / "KI-App.exe").read_bytes() == b"MZ app"
    assert O.installierte(wurzel) == ["1.172.0", "1.171.0"]
    assert not [p for p in wurzel.iterdir() if ".neu-" in p.name]


def test_entpacken_ersetzt_halbfertigen_ordner(tmp_path):
    wurzel = tmp_path / "programm"
    alt = _version_anlegen(wurzel, "1.171.0", fertig=False)
    (alt / "muell.txt").write_text("alt")
    ziel = O.entpacken(_zip(PROGRAMM), "1.171.0", wurzel)
    assert O.ist_fertig(ziel) and not (ziel / "muell.txt").exists()


@pytest.mark.parametrize("boeser_name", ["../ausbruch.exe", "/absolut.exe", "C:/windows/x.exe", "a/../../x"])
def test_entpacken_zip_slip(tmp_path, boeser_name):
    wurzel = tmp_path / "programm"
    with pytest.raises(ValueError, match="Unsicherer Pfad"):
        O.entpacken(_zip({**PROGRAMM, boeser_name: b"bad"}), "1.171.0", wurzel)
    assert O.installierte(wurzel) == []
    assert not (tmp_path / "ausbruch.exe").exists()


def test_entpacken_ohne_programm_wird_abgelehnt(tmp_path):
    with pytest.raises(ValueError, match="fehlen"):
        O.entpacken(_zip({"liesmich.txt": b"x"}), "1.171.0", tmp_path / "programm")
    with pytest.raises(ValueError, match="Versionsnummer"):
        O.entpacken(_zip(PROGRAMM), "..", tmp_path / "programm")


def test_aufraeumen(tmp_path):
    wurzel, daten = tmp_path / "programm", tmp_path / "daten"
    for v in ("1.166.0", "1.167.0", "1.168.0", "1.169.0", "1.170.0"):
        _version_anlegen(wurzel, v)
    (wurzel / "1.171.0.neu-42").mkdir()
    (wurzel / "1.171.0.download").write_bytes(b"x")
    O.zeiger_setzen(daten, "1.166.0")                       # gewaehlt per /zurueck: bleibt
    weg = O.aufraeumen(daten, behalten=1, wurzel=wurzel, laufend="1.168.0")
    assert sorted(weg) == ["1.167.0"]
    assert O.installierte(wurzel) == ["1.170.0", "1.169.0", "1.168.0", "1.166.0"]
    assert not (wurzel / "1.171.0.neu-42").exists() and not (wurzel / "1.171.0.download").exists()


def test_daten_ordner_regel(tmp_path):
    exe_dir = tmp_path / "Desktop"
    exe_dir.mkdir()
    assert O.daten_ordner_fuer(exe_dir) == exe_dir
    projekt = tmp_path / "projekt"
    dist = projekt / "dist"
    dist.mkdir(parents=True)
    (projekt / "config").mkdir()
    (projekt / ".env").write_text("")
    assert O.daten_ordner_fuer(dist) == projekt               # exe im dist-Ordner eines Projekts
    (dist / ".env").write_text("")
    assert O.daten_ordner_fuer(dist) == dist                  # eigene .env neben der exe gewinnt


def test_starter_pfad_und_programm_erkennung(tmp_path, monkeypatch):
    starter = tmp_path / "KI-App.exe"
    starter.write_bytes(b"MZ")
    monkeypatch.setenv(O.ENV_STARTER, str(starter))
    assert O.starter_exe() == starter
    monkeypatch.setenv(O.ENV_STARTER, str(tmp_path / "gibtsnicht.exe"))
    assert O.starter_exe() == Path(__import__("sys").executable)
    assert O.laeuft_als_programm() is False                    # aus dem Quellcode: nie


def test_exe_art_ueber_namen(tmp_path):
    for name, art in (("KI-App.exe", "app"), ("KI-App (1).exe", "app"), ("KI.exe", "terminal")):
        p = tmp_path / name
        p.write_bytes(b"kein PE")
        assert O.exe_art(p) == art
    assert O.exe_name("app") == "KI-App.exe" and O.exe_name("terminal") == "KI.exe"


def test_programm_umgebung():
    env = O.programm_umgebung({"PATH": "x", "_PYI_APPLICATION_HOME_DIR": "y", "_MEIPASS2": "z"},
                              Path("C:/Daten"), Path("C:/Daten/KI-App.exe"))
    assert env["PATH"] == "x" and "_PYI_APPLICATION_HOME_DIR" not in env and "_MEIPASS2" not in env
    assert env[O.ENV_DATEN].endswith("Daten") and env[O.ENV_STARTER].endswith("KI-App.exe")
    assert env["PYINSTALLER_RESET_ENVIRONMENT"] == "1"


# -- Signatur (mit Testschluessel aus tests/test_updater.py) --------------------------------------
def _sig(daten: bytes, version: str) -> bytes:
    sha = hashlib.sha256(daten).hexdigest()
    k = (TEST_N.bit_length() + 7) // 8
    t = O._SHA256_INFO + hashlib.sha256(sha.encode("ascii")).digest()
    em = b"\x00\x01" + b"\xff" * (k - len(t) - 3) + b"\x00" + t
    sig = pow(int.from_bytes(em, "big"), TEST_D, TEST_N).to_bytes(k, "big")
    return json.dumps({"format": 1, "version": version, "sha256": sha, "sig": base64.b64encode(sig).decode()}).encode()


def test_sig_pruefen(tmp_path, monkeypatch):
    monkeypatch.setattr(O, "OEFFENTLICH_N", TEST_N)
    daten = _zip(PROGRAMM)
    huelle = _sig(daten, "1.171.0")
    assert O.sig_pruefen(daten, huelle, "1.171.0") == (True, "")
    datei = tmp_path / "p.zip"
    datei.write_bytes(daten)
    assert O.sig_pruefen(datei, huelle, "1.171.0")[0]                     # auch aus der Datei
    assert "Version" in O.sig_pruefen(daten, huelle, "1.172.0")[1]
    assert "passt nicht" in O.sig_pruefen(daten + b"x", huelle, "1.171.0")[1]
    falsch = json.loads(huelle)
    falsch["sig"] = base64.b64encode(b"\x01" * len(base64.b64decode(falsch["sig"]))).decode()
    assert "nicht vom Entwickler" in O.sig_pruefen(daten, json.dumps(falsch), "1.171.0")[1]
    assert not O.sig_pruefen(daten, b"kein json", "1.171.0")[0]
    monkeypatch.setattr(O, "OEFFENTLICH_N", premium.OEFFENTLICH_N)       # echter Schluessel: Test-Sig gilt nicht
    assert not O.sig_pruefen(daten, huelle, "1.171.0")[0]
