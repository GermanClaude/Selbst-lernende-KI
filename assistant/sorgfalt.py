"""Selbstpruefung und Auftrags-Mappe nur bei GROSSEN Aufgaben.

Owner-Wunsch 12.12.2026 ("Nova braucht teilweise laenger als wenn man es selbst macht" -> "Ja,
weglassen"): Die beiden Sorgfalts-Schalter (conversation.selbstpruefung, conversation.auftrags_mappe)
standen frueher als feste Bloecke im System-Prompt. Dann hat Nova auch bei kleinen Aufgaben (ein
Klick, eine Frage, eine Aenderung) Mappen angelegt und ein zweites Mal geprueft - lauter
Zusatzschritte, die bei kleinen Sachen nur bremsen.

Jetzt stehen sie NICHT mehr im System-Prompt. Erst wenn eine Antwort viele Werkzeugschritte braucht
(GROSSE_AUFGABE_AB), haengt der Anbieter EINMAL einen kurzen Hinweis an die Werkzeug-Ausgabe - die
Aufgabe hat sich dann selbst als gross erwiesen. Kleine Aufgaben sehen die Hinweise nie.

Gilt nur fuer das Hauptgespraech (Brain setzt provider.sorgfalt_aktiv), nicht fuer Agenten,
Spielmodus o.ae. - die hatten die Bloecke auch frueher nicht.

Reine Logik, keine Seiteneffekte - leicht testbar.
"""
from __future__ import annotations

from typing import Any

# Ab so vielen Werkzeugaufrufen in EINER Antwort gilt eine Aufgabe als gross. Bewusst nicht zu
# niedrig: eine Bedien-Aufgabe am Bildschirm (Programm oeffnen, ein paar Klicks) soll schnell bleiben.
GROSSE_AUFGABE_AB = 12

_ANFANG = "\n\n[Hinweis: Das ist eine groessere Aufgabe (schon viele Schritte)."

_MAPPE = (
    "\n- Auftrags-Mappe: Gibt es fuer diesen Auftrag noch keine, leg im Arbeitsordner eine an (z.B. "
    "'auftrag-<kurzname>/') mit auftrag.md (Aufgabe), zwischenstand.md (Stand und Entscheidungen) und "
    "am Ende ergebnis.md (Ergebnis mit Belegen); gibt es schon eine, fuehr sie weiter. So kannst du "
    "nach einer Unterbrechung genau dort weitermachen. Bei reinen Bedien-Aufgaben (klicken/tippen in "
    "Programmen) brauchst du keine Mappe."
)

_PRUEFUNG = (
    "\n- Selbstpruefung: Bevor du fertig meldest, pruef das Ergebnis einmal gegen die urspruengliche "
    "Aufgabe (alles erledigt? stimmt es?) und nenne kurz den Beleg oder was offen ist. Bei Code oder "
    "Dateien: nochmal gegen die Anforderung lesen, nicht nur 'sieht gut aus'."
)


def hinweis_text(config: Any) -> str:
    """Der Hinweis passend zu den Schaltern - leer, wenn beide aus sind."""
    conv = getattr(config, "conversation", None)
    mappe = bool(getattr(conv, "auftrags_mappe", False))
    pruefung = bool(getattr(conv, "selbstpruefung", False))
    if not (mappe or pruefung):
        return ""
    return _ANFANG + (_MAPPE if mappe else "") + (_PRUEFUNG if pruefung else "") + "]"


class Sorgfalt:
    """Zaehlt die Werkzeugaufrufe einer Antwort und liefert den Hinweis genau einmal, sobald die
    Aufgabe gross geworden ist."""

    def __init__(self, text: str = "", ab: int = GROSSE_AUFGABE_AB):
        self.text = text or ""
        self.ab = max(1, int(ab))
        self.zaehler = 0
        self.gegeben = False

    def beobachte(self) -> str | None:
        """Nach jedem ausgefuehrten Werkzeug aufrufen. Gibt den Hinweis zurueck, wenn er JETZT
        angehaengt werden soll - sonst None. Der Aufrufer meldet mit erledigt(), dass er wirklich
        angekommen ist (sonst kommt er beim naechsten Aufruf noch einmal)."""
        self.zaehler += 1
        if self.gegeben or not self.text or self.zaehler < self.ab:
            return None
        return self.text

    def erledigt(self) -> None:
        self.gegeben = True


def anhaengen(output: Any, text: str) -> Any:
    """Haengt den Hinweis an eine Werkzeug-Ausgabe - an Text direkt, an ein Ergebnis mit Bildern
    (ToolOutput) an dessen Text. Andere Formen bleiben unveraendert (dann None-gleich: nicht
    angekommen, der Aufrufer versucht es beim naechsten Werkzeug)."""
    if isinstance(output, str):
        return f"{output}{text}"
    try:
        from .tools.base import ToolOutput

        if isinstance(output, ToolOutput):
            return ToolOutput(f"{output.text}{text}", list(output.bilder))
    except Exception:  # noqa: BLE001 - ein Hinweis darf nie ein Werkzeug-Ergebnis kaputt machen
        pass
    return output
