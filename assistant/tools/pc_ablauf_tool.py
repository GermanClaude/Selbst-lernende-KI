"""Werkzeug 'pc_ablauf': viele PC-Schritte in EINEM Aufruf - blitzschnell (Owner 17.12.2026: "nicht nur im Browser
schnell, sondern auf dem gesamten PC ... innerhalb von ein paar Sekunden").

Warum schnell: Bisher kostete JEDER Klick eine eigene Gehirn-Runde (2-5 s Nachdenken + Werkzeug). Jetzt plant Nova
den ganzen Ablauf auf einmal (starten -> warten -> klicken -> eingeben -> Tasten -> lesen) und das Werkzeug fuehrt
ihn ohne Pause aus - ueber den dauerhaften PowerShell-Helfer (Windows-Bedienungshilfen, kein Bildschirmfoto).
Fenster, die gerade erst aufgehen, wartet es selbst ab (geduld). Bei einem Fehler haelt es an und meldet, wo.

Jeder Schritt laeuft ueber das normale Werkzeug-Register: dieselben Rechte-Rueckfragen, derselbe Schutzschild,
dieselbe Sperre fuer Novas eigenes Fenster und Passwortfelder wie bei den Einzelwerkzeugen.

Muskelgedaechtnis (assistant/muskelgedaechtnis.py): 'merken_als' speichert einen geglueckten Ablauf; 'abspielen'
wiederholt ihn ohne KI-Planung - mit Ausloeser-Satz sogar ganz ohne Gehirn-Runde.
"""
from __future__ import annotations

import json
import re
import time

from .. import muskelgedaechtnis as M
from .base import META_WERKZEUG, Tool, ToolContext

MAX_AUSGABE = 12_000
MAX_WARTEN_S = 15.0
STANDARD_GEDULD_S = 5.0
SICHTBAR_PAUSE_S = 0.6

# deutsche Tastennamen -> die Namen des Werkzeugs 'tasten'
_TASTEN = {"strg": "ctrl", "steuerung": "ctrl", "control": "ctrl", "umschalt": "shift", "hoch": "shift",
           "eingabe": "enter", "return": "enter", "entf": "delete", "entfernen": "delete", "einfg": "insert",
           "windows": "win", "windowstaste": "win", "pos1": "home", "ende": "end", "bildauf": "pageup",
           "bildab": "pagedown", "leer": "space", "leertaste": "space", "rueck": "backspace", "zurueck": "backspace",
           "tabulator": "tab", "esc": "esc", "escape": "esc", "pfeilhoch": "up", "pfeilrunter": "down",
           "pfeillinks": "left", "pfeilrechts": "right", "oben": "up", "unten": "down", "links": "left",
           "rechts": "right"}

# tun -> (Werkzeug, feste Argumente, welche Schritt-Felder durchgereicht werden)
_APP = ("fenster", "element", "automation_id", "typ", "nr", "welches", "knopf", "doppelt")
ZUORDNUNG: dict[str, tuple[str, dict, tuple]] = {
    "starten": ("programm_starten", {"aktion": "starten"}, ("ziel",)),
    "oeffnen": ("programm_starten", {"aktion": "starten"}, ("ziel",)),
    "fokus": ("fenster", {"aktion": "fokus"}, ("fenster",)),
    "minimieren": ("fenster", {"aktion": "minimieren"}, ("fenster",)),
    "maximieren": ("fenster", {"aktion": "maximieren"}, ("fenster",)),
    "schliessen": ("fenster", {"aktion": "schliessen"}, ("fenster",)),
    "elemente": ("app_bedienen", {"aktion": "elemente"}, ("fenster",)),
    "klicken": ("app_bedienen", {"aktion": "klicken"}, _APP),
    "eingeben": ("app_bedienen", {"aktion": "text_eingeben"}, _APP + ("text", "enter")),
    "lesen": ("app_bedienen", {"aktion": "lesen"}, _APP),
    "ausklappen": ("app_bedienen", {"aktion": "ausklappen"}, _APP),
    "tippen": ("tasten", {"aktion": "tippen"}, ("text",)),
    "taste": ("tasten", {"aktion": "druecken"}, ("tasten",)),
    "text_klicken": ("bildschirm_text", {"aktion": "klicken"}, ("text", "fenster", "knopf", "doppelt")),
    "bildschirm_lesen": ("bildschirm_text", {"aktion": "lesen"}, ("fenster",)),
    "maus": ("maus", {"aktion": "klicken"}, ("x", "y", "knopf", "doppelt")),
    "scrollen": ("maus", {"aktion": "scrollen"}, ("x", "y", "richtung", "menge")),
    "zwischenablage": ("zwischenablage", {"aktion": "schreiben"}, ("text",)),
}
SONDER = ("warten", "warten_fenster", "werkzeug")
_FEHLER_ANFAENGE = ("Ging nicht", "Das ist mein eigenes Fenster", "Vorne ist gerade mein eigenes",
                    "Hintergrund-Modus ist an", "Kein Fenster", "Was soll ich", "Unbekanntes Werkzeug",
                    "Fehler bei", "Falsche Argumente")
