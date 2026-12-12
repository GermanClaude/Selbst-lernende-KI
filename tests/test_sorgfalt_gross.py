"""Selbstpruefung und Auftrags-Mappe nur bei grossen Aufgaben (Owner-Wunsch 12.12.2026, "Ja, weglassen").

Frueher standen beide als feste Bloecke im System-Prompt - dann hat Nova auch bei kleinen Aufgaben
Mappen angelegt und doppelt geprueft. Jetzt kommt EIN kurzer Hinweis an eine Werkzeug-Ausgabe, erst
wenn eine Antwort viele Werkzeugschritte braucht - und nur im Hauptgespraech (nicht bei Agenten).
Alles mit Fake-Clients, kein Netz, nichts am echten System.
"""
from assistant import sorgfalt
from assistant.brain import Brain
from assistant.config import load_config
from assistant.memory import Memory
from assistant.permissions import PermissionManager
from assistant.personality import build_system_prompt
from assistant.providers.anthropic_provider import AnthropicProvider
from assistant.providers.deepseek_provider import DeepSeekProvider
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

_MARKE = "[Hinweis: Das ist eine groessere Aufgabe"


def _setup(tmp_path):
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    pm = PermissionManager(cfg.permissions, tmp_path, confirm_fn=lambda m, r: True)
    ctx = ToolContext(permissions=pm, memory=mem)
    return cfg, mem, build_registry(), ctx


def _ds_runden(n):
    return [[ds_toolcall_chunk(0, tid=f"c{i}", name="system_info", args_fragment="{}"), ds_usage_chunk()]
            for i in range(n)] + [[ds_text_chunk("fertig"), ds_usage_chunk()]]


def _ds_provider(tmp_path, n):
    cfg, mem, reg, ctx = _setup(tmp_path)
    cfg.provider.aktiv = "deepseek"
    return DeepSeekProvider(cfg, "SYSTEM", reg, ctx, client=DSClient(_ds_runden(n))), cfg, mem, reg, ctx


def _ds_tool_texte(prov):
    return [m["content"] for m in prov.messages if m.get("role") == "tool"]


# ----- System-Prompt ---------------------------------------------------------
def test_bloecke_stehen_nicht_mehr_im_system_prompt(tmp_path):
    cfg = load_config(tmp_path)
    mem = Memory(tmp_path / "m.sqlite3")
    try:
        cfg.conversation.selbstpruefung = True
        cfg.conversation.auftrags_mappe = True
        prompt = build_system_prompt(cfg, mem)
        assert "SELBSTPRUEFUNG IST AN" not in prompt
        assert "AUFTRAGS-MAPPE IST AN" not in prompt
        assert "auftrag-<kurzname>" not in prompt
    finally:
        mem.close()


# ----- Hinweis-Text ----------------------------------------------------------
def test_hinweis_folgt_den_schaltern(tmp_path):
    cfg = load_config(tmp_path)
    cfg.conversation.selbstpruefung = True
    cfg.conversation.auftrags_mappe = True
    beide = sorgfalt.hinweis_text(cfg)
    assert beide.startswith("\n\n" + _MARKE) and beide.endswith("]")
    assert "Auftrags-Mappe" in beide and "Selbstpruefung" in beide

    cfg.conversation.auftrags_mappe = False
    nur_pruefung = sorgfalt.hinweis_text(cfg)
    assert "Selbstpruefung" in nur_pruefung and "Auftrags-Mappe" not in nur_pruefung

    cfg.conversation.selbstpruefung = False
    cfg.conversation.auftrags_mappe = True
    nur_mappe = sorgfalt.hinweis_text(cfg)
    assert "Auftrags-Mappe" in nur_mappe and "Selbstpruefung" not in nur_mappe

    cfg.conversation.auftrags_mappe = False
    assert sorgfalt.hinweis_text(cfg) == ""


def test_mappe_nicht_fuer_reine_bedienaufgaben():
    class _Conv:
        auftrags_mappe = True
        selbstpruefung = False

    class _Cfg:
        conversation = _Conv()

    assert "Bedien-Aufgaben" in sorgfalt.hinweis_text(_Cfg())


def test_hinweis_ist_ascii():
    class _Conv:
        auftrags_mappe = True
        selbstpruefung = True

    class _Cfg:
        conversation = _Conv()

    sorgfalt.hinweis_text(_Cfg()).encode("ascii")


# ----- Zaehler -----------------------------------------------------------------
def test_erst_ab_der_schwelle_und_nur_einmal():
    s = sorgfalt.Sorgfalt("HINWEIS", ab=3)
    assert s.beobachte() is None
    assert s.beobachte() is None
    assert s.beobachte() == "HINWEIS"
    s.erledigt()
    assert all(s.beobachte() is None for _ in range(20))


def test_nicht_angekommen_wird_beim_naechsten_mal_nachgeholt():
    s = sorgfalt.Sorgfalt("HINWEIS", ab=2)
    s.beobachte()
    assert s.beobachte() == "HINWEIS"      # nicht erledigt() gemeldet -> kommt nochmal
    assert s.beobachte() == "HINWEIS"


