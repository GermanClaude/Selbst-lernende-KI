"""/benutzername: Benutzernamen zeigen und aendern (Owner-Wunsch 12.12.2026 - sein Name war seit dem Erststart
versehentlich "Hallo" und liess sich nicht mehr aendern). Kein Netz: der Testlauf reserviert nichts beim Server
('unbekannt' gilt als frei); fuer 'vergeben' wird der Server-Stand eingespeist."""
import json

from assistant import benutzername as B
from assistant import telemetrie as T
from assistant.app.controller import einrichtung_umschreiben
from assistant.config import load_config
from assistant.ui import cli as cli_mod


def _cli(tmp_path):
    (tmp_path / "config").mkdir(exist_ok=True)
    c = cli_mod.CLI.__new__(cli_mod.CLI)
    c.config = load_config(tmp_path)
    return c


def test_zeigen_ohne_angabe(tmp_path, capsys):
    c = _cli(tmp_path)
    B.setzen(tmp_path, "Hallo")
    c._handle_command("/benutzername")
    aus = capsys.readouterr().out
    assert "Hallo" in aus and "/benutzername <neuer Name>" in aus
    assert B.lesen(tmp_path) == "Hallo"


def test_aendern_und_bald_melden(tmp_path, capsys):
    c = _cli(tmp_path)
    B.setzen(tmp_path, "Hallo")
    (tmp_path / "data" / "telemetrie.json").write_text(
        json.dumps({"an": True, "letzter_ping_ts": 1.8e9, "pflicht_letzter_ts": 1.8e9}), encoding="utf-8")
    c._handle_command("/benutzername Nachteule_7")
    aus = capsys.readouterr().out
    assert B.lesen(tmp_path) == "Nachteule_7"
    assert "Nachteule_7" in aus and "vorher: Hallo" in aus
    stand = json.loads((tmp_path / "data" / "telemetrie.json").read_text(encoding="utf-8"))
    assert "letzter_ping_ts" not in stand and "pflicht_letzter_ts" not in stand   # Entwickler sieht ihn bald
    assert T.pflicht_faellig(tmp_path) and stand["an"] is True


def test_ungueltige_namen_bleiben_beim_alten(tmp_path, capsys):
    c = _cli(tmp_path)
    B.setzen(tmp_path, "Hallo")
    for falsch in ("ab", "Nacht Eule", "x" * 30, "a/b"):
        c._handle_command(f"/benutzername {falsch}")
        assert B.lesen(tmp_path) == "Hallo", falsch
    aus = capsys.readouterr().out
    assert "keine Leerzeichen" in aus and "zu kurz" in aus and "zu lang" in aus


def test_vergebener_name_wird_abgelehnt(tmp_path, capsys, monkeypatch):
    c = _cli(tmp_path)
    B.setzen(tmp_path, "Hallo")
    monkeypatch.setattr(B, "reservieren", lambda root, cfg, name, **k: "vergeben")
    c._handle_command("/benutzername Sternchen42")
    assert B.lesen(tmp_path) == "Hallo"
    assert B.MELDUNG_VERGEBEN in capsys.readouterr().out


def test_gleicher_name_und_app_eingabe(tmp_path, capsys):
    c = _cli(tmp_path)
    B.setzen(tmp_path, "Hallo")
    c._handle_command("/benutzername Hallo")
    assert "schon dein Benutzername" in capsys.readouterr().out
    c._handle_command("/benutzername hallo")              # nur Gross/Klein aendern geht
    assert B.lesen(tmp_path) == "hallo"
    assert einrichtung_umschreiben("=benutzername Nachteule_7") == "/benutzername Nachteule_7"


def test_in_der_app_als_karte(tmp_path):
    """Im App-Chat laeuft /benutzername ueber dieselbe Befehlsverarbeitung; die Antwort kommt als Karte."""
    import queue
    import time

    from tests.test_app import _req
    from assistant.app.controller import AppController
    from assistant.app.server import AppServer
    from tests._fakes import AnthroClient

    B.setzen(tmp_path, "Hallo")
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    cfg.anthropic_api_key = "sk-ant-test-schluessel"
    server = AppServer(lambda broadcast: AppController(cfg, broadcast))
    server.start()
    try:
        server.controller.brain.provider.client = AnthroClient([])
        events = server.hub.subscribe()
        _req(server, "/api/send", {"text": "/benutzername Nachteule_7"})
        texte, ende = [], time.monotonic() + 10
        while time.monotonic() < ende and not any("Nachteule_7" in t for t in texte):
            try:
                e = json.loads(events.get(timeout=0.2))
            except queue.Empty:
                continue
            if e.get("type") == "notice":
                texte.append(e.get("text", ""))
        assert any("Nachteule_7" in t for t in texte), texte
        assert B.lesen(tmp_path) == "Nachteule_7"
    finally:
        server.controller.shutdown()
        server.stop()
