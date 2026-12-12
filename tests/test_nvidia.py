"""NVIDIA NIM (Nemotron) als Gehirn: OpenAI-kompatibel (Muster wie Groq/Grok). Netzfreie Teile:
Config/Modelle/Provider-Auswahl/Schluessel/Setup. Modell-ID ist frei (NVIDIA aendert den Katalog oft)."""
import types

from assistant import modelle
from assistant.config import DEFAULT_NVIDIA_MODEL, NVIDIA_BASE_URL, load_config
from assistant.permissions import PermissionManager
from assistant.providers import build_provider
from assistant.providers.nvidia_provider import NvidiaProvider
from assistant.tools import ToolContext, ToolRegistry


def _ctx(cfg, tmp_path):
    pm = PermissionManager(cfg.permissions, tmp_path, confirm_fn=lambda m, r=None: True)
    return ToolContext(permissions=pm, memory=None, extra={"config": cfg})


def test_config_und_props(tmp_path):
    cfg = load_config(tmp_path)
    assert cfg.nvidia.model == DEFAULT_NVIDIA_MODEL
    assert cfg.nvidia.base_url == NVIDIA_BASE_URL
    assert cfg.model_of("nvidia") == DEFAULT_NVIDIA_MODEL
    cfg.provider.aktiv = "nvidia"
    cfg.nvidia_api_key = "nvapi-testschluessel"
    assert cfg.api_key == "nvapi-testschluessel"      # eigener Schluessel (kein Platzhalter)
    assert len(cfg.prices.for_provider("nvidia")) == 3   # Gratis-Stufe: Preise duerfen 0 sein


def test_modelle_und_namen():
    assert "nvidia" in modelle.MODELLE and modelle.MODELLE["nvidia"]
    assert modelle.MODELLE["nvidia"][0]["id"] == DEFAULT_NVIDIA_MODEL
    assert "nvidia" in modelle.DENKTIEFEN
    assert modelle._GEHIRN_NAME.get("nvidia") == "NVIDIA (Nemotron)"
    assert "nvidia" in modelle._EIGENE_MODELLE_OK


def test_freie_modell_id():
    # NVIDIA aendert den Katalog oft - jede eingegebene ID bleibt erhalten (auch kuenftige Namen).
    m = types.SimpleNamespace(model="nvidia/nemotron-5-ultra", base_url="https://integrate.api.nvidia.com/v1",
                              max_tokens=8192, temperature=0.7, denken="aus")
    modelle.normalisiere_nvidia(m)
    assert m.model == "nvidia/nemotron-5-ultra"
    m2 = types.SimpleNamespace(model="", base_url="kaputt", max_tokens="x", temperature="y", denken="an")
    modelle.normalisiere_nvidia(m2)
    assert m2.model == DEFAULT_NVIDIA_MODEL and m2.base_url == NVIDIA_BASE_URL and m2.denken == "aus"


def test_build_provider(tmp_path):
    cfg = load_config(tmp_path)
    cfg.provider.aktiv = "nvidia"
    prov = build_provider(cfg, "sys", ToolRegistry(), _ctx(cfg, tmp_path))
    assert isinstance(prov, NvidiaProvider)
    assert prov.name == "nvidia" and "NVIDIA" in prov.label


def test_schluessel_erkennung():
    from assistant.schluessel import find_key, provider_for_key

    assert provider_for_key("nvapi-abcDEF1234567890xyz") == "nvidia"
    assert find_key("mein key nvapi-abcDEF1234567890xyzlang") == "nvapi-abcDEF1234567890xyzlang"


def test_410_wird_verstaendlich_erklaert():
    # NVIDIA gibt 410 (Gone) zurueck, wenn das Konto die oeffentlichen Endpunkte nicht nutzen darf
    # (oder das Modell abgeschaltet wurde). Statt "Error code: 410" soll Nova sagen, was zu tun ist.
    from assistant import schluessel

    class Fehler(Exception):
        def __init__(self, msg, status):
            super().__init__(msg)
            self.status_code = status

    art, text = schluessel.classify(Fehler("Error code: 410", 410), "nvidia")
    assert art == "forbidden"
    assert "410" in text and "build.nvidia.com" in text
    # und als Chat-Meldung sichtbar (nicht None = nicht der kryptische Rohtext)
    assert schluessel.friendly_error(Fehler("Error code: 410", 410), "nvidia") is not None


def test_schluessel_und_setup(tmp_path):
    import os

    from assistant.schluessel import PROVIDERS, braucht_schluessel, describe, key_of, save_key

    assert "nvidia" in PROVIDERS and braucht_schluessel("nvidia") is True
    cfg = load_config(tmp_path)
    assert key_of(cfg, "nvidia") in (None, "")
    try:
        save_key(cfg, "nvidia", "nvapi-mykey1234567890")   # schreibt auch os.environ[NVIDIA_API_KEY]
        assert cfg.nvidia_api_key == "nvapi-mykey1234567890" and key_of(cfg, "nvidia") == "nvapi-mykey1234567890"
        ids = {p["id"]: p for p in describe(cfg)["providers"]}
        assert "nvidia" in ids and ids["nvidia"]["needs_key"] is True
    finally:
        os.environ.pop("NVIDIA_API_KEY", None)    # globale Umgebung fuer andere Tests sauber halten
        os.environ.pop("NVIDIA_NIM_API_KEY", None)


def test_abgeschaltete_nvidia_modelle_werden_umgestellt():
    """NVIDIA hat Nemotron Super 49B v1.5 (26.08.2026) und Nemotron 3 Super 120B (03.10.2026) abgeschaltet -
    danach nur noch Fehler 410. Alte Einstellungen landen automatisch beim Nachfolger."""
    for alt in ("nvidia/llama-3.3-nemotron-super-49b-v1.5", "nvidia/nemotron-3-super-120b-a12b"):
        m = types.SimpleNamespace(model=alt, base_url="https://integrate.api.nvidia.com/v1", max_tokens=8192,
                                  temperature=0.7, denken="aus")
        modelle.normalisiere_nvidia(m)
        assert m.model == DEFAULT_NVIDIA_MODEL == "nvidia/nemotron-3.5-super-vl-120b-a12b"
    assert all(e["id"] not in modelle.ALTE_NVIDIA_NAMEN for e in modelle.MODELLE["nvidia"])


def test_abgeschaltetes_modell_bekommt_klare_meldung():
    from assistant.schluessel import classify

    exc = Exception("Error code: 410 - {'detail': \"The model 'x' has reached its end of life\"}")
    exc.status_code = 410
    art, text = classify(exc, "gemini")
    assert art == "model" and "abgeschaltet" in text and "410" in text
