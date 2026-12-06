"""Blanke KI (Roadmap DA): ein separates, vereinfachtes Chatfenster mit EIGENEM Modell + Schluessel.

Es ist bewusst NICHTS ANDERES als eine direkte Anbindung an den gewaehlten Anbieter - praktisch das
Chatfenster von z.B. DeepSeek, nur in Nova geoeffnet. Die blanke KI hat KEINEN Bezug zu Nova: kein
System-Prompt, keine Nova-Persoenlichkeit, kein Nova-Gedaechtnis, keine Nova-Protokolle, und sie weiss
nicht, dass sie aus Nova heraus laeuft. Sie folgt allein den Richtlinien ihres Anbieters. Dadurch kann sie
auch nichts Nova-Eigenes (persoenliche Daten, Premium-Inhalte) weitergeben - sie bekommt davon nichts zu
sehen.

ABER: Sie kann am PC arbeiten (Dateien, Programme, Bildschirm, Web), und zwar UNTER DEMSELBEN Berechtigungs-/
Sandbox-System wie Nova (Bestaetigungen vor riskanten Aktionen, Arbeitsordner-Grenze, keine Geheimnisse ans
Modell, harte Grenzen bleiben). Das ist eine Werkzeug-Ebene zum Schutz des Nutzers - KEINE Nova-Richtlinie
im Prompt - und greift unabhaengig davon, was das Modell "denkt". Der Schluessel wird NUR fuer das Fenster
im Arbeitsspeicher gehalten und NICHT in Nova (.env/Settings) uebernommen.

Hier liegen: der (leere) System-Prompt, die Werkzeug-Teilmenge, der Modell-Katalog und das Bauen einer
Blank-Konfiguration. Das Ausfuehren (eigener Provider + Antworten) macht der Controller.
"""
from __future__ import annotations

import copy

# KEIN System-Prompt: die blanke KI bekommt keinerlei Nova-Vorgaben und folgt nur den Richtlinien ihres
# Anbieters - wie ein rohes Anbieter-Chatfenster. Die harten Grenzen + Bestaetigungen kommen ohnehin aus dem
# Berechtigungssystem (Werkzeug-Ebene), nicht aus einem Prompt.
BLANK_PROMPT = ""

# Provider -> Schluessel-Feld in der Config (Ollama/lokal braucht keins).
KEY_ATTR = {
    "claude": "anthropic_api_key", "deepseek": "deepseek_api_key", "gemini": "gemini_api_key",
    "openai": "openai_api_key", "abliteration": "abliteration_api_key", "venice": "venice_api_key",
    "nanogpt": "nanogpt_api_key", "openrouter": "openrouter_api_key", "groq": "groq_api_key",
    "mammouth": "mammouth_api_key", "grok": "grok_api_key",
    "nvidia": "nvidia_api_key", "ionos": "ionos_api_key",
}
OHNE_SCHLUESSEL = ("ollama",)


def blank_registry():
    """Nur die Werkzeuge zum Arbeiten am PC - KEINE Gedaechtnis-/Nova-spezifischen Werkzeuge."""
    from .tools import ToolRegistry
    from .tools import apps, computer, filesystem, helfer, shell, system_info, web

    r = ToolRegistry()
    filesystem.register(r)      # Dateien/Ordner lesen & schreiben (im Arbeitsordner, mit Rueckfrage)
    system_info.register(r)     # Systeminfos (lesen)
    shell.register(r)           # Shell-Befehle (mit Rueckfrage/Sandbox)
    web.register(r)             # Web-Suche/Seiten lesen
    computer.register(r)        # Maus/Tastatur/Bildschirmfoto - den PC steuern
    apps.register(r)            # Programme bedienen
    helfer.register(r)          # Rechner, Einheiten, Datum, Wetter, PC-Auslastung
    return r


def modelle_katalog() -> list[dict]:
    """Die auswaehlbaren Gehirne + ihre Modelle (fuer den Picker im Blank-Fenster)."""
    from . import modelle
    from .schluessel import PROVIDERS

    aus = []
    for prov, liste in modelle.MODELLE.items():
        info = PROVIDERS.get(prov, {})
        aus.append({
            "provider": prov,
            "name": info.get("name", prov),
            "ohne_schluessel": prov in OHNE_SCHLUESSEL,
            "modelle": [{"id": m.get("id"), "name": m.get("name", m.get("id"))} for m in liste if m.get("id")],
        })
    return aus


def konfig_bauen(basis_config, provider: str, modell: str, key: str):
    """Eine EIGENE Config fuer das Blank-Fenster: dasselbe wie Novas (fuer Adressen/Pfade), aber mit dem
    gewaehlten Gehirn/Modell/Schluessel. Novas echte Config bleibt unveraendert; der Schluessel landet NUR
    hier im Speicher (nie in .env/Settings)."""
    cfg = copy.deepcopy(basis_config)
    cfg.provider.aktiv = provider
    sub = getattr(cfg, provider, None)
    if sub is not None and modell:
        try:
            sub.model = modell
        except Exception:  # noqa: BLE001
            pass
    # Novas echte Schluessel haben in der blanken Config NICHTS zu suchen: erst alle leeren, dann nur den
    # eingegebenen setzen. So reist kein Nova-Geheimnis mit (nicht mal ungesehen in der Config).
    attr = KEY_ATTR.get(provider)
    for anderes in set(KEY_ATTR.values()):
        if anderes != attr:
            try:
                setattr(cfg, anderes, None)
            except Exception:  # noqa: BLE001
                pass
    if attr:
        setattr(cfg, attr, (key or "").strip() or None)
    return cfg
