"""Einzelne Nachrichten aus einem Gespraech loeschen - wirklich ueberall (Owner-Wunsch 19.12.2026: "eine unbegrenzte
Anzahl an Nachrichten von sich selbst und von Nova loeschen, dass sie auch aus dem Gedaechtnis geloescht werden ...
falls sie in einem Loop gefangen ist ... dass man ab dem Zeitpunkt von vorne anfangen kann").

Eine Nachricht steht an mehreren Stellen:
  1. in der ANZEIGE (controller.history: {"role","text","zeit",...}),
  2. im MODELL-VERLAUF (provider.messages) - dort samt Werkzeug-Aufrufen und -Ergebnissen,
  3. evtl. in einer ZUSAMMENFASSUNG (ersetzt alte Nachrichten im Modell-Verlauf und liegt als Episode im Gedaechtnis),
  4. als gemerkte FAKTEN (Werkzeug "merken") und in der AUFTRAGSLISTE.
Dieses Modul rechnet nur (reine Funktionen, kein Netz, keine Dateien): es ordnet Anzeige-Eintraege den Stuecken des
Modell-Verlaufs zu und liefert den bereinigten Verlauf. Was sich nicht eindeutig zuordnen laesst (schon zusammen-
gefasst, verdichtet, gemischte Nachricht), wird nicht geraten: dann wird der Modell-Verlauf aus den uebrig gebliebenen
Anzeige-Texten neu aufgebaut - so bleibt nie ein Rest des Geloeschten stehen. Controller: app/controller_loeschen.py.
"""
from __future__ import annotations

import json
import secrets
from dataclasses import dataclass, field
from typing import Any

from .providers.base import _plain_text, ist_wortmeldung
from .providers.deepseek_provider import _ist_werkzeugbild_nachricht

ZUSAMMENFASSUNG = "Zusammenfassung unseres bisherigen Gespraechs:"
LUECKE = "[Diese Nachricht hat dein Mensch geloescht. Nicht danach fragen und nicht weiter verfolgen.]"
NEUAUFBAU_ZEICHEN = 60_000      # so viel Text kommt beim Neuaufbau hoechstens zurueck (das Neueste zaehlt)
_PRUEFEN_AB = 12                # kuerzere Texte ("ja", "ok") sind fuer die Schlusspruefung nicht eindeutig


@dataclass
class Ergebnis:
    messages: list
    entfernt: list = field(default_factory=list)   # entfernte Modell-Nachrichten (fuer gemerkte Fakten)
    genau: bool = True                             # False = Verlauf aus der Anzeige neu aufgebaut


def _norm(text: Any) -> str:
    return " ".join(str(text or "").split())


def _feld(obj: Any, name: str, standard: Any = None) -> Any:
    return obj.get(name, standard) if isinstance(obj, dict) else getattr(obj, name, standard)


def kennungen_vergeben(history: list) -> None:
    """Jeder Anzeige-Eintrag bekommt eine feste Kennung ("nid") - das Fenster loescht nach Kennung, nie nach Text."""
    for e in history:
        if isinstance(e, dict) and not e.get("nid"):
            e["nid"] = secrets.token_hex(5)


# ------------------------------------------------------------------------------------- Modell-Verlauf verstehen
def _ist_start(m: Any) -> bool:
    """Beginnt hier ein neues Stueck (eine Nachricht vom Menschen bzw. ein AFK-/Plan-Schritt)?"""
    if not isinstance(m, dict) or m.get("role") != "user" or ist_wortmeldung(m) or _ist_werkzeugbild_nachricht(m):
        return False
    inhalt = m.get("content")
    if isinstance(inhalt, list) and any(_feld(b, "type") == "tool_result" for b in inhalt):
        return False
    return True


def _hat_zusammenfassung(messages: list) -> bool:
    return any(isinstance(m, dict) and m.get("role") == "user"
               and _plain_text(m.get("content")).lstrip().startswith(ZUSAMMENFASSUNG) for m in messages[:3])


def _stuecke(messages: list) -> list[tuple[int, int]]:
    starts = [i for i, m in enumerate(messages) if _ist_start(m)]
    return [(s, starts[k + 1] if k + 1 < len(starts) else len(messages)) for k, s in enumerate(starts)]


def _antwort_passt(anzeige: str, messages: list, start: int, ende: int) -> bool:
    teile = [_norm(_plain_text(m.get("content"))) for m in messages[start + 1:ende]
             if isinstance(m, dict) and m.get("role") == "assistant"]
    teile = [t for t in teile if t]
    if not teile:
        return False
    if _norm(" ".join(teile)) == anzeige or "".join(teile).replace(" ", "") == anzeige.replace(" ", ""):
        return True
    laengstes = max(teile, key=len)
    return len(laengstes) >= min(20, max(1, int(len(anzeige) * 0.3))) and laengstes in anzeige


