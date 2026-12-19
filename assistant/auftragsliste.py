"""Auftragsliste: Novas dauerhaftes Gedaechtnis fuer Auftraege - mit Strichliste (Owner-Wunsch 17.12.2026).

Owner: "wenn ich ueber Nacht mehrere Auftraege gebe, kann sie teilweise nicht mal einen dauerhaft verfolgen ...
dass sie sich das merkt, sich - nicht jede Nachricht, aber hoechstens alle 10 Nachrichten - wieder ins Gedaechtnis
ruft, was sie noch offen hat, eine Strichliste fuehrt, was sie schon hat und was nicht ... den Nutzer an
Unfertiges erinnert, Listen fuer ihn macht ... offene Punkte streicht und sich merkt, wenn der Nutzer einen Punkt
gestrichen hat ... abschaltbar." und: "bei groesseren Projekten ueber Telegram oder den Chat kurze Zwischenstaende
mit To-do-Liste: was schon gemacht ist, was noch zu tun ist, was auf dem Plan steht - an- und ausschaltbar".

Bisher gab es dafuer nichts Dauerhaftes: AFK-Notizen lebten nur im Speicher, die Auftrags-Mappe war ein Hinweis an
das Modell, eigene Dateien zu schreiben. Jetzt:
  * data/auftragsliste.json (Nutzerdaten, vom Update nie angefasst; atomar geschrieben): Auftraege mit Punkten,
    jeder Punkt offen / in Arbeit / erledigt / geplant / gestrichen; Zwischenstaende; wer was gestrichen hat.
  * Vom MENSCHEN Gestrichenes merkt sich die Liste (Text normalisiert): Nova kann es nicht still wieder aufnehmen.
  * Text fuer den Erinnerungs-Hinweis (alle N Nachrichten, jede AFK-Runde), fuer Zwischenstaende (Chat/Telegram)
    und fuer die Anzeige im Reiter "Auftraege".
Das Gehirn arbeitet ueber das Werkzeug "auftragsliste"; der Mensch im Reiter. Alles ohne Netz, threadsicher.
"""
from __future__ import annotations

import json
import re
import secrets
import threading
import time
from pathlib import Path
from typing import Any, Callable

DATEI = "auftragsliste.json"
STATUS_AUFTRAG = ("offen", "in_arbeit", "erledigt", "gestrichen")
STATUS_PUNKT = ("offen", "in_arbeit", "erledigt", "geplant", "gestrichen")
MAX_AUFTRAEGE = 200
MAX_PUNKTE = 100
MAX_TEXT = 500
MAX_STAENDE = 30
MAX_GESTRICHEN = 500
ERLEDIGT_AUFHEBEN_TAGE = 14        # erledigte/gestrichene Auftraege so lange in der Liste, dann ins Archiv

SYMBOL = {"offen": "\u2b1c", "in_arbeit": "\U0001f504", "erledigt": "\u2705", "geplant": "\U0001f5d3\ufe0f",
          "gestrichen": "\u274c"}


class AuftragFehler(ValueError):
    """Verstaendliche Meldung fuer Gehirn und Mensch."""


def _text(v: Any, grenze: int = MAX_TEXT) -> str:
    return " ".join(str(v if v is not None else "").split())[:grenze]


def normal(text: str) -> str:
    """Fuer 'ist das derselbe Punkt?': klein, ohne Satzzeichen, Umlaute vereinheitlicht."""
    t = str(text or "").lower()
    for a, b in (("\u00e4", "ae"), ("\u00f6", "oe"), ("\u00fc", "ue"), ("\u00df", "ss")):
        t = t.replace(a, b)
    return " ".join(re.findall(r"[a-z0-9]+", t))


def _aehnlich(a: str, b: str) -> bool:
    na, nb = normal(a), normal(b)
    if not na or not nb:
        return False
    if na == nb or (len(na) > 12 and (na in nb or nb in na)):
        return True
    wa, wb = set(na.split()), set(nb.split())
    return len(wa) >= 3 and len(wa & wb) / max(len(wa), len(wb)) >= 0.8


_AUFZAEHLUNG = re.compile(r"(?m)(^|\s)(\d{1,2}[.)]|[-*\u2022])\s+\S")
_NACHT = re.compile(r"(?i)\b(ueber|\u00fcber) nacht\b|\bwaehrend ich (schlafe|weg bin)|\bw\u00e4hrend ich (schlafe|weg bin)"
                    r"|\bschlafen gehe\b|\bgehe (gleich )?schlafen\b|\bmehrere (auftr|aufgab)|\bbis morgen\b"
                    r"|\bwhile i(?:'m| am) (asleep|away)\b|\bovernight\b")


