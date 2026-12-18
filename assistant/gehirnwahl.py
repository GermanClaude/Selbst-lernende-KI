"""Gehirn-Autopilot (automatische Gehirnwahl): fuer jede Nachricht das passende Gehirn und die passende Denk-Tiefe.

Owner-Wunsch 14.12.2026: "Nova soll das Gehirn auswaehlen, das die Aufgabe am besten, am schnellsten und mit den
wenigsten Fehlern schafft - an- und ausschaltbar." Bisher dachte z.B. DeepSeek bei JEDER Nachricht auf Stufe "high"
nach (eine einfache Antwort brauchte 15 s), und ein Gehirn mit ungueltigem Schluessel blieb einfach aktiv.

Was der Autopilot macht:
1. EINSTUFEN (reine Textregeln, kostet nichts): plaudern | schreiben | code | pc | recherche | bild | denken.
2. DENK-TIEFE je Art: Plaudern, Schreiben und PC-Bedienung ohne Nachdenken (erstes Wort nach ~1 s), Recherche/Bild
   kurz, Code und echte Denkaufgaben gruendlich. Gesetzt ueber provider.effort_override (Claude-Skala) - nur fuer
   diese eine Antwort, danach wieder wie vorher. Eine Live-/Sprachmodus-Einstellung hat Vorrang.
3. GEHIRN: Das aktive bleibt, solange es gesund ist und zur Aufgabe passt - ein Wechsel mitten im Gespraech
   schickt den ganzen Verlauf ungecacht an ein anderes Gehirn (langsamer, teurer). Gewechselt wird, wenn
   - das aktive Gehirn gerade kaputt ist (ungueltiger Schluessel 401/403, kein Guthaben 402, Ueberlast 429/5xx)
     -> sofort das naechste gesunde Gehirn, die Nachricht wird dort noch einmal gestellt (Ausweich-Gehirn),
   - ein Bild kommt und das aktive Gehirn keine Bilder sieht,
   - das Gespraech noch kurz ist und ein anderes Gehirn fuer diese Art deutlich besser/schneller ist.
4. MESSEN: Jede Modell-Runde meldet Zeit bis zum ersten Wort und Gesamtdauer (providers/base.runde_gemessen).
   Daraus entsteht pro Gehirn ein gleitender Mittelwert - schnelle Gehirne werden bevorzugt. Fehler setzen ein
   Gehirn fuer eine Weile auf die Ersatzbank.
5. VERLAUF MITNEHMEN: Alle Gehirne ausser Claude sprechen dasselbe Format (OpenAI). Zu/von Claude wird der
   Verlauf umgeschrieben (Text, Werkzeug-Aufrufe und -Ergebnisse; Denk-Bloecke und Bilder als Hinweis).

Die Gegenpruefung ("gruendlich") steht in gegenpruefung.py.
"""
from __future__ import annotations

import json
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .logging_setup import get_logger

logger = get_logger()

ARTEN = ("plaudern", "schreiben", "code", "pc", "recherche", "bild", "denken")
ART_LABEL = {"plaudern": "Unterhaltung", "schreiben": "Text schreiben", "code": "Programmieren",
             "pc": "PC bedienen", "recherche": "Recherche", "bild": "Bild verstehen", "denken": "Denkaufgabe"}
# Denk-Tiefe je Art (Claude-Skala; die Anbieter uebersetzen sie selbst: DeepSeek low->aus, medium->low).
DENKEN = {"plaudern": "low", "schreiben": "low", "pc": "low", "recherche": "medium", "bild": "medium",
          "code": "high", "denken": "high"}
# Welche Staerke (team.STAERKEN) zu welcher Art passt.
STAERKE = {"plaudern": "schnell", "schreiben": "kreativ", "code": "code", "pc": "schnell", "recherche": "allgemein",
           "bild": "vision", "denken": "logik"}
# Ab so viel Verlauf (Zeichen) wechselt der Autopilot nur noch aus Not (kaputt/keine Bilder) das Gehirn.
WECHSEL_BIS_ZEICHEN = 24_000
# So viele Punkte muss ein anderes Gehirn vorne liegen, damit der Autopilot ohne Not wechselt (sonst Hin und Her).
WECHSEL_VORSPRUNG = 3.0
SPERRE_SEKUNDEN = {401: 6 * 3600, 403: 6 * 3600, 402: 3 * 3600, 429: 120, 0: 300}
NOT_STATUS = (401, 402, 403, 404, 408, 429, 500, 502, 503, 504, 529)
DATEI = "gehirn_tempo.json"

