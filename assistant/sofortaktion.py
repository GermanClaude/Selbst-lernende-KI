"""Sofort-Aktionen: eindeutige Kurzbefehle ohne Gehirn-Runde (Tempo-Wunsch 15.12.2026, Idee aus Packstart).

"Oeffne Steam" lief bisher so: Modell-Runde (Werkzeug waehlen) -> programm_starten -> Modell-Runde ("Steam ist
offen") - zwei Aufrufe fuers Gehirn fuer etwas, das eindeutig ist. Jetzt erkennt Nova solche Befehle selbst:

- "oeffne/starte X", "mach X auf" (kurz, ein Ziel, kein "und"/"dann") -> Werkzeug programm_starten direkt
  (mit denselben Rechte-Rueckfragen wie sonst). Klappt es nicht (App unbekannt), geht die Nachricht ganz normal
  ans Gehirn. Verneint der Mensch die Rueckfrage, kommt nur "Okay, dann nicht." (keine zweite Frage vom Gehirn).
  Nur EINDEUTIGE App-Namen: "starte das Spiel neu", "starte ein neues Gespraech", "starte Steam nicht",
  "starte den Timer" & Co. gehen ans Gehirn.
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
    r"(?:mir\s+)?(?P<art>das\s+|die\s+|den\s+)?(?P<ziel>[^\s,;.!?][^,;!?]{0,38}?)\s*[.!?]*$"
    r"|^mach\s+(?:mir\s+)?(?P<art2>das\s+|die\s+|den\s+)?(?P<ziel2>[^\s,;.!?][^,;!?]{0,38}?)\s+auf\s*[.!?]*$"
    r"|^(?:kannst|k(?:oe|\u00f6)nntest)\s+du\s+(?:mir\s+)?(?P<art3>das\s+|die\s+|den\s+)?"
    r"(?P<ziel3>[^\s,;.!?][^,;!?]{0,38}?)\s+(?:(?:oe|\u00f6)ffnen|starten|aufmachen)\s*[.!?]*$", re.I)
_ART_WORT = re.compile(r"^(?:spiel|programm|app|anwendung)\s+", re.I)
_VERBOTEN = re.compile(r"\b(und|dann|danach|datei|ordner|mail|e-mail|nachricht|link|webseite|seite|bild|foto|"
                       r"code|skript|projekt|einstellung\w*|weil|damit|wenn|der|dem|mit)\b", re.I)
# Nur EINDEUTIGE App-Namen gehen am Gehirn vorbei. Diese Woerter heissen: kein App-Name (oder unklar) -> das Gehirn
# entscheidet. Verneint ("starte Steam nicht"), neu/von vorne ("starte das Spiel neu", "starte Windows neu" - sonst
# startete Get-StartApps *neu* irgendeine App), ein neues Gespraech/Chat, ein/eine (etwas Neues, kein Programm),
# mein/dein (eigene Sachen, keine App).
_UNKLAR = re.compile(
    r"\b(nicht|nichts|kein\w*|nie|niemals|blo(?:ss|\u00df)|lieber|neu\w*|erneut|wieder|nochmal|noch|vorn\w*|anfang|"
    r"zur(?:ue|\u00fc)ck|ein|eine[nmrs]?|mein(?:e[nmrs]?)?|dein(?:e[nmrs]?)?|sein(?:e[nmrs]?)?|ihr(?:e[nmrs]?)?|"
    r"unser(?:e[nmrs]?)?|eue?r(?:e[nmrs]?)?|gespr(?:ae|\u00e4)ch\w*|chats?|unterhaltung\w*|konversation\w*|"
    r"sitzung\w*|verlauf\w*|thema|runde\w*|partie\w*)\b", re.I)
# Ganze Ziele, die keine App sind (Dinge, Geraete, Vorgaenge) - auch ohne Artikel.
_KEINE_APP = frozenset({"windows", "computer", "pc", "laptop", "system", "licht", "lampe", "fenster", "t\u00fcr",
                        "tuer", "tor", "augen", "auge", "mund", "musik", "download", "downloads", "timer", "aufnahme",
                        "training", "papierkorb", "browser", "internet", "spiel", "programm", "app", "anwendung"})
# Mit Artikel ("oeffne den Rechner") nur diese bekannten Windows-Apps - "starte den Timer"/"mach das Licht auf"
# sind keine Programme.
_GATTUNG_APPS = frozenset({"rechner", "taschenrechner", "editor", "explorer", "datei-explorer", "terminal",
                           "kalender", "kamera", "taskmanager", "task-manager", "systemsteuerung", "snipping tool"})
# Ein Wort eines App-Namens: Buchstaben/Ziffern, innen auch - + & ' (z.B. "Counter-Strike 2", "AT&T").
_NAMENSWORT = re.compile(r"^[^\W_][\w+&'-]*$")
# Befehle statt Programme - nie am Gehirn (und an der Rueckfrage-Begruendung) vorbei starten.
_BEFEHLE = frozenset({"format", "shutdown", "diskpart", "rm", "del", "rmdir", "rd", "erase", "taskkill", "bcdedit",
                      "cipher", "vssadmin", "wmic", "reg", "sc", "net", "restart", "reboot", "logoff", "kill"})
# Antwort, wenn der Mensch die Rueckfrage zum Starten verneint - dann nicht noch einmal ans Gehirn (das frueher
# genau dieselbe Frage nochmal stellte).
ABGELEHNT_ANTWORT = "Okay, dann nicht."
_ABGELEHNT = ("Vom Nutzer abgelehnt", "Vom Menschen nicht erlaubt")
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
    roh = (m.group("ziel") or m.group("ziel2") or m.group("ziel3") or "").strip()
    artikel = bool(m.group("art") or m.group("art2") or m.group("art3"))
    ziel = _ART_WORT.sub("", roh).strip()
    if not _eindeutige_app(ziel, artikel=artikel, art_wort=ziel != roh):
        return None
    return Aktion("starten", ziel)


def _eindeutige_app(ziel: str, artikel: bool = False, art_wort: bool = False) -> bool:
    """Ist `ziel` klar ein App-Name? Im Zweifel False - dann entscheidet das Gehirn (lieber eine Runde mehr als eine
    falsche App oder eine unnoetige Rueckfrage)."""
    woerter = ziel.split()
    if not woerter or len(woerter) > 3 or len(ziel) < 2:
        return False
    if _VERBOTEN.search(ziel) or _UNKLAR.search(ziel) or re.search(r"[\\/:@.]", ziel):
        return False
    if not all(_NAMENSWORT.match(w) for w in woerter):
        return False                                   # z.B. "-c", "-rf": Befehlsoptionen
    klein = ziel.lower()
    if klein in _KEINE_APP or woerter[0].lower() in _BEFEHLE:
        return False
    if artikel and not art_wort and klein not in _GATTUNG_APPS:
        return False                                   # "starte den Timer", "mach das Licht auf"
    return True


def abgelehnt(ausgabe) -> bool:
    """Hat der Mensch die Rueckfrage zum Starten verneint (statt dass das Starten nicht klappte)?"""
    text = str(ausgabe or "")
    return any(s in text for s in _ABGELEHNT)


def uhrzeit(jetzt: datetime | None = None) -> str:
    j = jetzt or datetime.now()
    return f"Es ist {j:%H:%M} Uhr."


def datum(jetzt: datetime | None = None) -> str:
    j = jetzt or datetime.now()
    return f"Heute ist {_TAGE[j.weekday()]}, der {j.day}. {_MONATE[j.month - 1]} {j.year}."
