"""Nemotron (NVIDIA) und Gemini gingen "generell nicht" (Owner-Meldung 12.12.2026). Ursachen und Abhilfe:

1. Gemini lehnt JEDE Anfrage ab, wenn ein Werkzeug ein Objekt ohne feste Felder hat (400 "should be non-empty
   for OBJECT type") - Nova schickt immer alle Werkzeuge. Jetzt: freie Objekte als JSON-Text (beim Ausfuehren
   wieder Objekt), parameterlose Werkzeuge ohne leeres Schema.
2. NVIDIA NIM (Nemotron Super 49B v1.5) lehnt Assistenten-Nachrichten mit Werkzeugaufruf und content=""
   ab (400) - ab dem ersten Werkzeug im Gespraech scheiterte jede Anfrage. Jetzt: content=null.
3. Im Protokoll stand nur "Error code: [entfernt: Geheimnis]" - der Filter hielt "code: 404" fuer ein
   Geheimnis. Jetzt bleibt der Fehlercode lesbar.
4. 404/400 bekommen eine verstaendliche Meldung, Stoerungen nennen den Fehlercode."""
import json
from types import SimpleNamespace

from assistant.config import load_config
from assistant.geheimnisse import verschleiere
from assistant.memory import Memory
from assistant.permissions import PermissionManager
from assistant.providers.gemini_provider import GeminiProvider
from assistant.providers.nvidia_provider import NvidiaProvider
from assistant.schluessel import classify
from assistant.tools import ToolContext, build_registry
from assistant.tools.base import Tool, ToolRegistry
from tests._fakes import DSClient, ds_text_chunk, ds_toolcall_chunk, ds_usage_chunk


def _ctx(tmp_path, aktiv):
    cfg = load_config(tmp_path)
    cfg.provider.aktiv = aktiv
    pm = PermissionManager(cfg.permissions, tmp_path, confirm_fn=lambda m, r: True)
    return cfg, ToolContext(permissions=pm, memory=Memory(tmp_path / "m.sqlite3"))


# -- 3) Protokoll-Filter -------------------------------------------------------------------------
def test_fehlercodes_bleiben_lesbar_geheimnisse_nicht():
    assert verschleiere("Error code: 404") == "Error code: 404"
    assert verschleiere("Gemini-Fehler: Error code: 400 - {'x': 1}") == "Gemini-Fehler: Error code: 400 - {'x': 1}"
    assert verschleiere("Status code: 503") == "Status code: 503"
    assert "123456" not in verschleiere("Dein Code: 123456")
    assert "hunter22" not in verschleiere("Passwort: hunter22")
    doppelt = verschleiere("api_key=sk-abc123def456ghi789jkl")
    assert "sk-abc" not in doppelt and doppelt.count("Geheimnis") == 1        # kein "[...] Geheimnis...]"-Rest


# -- 1) Gemini: Werkzeug-Schemas ------------------------------------------------------------------
def _leere_objekte(schema, wurzel=True):
    if isinstance(schema, dict):
        if schema.get("type") == "object" and not schema.get("properties") and not wurzel:
            return 1
        return sum(_leere_objekte(v, False) for v in schema.values())
    if isinstance(schema, list):
        return sum(_leere_objekte(v, False) for v in schema)
    return 0


def test_gemini_bekommt_keine_leeren_objekte(tmp_path):
    cfg, ctx = _ctx(tmp_path, "gemini")
    prov = GeminiProvider(cfg, "SYSTEM", build_registry(include_computer=True, include_agents=True), ctx,
                          client=DSClient([]))
    specs = prov._werkzeuge()
    for spec in specs:
        fn = spec["function"]
        if "parameters" in fn:
            assert fn["parameters"].get("properties"), fn["name"]           # nie ein leeres Parameter-Objekt
            assert _leere_objekte(fn["parameters"]) == 0, fn["name"]
            assert "additionalProperties" not in json.dumps(fn["parameters"])
    namen = {s["function"]["name"]: s["function"] for s in specs}
    assert "parameters" not in namen["system_info"]                         # parameterlos: gar kein Schema
    assert namen["app_anpassen"]["parameters"]["properties"]["farben"]["type"] == "string"


