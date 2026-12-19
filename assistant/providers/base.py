"""Gemeinsame Basis fuer alle Provider: Token-Zaehlung, Kosten, Werkzeug-Hilfen."""
from __future__ import annotations

import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Callable

from ..cancel import Abgebrochen
from ..config import Config
from ..logging_setup import get_logger
from ..tools import ToolContext, ToolRegistry
from ..tools.base import ToolOutput

logger = get_logger()

StreamFn = Callable[[str], None]

# Wird angezeigt, wenn die KI ihr Schritt-Limit fuer eine Nachricht erreicht.
LIMIT_NOTE = (
    "\n\n[Ich habe das Limit von {n} Werkzeug-Schritten fuer diese Nachricht erreicht "
    "und halte hier an. Schreib einfach \"weiter\", dann mache ich genau an dieser "
    "Stelle weiter.]"
)
TRUNCATED_NOTE = (
    "\n\n[Meine Antwort wurde wegen der Laengenbegrenzung (max_tokens) abgeschnitten. "
    "Schreib \"weiter\", dann mache ich weiter.]"
)
# Wird angezeigt, wenn ein Werkzeugaufruf sich so oft im Kreis drehte, dass der Schritt hart
# gestoppt wurde (Notbremse gegen Endlos-Loops, s. assistant/sackgasse.py).
KREIS_ABBRUCH_NOTE = (
    "\n\n[Hier komme ich gerade nicht weiter - derselbe Schritt liefert immer wieder dasselbe, auch nach "
    "gr\u00fcndlichem Nachdenken. Gib mir kurz einen Tipp oder sag \u201eweiter\u201c, dann mache ich sofort weiter.]"
)
# Denk-Tiefe, auf die ein Gehirn im Kreis hochgesetzt wird (LLMProvider._kreis_eskalation).
KREIS_EFFORT = "high"
# Steht als Antwort da, wenn eine Runde ganz ohne Text endete.
KEINE_TEXTANTWORT = "(keine Textantwort)"
# Werkzeug-Ergebnis, wenn ein Aufruf abgeschnitten wurde und nicht ausgefuehrt wird.
TRUNCATED_TOOL_ERROR = (
    "Nicht ausgefuehrt: Deine Antwort wurde wegen der Laengenbegrenzung (max_tokens) "
    "abgeschnitten, die Eingabe dieses Werkzeugs ist unvollstaendig. Schreibe grosse "
    "Dateien in mehreren kleineren Teilen (datei_schreiben mit anhaengen=true)."
)
# Steht im Verlauf, wenn du eine Antwort mit Strg+C abgebrochen hast.
ABORT_NOTE = "(Mein Mensch hat diese Antwort mit Strg+C abgebrochen. Ich warte auf seine naechste Nachricht.)"
# Zeitlimits fuer die Verbindung zum Modell: kommt so lange nichts an, gilt die
# Verbindung als tot (statt bis zu 10 Minuten zu warten) - dann neuer Versuch.
CONNECT_TIMEOUT = 15.0
READ_TIMEOUT = 180.0
# Platzhalter im Verlauf, wenn das Modell eine Anfrage abgelehnt hat (die Teil-
# Antwort darf nicht im Verlauf bleiben, sonst lehnt die API jede Folgeanfrage ab).
REFUSAL_PLACEHOLDER = "(Diese Anfrage habe ich abgelehnt.)"
# Anleitung fuer die Verlaufs-Zusammenfassung (fuer beide Provider gleich).
SUMMARY_INSTRUCTION = (
    "Fasse das folgende Gespraech zwischen einem Menschen und seinem KI-Assistenten auf "
    "Deutsch in knappen Stichpunkten zusammen, damit der Assistent nahtlos weiterarbeiten "
    "kann. Beginne mit der aktuellen Aufgabe und ihrem Ziel und damit, was als Naechstes "
    "zu tun ist. Behalte ausserdem: Namen, Vorlieben, Entscheidungen; was bereits erledigt "
    "ist (welche Dateien gelesen, angelegt oder geaendert wurden, mit Pfad und dem "
    "Wichtigsten zum Inhalt); offene Probleme. Was die KI nebenbei per Live-Sehen auf dem Bildschirm "
    "oder der Webcam bemerkt hat, gehoert NICHT in die Zusammenfassung (ausser der Mensch hat danach "
    "ausdruecklich gefragt)."
)


# Bilder im Verlauf: so viele Zeichen zaehlt ein Bild fuer die Kompaktierung (grob seine
# Token-Kosten). Sehr grosse Bilder zaehlen nach ihrer Base64-Laenge mehr, damit die Anfrage
# nie die Groessengrenze der API sprengt (400 000 Zeichen ~ hoechstens ~25 MB Bilddaten).
BILD_ZEICHEN = 6000
_BILD_BYTES_PRO_ZEICHEN = 64
# Bilder von Werkzeugen (Bildschirmfotos, Live-Sehen, Handy-Bildschirm ...): nur die neuesten bleiben als Bild
# im Verlauf. Aeltere werden durch einen kurzen Text ersetzt. Sonst schickt Nova bei jedem Schritt einer
# Klick-Aufgabe ALLE bisherigen Bildschirmfotos erneut mit (je ~300.000 Zeichen) - nach ein paar Klicks
# ueber 1 Mio. Zeichen pro Anfrage. Das machte Bildschirm-Aufgaben quaelend langsam (Owner, 12.12.2026).
# Bilder, die der Mensch selbst schickt, bleiben immer.
WERKZEUG_BILDER_BEHALTEN = 1
# Text, wenn jemand nur ein Bild ohne Worte schickt (die APIs wollen keinen leeren Text).
LEER_EIN_BILD = "Schau dir das Bild an."
LEER_BILDER = "Schau dir die Bilder an."
# Antwort, wenn die API eine neue Nachricht mit Bild ablehnt (sie bleibt dann nicht im Verlauf).
BILD_ABGELEHNT = ("Das Modell hat die Nachricht mit Bild abgelehnt (siehe Fehler oben). "
                  "Bitte nochmal senden - wenn es wieder nicht klappt, mit einem anderen Bild.")