def zuordnen(history: list, messages: list) -> tuple[dict[int, int], list[tuple[int, int]]]:
    """Anzeige-Index -> Nummer des Stuecks im Modell-Verlauf. Von hinten nach vorne, die Reihenfolge bleibt gewahrt."""
    stuecke = _stuecke(messages)
    texte = [_norm(_plain_text(messages[s].get("content"))) for s, _e in stuecke]
    zu: dict[int, int] = {}
    grenze = len(stuecke) - 1
    for i in range(len(history) - 1, -1, -1):
        e = history[i]
        rolle, text = e.get("role"), _norm(e.get("text"))
        if rolle not in ("user", "assistant") or not text:
            continue
        for k in range(grenze, -1, -1):
            if texte[k].startswith(ZUSAMMENFASSUNG):
                break
            if rolle == "user":
                passt = text in texte[k]
            else:
                passt = _antwort_passt(text.replace("*(angehalten)*", "").strip(), messages, *stuecke[k])
            if passt:
                zu[i] = k
                grenze = k - 1 if rolle == "user" else k
                break
    return zu, stuecke


# ------------------------------------------------------------------------------------- Bereinigen
def _system(messages: list) -> list:
    return [messages[0]] if messages and isinstance(messages[0], dict) and messages[0].get("role") == "system" else []


def aus_anzeige(system: list, rest: list, grenze: int = NEUAUFBAU_ZEICHEN) -> list:
    """Modell-Verlauf nur aus den uebrig gebliebenen Anzeige-Texten (ohne Werkzeug-Details, ohne Zusammenfassung)."""
    paare: list[dict] = []
    for e in rest:
        rolle, text = e.get("role"), str(e.get("text") or "").replace("*(angehalten)*", "").strip()
        if rolle not in ("user", "assistant") or not text or (rolle == "user" and text.startswith("/")):
            continue
        if paare and paare[-1]["role"] == rolle:
            paare[-1]["content"] += "\n\n" + text
        else:
            paare.append({"role": rolle, "content": text})
    zeichen, ab = 0, len(paare)
    for i in range(len(paare) - 1, -1, -1):
        zeichen += len(paare[i]["content"])
        if zeichen > grenze and i < len(paare) - 1:
            break
        ab = i
    paare = paare[ab:]
    while paare and paare[0]["role"] != "user":
        paare.pop(0)
    return list(system) + paare


def _rest_gefunden(history: list, weg: set[int], messages: list) -> bool:
    """Steht etwas Geloeschtes noch irgendwo im neuen Verlauf? (Gleicher Text in einer behaltenen Nachricht zaehlt nicht.)"""
    alles = "\n".join(_norm(_plain_text(m.get("content"))) for m in messages
                      if isinstance(m, dict) and m.get("role") in ("user", "assistant"))
    bleibt = "\n".join(_norm(e.get("text")) for i, e in enumerate(history) if i not in weg)
    for i in weg:
        if history[i].get("role") not in ("user", "assistant"):
            continue
        t = _norm(str(history[i].get("text") or "").replace("*(angehalten)*", ""))[:400]
        if len(t) >= _PRUEFEN_AB and t in alles and t not in bleibt:
            return True
    return False


