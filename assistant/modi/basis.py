"""Gemeinsames Geruest fuer die tiefen Themen-Modi.

Ein Themen-Modus ist hier KEIN Prompt-Absatz, sondern ein kleiner Facharbeitsplatz:

1. ``rechenkern`` - reine Python-Funktionen im jeweiligen Modul (deterministisch, ohne Netz,
   ohne Modell). Alles, was exakt sein muss, rechnet Python - nicht das Sprachmodell.
2. ``daten`` - eigener Speicher je Modus unter ``data/modi/<schluessel>.json``. Der Modus weiss
   also, was vor drei Wochen eingetragen wurde.
3. ``werkzeuge`` - die Werkzeuge, die er wirklich benutzt (statt "verhalte dich wie ein Profi").
4. ``ablauf`` - gefuehrter Prozess in Stufen statt einer Rolle.
5. ``ausgaben`` - fertige Dinge (Checkliste, Tabelle, .ics, CSV).
6. ``kurzstand`` - der echte Stand fuer die Modus-Karte in der App.

``prompt_block()`` setzt daraus ein Betriebshandbuch fuer das Sprachmodell zusammen: Rolle,
Arbeitsreihenfolge, Rechenregeln, Werkzeuge, gespeicherter Stand, Ausgabeformat, Grenzen.
Die Rolle aendert weiterhin NUR, wie geholfen wird - nie die Werte oder Grenzen von Nova.
"""
from __future__ import annotations

import json
import time
from pathlib import Path


def _zahlenwert(x) -> float:
    """Nimmt Zahlen, Strings mit Komma oder Punkt; wirft bei Unsinn einen klaren Fehler."""
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x if x is not None else "").strip().replace(" ", "").replace("€", "")
    if not s:
        raise ValueError("kein Betrag angegeben")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")      # 1.234,56
    elif "," in s:
        s = s.replace(",", ".")                        # 12,50
    return float(s)


class Modus:
    """Basisklasse. Jeder Modus setzt die Klassenattribute und bringt seine Rechenfunktionen mit."""

    schluessel: str = ""
    name: str = ""
    beruf: str = ""            # "Fristen- und Terminbuchhalter" - die Fachrolle
    beschreibung: str = ""
    rechenkern: tuple = ()     # Namen der oeffentlichen Rechenfunktionen (nur Doku/Anzeige)
    werkzeuge: tuple = ()      # wirklich benutzte Werkzeuge
    ablauf: tuple = ()         # Stufen des Prozesses
    ausgaben: tuple = ()       # was am Ende in der Hand liegt
    regeln: tuple = ()         # harte Rechen-/Arbeitsregeln
    grenzen: str = ""          # was der Modus ausdruecklich NICHT tut

    def __init__(self, root):
        self.root = Path(root)

    # ------------------------------------------------------------------ Speicher

    @property
    def datenpfad(self) -> Path:
        return self.root / "data" / "modi" / f"{self.schluessel}.json"

    def laden(self) -> dict:
        try:
            daten = json.loads(self.datenpfad.read_text(encoding="utf-8"))
            return daten if isinstance(daten, dict) else {}
        except (OSError, ValueError):
            return {}

    def sichern(self, daten: dict) -> None:
        self.datenpfad.parent.mkdir(parents=True, exist_ok=True)
        self.datenpfad.write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")

    def liste(self, name: str = "posten") -> list:
        eintraege = self.laden().get(name)
        return [e for e in eintraege if isinstance(e, dict)] if isinstance(eintraege, list) else []

    def eintragen(self, eintrag: dict, name: str = "posten") -> dict:
        """Legt einen Eintrag ab und vergibt eine fortlaufende Nummer (id)."""
        if not isinstance(eintrag, dict):
            raise ValueError("Eintrag muss ein Objekt sein")
        daten = self.laden()
        liste = daten.get(name)
        if not isinstance(liste, list):
            liste = []
        neu = dict(eintrag)
        neu["id"] = int(daten.get(f"naechste_id_{name}") or 1)
        neu.setdefault("angelegt", time.strftime("%Y-%m-%d %H:%M"))
        daten[f"naechste_id_{name}"] = neu["id"] + 1
        liste.append(neu)
        daten[name] = liste
        self.sichern(daten)
        return neu

    def entfernen(self, kennung: int, name: str = "posten") -> bool:
        daten = self.laden()
        liste = daten.get(name)
        if not isinstance(liste, list):
            return False
        rest = [e for e in liste if not (isinstance(e, dict) and e.get("id") == int(kennung))]
        if len(rest) == len(liste):
            return False
        daten[name] = rest
        self.sichern(daten)
        return True

    def leeren(self) -> None:
        try:
            self.datenpfad.unlink(missing_ok=True)
        except OSError:
            pass

    # ------------------------------------------------------------------ Anzeige

    def stand_felder(self) -> dict:
        """Kurzstand als Felder fuer die App: Titel, ein Satz Lage, bis zu drei Kennzahlen."""
        return {"titel": self.name, "lage": self.kurzstand(), "kennzahlen": []}

    def kurzstand(self) -> str:
        return f"{self.name}: noch keine Eintraege."

    # ------------------------------------------------------------------ Prompt

    def prompt_block(self) -> str:
        """Das Betriebshandbuch dieses Modus fuer den System-Prompt."""
        teile = [f"=== THEMEN-MODUS: {self.name} - {self.beruf} ===",
                 f"{self.beschreibung}", ""]

        if self.ablauf:
            teile.append("ARBEITSREIHENFOLGE (daran haeltst du dich, statt frei zu plaudern):")
            teile += [f"{i}. {s}" for i, s in enumerate(self.ablauf, 1)]
            teile.append("")

        if self.regeln:
            teile.append("RECHEN- UND ARBEITSREGELN (gelten hart):")
            teile += [f"- {s}" for s in self.regeln]
            teile.append("")

        if self.rechenkern:
            teile.append("DEIN RECHENKERN (Python rechnet, du nicht - im Kopf gerechnete Zahlen sind verboten):")
            teile += [f"- {s}" for s in self.rechenkern]
            teile.append("")

        if self.werkzeuge:
            teile.append("DIESE WERKZEUGE BENUTZT DU DAFUER (und keine erfundenen):")
            teile += [f"- {s}" for s in self.werkzeuge]
            teile.append("")

        stand = self.kurzstand()
        if stand:
            teile += ["DEIN GESPEICHERTER STAND (aus der eigenen Datei dieses Modus):", f"- {stand}", ""]

        if self.ausgaben:
            teile.append("WAS DU AM ENDE IN DER HAND HAST (immer eines davon, nie nur Prosa):")
            teile += [f"- {s}" for s in self.ausgaben]
            teile.append("")

        if self.grenzen:
            teile += [f"GRENZEN: {self.grenzen}", ""]

        teile.append("(Dieser Modus aendert nur, WIE du hilfst - deine Werte, Grenzen und Sicherheitsregeln "
                     "bleiben unveraendert. Dein Mensch kann ihn jederzeit wechseln oder abschalten.)")
        return "\n".join(teile) + "\n\n"
