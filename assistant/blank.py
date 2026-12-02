"""Blanke KI (Roadmap DA): ein separates, vereinfachtes Chatfenster mit EIGENEM Modell + Schluessel.

Bewusst OHNE Novas Persoenlichkeit, OHNE Novas Gedaechtnis und OHNE Novas Aktivitaets-Protokolle - nur ein
generischer Assistent mit Standard-Richtlinien. ABER: mit den PC-Werkzeugen (Dateien, Programme, Bildschirm,
Web), und zwar UNTER DEMSELBEN Berechtigungs-/Sandbox-System wie Nova (Bestaetigungen vor riskanten Aktionen,
Arbeitsordner-Grenze, keine Geheimnisse ans Modell, harte Grenzen bleiben). Der Schluessel wird NUR fuer das
Fenster im Arbeitsspeicher gehalten und NICHT in Nova (.env/Settings) uebernommen.

Hier liegen: der minimale System-Prompt, die Werkzeug-Teilmenge, der Modell-Katalog und das Bauen einer
Blank-Konfiguration. Das Ausfuehren (eigener Provider + Antworten) macht der Controller.
"""
from __future__ import annotations

import copy

# Ein minimaler, generischer Prompt + ein Sicherheits-Vorspann (die harten Grenzen + Bestaetigungen kommen
# ohnehin aus dem Berechtigungssystem - das hier ist nur die 'Standard-Richtlinie').
BLANK_PROMPT = (
    "Du bist ein hilfreicher, sachlicher KI-Assistent in einem einfachen Fenster auf dem PC deines Nutzers. "
    "Du kannst mit den verfuegbaren Werkzeugen am PC arbeiten (Dateien, Programme, Bildschirmfotos, Web). "
    "Antworte knapp und klar.\n"
    "Sicherheit (immer): nichts Zerstoererisches, Illegales oder Schaedliches; kein Schadcode, kein "
    "Ausspaehen, kein Umgehen von Schutzmechanismen; vor riskanten Schritten fragt das System ohnehin nach - "
    "respektiere ein 'Nein'. Du hast KEIN dauerhaftes Gedaechtnis: jedes Gespraech beginnt frisch."
)

# Provider -> Schluessel-Feld in der Config (Ollama/lokal braucht keins).
KEY_ATTR = {
    "claude": "anthropic_api_key", "deepseek": "deepseek_api_key", "gemini": "gemini_api_key",
    "openai": "openai_api_key", "abliteration": "abliteration_api_key", "venice": "venice_api_key",
    "nanogpt": "nanogpt_api_key", "openrouter": "openrouter_api_key", "groq": "groq_api_key",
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
    attr = KEY_ATTR.get(provider)
    if attr:
        setattr(cfg, attr, (key or "").strip() or None)
    return cfg
