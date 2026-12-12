"""Welches Modell denkt - und wie gruendlich? (Auswahl in App und Terminal)

Pro Gehirn gibt es mehrere Modelle (stark/langsam bis schnell/guenstig) und eine
Denk-Tiefe. Mehr Denk-Tiefe = bessere Antworten bei schweren Aufgaben, aber laenger
warten und mehr Kosten. Fuer Alltagsfragen reicht "schnell" oder "ausgewogen".

Gespeichert wird in config/settings.toml:
  [claude]   model = "claude-opus-5-5"   effort = "medium"   (low|medium|high|xhigh|max)
  [deepseek] model = "deepseek-flash"    denken = "aus"      (aus|low|high|max)
  [gemini]   model = "gemini-3.8-flash"  denken = "low"      (low|medium|high)
  [openai]   model = "gpt-5.2"           denken = "aus"      (aus|low|medium|high)
  [ollama]   model = "qwen3.5:4b"        denken = "aus"      (aus|an)  - jedes Ollama-Modell
"""
from __future__ import annotations

import os
import re
from datetime import datetime, timezone

from .config import save_setting, toml_string

# Preise in US-Dollar pro 1 Mio. Token: (Input, Cache-Treffer, Output).
CLAUDE_MODELLE = [
    {"id": "claude-opus-5-5", "name": "Claude Opus 5.5", "kurz": "opus",
     "info": "sehr stark und gruendlich - der Standard", "tempo": "mittel",
     "preis": (4.0, 0.2, 20.0), "sieht_bilder": True},
    {"id": "claude-sonnet-5-5", "name": "Claude Sonnet 5.5", "kurz": "sonnet",
     "info": "schnell und stark - gut fuer jeden Tag", "tempo": "schnell",
     "preis": (2.0, 0.2, 10.0), "sieht_bilder": True},
    {"id": "claude-haiku-5-5", "name": "Claude Haiku 5.5", "kurz": "haiku",
     "info": "blitzschnell und sehr guenstig - fuer einfache Sachen", "tempo": "sehr schnell",
     "preis": (0.1, 0.01, 0.5), "preis_lang": (0.5, 0.05, 2.5), "lang_ab": 100_000,
     "sieht_bilder": True},
    {"id": "claude-fable-5-1", "name": "Claude Fable 5.1", "kurz": "fable",
     "info": "das staerkste Claude - fuer sehr schwere Aufgaben, langsamer und teurer",
     "tempo": "langsam", "preis": (10.0, 0.25, 50.0), "sieht_bilder": True},
]

# DeepSeek: tagsueber (Spitzenzeit) doppelt so teuer wie sonst.
DEEPSEEK_MODELLE = [
    {"id": "deepseek-flash", "name": "DeepSeek V4.1 Flash", "kurz": "flash",
     "info": "V4.1 - schnell und extrem guenstig, sieht Bilder und kann nachdenken - der Standard",
     "tempo": "schnell", "preis": (0.15, 0.003, 0.6), "preis_spitze": (0.3, 0.006, 1.2), "sieht_bilder": True,
     "aliase": ["v4.1 flash", "4.1 flash", "deepseek 4.1 flash", "deepseek-v4.1-flash", "deepseek-v4-1-flash",
                "v4.1-flash", "4.1-flash"]},
    {"id": "deepseek-v4-pro", "name": "DeepSeek V4 Pro", "kurz": "pro",
     "info": "staerker bei schweren Aufgaben, etwas langsamer und teurer", "tempo": "mittel",
     "preis": (0.66, 0.022, 1.98), "preis_spitze": (1.32, 0.044, 3.96), "sieht_bilder": False},
]

# Google Gemini (OpenAI-kompatibel). Alle sehen Bilder. "preis_neu": (ab Datum, neuer Preis) -
# Google hat Preiserhoehungen angekuendigt (Stand 13.11.2026).
GEMINI_MODELLE = [
    {"id": "gemini-3.8-flash", "name": "Gemini 3.8 Flash", "kurz": "flash",
     "info": "schnell und guenstig - der Standard, mit kostenlosem Einstieg", "tempo": "schnell",
     "preis": (0.75, 0.075, 3.75), "preis_neu": ("2027-01-01", (1.5, 0.15, 7.5)), "sieht_bilder": True},
    {"id": "gemini-3.5-flash-lite", "name": "Gemini 3.5 Flash-Lite", "kurz": "lite",
     "info": "blitzschnell und am guenstigsten - fuer einfache Sachen", "tempo": "sehr schnell",
     "preis": (0.3, 0.03, 2.5), "sieht_bilder": True},
    {"id": "gemini-4-hydrogen", "name": "Gemini 4 Hydrogen", "kurz": "hydrogen",
     "info": "Gemini 4, auf Tempo getrimmt - stark und flott", "tempo": "schnell",
     "preis": (1.5, 0.075, 7.5), "sieht_bilder": True},
    {"id": "gemini-4-argon", "name": "Gemini 4 Argon", "kurz": "argon",
     "info": "sehr stark, schneller als Carbon", "tempo": "mittel",
     "preis": (2.0, 0.1, 10.0), "preis_neu": ("2026-12-01", (4.0, 0.2, 20.0)), "sieht_bilder": True},
    {"id": "gemini-4-carbon", "name": "Gemini 4 Carbon", "kurz": "carbon",
     "info": "das staerkste Gemini - fuer sehr schwere Aufgaben, langsamer und teurer", "tempo": "langsam",
     "preis": (2.0, 0.1, 10.0), "preis_neu": ("2026-12-01", (4.0, 0.2, 20.0)), "sieht_bilder": True},
]

# OpenAI / ChatGPT (gleiche OpenAI-Bibliothek, eigene Adresse). Alle sehen Bilder.
# "denkt": kann ueber Chat Completions gleichzeitig nachdenken UND Werkzeuge nutzen. Die neuesten
# Flaggschiffe (gpt-6.2-astra ...) koennen das nur ueber die Responses-API - die nutzt Nova nicht,
# darum sind sie hier nicht dabei. gpt-6-sol/luna nutzen Werkzeuge nur ohne Nachdenken (denkt=False).
OPENAI_MODELLE = [
    {"id": "gpt-5.2", "name": "GPT-5.2", "kurz": "5.2",
     "info": "stark, denkt nach und nutzt Werkzeuge - der Standard", "tempo": "mittel",
     "preis": (1.75, 0.175, 14.0), "sieht_bilder": True, "denkt": True},
    {"id": "gpt-6-sol", "name": "GPT-6 Sol", "kurz": "sol",
     "info": "GPT-6, schnell und ausgewogen (bei Werkzeug-Nutzung ohne tiefes Nachdenken)", "tempo": "schnell",
     "preis": (2.0, 0.2, 10.0), "sieht_bilder": True, "denkt": False},
    {"id": "gpt-6-luna", "name": "GPT-6 Luna", "kurz": "luna",
     "info": "GPT-6, am guenstigsten - fuer einfache Sachen", "tempo": "sehr schnell",
     "preis": (0.1, 0.01, 0.5), "sieht_bilder": True, "denkt": False},
]

# Abliteration AI: unzensiert, OpenAI-kompatibel. Veroeffentlicht nur ein Modell; Preis nicht
# bekannt (Prepaid-Guthaben) - Schaetzung. Stand 21.11.2026, regelmaessig pruefen.
ABLITERATION_MODELLE = [
    {"id": "abliterated-model", "name": "Abliterated", "kurz": "ablit",
     "info": "unzensiertes Modell ueber abliteration.ai - antwortet ohne die ueblichen Filter",
     "tempo": "mittel", "preis": (1.0, 0.1, 3.0), "sieht_bilder": False, "denkt": False},
]

# Venice AI: unzensiert, OpenAI-kompatibel, sieht Bilder UND nutzt Werkzeuge. Venice wechselt Modelle
# oft - die App liest die Faehigkeiten notfalls live von /models. Stand 23.11.2026, regelmaessig pruefen.
VENICE_MODELLE = [
    {"id": "venice-uncensored-1-2", "name": "Venice Uncensored 1.2", "kurz": "venice",
     "info": "am staerksten unzensiert, sieht Bilder, nutzt Werkzeuge - der Standard", "tempo": "mittel",
     "preis": (0.20, 0.02, 0.90), "sieht_bilder": True, "denkt": False},
    {"id": "gemma-4-uncensored", "name": "Gemma 4 Uncensored", "kurz": "gemma",
     "info": "unzensiert und am guenstigsten", "tempo": "schnell",
     "preis": (0.1625, 0.016, 0.50), "sieht_bilder": True, "denkt": False},
    {"id": "deepseek-v4-1-flash-uncensored", "name": "DeepSeek V4.1 Flash Uncensored", "kurz": "dsflash",
     "info": "unzensiert, sehr grosser Kontext (1 Mio.)", "tempo": "mittel",
     "preis": (0.33, 0.033, 1.32), "sieht_bilder": True, "denkt": False},
]

