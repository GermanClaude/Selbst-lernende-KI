"""Tempo bei Bildschirm-Aufgaben (Owner, 12.12.2026: "Nova braucht laenger, als wenn man es alleine macht").

Gemessen am echten Verlauf: Jedes Bildschirmfoto blieb fuer immer im Verlauf (je ~300.000 Zeichen) - nach vier
Klicks gingen ueber 1 Mio. Zeichen pro Anfrage raus. Ausserdem brauchte jeder Klick zwei Runden (klicken, dann
extra fotografieren), und im System-Prompt standen ~21.000 Zeichen alter Gespraechs-Zusammenfassungen.

1. Nur das neueste Werkzeug-Bild bleibt im Verlauf; aeltere werden zu einem kurzen Text. Bilder des Menschen
   bleiben immer.
2. maus_klick liefert danach gleich ein Bildschirmfoto mit (foto=false schaltet das ab); tastatur_tippen und
   tastenkombination auf Wunsch. Das mitgelieferte Foto zaehlt fuer den Schutzschild als Fremdinhalt.
3. Gespraechs-Zusammenfassungen stehen im System-Prompt gekuerzt; 'erinnern' findet den vollen Text.
Kein echtes Modell, keine echte Maus, kein echter Bildschirm.
"""
from __future__ import annotations

import json
import struct
import zlib
from types import SimpleNamespace

from assistant.bilder import vorbereiten
from assistant.config import load_config
from assistant.memory import EPISODE_PROMPT_ZEICHEN, Memory
from assistant.permissions import PermissionManager
from assistant.providers.anthropic_provider import AnthropicProvider
from assistant.providers.anthropic_provider import alte_werkzeugbilder_entfernen as anthro_ausduennen
from assistant.providers.deepseek_provider import DeepSeekProvider
from assistant.providers.deepseek_provider import alte_werkzeugbilder_entfernen as ds_ausduennen
from assistant.tools import ToolContext, build_registry
from assistant.tools import computer as C
from assistant.tools.base import Tool, ToolOutput, ToolRegistry
from assistant.tools.memory_tools import RecallTool

from tests._fakes import (
    AnthroClient,
    DSClient,
    anthro_msg,
    ds_text_chunk,
    ds_toolcall_chunk,
    ds_usage_chunk,
    text_block,
    tool_use_block,
)


