"""Der C#-Starter (packaging/starter/NovaStarter.cs) - echt gebaut mit dem C#-Compiler von Windows und gegen
Attrappen-Programme (Kopien von cmd.exe) laufen gelassen. Mit TESTschluessel gebaut, damit auch das erste
Einrichten samt Unterschriftspruefung echt durchlaeuft (Release-Builds nehmen immer den echten Schluessel).
Kein Netz: die Release-Liste kommt per file://-Adresse (NOVA_STARTER_QUELLE, nur der Ort - die Pruefung bleibt).
Nur Windows mit .NET Framework 4.x; sonst uebersprungen."""
import base64
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "packaging"))
import starter_bauen  # noqa: E402

from tests.test_updater import TEST_D, TEST_N  # noqa: E402

pytestmark = pytest.mark.skipif(sys.platform != "win32" or starter_bauen.csc_pfad() is None,
                                reason="braucht Windows mit .NET-Framework-Compiler")
CMD = Path(os.environ.get("WINDIR", r"C:\Windows")) / "System32" / "cmd.exe"
VERSION = "1.171.0"


@pytest.fixture(scope="module")
def starter(tmp_path_factory) -> Path:
    ziel = tmp_path_factory.mktemp("starter")
    starter_bauen.bauen(ziel, version=VERSION, arbeit=ziel / "arbeit", n=TEST_N)
    return ziel


def _programm(wurzel: Path, version: str) -> Path:
    ordner = wurzel / version
    ordner.mkdir(parents=True)
    shutil.copy2(CMD, ordner / "KI.exe")
    shutil.copy2(CMD, ordner / "KI-App.exe")
    (ordner / ".nova-fertig").write_text("{}")
    return ordner


