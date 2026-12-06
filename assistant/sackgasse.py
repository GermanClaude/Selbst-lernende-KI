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
Obergrenze fuer die Menge an Arbeit, sondern nur ein Anstupser gegen das Im-Kreis-Drehen. Dreht
sich derselbe Aufruf trotzdem immer weiter, greift ganz am Ende noch eine harte Notbremse, damit
nie ein Endlos-Loop entsteht.

Reine Logik, keine Seiteneffekte - leicht testbar.
"""
from __future__ import annotations

import hashlib
import json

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
    """Fingerabdruck des Ergebnisses/Fehlers (gekuerzt), um 'gleiches Ergebnis' zu erkennen."""
    return hashlib.sha256(_kurz(output).encode("utf-8", "replace")).hexdigest()


class Sackgasse:
    """Beobachtet die Werkzeugaufrufe EINER Antwort und meldet Sackgassen - ohne zu bremsen."""

    def __init__(self, aktiv: bool = True, schwelle: int = WIEDERHOLUNGEN,
                 abbruch_schwelle: int = ABBRUCH):
        self.aktiv = bool(aktiv)
        # Mindestens 2: ein einzelner Wiederholer ist noch keine Sackgasse.
        self.schwelle = max(2, int(schwelle))
        # Die harte Notbremse liegt immer ueber der Hinweis-Schwelle (erst anstupsen, dann stoppen).
        self.abbruch_schwelle = max(self.schwelle + 1, int(abbruch_schwelle))
        self._zaehler: dict[str, dict[str, int]] = {}   # signatur -> {ergebnis-marke: Anzahl}
        self.notizen: list[str] = []                     # was in dieser Antwort als Sackgasse auffiel
        self.abbruch = False                             # True = derselbe Aufruf dreht sich zu oft -> hart stoppen

    def beobachte(self, name, args, output) -> str | None:
        """NACH dem Ausfuehren eines Werkzeugs aufrufen. Gibt einen Hinweis-Text zurueck, wenn
        genau dieser Aufruf mit denselben Parametern schon mehrfach dasselbe Ergebnis lieferte -
        sonst None. Bremst NIE: der Hinweis wird nur an die Ausgabe angehaengt, der Lauf laeuft
        weiter. Verschiedene Aufrufe stoeren einander nicht."""
        if not self.aktiv:
            return None
        sig = signatur(name, args)
        marke = ergebnis_marke(output)
        eimer = self._zaehler.setdefault(sig, {})
        eimer[marke] = eimer.get(marke, 0) + 1
        anzahl = eimer[marke]
        if anzahl < self.schwelle:
            return None
        self.notizen.append(f"{name}: {anzahl}x identisch (gleiche Parameter, gleiches Ergebnis)")
        if anzahl >= self.abbruch_schwelle:
            # Notbremse: ab jetzt wird der Schritt hart gestoppt (der Aufrufer liest self.abbruch).
            self.abbruch = True
            return (
                f"\n\n[KREIS-ABBRUCH (Notbremse von Nova): Der Aufruf '{name}' kam jetzt "
                f"{anzahl}-mal HINTEREINANDER mit exakt denselben Parametern und demselben Ergebnis "
                "zurueck - das dreht sich im Kreis und wird daher JETZT hart gestoppt, damit kein "
                "Endlos-Loop (z.B. ueber Nacht) weiterlaeuft. Ich arbeite mit dem weiter, was ich "
                "schon habe, und waehle einen ganz anderen Ansatz.]"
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
            "naechsten Schritt weiter.]"
        )