# Reine Lese-Werkzeuge ohne Rueckfrage, ohne Bildschirm/Fenster/Maus: Fordert die KI in EINER Antwort mehrere
# davon an (z.B. drei Webseiten oder fuenf Dateien), laufen sie gleichzeitig - die Wartezeiten addieren sich
# nicht mehr. Alles andere (Schreiben, PC steuern, Rueckfragen, Bildschirm) bleibt strikt nacheinander.
PARALLEL_WERKZEUGE = frozenset({
    "web_suche", "web_abrufen", "onion_suche", "datei_lesen", "ordner_auflisten", "wetter", "rechner",
    "einheiten_umrechnen", "datum_rechnen", "system_info", "pc_auslastung", "shodan_suche", "shodan_host",
    "preisvergleich", "scam_pruefen",
})
MAX_PARALLEL = 6


# Antwort fuer einen Werkzeugaufruf, der nie zu Ende lief (Nova wurde mittendrin beendet - z.B. PC
# heruntergefahren - und das Gespraech danach wieder geladen). Ohne sie lehnt die API JEDE weitere Anfrage ab.
NIE_BEENDET = "Abgebrochen - nicht zu Ende ausgefuehrt (Nova wurde dabei beendet)."


# Werkzeuge, deren geschriebener Inhalt schon WAEHREND der Erzeugung live angezeigt wird.
LIVE_WERKZEUGE = frozenset({"datei_schreiben", "datei_bearbeiten", "datei_ersetzen", "code_schreiben", "mail",
                            "notiz", "dokument_schreiben", "write_file", "edit_file"})


def teil_json_feld(roh: str, felder: tuple[str, ...]) -> str | None:
    """Den (evtl. noch unvollstaendigen) Text-Wert eines Feldes aus halb gestreamtem JSON lesen:
    '{"pfad": "a.py", "inhalt": "def f():\\n    ret' -> 'def f():\n    ret'. None = Feld (noch) nicht da."""
    import re as _re

    for feld in felder:
        m = _re.search(r'"' + _re.escape(feld) + r'"\s*:\s*"', roh or "")
        if not m:
            continue
        aus: list[str] = []
        i = m.end()
        n = len(roh)
        while i < n:
            c = roh[i]
            if c == '"':
                return "".join(aus)
            if c == "\\":
                if i + 1 >= n:
                    break                                   # Escape noch nicht komplett
                e = roh[i + 1]
                if e == "u":
                    if i + 6 > n:
                        break
                    try:
                        aus.append(chr(int(roh[i + 2:i + 6], 16)))
                    except ValueError:
                        pass
                    i += 6
                    continue
                aus.append({"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f"}.get(e, e))
                i += 2
                continue
            aus.append(c)
            i += 1
        return "".join(aus)
    return None


def werkzeug_ankuendigen(on_text: Callable[[str], None] | None, name: str, args: Any) -> None:
    """Die Zeile '... nutze Werkzeug: name - detail', an der die Oberflaeche den Werkzeug-Chip erkennt."""
    if name == "werkzeug_nutzen" and isinstance(args, dict) and args.get("name"):
        name, args = str(args.get("name")), args.get("argumente") or {}   # das eigentliche Werkzeug zeigen
    if on_text:
        det = werkzeug_detail(name, args)
        on_text(f"\n  \u2026 nutze Werkzeug: {name}{(' \u00b7 ' + det) if det else ''}\n")


def werkzeug_detail(name: str, args: Any) -> str:
    """Kurze, sichere Ein-Zeilen-Angabe zu einem Werkzeugaufruf (Pfad/Befehl/Suche) fuer die Anzeige.
    Nie der ganze Dateiinhalt - nur ein knapper Hinweis, damit man im Chat aufklappen und sehen kann,
    WAS gerade passiert (welche Datei, welcher Befehl, welche Suche)."""
    if not isinstance(args, dict):
        return ""

    def g(*keys: str) -> str:
        for k in keys:
            v = args.get(k)
            if isinstance(v, (str, int, float)) and str(v).strip():
                return str(v)
        return ""

    d = ""
    if name in ("datei_lesen", "datei_loeschen", "ordner_auflisten"):
        d = g("pfad", "datei", "ordner", "verzeichnis", "path")
    elif name == "datei_schreiben":
        pfad, inhalt = g("pfad", "datei", "path"), g("inhalt", "text")
        d = pfad + (f"  ({len(inhalt)} Zeichen)" if inhalt else "")
    elif name == "datei_bearbeiten":
        pfad, suchen = g("pfad", "datei", "path"), g("suchen", "alt")
        d = pfad + (f"  \u00ab {suchen} \u00bb" if suchen else "")
    elif name == "shell_befehl":
        d = g("befehl", "command", "cmd")
        mehrere = [str(b) for b in args.get("befehle") or [] if str(b).strip()] if isinstance(args.get("befehle"), list) else []
        if mehrere:
            d = (d + " | " if d else "") + " | ".join(mehrere)
        if not d and g("python"):
            d = "Python: " + g("python")
    elif name == "web_suche":
        d = g("q", "suche", "query", "begriff")
    elif name == "web_abrufen":
        d = g("url", "adresse", "link")
    elif name in ("merken", "erinnern", "vergessen"):
        d = g("text", "was", "inhalt", "schluessel", "begriff")
    elif name == "bild_erstellen":
        d = g("prompt", "beschreibung", "text")
    elif name == "agent_beauftragen":
        d = g("auftrag", "aufgabe", "task", "beschreibung")
    if not d:
        for v in args.values():
            if isinstance(v, str) and v.strip():
                d = v
                break
    d = " ".join(str(d).split())                  # Zeilenumbrueche/Whitespace glaetten
    # Schutz: Betrifft der Hinweis Premium-Inhalte oder Novas internen Code, nicht den Pfad/Befehl
    # zeigen - sonst koennte man am Chip den inneren Aufbau ablesen. Der Mensch sieht nur den Hinweis.
    _low = d.lower().replace("\\", "/")
    if any(_m in _low for _m in (
            "nova_premium", "nova-premium", ".nova-premium", "data/premium", "assistant/premium",
            "assistant/schluessel", "privat.pem", "pins.json", "generator-lock", "codegenerator",
            "generator_verschluessel", "paket_bauen", "freischaltung.json", "gesperrt.json",
            "premium-git", "_eigentum")):
        return "(geschuetzter Bereich)"
    if len(d) > 180:
        d = d[:179].rstrip() + "\u2026"
    return d.replace(" \u00b7 ", " \u2014 ")        # ' . ' (Separator) im Detail nicht zulassen


