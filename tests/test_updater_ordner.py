"""Updater bei der Ordner-Installation (ab 1.171): das Programm kommt als signiertes Zip in den Programmordner,
der Zeiger (data/programm.json) wird umgestellt, der Starter nur ersetzt, wenn er sich geaendert hat.
Alles VOR dem ersten Eingriff geprueft. /zurueck = Zeiger auf eine aeltere fertige Programmversion."""
import io
import json
import zipfile

import pytest

from assistant import ordnerinstallation as O
from assistant import premium as _premium
from assistant.config import UpdateSettings
from assistant.updater import UpdateError, Updater
from tests.test_updater import REPO, TEST_E, TEST_N, FakeFetch, _sig_datei

STARTER = b"MZ-starter" + b"\0" * 1_100_000
PROGRAMM = {"KI-App.exe": b"MZ app neu", "KI.exe": b"MZ term neu", "_internal/python314.dll": b"dll"}


@pytest.fixture(autouse=True)
def _testschluessel(monkeypatch):
    echt = _premium.signatur_ok

    def test_ok(daten, sig, n=None, e=TEST_E):
        return echt(daten, sig, TEST_N, e)

    monkeypatch.setattr(_premium, "signatur_ok", test_ok)
    import assistant.updater as _upd

    monkeypatch.setattr(_upd, "signatur_ok", test_ok, raising=False)
    monkeypatch.setattr(O, "OEFFENTLICH_N", TEST_N)


def _zip() -> bytes:
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, inhalt in PROGRAMM.items():
            zf.writestr(name, inhalt)
    return puffer.getvalue()


def _aufbau(tmp_path, *, starter_neu=STARTER, zip_daten=None, programm_sig=True, starter_sig=True,
            version="1.171.0", **einst):
    root = tmp_path / "Desktop"
    root.mkdir()
    starter = root / "KI-App.exe"
    starter.write_bytes(STARTER)
    wurzel = tmp_path / "programm"
    zip_daten = _zip() if zip_daten is None else zip_daten
    assets = [{"name": "KI-App.exe", "browser_download_url": "starter"},
              {"name": "update.sig", "browser_download_url": "starter.sig"},
              {"name": O.ZIP_NAME, "browser_download_url": "zip"}]
    if programm_sig:
        assets.append({"name": O.SIG_NAME, "browser_download_url": "zip.sig"})
    routes = {f"https://api.github.com/repos/{REPO}/releases/latest": json.dumps({"tag_name": "v" + version,
                                                                                   "assets": assets}),
              "starter": starter_neu, "zip": zip_daten,
              "zip.sig": _sig_datei(zip_daten, version) if programm_sig is True else programm_sig}
    if starter_sig:
        routes["starter.sig"] = _sig_datei(starter_neu, version) if starter_sig is True else starter_sig
    up = Updater(UpdateSettings(**einst), root, fetch=FakeFetch(routes), current_version="1.170.0", frozen=True,
                 exe_path=starter, inplace=False, ordner=True, programm_wurzel=wurzel)
    return up, root, starter, wurzel


def test_programm_update_mit_zeiger(tmp_path):
    up, root, starter, wurzel = _aufbau(tmp_path)
    info = up.check()
    assert info.programm_url == "zip" and info.programm_sig_url == "zip.sig"
    meldung = up.install(info, say=lambda m: None)
    assert "1.171.0" in meldung
    assert O.installierte(wurzel) == ["1.171.0"]
    assert (wurzel / "1.171.0" / "KI-App.exe").read_bytes() == b"MZ app neu"
    assert O.zeiger_lesen(root) == "1.171.0"
    assert starter.read_bytes() == STARTER and up.pending_exe is None     # gleicher Starter: nichts getauscht


def test_geaenderter_starter_wird_mitgetauscht(tmp_path):
    neu = b"MZ-starter-2" + b"\0" * 1_100_000
    up, root, starter, wurzel = _aufbau(tmp_path, starter_neu=neu)
    up.install(up.check(), say=lambda m: None)
    assert starter.read_bytes() == neu
    assert [b.version for b in up.backups()] in ([], ["1.170.0"])        # Programm-Sicherungen bzw. leer


