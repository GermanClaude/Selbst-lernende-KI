"""KI-Team-Modus: mehrere Gehirne arbeiten GLEICHZEITIG an einer Aufgabe.

Grundgeruest (v1): Das aktive Gehirn (Nova) ist Lead. Es zerlegt die Aufgabe in
Teilaufgaben und verteilt sie auf die verfuegbaren Gehirne - das aktive plus jedes
mit hinterlegtem API-Schluessel (Claude, DeepSeek, Gemini, ChatGPT, Grok ...). Die
Teilaufgaben laufen PARALLEL (je ein eigenes Gehirn mit eigener Verbindung) und werden
danach zu einem Bericht je Gehirn zusammengefuehrt.

Bewusst einfach gehalten (spaeter individualisierbar):
  * Die Mitglieder arbeiten OHNE Werkzeuge (reines Denken) - so bleibt es sicher, auch
    wenn mehrere gleichzeitig laufen. Das Umsetzen am PC macht Nova danach selbst.
  * Die Ergebnisse kommen gebuendelt im Chat zurueck, klar je Gehirn beschriftet. Ein
    eigenes Fenster/Panel neben Nova und Rueckkopplung zwischen den Gehirnen sind der
    naechste Ausbauschritt.

Die Logik ist bewusst in kleine, testbare Funktionen getrennt (Aufteilen, Zusammenfuehren)
und der Lauf nimmt Lead-Aufteilung und Provider-Bau als einspeisbare Funktionen entgegen,
damit Tests ohne echte Netz-Aufrufe moeglich sind.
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
}

# Hoechstens so viele Gehirne gleichzeitig (schont Verbindungen/Limits).
MAX_PARALLEL = 5
# Standard-Anzahl Denk-/Werkzeug-Schritte je Mitglied.
STANDARD_RUNDEN = 12


def gehirn_label(name: str) -> str:
    """Anzeigename eines Gehirns (faellt auf den Schluessel zurueck)."""
    schluessel = (name or "").strip().lower()
    return GEHIRN_LABELS.get(schluessel, schluessel or "?")


def verfuegbare_gehirne(config) -> list[str]:
    """Alle einsatzbereiten Gehirne.

    Dabei: das aktive Gehirn (es laeuft nachweislich - auch ein lokales wie Ollama/Strata)
    plus jedes Gehirn mit hinterlegtem API-Schluessel. Das aktive steht an erster Stelle;
    Reihenfolge stabil, keine Doppel.
    """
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


@dataclass(frozen=True)
class Teilaufgabe:
    nr: int
    gehirn: str   # Provider-Schluessel
    auftrag: str


@dataclass
class Teilergebnis:
    nr: int
    gehirn: str
    auftrag: str
    text: str = ""
    fehler: str = ""
    sekunden: float = 0.0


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

    Erwartet ein JSON-Array mit Eintraegen {"gehirn": ..., "auftrag": ...}. Unbekannte
    Gehirne werden der Reihe nach auf die Mitglieder verteilt. Bei kaputtem JSON kommt
    eine leere Liste zurueck (der Aufrufer faellt dann auf die Gleichverteilung zurueck).
    """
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
        aufgaben.append(Teilaufgabe(nr=len(aufgaben) + 1, gehirn=gehirn, auftrag=auftrag))
    return aufgaben


def gleichverteilung(task: str, mitglieder: list[str]) -> list[Teilaufgabe]:
    """Rueckfall ohne Lead: jedes Gehirn bearbeitet die ganze Aufgabe (verschiedene Blickwinkel)."""
    namen = [m.strip().lower() for m in mitglieder if m and m.strip()]
    sauber = (task or "").strip()
    return [Teilaufgabe(nr=i + 1, gehirn=m, auftrag=sauber) for i, m in enumerate(namen)]


def aufteilungs_prompt(task: str, mitglieder: list[str]) -> str:
    """System-Prompt fuer den Lead, der die Aufgabe in JSON-Teilaufgaben zerlegt."""
    liste = "\n".join(f"- {gehirn_label(m)} (Schluessel: {m})" for m in mitglieder)
    return (
        "Du bist der Teamleiter mehrerer KI-Gehirne. Zerlege die Aufgabe in klar abgegrenzte "
        f"Teilaufgaben - hoechstens {len(mitglieder)}, moeglichst eine je Gehirn, ohne "
        "Ueberschneidung, sodass die Teile zusammen die ganze Aufgabe abdecken. Spiele die "
        "Staerken der Gehirne aus, wenn es passt.\n\n"
        f"Verfuegbare Gehirne:\n{liste}\n\n"
        f"Aufgabe:\n{task}\n\n"
        "Antworte AUSSCHLIESSLICH mit einem JSON-Array, nichts davor oder danach, im Format:\n"
        '[{"gehirn": "<schluessel>", "auftrag": "<genaue Teilaufgabe mit allem Noetigen>"}]'
    )