# NanoGPT: unzensierte Modelle, OpenAI-kompatibel, sieht Bilder, nutzt Werkzeuge. Zahlung auch per
# Karte (Stripe) - kein Krypto-Zwang. Modell-IDs enthalten "/". Preis je Modell unterschiedlich
# (siehe nano-gpt.com/models) - Schaetzung. Stand 23.11.2026, regelmaessig pruefen.
NANOGPT_MODELLE = [
    {"id": "z-ai/glm-5.3-uncensored", "name": "GLM 5.3 Uncensored", "kurz": "glm",
     "info": "unzensiert, sieht Bilder, nutzt Werkzeuge - der Standard", "tempo": "mittel",
     "preis": (0.5, 0.05, 1.5), "sieht_bilder": True, "denkt": False},
    {"id": "z-ai/glm-5.3-flash-uncensored", "name": "GLM 5.3 Flash Uncensored", "kurz": "glmflash",
     "info": "unzensiert und schneller/guenstiger", "tempo": "schnell",
     "preis": (0.3, 0.03, 0.9), "sieht_bilder": True, "denkt": False},
    {"id": "abliteration-ai/abliterated-model-large-v2", "name": "Abliterated Large v2", "kurz": "ablit2",
     "info": "grosses unzensiertes Modell (ueber NanoGPT)", "tempo": "mittel",
     "preis": (1.0, 0.1, 3.0), "sieht_bilder": True, "denkt": False},
]

# OpenRouter: ein Schluessel -> hunderte Modelle (OpenAI-kompatibel). Gratis-Modelle (":free") sind
# nach ANFRAGEN begrenzt (50/Tag, 1000/Tag nach einmaligem 10-$-Kauf), nicht nach Token. Modell-IDs
# mit "/". Jede erreichbare ID ist erlaubt - Liste nur Vorschlag. Stand 2026, regelmaessig pruefen.
OPENROUTER_MODELLE = [
    {"id": "deepseek/deepseek-chat-v3-0324:free", "name": "DeepSeek V3 (gratis)", "kurz": "ordeepseek",
     "info": "gratis ueber OpenRouter, nutzt Werkzeuge - der Standard", "tempo": "mittel",
     "preis": (0.0, 0.0, 0.0), "sieht_bilder": False, "denkt": False},
    {"id": "meta-llama/llama-3.3-70b-instruct:free", "name": "Llama 3.3 70B (gratis)", "kurz": "orllama",
     "info": "gratis ueber OpenRouter", "tempo": "mittel",
     "preis": (0.0, 0.0, 0.0), "sieht_bilder": False, "denkt": False},
    # Inkling 2 Mini von Thinking Machines: offene Gewichte, kein eigener Anbieter-Endpunkt (Zugang nur ueber
    # Tinker/Playground oder Fremd-Hoster). Hier ueber OpenRouter nutzbar (Slug geprueft am 03.12.2026),
    # grosser Kontext, sieht Bilder. Lokal selbst betreiben geht ueber Strata (siehe STRATA_MODELLE).
    {"id": "thinkingmachines/inkling-2-mini", "name": "Inkling 2 Mini (Thinking Machines)", "kurz": "orinkling",
     "info": "offenes Modell von Thinking Machines ueber OpenRouter, grosser Kontext, sieht Bilder", "tempo": "mittel",
     "preis": (0.1, 0.1, 0.4), "sieht_bilder": True, "denkt": False},
]

# Groq: gratis und sehr schnell (OpenAI-kompatibel). Werkzeugfaehige Modelle. Jede erreichbare ID ist erlaubt.
GROQ_MODELLE = [
    {"id": "llama-3.3-70b-versatile", "name": "Llama 3.3 70B (Groq, gratis)", "kurz": "groqllama",
     "info": "gratis ueber Groq, sehr schnell, nutzt Werkzeuge - der Standard", "tempo": "sehr schnell",
     "preis": (0.0, 0.0, 0.0), "sieht_bilder": False, "denkt": False},
    {"id": "openai/gpt-oss-120b", "name": "GPT-OSS 120B (Groq, gratis)", "kurz": "groqoss",
     "info": "gratis ueber Groq, gross und schnell", "tempo": "sehr schnell",
     "preis": (0.0, 0.0, 0.0), "sieht_bilder": False, "denkt": False},
    {"id": "llama-3.1-8b-instant", "name": "Llama 3.1 8B (Groq, blitzschnell)", "kurz": "groqinstant",
     "info": "gratis ueber Groq, extrem schnell fuer einfache Aufgaben", "tempo": "sehr schnell",
     "preis": (0.0, 0.0, 0.0), "sieht_bilder": False, "denkt": False},
]

# Mammouth AI: EIN Schluessel, viele Modelle (OpenAI-kompatibler Aggregator). Hier eine Auswahl - jede von
# Mammouth unterstuetzte ID ist erlaubt (siehe model-explorer.mammouth.ai). "mammouth-recommended" waehlt
# selbst. Preise = Obergrenze (input, cache, output in USD/1M).
MAMMOUTH_MODELLE = [
    {"id": "mammouth-recommended", "name": "Mammouth empfohlen (waehlt selbst)", "kurz": "mammouth",
     "info": "Mammouth sucht automatisch ein gutes, guenstiges Modell - der Standard", "tempo": "schnell",
     "preis": (0.1, 0.1, 0.5), "sieht_bilder": True, "denkt": False},
    {"id": "claude-sonnet-5-5", "name": "Claude Sonnet 5.5 (Mammouth)", "kurz": "mamsonnet",
     "info": "starker Allrounder, sieht Bilder", "tempo": "schnell",
     "preis": (2.0, 2.0, 10.0), "sieht_bilder": True, "denkt": False},
    {"id": "claude-opus-5-5", "name": "Claude Opus 5.5 (Mammouth)", "kurz": "mamopus",
     "info": "sehr stark und gruendlich, sieht Bilder", "tempo": "normal",
     "preis": (4.0, 4.0, 20.0), "sieht_bilder": True, "denkt": False},
    {"id": "gpt-6.2-astra", "name": "GPT-6.2 Astra (Mammouth)", "kurz": "mamgpt",
     "info": "starkes OpenAI-Flaggschiff, sieht Bilder", "tempo": "normal",
     "preis": (8.0, 8.0, 40.0), "sieht_bilder": True, "denkt": False},
    {"id": "gpt-6-luna", "name": "GPT-6 Luna (Mammouth)", "kurz": "mamluna",
     "info": "guenstiges OpenAI-Modell, sieht Bilder", "tempo": "schnell",
     "preis": (0.1, 0.1, 0.5), "sieht_bilder": True, "denkt": False},
    {"id": "gemini-4-carbon", "name": "Gemini 4 Carbon (Mammouth)", "kurz": "mamgemini",
     "info": "starkes Google-Modell, sieht Bilder", "tempo": "schnell",
     "preis": (4.0, 4.0, 20.0), "sieht_bilder": True, "denkt": False},
    {"id": "deepseek-v4.1-flash", "name": "DeepSeek V4.1 Flash (Mammouth)", "kurz": "mamdeepseek",
     "info": "guenstig und schnell", "tempo": "schnell",
     "preis": (0.22, 0.22, 0.66), "sieht_bilder": False, "denkt": False},
    {"id": "grok-4.7", "name": "Grok 4.7 (Mammouth)", "kurz": "mamgrok",
     "info": "xAI-Modell", "tempo": "schnell",
     "preis": (2.0, 2.0, 6.0), "sieht_bilder": False, "denkt": False},
    {"id": "kimi-k3", "name": "Kimi K3 (Mammouth)", "kurz": "mamkimi",
     "info": "Moonshot-Modell, langer Kontext", "tempo": "normal",
     "preis": (3.0, 3.0, 15.0), "sieht_bilder": False, "denkt": False},
    {"id": "mistral-large-4", "name": "Mistral Large 4 (Mammouth)", "kurz": "mammistral",
     "info": "starkes Mistral-Modell", "tempo": "schnell",
     "preis": (1.36, 1.36, 4.18), "sieht_bilder": False, "denkt": False},
    {"id": "qwen3.8-2.4t-a95b", "name": "Qwen 3.8 (Mammouth)", "kurz": "mamqwen",
     "info": "grosses Qwen-Modell", "tempo": "normal",
     "preis": (2.0, 2.0, 6.0), "sieht_bilder": False, "denkt": False},
    {"id": "glm-5.3", "name": "GLM 5.3 (Mammouth)", "kurz": "mamglm",
     "info": "Zhipu-Modell", "tempo": "schnell",
     "preis": (1.4, 1.4, 4.4), "sieht_bilder": False, "denkt": False},
]

