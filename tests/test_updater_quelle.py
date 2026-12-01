"""Quelle-Pinning des Updaters: Updates nur vom vertrauten Konto. Schützt davor, dass eine umgebogene
Quelle (NOVA_QUELLE_REPO oder update.repo) ein untergeschobenes 'Update' liefert (z.B. Premium-Fake)."""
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
