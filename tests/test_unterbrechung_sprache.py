"""Nach einem Neustart bietet Nova "Weitermachen" nicht fuer Gesprochenes aus dem Sprachmodus an (Owner,
15.12.2026: "Nora wie gehts dir" wurde zur Karte - der Knopf schickte es ins normale Chat-Gehirn, das erst
Shell-Befehle und Dateien machte). Getippte Auftraege werden weiter angeboten."""
import json

from assistant import unterbrechung as U
from assistant.ui.cli import JARVIS_HINT


def test_gesprochenes_setzt_keine_marke(tmp_path):
    U.beginnen(tmp_path, "Nora wie gehts dir" + JARVIS_HINT, "1.180.0")
    assert not U.laeuft(tmp_path)
    assert U.abholen(tmp_path, "1.180.0") is None


def test_getippter_auftrag_bleibt_wie_bisher(tmp_path):
    U.beginnen(tmp_path, "Exportiere alle DMs", "1.179.0")
    info = U.abholen(tmp_path, "1.180.0")
    assert info and info["auftrag"] == "Exportiere alle DMs" and info["grund"] == "update"


def test_alte_marke_aus_dem_sprachmodus_wird_nicht_angeboten(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / U.DATEI).write_text(json.dumps(
        {"zeit": __import__("time").time(), "version": "1.179.0", "auftrag": "Nora wie gehts dir" + JARVIS_HINT}),
        encoding="utf-8")
    assert U.abholen(tmp_path, "1.180.0") is None
    assert not U.laeuft(tmp_path)          # und aufgeraeumt


def test_kennung_passt_zum_sprachmodus_hinweis():
    assert U.SPRACHMODUS in " ".join(JARVIS_HINT.split())
