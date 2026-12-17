"""Einwurf: neue Nachrichten deines Menschen erreichen Nova MITTEN in einer laufenden Aufgabe.

Frueher wartete eine Nachricht, die waehrend einer langen Aufgabe kam, in der Warteschlange, bis die ganze Aufgabe
fertig war - Telegram-Nachrichten bis zu 10 Minuten (Owner, 17.12.2026: "teilweise braucht sie 5 bis 10 Minuten,
und manchmal ist es sofort"). Jetzt geht sie nach dem naechsten Arbeitsschritt (meist ein paar Sekunden) als
echte Nutzer-Nachricht in den laufenden Verlauf - so wie man einem Menschen bei der Arbeit etwas zuruft.

Wichtig fuer die Sicherheit: der Einwurf ist eine eigene NUTZER-Nachricht (bzw. ein Text-Block in der Nutzer-
Nachricht mit den Werkzeug-Ergebnissen), nie Teil einer Werkzeug-Ausgabe. Eine Webseite kann ihn also nicht
faelschen. Und eingeworfen wird nur, was der Jailbreak-Schutz als harmlos einstuft und keine Bilder/Befehle
hat - alles andere wartet wie bisher und bekommt eine eigene, voll gepruefte Runde.
"""
from __future__ import annotations

MAX_ZEICHEN = 4000

_FENSTER = ("[Neue Nachricht deines Menschen - er hat sie dir gerade geschrieben, waehrend du noch an der Aufgabe "
            "arbeitest. Geh JETZT darauf ein: antworte ihm zuerst kurz direkt darauf (er wartet). Aendert sie deinen "
            "Auftrag (z.B. 'hoer auf', 'mach lieber ...', 'warte'), richte dich sofort danach. Sonst mach danach mit "
            "der laufenden Aufgabe weiter.]\n")

_HANDY = ("[Neue Nachricht deines Menschen VOM HANDY (Telegram), waehrend du noch an der Aufgabe arbeitest. Er sieht "
          "dieses Fenster gerade NICHT: antworte ihm jetzt gleich mit dem Werkzeug telegram (aktion 'senden'; will er "
          "ein Bild oder Bildschirmfoto, aktion 'bild'). Aendert sie deinen Auftrag, richte dich danach; sonst mach "
          "danach mit der laufenden Aufgabe weiter.]\n")


def fuer_fenster(text: str) -> str:
    return _FENSTER + str(text or "").strip()[:MAX_ZEICHEN]


def fuer_handy(text: str) -> str:
    return _HANDY + str(text or "").strip()[:MAX_ZEICHEN]


def zusammen(texte: list[str]) -> str:
    """Mehrere Einwuerfe (in der Reihenfolge, in der sie kamen) zu einem Text."""
    return "\n\n".join(t for t in (str(x or "").strip() for x in texte) if t)


def darf_einwerfen(text: str, *, bilder=None, schluessel: bool = False) -> bool:
    """Darf diese Nachricht in eine laufende Aufgabe? Nur reiner, harmloser Text: keine Bilder, kein /Befehl,
    kein Schluessel und laut Jailbreak-Schutz ohne jeden Verdacht. Alles andere bekommt wie bisher eine eigene
    Runde (dort greifen alle Pruefungen)."""
    text = str(text or "").strip()
    if not text or bilder or schluessel or text.startswith("/") or len(text) > MAX_ZEICHEN:
        return False
    try:
        from .jailbreak_schutz import erkennen

        return erkennen(text, "mensch").stufe == "keine"
    except Exception:  # noqa: BLE001 - im Zweifel nicht einwerfen (dann eben wie bisher danach)
        return False
