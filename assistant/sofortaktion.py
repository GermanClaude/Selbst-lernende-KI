"""Sofort-Aktionen: eindeutige Kurzbefehle ohne Gehirn-Runde (Tempo-Wunsch 15.12.2026, Idee aus Packstart).

"Oeffne Steam" lief bisher so: Modell-Runde (Werkzeug waehlen) -> programm_starten -> Modell-Runde ("Steam ist
offen") - zwei Aufrufe fuers Gehirn fuer etwas, das eindeutig ist. Jetzt erkennt Nova solche Befehle selbst:

- "oeffne/starte X", "mach X auf" (kurz, ein Ziel, kein "und"/"dann") -> Werkzeug programm_starten direkt
  (mit denselben Rechte-Rueckfragen wie sonst). Klappt es nicht (App unbekannt), geht die Nachricht ganz normal
  ans Gehirn.
- "wie spaet ist es", "welcher Tag/welches Datum ist heute" -> Antwort aus der Uhr des PCs.

Alles andere geht unveraendert ans Gehirn. Die Aktion landet im Verlauf, damit Nova weiss, was passiert ist.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime

_ANREDE = re.compile(r"^\s*(?:hey\s+|hallo\s+|ok\s+)?nova[\s,:!]+", re.I)
_HOEFLICH = re.compile(r"\b(bitte|mal|doch|kurz|schnell|eben|f(?:ue|\u00fc)r mich)\b", re.I)
_OEFFNE = re.compile(
    r"^(?:kannst\s+du\s+|k(?:oe|\u00f6)nntest\s+du\s+)?(?:(?:oe|\u00f6)ffne|starte|start|(?:oe|\u00f6)ffnen|starten)\s+"
    r"(?:mir\s+)?(?:das\s+|die\s+|den\s+)?(?P<ziel>[^\s,;.!?][^,;!?]{0,38}?)\s*[.!?]*$"
    r"|^mach\s+(?:mir\s+)?(?:das\s+|die\s+|den\s+)?(?P<ziel2>[^\s,;.!?][^,;!?]{0,38}?)\s+auf\s*[.!?]*$"
    r"|^(?:kannst|k(?:oe|\u00f6)nntest)\s+du\s+(?:mir\s+)?(?:das\s+|die\s+|den\s+)?(?P<ziel3>[^\s,;.!?][^,;!?]{0,38}?)"
    r"\s+(?:(?:oe|\u00f6)ffnen|starten|aufmachen)\s*[.!?]*$", re.I)
_ART_WORT = re.compile(r"^(?:spiel|programm|app|anwendung)\s+", re.I)
_VERBOTEN = re.compile(r"\b(und|dann|danach|datei|ordner|mail|e-mail|nachricht|link|webseite|seite|bild|foto|"
                       r"code|skript|projekt|einstellung\w*|weil|damit|wenn|der|dem|mit)\b", re.I)
_UHR = re.compile(r"^(?:wie\s+sp(?:ae|\u00e4)t\s+ist\s+es|wie\s+viel\s+uhr\s+ist\s+es|wieviel\s+uhr\s+ist\s+es|"
                  r"welche\s+uhrzeit\s+(?:ist\s+es|haben\s+wir))\s*\??\s*$", re.I)
_DATUM = re.compile(r"^(?:welcher\s+tag\s+ist\s+heute|welches\s+datum\s+(?:ist\s+heute|haben\s+wir(?:\s+heute)?)|"
                    r"der\s+wievielte\s+ist\s+heute|welchen\s+tag\s+haben\s+wir(?:\s+heute)?)\s*\??\s*$", re.I)
_TAGE = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")
_MONATE = ("Januar", "Februar", "M\u00e4rz", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
           "November", "Dezember")


@dataclass
class Aktion:
    art: str            # "starten" | "uhr" | "datum"
    ziel: str = ""


def erkennen(text: str) -> Aktion | None:
    t = _ANREDE.sub("", str(text or "").strip())
    if not t or len(t) > 60:
        return None
    if _UHR.match(t):
        return Aktion("uhr")
    if _DATUM.match(t):
        return Aktion("datum")
    ohne = _HOEFLICH.sub(" ", t)
    ohne = re.sub(r"\s+", " ", ohne).strip()
    m = _OEFFNE.match(ohne)
    if not m:
        return None
    ziel = _ART_WORT.sub("", (m.group("ziel") or m.group("ziel2") or m.group("ziel3") or "").strip())
    if not ziel or len(ziel.split()) > 3 or _VERBOTEN.search(ziel) or re.search(r"[\\/:@]", ziel):
        return None
    return Aktion("starten", ziel)


def uhrzeit(jetzt: datetime | None = None) -> str:
    j = jetzt or datetime.now()
    return f"Es ist {j:%H:%M} Uhr."


def datum(jetzt: datetime | None = None) -> str:
    j = jetzt or datetime.now()
    return f"Heute ist {_TAGE[j.weekday()]}, der {j.day}. {_MONATE[j.month - 1]} {j.year}."