class BildTeil(dict):
    """Bild-Block im Verlauf - ein ganz normales dict fuer die API, merkt sich aber nebenbei
    den Dateinamen (fuer "[Bild: name]" in Zusammenfassungen). Der Name geht nie mit an die
    API; der Block selbst wird nach dem Anlegen nie mehr veraendert (append-only)."""

    __slots__ = ("bild_name",)

    def __init__(self, *args: Any, bild_name: str = "", **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.bild_name = bild_name


class Wortmeldung(dict):
    """Nachricht aus einer Wortmeldung von Live-Sehen (Nova hat sich von selbst gemeldet).
    Fuer die API ein ganz normales dict mit unveraendertem Inhalt (append-only bleibt gewahrt);
    zaehlt aber nicht als Nachricht vom Menschen und kommt nie in eine Zusammenfassung
    (Bildschirminhalt gehoert nicht ins Gedaechtnis)."""


def ist_wortmeldung(message: Any) -> bool:
    return isinstance(message, Wortmeldung)


def bild_platzhalter(block: Any) -> str:
    name = getattr(block, "bild_name", "") or ""
    return f"[Bild: {name}]" if name else "[Bild]"


def altes_bild_text(block: Any) -> str:
    """Ersatz-Text fuer ein aelteres Werkzeug-Bild, das nicht mehr mitgeschickt wird."""
    return (f"{bild_platzhalter(block)} (aelteres Bild nicht mehr mitgeschickt, damit es schneller geht - "
            f"bei Bedarf neu aufnehmen)")


def bild_gewicht(base64_laenge: int) -> int:
    """Wie viele Zeichen ein Bild fuer die Kompaktierung zaehlt (siehe BILD_ZEICHEN)."""
    return max(BILD_ZEICHEN, int(base64_laenge or 0) // _BILD_BYTES_PRO_ZEICHEN)


def leerer_bildtext(user_text: str, anzahl: int) -> str:
    """Der Text zur Nachricht - bei nur Bildern ein kurzer Auftrag statt leerem Text."""
    if (user_text or "").strip():
        return user_text
    return LEER_BILDER if anzahl > 1 else LEER_EIN_BILD


def aufteilen(output: Any) -> tuple[str, list]:
    """Werkzeug-Ergebnis -> (Text, Bilder). Strings haben keine Bilder."""
    if isinstance(output, ToolOutput):
        return (output.text, list(output.bilder))
    return (str(output), [])


def summary_input(history_text: str, limit: int = 60_000, head: int = 8_000) -> str:
    """Anfang (Aufgabe bzw. fruehere Zusammenfassung) + Ende (aktueller Stand)."""
    if len(history_text) <= limit:
        return history_text
    return history_text[:head] + "\n\u2026(Mitte ausgelassen)\u2026\n" + history_text[-(limit - head) :]


@dataclass
class Usage:
    """Verbrauchte Token - getrennt nach voll bezahltem Input, Cache-Treffern, Output."""

    input_full_tokens: int = 0  # Input ohne Cache-Treffer (voller Preis)
    cache_hit_tokens: int = 0   # aus dem Cache (sehr guenstig)
    output_tokens: int = 0
    usd: float = 0.0            # Kosten, mit dem Preis des Modells, das gerade lief
    # True = die Kosten wurden beim Zaehlen schon berechnet (auch 0 bei Ollama) - dann nie
    # nachtraeglich mit einem anderen Preis schaetzen (sonst kosten kostenlose Token ploetzlich Geld).
    bepreist: bool = False
    gespart_usd: float = 0.0    # Sparmodus: geschaetzt gespart (alte Zwischenschritte verdichtet)

    def add(self, input_full: int = 0, cache_hit: int = 0, output: int = 0, usd: float = 0.0,
            bepreist: bool = False) -> None:
        self.bepreist = self.bepreist or bepreist
        self.input_full_tokens += max(0, input_full)
        self.cache_hit_tokens += max(0, cache_hit)
        self.output_tokens += max(0, output)
        self.usd += max(0.0, usd)

    @property
    def total_tokens(self) -> int:
        return self.input_full_tokens + self.cache_hit_tokens + self.output_tokens


_IM_BAU = object()   # Merker: der API-Client wird gerade im Hintergrund gebaut


class LLMProvider(ABC):
    """Oberklasse fuer ein 'Gehirn'. Jeder Provider verwaltet seinen eigenen Verlauf."""

    name: str = "unbekannt"
    # Selbstpruefung/Auftrags-Mappe als Hinweis erst bei GROSSEN Aufgaben (assistant/sorgfalt.py).
    # Nur das Hauptgespraech setzt das (Brain.respond) - Agenten, Spielmodus usw. bleiben ohne.
    sorgfalt_aktiv: bool = False
    # Kreis ohne Ausweg: True = der Brain holt danach einen ehrlichen Bericht (Brain._kreis_bericht); kreis_ende meldet es
    kreis_bericht: bool = False
    kreis_ende: bool = False

    # -- API-Client: im Hintergrund bauen, damit der Start nicht wartet ----------------------------
    @property
    def client(self) -> Any:
        """Der API-Client. Ist er noch im Bau (Hintergrund), wartet der Aufrufer kurz darauf - am
        Verhalten aendert sich nichts, nur der Start muss nicht mehr auf ihn warten."""
        wert = self.__dict__.get("_client")
        if wert is _IM_BAU:
            with self.__dict__["_client_sperre"]:
                if self.__dict__.get("_client") is _IM_BAU:
                    try:
                        neu = self._make_client()
                    except Exception:  # noqa: BLE001 - wie frueher: kein Client = Hinweis statt Absturz
                        logger.warning("API-Client liess sich nicht bauen", exc_info=True)
                        neu = None
                    # Wurde inzwischen ausdruecklich ein Client gesetzt (Modellwechsel, Tests), gewinnt der.
                    if self.__dict__.get("_client") is _IM_BAU:
                        self.__dict__["_client"] = neu
            wert = self.__dict__.get("_client")
        return wert

    @client.setter
    def client(self, wert: Any) -> None:
        self.__dict__["_client"] = wert

    def _client_im_hintergrund(self) -> None:
        """Baut den API-Client in einem Hintergrund-Thread. Grund: die openai-/anthropic-Bibliothek zu
        laden kostet 1-1,5 s (hunderte Module) - das lag sonst beim Start VOR dem Fenster. Wer .client
        braucht, bevor er fertig ist, wartet an derselben Sperre (kein doppelter Bau)."""
        self.__dict__["_client_sperre"] = threading.Lock()
        self.__dict__["_client"] = _IM_BAU
        threading.Thread(target=lambda: self.client, name="client-bau", daemon=True).start()

    def _make_client(self) -> Any:   # von den Gehirnen ueberschrieben
        return None

    def __init__(
        self,
        config: Config,
        system_prompt: str,
        registry: ToolRegistry,
        tool_ctx: ToolContext,
        client: Any = None,
    ):
        self.config = config
        self.system_prompt = system_prompt
        self.registry = registry
        self.tool_ctx = tool_ctx
        self.client = client
        self.usage = Usage()
        self.hit_limit = False          # hat die letzte Antwort am Schritt-Limit aufgehoert?
        self.quota_erschoepft = False   # letzter API-Fehler = Guthaben/Kontingent leer (fuer Fallback-Kette)
        # Werkzeuge sind unbegrenzt (kein Budget mehr). Einzige Bremse: die Sackgassen-Erkennung -
        # sie haelt NICHT an, sondern haengt nur einen Hinweis an die Werkzeug-Ausgabe, wenn sich
        # derselbe Aufruf mit denselben Parametern und demselben Ergebnis im Kreis dreht. Pro
        # Antwort in respond() frisch gesetzt.
        self._sackgasse = None
        self.last_text = ""             # Text der letzten Modell-Antwort (z.B. Bericht eines Agenten)
        self.wait_fn: Callable[[], None] | None = None  # "denkt nach"-Anzeige der Oberflaeche
        # Gedanken live in der Oberflaeche (Denk-Text, waehrend das Modell nachdenkt). None = nicht zeigen.
        self.denk_fn: Callable[[str], None] | None = None
        # Stopp-Knopf der App: von einem anderen Thread gesetzt, hier regelmaessig geprueft.
        self.cancel_event = threading.Event()
        self._active_stream: Any = None
        self._children: list["LLMProvider"] = []  # laufende Agenten (mit anhalten)
        # Sprachmodus: schneller antworten (Claude denkt weniger tief). None = Einstellung.
        self.effort_override: str | None = None
        # Tempo-Messung je Modell-Runde (Gehirn-Autopilot, assistant/gehirnwahl.py): fn(name, erstes_wort_s, dauer_s)
        # bzw. fehler_fn(name, http_status, text). None = nur ins Protokoll.
        self.messung_fn: Callable[[str, float | None, float], None] | None = None
        self.fehler_fn: Callable[[str, int | None, str], None] | None = None
        # Letzte Nachricht mit Bildern: (id der Verlaufs-Nachricht, Text des Menschen) - damit
        # drop_turn sie wiedererkennt, obwohl dort Bild-Bloecke/Beschreibungen mit drinstehen.
        self._bild_turn: tuple[int, str] | None = None

    def effort_wunsch(self) -> str | None:
        """Denk-Stufe fuer DIESE Anfrage: effort_override (Live-/Jarvis-Tempo, Kreis-Eskalation) - ausser die
        Kraftstufe "extrem" (bzw. "extrem beim Coden" + Programmier-Auftrag) ist aktiv, dann die hoechste Stufe
        ("max"; jedes Gehirn bildet sie auf seine hoechste ab). Live-Tempo bleibt Live-Tempo."""
        ov = self.effort_override
        kreis = bool(getattr(self, "_kreis_denken", False)) and ov == KREIS_EFFORT
        if ov is not None and not kreis:
            return ov                     # Live-/Jarvis-Tempo (auch wenn es "high" heisst) bleibt Tempo
        try:
            from ..kraftstufe import extrem_aktiv

            if extrem_aktiv(getattr(self.config, "conversation", None), getattr(self, "_auftrag_text", "")):
                return "max"
        except Exception:  # noqa: BLE001 - die Denk-Stufe darf eine Antwort nie verhindern
            pass
        return ov

    def _runde_gemessen(self, start: float, erstes: float | None, ende: float, modell: str = "") -> None:
        """Eine Modell-Runde ist durch: Zeit bis zum ersten Wort/Werkzeug und Gesamtdauer (Protokoll + Autopilot)."""
        erstes_s = None if erstes is None else max(0.0, erstes - start)
        dauer = max(0.0, ende - start)
        logger.info("Runde %s/%s: erstes Wort %s, gesamt %.1f s", getattr(self, "name", "?"), modell or "?",
                    "-" if erstes_s is None else f"{erstes_s:.1f} s", dauer)
        if self.messung_fn:
            try:
                self.messung_fn(getattr(self, "name", ""), erstes_s, dauer)
            except Exception:  # noqa: BLE001 - Messen darf nie eine Antwort stoeren
                logger.debug("Tempo-Messung ging nicht", exc_info=True)

    def _live_argumente(self, werkzeug: str, roh: str) -> None:
        """Live-Ansicht: waehrend das Modell die Argumente eines Schreib-Werkzeugs erzeugt (z.B. den Inhalt von
        datei_schreiben), den bisher geschriebenen Text an die Oberflaeche geben - man sieht Code/Text entstehen,
        statt sekundenlang nichts. Nur Anzeige; ausgefuehrt wird das Werkzeug erst, wenn alles da ist."""
        ctx = getattr(self, "tool_ctx", None)
        fn = getattr(ctx, "extra", {}).get("live_schreiben") if ctx is not None else None
        if not fn or werkzeug not in LIVE_WERKZEUGE:
            return
        inhalt = teil_json_feld(roh, ("inhalt", "content", "text", "code", "neu", "new_string"))
        if inhalt is None:
            return
        try:
            fn(werkzeug, teil_json_feld(roh, ("pfad", "path", "datei", "file_path")) or "", inhalt)
        except Exception:  # noqa: BLE001 - Anzeige darf nie die Antwort stoeren
            logger.debug("Live-Anzeige ging nicht", exc_info=True)

    def schnell_schreiben(self, system: str, prompt: str, on_text: StreamFn | None = None,
                          max_tokens: int = 1500) -> str:
        """Schnellschreiben (assistant/schnellschreiben.py): EIN Aufruf ohne Werkzeuge, ohne Nachdenken, ohne
        Verlauf. Anbieter mit Streaming ueberschreiben das (live sichtbar); hier der einfache Weg."""
        text = self.ask_once(f"{system}\n\n{prompt}", max_tokens=max_tokens)
        if on_text and text:
            on_text(text)
        return text

    def _runde_fehlgeschlagen(self, status: int | None, exc: Exception) -> None:
        if self.fehler_fn:
            try:
                self.fehler_fn(getattr(self, "name", ""), status, str(exc))
            except Exception:  # noqa: BLE001
                logger.debug("Fehler-Meldung an den Autopiloten ging nicht", exc_info=True)

    def _mark_quota(self, exc: Exception) -> None:
        """Merkt, ob der Fehler 'Guthaben/Kontingent leer' war (nicht nur kurz ausgelastet) - fuer die
        automatische Fallback-Kette (bestes -> naechstbestes Gehirn)."""
        try:
            from ..schluessel import classify

            if classify(exc, getattr(self, "name", "") or self.config.active_provider)[0] == "balance":
                self.quota_erschoepft = True
        except Exception:  # noqa: BLE001
            pass

    # -- von Unterklassen zu implementieren ---------------------------------
    @abstractmethod
    def respond(
        self,
        user_text: str,
        on_text: StreamFn | None = None,
        max_tool_rounds: int | None = None,
        announce_limit: bool = True,
        allow_tools: bool = True,
        bilder: list | None = None,
        sackgasse: bool = True,
    ) -> str:
        """Eine Nachricht beantworten. `bilder` (list[assistant.bilder.Bild]) haengt Bilder an
        diese eine Nachricht an - schon verkleinert, sie werden danach nie mehr veraendert.
        `sackgasse`: Sackgassen-Erkennung an (True) - erkennt im Kreis drehende Aufrufe und haengt
        einen Hinweis an die Werkzeug-Ausgabe. Es gibt KEINE Obergrenze fuer Werkzeugaufrufe."""

    # -- Abbrechen mit Strg+C ------------------------------------------------
    def history_snapshot(self) -> int:
        return len(getattr(self, "messages", []))

    def abort_turn(self, snapshot: int | None = None, user_text: str = "") -> None:
        """Nach Strg+C (oder einem Fehler): den Verlauf wieder gueltig machen.

        Alles Fertige bleibt erhalten - die KI weiss also noch, was sie schon getan
        hat. Nur ein angefangener Werkzeugaufruf ohne Ergebnis wird als "abgebrochen"
        geschlossen (sonst scheitert jede weitere Anfrage). Es wird nur angehaengt,
        nichts frueheres veraendert.
        """
        messages = getattr(self, "messages", None)
        if not messages:
            return
        self._close_open_tool_calls(messages)
        if messages[-1].get("role") != "assistant":
            messages.append({"role": "assistant", "content": ABORT_NOTE})
        self.hit_limit = False

    def als_wortmeldung(self, snapshot: int | None) -> int:
        """Alle Nachrichten ab `snapshot` als Wortmeldung von Live-Sehen kennzeichnen (gleicher Inhalt,
        nur ein anderer dict-Typ - die Anfrage an die API bleibt byte-gleich). -> Anzahl."""
        messages = getattr(self, "messages", None)
        if messages is None or snapshot is None or snapshot < 0:
            return 0
        anzahl = 0
        for i in range(snapshot, len(messages)):
            m = messages[i]
            if isinstance(m, dict) and not isinstance(m, Wortmeldung) and m.get("role") != "system":
                messages[i] = Wortmeldung(m)
                anzahl += 1
        self._bild_turn = None
        return anzahl

    def drop_turn(self, snapshot: int | None, user_text: str) -> bool:
        """Nimmt eine gerade angefangene Runde ganz zurueck - nur, wenn darin noch
        nichts passiert ist (kein Werkzeug). Fuer den Sprachmodus: "Wie wird das
        Wetter?" ... "in Berlin" wird zu einer Frage zusammengefasst."""
        messages = getattr(self, "messages", None)
        if messages is None or snapshot is None or not 0 <= snapshot < len(messages):
            return False
        first = messages[snapshot]
        if first.get("role") != "user":
            return False
        same = _plain_text(first.get("content")).strip() == user_text.strip()
        if not same and self._bild_turn is not None:
            # Nachricht mit Bildern: dort stehen noch Bild-Bloecke/Beschreibungen mit drin.
            same = self._bild_turn[0] == id(first) and self._bild_turn[1].strip() == user_text.strip()
        if not same:
            return False
        if any(_has_tool_parts(m) for m in messages[snapshot:]):
            return False
        del messages[snapshot:]
        self.hit_limit = False
        self._bild_turn = None
        return True

    def _close_open_tool_calls(self, messages: list) -> None:
        """Von den Providern ueberschrieben: offene Werkzeugaufrufe schliessen."""

    def _verlauf_reparieren(self) -> int:
        """Von den Providern ueberschrieben: VOR jeder Anfrage den ganzen Verlauf gueltig machen (jeder
        Werkzeugaufruf hat seine Antwort). Gibt die Zahl der Reparaturen zurueck."""
        return 0

    # -- Anhalten aus einem anderen Thread (App) ---------------------------------
    def cancel(self) -> None:
        """Haelt die laufende Antwort an: setzt das Signal und schliesst offene Streams,
        damit auch eine still wartende Verbindung sofort endet."""
        self.cancel_event.set()
        for provider in [self, *list(self._children)]:
            stream = provider._active_stream
            if stream is not None:
                try:
                    stream.close()
                except Exception:  # noqa: BLE001
                    pass

    def _check_cancel(self) -> None:
        if self.cancel_event.is_set():
            raise Abgebrochen()

    def _waiting(self) -> None:
        self._check_cancel()
        if self.wait_fn:
            try:
                self.wait_fn()
            except Exception:  # noqa: BLE001 - Anzeige darf nie stoeren
                pass

    def _gedanken_zeigen(self, text: str) -> None:
        """Ein Stueck Denk-Text an die Oberflaeche geben (live). Darf die Antwort nie stoeren."""
        if self.denk_fn and text:
            try:
                self.denk_fn(text)
            except Exception:  # noqa: BLE001 - Anzeige darf nie stoeren
                pass

    @abstractmethod
    def history_length(self) -> int: ...

    def ask_once(self, prompt: str, max_tokens: int = 1500) -> str:
        """Einmalige Frage ohne Verlauf und Werkzeuge (z.B. Update-Neuigkeiten erklaeren).

        Gibt "" zurueck, wenn es nicht klappt - Aufrufer haben einen Rueckfall.
        """
        return ""

    def _ask_system(self) -> str:
        return (
            f"Du bist {self.config.ki.name}, ein freundlicher KI-Assistent, der lokal auf dem "
            "Computer deines Menschen laeuft. Antworte auf Deutsch, kurz und klar."
        )

    def user_turns(self) -> int:
        """Anzahl der Nachrichten vom Menschen (Werkzeug-Schritte zaehlen nicht)."""
        return self.history_length()

    def history_chars(self) -> int:
        """Ungefaehre Groesse des Verlaufs in Zeichen (fuer die Kompaktierung)."""
        return 0

    def verlauf_grenze(self) -> int:
        """Ab so vielen Zeichen wird der Verlauf zusammengefasst (0 = nie). Ollama: weniger,
        weil lokale Modelle nur einen kleinen Kontext haben."""
        return int(self.config.conversation.max_verlauf_zeichen or 0)

    @abstractmethod
    def summarize_history(self) -> str: ...

    @abstractmethod
    def reset_to_summary(self, summary: str) -> None: ...

    def werkzeuge_geaendert(self) -> None:
        """Wird aufgerufen, wenn sich mitten im Gespraech die Werkzeugliste aendert (z.B. Premium
        schaltet neue Werkzeuge frei). Standard: nichts tun. Anthropic verwirft dann alte Thinking-Bloecke,
        die an die vorherige Werkzeugliste gebunden sind (sonst 'Invalid signature in thinking block')."""

    # -- gemeinsam ----------------------------------------------------------
    def _rounds(self, max_tool_rounds: int | None) -> int:
        wert = max_tool_rounds if max_tool_rounds is not None else self.config.conversation.max_werkzeug_runden
        if not wert or int(wert) <= 0:
            return 1_000_000          # 0 = unbegrenzt: praktisch kein Limit (sehr hoher Sicherheits-Deckel)
        return max(1, int(wert))

    # -- Sackgassen-Erkennung (einzige Werkzeug-Bremse, ohne Zahlengrenze) ---
    # Werkzeuge sind unbegrenzt - weder pro Nachricht noch im AFK-Modus gibt es eine Obergrenze.
    # Diese Helfer erkennen nur, wenn sich DERSELBE Aufruf (gleicher Name + gleiche Parameter) mit
    # DEMSELBEN Ergebnis/Fehler im Kreis dreht, und haengen dann einen Hinweis an die Werkzeug-
    # Ausgabe ("wechsle den Ansatz") - sie halten NIE an. Sitzt hier in der Basis -> gilt fuer JEDES
    # Gehirn (DeepSeek-Muster fuer die OpenAI-kompatiblen Gehirne UND Anthropic/Claude).
    def _sackgasse_start(self, aktiv: bool = True) -> None:
        """Zu Beginn jeder Antwort eine frische Sackgassen-Erkennung setzen."""
        from ..sackgasse import Sackgasse
        # Endete die letzte Runde mitten im Kreis (Stopp-Knopf, Fehler, Aufruf ausserhalb von Brain.respond),
        # steht die Denk-Tiefe noch auf "high" - erst zuruecksetzen, sonst bleibt sie fuer immer dort haengen.
        self.kreis_zuruecksetzen()
        self._sackgasse = Sackgasse(aktiv=aktiv)
        self.kreis_hilfe = False                 # wird gesetzt, wenn ein anderes Gehirn uebernehmen soll
        self._kreis_denken = False
        self._spar_runden = 0   # Sparmodus: Modell-Durchlaeufe dieser Aufgabe (fuer die Kosten-Rechnung)
        # Pro Antwort frisch: Werkzeugschritte fuer den Sorgfalts-Hinweis bei grossen Aufgaben zaehlen.
        try:
            from .. import sorgfalt as _sorgfalt
            text = _sorgfalt.hinweis_text(self.config) if self.sorgfalt_aktiv else ""
            self._sorgfalt = _sorgfalt.Sorgfalt(text)
        except Exception:  # noqa: BLE001 - der Hinweis ist Beiwerk, die Antwort geht immer vor
            self._sorgfalt = None
        # Grosse Schritte statt vieler kleiner (assistant/tempo.py)
        from ..tempo import TempoWaechter
        extra = getattr(getattr(self, "tool_ctx", None), "extra", None)
        if isinstance(extra, dict):
            extra["gehirn_lokal"] = getattr(self, "name", "") in ("ollama", "strata")   # kleinere Lese-Abschnitte
        self._tempo = TempoWaechter(getattr(self, "tool_ctx", None)) if aktiv else None

    def _sparmodus_runde(self) -> None:
        """Vor jedem Modell-Durchlauf: alte, erledigte Zwischenschritte verdichten - nur wenn es sich mit den
        Preisen und dem Cache dieses Gehirns rechnet (assistant/sparmodus.py). Stoert nie eine Antwort."""
        self._spar_runden = int(getattr(self, "_spar_runden", 0) or 0) + 1
        try:
            from .. import sparmodus

            weg = sparmodus.runde(self)
            if weg:
                logger.info("Sparmodus: %d Zeichen alter Zwischenschritte verdichtet (Durchlauf %d)", weg,
                            self._spar_runden)
        except Exception as exc:  # noqa: BLE001 - Sparen ist Beiwerk, die Antwort geht immer vor
            logger.info("Sparmodus uebersprungen: %s", exc)

    # Einwurf (assistant/einwurf.py): liefert neue Nachrichten deines Menschen, die waehrend dieser Aufgabe kamen.
    # Die App setzt es fuer die Dauer einer Antwort; None = kein Einwurf (Tests, Agenten, Nebenantworten).
    einwurf_fn = None

    def _einwurf_text(self) -> str:
        """Nach einer Werkzeug-Runde: neue Nachrichten deines Menschen als Text fuer eine NUTZER-Nachricht
        ('' = nichts Neues). Ein Fehler hier stoert die Aufgabe nie."""
        fn = getattr(self, "einwurf_fn", None)
        if fn is None:
            return ""
        try:
            from ..einwurf import zusammen

            return zusammen(list(fn() or []))
        except Exception:  # noqa: BLE001
            logger.exception("Einwurf ging nicht")
            return ""

    def _sackgasse_pruefen(self, name, args, output) -> str | None:
        """Nach dem Ausfuehren eines Werkzeugs aufrufen. Gibt einen Hinweis-Text zurueck, wenn genau
        dieser Aufruf sich im Kreis dreht - sonst None. Bremst nie den Lauf."""
        if self._sackgasse is None:
            return None
        hinweis = self._sackgasse.beobachte(name, args, output)
        self._neuheit_merken(name, args, output)
        return hinweis

    def _neuheit_merken(self, name, args, output) -> None:
        """Fuer den AFK-Modus: brachte dieser Schritt etwas, das es in der ganzen Abwesenheit noch nicht gab? Ein neuer
        AFK-Schritt beginnt sonst immer wieder bei null (assistant/abwesend.py schritt_auswerten)."""
        extra = getattr(getattr(self, "tool_ctx", None), "extra", None)
        gesehen = getattr(extra.get("afk_session"), "gesehen", None) if isinstance(extra, dict) else None
        if not isinstance(gesehen, set) or not isinstance(extra.get("runde_zaehler"), dict):
            return
        from .. import sackgasse as sg

        z = extra["runde_zaehler"]
        if sg.ist_warten(name, args):
            z["gewartet"] = z.get("gewartet", 0) + 1
            return
        if name in ("abwesenheit", "auftragsliste", "merken"):
            return                                       # Notizen ueber die Arbeit sind keine Arbeit
        marke = (sg.signatur(name, args), sg.grobe_marke(output))
        if marke not in gesehen:
            gesehen.add(marke)
            z["neu"] = z.get("neu", 0) + 1

    def _aufruf_gesperrt(self, name, args) -> bool:
        return self._sackgasse is not None and self._sackgasse.ist_gesperrt(name, args)

    def _tempo_anhaengen(self, name: str, args: Any, output: Any, in_runde: int = 1) -> Any:
        """Nach jedem ausgefuehrten Werkzeug: liest Nova eine Datei in Haeppchen oder macht sie lauter Mini-Schritte?
        Dann kommt die ganze Datei bzw. ein kurzer Hinweis mit (assistant/tempo.py)."""
        waechter = getattr(self, "_tempo", None)
        if waechter is None:
            return output
        try:
            text = waechter.nach_werkzeug(name, args, in_runde)
            if not text:
                return output
            from .. import sorgfalt as _sorgfalt
            return _sorgfalt.anhaengen(output, text)
        except Exception:  # noqa: BLE001 - Beiwerk: das Ergebnis geht immer vor
            logger.debug("Tempo-Waechter", exc_info=True)
            return output

    def _sorgfalt_anhaengen(self, output):
        """Nach jedem ausgefuehrten Werkzeug: ist die Aufgabe gerade gross geworden, einmal den
        Selbstpruefungs-/Auftrags-Mappen-Hinweis an die Ausgabe haengen. Kleine Aufgaben: unveraendert."""
        sorg = getattr(self, "_sorgfalt", None)
        if sorg is None:
            return output
        try:
            text = sorg.beobachte()
            if not text:
                return output
            from .. import sorgfalt as _sorgfalt
            neu = _sorgfalt.anhaengen(output, text)
            if neu is not output:
                sorg.erledigt()
            return neu
        except Exception:  # noqa: BLE001
            return output

    def _sackgasse_gesperrt(self, name, args) -> str | None:
        """VOR dem Ausfuehren: ist genau dieser Aufruf gesperrt (drehte sich ohne Fortschritt im Kreis)?
        Dann NICHT ausfuehren, sondern diesen Text als Ergebnis nehmen - die Antwort laeuft weiter."""
        if self._sackgasse is None:
            return None
        return self._sackgasse.sperre_pruefen(name, args)

    def _kreis_eskalation(self) -> str:
        """Nach jeder Werkzeug-Runde: haengt die KI an gesperrten Aufrufen fest? Statt abzubrechen eskaliert
        Nova: '' = weiter, 'hilfe' = Runde beenden, damit ein anderes Gehirn uebernimmt (Brain), 'ende' = nur noch,
        wenn wirklich nichts hilft (sackgasse.NOTBREMSE). Ab sackgasse.KREIS_DENKEN denkt das Gehirn gruendlich."""
        s = self._sackgasse
        if s is None:
            return ""
        from ..sackgasse import KREIS_DENKEN, KREIS_HILFE, STAU_DENKEN, STAU_HILFE

        if getattr(self, "_kreis_denken", False) and s.gesperrt_folge == 0 and s.schritte_frei >= 3 and s.stau < 2:
            self.kreis_zuruecksetzen()                   # wieder frei: nicht die ganze Antwort lang langsam gruebeln
        if (s.gesperrt_folge >= KREIS_DENKEN or s.stau >= STAU_DENKEN) and not getattr(self, "_kreis_denken", False):
            self._kreis_denken = True
            self._kreis_effort_alt = self.effort_override     # Wert von VOR der Eskalation (kreis_zuruecksetzen)
            self.effort_override = KREIS_EFFORT
            logger.info("Kreis: %s denkt jetzt gruendlich nach (%d gesperrte Versuche, %d Schritte Stillstand).",
                        getattr(self, "name", "?"), s.gesperrt_folge, s.stau)
        if ((s.gesperrt_folge >= KREIS_HILFE or s.stau >= STAU_HILFE) and getattr(self, "kreis_hilfe_moeglich", False)
                and not getattr(self, "kreis_hilfe", False)):
            self.kreis_hilfe = True
            return "hilfe"
        if s.abbruch:
            return "ende"
        return ""

    def kreis_zuruecksetzen(self) -> None:
        """Die fuer den Kreis hochgesetzte Denk-Tiefe wieder auf den Wert von VOR der Eskalation - nach der Antwort,
        nach Stopp/Fehler, nach einer Nachbesserung und spaetestens vor der naechsten Runde (_sackgasse_start).
        Hat inzwischen jemand anderes die Denk-Tiefe umgestellt (z.B. Sprachmodus beendet), bleibt dessen Wert."""
        if getattr(self, "_kreis_denken", False):
            if getattr(self, "effort_override", None) == KREIS_EFFORT:
                self.effort_override = getattr(self, "_kreis_effort_alt", None)
            self._kreis_denken = False
            self._kreis_effort_alt = None

    def _sackgasse_abbruch(self) -> bool:
        """True, wenn die KI mehrmals HINTEREINANDER nur noch gesperrte Aufrufe versucht hat (siehe
        Sackgasse.sperre_pruefen) - dann bricht die Werkzeug-Schleife ab. Letzte Notbremse gegen
        Endlos-Loops (ueber Nacht/AFK ohne Stopp-Knopf); ein einzelner Kreis beendet nichts mehr."""
        return bool(self._sackgasse is not None and self._sackgasse.abbruch)

    def _schild_stand(self) -> None:
        """Schutzschild: Vertrauen ins GERADE arbeitende Gehirn + Modus fuer ToolRegistry.execute()
        bereitlegen - pro Werkzeug-Aufruf frisch, damit ein Gehirn-Wechsel oder der Rueckfall auf ein
        lokales Modell sofort gilt (die Modell-Haerte gehoert dem Anbieter, nicht uns)."""
        try:
            from ..schutzschild import modell_vertrauen, normalisiere

            anbieter = getattr(self, "name", "") or ""
            aktiv = getattr(self.config, "active_provider", "") or ""
            modell = ""
            for kandidat in (anbieter, aktiv):
                try:
                    modell = self.config.model_of(kandidat) or ""
                except Exception:  # noqa: BLE001 - unbekannter Schluessel: Modellname ist nur ein Zusatz
                    modell = ""
                if modell:
                    break
            extra = self.tool_ctx.extra
            extra["modell_vertrauen"] = modell_vertrauen(anbieter if anbieter != "unbekannt" else aktiv, modell)
            extra["schild_modus"] = normalisiere(
                getattr(getattr(self.config, "conversation", None), "schutzschild", "auto"))
        except Exception:  # noqa: BLE001 - der Schild darf ein Werkzeug nie am Laufen hindern
            pass

    def _exec_tool(self, name: str, tool_input: Any) -> tuple[str | ToolOutput, bool]:
        """Fuehrt ein Werkzeug aus und kuerzt die Ausgabe im Sparmodus.

        Ergebnis ist ein Text - oder ein ToolOutput, wenn das Werkzeug Bilder mitliefert
        (gekuerzt wird dann nur der Text, nie die Bilddaten)."""
        self._check_cancel()
        self._schild_stand()
        output, is_error = self.registry.execute(self.tool_ctx, name, tool_input)
        self._check_cancel()
        text, bilder = aufteilen(output)
        tool = self.registry.get(name)
        # Werkzeuge, die selbst abschnittsweise liefern (datei_lesen), nicht kuerzen -
        # sonst sieht die KI Dateien nie vollstaendig und liest sie immer wieder.
        if tool is None or getattr(tool, "sparmodus_kuerzen", True):
            cap = self.config.economy.max_werkzeug_ausgabe if self.config.economy.aktiv else 0
            if cap and len(text) > cap:
                text = text[:cap] + "\n\u2026(Ausgabe gekuerzt, um Token zu sparen)"
        if bilder:
            return ToolOutput(text, bilder), is_error
        return text, is_error

    def _werkzeuge_vorab(self, aufrufe: list[tuple[str | None, Any]],
                         on_text: Callable[[str], None] | None = None) -> dict[int, tuple[Any, bool]]:
        """Mehrere reine Lese-Werkzeuge aus EINER Antwort gleichzeitig ausfuehren (PARALLEL_WERKZEUGE).

        aufrufe = [(name, eingabe)] in der Reihenfolge der Antwort; (None, None) = nicht ausfuehren (z.B.
        abgeschnitten). Ergebnis: {index: (ausgabe, ist_fehler)} - leer heisst "wie bisher nacheinander"
        (weniger als zwei Aufrufe, ein Werkzeug mit Wirkung dabei, oder Rechte-Modus 'streng', der vor jedem
        Schritt fragt). Ein Stopp (Abgebrochen) wird nach dem Warten auf alle Aufrufe weitergereicht."""
        gueltig = [(i, n, e) for i, (n, e) in enumerate(aufrufe) if n is not None]
        if len(gueltig) < 2 or not all(n in PARALLEL_WERKZEUGE for _i, n, _e in gueltig):
            return {}
        if getattr(getattr(self.tool_ctx, "permissions", None), "modus", "") == "streng":
            return {}
        self._check_cancel()
        for _i, n, e in gueltig:
            werkzeug_ankuendigen(on_text, n, e)
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=min(MAX_PARALLEL, len(gueltig)), thread_name_prefix="werkzeug") as pool:
            zukunft = {i: pool.submit(self._exec_tool, n, e) for i, n, e in gueltig}
        ergebnisse: dict[int, tuple[Any, bool]] = {}
        fehler: BaseException | None = None
        for i, f in zukunft.items():
            try:
                ergebnisse[i] = f.result()
            except BaseException as exc:  # noqa: BLE001 - z.B. Abgebrochen (Stopp): unten weiterreichen
                fehler = fehler or exc
        if fehler is not None:
            raise fehler
        return ergebnisse

    def settings_changed(self) -> None:
        """Modell oder Denk-Tiefe wurde umgestellt (gilt ab der naechsten Anfrage)."""

    def _count(self, input_full: int = 0, cache_hit: int = 0, output: int = 0,
               model: str | None = None) -> None:
        """Verbrauch zaehlen - mit dem Preis des Modells, das gerade eingestellt ist
        (wer mitten im Gespraech das Modell wechselt, bekommt trotzdem stimmige Kosten).
        `model`: ein anderes Modell hat gearbeitet (z.B. DeepSeek Flash beschreibt ein Bild)."""
        usd, _eur = self.config.cost_estimate(input_full, cache_hit, output, provider=self.name,
                                              model=model, per_request=True)
        self.usage.add(input_full=input_full, cache_hit=cache_hit, output=output, usd=usd, bepreist=True)
        try:   # dauerhafter Verbrauch pro Modell/Tag (fuer /statistik); darf eine Antwort nie stoeren
            from .. import verbrauch
            verbrauch.erfassen(getattr(self.config, 'project_root', None), self.name,
                               model or self.config.model_of(self.name),
                               input_full, cache_hit, output, usd)
        except Exception:  # noqa: BLE001
            pass

    def cost(self) -> tuple[float, float]:
        """Geschaetzte Kosten dieser Sitzung in (USD, EUR)."""
        u = self.usage
        if u.usd <= 0 and u.total_tokens and not u.bepreist:
            usd, _ = self.config.cost_estimate(u.input_full_tokens, u.cache_hit_tokens, u.output_tokens)
        else:
            usd = u.usd
        return (usd, usd * self.config.prices.usd_zu_eur)


def _plain_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    parts = []
    for block in content or []:
        if isinstance(block, dict) and block.get("type") == "text":
            parts.append(block.get("text", ""))
        elif getattr(block, "type", None) == "text":
            parts.append(getattr(block, "text", ""))
    return "".join(parts)


def _has_tool_parts(message: dict) -> bool:
    if message.get("role") == "tool" or message.get("tool_calls"):
        return True
    content = message.get("content")
    if isinstance(content, list):
        for block in content:
            kind = block.get("type") if isinstance(block, dict) else getattr(block, "type", None)
            if kind in ("tool_use", "tool_result", "server_tool_use"):
                return True
    return False