_CODE = re.compile(
    r"```|Traceback|\bdef \w+\(|\bfunction\b|\bclass \w+|programmier|\bcode\b|quellcode|skript|script|\bbug\b|"
    r"debug|kompilier|compile|\bpython\b|javascript|typescript|\bhtml\b|\bcss\b|\bsql\b|\bjava\b|\bc\+\+|\bc#|"
    r"\brust\b|\bapi\b|funktion schreiben|webseite bauen|app bauen|programm schreiben|\bgit\b|\brepo\b|refactor",
    re.I)
_SCHREIBEN = re.compile(
    r"\b(schreib|verfass|formulier|entwirf|entwurf|antworte|dichte|reim)\w*\b.{0,80}"
    r"\b(mail|e-mail|email|brief|text|nachricht|bewerbung|artikel|aufsatz|post|beitrag|gedicht|rede|einladung|"
    r"anschreiben|kuendigung|k\u00fcndigung|beschwerde|zusammenfassung|geschichte|story)"
    r"|\b(mail|e-mail|email|brief|text|bewerbung|artikel|aufsatz|gedicht|rede|einladung|anschreiben)\b.{0,40}"
    r"\b(schreib|verfass|formulier|entwerf|aufsetz)", re.I)
_PC = re.compile(
    r"\b(oeffne|\u00f6ffne|starte|schliess|schlie\u00df|klick|minimier|maximier|installier|deinstallier|lautst|"
    r"bildschirm|fenster|ordner|desktop|taskleiste|steam|discord|spotify|browser|chrome|edge|explorer|"
    r"herunterfahren|neustart|screenshot|tippe|drueck|dr\u00fcck|scroll|"
    # Webseiten bedienen (Nova-Browser): schnelles Gehirn, wenig Denken - es geht ums Klicken, nicht ums Gruebeln
    r"webseite|website|formular|anmeld|einlogg|login|registrier|bestell|warenkorb|ausfuell|ausf\u00fcll|"
    r"amazon|ebay|kleinanzeigen|paypal|zalando|booking)\w*", re.I)
_RECHERCHE = re.compile(
    r"\b(such|recherch|finde heraus|google|im internet|im netz|aktuell|neuigkeit|news|nachrichten von|"
    r"wetter|preis|kostet|wer ist|was ist|wann ist|wo ist|wie viel)\w*", re.I)


def einstufen(text: str, bilder: int = 0) -> str:
    """Welche Art Aufgabe ist das? Reine Textregeln - kein Modellaufruf, keine Wartezeit."""
    from .modelle import denk_bedarf

    t = str(text or "").strip()
    if bilder:
        return "bild"
    if _CODE.search(t):
        return "code"
    if denk_bedarf(t) == "high":
        return "denken"
    if _SCHREIBEN.search(t):
        return "schreiben"
    if _PC.search(t):
        return "pc"
    if _RECHERCHE.search(t):
        return "recherche"
    if denk_bedarf(t) == "low":
        return "denken"
    return "plaudern"


# ================================================================================ Gesundheit + Tempo
@dataclass
class GehirnStand:
    erstes_wort: float = 0.0      # gleitender Mittelwert: Sekunden bis zum ersten Wort/Werkzeug
    runde: float = 0.0            # gleitender Mittelwert: Sekunden pro Modell-Runde
    runden: int = 0
    fehler: int = 0
    gesperrt_bis: float = 0.0     # time.time(): bis dahin nicht waehlen (Schluessel kaputt, kein Guthaben ...)
    letzter_fehler: str = ""