@pytest.mark.parametrize("fall", ["falsche_programm_sig", "ohne_programm_sig", "falsche_starter_sig"])
def test_ungueltig_aendert_nichts(tmp_path, fall):
    neu = b"MZ-starter-2" + b"\0" * 1_100_000
    kwargs = {"falsche_programm_sig": {"programm_sig": _sig_datei(b"anderes", "1.171.0")},
              "ohne_programm_sig": {"programm_sig": False},
              "falsche_starter_sig": {"starter_neu": neu, "starter_sig": _sig_datei(b"anderes", "1.171.0")}}[fall]
    up, root, starter, wurzel = _aufbau(tmp_path, **kwargs)
    with pytest.raises(UpdateError, match="nichts geaendert|Update abgebrochen"):
        up.install(up.check(), say=lambda m: None)
    assert O.installierte(wurzel) == [] and O.zeiger_lesen(root) is None
    assert starter.read_bytes() == STARTER


def test_zurueck_ueber_programmordner(tmp_path):
    up, root, starter, wurzel = _aufbau(tmp_path)
    for v in ("1.169.0", "1.170.0"):
        O.entpacken(_zip(), v, wurzel)
    up.install(up.check(), say=lambda m: None)
    assert [b.version for b in up.backups()] == ["1.170.0", "1.169.0"]
    meldung = up.restore("2", say=lambda m: None)
    assert "1.169.0" in meldung and O.zeiger_lesen(root) == "1.169.0"
    assert up.paused                                                   # Automatik pausiert nach /zurueck


def test_alte_programmversionen_werden_aufgeraeumt(tmp_path):
    up, root, starter, wurzel = _aufbau(tmp_path, alte_versionen_behalten=1)
    for v in ("1.167.0", "1.168.0", "1.169.0", "1.170.0"):
        O.entpacken(_zip(), v, wurzel)
    up.install(up.check(), say=lambda m: None)
    # neueste (1.171), laufende (1.170) und eine fuer /zurueck bleiben
    assert O.installierte(wurzel) == ["1.171.0", "1.170.0"]


def test_ohne_ordnermodus_bleibt_alter_weg(tmp_path):
    """Die bisherige Einzeldatei-Installation (ordner=False) tauscht weiter nur die exe - auch wenn das
    Release schon ein Programm-Zip hat (so kommen alte Installationen zum Starter)."""
    neu = b"MZ-starter-2" + b"\0" * 1_100_000
    up, root, starter, wurzel = _aufbau(tmp_path, starter_neu=neu)
    up.ordner = False
    up.install(up.check(), say=lambda m: None)
    assert starter.read_bytes() == neu and O.installierte(wurzel) == []


def test_signatur_kommt_aus_dem_release_dieser_version_nicht_dem_neuesten(tmp_path):
    """Owner, 17.12.2026: gemerkt war 1.171.0, inzwischen ist eine neuere Version erschienen. Frueher holte Nova die
    Starter-Signatur aus "dem neuesten" Release -> "Signatur gilt fuer Version 1.172.0, heruntergeladen wurde
    1.171.0" und das Update brach ab. Jetzt kommt sie aus genau dem Release, das installiert wird."""
    neu = b"MZ-starter-2" + b"\0" * 1_100_000
    up, root, starter, wurzel = _aufbau(tmp_path, starter_neu=neu)
    info = up.check()                                         # gemerkt: 1.171.0
    assert info.signatur_url == "starter.sig"
    # ... jetzt erscheint 1.172.0 und "latest" zeigt dorthin (mit SEINER Signatur)
    up.fetch.routes[f"https://api.github.com/repos/{REPO}/releases/latest"] = json.dumps(
        {"tag_name": "v1.172.0", "assets": [{"name": "update.sig", "browser_download_url": "neueste.sig"}]})
    up.fetch.routes["neueste.sig"] = _sig_datei(b"anderer starter", "1.172.0")
    up.install(info, say=lambda m: None)
    assert O.zeiger_lesen(root) == "1.171.0" and starter.read_bytes() == neu


def test_ohne_gemerkte_adresse_wird_das_release_der_version_gefragt(tmp_path):
    neu = b"MZ-starter-2" + b"\0" * 1_100_000
    up, root, starter, wurzel = _aufbau(tmp_path, starter_neu=neu)
    info = up.check()
    info.signatur_url = ""                                    # z.B. aeltere gemerkte Info
    up.fetch.routes[f"https://api.github.com/repos/{REPO}/releases/latest"] = json.dumps(
        {"tag_name": "v1.172.0", "assets": [{"name": "update.sig", "browser_download_url": "neueste.sig"}]})
    up.fetch.routes["neueste.sig"] = _sig_datei(b"anderer starter", "1.172.0")
    up.fetch.routes[f"https://api.github.com/repos/{REPO}/releases/tags/v1.171.0"] = json.dumps(
        {"tag_name": "v1.171.0", "assets": [{"name": "update.sig", "browser_download_url": "starter.sig"}]})
    up.install(info, say=lambda m: None)
    assert starter.read_bytes() == neu
