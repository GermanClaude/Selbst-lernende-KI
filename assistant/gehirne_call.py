"""Gehirne-Call (Wunschliste 6): Claude, ChatGPT, Gemini, DeepSeek ... reden miteinander wie in einem Video-Call.

Owner-Wunsch 16.12.2026: "Ein Modus wie ein Skype- oder Firmen-Call: die Gehirne reden miteinander, jedes mit eigener
Stimme, und hoeren sich gegenseitig. Der Mensch kann beitreten, mitreden, Aufgaben hineingeben und mit allen
brainstormen. Dazu ein zweiter Modus: die Gehirne sprechen sich untereinander ab, ohne dass man zusehen muss."
Nachtrag 17.12.2026: dazwischenreden und sie unterbrechen, Stimme/Tempo je Gehirn, eigene Namen (auf die sie hoeren),
Tagesordnung ("Vorthema"), Protokoll mit Abmachungen neben der Mitschrift, so kurze Reaktionszeit wie moeglich.

Ablauf:
  * Teilnehmer = die einsatzbereiten Gehirne (team.verfuegbare_gehirne). Jedes kann einen eigenen Namen bekommen
    ("Claude" heisst dann "Max") - sie reden sich damit an und reagieren, wenn der Mensch sie so nennt. Das erste
    ist die Moderatorin (Fazit, Protokoll je Tagesordnungspunkt).
  * Reihum spricht je Runde jedes Gehirn EINEN kurzen Beitrag (2-3 Saetze, gesprochene Sprache). Jedes bekommt das
    bisherige Gespraech mit - so "hoeren" sie sich gegenseitig. Ein Aufruf je Beitrag ueber `schnell_schreiben`
    (ohne Werkzeuge, wenig Nachdenken, gestreamt -> Live-Untertitel; das Fenster spricht schon den ersten Satz).
  * Tagesordnung: optional mehrere Punkte; die Runden gelten je Punkt, nach jedem Punkt schreibt die Moderatorin
    Ergebnis, Abmachungen, Aufgaben und offene Fragen ins Protokoll.
  * Protokoll: Abmachungen halten der Mensch ("halte fest: ...", Knopf) und die Gehirne ("Abmachung: ...") fest.
  * Der Mensch redet jederzeit dazwischen. Beginnt er zu sprechen (Fenster: "redet"), bricht der laufende Beitrag
    SOFORT ab und der Call wartet auf seine Worte. Spricht er ein Gehirn mit Namen an, ist genau das als Naechstes
    dran - sonst das bisher schnellste (gemessene Zeit bis zum ersten Wort).
  * Modus "offen": Nach den Runden warten die Gehirne still, bis der Mensch wieder etwas sagt (dann eine Runde).
    Modus "still": Sie besprechen sich allein; das Fenster zeigt nur, WER spricht; am Ende kommt das Fazit.
  * Mit Ton wartet der Call, bis vorgelesen ist - hoechstens EIN fertiger Beitrag liegt auf Vorrat.

Alles einspeisbar (Gehirn-Fabrik, Uhr, Spracherkennung) - die Tests laufen ohne Netz.
"""
from __future__ import annotations

import json
import re
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

from .logging_setup import get_logger

logger = get_logger()

MAX_TEILNEHMER = 6
STANDARD_RUNDEN = 3
MAX_RUNDEN = 12
MAX_PUNKTE = 12
MAX_ZEICHEN_BEITRAG = 900        # laengere Beitraege werden am Satzende gekuerzt (es ist ein Gespraech)
MAX_TOKENS_BEITRAG = 320
MAX_TOKENS_FAZIT = 1100
MAX_TOKENS_PUNKT = 700
MAX_VERLAUF_PROMPT = 14_000      # so viel vom bisherigen Gespraech bekommt jedes Gehirn mit
WARTE_TON_S = 75.0               # laenger wartet der Call nicht auf das Vorlesen des vorigen Beitrags
OHNE_FENSTER_S = 10.0            # fragt so lange kein Fenster nach, hoert niemand zu -> nicht aufs Vorlesen warten
MENSCH_REDET_MAX_S = 12.0        # so lange wartet der Call nach "ich rede gerade" auf die erkannten Worte
ERSTES_WORT_MAX_S = 25.0         # kommt so lange kein Wort, wird das Gehirn diesmal uebersprungen (haengt der Anbieter)
BEITRAG_MAX_S = 45.0             # laenger darf ein Beitrag nicht dauern - danach wird er am bisherigen Text beendet
MAX_LANGSAM = 2                  # wer so oft hintereinander haengt, faellt aus dem Call
MAX_MENSCH_ZEICHEN = 4000
MAX_NAME = 24
MAX_PROTOKOLL = 200
MAX_GESPEICHERT = 40             # so viele beendete Calls bleiben in data/gehirne_calls/
MAX_WAV_BYTES = 4 * 1024 * 1024  # Sprachaufnahme fuers Dazwischenreden (~2 min bei 16 kHz)

MODI = ("offen", "still")
PROTOKOLL_ARTEN = ("abmachung", "ergebnis", "aufgabe", "offen")

# Farbe + Stimmlage je Platz (ton: 1.0 = normal, kleiner = tiefer). Die Lage ist an den Platz gebunden, nicht an
# das Gehirn - so klingen zwei Gehirne nie gleich. stimme_nr waehlt im Fenster die Windows-Stimme (reihum).
PLAETZE = [
    {"farbe": "#7c6cff", "stimme_nr": 0, "ton": 1.0},
    {"farbe": "#2fb8a3", "stimme_nr": 1, "ton": 0.84},
    {"farbe": "#f0a03c", "stimme_nr": 2, "ton": 1.14},
    {"farbe": "#e0607e", "stimme_nr": 3, "ton": 0.92},
    {"farbe": "#4f9cf0", "stimme_nr": 4, "ton": 1.07},
    {"farbe": "#9bc54a", "stimme_nr": 5, "ton": 0.78},
]

ENDE_WOERTER = ("fazit", "zusammenfassen", "fasst zusammen", "kommt zum ende", "zum schluss")
AUFLEGEN_WOERTER = ("auflegen", "call beenden", "beende den call", "tschuess", "tschuss", "ende im gelaende")
# "halte fest: ...", "Gemini, notier, dass wir ...", "Abmachung: ..." - auch mitten im Satz
_MENSCH_FESTHALTEN = re.compile(
    r"(?<!\w)(?:halte?t?\s+(?:bitte\s+)?fest|festhalten|abmachung|notier(?:e|t)?|ins\s+protokoll|"
    r"protokollier(?:e|t)?)\s*[:,\-]?\s*(?:dass\s+)?(?P<text>.{3,})$", re.I | re.S)
