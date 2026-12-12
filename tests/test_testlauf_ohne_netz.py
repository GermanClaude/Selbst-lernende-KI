"""Tests schicken nie echte Daten an den Entwickler (echter Fehler bis 2.70: jeder Testlauf meldete ~100
erfundene Geraete in der Telemetrie). Der Schutz greift nur unter pytest - Nutzer koennen ihn nicht nutzen."""
import urllib.request

from assistant import feedback, telemetrie
from assistant.config import load_config


def test_schutz_aktiv_nur_im_testlauf(monkeypatch):
    assert feedback.testlauf_ohne_netz() is True
    monkeypatch.delenv("NOVA_TESTLAUF")
    assert feedback.testlauf_ohne_netz() is False          # ohne den Schalter aus conftest: normal


def test_fenster_selbsttest_sendet_nichts(monkeypatch):
    """Der Fenster-Test (KI_SELBSTTEST, z.B. bei jedem Release auf GitHub) meldete jedes Mal eine erfundene
    Installation. Jetzt markiert er sich selbst - und dann geht nichts raus, auch ohne pytest-Schalter."""
    monkeypatch.delenv("NOVA_TESTLAUF")
    monkeypatch.setattr(feedback, "_SELBSTTEST", False)
    assert feedback.testlauf_ohne_netz() is False
    feedback.selbsttest_markieren()
    assert feedback.testlauf_ohne_netz() is True


def test_benutzername_reserviert_im_testlauf_nichts(tmp_path, monkeypatch):
    """Tests haben Namen wie 'Tester'/'MeinName' echt beim Server reserviert - echte Nutzer bekamen sie dann
    nicht mehr. Jetzt bleibt das im Testlauf lokal ('unbekannt' = gilt als frei)."""
    from assistant import benutzername

    aufrufe = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: aufrufe.append(a))
    monkeypatch.setattr(feedback, "ziel_url", lambda config: "https://example.invalid/skript")
    cfg = load_config(tmp_path)
    assert benutzername.frei_pruefen(cfg, "Tester") == "unbekannt"
    assert benutzername.reservieren(tmp_path, cfg, "Tester") == "unbekannt"
    assert aufrufe == []


def test_kein_echter_netzweg_im_testlauf(tmp_path, monkeypatch):
    aufrufe = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: aufrufe.append(a) or (_ for _ in ()).throw(OSError()))
    monkeypatch.setattr(feedback, "ziel_url", lambda config: "https://example.invalid/skript")
    monkeypatch.setattr(feedback, "_requests_post", lambda *a, **k: aufrufe.append(a))
    cfg = load_config(tmp_path)
    assert telemetrie._pflicht_senden(tmp_path, cfg) is False
    assert telemetrie.nachrichten_holen(tmp_path, cfg) == []
    assert telemetrie.sperrliste_holen(tmp_path, cfg) is None
    assert telemetrie.ist_gesperrt(tmp_path, cfg) is False
    assert feedback._versuchen({"a": 1}, "https://example.invalid/skript", None, tmp_path, None) == "offline"
    try:
        feedback._standard_fetch("https://example.invalid/x")
        raise AssertionError("haette nicht abrufen duerfen")
    except OSError:
        pass
    assert aufrufe == []                                     # nichts ging wirklich raus
