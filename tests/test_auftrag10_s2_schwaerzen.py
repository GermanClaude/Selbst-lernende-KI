"""Auftrag 10, S2 - Geheimnisse schwaerzen (Bearer, api_key=, access_token ...), auch im Log.

Gilt fuer ALLE Stufen, auch im Entwickler-/Owner-Modus: hier geht es um den Schutz Dritter, deren
Geheimnisse sonst in Novas Dateien oder Protokoll landen koennten.
"""
import logging

from assistant import geheimnisse
from assistant.logging_setup import _GeheimnisFilter


def test_bearer_token_wird_geschwaerzt():
    # Mit "Authorization:" greift zusaetzlich die benannte Regel - der Token ist in jedem Fall weg.
    aus = geheimnisse.verschleiere("Authorization: Bearer abcDEF123456xyz7890TOKEN")
    assert "abcDEF123456xyz7890TOKEN" not in aus and geheimnisse.ERSATZ in aus
    # Auch ohne "Authorization:" davor: nur "Bearer <token>" - das Wort bleibt, der Token geht.
    aus2 = geheimnisse.verschleiere("Sende Bearer abcDEF123456xyz7890TOKEN mit")
    assert "Bearer" in aus2 and "abcDEF123456xyz7890TOKEN" not in aus2 and geheimnisse.ERSATZ in aus2


def test_benannte_geheimnisse():
    for roh in ["api_key=supergeheim123", "access_token: xyzTOKEN9876abc", "client_secret = abcSECRET123"]:
        aus = geheimnisse.verschleiere(roh)
        assert geheimnisse.ERSATZ in aus and "geheim" not in aus.lower().replace("…entfernt: geheimnis…", "")


def test_bekannte_praefixe_weiter_geschwaerzt():
    # Regressions-Sicherung: die vorhandenen Muster (sk-, ghp_, AIza, xoxb) bleiben aktiv.
    for roh in ["sk-abcdefghijklmnop1234567890", "ghp_abcdefghijklmnopqrst1234",
                "AIzaSyABCDEFGHIJKLMNOPQRSTUV12345678", "xoxb-1234567890-abcdefghij"]:
        assert geheimnisse.ERSATZ in geheimnisse.verschleiere(roh)


def test_log_filter_schwaerzt_geheimnisse():
    f = _GeheimnisFilter()
    rec = logging.LogRecord("ki", logging.INFO, __file__, 1,
                            "Starte mit Authorization: Bearer abcDEF123456xyz7890TOKEN", (), None)
    assert f.filter(rec) is True
    assert "abcDEF123456xyz7890TOKEN" not in rec.getMessage()