# Grok (xAI): OpenAI-kompatibel, Adresse https://api.x.ai/v1. xAI benennt Modelle oft um - die Namen hier
# sind der Stand Ende 2026; alte Namen (z.B. grok-4) leiten automatisch auf das aktuelle Modell um. Jede per
# Schluessel erreichbare ID ist erlaubt - gib notfalls die genaue ID von docs.x.ai ein. Preise grob geschaetzt.
GROK_MODELLE = [
    {"id": "grok-4.7", "name": "Grok 4.7 (xAI, Flaggschiff)", "kurz": "grok",
     "info": "das staerkste Grok-Modell von xAI - der Standard", "tempo": "schnell",
     "preis": (3.0, 0.75, 15.0), "sieht_bilder": False, "denkt": False},
    {"id": "grok-4.6", "name": "Grok 4.6 (xAI)", "kurz": "grok46",
     "info": "stark und etwas guenstiger als das Flaggschiff", "tempo": "schnell",
     "preis": (2.0, 0.5, 10.0), "sieht_bilder": False, "denkt": False},
    {"id": "grok-4.3", "name": "Grok 4.3 (xAI, guenstig)", "kurz": "grok43",
     "info": "guenstig und schnell, fuer viele Anfragen", "tempo": "sehr schnell",
     "preis": (0.2, 0.05, 0.5), "sieht_bilder": False, "denkt": False},
]

# NVIDIA NIM (build.nvidia.com): OpenAI-kompatibel, Adresse https://integrate.api.nvidia.com/v1. NVIDIAs
# eigene Nemotron-Reihe (werkzeugfaehig). NVIDIA schaltet Modelle ab (Fehler 410 "end of life") - Stand
# 12.12.2026, beide mit Novas Werkzeugen echt geprueft. Jede per Schluessel erreichbare ID ist erlaubt.
# Gratis-Stufe (nach Anfragen begrenzt), darum Preise 0.
NVIDIA_MODELLE = [
    {"id": "nvidia/nemotron-3.5-super-vl-120b-a12b", "name": "Nemotron 3.5 Super 120B (NVIDIA)", "kurz": "nemotron",
     "info": "NVIDIAs grosses, werkzeugstarkes Nemotron - stark bei Logik/Code, gratis Stufe - der Standard",
     "tempo": "schnell", "preis": (0.0, 0.0, 0.0), "sieht_bilder": False, "denkt": False},
    {"id": "nvidia/nemotron-3.5-lightning-30b-a3b", "name": "Nemotron 3.5 Lightning 30B (NVIDIA)", "kurz": "lightning",
     "info": "kleineres, sehr flottes Nemotron fuer schnelle Antworten mit Werkzeugen", "tempo": "sehr schnell",
     "preis": (0.0, 0.0, 0.0), "sieht_bilder": False, "denkt": False},
]
# Von NVIDIA abgeschaltete Modelle (Fehler 410) -> Nachfolger; wird beim Laden der Einstellungen umgestellt.
ALTE_NVIDIA_NAMEN = {
    "nvidia/llama-3.3-nemotron-super-49b-v1.5": "nvidia/nemotron-3.5-super-vl-120b-a12b",   # Ende 26.08.2026
    "nvidia/nemotron-3-super-120b-a12b": "nvidia/nemotron-3.5-super-vl-120b-a12b",          # Ende 03.10.2026
}

# IONOS AI Model Hub: OpenAI-kompatibel, Adresse https://openai.inference.de-txl.ionos.com/v1. Offene Modelle
# (gpt-oss, Llama, Mistral, Qwen ...); jede per Token erreichbare ID ist erlaubt. Preise grob geschaetzt.
IONOS_MODELLE = [
    {"id": "openai/gpt-oss-120b", "name": "GPT-OSS 120B (IONOS)", "kurz": "ionososs",
     "info": "starkes offenes Modell mit grossem Kontext, werkzeugfaehig - der Standard", "tempo": "schnell",
     "preis": (0.15, 0.0, 0.65), "sieht_bilder": False, "denkt": False},
    {"id": "meta-llama/Llama-3.3-70B-Instruct", "name": "Llama 3.3 70B (IONOS)", "kurz": "ionosllama",
     "info": "vielseitiges Meta-Modell, guenstig", "tempo": "schnell",
     "preis": (0.10, 0.0, 0.40), "sieht_bilder": False, "denkt": False},
]

# Strata: lokale Inferenz-Engine (OpenAI-kompatibel), GRATIS, kein Schluessel. Modell-IDs = Namen der
# geladenen Modelle; jede erreichbare ID ist erlaubt. Standard: qwen3.8-flash-next.
STRATA_MODELLE = [
    {"id": "qwen3.8-flash-next", "name": "Qwen3.8 Flash-Next (Strata, lokal)", "kurz": "strataqwen",
     "info": "grosses MoE-Modell, laeuft dank Experten-Streaming mit wenig VRAM - der Standard",
     "tempo": "je nach PC", "preis": (0.0, 0.0, 0.0), "sieht_bilder": True, "denkt": False},
    {"id": "inkling-2-mini", "name": "Inkling 2 Mini (Strata, lokal)", "kurz": "stratainkling",
     "info": "kleineres, schnelles lokales Modell", "tempo": "je nach PC",
     "preis": (0.0, 0.0, 0.0), "sieht_bilder": False, "denkt": False},
    {"id": "hy4-flash", "name": "Tencent Hy4-Flash (Strata, lokal)", "kurz": "stratahy4",
     "info": "schnelles lokales Modell von Tencent", "tempo": "je nach PC",
     "preis": (0.0, 0.0, 0.0), "sieht_bilder": False, "denkt": False},
]

# DeepSeek-Modell, das Bilder ansieht: beschreibt sie fuer Modelle ohne Augen (V4 Pro).
DEEPSEEK_SEHMODELL = "deepseek-flash"

# Ollama: kostenlos auf deinem PC. Hier nur die Empfehlungen - waehlen laesst sich jedes
# heruntergeladene Modell (siehe assistant/ollama.py).
def _ollama_modelle() -> list[dict]:
    from .ollama import EMPFOHLEN

    return [{"id": m["id"], "name": m["name"], "kurz": m["kurz"], "info": m["info"],
             "tempo": "je nach PC", "preis": (0.0, 0.0, 0.0), "sieht_bilder": m["sieht_bilder"],
             "groesse": m["groesse"]} for m in EMPFOHLEN]


OLLAMA_MODELLE = _ollama_modelle()

MODELLE = {"claude": CLAUDE_MODELLE, "deepseek": DEEPSEEK_MODELLE, "gemini": GEMINI_MODELLE,
           "openai": OPENAI_MODELLE, "abliteration": ABLITERATION_MODELLE, "venice": VENICE_MODELLE,
           "nanogpt": NANOGPT_MODELLE, "openrouter": OPENROUTER_MODELLE, "groq": GROQ_MODELLE,
           "mammouth": MAMMOUTH_MODELLE, "grok": GROK_MODELLE, "nvidia": NVIDIA_MODELLE,
           "ionos": IONOS_MODELLE, "strata": STRATA_MODELLE,
           "ollama": OLLAMA_MODELLE}

