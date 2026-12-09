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