@dataclass
class Gesundheit:
    """Pro Gehirn: Tempo (gleitend) und Sperren nach Fehlern. Liegt unter data/gehirn_tempo.json."""
    pfad: Path | None = None
    staende: dict[str, GehirnStand] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    _zuletzt_gespeichert: float = 0.0

    @classmethod
    def laden(cls, root) -> "Gesundheit":
        pfad = Path(root) / "data" / DATEI
        g = cls(pfad=pfad)
        try:
            roh = json.loads(pfad.read_text(encoding="utf-8"))
            for name, d in (roh or {}).items():
                g.staende[name] = GehirnStand(**{k: v for k, v in d.items() if k in GehirnStand.__annotations__})
        except (OSError, ValueError, TypeError):
            pass
        return g

    def stand(self, name: str) -> GehirnStand:
        return self.staende.setdefault(name, GehirnStand())

    def gemessen(self, name: str, erstes_wort: float | None, dauer: float, jetzt: float | None = None) -> None:
        with self._lock:
            s = self.stand(name)
            a = 0.3 if s.runden >= 3 else 1.0 / (s.runden + 1)
            if erstes_wort is not None and erstes_wort >= 0:
                s.erstes_wort = erstes_wort if not s.erstes_wort else (1 - a) * s.erstes_wort + a * erstes_wort
            s.runde = dauer if not s.runde else (1 - a) * s.runde + a * dauer
            s.runden += 1
            s.gesperrt_bis = 0.0          # laeuft wieder
        self._speichern(jetzt)

    def fehler_melden(self, name: str, status: int | None, text: str = "", jetzt: float | None = None) -> None:
        jetzt = time.time() if jetzt is None else jetzt
        with self._lock:
            s = self.stand(name)
            s.fehler += 1
            s.letzter_fehler = (f"{status} " if status else "") + str(text or "")[:120]
            sperre = SPERRE_SEKUNDEN.get(int(status or 0), SPERRE_SEKUNDEN[0] if (status or 0) >= 500 else 0)
            if sperre:
                s.gesperrt_bis = jetzt + sperre
        self._speichern(jetzt, sofort=True)

    def gesund(self, name: str, jetzt: float | None = None) -> bool:
        jetzt = time.time() if jetzt is None else jetzt
        return self.stand(name).gesperrt_bis <= jetzt

    def _speichern(self, jetzt: float | None = None, sofort: bool = False) -> None:
        if self.pfad is None:
            return
        jetzt = time.time() if jetzt is None else jetzt
        if not sofort and jetzt - self._zuletzt_gespeichert < 30:
            return
        self._zuletzt_gespeichert = jetzt
        try:
            self.pfad.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.pfad.with_suffix(".tmp")
            tmp.write_text(json.dumps({k: vars(v) for k, v in self.staende.items()}, indent=1), encoding="utf-8")
            tmp.replace(self.pfad)
        except OSError:
            logger.debug("Gehirn-Tempo nicht gespeichert", exc_info=True)


# ================================================================================ Schlanke Werkzeugliste
# Gehen immer mit voller Beschreibung mit (das Taegliche: Dateien, Shell, Web, Bildschirm, Bedienen, Gedaechtnis,
# Nachrichten). Dazu kommt alles, was dein Mensch in letzter Zeit mindestens zweimal gebraucht hat
# (data/aktivitaet.json). Gemessen beim Owner: 97 % von 1500 Aufrufen gingen an 10 Werkzeuge, 29 von 106 je benutzt.
KERN_WERKZEUGE = frozenset({
    "shell_befehl", "datei_lesen", "datei_schreiben", "datei_bearbeiten", "datei_loeschen", "ordner_auflisten",
    "web_suche", "web_abrufen", "bildschirmfoto", "bildschirm_text", "fenster", "maus_klick", "maus",
    "tastatur_tippen", "tastenkombination", "tasten", "app_bedienen", "programm_starten", "prozesse", "system_info",
    "merken", "erinnern", "vergessen", "agent_beauftragen", "abwesenheit", "mail", "telegram", "discord",
    "live_fenster", "zeitplan", "rechner", "faehigkeiten", "zwischenablage", "wetter", "datum_rechnen",
    "browser", "pc_ablauf", "auftragsliste", "folgen_pruefen",
})
MIN_NUTZUNG = 2


