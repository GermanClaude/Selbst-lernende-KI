"""KI-Team- & allgemeiner Coding-Modus: mehrere Gehirne arbeiten GLEICHZEITIG an einer Aufgabe.

Grundidee: Das aktive Gehirn (Nova) ist Lead. Es zerlegt die Aufgabe in Teilaufgaben und verteilt
sie auf die verfuegbaren Gehirne - das aktive plus jedes mit hinterlegtem API-Schluessel (Claude,
DeepSeek, Gemini, ChatGPT, Grok ...). Die Teilaufgaben laufen PARALLEL und werden danach zu einem
Bericht je Gehirn zusammengefuehrt.

Ausbaustufen (alle additiv, Standard = wie bisher):
  * Routing: Jede Teilaufgabe bekommt eine Art (code/logik/kreativ/schnell/vision/lang/allgemein);
    mit `routing=True` wird sie dem dafuer STAERKSTEN freien Gehirn zugeteilt (verschiedene KIs,
    verschiedene Staerken -> schnell + passend).
  * Werkzeuge: `werkzeug_modus` = 'aus' (reines Denken, parallel - Nova setzt den Code danach selbst
    um), 'lesen' (nur-lesende Werkzeuge, parallel) oder 'voll' (volle Werkzeuge, duerfen auf den PC
    schreiben - aus Sicherheit NACHEINANDER und unter den normalen Berechtigungs-Rueckfragen).
  * Entwickler-Team (ECC-Rollen, Premium Max, assistant/ecc.py): `rollen` = Experten-Rollen. Der Lead
    stellt daraus das Team zusammen (bis zu 60 Teilaufgaben, mehrere je Gehirn), jede Teilaufgabe bekommt
    eine Rolle als System-Prompt. Drei Phasen nacheinander (1 planen, 2 umsetzen, 3 pruefen); innerhalb
    einer Phase parallel, jede spaetere Phase bekommt die Ergebnisse aller vorigen mit.

Die Logik ist in kleine, testbare Funktionen getrennt; Lead-Aufteilung und Provider-Bau sind
einspeisbar (Tests ohne Netz).
"""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import copy
import threading
from dataclasses import dataclass, field, replace
from typing import Callable

# Freundliche Namen der Gehirne (Provider-Schluessel -> Anzeigename).
GEHIRN_LABELS = {
    "claude": "Claude",
    "deepseek": "DeepSeek",
    "gemini": "Gemini",
    "openai": "ChatGPT",
    "ollama": "Ollama (lokal)",
    "strata": "Strata (lokal)",
    "abliteration": "Abliteration",
    "venice": "Venice",
    "nanogpt": "NanoGPT",
    "openrouter": "OpenRouter",
    "groq": "Groq",
    "mammouth": "Mammouth",
    "grok": "Grok",
    "nvidia": "NVIDIA (Nemotron)",
    "ionos": "IONOS",
}

# Welches config-Feld den Schluessel fuer welches Gehirn traegt (lokale Gehirne brauchen keinen).
_SCHLUESSEL_FELD = {
    "claude": "anthropic_api_key",
    "deepseek": "deepseek_api_key",
    "gemini": "gemini_api_key",
    "openai": "openai_api_key",
    "abliteration": "abliteration_api_key",
    "venice": "venice_api_key",
    "nanogpt": "nanogpt_api_key",
    "openrouter": "openrouter_api_key",
    "groq": "groq_api_key",
    "mammouth": "mammouth_api_key",
    "grok": "grok_api_key",
    "nvidia": "nvidia_api_key",
    "ionos": "ionos_api_key",
}

# Aufgaben-Arten und wofuer welches Gehirn tendenziell stark ist (grobe, pflegbare Heuristik).
ARTEN = ("code", "logik", "kreativ", "schnell", "vision", "lang", "allgemein")

STAERKEN = {
    "claude": ["code", "logik", "lang", "allgemein"],
    "openai": ["code", "logik", "kreativ", "allgemein"],
    "deepseek": ["code", "logik", "schnell"],
    "gemini": ["vision", "lang", "kreativ", "allgemein"],
    "grok": ["logik", "kreativ", "allgemein"],
    "nvidia": ["code", "logik", "allgemein"],
    "ionos": ["allgemein", "code"],
    "groq": ["schnell"],
    "mammouth": ["allgemein"],
    "openrouter": ["allgemein"],
    "venice": ["kreativ", "allgemein"],
    "nanogpt": ["allgemein"],
    "abliteration": ["allgemein"],
    "ollama": ["schnell", "allgemein"],
    "strata": ["schnell", "allgemein"],
}

# Hoechstens so viele Gehirne gleichzeitig (schont Verbindungen/Limits).
MAX_PARALLEL = 5
MAX_PHASE = 3      # Entwickler-Team: planen -> umsetzen -> pruefen
# Standard-Anzahl Denk-/Werkzeug-Schritte je Mitglied.
STANDARD_RUNDEN = 12
# aus = nur Text, lesen = nur lesende Werkzeuge, voll = Dateien mit den ueblichen Rueckfragen,
# frei = ohne Nachfrage nach den AFK-Regeln (nur neue Dateien im Arbeitsordner, nichts loeschen/ueberschreiben -
# ausser der Mensch hat Nova die AFK-Vollmacht gegeben).
WERKZEUG_MODI = ("aus", "lesen", "voll", "frei")
MAX_DURCHLAEUFE = 5
# Blickwinkel fuer mehrere Durchlaeufe derselben Teilaufgabe (breit gefaechert, dann immer tiefer).
BLICKWINKEL = (
    "Grundlage - vollstaendig, sauber und gut begruendet",
    "Kritisch - Risiken, Fehlerquellen, Sicherheit, Randfaelle",
    "Nutzer und Praxis - Bedienung, Alltag, Verstaendlichkeit, Wartung",
    "Alternativen - andere Ansaetze, kreative Ideen, Vor- und Nachteile",
    "Tiefe - Details, konkrete Schritte, Zahlen, offene Fragen",
)


