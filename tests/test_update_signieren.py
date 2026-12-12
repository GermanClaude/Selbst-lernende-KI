"""Selbsttest fuer packaging/update_signieren.py - ohne den echten privaten Schluessel.

Prueft: PEM-Leser (PKCS#1 und PKCS#8), Signieren, Gegenprobe, und dass premium.signatur_ok
die erzeugte Signatur akzeptiert. Dazu: eine manipulierte Datei faellt durch.
"""
import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))

from assistant import premium  # noqa: E402


def _modul_laden():
    """packaging/ ist kein Paket (und 'packaging' gibt es schon als Fremdpaket) - direkt laden."""
    import importlib.util

    pfad = WURZEL / "packaging" / "update_signieren.py"
    spec = importlib.util.spec_from_file_location("update_signieren", pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


us = _modul_laden()


@pytest.fixture(autouse=True)
def _testschluessel(monkeypatch):
    """Der Updater prueft gegen den ECHTEN Schluessel (RSA-3072). Hier laeuft alles gegen den
    Testschluessel - dasselbe Verfahren, nur kleiner."""
    from tests.test_updater import TEST_E, TEST_N

    echt = premium.signatur_ok

    def test_ok(daten, sig, n=None, e=TEST_E):
        return echt(daten, sig, TEST_N, e)

    monkeypatch.setattr(premium, "signatur_ok", test_ok)
    import assistant.updater as _upd
    monkeypatch.setattr(_upd, "signatur_ok", test_ok, raising=False)
    # sig_pruefen holt die Funktion aus dem Modul-Namensraum von updater - der ist jetzt umgelenkt.


def _der(tag, inhalt):
    if len(inhalt) < 0x80:
        return bytes([tag, len(inhalt)]) + inhalt
    laenge = len(inhalt).to_bytes((len(inhalt).bit_length() + 7) // 8, "big")
    return bytes([tag, 0x80 | len(laenge)]) + laenge + inhalt


def _der_int(wert):
    roh = wert.to_bytes((wert.bit_length() + 7) // 8 or 1, "big")
    if roh[0] & 0x80:
        roh = b"\x00" + roh
    return _der(0x02, roh)


def _pem_schreiben(pfad, n, e, d, pkcs8=False):
    pkcs1 = _der(0x30, _der_int(0) + _der_int(n) + _der_int(e) + _der_int(d)
                 + _der_int(0) + _der_int(0) + _der_int(0) + _der_int(0) + _der_int(0))
    if pkcs8:
        kopf = _der(0x30, _der_int(0) + _der(0x30, bytes.fromhex("06092a864886f70d0101010500"))
                    + _der(0x04, pkcs1))
        titel = "PRIVATE KEY"
    else:
        kopf, titel = pkcs1, "RSA PRIVATE KEY"
    b64 = base64.encodebytes(kopf).decode().replace("\n", "")
    zeilen = [b64[i:i + 64] for i in range(0, len(b64), 64)]
    pfad.write_text(f"-----BEGIN {titel}-----\n" + "\n".join(zeilen) + f"\n-----END {titel}-----\n",
                    encoding="utf-8")


@pytest.fixture(scope="module")
def schluessel(tmp_path_factory):
    """Kleiner Testschluessel (1024 Bit) - reicht fuer PKCS#1 v1.5 mit SHA-256."""
    tmp = tmp_path_factory.mktemp("sig")
    from tests.test_updater import TEST_N, TEST_E, TEST_D
    pfad = tmp / "test.pem"
    _pem_schreiben(pfad, TEST_N, TEST_E, TEST_D)
    return pfad, TEST_N, TEST_E, TEST_D


def test_pem_pkcs1_wird_gelesen(schluessel):
    pfad, n, e, d = schluessel
    assert us._pem_lesen(pfad) == (n, e, d)


def test_pem_pkcs8_wird_gelesen(schluessel, tmp_path):
    _, n, e, d = schluessel
    pfad = tmp_path / "pkcs8.pem"
    _pem_schreiben(pfad, n, e, d, pkcs8=True)
    assert us._pem_lesen(pfad) == (n, e, d)


def test_verschluesselter_schluessel_wird_abgelehnt(tmp_path):
    pfad = tmp_path / "enc.pem"
    pfad.write_text("-----BEGIN ENCRYPTED PRIVATE KEY-----\nAAAA\n-----END ENCRYPTED PRIVATE KEY-----\n",
                    encoding="utf-8")
    with pytest.raises(SystemExit, match="Passwort"):
        us._pem_lesen(pfad)


def test_signatur_wird_von_premium_akzeptiert(schluessel, monkeypatch):
    """Die entscheidende Probe: der Updater prueft mit premium.signatur_ok - das muss passen."""
    _, n, e, d = schluessel
    daten = b"PK\x03\x04 ein update-zip"
    signatur = us._signieren(daten, n, e, d)
    assert us._pruefen(daten, signatur, n, e)
    assert premium.signatur_ok(daten, signatur, n, e)
    # und eine veraenderte Datei faellt durch
    assert not premium.signatur_ok(daten + b"x", signatur, n, e)


def test_sig_datei_hat_das_erwartete_format(schluessel, tmp_path):
    _, n, e, d = schluessel
    daten = b"inhalt"
    ziel = tmp_path / "update.sig"
    inhalt = us._sig_schreiben(ziel, "1.96.0", daten, n, e, d)
    gelesen = json.loads(ziel.read_text(encoding="utf-8"))
    assert gelesen == inhalt
    assert gelesen["format"] == 1 and gelesen["version"] == "1.96.0"
    assert gelesen["sha256"] == hashlib.sha256(daten).hexdigest()
    # und der Updater nimmt sie an
    from assistant.updater import sig_pruefen
    ok, grund = sig_pruefen(daten, gelesen, "1.96.0")
    assert ok, grund


def test_inhalt_hash_gleich_wie_updater(tmp_path):
    """Signer (update_signieren._inhalt_hash) und Updater (updater.inhalt_hash) MUESSEN Byte fuer Byte
    dasselbe berechnen - sonst scheitert jede Quellcode-Signaturpruefung stillschweigend."""
    from assistant.updater import inhalt_hash

    for name, text in {"assistant/__init__.py": "__version__ = '1.0'\n", "assistant/a.py": "A = 1\n",
                       "tests/t.py": "T = 1\n", "packaging/p.py": "P = 1\n", "README.md": "hallo\n",
                       "update.sig": "{}\n", "config/settings.toml": "x=1\n"}.items():
        pfad = tmp_path / name
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_text(text, encoding="utf-8")
    assert us._inhalt_hash(tmp_path) == inhalt_hash(tmp_path)


def test_inhalt_hash_ist_deterministisch(tmp_path):
    """Zweimal gerechnet -> gleich. Eine geaenderte Programmdatei -> anderer Hash."""
    for name, text in {"assistant/__init__.py": "__version__ = '1.0'\n",
                       "assistant/a.py": "A = 1\n", "README.md": "hallo\n"}.items():
        pfad = tmp_path / name
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_text(text, encoding="utf-8")
    erst = us._inhalt_hash(tmp_path)
    assert erst == us._inhalt_hash(tmp_path)
    (tmp_path / "assistant/a.py").write_text("A = 2\n", encoding="utf-8")
    assert us._inhalt_hash(tmp_path) != erst


def test_skript_laeuft_als_befehl(schluessel, tmp_path):
    """Ende-zu-Ende: Datei signieren, update.sig entsteht daneben."""
    pfad, *_ = schluessel
    datei = tmp_path / "KI.exe"
    datei.write_bytes(b"MZ" + b"\0" * 5000)
    ergebnis = subprocess.run([sys.executable, str(WURZEL / "packaging/update_signieren.py"),
                               str(datei), "--schluessel", str(pfad), "--version", "1.96.0"],
                              capture_output=True, text=True, encoding="utf-8", errors="replace",
                              stdin=subprocess.DEVNULL)
    assert ergebnis.returncode == 0, ergebnis.stderr
    sig = json.loads((tmp_path / "update.sig").read_text(encoding="utf-8"))
    assert sig["version"] == "1.96.0"
    from assistant.updater import sig_pruefen
    ok, grund = sig_pruefen(datei.read_bytes(), sig, "1.96.0")
    assert ok, grund


def test_release_modus_signiert_beide_fassungen(schluessel, tmp_path):
    """--release signiert KI-App.exe -> update.sig und KI.exe -> update-terminal.sig; jede Signatur
    passt nur zu ihrer eigenen Fassung."""
    pfad, *_ = schluessel
    dist = tmp_path / "dist"
    dist.mkdir()
    app = b"MZ" + b"\0" * 5000
    term = b"MZ" + b"\1" * 5000
    (dist / "KI-App.exe").write_bytes(app)
    (dist / "KI.exe").write_bytes(term)
    ergebnis = subprocess.run([sys.executable, str(WURZEL / "packaging/update_signieren.py"),
                               "--release", str(dist), "--schluessel", str(pfad), "--version", "1.117.0"],
                              capture_output=True, text=True, encoding="utf-8", errors="replace",
                              stdin=subprocess.DEVNULL)
    assert ergebnis.returncode == 0, ergebnis.stderr
    from assistant.updater import sig_pruefen
    sig_app = json.loads((dist / "update.sig").read_text(encoding="utf-8"))
    sig_term = json.loads((dist / "update-terminal.sig").read_text(encoding="utf-8"))
    assert sig_pruefen(app, sig_app, "1.117.0")[0]            # App-Signatur passt zur App-Fassung
    assert sig_pruefen(term, sig_term, "1.117.0")[0]          # Terminal-Signatur zur Terminal-Fassung
    assert not sig_pruefen(term, sig_app, "1.117.0")[0]       # aber nicht ueber Kreuz
    assert not sig_pruefen(app, sig_term, "1.117.0")[0]


def test_falscher_schluessel_faellt_bei_der_gegenprobe_durch(schluessel, tmp_path, monkeypatch):
    """Wenn der private Teil nicht zum oeffentlichen passt, wird NICHTS geschrieben."""
    pfad, n, e, d = schluessel
    monkeypatch.setattr(us, "_pruefen", lambda *a, **k: False)
    with pytest.raises(SystemExit, match="Gegenprobe"):
        us._sig_schreiben(tmp_path / "update.sig", "1.0", b"x", n, e, d)
    assert not (tmp_path / "update.sig").exists()
