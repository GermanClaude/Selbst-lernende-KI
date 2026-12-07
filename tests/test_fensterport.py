"""Gleichbleibende Fenster-Adresse (assistant/app/fensterport.py).

Hintergrund: Der Browser-Unterbau merkt sich Einstellungen (Design, Stil, Hell/Dunkel)
pro Adresse. Bekaeme das Fenster bei jedem Start einen neuen Port, waere alles Gemerkte
nach einem Neustart weg. Darum wird der zuletzt genutzte Port wiederverwendet.
"""
from __future__ import annotations

from assistant.app import fensterport as F


def test_kein_gemerkter_port(tmp_path):
    assert F.gemerkter_port(tmp_path) == 0


def test_merken_und_lesen(tmp_path):
    F.port_merken(tmp_path, 51734)
    assert F.gemerkter_port(tmp_path) == 51734
    # Datei liegt unter data/app-port
    assert F.port_datei(tmp_path).read_text(encoding="utf-8").strip() == "51734"


def test_ungueltiger_inhalt_wird_ignoriert(tmp_path):
    F.port_datei(tmp_path).parent.mkdir(parents=True, exist_ok=True)
    F.port_datei(tmp_path).write_text("gar-keine-zahl", encoding="utf-8")
    assert F.gemerkter_port(tmp_path) == 0


def test_ausser_reichweite_wird_ignoriert(tmp_path):
    F.port_datei(tmp_path).parent.mkdir(parents=True, exist_ok=True)
    for schlecht in ("80", "0", "70000", "-5"):
        F.port_datei(tmp_path).write_text(schlecht, encoding="utf-8")
        assert F.gemerkter_port(tmp_path) == 0


def test_merken_lehnt_unsinn_ab(tmp_path):
    for schlecht in (0, 80, 70000, "x", None):
        F.port_merken(tmp_path, schlecht)
    # Nichts Gueltiges gemerkt -> keine Datei / 0
    assert F.gemerkter_port(tmp_path) == 0


def test_server_verwendet_gemerkten_port_wieder(tmp_path):
    """Ist der gemerkte Port frei, baut der Server genau auf diesem Port auf."""
    from assistant.app.server import AppServer

    # Einen freien Port finden: kurz einen Server auf Port 0 bauen, Port merken, wieder zu.
    probe = AppServer(lambda broadcast: None, port=0)
    frei = probe.port
    probe.httpd.server_close()

    F.port_merken(tmp_path, frei)
    server = F.server_mit_festem_port(lambda broadcast: None, tmp_path)
    try:
        assert server.port == frei
    finally:
        server.httpd.server_close()


def test_server_weicht_bei_belegtem_port_aus(tmp_path):
    """Horcht schon jemand auf dem gemerkten Port, nimmt der Server einen freien."""
    from assistant.app.server import AppServer

    belegt = AppServer(lambda broadcast: None, port=0)  # bindet UND horcht bereits
    F.port_merken(tmp_path, belegt.port)
    ausweich = F.server_mit_festem_port(lambda broadcast: None, tmp_path)
    try:
        assert ausweich.port != 0
        assert ausweich.port != belegt.port
    finally:
        ausweich.httpd.server_close()
        belegt.httpd.server_close()


def test_port_belegt_erkennt_horcher(tmp_path):
    from assistant.app.server import AppServer

    server = AppServer(lambda broadcast: None, port=0)
    try:
        assert F.port_belegt(server.port) is True
        # Ein (sehr wahrscheinlich) freier Port antwortet nicht.
        assert F.port_belegt(1) is False
    finally:
        server.httpd.server_close()
