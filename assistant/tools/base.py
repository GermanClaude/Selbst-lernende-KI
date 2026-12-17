"""Basisklasse und Registry fuer Werkzeuge.

Jedes Werkzeug beschreibt sich selbst (Name, Beschreibung, JSON-Schema) und
fuehrt eine Aktion aus. Das Schema wird unveraendert an das Claude-Modell
uebergeben; die Reihenfolge der Werkzeuge bleibt stabil (wichtig fuer den
Prompt-Cache und 'preserved thinking').
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from .. import schutzschild as _schild
from ..bilder import Bild, platzhalter_text
from ..permissions import PermissionManager, Risk


@dataclass
class ToolContext:
    """Alles, was ein Werkzeug zur Laufzeit braucht."""

    permissions: PermissionManager
    memory: Any = None  # assistant.memory.Memory (vermeidet Zirkularimport)
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class ToolOutput:
    """Werkzeug-Ergebnis mit Bildern (z.B. Bildschirmfoto), damit die KI sie wirklich sieht.

    Die Provider machen daraus ihr eigenes Format (Claude: Bild-Bloecke im tool_result,
    DeepSeek: Text + Bilder in einer Nachricht danach). Gekuerzt wird nur `text` - nie die
    Bilddaten. Werkzeuge ohne Bilder geben weiter einfach einen String zurueck.
    """

    text: str
    bilder: list[Bild] = field(default_factory=list)

    def __str__(self) -> str:
        # Fuer alle, die nur Text verstehen (Logs, Anzeige): Text + "[Bild: name]".
        hinweis = platzhalter_text(self.bilder)
        return f"{self.text} {hinweis}".strip() if hinweis else self.text


class Tool:
    """Oberklasse fuer alle Werkzeuge."""

    name: str = ""
    description: str = ""
    input_schema: dict[str, Any] = {"type": "object", "properties": {}}

    def run(self, ctx: ToolContext, **kwargs: Any) -> str | ToolOutput:  # pragma: no cover - abstrakt
        raise NotImplementedError

    def spec(self) -> dict[str, Any]:
        """Anthropic-Format (mit strict tool use)."""
        schema = dict(self.input_schema)
        schema.setdefault("additionalProperties", False)
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": schema,
            "strict": True,
        }

    def spec_openai(self) -> dict[str, Any]:
        """OpenAI-/DeepSeek-Format (function calling)."""
        schema = dict(self.input_schema)
        schema.setdefault("additionalProperties", False)
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": schema,
            },
        }


MAX_STRIKT = 20  # Grenze der Claude-API fuer Werkzeuge mit "strict": true
MAX_OPTIONAL = 24  # Grenze der Claude-API: optionale Angaben in allen "strict"-Werkzeugen zusammen
# Werkzeuge mit sehr einfachen Eingaben - die brauchen "strict" am wenigsten.
OHNE_STRIKT_ZUERST = ("system_info", "live_sehen", "bildschirmfoto", "app_anpassen", "erinnern",
                      "vergessen", "ordner_auflisten", "tastenkombination")
# Diese behalten "strict" so lange wie moeglich (hier zaehlt jede genaue Eingabe).
STRIKT_BEHALTEN = ("shell_befehl", "datei_schreiben", "datei_bearbeiten", "datei_loeschen")


def zaehle_optionale(schema: Any) -> int:
    """Wie viele Angaben im Schema sind optional (nicht in "required")? Auch verschachtelt."""
    if not isinstance(schema, dict):
        return 0
    anzahl = 0
    props = schema.get("properties")
    if isinstance(props, dict):
        pflicht = set(schema.get("required") or [])
        anzahl += sum(1 for k in props if k not in pflicht)
        anzahl += sum(zaehle_optionale(v) for v in props.values())
    anzahl += zaehle_optionale(schema.get("items"))
    for schluessel in ("anyOf", "oneOf", "allOf"):
        for teil in schema.get(schluessel) or []:
            anzahl += zaehle_optionale(teil)
    for teil in (schema.get("$defs") or schema.get("definitions") or {}).values():
        anzahl += zaehle_optionale(teil)
    return anzahl


def grenzen_einhalten(specs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Nimmt einzelnen Werkzeugen das "strict", bis Claudes Grenzen eingehalten sind
    (hoechstens MAX_STRIKT Werkzeuge und MAX_OPTIONAL optionale Angaben). Feste Reihenfolge
    -> gleiche Anfragen, der Prompt-Cache bleibt gueltig. Veraendert `specs` direkt."""
    namen = sorted(sp["name"] for sp in specs)
    nach_name = {sp["name"]: sp for sp in specs}
    optional = {n: zaehle_optionale(nach_name[n].get("input_schema")) for n in namen}

    def strikt() -> list[str]:
        return [n for n in namen if nach_name[n].get("strict")]

    # 1) zu viele Werkzeuge: zuerst die einfachsten, dann von hinten im Alphabet
    reihenfolge = [n for n in OHNE_STRIKT_ZUERST if n in nach_name]
    reihenfolge += [n for n in reversed(namen) if n not in reihenfolge and n not in STRIKT_BEHALTEN]
    reihenfolge += [n for n in STRIKT_BEHALTEN if n in nach_name]
    for n in reihenfolge:
        if len(strikt()) <= MAX_STRIKT:
            break
        nach_name[n].pop("strict", None)
    # 2) zu viele optionale Angaben: zuerst die Werkzeuge mit den meisten
    while sum(optional[n] for n in strikt()) > MAX_OPTIONAL:
        kandidaten = [n for n in strikt() if optional[n] > 0]
        bevorzugt = [n for n in kandidaten if n not in STRIKT_BEHALTEN] or kandidaten
        opfer = max(bevorzugt, key=lambda n: (optional[n], n))
        nach_name[opfer].pop("strict", None)
    return specs


