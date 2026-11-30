"""/show: Auftrag fuer die Live-Faehigkeiten-Show (Simulation, fuehrt nichts wirklich aus)."""
from assistant.tools import build_registry, vorstellung


def test_show_auftrag_ist_simulation_und_enthaelt_faehigkeiten(tmp_path):
    reg = build_registry()
    auftrag = vorstellung.show_auftrag(reg, "9.9.9", tmp_path)
    low = auftrag.lower()
    assert "show-modus" in low                       # als Show angekuendigt
    assert "simulation" in low                       # klar als Simulation
    # Sicherheits-Regel: nichts wirklich ausfuehren/senden
    assert "keine werkzeuge wirklich" in low or "fuehr es nicht aus" in low or "nichts in echt" in low
    assert "werkzeuge" in low                         # enthaelt die echte Faehigkeiten-Liste als Grundlage
    assert str(len(reg.names())) in auftrag           # die aktuelle Werkzeug-Anzahl steckt drin