def gehirn_label(name: str) -> str:
    """Anzeigename eines Gehirns (faellt auf den Schluessel zurueck)."""
    schluessel = (name or "").strip().lower()
    if schluessel.startswith("app:"):            # eine KI-App vom PC (assistant/ki_apps.py)
        from . import ki_apps

        return ki_apps.label(schluessel)
    return GEHIRN_LABELS.get(schluessel, schluessel or "?")


def staerken_von(name: str) -> list[str]:
    if str(name or "").startswith("app:"):
        from . import ki_apps

        return ki_apps.staerken(name)
    return STAERKEN.get(name, [])


def _fabrik(provider_factory, gehirn: str):
    """Woher kommt das Gehirn? Test-Fabrik > KI-App vom PC > normaler Anbieter."""
    if provider_factory is not None:
        return provider_factory
    if str(gehirn or "").startswith("app:"):
        from . import ki_apps

        return ki_apps.gehirn_fabrik
    from .providers import build_provider

    return build_provider


def verfuegbare_gehirne(config) -> list[str]:
    """Alle einsatzbereiten Gehirne: das aktive (laeuft nachweislich - auch lokal) plus jedes mit
    hinterlegtem API-Schluessel. Aktives zuerst; Reihenfolge stabil, keine Doppel."""
    aktiv = config.active_provider
    kandidaten: list[str] = [aktiv]
    for name, feld in _SCHLUESSEL_FELD.items():
        if name == aktiv:
            continue
        wert = getattr(config, feld, None)
        if wert and str(wert).strip():
            kandidaten.append(name)
    gesehen: set[str] = set()
    ergebnis: list[str] = []
    for n in kandidaten:
        if n and n not in gesehen:
            gesehen.add(n)
            ergebnis.append(n)
    return ergebnis


def beste_fuer(art: str, verfuegbar: list[str], belegt: list[str] | None = None) -> str | None:
    """Bestes verfuegbares Gehirn fuer eine Aufgaben-Art. 'belegt' (schon vergebene) ist nachrangig,
    damit sich die Arbeit verteilt. Faellt sinnvoll zurueck (passend -> frei -> irgendeins)."""
    art = (art or "allgemein").strip().lower()
    verfuegbar = [v for v in verfuegbar if v]
    if not verfuegbar:
        return None
    belegt = list(belegt or [])
    passend = [v for v in verfuegbar if art in staerken_von(v)]
    for kandidaten in (
        [v for v in passend if v not in belegt],
        passend,
        [v for v in verfuegbar if v not in belegt],
        verfuegbar,
    ):
        if kandidaten:
            return kandidaten[0]
    return verfuegbar[0]


@dataclass(frozen=True)
class Teilaufgabe:
    nr: int
    gehirn: str   # Provider-Schluessel
    auftrag: str
    art: str = "allgemein"
    rolle: str = ""   # Entwickler-Team: ECC-Rolle (z.B. 'python-reviewer'), "" = keine
    phase: int = 1    # Entwickler-Team: 1 = planen, 2 = umsetzen, 3 = pruefen (spaetere sehen die frueheren)


@dataclass
class Teilergebnis:
    nr: int
    gehirn: str
    auftrag: str
    text: str = ""
    fehler: str = ""
    sekunden: float = 0.0
    art: str = "allgemein"
    rolle: str = ""
    phase: int = 1
    hinweis: str = ""     # z.B. "Ersatz: DeepSeek ging nicht, Gemini hat uebernommen."


@dataclass
class TeamLauf:
    task: str
    mitglieder: list[str]
    teilaufgaben: list[Teilaufgabe] = field(default_factory=list)
    ergebnisse: list[Teilergebnis] = field(default_factory=list)
    hinweis: str = ""
    direktion: list[dict] = field(default_factory=list)   # Urteile der Ober-Direktorin je Phase

    @property
    def text(self) -> str:
        vor = (self.hinweis.strip() + "\n\n") if self.hinweis.strip() else ""
        text = vor + bericht(self.task, self.ergebnisse)
        for d in self.direktion:
            titel = "Abschluss-Urteil" if d.get("ende") else f"nach Phase {d.get('phase')}"
            text += f"\n\n--- Ober-Direktorin ({gehirn_label(d.get('gehirn', ''))}), {titel} ---\n{d.get('text', '')}"
        return text


# -- Aufteilen ---------------------------------------------------------------

def _json_block(roh: str) -> str:
    """Zieht den ersten [...]-Block aus einem Text (der Lead schreibt evtl. Prosa drumherum)."""
    if not roh:
        return ""
    anfang = roh.find("[")
    ende = roh.rfind("]")
    if anfang != -1 and ende != -1 and ende > anfang:
        return roh[anfang:ende + 1]
    return roh


def plan_aus_json(roh: str, mitglieder: list[str], rollen_namen: set[str] | None = None,
                  max_teile: int | None = None) -> list[Teilaufgabe]:
    """Macht aus der Lead-Antwort eine Liste von Teilaufgaben.

    Erwartet ein JSON-Array {"gehirn", "auftrag", "art"(optional), "rolle"/"phase" (Entwickler-Team)}.
    Unbekannte Gehirne werden der Reihe nach verteilt; unbekannte Arten -> 'allgemein'; unbekannte Rollen
    fallen weg (rollen_namen = erlaubte Rollen). Kaputtes JSON -> leere Liste (Rueckfall)."""
    namen = [m.strip().lower() for m in mitglieder if m and m.strip()]
    if not namen:
        return []
    try:
        daten = json.loads(_json_block(roh))
    except (ValueError, TypeError):
        return []
    if not isinstance(daten, list):
        return []
    aufgaben: list[Teilaufgabe] = []
    for eintrag in daten:
        if not isinstance(eintrag, dict):
            continue
        auftrag = str(eintrag.get("auftrag") or eintrag.get("aufgabe") or eintrag.get("task") or "").strip()
        if not auftrag:
            continue
        gehirn = str(eintrag.get("gehirn") or eintrag.get("brain") or "").strip().lower()
        if gehirn not in namen:
            gehirn = namen[len(aufgaben) % len(namen)]
        art = str(eintrag.get("art") or eintrag.get("typ") or "allgemein").strip().lower()
        if art not in ARTEN:
            art = "allgemein"
        rolle = ""
        if rollen_namen:
            rolle = str(eintrag.get("rolle") or eintrag.get("role") or eintrag.get("agent") or "").strip().lower()
            rolle = rolle.removesuffix(".md") if rolle.removesuffix(".md") in rollen_namen else ""
        try:
            phase = max(1, min(int(eintrag.get("phase") or 1), MAX_PHASE))
        except (TypeError, ValueError):
            phase = 1
        aufgaben.append(Teilaufgabe(nr=len(aufgaben) + 1, gehirn=gehirn, auftrag=auftrag, art=art,
                                    rolle=rolle, phase=phase))
        if max_teile and len(aufgaben) >= max_teile:
            break
    return aufgaben