META_WERKZEUG = "werkzeug_nutzen"


class WerkzeugNutzenTool(Tool):
    """Schlanke Werkzeugliste (Gehirn-Autopilot): seltene Werkzeuge gehen nicht mehr mit voller Beschreibung bei
    jeder Anfrage mit, sondern stehen hier als Katalog. Ohne 'argumente' liefert es Beschreibung + Parameter, mit
    'argumente' fuehrt es das Werkzeug aus (mit denselben Rechte-Rueckfragen und Schutzschild-Regeln)."""

    name = META_WERKZEUG
    input_schema = {
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Name eines Werkzeugs aus dem Katalog"},
            "argumente": {"type": "object", "description": "Eingabe fuers Werkzeug; weglassen = erst Parameter ansehen"},
        },
        "required": ["name"],
    }

    def __init__(self) -> None:
        self._registry: "ToolRegistry | None" = None

    def spec(self) -> dict[str, Any]:
        sp = super().spec()
        sp.pop("strict", None)      # freie 'argumente' - mit "strict" lehnt Claude das Schema ab
        return sp

    @property
    def description(self) -> str:  # type: ignore[override]
        reg = self._registry
        zeilen = []
        if reg is not None:
            for n in reg.zurueckgestellt():
                t = reg.get(n)
                kurz = " ".join(str(getattr(t, "description", "") or "").split())
                ende = kurz.find(". ")
                kurz = kurz[:ende + 1] if 0 < ende < 140 else kurz[:140]
                zeilen.append(f"- {n}: {kurz}")
        return ("Weitere Werkzeuge (seltener gebraucht). Aufruf: name = Werkzeug aus der Liste; OHNE 'argumente' "
                "bekommst du Beschreibung und Parameter, MIT 'argumente' wird es ausgefuehrt.\n" + "\n".join(zeilen))

    def run(self, ctx: ToolContext, name: str = "", argumente: dict | None = None) -> Any:
        # Nur Werkzeuge des Registry, an das dieses Meta-Werkzeug gebunden ist (ToolRegistry.execute prueft
        # zusaetzlich, dass das das aufrufende Registry ist) - ein Agent mit eingeschraenkter Werkzeugliste
        # kommt so nie an Werkzeuge, die ihm fehlen.
        reg = self._registry
        tool = reg.get(name) if reg is not None and name != META_WERKZEUG else None
        if tool is None:
            return f"Unbekanntes Werkzeug '{name}'. Verfuegbar: " + ", ".join(reg.zurueckgestellt() if reg else [])
        pflicht = (tool.input_schema or {}).get("required") or []
        if argumente is None or (not argumente and pflicht):
            schema = dict(tool.input_schema or {})
            return (f"Werkzeug {name}: {tool.description}\nParameter (JSON-Schema): "
                    + json.dumps(schema, ensure_ascii=False)
                    + f"\nJetzt aufrufen mit {META_WERKZEUG}(name='{name}', argumente={{...}}).")
        ergebnis, fehler = reg.execute(ctx, name, argumente)
        if fehler and isinstance(ergebnis, str):
            return f"[{name}] {ergebnis}"
        return ergebnis


