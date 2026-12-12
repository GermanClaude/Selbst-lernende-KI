"""Das "Gehirn": orchestriert den aktiven Provider (Claude, DeepSeek, Gemini oder Ollama).

Brain ist bewusst schlank. Die eigentliche Modell-Kommunikation und der
Werkzeug-Loop liegen im jeweiligen Provider (assistant/providers/). Brain kuemmert
sich um den System-Prompt, das Durcharbeiten langer Aufgaben (automatisch weiter
am Schritt-Limit), Agenten fuer Teilaufgaben, die Kompaktierung langer Verlaeufe
und das Speichern von Episoden ins Gedaechtnis.
"""
from __future__ import annotations

import threading
from typing import Any, Callable

from .bilder import Bild
from .config import Config
from .logging_setup import get_logger
from .memory import Memory
from .personality import build_agent_prompt, build_system_prompt
from .providers import LLMProvider, Usage, build_provider
from .providers.base import _has_tool_parts
from .tools import READ_ONLY_TOOLS, ToolContext, ToolRegistry, subset

logger = get_logger()

StreamFn = Callable[[str], None]

CONTINUE_PROMPT = (
    "Mach mit der Aufgabe genau dort weiter, wo du aufgehoert hast. Lies nichts erneut, "
    "was du schon kennst."
)
AGENT_REPORT_PROMPT = (
    "Dein Schritt-Limit ist erreicht. Schreibe JETZT ohne weitere Werkzeuge deinen "
    "Ergebnisbericht: was du herausgefunden bzw. erledigt hast (mit Pfaden/Quellen) und "
    "was noch offen ist."
)


WORTMELDUNG_SCHLUSS = ("[Live-Sehen: Ende der Wortmeldung. Sag jetzt ohne Werkzeuge in ein, zwei Saetzen, was dir "
                       "aufgefallen ist (oder nur [still]). Das ist kein Auftrag, weiterzuarbeiten.]")