def gleichverteilung(task: str, mitglieder: list[str]) -> list[Teilaufgabe]:
    """Rueckfall ohne Lead: jedes Gehirn bearbeitet die ganze Aufgabe (verschiedene Blickwinkel)."""
    namen = [m.strip().lower() for m in mitglieder if m and m.strip()]
    sauber = (task or "").strip()
    return [Teilaufgabe(nr=i + 1, gehirn=m, auftrag=sauber) for i, m in enumerate(namen)]


def route(teilaufgaben: list[Teilaufgabe], mitglieder: list[str]) -> list[Teilaufgabe]:
    """Teilt jede Teilaufgabe dem fuer ihre Art staerksten, moeglichst freien Gehirn zu."""
    belegt: list[str] = []
    neu: list[Teilaufgabe] = []
    for a in teilaufgaben:
        g = beste_fuer(a.art, mitglieder, belegt) or a.gehirn
        belegt.append(g)
        neu.append(Teilaufgabe(nr=a.nr, gehirn=g, auftrag=a.auftrag, art=a.art, rolle=a.rolle, phase=a.phase))
    return neu


def entwickler_aufteilungs_prompt(task: str, mitglieder: list[str], rollen: list, max_teile: int,
                                 mit_art: bool = False) -> str:
    """System-Prompt fuer den Lead im Entwickler-Team: Team aus ECC-Rollen zusammenstellen."""
    from . import ecc

    liste = "\n".join(f"- {gehirn_label(m)} (Schluessel: {m})" for m in mitglieder)
    art_feld = ', "art": "<' + "|".join(ARTEN) + '>"' if mit_art else ""
    return (
        "Du leitest ein Entwickler-Team aus Experten-Rollen (ECC). Stelle fuer die Aufgabe das passende Team "
        "zusammen: zerlege sie in klar abgegrenzte Teilaufgaben und gib jeder die passende Rolle aus dem "
        f"Katalog. Hoechstens {max_teile} Teilaufgaben - nur so viele wie die Aufgabe wirklich braucht (kleine "
        "Aufgabe = kleines Team). Ein Gehirn darf mehrere Teilaufgaben bekommen; verteile sie gleichmaessig.\n"
        "Drei Phasen laufen NACHEINANDER, innerhalb einer Phase alle Teilaufgaben GLEICHZEITIG - also darf keine "
        "Teilaufgabe auf eine andere derselben Phase warten: phase 1 = planen/entwerfen (z.B. planner, "
        "architect); phase 2 = umsetzen (bekommt die Ergebnisse aus Phase 1 automatisch mit; fuer das eigentliche "
        "Schreiben 'rolle' leer lassen oder eine passende Fach-Rolle); phase 3 = pruefen (Code-/Sicherheits-/"
        "Sprach-Pruefer, Tests - bekommt alles davor). Soll etwas gebaut, geschrieben oder geaendert werden, "
        "gibt es IMMER mindestens eine Umsetzungs-Teilaufgabe in phase 2 - Planer liefern keinen fertigen Code, "
        "Pruefer pruefen nur, was in phase 2 entstanden ist. Reine Pruef- oder Beratungsaufgaben brauchen keine "
        "Umsetzung. Passe Sprach-Spezialisten an die Technik an (z.B. python-reviewer bei Python).\n\n"
        f"Verfuegbare Gehirne:\n{liste}\n\n"
        f"Rollen-Katalog (name: wofuer):\n{ecc.katalog_text(rollen)}\n\n"
        f"Aufgabe:\n{task}\n\n"
        "Antworte AUSSCHLIESSLICH mit einem JSON-Array, nichts davor oder danach, im Format:\n"
        '[{"rolle": "<name aus dem Katalog>", "gehirn": "<schluessel>", "phase": 1, '
        '"auftrag": "<genaue Teilaufgabe mit allem Noetigen>"' + art_feld + "}]"
    )


def aufteilungs_prompt(task: str, mitglieder: list[str], mit_art: bool = False) -> str:
    """System-Prompt fuer den Lead, der die Aufgabe in JSON-Teilaufgaben zerlegt."""
    liste = "\n".join(f"- {gehirn_label(m)} (Schluessel: {m})" for m in mitglieder)
    art_satz = ""
    art_feld = ""
    if mit_art:
        art_satz = (" Gib zu jeder Teilaufgabe eine 'art' aus " + ", ".join(ARTEN) + " an, damit sie "
                    "dem passenden Gehirn zugeteilt werden kann.")
        art_feld = ', "art": "<eine der Arten>"'
    return (
        "Du bist der Teamleiter mehrerer KI-Gehirne. Zerlege die Aufgabe in klar abgegrenzte "
        f"Teilaufgaben - hoechstens {len(mitglieder)}, moeglichst eine je Gehirn, ohne "
        "Ueberschneidung, sodass die Teile zusammen die ganze Aufgabe abdecken." + art_satz + "\n\n"
        f"Verfuegbare Gehirne:\n{liste}\n\n"
        f"Aufgabe:\n{task}\n\n"
        "Antworte AUSSCHLIESSLICH mit einem JSON-Array, nichts davor oder danach, im Format:\n"
        '[{"gehirn": "<schluessel>", "auftrag": "<genaue Teilaufgabe mit allem Noetigen>"' + art_feld + "}]"
    )