def kern_werkzeuge(root, registry) -> set[str]:
    """Welche Werkzeuge voll mitgehen: KERN_WERKZEUGE + oft genutzte (aus data/aktivitaet.json)."""
    from collections import Counter

    kern = set(KERN_WERKZEUGE)
    try:
        roh = json.loads((Path(root) / "data" / "aktivitaet.json").read_text(encoding="utf-8"))
        eintraege = roh if isinstance(roh, list) else (roh.get("eintraege") or [])
        zaehler = Counter(str(e.get("werkzeug") or e.get("name") or "") for e in eintraege if isinstance(e, dict))
        kern |= {n for n, k in zaehler.items() if n and k >= MIN_NUTZUNG}
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return {n for n in kern if registry.get(n) is not None}


def schlank_einrichten(config, registry) -> bool:
    """Schaltet die schlanke Werkzeugliste fuer diese Sitzung ein (Autopilot + Einstellung an). True = an."""
    g = getattr(config, "gehirnwahl", None)
    if not (g is not None and getattr(g, "aktiv", False) and getattr(g, "schlanke_werkzeuge", False)):
        registry.schlank_setzen(None)
        return False
    registry.schlank_setzen(kern_werkzeuge(getattr(config, "project_root", "."), registry))
    return True


_GESUNDHEIT: dict[str, Gesundheit] = {}
_GESUNDHEIT_LOCK = threading.Lock()


def gesundheit_fuer(root) -> Gesundheit:
    """Ein gemeinsamer Stand je Datenordner (Hauptgespraech, Agenten, Team teilen die Messungen). In Tests nur
    im Speicher (nie eine Datei im echten Datenordner)."""
    from .feedback import testlauf_ohne_netz

    if testlauf_ohne_netz():
        root = None
    schluessel = str(root or "")
    with _GESUNDHEIT_LOCK:
        g = _GESUNDHEIT.get(schluessel)
        if g is None:
            g = Gesundheit.laden(root) if root else Gesundheit()
            _GESUNDHEIT[schluessel] = g
        return g


# ================================================================================ Waehlen
@dataclass
class Wahl:
    art: str
    gehirn: str
    denken: str
    grund: str
    wechsel: bool = False


def _sieht_bilder(config, gehirn: str) -> bool:
    try:
        from .modelle import sieht_bilder

        modell = getattr(getattr(config, "claude" if gehirn == "claude" else gehirn, None), "model", "")
        return bool(sieht_bilder(gehirn, modell))
    except Exception:  # noqa: BLE001
        return gehirn in ("claude", "gemini", "openai")


def _punkte(config, gehirn: str, art: str, gesundheit: Gesundheit) -> float:
    from .team import staerken_von

    staerken = staerken_von(gehirn)
    p = 0.0
    if STAERKE[art] in staerken:
        p += 3.0 + (1.0 if staerken and staerken[0] == STAERKE[art] else 0.0)
    if art in ("plaudern", "pc", "schreiben") and "schnell" in staerken:
        p += 1.0
    if art == "bild" and not _sieht_bilder(config, gehirn):
        p -= 5.0
    s = gesundheit.stand(gehirn)
    if s.runden >= 3 and s.erstes_wort:
        p += max(-2.0, min(2.0, (4.0 - s.erstes_wort) / 2.0))   # schnell = Bonus, traege = Abzug
    if s.fehler and s.runden:
        p -= min(2.0, s.fehler / max(1, s.runden) * 4)
    p -= _preis_abzug(config, gehirn)
    return p


def _preis_abzug(config, gehirn: str) -> float:
    """Teure Gehirne (z.B. Claude Opus) nur, wenn sie wirklich deutlich besser passen - der Owner achtet auf Kosten."""
    try:
        from .modelle import preise

        modell = config.model_of(gehirn) if hasattr(config, "model_of") else ""
        p = preise(gehirn, modell)
    except Exception:  # noqa: BLE001
        return 0.0
    if not p:
        return 0.0
    eingabe = p[0]
    return 2.0 if eingabe >= 2.0 else 1.0 if eingabe >= 1.0 else 0.0