# Denk-Tiefen: (Wert in settings.toml, Name fuer Menschen, Erklaerung)
DENKTIEFEN = {
    "claude": [
        ("low", "schnell", "antwortet fast sofort - fuer Alltagsfragen"),
        ("medium", "ausgewogen", "denkt kurz nach - guter Mittelweg"),
        ("high", "gruendlich", "denkt laenger nach - fuer knifflige Aufgaben"),
        ("xhigh", "sehr gruendlich", "nimmt sich viel Zeit - fuer grosse Programmier-Aufgaben"),
        ("max", "maximal", "so gruendlich wie moeglich - dauert lange, kostet am meisten"),
    ],
    "deepseek": [
        ("auto", "automatisch", "antwortet bei einfachen Fragen sofort und denkt bei kniffligen Aufgaben "
                                "vorher nach - mehr Tiefe, ohne Alltagsfragen langsamer zu machen"),
        ("aus", "schnell", "antwortet sofort, ohne vorher nachzudenken"),
        ("low", "ausgewogen", "denkt kurz nach"),
        ("high", "gruendlich", "denkt laenger nach - fuer knifflige Aufgaben"),
        ("max", "maximal", "so gruendlich wie moeglich - dauert laenger"),
    ],
    "gemini": [
        ("low", "schnell", "denkt nur ganz kurz nach - fuer Alltagsfragen"),
        ("medium", "ausgewogen", "denkt etwas nach - guter Mittelweg"),
        ("high", "gruendlich", "denkt laenger nach - fuer knifflige Aufgaben"),
    ],
    "openai": [
        ("aus", "schnell", "antwortet schnell, denkt kaum nach"),
        ("low", "ausgewogen", "denkt kurz nach - guter Mittelweg"),
        ("medium", "gruendlich", "denkt laenger nach - fuer knifflige Aufgaben"),
        ("high", "sehr gruendlich", "nimmt sich viel Zeit - fuer schwere Aufgaben"),
    ],
    "ollama": [
        ("aus", "schnell", "antwortet sofort, ohne vorher nachzudenken"),
        ("an", "gruendlich", "denkt vorher nach - nur Modelle, die das koennen; dauert auf dem PC laenger"),
    ],
    "abliteration": [
        ("aus", "schnell", "antwortet direkt - dieses Modell denkt nicht extra nach"),
    ],
    "venice": [
        ("aus", "schnell", "antwortet direkt - dieses Modell denkt nicht extra nach"),
    ],
    "nanogpt": [
        ("aus", "schnell", "antwortet direkt - dieses Modell denkt nicht extra nach"),
    ],
    "openrouter": [
        ("aus", "schnell", "antwortet direkt - viele OpenRouter-Modelle denken nicht extra nach"),
    ],
    "groq": [
        ("aus", "schnell", "antwortet direkt - Groq-Modelle sind auf Tempo ausgelegt"),
    ],
    "mammouth": [
        ("aus", "schnell", "antwortet direkt - je nach gewaehltem Modell"),
    ],
    "grok": [
        ("aus", "schnell", "antwortet direkt - Grok denkt je nach Modell selbst, ohne Extra-Stufe"),
    ],
    "nvidia": [
        ("aus", "schnell", "antwortet direkt - Nemotron denkt je nach Modell selbst"),
    ],
    "ionos": [
        ("aus", "schnell", "antwortet direkt - je nach gewaehltem IONOS-Modell"),
    ],
    "strata": [
        ("aus", "schnell", "antwortet direkt - laeuft lokal, Tempo je nach PC und Modell"),
    ],
}

# Fruehere DeepSeek-Namen (am 24.07.2026 abgeschaltet) -> (neues Modell, Denk-Tiefe)
ALTE_DEEPSEEK_NAMEN = {
    "deepseek-chat": ("deepseek-flash", "aus"),
    "deepseek-reasoner": ("deepseek-flash", "high"),
    "deepseek-v4-flash": ("deepseek-flash", None),
    "deepseek-v4-flash-vision-exp": ("deepseek-flash", None),
}

_WORTE = {  # was Menschen tippen/sagen -> Stufe (je Gehirn passend uebersetzt)
    "schnell": 0, "fix": 0, "aus": 0, "kurz": 0,
    "ausgewogen": 1, "normal": 1, "mittel": 1,
    "gruendlich": 2, "grundlich": 2, "genau": 2,
    "sehr gruendlich": 3, "sehrgruendlich": 3, "sehr-gruendlich": 3,
    "maximal": 4, "max": 4, "maximum": 4,
}

_MODELL_ID = re.compile(r"^[a-z0-9][a-z0-9.\-]{2,60}$")
# Ollama-Namen duerfen mehr: "qwen3.5:4b", "hf.co/nutzer/modell:Q4_K_M"
_OLLAMA_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-/:]{0,150}$")


def modell_info(provider: str, model_id: str) -> dict | None:
    return next((m for m in MODELLE.get(provider, []) if m["id"] == model_id), None)


def sieht_bilder(provider: str, model_id: str) -> bool:
    """Kann dieses Modell Bilder ansehen? Unbekannte Claude-Modelle: ja (alle aktuellen
    koennen es), unbekannte DeepSeek-Modelle: nein (dann beschreibt DeepSeek Flash das Bild)."""
    provider = (provider or "").strip().lower()
    wanted = (model_id or "").strip().lower()
    if provider == "deepseek" and wanted in ALTE_DEEPSEEK_NAMEN:
        wanted = ALTE_DEEPSEEK_NAMEN[wanted][0]  # alte Namen laufen auf dem neuen Modell
    info = modell_info(provider, wanted)
    if info is not None:
        return bool(info.get("sieht_bilder", False))
    # Unbekannte Claude-, Gemini-, OpenAI-, Venice- und NanoGPT-Modelle: ja. Ollama: fragt der Provider selbst.
    return provider in ("claude", "gemini", "openai", "venice", "nanogpt", "openrouter")


def modell_name(provider: str, model_id: str) -> str:
    info = modell_info(provider, model_id)
    return info["name"] if info else model_id


def denktiefe_name(provider: str, wert: str) -> str:
    return next((name for w, name, _ in DENKTIEFEN.get(provider, []) if w == wert), wert)


def aktuelle_denktiefe(config, provider: str | None = None) -> str:
    provider = provider or config.active_provider
    section, level_key = _section(config, provider)
    return getattr(section, level_key)


def _section(config, provider: str):
    """(Einstellungs-Abschnitt, Name der Denk-Tiefe darin) eines Gehirns. Jedes Gehirn ausser Claude hat
    seinen eigenen Abschnitt mit 'model' und 'denken' (config.<gehirn>) - auch OpenRouter, Groq, Mammouth,
    Grok, NVIDIA, IONOS und Strata. Frueher fielen diese auf [claude] zurueck: die Anzeige zeigte dann
    'claude-opus-5-5' und eine Modell-Wahl fuer Groq ueberschrieb im laufenden Programm Claudes Modell."""
    if provider != "claude":
        section = getattr(config, provider, None)
        if section is not None and hasattr(section, "model") and hasattr(section, "denken"):
            return section, "denken"
    return config.claude, "effort"


def kurzbeschreibung(config, provider: str | None = None) -> str:
    """z.B. 'Claude Opus 5.5 - ausgewogen' (fuer Anzeige und Banner)."""
    provider = provider or config.active_provider
    model = _section(config, provider)[0].model
    return f"{modell_name(provider, model)} \u2013 {denktiefe_name(provider, aktuelle_denktiefe(config, provider))}"


def normalisiere_ollama(ollama) -> None:
    """Unsinnige Werte aus [ollama] nicht abstuerzen lassen (Adresse wird beim Benutzen geprueft)."""
    from .config import DEFAULT_OLLAMA_ADRESSE, DEFAULT_OLLAMA_MODEL

    if not isinstance(ollama.model, str) or not _OLLAMA_ID.match(ollama.model.strip()) or ".." in ollama.model:
        ollama.model = DEFAULT_OLLAMA_MODEL
    ollama.model = ollama.model.strip()
    if not isinstance(ollama.adresse, str) or not ollama.adresse.strip():
        ollama.adresse = DEFAULT_OLLAMA_ADRESSE
    if not isinstance(getattr(ollama, "token", ""), str):
        ollama.token = ""
    ollama.token = (ollama.token or "").strip()
    ollama.denken = _ollama_stufe(ollama.denken) or "aus"
    for key, default, low, high in (("kontext", 16384, 2048, 262144), ("max_tokens", 8192, 256, 131072)):
        try:
            value = int(getattr(ollama, key))
        except (TypeError, ValueError):
            value = default
        setattr(ollama, key, min(high, max(low, value)))


def _ollama_stufe(wert) -> str | None:
    if wert is True:
        return "an"
    if wert is False:
        return "aus"
    wert = str(wert or "").strip().lower().replace("\u00fc", "ue")
    if wert in ("aus", "off", "none", "nein", "false", "schnell", "low", "disabled"):
        return "aus"
    if wert in ("an", "ein", "on", "ja", "true", "medium", "high", "xhigh", "max", "gruendlich",
                "sehr gruendlich", "maximal", "ausgewogen"):
        return "an"
    return None


def ollama_denken(config, override: str | None = None) -> bool:
    """Soll das Ollama-Modell jetzt nachdenken? Im Live-Modus zaehlt Tempo ('low' = nein)."""
    if override:
        return override not in ("low", "medium") and _ollama_stufe(override) == "an"
    return (_ollama_stufe(config.ollama.denken) or "aus") == "an"