def test_ohne_text_nie_ein_hinweis():
    s = sorgfalt.Sorgfalt("", ab=1)
    assert all(s.beobachte() is None for _ in range(30))


def test_schwelle_ist_nicht_zu_klein():
    # Eine Bedien-Aufgabe mit ein paar Klicks soll schnell bleiben.
    assert sorgfalt.GROSSE_AUFGABE_AB >= 10


# ----- Anhaengen -------------------------------------------------------------
def test_anhaengen_an_text_und_an_bild_ergebnis():
    assert sorgfalt.anhaengen("ok", " X") == "ok X"
    bild = object()
    neu = sorgfalt.anhaengen(ToolOutput("Foto", [bild]), " X")
    assert isinstance(neu, ToolOutput) and neu.text == "Foto X" and neu.bilder == [bild]
    fremd = {"a": 1}
    assert sorgfalt.anhaengen(fremd, " X") is fremd


# ----- DeepSeek-Schleife -------------------------------------------------------
def test_kleine_aufgabe_bekommt_keinen_hinweis(tmp_path):
    prov, cfg, mem, *_ = _ds_provider(tmp_path, 5)
    try:
        prov.sorgfalt_aktiv = True
        prov.respond("klein", sackgasse=False)
        assert not any(_MARKE in t for t in _ds_tool_texte(prov))
    finally:
        mem.close()


def test_grosse_aufgabe_bekommt_genau_einen_hinweis(tmp_path):
    n = sorgfalt.GROSSE_AUFGABE_AB + 3
    prov, cfg, mem, *_ = _ds_provider(tmp_path, n)
    try:
        cfg.conversation.selbstpruefung = True
        cfg.conversation.auftrags_mappe = True
        prov.sorgfalt_aktiv = True
        prov.respond("gross", sackgasse=False)
        texte = _ds_tool_texte(prov)
        mit = [i for i, t in enumerate(texte) if _MARKE in t]
        assert mit == [sorgfalt.GROSSE_AUFGABE_AB - 1]
    finally:
        mem.close()


def test_schalter_aus_kein_hinweis(tmp_path):
    prov, cfg, mem, *_ = _ds_provider(tmp_path, sorgfalt.GROSSE_AUFGABE_AB + 2)
    try:
        cfg.conversation.selbstpruefung = False
        cfg.conversation.auftrags_mappe = False
        prov.sorgfalt_aktiv = True
        prov.respond("gross", sackgasse=False)
        assert not any(_MARKE in t for t in _ds_tool_texte(prov))
    finally:
        mem.close()


def test_agenten_und_nebenspuren_ohne_hinweis(tmp_path):
    # sorgfalt_aktiv ist standardmaessig aus - nur das Hauptgespraech schaltet es ein.
    prov, cfg, mem, *_ = _ds_provider(tmp_path, sorgfalt.GROSSE_AUFGABE_AB + 2)
    try:
        assert prov.sorgfalt_aktiv is False
        prov.respond("agent", sackgasse=False)
        assert not any(_MARKE in t for t in _ds_tool_texte(prov))
    finally:
        mem.close()


def test_brain_schaltet_es_fuers_hauptgespraech_ein(tmp_path):
    prov, cfg, mem, reg, ctx = _ds_provider(tmp_path, sorgfalt.GROSSE_AUFGABE_AB + 1)
    try:
        cfg.conversation.selbstpruefung = True
        cfg.conversation.auftrags_mappe = True
        cfg.conversation.automatisch_weiter = 0
        cfg.conversation.sackgasse = False   # sonst stoppt die Notbremse den gleichen Fake-Aufruf
        Brain(cfg, mem, reg, ctx, provider=prov).respond("gross")
        assert prov.sorgfalt_aktiv is True
        assert sum(_MARKE in t for t in _ds_tool_texte(prov)) == 1
    finally:
        mem.close()


# ----- Anthropic-Schleife --------------------------------------------------------
def test_anthropic_grosse_aufgabe_genau_ein_hinweis(tmp_path):
    cfg, mem, reg, ctx = _setup(tmp_path)
    try:
        cfg.conversation.selbstpruefung = True
        cfg.conversation.auftrags_mappe = False
        n = sorgfalt.GROSSE_AUFGABE_AB + 2
        turns = [(anthro_msg([tool_use_block("system_info", f"t{i}", {})], stop_reason="tool_use"), [])
                 for i in range(n)] + [(anthro_msg([text_block("fertig")]), [])]
        prov = AnthropicProvider(cfg, "SYSTEM", reg, ctx, client=AnthroClient(turns))
        prov.sorgfalt_aktiv = True
        prov.respond("gross", sackgasse=False)
        inhalte = [str(b.get("content")) for m in prov.messages if isinstance(m["content"], list)
                   for b in m["content"] if isinstance(b, dict) and b.get("type") == "tool_result"]
        assert len(inhalte) == n
        assert sum(_MARKE in t for t in inhalte) == 1
        assert _MARKE in inhalte[sorgfalt.GROSSE_AUFGABE_AB - 1]
    finally:
        mem.close()
