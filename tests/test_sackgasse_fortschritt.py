"""Loop-Erkennung ohne Fehlalarm bei Klick-Aufgaben (Owner 12.12.2026: "denkt bei Vorgaengen, die sich in
Ansaetzen wiederholen, es sei ein Loop, und beendet die Nachricht - auch im AFK-Modus").

Befund: Jedes Bildschirmfoto hat denselben Text (fester Pfad) - verglichen wurde nur der Text. Schon das
2. Foto galt als "im Kreis", das 8. beendete die Antwort. Jetzt: Bilder zaehlen mit, Fortschritt setzt
zurueck, ein echter Kreis wird nur GESPERRT (Antwort laeuft weiter), Notbremse erst bei NOTBREMSE gesperrten
Versuchen hintereinander. Fake-Clients, kein Netz.
"""
import json

from assistant.bilder import Bild
from assistant.config import load_config
from assistant.memory import Memory
from assistant.permissions import PermissionManager
from assistant.providers.anthropic_provider import AnthropicProvider
from assistant.providers.deepseek_provider import DeepSeekProvider
from assistant.sackgasse import ABBRUCH, LESE_SPERRE, NOTBREMSE, Sackgasse, ergebnis_marke
from assistant.tools import ToolContext, build_registry
from assistant.tools.base import ToolOutput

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

TEXT = "Bildschirmfoto gespeichert: C:\\ws\\bildschirmfoto.png"


def _foto(inhalt: bytes) -> ToolOutput:
    return ToolOutput(TEXT, [Bild("bildschirmfoto.png", "image/png", inhalt)])


# ----- Fingerabdruck -----------------------------------------------------------------
def test_gleicher_text_anderes_bild_ist_anderes_ergebnis():
    assert ergebnis_marke(_foto(b"A")) != ergebnis_marke(_foto(b"B"))
    assert ergebnis_marke(_foto(b"A")) == ergebnis_marke(_foto(b"A"))
    assert ergebnis_marke(_foto(b"A")) != ergebnis_marke(TEXT)


def test_viele_fotos_vom_sich_aendernden_bildschirm_sind_kein_loop():
    s = Sackgasse()
    for i in range(40):
        assert s.beobachte("bildschirmfoto", {}, _foto(f"bild{i}".encode())) is None
    assert not s.notizen and not s.gesperrt and not s.abbruch


def test_gleiches_foto_zweimal_ist_weiter_ein_hinweis():
    s = Sackgasse()
    s.beobachte("bildschirmfoto", {}, _foto(b"same"))
    assert s.beobachte("bildschirmfoto", {}, _foto(b"same"))     # wirklich nichts passiert


# ----- Fortschritt -------------------------------------------------------------------------
def test_fortschritt_setzt_wiederholungen_zurueck():
    s = Sackgasse()
    s.beobachte("klick", {"x": 1}, "ok")
    assert s.beobachte("klick", {"x": 1}, "ok")                  # 2. Mal ohne Fortschritt -> Hinweis
    s.beobachte("lesen", {}, "neue Seite")                       # etwas Neues passiert
    assert s.beobachte("klick", {"x": 1}, "ok") is None          # zaehlt wieder ab 1


def test_wiederkehrender_schritt_mit_fortschritt_wird_nie_gesperrt():
    # z.B. immer wieder "Dateien" anklicken, waehrend sich die Seiten dazwischen aendern.
    s = Sackgasse()
    for i in range(ABBRUCH * 3):
        s.beobachte("bildschirm_text", {"klicken": "Dateien"}, "Geklickt auf 'Dateien'")
        s.beobachte("bildschirmfoto", {}, _foto(f"seite{i}".encode()))
    assert not s.gesperrt and not s.abbruch
    assert s.sperre_pruefen("bildschirm_text", {"klicken": "Dateien"}) is None


# ----- Sperre statt Abbruch -----------------------------------------------------------------
def test_echter_kreis_wird_gesperrt_nicht_beendet():
    s = Sackgasse()
    for _ in range(ABBRUCH):
        msg = s.beobachte("w", {"a": 1}, "gleich")
    assert "KREIS-SPERRE" in msg and "hoer nicht auf" in msg.lower()
    assert s.abbruch is False
    text = s.sperre_pruefen("w", {"a": 1})
    assert text and "Nicht ausgefuehrt" in text and "Hoer NICHT auf" in text
    assert s.sperre_pruefen("w", {"a": 2}) is None               # andere Parameter: frei
    assert s.abbruch is False