def normalisiere_claude(claude) -> None:
    """Unsinnige Werte aus settings.toml (z.B. Zahl statt Text) nicht abstuerzen lassen."""
    from .config import DEFAULT_MODEL

    if not isinstance(claude.model, str) or not _MODELL_ID.match(claude.model.strip().lower()):
        claude.model = DEFAULT_MODEL
    claude.model = claude.model.strip()
    effort = str(claude.effort or "").strip().lower()
    claude.effort = effort if effort in [w for w, _, _ in DENKTIEFEN["claude"]] else "medium"


def normalisiere_deepseek(deepseek, denken_gesetzt: bool) -> None:
    """Alte, abgeschaltete DeepSeek-Namen auf die aktuellen umstellen (nur im Speicher)."""
    from .config import DEFAULT_DEEPSEEK_MODEL

    if not isinstance(deepseek.model, str) or not _MODELL_ID.match(deepseek.model.strip().lower()):
        deepseek.model = DEFAULT_DEEPSEEK_MODEL
    deepseek.model = deepseek.model.strip()
    if not isinstance(deepseek.denken, str):
        deepseek.denken = "high" if deepseek.denken is True else "aus"
    old = deepseek.model.lower()
    if old in ALTE_DEEPSEEK_NAMEN:
        new, denken = ALTE_DEEPSEEK_NAMEN[old]
        deepseek.model = new
        if denken and not denken_gesetzt:
            deepseek.denken = denken
    deepseek.denken = _deepseek_stufe(deepseek.denken) or "aus"


def normalisiere_gemini(gemini) -> None:
    """Unsinnige Werte aus [gemini] nicht abstuerzen lassen; abgeloeste Modelle umstellen."""
    from .config import DEFAULT_GEMINI_MODEL, GEMINI_BASE_URL

    if not isinstance(gemini.model, str) or not _MODELL_ID.match(gemini.model.strip().lower()):
        gemini.model = DEFAULT_GEMINI_MODEL
    gemini.model = gemini.model.strip()
    if gemini.model.lower() in ALTE_GEMINI_NAMEN:
        gemini.model = ALTE_GEMINI_NAMEN[gemini.model.lower()]
    gemini.denken = _gemini_stufe(gemini.denken) or "low"
    if not isinstance(gemini.base_url, str) or not gemini.base_url.startswith("https://"):
        gemini.base_url = GEMINI_BASE_URL
    try:
        gemini.max_tokens = min(65536, max(2048, int(gemini.max_tokens)))
    except (TypeError, ValueError):
        gemini.max_tokens = 16384


# Abgeloeste Gemini-Modelle (Google leitet sie ab 01.12.2026 um) -> Nachfolger
ALTE_GEMINI_NAMEN = {
    "gemini-2.5-flash": "gemini-3.8-flash",
    "gemini-2.5-pro": "gemini-4-argon",
    "gemini-2.0-flash": "gemini-3.8-flash",
    "gemini-2.0-flash-lite": "gemini-3.5-flash-lite",
}


def _gemini_stufe(wert) -> str | None:
    wert = str(wert or "").strip().lower().replace("\u00fc", "ue")
    if wert in ("low", "medium", "high"):
        return wert
    return {"aus": "low", "off": "low", "none": "low", "minimal": "low", "schnell": "low", "an": "medium",
            "ausgewogen": "medium", "mittel": "medium", "gruendlich": "high", "xhigh": "high", "max": "high",
            "maximal": "high", "sehr gruendlich": "high"}.get(wert)


def gemini_denken(config, override: str | None = None) -> str:
    """Denk-Stufe fuer Gemini. Im Live-Modus (override = Claude-Stufe) zaehlt Tempo."""
    if override:
        return {"low": "low", "medium": "low", "high": "medium", "xhigh": "high", "max": "high"}.get(
            override, _gemini_stufe(override) or "low")
    return _gemini_stufe(config.gemini.denken) or "low"


def normalisiere_openai(openai) -> None:
    """Unsinnige Werte aus [openai] nicht abstuerzen lassen."""
    from .config import DEFAULT_OPENAI_MODEL, OPENAI_BASE_URL

    if not isinstance(openai.model, str) or not _MODELL_ID.match(openai.model.strip().lower()):
        openai.model = DEFAULT_OPENAI_MODEL
    openai.model = openai.model.strip()
    if openai.model.lower() in ALTE_OPENAI_NAMEN:  # abgeloeste Modelle -> Nachfolger
        openai.model = ALTE_OPENAI_NAMEN[openai.model.lower()]
    openai.denken = _openai_stufe(openai.denken) or "aus"
    if not isinstance(openai.base_url, str) or not openai.base_url.startswith("https://"):
        openai.base_url = OPENAI_BASE_URL
    try:
        openai.max_tokens = min(65536, max(2048, int(openai.max_tokens)))
    except (TypeError, ValueError):
        openai.max_tokens = 16384


def _openai_stufe(wert) -> str | None:
    wert = str(wert or "").strip().lower().replace("ü", "ue")
    if wert in ("aus", "low", "medium", "high"):
        return wert
    return {"off": "aus", "none": "aus", "nein": "aus", "schnell": "aus", "minimal": "aus", "disabled": "aus",
            "an": "low", "ein": "low", "ausgewogen": "low", "mittel": "low", "gruendlich": "medium",
            "sehr gruendlich": "high", "xhigh": "high", "max": "high", "maximal": "high"}.get(wert)


def openai_denken(config, override: str | None = None) -> str:
    """Denk-Stufe fuer OpenAI (aus|low|medium|high). Im Live-Modus zaehlt Tempo."""
    if override:
        return {"low": "aus", "medium": "aus", "high": "low", "xhigh": "medium", "max": "high"}.get(
            override, _openai_stufe(override) or "aus")
    return _openai_stufe(config.openai.denken) or "aus"


def openai_kann_denken(model_id: str) -> bool:
    """Kann dieses OpenAI-Modell ueber Chat Completions gleichzeitig nachdenken UND Werkzeuge nutzen?
    Unbekannte (eigene) Modelle: ja annehmen."""
    info = modell_info("openai", (model_id or "").strip().lower())
    return info.get("denkt", True) if info else True


def normalisiere_abliteration(ablit) -> None:
    """Unsinnige Werte aus [abliteration] nicht abstuerzen lassen."""
    from .config import ABLITERATION_BASE_URL, DEFAULT_ABLITERATION_MODEL

    if not isinstance(ablit.model, str) or not ablit.model.strip():
        ablit.model = DEFAULT_ABLITERATION_MODEL
    ablit.model = ablit.model.strip()
    ablit.denken = "aus"  # dieses Modell denkt nicht extra nach
    if not isinstance(ablit.base_url, str) or not ablit.base_url.startswith("https://"):
        ablit.base_url = ABLITERATION_BASE_URL
    try:
        ablit.max_tokens = min(65536, max(512, int(ablit.max_tokens)))
    except (TypeError, ValueError):
        ablit.max_tokens = 16384
    try:
        ablit.temperature = min(2.0, max(0.0, float(ablit.temperature)))
    except (TypeError, ValueError):
        ablit.temperature = 0.7


def normalisiere_venice(venice) -> None:
    """Unsinnige Werte aus [venice] nicht abstuerzen lassen."""
    from .config import DEFAULT_VENICE_MODEL, VENICE_BASE_URL

    if not isinstance(venice.model, str) or not venice.model.strip():
        venice.model = DEFAULT_VENICE_MODEL
    venice.model = venice.model.strip()
    venice.denken = "aus"
    if not isinstance(venice.base_url, str) or not venice.base_url.startswith("https://"):
        venice.base_url = VENICE_BASE_URL
    try:
        venice.max_tokens = min(65536, max(512, int(venice.max_tokens)))
    except (TypeError, ValueError):
        venice.max_tokens = 16384
    try:
        venice.temperature = min(2.0, max(0.0, float(venice.temperature)))
    except (TypeError, ValueError):
        venice.temperature = 0.7


def normalisiere_nanogpt(ng) -> None:
    """Unsinnige Werte aus [nanogpt] nicht abstuerzen lassen (Modell-IDs duerfen '/' enthalten)."""
    from .config import DEFAULT_NANOGPT_MODEL, NANOGPT_BASE_URL

    if not isinstance(ng.model, str) or not ng.model.strip():
        ng.model = DEFAULT_NANOGPT_MODEL
    ng.model = ng.model.strip()
    ng.denken = "aus"
    if not isinstance(ng.base_url, str) or not ng.base_url.startswith("https://"):
        ng.base_url = NANOGPT_BASE_URL
    try:
        ng.max_tokens = min(65536, max(512, int(ng.max_tokens)))
    except (TypeError, ValueError):
        ng.max_tokens = 16384
    try:
        ng.temperature = min(2.0, max(0.0, float(ng.temperature)))
    except (TypeError, ValueError):
        ng.temperature = 0.7