def waehlen(config, text: str, *, bilder: int = 0, aktiv: str | None = None, verlauf_zeichen: int = 0,
            gesundheit: Gesundheit | None = None, verfuegbar: list[str] | None = None,
            jetzt: float | None = None) -> Wahl:
    """Das Gehirn und die Denk-Tiefe fuer diese Nachricht."""
    from .team import gehirn_label, verfuegbare_gehirne

    gesundheit = gesundheit or Gesundheit()
    art = einstufen(text, bilder)
    aktiv = aktiv or config.active_provider
    alle = list(dict.fromkeys([aktiv] + [g for g in (verfuegbar if verfuegbar is not None
                                                     else verfuegbare_gehirne(config))
                                         if g and not str(g).startswith("app:")]))
    gesunde = [g for g in alle if gesundheit.gesund(g, jetzt)]
    denken = DENKEN[art]
    if aktiv not in gesunde:
        ersatz = sorted([g for g in gesunde if g != aktiv], key=lambda g: -_punkte(config, g, art, gesundheit))
        if ersatz:
            s = gesundheit.stand(aktiv)
            return Wahl(art, ersatz[0], denken, f"{gehirn_label(aktiv)} geht gerade nicht ({s.letzter_fehler or 'Fehler'})"
                        f" \u2013 {gehirn_label(ersatz[0])} springt ein", wechsel=True)
        return Wahl(art, aktiv, denken, "kein anderes Gehirn verf\u00fcgbar")
    if art == "bild" and not _sieht_bilder(config, aktiv):
        sehend = [g for g in gesunde if g != aktiv and _sieht_bilder(config, g)]
        if sehend:
            return Wahl(art, sehend[0], denken, f"{gehirn_label(sehend[0])} sieht das Bild selbst", wechsel=True)
    if verlauf_zeichen <= WECHSEL_BIS_ZEICHEN and len(gesunde) > 1:
        eigen = _punkte(config, aktiv, art, gesundheit)
        beste = max(gesunde, key=lambda g: (_punkte(config, g, art, gesundheit), g == aktiv))
        if beste != aktiv and _punkte(config, beste, art, gesundheit) >= eigen + WECHSEL_VORSPRUNG:
            return Wahl(art, beste, denken, f"{gehirn_label(beste)} ist f\u00fcr {ART_LABEL[art]} st\u00e4rker",
                        wechsel=True)
    return Wahl(art, aktiv, denken, f"{ART_LABEL[art]}: Denk-Tiefe {denken}")


def ausweich_gehirn(config, aktiv: str, art: str, gesundheit: Gesundheit,
                    verfuegbar: list[str] | None = None) -> str | None:
    """Nach einem Fehler: das beste andere gesunde Gehirn (oder None)."""
    from .team import verfuegbare_gehirne

    alle = [g for g in (verfuegbar if verfuegbar is not None else verfuegbare_gehirne(config))
            if g and g != aktiv and not str(g).startswith("app:") and gesundheit.gesund(g)]
    if not alle:
        return None
    return max(alle, key=lambda g: _punkte(config, g, art, gesundheit))


# ================================================================================ Verlauf umschreiben
def _feld(obj: Any, name: str, standard: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, standard)
    return getattr(obj, name, standard)


def _text_aus_teilen(inhalt: Any) -> str:
    if isinstance(inhalt, str):
        return inhalt
    teile = []
    for t in inhalt or []:
        typ = _feld(t, "type", "")
        if typ == "text":
            teile.append(str(_feld(t, "text", "")))
        elif typ in ("image_url", "image"):
            teile.append("[Bild]")
    return "\n".join(x for x in teile if x)


def openai_zu_openai(nachrichten: list, ziel: str) -> list:
    """Zwischen OpenAI-Format-Gehirnen: anbieter-eigene Felder weg (DeepSeek-Denktext, Gemini-Signaturen)."""
    aus = []
    for m in nachrichten:
        if _feld(m, "role") == "system":
            continue
        m = {k: v for k, v in dict(m).items() if k != "reasoning_content"}
        if m.get("tool_calls") and ziel != "gemini":
            m["tool_calls"] = [{k: v for k, v in tc.items() if k != "extra_content"} for tc in m["tool_calls"]]
        aus.append(m)
    return aus


