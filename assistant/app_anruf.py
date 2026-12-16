"""App-Anruf: Nova ruft ihren Menschen in der Nova-Handy-App an - wie ein WhatsApp-Anruf, ohne
Telefonanbieter und ohne Kosten. Vertrag mit der App: docs/APP-ANRUF.md (Namen und Felder dort nie aendern).

Ablauf (das Handy baut jede Verbindung selbst auf, Nova antwortet nur):

    Nova   klingeln(grund, text)               Status "klingelt" (hoechstens 45 s, danach "verpasst")
    Handy  GET /api/app-anruf?warte=25         {"anruf": {...}}, sobald es klingelt (Long-Poll) - oder das
                                               Feld "anruf" in GET /api/geraet/auftrag
    Handy  POST annehmen {aid}                 Begruessung mit dem Anlass, Status "verbunden"
    Handy  POST sagen {aid, text}              Nummer z der Aeusserung - Nova antwortet sofort im Hintergrund
    Handy  GET /api/app-anruf/antwort          die Saetze der Antwort auf z, Satz fuer Satz (Long-Poll)
    Handy  POST auflegen {aid}  /  "Tschuess"  Status "beendet"

Spracherkennung und Vorlesen macht das Handy selbst - hier gibt es nur Text. Dieses Modul kennt das Gehirn
nicht: die Antwort kommt von einer uebergebenen Funktion antworten(text, z, satz), die in einem eigenen Faden
laeuft (der Controller schickt den Text durch Novas normales Gehirn, assistant/app/controller_app_anruf.py).
satz("...") gibt einen fertigen Satz in den Anruf, satz.frage("Darf ich ...?") stellt eine Rueckfrage im
Gespraech und wartet auf die naechste Aeusserung ("ja"/"nein").

Schnell wie ein Telefonat: Auf eine Aeusserung kommt sofort ein kurzer Fuellsatz ("Moment.", nicht jedes Mal),
und jeder Satz der Antwort ist abholbar, sobald er fertig ist (SatzTeiler).
"""
from __future__ import annotations

import math
import re
import threading
import time
import uuid
from collections import deque
from typing import Callable

from .logging_setup import get_logger

logger = get_logger()

KLINGELN_S = 45.0            # so lange klingelt es, danach "verpasst" (Anlass landet im Chat)
WARTE_KLINGELN_MAX = 25.0    # GET /api/app-anruf?warte=... (Long-Poll)
WARTE_ANTWORT_MAX = 20.0     # GET /api/app-anruf/antwort?...&warte=... (Long-Poll)
TEST_VERZOEGERUNG_S = 3.0    # Testanruf aus den Einstellungen: klingelt nach 3 s
FRAGE_TIMEOUT_S = 60.0       # so lange wartet eine Rueckfrage im Gespraech auf "ja"/"nein"
STILLE_S = 300.0             # verbunden, aber 5 Minuten kein Lebenszeichen vom Handy -> beendet
HANDY_FRISCH_S = 75.0        # so lange nach dem letzten Abruf gilt die App als erreichbar
MAX_TEXT = 2000              # Laenge einer Aeusserung
MAX_ZEICHEN_ANTWORT = 1500   # laengere Antworten: der Rest steht nur im Chat
MAX_SAETZE = 60

KLINGELT = "klingelt"
VERBUNDEN = "verbunden"
BEENDET = "beendet"
VERPASST = "verpasst"
ABGELEHNT = "abgelehnt"
_ENDE = (BEENDET, VERPASST, ABGELEHNT)

GRUND_NOVA = "nova"                       # Nova ruft von sich aus an (Werkzeug 'anrufen')
TEST_GRUND = "Testanruf"
TEST_TEXT = "Das ist ein Testanruf. Sag einfach etwas, ich antworte dir."

# Fuellsaetze, damit es am Telefon nie still ist, waehrend Nova nachdenkt - reihum, nicht jedes Mal.
FUELLER = ("Moment.", "Einen Augenblick.", None, "Sekunde.", "Moment, bitte.", None)
NICHT_VERSTANDEN = "Das habe ich nicht verstanden. Sag es bitte nochmal."
TSCHUESS_ANTWORT = "Alles klar. Bis dann!"
NACH_FRAGE = "Alles klar."
ERLEDIGT = "Erledigt."
REST_IN_APP = "Den Rest findest du in der App."
FEHLER_SATZ = "Da ist gerade etwas schiefgegangen. Schau bitte in die App."
KEIN_GEHIRN = "Ich kann gerade nicht antworten. Schreib mir bitte in der App."

_UNBEKANNT = "Unbekannter Anruf."
_VORBEI = "Der Anruf ist schon beendet."
_BESETZT = "Es l\u00e4uft schon ein Anruf."