def _deepseek_stufe(wert) -> str | None:
    wert = str(wert or "").strip().lower()
    if wert in ("auto", "aus", "low", "high", "max"):
        return wert
    # Claude-Stufen und Synonyme sinnvoll uebersetzen (DeepSeek kennt nur low/high/max)
    return {"off": "aus", "none": "aus", "disabled": "aus", "nein": "aus", "minimal": "low",
            "medium": "high", "xhigh": "high", "ultra": "max", "an": "high", "ein": "high",
            "automatisch": "auto", "adaptiv": "auto", "adaptive": "auto"}.get(wert)


# Woran "automatisch" erkennt, dass sich Nachdenken lohnt (Deutsch + Englisch, Wortanfaenge).
_DENK_SIGNALE = re.compile(
    r"\b(warum|wieso|weshalb|begr(?:ue|ü)nd|erkl(?:ae|ä)r|vergleich|analys|bewert|strateg|konzept|"
    r"entwirf|entwurf|architektur|optimier|berechn|rechne|beweis|herleit|debug|fehlersuch|programmier|"
    r"algorithm|schritt f(?:ue|ü)r schritt|vor- und nachteil|vor und nachteil|pro und contra|"
    r"entscheid|abw(?:ae|ä)g|ursache|zusammenh(?:ae|ä)ng|recherch|plane\b|planung|"
    r"why|explain|compare|analy[sz]|evaluat|design|optimi[sz]|calculat|prove|derive|step by step|"
    r"trade-?off|research|strategy)", re.IGNORECASE)
_RECHNUNG = re.compile(r"\d\s*[*/×÷^]\s*\d|\d+\s*%|\bwurzel\b|\bintegral|\bableitung", re.IGNORECASE)
_CODE = re.compile(r"```|Traceback \(most recent call last\)|\bdef \w+\(|\bfunction \w+\(|\bclass \w+[:(]|"
                   r"\bSELECT .+ FROM\b|Exception:|Error:", re.IGNORECASE)


def denk_bedarf(text: str) -> str:
    """Fuer die Denk-Tiefe "automatisch": 'aus' | 'low' | 'high' je nach Nachricht. Bewusst sparsam:
    Gruesse, kurze Fragen und Alltagsauftraege bleiben sofort (kein Nachdenken = erstes Wort nach ~1 s);
    nur echte Denk-Aufgaben (Begruenden, Vergleichen, Planen, Rechnen, Code, lange Auftraege) bekommen
    Bedenkzeit. Reine Textregeln, kein Modellaufruf - kostet nichts und keine Zeit."""
    t = str(text or "").strip()
    n = len(t)
    if n < 12:
        return "aus"                                   # "hi", "weiter", "ok danke"
    signale = {m.group(1).lower()[:6] for m in _DENK_SIGNALE.finditer(t)}
    code = bool(_CODE.search(t))
    rechnung = bool(_RECHNUNG.search(t))
    if n > 1500 or (code and n > 600) or (len(signale) >= 3 and n > 300):
        return "high"                                  # grosser Auftrag, langer Code, viele Teilfragen
    if code or rechnung or n > 400 or len(signale) >= 2 or (signale and n >= 90):
        return "low"
    return "aus"


def deepseek_denken(config, override: str | None = None, text: str | None = None) -> str:
    """Welche Denk-Stufe DeepSeek jetzt nutzt. 'override' kommt vom Live-Modus (Claude-Stufe):
    dort zaehlt Tempo - deshalb bewusst eine Stufe schneller als sonst ('low' = gar nicht
    erst nachdenken, 'medium' = kurz). Bei "auto" entscheidet die Nachricht ('text', siehe denk_bedarf)."""
    if override:
        stufe = {"low": "aus", "medium": "low", "high": "high", "xhigh": "high", "max": "max"}.get(
            override, _deepseek_stufe(override) or config.deepseek.denken)
    else:
        stufe = _deepseek_stufe(config.deepseek.denken) or "aus"
    if stufe == "auto":
        return denk_bedarf(text or "")
    return stufe


def preise(provider: str, model_id: str, now: datetime | None = None,
           prompt_tokens: int = 0) -> tuple[float, float, float] | None:
    """(Input, Cache-Treffer, Output) in USD pro 1 Mio. Token - oder None (unbekanntes Modell).
    prompt_tokens: Groesse EINER Anfrage (Haiku kostet bei sehr langen Anfragen mehr)."""
    if provider == "ollama":
        return (0.0, 0.0, 0.0)  # laeuft auf deinem PC - kostenlos
    info = modell_info(provider, model_id)
    if not info:
        return None
    if provider == "deepseek" and _spitzenzeit(now):
        return info["preis_spitze"]
    if "preis_neu" in info:
        ab, neu = info["preis_neu"]
        heute = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).date().isoformat()
        if heute >= ab:
            return neu
    if "lang_ab" in info and prompt_tokens > info["lang_ab"]:
        return info["preis_lang"]
    return info["preis"]


def _spitzenzeit(now: datetime | None = None) -> bool:
    """DeepSeek-Spitzenzeit: Mo-Fr 01-04 und 06-10 Uhr UTC (dann doppelter Preis)."""
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    return now.weekday() < 5 and (1 <= now.hour < 4 or 6 <= now.hour < 10)


def _finde_modell(provider: str, wanted: str) -> str | None:
    wanted_raw = wanted
    wanted = (wanted or "").strip().lower()
    if not wanted:
        return None
    if provider == "deepseek" and wanted in ALTE_DEEPSEEK_NAMEN:
        return ALTE_DEEPSEEK_NAMEN[wanted][0]
    if provider == "gemini" and wanted in ALTE_GEMINI_NAMEN:
        return ALTE_GEMINI_NAMEN[wanted]
    if provider == "openai" and wanted in ALTE_OPENAI_NAMEN:
        return ALTE_OPENAI_NAMEN[wanted]
    if provider == "ollama":
        from .ollama import finde_empfohlen

        found = finde_empfohlen(wanted)
        if found:
            return found
        if fremdes_modell(wanted):
            return None  # "sonnet", "flash" ... sind keine Ollama-Modelle
        # jedes Ollama-Modell ist erlaubt (Gross-/Kleinschreibung wie eingegeben)
        raw = (wanted_raw or "").strip()
        return raw if _OLLAMA_ID.match(raw) and ".." not in raw else None
    for m in MODELLE.get(provider, []):
        names = {m["id"], m["kurz"], m["name"].lower(),
                 m["name"].lower().replace("claude ", "").replace("deepseek ", "").replace("gemini ", "")
                 .replace("gpt-6 ", "").replace("gpt ", "")}
        names |= {str(a).lower() for a in m.get("aliase", ())}
        if wanted in names or wanted.replace(" ", "-") in names:
            return m["id"]
    return None


# Abgeloeste OpenAI-Modelle -> aktueller Nachfolger (OpenAI schaltet die alten ab, siehe
# platform.openai.com/docs/deprecations; Stand 20.11.2026).
ALTE_OPENAI_NAMEN = {
    "gpt-5": "gpt-5.2", "gpt-5.1": "gpt-5.2", "gpt-5-mini": "gpt-6-luna", "gpt-5-nano": "gpt-6-luna",
    "gpt-4o": "gpt-5.2", "gpt-4.1": "gpt-5.2", "gpt-4": "gpt-5.2", "gpt-4-turbo": "gpt-5.2",
    "gpt-3.5-turbo": "gpt-6-luna", "o3": "gpt-5.2", "o4-mini": "gpt-6-luna", "chatgpt": "gpt-5.2",
}


# Diese (OpenAI-kompatiblen) Cloud-Gehirne akzeptieren jede Modell-ID, die der Schluessel erreicht.
# Claude nimmt seine vollen IDs ohnehin ueber die Liste an; Ollama hat eigene (heruntergeladene) Modelle.
def normalisiere_openrouter(orr) -> None:
    """Unsinnige Werte aus [openrouter] nicht abstuerzen lassen (Modell-IDs duerfen "/" und ":free")."""
    from .config import DEFAULT_OPENROUTER_MODEL, OPENROUTER_BASE_URL

    if not isinstance(orr.model, str) or not orr.model.strip():
        orr.model = DEFAULT_OPENROUTER_MODEL
    orr.model = orr.model.strip()
    orr.denken = "aus"
    if not isinstance(orr.base_url, str) or not orr.base_url.startswith("https://"):
        orr.base_url = OPENROUTER_BASE_URL
    try:
        orr.max_tokens = min(65536, max(512, int(orr.max_tokens)))
    except (TypeError, ValueError):
        orr.max_tokens = 16384
    try:
        orr.temperature = min(2.0, max(0.0, float(orr.temperature)))
    except (TypeError, ValueError):
        orr.temperature = 0.7