def mehrere_auftraege(text: str) -> bool:
    """Sieht die Nachricht nach mehreren Auftraegen oder Arbeit ueber Nacht aus? (dann gleich die Strichliste)"""
    t = str(text or "")
    if len(t) < 25:
        return False
    return len(_AUFZAEHLUNG.findall(t)) >= 2 or bool(_NACHT.search(t))


class Auftragsliste:
    """Die Liste auf der Platte. Jede Aenderung wird sofort gespeichert (ein Absturz verliert nichts)."""

    def __init__(self, root: Path | str | None, uhr: Callable[[], float] = time.time,
                 bei_aenderung: Callable[[dict, str], None] | None = None):
        self.root = Path(root) if root else None
        self._uhr = uhr
        self._lock = threading.RLock()
        self.bei_aenderung = bei_aenderung
        self.daten: dict = {"version": 1, "auftraege": [], "gestrichen": [], "erinnerung": {"seit": 0}}
        self._laden()

    # ------------------------------------------------------------------ Ablage
    def pfad(self) -> Path | None:
        return (self.root / "data" / DATEI) if self.root else None

    def _laden(self) -> None:
        p = self.pfad()
        if p is None or not p.is_file():
            return
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            try:
                p.replace(p.with_suffix(".kaputt.json"))   # nicht ueberschreiben, aufheben
            except OSError:
                pass
            return
        if isinstance(d, dict) and isinstance(d.get("auftraege"), list):
            d.setdefault("gestrichen", [])
            d.setdefault("erinnerung", {"seit": 0})
            self.daten = d

    def _speichern(self) -> None:
        p = self.pfad()
        if p is None:
            return
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.daten, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(p)
        except OSError:
            pass

    def _geaendert(self, auftrag: dict | None, anlass: str) -> None:
        self._aufraeumen()
        self._speichern()
        if self.bei_aenderung is not None and auftrag is not None:
            try:
                self.bei_aenderung(auftrag, anlass)
            except Exception:  # noqa: BLE001 - Anzeige/Telegram darf die Liste nie stoeren
                pass

    def _aufraeumen(self) -> None:
        jetzt = self._uhr()
        grenze = jetzt - ERLEDIGT_AUFHEBEN_TAGE * 86400
        a = self.daten["auftraege"]
        a[:] = [x for x in a if x["status"] in ("offen", "in_arbeit") or x.get("geaendert", jetzt) > grenze]
        del a[:-MAX_AUFTRAEGE]
        del self.daten["gestrichen"][:-MAX_GESTRICHEN]

    # ------------------------------------------------------------------ Suchen
    def _auftrag(self, wer: Any) -> dict:
        w = _text(wer, 200)
        if not w:
            offen = self.offene()
            if len(offen) == 1:
                return offen[0]
            raise AuftragFehler("Welcher Auftrag? Gib die Kennung oder den Titel an.")
        for a in self.daten["auftraege"]:
            if a["id"] == w:
                return a
        for a in reversed(self.daten["auftraege"]):
            if normal(a["titel"]) == normal(w):
                return a
        treffer = [a for a in reversed(self.daten["auftraege"]) if _aehnlich(a["titel"], w)
                   or normal(w) in normal(a["titel"])]
        if treffer:
            return treffer[0]
        raise AuftragFehler(f"Keinen Auftrag \u201e{w}\u201c gefunden.")

    @staticmethod
    def _punkt(auftrag: dict, wer: Any) -> dict:
        w = _text(wer, 300)
        if w.isdigit():
            n = int(w)
            if 1 <= n <= len(auftrag["punkte"]):
                return auftrag["punkte"][n - 1]
        for p in auftrag["punkte"]:
            if p["id"] == w:
                return p
        for p in auftrag["punkte"]:
            if normal(p["text"]) == normal(w):
                return p
        for p in auftrag["punkte"]:
            if _aehnlich(p["text"], w) or (len(normal(w)) >= 4 and normal(w) in normal(p["text"])):
                return p
        raise AuftragFehler(f"Keinen Punkt \u201e{w}\u201c in \u201e{auftrag['titel']}\u201c gefunden.")

    def vom_menschen_gestrichen(self, text: str) -> dict | None:
        for g in reversed(self.daten["gestrichen"]):
            if g.get("von") == "mensch" and _aehnlich(g["text"], text):
                return g
        return None

    # ------------------------------------------------------------------ Aendern
    def anlegen(self, titel: str, punkte: list | None = None, beschreibung: str = "", quelle: str = "chat",
                faden: str = "") -> dict:
        titel = _text(titel, 160)
        if not titel:
            raise AuftragFehler("Der Auftrag braucht einen Titel.")
        with self._lock:
            g = self.vom_menschen_gestrichen(titel)
            if g is not None:
                raise AuftragFehler(f"Dein Mensch hat \u201e{g['text']}\u201c gestrichen"
                                    + (f" ({g['grund']})" if g.get("grund") else "")
                                    + " \u2013 nicht wieder aufnehmen, au\u00dfer er will es ausdr\u00fccklich.")
            for a in self.offene():
                if _aehnlich(a["titel"], titel):
                    for p in punkte or []:
                        self._punkt_anfuegen(a, p)
                    self._geaendert(a, "ergaenzt")
                    return a
            jetzt = self._uhr()
            a = {"id": secrets.token_hex(3), "titel": titel, "beschreibung": _text(beschreibung, 2000),
                 "status": "offen", "erstellt": jetzt, "geaendert": jetzt, "quelle": _text(quelle, 20),
                 "faden": _text(faden, 40), "punkte": [], "staende": []}
            for p in punkte or []:
                self._punkt_anfuegen(a, p)
            self.daten["auftraege"].append(a)
            self._geaendert(a, "angelegt")
            return a

    def _punkt_anfuegen(self, auftrag: dict, text: Any, status: str = "offen") -> dict | None:
        t = _text(text.get("text") if isinstance(text, dict) else text)
        if not t:
            return None
        if isinstance(text, dict) and text.get("status") in STATUS_PUNKT:
            status = text["status"]
        if self.vom_menschen_gestrichen(t) is not None:
            return None                                  # vom Menschen gestrichen: still nicht wieder aufnehmen
        for p in auftrag["punkte"]:
            if _aehnlich(p["text"], t):
                return p
        if len(auftrag["punkte"]) >= MAX_PUNKTE:
            raise AuftragFehler(f"H\u00f6chstens {MAX_PUNKTE} Punkte je Auftrag.")
        p = {"id": secrets.token_hex(2), "text": t, "status": status, "geaendert": self._uhr()}
        auftrag["punkte"].append(p)
        return p

    def punkt_dazu(self, wer: Any, text: str, status: str = "offen") -> dict:
        with self._lock:
            a = self._auftrag(wer)
            g = self.vom_menschen_gestrichen(text)
            if g is not None:
                raise AuftragFehler(f"Diesen Punkt hat dein Mensch gestrichen (\u201e{g['text']}\u201c"
                                    + (f", Grund: {g['grund']}" if g.get("grund") else "") + ").")
            p = self._punkt_anfuegen(a, text, status if status in STATUS_PUNKT else "offen")
            if p is None:
                raise AuftragFehler("Leerer Punkt.")
            if a["status"] == "erledigt" and p["status"] in ("offen", "in_arbeit"):
                a["status"] = "offen"
            a["geaendert"] = self._uhr()
            self._geaendert(a, "punkt")
            return p

    def punkt_setzen(self, wer: Any, punkt: Any, status: str, *, von: str = "nova", grund: str = "") -> dict:
        if status not in STATUS_PUNKT:
            raise AuftragFehler(f"Status muss einer von {', '.join(STATUS_PUNKT)} sein.")
        with self._lock:
            a = self._auftrag(wer)
            p = self._punkt(a, punkt)
            p["status"], p["geaendert"] = status, self._uhr()
            if status == "gestrichen":
                p["gestrichen_von"], p["grund"] = von, _text(grund, 200)
                self._merken_gestrichen(p["text"], von, grund, a["titel"])
            elif status == "erledigt":
                p["erledigt_am"] = self._uhr()
            if status == "in_arbeit" and a["status"] == "offen":
                a["status"] = "in_arbeit"
            if status in ("offen", "in_arbeit") and a["status"] == "erledigt":
                a["status"] = "in_arbeit"
            a["geaendert"] = self._uhr()
            alle_fertig = a["punkte"] and all(x["status"] in ("erledigt", "gestrichen") for x in a["punkte"])
            if alle_fertig and a["status"] != "erledigt" and von == "nova":
                a["status"] = "erledigt"
                a["erledigt_am"] = self._uhr()
                self._geaendert(a, "fertig")
            else:
                self._geaendert(a, "abgehakt" if status == "erledigt" else status)
            return p

    def _merken_gestrichen(self, text: str, von: str, grund: str, auftrag: str = "") -> None:
        self.daten["gestrichen"].append({"text": _text(text, 300), "von": "mensch" if von == "mensch" else "nova",
                                         "grund": _text(grund, 200), "auftrag": _text(auftrag, 160),
                                         "am": self._uhr()})

    def auftrag_setzen(self, wer: Any, status: str, *, von: str = "nova", grund: str = "") -> dict:
        if status not in STATUS_AUFTRAG:
            raise AuftragFehler(f"Status muss einer von {', '.join(STATUS_AUFTRAG)} sein.")
        with self._lock:
            a = self._auftrag(wer)
            a["status"], a["geaendert"] = status, self._uhr()
            if status == "gestrichen":
                a["gestrichen_von"], a["grund"] = von, _text(grund, 200)
                self._merken_gestrichen(a["titel"], von, grund, a["titel"])
            if status == "erledigt":
                a["erledigt_am"] = self._uhr()
                for p in a["punkte"]:
                    if p["status"] in ("offen", "in_arbeit") and von == "mensch":
                        p["status"] = "erledigt"
            self._geaendert(a, "fertig" if status == "erledigt" else status)
            return a

    def stand(self, wer: Any, text: str) -> dict:
        """Zwischenstand festhalten (geht als Zwischenstand an Chat/Telegram, wenn eingeschaltet)."""
        t = _text(text, 1000)
        if not t:
            raise AuftragFehler("Der Zwischenstand ist leer.")
        with self._lock:
            a = self._auftrag(wer)
            a["staende"].append({"text": t, "am": self._uhr()})
            del a["staende"][:-MAX_STAENDE]
            if a["status"] == "offen":
                a["status"] = "in_arbeit"
            a["geaendert"] = self._uhr()
            self._geaendert(a, "stand")
            return a

    def loeschen(self, wer: Any) -> None:
        with self._lock:
            a = self._auftrag(wer)
            self.daten["auftraege"] = [x for x in self.daten["auftraege"] if x is not a]
            self._speichern()

    def im_zeitraum_loeschen(self, von: float, bis: float, faden: str) -> int:
        """Auftraege, die in geloeschten Nachrichten dieses Chats angelegt wurden, mitloeschen - sonst wuerde Nova
        durch die Erinnerung an Unfertiges genau dort weitermachen."""
        with self._lock:
            def weg(a: dict) -> bool:
                return (von <= float(a.get("erstellt") or 0) < bis and a.get("quelle") != "netz"
                        and str(a.get("faden") or "") in ("", str(faden or "")))

            vorher = len(self.daten["auftraege"])
            self.daten["auftraege"] = [a for a in self.daten["auftraege"] if not weg(a)]
            anzahl = vorher - len(self.daten["auftraege"])
            if anzahl:
                self._speichern()
            return anzahl

    def erledigte_aufraeumen(self) -> int:
        with self._lock:
            vorher = len(self.daten["auftraege"])
            self.daten["auftraege"] = [a for a in self.daten["auftraege"] if a["status"] in ("offen", "in_arbeit")]
            self._speichern()
            return vorher - len(self.daten["auftraege"])

    # ------------------------------------------------------------------ Lesen
    def offene(self) -> list[dict]:
        return [a for a in self.daten["auftraege"] if a["status"] in ("offen", "in_arbeit")]

    def zaehlen(self) -> dict:
        offen = self.offene()
        return {"auftraege": len(offen),
                "punkte": sum(1 for a in offen for p in a["punkte"] if p["status"] in ("offen", "in_arbeit")),
                "erledigt": sum(1 for a in offen for p in a["punkte"] if p["status"] == "erledigt")}

    @staticmethod
    def strichliste(a: dict, mit_symbolen: bool = True, max_punkte: int = 30) -> str:
        zeilen = []
        reihen = {"in_arbeit": 0, "offen": 1, "geplant": 2, "erledigt": 3, "gestrichen": 4}
        for i, p in enumerate(sorted(a["punkte"], key=lambda x: reihen.get(x["status"], 5))[:max_punkte], 1):
            zeichen = SYMBOL[p["status"]] if mit_symbolen else f"[{p['status']}]"
            zusatz = ""
            if p["status"] == "gestrichen" and p.get("gestrichen_von") == "mensch":
                zusatz = " (von dir gestrichen)" if mit_symbolen else " (vom Menschen gestrichen - nicht wieder aufnehmen)"
            zeilen.append(f"{zeichen} {p['text']}{zusatz}")
        if len(a["punkte"]) > max_punkte:
            zeilen.append(f"\u2026 und {len(a['punkte']) - max_punkte} weitere")
        return "\n".join(zeilen)

    def hinweis_text(self, max_auftraege: int = 8) -> str:
        """Fuer das Gehirn (alle N Nachrichten / jede AFK-Runde): kurze Strichliste aller offenen Auftraege."""
        offen = self.offene()
        if not offen:
            return ""
        teile = []
        for a in offen[-max_auftraege:]:
            erledigt = sum(1 for p in a["punkte"] if p["status"] == "erledigt")
            teile.append(f"- Auftrag \u201e{a['titel']}\u201c (Kennung {a['id']}, {a['status']}, "
                         f"{erledigt}/{len(a['punkte'])} erledigt)")
            for p in a["punkte"]:
                if p["status"] in ("offen", "in_arbeit", "geplant"):
                    teile.append(f"    [{p['status']}] {p['text']}")
            if a.get("staende"):
                teile.append(f"    letzter Stand: {a['staende'][-1]['text'][:200]}")
        gestrichen = [g for g in self.daten["gestrichen"][-10:] if g.get("von") == "mensch"]
        if gestrichen:
            teile.append("Vom Menschen gestrichen (NICHT wieder aufnehmen): "
                         + "; ".join(g["text"][:80] for g in gestrichen))
        return "\n".join(teile)

    def zwischenstand_text(self, a: dict, kopf: str = "Zwischenstand") -> str:
        erledigt = [p for p in a["punkte"] if p["status"] == "erledigt"]
        gerade = [p for p in a["punkte"] if p["status"] == "in_arbeit"]
        offen = [p for p in a["punkte"] if p["status"] == "offen"]
        geplant = [p for p in a["punkte"] if p["status"] == "geplant"]
        z = [f"\U0001f4cb {kopf} \u2013 {a['titel']}"]
        if a.get("staende"):
            z.append(a["staende"][-1]["text"])
        if erledigt:
            z.append(f"\u2705 erledigt ({len(erledigt)}): " + "; ".join(p["text"] for p in erledigt[-8:]))
        if gerade:
            z.append("\U0001f504 gerade: " + "; ".join(p["text"] for p in gerade))
        if offen:
            z.append(f"\u2b1c noch offen ({len(offen)}): " + "; ".join(p["text"] for p in offen[:8]))
        if geplant:
            z.append("\U0001f5d3\ufe0f geplant: " + "; ".join(p["text"] for p in geplant[:6]))
        return "\n".join(z)

    def uebersicht_text(self) -> str:
        """Fuer den Menschen (Telegram /liste, Start-Erinnerung): alle offenen Auftraege mit Strichliste."""
        offen = self.offene()
        if not offen:
            return "Keine offenen Auftr\u00e4ge. \u2705"
        teile = [f"\U0001f4cb Offene Auftr\u00e4ge ({len(offen)}):"]
        for a in offen:
            teile.append(f"\n\u25b8 {a['titel']}")
            if a["punkte"]:
                teile.append(self.strichliste(a))
        return "\n".join(teile)

    def ansicht(self) -> dict:
        """Fuer den Reiter 'Auftraege'."""
        return {"auftraege": list(reversed(self.daten["auftraege"])), "zaehler": self.zaehlen(),
                "gestrichen": list(reversed(self.daten["gestrichen"][-50:]))}

    # ------------------------------------------------------------------ Erinnern (alle N Nachrichten)
    def erinnern_faellig(self, alle_n: int) -> bool:
        """Bei jeder Nachricht des Menschen aufrufen: True, wenn der Hinweis diesmal mitgehen soll."""
        if alle_n <= 0 or not self.offene():
            return False
        with self._lock:
            e = self.daten.setdefault("erinnerung", {"seit": 0})
            e["seit"] = int(e.get("seit", 0)) + 1
            faellig = e["seit"] >= alle_n or e.get("neu", False)
            if faellig:
                e["seit"], e["neu"] = 0, False
            self._speichern()
            return faellig

    def neu_erinnern(self) -> None:
        """Nach einer Aenderung durch den Menschen: beim naechsten Mal gleich wieder erinnern."""
        with self._lock:
            self.daten.setdefault("erinnerung", {})["neu"] = True
            self._speichern()
