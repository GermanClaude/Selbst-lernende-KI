"""Sackgassen-Erkennung - die EINZIGE Werkzeug-Bremse (ohne Zahlengrenze).

Grundsatz (Master-Wunsch 03.12.2026): Es gibt KEINE Obergrenze fuer Werkzeugaufrufe - weder
pro Nachricht noch im AFK-Modus, weder 6 noch 20 noch 100. Nova darf so viele VERSCHIEDENE
Werkzeuge nutzen, wie die Aufgabe braucht; viele verschiedene Aufrufe sind NIE ein Grund zu
bremsen.

Die einzige Bremse ist das Erkennen einer Sackgasse: Kommt DERSELBE Aufruf (gleicher Name +
gleiche Parameter) schon ZUM ZWEITEN MAL mit DEMSELBEN Ergebnis/Fehler zurueck, dreht sich Nova
im Kreis. Dann wird NICHT angehalten - stattdessen bekommt die KI einen klaren Hinweis an die
Werkzeug-Ausgabe angehaengt: nicht noch einmal gleich, sondern den Ansatz wechseln und aktiv
gegensteuern (anderes Werkzeug/andere Parameter, Aufgabe zerlegen, mehrere Agenten-Fenster
(Dirigent) starten, ein anderes Programm zu Hilfe holen) - und der Lauf geht weiter. Das ist keine
Obergrenze fuer die Menge an Arbeit, sondern nur ein Anstupser gegen das Im-Kreis-Drehen.

Owner 12.12.2026 ("denkt bei Vorgaengen, die sich in Ansaetzen wiederholen, es sei ein Loop, und
beendet die Nachricht - auch im AFK-Modus"). Gemessen: Jedes Bildschirmfoto hat denselben Text
(fester Pfad bildschirmfoto.png) - verglichen wurde nur der Text, also galt schon das 2. Foto als
"im Kreis" und das 8. loeste die harte Notbremse aus, obwohl sich der Bildschirm laufend aenderte.
Seitdem:
  * Bilder zaehlen zum Ergebnis (ergebnis_marke): ein neues Foto ist ein neues Ergebnis.
  * FORTSCHRITT setzt zurueck: Liefert irgendein Aufruf ein Ergebnis, das es in dieser Antwort noch
    nicht gab, zaehlen fruehere Wiederholungen nicht mehr (auch Sperren fallen weg).
  * Statt die Antwort zu beenden, wird ein Aufruf, der sich ABBRUCH-mal ohne Fortschritt wiederholt,
    nur GESPERRT: er wird nicht mehr ausgefuehrt, die KI bekommt das als Ergebnis und arbeitet mit
    einem anderen Schritt weiter.
  * Harte Notbremse (Antwort endet) nur noch, wenn die KI NOTBREMSE-mal HINTEREINANDER nur gesperrte
    Aufrufe versucht - dann haengt sie wirklich fest, und ein Endlos-Loop ueber Nacht bleibt aus.

Owner 15.12.2026 ("das soll weg, es nervt, wenn es die ganze Zeit kommt, auch bei groesseren Auftraegen") -
gemessen: derselbe Pruef-Befehl kam 42-mal identisch, das Gehirn hing wirklich fest. Seitdem endet die Antwort
nicht mehr nach 5 gesperrten Versuchen, sondern Nova ESKALIERT (providers/base._kreis_eskalation):
  * ab 2 gesperrten Versuchen hintereinander denkt das Gehirn gruendlich nach (Denk-Tiefe "high"),
  * ab KREIS_HILFE uebernimmt - mit Gehirn-Autopilot und einem zweiten Gehirn - ein ANDERES Gehirn mit frischem
    Blick und arbeitet weiter (brain._kreis_hilfe),
  * nur wenn das alles nicht hilft (NOTBREMSE = 15 gesperrte Versuche HINTEREINANDER) endet der Schritt mit
    einer kurzen Bitte um einen Tipp - Schutz vor einem teuren Endlos-Loop.
  * Warte-Befehle (Start-Sleep, timeout, Wait-Process ...) gelten nie als Kreis: Warten liefert absichtlich
    immer wieder dasselbe, bis es fertig ist.

Owner 19.12.2026 ("dass Nova nicht immer dieselben Prozesse wiederholt ... in einem Loop gefangen") - gemessen an
seinem Gespraech: 361 von 562 Schritten waren exakte Wiederholungen. Zehn Minuten lang abwechselnd "laeuft das Spiel?"
und "wann wurde die Log-Datei geaendert?" - im zweiten Ergebnis aenderte sich nur die UHRZEIT, das galt als Fortschritt
und setzte jedes Mal alle Zaehler zurueck. Seitdem gibt es zusaetzlich die ABFRAGE-REGEL fuer reine Abfragen (nur_lesen):
  * Eine Abfrage, die nur nachsieht, bringt nichts Neues, solange Nova seit dem letzten Mal nichts GEAENDERT hat -
    egal, was andere Abfragen dazwischen geliefert haben. Aendern sich nur Zahlen/Uhrzeiten, ist es dasselbe Ergebnis.
  * Nach LESE_SPERRE gleichen Ergebnissen wird sie nicht mehr ausgefuehrt: Nova bekommt das letzte Ergebnis noch einmal
    (falls es inzwischen aus dem Verlauf gekuerzt wurde) und die Ansage: handeln - oder EIN Befehl, der am Stueck wartet.
  * Wieder frei, sobald Nova etwas Neues tut, wartet (Start-Sleep ...) oder ABFRAGE_FREI_S vergangen sind.
  * Aendern - testen - aendern - testen ist nie ein Kreis: jede neue Aenderung setzt alles zurueck.
  * STILLSTAND (stau): Im Nachbau mit echtem Gehirn formulierte Nova dieselbe Frage einfach um oder wartete 16-mal eine
    Minute auf etwas, das nie kam. Darum zaehlt zusaetzlich, wie viele Schritte hintereinander weder etwas Neues
    ergaben (egal mit welchem Wortlaut gefragt) noch etwas veraenderten: erst ein Hinweis, dann gruendliches Nachdenken,
    dann ein anderes Gehirn, und ganz am Ende ehrlich sagen, woran es haengt.

Reine Logik, keine Seiteneffekte - leicht testbar.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from difflib import SequenceMatcher

# Schon beim ZWEITEN identischen Vorkommen (gleicher Name + gleiche Parameter + gleiches Ergebnis)
# gilt ein Aufruf als Sackgasse und Nova wird angestupst, aktiv den Ansatz zu wechseln (Master-Wunsch
# 05.12.2026: "niemals in einem Loop gefangen" - spaetestens beim zweiten Mal gegensteuern). Das ist
# KEINE Obergrenze fuer Werkzeuge, sondern erkennt nur das Im-Kreis-Drehen desselben Aufrufs.
# Verschiedene Aufrufe zaehlen nie zusammen.
WIEDERHOLUNGEN = 2
# Dreht sich DERSELBE Aufruf so oft im Kreis, wird nicht mehr nur ein Hinweis angehaengt, sondern
# der Schritt HART gestoppt. Das ist die Notbremse gegen Endlos-Loops (besonders ueber Nacht/AFK,
# wo niemand den Stopp-Knopf druecken kann) - ein einzelner im Kreis drehender Aufruf darf keine
# ganze Nachtschicht und kein Budget auffressen. Verschiedene Aufrufe loesen das NIE aus.
ABBRUCH = 8
# So viele gesperrte Aufrufe HINTEREINANDER (ohne einen einzigen echten Schritt dazwischen) - erst dann
# endet die Antwort wirklich. Alles andere laeuft weiter.
NOTBREMSE = 15
# Ab so vielen gesperrten Versuchen hintereinander darf ein anderes Gehirn uebernehmen (Gehirn-Autopilot).
KREIS_HILFE = 4
# Ab so vielen denkt das Gehirn gruendlich nach.
KREIS_DENKEN = 2
# Absichtliches Warten: liefert immer wieder dasselbe, bis es fertig ist - das ist kein Kreis. Gilt NUR fuer echte
# Warte-Befehle: ein Shell-Befehl, in dem eine Anweisung selbst ein Warten ist (Start-Sleep, sleep, timeout /t,
# Wait-Process, ping -n ...), oder ein eigenes Warte-Werkzeug bzw. eine Warte-Aktion ("aktion": "warten"). Freier
# Text in anderen Angaben (ein Brief mit "warten", eine Adresse mit "/sleep") macht nie einen Warte-Aufruf - sonst
# waere der Kreis-Schutz fuer solche Aufrufe aus.
_WARTE_WERKZEUGE = ("warten", "pause", "sleep", "wait")
_WARTE_AKTIONEN = ("warten", "wait", "sleep")
_SHELL_WERKZEUGE = ("shell_befehl", "ssh_geraet")
_SHELL_FELDER = ("befehl", "command", "kommando", "cmd", "python")
# Trennt einen Shell-Befehl in einzelne Anweisungen (;  &&  ||  |  &  Zeilenumbruch  { }).
_ANWEISUNGEN = re.compile(r"[;&|\n{}]+")
# Vorspann vor der eigentlichen Anweisung: Schleifen-Schluesselwoerter und Huellen wie 'powershell -Command "..."'.
_VORSPANN = re.compile(r"^(?:\s|[\"'(]|\b(?:do|then|else|try|begin)\b"
                       r"|\b(?:powershell(?:\.exe)?|pwsh)(?:\s+-(?!c(?:ommand)?\b)\w+)*\s+(?:-c(?:ommand)?\b)?"
                       r"|\bcmd(?:\.exe)?\s+/[ck]\b)*", re.I)
_WARTE_ANWEISUNG = re.compile(
    r"(?:start-sleep|sleep|wait-process|wait-job|wait-event)\b"
    r"|timeout(?:\.exe)?\b[^\n]*?/t\b"
    r"|ping(?:\.exe)?\b[^\n]*?\s-n\s+\d"
    r"|time\.sleep\s*\("
    r"|(?:py|python[\d.]*)(?:\.exe)?\s+(?:-\w+\s+)*-c\s+[\"']?\s*(?:import\s+time\s*;\s*)?time\.sleep\s*\(", re.I)


def _ist_shell(name) -> bool:
    n = str(name or "").lower()
    return n in _SHELL_WERKZEUGE or "shell" in n or "powershell" in n or "terminal" in n


def _befehl_wartet(befehl: str) -> bool:
    """Ist eine der Anweisungen im Shell-Befehl SELBST ein Warten (und nicht nur ein Text, in dem das Wort vorkommt)?"""
    for teil in _ANWEISUNGEN.split(str(befehl or "")):
        teil = _VORSPANN.sub("", teil, count=1)
        if teil and _WARTE_ANWEISUNG.match(teil):
            return True
    return False


def _ist_warte_aktion(wert) -> bool:
    return isinstance(wert, str) and wert.strip().lower() in _WARTE_AKTIONEN


def ist_warten(name, args) -> bool:
    """Ist das ein echter Warte-Aufruf (z.B. shell_befehl 'Start-Sleep 10; Get-Process x', ein Warte-Werkzeug oder
    eine Warte-Aktion)? Dann zaehlt Wiederholung nicht. Freier Text in den Angaben zaehlt nie."""
    if str(name or "").lower() in _WARTE_WERKZEUGE:
        return True
    if not isinstance(args, dict):
        return False
    if _ist_warte_aktion(args.get("aktion")) or _ist_warte_aktion(args.get("typ")):
        return True
    aktionen = args.get("aktionen")
    if isinstance(aktionen, list) and aktionen and all(
            isinstance(a, dict) and (_ist_warte_aktion(a.get("typ")) or _ist_warte_aktion(a.get("aktion")))
            for a in aktionen):
        return True                                      # z.B. spiel_aktion: nur warten
    if _ist_shell(name):
        return any(_befehl_wartet(args.get(feld)) for feld in _SHELL_FELDER if isinstance(args.get(feld), str))
    return False


# ------------------------------------------------------------------------------------- Abfrage-Regel (19.12.2026)
LESE_SPERRE = 4            # so oft voellig gleich -> nicht noch einmal ausfuehren
LESE_SPERRE_ZAHLEN = 6     # nur Zahlen/Uhrzeiten anders: etwas grosszuegiger (ein Fortschritts-Zaehler ist legitim)
ABFRAGE_FREI_S = 45.0      # nach so langer Zeit darf dieselbe Abfrage wieder einmal laufen (draussen kann sich etwas tun)
LETZTES_ERGEBNIS = 3000    # so viel vom letzten Ergebnis kommt bei einer gesperrten Abfrage mit
WARTEN_HINWEIS = (6, 12, 24, 48, 96)   # so oft vergeblich gewartet (immer dasselbe Ergebnis) -> Hinweis, nie eine Sperre
STAU_HINWEIS = (6, 12, 18)         # so viele Schritte Stillstand -> deutlicher Hinweis
STAU_DENKEN = 6                    # ... ab hier denkt das Gehirn gruendlich nach
STAU_HILFE = 12                    # ... ab hier darf ein anderes Gehirn uebernehmen
STAU_ENDE = 25                     # ... Schluss mit ehrlichem Bericht (Warte-Schritte zaehlen hier nicht mit)
AEHNLICH_AB = 0.85                 # ab so viel Uebereinstimmung ist ein Befehl nur eine Variante eines frueheren
VARIANTEN_HINWEIS = (7, 17, 35)    # so viele fast gleiche Befehle hintereinander -> Hinweis (nie eine Sperre)
AKTION_HINWEIS = (10, 25, 50)      # genau dieselbe Aktion so oft -> Hinweis (nie eine Sperre)

_LESE_WERKZEUGE = frozenset({"datei_lesen", "ordner_auflisten", "system_info", "pc_auslastung", "prozesse", "erinnern",
                             "web_suche", "web_abrufen", "wetter", "bildschirm_text"})
_LESE_AKTIONEN = frozenset({"liste", "lesen", "status", "tabs", "zustand", "uebersicht", "anzeigen", "text", "suchen"})
_LESE_MIT_AKTION = frozenset({"fenster", "browser", "app_bedienen", "auftragsliste", "telegram", "mail", "zeitplan",
                              "ssh_geraet", "zwischenablage", "nova_netz", "familie"})
_AENDERT_WERKZEUGE = frozenset({"datei_schreiben", "datei_bearbeiten", "datei_loeschen", "maus_klick", "maus",
                                "tastatur_tippen", "tastenkombination", "tasten", "programm_starten", "pc_ablauf",
                                "app_bedienen", "browser", "bild_erstellen"})
# Schreibt/startet/veraendert dieser Befehl etwas? (2>nul, 2>&1 und -> zaehlen nicht als Umleitung in eine Datei)
_SCHREIBT = re.compile(
    r"(?<![0-9&=\-])>{1,2}\s*(?!\s*(?:nul\b|\$null|&|/dev/null))[^\s=>]|\b(?:set|add|clear)-content\b|\bout-file\b|\btee-object\b"
    r"|\b(?:new|remove|copy|move|rename|set)-item|\b(?:start|stop|restart)-(?:process|service|job)\b|\binvoke-webrequest\b"
    r"|\b(?:invoke-restmethod|iwr|curl|wget)\b|\btaskkill\b|\bstart\s+\"|\bgit\s+(?:add|commit|push|pull|checkout|switch|reset|"
    r"merge|rebase|stash|clone|apply|restore|rm|mv|tag)\b|\b(?:npm|pip|winget|choco|dotnet|cargo|make|msbuild)\b"
    r"|write_text|write_bytes|\.write\(|\.save\(|json\.dump\(|open\([^)]*,\s*(?:mode\s*=\s*)?['\"][rb]?[wax+]"
    r"|shutil\.|os\.(?:remove|unlink|rename|replace|makedirs|mkdir|system|startfile|popen)|subprocess|pyautogui|ctypes"
    r"|sendkeys|requests\.|urllib|socket|sqlite3|importlib|__import__", re.I)
_LESE_BEFEHL = re.compile(
    r"(?:dir|type|more|findstr|find|where|tree|ver|vol|echo|set|tasklist|ipconfig|systeminfo|whoami|hostname|netstat|fc|"
    r"ls|cat|head|tail|grep|wc|ps|pwd|date|ping|cd|pushd|popd|chcp|rem|"
    r"get-\w+|select-\w+|where-object|foreach-object|sort-object|measure-object|group-object|format-\w+|out-string|"
    r"convertto-\w+|convertfrom-\w+|test-path|resolve-path|join-path|write-output|write-host|compare-object|gci|gc|gps|"
    r"git\s+(?:status|log|diff|show|branch|remote|rev-parse|ls-files|grep|blame|describe)|"
    r"gh\s+(?:auth\s+status|run\s+(?:list|view)|release\s+(?:list|view)|pr\s+(?:list|view)|issue\s+(?:list|view))|"
    r"exit|if|else|while|for|foreach|do|not|true|false|\$[\w:.]+|\[[\w.]+\]|[\"'(@%#}]|-\w+|\d)", re.I)
_PY_AUFRUF = re.compile(r"(?:\"[^\"]*python[\w.]*\"|py|python[\d.]*)(?:\.exe)?\s+(?:-\d[\d.]*\s+|-[a-zA-Z]+\s+)*-c\b", re.I)


def _auspacken(name, args):
    """werkzeug_nutzen reicht nur weiter - gemeint ist das innere Werkzeug."""
    if str(name) == "werkzeug_nutzen" and isinstance(args, dict):
        innen = args.get("argumente")
        if isinstance(innen, str):
            try:
                innen = json.loads(innen)
            except ValueError:
                innen = {}
        return str(args.get("name") or ""), innen if isinstance(innen, dict) else {}
    return str(name or ""), args if isinstance(args, dict) else {}


def _befehlstext(args: dict) -> str:
    teile = [str(args.get(f) or "") for f in _SHELL_FELDER]
    if isinstance(args.get("befehle"), list):
        teile += [str(b) for b in args["befehle"]]
    return "\n".join(t for t in teile if t.strip())


def nur_lesen(name, args) -> bool:
    """Sieht dieser Aufruf NUR nach (veraendert nichts)? Im Zweifel False - dann gilt nur die alte, vorsichtige Regel."""
    name, args = _auspacken(name, args)
    if name in _LESE_WERKZEUGE:
        return not args.get("klicken")
    if name in _LESE_MIT_AKTION and name != "ssh_geraet":
        return str(args.get("aktion") or "").lower() in _LESE_AKTIONEN
    if not _ist_shell(name):
        return False
    text = _befehlstext(args)
    if not text.strip() or _SCHREIBT.search(text):
        return False
    if args.get("python") or _PY_AUFRUF.search(text):
        return True                                      # Python ohne Schreiben, Netz, Programme, Tasten
    text = re.sub(r"'[^'\n]*'", "0", text)               # fester Text ('DA ' + $_.Id) ist keine Anweisung
    for teil in _ANWEISUNGEN.split(text):
        teil = _VORSPANN.sub("", teil, count=1).strip(" \t\"')(")
        if teil and not _LESE_BEFEHL.match(teil):
            return False
    return True


def aendert(name, args) -> bool:
    """Tut dieser Aufruf sicher etwas (schreiben, klicken, starten)?"""
    name, args = _auspacken(name, args)
    if name in _AENDERT_WERKZEUGE:
        return not nur_lesen(name, args)
    return _ist_shell(name) and bool(_SCHREIBT.search(_befehlstext(args)))


_ZAHLEN = re.compile(r"\d+(?:[.,:]\d+)*")


def grobe_marke(output) -> str:
    """Fingerabdruck ohne Zahlen: Uhrzeit, Prozess-Nummer, Groesse duerfen sich aendern. Bilder zaehlen voll."""
    if getattr(output, "bilder", None):
        return ergebnis_marke(output)
    return hashlib.sha256(_ZAHLEN.sub("#", _kurz(output)).encode("utf-8", "replace")).hexdigest()


def _kurz(text: str, grenze: int = 4000) -> str:
    """Lange Ausgaben fuer den Vergleich kuerzen - es geht nur um 'gleich oder nicht'."""
    text = str(text)
    return text if len(text) <= grenze else text[:grenze]


def signatur(name, args) -> str:
    """Stabiler Fingerabdruck aus Name + Parametern (Reihenfolge egal)."""
    try:
        roh = json.dumps(args, sort_keys=True, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        roh = str(args)
    return hashlib.sha256((str(name) + "\x00" + roh).encode("utf-8", "replace")).hexdigest()


def ergebnis_marke(output) -> str:
    """Fingerabdruck des Ergebnisses/Fehlers (gekuerzt), um 'gleiches Ergebnis' zu erkennen. Bilder
    (ToolOutput.bilder) zaehlen mit: zwei Bildschirmfotos mit gleichem Text, aber anderem Bild sind
    VERSCHIEDENE Ergebnisse - sonst sah jede Klick-Aufgabe wie ein Loop aus."""
    h = hashlib.sha256(_kurz(output).encode("utf-8", "replace"))
    for bild in getattr(output, "bilder", None) or ():
        daten = getattr(bild, "data", None)
        if isinstance(daten, (bytes, bytearray)):
            h.update(b"\x00bild\x00")
            h.update(hashlib.sha256(daten).digest())
    return h.hexdigest()


class Sackgasse:
    """Beobachtet die Werkzeugaufrufe EINER Antwort und meldet Sackgassen - ohne zu bremsen."""

    def __init__(self, aktiv: bool = True, schwelle: int = WIEDERHOLUNGEN,
                 abbruch_schwelle: int = ABBRUCH, notbremse: int = NOTBREMSE, uhr=time.monotonic):
        self.aktiv = bool(aktiv)
        # Mindestens 2: ein einzelner Wiederholer ist noch keine Sackgasse.
        self.schwelle = max(2, int(schwelle))
        # Die harte Notbremse liegt immer ueber der Hinweis-Schwelle (erst anstupsen, dann stoppen).
        self.abbruch_schwelle = max(self.schwelle + 1, int(abbruch_schwelle))
        self._zaehler: dict[str, dict[str, int]] = {}   # signatur -> {ergebnis-marke: Anzahl}
        self.notizen: list[str] = []                     # was in dieser Antwort als Sackgasse auffiel
        self.notbremse = max(1, int(notbremse))
        self.letzter_gesperrter = ""                     # Name des zuletzt gesperrten Aufrufs (fuer die Hilfe)
        self._gesehen: set[str] = set()                  # alle Ergebnisse dieser Antwort (fuer "Fortschritt")
        self.gesperrt: set[str] = set()                  # Aufrufe, die bis zum naechsten Fortschritt nicht laufen
        self.gesperrt_folge = 0                          # gesperrte Versuche hintereinander, ohne echten Schritt
        self.abbruch = False                             # True = nur noch Gesperrtes versucht -> Antwort beenden
        # Abfrage-Regel: je Abfrage seit der letzten Aenderung {grobe Marke: [Anzahl, genaue Marken]}
        self._uhr = uhr
        self._abfragen: dict[str, dict[str, list]] = {}
        self._abfrage_info: dict[str, tuple[float, str, int]] = {}   # gesperrt: (Zeit, letztes Ergebnis, Anzahl)
        self._signaturen: set[str] = set()               # jeder Aufruf, den es in dieser Antwort schon gab
        self._aktionen: dict[str, int] = {}
        self._gewartet = 0
        self._letzter_befehl = ""
        self._varianten = 0
        self._stau_melden = False
        self._taten = 0                                  # neue Aenderungen bisher
        self._taten_bei: dict[str, int] = {}             # ... und wie viele es beim letzten Lauf dieses Aufrufs waren
        self._abgefragt: set[str] = set()                # Abfragen, die es schon einmal gab
        self._je_aufruf: set[tuple[str, str]] = set()    # (Aufruf, Ergebnis ohne Zahlen)
        self._letzte_befehle: list[list[str]] = []       # fuer "nur umgeschrieben"
        self._bekannt: set[str] = set()                  # jedes Ergebnis ohne Zahlen, egal aus welcher Abfrage
        self.stau = 0                                    # Schritte hintereinander ohne Neues und ohne Aenderung
        self._stau_ohne_warten = 0
        self.schritte_frei = 0                           # echte Schritte seit dem letzten gesperrten Versuch
        self.neu = False                                 # brachte der letzte Schritt etwas Neues?

    def ist_gesperrt(self, name, args) -> bool:
        """Wie sperre_pruefen, aber ohne etwas zu zaehlen (fuer die gleichzeitige Ausfuehrung von Lese-Werkzeugen)."""
        sig = signatur(name, args)
        info = self._abfrage_info.get(sig)
        return self.aktiv and (sig in self.gesperrt or (info is not None and self._uhr() - info[0] < ABFRAGE_FREI_S))

    def sperre_pruefen(self, name, args) -> str | None:
        """VOR dem Ausfuehren aufrufen. Ist genau dieser Aufruf gesperrt (drehte sich ohne Fortschritt
        im Kreis), gibt es einen Text statt einer Ausfuehrung - die Antwort laeuft weiter. Erst wenn die KI
        NOTBREMSE-mal hintereinander nur Gesperrtes versucht, wird self.abbruch gesetzt."""
        if not self.aktiv:
            return None
        sig = signatur(name, args)
        info = self._abfrage_info.get(sig)
        if info is not None and self._uhr() - info[0] >= ABFRAGE_FREI_S:
            info = None                                  # lange her: einmal nachsehen ist wieder in Ordnung
        if info is None and sig not in self.gesperrt:
            return None
        self.schritte_frei = 0
        self._stillstand(True)
        if info is not None:
            self.gesperrt_folge += 1
            self.letzter_gesperrter = str(name)
            if self.gesperrt_folge >= self.notbremse:
                self.abbruch = True
            return (
                f"[Nicht noch einmal ausgefuehrt: Diese Abfrage lief schon {info[2]}-mal mit demselben Ergebnis, und du "
                f"hast seitdem nichts veraendert. Das letzte Ergebnis gilt weiter:\n{info[1]}\n"
                "Mehr gibt sie nicht her. Jetzt HANDELN: etwas aendern, starten, reparieren oder einen anderen Weg gehen. "
                "Wartest du auf etwas, dann mit EINEM Befehl, der am Stueck wartet, bis es so weit ist (hoechstens 100 s), "
                "z.B. PowerShell: $e=(Get-Date).AddSeconds(100); while((Get-Date) -lt $e -and -not (BEDINGUNG)){Start-Sleep 3}; "
                "ERGEBNIS. Kommt es nicht, such die Ursache oder sag deinem Menschen kurz, woran es haengt.]"
            )
        self.gesperrt_folge += 1
        self.letzter_gesperrter = str(name)
        if self.gesperrt_folge >= self.notbremse:
            self.abbruch = True
        return (
            f"[Nicht ausgefuehrt (Kreis-Sperre von Nova): '{name}' mit genau diesen Parametern lieferte schon "
            "mehrmals exakt dasselbe, ohne dass sich dazwischen etwas getan hat - noch einmal bringt nichts. "
            "Hoer NICHT auf und beende die Antwort nicht: mach mit einem ANDEREN Schritt weiter (anderes "
            "Werkzeug, andere Parameter, anderer Weg zum Ziel). Sobald sich etwas aendert, ist der Aufruf "
            "wieder frei.]"
        )

    def beobachte(self, name, args, output) -> str | None:
        """NACH dem Ausfuehren eines Werkzeugs aufrufen. Gibt einen Hinweis-Text zurueck, wenn
        genau dieser Aufruf mit denselben Parametern schon mehrfach dasselbe Ergebnis lieferte -
        sonst None. Bremst NIE: der Hinweis wird nur an die Ausgabe angehaengt, der Lauf laeuft
        weiter. Verschiedene Aufrufe stoeren einander nicht."""
        if not self.aktiv:
            return None
        self.gesperrt_folge = 0                          # ein echter Schritt lief
        self.schritte_frei += 1
        sig = signatur(name, args)
        marke = ergebnis_marke(output)
        neue_signatur = sig not in self._signaturen
        self._signaturen.add(sig)
        if ist_warten(name, args):
            self._abfrage_info.clear()                   # Zeit ist vergangen: Nachsehen ist wieder sinnvoll
            grob = grobe_marke(output)
            self.neu = grob not in self._bekannt
            self._bekannt.add(grob)
            self._gesehen.add(marke)
            self._gewartet = 0 if self.neu else self._gewartet + 1
            self._stillstand(not self.neu, warten=True)
            if self._gewartet in WARTEN_HINWEIS:         # nie eine Sperre - Warten ist Absicht
                return (f"\n\n[Hinweis: Du hast jetzt {self._gewartet}-mal vergeblich gewartet - es hat sich nichts getan. "
                        "Dauert es einfach lange, warte laenger am Stueck (bis 100 s je Befehl) oder mach solange etwas "
                        "anderes. Sonst kommt es vermutlich gar nicht: such JETZT die Ursache (Fehlermeldung, Log, fehlende "
                        "Voraussetzung) und behebe sie - oder sag deinem Menschen, woran es haengt.]")
            return None                                  # Warten ist Absicht, kein Kreis
        if nur_lesen(name, args):
            return self._abfrage(str(name), args, output, sig, marke)
        self._letzter_befehl, self._varianten = "", 0
        grob = grobe_marke(output)
        variante = _ist_shell(_auspacken(name, args)[0]) and self._kennt_aehnliches(args)
        frisch = marke not in self._gesehen and (neue_signatur or (sig, grob) not in self._je_aufruf)
        self._je_aufruf.add((sig, grob))
        if aendert(name, args) and neue_signatur:
            # Etwas NEUES getan (andere Datei-Aenderung, anderer Klick, anderer Start): alles darf neu geprueft werden,
            # auch wenn das Werkzeug nur wieder "Geaendert: ..." antwortet. Aendern-testen-aendern ist nie ein Kreis.
            self._zaehler.clear()
            self.gesperrt.clear()
        if neue_signatur or frisch:
            self._abfragen.clear()
            self._abfrage_info.clear()
            self._gewartet = 0
        self.neu = neue_signatur or frisch
        # Stillstand sieht genauer hin: derselbe Befehl leicht umgeschrieben und dieselbe Antwort ist nichts Neues
        if grob not in self._bekannt or getattr(output, "bilder", None) or (neue_signatur and not variante):
            self._stillstand(False)
        else:
            # Neue Tat, nur leicht umgeschrieben (z.B. ein anderer Zahlenwert) - oder derselbe Pruef-Befehl nach einer
            # neuen Tat mit anderen Zahlen: weder Fortschritt noch Stillstand.
            tat = neue_signatur and aendert(name, args)
            nochmal_geprueft = self._taten > self._taten_bei.get(sig, self._taten) and marke not in self._gesehen
            self._stillstand(None if tat or nochmal_geprueft else True)
        self._taten += neue_signatur and aendert(name, args)
        self._taten_bei[sig] = self._taten
        self._bekannt.add(grob)
        self._aktionen[sig] = self._aktionen.get(sig, 0) + 1
        if frisch:
            # FORTSCHRITT: etwas Neues ist passiert -> fruehere Wiederholungen und Sperren zaehlen nicht mehr.
            self._gesehen.add(marke)
            self._zaehler.clear()
            self.gesperrt.clear()
        self._gesehen.add(marke)
        eimer = self._zaehler.setdefault(sig, {})
        eimer[grob] = eimer.get(grob, 0) + 1
        anzahl = eimer[grob]
        if anzahl < self.schwelle:
            if self._stau_melden and self.stau in STAU_HINWEIS:
                return self._stau_text()
            if self._aktionen[sig] in AKTION_HINWEIS and not getattr(output, "bilder", None):
                return (f"\n\n[Hinweis: Genau diese Aktion ('{name}', gleiche Angaben) hast du in dieser Aufgabe jetzt "
                        f"{self._aktionen[sig]}-mal ausgefuehrt. Wirkt sie wirklich? Pruef es einmal gezielt - sonst nimm "
                        "einen anderen Weg.]")
            return None
        self.notizen.append(f"{name}: {anzahl}x identisch (gleiche Parameter, gleiches Ergebnis)")
        if anzahl >= self.abbruch_schwelle:
            # Sperre statt Abbruch: dieser Aufruf laeuft bis zum naechsten Fortschritt nicht mehr - die
            # Antwort selbst geht weiter (sperre_pruefen meldet das bei jedem weiteren Versuch).
            self.gesperrt.add(sig)
            return (
                f"\n\n[KREIS-SPERRE von Nova: Der Aufruf '{name}' kam jetzt {anzahl}-mal mit exakt denselben "
                "Parametern und demselben Ergebnis zurueck, ohne jeden Fortschritt dazwischen. Ich fuehre ihn "
                "deshalb nicht noch einmal aus, bis sich etwas aendert. Die Aufgabe laeuft WEITER: hoer nicht auf, "
                "sondern mach mit einem anderen Schritt oder Ansatz weiter.]"
            )
        if self._stau_melden and self.stau in STAU_HINWEIS:
            return self._stau_text()
        if anzahl == self.schwelle:
            kopf = (f"Der Aufruf '{name}' kam jetzt {anzahl}-mal mit genau denselben Parametern UND "
                    "demselben Ergebnis zurueck - du drehst dich im Kreis.")
        else:
            kopf = (f"Der Aufruf '{name}' kam jetzt schon {anzahl}-mal identisch zurueck - blosses "
                    "Wiederholen hilft hier offensichtlich nicht.")
        return (
            f"\n\n[Sackgassen-Hinweis von Nova an sich selbst: {kopf} Wiederhole ihn NICHT noch "
            "einmal, sondern wechsle den Ansatz - handle jetzt aktiv dagegen: ein anderes Werkzeug "
            "oder andere Parameter, die Aufgabe in kleinere Schritte zerlegen, bei grossen oder "
            "haengenden Aufgaben mehrere Agenten-Fenster (Dirigent) starten und Teilauftraege "
            "verteilen, ein anderes Programm zu Hilfe holen - oder mit dem weiterarbeiten, was du "
            "schon hast. Steckst du ganz fest, schreib kurz, woran es haengt, und mach mit dem "
            "naechsten Schritt weiter. Hoer deswegen NICHT auf und beende die Antwort nicht - die "
            "Aufgabe laeuft weiter.]"
        )

    def _abfrage(self, name: str, args, output, sig: str, marke: str) -> str | None:
        """Reine Abfrage (nur_lesen): zaehlt gleiche Ergebnisse seit der letzten AENDERUNG - Neues aus anderen Abfragen
        setzt sie nicht zurueck, und nur andere Zahlen sind nichts Neues."""
        grob = grobe_marke(output)
        nach_tat = sig in self._abgefragt and sig not in self._abfragen     # seit dem letzten Mal wurde etwas getan
        self._abgefragt.add(sig)
        eimer = self._abfragen.setdefault(sig, {})
        self.neu = grob not in eimer and marke not in self._gesehen
        andere_zahlen = nach_tat and marke not in self._gesehen       # "Fehler 0,53" -> "0,41" nach einem Versuch: Zahlen zaehlen
        if self.neu:
            self._zaehler.clear()                        # neue Information: alte Regel fuer Aktionen wie bisher
            self.gesperrt.clear()
        self._gesehen.add(marke)
        stand = eimer.setdefault(grob, [0, set()])
        stand[0] += 1
        stand[1].add(marke)
        anzahl, gleich = stand[0], len(stand[1]) == 1
        self._abfrage_info.pop(sig, None)
        # schon gewusst - egal, mit welchem Wortlaut gefragt wurde
        self._stillstand(False if grob not in self._bekannt else None if andere_zahlen else True)
        self._bekannt.add(grob)
        if anzahl >= (LESE_SPERRE if gleich else LESE_SPERRE_ZAHLEN):
            text = str(output)
            self._abfrage_info[sig] = (self._uhr(), text[:LETZTES_ERGEBNIS] + (" ...(gekuerzt)" if len(text) > LETZTES_ERGEBNIS
                                                                              else ""), anzahl)
            self.notizen.append(f"{name}: {anzahl}x dieselbe Abfrage ohne Aenderung dazwischen")
            return (f"\n\n[KREIS-SPERRE von Nova: Diese Abfrage lief jetzt {anzahl}-mal"
                    + (" mit genau demselben Ergebnis" if gleich else " - geaendert haben sich nur Zahlen/Uhrzeiten")
                    + ", und dazwischen hast du nichts veraendert. Du drehst dich im Kreis; ich fuehre sie erst wieder aus, "
                      "wenn du etwas getan oder gewartet hast. Hoer nicht auf: HANDLE jetzt - oder warte mit EINEM Befehl am "
                      "Stueck (Schleife mit Start-Sleep, hoechstens 100 s), statt immer wieder nachzusehen.]")
        if anzahl >= (self.schwelle if gleich else 3):
            self.notizen.append(f"{name}: {anzahl}x dieselbe Abfrage")
            mal = "offensichtlich nicht" if anzahl > 2 else "nicht"
            return (f"\n\n[Sackgassen-Hinweis von Nova an sich selbst: Diese Abfrage hast du jetzt {anzahl}-mal gemacht, "
                    + ("das Ergebnis ist genau dasselbe" if gleich else "geaendert haben sich nur Zahlen/Uhrzeiten")
                    + f" - du drehst dich im Kreis. Noch einmal nachsehen hilft {mal}, solange du nichts aenderst. Wechsle den "
                      "Ansatz: anderes Werkzeug oder andere Parameter, die Aufgabe zerlegen, ein anderes Programm - oder arbeite "
                      "mit dem weiter, was du weisst. Beim Warten: EIN Befehl, der am Stueck wartet. Hoer deswegen nicht auf und "
                      "beende die Antwort nicht.]")
        if self._stau_melden and self.stau in STAU_HINWEIS:
            return self._stau_text()
        return self._variante(args)

    def _stau_text(self) -> str:
        ende = (" Keine weiteren Abfragen mehr: handle jetzt, oder antworte deinem Menschen." if self.stau >= STAU_HINWEIS[-1]
                else "")
        return (f"\n\n[STILLSTAND: {self.stau} Schritte hintereinander ohne neue Erkenntnis und ohne dass du etwas "
                "veraendert hast - andere Formulierungen derselben Frage helfen nicht. Stopp: Was weisst du SICHER? Was "
                "steht in den Ergebnissen schon drin (Fehlermeldungen genau lesen)? Waehle EINEN Schritt, der die Lage "
                "wirklich aendert, und tu ihn - oder sag deinem Menschen jetzt ehrlich, woran es haengt und was du brauchst."
                f"{ende}]")

    def _kennt_aehnliches(self, args) -> bool:
        """Ist dieser Shell-Befehl nur eine Variante eines der letzten? (Wortweise verglichen, Zahlen egal)"""
        worte = re.findall(r"\w+|[^\w\s]", _ZAHLEN.sub("#", _befehlstext(args)).lower())[:220]
        bekannt = any(SequenceMatcher(None, alt, worte, autojunk=False).quick_ratio() >= AEHNLICH_AB
                      and SequenceMatcher(None, alt, worte, autojunk=False).ratio() >= AEHNLICH_AB for alt in self._letzte_befehle)
        self._letzte_befehle = [*self._letzte_befehle, worte][-8:]
        return bekannt

    def _stillstand(self, ja: bool | None, warten: bool = False) -> None:
        """ja: wieder nichts Neues; None: unentschieden (zaehlt weder hoch noch zurueck)."""
        self._stau_melden = bool(ja)
        if ja is None:
            return
        self.stau = self.stau + 1 if ja else 0
        self._stau_ohne_warten = 0 if not ja else self._stau_ohne_warten + (not warten)
        if self._stau_ohne_warten >= STAU_ENDE:
            self.abbruch = True

    def _variante(self, args) -> str | None:
        """Lauter fast gleiche Befehle hintereinander (immer ein Stueckchen anders)? Nur ein Hinweis, nie eine Sperre."""
        text = _ZAHLEN.sub("#", _befehlstext(args))[:700].lower() if isinstance(args, dict) else ""
        if not text:
            return None
        aehnlich = bool(self._letzter_befehl) and SequenceMatcher(None, self._letzter_befehl, text, autojunk=False).ratio() > 0.8
        self._letzter_befehl = text
        self._varianten = self._varianten + 1 if aehnlich else 1
        if self._varianten not in VARIANTEN_HINWEIS:
            return None
        return (f"\n\n[Hinweis: {self._varianten} fast gleiche Abfragen hintereinander. Halt kurz inne: Was weisst du schon, "
                "was genau fehlt noch, und welcher EINE Schritt bringt es? Hol alles auf einmal (ein 'python'-Skript) oder "
                "fang an zu handeln.]")
