"""Quelle-Pinning des Updaters: Updates nur vom vertrauten Konto. Schützt davor, dass eine umgebogene
Quelle (NOVA_QUELLE_REPO oder update.repo) ein untergeschobenes 'Update' liefert (z.B. Premium-Fake)."""
import pytest

from assistant.config import UpdateSettings
from assistant.updater import OEFFENTLICHES_REPO, QUELLE_REPO, Updater, _quelle_vertraut


def _upd(tmp_path, repo):
    return Updater(UpdateSettings(repo=repo), tmp_path, current_version="1.0.0")


def test_quelle_vertraut_erkennt_konto():
    assert _quelle_vertraut("GermanClaude/Selbst-lernende-KI")
    assert _quelle_vertraut("germanclaude/Nova-Quellcode")      # Gross-/Kleinschreibung egal
    assert not _quelle_vertraut("angreifer/boese")
    assert not _quelle_vertraut("GermanClaude2/tarnung")        # Lookalike-Konto
    assert not _quelle_vertraut("GermanClaude-evil/x")
    assert not _quelle_vertraut("")


def test_fremde_config_quelle_wird_ignoriert(tmp_path):
    # update.repo auf eine fremde Quelle -> Rueckfall auf die offizielle (kein Fake-Update von dort)
    assert _upd(tmp_path, "angreifer/fake")._sichere_repo() == OEFFENTLICHES_REPO
    # eigene Quelle bleibt erlaubt
    assert _upd(tmp_path, "GermanClaude/Selbst-lernende-KI")._sichere_repo() == "GermanClaude/Selbst-lernende-KI"


def test_privat_ignoriert_fremde_umgebogene_quelle(tmp_path, monkeypatch):
    monkeypatch.setenv("NOVA_UPDATE_TOKEN", "tok")
    up = _upd(tmp_path, "GermanClaude/Selbst-lernende-KI")
    monkeypatch.setenv("NOVA_QUELLE_REPO", "angreifer/fake")
    repo, token = up._privat()
    assert repo == QUELLE_REPO and token == "tok"           # fremde Umbiegung ignoriert
    monkeypatch.setenv("NOVA_QUELLE_REPO", "GermanClaude/Nova-Quellcode")
    assert up._privat()[0] == "GermanClaude/Nova-Quellcode"  # eigene Quelle erlaubt


def test_ohne_token_kein_privater_kanal(tmp_path, monkeypatch):
    monkeypatch.delenv("NOVA_UPDATE_TOKEN", raising=False)
    assert _upd(tmp_path, "GermanClaude/x")._privat() is None


def test_quelle_vertraut_lehnt_pfad_ausbruch_ab():
    # Ein '..' oder ein zweiter Schraegstrich wuerde in der raw-/API-URL auf ein FREMDES Repo zeigen.
    assert not _quelle_vertraut("germanclaude/../../fremd/evil")
    assert not _quelle_vertraut("germanclaude/a/b")
    assert not _quelle_vertraut("germanclaude")          # kein Name


def test_ref_lehnt_pfad_ausbruch_ab(tmp_path):
    up = _upd(tmp_path, OEFFENTLICHES_REPO)
    up.settings.branch = "../../fremd/evil/zipball"
    assert up._ref() == ""                               # Ausbruch -> Standard-Branch
    up.settings.branch = "feature/x-1.2"
    assert up._ref() == "feature/x-1.2"                  # harmloser Branch bleibt


def test_extract_zip_lehnt_zip_slip_ab(tmp_path):
    import io
    import zipfile
    from assistant.updater import _extract_zip, UpdateError

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("top/normal.txt", "ok")
        z.writestr("top/../../ausbruch.txt", "boese")     # Zip-Slip: Ausbruch aus dem Zielordner
    with pytest.raises(UpdateError):
        _extract_zip(buf.getvalue(), tmp_path)