class ToolRegistry:
    """Haelt alle aktiven Werkzeuge in stabiler Reihenfolge."""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}
        self._kern: frozenset | None = None     # schlanke Liste: nur diese gehen mit voller Beschreibung mit

    def schlank_setzen(self, kern) -> None:
        """Schlanke Werkzeugliste an (kern = Namen, die immer voll mitgehen) oder aus (None). Fuer ein ganzes
        Gespraech stabil halten - jede Aenderung der Liste kostet einmal den Prompt-Cache."""
        if kern and META_WERKZEUG not in self._tools:
            meta = WerkzeugNutzenTool()
            self.register(meta)
        meta = self._tools.get(META_WERKZEUG)
        if isinstance(meta, WerkzeugNutzenTool):
            meta._registry = self
        self._kern = frozenset(kern) if kern else None

    def zurueckgestellt(self) -> list[str]:
        """Werkzeuge, die bei schlanker Liste nur im Katalog stehen."""
        if self._kern is None:
            return []
        return [n for n in sorted(self._tools) if n not in self._kern and n != META_WERKZEUG]

    def _sichtbar(self) -> list[str]:
        namen = sorted(self._tools)
        if self._kern is None or META_WERKZEUG not in self._tools:
            return [n for n in namen if n != META_WERKZEUG]
        kern = [n for n in namen if n in self._kern and n != META_WERKZEUG]
        return kern + ([META_WERKZEUG] if self.zurueckgestellt() else [])

    def register(self, tool: Tool) -> None:
        if not tool.name:
            raise ValueError("Werkzeug ohne Namen kann nicht registriert werden.")
        # Neues Woerterbuch statt Aendern: Plugins kommen im Hintergrund dazu, waehrend eine Anfrage
        # gerade die Werkzeuge aufzaehlt.
        self._tools = {**self._tools, tool.name: tool}

    def unregister(self, name: str) -> None:
        if name in self._tools:
            self._tools = {k: v for k, v in self._tools.items() if k != name}

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def specs(self) -> list[dict[str, Any]]:
        # Nach Namen sortiert -> stabile, cache-freundliche Reihenfolge.
        specs = [self._tools[n].spec() for n in self._sichtbar()]
        # Claude lehnt sonst JEDE Anfrage mit Fehler 400 ab (zu viele "strict"-Werkzeuge oder
        # zu viele optionale Angaben darin).
        grenzen_einhalten(specs)
        return specs

    def specs_openai(self) -> list[dict[str, Any]]:
        """Werkzeug-Definitionen im OpenAI-/DeepSeek-Format, stabile Reihenfolge."""
        return [self._tools[n].spec_openai() for n in self._sichtbar()]

    def names(self) -> list[str]:
        return sorted(self._tools)

    def execute(self, ctx: ToolContext, name: str, raw_input: Any) -> tuple[str | ToolOutput, bool]:
        """Fuehrt ein Werkzeug aus. Gibt (ergebnis, is_error) zurueck - ergebnis ist ein Text
        oder (bei Werkzeugen mit Bildern) ein ToolOutput, der unveraendert durchgereicht wird."""
        tool = self.get(name)
        if tool is None:
            return (f"Unbekanntes Werkzeug: {name}", True)
        erlaubt = ctx.extra.get("nur_diese_werkzeuge")
        if erlaubt is not None and name not in erlaubt and name != META_WERKZEUG:
            # Wortmeldung von Live-Sehen bzw. eingehender Anruf: nur lesen
            return (_nur_lesen_grund(ctx), True)
        # Eingabe ist bereits ein dict (vom SDK geparst); defensiv absichern.
        if isinstance(raw_input, str):
            try:
                raw_input = json.loads(raw_input)
            except json.JSONDecodeError:
                return ("Konnte die Werkzeug-Eingabe nicht als JSON lesen.", True)
        if not isinstance(raw_input, dict):
            return ("Werkzeug-Eingabe muss ein Objekt sein.", True)
        if name == META_WERKZEUG:
            sperre = self._meta_pruefen(tool, raw_input, erlaubt, ctx)
            if sperre is not None:
                return (sperre, True)
        # Schutzschild gegen Prompt-Injection (assistant/schutzschild.py): steht Fremdinhalt im Kontext,
        # werden Seiteneffekte gesperrt oder der Mensch gefragt. Ohne Fremdinhalt geht es sofort weiter.
        sperre = _schild_pruefen(ctx, name, raw_input)
        if sperre is not None:
            _runde_zaehlen(ctx, "blockiert")
            return (sperre, True)
        _beobachten(ctx, name, raw_input)
        try:
            result = tool.run(ctx, **raw_input)
            _jb = _fremdinhalt_merken(ctx, name, tool, result)
            if _jb is not None and _jb.stufe != "keine":
                from ..jailbreak_schutz import warnung_anhaengen

                result = warnung_anhaengen(result, _jb)
            _runde_zaehlen(ctx, "erfolg")
            if isinstance(result, ToolOutput):
                return (result, False)
            from ..geheimnisse import werte_schwaerzen

            return (werte_schwaerzen(str(result)), False)  # echte Schluessel nie an die KI
        except TypeError as exc:
            return (f"Falsche Argumente fuer '{name}': {exc}", True)
        except Exception as exc:  # noqa: BLE001 - Fehler als Tool-Ergebnis zurueckgeben
            from ..geheimnisse import werte_schwaerzen
            from ..permissions import PermissionError_

            _runde_zaehlen(ctx, "blockiert" if isinstance(exc, PermissionError_) else "fehler")
            return (werte_schwaerzen(f"Fehler bei '{name}': {exc}"), True)

    def _meta_pruefen(self, tool: Tool, eingabe: dict, erlaubt, ctx: ToolContext) -> str | None:
        """werkzeug_nutzen darf nur an Werkzeuge DIESES Registry weiterreichen - und bei einer eingeschraenkten
        Liste (Live-Sehen-Wortmeldung, eingehender Anruf: nur lesen) nur an Werkzeuge, die dort selbst erlaubt
        sind. None = darf laufen, sonst der Text fuer die KI."""
        ziel = str(eingabe.get("name") or "")
        if isinstance(tool, WerkzeugNutzenTool) and tool._registry is not self:
            # Fremde Instanz (gehoert zu einem anderen, groesseren Registry): nie darueber weiterreichen.
            return f"Unbekanntes Werkzeug '{ziel}'. Verfuegbar: " + ", ".join(self.zurueckgestellt())
        if erlaubt is not None and ziel not in erlaubt:
            return _nur_lesen_grund(ctx)
        return None


