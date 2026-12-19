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

Reine Logik, keine Seiteneffekte - leicht testbar.
"""
from __future__ import annotations

import hashlib
import json
import re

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
                 abbruch_schwelle: int = ABBRUCH, notbremse: int = NOTBREMSE):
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

    def sperre_pruefen(self, name, args) -> str | None:
        """VOR dem Ausfuehren aufrufen. Ist genau dieser Aufruf gesperrt (drehte sich ohne Fortschritt
        im Kreis), gibt es einen Text statt einer Ausfuehrung - die Antwort laeuft weiter. Erst wenn die KI
        NOTBREMSE-mal hintereinander nur Gesperrtes versucht, wird self.abbruch gesetzt."""
        if not self.aktiv or signatur(name, args) not in self.gesperrt:
            return None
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
        if ist_warten(name, args):
            return None                                  # Warten ist Absicht, kein Kreis
        sig = signatur(name, args)
        marke = ergebnis_marke(output)
        if marke not in self._gesehen:
            # FORTSCHRITT: etwas Neues ist passiert -> fruehere Wiederholungen und Sperren zaehlen nicht mehr.
            self._gesehen.add(marke)
            self._zaehler.clear()
            self.gesperrt.clear()
        eimer = self._zaehler.setdefault(sig, {})
        eimer[marke] = eimer.get(marke, 0) + 1
        anzahl = eimer[marke]
        if anzahl < self.schwelle:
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