def normalisiere_groq(g) -> None:
    """Unsinnige Werte aus [groq] abfangen (Modell-IDs duerfen "/" enthalten, z.B. openai/gpt-oss-120b)."""
    from .config import DEFAULT_GROQ_MODEL, GROQ_BASE_URL

    if not isinstance(g.model, str) or not g.model.strip():
        g.model = DEFAULT_GROQ_MODEL
    g.model = g.model.strip()
    g.denken = "aus"
    if not isinstance(g.base_url, str) or not g.base_url.startswith("https://"):
        g.base_url = GROQ_BASE_URL
    try:
        g.max_tokens = min(32768, max(512, int(g.max_tokens)))
    except (TypeError, ValueError):
        g.max_tokens = 8192
    try:
        g.temperature = min(2.0, max(0.0, float(g.temperature)))
    except (TypeError, ValueError):
        g.temperature = 0.7


def normalisiere_grok(g) -> None:
    """Unsinnige Werte aus [grok] abfangen. Modell-IDs duerfen frei sein (jede per Schluessel erreichbare
    xAI-ID, z.B. 'grok-4.7', 'grok-4.3'). Adresse muss https:// sein."""
    from .config import DEFAULT_GROK_MODEL, GROK_BASE_URL

    if not isinstance(g.model, str) or not g.model.strip():
        g.model = DEFAULT_GROK_MODEL
    g.model = g.model.strip()
    g.denken = "aus"
    if not isinstance(g.base_url, str) or not g.base_url.startswith("https://"):
        g.base_url = GROK_BASE_URL
    try:
        g.max_tokens = min(32768, max(512, int(g.max_tokens)))
    except (TypeError, ValueError):
        g.max_tokens = 8192
    try:
        g.temperature = min(2.0, max(0.0, float(g.temperature)))
    except (TypeError, ValueError):
        g.temperature = 0.7


def normalisiere_nvidia(n) -> None:
    """Unsinnige Werte aus [nvidia] abfangen. Modell-IDs duerfen frei sein (jede per Schluessel erreichbare
    NVIDIA-ID, z.B. 'nvidia/nemotron-3.5-super-vl-120b-a12b'; IDs enthalten '/'). Adresse muss https:// sein.
    Von NVIDIA abgeschaltete Modelle werden auf den Nachfolger umgestellt (sonst nur Fehler 410)."""
    from .config import DEFAULT_NVIDIA_MODEL, NVIDIA_BASE_URL

    if not isinstance(n.model, str) or not n.model.strip():
        n.model = DEFAULT_NVIDIA_MODEL
    n.model = ALTE_NVIDIA_NAMEN.get(n.model.strip(), n.model.strip())
    n.denken = "aus"
    if not isinstance(n.base_url, str) or not n.base_url.startswith("https://"):
        n.base_url = NVIDIA_BASE_URL
    try:
        n.max_tokens = min(32768, max(512, int(n.max_tokens)))
    except (TypeError, ValueError):
        n.max_tokens = 8192
    try:
        n.temperature = min(2.0, max(0.0, float(n.temperature)))
    except (TypeError, ValueError):
        n.temperature = 0.7


def normalisiere_ionos(i) -> None:
    """Unsinnige Werte aus [ionos] abfangen. Modell-IDs duerfen frei sein (jede per Token erreichbare IONOS-ID,
    z.B. 'openai/gpt-oss-120b'; IDs enthalten '/'). Adresse muss https:// sein."""
    from .config import DEFAULT_IONOS_MODEL, IONOS_BASE_URL

    if not isinstance(i.model, str) or not i.model.strip():
        i.model = DEFAULT_IONOS_MODEL
    i.model = i.model.strip()
    i.denken = "aus"
    if not isinstance(i.base_url, str) or not i.base_url.startswith("https://"):
        i.base_url = IONOS_BASE_URL
    try:
        i.max_tokens = min(32768, max(512, int(i.max_tokens)))
    except (TypeError, ValueError):
        i.max_tokens = 8192
    try:
        i.temperature = min(2.0, max(0.0, float(i.temperature)))
    except (TypeError, ValueError):
        i.temperature = 0.7


def normalisiere_mammouth(m) -> None:
    """Unsinnige Werte aus [mammouth] abfangen. Modell-IDs duerfen frei sein (Aggregator - jede ID moeglich,
    z.B. 'claude-opus-5-5', 'gpt-6-luna'). Adresse muss https:// sein."""
    from .config import DEFAULT_MAMMOUTH_MODEL, MAMMOUTH_BASE_URL

    if not isinstance(m.model, str) or not m.model.strip():
        m.model = DEFAULT_MAMMOUTH_MODEL
    m.model = m.model.strip()
    m.denken = "aus"
    if not isinstance(m.base_url, str) or not m.base_url.startswith("https://"):
        m.base_url = MAMMOUTH_BASE_URL
    try:
        m.max_tokens = min(32768, max(512, int(m.max_tokens)))
    except (TypeError, ValueError):
        m.max_tokens = 8192
    try:
        m.temperature = min(2.0, max(0.0, float(m.temperature)))
    except (TypeError, ValueError):
        m.temperature = 0.7


def normalisiere_strata(s) -> None:
    """Unsinnige Werte aus [strata] abfangen. base_url darf http://127.0.0.1 sein (lokal); Modell-IDs locker
    (= Namen der geladenen Modelle)."""
    from .config import DEFAULT_STRATA_MODEL, STRATA_BASE_URL

    if not isinstance(s.model, str) or not s.model.strip():
        s.model = DEFAULT_STRATA_MODEL
    s.model = s.model.strip()
    s.denken = "aus"
    if not isinstance(s.base_url, str) or not (s.base_url.startswith("http://") or s.base_url.startswith("https://")):
        s.base_url = STRATA_BASE_URL
    try:
        s.max_tokens = min(32768, max(512, int(s.max_tokens)))
    except (TypeError, ValueError):
        s.max_tokens = 8192
    try:
        s.temperature = min(2.0, max(0.0, float(s.temperature)))
    except (TypeError, ValueError):
        s.temperature = 0.7
    try:
        s.kontext = min(200000, max(4096, int(s.kontext)))
    except (TypeError, ValueError):
        s.kontext = 16384
    if getattr(s, "profil", "auto") not in ("aus", "minimal", "auto", "maximal"):
        s.profil = "auto"


_EIGENE_MODELLE_OK = {"deepseek", "gemini", "openai", "abliteration", "venice", "nanogpt", "openrouter",
                      "groq", "mammouth", "grok", "nvidia", "ionos", "strata"}


def _gueltige_modell_id(model: str) -> bool:
    """Sieht der Text wie eine Modell-ID aus? (Buchstaben/Ziffern . _ - : / , 2-80 Zeichen) -
    erlaubt eigene/zusaetzliche Modelle wie 'deepseek-chat' oder 'z-ai/glm-5.3-uncensored'."""
    return bool(re.match(r"^[A-Za-z0-9][A-Za-z0-9._:\-/]{1,80}$", (model or "").strip()))


def fremdes_modell(wanted: str) -> str | None:
    """Gehoert der Name zu einem anderen Gehirn (Claude, DeepSeek, Gemini, OpenAI, Abliteration)? -> dieses (sonst None)."""
    for other in ("claude", "deepseek", "gemini", "openai", "abliteration", "venice", "nanogpt", "openrouter"):
        if _finde_modell(other, wanted):
            return other
    return None


def finde_denktiefe(provider: str, wanted: str) -> str | None:
    """'gruendlich', 'high', 'schnell', 'aus' ... -> gueltiger Wert fuer dieses Gehirn."""
    raw = (wanted or "").strip().lower().replace("\u00fc", "ue")
    levels = [w for w, _, _ in DENKTIEFEN.get(provider, [])]
    if raw in levels:
        return raw
    for w, name, _ in DENKTIEFEN.get(provider, []):
        if raw == name:
            return w
    if provider == "deepseek":
        stufe = _deepseek_stufe(raw)
        if stufe:
            return stufe
    if provider == "ollama":
        return _ollama_stufe(raw)
    if provider == "gemini":
        return _gemini_stufe(raw)
    if provider == "openai":
        return _openai_stufe(raw)
    idx = _WORTE.get(raw)
    if idx is None:
        return None
    if provider == "deepseek":  # DeepSeek hat keine Stufe "sehr gruendlich"
        idx = {3: 2}.get(idx, idx)
        idx = min(idx, 3)
    levels = [w for w in levels if w != "auto"]   # Wort-Stufen (schnell..maximal) zaehlen ohne "automatisch"
    return levels[min(idx, len(levels) - 1)]


