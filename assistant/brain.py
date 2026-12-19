"""Das "Gehirn": orchestriert den aktiven Provider (Claude, DeepSeek, Gemini oder Ollama).

Brain ist bewusst schlank. Die eigentliche Modell-Kommunikation und der
Werkzeug-Loop liegen im jeweiligen Provider (assistant/providers/). Brain kuemmert
sich um den System-Prompt, das Durcharbeiten langer Aufgaben (automatisch weiter
am Schritt-Limit), Agenten fuer Teilaufgaben, die Kompaktierung langer Verlaeufe
und das Speichern von Episoden ins Gedaechtnis.
"""
from __future__ import annotations

import threading
import time
from typing import Any, Callable

from .bilder import Bild
from .config import Config
from .logging_setup import get_logger
from .memory import Memory
from .personality import build_agent_prompt, build_system_prompt
from .providers import LLMProvider, Usage, build_provider
from .providers.base import KEINE_TEXTANTWORT, _has_tool_parts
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


def _zusammenfassen(provider, nachrichten: list) -> str:
    """summarize_history auf einer FESTEN Kopie des Verlaufs - die naechste Antwort darf waehrenddessen schon
    weiterlaufen und den echten Verlauf verlaengern. Gehirne ohne diesen Parameter fassen wie bisher zusammen."""
    import inspect

    fn = provider.summarize_history
    try:
        if "nachrichten" in inspect.signature(fn).parameters:
            return fn(nachrichten=nachrichten)
    except (TypeError, ValueError):
        pass
    return fn()


def _kreis_ende(provider) -> None:
    """Kreis-Eskalation eines Gehirns beenden: die Denk-Tiefe zurueck auf den Wert von VOR dem Kreis
    (LLMProvider.kreis_zuruecksetzen). Stoert nie eine Antwort."""
    fn = getattr(provider, "kreis_zuruecksetzen", None)
    if callable(fn):
        try:
            fn()
        except Exception:  # noqa: BLE001
            pass


