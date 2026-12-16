"""Neben-Novas: Nova teilt sich auf und arbeitet an mehreren Sachen gleichzeitig (Owner-Wunsch 16.12.2026).

"Wenn sie mehrere Sachen gleichzeitig machen muss, einmal fragen: Soll ich mehrere Sachen parallel machen? ... dann
oeffnet sich ein zweites Fenster, eine vereinfachte Version von ihr, wo du nur eine Prompt-Eingabe hast. Das Hauptfenster
schreibt dort einen Prompt rein ... mehrere Nebenfenster sammeln sich in EINEM groesseren Fenster ... extern von der
Nova-App ... auch im AFK-Modus ... die Novas geben sich gegenseitig Namen."

Technik: jede Neben-Nova ist eine parallele Chat-Spur des App-Servers (eigener Controller, eigenes Gehirn, eigener
Verlauf, eigener Arbeits-Thread -> echte Parallelitaet). Die Haupt-Nova steuert sie mit dem Werkzeug 'neben_nova'
(starten, Nachricht, warten, Ergebnis, schliessen); dein Fenster "Nova-Team" (/team) zeigt alle nebeneinander - jede
nur mit Verlauf und Eingabefeld (Text, Dateien, Bilder), damit du selbst auch reinschreiben kannst.

Diese Klasse kennt nur eine kleine Schnittstelle zum Server (lane_neu, lanes, lane_schliessen) - leicht zu testen.
"""
from __future__ import annotations

import re
import secrets
import threading
import time

NAMEN = ("Mira", "Juno", "Kai", "Lio", "Ava", "Nele", "Finn", "Ida", "Theo", "Zoe", "Emil", "Lena")
MAX_NEBEN = 10                   # so viele Neben-Novas gleichzeitig (plus die Haupt-Nova)
_ERGEBNIS_MAX = 6000
_PRAEFIX = "neben-"              # Spur-Kennung der Neben-Novas (andere Spuren: KI-Rat, eigene Reiter ...)

AUFTRAG_KOPF = (
    "[Du bist {name}, eine Neben-Nova im Nova-Team. Die Haupt-Nova hat sich aufgeteilt und dir diese Teilaufgabe "
    "gegeben. Arbeite sie selbststaendig und vollstaendig ab. Starte selbst keine weiteren Neben-Novas. Fasse am Ende "
    "dein Ergebnis klar und vollstaendig zusammen - die Haupt-Nova liest genau diese letzte Antwort und fuegt alles "
    "zusammen. Dein Mensch sieht dich im Fenster \"Nova-Team\" und kann dir dort auch selbst schreiben.]\n\n"
)


def _sauberer_name(name: str) -> str:
    n = re.sub(r"[^\w \-]", "", str(name or ""), flags=re.UNICODE).strip()
    return " ".join(n.split())[:24]


class Team:
    def __init__(self, server):
        self.server = server
        self._lock = threading.RLock()

    # ------------------------------------------------------------------ Lesen
    def _neben(self) -> dict:
        lanes = getattr(self.server, "lanes", {}) or {}
        return {s: c for s, c in lanes.items() if str(s).startswith(_PRAEFIX)}

    def finde(self, name_oder_spur: str):
        such = str(name_oder_spur or "").strip().lower()
        for spur, ctl in self._neben().items():
            if such in (spur.lower(), str(getattr(ctl, "spur_name", "")).lower()):
                return spur, ctl
        return None, None

    @staticmethod
    def _verlauf(ctl, max_n: int = 40) -> list[dict]:
        raus = []
        for m in list(getattr(ctl, "history", []) or [])[-max_n:]:
            if isinstance(m, dict) and m.get("role") in ("user", "assistant"):
                raus.append({"rolle": "du" if m["role"] == "user" else "ki", "text": str(m.get("text") or "")[:20000]})
        return raus

    def liste(self, mit_verlauf: bool = True) -> list[dict]:
        raus = []
        for spur, ctl in self._neben().items():
            e = {"spur": spur, "name": getattr(ctl, "spur_name", "") or spur, "busy": bool(getattr(ctl, "busy", False))}
            if mit_verlauf:
                e["verlauf"] = self._verlauf(ctl)
            raus.append(e)
        return raus

    def letzte_antwort(self, ctl) -> str:
        for m in reversed(list(getattr(ctl, "history", []) or [])):
            if isinstance(m, dict) and m.get("role") == "assistant" and str(m.get("text") or "").strip():
                return str(m["text"])
        return ""

    # ------------------------------------------------------------------ Steuern
    def _freier_name(self, wunsch: str = "") -> str:
        vergeben = {str(getattr(c, "spur_name", "")).lower() for c in self._neben().values()}
        name = _sauberer_name(wunsch)
        if name and name.lower() not in vergeben:
            return name
        for n in NAMEN:
            if n.lower() not in vergeben:
                return n
        return f"Nova {len(vergeben) + 1}"

    def starten(self, auftrag: str = "", name: str = "", von_mensch: bool = False) -> dict:
        """Neue Neben-Nova anlegen und (falls angegeben) gleich mit dem Auftrag loslegen lassen."""
        with self._lock:
            if len(self._neben()) >= MAX_NEBEN:
                return {"ok": False, "error": f"Es laufen schon {MAX_NEBEN} Neben-Novas - schliesse zuerst eine."}
            name = self._freier_name(name)
            spur = _PRAEFIX + secrets.token_hex(3)
            ctl = self.server.lane_neu(spur, name)
            if ctl is None:
                return {"ok": False, "error": "Keine weitere parallele Nova moeglich (Speicher/Kosten-Grenze)."}
        auftrag = str(auftrag or "").strip()
        if auftrag:
            text = auftrag if von_mensch else AUFTRAG_KOPF.format(name=name) + auftrag
            ctl.submit(text)
        return {"ok": True, "spur": spur, "name": name}

    def senden(self, name_oder_spur: str, text: str, images=None) -> dict:
        spur, ctl = self.finde(name_oder_spur)
        if ctl is None:
            return {"ok": False, "error": f"Keine Neben-Nova '{name_oder_spur}'."}
        r = ctl.submit(str(text or ""), images=images) if images else ctl.submit(str(text or ""))
        return {"ok": bool((r or {}).get("ok", True)) if isinstance(r, dict) else True, "spur": spur}

    def schliessen(self, name_oder_spur: str) -> dict:
        spur, ctl = self.finde(name_oder_spur)
        if ctl is None:
            return {"ok": False, "error": f"Keine Neben-Nova '{name_oder_spur}'."}
        self.server.lane_schliessen(spur)
        return {"ok": True}

    def warten(self, name_oder_spur: str = "", max_sekunden: float = 300, abbruch=None,
               schritt: float = 1.0) -> bool:
        """Bis die genannte (oder jede) Neben-Nova fertig ist. True = alle fertig, False = Zeit um/abgebrochen."""
        ende = time.monotonic() + max(1.0, min(float(max_sekunden or 300), 1800.0))
        while time.monotonic() < ende:
            if abbruch is not None and abbruch.is_set():
                return False
            if name_oder_spur:
                _s, ctl = self.finde(name_oder_spur)
                beschaeftigt = [ctl] if ctl is not None and getattr(ctl, "busy", False) else []
            else:
                beschaeftigt = [c for c in self._neben().values() if getattr(c, "busy", False)]
            if not beschaeftigt:
                return True
            time.sleep(schritt)
        return False