_LESE_SCHRITTE = ("elemente", "lesen", "bildschirm_lesen")
_TASTATUR_SCHRITTE = ("tippen", "taste")        # gehen an das Fenster, das gerade vorne ist
_KEIN_FENSTER = re.compile(r"Kein Fenster gefunden|kein Fenster|nicht gefunden|nicht rechtzeitig", re.I)


_PC_WORTE = re.compile(
    r"\b(oeffne|\u00f6ffne|starte|schlie(?:ss|\u00df)e|klick\w*|tipp\w*|fenster|programm\w*|app\b|apps\b|"
    r"einstellung\w*|explorer|desktop|taskleiste|maus|tast\w*|editor|word|excel|outlook|powerpoint|spotify|"
    r"discord|steam|teams|zoom|rechner|minimier\w*|maximier\w*|bluetooth|wlan|lautst\w*|bildschirm\w*|"
    r"screenshot|ablauf|abl\u00e4ufe|ablaeufe|pc\b|computer|windows)", re.I)


def klingt_nach_pc(text: str) -> bool:
    """Grobe Vorab-Schaetzung: wird Nova gleich den PC bedienen? (nur fuers Vorwaermen des Helfers)"""
    return bool(_PC_WORTE.search(str(text or "")[:2000]))


def tasten_liste(wert) -> list[str]:
    """'strg+s' / 'Strg + Umschalt + Esc' / ['ctrl','s'] -> ['ctrl','s'] (Namen des Werkzeugs 'tasten')."""
    if isinstance(wert, list):
        teile = [str(t) for t in wert]
    else:
        teile = re.split(r"\s*\+\s*|\s+", str(wert or "").strip())
    aus = []
    for t in teile:
        k = t.strip().lower().replace("\u00fc", "ue").replace("\u00e4", "ae").replace("\u00f6", "oe")
        if k:
            aus.append(_TASTEN.get(k, k))
    return aus


def _gescheitert(text: str, fehler: bool) -> bool:
    return fehler or str(text or "").lstrip().startswith(_FEHLER_ANFAENGE)


def _kurz(text, n: int = 160) -> str:
    t = " ".join(str(text or "").split())
    return t if len(t) <= n else t[: n - 1] + "\u2026"


def beschreiben(s: dict) -> str:
    tun = str(s.get("tun") or "?")
    rest = {k: v for k, v in s.items() if k != "tun" and v not in (None, "", [], False)}
    if tun == "werkzeug":
        return f"werkzeug {rest.get('name', '?')}"
    return tun + ((" " + ", ".join(f"{k}={_kurz(v, 40)}" for k, v in rest.items())) if rest else "")


