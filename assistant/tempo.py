"""Tempo-Waechter: grosse Schritte statt vieler kleiner (Owner-Wunsch 19.12.2026: "um ein Vielfaches schneller").

Gemessen an Novas echten Gespraechen: eine Denk-Runde dauert nur ~1,5 s, aber einfache Aufgaben brauchten 20-200 davon -
eine Datei mit 608 Zeilen wurde in 22 einzelnen Runden gelesen, von 503 Werkzeug-Runden nutzten nur 38 mehrere
Werkzeuge zugleich. Der Waechter greift waehrend der Arbeit ein:
  1. HAEPPCHEN: dieselbe Datei zum dritten Mal stueckweise gelesen -> die ganze Datei kommt ungefragt mit (wenn sie in
     einen datei_lesen-Aufruf passt, mit dessen Rechte-Pruefung), sonst ein Hinweis auf grosse Abschnitte.
  2. EINZELSCHRITTE: mehrere kleine Schritte hintereinander -> kurzer Hinweis, sie zusammenzufassen (hoechstens
     dreimal je Antwort). Klicken/Tippen am Bildschirm zaehlt nicht - dort geht es nur nacheinander.
Haelt nie etwas an und verbietet nichts. Gilt fuer jedes Gehirn (providers/base.py: _tempo_anhaengen).
"""
from __future__ import annotations

import os
import re
from collections import Counter
from pathlib import Path
from typing import Any

HAEPPCHEN_AB = 3                        # ab dem wievielten Lesen derselben Datei
EINZELN_AB = (4, 14, 40)                # nach so vielen kleinen Einzelschritten hintereinander ein Hinweis
_KLEINE = frozenset({"shell_befehl", "datei_lesen", "ordner_auflisten", "web_abrufen", "web_suche", "erinnern",
                     "system_info", "prozesse"})

BUENDELN = ("\n\n[Tempo: {n} kleine Einzelschritte hintereinander - dein Mensch wartet. Mach den Rest in GROSSEN "
            "Schritten: alles Unabhaengige in EINER Antwort aufrufen (laeuft zusammen), mehrere Befehle in 'befehle', "
            "Untersuchen/Auswerten in EINEM 'python'-Skript, das alles Noetige auf einmal ausgibt. Weisst du schon "
            "genug, dann handle jetzt bzw. antworte.]")
GANZ = ("\n\n[Tempo: Du liest {name} Stueck fuer Stueck. Hier ist die ganze Datei auf einmal - nicht noch einmal in "
        "Teilen lesen.]\n{inhalt}")
GROSS = ("\n\n[Tempo: Du liest {name} Stueck fuer Stueck. Nimm datei_lesen (bis zu 1500 Zeilen auf einmal) oder werte "
         "sie in EINEM 'python'-Skript aus, das alles Noetige auf einmal ausgibt.]")

_DATEI = re.compile(
    r"""\bopen\(\s*[rbu]?(['"])(?P<a>[^'"\n]{1,300})\1"""
    r"""|\bPath\(\s*[rbu]?(['"])(?P<b>[^'"\n]{1,300})\3\s*\)\s*\.read_"""
    r"""|(?:^|[&|;(]\s*)(?:type|more|cat|gc|get-content)\s+(?:-(?:literal)?path\s+)?(?:"(?P<c>[^"\n]{1,300})"|(?P<d>[^\s&|;<>"]{1,300}))""",
    re.I)
_SCHREIBT = re.compile(r"""\bopen\([^)]*,\s*(?:mode\s*=\s*)?['"][rb]?[wax+]""", re.I)


def gelesene_dateien(name: str, args: Any, basis: str | None = None) -> list[str]:
    """Welche vorhandenen Dateien liest dieser Aufruf? (absolute Pfade)"""
    if not isinstance(args, dict):
        return []
    if name == "datei_lesen":
        roh, ordner = [str(args.get("pfad") or "")], basis
    elif name == "shell_befehl":
        from .shell_start import _cd_abtrennen

        text = "\n".join([str(args.get("befehl") or ""), *[str(b) for b in args.get("befehle") or []
                                                           if isinstance(args.get("befehle"), list)],
                          str(args.get("python") or "")]).strip()
        if not text or _SCHREIBT.search(text):
            return []
        text, ordner = _cd_abtrennen(text, str(args.get("arbeitsverzeichnis") or "") or basis)
        roh = [next(g for g in (m.group("a"), m.group("b"), m.group("c"), m.group("d")) if g)
               for m in _DATEI.finditer(text.replace('\\"', '"'))]
    else:
        return []
    aus = []
    for r in dict.fromkeys(x for x in roh if x):
        p = Path(os.path.expandvars(r.replace("\\\\", "\\")))
        if not p.is_absolute():
            p = Path(ordner or ".") / p
        try:
            if p.is_file():
                aus.append(str(p.resolve()))
        except OSError:
            pass
    return aus


class TempoWaechter:
    """Einer je Antwort. nach_werkzeug() liefert den Text, der an die Ausgabe gehaengt wird ('' = nichts)."""

    def __init__(self, ctx: Any = None):
        self.ctx = ctx
        self.gelesen: Counter = Counter()
        self.geliefert: set = set()
        self.einzeln = 0

    def _basis(self) -> str | None:
        w = getattr(getattr(self.ctx, "permissions", None), "workspace_root", None)
        return str(w) if w else None

    def _ganze_datei(self, pfad: str) -> str:
        from .tools.filesystem import ReadFileTool

        from .geheimnisse import ausgabe_schwaerzen, werte_schwaerzen
        from .tools.shell import schwaerzen_an

        text = ReadFileTool().run(self.ctx, pfad)        # prueft Rechte/gesperrte Dateien wie immer
        if isinstance(text, str):                        # geht an der Werkzeug-Ausgabe vorbei: hier selbst schwaerzen
            text = werte_schwaerzen(ausgabe_schwaerzen(text, pfad)[0] if schwaerzen_an(self.ctx) else text)
        return text if isinstance(text, str) and text.startswith("Inhalt von ") and "weiterlesen mit" not in text \
            and "Zeile gekuerzt" not in text else ""

    def nach_werkzeug(self, name: str, args: Any, in_runde: int = 1) -> str:
        zusatz = ""
        for pfad in gelesene_dateien(name, args, self._basis()):
            self.gelesen[pfad] += 1
            try:
                stand = (pfad, os.stat(pfad).st_mtime_ns)
            except OSError:
                continue
            if name == "datei_lesen" and int((args or {}).get("ab_zeile") or 1) <= 1:
                self.geliefert.add(stand)                # hat sie gerade am Stueck bekommen
                continue
            if self.gelesen[pfad] < HAEPPCHEN_AB or stand in self.geliefert or zusatz:
                continue
            self.geliefert.add(stand)
            try:
                inhalt = self._ganze_datei(pfad)
            except Exception:  # noqa: BLE001 - gesperrt, weg, binaer: dann eben nur der Hinweis
                inhalt = ""
            kurz = os.path.basename(pfad)
            zusatz = GANZ.format(name=kurz, inhalt=inhalt) if inhalt else GROSS.format(name=kurz)
        if in_runde > 1 or name not in _KLEINE:
            self.einzeln = 0
            return zusatz
        self.einzeln += 1
        if self.einzeln in EINZELN_AB and not zusatz:
            zusatz = BUENDELN.format(n=self.einzeln)
        return zusatz