def mitglied_prompt(gehirn: str) -> str:
    """System-Prompt fuer ein einzelnes Team-Mitglied."""
    return (
        f"Du bist '{gehirn_label(gehirn)}', ein Mitglied in einem Team aus mehreren KI-Gehirnen. "
        "Ihr arbeitet gemeinsam an einem Projekt; du hast eine klar umrissene Teilaufgabe bekommen. "
        "Erledige NUR deine Teilaufgabe, so konkret und brauchbar wie moeglich, und liefere ein "
        "eigenstaendiges, fertiges Ergebnis (nicht 'ich wuerde ...', sondern das Ergebnis selbst). "
        "Du hast keine Werkzeuge - arbeite aus deinem Wissen. Fasse dich am Ende klar zusammen."
    )


# -- Zusammenfuehren ---------------------------------------------------------

def bericht(task: str, ergebnisse: list[Teilergebnis]) -> str:
    """Fuehrt die Teilergebnisse zu einem lesbaren Bericht je Gehirn zusammen."""
    kopf = f"KI-Team-Ergebnis fuer: {(task or '').strip()}"
    teile = [kopf]
    for e in sorted(ergebnisse, key=lambda x: x.nr):
        titel = f"--- [{e.nr}] {gehirn_label(e.gehirn)} ---"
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


def _lead_splitter(config, registry, tool_ctx, provider_factory):
    """Baut einen Aufteiler, der den Lead (aktives Gehirn) nach den Teilaufgaben fragt."""

    def split(task: str, mitglieder: list[str]) -> list[Teilaufgabe]:
        from .providers import build_provider

        factory = provider_factory or build_provider
        lead = factory(config, aufteilungs_prompt(task, mitglieder), registry, tool_ctx, client=None)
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
                         agent_runden: int, cancel_event=None, wait_fn=None) -> Teilergebnis:
    start = time.monotonic()
    try:
        from .providers import build_provider

        factory = provider_factory or build_provider
        prov = factory(config, mitglied_prompt(aufgabe.gehirn), registry, tool_ctx,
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
                            announce_limit=False, allow_tools=False)
        text = text or getattr(prov, "last_text", "") or ""
        return Teilergebnis(nr=aufgabe.nr, gehirn=aufgabe.gehirn, auftrag=aufgabe.auftrag,
                           text=text, sekunden=time.monotonic() - start)
    except Exception as exc:  # noqa: BLE001 - ein Gehirn darf das Team nicht sprengen
        return Teilergebnis(nr=aufgabe.nr, gehirn=aufgabe.gehirn, auftrag=aufgabe.auftrag,
                           fehler=f"{type(exc).__name__}: {exc}", sekunden=time.monotonic() - start)


def team_ausfuehren(config, registry, tool_ctx, task: str, *, mitglieder: list[str] | None = None,
                    splitter=None, provider_factory=None, agent_runden: int = STANDARD_RUNDEN,
                    max_parallel: int = MAX_PARALLEL, cancel_event=None, wait_fn=None,
                    on_event: Callable[[str], None] | None = None) -> TeamLauf:
    """Fuehrt das Team aus: aufteilen (Lead), parallel bearbeiten, zusammenfuehren.

    splitter/provider_factory sind fuer Tests einspeisbar (Standard: Lead-Aufteilung bzw.
    build_provider). Ein Fehler eines einzelnen Gehirns wird aufgefangen und als Teil des
    Berichts ausgewiesen - das Team laeuft trotzdem durch.
    """
    task = (task or "").strip()
    if not task:
        return TeamLauf(task=task, mitglieder=[], hinweis="Keine Aufgabe angegeben.")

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
        splitter = _lead_splitter(config, registry, tool_ctx, provider_factory)
    try:
        teilaufgaben = list(splitter(task, mitglieder) or [])
    except Exception:  # noqa: BLE001
        teilaufgaben = []
    if not teilaufgaben:
        teilaufgaben = gleichverteilung(task, mitglieder)
        zusatz = "(Aufteilung automatisch: jedes Gehirn bearbeitet die ganze Aufgabe.)"
        lauf.hinweis = (lauf.hinweis + " " + zusatz).strip() if lauf.hinweis else zusatz
    lauf.teilaufgaben = teilaufgaben
    _melde(on_event, f"Team startet: {len(teilaufgaben)} Teilaufgabe(n) auf {len(mitglieder)} Gehirn(e).")

    # 2) Parallel bearbeiten.
    arbeiter = max(1, min(int(max_parallel or 1), len(teilaufgaben)))
    ergebnisse: list[Teilergebnis] = []
    with ThreadPoolExecutor(max_workers=arbeiter) as pool:
        futures = {
            pool.submit(_fuehre_mitglied_aus, config, registry, tool_ctx, a,
                        provider_factory, agent_runden, cancel_event, wait_fn): a
            for a in teilaufgaben
        }
        for fut in as_completed(futures):
            erg = fut.result()
            ergebnisse.append(erg)
            zustand = "Fehler" if erg.fehler else "fertig"
            _melde(on_event, f"[{erg.nr}] {gehirn_label(erg.gehirn)} {zustand} ({erg.sekunden:.1f}s).")

    lauf.ergebnisse = sorted(ergebnisse, key=lambda x: x.nr)
    return lauf
