"""Discord-Gemeinschaft: zentraler Link, Nova kennt ihn, /discord oeffnet den Browser."""
from assistant import gemeinschaft
from assistant.config import load_config
from assistant.memory import Memory
from assistant.personality import build_system_prompt


def test_einladungslink_ist_ein_discord_link():
    assert gemeinschaft.DISCORD_EINLADUNG.startswith("https://discord.gg/")
    assert gemeinschaft.DISCORD_NAME and gemeinschaft.BESCHREIBUNG


def test_oeffnen_ruft_den_browser(monkeypatch):
    import webbrowser

    aufgerufen = []
    monkeypatch.setattr(webbrowser, "open", lambda url: aufgerufen.append(url) or True)
    assert gemeinschaft.oeffnen() is True
    assert aufgerufen == [gemeinschaft.DISCORD_EINLADUNG]


def test_oeffnen_bleibt_bei_fehler_ruhig(monkeypatch):
    import webbrowser

    def kaputt(url):
        raise OSError("kein Browser")

    monkeypatch.setattr(webbrowser, "open", kaputt)
    assert gemeinschaft.oeffnen() is False


def test_nova_kennt_den_discord_server_im_systemprompt(tmp_path):
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    prompt = build_system_prompt(cfg, mem)
    assert gemeinschaft.DISCORD_EINLADUNG in prompt
    assert "GEMEINSCHAFT (Discord)" in prompt
    mem.close()