def _zusammen(*teile: str, trenner: str = "\n\n") -> str:
    """Antwort-Teile verbinden - ohne den Platzhalter einer Runde ganz ohne Text, sobald es echten Text gibt."""
    echte = [t for t in teile if t and t.strip() != KEINE_TEXTANTWORT]
    if echte:
        return trenner.join(echte)
    return next((t for t in teile if t), "")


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
        # Welches Gehirn antwortet GERADE (auch nach einem Autopilot-Wechsel)? Fuer Sperren wie owner_generator.
        tool_ctx.extra["gehirn_aktuell"] = lambda: str(getattr(self.provider, "name", "") or "")
        self._nutzung_lock = threading.Lock()
        # Gehirn-Autopilot (assistant/gehirnwahl.py): Tempo-Messung je Runde, Stand fuer die Oberflaeche.
        self.autopilot_stand: dict = {}
        self._runde_ok: bool | None = None
        self._runde_status: int | None = None
        self._offline_von: str | None = None    # laeuft lokal, weil das Internet fehlte (Offline-Gehirn)
        self._kompakt_faden: threading.Thread | None = None
        # Ergebnis des Zusammenfassens im Hintergrund: (Gehirn, Anzahl zusammengefasster Nachrichten, Text) - wird
        # erst zwischen zwei Antworten eingesetzt, nie mitten in einer (assistant/einwurf.py: Owner 17.12.2026).
        self._kompakt_ergebnis: tuple | None = None
        self._kompakt_nummer = 0        # zaehlt hoch, sobald ein laufendes Zusammenfassen nicht mehr gilt
        # Die App setzt eine fertige Zusammenfassung selbst VOR ihrem Schnappschuss ein (True); respond() darf sie
        # dann nicht mehr dazwischen einsetzen (der Schnappschuss wuerde sonst nicht mehr stimmen).
        self.kompakt_nur_vor_antwort = False
        # Woraus ein anderes Gehirn gebaut wird (Tests ersetzen das). In Tests ohne Ersatz: kein echter Wechsel.
        self._fabrik = build_provider
        from .feedback import testlauf_ohne_netz

        # Zusammenfassen nach der Antwort im Hintergrund (Tests: wie bisher gleich, damit sie pruefbar bleiben).
        self.kompakt_im_hintergrund = not testlauf_ohne_netz()
        self._anschliessen(self.provider)

    # -- Gehirn-Autopilot ------------------------------------------------------------------------
    def _gesundheit(self):
        from .gehirnwahl import gesundheit_fuer

        return gesundheit_fuer(getattr(self.config, "project_root", None))

    def _anschliessen(self, provider) -> None:
        """Tempo und Fehler jeder Modell-Runde an den Autopiloten melden (auch fuer ein Ausweich-Gehirn)."""
        def gemessen(name: str, erstes: float | None, dauer: float) -> None:
            self._runde_ok = True
            self._gesundheit().gemessen(name, erstes, dauer)

        def fehler(name: str, status: int | None, text: str) -> None:
            self._runde_ok = False
            self._runde_status = status
            self._gesundheit().fehler_melden(name, status, text)

        try:
            provider.messung_fn = gemessen
            provider.fehler_fn = fehler
        except Exception:  # noqa: BLE001 - Test-Doubles ohne Attribute
            pass

    def _autopilot_an(self) -> bool:
        g = getattr(self.config, "gehirnwahl", None)
        return bool(g is not None and getattr(g, "aktiv", False))

    def _gehirn_wechseln(self, gehirn: str, grund: str, on_text: StreamFn | None) -> bool:
        """Fuer diese und die folgenden Antworten ein anderes Gehirn - Verlauf wird mitgenommen (und bei Claude
        umgeschrieben). Die gespeicherte Einstellung bleibt, wie sie ist."""
        from .gehirnwahl import verlauf_uebertragen
        from .team import gehirn_label

        alt = self.provider
        from .feedback import testlauf_ohne_netz

        if self._fabrik is build_provider and testlauf_ohne_netz():
            return False        # Tests bauen nie ein echtes Gehirn (Netz, Schluessel)
        try:
            neu = self._fabrik(self.config, self.system_prompt, self.registry, self.tool_ctx, provider_name=gehirn)
        except Exception as exc:  # noqa: BLE001
            logger.info("Autopilot: %s nicht startbar: %s", gehirn, exc)
            return False
        if getattr(neu, "client", True) is None:      # Paket/Schluessel fehlt
            return False
        try:
            alt._verlauf_reparieren()
        except Exception:  # noqa: BLE001
            pass
        verlauf_uebertragen(alt, neu)
        neu.usage, neu.wait_fn, neu.cancel_event = alt.usage, alt.wait_fn, alt.cancel_event
        neu.denk_fn = getattr(alt, "denk_fn", None)
        neu.einwurf_fn = getattr(alt, "einwurf_fn", None)     # Einwurf bleibt mitten in der Aufgabe erhalten
        alt.einwurf_fn = None
        _kreis_ende(alt)        # nie das Kreis-"high" mitnehmen - sonst bliebe es beim neuen Gehirn fuer immer
        neu.effort_override = getattr(alt, "effort_override", None)
        self._anschliessen(neu)
        self.provider = neu
        self.autopilot_stand = {"gehirn": gehirn, "label": gehirn_label(gehirn), "grund": grund}
        logger.info("Autopilot: %s -> %s (%s)", getattr(alt, "name", "?"), gehirn, grund)
        if on_text:
            on_text(f"\n[Gehirn-Autopilot: {grund}.]\n\n")
        return True

    def _autopilot_vor(self, user_text: str, bilder, on_text: StreamFn | None):
        """Vor der Antwort: Art der Aufgabe erkennen, ggf. Gehirn wechseln, Denk-Tiefe fuer DIESE Antwort setzen.
        Gibt (wahl, gesetzt) zurueck - gesetzt=True heisst: effort_override nach der Antwort zuruecksetzen."""
        # Ein Rest-"high" aus einem abgebrochenen Kreis ist KEIN Live-/Sprachmodus (siehe unten) - erst weg damit.
        _kreis_ende(self.provider)
        if not self._autopilot_an():
            return None, False
        from .gehirnwahl import waehlen

        try:
            zeichen = self.provider.history_chars()
        except Exception:  # noqa: BLE001
            zeichen = 0
        try:
            wahl = waehlen(self.config, user_text, bilder=len(bilder or []), aktiv=getattr(self.provider, "name", None),
                           verlauf_zeichen=zeichen, gesundheit=self._gesundheit())
        except Exception:  # noqa: BLE001 - der Autopilot darf nie eine Antwort verhindern
            logger.debug("Autopilot-Wahl ging nicht", exc_info=True)
            return None, False
        if wahl.wechsel and wahl.gehirn != getattr(self.provider, "name", None):
            self._gehirn_wechseln(wahl.gehirn, wahl.grund, on_text)
        gesetzt = False
        if getattr(self.provider, "effort_override", None) is None:   # Live-/Sprachmodus hat Vorrang
            try:
                self.provider.effort_override = wahl.denken
                gesetzt = True
            except Exception:  # noqa: BLE001
                pass
        self.autopilot_stand = {**self.autopilot_stand, "art": wahl.art, "denken": wahl.denken,
                                "gehirn": getattr(self.provider, "name", ""), "grund": wahl.grund}
        return wahl, gesetzt

    def _ausweichen(self, text: str, snapshot: int, wahl, on_text: StreamFn | None, **kw) -> str | None:
        """Die Runde ist am Gehirn gescheitert (Schluessel ungueltig, kein Guthaben, Ueberlast, Verbindung):
        mit dem naechsten gesunden Gehirn noch einmal - ohne dass der Mensch etwas tun muss."""
        from .gehirnwahl import ausweich_gehirn
        from .team import gehirn_label

        alt = getattr(self.provider, "name", "")
        art = wahl.art if wahl is not None else "plaudern"
        for _versuch in range(2):
            neu = ausweich_gehirn(self.config, getattr(self.provider, "name", ""), art, self._gesundheit())
            if not neu:
                return None
            von_vorn = self.provider.drop_turn(snapshot, text)
            status = f" (Fehler {self._runde_status})" if self._runde_status else ""
            if not self._gehirn_wechseln(neu, f"{gehirn_label(alt)} antwortet gerade nicht{status} \u2013 "
                                              f"{gehirn_label(neu)} springt ein", on_text):
                self._gesundheit().fehler_melden(neu, 0, "nicht startbar")
                continue
            if wahl is not None and getattr(self.provider, "effort_override", None) is None:
                self.provider.effort_override = wahl.denken
            self._runde_ok = None
            antwort = self.provider.respond(text if von_vorn else CONTINUE_PROMPT, on_text=on_text, **kw)
            if self._runde_ok is not False:
                return antwort
            alt = neu
        return None

    def _offline_ausweichen(self, text: str, snapshot: int, on_text: StreamFn | None, **kw) -> str | None:
        """Offline-Gehirn (Wunschliste 5): Runde gescheitert UND kein Internet -> mit dem lokalen Gehirn (Ollama/
        Strata) weiter. Zurueck geht es von selbst, sobald das Netz wieder da ist (_offline_zurueck)."""
        from . import offline_gehirn as O
        from .team import gehirn_label

        alt = getattr(self.provider, "name", "") or ""
        if not O.an(self.config) or alt in O.LOKALE:
            return None
        try:
            if O.internet_da():
                return None
            lokal = O.lokales_gehirn(self.config)
        except Exception:  # noqa: BLE001
            return None
        if not lokal:
            if on_text:
                on_text("\n[Kein Internet \u2013 und auf diesem PC l\u00e4uft kein lokales Gehirn (z.B. Ollama mit "
                        "einem Modell). Sobald eins l\u00e4uft, arbeite ich auch offline weiter.]\n")
            return None
        if lokal == "ollama" and not O.modell_fuer_ollama(self.config) == str(
                getattr(getattr(self.config, "ollama", None), "model", "") or ""):
            if on_text:
                on_text("\n[Kein Internet \u2013 Ollama l\u00e4uft, aber das eingestellte Modell fehlt. W\u00e4hle "
                        "auf der Ollama-Seite ein vorhandenes Modell.]\n")
            return None
        von_vorn = self.provider.drop_turn(snapshot, text)
        if not self._gehirn_wechseln(lokal, f"Kein Internet \u2013 ich arbeite offline mit {gehirn_label(lokal)} "
                                            "weiter", on_text):
            return None
        self._offline_von = alt
        self._runde_ok = None
        return self.provider.respond(text if von_vorn else CONTINUE_PROMPT, on_text=on_text, **kw)

    def _offline_zurueck(self, on_text: StreamFn | None) -> None:
        """Laeuft Nova wegen fehlenden Internets lokal und ist das Netz wieder da: zurueck zum gewohnten Gehirn."""
        von = getattr(self, "_offline_von", None)
        if not von:
            return
        from . import offline_gehirn as O
        from .team import gehirn_label

        try:
            if not O.internet_da():
                return
        except Exception:  # noqa: BLE001
            return
        if self._gehirn_wechseln(von, f"Das Internet ist wieder da \u2013 zur\u00fcck zu {gehirn_label(von)}",
                                 on_text):
            self._offline_von = None

    def _gegenpruefen(self, auftrag: str, antwort: str, wahl, on_text: StreamFn | None) -> str:
        """Gruendlich (Einstellung gehirnwahl.gruendlich): ein ANDERES Gehirn prueft die Arbeit. Findet es echte
        Fehler, bessert Nova einmal nach. Kostet einen Zusatz-Aufruf - deshalb standardmaessig aus."""
        modus = str(getattr(getattr(self.config, "gehirnwahl", None), "gruendlich", "aus") or "aus").lower()
        if modus not in ("code", "immer") or not antwort:
            return antwort
        from . import gegenpruefung

        schritte = gegenpruefung.schritte_seit(getattr(self.provider, "messages", []) or [], auftrag)
        if modus == "code" and (wahl is None or wahl.art != "code") and not schritte.get("code"):
            return antwort
        if modus == "immer" and not schritte.get("werkzeuge") and len(antwort) < 400:
            return antwort      # kurze Plauder-Antwort ohne Arbeit: nichts zu pruefen
        from .feedback import testlauf_ohne_netz

        if self._fabrik is build_provider and testlauf_ohne_netz():
            return antwort      # Tests rufen nie ein echtes Pruef-Gehirn
        ergebnis = gegenpruefung.pruefen(self.config, self.registry, self.tool_ctx, auftrag, antwort, schritte,
                                         aktiv=getattr(self.provider, "name", ""), gesundheit=self._gesundheit(),
                                         fabrik=self._fabrik)
        if ergebnis is None:
            return antwort
        if on_text:
            on_text("\n\n" + ergebnis.anzeige + "\n")
        if ergebnis.ok:
            return antwort + "\n\n" + ergebnis.anzeige
        self.autopilot_stand = {**self.autopilot_stand, "gegenpruefung": ergebnis.pruefer}
        self._kreis_hilfe_aus()     # in der Nachbesserung uebernimmt niemand -> Kreis nie als "Runde beenden"
        try:
            nachbesserung = self.provider.respond(ergebnis.auftrag_an_nova, on_text=on_text, sackgasse=True)
        finally:
            _kreis_ende(self.provider)  # auch bei Stopp/Fehler: Denk-Tiefe nicht auf "high" stehen lassen
        return _zusammen(antwort, ergebnis.anzeige, nachbesserung)

    def _kreis_hilfe_vorbereiten(self, wahl) -> None:
        """Darf bei einem Kreis ein anderes Gehirn uebernehmen? (Autopilot an und ein zweites gesundes Gehirn da)"""
        from .gehirnwahl import ausweich_gehirn

        moeglich = False
        if self._autopilot_an():
            try:
                art = wahl.art if wahl is not None else "denken"
                moeglich = bool(ausweich_gehirn(self.config, getattr(self.provider, "name", ""), art,
                                                self._gesundheit()))
            except Exception:  # noqa: BLE001
                moeglich = False
        try:
            self.provider.kreis_hilfe_moeglich = moeglich
        except Exception:  # noqa: BLE001
            pass

    def _kreis_hilfe_aus(self) -> None:
        """Ab jetzt darf ein Kreis die Runde NICHT mehr beenden, damit ein anderes Gehirn uebernimmt - nur die
        Hauptrunde in respond() hat danach _kreis_hilfe, das wirklich uebergibt. Sonst endete z.B. eine
        Nachbesserung (Gegenpruefung) mitten im Kreis ohne Text, und niemand machte weiter."""
        try:
            self.provider.kreis_hilfe_moeglich = False
        except Exception:  # noqa: BLE001
            pass

    def _kreis_bericht(self, antwort: str, on_text: StreamFn | None) -> str:
        """Nichts half gegen den Kreis (sackgasse.STAU_ENDE/NOTBREMSE): Nova sagt in einer Antwort OHNE Werkzeuge, was sie
        herausgefunden hat und woran es haengt - statt stumm weiter im Kreis zu laufen oder nur "gib mir einen Tipp"."""
        prov = self.provider
        if not getattr(prov, "kreis_ende", False):
            return antwort
        prov.kreis_ende = False
        _kreis_ende(prov)
        from .providers.base import KEINE_TEXTANTWORT, KREIS_ABBRUCH_NOTE

        if on_text:
            on_text("\n\n")
        try:
            bericht = prov.respond(
                "[Halt: Du hast dich im Kreis gedreht - viele Schritte ohne neue Erkenntnis und ohne Veraenderung. Keine "
                "Werkzeuge mehr in dieser Antwort. Sag deinem Menschen jetzt kurz und ehrlich: was du sicher herausgefunden "
                "hast (wichtige Fehlermeldungen genau nennen), woran es haengt, und welchen naechsten Schritt du "
                "vorschlaegst oder welche Entscheidung du von ihm brauchst.]",
                on_text=on_text, allow_tools=False, announce_limit=False, sackgasse=False)
        except Exception:  # noqa: BLE001 - dann eben der feste Text
            logger.info("Kreis-Bericht ging nicht", exc_info=True)
            bericht = ""
        if not str(bericht or "").strip() or bericht == KEINE_TEXTANTWORT:
            bericht = KREIS_ABBRUCH_NOTE.strip()
            if on_text:
                on_text(bericht)
        return _zusammen(antwort, bericht)

    def _kreis_hilfe(self, antwort: str, wahl, on_text: StreamFn | None, **kw) -> str:
        """Das Gehirn drehte sich im Kreis (gesperrter Aufruf immer wieder): ein ANDERES Gehirn uebernimmt mit dem
        ganzen Verlauf und frischem Blick und arbeitet weiter - statt die Antwort abzubrechen (Owner 15.12.2026).
        Laesst sich kein anderes Gehirn starten, arbeitet dasselbe Gehirn mit frischem Blick weiter (die Runde
        endete sonst ohne Text)."""
        _kreis_ende(self.provider)
        self._kreis_hilfe_aus()
        if not getattr(self.provider, "kreis_hilfe", False):
            return antwort
        from .gehirnwahl import ausweich_gehirn
        from .team import gehirn_label

        alt = getattr(self.provider, "name", "")
        sackgasse = getattr(self.provider, "_sackgasse", None)
        schritt = getattr(sackgasse, "letzter_gesperrter", "") or "derselbe Schritt"
        art = wahl.art if wahl is not None else "denken"
        neu = ausweich_gehirn(self.config, alt, art, self._gesundheit())
        if neu and self._gehirn_wechseln(
                neu, f"{gehirn_label(alt)} h\u00e4ngt an einer Stelle fest \u2013 {gehirn_label(neu)} \u00fcbernimmt "
                     "mit frischem Blick", on_text):
            auftrag = (f"Du uebernimmst eine laufende Aufgabe von einem anderen Gehirn. Es hat sich im Kreis "
                       f"gedreht: Es hat immer wieder denselben Schritt ('{schritt}') versucht, der jedes Mal genau "
                       "dasselbe ergab. Lies den Verlauf, finde heraus, warum es dort nicht weiterging, und erledige "
                       "die Aufgabe auf einem ANDEREN Weg. Hoer erst auf, wenn die Aufgabe erledigt ist oder du klar "
                       "sagen kannst, was noch fehlt.")
        else:
            auftrag = (f"Du hast dich im Kreis gedreht: Du hast immer wieder denselben Schritt ('{schritt}') "
                       "versucht, der jedes Mal genau dasselbe ergab. Halte inne, finde heraus, warum es dort nicht "
                       "weiterging, und erledige die Aufgabe auf einem ANDEREN Weg. Hoer erst auf, wenn die Aufgabe "
                       "erledigt ist oder du klar sagen kannst, was noch fehlt.")
        if getattr(self.provider, "effort_override", None) is None:
            self.provider.effort_override = "high"
            gesetzt = True
        else:
            gesetzt = False
        try:
            self._kreis_hilfe_aus()      # nur einmal pro Antwort uebergeben
            weiter = self.provider.respond(auftrag, on_text=on_text, **kw)
        finally:
            _kreis_ende(self.provider)
            if gesetzt:
                try:
                    self.provider.effort_override = None
                except Exception:  # noqa: BLE001
                    pass
        return _zusammen(antwort, weiter)

    def _kompaktierung_abwarten(self, warten: bool = True, einsetzen: bool = True) -> None:
        """Zusammenfassen im Hintergrund: ist es fertig, das Ergebnis JETZT (zwischen zwei Antworten) einsetzen.
        warten=False (eine neue Nachricht kommt): NICHT darauf warten - frueher stand die naechste Antwort hier
        bis zu 1-2 Minuten (bis zu 400.000 Zeichen rein, bis zu 4000 Tokens raus). Die Antwort laeuft dann mit dem
        bisherigen Verlauf, die Zusammenfassung kommt beim naechsten Mal dazu. Gewartet wird nur noch, wenn der
        Verlauf schon weit ueber der Grenze ist (kleine Modelle wuerden sonst ueberlaufen)."""
        t = self._kompakt_faden
        if t is not None and t.is_alive():
            if not warten and not self._verlauf_viel_zu_gross():
                return
            t.join()
        self._kompakt_faden = None
        if einsetzen:
            self._kompakt_einsetzen()

    def _verlauf_viel_zu_gross(self) -> bool:
        try:
            grenze = getattr(self.provider, "verlauf_grenze", None)
            max_chars = grenze() if callable(grenze) else self.config.conversation.max_verlauf_zeichen
            return bool(max_chars) and self.provider.history_chars() > 2 * int(max_chars)
        except Exception:  # noqa: BLE001 - im Zweifel lieber warten (sicher)
            return True

    def kompaktierung_verwerfen(self) -> None:
        """Nachrichten wurden geloescht: eine laufende oder fertige Zusammenfassung kennt sie noch - wegwerfen."""
        self._kompakt_nummer += 1
        self._kompakt_ergebnis = None
        self._kompakt_faden = None

    def verlauf_setzen(self, messages: list) -> None:
        """Bereinigten Verlauf einsetzen (Nachrichten geloescht) und den System-Prompt frisch bauen - das Gedaechtnis
        steht darin und hat sich gerade geaendert."""
        self.kompaktierung_verwerfen()
        self.gedaechtnis_neu_laden()
        prov = self.provider
        neu = list(messages)
        if neu and isinstance(neu[0], dict) and neu[0].get("role") == "system":
            neu[0] = {**neu[0], "content": self.system_prompt}
        prov.messages = neu
        prov._bild_turn = None
        prov.hit_limit = False

    def _kompakt_einsetzen(self) -> None:
        """Fertige Zusammenfassung einsetzen: die zusammengefassten Nachrichten werden durch sie ersetzt, alles,
        was seitdem dazukam (die naechste Antwort lief ja schon weiter), bleibt dahinter erhalten."""
        erg, self._kompakt_ergebnis = self._kompakt_ergebnis, None
        if not erg:
            return
        prov, anzahl, summary = erg
        nachrichten = getattr(prov, "messages", None)
        if not summary or prov is not self.provider or nachrichten is None or len(nachrichten) < anzahl:
            return                         # inzwischen anderes Gehirn / neues Gespraech: Ergebnis verfallen lassen
        rest = list(nachrichten[anzahl:])
        try:
            self.memory.add_episode(summary)
        except Exception as exc:  # noqa: BLE001
            logger.info("Zusammenfassung nicht ins Gedaechtnis: %s", exc)
        prov.reset_to_summary(summary)
        prov.messages.extend(rest)

    def _kompaktieren_danach(self) -> None:
        """Zusammenfassen erst NACH der Antwort und im Hintergrund - die Antwort ist sofort fertig. Zusammengefasst
        wird eine feste Kopie des Verlaufs; eingesetzt wird das Ergebnis erst vor der naechsten Antwort."""
        if not (self._autopilot_an() and self.kompakt_im_hintergrund):
            self._maybe_compact()
            return
        if (self._kompakt_faden is not None and self._kompakt_faden.is_alive()) or self._kompakt_ergebnis:
            return                          # laeuft schon / liegt bereit - nicht doppelt
        prov = self.provider
        kopie = list(getattr(prov, "messages", []) or [])
        if not self._kompakt_noetig():
            return
        nummer = self._kompakt_nummer

        def los() -> None:
            try:
                logger.info("Kompaktiere Verlauf (%d Nachrichten, ~%d Zeichen) im Hintergrund.",
                            prov.user_turns(), prov.history_chars())
                start = time.monotonic()
                summary = _zusammenfassen(prov, kopie)
                if summary and nummer == self._kompakt_nummer:   # sonst inzwischen verworfen (Nachrichten geloescht)
                    self._kompakt_ergebnis = (prov, len(kopie), summary)
                    logger.info("Zusammenfassung im Hintergrund fertig (%.1f s).", time.monotonic() - start)
            except BaseException:  # noqa: BLE001 - z.B. Stopp-Knopf; die Antwort ist laengst da
                logger.info("Zusammenfassen im Hintergrund abgebrochen.")

        self._kompakt_faden = threading.Thread(target=los, name="verlauf-zusammenfassen", daemon=True)
        self._kompakt_faden.start()

    def _kompakt_noetig(self) -> bool:
        """Dieselben Schwellen wie _compact(): genug deiner Nachrichten oder der Verlauf ist zu gross."""
        turns = self.provider.user_turns()
        chars = self.provider.history_chars()
        grenze = getattr(self.provider, "verlauf_grenze", None)
        max_chars = grenze() if callable(grenze) else self.config.conversation.max_verlauf_zeichen
        return turns >= self.config.compact_threshold or bool(max_chars and chars > max_chars)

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
        self._kompaktierung_abwarten(warten=False, einsetzen=not self.kompakt_nur_vor_antwort)   # nie warten
        # Jailbreak-Schutz (assistant/jailbreak_schutz.py): Verdacht -> fester Zusatz + Ausgabe-Wache, Angriff ->
        # Antwort erst nach dem Waechter (anderes Gehirn). Harmlose Nachrichten: nichts aendert sich.
        from . import jailbreak_schutz as _js

        _jb = _js.nachricht_pruefen(self.tool_ctx, user_text,
                                    neues_gespraech=not (getattr(self.provider, "messages", None) or []))
        _wache = _js.ausgabe_wache(on_text, _jb, system_prompt=self.system_prompt)
        if _wache is not None:
            on_text = _wache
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
            self.provider.kreis_bericht = True
        except Exception:  # noqa: BLE001
            pass
        parts: list[str] = []
        text = _js.mit_zusatz(user_text, _jb)
        self._offline_zurueck(on_text)
        wahl, stufe_gesetzt = self._autopilot_vor(user_text, bilder, on_text)
        try:
            for part in range(extra + 1):
                # Ohne Bilder genau der Aufruf wie bisher (gleiche Anfragen -> Prompt-Cache).
                mit_bildern = {"bilder": list(bilder)} if bilder and part == 0 else {}
                snapshot = len(getattr(self.provider, "messages", []) or [])
                self._runde_ok, self._runde_status = None, None
                self._kreis_hilfe_vorbereiten(wahl)
                try:
                    answer = self.provider.respond(
                        text,
                        on_text=on_text,
                        max_tool_rounds=rounds_limit,
                        announce_limit=(part == extra),
                        sackgasse=sackgasse_an,
                        **mit_bildern,
                    )
                finally:
                    # Nur diese Hauptrunde darf fuer eine Uebergabe enden (provider.kreis_hilfe sagt, ob es dazu
                    # kam) - jeder spaetere Aufruf (Ausweich-Gehirn, Nachbesserung, Wortmeldung) nicht mehr.
                    self._kreis_hilfe_aus()
                if self._runde_ok is False and self._runde_status not in (400, 413, 422):
                    # Das Gehirn ist gescheitert (nicht die Anfrage selbst). Fehlt das Internet ganz, hilft kein
                    # anderes Cloud-Gehirn -> zuerst das lokale (Offline-Gehirn), sonst das naechste gesunde.
                    weiter_kw = dict(max_tool_rounds=rounds_limit, announce_limit=(part == extra),
                                     sackgasse=sackgasse_an, **mit_bildern)
                    ersatz = self._offline_ausweichen(text, snapshot, on_text, **weiter_kw)
                    if ersatz is None and self._autopilot_an():
                        ersatz = self._ausweichen(text, snapshot, wahl, on_text, **weiter_kw)
                    if ersatz is not None:
                        answer = ersatz
                answer = self._kreis_hilfe(answer, wahl, on_text, max_tool_rounds=rounds_limit,
                                           announce_limit=(part == extra), sackgasse=sackgasse_an)
                answer = self._kreis_bericht(answer, on_text)
                parts.append(answer)
                if not getattr(self.provider, "hit_limit", False) or part == extra:
                    break
                if on_text:
                    on_text(f"\n\n[Ich arbeite weiter \u2026 (Abschnitt {part + 2}) - Strg+C haelt an]\n")
                # zwischendurch nur, wenn der Verlauf zu gross wird; Strg+C dabei = nicht weitermachen
                if not self._maybe_compact(only_if_large=True):
                    break
                text = CONTINUE_PROMPT
        finally:
            # Auch nach Stopp-Knopf oder Fehler mitten im Kreis: Denk-Tiefe zurueck auf den Wert von vor dem Kreis -
            # sonst haelt _autopilot_vor das uebrig gebliebene "high" fuer den Live-Modus und es bleibt fuer immer.
            _kreis_ende(self.provider)
            self._kreis_hilfe_aus()
            if stufe_gesetzt:
                try:
                    self.provider.effort_override = None
                except Exception:  # noqa: BLE001
                    pass
        antwort = _zusammen(*parts, trenner="\n").strip()
        antwort = self._gegenpruefen(user_text, antwort, wahl, on_text)
        from .feedback import testlauf_ohne_netz

        antwort = _js.antwort_absichern(
            antwort, _jb, wache=_wache, config=self.config, registry=self.registry, tool_ctx=self.tool_ctx,
            aktiv=getattr(self.provider, "name", ""), gesundheit=self._gesundheit(), fabrik=self._fabrik,
            waechter_moeglich=not (self._fabrik is build_provider and testlauf_ohne_netz()),
            system_prompt=self.system_prompt).text
        self._kompaktieren_danach()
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
        emit(f"\n  >> Agent '{role}' startet: {short[:110]}{'\u2026' if len(short) > 110 else ''}\n")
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

    def _compact(self, only_if_large: bool, still: bool = False) -> None:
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
        logger.info("Kompaktiere Verlauf (%d Nachrichten, ~%d Zeichen)%s.", turns, chars,
                    " im Hintergrund" if still else "")
        if not still:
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

        self._kompaktierung_abwarten()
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
        _kreis_ende(old)   # ein Kreis-"high" nie ins neue Gehirn mitnehmen
        new.effort_override = getattr(old, "effort_override", None)  # z.B. Jarvis-Modus: schnell antworten
        self._anschliessen(new)
        self.autopilot_stand = {}
        self.provider = new

    def switch_provider(self) -> bool:
        """Nach neuem Schluessel oder anderem Gehirn: Anbieter neu aufbauen.

        Gleiches Gehirn: das Gespraech laeuft weiter (nur neuer Schluessel). Anderes Gehirn:
        neues Gespraech (das Format der Verlaeufe passt nicht zusammen). True = neues Gespraech."""
        self._kompaktierung_abwarten()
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
        _kreis_ende(old)
        new.effort_override = getattr(old, "effort_override", None)
        self._anschliessen(new)
        self.autopilot_stand = {}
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

    def prompt_auffrischen(self) -> None:
        """Nach einer Einstellung, die im System-Prompt steht (Kraftstufe, extrem beim Coden, Folgefehler ...):
        gilt so ab der naechsten Antwort statt erst nach einem Neustart."""
        try:
            self.system_prompt = build_system_prompt(self.config, self.memory)
            self.provider.system_prompt = self.system_prompt
        except Exception:  # noqa: BLE001 - dann eben nach dem naechsten Neustart
            pass

    def gedaechtnis_neu_laden(self) -> None:
        """Nach einem Abgleich: das neu dazugekommene Wissen in den System-Prompt uebernehmen."""
        self.system_prompt = build_system_prompt(self.config, self.memory)
        try:
            self.provider.system_prompt = self.system_prompt
        except AttributeError:
            pass

    def end_session_summary(self) -> None:
        self._kompaktierung_abwarten()
        if self.provider.user_turns() < 1 or self.provider.history_length() < 2:
            return
        summary = self.provider.summarize_history()
        if summary:
            self.memory.add_episode(summary)
