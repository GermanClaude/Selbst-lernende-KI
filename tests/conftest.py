import sys
from pathlib import Path

# Projektwurzel importierbar machen.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import os

import pytest

# Tests schicken NIE echte Daten an den Entwickler (Telemetrie, Fehlerberichte, Sperrliste ...) - siehe
# assistant/feedback.testlauf_ohne_netz. Vorher kam bei jedem Testlauf ~100-mal eine erfundene Geraete-Kennung
# in der echten Telemetrie an. Gesetzt, bevor irgendein Test laeuft (_umgebung_zuruecksetzen behaelt es).
os.environ["NOVA_TESTLAUF"] = "1"


@pytest.fixture(autouse=True)
def _systemsprache_neutral():
    """Tests sehen NIE die echte Windows-Sprache des Rechners: Oberflaechensprache "auto" loest in Tests
    auf Englisch auf (wie ein unbekanntes System). Tests fuer "auto" setzen sprachen._system_cache selbst."""
    from assistant import sprachen

    alt = list(sprachen._system_cache)
    sprachen._system_cache[:] = [""]
    yield
    sprachen._system_cache[:] = alt


@pytest.fixture(autouse=True)
def _umgebung_zuruecksetzen():
    """Kein Test vererbt Umgebungsvariablen an spaetere Tests. Wichtig, weil load_config() ohne Ordner die echte
    .env des Projekts in os.environ liest: steht dort z.B. ein Claude-Schluessel, sahen spaetere Tests ihn und
    schlugen nur im Gesamtlauf fehl (nie einzeln)."""
    import os

    vorher = dict(os.environ)
    yield
    if dict(os.environ) != vorher:
        os.environ.clear()
        os.environ.update(vorher)


@pytest.fixture(scope="session")
def _leerer_sprach_ordner(tmp_path_factory):
    return tmp_path_factory.mktemp("sprachmodelle-leer")


@pytest.fixture(autouse=True)
def _keine_echten_sprachmodelle(monkeypatch, _leerer_sprach_ordner):
    """Tests sehen NIE die echten Sprach-Downloads des Rechners (Novas Stimme, cuBLAS, Grafikkarte). Sonst laedt
    ein Test im Hintergrund echte Modelle auf die Grafikkarte (im Volltest ein Absturz) oder spricht mit echter
    Stimme. Tests, die das brauchen, setzen es selbst (monkeypatch gewinnt)."""
    from assistant import nova_stimme, stimme_lokal, whisper_motor

    monkeypatch.setattr(stimme_lokal, "stimme_dir", lambda: _leerer_sprach_ordner / "stimme")
    monkeypatch.setattr(whisper_motor, "gpu_anzahl", lambda: 0)
    monkeypatch.setattr(whisper_motor, "cuda_download_ordner", lambda: _leerer_sprach_ordner / "cuda")
    monkeypatch.setattr(whisper_motor, "_hf_cache", lambda: _leerer_sprach_ordner / "hf")   # keine echten Whisper-Modelle
    yield
    nova_stimme.beenden()