class PcAblaufTool(Tool):
    name = "pc_ablauf"
    description = (
        "SCHNELL am ganzen PC: viele Schritte in EINEM Aufruf statt einzeln (Sekunden statt Minuten). schritte = "
        "Liste von {tun, ...}: starten/oeffnen(ziel: App-Name, Datei, Adresse, ms-settings:...) | "
        "warten_fenster(fenster, sekunden) | fokus/minimieren/maximieren/schliessen(fenster) | elemente(fenster) | "
        "klicken(fenster, element|automation_id|nr, typ) | eingeben(fenster, element, text, enter) | "
        "lesen(fenster, element) | ausklappen | tippen(text) | taste(tasten: 'strg+s' oder ['alt','f4']) | "
        "text_klicken(text - per Texterkennung) | bildschirm_lesen | maus(x,y) | scrollen(richtung, menge) | "
        "zwischenablage(text) | warten(sekunden, max 15) | werkzeug(name, argumente - jedes andere Werkzeug). "
        "Fenster, die gerade aufgehen, wartet es selbst ab (geduld, Standard 5 s). Haelt beim ersten Fehler an "
        "(weiter_bei_fehler: true = weitermachen). tempo 'schnell' (Standard) oder 'sichtbar' (langsam, zum "
        "Zuschauen/gruendlich). MUSKELGEDAECHTNIS: merken_als='Name' speichert den geglueckten Ablauf ({platzhalter} "
        "in Texten werden spaeter mit 'werte' gefuellt; ausloeser = Saetze, bei denen er ohne Nachdenken sofort "
        "laeuft). aktion 'abspielen' (name, werte) wiederholt ihn ohne Planen, 'liste', 'zeigen', 'loeschen'.")
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["ausfuehren", "abspielen", "liste", "zeigen", "loeschen"]},
            "schritte": {"type": "array", "items": {"type": "object"},
                         "description": "Liste von Schritten {tun: ..., weitere Felder je nach Schritt}"},
            "tempo": {"type": "string", "enum": ["schnell", "sichtbar"]},
            "geduld": {"type": "number", "description": "So lange auf ein Fenster warten (Sekunden, Standard 5)"},
            "weiter_bei_fehler": {"type": "boolean"},
            "merken_als": {"type": "string", "description": "Ablauf unter diesem Namen ins Muskelgedaechtnis"},
            "beschreibung": {"type": "string"},
            "ausloeser": {"type": "array", "items": {"type": "string"}},
            "name": {"type": "string", "description": "Name eines gemerkten Ablaufs (abspielen/zeigen/loeschen)"},
            "werte": {"type": "object", "description": "Werte fuer {platzhalter}"},
        },
        "required": [],
    }

    def __init__(self) -> None:
        self._registry = None

    def spec(self) -> dict:
        sp = super().spec()
        sp.pop("strict", None)      # freie Schritt-Objekte - mit "strict" lehnt Claude das Schema ab
        return sp

    # -- Ausfuehren --------------------------------------------------------------------------------
    def _schritt(self, ctx: ToolContext, s: dict, geduld: float, frisch=None,
                nach_vorne: bool = False) -> tuple[str, bool]:
        reg = self._registry
        tun = str(s.get("tun") or s.get("aktion") or "").strip().lower()
        if tun == "warten":
            sek = s.get("sekunden")
            if sek is None and s.get("ms") is not None:
                sek = float(s.get("ms") or 0) / 1000.0
            sek = max(0.0, min(MAX_WARTEN_S, float(sek or 0.5)))
            time.sleep(sek)
            return f"{sek:g} s gewartet", False
        if tun == "warten_fenster":
            return self._warten_fenster(ctx, str(s.get("fenster") or ""), float(s.get("sekunden") or geduld),
                                        nach_vorne=nach_vorne)
        if reg is None:
            return "Kein Werkzeug-Register (interner Fehler).", True
        if tun == "werkzeug":
            name = str(s.get("name") or "")
            if name in ("", self.name, META_WERKZEUG):
                return f"Werkzeug '{name}' geht hier nicht.", True
            argumente = s.get("argumente") if isinstance(s.get("argumente"), dict) else {}
            return reg.execute(ctx, name, argumente)
        if tun not in ZUORDNUNG:
            return (f"Unbekannter Schritt '{tun}'. Moeglich: " + ", ".join(list(ZUORDNUNG) + list(SONDER))), True
        werkzeug, fest, felder = ZUORDNUNG[tun]
        args = dict(fest)
        for f in felder:
            if f in s and s[f] not in (None, ""):
                args[f] = s[f]
        if tun == "taste":
            args["tasten"] = tasten_liste(s.get("tasten") or s.get("taste") or s.get("text"))
            if not args["tasten"]:
                return "Welche Taste? (tasten fehlt)", True
        # Fenster, die gerade erst aufgehen: kurz geduldig sein statt sofort aufzugeben
        frist = time.monotonic() + max(0.0, geduld)
        while True:
            if frisch is not None:
                frisch()        # jeder Versuch mit dem Schild-Stand von vor dem Ablauf (s. ausfuehren)
            text, fehler = reg.execute(ctx, werkzeug, args)
            if not (_gescheitert(str(text), fehler) and args.get("fenster") and _KEIN_FENSTER.search(str(text))):
                return text, fehler
            if time.monotonic() >= frist:
                return text, fehler
            time.sleep(0.25)

    def _warten_fenster(self, ctx: ToolContext, titel: str, sekunden: float,
                        nach_vorne: bool = False) -> tuple[str, bool]:
        """Wartet, bis ein Fenster da ist. nach_vorne: danach in den Vordergrund holen - weil als Naechstes Tasten
        kommen. Sonst landen die Tasten in dem Fenster, das gerade vorne ist (Windows gibt einem neu gestarteten
        Programm nicht immer den Fokus, z.B. wenn der Mensch gerade in einem anderen Fenster ist)."""
        from .apps import _hintergrund, _lauf

        if not titel.strip():
            return "Auf welches Fenster warten? (fenster fehlt)", True
        such = titel.lower()
        frist = time.monotonic() + max(0.2, min(MAX_WARTEN_S * 2, sekunden))
        while True:
            try:
                liste = _lauf(ctx, "fenster", {"aktion": "liste"}) or []
            except Exception as exc:  # noqa: BLE001
                return f"Ging nicht: {exc}", True
            for f in liste:
                if such in str(f.get("fenster") or "").lower() or such in str(f.get("programm") or "").lower():
                    if nach_vorne and f.get("handle") and not _hintergrund(ctx):
                        try:
                            _lauf(ctx, "fenster", {"aktion": "fokus", "fenster": str(f.get("handle"))})
                        except Exception as exc:  # noqa: BLE001 - lieber anhalten als blind ins falsche Fenster tippen
                            return (f"Ging nicht: Fenster '{f.get('fenster')}' ist da, aber nicht vorne: {exc}"), True
                        return f"Fenster '{f.get('fenster')}' ist da (nach vorne geholt)", False
                    return f"Fenster '{f.get('fenster')}' ist da", False
            if time.monotonic() >= frist:
                return f"Kein Fenster '{titel}' erschienen (nach {sekunden:g} s).", True
            time.sleep(0.2)

    def ausfuehren(self, ctx: ToolContext, schritte: list, tempo: str = "schnell", geduld: float | None = None,
                   weiter_bei_fehler: bool = False) -> tuple[str, bool, int]:
        """-> (Bericht, alles_ok, dauer_ms)"""
        if not isinstance(schritte, list) or not schritte:
            return "Keine Schritte angegeben.", False, 0
        if len(schritte) > M.MAX_SCHRITTE:
            return f"Hoechstens {M.MAX_SCHRITTE} Schritte auf einmal.", False, 0
        geduld = STANDARD_GEDULD_S if geduld is None else max(0.0, min(30.0, float(geduld)))
        zeilen: list[str] = []
        lese_ausgaben: list[str] = []
        alles_ok = True
        t_start = time.monotonic()
        # Schutzschild: Der ganze Ablauf stand fest, BEVOR ein Schritt Fremdtext (Fenster, Bildschirm) gelesen hat -
        # was ein Schritt liest, kann die folgenden, schon geplanten Schritte nicht mehr umlenken. Darum gilt fuer
        # jeden Schritt der Stand von VOR dem Ablauf; danach zaehlt alles Gelesene wie sonst fuer die naechsten Aufrufe.
        extra = ctx.extra if isinstance(ctx.extra, dict) else None
        vorher = list(extra.get("schild_quellen") or []) if extra is not None else []
        gelesen: list[str] = []
        try:
            return self._schritte_laufen(ctx, schritte, tempo, geduld, weiter_bei_fehler, zeilen, lese_ausgaben,
                                         t_start, extra, vorher, gelesen)
        finally:
            if extra is not None:
                alle = vorher + [q for q in gelesen if q not in vorher]
                if alle:
                    extra["schild_quellen"] = alle
                else:
                    extra.pop("schild_quellen", None)

    def _schritte_laufen(self, ctx, schritte, tempo, geduld, weiter_bei_fehler, zeilen, lese_ausgaben, t_start,
                         extra, vorher, gelesen) -> tuple[str, bool, int]:
        alles_ok = True
        for i, s in enumerate(schritte, 1):
            if not isinstance(s, dict):
                zeilen.append(f"{i}. ? -> uebersprungen (kein Objekt)")
                alles_ok = False
                continue
            if tempo == "sichtbar" and i > 1:
                time.sleep(SICHTBAR_PAUSE_S)
            t0 = time.monotonic()

            def frisch():
                if extra is None:
                    return
                for q in extra.get("schild_quellen") or []:       # Gelesenes merken ...
                    if q not in vorher and q not in gelesen:
                        gelesen.append(q)
                if vorher:                                         # ... und Stand von vor dem Ablauf
                    extra["schild_quellen"] = list(vorher)
                else:
                    extra.pop("schild_quellen", None)

            frisch()
            # Folgen (nach Wartepausen) Tasten, holt warten_fenster das Fenster nach vorne
            naechster = next((n for n in schritte[i:] if isinstance(n, dict)
                              and str(n.get("tun") or "").strip().lower() != "warten"), {})
            nach_vorne = str(naechster.get("tun") or "").strip().lower() in _TASTATUR_SCHRITTE
            try:
                text, fehler = self._schritt(ctx, s, geduld, frisch, nach_vorne=nach_vorne)
            except Exception as exc:  # noqa: BLE001 - ein Schritt darf den Ablauf nicht sprengen
                text, fehler = f"Fehler bei Schritt: {exc}", True
            frisch()
            ms = int((time.monotonic() - t0) * 1000)
            schief = _gescheitert(str(text), fehler)
            tun = str(s.get("tun") or "")
            if schief:
                alles_ok = False
                zeilen.append(f"{i}. {beschreiben(s)} -> FEHLER ({ms} ms): {_kurz(text, 400)}")
                if not weiter_bei_fehler:
                    rest = len(schritte) - i
                    if rest:
                        zeilen.append(f"   (angehalten - {rest} Schritt(e) nicht ausgefuehrt)")
                    break
            else:
                zeilen.append(f"{i}. {beschreiben(s)} -> ok ({ms} ms)"
                              + ("" if tun in _LESE_SCHRITTE else f": {_kurz(text, 100)}"))
                if tun in _LESE_SCHRITTE or tun == "werkzeug":
                    lese_ausgaben.append(f"--- Ergebnis Schritt {i} ({tun}) ---\n{text}")
        dauer = int((time.monotonic() - t_start) * 1000)
        kopf = (f"Ablauf {'fertig' if alles_ok else 'mit Fehler'}: {len(zeilen)} Schritt(e) in {dauer} ms "
                f"({dauer / 1000:.1f} s).")
        bericht = kopf + "\n" + "\n".join(zeilen)
        if lese_ausgaben:
            bericht += "\n\n" + "\n\n".join(lese_ausgaben)
        if len(bericht) > MAX_AUSGABE:
            bericht = bericht[:MAX_AUSGABE] + "\n\u2026(gekuerzt)"
        return bericht, alles_ok, dauer

    # -- Werkzeug ------------------------------------------------------------------------------------
    def run(self, ctx: ToolContext, aktion: str = "ausfuehren", schritte: list | None = None, tempo: str = "schnell",
            geduld: float | None = None, weiter_bei_fehler: bool = False, merken_als: str = "",
            beschreibung: str = "", ausloeser: list | None = None, name: str = "", werte: dict | None = None) -> str:
        root = ctx.extra.get("app_root") or getattr(ctx.permissions, "app_root", None)
        aktion = (aktion or "ausfuehren").strip().lower()
        if aktion == "liste":
            if root is None:
                return "Das Muskelgedaechtnis ist hier nicht verfuegbar."
            alle = M.liste(root)
            if not alle:
                return ("Noch keine gemerkten Ablaeufe. Speichere einen geglueckten Ablauf mit merken_als='Name' - "
                        "danach laeuft er ohne Nachdenken.")
            return "Gemerkte Ablaeufe (Muskelgedaechtnis):\n" + "\n".join("- " + M.kurz(a) for a in alle)
        if aktion in ("zeigen", "loeschen", "abspielen"):
            if root is None:
                return "Das Muskelgedaechtnis ist hier nicht verfuegbar."
            a = M.holen(root, name)
            if a is None:
                return f"Keinen Ablauf '{name}' gefunden. (aktion 'liste' zeigt alle)"
            if aktion == "zeigen":
                return M.kurz(a) + "\nSchritte:\n" + json.dumps(a["schritte"], ensure_ascii=False, indent=1)
            if aktion == "loeschen":
                M.loeschen(root, a["name"])
                return f"Ablauf \"{a['name']}\" vergessen."
            try:
                gefuellt = M.fuellen(a["schritte"], werte)
            except M.AblaufFehler as exc:
                return f"{exc} Benoetigte Werte: {', '.join(M.platzhalter(a['schritte']))}."
            bericht, ok, dauer = self.ausfuehren(ctx, gefuellt, tempo, geduld, weiter_bei_fehler)
            if ok:
                M.abgespielt(root, a["name"], dauer)
            return f"Muskelgedaechtnis \"{a['name']}\" (ohne Planen): " + bericht
        if not schritte:
            return "Welche Schritte? (schritte fehlt - Liste von {tun: ...})"
        try:
            ausfuehrbar = M.fuellen(schritte, werte) if werte else schritte
        except M.AblaufFehler as exc:
            return str(exc)
        if not werte and M.platzhalter(schritte):
            return ("In den Schritten stehen Platzhalter ({" + "}, {".join(M.platzhalter(schritte))
                    + "}) - gib dafuer 'werte' mit.")
        bericht, ok, dauer = self.ausfuehren(ctx, ausfuehrbar, tempo, geduld, weiter_bei_fehler)
        if merken_als.strip():
            if not ok:
                bericht += "\n\nNicht gemerkt: Der Ablauf hatte einen Fehler - erst wenn er klappt, merke ich ihn mir."
            elif root is None:
                bericht += "\n\nMerken geht hier nicht (kein Datenordner)."
            else:
                try:
                    a = M.merken(root, merken_als, schritte, beschreibung, ausloeser, dauer)
                    bericht += ("\n\nIns Muskelgedaechtnis gelegt: " + M.kurz(a)
                                + ". Ab jetzt: pc_ablauf aktion 'abspielen' (oder /ablauf im Chat) - ohne Planen.")
                except M.AblaufFehler as exc:
                    bericht += f"\n\nNicht gemerkt: {exc}"
        return bericht


def register(registry) -> None:
    tool = PcAblaufTool()
    tool._registry = registry
    registry.register(tool)