def openai_zu_claude(nachrichten: list) -> list:
    """OpenAI-Verlauf -> Claude-Verlauf (Werkzeug-Ergebnisse gehoeren dort in eine Nutzer-Nachricht)."""
    aus: list[dict] = []

    def anhaengen(rolle: str, bloecke: list) -> None:
        if not bloecke:
            return
        if aus and aus[-1]["role"] == rolle:
            aus[-1]["content"].extend(bloecke)
        else:
            aus.append({"role": rolle, "content": list(bloecke)})

    for m in nachrichten:
        rolle = _feld(m, "role")
        if rolle == "system":
            continue
        if rolle == "user":
            text = _text_aus_teilen(_feld(m, "content", ""))
            anhaengen("user", [{"type": "text", "text": text or "(leer)"}])
        elif rolle == "assistant":
            bloecke: list[dict] = []
            text = _text_aus_teilen(_feld(m, "content", "") or "")
            if text.strip():
                bloecke.append({"type": "text", "text": text})
            for tc in _feld(m, "tool_calls", None) or []:
                fn = _feld(tc, "function", {}) or {}
                try:
                    eingabe = json.loads(_feld(fn, "arguments", "") or "{}")
                except ValueError:
                    eingabe = {}
                bloecke.append({"type": "tool_use", "id": re.sub(r"[^A-Za-z0-9_-]", "_", str(_feld(tc, "id", ""))),
                                "name": _feld(fn, "name", ""), "input": eingabe if isinstance(eingabe, dict) else {}})
            anhaengen("assistant", bloecke or [{"type": "text", "text": "(ohne Text)"}])
        elif rolle == "tool":
            anhaengen("user", [{"type": "tool_result",
                                "tool_use_id": re.sub(r"[^A-Za-z0-9_-]", "_", str(_feld(m, "tool_call_id", ""))),
                                "content": _text_aus_teilen(_feld(m, "content", "")) or "(leer)"}])
    while aus and aus[0]["role"] != "user":
        aus.pop(0)
    return aus


def claude_zu_openai(nachrichten: list) -> list:
    """Claude-Verlauf -> OpenAI-Verlauf (Denk-Bloecke fallen weg - die Signaturen gelten nur bei Claude)."""
    aus: list[dict] = []
    for m in nachrichten:
        rolle = _feld(m, "role")
        inhalt = _feld(m, "content", "")
        if isinstance(inhalt, str):
            aus.append({"role": rolle, "content": inhalt})
            continue
        if rolle == "assistant":
            texte, aufrufe = [], []
            for b in inhalt or []:
                typ = _feld(b, "type", "")
                if typ == "text":
                    texte.append(str(_feld(b, "text", "")))
                elif typ == "tool_use":
                    aufrufe.append({"id": str(_feld(b, "id", "")), "type": "function",
                                    "function": {"name": _feld(b, "name", ""),
                                                 "arguments": json.dumps(_feld(b, "input", {}) or {}, ensure_ascii=False)}})
            n: dict = {"role": "assistant", "content": "\n".join(texte)}
            if aufrufe:
                n["tool_calls"] = aufrufe
            aus.append(n)
        else:
            texte = []
            for b in inhalt or []:
                typ = _feld(b, "type", "")
                if typ == "tool_result":
                    erg = _feld(b, "content", "")
                    aus.append({"role": "tool", "tool_call_id": str(_feld(b, "tool_use_id", "")),
                                "content": erg if isinstance(erg, str) else _text_aus_teilen(erg)})
                elif typ == "text":
                    texte.append(str(_feld(b, "text", "")))
                elif typ == "image":
                    texte.append("[Bild]")
            if texte:
                aus.append({"role": "user", "content": "\n".join(texte)})
    return aus


def verlauf_uebertragen(alt, neu) -> None:
    """Verlauf vom alten auf das neue Gehirn (ohne System-Prompt - den baut das neue Gehirn selbst)."""
    alt_claude = getattr(alt, "name", "") == "claude"
    neu_claude = getattr(neu, "name", "") == "claude"
    quelle = list(getattr(alt, "messages", []) or [])
    if alt_claude and neu_claude:
        neu.messages = quelle
    elif alt_claude:
        neu.messages = neu.messages[:1] + claude_zu_openai(quelle)
    elif neu_claude:
        neu.messages = openai_zu_claude(quelle)
    else:
        neu.messages = neu.messages[:1] + openai_zu_openai(quelle, getattr(neu, "name", ""))