def mitglied_prompt(gehirn: str, mit_werkzeugen: bool = False, rolle=None) -> str:
    """System-Prompt fuer ein einzelnes Team-Mitglied (rolle = ECC-Rolle im Entwickler-Team)."""
    zusatz = ""
    if rolle is not None:
        from . import ecc

        zusatz = ecc.mitglied_rollentext(rolle)
    return _mitglied_basis(gehirn, mit_werkzeugen) + zusatz


def _mitglied_basis(gehirn: str, mit_werkzeugen: bool) -> str:
    basis = (
        f"Du bist '{gehirn_label(gehirn)}', ein Mitglied in einem Team aus mehreren KI-Gehirnen. "
        "Ihr arbeitet gemeinsam an einem Projekt; du hast eine klar umrissene Teilaufgabe bekommen. "
        "Erledige NUR deine Teilaufgabe, so konkret und brauchbar wie moeglich. "
    )
    if mit_werkzeugen:
        return basis + ("Du hast Werkzeuge (Dateien/Shell im Rahmen der Berechtigungen) - setze sie "
                        "gezielt ein, um deine Teilaufgabe WIRKLICH umzusetzen. Fasse am Ende klar "
                        "zusammen, was du getan bzw. erstellt hast und wo.")
    return basis + ("Liefere ein eigenstaendiges, fertiges Ergebnis (nicht 'ich wuerde ...', sondern "
                    "das Ergebnis selbst; bei Code den vollstaendigen Code). Du hast keine Werkzeuge - "
                    "arbeite aus deinem Wissen und fasse dich am Ende klar zusammen.")


# -- Zusammenfuehren ---------------------------------------------------------

def bericht(task: str, ergebnisse: list[Teilergebnis]) -> str:
    """Fuehrt die Teilergebnisse zu einem lesbaren Bericht je Gehirn zusammen."""
    kopf = f"KI-Team-Ergebnis fuer: {(task or '').strip()}"
    teile = [kopf]
    for e in sorted(ergebnisse, key=lambda x: x.nr):
        art = f" | {e.art}" if e.art and e.art != "allgemein" else ""
        rolle = f" | Rolle: {e.rolle}" if e.rolle else ""
        phase = f" | Phase {e.phase}" if e.phase >= 2 else ""
        titel = f"--- [{e.nr}] {gehirn_label(e.gehirn)}{rolle}{phase}{art} ---"
        if e.fehler:
            teile.append(f"{titel}\nTeilaufgabe: {e.auftrag}\n(FEHLER: {e.fehler})")
        else:
            inhalt = e.text.strip() or "(keine Antwort)"
            teile.append(f"{titel}\nTeilaufgabe: {e.auftrag}\n{inhalt}")
    return "\n\n".join(teile)


# -- Lauf --------------------------------------------------------------------

def _melde(on_event: Callable[[str], None] | None, text: str) -> None:
    if on_event is None:
        return
    try:
        on_event(text)
    except Exception:  # noqa: BLE001 - eine kaputte Anzeige darf den Lauf nicht stoppen
        pass


def _schritt(on_schritt: Callable[[dict], None] | None, daten: dict) -> None:
    """Strukturierte Fortschritts-Meldung (fuer den Reiter 'Entwickler-Team'); Fehler der Anzeige stoppen nichts."""
    if on_schritt is None:
        return
    try:
        on_schritt(daten)
    except Exception:  # noqa: BLE001
        pass


def _nutzung(on_nutzung, prov) -> None:
    """Verbrauch eines Team-Gehirns melden (zaehlt zur Sitzung, damit die Kosten-Anzeige stimmt)."""
    if on_nutzung is None:
        return
    try:
        u = getattr(prov, "usage", None)
        if u is not None:
            on_nutzung(u)
    except Exception:  # noqa: BLE001
        pass


def _lead_splitter(config, registry, tool_ctx, provider_factory, mit_art=False, rollen=None,
                   max_teile: int | None = None, on_nutzung=None):
    """Baut einen Aufteiler, der den Lead (aktives Gehirn) nach den Teilaufgaben fragt."""

    def split(task: str, mitglieder: list[str]) -> list[Teilaufgabe]:
        from .providers import build_provider

        factory = provider_factory or build_provider
        if rollen:
            prompt = entwickler_aufteilungs_prompt(task, mitglieder, rollen, max_teile or 8, mit_art=mit_art)
        else:
            prompt = aufteilungs_prompt(task, mitglieder, mit_art=mit_art)
        lead = factory(config, prompt, registry, tool_ctx, client=None)
        try:
            roh = lead.respond(
                "Zerlege die Aufgabe jetzt wie beschrieben und antworte nur mit dem JSON-Array.",
                max_tool_rounds=1,
                announce_limit=False,
                allow_tools=False,
            )
        finally:
            _nutzung(on_nutzung, lead)
        roh = roh or getattr(lead, "last_text", "") or ""
        namen = {r.name for r in rollen} if rollen else None
        return plan_aus_json(roh, mitglieder, rollen_namen=namen, max_teile=max_teile)

    return split


