"""API-Schluessel einrichten - direkt im Chat (App und Terminal).

Fuegt dein Mensch einen Schluessel in den Chat ein ("sk-..." fuer DeepSeek,
"sk-ant-..." fuer Claude, "AQ..." bzw. "AIza..." fuer Gemini, "sk-proj-..." fuer OpenAI),
wird er NIE an die KI geschickt, sondern:
  1. erkannt (welches Gehirn?),
  2. kurz ausprobiert (stimmt er? ist Guthaben da?),
  3. in .env gespeichert und das passende Gehirn eingeschaltet.
Ausserdem: verstaendliche Meldungen, wenn ein Schluessel spaeter nicht mehr geht.
Ollama (kostenlos, auf deinem PC) braucht keinen Schluessel - dort wird nur geprueft, ob
Ollama laeuft, bevor es eingeschaltet wird.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from .config import save_env_value, save_setting, toml_string

PROVIDERS = {
    "deepseek": {
        "name": "DeepSeek",
        "env": "DEEPSEEK_API_KEY",
        "info": "sehr guenstig, gut fuer jeden Tag",
        "url": "https://platform.deepseek.com/api_keys",
        "prefix": "sk-",
    },
    "claude": {
        "name": "Claude (Anthropic)",
        "env": "ANTHROPIC_API_KEY",
        "info": "sehr stark, teurer",
        "url": "https://console.anthropic.com/settings/keys",
        "prefix": "sk-ant-",
    },
    "gemini": {
        "name": "Gemini (Google)",
        "env": "GEMINI_API_KEY",
        "info": "stark und schnell, kostenloser Einstieg moeglich",
        "url": "https://aistudio.google.com/apikey",
        "prefix": "AIza",
    },
    "openai": {
        "name": "ChatGPT (OpenAI)",
        "env": "OPENAI_API_KEY",
        "info": "die GPT-Modelle von OpenAI",
        "url": "https://platform.openai.com/api-keys",
        "prefix": "sk-proj-",
    },
    "abliteration": {
        "name": "Abliteration AI",
        "env": "ABLITERATION_API_KEY",
        "info": "unzensiert, OpenAI-kompatibel",
        "url": "https://abliteration.ai",
        "prefix": "ak_",
    },
    "venice": {
        "name": "Venice AI",
        "env": "VENICE_API_KEY",
        "info": "unzensiert, sieht Bilder, nutzt Werkzeuge",
        "url": "https://venice.ai/settings/api",
        "prefix": "",  # kein festes Praefix -> Anbieter in der App/beim /gehirn ausdruecklich waehlen
    },
    "nanogpt": {
        "name": "NanoGPT",
        "env": "NANOGPT_API_KEY",
        "info": "unzensiert, sieht Bilder, Zahlung per Google Pay oder Karte (kein Krypto-Zwang)",
        "url": "https://nano-gpt.com/api",
        "prefix": "",  # kein festes Praefix -> Anbieter ausdruecklich waehlen
    },
    "openrouter": {
        "name": "OpenRouter",
        "env": "OPENROUTER_API_KEY",
        "info": "ein Schluessel, hunderte Modelle; Gratis-Modelle begrenzt nach Anfragen/Tag",
        "url": "https://openrouter.ai/keys",
        "prefix": "sk-or-",
    },
    "groq": {
        "name": "Groq",
        "env": "GROQ_API_KEY",
        "info": "gratis und sehr schnell; nutzt Werkzeuge (OpenAI-kompatibel)",
        "url": "https://console.groq.com/keys",
        "prefix": "gsk_",
    },
    "mammouth": {
        "name": "Mammouth AI",
        "env": "MAMMOUTH_API_KEY",
        "info": "ein Schluessel, viele Modelle (Claude, GPT, Gemini, DeepSeek, Grok, Kimi, Mistral, Qwen ...)",
        "url": "https://mammouth.ai/app/account/settings/api",
        "prefix": "",  # kein festes Praefix -> Anbieter ausdruecklich waehlen (wie Venice/NanoGPT)
    },
    "grok": {
        "name": "Grok (xAI)",
        "env": "XAI_API_KEY",
        "info": "die Grok-Modelle von xAI (OpenAI-kompatibel); Schluessel beginnt mit „xai-“",
        "url": "https://console.x.ai",
        "prefix": "xai-",
    },
    "nvidia": {
        "name": "NVIDIA (Nemotron)",
        "env": "NVIDIA_API_KEY",
        "info": "NVIDIAs Nemotron-Modelle (OpenAI-kompatibel), gratis Stufe; Schluessel beginnt mit „nvapi-“",
        "url": "https://build.nvidia.com",
        "prefix": "nvapi-",
    },
    "ionos": {
        "name": "IONOS",
        "env": "IONOS_API_KEY",
        "info": "IONOS AI Model Hub: offene Modelle (gpt-oss, Llama, Mistral ...), Zugang per Token",
        "url": "https://docs.ionos.com/cloud/ai/ai-model-hub",
        "prefix": "",  # IONOS-Token (JWT) hat kein kurzes festes Praefix -> Anbieter ausdruecklich waehlen
    },
    "ollama": {
        "name": "Ollama (kostenlos, auf deinem PC)",
        "env": "",
        "info": "kostenlos, laeuft auf deinem PC \u2013 ohne Schluessel, ohne Internet",
        "url": "https://ollama.com/download",
        "prefix": "",
        "ohne_schluessel": True,
    },
    "strata": {
        "name": "Strata (kostenlos, auf deinem PC)",
        "env": "",
        "info": "lokale Inferenz-Engine \u2013 gratis, ohne Schluessel; grosse Modelle mit wenig VRAM (\u201astrata launch\u2018)",
        "url": "https://github.com/Niko1221/Strata",
        "prefix": "",
        "ohne_schluessel": True,
    },
}

_KEY = re.compile(r"(?<![A-Za-z0-9_\-])(sk-[A-Za-z0-9_\-]{20,}|gsk_[A-Za-z0-9_\-]{20,}|xai-[A-Za-z0-9_\-]{20,}|nvapi-[A-Za-z0-9_\-]{20,}|AIza[A-Za-z0-9_\-]{30,}|AQ\.[A-Za-z0-9_\-]{20,}|ak_[A-Za-z0-9_\-]{20,})(?![A-Za-z0-9_\-])")


def find_key(text: str) -> str | None:
    """Steckt in der Nachricht ein API-Schluessel? (Der darf nie an die KI gehen.)"""
    match = _KEY.search(text or "")
    return match.group(1) if match else None


_CF_TOKEN = re.compile(r"(?<![A-Za-z0-9_\-])([A-Za-z0-9_\-]{40})(?![A-Za-z0-9_\-])")
CLOUDFLARE_HINWEIS = ("Das sieht nach einem Cloudflare-Schl\u00fcssel aus \u2013 den schicke ich nicht an die KI. "
                      "Bitte in \u201eGehirn & Schl\u00fcssel\u201c \u2192 \u201eBilder\u201c eintragen.")


def find_cloudflare_token(text: str) -> str | None:
    """Ein Cloudflare-Token (40 Zeichen, ohne festen Anfang) im Chat? Nur erkannt, wenn die
    Nachricht praktisch nur aus dem Token besteht oder Cloudflare erwaehnt - sonst zu viele
    Fehlalarme. Er geht dann NICHT an die KI."""
    text = (text or "").strip()
    match = _CF_TOKEN.search(text)
    if not match:
        return None
    token = match.group(1)
    if not (any(c.isdigit() for c in token) and any(c.isalpha() for c in token)):
        return None
    rest = text.replace(token, "").strip(" \t\r\n:=\"'`.,;")
    if not rest or "cloudflare" in text.lower() or "token" in text.lower():
        return token
    return None


def provider_for_key(key: str) -> str:
    if key.startswith(("AIza", "AQ.")):
        return "gemini"
    if key.startswith("sk-ant-"):
        return "claude"
    if key.startswith("ak_"):
        return "abliteration"
    if key.startswith("gsk_"):
        return "groq"
    if key.startswith("xai-"):
        return "grok"
    if key.startswith("nvapi-"):
        return "nvidia"
    # sk-proj-/sk-svcacct-/sk-admin- gibt es nur bei OpenAI. Ein schlichtes "sk-..." ist nicht
    # eindeutig (DeepSeek und alte OpenAI-Schluessel sehen gleich aus) -> DeepSeek als Standard.
    if key.startswith(("sk-proj-", "sk-svcacct-", "sk-admin-")):
        return "openai"
    return "deepseek"


def mask(key: str) -> str:
    return f"{key[:6]}…{key[-4:]}" if len(key) > 12 else "…"


# Generisches "sieht nach Geheimnis aus"-Muster NUR fuers Maskieren in Log/Anzeige (nicht fuers
# Abfangen von Schluesseln): ein zusammenhaengender Token aus >=32 Zeichen [A-Za-z0-9_]. Deckt
# praefixlose Geheimnisse ab (Shodan 32-Hex, ElevenLabs, generische Tokens). Bewusst grosszuegig -
# lieber ein Commit-Hash/ein langer Bezeichner gekuerzt als ein Geheimnis im Klartext. Der
# Bindestrich zaehlt bewusst als Trenner (nicht Teil des Tokens), damit durch Bindestriche
# getrennte Werte wie UUIDs ganz bleiben (jeder Teil < 32) und ein Geheimnis NACH einem Bindestrich
# trotzdem erkannt wird.
_LOG_TOKEN = re.compile(r"(?<![A-Za-z0-9_])([A-Za-z0-9_]{32,})(?![A-Za-z0-9_])")


def maskiere_alle(text: str) -> str:
    """Erkannte API-Schluessel UND generische lange Token (>=32 Zeichen) durch ihre gekuerzte Form
    ersetzen. Fuer Stellen, an denen Text gespeichert/angezeigt wird und nie ein ganzes Geheimnis
    auftauchen soll (z.B. das Aktivitaets-Protokoll). Bewusst grosszuegig - lieber ein Hash gekuerzt
    als ein Geheimnis im Klartext. NICHT fuers Abfangen von Schluesseln verwenden (dafuer find_key)."""
    text = _KEY.sub(lambda m: mask(m.group(1)), text or "")
    text = _LOG_TOKEN.sub(lambda m: mask(m.group(1)), text)
    return text


def key_of(config, provider: str) -> str | None:
    if provider == "ollama":
        return None  # kein Schluessel noetig
    if provider == "gemini":
        return config.gemini_api_key
    if provider == "openai":
        return config.openai_api_key
    if provider == "abliteration":
        return config.abliteration_api_key
    if provider == "venice":
        return config.venice_api_key
    if provider == "nanogpt":
        return config.nanogpt_api_key
    if provider == "openrouter":
        return config.openrouter_api_key
    if provider == "groq":
        return config.groq_api_key
    if provider == "mammouth":
        return config.mammouth_api_key
    if provider == "grok":
        return config.grok_api_key
    if provider == "nvidia":
        return config.nvidia_api_key
    if provider == "ionos":
        return config.ionos_api_key
    return config.deepseek_api_key if provider == "deepseek" else config.anthropic_api_key


def braucht_schluessel(provider: str) -> bool:
    return not PROVIDERS.get(provider, {}).get("ohne_schluessel", False)


def bereit(config, provider: str) -> bool:
    """Kann dieses Gehirn benutzt werden? (Schluessel da - bzw. bei Ollama: immer.)"""
    return not braucht_schluessel(provider) or bool(key_of(config, provider))


def classify(exc: Exception, provider: str) -> tuple[str, str]:
    """Fehler des Anbieters -> (Art, verstaendliche Meldung)."""
    info = PROVIDERS.get(provider, PROVIDERS["deepseek"])
    name = info["name"]
    art = getattr(exc, "art", None)
    if provider == "ollama" or art:
        return _classify_ollama(exc, art)
    status = getattr(exc, "status_code", None) or getattr(getattr(exc, "response", None), "status_code", None)
    text = str(exc).lower()
    kind_name = type(exc).__name__.lower()
    if isinstance(exc, ImportError):
        return "missing", f"Fuer {name} fehlt ein Paket ({exc}). Starte einmal start.bat, das installiert es."
    if (status == 401 or "authentication" in kind_name or "invalid api key" in text or "invalid x-api-key" in text
            or "api key not valid" in text or "api_key_invalid" in text):
        return "invalid", (f"Der {name}-Schluessel wurde abgelehnt - er ist falsch, unvollstaendig kopiert oder "
                           f"geloescht. Hol dir unter {info['url']} einen neuen und fuege ihn einfach hier ein.")
    if provider == "openai" and ("insufficient_quota" in text or "exceeded your current quota" in text):
        return "balance", ("Der Schluessel stimmt, aber dein OpenAI-Guthaben ist aufgebraucht. Lade auf "
                           "platform.openai.com unter \u201eBilling\u201c etwas auf - dann geht es sofort weiter.")
    if provider == "openai" and ("model_not_found" in text or (status == 404 and "model" in text)):
        return "model", ("Das eingestellte OpenAI-Modell gibt es nicht (vielleicht abgeschaltet). Waehle ein "
                         "anderes - z.B. /modell openai 5.2.")
    if status == 402 or "insufficient balance" in text or "credit balance" in text:
        where = {"deepseek": "platform.deepseek.com unter \u201eTop up\u201c",
                 "gemini": "aistudio.google.com unter \u201eBilling\u201c",
                 "openai": "platform.openai.com unter \u201eBilling\u201c",
                 "abliteration": "abliteration.ai (Guthaben aufladen)",
                 "venice": "venice.ai (Guthaben/VCU aufladen)",
                 "nanogpt": "nano-gpt.com (Guthaben per Karte oder Krypto aufladen)",
                 "openrouter": "openrouter.ai (Gratis-Modelle begrenzt; 10 $ einmalig = mehr Anfragen/Tag)",
                 "groq": "console.groq.com (Gratis-Stufe; fuer mehr die Developer-Stufe)",
                 "mammouth": "mammouth.ai unter \u201eAPI\u201c (Credits aufladen)",
                 "grok": "console.x.ai (xAI-Guthaben aufladen)",
                 "nvidia": "build.nvidia.com (die Gratis-Stufe ist nach Anfragen begrenzt)",
                 "ionos": "cloud.ionos.com (AI Model Hub)"}.get(
            provider, "console.anthropic.com unter \u201eBilling\u201c")
        return "balance", (f"Der Schluessel stimmt, aber dein {name}-Guthaben ist leer. Lade auf {where} "
                           "etwas auf - dann geht es sofort weiter.")
    if provider == "gemini" and ("location is not supported" in text or "user location" in text):
        return "forbidden", "Gemini ist in deinem Land (oder ueber deine Verbindung) leider nicht verfuegbar."
    if status == 410 and ("end of life" in text or "no longer available" in text or "deprecated" in text):
        return "model", (f"{name} hat das eingestellte Modell abgeschaltet (Fehler 410). Waehle unter "
                         "\u201eGehirn\u201c ein anderes Modell - der Schluessel selbst stimmt.")
    if provider == "nvidia" and status == 410:
        return "forbidden", (
            "NVIDIA meldet 410 (Gone): Dein Konto darf die oeffentlichen API-Endpunkte gerade nicht "
            "nutzen - oder dieses Modell wurde abgeschaltet. Hol dir auf build.nvidia.com einen frischen "
            "API-Schluessel und schalte fuer deine Organisation die „Public API Endpoints“ frei; "
            "sonst waehle ein anderes Modell (z.B. /modell nvidia lightning). Der Schluessel selbst "
            "scheint zu stimmen.")
    if status == 403 or "permission" in kind_name:
        return "forbidden", f"{name} erlaubt diesem Schluessel das nicht (gesperrt oder nicht freigeschaltet)."
    if provider == "gemini" and (status == 429 or "resource_exhausted" in text or "quota" in text):
        return "busy", ("Gemini: Das Kontingent ist gerade aufgebraucht (beim kostenlosen Zugang gibt es "
                        "Grenzen pro Minute und pro Tag). Kurz warten - oder unter aistudio.google.com die "
                        "Abrechnung einrichten. Der Schluessel scheint zu stimmen.")
    if status == 429 or "ratelimit" in kind_name:
        return "busy", f"{name} ist gerade ausgelastet (zu viele Anfragen). Der Schluessel scheint zu stimmen."
    if status == 404 or "model_not_found" in text or "model not found" in text:
        return "model", (f"{name} kennt das eingestellte Modell nicht (mehr) - Fehler 404. Waehle unter "
                         "\u201eGehirn\u201c ein anderes Modell; der Schluessel selbst scheint zu stimmen.")
    if status in (400, 422):
        return "request", (f"{name} hat die Anfrage abgelehnt (Fehler {status}). Das liegt meist an einer "
                           f"Einstellung oder an Nova selbst, nicht an dir. Genauer: {str(exc)[:200]}")
    if status and int(status) >= 500:
        return "server", (f"{name} hat gerade eine Stoerung (Fehler {status}). Versuch es in ein paar Minuten "
                          "nochmal - kommt das immer wieder, nimm vorerst ein anderes Gehirn.")
    if "connection" in kind_name or "timeout" in kind_name or "connect" in text:
        return "network", f"Keine Verbindung zu {name} - bist du mit dem Internet verbunden?"
    return "other", f"{name} meldet: {str(exc)[:240]}"


def _classify_ollama(exc: Exception, art: str | None) -> tuple[str, str]:
    from .ollama import NICHT_ERREICHBAR_KURZ

    text = str(exc)
    if art == "offline" or "connection refused" in text.lower() or "connect" in type(exc).__name__.lower():
        # OllamaFehler "offline" nennt schon die eingestellte Adresse; sonst lieber gar keine nennen
        return "ollama_offline", text if art == "offline" else NICHT_ERREICHBAR_KURZ
    if art == "modell_fehlt":
        return "ollama_model", text
    if art in ("keine_werkzeuge", "kein_denken"):
        return "ollama_model", text
    return "other", f"Ollama meldet: {text[:240]}"


def friendly_error(exc: Exception, provider: str) -> str | None:
    """Fuer Fehler waehrend des Chats: verstaendliche Meldung oder None (unbekannt)."""
    kind, message = classify(exc, provider)
    return None if kind == "other" else message


def test_key(config, provider: str, key: str) -> tuple[bool, str, str]:
    """Probiert den Schluessel kurz aus. -> (ok, Art, Meldung)"""
    name = PROVIDERS[provider]["name"]
    try:
        if provider == "gemini":
            from openai import OpenAI, Timeout

            client = OpenAI(api_key=key, base_url=config.gemini.base_url,
                            timeout=Timeout(25.0, connect=10.0), max_retries=0)
            client.models.list()  # kostet nichts, zeigt aber, ob der Schluessel stimmt
        elif provider == "openai":
            from openai import OpenAI, Timeout

            client = OpenAI(api_key=key, base_url=config.openai.base_url,
                            timeout=Timeout(25.0, connect=10.0), max_retries=0)
            client.models.list()  # kostet nichts, zeigt aber, ob der Schluessel stimmt
        elif provider == "deepseek":
            from openai import OpenAI, Timeout

            client = OpenAI(api_key=key, base_url=config.deepseek.base_url,
                            timeout=Timeout(25.0, connect=10.0), max_retries=0)
            # 1 Token Antwort: kostet praktisch nichts, zeigt aber auch leeres Guthaben
            client.chat.completions.create(model=config.deepseek.model, max_tokens=1,
                                           messages=[{"role": "user", "content": "Hi"}],
                                           extra_body={"thinking": {"type": "disabled"}})
        elif provider == "abliteration":
            from openai import OpenAI, Timeout

            client = OpenAI(api_key=key, base_url=config.abliteration.base_url,
                            timeout=Timeout(25.0, connect=10.0), max_retries=0)
            # 1 Token: zeigt, ob Schluessel und Guthaben passen (models.list gibt es evtl. nicht)
            client.chat.completions.create(model=config.abliteration.model, max_tokens=1,
                                           messages=[{"role": "user", "content": "Hi"}])
        elif provider == "venice":
            from openai import OpenAI, Timeout

            client = OpenAI(api_key=key, base_url=config.venice.base_url,
                            timeout=Timeout(25.0, connect=10.0), max_retries=0)
            client.chat.completions.create(model=config.venice.model, max_tokens=1,
                                           messages=[{"role": "user", "content": "Hi"}],
                                           extra_body={"venice_parameters": {"include_venice_system_prompt": False}})
        elif provider == "nanogpt":
            from openai import OpenAI, Timeout

            client = OpenAI(api_key=key, base_url=config.nanogpt.base_url,
                            timeout=Timeout(25.0, connect=10.0), max_retries=0)
            client.chat.completions.create(model=config.nanogpt.model, max_tokens=1,
                                           messages=[{"role": "user", "content": "Hi"}])
        elif provider == "openrouter":
            from openai import OpenAI, Timeout

            client = OpenAI(api_key=key, base_url=config.openrouter.base_url,
                            timeout=Timeout(25.0, connect=10.0), max_retries=0,
                            default_headers={"X-Title": "Nova"})
            client.chat.completions.create(model=config.openrouter.model, max_tokens=1,
                                           messages=[{"role": "user", "content": "Hi"}])
        elif provider == "groq":
            from openai import OpenAI, Timeout

            client = OpenAI(api_key=key, base_url=config.groq.base_url,
                            timeout=Timeout(25.0, connect=10.0), max_retries=0)
            client.chat.completions.create(model=config.groq.model, max_tokens=1,
                                           messages=[{"role": "user", "content": "Hi"}])
        elif provider == "mammouth":
            from openai import OpenAI, Timeout

            client = OpenAI(api_key=key, base_url=config.mammouth.base_url,
                            timeout=Timeout(25.0, connect=10.0), max_retries=0)
            # 1 Token: zeigt, ob Schluessel+Guthaben passen (kein /models noetig)
            client.chat.completions.create(model=config.mammouth.model, max_tokens=1,
                                           messages=[{"role": "user", "content": "Hi"}])
        elif provider == "grok":
            from openai import OpenAI, Timeout

            client = OpenAI(api_key=key, base_url=config.grok.base_url,
                            timeout=Timeout(25.0, connect=10.0), max_retries=0)
            client.chat.completions.create(model=config.grok.model, max_tokens=1,
                                           messages=[{"role": "user", "content": "Hi"}])
        elif provider == "nvidia":
            from openai import OpenAI, Timeout

            client = OpenAI(api_key=key, base_url=config.nvidia.base_url,
                            timeout=Timeout(25.0, connect=10.0), max_retries=0)
            # Echte Chat-Anfrage (1 Token): nur so zeigt sich, ob das Konto die oeffentlichen
            # API-Endpunkte nutzen darf - /models allein meldet den 410-Fehler nicht.
            client.chat.completions.create(model=config.nvidia.model, max_tokens=1,
                                           messages=[{"role": "user", "content": "Hi"}])
        elif provider == "ionos":
            from openai import OpenAI, Timeout

            client = OpenAI(api_key=key, base_url=config.ionos.base_url,
                            timeout=Timeout(25.0, connect=10.0), max_retries=0)
            client.models.list()  # kostet nichts und haengt nicht an einer bestimmten Modell-ID
        else:
            import anthropic

            client = anthropic.Anthropic(api_key=key, timeout=anthropic.Timeout(25.0, connect=10.0), max_retries=0)
            client.models.list(limit=1)
    except Exception as exc:  # noqa: BLE001
        kind, message = classify(exc, provider)
        return kind == "busy", kind, message
    return True, "ok", f"Der {name}-Schluessel funktioniert."


def save_key(config, provider: str, key: str) -> Path:
    """Schluessel dauerhaft in .env speichern und sofort benutzen."""
    if not braucht_schluessel(provider):
        raise ValueError(f"{PROVIDERS[provider]['name']} braucht keinen Schluessel.")
    env = PROVIDERS[provider]["env"]
    path = save_env_value(config.project_root, env, key)
    os.environ[env] = key
    if provider == "deepseek":
        config.deepseek_api_key = key
    elif provider == "gemini":
        config.gemini_api_key = key
    elif provider == "openai":
        config.openai_api_key = key
    elif provider == "abliteration":
        config.abliteration_api_key = key
    elif provider == "venice":
        config.venice_api_key = key
    elif provider == "nanogpt":
        config.nanogpt_api_key = key
    elif provider == "openrouter":
        config.openrouter_api_key = key
    elif provider == "groq":
        config.groq_api_key = key
    elif provider == "mammouth":
        config.mammouth_api_key = key
    elif provider == "grok":
        config.grok_api_key = key
    elif provider == "nvidia":
        config.nvidia_api_key = key
    elif provider == "ionos":
        config.ionos_api_key = key
    else:
        config.anthropic_api_key = key
    return path


def set_provider(config, provider: str) -> None:
    if provider not in PROVIDERS:
        raise ValueError(f"Unbekanntes Gehirn '{provider}'. Moeglich: {', '.join(PROVIDERS)}")
    save_setting(config.project_root, "provider", "aktiv", toml_string(provider))
    config.provider.aktiv = provider


def setup(config, key: str | None = None, provider: str | None = None, test: bool = True,
          tester=None, http=None) -> dict:
    """Ein Schritt fuer alles: Schluessel pruefen, speichern, Gehirn umschalten.

    Gibt {"ok", "kind", "message", "provider", "changed_provider"} zurueck."""
    provider = provider or (provider_for_key(key) if key else config.active_provider)
    if provider not in PROVIDERS:
        return {"ok": False, "kind": "other", "message": f"Unbekanntes Gehirn '{provider}'.", "provider": provider}
    if provider == "ollama":
        return setup_ollama(config, pruefen=test, http=http)
    if provider == "strata":
        # Lokale Engine, kein Schluessel noetig. Nur umschalten; ob Strata laeuft, zeigt sich beim Antworten
        # (dann kommt eine freundliche "starte 'strata launch'"-Meldung).
        changed = config.active_provider != "strata"
        if changed:
            set_provider(config, "strata")
        return {"ok": True, "kind": "ok", "provider": "strata", "changed_provider": changed,
                "message": "Gespeichert: Strata ist jetzt mein Gehirn (laeuft lokal, kein Schluessel). "
                           "Falls noch nicht geschehen, starte Strata im Terminal mit 'strata launch'."}
    key = (key or "").strip() or key_of(config, provider)
    name = PROVIDERS[provider]["name"]
    if not key:
        return {"ok": False, "kind": "missing_key", "provider": provider,
                "message": f"Fuer {name} fehlt noch der Schluessel - fuege ihn einfach hier ein "
                           f"(zu bekommen unter {PROVIDERS[provider]['url']})."}
    ok, kind, message = (tester or test_key)(config, provider, key) if test else (True, "ok", "")
    if not ok:
        return {"ok": False, "kind": kind, "message": message, "provider": provider}
    save_key(config, provider, key)
    changed = provider != config.active_provider
    if changed:
        set_provider(config, provider)
    done = f"Gespeichert: {name} ist jetzt mein Gehirn (Schluessel {mask(key)})."
    if message and kind == "busy":
        done += " " + message
    return {"ok": True, "kind": kind, "message": done, "provider": provider, "changed_provider": changed}


def setup_ollama(config, pruefen: bool = True, http=None) -> dict:
    """Ollama einschalten. Erst nachsehen, ob es laeuft (pruefen=False: trotzdem einschalten).
    Ist das eingestellte Modell nicht da, aber ein anderes, wird das andere genommen."""
    from . import ollama
    from .modelle import modell_name

    name = PROVIDERS["ollama"]["name"]
    info = ollama.status(config, http=http)
    if pruefen and not info["laeuft"]:
        kind = "ollama_missing" if info.get("installiert") is False else "ollama_offline"
        message = info["fehler"] or ollama.NICHT_ERREICHBAR.format(adresse=info["adresse"])
        if kind == "ollama_missing":
            message = ("Ollama ist auf diesem PC noch nicht installiert. Lade es kostenlos herunter "
                       f"({ollama.DOWNLOAD_SEITE}), starte es und versuch es dann nochmal.")
        return {"ok": False, "kind": kind, "message": message, "provider": "ollama"}
    hinweis = ""
    namen = [m["name"] for m in info["modelle"]]
    if info["laeuft"] and not info["modell_da"]:
        ersatz = ollama.bestes_modell(ollama.Dienst(info["adresse"], http), namen) if not info["openai"] \
            else (namen[0] if namen else None)
        if ersatz:
            from .config import save_setting, toml_string

            save_setting(config.project_root, "ollama", "model", toml_string(ersatz))
            config.ollama.model = ersatz
            hinweis = f" Ich nutze {modell_name('ollama', ersatz)}, das schon auf deinem PC ist."
        else:
            hinweis = (" Es ist aber noch kein passendes Modell heruntergeladen - lade eins in \u201eGehirn & Schluessel\u201c "
                       f"herunter (empfohlen: {ollama.STANDARD_MODELL}) oder tippe /ollama laden "
                       f"{ollama.STANDARD_MODELL}.")
    elif not info["laeuft"]:
        hinweis = " Ollama laeuft gerade nicht - starte es, bevor du schreibst."
    changed = config.active_provider != "ollama"
    if changed:
        set_provider(config, "ollama")
    return {"ok": True, "kind": "ok", "provider": "ollama", "changed_provider": changed,
            "message": f"Gespeichert: {name} ist jetzt mein Gehirn - kostenlos, ohne Schluessel.{hinweis}"}


def describe(config) -> dict:
    """Fuer die Einstellungen in der App."""
    from .modelle import beschreibung, kurzbeschreibung

    return {
        "modelle": beschreibung(config),
        "aktuell": kurzbeschreibung(config),
        "provider": config.active_provider,
        "providers": [
            {"id": pid, "name": info["name"], "info": info["info"], "url": info["url"],
             "has_key": bereit(config, pid), "needs_key": braucht_schluessel(pid),
             "key_hint": mask(key_of(config, pid) or "") if key_of(config, pid)
             else "", "model": config.model_of(pid),
             "model_name": kurzbeschreibung(config, pid)}
            for pid, info in PROVIDERS.items()
        ],
        "key_missing": not config.api_key,
        "env_path": str(Path(config.project_root) / ".env"),
    }