def waehle(config, provider: str | None = None, model: str | None = None,
           denken: str | None = None, http=None) -> dict:
    """Modell und/oder Denk-Tiefe einstellen und dauerhaft speichern.

    Ollama: laeuft es, wird vorher nachgesehen, ob das Modell heruntergeladen ist (http: fuer Tests).
    Gibt {"ok", "message", "changed", "provider"} zurueck."""
    provider = (provider or config.active_provider).strip().lower()
    if provider not in MODELLE:
        return {"ok": False, "message": f"Unbekanntes Gehirn '{provider}'.", "changed": False, "provider": provider}
    section, level_key = _section(config, provider)
    new_model, new_level = section.model, getattr(section, level_key)
    if model:
        found = _finde_modell(provider, model) or (model.strip() if model.strip() == section.model else None)
        if not found and provider == "ollama":
            other = fremdes_modell(model)
            hint = (f"'{model}' ist ein Modell von {_GEHIRN_NAME.get(other, other)} - Ollama nutzt "
                    f"eigene Modelle (z.B. qwen3.5:4b). Zu {other} wechseln: /gehirn {other}") if other \
                else f"'{model}' ist kein gueltiger Modellname fuer Ollama (z.B. qwen3.5:4b)."
            return {"ok": False, "changed": False, "provider": provider, "message": hint}
        if (not found and provider in _EIGENE_MODELLE_OK and _gueltige_modell_id(model)
                and not fremdes_modell(model)):
            # Eigenes/zusaetzliches Modell: jedes Modell, das dein API-Schluessel beim Anbieter
            # erreicht, ist erlaubt (auch wenn Nova es nicht in der Liste hat). Ein Name, der klar zu
            # einem ANDEREN Gehirn gehoert (z.B. "opus"), wird weiter abgelehnt. Claude nimmt seine
            # vollen Modell-IDs ohnehin an; Ollama nutzt heruntergeladene Modelle.
            found = model.strip()
        if not found:
            names = ", ".join(m["kurz"] for m in MODELLE[provider])
            return {"ok": False, "changed": False, "provider": provider,
                    "message": f"'{model}' ist kein gueltiger Modellname. Bekannt: {names} - oder gib die "
                               f"genaue Modell-ID deines Anbieters ein (jedes per Schluessel erreichbare Modell geht)."}
        if provider == "ollama" and found != section.model:
            fehlt = _ollama_fehlt(config, found, http)
            if fehlt:
                return {"ok": False, "changed": False, "provider": provider, "message": fehlt}
        new_model = found
    if denken:
        found = finde_denktiefe(provider, denken)
        if not found:
            names = ", ".join(name for _, name, _ in DENKTIEFEN[provider])
            return {"ok": False, "changed": False, "provider": provider,
                    "message": f"Diese Denk-Tiefe gibt es nicht. Moeglich: {names}."}
        new_level = found
    model_changed = bool(model) and new_model != section.model
    level_changed = bool(denken) and new_level != getattr(section, level_key)
    root = config.project_root
    # Nur speichern, was wirklich gewaehlt wurde (ein per KI_MODEL erzwungenes Modell bleibt draussen).
    if model_changed:
        save_setting(root, provider, "model", toml_string(new_model))
        section.model = new_model
    if level_changed:
        save_setting(root, provider, level_key, toml_string(new_level))
        setattr(section, level_key, new_level)
    changed = model_changed or level_changed
    message = f"{modell_name(provider, new_model)} \u2013 Denk-Tiefe: {denktiefe_name(provider, new_level)}."
    forced = (os.environ.get("KI_MODEL") or "").strip()
    if model_changed and forced and provider == config.active_provider:
        forced_id = _finde_modell(provider, forced) or forced
        if forced_id != new_model:
            message += (f" Hinweis: KI_MODEL (in .env oder den Umgebungsvariablen) legt beim naechsten Start "
                        f"wieder {modell_name(provider, forced_id)} fest.")
    if provider == "claude" and new_model == "claude-fable-5-1" and new_level in ("xhigh", "max"):
        message += " Achtung: Fable denkt so sehr lange und ist teuer."
    return {"ok": True, "message": message, "changed": changed, "provider": provider}


_GEHIRN_NAME = {"claude": "Claude", "deepseek": "DeepSeek", "gemini": "Gemini", "openai": "ChatGPT",
                "abliteration": "Abliteration AI", "venice": "Venice AI", "nanogpt": "NanoGPT",
                "openrouter": "OpenRouter", "groq": "Groq", "mammouth": "Mammouth AI",
                "grok": "Grok (xAI)", "nvidia": "NVIDIA (Nemotron)", "ionos": "IONOS",
                "strata": "Strata", "ollama": "Ollama"}


def _ollama_fehlt(config, modell: str, http=None) -> str:
    """Laeuft Ollama und ist das Modell NICHT heruntergeladen: Hinweis (sonst "" - auch wenn Ollama
    gerade nicht laeuft, dann wird gespeichert und spaeter beim Benutzen gemeldet)."""
    from . import ollama

    adresse = ollama.adresse_aus(config)
    if ollama.ist_openai_adresse(adresse):
        return ""
    try:
        namen = [m["name"] for m in ollama.Dienst(adresse, http).modelle()]
    except Exception:  # noqa: BLE001 - laeuft nicht: nicht pruefbar
        return ""
    if ollama.ist_installiert(modell, namen):
        return ""
    return ollama.MODELL_FEHLT.format(modell=modell)


def beschreibung(config) -> dict:
    """Fuer die Einstellungen in der App: alle Modelle, Denk-Tiefen und was gerade aktiv ist."""
    out = {}
    for provider, models in MODELLE.items():
        current = _section(config, provider)[0].model
        if provider == "ollama":
            # Die Modelle auf dem PC zeigt der eigene Ollama-Bereich (GET /api/ollama).
            out[provider] = {"model": current, "denken": aktuelle_denktiefe(config, provider), "modelle": [],
                             "denktiefen": [{"id": w, "name": name, "info": info}
                                            for w, name, info in DENKTIEFEN[provider]]}
            continue
        rate = float(getattr(config.prices, "usd_zu_eur", 0.92) or 0.92)
        entries = [{"id": m["id"], "name": m["name"], "info": m["info"], "tempo": m["tempo"],
                    "preis": _preis_text(m, rate), "sieht_bilder": bool(m.get("sieht_bilder"))}
                   for m in models]
        if not any(m["id"] == current for m in models) and _MODELL_ID.match(current or ""):
            entries.append({"id": current, "name": current, "info": "eigenes Modell (aus settings.toml)",
                            "tempo": "", "preis": "", "sieht_bilder": sieht_bilder(provider, current)})
        out[provider] = {
            "model": current,
            "denken": aktuelle_denktiefe(config, provider),
            "modelle": entries,
            "denktiefen": [{"id": w, "name": name, "info": info} for w, name, info in DENKTIEFEN[provider]],
        }
    return out


def _preis_text(m: dict, rate: float = 0.92) -> str:
    """In Euro, wie die Kosten-Anzeige: Eingabe / Antwort pro 1 Mio. Token."""
    inp, _hit, out = m["preis"]
    text = f"ca. {_zahl(inp * rate)} \u20ac / {_zahl(out * rate)} \u20ac pro 1 Mio. Token"
    if "preis_spitze" in m:
        text += " (werktags tagsueber doppelt)"
    if "preis_neu" in m:
        ab, neu = m["preis_neu"]
        if datetime.now(timezone.utc).date().isoformat() >= ab:
            text = f"ca. {_zahl(neu[0] * rate)} \u20ac / {_zahl(neu[2] * rate)} \u20ac pro 1 Mio. Token"
        else:
            tag = f"{ab[8:10]}.{ab[5:7]}.{ab[0:4]}"
            text += f" (ab {tag}: {_zahl(neu[0] * rate)} \u20ac / {_zahl(neu[2] * rate)} \u20ac)"
    return text


def _zahl(x: float) -> str:
    return (f"{x:.2f}" if x < 10 else f"{x:.0f}").replace(".", ",")