def _fuehre_mitglied_aus(config, registry, tool_ctx, aufgabe: Teilaufgabe, provider_factory,
                         agent_runden: int, cancel_event=None, wait_fn=None,
                         allow_tools: bool = False, mit_werkzeugen: bool = False, rolle=None,
                         kontext: str = "", on_nutzung=None) -> Teilergebnis:
    start = time.monotonic()
    prov = None
    try:
        factory = _fabrik(provider_factory, aufgabe.gehirn)
        prov = factory(config, mitglied_prompt(aufgabe.gehirn, mit_werkzeugen, rolle), registry, tool_ctx,
                       client=None, provider_name=aufgabe.gehirn)
        if cancel_event is not None:
            try:
                prov.cancel_event = cancel_event
            except Exception:  # noqa: BLE001
                pass
        if wait_fn is not None:
            try:
                prov.wait_fn = wait_fn
            except Exception:  # noqa: BLE001
                pass
        auftrag = aufgabe.auftrag + (f"\n\n{kontext}" if kontext else "")
        text = prov.respond(auftrag, max_tool_rounds=agent_runden,
                            announce_limit=False, allow_tools=allow_tools)
        text = text or getattr(prov, "last_text", "") or ""
        fehler = ""
        if not text.strip() and not (cancel_event is not None and cancel_event.is_set()):
            # Viele Anbieter schlucken API-Fehler (Limit, Guthaben, falscher Schluessel) und liefern nichts.
            fehler = ("Keine Antwort erhalten (Guthaben/Limit erschoepft oder nicht erreichbar)."
                      if getattr(prov, "quota_erschoepft", False) else "Keine Antwort erhalten (Gehirn nicht erreichbar?).")
        return Teilergebnis(nr=aufgabe.nr, gehirn=aufgabe.gehirn, auftrag=aufgabe.auftrag,
                           text=text, fehler=fehler, sekunden=time.monotonic() - start, art=aufgabe.art,
                           rolle=aufgabe.rolle, phase=aufgabe.phase)
    except Exception as exc:  # noqa: BLE001 - ein Gehirn darf das Team nicht sprengen
        return Teilergebnis(nr=aufgabe.nr, gehirn=aufgabe.gehirn, auftrag=aufgabe.auftrag,
                           fehler=f"{type(exc).__name__}: {exc}", sekunden=time.monotonic() - start,
                           art=aufgabe.art, rolle=aufgabe.rolle, phase=aufgabe.phase)
    finally:
        _nutzung(on_nutzung, prov)


MAX_KONTEXT = 40_000   # Zeichen aus den vorigen Phasen, die eine spaetere Phase mitbekommt


def vorige_kontext(ergebnisse: list[Teilergebnis], grenze: int = MAX_KONTEXT) -> str:
    """Was eine spaetere Phase (umsetzen/pruefen) aus den vorigen mitbekommt - gekuerzt, wenn zu lang."""
    teile = []
    for e in sorted(ergebnisse, key=lambda x: x.nr):
        if e.fehler or not e.text.strip():
            continue
        teile.append(f"[{e.nr}] {e.rolle or gehirn_label(e.gehirn)} - Teilaufgabe: {e.auftrag}\n{e.text.strip()}")
    if not teile:
        return ""
    text = "\n\n".join(teile)
    if len(text) > grenze:
        text = text[:grenze] + "\n[... gekuerzt]"
    return ("ERGEBNISSE DES TEAMS AUS DEN VORIGEN PHASEN (darauf baust du auf bzw. das pruefst du):\n"
            + text)


def afk_kontext(tool_ctx):
    """Werkzeug-Kontext fuer 'ohne Nachfrage': eine EIGENE Kopie der Rechte im AFK-Rahmen. Keine Rueckfragen;
    erlaubt ist, was im AFK-Modus erlaubt ist (normal: nur neue Dateien im Arbeitsordner, nichts ueberschreiben oder
    loeschen; mit der AFK-Vollmacht des Menschen mehr). Die echten Rechte der App bleiben unveraendert."""
    pm = getattr(tool_ctx, "permissions", None)
    if pm is None or not hasattr(pm, "begin_away"):
        return tool_ctx
    rechte = copy.copy(pm)
    rechte.begin_away(darf_loeschen=False)
    ctx = copy.copy(tool_ctx)
    try:
        ctx.permissions = rechte
    except Exception:  # noqa: BLE001 - unveraenderlicher Kontext: lieber gar keine Werkzeuge
        return None
    return ctx


def durchlauf_auftrag(auftrag: str, nr: int, gesamt: int, bisher: str = "") -> str:
    """Auftrag fuer Durchlauf nr von gesamt: jeder Durchlauf hat einen eigenen Blickwinkel und baut auf den
    vorigen auf - so wird das Feld breit abgedeckt und immer detaillierter."""
    blick = BLICKWINKEL[(nr - 1) % len(BLICKWINKEL)]
    text = f"{auftrag}\n\nDURCHLAUF {nr} VON {gesamt} - Blickwinkel: {blick}."
    if bisher:
        if len(bisher) > 12_000:
            bisher = "[... gekuerzt]\n" + bisher[-12_000:]
        text += ("\nDeine bisherigen Durchlaeufe:\n" + bisher + "\n\nErgaenze, was noch fehlt, korrigiere Fehler und geh "
                 "tiefer ins Detail. Wiederhole nichts, was schon gut gesagt ist.")
    else:
        text += " Arbeite breit und gruendlich - die naechsten Durchlaeufe vertiefen andere Blickwinkel."
    return text


DIREKTION_PROMPT = (
    "Du bist die Ober-Direktorin: eine zweite, unabhaengige Nova, die ein KI-Entwicklerteam und dessen Leiterin "
    "kontrolliert. Du arbeitest nicht selbst mit, du pruefst. Antworte knapp und konkret auf Deutsch:\n"
    "1) Urteil in einem Satz (gut / brauchbar mit Maengeln / ungenuegend).\n"
    "2) Was fehlt oder ist falsch (Stichpunkte, mit Bezug auf die Nummern [n]).\n"
    "3) Klare Anweisungen fuer die naechste Phase bzw. fuer die Nachbesserung.\n"
    "Sei ehrlich - lobe nichts, was nicht stimmt.")


def _direktion(config, registry, tool_ctx, provider_factory, gehirn: str, task: str, phase: int,
               ergebnisse: list["Teilergebnis"], ende: bool, on_nutzung=None) -> str:
    factory = _fabrik(provider_factory, gehirn)
    prov = None
    try:
        prov = factory(config, DIREKTION_PROMPT, registry, tool_ctx, client=None, provider_name=gehirn)
        was = "das GESAMTE Ergebnis (Abschluss)" if ende else f"die Ergebnisse von Phase {phase}"
        text = prov.respond(f"AUFGABE DES TEAMS:\n{task}\n\nPruefe {was}.\n\n{vorige_kontext(ergebnisse, 30_000)}",
                            max_tool_rounds=1, announce_limit=False, allow_tools=False)
        return (text or getattr(prov, "last_text", "") or "").strip()
    finally:
        _nutzung(on_nutzung, prov)