class _Farben(Tool):
    name = "farben_setzen"
    description = "Test"
    input_schema = {"type": "object", "properties": {
        "farben": {"type": "object", "additionalProperties": {"type": "string"}, "description": "Name -> Farbe"},
        "spuren": {"type": "array", "items": {"type": "object", "properties": {
            "schlagzeug": {"type": "object", "description": "frei"}}}},
        "titel": {"type": "string"}}}
    gesehen: list = []

    def run(self, ctx, farben=None, spuren=None, titel=""):
        _Farben.gesehen.append((farben, spuren, titel))
        return "ok"


def test_gemini_freie_objekte_kommen_als_objekt_beim_werkzeug_an(tmp_path):
    cfg, ctx = _ctx(tmp_path, "gemini")
    reg = ToolRegistry()
    reg.register(_Farben())
    argumente = json.dumps({"farben": json.dumps({"bg": "#000"}), "titel": "x",
                            "spuren": [{"schlagzeug": json.dumps({"kick": "x---"})}]})
    client = DSClient([[ds_toolcall_chunk(0, tid="g1", name="farben_setzen", args_fragment=argumente),
                        ds_usage_chunk()],
                       [ds_text_chunk("Fertig."), ds_usage_chunk()]])
    prov = GeminiProvider(cfg, "SYSTEM", reg, ctx, client=client)
    _Farben.gesehen.clear()
    assert "Fertig." in prov.respond("Setz Farben")
    assert _Farben.gesehen == [({"bg": "#000"}, [{"schlagzeug": {"kick": "x---"}}], "x")]
    gesendet = client.chat.completions.last_kwargs["tools"][0]["function"]["parameters"]["properties"]
    assert gesendet["farben"]["type"] == "string" and "JSON" in gesendet["farben"]["description"]


# -- 2) NVIDIA: leerer Text bei Werkzeugaufruf -----------------------------------------------------
def test_nvidia_schickt_null_statt_leerem_text(tmp_path):
    cfg, ctx = _ctx(tmp_path, "nvidia")
    client = DSClient([[ds_text_chunk("Alles klar."), ds_usage_chunk()]])
    prov = NvidiaProvider(cfg, "SYSTEM", build_registry(), ctx, client=client)
    prov.messages += [
        {"role": "user", "content": "Wie spaet?"},
        {"role": "assistant", "content": "", "tool_calls": [
            {"id": "n1", "type": "function", "function": {"name": "datum_rechnen", "arguments": "{}"}}]},
        {"role": "tool", "tool_call_id": "n1", "content": "12:00"},
        {"role": "assistant", "content": "Es ist zwoelf."},
    ]
    prov.respond("Danke")
    gesendet = client.chat.completions.requests[-1]
    mit_werkzeug = [m for m in gesendet if m.get("tool_calls")]
    assert mit_werkzeug and mit_werkzeug[0]["content"] is None
    assert [m for m in gesendet if m["role"] == "assistant" and not m.get("tool_calls")][0]["content"] == "Es ist zwoelf."
    assert prov.messages[2]["content"] == ""                      # gespeicherter Verlauf bleibt unveraendert


# -- 4) Verstaendliche Meldungen -----------------------------------------------------------------
def _fehler(status, text=""):
    exc = Exception(f"Error code: {status}" + (f" - {text}" if text else ""))
    exc.status_code = status
    return exc


def test_meldungen_nennen_ursache_und_code():
    art, text = classify(_fehler(404), "nvidia")
    assert art == "model" and "404" in text and "Modell" in text
    art, text = classify(_fehler(400, "{'error': 'should be non-empty for OBJECT type'}"), "gemini")
    assert art == "request" and "400" in text and "OBJECT" in text
    art, text = classify(_fehler(500), "gemini")
    assert art == "server" and "500" in text and "anderes Gehirn" in text
    assert classify(_fehler(401), "nvidia")[0] == "invalid"           # unveraendert
    assert classify(_fehler(410), "nvidia")[0] == "forbidden"
    assert classify(SimpleNamespace(), "deepseek")[0] == "other"
