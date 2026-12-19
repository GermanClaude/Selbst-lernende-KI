"""Konfiguration laden: Provider, Einstellungen, Persona, Werte, Umgebung.

Die .env-Datei wird ohne Zusatzabhaengigkeit (kein python-dotenv noetig) gelesen.
Es gibt fuenf "Gehirne" zur Auswahl:
  * claude   - Anthropic (sehr stark)
  * deepseek - DeepSeek (OpenAI-kompatibel, extrem guenstig)
  * gemini   - Google Gemini (OpenAI-kompatibel, kostenloser Einstieg moeglich)
  * openai   - OpenAI / ChatGPT (gpt-Modelle)
  * abliteration - Abliteration AI (unzensiert, OpenAI-kompatibel, eigener Schluessel)
  * ollama   - Ollama (kostenlos, die Modelle laufen auf deinem PC, kein Schluessel noetig)
"""
from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:  # Python 3.11+ bringt tomllib mit
    import tomllib  # type: ignore
except ModuleNotFoundError:  # pragma: no cover - Fallback fuer 3.10
    import tomli as tomllib  # type: ignore

DEFAULT_MODEL = "claude-opus-5-5"
DEFAULT_DEEPSEEK_MODEL = "deepseek-flash"
DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
DEFAULT_OPENAI_MODEL = "gpt-5.2"
OPENAI_BASE_URL = "https://api.openai.com/v1"
DEFAULT_ABLITERATION_MODEL = "abliterated-model"
ABLITERATION_BASE_URL = "https://api.abliteration.ai/v1"
DEFAULT_VENICE_MODEL = "venice-uncensored-1-2"
VENICE_BASE_URL = "https://api.venice.ai/api/v1"
DEFAULT_NANOGPT_MODEL = "z-ai/glm-5.3-uncensored"
NANOGPT_BASE_URL = "https://api.nano-gpt.com/api/v1"
DEFAULT_OPENROUTER_MODEL = "deepseek/deepseek-chat-v3-0324:free"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_MAMMOUTH_MODEL = "mammouth-recommended"   # Aggregator-Standard (waehlt selbst ein gutes Modell)
MAMMOUTH_BASE_URL = "https://api.mammouth.ai/v1"
# Grok (xAI): OpenAI-kompatibel. xAI benennt Modelle oft um - "grok-4.7" ist der aktuelle Flaggschiff-Name
# (Stand Ende 2026; alte Namen wie grok-4 leiten automatisch auf das aktuelle Modell um). Pruefe die genaue
# ID notfalls unter docs.x.ai; jede per Schluessel erreichbare ID ist erlaubt (eigene Modell-ID eintragbar).
DEFAULT_GROK_MODEL = "grok-4.7"
GROK_BASE_URL = "https://api.x.ai/v1"
# NVIDIA NIM (build.nvidia.com): OpenAI-kompatibel, Adresse https://integrate.api.nvidia.com/v1, Schluessel
# beginnt mit "nvapi-". Standard ist ein Nemotron-Modell (NVIDIAs eigene, werkzeugfaehige Reihe). NVIDIA
# aendert den Katalog oefter - jede per Schluessel erreichbare ID ist erlaubt (eigene ID eintragbar).
DEFAULT_NVIDIA_MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"   # 49B/120B v3 hat NVIDIA 2026 abgeschaltet
NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
# IONOS AI Model Hub: OpenAI-kompatibel, Adresse https://openai.inference.de-txl.ionos.com/v1, Zugang per
# Token (aus dem IONOS Token-Manager). Offene Modelle (gpt-oss, Llama, Mistral, Qwen ...); jede per Token
# erreichbare ID ist erlaubt. Standard: ein starkes, werkzeugfaehiges Modell mit grossem Kontext.
DEFAULT_IONOS_MODEL = "openai/gpt-oss-120b"
IONOS_BASE_URL = "https://openai.inference.de-txl.ionos.com/v1"
DEFAULT_STRATA_MODEL = "qwen3.8-flash-next"
STRATA_BASE_URL = "http://127.0.0.1:8080/v1"
DEFAULT_OLLAMA_MODEL = "qwen3.5:4b"
DEFAULT_OLLAMA_ADRESSE = "http://localhost:11434"


class ConfigError(Exception):
    """Eine Einstellungsdatei ist fehlerhaft - mit verstaendlicher Meldung."""


def find_app_root() -> Path:
    """Der Ordner, in dem .env, config/, data/ und workspace/ liegen.

    Aus dem Quellcode: der Projektordner. Als gepackte KI.exe: der Ordner der .exe -
    NICHT __file__, denn das zeigt dort in PyInstallers temporaeren Entpack-Ordner.
    Liegt die .exe im 'dist'-Ordner des Projekts (so wie build.bat sie ablegt) und
    steht die .env nur im Projektordner, wird der Projektordner genutzt.
    """
    ueber = os.environ.get("NOVA_ROOT_OVERRIDE", "").strip()
    if ueber:  # Sandbox-Nova (assistant/sandbox.py): eigener, leerer Ordner, erbt nur die .env der echten Nova
        return Path(ueber).resolve()
    if not getattr(sys, "frozen", False):
        return Path(__file__).resolve().parent.parent
    from .ordnerinstallation import ENV_DATEN, daten_ordner_fuer

    daten = os.environ.get(ENV_DATEN, "").strip()
    if daten:  # Ordner-Installation: der Starter sagt, wo die Daten liegen (neben ihm, nicht im Programmordner)
        return Path(daten).resolve()
    # Die .env entscheidet (aeltere Versionen legten neben der .exe schon eine settings.toml an, die sonst
    # die Projekt-.env verdecken wuerde) - Regel in ordnerinstallation.daten_ordner_fuer (auch im Starter).
    return daten_ordner_fuer(Path(sys.executable).resolve().parent)