_GEHIRN_FESTHALTEN = re.compile(r"(?:Abmachung|Festgehalten|Halten wir fest)\s*:\s*(?P<text>[^\n]{3,300}?)"
                                r"(?:(?<=[.!?])(?=\s|$)|$)", re.I | re.M)


@dataclass
class Teilnehmer:
    gehirn: str
    name: str
    anbieter: str
    farbe: str
    stimme_nr: int
    ton: float
    zuege: int = 0
    fehler: str = ""
    erstes_wort: float = 0.0      # gemessene Sekunden bis zum ersten Wort (gleitend) - fuer die schnellste Antwort
    langsam: int = 0              # wie oft hintereinander zu langsam (Frist ueberschritten)

    @property
    def dabei(self) -> bool:
        return not self.fehler


@dataclass
class Beitrag:
    nr: int
    von: str            # Gehirn-Schluessel, "mensch" oder "system"
    name: str
    text: str
    art: str = "rede"   # rede | mensch | system | fazit | fehler | unterbrochen
    fertig: bool = True
    punkt: int = 0
    zeit: float = field(default_factory=time.time)


def bereinigen(text: str, name: str = "") -> str:
    """Gesprochene Sprache: kein Markdown, keine Aufzaehlungszeichen, kein eigener Namens-Vorspann."""
    t = str(text or "")
    t = re.sub(r"```.*?```", " ", t, flags=re.S)
    t = re.sub(r"`([^`]*)`", r"\1", t)
    t = re.sub(r"\*\*([^*]+)\*\*|__([^_]+)__", lambda m: m.group(1) or m.group(2), t)
    t = re.sub(r"(?m)^\s*(#{1,6}\s+|[-*\u2022]\s+|\d+[.)]\s+)", "", t)
    t = t.replace("*", "")
    if name:
        t = re.sub(rf"^\s*\[?{re.escape(name)}\]?\s*[:\-\u2013]\s*", "", t, flags=re.I)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{2,}", "\n", t).strip()
    if len(t) > MAX_ZEICHEN_BEITRAG:
        schnitt = max(t.rfind(". ", 0, MAX_ZEICHEN_BEITRAG), t.rfind("! ", 0, MAX_ZEICHEN_BEITRAG),
                      t.rfind("? ", 0, MAX_ZEICHEN_BEITRAG))
        t = t[: schnitt + 1] if schnitt > 200 else t[:MAX_ZEICHEN_BEITRAG].rstrip() + " \u2026"
    return t


def name_pruefen(name: str) -> str:
    """Eigener Name fuer ein Gehirn: 1-24 Zeichen, nur Buchstaben/Ziffern/Leer/-/'/. (er landet im Prompt)."""
    n = " ".join(str(name or "").split())[:MAX_NAME]
    n = re.sub(r"[^\w \-'.]", "", n).strip(" .-'")
    return n


def system_prompt(t: Teilnehmer, alle: list[Teilnehmer], thema: str, modus: str, mensch_dabei: bool,
                  punkt: str = "", punkt_nr: int = 0, punkte_anzahl: int = 0) -> str:
    andere = [x.name for x in alle if x is not t and x.dabei]
    runde = ", ".join(andere) if andere else "niemand sonst"
    wer = f"{runde} und einem Menschen (dem Gastgeber)" if mensch_dabei else runde
    ich = t.name if t.name == t.anbieter else f"{t.name} (eigentlich {t.anbieter}; im Call heisst du {t.name})"
    teile = [
        f"Du bist {ich} und sitzt in einem Sprach-Call mit {wer}. Alle sind KI-Gehirne verschiedener Anbieter - "
        "ihr hoert euch gegenseitig.",
        f"Thema des Calls: {thema}",
    ]
    if punkt:
        teile.append(f"Gerade dran ist Tagesordnungspunkt {punkt_nr} von {punkte_anzahl}: {punkt}. Bleib bei diesem "
                     "Punkt.")
    teile += [
        "So sprichst du: 2 bis 3 kurze Saetze, natuerliche gesprochene Sprache (dein Text wird laut vorgelesen). "
        "Keine Listen, kein Markdown, keine Emojis, kein Code. Beginne NICHT mit deinem eigenen Namen.",
        "Geh auf das zuletzt Gesagte ein, sprich die anderen mit Namen an, bring einen eigenen neuen Gedanken ein "
        "und widersprich begruendet, wenn du es anders siehst. Wiederhole nichts, was schon gesagt wurde.",
        "Einigt ihr euch auf etwas, sag es in einem eigenen Satz, der mit 'Abmachung:' beginnt - der kommt ins "
        "Protokoll.",
        "Antworte auf Deutsch.",
    ]
    if mensch_dabei:
        teile.append("Hat der Mensch gerade etwas gesagt oder gefragt, geh zuerst und direkt darauf ein - er ist der "
                     "Gastgeber.")
    if modus == "still":
        teile.append("Ihr besprecht euch intern ohne Zuhoerer: knapp und sachlich, Ziel ist ein gutes gemeinsames "
                     "Ergebnis.")
    return "\n".join(teile)


def verlauf_text(beitraege: list[Beitrag], grenze: int = MAX_VERLAUF_PROMPT) -> str:
    zeilen = []
    for b in beitraege:
        text = b.text.strip()
        if not text:
            continue
        if b.art in ("rede", "mensch"):
            zeilen.append(f"{b.name}: {text}")
        elif b.art == "unterbrochen":
            zeilen.append(f"{b.name} (wurde unterbrochen): {text} \u2026")
        elif b.art == "system":
            zeilen.append(f"(Hinweis: {text})")
    text = "\n".join(zeilen)
    if len(text) > grenze:
        text = "\u2026" + text[-grenze:]
    return text


def angesprochen(text: str, teilnehmer: list[Teilnehmer]) -> Teilnehmer | None:
    """Spricht der Mensch ein Gehirn mit Namen an ("Max, was meinst du?")? Dann ist es als Naechstes dran.
    Erkannt werden der eigene Name, der Anbieter-Name und der Schluessel."""
    niedrig = (text or "").lower()
    treffer = []
    for t in teilnehmer:
        if not t.dabei:
            continue
        for wort in sorted({t.name.lower(), t.anbieter.lower(), t.gehirn.lower()}, key=len, reverse=True):
            if not wort:
                continue
            m = re.search(rf"(?<!\w){re.escape(wort)}(?!\w)", niedrig)
            if m:
                treffer.append((m.start(), t))
                break
    if not treffer:
        return None
    treffer.sort(key=lambda x: x[0])
    return treffer[0][1]