def _mitglieder_registry(registry, werkzeug_modus: str):
    """Die Werkzeuge, die die Mitglieder bekommen (je nach Modus)."""
    if werkzeug_modus == "lesen" and registry is not None:
        try:
            from .tools import READ_ONLY_TOOLS, subset
            return subset(registry, READ_ONLY_TOOLS)
        except Exception:  # noqa: BLE001
            return registry
    return registry


def umsetzung_ergaenzen(teilaufgaben: list[Teilaufgabe], task: str, mitglieder: list[str],
                        max_teile: int | None) -> list[Teilaufgabe]:
    """Sicherheitsnetz fuers Entwickler-Team: Plant der Lead (Phase 1) und laesst pruefen (Phase 3), vergisst
    aber das Umsetzen (Phase 2), pruefen die Pruefer etwas, das es nicht gibt. Dann kommt eine Umsetzungs-
    Teilaufgabe dazu; passt sie nicht mehr unter die Grenze, faellt eine aus der groessten Phase weg."""
    phasen = {a.phase for a in teilaufgaben}
    if not (1 in phasen and 3 in phasen) or 2 in phasen or not mitglieder:
        return teilaufgaben
    aus = list(teilaufgaben)
    if max_teile and len(aus) >= max_teile:
        zaehl = {p: sum(1 for a in aus if a.phase == p) for p in (1, 3)}
        weg_phase = 3 if zaehl[3] > zaehl[1] else 1
        weg = max((a for a in aus if a.phase == weg_phase), key=lambda a: a.nr)
        aus.remove(weg)
    nr = max((a.nr for a in aus), default=0) + 1
    aus.append(Teilaufgabe(nr=nr, gehirn=mitglieder[0], phase=2, art="code",
                           auftrag=("Setze die Aufgabe nach dem Plan aus Phase 1 vollstaendig um (fertiger Code bzw. "
                                    f"fertiges Ergebnis, nicht nur Skizzen):\n{task}")))
    return sorted(aus, key=lambda a: (a.phase, a.nr))


