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

Die Logik ist in kleine, testbare Funktionen getrennt; Lead-Aufteilung und Provider-Bau sind
einspeisbar (Tests ohne Netz).
"""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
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
# Standard-Anzahl Denk-/Werkzeug-Schritte je Mitglied.
STANDARD_RUNDEN = 12
WERKZEUG_MODI = ("aus", "lesen", "voll")


def gehirn_label(name: str) -> str:
    """Anzeigename eines Gehirns (faellt auf den Schluessel zurueck)."""
    schluessel = (name or "").strip().lower()
    return GEHIRN_LABELS.get(schluessel, schluessel or "?")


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
    passend = [v for v in verfuegbar if art in STAERKEN.get(v, [])]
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


@dataclass
class Teilergebnis:
    nr: int
    gehirn: str
    auftrag: str
    text: str = ""
    fehler: str = ""
    sekunden: float = 0.0
    art: str = "allgemein"


@dataclass
class TeamLauf:
    task: str
    mitglieder: list[str]
    teilaufgaben: list[Teilaufgabe] = field(default_factory=list)
    ergebnisse: list[Teilergebnis] = field(default_factory=list)
    hinweis: str = ""

    @property
    def text(self) -> str:
        vor = (self.hinweis.strip() + "\n\n") if self.hinweis.strip() else ""
        return vor + bericht(self.task, self.ergebnisse)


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


def plan_aus_json(roh: str, mitglieder: list[str]) -> list[Teilaufgabe]:
    """Macht aus der Lead-Antwort eine Liste von Teilaufgaben.

    Erwartet ein JSON-Array {"gehirn", "auftrag", "art"(optional)}. Unbekannte Gehirne werden der
    Reihe nach verteilt; unbekannte Arten -> 'allgemein'. Kaputtes JSON -> leere Liste (Rueckfall)."""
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
        aufgaben.append(Teilaufgabe(nr=len(aufgaben) + 1, gehirn=gehirn, auftrag=auftrag, art=art))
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
        neu.append(Teilaufgabe(nr=a.nr, gehirn=g, auftrag=a.auftrag, art=a.art))
    return neu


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


def mitglied_prompt(gehirn: str, mit_werkzeugen: bool = False) -> str:
    """System-Prompt fuer ein einzelnes Team-Mitglied."""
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
        titel = f"--- [{e.nr}] {gehirn_label(e.gehirn)}{art} ---"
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


def _lead_splitter(config, registry, tool_ctx, provider_factory, mit_art=False):
    """Baut einen Aufteiler, der den Lead (aktives Gehirn) nach den Teilaufgaben fragt."""

    def split(task: str, mitglieder: list[str]) -> list[Teilaufgabe]:
        from .providers import build_provider

        factory = provider_factory or build_provider
        lead = factory(config, aufteilungs_prompt(task, mitglieder, mit_art=mit_art),
                       registry, tool_ctx, client=None)
        roh = lead.respond(
            "Zerlege die Aufgabe jetzt wie beschrieben und antworte nur mit dem JSON-Array.",
            max_tool_rounds=1,
            announce_limit=False,
            allow_tools=False,
        )
        roh = roh or getattr(lead, "last_text", "") or ""
        return plan_aus_json(roh, mitglieder)

    return split


def _fuehre_mitglied_aus(config, registry, tool_ctx, aufgabe: Teilaufgabe, provider_factory,
                         agent_runden: int, cancel_event=None, wait_fn=None,
                         allow_tools: bool = False, mit_werkzeugen: bool = False) -> Teilergebnis:
    start = time.monotonic()
    try:
        from .providers import build_provider

        factory = provider_factory or build_provider
        prov = factory(config, mitglied_prompt(aufgabe.gehirn, mit_werkzeugen), registry, tool_ctx,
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
        text = prov.respond(aufgabe.auftrag, max_tool_rounds=agent_runden,
                            announce_limit=False, allow_tools=allow_tools)
        text = text or getattr(prov, "last_text", "") or ""
        return Teilergebnis(nr=aufgabe.nr, gehirn=aufgabe.gehirn, auftrag=aufgabe.auftrag,
                           text=text, sekunden=time.monotonic() - start, art=aufgabe.art)
    except Exception as exc:  # noqa: BLE001 - ein Gehirn darf das Team nicht sprengen
        return Teilergebnis(nr=aufgabe.nr, gehirn=aufgabe.gehirn, auftrag=aufgabe.auftrag,
                           fehler=f"{type(exc).__name__}: {exc}", sekunden=time.monotonic() - start,
                           art=aufgabe.art)


def _mitglieder_registry(registry, werkzeug_modus: str):
    """Die Werkzeuge, die die Mitglieder bekommen (je nach Modus)."""
    if werkzeug_modus == "lesen" and registry is not None:
        try:
            from .tools import READ_ONLY_TOOLS, subset
            return subset(registry, READ_ONLY_TOOLS)
        except Exception:  # noqa: BLE001
            return registry
    return registry


def team_ausfuehren(config, registry, tool_ctx, task: str, *, mitglieder: list[str] | None = None,
                    splitter=None, provider_factory=None, agent_runden: int = STANDARD_RUNDEN,
                    max_parallel: int = MAX_PARALLEL, cancel_event=None, wait_fn=None,
                    routing: bool = False, werkzeug_modus: str = "aus",
                    on_event: Callable[[str], None] | None = None) -> TeamLauf:
    """Fuehrt das Team aus: aufteilen (Lead), ggf. Routing aufs staerkste Gehirn, parallel (oder bei
    vollen Werkzeugen nacheinander) bearbeiten, zusammenfuehren.

    splitter/provider_factory sind fuer Tests einspeisbar. Ein Fehler eines einzelnen Gehirns wird
    aufgefangen und als Teil des Berichts ausgewiesen."""
    task = (task or "").strip()
    if not task:
        return TeamLauf(task=task, mitglieder=[], hinweis="Keine Aufgabe angegeben.")

    modus = (werkzeug_modus or "aus").strip().lower()
    if modus not in WERKZEUG_MODI:
        modus = "aus"
    mit_werkzeugen = modus != "aus"
    allow_tools = mit_werkzeugen

    if mitglieder is None:
        mitglieder = verfuegbare_gehirne(config)
    else:
        mitglieder = [m.strip().lower() for m in mitglieder if m and m.strip()]

    lauf = TeamLauf(task=task, mitglieder=list(mitglieder))
    if not mitglieder:
        lauf.hinweis = "Kein Gehirn verfuegbar."
        return lauf
    if len(mitglieder) == 1:
        lauf.hinweis = (f"Nur ein Gehirn verfuegbar ({gehirn_label(mitglieder[0])}). Fuer ein echtes "
                        "Team richte weitere Gehirne ein (z.B. einen zweiten API-Schluessel).")

    # 1) Aufteilen (Lead). Bei leerer/kaputter Aufteilung: Gleichverteilung.
    if splitter is None:
        splitter = _lead_splitter(config, registry, tool_ctx, provider_factory, mit_art=routing)
    try:
        teilaufgaben = list(splitter(task, mitglieder) or [])
    except Exception:  # noqa: BLE001
        teilaufgaben = []
    if not teilaufgaben:
        teilaufgaben = gleichverteilung(task, mitglieder)
        zusatz = "(Aufteilung automatisch: jedes Gehirn bearbeitet die ganze Aufgabe.)"
        lauf.hinweis = (lauf.hinweis + " " + zusatz).strip() if lauf.hinweis else zusatz

    # 2) Routing aufs staerkste Gehirn je Art (optional).
    if routing:
        teilaufgaben = route(teilaufgaben, mitglieder)
    lauf.teilaufgaben = teilaufgaben

    # 3) Werkzeuge der Mitglieder + Parallelitaet festlegen.
    m_registry = _mitglieder_registry(registry, modus)
    # Volle Werkzeuge = sicher NACHEINANDER (keine gleichzeitigen Schreibzugriffe/Rueckfragen).
    arbeiter = 1 if modus == "voll" else max(1, min(int(max_parallel or 1), len(teilaufgaben)))
    _melde(on_event, f"Team startet: {len(teilaufgaben)} Teilaufgabe(n) auf {len(mitglieder)} Gehirn(e) "
                     f"(Werkzeuge: {modus}{', Routing' if routing else ''}).")

    def arbeit(a: Teilaufgabe) -> Teilergebnis:
        return _fuehre_mitglied_aus(config, m_registry, tool_ctx, a, provider_factory, agent_runden,
                                    cancel_event, wait_fn, allow_tools=allow_tools,
                                    mit_werkzeugen=mit_werkzeugen)

    ergebnisse: list[Teilergebnis] = []
    if arbeiter == 1:
        for a in teilaufgaben:
            erg = arbeit(a)
            ergebnisse.append(erg)
            _melde(on_event, f"[{erg.nr}] {gehirn_label(erg.gehirn)} "
                             f"{'Fehler' if erg.fehler else 'fertig'} ({erg.sekunden:.1f}s).")
    else:
        with ThreadPoolExecutor(max_workers=arbeiter) as pool:
            futures = {pool.submit(arbeit, a): a for a in teilaufgaben}
            for fut in as_completed(futures):
                erg = fut.result()
                ergebnisse.append(erg)
                _melde(on_event, f"[{erg.nr}] {gehirn_label(erg.gehirn)} "
                                 f"{'Fehler' if erg.fehler else 'fertig'} ({erg.sekunden:.1f}s).")

    lauf.ergebnisse = sorted(ergebnisse, key=lambda x: x.nr)
    return lauf
