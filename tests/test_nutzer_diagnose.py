"""Werkzeug nutzerliste_diagnose: Owner-Diagnose fuer die (leere) Alle-Nutzer-Liste.

Deckt ab: nur Owner/Entwickler duerfen es, die Deutung der Skript-Antwort, und dass fuer den
Selbsttest nichts gesendet wird, solange die Fehlersuche gemacht wird (telemetrie.selbsttest ist
gemockt - kein Netz im Test).
"""
from assistant import premium, telemetrie
from assistant.config import PermissionSettings, load_config
from assistant.permissions import PermissionManager
from assistant.tools import ToolContext, build_registry
from assistant.tools.nutzer_diagnose import _deutung


def _tool():
    tool = build_registry().get("nutzerliste_diagnose")
    assert tool is not None
    return tool


def _ctx(tmp_path):
    cfg = load_config(tmp_path)
    pm = PermissionManager(PermissionSettings(), tmp_path)
    return ToolContext(permissions=pm, extra={"config": cfg})


def test_registriert():
    assert "nutzerliste_diagnose" in build_registry().names()


def test_nur_owner_oder_entwickler(tmp_path, monkeypatch):
    # Standard-Testordner hat keine Stufe -> abgewiesen, ohne etwas zu senden.
    def _darf_nicht_senden(*a, **k):  # pragma: no cover - darf gar nicht erst aufgerufen werden
        raise AssertionError("selbsttest darf fuer Nicht-Owner nicht laufen")

    monkeypatch.setattr(telemetrie, "selbsttest", _darf_nicht_senden)
    out = _tool().run(_ctx(tmp_path))
    assert "Owner" in out and "Entwickler" in out


def test_owner_angenommen_zeigt_generator_checkliste(tmp_path, monkeypatch):
    monkeypatch.setattr(premium, "stufe", lambda *a, **k: "owner")
    monkeypatch.setattr(telemetrie, "selbsttest", lambda root, config, **k: {"ok": True, "antwort": {"ok": True}})
    out = _tool().run(_ctx(tmp_path))
    assert "ANGENOMMEN" in out
    # verweist fuers weitere Suchen auf den Code-Generator, nicht auf Nova/Skript
    assert "Code-Generator" in out
    assert "nutzer||" in out            # exakte Signatur-Form als Stolperfalle benannt
    assert "c43005df" in out            # Schluessel-Abgleich-Hinweis


def test_owner_ohne_url_meldet_nicht_gesendet(tmp_path, monkeypatch):
    monkeypatch.setattr(premium, "stufe", lambda *a, **k: "dev")
    monkeypatch.setattr(telemetrie, "selbsttest", lambda root, config, **k:
                        {"ok": False, "grund": "Keine Feedback-URL eingerichtet (config/.env)."})
    out = _tool().run(_ctx(tmp_path))
    assert "NICHT GESENDET" in out and "Feedback-Adresse" in out


def test_deutung_limit_und_ungueltig():
    assert "Stundenlimit" in _deutung({"ok": False, "antwort": {"ok": False, "fehler": "limit"}})
    assert "ungueltig" in _deutung({"ok": False, "antwort": {"ok": False, "fehler": "ungueltig"}})
    # keine bekannte Fehlermeldung -> ehrlicher Hinweis, dass nichts im Blatt landete
    assert "nicht mit 'ok'" in _deutung({"ok": False, "antwort": {"ok": False}}).lower() \
        or "NICHT mit 'ok'" in _deutung({"ok": False, "antwort": {"ok": False}})
