"""Sofort-Antworten ohne Gehirn (assistant/sofortantwort.py): nur reiner Dank, nie Zustimmung."""
from __future__ import annotations

import random

import pytest

from assistant import sofortantwort as S


@pytest.mark.parametrize("text", ["danke", "Danke!", "Dankeschön", "danke dir", "vielen Dank", "Super, danke!",
                                  "ok danke", "thx", "Danke für die Hilfe", "danke 👍", "Merci :)"])
def test_reiner_dank_wird_sofort_beantwortet(text):
    assert S.antwort(text, zufall=random.Random(1)) in S.ANTWORTEN


@pytest.mark.parametrize("text", ["ok", "ja", "mach", "ja mach das", "danke, und jetzt noch die Datei loeschen",
                                  "danke aber das stimmt nicht", "Danke! Kannst du noch X?", ""])
def test_alles_andere_geht_ans_gehirn(text):
    assert S.antwort(text) is None


def test_nach_einer_frage_geht_auch_dank_ans_gehirn():
    assert S.antwort("danke", letzte_antwort="Soll ich die Datei auch gleich hochladen?") is None
    assert S.antwort("danke", letzte_antwort="Fertig - die Datei liegt auf dem Desktop.") is not None