def bereinigen(history: list, messages: list, weg: set[int], ab: int | None = None) -> Ergebnis:
    """weg = Anzeige-Indizes, die verschwinden. ab = "ab hier neu anfangen": alles ab diesem Index ist weg."""
    if ab is not None:
        weg = set(range(ab, len(history)))
    system = _system(messages)
    rest = [e for i, e in enumerate(history) if i not in weg]

    def neu_aufbauen() -> Ergebnis:
        return Ergebnis(aus_anzeige(system, rest), list(messages[len(system):]), False)

    zu, stuecke = zuordnen(history, messages)
    texte_weg = [i for i in sorted(weg) if history[i].get("role") in ("user", "assistant")
                 and _norm(history[i].get("text")) and not str(history[i].get("text")).lstrip().startswith("/")]
    if any(i not in zu for i in texte_weg) and _hat_zusammenfassung(messages):
        return neu_aufbauen()               # steckt schon in der Zusammenfassung
    je_stueck: dict[int, dict[str, list[int]]] = {}
    for i, k in zu.items():
        je_stueck.setdefault(k, {"user": [], "assistant": []})[history[i]["role"]].append(i)

    if ab is not None:
        schnitte = []
        for i in texte_weg:
            if i in zu:
                k = zu[i]
                behaelt_frage = any(j not in weg for j in je_stueck[k]["user"])
                schnitte.append(stuecke[k][0] + (1 if behaelt_frage else 0))
        if not schnitte:
            # nichts davon ging je ans Gehirn (nur Hinweise/Befehle) - ausser es steht trotzdem noch da
            return neu_aufbauen() if _rest_gefunden(history, weg, messages) else Ergebnis(list(messages))
        schnitt = min(schnitte)
        neu, entfernt = list(messages[:schnitt]), list(messages[schnitt:])
        return neu_aufbauen() if _rest_gefunden(history, weg, neu) else Ergebnis(neu, entfernt)

    raus: set[int] = set()
    ersetzen: set[int] = set()
    for k, wer in je_stueck.items():
        start, ende = stuecke[k]
        frage_weg = [i for i in wer["user"] if i in weg]
        frage_da = [i for i in wer["user"] if i not in weg]
        antwort_weg = [i for i in wer["assistant"] if i in weg]
        antwort_da = [i for i in wer["assistant"] if i not in weg]
        if not frage_weg and not antwort_weg:
            continue
        if (antwort_weg and antwort_da) or (frage_weg and frage_da):
            return neu_aufbauen()           # ein Stueck, mehrere Blasen: nicht sauber zu trennen
        if frage_da:
            raus.update(range(start + 1, ende))
        elif antwort_da:
            ersetzen.add(start)
        else:
            raus.update(range(start, ende))
    neu, entfernt = [], []
    for i, m in enumerate(messages):
        if i in raus:
            entfernt.append(m)
        elif i in ersetzen:
            entfernt.append(m)
            neu.append({"role": "user", "content": LUECKE})
        else:
            neu.append(m)
    return neu_aufbauen() if _rest_gefunden(history, weg, neu) else Ergebnis(neu, entfernt)


# ------------------------------------------------------------------------------------- Gedaechtnis
def _aufrufe(messages: list):
    for m in messages:
        if not isinstance(m, dict) or m.get("role") != "assistant":
            continue
        for tc in m.get("tool_calls") or []:
            fn = _feld(tc, "function") or {}
            roh = _feld(fn, "arguments")
            try:
                args = json.loads(roh) if isinstance(roh, str) else dict(roh or {})
            except (ValueError, TypeError):
                args = {}
            yield str(_feld(fn, "name") or ""), args
        inhalt = m.get("content")
        for b in inhalt if isinstance(inhalt, list) else []:
            if _feld(b, "type") == "tool_use":
                yield str(_feld(b, "name") or ""), dict(_feld(b, "input") or {})


def gemerktes(entfernt: list) -> list[str]:
    """Was Nova sich in den entfernten Stuecken gemerkt hat (Werkzeug "merken", auch ueber "werkzeug_nutzen")."""
    aus = []
    for name, args in _aufrufe(entfernt):
        if name == "werkzeug_nutzen":
            name, innen = str(args.get("name") or ""), args.get("argumente")
            if isinstance(innen, str):
                try:
                    innen = json.loads(innen)
                except ValueError:
                    innen = {}
            args = innen if isinstance(innen, dict) else {}
        if name == "merken":
            t = " ".join(str(args.get("inhalt") or "").split())[:1000]
            if t:
                aus.append(t)
    return aus


def zeitfenster(history: list, weg: set[int]) -> list[tuple[float, float]]:
    """Wann die geloeschten Nachrichten entstanden sind: [von, bis) je zusammenhaengendem Block. 'von' ist die Frage,
    auf die geantwortet wurde (die Zeit einer Antwort ist ihr ENDE), 'bis' die naechste behaltene eigene Nachricht."""
    fenster: list[tuple[float, float]] = []
    i, n = 0, len(history)
    while i < n:
        if i not in weg:
            i += 1
            continue
        j = i
        while j < n and j in weg:
            j += 1
        von = None
        if history[i].get("role") == "user" and history[i].get("zeit"):
            von = float(history[i]["zeit"])
        else:
            for k in range(i - 1, -1, -1):
                if history[k].get("zeit"):
                    von = float(history[k]["zeit"])
                    break
            if von is None:
                von = next((float(history[k]["zeit"]) for k in range(i, j) if history[k].get("zeit")), None)
        bis = next((float(history[k]["zeit"]) for k in range(j, n)
                    if history[k].get("role") == "user" and history[k].get("zeit")), float("inf"))
        if von is not None:
            fenster.append((von - 1.0, bis))
        i = j
    return fenster
