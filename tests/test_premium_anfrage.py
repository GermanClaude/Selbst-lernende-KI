"""Premium-Anfrage ('Buchen'): schickt Kennung + Nutzungszeit + Rezension an den Entwickler, kein Geld."""
import types

from assistant import premium_anfrage as PA


def _cfg():
    return types.SimpleNamespace(project_root=None, feedback=types.SimpleNamespace(adresse=""))


def test_text_enthaelt_nutzungszeit_und_rezension():
    t = PA._text("max", 30, 0.0, "", "2af944bfb8b542ff", nutzung_min=123, rezensiert=True)
    assert "Kennung:      2af944bfb8b542ff" in t
    assert "Nutzungszeit: 123 Minuten" in t
    assert "Rezension:    ja" in t


def test_senden_schickt_nutzung_mit(monkeypatch):
    gesehen = {}
    monkeypatch.setattr(PA, "discord_webhook", lambda: "https://discord.com/api/webhooks/1/x")
    monkeypatch.setattr(PA, "_discord_senden", lambda url, text: gesehen.setdefault("text", text) or True)
    # E-Mail-Weg abklemmen, damit der Test offline bleibt
    import assistant.feedback as FB
    monkeypatch.setattr(FB, "ziel_url", lambda cfg, **k: "")
    r = PA.senden(_cfg(), "premium", 7, 0, "", "abc123", nutzung_min=45, rezensiert=False)
    assert r["ok"] is True and "Discord" in r["wege"]
    # Discord-Weg kollabiert Mehrfach-Leerzeichen -> ohne exakte Ausrichtung pruefen
    assert "45 Minuten" in gesehen["text"] and "Rezension:" in gesehen["text"]