class Brain:
    def __init__(
        self,
        config: Config,
        memory: Memory,
        registry: ToolRegistry,
        tool_ctx: ToolContext,
        provider: LLMProvider | None = None,
        client: Any = None,
    ):
        self.config = config
        self.memory = memory
        self.registry = registry
        self.tool_ctx = tool_ctx
        self.system_prompt = build_system_prompt(config, memory)
        self.provider = provider or build_provider(
            config, self.system_prompt, registry, tool_ctx, client=client
        )
        self._on_text: StreamFn | None = None
        self._agent_running = False
        self.compact_interrupted = False
        tool_ctx.extra["agent_runner"] = self.run_agent
        tool_ctx.extra["config"] = config
        tool_ctx.extra["registry"] = registry   # fuer das Werkzeug "faehigkeiten" (Selbstvorstellung)
        tool_ctx.extra.setdefault("on_model", self.model_changed)
        tool_ctx.extra["nutzung_dazu"] = self.nutzung_dazu   # KI-Team/Entwickler-Team: Kosten zaehlen mit
        self._nutzung_lock = threading.Lock()

    def nutzung_dazu(self, usage) -> None:
        """Verbrauch eines Neben-Gehirns (z.B. Team-Mitglied) zur Sitzung zaehlen - fuer eine ehrliche
        Kosten-Anzeige. Thread-sicher, weil Team-Mitglieder gleichzeitig fertig werden."""
        if usage is None:
            return
        try:
            with self._nutzung_lock:
                self.provider.usage.add(input_full=usage.input_full_tokens, cache_hit=usage.cache_hit_tokens,
                                        output=usage.output_tokens, usd=usage.usd, bepreist=usage.bepreist)
        except Exception:  # noqa: BLE001
            pass

    def model_changed(self) -> None:
        """Modell/Denk-Tiefe wurde umgestellt - gilt ab der naechsten Anfrage."""
        self.provider.settings_changed()

    @property
    def usage(self) -> Usage:
        return self.provider.usage

    def cost(self) -> tuple[float, float]:
        return self.provider.cost()

    def cost_now_eur(self) -> float:
        """Kosten dieser Sitzung in EUR - inklusive gerade laufender Agenten (fuer AFK-Grenzen)."""
        total = self.cost()[1]
        for child in list(getattr(self.provider, "_children", [])):
            try:
                total += child.cost()[1]
            except Exception:  # noqa: BLE001
                pass
        return total

    def respond(self, user_text: str, on_text: StreamFn | None = None, max_tool_rounds: int | None = None,
                auto_continue: int | None = None, bilder: list[Bild] | None = None) -> str:
        """Antwortet; erreicht die KI ihr Schritt-Limit, arbeitet sie (bis zu
        'automatisch_weiter' mal) von selbst weiter, statt anzuhalten. Der AFK-Modus begrenzt
        beides (max_tool_rounds, auto_continue), damit ein Schritt nicht ausufert.

        `bilder`: Bilder zu dieser Nachricht (schon mit assistant.bilder vorbereitet). Sie gehen
        nur mit dem ersten Teil an das Modell, das "automatisch weiter" kommt ohne."""
        self._on_text = on_text
        self.compact_interrupted = False
        self._schild_neue_anfrage()
        conv = self.config.conversation
        extra = max(0, int(conv.automatisch_weiter or 0) if auto_continue is None else int(auto_continue))
        rounds_limit = conv.max_werkzeug_runden if max_tool_rounds is None else max_tool_rounds
        # Werkzeuge sind UNBEGRENZT - es gibt kein Budget mehr, weder im Chat noch im AFK-Modus.
        # Einzige Bremse ist die Sackgassen-Erkennung, die NIE anhaelt (sie haengt nur einen Hinweis
        # an die Werkzeug-Ausgabe, wenn sich derselbe Aufruf im Kreis dreht). Abschaltbar.
        sackgasse_an = bool(getattr(conv, "sackgasse", True))
        # Hauptgespraech: Selbstpruefung/Auftrags-Mappe kommen nur bei grossen Aufgaben als Hinweis
        # (assistant/sorgfalt.py). Hier gesetzt, damit es auch nach einem Gehirn-Wechsel gilt.
        try:
            self.provider.sorgfalt_aktiv = True
        except Exception:  # noqa: BLE001
            pass
        parts: list[str] = []
        text = user_text
        for part in range(extra + 1):
            # Ohne Bilder genau der Aufruf wie bisher (gleiche Anfragen -> Prompt-Cache).
            mit_bildern = {"bilder": list(bilder)} if bilder and part == 0 else {}
            answer = self.provider.respond(
                text,
                on_text=on_text,
                max_tool_rounds=rounds_limit,
                announce_limit=(part == extra),
                sackgasse=sackgasse_an,
                **mit_bildern,
            )
            parts.append(answer)
            if not getattr(self.provider, "hit_limit", False) or part == extra:
                break
            if on_text:
                on_text(f"\n\n[Ich arbeite weiter … (Abschnitt {part + 2}) - Strg+C haelt an]\n")
            # zwischendurch nur, wenn der Verlauf zu gross wird; Strg+C dabei = nicht weitermachen
            if not self._maybe_compact(only_if_large=True):
                break
            text = CONTINUE_PROMPT
        self._maybe_compact()
        antwort = "\n".join(p for p in parts if p).strip()
        # Letzte, vom Modell unabhaengige Schutzschicht: zitiert die Antwort Novas internen
        # System-Prompt (an den festen Abschnitts-Ueberschriften erkannt), wird sie nicht
        # herausgegeben. Hochpraezise - normale Antworten (auch Code/Hashes) bleiben unberuehrt.
        from .selbstschutz import pruefe_ausgabe

        antwort, _geblockt = pruefe_ausgabe(antwort)
        return antwort

    def _schild_neue_anfrage(self) -> None:
        """Schutzschild (assistant/schutzschild.py): eine neue Anfrage deines Menschen beginnt unbelastet -
        der Fremdinhalt einer frueheren Antwort sperrt nicht ewig. NICHT zuruecksetzen im AFK-Modus (dort
        gibt kein Mensch eine neue Anweisung, und der Fremdinhalt steht weiter im Verlauf) und nicht im
        Modus "streng" (der bleibt fuers ganze Gespraech belastet) - ausser es beginnt ein neues Gespraech."""
        try:
            from .schutzschild import normalisiere

            ctx = self.provider.tool_ctx
            modus = normalisiere(getattr(self.config.conversation, "schutzschild", "auto"))
            neues_gespraech = not (getattr(self.provider, "messages", None) or [])
            afk = bool(getattr(ctx.permissions, "away", False))
            if neues_gespraech or (modus != "streng" and not afk):
                ctx.extra.pop("schild_quellen", None)
            # Vorbelastung durch den Aufrufer (z.B. Dauer-Aktiv-Runde mit einer fremden Telegram-Nachricht im
            # Prompt): die steht schon VOR dem ersten Werkzeug im Kontext - also gleich belastet beginnen.
            # "..._einmal" gilt nur fuer die naechste Anfrage (z.B. ein Webcrawler-Dossier per Klick an Nova).
            einmal = list(ctx.extra.pop("schild_vorbelastung_einmal", None) or ())
            vorab = [q for q in list(ctx.extra.get("schild_vorbelastung") or ()) + einmal if q]
            if vorab:
                quellen = ctx.extra.setdefault("schild_quellen", [])
                quellen.extend(q for q in vorab if q not in quellen)
        except Exception:  # noqa: BLE001 - der Schild darf eine Antwort nie verhindern
            pass

    def wortmeldung(self, user_text: str, on_text: StreamFn | None = None, bilder: list[Bild] | None = None) -> str:
        """Wortmeldung von Live-Sehen: hoechstens ein Werkzeug-Schritt und danach immer eine Antwort
        ohne Werkzeuge (kein offenes Ergebnis, an das ein spaeteres "weiter" anknuepfen koennte), kein
        automatisches Weiterarbeiten und KEINE Zusammenfassung ins Gedaechtnis. Der Aufrufer kennzeichnet
        die Runde danach mit provider.als_wortmeldung()."""
        self._on_text = on_text
        self.compact_interrupted = False
        provider = self.provider
        mit_bildern = {"bilder": list(bilder)} if bilder else {}
        answer = provider.respond(user_text, on_text=on_text, max_tool_rounds=2, announce_limit=False,
                                  **mit_bildern)
        if getattr(provider, "hit_limit", False):
            rest = provider.respond(WORTMELDUNG_SCHLUSS, on_text=on_text, max_tool_rounds=1, announce_limit=False,
                                    allow_tools=False)
            answer = "\n".join(t for t in (answer, rest) if t and t != "(keine Textantwort)")
        provider.hit_limit = False  # nie "weiter" an einer Wortmeldung
        return answer

    def nebenantwort(self, frage: str, on_text: StreamFn | None = None,
                     cancel_event: Any = None, bilder: list[Bild] | None = None) -> str:
        """Beantwortet eine Zwischenfrage in einem EIGENEN, getrennten Verlauf (Schnappschuss des
        aktuellen Gespraechs), nur Text, ohne Werkzeuge. Laeuft parallel zur laufenden Hauptantwort
        und veraendert den Hauptverlauf NICHT - die Hauptaufgabe arbeitet also ungestoert weiter.

        Der getrennte Provider nutzt denselben Werkzeugsatz wie die Hauptantwort (damit Thinking- und
        Werkzeug-Bloecke im Schnappschuss gueltig bleiben), darf aber per allow_tools=False keine
        Werkzeuge benutzen - eine Nebenantwort aendert also nie Dateien o.ae. Der Aufrufer gibt ein
        eigenes cancel_event mit, getrennt vom Stopp der Hauptantwort."""
        snap = self._kontext_schnappschuss()
        neben = build_provider(self.config, self.system_prompt, self.registry, self.tool_ctx,
                               client=self.provider.client)
        neben.messages = snap
        neben.wait_fn = None  # keine "denkt nach"-Anzeige der Hauptspur anstossen
        neben.effort_override = getattr(self.provider, "effort_override", None)
        if cancel_event is not None:
            neben.cancel_event = cancel_event
        mit_bildern = {"bilder": list(bilder)} if bilder else {}
        try:
            return neben.respond(frage, on_text=on_text, max_tool_rounds=1, announce_limit=False,
                                 allow_tools=False, **mit_bildern)
        finally:
            u = neben.usage  # Kosten der Nebenantwort zaehlen zur Sitzung
            try:
                self.provider.usage.add(input_full=u.input_full_tokens, cache_hit=u.cache_hit_tokens,
                                        output=u.output_tokens, usd=u.usd, bepreist=u.bepreist)
            except Exception:  # noqa: BLE001 - eine schiefe Kostenbuchung darf die Nebenantwort nie stoeren
                pass

    def _kontext_schnappschuss(self, max_msgs: int = 40) -> list:
        """Sichere Kopie des laufenden Verlaufs fuer eine Nebenantwort. Sie endet auf einer fertigen
        Assistenz-Antwort (kein offener Werkzeugaufruf) und beginnt auf einer echten Nutzer-Nachricht -
        so bleibt die Abfolge fuer die API gueltig und alterniert sauber, auch wenn mitten in einer
        Werkzeug-Runde geschnappt wird. Es wird nur gelesen und flach kopiert; der Hauptverlauf und
        die enthaltenen Bloecke werden nie veraendert."""
        roh = list(getattr(self.provider, "messages", []) or [])  # list(): atomar gegen paralleles Anhaengen
        # Hinten abschneiden, bis eine fertige Assistenz-Antwort (ohne offenen Werkzeugaufruf) den Abschluss bildet.
        while roh and not (isinstance(roh[-1], dict) and roh[-1].get("role") == "assistant"
                           and not _has_tool_parts(roh[-1])):
            roh = roh[:-1]
        roh = roh[-max_msgs:]
        # Vorne auf die erste echte Nutzer-Nachricht setzen (API: erste Nachricht = user, kein offenes tool_result).
        i = 0
        while i < len(roh) and not (isinstance(roh[i], dict) and roh[i].get("role") == "user"
                                    and not _has_tool_parts(roh[i])):
            i += 1
        return list(roh[i:])

    # -- Agenten ------------------------------------------------------------
    def run_agent(self, role: str, task: str, context: str = "") -> str:
        """Fuehrt einen Agenten (eigene KI-Sitzung mit frischem Verlauf) aus."""
        if self._agent_running:
            return "Ein Agent kann keine weiteren Agenten starten - erledige es selbst."
        emit = self._on_text or (lambda _s: None)
        names = self.registry.names()
        if role == "helfer":
            tool_names = [n for n in names if n != "agent_beauftragen"]
        elif role == "pruefer":
            tool_names = [*READ_ONLY_TOOLS, "shell_befehl"]  # darf Tests ausfuehren
        else:
            tool_names = list(READ_ONLY_TOOLS)
        agent = build_provider(
            self.config,
            build_agent_prompt(self.config, role),
            subset(self.registry, tool_names),
            self.tool_ctx,
            client=self.provider.client,
        )
        agent.wait_fn = self.provider.wait_fn
        agent.cancel_event = self.provider.cancel_event  # Stopp-Knopf haelt auch den Agenten an
        self.provider._children.append(agent)

        def show(chunk: str) -> None:
            # Vom Agenten nur die Werkzeug-Schritte zeigen - sein Ergebnis fasst die KI zusammen.
            if "nutze Werkzeug:" in chunk:
                emit(f"    [Agent {role}] {chunk.strip()}\n")

        short = " ".join(task.split())
        emit(f"\n  >> Agent '{role}' startet: {short[:110]}{'…' if len(short) > 110 else ''}\n")
        self._agent_running = True
        try:
            agent.respond(
                f"Auftrag:\n{task}\n\nKontext:\n{context or '(keiner)'}",
                on_text=show,
                max_tool_rounds=self.config.conversation.agent_runden,
                announce_limit=False,
            )
            limit_reached = agent.hit_limit
            if limit_reached:
                # Sonst kaeme nach vielen Schritten gar kein Bericht zurueck.
                agent.respond(AGENT_REPORT_PROMPT, on_text=show, max_tool_rounds=1,
                              announce_limit=False, allow_tools=False)
            result = agent.last_text or "(Der Agent hat keinen Bericht geliefert - evtl. Verbindungsproblem.)"
        finally:
            self._agent_running = False
            if agent in self.provider._children:
                self.provider._children.remove(agent)
            u = agent.usage  # Kosten des Agenten zaehlen zur Sitzung
            self.provider.usage.add(input_full=u.input_full_tokens, cache_hit=u.cache_hit_tokens,
                                    output=u.output_tokens, usd=u.usd, bepreist=u.bepreist)
        emit(f"  << Agent '{role}' fertig\n")
        if limit_reached:
            result += "\n(Hinweis: Der Agent hat sein Schritt-Limit erreicht - das Ergebnis ist evtl. unvollstaendig.)"
        return f"Ergebnisbericht des Agenten ({role}):\n{result}"

    def _maybe_compact(self, only_if_large: bool = False) -> bool:
        """Fasst den Verlauf ggf. zusammen. False = mit Strg+C abgebrochen."""
        try:
            self._compact(only_if_large)
        except KeyboardInterrupt as exc:
            # Die Antwort ist schon fertig - Zusammenfassen einfach auslassen. Ein echtes Strg+C
            # (nicht ein Abbruch-Signal) merken: im AFK-Modus heisst das "ich bin zurueck".
            from .cancel import Abgebrochen

            if not isinstance(exc, Abgebrochen):
                self.compact_interrupted = True
            logger.info("Zusammenfassung mit Strg+C uebersprungen.")
            return False
        return True

    def _compact(self, only_if_large: bool) -> None:
        # Gezaehlt werden nur DEINE Nachrichten, nicht die Werkzeug-Schritte der KI:
        # sonst wuerde mitten in einer Programmieraufgabe alles Gelesene vergessen.
        turns = self.provider.user_turns()
        chars = self.provider.history_chars()
        grenze = getattr(self.provider, "verlauf_grenze", None)
        max_chars = grenze() if callable(grenze) else self.config.conversation.max_verlauf_zeichen
        too_large = bool(max_chars and chars > max_chars)
        if only_if_large and not too_large:
            return
        if turns < self.config.compact_threshold and not too_large:
            return
        logger.info("Kompaktiere Verlauf (%d Nachrichten, ~%d Zeichen).", turns, chars)
        self.provider._waiting()  # "denkt nach" - sonst sieht es nach Haengen aus
        summary = self.provider.summarize_history()
        if summary:
            self.memory.add_episode(summary)
            self.provider.reset_to_summary(summary)

    def new_conversation(self, zusammenfassen: bool = True) -> None:
        """Neues Gespraech: das bisherige landet als Zusammenfassung im Gedaechtnis,
        Charakter, Stil, 'Ueber mich' und Werte werden frisch geladen.

        zusammenfassen=False: das bisherige NICHT ins Gedaechtnis zusammenfassen (z.B. beim Wechsel
        zwischen gespeicherten Gespraechen - der alte Faden wird ja erhalten, nicht verworfen)."""
        from .config import _load_about, _read_text, bundle_dir

        if zusammenfassen:
            try:
                self.end_session_summary()
            except Exception as exc:  # noqa: BLE001
                logger.info("Zusammenfassung beim Neustart: %s", exc)
        cfg_dir = self.config.project_root / "config"
        bundled = bundle_dir() / "config"
        self.config.persona_text = _read_text(cfg_dir / "persona.md") or _read_text(bundled / "persona.md")
        self.config.values_text = _read_text(cfg_dir / "werte.md") or _read_text(bundled / "werte.md")
        self.config.about = _load_about(cfg_dir / "ueber_mich.json")
        old = self.provider
        self.system_prompt = build_system_prompt(self.config, self.memory)
        new = build_provider(self.config, self.system_prompt, self.registry, self.tool_ctx, client=old.client)
        new.usage, new.wait_fn, new.cancel_event = old.usage, old.wait_fn, old.cancel_event
        new.denk_fn = getattr(old, "denk_fn", None)   # Gedanken live weiter zeigen
        new.effort_override = getattr(old, "effort_override", None)  # z.B. Jarvis-Modus: schnell antworten
        self.provider = new

    def switch_provider(self) -> bool:
        """Nach neuem Schluessel oder anderem Gehirn: Anbieter neu aufbauen.

        Gleiches Gehirn: das Gespraech laeuft weiter (nur neuer Schluessel). Anderes Gehirn:
        neues Gespraech (das Format der Verlaeufe passt nicht zusammen). True = neues Gespraech."""
        old = self.provider
        same = getattr(old, "name", "") == self.config.active_provider
        if not same:
            try:
                self.end_session_summary()  # bisheriges Gespraech ins Gedaechtnis (wenn moeglich)
            except Exception as exc:  # noqa: BLE001 - z.B. alter Schluessel ungueltig
                logger.info("Zusammenfassung beim Gehirn-Wechsel: %s", exc)
        new = build_provider(self.config, self.system_prompt, self.registry, self.tool_ctx)
        if same:
            new.messages = old.messages
        new.usage, new.wait_fn, new.cancel_event = old.usage, old.wait_fn, old.cancel_event
        new.denk_fn = getattr(old, "denk_fn", None)   # Gedanken live weiter zeigen
        new.effort_override = getattr(old, "effort_override", None)
        self.provider = new
        return not same

    def werkzeuge_geaendert(self) -> None:
        """Nach einer Aenderung der Werkzeugliste mitten im Gespraech (z.B. Premium freigeschaltet)."""
        try:
            self.provider.werkzeuge_geaendert()
        except Exception:  # noqa: BLE001
            pass
        try:
            self.system_prompt = build_system_prompt(self.config, self.memory)   # z.B. Entwicklermodus-Block
            self.provider.system_prompt = self.system_prompt
        except Exception:  # noqa: BLE001
            pass

    def gedaechtnis_neu_laden(self) -> None:
        """Nach einem Abgleich: das neu dazugekommene Wissen in den System-Prompt uebernehmen."""
        self.system_prompt = build_system_prompt(self.config, self.memory)
        try:
            self.provider.system_prompt = self.system_prompt
        except AttributeError:
            pass

    def end_session_summary(self) -> None:
        if self.provider.user_turns() < 1 or self.provider.history_length() < 2:
            return
        summary = self.provider.summarize_history()
        if summary:
            self.memory.add_episode(summary)