# Verabschiedung am Satzende ("Danke, tschuess", "Tschuess Nova", "Ok, das war's") - nicht mitten im Auftrag
# ("Mach das bis dann fertig" legt nicht auf). "Servus" fehlt bewusst: damit wird auch begruesst.
_TSCHUESS = re.compile(
    r"(?i)\b(tsch(ue|\u00fc)ss?|tschau|ciao|auf wiederseh(e)?n|auf wiederh(oe|\u00f6)ren|bis dann|bis bald|"
    r"bis sp(ae|\u00e4)ter|bis morgen|gute nacht|ich leg(e)? (jetzt )?auf|leg auf|das war['\u2019]?s|das war es)"
    r"(\W+(nova|danke|dir|euch|auch|ok|okay))?\W*$")
_NUR_ENDE = re.compile(r"(?i)^\W*((den )?(anruf|gespr(ae|\u00e4)ch) )?(beenden|auflegen|ende)\W*$")


def ist_tschuess(text: str) -> bool:
    """Will der Mensch auflegen? Nur kurze Aeusserungen, die mit einer Verabschiedung enden."""
    t = (text or "").strip()
    if not t or len(t.split()) > 6:
        return False
    return bool(_TSCHUESS.search(t) or _NUR_ENDE.match(t))


# Rueckfragen im Anruf ("Darf ich ...? Sag ja oder nein."): Ein Nein darf NIE als Ja durchgehen. Jede Verneinung
# irgendwo in der Antwort ("Sicher nicht", "Mach das bloss nicht", "Okay, nein, lieber nicht") heisst nein. Ja nur
# bei einem klaren Ja ohne Verneinung; Rueckfragen, Vorbehalte und alles andere sind unklar.
# (Texte werden vorher klein geschrieben und Umlaute als ae/oe/ue/ss geschrieben, siehe _jn_normal.)
_JN_NEIN = re.compile(
    r"\b(nein|ne+|n(oe)+|n(ae)+h?|nich|nicht\w*|kein\w*|nie|niemals|nimmer|jein|"
    r"stop\w*|abbrech\w*|abbruch|abgebrochen|storn\w*|ablehn\w*|abgelehnt|verbiet\w*|verboten|untersag\w*|"
    r"vergiss\w*|lass (es|das|mal|lieber|bleiben|sein|gut)|lassen wir|bleiben lassen|sein lassen|"
    r"warte|wart|abwarten|"
    r"no|nope|not|never|dont|don't|do not|cancel\w*|abort\w*|wait)\b")
_JN_UNKLAR = re.compile(
    r"\?|\b(was|wie|wieso|warum|weshalb|wer|wo|welche\w*|bist du|ist das|vielleicht|eventuell|evtl|"
    r"moeglicherweise|spaeter|aber|egal|weiss|wenn|falls|oder|moment)\b")
_JN_JA = re.compile(
    r"\b(ja+|jawohl|jo+|joa|jup|jep|jap|yes|yeah|yep|yup|sure|"
    r"klar|klaro|okay|ok|oke|okey|okidoki|gerne?|mach|mache|machs|mach's|tu (das|es)|tus|leg los|los|"
    r"einverstanden|genau|sicher|natuerlich|selbstverstaendlich|freilich|logo|passt|in ordnung|richtig|korrekt|"
    r"absolut|unbedingt|auf jeden fall|darfst du|du darfst|erlaubt|erlaube|bestaetig\w*|zustimm\w*|"
    r"go|go ahead|do it)\b")


def _jn_normal(text) -> str:
    t = str(text or "").lower()
    for alt, neu in (("\u00e4", "ae"), ("\u00f6", "oe"), ("\u00fc", "ue"), ("\u00df", "ss"),
                     ("\u2019", "'"), ("\u2018", "'"), ("\u00b4", "'"), ("`", "'")):
        t = t.replace(alt, neu)
    return re.sub(r"\s+", " ", t).strip()


def ja_oder_nein(text) -> bool | None:
    """Antwort auf eine Rueckfrage im Anruf: True = klares Ja, False = Nein (jede Verneinung gewinnt),
    None = unklar oder leer (dann einmal nachfragen bzw. als Nein werten)."""
    t = _jn_normal(text)
    if not t:
        return None
    if _JN_NEIN.search(t):
        return False
    if _JN_UNKLAR.search(t):
        return None
    return True if _JN_JA.search(t) else None


def _kurz(text, grenze: int) -> str:
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    return t if len(t) <= grenze else t[: grenze - 1].rstrip() + "\u2026"


def _sekunden(wert, hoechstens: float) -> float:
    try:
        w = float(wert)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(w):
        return hoechstens if w > 0 else 0.0
    return max(0.0, min(w, hoechstens))


# ----------------------------------------------------------------------------- Saetze
_CODE_BILDSCHIRM = "Den Code siehst du auf dem Bildschirm."


