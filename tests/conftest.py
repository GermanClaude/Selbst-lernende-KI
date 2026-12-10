import sys
from pathlib import Path

# Projektwurzel importierbar machen.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest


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