def _nur_lesen_grund(ctx: ToolContext) -> str:
    return (ctx.extra.get("nur_diese_werkzeuge_grund")
            or ("Das geht in einer Wortmeldung von Live-Sehen nicht - hier darfst du nur lesen. Schlag es "
                "deinem Menschen in Worten vor."))


def _beobachten(ctx: ToolContext, name: str, eingabe: dict) -> None:
    """Wer zusehen will, bekommt Name + Eingabe jedes ausgefuehrten Werkzeugs - z.B. der Dauer-Aktiv-Modus
    (assistant/dauerbetrieb.py): was Nova selbst in eine beobachtete Datei schreibt, ist keine neue Nachricht.
    Ein Fehler im Beobachter haelt nie ein Werkzeug auf."""
    fn = ctx.extra.get("werkzeug_beobachter") if isinstance(ctx.extra, dict) else None
    if callable(fn):
        try:
            fn(name, eingabe)
        except Exception:  # noqa: BLE001
            pass


def _runde_zaehlen(ctx: ToolContext, art: str) -> None:
    """Zaehlt je Antwort-Runde: erfolg / blockiert / fehler (fuer die AFK-Schleife: steckt Nova fest?)."""
    extra = ctx.extra if isinstance(ctx.extra, dict) else None
    if extra is None:
        return
    z = extra.get("runde_zaehler")
    if not isinstance(z, dict):
        z = extra["runde_zaehler"] = {}
    z[art] = int(z.get(art, 0)) + 1