def _json_aus(text: str) -> dict | None:
    m = re.search(r"\{.*\}", str(text or ""), re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
        return d if isinstance(d, dict) else None
    except ValueError:
        return None


class GehirneCall:
    """Ein laufender Call. Thread-sicher: die Oberflaeche fragt `zustand()` ab und ruft `mensch_sagt`, `mensch_redet`,
    `gehoert`, `festhalten`, `umbenennen`, `fazit_jetzt`, `auflegen`."""

    def __init__(self, config, thema: str, gehirne: list[str], *, modus: str = "offen",
                 runden: int = STANDARD_RUNDEN, fabrik: Callable | None = None, ton: bool = True,
                 on_nutzung: Callable | None = None, on_ende: Callable | None = None,
                 uhr: Callable[[], float] = time.monotonic, ablage: Path | None = None,
                 namen: dict | None = None, punkte: list[str] | None = None, tempo_quelle: Callable | None = None):
        from . import team as T

        self.id = uuid.uuid4().hex[:10]
        self.config = config
        self.thema = (thema or "").strip()[:2000] or "Freies Brainstorming"
        self.modus = modus if modus in MODI else "offen"
        self.runden = max(1, min(MAX_RUNDEN, int(runden or STANDARD_RUNDEN)))
        self.ton = bool(ton) and self.modus == "offen"
        self._fabrik = fabrik
        self._on_nutzung = on_nutzung
        self._on_ende = on_ende
        self._uhr = uhr
        self._ablage = ablage
        self.punkte = [" ".join(str(p).split())[:300] for p in (punkte or []) if str(p or "").strip()][:MAX_PUNKTE]
        self.punkt_nr = 0               # 1-basiert, 0 = (noch) kein Punkt
        gesehen: list[str] = []
        for g in gehirne or []:
            g = str(g or "").strip().lower()
            if g and g not in gesehen:
                gesehen.append(g)
        namen = {str(k).lower(): name_pruefen(v) for k, v in (namen or {}).items()}
        self.teilnehmer: list[Teilnehmer] = []
        vergeben: set[str] = set()
        for i, g in enumerate(gesehen[:MAX_TEILNEHMER]):
            platz = PLAETZE[i % len(PLAETZE)]
            anbieter = T.gehirn_label(g)
            name = namen.get(g) or anbieter
            if name.lower() in vergeben:
                name = anbieter if anbieter.lower() not in vergeben else f"{anbieter} {i + 1}"
            vergeben.add(name.lower())
            erstes = 0.0
            if tempo_quelle is not None:
                try:
                    erstes = float(tempo_quelle(g) or 0.0)
                except Exception:  # noqa: BLE001
                    erstes = 0.0
            self.teilnehmer.append(Teilnehmer(gehirn=g, name=name, anbieter=anbieter, farbe=platz["farbe"],
                                              stimme_nr=platz["stimme_nr"], ton=platz["ton"], erstes_wort=erstes))
        self.beitraege: list[Beitrag] = []
        self.protokoll: list[dict] = []
        self._protokoll_nr = 0
        self.runde = 0
        self.sprecher = ""          # Gehirn-Schluessel, der gerade spricht
        self.zustand_text = "startet"
        self.laeuft = False
        self.beendet = False
        self.fazit = ""
        self.start_zeit = time.time()
        self._lock = threading.RLock()
        self._wecker = threading.Event()
        self._unterbrechen = threading.Event()
        self._mensch: list[str] = []
        self._mensch_redet_bis = 0.0
        self._fazit_wunsch = False
        self._auflegen = False
        self._gehoert_bis = 0
        self._reden: list[int] = []      # fertige Beitraege (nr) - fuers Warten aufs Vorlesen
        self._abgefragt: float | None = None   # wann das Fenster zuletzt nachgefragt hat
        self._thread: threading.Thread | None = None

    # -- Oberflaeche ---------------------------------------------------------------------------------
    def starten(self, im_thread: bool = True) -> None:
        if self.laeuft or self.beendet:
            return
        if not self.teilnehmer:
            self._system("Kein Gehirn bereit - richte mindestens eins ein (Schluessel oder lokales Modell).",
                         art="fehler")
            self.beendet = True
            return
        self.laeuft = True
        self._abgefragt = self._uhr()
        if im_thread:
            self._thread = threading.Thread(target=self._lauf, name=f"gehirne-call-{self.id}", daemon=True)
            self._thread.start()
        else:
            self._lauf()

    def mensch_redet(self) -> None:
        """Der Mensch faengt an zu sprechen (das Fenster hat seine Stimme erkannt): laufenden Beitrag sofort abbrechen
        und auf seine Worte warten (hoechstens MENSCH_REDET_MAX_S)."""
        with self._lock:
            self._mensch_redet_bis = self._uhr() + MENSCH_REDET_MAX_S
        self._unterbrechen.set()
        self._wecker.set()

    def mensch_still(self) -> None:
        """Fehlalarm (nichts verstanden): weitermachen."""
        with self._lock:
            self._mensch_redet_bis = 0.0
        self._wecker.set()

    def mensch_sagt(self, text: str) -> dict:
        text = str(text or "").strip()[:MAX_MENSCH_ZEICHEN]
        if not text:
            self.mensch_still()
            return {"ok": False, "error": "Leere Nachricht."}
        if self.beendet:
            return {"ok": False, "error": "Der Call ist schon beendet."}
        niedrig = text.lower()
        fest = _MENSCH_FESTHALTEN.search(text)
        with self._lock:
            self._mensch.append(text)
            self._mensch_redet_bis = 0.0
            if any(w in niedrig for w in AUFLEGEN_WOERTER) and len(niedrig) < 60:
                self._auflegen = True
            elif any(w in niedrig for w in ENDE_WOERTER) and len(niedrig) < 80:
                self._fazit_wunsch = True
        if fest:
            self.festhalten(fest.group("text"), von="Du")
        self._unterbrechen.set()            # wer gerade spricht, hoert auf - der Mensch hat das Wort
        self._wecker.set()
        return {"ok": True, "festgehalten": bool(fest)}

    def festhalten(self, text: str, art: str = "abmachung", von: str = "Du") -> dict:
        text = " ".join(str(text or "").split())[:400].strip(" .")
        if len(text) < 3:
            return {"ok": False, "error": "Was soll ich festhalten?"}
        art = art if art in PROTOKOLL_ARTEN else "abmachung"
        with self._lock:
            if any(p["text"].lower() == text.lower() for p in self.protokoll):
                return {"ok": True, "doppelt": True}
            if len(self.protokoll) >= MAX_PROTOKOLL:
                return {"ok": False, "error": "Das Protokoll ist voll."}
            self._protokoll_nr += 1
            eintrag = {"id": self._protokoll_nr, "art": art, "text": text, "von": str(von or "")[:40],
                       "punkt": self.punkt_nr, "zeit": time.time()}
            self.protokoll.append(eintrag)
        return {"ok": True, "id": eintrag["id"]}

    def protokoll_entfernen(self, pid: int) -> dict:
        with self._lock:
            vorher = len(self.protokoll)
            self.protokoll = [p for p in self.protokoll if p["id"] != int(pid or 0)]
            return {"ok": len(self.protokoll) < vorher}

    def umbenennen(self, gehirn: str, name: str) -> dict:
        t = self.teilnehmer_von(str(gehirn or "").lower())
        if t is None:
            return {"ok": False, "error": "Dieses Gehirn ist nicht im Call."}
        neu = name_pruefen(name) or t.anbieter
        with self._lock:
            if any(x is not t and x.name.lower() == neu.lower() for x in self.teilnehmer):
                return {"ok": False, "error": f"{neu} gibt es schon im Call."}
            alt, t.name = t.name, neu
        if alt != neu:
            self._system(f"{alt} heisst ab jetzt {neu}.")
        return {"ok": True, "name": neu}

    def gehoert(self, nr: int) -> None:
        """Das Fenster meldet: alles bis Beitrag nr ist vorgelesen (oder uebersprungen)."""
        with self._lock:
            self._gehoert_bis = max(self._gehoert_bis, int(nr or 0))
        self._wecker.set()

    def ton_setzen(self, an: bool) -> None:
        self.ton = bool(an) and self.modus == "offen"
        self._wecker.set()

    def fazit_jetzt(self) -> None:
        self._fazit_wunsch = True
        self._unterbrechen.set()
        self._wecker.set()

    def auflegen(self) -> None:
        self._auflegen = True
        self._unterbrechen.set()
        self._wecker.set()

    def zustand(self, seit: int = 0) -> dict:
        self._abgefragt = self._uhr()
        with self._lock:
            still = self.modus == "still"
            beitraege = []
            for b in self.beitraege:
                if b.nr <= seit and b.fertig:
                    continue
                d = asdict(b)
                if still and b.art in ("rede", "unterbrochen"):
                    d["text"] = ""          # still: nur WER spricht, nicht WAS
                beitraege.append(d)
            return {
                "ok": True, "id": self.id, "thema": self.thema, "modus": self.modus, "runde": self.runde,
                "runden": self.runden, "sprecher": self.sprecher, "zustand": self.zustand_text,
                "laeuft": self.laeuft, "beendet": self.beendet, "ton": self.ton, "fazit": self.fazit,
                "dauer": int(time.time() - self.start_zeit), "punkte": list(self.punkte), "punkt_nr": self.punkt_nr,
                "protokoll": [dict(p) for p in self.protokoll],
                "teilnehmer": [{"gehirn": t.gehirn, "name": t.name, "anbieter": t.anbieter, "farbe": t.farbe,
                                "stimme_nr": t.stimme_nr, "ton": t.ton, "zuege": t.zuege, "fehler": t.fehler,
                                "erstes_wort": round(t.erstes_wort, 2)} for t in self.teilnehmer],
                "beitraege": beitraege,
            }

    def teilnehmer_von(self, gehirn: str) -> Teilnehmer | None:
        for t in self.teilnehmer:
            if t.gehirn == gehirn:
                return t
        return None

    def beitrag(self, nr: int) -> Beitrag | None:
        with self._lock:
            for b in self.beitraege:
                if b.nr == nr:
                    return b
        return None

    # -- intern ----------------------------------------------------------------------------------
    def _neu(self, von: str, name: str, text: str, art: str, fertig: bool = True) -> Beitrag:
        with self._lock:
            b = Beitrag(nr=len(self.beitraege) + 1, von=von, name=name, text=text, art=art, fertig=fertig,
                        punkt=self.punkt_nr)
            self.beitraege.append(b)
            return b

    def _system(self, text: str, art: str = "system") -> None:
        self._neu("system", "Call", text, art)

    def _mensch_einarbeiten(self) -> list[str]:
        with self._lock:
            neu, self._mensch = self._mensch, []
        for text in neu:
            self._neu("mensch", "Du", text, "mensch")
        return neu

    def _gehirn(self, t: Teilnehmer, system: str):
        from . import team as T

        fabrik = T._fabrik(self._fabrik, t.gehirn)
        return fabrik(self.config, system, None, None, client=None, provider_name=t.gehirn)

    def _nutzung(self, prov) -> None:
        if self._on_nutzung is None or prov is None:
            return
        try:
            u = getattr(prov, "usage", None)
            if u is not None:
                self._on_nutzung(u)
        except Exception:  # noqa: BLE001
            pass

    def _ungehoert(self) -> int:
        with self._lock:
            return sum(1 for nr in self._reden if nr > self._gehoert_bis)

    def _warte_auf_zuhoerer(self) -> None:
        """Mit Ton: hoechstens EIN Beitrag darf auf Vorrat warten, waehrend einer vorgelesen wird - so gibt es
        keine Pausen zwischen den Sprechern, aber auch kein Durcheinander."""
        if not self.ton:
            return
        frist = self._uhr() + WARTE_TON_S
        while not self._auflegen and self.ton:
            if self._ungehoert() <= 1:
                return
            if self._abgefragt is not None and self._uhr() - self._abgefragt > OHNE_FENSTER_S:
                return                    # kein Fenster offen -> niemand hoert zu
            rest = frist - self._uhr()
            if rest <= 0:
                return
            self._wecker.wait(min(rest, 0.5))
            self._wecker.clear()

    def _warte_auf_mensch(self) -> None:
        """Redet der Mensch gerade (Stimme erkannt, Worte noch unterwegs), wartet der Call auf ihn."""
        while not self._auflegen:
            with self._lock:
                bis = self._mensch_redet_bis
                schon_da = bool(self._mensch)
            if bis <= 0 or schon_da or self._uhr() >= bis:
                return
            self._wecker.wait(0.1)
            self._wecker.clear()

    def _punkt_text(self) -> str:
        if 1 <= self.punkt_nr <= len(self.punkte):
            return self.punkte[self.punkt_nr - 1]
        return ""

    def _zug(self, t: Teilnehmer) -> bool:
        """Ein Beitrag. False = vom Menschen unterbrochen."""
        mensch_dabei = self.modus == "offen"
        system = system_prompt(t, self.teilnehmer, self.thema, self.modus, mensch_dabei, self._punkt_text(),
                               self.punkt_nr, len(self.punkte))
        bisher = verlauf_text(self.beitraege)
        auftrag = (f"Bisheriges Gespraech:\n{bisher}\n\n" if bisher else
                   "Der Call beginnt gerade - du sprichst als Erste(r). Eroeffne kurz und bring einen ersten Gedanken.\n\n")
        auftrag += f"(Runde {self.runde} von {self.runden}.) Du bist dran, {t.name}."
        self._unterbrechen.clear()
        self.sprecher = t.gehirn
        self.zustand_text = f"{t.name} spricht"
        b = self._neu(t.gehirn, t.name, "", "rede", fertig=False)
        roh: list[str] = []
        stand: dict = {"aus": False, "erstes": None}
        start = time.monotonic()
        beginn = self._uhr()

        def live(stueck: str) -> None:
            if stand["aus"]:
                return
            if stand["erstes"] is None:
                stand["erstes"] = time.monotonic() - start
            roh.append(str(stueck or ""))
            with self._lock:
                if not stand["aus"]:
                    b.text = bereinigen("".join(roh), t.name)

        fertig = threading.Event()
        erg: dict = {}

        def arbeit() -> None:
            prov = None
            try:
                prov = self._gehirn(t, system)
                erg["prov"] = prov
                erg["text"] = prov.schnell_schreiben(system, auftrag, on_text=live, max_tokens=MAX_TOKENS_BEITRAG)
            except KeyboardInterrupt:          # abgebrochen (Mensch redet / Frist) - kein Fehler
                erg["abgebrochen"] = True
            except Exception as exc:  # noqa: BLE001 - ein Gehirn darf den Call nicht sprengen
                erg["fehler"] = exc
            finally:
                self._nutzung(prov)
                fertig.set()

        def abbrechen() -> None:
            stand["aus"] = True
            try:
                erg["prov"].cancel_event.set()        # nur das Gehirn DIESES Beitrags
            except Exception:  # noqa: BLE001
                pass

        threading.Thread(target=arbeit, name=f"call-{t.gehirn}", daemon=True).start()
        zu_langsam = ""
        while not fertig.wait(0.05):
            vergangen = self._uhr() - beginn
            if stand["erstes"] is None and vergangen > ERSTES_WORT_MAX_S:
                zu_langsam = "ohne_wort"
                break
            if vergangen > BEITRAG_MAX_S:
                zu_langsam = "zu_lang"
                break
            if self._unterbrechen.is_set() or self._auflegen:
                # Der Mensch redet dazwischen: sofort aufhoeren (nicht auf das Ende der Antwort warten)
                abbrechen()
                with self._lock:
                    b.art = "unterbrochen"
                    b.fertig = True
                self.sprecher = ""
                return False
        if zu_langsam:
            abbrechen()
            if zu_langsam == "ohne_wort" or not "".join(roh).strip():
                t.langsam += 1
                with self._lock:
                    b.art = "fehler"
                    b.fertig = True
                    if t.langsam >= MAX_LANGSAM:
                        t.fehler = "antwortet gerade zu langsam"
                        b.text = f"{t.name} antwortet gerade zu langsam und verl\u00e4sst den Call."
                    else:
                        b.text = f"{t.name} braucht gerade zu lange \u2013 diesmal \u00fcbersprungen."
                self.sprecher = ""
                return True
            erg["text"] = "".join(roh)           # zu lang: am bisherigen Text beenden
        stand["aus"] = True
        if stand["erstes"] is not None:
            t.langsam = 0
            e = float(stand["erstes"])
            t.erstes_wort = e if not t.erstes_wort else 0.6 * t.erstes_wort + 0.4 * e
        exc = erg.get("fehler")
        text = "" if exc is not None else bereinigen(erg.get("text") or "".join(roh), t.name)
        if zu_langsam == "zu_lang" and text and not re.search(r"[.!?\u2026]$", text):
            text += " \u2026"
        if exc is not None:
            logger.info("Gehirne-Call: %s ging nicht: %s", t.gehirn, exc)
            t.fehler = f"{type(exc).__name__}: {exc}"[:200]
        with self._lock:
            if text:
                b.text = text
                t.zuege += 1
                self._reden.append(b.nr)
            else:
                if not t.fehler:
                    t.fehler = "keine Antwort (Guthaben/Limit oder nicht erreichbar)"
                b.art = "fehler"
                b.text = f"{t.name} ist aus dem Call gefallen ({t.fehler})."
            b.fertig = True
        if text:
            for m in _GEHIRN_FESTHALTEN.finditer(text):
                self.festhalten(m.group("text"), von=t.name)
        self.sprecher = ""
        return True

    def _reihenfolge(self, erster: Teilnehmer | None) -> list[Teilnehmer]:
        dabei = [t for t in self.teilnehmer if t.dabei]
        if erster is not None and erster in dabei:
            dabei.remove(erster)
            dabei.insert(0, erster)
        return dabei

    def _schnellster(self, kandidaten: list[Teilnehmer]) -> Teilnehmer | None:
        gemessen = [t for t in kandidaten if t.dabei and t.erstes_wort > 0]
        return min(gemessen, key=lambda t: t.erstes_wort) if gemessen else None

    def _runde_reden(self, erster: Teilnehmer | None = None) -> None:
        reihe = self._reihenfolge(erster)
        i = 0
        while i < len(reihe):
            if self._auflegen or self._fazit_wunsch:
                return
            self._warte_auf_zuhoerer()
            self._warte_auf_mensch()
            if self._auflegen:
                return
            neu = self._mensch_einarbeiten()
            if neu:
                # der Mensch hat dazwischengeredet: angesprochenes Gehirn zieht vor, sonst das schnellste
                rest = reihe[i:]
                ziel = angesprochen(neu[-1], rest) or self._schnellster(rest)
                if ziel is not None:
                    reihe.remove(ziel)
                    reihe.insert(i, ziel)
                if self._fazit_wunsch or self._auflegen:
                    return
            t = reihe[i]
            if t.dabei and not self._zug(t) and t not in reihe[i + 1:]:
                reihe.append(t)        # unterbrochen: kommt in dieser Runde noch einmal dran (z.B. wenn angesprochen)
            i += 1
        self._warte_auf_mensch()

    def _punkt_abschliessen(self, punkt: str) -> None:
        """Nach einem Tagesordnungspunkt: Moderatorin schreibt Ergebnis, Abmachungen, Aufgaben, offene Fragen."""
        moderator = next((t for t in self.teilnehmer if t.dabei), None)
        if moderator is None:
            return
        reden = [b for b in self.beitraege if b.punkt == self.punkt_nr and b.art in ("rede", "mensch")]
        if not reden:
            return
        self.zustand_text = f"{moderator.name} schreibt das Protokoll"
        system = ("Du fuehrst das Protokoll eines Calls mehrerer KI-Gehirne. Antworte NUR mit JSON: "
                  '{"ergebnis": "ein Satz", "abmachungen": ["..."], "aufgaben": ["wer macht was"], '
                  '"offen": ["offene Frage"]}. Deutsch, knapp, nichts erfinden - nur was gesagt wurde.')
        prov = None
        text = ""
        try:
            prov = self._gehirn(moderator, system)
            text = prov.schnell_schreiben(system, f"Tagesordnungspunkt: {punkt}\n\nGespraech dazu:\n"
                                                  f"{verlauf_text(reden)}", max_tokens=MAX_TOKENS_PUNKT) or ""
        except Exception as exc:  # noqa: BLE001
            logger.info("Gehirne-Call: Protokoll ging nicht: %s", exc)
        finally:
            self._nutzung(prov)
        d = _json_aus(text)
        if d is None:
            if text.strip():
                self.festhalten(f"{punkt}: {text.strip()[:300]}", art="ergebnis", von=moderator.name)
            return
        if str(d.get("ergebnis") or "").strip():
            self.festhalten(f"{punkt}: {d['ergebnis']}", art="ergebnis", von=moderator.name)
        for art, schluessel in (("abmachung", "abmachungen"), ("aufgabe", "aufgaben"), ("offen", "offen")):
            for x in (d.get(schluessel) or [])[:8]:
                if isinstance(x, str) and x.strip():
                    self.festhalten(x, art=art, von=moderator.name)

    def _fazit_schreiben(self) -> None:
        if not any(b.art == "rede" for b in self.beitraege):
            return
        moderator = next((t for t in self.teilnehmer if t.dabei), None)
        if moderator is None:
            return
        self.zustand_text = f"{moderator.name} schreibt das Fazit"
        self.sprecher = moderator.gehirn
        system = (f"Du bist {moderator.name} und hast einen Call mehrerer KI-Gehirne moderiert. Thema: {self.thema}\n"
                  "Schreib das Ergebnis fuer den Menschen auf Deutsch: 1) worauf ihr euch geeinigt habt, "
                  "2) wo ihr unterschiedlicher Meinung wart (wer was meinte), 3) eine klare Empfehlung bzw. die "
                  "naechsten Schritte. Knapp, hoechstens 220 Woerter, Markdown erlaubt.")
        protokoll = self.protokoll_text()
        prov = None
        try:
            prov = self._gehirn(moderator, system)
            text = prov.schnell_schreiben(system, f"Das Gespraech:\n{verlauf_text(self.beitraege)}"
                                                  + (f"\n\nProtokoll:\n{protokoll}" if protokoll else ""),
                                          max_tokens=MAX_TOKENS_FAZIT)
        except Exception as exc:  # noqa: BLE001
            logger.info("Gehirne-Call: Fazit ging nicht: %s", exc)
            text = ""
        finally:
            self._nutzung(prov)
        self.sprecher = ""
        if not (text or "").strip():
            text = "Ein Fazit war nicht moeglich - das ganze Gespraech steht in der Mitschrift."
        self.fazit = text.strip()
        self._neu(moderator.gehirn, moderator.name, self.fazit, "fazit")

    def _runden_fuer_punkt(self) -> None:
        while self.runde < self.runden and not (self._auflegen or self._fazit_wunsch):
            if not any(t.dabei for t in self.teilnehmer):
                return
            self.runde += 1
            self._runde_reden()

    def _lauf(self) -> None:
        try:
            namen = ", ".join(t.name for t in self.teilnehmer)
            self._system(f"Call gestartet mit {namen}. Thema: {self.thema}"
                         + (f" - Tagesordnung: {len(self.punkte)} Punkte" if self.punkte else ""))
            if self.punkte:
                for i, punkt in enumerate(self.punkte, 1):
                    if self._auflegen or self._fazit_wunsch or not any(t.dabei for t in self.teilnehmer):
                        break
                    self.punkt_nr = i
                    self.runde = 0
                    self._system(f"Punkt {i} von {len(self.punkte)}: {punkt}")
                    self._runden_fuer_punkt()
                    if not self._auflegen:
                        self._punkt_abschliessen(punkt)
            else:
                self._runden_fuer_punkt()
            while not (self._auflegen or self._fazit_wunsch or self.modus == "still"
                       or not any(t.dabei for t in self.teilnehmer)):
                # offen: die Gehirne warten still, bis der Mensch wieder etwas sagt
                self.zustand_text = "wartet auf dich"
                self.sprecher = ""
                while not (self._mensch or self._auflegen or self._fazit_wunsch):
                    self._wecker.wait(1.0)
                    self._wecker.clear()
                if self._auflegen or self._fazit_wunsch:
                    self._mensch_einarbeiten()
                    break
                with self._lock:
                    letzter = self._mensch[-1] if self._mensch else ""
                self.runden += 1          # eine Antwort-Runde auf den Menschen
                self.runde += 1
                dabei = [t for t in self.teilnehmer if t.dabei]
                self._runde_reden(erster=angesprochen(letzter, dabei) or self._schnellster(dabei))
            if not any(t.dabei for t in self.teilnehmer):
                self._system("Alle Gehirne sind ausgefallen - der Call endet.", art="fehler")
            elif not self._auflegen or self._fazit_wunsch:
                self._fazit_schreiben()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Gehirne-Call abgebrochen: %s", exc)
            self._system(f"Der Call ist abgebrochen: {exc}", art="fehler")
        finally:
            self.laeuft = False
            self.beendet = True
            self.sprecher = ""
            self.zustand_text = "beendet"
            self._speichern()
            if self._on_ende is not None:
                try:
                    self._on_ende(self)
                except Exception:  # noqa: BLE001
                    pass

    def _speichern(self) -> None:
        if self._ablage is None:
            return
        try:
            self._ablage.mkdir(parents=True, exist_ok=True)
            daten = {"id": self.id, "thema": self.thema, "modus": self.modus, "start": self.start_zeit,
                     "teilnehmer": [t.name for t in self.teilnehmer], "punkte": self.punkte, "fazit": self.fazit,
                     "protokoll": self.protokoll, "beitraege": [asdict(b) for b in self.beitraege]}
            (self._ablage / f"{time.strftime('%Y%m%d-%H%M%S')}-{self.id}.json").write_text(
                json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")
            alte = sorted(self._ablage.glob("*.json"))
            for p in alte[:-MAX_GESPEICHERT]:
                p.unlink(missing_ok=True)
        except OSError:
            logger.debug("Gehirne-Call: speichern ging nicht", exc_info=True)

    def protokoll_text(self) -> str:
        titel = {"abmachung": "Abmachung", "ergebnis": "Ergebnis", "aufgabe": "Aufgabe", "offen": "Offen"}
        return "\n".join(f"- {titel.get(p['art'], p['art'])}: {p['text']}" + (f" ({p['von']})" if p.get("von") else "")
                         for p in self.protokoll)

    def mitschrift(self) -> str:
        """Das ganze Gespraech als Text (fuer Werkzeug und Chat-Gedaechtnis)."""
        teile = [f"Gehirne-Call: {self.thema}"]
        teile.append(verlauf_text(self.beitraege, grenze=60_000))
        if self.protokoll:
            teile.append("\nProtokoll:\n" + self.protokoll_text())
        if self.fazit:
            teile.append(f"\nFazit:\n{self.fazit}")
        return "\n".join(teile)


# -- Verwaltung: hoechstens ein laufender Call --------------------------------------------------------

class CallZentrale:
    """Haelt den aktuellen Call (einer zur Zeit) - fuer Server-Routen und Werkzeug.

    hoeren_fn(pcm16_16k) -> Text: Spracherkennung fuers Dazwischenreden (vom Server gesetzt).
    vorwaermen_fn(): Stimme und Spracherkennung laden, bevor es losgeht (kurze Reaktionszeit)."""

    def __init__(self, config_fn: Callable, root: Path | None = None, fabrik: Callable | None = None,
                 on_nutzung: Callable | None = None, hoeren_fn: Callable | None = None,
                 vorwaermen_fn: Callable | None = None, tempo_quelle: Callable | None = None):
        self._config_fn = config_fn
        self._root = Path(root) if root else None
        self._fabrik = fabrik
        self._on_nutzung = on_nutzung
        self.hoeren_fn = hoeren_fn
        self.vorwaermen_fn = vorwaermen_fn
        self._tempo_quelle = tempo_quelle
        self.aktuell: GehirneCall | None = None
        self._lock = threading.Lock()

    def ablage(self) -> Path | None:
        return (self._root / "data" / "gehirne_calls") if self._root else None

    def gehirne(self) -> list[dict]:
        from . import team as T

        try:
            namen = T.verfuegbare_gehirne(self._config_fn())
        except Exception:  # noqa: BLE001
            namen = []
        return [{"gehirn": n, "name": T.gehirn_label(n)} for n in namen]

    def _tempo(self, gehirn: str) -> float:
        if self._tempo_quelle is not None:
            return float(self._tempo_quelle(gehirn) or 0.0)
        try:
            from .gehirnwahl import gesundheit_fuer

            return float(gesundheit_fuer(self._root).stand(gehirn).erstes_wort or 0.0)
        except Exception:  # noqa: BLE001
            return 0.0

    def starten(self, thema: str, gehirne: list[str] | None = None, modus: str = "offen",
                runden: int = STANDARD_RUNDEN, ton: bool = True, im_thread: bool = True,
                namen: dict | None = None, punkte: list[str] | None = None) -> dict:
        with self._lock:
            if self.aktuell is not None and self.aktuell.laeuft:
                return {"ok": False, "error": "Es laeuft schon ein Call - leg erst auf.", "id": self.aktuell.id}
            config = self._config_fn()
            if not gehirne:
                gehirne = [g["gehirn"] for g in self.gehirne()]
            call = GehirneCall(config, thema, list(gehirne), modus=modus, runden=runden, fabrik=self._fabrik,
                               ton=ton, on_nutzung=self._on_nutzung, ablage=self.ablage(), namen=namen,
                               punkte=punkte, tempo_quelle=self._tempo)
            if len(call.teilnehmer) < 2:
                return {"ok": False, "error": "Fuer einen Call braucht es mindestens zwei Gehirne. Hinterlege "
                                              "einen zweiten Schluessel (z.B. Gemini oder Groq sind kostenlos "
                                              "zu haben) oder starte ein lokales Modell."}
            self.aktuell = call
        self.vorbereiten()
        call.starten(im_thread=im_thread)
        return {"ok": True, "id": call.id, "teilnehmer": [t.name for t in call.teilnehmer]}

    def vorbereiten(self) -> None:
        if self.vorwaermen_fn is not None:
            try:
                self.vorwaermen_fn()
            except Exception:  # noqa: BLE001 - nur Tempo
                pass

    def call(self, call_id: str = "") -> GehirneCall | None:
        c = self.aktuell
        if c is None:
            return None
        if call_id and c.id != call_id:
            return None
        return c

    def zustand(self, seit: int = 0) -> dict:
        c = self.aktuell
        if c is None:
            z = {"ok": True, "id": ""}
        else:
            z = c.zustand(seit)
        z["gehirne"] = self.gehirne()
        z["nova_stimmen"] = nova_stimmen()
        z["hoeren"] = self.hoeren_fn is not None
        return z

    def hoeren(self, c: GehirneCall, wav_b64: str) -> dict:
        """Dazwischenreden: Aufnahme aus dem Fenster (WAV, base64) -> Text -> in den Call."""
        import base64

        if self.hoeren_fn is None:
            c.mensch_still()
            return {"ok": False, "error": "Spracherkennung ist hier nicht verfuegbar."}
        try:
            daten = base64.b64decode(str(wav_b64 or ""), validate=False)
        except ValueError:
            daten = b""
        if not daten or len(daten) > MAX_WAV_BYTES:
            c.mensch_still()
            return {"ok": False, "error": "Die Aufnahme war leer oder zu lang."}
        try:
            pcm = wav_zu_pcm16(daten)
            text = str(self.hoeren_fn(pcm) or "").strip()
        except Exception as exc:  # noqa: BLE001
            c.mensch_still()
            return {"ok": False, "error": f"Spracherkennung ging nicht: {exc}"[:300]}
        if not text:
            c.mensch_still()
            return {"ok": True, "text": ""}
        r = c.mensch_sagt(text)
        r["text"] = text
        return r

    def aktion(self, body: dict) -> dict:
        body = body or {}
        was = str(body.get("aktion") or "")
        if was == "starten":
            try:
                runden = int(body.get("runden") or STANDARD_RUNDEN)
            except (TypeError, ValueError):
                runden = STANDARD_RUNDEN
            gehirne = body.get("gehirne")
            namen = body.get("namen") if isinstance(body.get("namen"), dict) else None
            punkte = body.get("punkte")
            if isinstance(punkte, str):
                punkte = [z for z in punkte.splitlines() if z.strip()]
            return self.starten(str(body.get("thema") or ""), gehirne if isinstance(gehirne, list) else None,
                                str(body.get("modus") or "offen"), runden, bool(body.get("ton", True)),
                                namen=namen, punkte=punkte if isinstance(punkte, list) else None)
        if was == "vorbereiten":
            self.vorbereiten()
            return {"ok": True}
        c = self.call(str(body.get("id") or ""))
        if c is None:
            return {"ok": False, "error": "Kein laufender Call."}
        if was == "sagen":
            return c.mensch_sagt(str(body.get("text") or ""))
        if was == "redet":
            c.mensch_redet()
            return {"ok": True}
        if was == "still":
            c.mensch_still()
            return {"ok": True}
        if was == "hoeren":
            return self.hoeren(c, str(body.get("wav") or ""))
        if was == "gehoert":
            try:
                c.gehoert(int(body.get("nr") or 0))
            except (TypeError, ValueError):
                pass
            return {"ok": True}
        if was == "ton":
            c.ton_setzen(bool(body.get("an")))
            return {"ok": True}
        if was == "festhalten":
            return c.festhalten(str(body.get("text") or ""), str(body.get("art") or "abmachung"), von="Du")
        if was == "protokoll_weg":
            try:
                return c.protokoll_entfernen(int(body.get("pid") or 0))
            except (TypeError, ValueError):
                return {"ok": False}
        if was == "umbenennen":
            return c.umbenennen(str(body.get("gehirn") or ""), str(body.get("name") or ""))
        if was == "fazit":
            c.fazit_jetzt()
            return {"ok": True}
        if was == "auflegen":
            c.auflegen()
            return {"ok": True}
        return {"ok": False, "error": f"Unbekannte Aktion: {was}"}

    def warten(self, call_id: str = "", timeout: float = 600.0) -> GehirneCall | None:
        c = self.call(call_id)
        if c is None:
            return None
        t = c._thread
        if t is not None:
            t.join(timeout)
        return c


def nova_stimmen() -> list[dict]:
    """Novas eigene Stimmen (fuer die Stimmwahl je Gehirn) - nur die heruntergeladenen sind waehlbar."""
    try:
        from . import nova_stimme

        return [{"id": k, "titel": v.get("titel", k), "da": bool(nova_stimme.stimme_da(k))}
                for k, v in nova_stimme.STIMMEN.items()]
    except Exception:  # noqa: BLE001
        return []


def wav_zu_pcm16(daten: bytes) -> bytes:
    """WAV (aus dem Call-Fenster, meist schon 16 kHz mono) -> PCM16 mono 16 kHz fuer die Spracherkennung."""
    from . import nova_stimme

    pcm, rate = nova_stimme.wav_lesen(daten)
    return nova_stimme.umrechnen(pcm, rate, 16000)


def ton_wav(call: GehirneCall, nr: int, motor=None, text: str = "", stimme: str = "",
            ton: float | None = None) -> bytes | None:
    """Ein Satz (text) oder der ganze Beitrag nr als WAV in Novas eigener Stimme. None = nicht bereit -> das
    Fenster nimmt dann die Windows-Stimmen.
    - text: nur dieser Satz (muss im Beitrag stehen) - so spricht das Fenster schon den ersten Satz, waehrend das
      Gehirn noch schreibt (kurze Reaktionszeit).
    - stimme: eine von Novas Stimmen (sonst die eingestellte). Nur EIN Stimm-Motor laeuft gleichzeitig; ein
      Wechsel kostet 1-2 s - das Fenster holt den naechsten Satz darum schon im Voraus.
    - ton: Stimmlage (0,6-1,5). Ohne Zusatzrechnung ueber die Abspielrate; das Fenster gleicht das Tempo aus."""
    b = call.beitrag(nr)
    if b is None or b.art not in ("rede", "fazit") or not b.text.strip():
        return None
    if call.modus == "still" and b.art == "rede":
        return None
    t = call.teilnehmer_von(b.von)
    if t is None:
        return None
    satz = " ".join(str(text or "").split())
    if satz:
        if satz not in " ".join(b.text.split()) or len(satz) > 1500:
            return None                    # nur Text, der wirklich im Beitrag steht
    elif not b.fertig:
        return None
    if motor is None:
        from . import nova_stimme as motor   # noqa: N812
    try:
        lage = t.ton if ton is None else max(0.6, min(1.5, float(ton)))
        voice = getattr(call.config, "voice", None)
        art = motor.motor_art(getattr(voice, "stimme_motor", "") or "eigen")
        wahl = str(stimme or "").strip().lower()
        if wahl and wahl in getattr(motor, "STIMMEN", {}) and motor.bereit(wahl, art):
            name = wahl
        else:
            name = motor.stimm_name(getattr(voice, "stimme_name", "") or "")
            if not motor.bereit(name, art):
                return None
        sprechen = satz or (b.text if b.art == "rede" else re.sub(r"[#*_`>|]+", " ", b.text)[:1500])
        pcm, rate = motor.wav_lesen(motor.sprechen_wav(sprechen, name, 1.0, art=art))
        return motor.wav_bauen(pcm, max(8000, int(rate * lage)))
    except Exception as exc:  # noqa: BLE001
        logger.info("Gehirne-Call: Stimme ging nicht: %s", exc)
        return None


def zuletzt(root: Path, anzahl: int = 5) -> list[dict]:
    """Die letzten beendeten Calls (fuer Chat-Gedaechtnis / Werkzeug)."""
    ordner = Path(root) / "data" / "gehirne_calls"
    aus = []
    try:
        for p in sorted(ordner.glob("*.json"), reverse=True)[:anzahl]:
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            aus.append({"thema": d.get("thema", ""), "fazit": d.get("fazit", ""), "start": d.get("start", 0),
                        "teilnehmer": d.get("teilnehmer", []), "protokoll": d.get("protokoll", [])})
    except OSError:
        pass
    return aus


PROBE_TEXT = "Hallo, so klinge ich im Call."


def probe_wav(config, stimme: str = "", ton: float | None = None, motor=None) -> bytes | None:
    """Probe hoeren (Stimmwahl je Gehirn): ein FESTER Satz in Novas Stimme und der gewaehlten Lage."""
    if motor is None:
        from . import nova_stimme as motor   # noqa: N812
    try:
        voice = getattr(config, "voice", None)
        art = motor.motor_art(getattr(voice, "stimme_motor", "") or "eigen")
        wahl = str(stimme or "").strip().lower()
        name = wahl if wahl in getattr(motor, "STIMMEN", {}) else motor.stimm_name(getattr(voice, "stimme_name", "")
                                                                                   or "")
        if not motor.bereit(name, art):
            return None
        lage = 1.0 if ton is None else max(0.6, min(1.5, float(ton)))
        pcm, rate = motor.wav_lesen(motor.sprechen_wav(PROBE_TEXT, name, 1.0, art=art))
        return motor.wav_bauen(pcm, max(8000, int(rate * lage)))
    except Exception as exc:  # noqa: BLE001
        logger.info("Gehirne-Call: Probe ging nicht: %s", exc)
        return None