def _lauf(exe: Path, *args, env_extra=None, cwd=None, timeout=60):
    env = dict(os.environ, **(env_extra or {}))
    return subprocess.run([str(exe), *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                          env=env, cwd=str(cwd or exe.parent), timeout=timeout, stdin=subprocess.DEVNULL)


def _desktop(tmp_path: Path, starter: Path) -> Path:
    d = tmp_path / "daten"
    d.mkdir()
    shutil.copy2(starter / "KI.exe", d / "KI.exe")
    return d / "KI.exe"


def test_groesse_reicht_fuer_alte_updater(starter):
    for name in ("KI-App.exe", "KI.exe"):
        assert (starter / name).stat().st_size > 1_000_000
        assert (starter / name).read_bytes()[:2] == b"MZ"


def test_startet_programm_mit_daten_und_argumenten(tmp_path, starter):
    wurzel = tmp_path / "programm"
    _programm(wurzel, VERSION)
    exe = _desktop(tmp_path, starter)
    r = _lauf(exe, "/c", "echo D=%NOVA_DATEN%& echo S=%NOVA_STARTER%& echo C=%CMDCMDLINE%& exit 7",
              env_extra={"NOVA_PROGRAMM_ORDNER": str(wurzel)})
    assert r.returncode == 7                                    # Exitcode durchgereicht
    assert f"D={exe.parent}" in r.stdout and f"S={exe}" in r.stdout
    assert str(wurzel / VERSION / "KI.exe") in r.stdout


def test_zeiger_waehlt_version(tmp_path, starter):
    wurzel = tmp_path / "programm"
    _programm(wurzel, VERSION)
    _programm(wurzel, "1.169.0")
    exe = _desktop(tmp_path, starter)
    (exe.parent / "data").mkdir()
    (exe.parent / "data" / "programm.json").write_text('{"version": "1.169.0"}')
    r = _lauf(exe, "/c", "echo %CMDCMDLINE%", env_extra={"NOVA_PROGRAMM_ORDNER": str(wurzel)})
    assert str(wurzel / "1.169.0" / "KI.exe") in r.stdout


def test_update_helfer_schreibt_in_dieselbe_datei(tmp_path, starter):
    ziel = tmp_path / "Desktop" / "KI-App.exe"
    ziel.parent.mkdir()
    shutil.copy2(starter / "KI-App.exe", ziel)
    neu = ziel.with_name("KI-App.exe.neu")
    shutil.copy2(CMD, neu)
    marke = tmp_path / "neu_gestartet.txt"
    r = _lauf(starter / "KI.exe", "--update-einspielen", str(neu), str(ziel), "0", "/c", f"echo ok> {marke}")
    assert r.returncode == 0
    assert ziel.read_bytes() == CMD.read_bytes() and not neu.exists()
    for _ in range(50):                                        # der Neustart laeuft losgeloest
        if marke.exists():
            break
        __import__("time").sleep(0.1)
    assert marke.exists()
    assert "Update eingespielt" in (ziel.parent / "logs" / "starter.log").read_text(encoding="utf-8")


def _release(tmp_path: Path, sig: bytes) -> str:
    rel = tmp_path / "rel"
    rel.mkdir()
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(CMD, "Nova-Programm/KI.exe")
        zf.write(CMD, "Nova-Programm/KI-App.exe")
        zf.writestr("Nova-Programm/_internal/x.txt", "x")
    (rel / "Nova-Programm.zip").write_bytes(puffer.getvalue())
    (rel / "programm.sig").write_bytes(sig)
    liste = {"assets": [{"name": "Nova-Programm.zip", "size": len(puffer.getvalue()),
                         "browser_download_url": (rel / "Nova-Programm.zip").as_uri()},
                        {"name": "programm.sig", "browser_download_url": (rel / "programm.sig").as_uri()}]}
    (rel / "release.json").write_text(json.dumps(liste))
    return (rel / "release.json").as_uri(), puffer.getvalue()


def _sig(daten: bytes, version: str = VERSION) -> bytes:
    sha = hashlib.sha256(daten).hexdigest()
    k = (TEST_N.bit_length() + 7) // 8
    info = bytes.fromhex("3031300d060960864801650304020105000420")
    t = info + hashlib.sha256(sha.encode("ascii")).digest()
    em = b"\x00\x01" + b"\xff" * (k - len(t) - 3) + b"\x00" + t
    s = pow(int.from_bytes(em, "big"), TEST_D, TEST_N).to_bytes(k, "big")
    return json.dumps({"format": 1, "version": version, "sha256": sha, "sig": base64.b64encode(s).decode()}).encode()


def test_erstes_einrichten_mit_gueltiger_unterschrift(tmp_path, starter):
    quelle, paket = _release(tmp_path, b"")
    (tmp_path / "rel" / "programm.sig").write_bytes(_sig(paket))
    wurzel = tmp_path / "programm"
    exe = _desktop(tmp_path, starter)
    r = _lauf(exe, "/c", "echo LAEUFT", env_extra={"NOVA_PROGRAMM_ORDNER": str(wurzel), "NOVA_STARTER_QUELLE": quelle})
    assert r.returncode == 0 and "LAEUFT" in r.stdout
    assert (wurzel / VERSION / ".nova-fertig").is_file() and (wurzel / VERSION / "_internal" / "x.txt").is_file()
    assert sorted(p.name for p in wurzel.iterdir()) == [VERSION]          # keine Reste (.download, .neu-)


@pytest.mark.parametrize("fall", ["fremde_unterschrift", "falsche_version", "veraendertes_paket"])
def test_erstes_einrichten_lehnt_ab(tmp_path, starter, fall):
    quelle, paket = _release(tmp_path, b"")
    sig = {"fremde_unterschrift": json.dumps({"format": 1, "version": VERSION, "sha256": hashlib.sha256(paket).hexdigest(),
                                              "sig": base64.b64encode(b"\x01" * 128).decode()}).encode(),
           "falsche_version": _sig(paket, "1.170.0"),
           "veraendertes_paket": _sig(paket + b"x")}[fall]
    (tmp_path / "rel" / "programm.sig").write_bytes(sig)
    wurzel = tmp_path / "programm"
    exe = _desktop(tmp_path, starter)
    r = _lauf(exe, "/c", "echo DARF_NICHT_LAUFEN", env_extra={"NOVA_PROGRAMM_ORDNER": str(wurzel),
                                                               "NOVA_STARTER_QUELLE": quelle})
    assert r.returncode == 1 and "DARF_NICHT_LAUFEN" not in r.stdout
    assert not (wurzel / VERSION).exists()
    assert "nichts installiert" in (exe.parent / "logs" / "starter.log").read_text(encoding="utf-8")