# -- Schutzschild (assistant/schutzschild.py) -----------------------------------------------------
def _schild_pruefen(ctx: ToolContext, name: str, eingabe: dict) -> str | None:
    """None = das Werkzeug darf laufen; sonst der Text fuer die KI (gesperrt bzw. vom Menschen abgelehnt).

    Liest aus ctx.extra: "schild_quellen" (wer hat in dieser Anfrage Fremdinhalt geliefert),
    "modell_vertrauen" + "schild_modus" (setzt der Provider pro Aufruf), "schild_fremder_auftrag" bzw.
    "dauer_runde" (die Anfrage kommt nicht von deinem Menschen) und optional "schild_freigabe"
    (callable(name, eingabe) -> bool: eine vom Menschen vorab erteilte, eng begrenzte Freigabe - z.B. eine
    spaetere Antwort-Vertretung "antworte Lara, hoechstens 10 Nachrichten")."""
    extra = ctx.extra if isinstance(ctx.extra, dict) else {}
    quellen = extra.get("schild_quellen")
    if not quellen:
        return None                       # kein Fremdinhalt im Kontext -> nichts zu pruefen
    if name == META_WERKZEUG:
        return None                       # prueft der innere Aufruf (das eigentliche Werkzeug) selbst
    if name == "abwesenheit" and str((eingabe or {}).get("aktion") or "") in ("notiz", "vorschlag", "frage", "fertig"):
        # Novas eigenes AFK-Notizbuch wirkt nur auf den Bericht. Frueher war es mitgesperrt: Nova konnte im AFK
        # nicht einmal "fertig" sagen und lief Schritt fuer Schritt ins Leere (Owner-Screenshot 16.12.2026).
        return None
    from ..jailbreak_schutz import schild_verschaerfen

    vertrauen, schild_modus, feindlich = schild_verschaerfen(quellen, extra.get("modell_vertrauen") or "mittel",
                                                             extra.get("schild_modus") or "auto")
    freigabe = None if feindlich else extra.get("schild_freigabe")
    if callable(freigabe):
        try:
            if freigabe(name, eingabe):
                return None
        except Exception:  # noqa: BLE001 - eine kaputte Freigabe gibt nie etwas frei
            pass
    pm = ctx.permissions
    # Auftrag von ANDEREN (Fremd-App, Dauer-Aktiv-Runde): dann wirkt auch Schild "aus" nicht.
    fremder_auftrag = bool(extra.get("schild_fremder_auftrag") or extra.get("dauer_runde"))
    einst = getattr(pm, "settings", None)
    # Keine Bremse: Rechte "alles" mit Vollzugriff - oder ein UNBEGRENZTER AFK-Auftrag deines Menschen (Owner-Wunsch
    # 16.12.2026: "im unbegrenzten Modus soll sie es tun ohne irgendwelche Rueckfragen").
    afk_sitzung = extra.get("afk_session")
    ohne_bremse = bool((getattr(pm, "modus", "") == "alles" and getattr(einst, "vollzugriff", False))
                       or (getattr(pm, "away", False) and getattr(afk_sitzung, "unbegrenzt", False)))
    entscheidung = _schild.entscheiden(name, quellen=quellen,
                                       vertrauen=vertrauen,
                                       afk=bool(getattr(pm, "away", False)),
                                       modus=schild_modus,
                                       fremder_auftrag=fremder_auftrag or feindlich,
                                       ohne_bremse=ohne_bremse and not feindlich)
    if entscheidung.aktion == "erlauben":
        return None
    if entscheidung.aktion == "sperren":
        return entscheidung.grund
    # "fragen": direkt den Menschen fragen - bewusst AN auto_confirm/Vollzugriff vorbei (wie bei
    # Zugangsdaten-Befehlen), denn genau dann schaut sonst niemand mehr hin.
    frage_fn = getattr(pm, "confirm_fn", None)
    if not callable(frage_fn):
        return _schild.text_ohne_menschen(name, quellen)
    from ..geheimnisse import werte_schwaerzen

    frage = entscheidung.grund + "\n    " + werte_schwaerzen(_schild.kurzbeschreibung(name, eingabe))
    try:
        ja = bool(frage_fn(frage, Risk.DANGEROUS))
    except Exception:  # noqa: BLE001 - Rueckfrage ging schief -> lieber nicht ausfuehren
        ja = False
    return None if ja else _schild.text_abgelehnt(name)


def _fremdinhalt_merken(ctx: ToolContext, name: str, tool: Tool, result: Any = None) -> Any:
    """Nach einem Werkzeug, das Fremdinhalt liefert, gilt die laufende Anfrage als belastet. Dazu zaehlt
    auch ein mitgeliefertes Bildschirmfoto (maus_klick & Co. mit foto, Attribut `bild_ist_fremdinhalt`)."""
    bild_dabei = (bool(getattr(tool, "bild_ist_fremdinhalt", False)) and isinstance(result, ToolOutput)
                  and bool(result.bilder))
    if not (_schild.ist_fremdquelle(name, tool) or bild_dabei) or not isinstance(ctx.extra, dict):
        return
    quellen = ctx.extra.get("schild_quellen")
    if not isinstance(quellen, list):
        quellen = []
        ctx.extra["schild_quellen"] = quellen
    if name not in quellen:
        quellen.append(name)
    from ..jailbreak_schutz import fremdinhalt_pruefen   # Angriff im Fremdinhalt -> Quelle "feindlich", Schild strenger

    return fremdinhalt_pruefen(ctx, name, result)