def _sprechbar(satz) -> str:
    s = re.sub(r"\s+", " ", str(satz or "")).strip()
    if not s or not re.search(r"\w", s):
        return ""
    s = s.replace(_CODE_BILDSCHIRM, "Den Code findest du in der App.")
    return _kurz(s, 400)


class SatzTeiler:
    """Schneidet den wachsenden Antwort-Strom in fertige, vorlesbare Saetze.

    Nutzt den Satz-Schneider des Sprachmodus (live.SentenceSplitter): er kennt Abkuerzungen ("z.B.", "Dr.",
    "usw."), Ordnungszahlen und Daten ("am 3. Mai", "15.12.2026"), laesst Markdown weg und liest keinen Code
    vor. Der erste Satz kommt sofort, spaetere werden zu etwas laengeren Stuecken zusammengefasst (weniger
    Pausen beim Vorlesen). Werkzeug-Zeilen im Strom werden entfernt; was davor kam, wird sofort ausgegeben."""

    def __init__(self) -> None:
        from .live import SentenceSplitter

        self._teiler = SentenceSplitter()

    def feed(self, text: str) -> list[str]:
        from .live import split_tool_lines

        text, werkzeug = split_tool_lines(str(text or ""))
        saetze = self._teiler.feed(text) if text else []
        if werkzeug:
            saetze += self._teiler.flush()
        return self._sauber(saetze)

    def werkzeug(self) -> list[str]:
        """Gleich laeuft ein Werkzeug: alles bisher Gesagte jetzt ausgeben (nicht bis nach dem Werkzeug warten)."""
        return self._sauber(self._teiler.flush())

    def flush(self) -> list[str]:
        """Ende der Antwort: den Rest ausgeben."""
        return self._sauber(self._teiler.flush())

    @staticmethod
    def _sauber(saetze: list[str]) -> list[str]:
        return [s for s in (_sprechbar(x) for x in saetze) if s]


def saetze_aus(text: str) -> list[str]:
    """Ganzer Text -> vorlesbare Saetze (z.B. der Anlass in der Begruessung)."""
    teiler = SatzTeiler()
    return teiler.feed(text) + teiler.flush()


def standard_begruessung(grund: str, text: str, name: str = "Nova") -> list[str]:
    saetze = [f"Hallo, hier ist {name or 'Nova'}."]
    anlass = saetze_aus(text) if (text or "").strip() else []
    return saetze + (anlass or ["Was kann ich f\u00fcr dich tun?"])


# ----------------------------------------------------------------------------- Anruf
class _Anruf:
    """Ein Anruf (nur innerhalb von AppAnrufDienst und unter dessen Sperre benutzt)."""

    def __init__(self, aid: str, grund: str, text: str, seit: float, ab: float):
        self.aid = aid
        self.grund = grund
        self.text = text
        self.seit = seit                 # Wanduhr: ab wann es klingelt (fuer die App)
        self.ab = ab                     # monotone Uhr: ab wann es klingelt (Testanruf: 3 s spaeter)
        self.status = KLINGELT
        self.gemeldet = False            # Klingeln schon gemeldet (Long-Polls geweckt)?
        self.z = 0                       # Nummer der letzten Aeusserung (0 = Begruessung)
        self.antworten: dict[int, dict] = {}   # z -> {"saetze": [...], "fertig": bool}
        self.ausgabe_z: int | None = None      # hierhin gehen die Saetze der laufenden Antwort
        self.frage: dict | None = None         # wartende Rueckfrage {"antwort": None | str, "text", "gestellt"}
        self.warteschlange: deque = deque()    # (text, z), die noch beantwortet werden
        self.arbeitet = False
        self.aktiv = ab                  # letztes Lebenszeichen
        self.zeichen = 0                 # gesprochene Zeichen der laufenden Antwort
        self.gesagt = 0                  # Saetze der laufenden Antwort (ohne Fuellsaetze)
        self.rest_gesagt = False

    def info(self) -> dict:
        return {"aid": self.aid, "status": self.status, "grund": self.grund, "text": self.text, "seit": self.seit}


class _Sprecher:
    """Das 'satz' fuer antworten(text, z, satz): satz("...") gibt einen fertigen Satz in den Anruf
    (False = kam nicht mehr an, z.B. aufgelegt). Dazu aid, z, anlass, verbunden() und frage()."""

    def __init__(self, dienst: "AppAnrufDienst", anruf: _Anruf, z: int):
        self._dienst = dienst
        self._anruf = anruf
        self.aid = anruf.aid
        self.z = z
        self.grund = anruf.grund
        self.anlass = anruf.text

    def __call__(self, satz: str) -> bool:
        return self._dienst._satz(self._anruf, satz)

    def verbunden(self) -> bool:
        return self._anruf.status == VERBUNDEN

    def frage(self, text: str, timeout: float = FRAGE_TIMEOUT_S) -> str | None:
        """Rueckfrage im Gespraech: Antwort-Text, "" = keine Antwort (Zeit um), None = Anruf vorbei."""
        return self._dienst._frage(self._anruf, text, timeout)