def _png(breite=4, hoehe=3, farbe=(200, 30, 30)) -> bytes:
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    roh = zlib.compress((b"\x00" + bytes(farbe) * breite) * hoehe)
    ihdr = struct.pack(">IIBBBBB", breite, hoehe, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", roh) + chunk(b"IEND", b"")


class FotoWerkzeug(Tool):
    """Wie bildschirmfoto: liefert bei jedem Aufruf ein (anderes) Bild."""

    name = "zz_foto"
    description = "Test"
    input_schema = {"type": "object", "properties": {}, "required": []}

    def __init__(self):
        self.n = 0

    def run(self, ctx):
        self.n += 1
        return ToolOutput(f"Foto {self.n}", [vorbereiten(_png(farbe=(self.n * 40, 10, 10)), f"foto{self.n}.png")])


def _setup(tmp_path):
    cfg = load_config()
    cfg.economy.aktiv = False
    mem = Memory(tmp_path / "m.sqlite3")
    pm = PermissionManager(cfg.permissions, tmp_path, confirm_fn=lambda m, r: True)
    ctx = ToolContext(permissions=pm, memory=mem, extra={"config": cfg})
    return cfg, mem, build_registry(), ctx


def _bildteile(content):
    return [p for p in (content if isinstance(content, list) else [])
            if isinstance(p, dict) and p.get("type") in ("image", "image_url")]


# ============================ 1. alte Werkzeug-Bilder ================================
def test_deepseek_schickt_nur_das_neueste_werkzeugbild(tmp_path):
    cfg, mem, reg, ctx = _setup(tmp_path)
    cfg.provider.aktiv = "deepseek"
    cfg.deepseek.model, cfg.deepseek.denken = "deepseek-flash", "aus"
    runden = [[ds_toolcall_chunk(0, tid=f"c{i}", name="zz_foto", args_fragment="{}"), ds_usage_chunk()]
              for i in range(3)] + [[ds_text_chunk("fertig"), ds_usage_chunk()]]
    prov = DeepSeekProvider(cfg, "SYSTEM", reg, ctx, client=DSClient(runden))
    prov.registry.register(FotoWerkzeug())
    prov.respond("klick dich durch")
    letzte = prov.client.chat.completions.requests[-1]
    bilder = [p for m in letzte for p in _bildteile(m.get("content"))]
    assert len(bilder) == 1 and "foto3" not in json.dumps(letzte[:-2], default=str)   # nur das neueste
    texte = json.dumps(prov.messages, default=str)
    assert texte.count("aelteres Bild nicht mehr mitgeschickt") == 2
    assert "[Bild: foto1.png]" in texte and "[Bild: foto2.png]" in texte
    assert prov.user_turns() == 1                     # Werkzeug-Bilder zaehlen weiter nicht als Nachricht
    mem.close()


def test_claude_schickt_nur_das_neueste_werkzeugbild(tmp_path):
    cfg, mem, reg, ctx = _setup(tmp_path)
    runden = [(anthro_msg([tool_use_block("zz_foto", f"t{i}", {})], stop_reason="tool_use"), [])
              for i in range(3)] + [(anthro_msg([text_block("fertig")]), [])]
    prov = AnthropicProvider(cfg, "SYSTEM", reg, ctx, client=AnthroClient(runden))
    prov.registry.register(FotoWerkzeug())
    prov.respond("klick dich durch")
    letzte = prov.client.messages.requests[-1]
    assert letzte.count('"type": "image"') == 1
    assert letzte.count("aelteres Bild nicht mehr mitgeschickt") == 2
    mem.close()


def test_bilder_vom_menschen_bleiben():
    bild = vorbereiten(_png(), "mein.png")
    mensch = {"role": "user", "content": [{"type": "text", "text": "Schau mal"},
                                          {"type": "image_url", "image_url": {"url": bild.data_url()}}]}
    # gespeichert und neu geladen: aus _ToolImages ist eine normale Liste geworden - wird trotzdem erkannt
    werkzeug = [{"role": "user", "content": [{"type": "text", "text": "Bild vom Werkzeug bildschirmfoto:"},
                                             {"type": "image_url", "image_url": {"url": bild.data_url()}}]}
                for _ in range(3)]
    verlauf = [mensch, *werkzeug]
    assert ds_ausduennen(verlauf) == 2
    assert _bildteile(mensch["content"]) and _bildteile(werkzeug[-1]["content"])
    assert not _bildteile(werkzeug[0]["content"]) and not _bildteile(werkzeug[1]["content"])
    assert ds_ausduennen(verlauf) == 0                # zweiter Lauf aendert nichts mehr


def test_claude_bilder_vom_menschen_bleiben():
    b64 = vorbereiten(_png(), "x.png").b64()
    bild = {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": b64}}
    mensch = {"role": "user", "content": [{"type": "text", "text": "Schau"}, dict(bild)]}
    werkzeug = [{"role": "user", "content": [{"type": "tool_result", "tool_use_id": f"t{i}",
                                              "content": [{"type": "text", "text": "Foto"}, dict(bild)]}]}
                for i in range(2)]
    assert anthro_ausduennen([mensch, *werkzeug]) == 1
    assert _bildteile(mensch["content"])
    assert not _bildteile(werkzeug[0]["content"][0]["content"])
    assert _bildteile(werkzeug[1]["content"][0]["content"])


# ============================ 2. Klick liefert das Foto mit ===========================
class _FakeGui:
    def __init__(self):
        self.klicks, self.fotos = [], 0

    def click(self, x, y, button="left"):
        self.klicks.append((x, y, button))

    def screenshot(self, pfad):
        self.fotos += 1
        open(pfad, "wb").write(_png(8, 6))
        return SimpleNamespace(size=(8, 6))

    def size(self):
        return (8, 6)


def _klick_welt(tmp_path, monkeypatch):
    gui = _FakeGui()
    monkeypatch.setattr(C, "_load_pyautogui", lambda: (gui, None))
    monkeypatch.setattr(C, "_WARTEN_VOR_FOTO", 0)
    from assistant import windows_steuerung as W
    monkeypatch.setattr(W, "punkt_im_eigenen_fenster", lambda *a, **k: False)
    cfg = load_config(tmp_path)
    cfg.permissions.safe_mode = False
    cfg.permissions.auto_confirm = True
    pm = PermissionManager(cfg.permissions, tmp_path, confirm_fn=lambda m, r: True)
    ctx = ToolContext(permissions=pm, extra={"config": cfg, "schild_modus": "auto", "modell_vertrauen": "hoch"})
    reg = ToolRegistry()
    reg.register(C.MouseClickTool())
    return gui, ctx, reg


def test_klick_bringt_gleich_das_neue_foto_mit(tmp_path, monkeypatch):
    gui, ctx, reg = _klick_welt(tmp_path, monkeypatch)
    out, fehler = reg.execute(ctx, "maus_klick", {"x": 5, "y": 4})
    assert not fehler and isinstance(out, ToolOutput) and len(out.bilder) == 1
    assert out.text.startswith("Geklickt bei (5, 4) [links].") and "Danach: Bildschirmfoto gespeichert" in out.text
    assert gui.klicks == [(5, 4, "left")] and gui.fotos == 1
    assert ctx.extra["schild_quellen"] == ["maus_klick"]          # Bildschirmtext = Fremdinhalt


def test_klick_ohne_foto(tmp_path, monkeypatch):
    gui, ctx, reg = _klick_welt(tmp_path, monkeypatch)
    out, fehler = reg.execute(ctx, "maus_klick", {"x": 5, "y": 4, "foto": "false"})
    assert out == "Geklickt bei (5, 4) [links]." and not fehler and gui.fotos == 0
    assert "schild_quellen" not in ctx.extra


def test_klick_bleibt_gueltig_wenn_das_foto_scheitert(tmp_path, monkeypatch):
    gui, ctx, reg = _klick_welt(tmp_path, monkeypatch)

    def kaputt(pfad):
        raise OSError("kein Bildschirm")
    gui.screenshot = kaputt
    out, fehler = reg.execute(ctx, "maus_klick", {"x": 1, "y": 2})
    assert out == "Geklickt bei (1, 2) [links]." and not fehler and gui.klicks == [(1, 2, "left")]


def test_tippen_und_tasten_kennen_die_foto_option():
    assert "foto" in C.TypeTextTool.input_schema["properties"]
    assert "foto" in C.HotkeyTool.input_schema["properties"]
    assert "foto" in C.MouseClickTool.input_schema["properties"]


# ============================ 3. Gespraechs-Zusammenfassungen ==========================
def test_zusammenfassungen_im_prompt_gekuerzt_und_per_erinnern_auffindbar(tmp_path):
    mem = Memory(tmp_path / "m.sqlite3")
    lang = "Zusammenfassung: Steam-Bibliothek aufgeraeumt. " + "Viele Einzelheiten. " * 200 + "Codewort Pinguin42 am Ende."
    mem.add_episode(lang)
    block = mem.context_block()
    zeile = next(z for z in block.splitlines() if z.startswith("  - Zusammenfassung"))
    assert len(zeile) <= EPISODE_PROMPT_ZEICHEN + 10 and "Pinguin42" not in block
    assert "erinnern" in block
    ctx = ToolContext(permissions=PermissionManager(load_config(tmp_path).permissions, tmp_path,
                                                    confirm_fn=lambda m, r: True), memory=mem)
    out = RecallTool().run(ctx, "Pinguin42")
    assert "Aus frueheren Gespraechen" in out and "Pinguin42" in out and len(out) < 1500
    assert RecallTool().run(ctx, "gibtsnicht123") == "Nichts zu 'gibtsnicht123' gefunden."
    mem.close()