def bundle_dir() -> Path:
    """Wo die mitgelieferten Vorlagen liegen (in der .exe: der Entpack-Ordner)."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))


PROJECT_ROOT = find_app_root()


def _load_env_file(path: Path) -> None:
    """Liest eine einfache KEY=VALUE .env-Datei in os.environ.

    Bereits gesetzte (nicht leere) Umgebungsvariablen haben Vorrang. Platzhalter aus
    .env.example (z.B. 'sk-ant-...') werden ignoriert.
    """
    if not path.is_file():
        return
    # utf-8-sig: Notepad speichert manchmal mit BOM, sonst hiesse der erste Schluessel
    # "\ufeffANTHROPIC_API_KEY" und wuerde nie gefunden.
    text = path.read_bytes().decode("utf-8-sig", errors="replace")
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if not value or value.endswith("..."):
            continue
        # API-Schluessel aus .env gewinnen: sonst ueberdeckt eine alte Windows-Umgebungsvariable
        # still den Schluessel, den du in der App/.env eingetragen hast.
        if not os.environ.get(key) or key.endswith("_API_KEY"):
            os.environ[key] = value


@dataclass
class ProviderSettings:
    # Welches Gehirn aktiv ist: "claude", "deepseek", "gemini" oder "ollama".
    aktiv: str = "claude"


@dataclass
class ClaudeSettings:
    model: str = DEFAULT_MODEL
    # Denk-Tiefe: low (schnell) | medium (ausgewogen) | high | xhigh | max (sehr gruendlich)
    effort: str = "medium"
    max_tokens: int = 32000
    server_side_fallback: bool = False


@dataclass
class DeepSeekSettings:
    model: str = DEFAULT_DEEPSEEK_MODEL
    # Nachdenken vor der Antwort: auto (Standard: einfache Fragen sofort, knifflige mit Bedenkzeit) |
    # aus (immer schnell) | low | high | max (gruendlich)
    denken: str = "auto"
    base_url: str = "https://api.deepseek.com"
    max_tokens: int = 8192  # kleiner = grosse Dateien brechen beim Schreiben ab
    temperature: float = 0.6


@dataclass
class GeminiSettings:
    # Google Gemini (Schluessel von https://aistudio.google.com/apikey) - OpenAI-kompatibel angebunden.
    model: str = DEFAULT_GEMINI_MODEL
    # Denk-Tiefe: low (schnell) | medium (ausgewogen) | high (gruendlich). Ganz abschalten laesst
    # sich das Nachdenken bei Gemini 3/4 nicht.
    denken: str = "low"
    base_url: str = GEMINI_BASE_URL
    max_tokens: int = 16384  # das Nachdenken zaehlt mit - zu wenig = leere Antwort


@dataclass
class OpenAISettings:
    # OpenAI / ChatGPT (Schluessel von https://platform.openai.com/api-keys) - gleiche
    # OpenAI-Bibliothek, eigene Adresse.
    model: str = DEFAULT_OPENAI_MODEL
    # Denk-Tiefe: aus (schnell) | low | medium | high (gruendlich). Nicht jedes Modell kann
    # nachdenken - dann wird die Angabe weggelassen.
    denken: str = "aus"
    base_url: str = OPENAI_BASE_URL
    max_tokens: int = 16384  # bei Denk-Modellen zaehlt der Denk-Text mit - zu wenig = leere Antwort


@dataclass
class AbliterationSettings:
    # Abliteration AI (unzensiert, OpenAI-kompatibel). Schluessel von https://abliteration.ai
    # (Prefix "ak_"), eigene Adresse. Kein Nachdenken - normales Chat-Completions-Modell.
    model: str = DEFAULT_ABLITERATION_MODEL
    base_url: str = ABLITERATION_BASE_URL
    max_tokens: int = 16384
    temperature: float = 0.7
    denken: str = "aus"  # kann nicht nachdenken - nur, damit die Oberflaeche einheitlich bleibt


@dataclass
class VeniceSettings:
    # Venice AI (unzensiert, OpenAI-kompatibel, sieht Bilder, nutzt Werkzeuge). Schluessel von
    # https://venice.ai (kein festes Praefix - am einfachsten in der App unter "Gehirn & Schluessel"
    # eintragen oder VENICE_API_KEY in .env). Eigene Adresse.
    model: str = DEFAULT_VENICE_MODEL
    base_url: str = VENICE_BASE_URL
    max_tokens: int = 16384
    temperature: float = 0.7
    denken: str = "aus"  # normales Chat-Modell ohne extra Nachdenken


@dataclass
class NanogptSettings:
    # NanoGPT (unzensierte Modelle, OpenAI-kompatibel, sieht Bilder, nutzt Werkzeuge). Zahlung per
    # Karte (Stripe, USD/EUR/GBP) ODER Krypto - KEIN Krypto-Zwang. Schluessel von https://nano-gpt.com
    # (kein festes Praefix - in der App unter "Gehirn & Schluessel" eintragen). Eigene Adresse.
    model: str = DEFAULT_NANOGPT_MODEL
    base_url: str = NANOGPT_BASE_URL
    max_tokens: int = 16384
    temperature: float = 0.7
    denken: str = "aus"


@dataclass
class OpenrouterSettings:
    # OpenRouter (ein Schluessel -> hunderte Modelle, OpenAI-kompatibel). Gratis-Modelle (":free")
    # sind nach ANFRAGEN begrenzt (50/Tag, 1000/Tag nach einmaligem 10-$-Kauf), nicht nach Token.
    model: str = DEFAULT_OPENROUTER_MODEL
    base_url: str = OPENROUTER_BASE_URL
    max_tokens: int = 16384
    temperature: float = 0.7
    denken: str = "aus"


@dataclass
class GroqSettings:
    # Groq: gratis und sehr schnell (OpenAI-kompatibel). Werkzeugfaehige Modelle, z.B. llama-3.3-70b-versatile.
    model: str = DEFAULT_GROQ_MODEL
    base_url: str = GROQ_BASE_URL
    max_tokens: int = 8192
    temperature: float = 0.7
    denken: str = "aus"


@dataclass
class MammouthSettings:
    # Mammouth AI: EIN Schluessel, viele Modelle (OpenAI-kompatibler Aggregator: Claude, GPT, Gemini,
    # DeepSeek, Grok, Kimi, Mistral, Qwen, GLM ...). Adresse https://api.mammouth.ai/v1. Modell-ID ist frei
    # waehlbar (jede von Mammouth unterstuetzte ID); "mammouth-recommended" waehlt selbst ein gutes Modell.
    model: str = DEFAULT_MAMMOUTH_MODEL
    base_url: str = MAMMOUTH_BASE_URL
    max_tokens: int = 8192
    temperature: float = 0.7
    denken: str = "aus"


@dataclass
class GrokSettings:
    # Grok (xAI): OpenAI-kompatibel. Adresse https://api.x.ai/v1. Modell-ID frei waehlbar (jede per
    # Schluessel erreichbare ID); Standard "grok-4.7" (xAI benennt oft um - notfalls docs.x.ai pruefen).
    model: str = DEFAULT_GROK_MODEL
    base_url: str = GROK_BASE_URL
    max_tokens: int = 8192
    temperature: float = 0.7
    denken: str = "aus"


@dataclass
class NvidiaSettings:
    # NVIDIA NIM (build.nvidia.com): OpenAI-kompatibel. Adresse https://integrate.api.nvidia.com/v1. Modell-ID
    # frei waehlbar (jede per Schluessel erreichbare ID, z.B. "nvidia/nemotron-3.5-super-vl-120b-a12b" oder
    # "nvidia/nemotron-3.5-lightning-30b-a3b"); Schluessel beginnt mit "nvapi-". Gratis-Stufe (nach Anfragen begrenzt).
    model: str = DEFAULT_NVIDIA_MODEL
    base_url: str = NVIDIA_BASE_URL
    max_tokens: int = 8192
    temperature: float = 0.7
    denken: str = "aus"


@dataclass
class IonosSettings:
    # IONOS AI Model Hub: OpenAI-kompatibel. Adresse https://openai.inference.de-txl.ionos.com/v1. Zugang per
    # Token (IONOS Token-Manager). Modell-ID frei waehlbar (jede per Token erreichbare ID, z.B.
    # "openai/gpt-oss-120b", "meta-llama/Llama-3.3-70B-Instruct").
    model: str = DEFAULT_IONOS_MODEL
    base_url: str = IONOS_BASE_URL
    max_tokens: int = 8192
    temperature: float = 0.7
    denken: str = "aus"


@dataclass
class StrataSettings:
    # Strata: lokale Inferenz-Engine (OpenAI-kompatibel), GRATIS, kein Konto/Schluessel. Mit 'strata launch'
    # starten; Modell-IDs = Namen der geladenen Modelle. Grosse MoE-Modelle laufen mit wenig VRAM, weil nur
    # die aktiven Experten in die GPU gestreamt werden. Adresse http://127.0.0.1:8080/v1.
    model: str = DEFAULT_STRATA_MODEL
    base_url: str = STRATA_BASE_URL
    max_tokens: int = 8192
    temperature: float = 0.7
    denken: str = "aus"
    # Nur noetig, wenn du Strata von aussen erreichbar machst; bei rein lokalem Betrieb leer. Nur lokal.
    token: str = ""
    # Wie viel sich das Modell auf einmal merken kann (Token). Mehr = mehr Arbeitsspeicher.
    kontext: int = 16384
    # Leistungs-Profil des Hintergrunddienstes: aus | minimal | auto | maximal (siehe strata_dienst.py).
    # Standard "auto": Nova passt Modell/Kontext/Prioritaet an die Hardware an, ~6-8 GB Reserve.
    profil: str = "auto"


@dataclass
class NetzSettings:
    # Nova-Netz (assistant/nova_netz.py, 17.12.2026): Novas im eigenen WLAN finden, per Code koppeln, Gedaechtnis
    # teilen, Auftraege schicken. Standard aus (oeffnet sonst einen Port im Heimnetz); der USB-Stick schaltet es an.
    sichtbar: bool = False
    name: str = ""               # wie diese Nova im Netz heisst (leer = Rechnername)
    art: str = "pc"              # pc | usb | handy | server
    auftraege_annehmen: bool = True


@dataclass
class FamilieSettings:
    # Familien-Verbindung (assistant/familie.py, 18.12.2026): Novas verschiedener Menschen per Einladungscode
    # verbinden - auch uebers Internet. Ohne Verbindung/Einladung geht nichts ins Netz.
    an: bool = True
    name: str = ""               # wie du bei den anderen heisst (leer = Benutzername bzw. Rechnername)
    # Vermittler fuer die verschluesselten Pakete: leer = Novas eigener Briefkasten in deiner Cloud-Nova (bzw. der aus
    # einer angenommenen Einladung). Sonst Kurzform "nova-ab12", "mein-server.de" oder "ntfy.sh" (fremder Dienst).
    briefkasten: str = ""


@dataclass
class SchutzSettings:
    # Schutzwaechter (assistant/schutzwaechter.py): beobachtet laufend die Systemlast und greift ein.
    # an: Last beobachten und Novas eigene Arbeit drosseln, wenn der PC am Anschlag ist.
    an: bool = True
    # Ueberlast = Prozessor bzw. Arbeitsspeicher (Prozent) mindestens so lange am Anschlag (Sekunden).
    cpu_grenze: int = 95
    ram_grenze: int = 92
    ueberlast_sekunden: int = 60
    # Bei kritischer Ueberlast (Arbeitsspeicher fast voll) Novas eigene Zusatz-Programme (KI-Apps) beenden.
    last_abwerfen: bool = True
    # PC herunterfahren, wenn die geschaetzte Schadensgefahr (Hitze, leerer Akku ...) die Schwelle erreicht -
    # immer mit sichtbarem Countdown, der sich abbrechen laesst. Standard AUS.
    herunterfahren: bool = False
    schaden_schwelle: int = 90
    temp_grenze: int = 100
    countdown: int = 120
    # Bei SICHER erkannter Schadsoftware (Defender konnte sie nicht entfernen / bekannte Malware) selbst eingreifen:
    # Prozesse stoppen, Autostarts weg, Datei in die (umkehrbare) Quarantaene. Standard AUS.
    schadware_auto: bool = False


@dataclass
class TagesbriefSettings:
    # Kostenloser Tagesbrief: Uhrzeit, Wochentag/Datum, kurzes Wetter (Open-Meteo, ohne Schluessel) und
    # eigene Tagesregeln. Alles aus freien Quellen - kein Konto, keine Kosten.
    # Ort fuer das Wetter (Stadt). Leer = kein Wetter im Brief.
    ort: str = ""
    # Eigene kurze Tagesregeln/Erinnerungen, je Zeile eine (frei bearbeitbar im Panel).
    regeln: str = ""
    # Wetter im Brief anzeigen (nur wenn ein Ort gesetzt ist).
    wetter_an: bool = True


@dataclass
class OllamaSettings:
    # Ollama: kostenlose Modelle auf deinem PC (https://ollama.com). Kein Schluessel noetig.
    # Adresse des Ollama-Servers (nur http/https). ".../v1" = OpenAI-kompatibler Server (z.B. LM Studio
    # ODER "Locally Uncensored": lokale App mit Chat/Bild/Video; ihre lokale API liegt auf
    # http://127.0.0.1:8129/v1 und braucht ein TOKEN - das kommt dann in 'token').
    adresse: str = DEFAULT_OLLAMA_ADRESSE
    model: str = DEFAULT_OLLAMA_MODEL
    # Optionales Token fuer einen OpenAI-kompatiblen LOKALEN Server, der Auth verlangt (z.B. Locally
    # Uncensored). Leer = kein Token (normales Ollama/LM Studio braucht keins). Nur lokal gespeichert.
    token: str = ""
    # Nachdenken vor der Antwort: aus (schnell) | an (gruendlich, nur Modelle, die das koennen)
    denken: str = "aus"
    # Wie viel sich das Modell auf einmal merken kann (Token). System-Prompt und Werkzeuge
    # brauchen schon ~7000. Mehr = mehr Arbeitsspeicher.
    kontext: int = 16384
    max_tokens: int = 8192


DEFAULT_NAME = "Nova"
DEFAULT_MEANING = "Neugierige, Offene, Vernetzte Assistenz"


@dataclass
class KISettings:
    name: str = DEFAULT_NAME
    # Wofuer die Buchstaben des Namens stehen (wird angezeigt; leer = nichts).
    bedeutung: str = DEFAULT_MEANING
    # Zuletzt gewaehlter Charakter (/charakter); die Persoenlichkeit steht in persona.md.
    charakter: str = ""
    language: str = "de"
    # Laeuft die KI schon, oeffnet sich kein zweites Fenster.
    nur_ein_fenster: bool = True
    # "terminal" oder "app": womit start.bat die KI oeffnet (start-app.bat = immer App).
    oberflaeche: str = "terminal"


@dataclass
class StyleSettings:
    # Wie die KI spricht - im Chat mit /stil oder in der App unter "Charakter".
    anrede: str = "du"          # du | Sie
    laenge: str = "normal"      # kurz | normal | ausfuehrlich
    humor: str = "etwas"        # kein | etwas | viel
    emojis: str = "aus"         # aus | an


@dataclass
class EconomySettings:
    # Spart Token, ohne an Qualitaet einzubuessen.
    aktiv: bool = True
    knapp_antworten: bool = True        # System-Prompt bittet um knappe Antworten
    max_werkzeug_ausgabe: int = 6000    # Werkzeug-Ausgaben kuerzen (Zeichen)
    verlauf_kompakt_nach: int = 24      # nach so vielen DEINER Nachrichten zusammenfassen (0 = aus)
    # Wie stark gespart wird (assistant/sparmodus.py): aus | sanft | ausgewogen | stark. "aus" = aktiv false.
    stufe: str = "ausgewogen"


@dataclass
class TelefonSettings:
    # Nova-Telefon mit eigener SIM (assistant/sim_telefon.py): USB-LTE-Stick mit Sprachfunktion. Nova sucht den
    # Stick von selbst; ohne Stick passiert nichts. Die SIM-PIN steht NUR in der .env (TELEFON_SIM_PIN).
    aktiv: bool = True
    # Eingehende Anrufe: aus | besitzer (nur deine Nummern bekommen Nova, alle anderen den Anrufbeantworter) | alle
    annehmen: str = "besitzer"
    besitzer_nummern: str = ""          # deine eigenen Nummern, mit Komma getrennt (dazu kommt ANRUF_NUMMER)
    ausland_erlaubt: bool = False       # Nova darf ins Ausland waehlen
    max_minuten: int = 10
    anrufbeantworter: bool = True       # Fremde: Nachricht aufnehmen und in der App zeigen
    # Fremde Anrufer (nicht deine Nummern): anrufbeantworter (Nachricht aufnehmen) | sekretaerin (Nova fragt nach Name
    # und Anliegen, wimmelt Werbung/Betrug ab, meldet Dringendes sofort, schreibt Anrufnotizen) | ablehnen
    fremde: str = "anrufbeantworter"


@dataclass
class GehirnwahlSettings:
    # Gehirn-Autopilot (assistant/gehirnwahl.py): fuer jede Nachricht passende Denk-Tiefe und passendes Gehirn,
    # Ausweich-Gehirn bei Fehlern. Aus = immer das eingestellte Gehirn mit der eingestellten Denk-Tiefe.
    aktiv: bool = True
    # Gegenpruefung durch ein ANDERES Gehirn (assistant/gegenpruefung.py): aus | code | immer.
    # code = bei Programmier-Aufgaben; immer = bei jeder Aufgabe mit Werkzeugen. Kostet einen Zusatz-Aufruf.
    gruendlich: str = "aus"
    # Schlanke Werkzeugliste: nur die oft gebrauchten Werkzeuge gehen bei jeder Anfrage mit voller Beschreibung mit
    # (vorher alle ~106 = ~114.000 Zeichen); seltene stehen als Katalog im Werkzeug "werkzeug_nutzen".
    schlanke_werkzeuge: bool = True


@dataclass
class PriceSettings:
    # US-Dollar pro 1 Mio. Token - nur fuer Modelle, die assistant/modelle.py nicht kennt
    # (die bekannten haben dort ihre eigenen Preise).
    claude_input: float = 4.0
    claude_cache_hit: float = 0.2
    claude_output: float = 20.0
    deepseek_input: float = 0.15
    deepseek_cache_hit: float = 0.003
    deepseek_output: float = 0.6
    gemini_input: float = 0.75
    gemini_cache_hit: float = 0.075
    gemini_output: float = 3.75
    openai_input: float = 0.25
    openai_cache_hit: float = 0.025
    openai_output: float = 2.0
    # Abliteration veroeffentlicht (Stand 21.11.2026) keine Token-Preise (Prepaid-Guthaben) -
    # grobe Schaetzung, bei Bedarf anpassen.
    abliteration_input: float = 1.0
    abliteration_cache_hit: float = 0.1
    abliteration_output: float = 3.0
    # Venice: nur fuer unbekannte Modelle - die bekannten haben ihre Preise in modelle.py.
    venice_input: float = 0.20
    venice_cache_hit: float = 0.02
    venice_output: float = 0.90
    # NanoGPT: Preis je Modell unterschiedlich (siehe nano-gpt.com/models) - grobe Schaetzung.
    nanogpt_input: float = 0.50
    nanogpt_cache_hit: float = 0.05
    nanogpt_output: float = 1.50
    # OpenRouter: Gratis-Modelle kosten nichts; bezahlte je Modell unterschiedlich (grobe Schaetzung).
    openrouter_input: float = 0.0
    openrouter_cache_hit: float = 0.0
    openrouter_output: float = 0.0
    # Groq: Gratis-Stufe kostenlos (grobe Schaetzung 0).
    groq_input: float = 0.0
    groq_cache_hit: float = 0.0
    groq_output: float = 0.0
    # Mammouth: je nach gewaehltem Modell sehr unterschiedlich - grobe Mischschaetzung (Obergrenze ist mehr).
    mammouth_input: float = 2.0
    mammouth_cache_hit: float = 2.0
    mammouth_output: float = 10.0
    # Grok (xAI): grobe Schaetzung fuer das Flaggschiff (guenstigere Modelle wie grok-4.3 kosten weniger).
    grok_input: float = 3.0
    grok_cache_hit: float = 0.75
    grok_output: float = 15.0
    # NVIDIA NIM: Gratis-Stufe (nach Anfragen begrenzt) - kostet nichts (grobe Schaetzung 0).
    nvidia_input: float = 0.0
    nvidia_cache_hit: float = 0.0
    nvidia_output: float = 0.0
    # IONOS AI Model Hub: guenstig, je Modell - grobe Mischschaetzung (z.B. gpt-oss-120b).
    ionos_input: float = 0.15
    ionos_cache_hit: float = 0.0
    ionos_output: float = 0.65
    # Strata: laeuft lokal auf deinem PC - kostet nichts.
    strata_input: float = 0.0
    strata_cache_hit: float = 0.0
    strata_output: float = 0.0
    usd_zu_eur: float = 0.92

    def for_provider(self, provider: str) -> tuple[float, float, float]:
        """Gibt (input, cache_hit, output) in USD/1M fuer den Provider zurueck."""
        if provider == "ollama":
            return (0.0, 0.0, 0.0)  # laeuft auf deinem PC - kostet nichts
        if provider == "deepseek":
            return (self.deepseek_input, self.deepseek_cache_hit, self.deepseek_output)
        if provider == "gemini":
            return (self.gemini_input, self.gemini_cache_hit, self.gemini_output)
        if provider == "openai":
            return (self.openai_input, self.openai_cache_hit, self.openai_output)
        if provider == "abliteration":
            return (self.abliteration_input, self.abliteration_cache_hit, self.abliteration_output)
        if provider == "venice":
            return (self.venice_input, self.venice_cache_hit, self.venice_output)
        if provider == "nanogpt":
            return (self.nanogpt_input, self.nanogpt_cache_hit, self.nanogpt_output)
        if provider == "openrouter":
            return (self.openrouter_input, self.openrouter_cache_hit, self.openrouter_output)
        if provider == "groq":
            return (self.groq_input, self.groq_cache_hit, self.groq_output)
        if provider == "mammouth":
            return (self.mammouth_input, self.mammouth_cache_hit, self.mammouth_output)
        if provider == "grok":
            return (self.grok_input, self.grok_cache_hit, self.grok_output)
        if provider == "nvidia":
            return (self.nvidia_input, self.nvidia_cache_hit, self.nvidia_output)
        if provider == "ionos":
            return (self.ionos_input, self.ionos_cache_hit, self.ionos_output)
        if provider == "strata":
            return (self.strata_input, self.strata_cache_hit, self.strata_output)
        return (self.claude_input, self.claude_cache_hit, self.claude_output)


@dataclass
class AfkSettings:
    # AFK-Modus: so lange/so teuer darf die KI hoechstens allein weiterarbeiten.
    max_minuten: int = 120
    max_euro: float = 1.0
    max_schritte: int = 12
    pause_sekunden: float = 20.0   # nur nach Leerlauf-Schritten; nach echter Arbeit geht es gleich weiter
    max_werkzeug_schritte: int = 0  # Werkzeug-Schritte pro Arbeitsschritt; 0 = unbegrenzt (nachts bremsen Zeit und Budget, nicht die Werkzeuganzahl)
    darf_loeschen: bool = False  # darf Nova im AFK loeschen/archivieren? Nur mit ausdruecklicher Vorab-Zustimmung (sonst nur Vorschlag)


@dataclass
class BilderSettings:
    # Bilder im Chat und Bildgenerator.
    # anbieter: "auto" (Cloudflare, wenn ein Schluessel da ist, sonst AI Horde),
    #           "horde" (kostenlos ohne Anmeldung, manchmal Wartezeit) oder "cloudflare"
    #           (kostenlos mit eigenem Cloudflare-Konto, schneller; Schluessel in der .env).
    anbieter: str = "auto"
    max_bilder_pro_nachricht: int = 10
    max_kantenlaenge: int = 1568  # hochgeladene Bilder: laengste Seite in Pixeln (kleiner = guenstiger)


@dataclass
class FeedbackSettings:
    # Feedback & Bewertung: freundliche Nachfrage nach etwa einer Stunde Nutzung, danach alle
    # paar Tage (immer wegklickbar). Jederzeit selbst aufrufbar: /feedback oder der Knopf.
    nachfragen: bool = True
    erste_nachfrage_minuten: int = 60
    nachfrage_alle_tage: int = 12
    adresse: str = ""  # nur fuer Entwickler/Tests: andere Web-App-URL (leer = eingebaute)


@dataclass
class BildschirmGedaechtnisSettings:
    # Privates Bildschirm-Gedaechtnis (assistant/bildschirm_gedaechtnis.py): nur den TEXT des Vordergrundfensters,
    # nur lokal (data/bildschirm_gedaechtnis.db). Standard AUS - einschalten nur der Mensch (/bildschirmgedaechtnis an).
    aktiv: bool = False
    takt_sekunden: int = 20          # gleiches Fenster hoechstens so oft neu lesen (5-600)
    aufbewahrung_tage: int = 14      # 1-365
    max_mb: int = 200                # Groessen-Obergrenze
    ausnahmen: str = ""              # z.B. "banking.exe, sparkasse.de, Steuer" (Programme oder Titel-/Adressteile)
    texterkennung: bool = True       # Windows-Texterkennung, wenn ein Fenster keinen Text liefert
    bei_abwesenheit: bool = False    # auch im AFK-Modus aufnehmen


@dataclass
class PreisfinderSettings:
    # Preisfinder (assistant/preisfinder.py, Fenster /preisfinder): eigener Chat fuer Preisvergleiche.
    # Aus = die Seite sagt es freundlich, die Chat-Spur startet nicht.
    aktiv: bool = True


@dataclass
class TresorSettings:
    # Passwort-Tresor im Nova-Browser (assistant/tresor.py, nova_browser.py). Absenden/Anmelden macht IMMER der Mensch.
    auto_ausfuellen: bool = True      # Login-Seite mit passendem Tresor-Login (Tresor offen): Felder selbst ausfuellen
    speichern_anbieten: bool = True   # nach Anmeldung im sichtbaren Nova-Browser fragen: "Im Tresor speichern?"


@dataclass
class SpielBegleiterSettings:
    # Spiel-Begleiter (assistant/spiel_begleiter.py, Wunschliste 12): schaut beim Spielen live mit (nur lokal, keine
    # Bilder an die KI), bietet Hilfe an, wenn du festhaengst. Greift nie ins Spiel ein. An nur auf deinen Wunsch.
    fps: int = 15                    # Bilder pro Sekunde (10-20 empfohlen, 2-30)
    ziel: str = "spiel"              # spiel = nur das Spielfenster | bildschirm = ganzer Hauptbildschirm
    monitor: int = 0
    aufnahme: str = "auto"           # auto | dxcam | mss
    ocr: bool = True                 # selten Text lesen (Game Over, Menue) - nie Passwortfelder
    ocr_sprache: str = "de-DE"
    abkuehlen_minuten: int = 3       # mindestens so lange zwischen zwei Angeboten
    max_pro_stunde: int = 4
    max_gehirn_pro_stunde: int = 6   # danach Saetze aus dem Vorrat (kostenlos)
    max_euro_pro_stunde: float = 0.05
    vorlesen: bool = True
    stillstand_minuten: int = 5
    menue_minuten: int = 2
    max_stunden: float = 4.0
    ausnahmen: str = ""              # Programme/Titel, auf die er nie schaut (mit Komma)


@dataclass
class SehenSettings:
    # Live-Sehen: Nova schaut (nur wenn du es einschaltest) auf deinen Bildschirm und/oder
    # durch deine Webcam und meldet sich von selbst, wenn etwas Wichtiges passiert.
    aktiv: bool = False                  # beim Start gleich einschalten (nur mit Zustimmung)
    quelle: str = "auto"                 # auto | bildschirm | webcam | handy | beides
    aufnahme: str = "auto"               # Bildschirm-Technik: auto | dxcam | mss
    fps: int = 15                        # Bilder pro Sekunde fuer die Aenderungserkennung (1-240)
    monitor: int = 0                     # 0 = Hauptbildschirm
    aufmerksamkeit: str = "normal"       # niedrig | normal | hoch (wie leicht sich Nova meldet)
    min_abstand_sekunden: int = 20       # so lange mindestens zwischen zwei Wortmeldungen
    max_weckungen_pro_stunde: int = 20   # hoechstens so viele Wortmeldungen pro Stunde (hart: 360)
    max_euro_pro_stunde: float = 0.30    # hoechstens so viel Kosten pro Stunde (Ollama: kostenlos)
    max_stunden: float = 3.0             # danach schaltet sich Live-Sehen von selbst aus
    bilder_an_ki: bool = True            # Modelle mit Augen bekommen einen verkleinerten Ausschnitt
    max_kante: int = 1280                # so gross hoechstens (laengste Seite in Pixeln)
    jpeg_qualitaet: int = 75
    ocr: bool = True                     # Text in geaenderten Bereichen erkennen (Windows-Texterkennung)
    ocr_sprache: str = "de-DE"
    sprechen: bool = True                # Wortmeldungen vorlesen (wenn Vorlesen/Jarvis an ist)
    bei_abwesenheit: bool = False        # auch im AFK-Modus zusehen (dann nur Text, keine Bilder)
    hotkey_pause: str = "Strg+Alt+Umschalt+S"  # weltweite Taste: sofort wegschauen / weiter
    ausnahmen: list = field(default_factory=list)  # weitere Programme (z.B. "banking.exe") oder Fenstertitel
    einverstanden_am: str = ""           # wann du zugestimmt hast (leer = noch nie)
    einverstanden_fuer: str = ""         # fuer welches Gehirn (Wechsel = neu fragen)


@dataclass
class SpielSettings:
    # Spielmodus: Nova spielt ein Einzelspieler-Spiel selbst (Maus/Tastatur nur im Spielfenster).
    # "normal" = du bist dabei, "nacht" = Spiel-AFK (laenger, ohne Fragen, mit Bericht am Morgen).
    max_stunden: float = 2.0
    max_euro: float = 1.0
    max_schritte: int = 300              # hoechstens so viele Zuege (ein Zug = ansehen, handeln, laufen lassen)
    nacht_max_stunden: float = 10.0
    nacht_max_euro: float = 5.0
    nacht_max_schritte: int = 3000
    laufen_sekunden: float = 10.0        # so lange laeuft das Spiel zwischen zwei Zuegen weiter
    max_aktionen_pro_zug: int = 6        # Werkzeug-Schritte (spiel_aktion ...) pro Zug
    stopp_taste: str = "Strg+Alt+Umschalt+P"  # weltweite Not-Aus-Taste
    screenshots_speichern: bool = True   # 3-5 Bilder des Spielfensters fuer den Bericht (workspace/spiele)
    erlaubte_spiele: list = field(default_factory=lambda: ["manor_lords"])
    quickload_erlaubt: bool = False      # im Notfall den letzten Spielstand laden (nur wenn das Spiel eine Taste hat)
    max_kante: int = 1280                # Bild an die KI: laengste Seite in Pixeln
    raster: bool = True                  # duennes Koordinaten-Raster ins Bild (hilft beim Zielen)
    warten_auf_spiel_sekunden: int = 300  # Spielfenster nicht vorne: so lange warten, dann Schluss
    neustart_nach_zuegen: int = 8        # danach frisches Gespraech aus Ziel + Tagebuch (spart Kosten)
    bei_mausbewegung_stoppen: bool = True  # bewegst du die Maus, haelt Nova an
    einverstanden_am: str = ""           # wann du dem Spielmodus zugestimmt hast (leer = noch nie)
    einverstanden_fuer: str = ""         # fuer welches Gehirn


@dataclass
class MemorySettings:
    db_path: str = "data/memory.sqlite3"
    max_facts_in_context: int = 60
    # Langzeit-Gedaechtnis an/aus (Owner 17.12.2026: "das Gedaechtnis auch deaktivieren koennen"). Aus: nichts
    # Gemerktes geht ins Gespraech, merken/erinnern sagen freundlich, dass es aus ist. Gespeichertes bleibt erhalten.
    aktiv: bool = True


@dataclass
class ConversationSettings:
    # Nach so vielen Nachrichten von DIR wird der Verlauf zusammengefasst.
    # Werkzeug-Schritte der KI zaehlen nicht mit.
    compact_after_messages: int = 40
    # Zusaetzlich zusammenfassen, wenn der Verlauf groesser als so viele Zeichen
    # wird (~4 Zeichen = 1 Token). Schuetzt vor zu vollem Kontext. 0 = aus.
    max_verlauf_zeichen: int = 400_000
    # So viele Werkzeug-Schritte darf die KI pro Nachricht machen, bevor sie
    # anhaelt und fragt, ob sie weitermachen soll. 0 = unbegrenzt (Standard):
    # sie arbeitet, bis sie fertig ist. Der Stopp-Knopf haelt jederzeit an.
    max_werkzeug_runden: int = 0
    # Am Schritt-Limit automatisch so oft weiterarbeiten, bevor sie nachfragt
    # (0 = immer nachfragen). Strg+C haelt jederzeit an.
    automatisch_weiter: int = 3
    # So viele Werkzeug-Schritte darf ein Helfer-Agent (agent_beauftragen) machen.
    # 0 = unbegrenzt (Standard, wie der Haupt-Loop) - der Agent arbeitet, bis er fertig ist;
    # einzige Bremse ist die Sackgassen-Erkennung, der Stopp-Knopf haelt jederzeit an.
    agent_runden: int = 0
    # Werkzeug-Grenze pro Nachricht, frei einstellbar (Owner 17.12.2026: "erweitere das Werkzeug-Limit pro Nachricht
    # (25) auf individualisierbare Menge"). 0 = unbegrenzt (Standard). Gilt fuer den Chat UND jeden AFK-Schritt;
    # die alten Felder max_werkzeug_runden ([conversation]) und max_werkzeug_schritte ([afk]) aus frueheren
    # Vorlagen (60 bzw. 25) zaehlen nicht mehr - sie wurden nie bewusst gewaehlt.
    werkzeug_grenze: int = 0
    # Auftragsliste (17.12.2026): Nova fuehrt Auftraege dauerhaft mit Strichliste (data/auftragsliste.json) und ruft
    # sich hoechstens alle N Nachrichten in Erinnerung, was offen ist (0 = nie; in jeder AFK-Runde immer).
    auftragsliste: bool = True
    auftraege_erinnern_alle: int = 10
    # Zwischenstaende bei groesseren Auftraegen: aus | chat | telegram | beides; hoechstens alle N Minuten eine
    # (Abschluss eines Auftrags kommt immer).
    zwischenstaende: str = "aus"
    zwischenstand_minuten: int = 5
    # Hintergrund-Modus: wenn an, uebernimmt Nova NICHT die echte Maus/Tastatur im Vordergrund
    # (maus_klick/tastatur_tippen/tastenkombination verweigern und verweisen auf Dienst-APIs), damit
    # Spielen/Schreiben nicht gestoert wird. Standard aus (= bisheriges Verhalten). (Wunsch AR, Stufe 1)
    hintergrund_modus: bool = False
    # Einwurf (Owner-Wunsch 17.12.2026): schreibst du, waehrend Nova an einer Aufgabe arbeitet, geht deine Nachricht
    # nach dem naechsten Arbeitsschritt gleich hinein (Sekunden) - auch vom Handy. Aus = wie frueher: sie wartet in
    # der Warteschlange, bis die ganze Aufgabe fertig ist. (assistant/einwurf.py)
    einwurf: bool = True
    # Erklaer-Modus: wenn an, erklaert Nova jeden Schritt zusaetzlich in einfachen Worten
    # (was sie gerade tut und warum), waehrend sie arbeitet. Standard aus. (Wunsch e, Lizenz-Zusatz)
    erklaer_modus: bool = False
    # Diskret arbeiten (Owner-Wunsch 14.12.2026): Aufgaben moeglichst ohne die echte Maus/Tastatur erledigen
    # (Dateien, Shell, Dienste, app_bedienen im Hintergrund); Vordergrund-Steuerung nur, wenn es anders nicht geht.
    # Zusehen auf Wunsch im Live-Fenster. Anders als der Hintergrund-Modus SPERRT das nichts - es ist eine Vorgabe.
    diskret: bool = True
    # Erfahrungsstufe: auto | anfaenger | fortgeschritten | experte. Steuert nur, wie Nova erklaert und wie
    # viel die Oberflaeche zeigt - nie Rechte. auto = Nova schaetzt selbst (bisheriges Verhalten).
    stufe: str = "auto"
    # Stillarbeits-Modus: wenn an, arbeitet Nova moeglichst ohne Zwischenfragen durch und sammelt
    # inhaltliche Rueckfragen gebuendelt fuers Ende. Sicherheits-Rueckfragen bleiben sofort. Standard aus.
    # (Wunsch d, Lizenz-Zusatz)
    still_modus: bool = False
    # Geld-Doppelblick: wenn an, rechnet Nova Geldbetraege/Rechnungen/Summen ein zweites Mal gegen,
    # bevor sie ein Ergebnis nennt, und weist auf Abweichungen hin. (Wunsch i; Standard AN auf Owner-Wunsch)
    geld_doppelblick: bool = True
    # Widerspruchs-Waechter: wenn an, meldet Nova, wenn eine neue Aussage ihrem gespeicherten Wissen
    # widerspricht, statt es stillschweigend zu uebernehmen. (Wunsch h; Standard AN auf Owner-Wunsch)
    widerspruch_melden: bool = True
    # Selbstpruefung: wenn an, prueft Nova ein groesseres Ergebnis in einem zweiten Durchgang gegen die
    # Aufgabe und nennt kurz den Beleg oder was offen bleibt. (Wunsch b; Standard AN auf Owner-Wunsch)
    selbstpruefung: bool = True
    # Auftrags-Mappe: wenn an, legt Nova bei groesseren Auftraegen eine Mappe im Arbeitsordner an
    # (Aufgabe, Zwischenstaende, Ergebnis mit Belegen). (Wunsch c; Standard AN auf Owner-Wunsch)
    auftrags_mappe: bool = True
    # Fallback-Kette: welche Gehirne der Reihe nach einspringen, wenn das aktive am Limit (Guthaben/
    # Kontingent leer) ist - vom besten zum naechstbesten. Leer = kein Wechsel (harter Stopp wie bisher).
    # Beispiel: "deepseek ollama" oder "deepseek, strata". Nur Gehirne mit Schluessel oder lokale
    # (ollama/strata) springen ein. Bei nicht laufendem lokalem Gehirn kommt ein freundlicher Hinweis.
    fallback_kette: str = ""
    # Werkzeuge sind UNBEGRENZT (Korrektur 03.12.2026): kein Budget, keine Zahlengrenze pro Antwort,
    # auch nicht im AFK-Modus. Nova nutzt so viele VERSCHIEDENE Werkzeuge, wie die Aufgabe braucht.
    # Einzige Bremse: die Sackgassen-Erkennung (assistant/sackgasse.py). Sie begrenzt nicht die Menge,
    # sondern stupst nur an, wenn sich DERSELBE Aufruf mit denselben Parametern und demselben Ergebnis
    # im Kreis dreht. Hier nur der An/Aus-Schalter dafuer.
    sackgasse: bool = True
    # Kraftstufe: steuert NUR Denk-Tiefe/Antwortlaenge ueber einen System-Prompt-Block (NICHT die
    # Werkzeugzahl). "sparflamme" (knapp), "normal" (Standard), "volle_kraft" (gruendlich/ausfuehrlich).
    kraftstufe: str = "normal"
    # "Extrem tief" nur fuer Programmier-Auftraege (Owner-Wunsch 16.12.2026): Code-Nachrichten laufen dann auf
    # der hoechsten Denkstufe des Gehirns, alles andere normal. /denken extrem coden bzw. Einstellungen.
    extrem_beim_coden: bool = False
    # Chat-Gedaechtnis (Owner-Wunsch 16.12.2026): Nova kennt kurz, was in deinen anderen Chats und im Entwickler-
    # Team zuletzt lief, und schlaegt vor, dort weiterzumachen. Einzelne Chats: "vergiss den Chat <Titel>".
    chat_gedaechtnis: bool = True
    # Neben-Novas (Owner-Wunsch 16.12.2026): mehrere Sachen parallel - "fragen" (einmal fragen, Standard), "immer"
    # (ohne Frage aufteilen, wenn sinnvoll), "aus". Im AFK-Modus teilt sie sich ohne Frage auf, wenn es hilft.
    parallel_arbeiten: str = "fragen"
    # Offline-Gehirn (Wunschliste 5): faellt das Internet weg, arbeitet Nova mit einem lokalen Modell (Ollama/Strata)
    # weiter und wechselt zurueck, sobald das Netz wieder da ist. "auto" (Standard) oder "aus".
    offline_gehirn: str = "auto"
    # Folgefehler-Kontrolle: Nach einer Reparatur auch nach Folgefehlern schauen, statt nur den einen
    # gemeldeten Punkt abzuhaken. "auto" (Standard: mit Vollzugriff wie "immer", sonst wie "fragen"),
    # "immer" (prueft/behebt immer selbst), "fragen" (kurze Zwischenfrage), "aus". Siehe
    # assistant/folgefehler.py. Steuert nur ueber einen System-Prompt-Block.
    folgefehler: str = "auto"
    # Schutzschild gegen Prompt-Injection (assistant/schutzschild.py): Steht Fremdinhalt (Web, Mail,
    # Bildschirm, Chats ...) im Kontext, werden Werkzeuge mit Seiteneffekt gesperrt oder brauchen ein
    # echtes Ja - abgestuft nach Modell-Vertrauen. "auto" (Standard), "streng" (nach Fremdinhalt nur
    # noch Lesen/Arbeitsordner, bleibt fuers ganze Gespraech belastet), "aus".
    schutzschild: str = "auto"
    # Kosten-Warnung (Auftrag 8 P2.3): Ab diesen aufgelaufenen Kosten pro Tag (in Euro) WARNT Nova einmal
    # taeglich. 0 = aus. Das ist bewusst nur eine WARNUNG, kein Stopp - Nova arbeitet immer weiter, und
    # die Werkzeugzahl bleibt unbegrenzt. Kostenlose Gehirne (Ollama/Strata) zaehlen nicht mit.
    kosten_warnung_eur: float = 0.0


@dataclass
class VoiceSettings:
    enabled: bool = False
    speak_responses: bool = False
    wake_word: str = ""
    # F2 = Sprechtaste: halten = sprechen, kurz druecken = Mikrofon an/aus.
    f2_aufnahme: bool = True
    # Nach F2/Mikrofon-Knopf das Gesprochene gleich abschicken (statt erst in die Eingabezeile)
    sofort_senden: bool = False
    # Spracherkennung: "auto" (Google, falls vorhanden, sonst Whisper),
    # "whisper" (offline, faster-whisper) oder "google" (online, kostenlos).
    erkennung: str = "auto"
    # Offline-Transkriptionsmodell (faster-whisper), gilt fuer Spracheingabe, Sprachmodus UND Mitschnitt:
    # "auto" = Nova waehlt (mit Grafikkarte large-v3-turbo, wenn schon da, sonst small/base - nie ein grosser
    # Download ohne Wunsch), "tiny"/"base" = schnell, "small"/"medium" = genauer, "large-v3-turbo" = Stufe
    # "beste" (~1,6 GB), "large-v3" = maximal. Umschalten: /sprache schnell | genau | beste.
    whisper_modell: str = "auto"
    # Wo Whisper rechnet: "auto" = Grafikkarte (NVIDIA/CUDA), wenn da und eingerichtet, sonst CPU; "cpu" = immer
    # Prozessor. Fehlt der Grafikkarte die cuBLAS-Bibliothek: /sprache gpu laden (einmalig ~553 MB).
    whisper_geraet: str = "auto"
    sprache: str = "de"
    # Live-Sprachmodus (Jarvis): Mitschrift waehrend des Sprechens (Vosk, offline),
    # Sprechpause bis zur Antwort, Dazwischenreden stoppt Nova.
    live_mitschrift: bool = True
    pause: float = 0.6
    unterbrechen: bool = True
    # True = den Satz zusaetzlich mit Google/Whisper erkennen (genauer, ~1 s langsamer)
    live_genau: bool = False
    # Wie tief Claude im Sprachmodus nachdenkt: "low" = schnell, "" = wie im Chat
    live_denktiefe: str = "low"
    live_modell: str = ""  # leer = passendes kleines Vosk-Modell zur Sprache
    # Welche Stimme vorliest: "frei" (kostenlose Computerstimme), "openai" oder
    # "elevenlabs" (realistisch, kostet Geld - OpenAI nutzt den ChatGPT-Schluessel).
    stimme: str = "frei"
    stimme_name: str = ""       # Name/ID der Stimme beim Anbieter (leer = Standard)
    stimme_modell: str = ""     # Modell erzwingen (leer = Standard des Anbieters)
    stimme_tempo: float = 1.0   # Sprechtempo (1.0 = normal)
    # Motor fuer Novas eigene Stimme: "eigen" = Novas eigene Sprach-Engine (ohne Zusatzprogramm, Standard),
    # "piper" = Piper 1.9 als eigenes Programm (Aussprache ueber espeak, ~77 MB mehr). Siehe nova_stimme.py.
    stimme_motor: str = "eigen"
    stimme_anweisung: str = ""  # nur OpenAI: Ton/Stil steuern ("sprich freundlich")


@dataclass
class UpdateSettings:
    # "automatisch" = neue Versionen selbst installieren, "fragen" = vorher fragen,
    # "aus" = nie nachschauen.
    modus: str = "automatisch"
    repo: str = "GermanClaude/Selbst-lernende-KI"
    # Leer = Standard-Branch des Repos (dort landen fertige Versionen).
    branch: str = ""
    pruefen_alle_stunden: int = 24
    alte_versionen_behalten: int = 5


@dataclass
class PermissionSettings:
    safe_mode: bool = True
    auto_confirm: bool = False
    workspace_root: str = ""
    allow_full_filesystem: bool = False
    use_quarantine: bool = True
    shell_allowlist: list[str] = field(default_factory=list)
    shell_denylist: list[str] = field(default_factory=list)
    # Auch bei auto_confirm nachfragen, bevor ein automatischer Start eingerichtet
    # oder die KI erneut gestartet wird (sonst oeffnen sich Fenster "von selbst").
    autostart_immer_fragen: bool = True
    # Folgenabschaetzung (assistant/folgen.py, nach dem Avast-Vorfall 18.12.2026): vor Eingriffen, die den
    # Windows-Start oder die Rettung gefaehrden (Treiber/Dienste entfernen, Startkonfiguration, Sicherheitssoftware
    # deinstallieren, ...), warnt Nova IMMER mit Klartext und fragt - auch im Rechte-Modus "alles" - und legt
    # vorher einen Wiederherstellungspunkt an; vor jedem Neustart prueft sie, ob Treiber-Reste den Start
    # verhindern wuerden. Im AFK-Modus macht sie so etwas nie. false = alter Stand (nur Protokoll).
    folgen_warnen: bool = True
    # Schluessel/Passwoerter in Befehls-Ausgaben schwaerzen, bevor sie die KI und den Chat erreichen
    # (assistant/geheimnisse.py ausgabe_schwaerzen). Novas EIGENE Schluessel werden immer geschwaerzt.
    ausgaben_schwaerzen: bool = True
    # Vollzugriff ("Stuetzraeder: alles"): hebt zusaetzlich die letzten Bremsen auf -
    # die Shell-Sperrliste und die Autostart-Rueckfrage. Dann darf die KI am ganzen PC
    # wirklich ALLES ohne Rueckfrage.
    vollzugriff: bool = False
    # AFK-Vollmacht: Darf die KI, waehrend du weg bist, EIGENSTAENDIG handeln (Dateien aendern,
    # Befehle ausfuehren, den PC/Maus/Tastatur steuern) - statt nur Vorschlaege zu schreiben?
    # Wirkt nur, wenn du Nova ohnehin volle Freiheit gegeben hast (Stuetzraeder "aus" oder "alles").
    # Automatische Starts bleiben im AFK immer gesperrt. false = AFK bleibt vorsichtig (nur Vorschlaege).
    afk_autonom: bool = True
    # Rechte-Modus: der klare 3-Stufen-Regler, der die vier Schalter oben verstaendlich zusammenfasst
    # (gesetzt ueber /rechte oder die Oberflaeche). Leer = die alten Einzelschalter gelten wie bisher.
    #   "streng" = Nova fragt vor JEDEM Schritt nach (auch beim Lesen); sie bleibt im Arbeitsordner.
    #   "mittel" = Nova arbeitet durch, fragt aber vor dem Loeschen und vor systemkritischen Befehlen
    #              (Registry, Dienste, Datentraeger, Herunterfahren, Autostart, Zugangsdaten).
    #   "alles"  = Vollzugriff: Nova fragt NICHTS mehr - auch nicht vor Loeschen/Systemeingriffen. Du
    #              traegst das Risiko; fuer Schaeden wird keine Haftung uebernommen.
    # Die Stufe spiegelt sich in safe_mode/auto_confirm/allow_full_filesystem/vollzugriff, damit AFK-Logik
    # und Anzeige stimmig bleiben. Die HARTEN Sperren (Novas eigene Geheimnisse, Journal/Papierkorb, Schutz
    # vor eingeschleusten Befehlen/Zugangsdaten-Abgriff) bleiben in JEDER Stufe bestehen.
    rechte_modus: str = ""


@dataclass
class OberflaecheSettings:
    # Sprache der App-Oberflaeche als ISO-Code (z.B. "en", "de", "es") oder "auto".
    # Standard "auto" = die Anzeigesprache von Windows (Owner-Entscheidung 09.12.2026); kennt Nova sie
    # nicht, gilt Englisch. Ein ausdruecklich gewaehlter Code bleibt immer, wie er ist.
    # Eine Sandbox-Nova erbt diese Einstellung von der echten Nova, von der sie gestartet wurde
    # (sandbox.py kopiert settings.toml und pinnt die Sprache) - sie faellt NICHT auf Englisch zurueck.
    sprache: str = "auto"


@dataclass
class Config:
    provider: ProviderSettings
    claude: ClaudeSettings
    deepseek: DeepSeekSettings
    ki: KISettings
    economy: EconomySettings
    prices: PriceSettings
    memory: MemorySettings
    conversation: ConversationSettings
    voice: VoiceSettings
    permissions: PermissionSettings
    persona_text: str
    values_text: str
    project_root: Path
    anthropic_api_key: str | None
    deepseek_api_key: str | None
    settings_file: Path | None = None  # tatsaechlich gelesene Einstellungsdatei
    # Optionale, NUR lokale Persona-Erweiterung (config/persona-extra.md, per .gitignore ausgeschlossen):
    # wird an die Persona angehaengt, falls vorhanden. Nie gebuendelt, nie im oeffentlichen Repo - so kann
    # EIN bestimmter PC einen eigenen Stil/Zusatz haben, ohne dass es andere Installationen bekommen.
    persona_extra_text: str = ""
    update: UpdateSettings = field(default_factory=UpdateSettings)
    style: StyleSettings = field(default_factory=StyleSettings)
    oberflaeche: OberflaecheSettings = field(default_factory=OberflaecheSettings)  # Sprache der App
    about: dict = field(default_factory=dict)  # "Ueber mich" (config/ueber_mich.json)
    provider_auto_switched: str = ""  # eingestelltes Gehirn hatte keinen Schluessel -> gewechselt
    afk: AfkSettings = field(default_factory=AfkSettings)
    gehirnwahl: GehirnwahlSettings = field(default_factory=GehirnwahlSettings)
    telefon: TelefonSettings = field(default_factory=TelefonSettings)
    bilder: BilderSettings = field(default_factory=BilderSettings)
    sehen: SehenSettings = field(default_factory=SehenSettings)
    bildschirm_gedaechtnis: BildschirmGedaechtnisSettings = field(default_factory=BildschirmGedaechtnisSettings)
    spiel_begleiter: SpielBegleiterSettings = field(default_factory=SpielBegleiterSettings)
    tresor: TresorSettings = field(default_factory=TresorSettings)
    preisfinder: PreisfinderSettings = field(default_factory=PreisfinderSettings)
    spiel: SpielSettings = field(default_factory=SpielSettings)
    feedback: FeedbackSettings = field(default_factory=FeedbackSettings)
    cloudflare_api_key: str | None = None  # Bildgenerator (optional, eigener Gratis-Schluessel)
    cloudflare_account_id: str | None = None
    ollama: OllamaSettings = field(default_factory=OllamaSettings)
    gemini: GeminiSettings = field(default_factory=GeminiSettings)
    gemini_api_key: str | None = None
    openai: OpenAISettings = field(default_factory=OpenAISettings)
    openai_api_key: str | None = None
    abliteration: AbliterationSettings = field(default_factory=AbliterationSettings)
    abliteration_api_key: str | None = None
    venice: VeniceSettings = field(default_factory=VeniceSettings)
    venice_api_key: str | None = None
    nanogpt: NanogptSettings = field(default_factory=NanogptSettings)
    nanogpt_api_key: str | None = None
    openrouter: OpenrouterSettings = field(default_factory=OpenrouterSettings)
    openrouter_api_key: str | None = None
    groq: GroqSettings = field(default_factory=GroqSettings)
    groq_api_key: str | None = None
    mammouth: MammouthSettings = field(default_factory=MammouthSettings)  # Aggregator: ein Schluessel, viele Modelle
    mammouth_api_key: str | None = None
    grok: GrokSettings = field(default_factory=GrokSettings)  # Grok (xAI), OpenAI-kompatibel
    grok_api_key: str | None = None
    nvidia: NvidiaSettings = field(default_factory=NvidiaSettings)  # NVIDIA NIM (Nemotron), OpenAI-kompatibel
    nvidia_api_key: str | None = None
    ionos: IonosSettings = field(default_factory=IonosSettings)  # IONOS AI Model Hub, OpenAI-kompatibel
    ionos_api_key: str | None = None
    strata: StrataSettings = field(default_factory=StrataSettings)  # lokale Engine, kein Schluessel
    tagesbrief: TagesbriefSettings = field(default_factory=TagesbriefSettings)  # kostenloser Tagesbrief
    schutz: SchutzSettings = field(default_factory=SchutzSettings)  # Schutzwaechter (Last, Schaden, Schadware)
    netz: NetzSettings = field(default_factory=NetzSettings)  # Nova-Netz (WLAN, Kopplung per Code)
    familie: FamilieSettings = field(default_factory=FamilieSettings)  # Familien-Verbindung (Code, Internet)
    elevenlabs_api_key: str | None = None  # nur fuer die realistische ElevenLabs-Stimme
    fishaudio_api_key: str | None = None  # nur fuer die realistische Fish-Audio-Stimme
    shodan_api_key: str | None = None  # eigener Shodan-Schluessel fuer die Geraete-/Sicherheitssuche

    # -- Komfort-Eigenschaften ---------------------------------------------
    @property
    def active_provider(self) -> str:
        return (self.provider.aktiv or "claude").strip().lower()

    @property
    def active_model(self) -> str:
        return self.model_of(self.active_provider)

    def model_of(self, provider: str) -> str:
        """Das eingestellte Modell eines Gehirns."""
        if provider == "deepseek":
            return self.deepseek.model
        if provider == "ollama":
            return self.ollama.model
        if provider == "gemini":
            return self.gemini.model
        if provider == "openai":
            return self.openai.model
        if provider == "abliteration":
            return self.abliteration.model
        if provider == "venice":
            return self.venice.model
        if provider == "nanogpt":
            return self.nanogpt.model
        if provider == "openrouter":
            return self.openrouter.model
        if provider == "groq":
            return self.groq.model
        if provider == "mammouth":
            return self.mammouth.model
        if provider == "grok":
            return self.grok.model
        if provider == "nvidia":
            return self.nvidia.model
        if provider == "ionos":
            return self.ionos.model
        if provider == "strata":
            return self.strata.model
        return self.claude.model

    @property
    def api_key(self) -> str | None:
        """Der Schluessel des aktiven Providers. Ollama/Strata brauchen keinen (Platzhalter)."""
        if self.active_provider == "ollama":
            return "ollama"
        if self.active_provider == "strata":
            return self.strata.token.strip() if self.strata.token.strip() else "strata"
        if self.active_provider == "gemini":
            return self.gemini_api_key
        if self.active_provider == "openai":
            return self.openai_api_key
        if self.active_provider == "abliteration":
            return self.abliteration_api_key
        if self.active_provider == "venice":
            return self.venice_api_key
        if self.active_provider == "nanogpt":
            return self.nanogpt_api_key
        if self.active_provider == "openrouter":
            return self.openrouter_api_key
        if self.active_provider == "groq":
            return self.groq_api_key
        if self.active_provider == "mammouth":
            return self.mammouth_api_key
        if self.active_provider == "grok":
            return self.grok_api_key
        if self.active_provider == "nvidia":
            return self.nvidia_api_key
        if self.active_provider == "ionos":
            return self.ionos_api_key
        return self.deepseek_api_key if self.active_provider == "deepseek" else self.anthropic_api_key

    @property
    def stimme_keys(self) -> dict:
        """Schluessel fuer die realistischen Stimmen (OpenAI nutzt den ChatGPT-Schluessel)."""
        return {"openai": self.openai_api_key, "elevenlabs": self.elevenlabs_api_key,
                "fishaudio": self.fishaudio_api_key}

    @property
    def kostenlos(self) -> bool:
        """Kostet das aktive Gehirn nichts? (Ollama/Strata laufen auf dem eigenen PC.)"""
        return self.active_provider in ("ollama", "strata")

    @property
    def compact_threshold(self) -> int:
        if self.economy.aktiv and self.economy.verlauf_kompakt_nach > 0:
            return self.economy.verlauf_kompakt_nach
        return self.conversation.compact_after_messages

    @property
    def workspace_path(self) -> Path:
        root = self.permissions.workspace_root.strip()
        path = Path(root).expanduser() if root else self.project_root / "workspace"
        path.mkdir(parents=True, exist_ok=True)
        return path.resolve()

    @property
    def sparsam(self) -> EconomySettings:
        """[sparsam] in settings.toml heisst im Programm economy (Einstellungs-Seite: sparsam.stufe)."""
        return self.economy

    def cost_estimate(self, input_full: int, cache_hit: int, output: int,
                      provider: str | None = None, model: str | None = None,
                      per_request: bool = False) -> tuple[float, float]:
        """Schaetzt die Kosten (USD, EUR) fuer die gegebenen Token-Zahlen.

        Bekannte Modelle haben ihre eigenen Preise (assistant/modelle.py); fuer andere
        gelten die Werte aus [preise]."""
        from .modelle import preise

        provider = provider or self.active_provider
        if model is None:
            model = self.model_of(provider)
        size = input_full + cache_hit if per_request else 0
        in_price, hit_price, out_price = (preise(provider, model, prompt_tokens=size)
                                          or self.prices.for_provider(provider))
        usd = (input_full * in_price + cache_hit * hit_price + output * out_price) / 1_000_000
        return (usd, usd * self.prices.usd_zu_eur)


def _read_text(path: Path, fallback: str = "") -> str:
    if not path.is_file():
        return fallback
    return path.read_bytes().decode("utf-8-sig", errors="replace")


def _load_about(path: Path) -> dict:
    import json

    try:
        data = json.loads(path.read_bytes().decode("utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return {k: str(v) for k, v in data.items() if isinstance(v, (str, int, float)) and str(v).strip()} \
        if isinstance(data, dict) else {}


def _first_existing(*paths: Path) -> Path | None:
    return next((p for p in paths if p.is_file()), None)


def save_env_value(root: Path, name: str, value: str) -> Path:
    """Schreibt NAME=wert in die .env im Programmordner (andere Zeilen bleiben erhalten)."""
    path = Path(root) / ".env"
    lines = path.read_bytes().decode("utf-8-sig", errors="replace").splitlines() if path.exists() else []
    entry = f"{name}={value}"
    pattern = re.compile(rf"^\s*(export\s+)?{re.escape(name)}\s*=")
    for i, line in enumerate(lines):
        if pattern.match(line):
            lines[i] = entry
            break
    else:
        lines.append(entry)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def toml_string(text: str) -> str:
    """Text als TOML-Zeichenkette (Anfuehrungszeichen, Backslashes usw. sicher maskiert)."""
    import json

    return json.dumps(str(text), ensure_ascii=False)


def save_setting(root: Path, section: str, key: str, value: str) -> Path:
    """Schreibt 'key = value' (TOML-Literal, z.B. 'true') dauerhaft in config/settings.toml.

    Kommentare und alles andere bleiben erhalten. Gibt den Pfad der Datei zurueck.
    """
    import re
    import shutil

    path = Path(root) / "config" / "settings.toml"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        example = _first_existing(path.with_name("settings.example.toml"),
                                  bundle_dir() / "config" / "settings.example.toml")
        if example:
            shutil.copyfile(example, path)
        else:
            path.write_text("", encoding="utf-8")
    lines = path.read_bytes().decode("utf-8-sig").splitlines(keepends=True)
    header = re.compile(r"^\s*\[([^\]]+)\]")
    entry = re.compile(rf"^\s*{re.escape(key)}\s*=")
    current, section_line, done = None, None, False
    for i, line in enumerate(lines):
        m = header.match(line)
        if m:
            current = m.group(1).strip()
            if current == section:
                section_line = i
            continue
        if current == section and entry.match(line):
            lines[i] = f"{key} = {value}\n"
            done = True
            break
    if not done:
        if section_line is not None:
            lines.insert(section_line + 1, f"{key} = {value}\n")
        else:
            lines.append(f"\n[{section}]\n{key} = {value}\n")
    text = "".join(lines)
    tomllib.loads(text)  # nie eine kaputte Datei schreiben
    # newline="": Zeilenenden so lassen, wie sie sind. Sonst macht Windows aus "\r\n"
    # beim Schreiben "\r\r\n" - und die Datei laesst sich nicht mehr lesen.
    path.write_text(text, encoding="utf-8", newline="")
    return path


def _load_toml(path: Path) -> dict[str, Any]:
    try:
        text = path.read_bytes().decode("utf-8-sig")
        try:
            return tomllib.loads(text)
        except tomllib.TOMLDecodeError:
            # Haeufigster Schaden: verdoppelte Zeilenenden ("\r\r\n", aelterer Fehler beim
            # Speichern unter Windows) - selbst reparieren statt nicht mehr zu starten.
            fixed = re.sub(r"\r+\n", "\n", text).replace("\r", "\n")
            if fixed == text:
                raise
            data = tomllib.loads(fixed)
            try:
                path.write_text(fixed, encoding="utf-8", newline="")
            except OSError:
                pass
            return data
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise ConfigError(
            f"Die Einstellungsdatei ist fehlerhaft und kann nicht gelesen werden:\n"
            f"  {path}\n  {exc}\n"
            "Pruefe die genannte Zeile (Anfuehrungszeichen, = und [Abschnitte])."
        ) from exc


def _merge(dc_instance: Any, data: dict[str, Any]) -> Any:
    """Uebernimmt bekannte Schluessel aus 'data' in eine Dataclass-Instanz."""
    for key, value in data.items():
        if hasattr(dc_instance, key):
            setattr(dc_instance, key, value)
    return dc_instance


def werkzeug_grenze_anwenden(cfg) -> int:
    """Die eine, frei einstellbare Werkzeug-Grenze ([conversation] werkzeug_grenze, 0 = unbegrenzt) auf Chat und
    AFK-Modus uebertragen. Alte Vorlagen-Werte (max_werkzeug_runden = 60, [afk] max_werkzeug_schritte = 25)
    ueberschreibt sie: die hatte niemand gewaehlt - beim Owner hielt Nova im AFK-Modus deshalb nach 25 Schritten."""
    try:
        grenze = max(0, min(100_000, int(getattr(cfg.conversation, "werkzeug_grenze", 0) or 0)))
    except (TypeError, ValueError):
        grenze = 0
    cfg.conversation.werkzeug_grenze = grenze
    cfg.conversation.max_werkzeug_runden = grenze
    afk = getattr(cfg, "afk", None)
    if afk is not None:
        afk.max_werkzeug_schritte = grenze
    return grenze


def load_config(project_root: Path | None = None) -> Config:
    """Laedt die komplette Konfiguration. Fehlt settings.toml, gelten Standardwerte."""
    root = (project_root or PROJECT_ROOT).resolve()
    _load_env_file(root / ".env")

    config_dir = root / "config"
    bundled = bundle_dir() / "config"  # Vorlagen in der .exe als letzte Rueckfallebene
    settings_path = _first_existing(
        config_dir / "settings.toml",
        config_dir / "settings.example.toml",
        bundled / "settings.example.toml",
    )
    raw: dict[str, Any] = _load_toml(settings_path) if settings_path else {}

    provider = _merge(ProviderSettings(), raw.get("provider", {}))
    claude = _merge(ClaudeSettings(), raw.get("claude", {}))
    deepseek = _merge(DeepSeekSettings(), raw.get("deepseek", {}))
    # Aeltere settings.toml enthalten die frueheren, zu kleinen Standardwerte
    # (aus settings.example.toml kopiert). Damit brechen grosse Dateien beim
    # Schreiben ab - also wie "nicht gesetzt" behandeln.
    if deepseek.max_tokens == 2048:
        deepseek.max_tokens = DeepSeekSettings.max_tokens
    if claude.max_tokens == 16000:
        claude.max_tokens = ClaudeSettings.max_tokens
    ki = _merge(KISettings(), raw.get("ki", {}))
    if ki.name.strip().lower() == "aria" and "bedeutung" not in raw.get("ki", {}):
        ki.name = DEFAULT_NAME  # frueherer Standardname -> neuer Name

    # Modell per Umgebungsvariable erzwingen (zielt auf den aktiven Provider).
    ollama = _merge(OllamaSettings(), raw.get("ollama", {}))
    gemini = _merge(GeminiSettings(), raw.get("gemini", {}))
    openai = _merge(OpenAISettings(), raw.get("openai", {}))
    abliteration = _merge(AbliterationSettings(), raw.get("abliteration", {}))
    venice = _merge(VeniceSettings(), raw.get("venice", {}))
    nanogpt = _merge(NanogptSettings(), raw.get("nanogpt", {}))
    openrouter = _merge(OpenrouterSettings(), raw.get("openrouter", {}))
    groq = _merge(GroqSettings(), raw.get("groq", {}))
    mammouth = _merge(MammouthSettings(), raw.get("mammouth", {}))
    grok = _merge(GrokSettings(), raw.get("grok", {}))
    nvidia = _merge(NvidiaSettings(), raw.get("nvidia", {}))
    ionos = _merge(IonosSettings(), raw.get("ionos", {}))
    strata = _merge(StrataSettings(), raw.get("strata", {}))
    if os.environ.get("KI_MODEL"):
        wanted = (provider.aktiv or "claude").strip().lower() if isinstance(provider.aktiv, str) else "claude"
        if wanted == "deepseek":
            deepseek.model = os.environ["KI_MODEL"]
        elif wanted == "ollama":
            ollama.model = os.environ["KI_MODEL"]
        elif wanted == "gemini":
            gemini.model = os.environ["KI_MODEL"]
        elif wanted == "openai":
            openai.model = os.environ["KI_MODEL"]
        elif wanted == "abliteration":
            abliteration.model = os.environ["KI_MODEL"]
        elif wanted == "venice":
            venice.model = os.environ["KI_MODEL"]
        elif wanted == "nanogpt":
            nanogpt.model = os.environ["KI_MODEL"]
        elif wanted == "openrouter":
            openrouter.model = os.environ["KI_MODEL"]
        elif wanted == "groq":
            groq.model = os.environ["KI_MODEL"]
        elif wanted == "mammouth":
            mammouth.model = os.environ["KI_MODEL"]
        elif wanted == "grok":
            grok.model = os.environ["KI_MODEL"]
        elif wanted == "nvidia":
            nvidia.model = os.environ["KI_MODEL"]
        elif wanted == "ionos":
            ionos.model = os.environ["KI_MODEL"]
        elif wanted == "strata":
            strata.model = os.environ["KI_MODEL"]
        else:
            claude.model = os.environ["KI_MODEL"]
    # Abgeschaltete DeepSeek-Namen (deepseek-chat/-reasoner) auf die aktuellen umstellen.
    from .modelle import (normalisiere_abliteration, normalisiere_claude, normalisiere_deepseek,
                          normalisiere_gemini, normalisiere_grok, normalisiere_groq, normalisiere_ionos,
                          normalisiere_nanogpt, normalisiere_nvidia, normalisiere_openai,
                          normalisiere_mammouth, normalisiere_openrouter,
                          normalisiere_ollama, normalisiere_strata, normalisiere_venice)

    normalisiere_deepseek(deepseek, denken_gesetzt="denken" in raw.get("deepseek", {}))
    normalisiere_claude(claude)
    normalisiere_ollama(ollama)
    normalisiere_gemini(gemini)
    normalisiere_openai(openai)
    normalisiere_abliteration(abliteration)
    normalisiere_venice(venice)
    normalisiere_nanogpt(nanogpt)
    normalisiere_openrouter(openrouter)
    normalisiere_groq(groq)
    normalisiere_mammouth(mammouth)
    normalisiere_grok(grok)
    normalisiere_nvidia(nvidia)
    normalisiere_ionos(ionos)
    normalisiere_strata(strata)

    cfg = Config(
        provider=provider,
        claude=claude,
        deepseek=deepseek,
        ki=ki,
        economy=_merge(EconomySettings(), raw.get("sparsam", {})),
        prices=_merge(PriceSettings(), raw.get("preise", {})),
        memory=_merge(MemorySettings(), raw.get("memory", {})),
        conversation=_merge(ConversationSettings(), raw.get("conversation", {})),
        voice=_merge(VoiceSettings(), raw.get("voice", {})),
        permissions=_merge(PermissionSettings(), raw.get("permissions", {})),
        persona_text=_read_text(config_dir / "persona.md") or _read_text(bundled / "persona.md"),
        # nur lokal (config_dir), NIE aus dem gebuendelten Paket - bleibt auf genau diesem PC.
        persona_extra_text=_read_text(config_dir / "persona-extra.md") or "",
        values_text=_read_text(config_dir / "werte.md") or _read_text(bundled / "werte.md"),
        project_root=root,
        anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY"),
        deepseek_api_key=os.environ.get("DEEPSEEK_API_KEY"),
        settings_file=settings_path,
        update=_merge(UpdateSettings(), raw.get("update", {})),
        style=_merge(StyleSettings(), raw.get("stil", {})),
        oberflaeche=_merge(OberflaecheSettings(), raw.get("oberflaeche", {})),
        about=_load_about(config_dir / "ueber_mich.json"),
        afk=_merge(AfkSettings(), raw.get("afk", {})),
        gehirnwahl=_merge(GehirnwahlSettings(), raw.get("gehirnwahl", {})),
        telefon=_merge(TelefonSettings(), raw.get("telefon", {})),
        bilder=_merge(BilderSettings(), raw.get("bilder", {})),
        sehen=_merge(SehenSettings(), raw.get("sehen", {})),
        bildschirm_gedaechtnis=_merge(BildschirmGedaechtnisSettings(), raw.get("bildschirm_gedaechtnis", {})),
        spiel_begleiter=_merge(SpielBegleiterSettings(), raw.get("spiel_begleiter", {})),
        tresor=_merge(TresorSettings(), raw.get("tresor", {})),
        preisfinder=_merge(PreisfinderSettings(), raw.get("preisfinder", {})),
        spiel=_merge(SpielSettings(), raw.get("spiel", {})),
        feedback=_merge(FeedbackSettings(), raw.get("feedback", {})),
        cloudflare_api_key=os.environ.get("CLOUDFLARE_AI_API_KEY") or None,
        cloudflare_account_id=os.environ.get("CLOUDFLARE_ACCOUNT_ID") or None,
        ollama=ollama,
        gemini=gemini,
        gemini_api_key=os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or None,
        openai=openai,
        openai_api_key=os.environ.get("OPENAI_API_KEY") or None,
        abliteration=abliteration,
        abliteration_api_key=os.environ.get("ABLITERATION_API_KEY") or None,
        venice=venice,
        venice_api_key=os.environ.get("VENICE_API_KEY") or None,
        nanogpt=nanogpt,
        nanogpt_api_key=os.environ.get("NANOGPT_API_KEY") or None,
        openrouter=openrouter,
        openrouter_api_key=os.environ.get("OPENROUTER_API_KEY") or None,
        groq=groq,
        groq_api_key=os.environ.get("GROQ_API_KEY") or None,
        mammouth=mammouth,
        mammouth_api_key=os.environ.get("MAMMOUTH_API_KEY") or None,
        grok=grok,
        grok_api_key=os.environ.get("XAI_API_KEY") or os.environ.get("GROK_API_KEY") or None,
        nvidia=nvidia,
        nvidia_api_key=os.environ.get("NVIDIA_API_KEY") or os.environ.get("NVIDIA_NIM_API_KEY") or None,
        ionos=ionos,
        ionos_api_key=os.environ.get("IONOS_API_KEY") or os.environ.get("IONOS_TOKEN") or None,
        strata=strata,
        tagesbrief=_merge(TagesbriefSettings(), raw.get("tagesbrief", {})),
        schutz=_merge(SchutzSettings(), raw.get("schutz", {})),
        netz=_merge(NetzSettings(), raw.get("netz", {})),
        familie=_merge(FamilieSettings(), raw.get("familie", {})),
        elevenlabs_api_key=os.environ.get("ELEVENLABS_API_KEY") or None,
        fishaudio_api_key=os.environ.get("FISHAUDIO_API_KEY") or None,
        shodan_api_key=os.environ.get("SHODAN_API_KEY") or None,
    )
    # Werkzeuge sind unbegrenzt (Owner-Wunsch 03.12.2026: keine Zahlengrenze mehr). Aeltere settings.toml
    # enthalten aber noch die frueheren Grenzen (z.B. max_werkzeug_runden = 60, agent_runden = 40) - die
    # Einstellung gibt es in der Oberflaeche nicht mehr, man kann sie dort also auch nicht zuruecksetzen.
    # Folge war: nach 4 x 60 Schritten hielt Nova an und wartete auf "weiter" - auch im AFK-Modus, wo
    # niemand "weiter" schreibt. Darum hier immer unbegrenzt; einzige Bremse bleibt die Sackgassen-Erkennung.
    werkzeug_grenze_anwenden(cfg)
    cfg.conversation.agent_runden = 0
    # Kraftstufe auf einen gueltigen Wert bringen (Werkzeuge sind unbegrenzt - kein Budget mehr).
    from . import kraftstufe as _kstufe
    cfg.conversation.kraftstufe = _kstufe.normalisiere_stufe(cfg.conversation.kraftstufe)
    # Folgefehler-Kontrolle auf einen gueltigen Wert bringen (auto/immer/fragen/aus).
    from . import folgefehler as _folge
    cfg.conversation.folgefehler = _folge.normalisiere(cfg.conversation.folgefehler)
    # Eingestelltes Gehirn ohne Schluessel, das andere hat einen (z.B. nur DEEPSEEK_API_KEY in
    # .env, aber aktiv = "claude"): automatisch das Gehirn nehmen, fuer das es einen Schluessel gibt.
    # Ollama braucht keinen Schluessel - es wird nur genommen, wenn du es selbst gewaehlt hast.
    keys = {"claude": cfg.anthropic_api_key, "deepseek": cfg.deepseek_api_key, "gemini": cfg.gemini_api_key,
            "openai": cfg.openai_api_key, "abliteration": cfg.abliteration_api_key,
            "venice": cfg.venice_api_key, "nanogpt": cfg.nanogpt_api_key,
            "openrouter": cfg.openrouter_api_key, "groq": cfg.groq_api_key,
            "mammouth": cfg.mammouth_api_key, "grok": cfg.grok_api_key,
            "nvidia": cfg.nvidia_api_key, "ionos": cfg.ionos_api_key}
    active = cfg.active_provider
    if active not in ("ollama", "strata") and not keys.get(active):
        other = next((name for name, key in keys.items() if key and name != active), None)
        if other:
            cfg.provider.aktiv = other
            cfg.provider_auto_switched = active
    # Relative Pfade gelten ab dem Programmordner, nicht ab dem aktuellen Verzeichnis.
    db_path = Path(cfg.memory.db_path).expanduser()
    if not db_path.is_absolute():
        cfg.memory.db_path = str(root / db_path)
    return cfg