def _faden_starten(ziel: Callable[[], None], name: str) -> None:
    threading.Thread(target=ziel, name=name, daemon=True).start()


class AppAnrufDienst:
    """Zustandsautomat fuer genau einen Anruf zur Zeit (thread-sicher).

    Zustaende: klingelt -> verbunden -> beendet; klingelt -> verpasst (nach 45 s) | abgelehnt.
    Fuer Tests austauschbar: uhr (monoton), wand (Wanduhr fuer "seit"), warten(bedingung, sekunden) (statt
    Condition.wait), faden(ziel, name) (statt eines echten Fadens), waechter=False (kein Hintergrund-Faden,
    der das Klingeln beendet - dann pruefen() selbst aufrufen), fueller(z) -> Satz | None."""

    _EINRICHTBAR = ("antworten", "on_verpasst", "on_ende", "on_klingeln", "begruessung", "wecker", "besitzer")

    def __init__(self, antworten: Callable | None = None, on_verpasst: Callable | None = None,
                 on_ende: Callable | None = None, on_klingeln: Callable | None = None,
                 begruessung: Callable | None = None, wecker: Callable | None = None,
                 uhr: Callable[[], float] = time.monotonic, wand: Callable[[], float] = time.time,
                 warten: Callable | None = None, faden: Callable | None = None, waechter: bool = True,
                 klingeln_s: float = KLINGELN_S, fueller: Callable | None = None):
        self._cond = threading.Condition()
        self.antworten = antworten        # antworten(text, z, satz) - laeuft in einem eigenen Faden
        self.on_verpasst = on_verpasst    # on_verpasst(grund, text) - der Controller schreibt es in den Chat
        self.on_ende = on_ende            # on_ende(info) - bei jedem Ende (verpasst, abgelehnt, beendet)
        self.on_klingeln = on_klingeln    # on_klingeln(info) - es klingelt jetzt
        self.begruessung = begruessung    # begruessung(grund, text) -> [Saetze]
        self.wecker = wecker              # wecker() - wartende Abrufe (Handy-Auftraege) sofort wecken
        self.besitzer = None              # der Controller, an den antworten gebunden ist
        self._uhr = uhr
        self._wand = wand
        self._warten = warten or (lambda bedingung, sekunden: bedingung.wait(sekunden))
        self._faden = faden or _faden_starten
        self._waechter = waechter
        self.klingeln_s = float(klingeln_s)
        self._fueller = fueller or self._fueller_reihum
        self._fueller_nr = 0
        self._anruf: _Anruf | None = None
        self._zugestellt: dict[str, str] = {}   # Abruf-Kanal -> aid, die er schon bekommen hat
        self.letzter_kontakt: float | None = None

    def einrichten(self, **angaben) -> None:
        for name, wert in angaben.items():
            if name not in self._EINRICHTBAR:
                raise TypeError(f"unbekannte Angabe: {name}")
            setattr(self, name, wert)

    # -- Hilfen (unter der Sperre) -------------------------------------------------------
    def _fueller_reihum(self, _z: int) -> str | None:
        satz = FUELLER[self._fueller_nr % len(FUELLER)]
        self._fueller_nr += 1
        return satz

    def _finden(self, aid) -> _Anruf | None:
        a = self._anruf
        return a if a is not None and aid and str(aid) == a.aid else None

    def _sichtbar(self, a: _Anruf | None, jetzt: float) -> bool:
        return a is not None and a.status == KLINGELT and a.ab <= jetzt < a.ab + self.klingeln_s

    def _pruefen_locked(self, rueck: list) -> None:
        """Zeitabhaengige Uebergaenge: Klingeln beginnt (Testanruf), Klingeln vorbei (verpasst), Stille."""
        a = self._anruf
        if a is None:
            return
        jetzt = self._uhr()
        if a.status == KLINGELT:
            if not a.gemeldet and jetzt >= a.ab:
                a.gemeldet = True
                self._cond.notify_all()
                rueck.append((self.wecker, ()))
                rueck.append((self.on_klingeln, (a.info(),)))
            if jetzt >= a.ab + self.klingeln_s:
                self._beenden_locked(a, VERPASST, rueck)
        elif (a.status == VERBUNDEN and not a.arbeitet and a.frage is None
              and jetzt - a.aktiv > STILLE_S):
            self._beenden_locked(a, BEENDET, rueck)       # Handy weg (Akku, Netz) - nicht ewig "besetzt"

    def _beenden_locked(self, a: _Anruf, status: str, rueck: list) -> None:
        if a.status in _ENDE:
            return
        a.status = status
        self._cond.notify_all()          # wartende Abrufe und Rueckfragen sehen das Ende sofort
        if status == VERPASST:
            rueck.append((self.on_verpasst, (a.grund, a.text)))
        rueck.append((self.on_ende, (a.info(),)))

    @staticmethod
    def _ausfuehren(rueck: list) -> None:
        """Rueckrufe IMMER ausserhalb der Sperre (sie schreiben in den Chat, wecken andere Warteschlangen)."""
        for fn, args in rueck:
            if fn is None:
                continue
            try:
                fn(*args)
            except Exception:  # noqa: BLE001 - ein Rueckruf darf den Anruf nie stoeren
                logger.exception("App-Anruf: Rueckruf fehlgeschlagen")

    # -- Nova -----------------------------------------------------------------------------
    def klingeln(self, grund: str = "", text: str = "", verzoegerung: float = 0.0) -> dict:
        """Laesst die App klingeln (verzoegerung: Testanruf). -> {"ok", "aid"} | {"ok": False, "error"}."""
        grund = _kurz(grund, 60) or GRUND_NOVA
        text = _kurz(text, 300)
        verz = _sekunden(verzoegerung, 60.0)
        rueck: list = []
        with self._cond:
            self._pruefen_locked(rueck)
            alt = self._anruf
            if alt is not None and alt.status in (KLINGELT, VERBUNDEN):
                a, fehler = None, _BESETZT
            else:
                a = _Anruf(str(uuid.uuid4()), grund, text, seit=round(self._wand() + verz, 3),
                           ab=self._uhr() + verz)
                self._anruf, fehler = a, None
                self._pruefen_locked(rueck)          # ohne Verzoegerung: klingelt sofort
                self._cond.notify_all()
        self._ausfuehren(rueck)
        if a is None:
            return {"ok": False, "error": fehler}
        if self._waechter:
            self._faden(lambda: self._wachen(a), "app-anruf-klingeln")
        return {"ok": True, "aid": a.aid}

    def _wachen(self, a: _Anruf) -> None:
        """Hintergrund: Klingeln beginnen lassen (Testanruf) und nach 45 s als verpasst beenden."""
        while True:
            rueck: list = []
            with self._cond:
                if self._anruf is not a or a.status != KLINGELT:
                    return
                self._pruefen_locked(rueck)
                if not rueck:
                    ziel = a.ab if not a.gemeldet else a.ab + self.klingeln_s
                    self._warten(self._cond, min(max(ziel - self._uhr(), 0.01), 5.0))
            self._ausfuehren(rueck)

    def pruefen(self) -> None:
        """Zeitabhaengige Uebergaenge jetzt pruefen (macht sonst der Waechter-Faden bzw. jeder Abruf)."""
        rueck: list = []
        with self._cond:
            self._pruefen_locked(rueck)
        self._ausfuehren(rueck)

    def status(self) -> dict | None:
        """Der aktuelle bzw. letzte Anruf (aid, status, grund, text, seit) oder None."""
        rueck: list = []
        with self._cond:
            self._pruefen_locked(rueck)
            info = self._anruf.info() if self._anruf is not None else None
        self._ausfuehren(rueck)
        return info

    def handy_erreichbar(self) -> bool:
        """Hat die App in letzter Zeit nach Anrufen gefragt?"""
        k = self.letzter_kontakt
        return k is not None and self._uhr() - k < HANDY_FRISCH_S

    def zuruecksetzen(self) -> None:
        """Laufenden Anruf still verwerfen (Tests, Neustart) - ohne Rueckrufe."""
        with self._cond:
            a = self._anruf
            if a is not None and a.status not in _ENDE:
                a.status = BEENDET
            self._anruf = None
            self._zugestellt.clear()
            self._cond.notify_all()

    # -- Handy: klingelt es? --------------------------------------------------------------
    def klingelnd(self, kanal: str | None = None) -> dict | None:
        """Der Anruf, solange es klingelt (sonst None). kanal: dieser Abruf-Weg hat ihn jetzt bekommen."""
        rueck: list = []
        with self._cond:
            self._pruefen_locked(rueck)
            a = self._anruf
            info = a.info() if self._sichtbar(a, self._uhr()) else None
            if kanal:
                self.letzter_kontakt = self._uhr()
                if info is not None:
                    self._zugestellt[kanal] = a.aid
        self._ausfuehren(rueck)
        return info

    def neu_fuer(self, kanal: str) -> bool:
        """Klingelt es, und hat dieser Abruf-Weg den Anruf noch nicht bekommen? (Nur lesen, keine Rueckrufe -
        laeuft z.B. unter der Sperre der Handy-Auftraege.)"""
        with self._cond:
            a = self._anruf
            return self._sichtbar(a, self._uhr()) and self._zugestellt.get(kanal) != a.aid

    def warte_auf_klingeln(self, warte: float = 0.0, kanal: str = "anruf") -> dict | None:
        """Long-Poll: kommt sofort, wenn es (neu) klingelt, sonst nach hoechstens `warte` Sekunden (max. 25).
        Hat dieser Abruf-Weg den klingelnden Anruf schon bekommen, wird normal gewartet (kein Dauerfeuer)
        und der Anruf am Ende wieder mitgegeben, solange es noch klingelt."""
        warte = _sekunden(warte, WARTE_KLINGELN_MAX)
        ende = self._uhr() + warte
        while True:
            rueck: list = []
            fertig, ergebnis = False, None
            with self._cond:
                self.letzter_kontakt = self._uhr()
                self._pruefen_locked(rueck)
                a = self._anruf
                jetzt = self._uhr()
                if self._sichtbar(a, jetzt) and self._zugestellt.get(kanal) != a.aid:
                    self._zugestellt[kanal] = a.aid
                    fertig, ergebnis = True, a.info()
                elif jetzt >= ende:
                    fertig, ergebnis = True, (a.info() if self._sichtbar(a, jetzt) else None)
                elif not rueck:
                    schritt = ende - jetzt
                    if a is not None and a.status == KLINGELT and jetzt < a.ab:
                        schritt = min(schritt, a.ab - jetzt)      # Testanruf: genau dann aufwachen
                    self._warten(self._cond, min(max(schritt, 0.01), 5.0))
            self._ausfuehren(rueck)
            if fertig:
                return ergebnis

    # -- Handy: Gespraech -------------------------------------------------------------------
    def annehmen(self, aid) -> dict:
        with self._cond:
            a = self._finden(aid)
            grund, text = (a.grund, a.text) if a is not None else ("", "")
        try:
            saetze = list((self.begruessung or standard_begruessung)(grund, text) or [])
        except Exception:  # noqa: BLE001
            logger.exception("App-Anruf: Begruessung")
            saetze = []
        saetze = [s for s in (_sprechbar(x) for x in saetze) if s] or ["Hallo, hier ist Nova."]
        rueck: list = []
        with self._cond:
            self._pruefen_locked(rueck)
            a = self._finden(aid)
            if a is None:
                antwort = {"ok": False, "error": _UNBEKANNT}
            elif a.status == VERBUNDEN:                     # doppelt geschickt (Netz-Wiederholung)
                antwort = {"ok": True, "saetze": list(a.antworten.get(0, {}).get("saetze", saetze))}
            elif a.status != KLINGELT:
                antwort = {"ok": False, "error": _VORBEI}
            elif self._uhr() < a.ab:
                antwort = {"ok": False, "error": "Der Anruf klingelt noch nicht."}
            else:
                a.status = VERBUNDEN
                a.aktiv = self._uhr()
                a.antworten[0] = {"saetze": list(saetze), "fertig": True}
                self._cond.notify_all()
                antwort = {"ok": True, "saetze": list(saetze)}
        self._ausfuehren(rueck)
        return antwort

    def ablehnen(self, aid) -> dict:
        return self._auflegen(aid)

    def auflegen(self, aid) -> dict:
        """Eine noch laufende Antwort laeuft weiter und bleibt im Chat - nur das Handy hoert sie nicht mehr."""
        return self._auflegen(aid)

    def _auflegen(self, aid) -> dict:
        rueck: list = []
        with self._cond:
            self._pruefen_locked(rueck)
            a = self._finden(aid)
            if a is None:
                antwort = {"ok": False, "error": _UNBEKANNT}
            else:
                if a.status == KLINGELT:
                    self._beenden_locked(a, ABGELEHNT, rueck)
                elif a.status == VERBUNDEN:
                    self._beenden_locked(a, BEENDET, rueck)
                antwort = {"ok": True}                        # schon vorbei: nichts mehr zu tun
        self._ausfuehren(rueck)
        return antwort

    def sagen(self, aid, text) -> dict:
        """Der Mensch hat etwas gesagt -> {"ok", "z"}. Nova faengt sofort an zu antworten (eigener Faden)."""
        text = _kurz(text, MAX_TEXT)
        rueck: list = []
        starten = False
        with self._cond:
            self._pruefen_locked(rueck)
            a = self._finden(aid)
            if a is None:
                antwort = {"ok": False, "error": _UNBEKANNT}
            elif a.status != VERBUNDEN:
                antwort = {"ok": False,
                           "error": _VORBEI if a.status in _ENDE else "Der Anruf ist noch nicht angenommen."}
            else:
                a.z += 1
                z = a.z
                a.aktiv = self._uhr()
                eintrag = {"saetze": [], "fertig": False}
                a.antworten[z] = eintrag
                antwort = {"ok": True, "z": z}
                frage = a.frage if a.frage is not None and a.frage["antwort"] is None else None
                if not text:                                   # Spracherkennung hat nichts verstanden
                    if frage is not None and not frage["gestellt"]:
                        self._frage_stellen_locked(frage, eintrag)     # wartende Rueckfrage jetzt stellen
                    else:
                        eintrag["saetze"].append(NICHT_VERSTANDEN)
                        eintrag["fertig"] = True
                elif frage is not None and frage["gestellt"]:
                    frage["antwort"] = text                    # Antwort auf "Darf ich ...?"
                    a.frage = None
                    a.ausgabe_z = z                            # die laufende Antwort spricht hier weiter
                    eintrag["saetze"].append(NACH_FRAGE)
                elif ist_tschuess(text):
                    eintrag["saetze"].append(TSCHUESS_ANTWORT)
                    eintrag["fertig"] = True
                    self._beenden_locked(a, BEENDET, rueck)
                elif frage is not None:
                    # Die Rueckfrage konnte noch nicht gestellt werden (die laufende Antwort hatte keinen Platz mehr im
                    # Gespraech, z.B. nach einer unbeantworteten Rueckfrage): jetzt als Antwort hierauf stellen. Das
                    # Gesagte geht nicht verloren - es wird danach beantwortet.
                    self._frage_stellen_locked(frage, eintrag)
                    a.warteschlange.append((text, z))
                    if not a.arbeitet:
                        a.arbeitet = True
                        starten = True
                else:
                    fueller = None
                    try:
                        fueller = self._fueller(z)
                    except Exception:  # noqa: BLE001
                        pass
                    if fueller:
                        eintrag["saetze"].append(_sprechbar(fueller))
                    a.warteschlange.append((text, z))
                    if not a.arbeitet:
                        a.arbeitet = True
                        starten = True
                    elif a.ausgabe_z is None and a.frage is None:
                        # Die laufende Antwort hatte keinen Platz mehr im Gespraech (ihre Rueckfrage blieb
                        # unbeantwortet): sie spricht ab jetzt hier weiter, danach kommt die Antwort hierauf.
                        a.ausgabe_z = z
                self._cond.notify_all()
        self._ausfuehren(rueck)
        if starten:
            self._faden(lambda: self._arbeiten(a), "app-anruf-antwort")
        return antwort

    def antwort(self, aid, z, ab=0, warte: float = 0.0) -> dict:
        """Long-Poll: Saetze der Antwort auf z ab Nummer `ab` - kommt, sobald mindestens ein neuer Satz da ist,
        die Antwort fertig ist oder der Anruf endet, sonst nach hoechstens `warte` Sekunden (max. 20)."""
        try:
            z = int(z)
            ab = max(0, int(ab or 0))
        except (TypeError, ValueError):
            return {"ok": False, "error": "Ung\u00fcltige Angaben (z, ab)."}
        warte = _sekunden(warte, WARTE_ANTWORT_MAX)
        ende = self._uhr() + warte
        with self._cond:
            while True:
                a = self._finden(aid)
                if a is None:
                    return {"ok": False, "error": _UNBEKANNT}
                e = a.antworten.get(z)
                if e is None:
                    return {"ok": False, "error": "Unbekannte \u00c4u\u00dferung."}
                a.aktiv = self._uhr()
                n = len(e["saetze"])
                if n > ab or e["fertig"] or a.status != VERBUNDEN:
                    break
                rest = ende - self._uhr()
                if rest <= 0:
                    break
                self._warten(self._cond, min(rest, 5.0))
            return {"ok": True, "saetze": list(e["saetze"][ab:]), "ab": max(ab, n), "fertig": bool(e["fertig"]),
                    "status": a.status}

    # -- Arbeits-Faden: Antworten ------------------------------------------------------------
    def _arbeiten(self, a: _Anruf) -> None:
        while True:
            with self._cond:
                if not a.warteschlange:
                    a.arbeitet = False
                    a.ausgabe_z = None
                    self._cond.notify_all()
                    return
                text, z = a.warteschlange.popleft()
                e = a.antworten.get(z)
                offen = a.antworten.get(a.ausgabe_z) if a.ausgabe_z is not None else None
                if a.status != VERBUNDEN:
                    a.ausgabe_z = None
                elif e is not None and not e["fertig"]:
                    if offen is not None and offen is not e and not offen["fertig"]:
                        offen["fertig"] = True                # (nur zur Sicherheit: nie zwei offene Antworten)
                    a.ausgabe_z = z
                elif offen is None or offen["fertig"]:
                    a.ausgabe_z = None
                # sonst: der Eintrag zu z wurde schon mit einer Rueckfrage geschlossen - die Antwort spricht in dem
                # Eintrag weiter, in dem das Handy gerade zuhoert (von der Antwort davor offen gelassen)
                a.zeichen, a.gesagt, a.rest_gesagt = 0, 0, False
            sprecher = _Sprecher(self, a, z)
            antworten = self.antworten
            try:
                if antworten is None:
                    sprecher(KEIN_GEHIRN)
                else:
                    antworten(text, z, sprecher)
            except Exception:  # noqa: BLE001 - der Anruf soll nie ohne Antwort haengen
                logger.exception("App-Anruf: Antwort fehlgeschlagen")
                sprecher(FEHLER_SATZ)
            with self._cond:
                ziel = a.ausgabe_z
                e = a.antworten.get(ziel) if ziel is not None else None
                if e is not None and not e["fertig"] and self._weiter_offen_locked(a, ziel):
                    pass                                      # die naechste Antwort spricht hier weiter
                else:
                    if e is not None and not e["fertig"]:
                        if a.gesagt == 0 and not a.rest_gesagt and a.status == VERBUNDEN:
                            e["saetze"].append(ERLEDIGT)      # nichts Sprechbares (z.B. nur Werkzeuge)
                        e["fertig"] = True
                    a.ausgabe_z = None
                a.aktiv = self._uhr()
                self._cond.notify_all()

    @staticmethod
    def _weiter_offen_locked(a: _Anruf, ziel: int) -> bool:
        """Bleibt der Eintrag `ziel` nach dem Ende einer Antwort offen? Ja, wenn die naechste Aeusserung genau hier
        hineinspricht oder ihr eigener Eintrag schon durch eine Rueckfrage geschlossen wurde - das Handy hoert
        gerade bei `ziel` zu, sonst bliebe die naechste Antwort stumm."""
        if a.status != VERBUNDEN or not a.warteschlange:
            return False
        naechste = a.warteschlange[0][1]
        if naechste == ziel:
            return True
        n = a.antworten.get(naechste)
        return n is None or bool(n["fertig"])

    @staticmethod
    def _frage_stellen_locked(frage: dict, eintrag: dict) -> None:
        """Eine wartende, noch nicht gestellte Rueckfrage als Antwort auf eine Aeusserung stellen."""
        eintrag["saetze"].append(frage["text"])
        eintrag["fertig"] = True
        frage["gestellt"] = True

    def _satz(self, a: _Anruf, satz) -> bool:
        satz = _sprechbar(satz)
        if not satz:
            return False
        with self._cond:
            if a.status != VERBUNDEN or a.ausgabe_z is None or a.rest_gesagt:
                return False
            e = a.antworten.get(a.ausgabe_z)
            if e is None or e["fertig"]:
                return False
            if a.zeichen + len(satz) > MAX_ZEICHEN_ANTWORT or a.gesagt >= MAX_SAETZE:
                e["saetze"].append(REST_IN_APP)               # lange Antworten stehen ganz im Chat
                a.rest_gesagt = True
            else:
                e["saetze"].append(satz)
                a.zeichen += len(satz)
                a.gesagt += 1
            a.aktiv = self._uhr()
            self._cond.notify_all()
            return True

    def _frage(self, a: _Anruf, text: str, timeout: float) -> str | None:
        """Rueckfrage: als letzten Satz der laufenden Antwort sprechen (die ist damit fertig - das Handy hoert
        zu) und auf die naechste Aeusserung warten. Die Antwort spricht danach in deren Nummer weiter.

        Hat die laufende Antwort keinen offenen Platz mehr im Gespraech (z.B. weil eine fruehere Rueckfrage
        unbeantwortet blieb), wird die Frage mit der naechsten Aeusserung gestellt - solange der Anruf steht, geht
        sie nie an den PC. Die Wartezeit zaehlt ab dem Stellen (bis dahin hoechstens einmal `timeout`)."""
        text = _sprechbar(text)
        if not text:
            return None
        with self._cond:
            if a.status != VERBUNDEN:
                return None
            f: dict = {"antwort": None, "text": text, "gestellt": False}
            e = a.antworten.get(a.ausgabe_z) if a.ausgabe_z is not None else None
            if e is not None and not e["fertig"]:
                self._frage_stellen_locked(f, e)
            a.ausgabe_z = None
            a.frage = f
            a.aktiv = self._uhr()
            self._cond.notify_all()
            frist = max(0.0, float(timeout))
            ende = self._uhr() + frist
            gestellt = f["gestellt"]
            while f["antwort"] is None and a.status == VERBUNDEN:
                if f["gestellt"] and not gestellt:           # eben erst gestellt: ab jetzt die volle Zeit
                    gestellt = True
                    ende = self._uhr() + frist
                rest = ende - self._uhr()
                if rest <= 0:
                    break
                self._warten(self._cond, min(rest, 5.0))
            if a.frage is f:
                a.frage = None
            if f["antwort"] is not None:
                return f["antwort"]
            return None if a.status != VERBUNDEN else ""


def _kanal_wecken() -> None:
    """Klingelt es, sofort die wartende Abfrage der Handy-Auftraege beenden (GET /api/geraet/auftrag)."""
    try:
        from .handy_app import KANAL

        KANAL.wecken()
    except Exception:  # noqa: BLE001
        logger.debug("App-Anruf: Handy-Kanal nicht geweckt", exc_info=True)


DIENST = AppAnrufDienst(wecker=_kanal_wecken)   # einer pro Nova (wie handy_app.KANAL)
