"""Hintergrund-Modus (Wunsch AR, Stufe 1): wenn an, uebernimmt Nova NICHT die echte Maus/Tastatur.
Standard ist AUS (= bisheriges Verhalten). Nur Verhalten bei 'an' wird geprueft, ohne echte Eingaben."""
from assistant.config import load_config
from assistant.memory import Memory
from assistant.permissions import PermissionManager
from assistant.personality import build_system_prompt
from assistant.tools import ToolContext
from assistant.tools import computer as C


def _ctx(cfg, tmp_path):
    pm = PermissionManager(cfg.permissions, tmp_path, confirm_fn=lambda m, r=None: True)
    return ToolContext(permissions=pm, memory=None, extra={"config": cfg})


def test_standard_ist_aus(tmp_path):
    assert load_config(tmp_path).conversation.hintergrund_modus is False


def test_eingabe_werkzeuge_gesperrt_wenn_an(tmp_path):
    cfg = load_config(tmp_path)
    cfg.conversation.hintergrund_modus = True
    ctx = _ctx(cfg, tmp_path)
    assert C._hintergrund_aktiv(ctx) is True
    # die drei Vordergrund-Eingabe-Werkzeuge verweigern mit dem Hinweis (greift VOR jeder echten Aktion)
    assert C.MouseClickTool().run(ctx, 10, 20) == C._HINTERGRUND_HINWEIS
    assert C.TypeTextTool().run(ctx, "hallo") == C._HINTERGRUND_HINWEIS
    assert C.HotkeyTool().run(ctx, ["ctrl", "s"]) == C._HINTERGRUND_HINWEIS


def test_aus_lassen_blockt_nicht(tmp_path):
    cfg = load_config(tmp_path)   # Standard: aus
    ctx = _ctx(cfg, tmp_path)
    assert C._hintergrund_aktiv(ctx) is False


def test_hintergrund_aktiv_robust():
    class Ohne:
        extra = {}
    assert C._hintergrund_aktiv(Ohne()) is False   # ohne config sicher False, kein Absturz


def test_prompt_block_nur_wenn_an(tmp_path):
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    try:
        assert "HINTERGRUND-MODUS IST AN" not in build_system_prompt(cfg, mem)
        cfg.conversation.hintergrund_modus = True
        assert "HINTERGRUND-MODUS IST AN" in build_system_prompt(cfg, mem)
    finally:
        mem.close()