def team_ausfuehren(config, registry, tool_ctx, task: str, *, mitglieder: list[str] | None = None,
                    splitter=None, provider_factory=None, agent_runden: int = STANDARD_RUNDEN,
                    max_parallel: int = MAX_PARALLEL, cancel_event=None, wait_fn=None,
                    routing: bool = False, werkzeug_modus: str = "aus",
                    on_event: Callable[[str], None] | None = None, rollen: list | None = None,
                    max_teilaufgaben: int | None = None,
                    on_schritt: Callable[[dict], None] | None = None, on_nutzung=None,
                    ersatz: bool = False, durchlaeufe: int = 1, direktorin: bool = False,
                    zusatz_mitglieder: list[str] | None = None) -> TeamLauf:
    """Fuehrt das Team aus: aufteilen (Lead), ggf. Routing aufs staerkste Gehirn, parallel (oder bei
    vollen Werkzeugen nacheinander) bearbeiten, zusammenfuehren.

    splitter/provider_factory sind fuer Tests einspeisbar. Ein Fehler eines einzelnen Gehirns wird
    aufgefangen und als Teil des Berichts ausgewiesen. on_schritt bekommt strukturierte Meldungen
    (art = aufteilen / plan / phase / start / fertig) fuer eine Live-Anzeige; on_nutzung(usage) bekommt den
    Verbrauch jedes beteiligten Gehirns (Lead + Mitglieder), damit er zur Sitzung zaehlt.

    ersatz: faellt ein Gehirn aus (Fehler oder keine Antwort), uebernimmt das naechstbeste passende - und das
    kaputte bekommt in diesem Lauf keine weiteren Aufgaben. durchlaeufe (1..5): jede Teilaufgabe der ersten
    Phase (Planen/Erforschen) mehrmals aus verschiedenen Blickwinkeln, jeder Durchlauf baut auf den vorigen
    auf. direktorin: eine zweite Nova (moeglichst ein anderes Gehirn) prueft nach jeder Phase und am Ende;
    ihre Hinweise bekommt die naechste Phase mit."""
    task = (task or "").strip()
    if not task:
        return TeamLauf(task=task, mitglieder=[], hinweis="Keine Aufgabe angegeben.")

    modus = (werkzeug_modus or "aus").strip().lower()
    if modus not in WERKZEUG_MODI:
        modus = "aus"
    m_ctx = tool_ctx
    if modus == "frei":
        m_ctx = afk_kontext(tool_ctx)
        if m_ctx is None and tool_ctx is not None:   # Rechte nicht abtrennbar: lieber nur Text
            modus, m_ctx = "aus", tool_ctx
    mit_werkzeugen = modus != "aus"
    allow_tools = mit_werkzeugen
    try:
        durchlaeufe = max(1, min(int(durchlaeufe or 1), MAX_DURCHLAEUFE))
    except (TypeError, ValueError):
        durchlaeufe = 1

    if mitglieder is None:
        mitglieder = verfuegbare_gehirne(config)
    else:
        mitglieder = [m.strip().lower() for m in mitglieder if m and m.strip()]
    # KI-Apps vom PC (app:<id>) arbeiten als weitere Mitglieder mit - nie als Leiterin (mitglieder[0]).
    for z in zusatz_mitglieder or []:
        z = str(z or "").strip().lower()
        if z and z not in mitglieder:
            mitglieder.append(z)

    lauf = TeamLauf(task=task, mitglieder=list(mitglieder))
    if not mitglieder:
        lauf.hinweis = "Kein Gehirn verfuegbar."
        return lauf
    if len(mitglieder) == 1:
        lauf.hinweis = (f"Nur ein Gehirn verfuegbar ({gehirn_label(mitglieder[0])}). Fuer ein echtes "
                        "Team richte weitere Gehirne ein (z.B. einen zweiten API-Schluessel).")

    rollen = list(rollen or [])
    rollen_nach_name = {r.name: r for r in rollen}
    max_teile = max(1, min(int(max_teilaufgaben or 8), 60)) if rollen else None

    # 1) Aufteilen (Lead). Bei leerer/kaputter Aufteilung: Gleichverteilung (Entwickler-Team: Kern-Rollen).
    _schritt(on_schritt, {"art": "aufteilen", "mitglieder": list(mitglieder)})
    if splitter is None:
        splitter = _lead_splitter(config, registry, tool_ctx, provider_factory, mit_art=routing,
                                  rollen=rollen or None, max_teile=max_teile, on_nutzung=on_nutzung)
    try:
        teilaufgaben = list(splitter(task, mitglieder) or [])
    except Exception:  # noqa: BLE001
        teilaufgaben = []
    if max_teile:
        teilaufgaben = teilaufgaben[:max_teile]
    if not teilaufgaben and rollen:
        from . import ecc

        kern = ecc.rueckfall_plan(rollen)[:max_teile] or rollen[:1]
        teilaufgaben = [Teilaufgabe(nr=i + 1, gehirn=mitglieder[i % len(mitglieder)], auftrag=task, rolle=r.name,
                                    phase=ecc.rueckfall_phase(r.name)) for i, r in enumerate(kern)]
        zusatz = "(Team automatisch zusammengestellt: " + ", ".join(r.name for r in kern) + ".)"
        lauf.hinweis = (lauf.hinweis + " " + zusatz).strip() if lauf.hinweis else zusatz
    if not teilaufgaben:
        teilaufgaben = gleichverteilung(task, mitglieder)
        zusatz = "(Aufteilung automatisch: jedes Gehirn bearbeitet die ganze Aufgabe.)"
        lauf.hinweis = (lauf.hinweis + " " + zusatz).strip() if lauf.hinweis else zusatz
    if rollen:
        teilaufgaben = umsetzung_ergaenzen(teilaufgaben, task, mitglieder, max_teile)
    if rollen:   # Art aus der Rolle, wenn der Lead keine angegeben hat (fuers Routing)
        teilaufgaben = [Teilaufgabe(nr=a.nr, gehirn=a.gehirn, auftrag=a.auftrag, rolle=a.rolle, phase=a.phase,
                                    art=(rollen_nach_name[a.rolle].art if a.art == "allgemein" and a.rolle
                                         in rollen_nach_name else a.art)) for a in teilaufgaben]

    # 2) Routing aufs staerkste Gehirn je Art (optional).
    if routing:
        teilaufgaben = route(teilaufgaben, mitglieder)
    lauf.teilaufgaben = teilaufgaben
    _schritt(on_schritt, {"art": "plan", "hinweis": lauf.hinweis, "teilaufgaben": [
        {"nr": a.nr, "gehirn": a.gehirn, "rolle": a.rolle, "phase": a.phase, "art": a.art, "auftrag": a.auftrag}
        for a in teilaufgaben]})

    # 3) Werkzeuge der Mitglieder + Parallelitaet festlegen.
    schreibt = modus in ("voll", "frei")
    m_registry = _mitglieder_registry(registry, "voll" if modus == "frei" else modus)
    # Rollen, die laut ECC nur lesen, bekommen auch bei 'voll'/'frei' nur lesende Werkzeuge.
    lese_registry = _mitglieder_registry(registry, "lesen") if schreibt else m_registry
    # Schreibende Werkzeuge = sicher NACHEINANDER (keine gleichzeitigen Schreibzugriffe/Rueckfragen).
    arbeiter = 1 if schreibt else max(1, min(int(max_parallel or 1), len(teilaufgaben)))
    erste_phase = min((a.phase for a in teilaufgaben), default=1)
    kaputt: set[str] = set()          # Gehirne, die in diesem Lauf schon ausgefallen sind
    kaputt_lock = threading.Lock()

    def abgebrochen() -> bool:
        return cancel_event is not None and cancel_event.is_set()
    rollen_text = f", {len({a.rolle for a in teilaufgaben if a.rolle})} Rolle(n)" if rollen else ""
    _melde(on_event, f"Team startet: {len(teilaufgaben)} Teilaufgabe(n) auf {len(mitglieder)} Gehirn(e)"
                     f"{rollen_text} (Werkzeuge: {modus}{', Routing' if routing else ''}).")

    def einmal(a: Teilaufgabe, kontext: str) -> Teilergebnis:
        rolle = rollen_nach_name.get(a.rolle)
        reg = lese_registry if (rolle is not None and rolle.nur_lesen) else m_registry
        return _fuehre_mitglied_aus(config, reg, m_ctx, a, provider_factory, agent_runden,
                                    cancel_event, wait_fn, allow_tools=allow_tools,
                                    mit_werkzeugen=mit_werkzeugen, rolle=rolle, kontext=kontext,
                                    on_nutzung=on_nutzung)

    def ersatz_fuer(a: Teilaufgabe, versucht: list[str]) -> str | None:
        with kaputt_lock:
            frei = [m for m in mitglieder if m not in versucht and m not in kaputt]
        return beste_fuer(a.art, frei)

    def mit_ersatz(a: Teilaufgabe, kontext: str) -> Teilergebnis:
        erster = a.gehirn
        if ersatz:
            with kaputt_lock:
                schon_kaputt = a.gehirn in kaputt
            if schon_kaputt:                    # dieses Gehirn ist in diesem Lauf schon ausgefallen
                neu = ersatz_fuer(a, [a.gehirn])
                if neu:
                    _schritt(on_schritt, {"art": "ersatz", "nr": a.nr, "von": a.gehirn, "nach": neu,
                                          "grund": "fiel vorher schon aus"})
                    a = replace(a, gehirn=neu)
        erg = einmal(a, kontext)
        versucht = [erster, a.gehirn]
        while ersatz and erg.fehler and not abgebrochen():
            with kaputt_lock:
                kaputt.add(a.gehirn)
            neu = ersatz_fuer(a, versucht)
            if not neu:
                break
            grund = erg.fehler if len(erg.fehler) <= 160 else erg.fehler[:157] + "..."
            _schritt(on_schritt, {"art": "ersatz", "nr": a.nr, "von": a.gehirn, "nach": neu, "grund": grund})
            _melde(on_event, f"[{a.nr}] {gehirn_label(a.gehirn)} ging nicht ({grund}) - {gehirn_label(neu)} uebernimmt.")
            versucht.append(neu)
            a = replace(a, gehirn=neu)
            erg = einmal(a, kontext)
        if a.gehirn != erster and not erg.fehler:
            erg.hinweis = f"Ersatz: {gehirn_label(erster)} ging nicht, {gehirn_label(a.gehirn)} hat uebernommen."
        return erg

    def arbeit(a: Teilaufgabe, kontext: str = "") -> Teilergebnis:
        _schritt(on_schritt, {"art": "start", "nr": a.nr})
        if durchlaeufe <= 1 or a.phase != erste_phase:
            return mit_ersatz(a, kontext)
        teile_text: list[str] = []
        letzte = None
        dauer = 0.0
        for r in range(1, durchlaeufe + 1):
            if abgebrochen():
                break
            _schritt(on_schritt, {"art": "durchlauf", "nr": a.nr, "durchlauf": r, "von": durchlaeufe})
            erg = mit_ersatz(replace(a, auftrag=durchlauf_auftrag(a.auftrag, r, durchlaeufe, "\n\n".join(teile_text))),
                             kontext)
            dauer += erg.sekunden
            if erg.fehler:
                if not teile_text:
                    return replace(erg, auftrag=a.auftrag)
                break
            letzte = erg
            teile_text.append(f"### Durchlauf {r} - {BLICKWINKEL[(r - 1) % len(BLICKWINKEL)]}\n{erg.text.strip()}")
        if letzte is None:
            return Teilergebnis(nr=a.nr, gehirn=a.gehirn, auftrag=a.auftrag, fehler="Abgebrochen.",
                                art=a.art, rolle=a.rolle, phase=a.phase)
        return Teilergebnis(nr=a.nr, gehirn=letzte.gehirn, auftrag=a.auftrag, text="\n\n".join(teile_text),
                            sekunden=dauer, art=a.art, rolle=a.rolle, phase=a.phase, hinweis=letzte.hinweis)

    def melde_fertig(erg: Teilergebnis) -> None:
        wer = gehirn_label(erg.gehirn) + (f" ({erg.rolle})" if erg.rolle else "")
        _melde(on_event, f"[{erg.nr}] {wer} {'Fehler' if erg.fehler else 'fertig'} ({erg.sekunden:.1f}s).")
        _schritt(on_schritt, {"art": "fertig", "nr": erg.nr, "sekunden": round(erg.sekunden, 1),
                              "fehler": erg.fehler, "text": erg.text})

    def runde(aufgaben: list[Teilaufgabe], kontext: str = "") -> list[Teilergebnis]:
        aus: list[Teilergebnis] = []
        n = 1 if arbeiter == 1 else max(1, min(arbeiter, len(aufgaben)))
        if n == 1:
            for a in aufgaben:
                if cancel_event is not None and cancel_event.is_set():
                    break
                erg = arbeit(a, kontext)
                aus.append(erg)
                melde_fertig(erg)
        else:
            with ThreadPoolExecutor(max_workers=n) as pool:
                futures = {pool.submit(arbeit, a, kontext): a for a in aufgaben}
                for fut in as_completed(futures):
                    erg = fut.result()
                    aus.append(erg)
                    melde_fertig(erg)
        return aus

    # Ober-Direktorin: moeglichst ein ANDERES Gehirn als die Leiterin (= das aktive, mitglieder[0]).
    direktor_gehirn = (beste_fuer("logik", [m for m in mitglieder if m != mitglieder[0]]) or mitglieder[0]) \
        if direktorin else ""

    def direktion(p: int, ergebnisse: list[Teilergebnis], ende: bool) -> str:
        if not direktorin or abgebrochen() or not any(not e.fehler for e in ergebnisse):
            return ""
        _schritt(on_schritt, {"art": "direktion_start", "phase": p, "gehirn": direktor_gehirn, "ende": ende})
        kandidaten = [direktor_gehirn] + ([m for m in mitglieder if m != direktor_gehirn] if ersatz else [])
        for g in kandidaten:
            try:
                text = _direktion(config, None, tool_ctx, provider_factory, g, task, p, ergebnisse, ende,
                                  on_nutzung=on_nutzung)
            except Exception as exc:  # noqa: BLE001 - die Direktion darf den Lauf nie stoppen
                logger_text = f"{type(exc).__name__}: {exc}"
                _melde(on_event, f"Ober-Direktorin ({gehirn_label(g)}) ging nicht: {logger_text}")
                continue
            if text:
                lauf.direktion.append({"phase": p, "gehirn": g, "text": text, "ende": ende})
                _schritt(on_schritt, {"art": "direktion", "phase": p, "gehirn": g, "text": text, "ende": ende})
                return text
        _schritt(on_schritt, {"art": "direktion", "phase": p, "gehirn": direktor_gehirn,
                              "text": "(Die Ober-Direktorin konnte diesmal nicht pruefen.)", "ende": ende})
        return ""

    # Phasen nacheinander (ohne Entwickler-Team gibt es nur Phase 1 = wie bisher), jede sieht die vorigen.
    ergebnisse: list[Teilergebnis] = []
    hinweis_direktion = ""
    phasen = sorted({a.phase for a in teilaufgaben})
    for i, p in enumerate(phasen):
        if abgebrochen():
            break
        aufgaben = [a for a in teilaufgaben if a.phase == p]
        _schritt(on_schritt, {"art": "phase", "phase": p, "anzahl": len(aufgaben)})
        if ergebnisse:
            _melde(on_event, f"Phase {p}: {len(aufgaben)} Teilaufgabe(n) mit den Ergebnissen davor.")
        kontext = vorige_kontext(ergebnisse) if ergebnisse else ""
        if hinweis_direktion:
            kontext += "\n\nANWEISUNGEN DER OBER-DIREKTORIN (unbedingt beachten):\n" + hinweis_direktion
        ergebnisse += runde(aufgaben, kontext)
        hinweis_direktion = direktion(p, ergebnisse, ende=(i == len(phasen) - 1))

    lauf.ergebnisse = sorted(ergebnisse, key=lambda x: x.nr)
    return lauf