def test_notbremse_erst_bei_nur_gesperrten_versuchen_hintereinander():
    s = Sackgasse()
    for _ in range(ABBRUCH):
        s.beobachte("w", {}, "gleich")
    for _ in range(NOTBREMSE - 1):
        s.sperre_pruefen("w", {})
    s.beobachte("anderes", {}, "gleich")                          # ein echter Schritt dazwischen
    assert s.gesperrt_folge == 0
    for _ in range(NOTBREMSE - 1):
        s.sperre_pruefen("w", {})
    assert s.abbruch is False
    s.sperre_pruefen("w", {})
    assert s.abbruch is True


def test_fortschritt_hebt_die_sperre_auf():
    s = Sackgasse()
    for _ in range(ABBRUCH):
        s.beobachte("w", {}, "gleich")
    assert s.sperre_pruefen("w", {})
    s.beobachte("lesen", {}, "etwas ganz Neues")
    assert s.sperre_pruefen("w", {}) is None


def test_hinweis_sagt_weitermachen():
    s = Sackgasse()
    s.beobachte("w", {}, "gleich")
    assert "beende die antwort nicht" in s.beobachte("w", {}, "gleich").lower()


def test_abgeschaltet_sperrt_nichts():
    s = Sackgasse(aktiv=False)
    for _ in range(ABBRUCH * 2):
        s.beobachte("w", {}, "gleich")
    assert s.sperre_pruefen("w", {}) is None and not s.abbruch


# ----- In der echten Werkzeug-Schleife ------------------------------------------------------
def _setup(tmp_path):
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    pm = PermissionManager(cfg.permissions, tmp_path, confirm_fn=lambda m, r: True)
    return cfg, mem, build_registry(), ToolContext(permissions=pm, memory=mem)


def _ds_erinnern(i, wort):
    return [ds_toolcall_chunk(0, tid=f"c{i}", name="erinnern", args_fragment=json.dumps({"stichwort": wort})),
            ds_usage_chunk()]


def test_deepseek_kreis_dann_anderer_schritt_antwort_laeuft_zu_ende(tmp_path):
    # ABBRUCH+2 gleiche Aufrufe (die letzten zwei gesperrt), dann etwas anderes und ein Schlusstext:
    # frueher war hier nach dem 8. Aufruf Schluss - jetzt kommt Nova bis "fertig".
    n = ABBRUCH + 2
    scripted = [_ds_erinnern(i, "immer_gleich") for i in range(n)] + [_ds_erinnern(n, "was_anderes")] + \
               [[ds_text_chunk("fertig"), ds_usage_chunk()]]
    cfg, mem, reg, ctx = _setup(tmp_path)
    try:
        cfg.provider.aktiv = "deepseek"
        prov = DeepSeekProvider(cfg, "SYSTEM", reg, ctx, client=DSClient(scripted))
        out = prov.respond("such was", sackgasse=True)
        tool = [m["content"] for m in prov.messages if m.get("role") == "tool"]
        assert "fertig" in out and "angehalten" not in out
        assert len(tool) == n + 1
        assert sum("Nicht noch einmal ausgefuehrt" in t for t in tool) == n - LESE_SPERRE      # nur die gesperrten
        assert "KREIS-SPERRE" in tool[LESE_SPERRE - 1]
        assert prov._sackgasse.abbruch is False
    finally:
        mem.close()


def test_anthropic_kreis_dann_anderer_schritt_antwort_laeuft_zu_ende(tmp_path):
    n = ABBRUCH + 2
    gleich = (anthro_msg([tool_use_block("erinnern", "t", {"stichwort": "immer_gleich"})], stop_reason="tool_use"), [])
    anders = (anthro_msg([tool_use_block("erinnern", "u", {"stichwort": "was_anderes"})], stop_reason="tool_use"), [])
    ende = (anthro_msg([text_block("fertig")], stop_reason="end_turn"), [])
    cfg, mem, reg, ctx = _setup(tmp_path)
    try:
        prov = AnthropicProvider(cfg, "SYSTEM", reg, ctx, client=AnthroClient([gleich] * n + [anders, ende]))
        out = prov.respond("such was", sackgasse=True)
        ergebnisse = [b for m in prov.messages if isinstance(m["content"], list) for b in m["content"]
                      if isinstance(b, dict) and b.get("type") == "tool_result"]
        assert "fertig" in out and prov._sackgasse.abbruch is False
        gesperrt = [b for b in ergebnisse if "Nicht noch einmal ausgefuehrt" in str(b.get("content"))]
        assert len(gesperrt) == n - LESE_SPERRE and all(b["is_error"] for b in gesperrt)
    finally:
        mem.close()
