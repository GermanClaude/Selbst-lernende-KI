"""Sparmodus: weniger Kosten bei gleicher Arbeit (Owner 12.12.2026: "Token/Kosten etwas zu hoch ... ein Sparmodus,
den man einschalten bzw. regulieren kann, der sich nicht negativ auf das Ergebnis auswirkt").

Befund in den echten Verlaeufen: Teuer ist nicht Novas Antwort, sondern der Verlauf, der bei JEDEM Werkzeugschritt
erneut mitgeschickt wird. Bei einer Programmier-Aufgabe waren das ~430 000 Zeichen: 105 000 Zeichen Dateiinhalt,
die Nova schon geschrieben hatte (stehen also in der Datei), 133 000 Zeichen alte Werkzeug-Ausgaben und 77 000
Zeichen alte Denk-Texte. Erst bei ~400 000 Zeichen fasste Nova den Verlauf zusammen (verliert Einzelheiten).

Was der Sparmodus tut: alte, ERLEDIGTE Zwischenschritte verdichten - Kopf und Ende bleiben, die Mitte wird ein
Hinweis "... N Zeichen ausgelassen". Die juengsten Schritte bleiben immer vollstaendig, Nachrichten des Menschen
und Novas Antworttexte werden nie angefasst. Braucht Nova etwas Altes genau, fuehrt sie den Schritt neu aus.

Wichtig - der Zwischenspeicher (Cache) der Anbieter: Der wiederholte Verlauf kostet dort nur einen Bruchteil
(DeepSeek 1/50, Claude 1/20). Jede Aenderung an alten Nachrichten macht den Rest EINMAL teuer. Wer bei jedem
Schritt kuerzt, zahlt am Ende mehr. Deshalb rechnet `lohnt()` mit den echten Preisen des Modells: gekuerzt wird
nur gebuendelt und nur, wenn die Ersparnis in den weiteren Schritten die einmaligen Cache-Kosten klar uebertrifft
(ohne wirksamen Cache, z.B. Gemini hier, oder nach einer Pause, in der der Cache ohnehin ablief: sofort).

Nie angefasst (sonst lehnt die API ab): Claude-Nachrichten mit Denk-Bloecken (signiert) und Werkzeugaufrufe mit
Gemini-Denk-Signatur (`extra_content`).
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any

STUFEN = ("aus", "sanft", "ausgewogen", "stark")
STANDARD = "ausgewogen"

LABEL = {"aus": "Aus", "sanft": "Sanft", "ausgewogen": "Ausgewogen", "stark": "Stark"}
BESCHREIBUNG = {
    "aus": "Kein Sparen - alles wird vollst\u00e4ndig mitgeschickt.",
    "sanft": "Knappe Antworten, sehr lange Werkzeug-Ausgaben gek\u00fcrzt (wie bisher).",
    "ausgewogen": "Dazu: alte, erledigte Zwischenschritte verdichten \u2013 nur wenn es wirklich Geld spart. "
                  "Die letzten 8 Schritte bleiben vollst\u00e4ndig.",
    "stark": "Wie Ausgewogen, aber fr\u00fcher und gr\u00fcndlicher: die letzten 4 Schritte bleiben "
             "vollst\u00e4ndig.",
}
_ALIASE = {"0": "aus", "off": "aus", "keiner": "aus", "1": "sanft", "leicht": "sanft", "wenig": "sanft",
           "2": "ausgewogen", "normal": "ausgewogen", "mittel": "ausgewogen", "standard": "ausgewogen",
           "an": "ausgewogen", "ein": "ausgewogen", "3": "stark", "maximal": "stark", "max": "stark",
           "viel": "stark", "hoch": "stark"}

ZEICHEN_PRO_TOKEN = 3.5
MARKE = "Sparmodus: ausgelassen"          # steht in jeder Kuerzung - wird nie ein zweites Mal gekuerzt
CACHE_TTL = {"claude": 300.0}             # Sekunden; laenger Pause -> Cache ohnehin weg (andere: unbekannt)
CACHE_SCHREIB_AUFSCHLAG = {"claude": 1.25}


@dataclass(frozen=True)
class Regeln:
    verdichten: bool
    behalten: int          # so viele juengste Werkzeug-Ergebnisse bleiben immer vollstaendig
    ergebnis_ab: int       # Werkzeug-Ausgaben ab dieser Laenge werden verdichtet ...
    kopf: int              # ... Anfang und
    ende: int              # ... Schluss bleiben stehen
    argument_ab: int       # lange Texte in alten Werkzeugaufrufen (z.B. geschriebener Dateiinhalt)
    denken_ab: int         # alte Denk-Texte (DeepSeek reasoning_content)
    faktor: float          # Ersparnis muss die einmaligen Cache-Kosten um diesen Faktor uebertreffen
    min_runden: int        # mit Cache erst ab so vielen Schritten einer Aufgabe
    min_ersparnis: int     # Zeichen - darunter lohnt keine Aenderung (buendeln)


REGELN = {
    "ausgewogen": Regeln(True, 8, 1500, 700, 300, 1200, 1500, 1.5, 6, 6000),
    "stark": Regeln(True, 4, 1000, 500, 200, 800, 1000, 1.0, 4, 4000),
}


def normalisieren(wert: Any) -> str:
    s = str(wert or "").strip().lower().replace(" ", "")
    s = _ALIASE.get(s, s)
    return s if s in STUFEN else ""


def stufe_von(config) -> str:
    """Die eingestellte Stufe. Alte Einstellung [sparsam] aktiv = false heisst "aus"."""
    e = getattr(config, "economy", None)
    if e is None or not getattr(e, "aktiv", True):
        return "aus"
    return normalisieren(getattr(e, "stufe", "")) or STANDARD


def regeln(stufe: str) -> Regeln | None:
    return REGELN.get(stufe)


# -- Nachrichten lesen (OpenAI-Format und Claude-Format, auch SDK-Objekte) ---------------------------------------
def _feld(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _zeichen(wert: Any) -> int:
    if wert is None:
        return 0
    if isinstance(wert, str):
        return len(wert)
    if isinstance(wert, dict):
        if wert.get("type") in ("image", "image_url"):
            return 2000   # ein Bild zaehlt grob wie ~600 Token Text
        return sum(_zeichen(v) for v in wert.values())
    if isinstance(wert, (list, tuple)):
        return sum(_zeichen(v) for v in wert)
    for name in ("text", "thinking", "input", "content"):
        if hasattr(wert, name):
            return _zeichen(getattr(wert, name))
    return len(str(wert))


def nachricht_zeichen(m: Any) -> int:
    return _zeichen(m)


def _ist_werkzeug_ergebnis(m: Any) -> int:
    """Wie viele Werkzeug-Ergebnisse diese Nachricht traegt (OpenAI: role tool, Claude: tool_result-Bloecke)."""
    if _feld(m, "role") == "tool":
        return 1
    if _feld(m, "role") == "user" and isinstance(_feld(m, "content"), list):
        return sum(1 for b in _feld(m, "content") if _feld(b, "type") == "tool_result")
    return 0


def schutz_ab(messages: list, behalten: int) -> int:
    """Index, ab dem alles vollstaendig bleibt: der Aufruf, der das `behalten`-juengste Ergebnis lieferte."""
    gezaehlt = 0
    for i in range(len(messages) - 1, -1, -1):
        gezaehlt += _ist_werkzeug_ergebnis(messages[i])
        if gezaehlt >= behalten:
            j = i
            while j > 0 and _feld(messages[j], "role") != "assistant":
                j -= 1
            return j
    return 0   # noch nicht genug Schritte -> nichts ist "alt"


def _kuerzen(text: str, kopf: int, ende: int, art: str) -> str:
    weg = len(text) - kopf - ende
    return (text[:kopf] + f"\n[... {weg} Zeichen {art} - {MARKE}. Das war vollstaendig da; brauchst du es "
            "nochmal genau, fuehre den Schritt erneut aus.]\n" + (text[-ende:] if ende else ""))


def _text_kuerzen(text: str, ab: int, kopf: int, ende: int, art: str) -> str | None:
    if not isinstance(text, str) or len(text) < ab or MARKE in text or len(text) <= kopf + ende + 200:
        return None
    return _kuerzen(text, kopf, ende, art)


def _argumente_kuerzen(werte: dict, ab: int) -> dict | None:
    """Lange Texte in einem alten Werkzeugaufruf (oberste Ebene) - z.B. der Inhalt einer geschriebenen Datei."""
    neu, geaendert = dict(werte), False
    for k, v in werte.items():
        if isinstance(v, str) and len(v) >= ab and MARKE not in v:
            neu[k] = (v[:300] + f"\n[... {len(v) - 300} Zeichen - {MARKE}. Wurde schon ausgefuehrt bzw. "
                      "gespeichert (steht z.B. in der Datei).]")
            geaendert = True
    return neu if geaendert else None


def _hat_denk_bloecke(content: Any) -> bool:
    return isinstance(content, list) and any(_feld(b, "type") in ("thinking", "redacted_thinking") for b in content)


def _verdichtet(m: Any, r: Regeln) -> Any | None:
    """Die verdichtete Fassung einer alten Nachricht - oder None, wenn es nichts (Erlaubtes) zu kuerzen gibt."""
    rolle = _feld(m, "role")
    if not isinstance(m, dict):
        return None
    if rolle == "tool":                                         # OpenAI-Format: Werkzeug-Ergebnis
        neu = _text_kuerzen(m.get("content"), r.ergebnis_ab, r.kopf, r.ende, "Werkzeug-Ausgabe ausgelassen")
        return {**m, "content": neu} if neu is not None else None
    if rolle == "assistant":
        content = m.get("content")
        if _hat_denk_bloecke(content):                          # Claude: signierte Denk-Bloecke - nie aendern
            return None
        aenderung: dict = {}
        denk = m.get("reasoning_content")                       # DeepSeek: alter Denk-Text
        neu_denk = _text_kuerzen(denk, r.denken_ab, r.kopf, 0, "alter Denk-Text ausgelassen")
        if neu_denk is not None:
            aenderung["reasoning_content"] = neu_denk
        if m.get("tool_calls"):                                 # OpenAI-Format: Werkzeugaufrufe
            aufrufe, geaendert = [], False
            for tc in m["tool_calls"]:
                fn = tc.get("function") if isinstance(tc, dict) else None
                # Nur schlichte Aufrufe: Gemini-Denk-Signaturen (extra_content) & Co. bleiben unberuehrt
                if not isinstance(fn, dict) or set(tc) - {"id", "type", "function"}:
                    aufrufe.append(tc)
                    continue
                try:
                    werte = json.loads(fn.get("arguments") or "{}")
                except (TypeError, ValueError):
                    werte = None
                neu = _argumente_kuerzen(werte, r.argument_ab) if isinstance(werte, dict) else None
                if neu is None:
                    aufrufe.append(tc)
                else:
                    aufrufe.append({**tc, "function": {**fn, "arguments": json.dumps(neu, ensure_ascii=False)}})
                    geaendert = True
            if geaendert:
                aenderung["tool_calls"] = aufrufe
        if isinstance(content, list):                           # Claude-Format: tool_use-Bloecke
            bloecke, geaendert = [], False
            for b in content:
                if _feld(b, "type") == "tool_use" and isinstance(_feld(b, "input"), dict):
                    neu = _argumente_kuerzen(_feld(b, "input"), r.argument_ab)
                    if neu is not None:
                        bloecke.append({"type": "tool_use", "id": _feld(b, "id"), "name": _feld(b, "name"),
                                        "input": neu})
                        geaendert = True
                        continue
                bloecke.append(b)
            if geaendert:
                aenderung["content"] = bloecke
        return {**m, **aenderung} if aenderung else None
    if rolle == "user" and isinstance(m.get("content"), list):  # Claude-Format: tool_result-Bloecke
        bloecke, geaendert = [], False
        for b in m["content"]:
            if _feld(b, "type") != "tool_result":
                bloecke.append(b)
                continue
            inhalt = _feld(b, "content")
            if isinstance(inhalt, str):
                neu = _text_kuerzen(inhalt, r.ergebnis_ab, r.kopf, r.ende, "Werkzeug-Ausgabe ausgelassen")
                neu_inhalt = neu
            elif isinstance(inhalt, list):
                teile, ok = [], False
                for t in inhalt:
                    kurz = _text_kuerzen(_feld(t, "text"), r.ergebnis_ab, r.kopf, r.ende,
                                         "Werkzeug-Ausgabe ausgelassen") if _feld(t, "type") == "text" else None
                    teile.append({**t, "text": kurz} if kurz is not None and isinstance(t, dict) else t)
                    ok = ok or (kurz is not None and isinstance(t, dict))
                neu_inhalt = teile if ok else None
            else:
                neu_inhalt = None
            if neu_inhalt is None or not isinstance(b, dict):
                bloecke.append(b)
            else:
                bloecke.append({**b, "content": neu_inhalt})
                geaendert = True
        return {**m, "content": bloecke} if geaendert else None
    return None


@dataclass
class Plan:
    neu: dict                 # Index -> verdichtete Nachricht
    ersparnis: int            # Zeichen weniger
    erste: int                # erste geaenderte Nachricht (ab hier wird der Cache einmal neu geschrieben)
    danach: int               # Zeichen ab `erste` NACH dem Kuerzen (das wird einmal voll bezahlt)


def planen(messages: list, r: Regeln) -> Plan:
    grenze = schutz_ab(messages, r.behalten)
    neu, ersparnis = {}, 0
    for i in range(grenze):
        kurz = _verdichtet(messages[i], r)
        if kurz is not None:
            diff = nachricht_zeichen(messages[i]) - nachricht_zeichen(kurz)
            if diff > 0:
                neu[i], ersparnis = kurz, ersparnis + diff
    erste = min(neu) if neu else len(messages)
    danach = sum(nachricht_zeichen(m) for m in messages[erste:]) - ersparnis
    return Plan(neu, ersparnis, erste, max(0, danach))


def lohnt(plan: Plan, r: Regeln, preis_in: float, preis_cache: float, runden: int,
          cache_wirkt: bool = True, cache_abgelaufen: bool = False, schreib_aufschlag: float = 1.0) -> bool:
    """Spart das Kuerzen mehr, als es einmalig kostet? Preise in USD je 1 Mio. Token."""
    if plan.ersparnis < r.min_ersparnis or preis_in <= 0:
        return False   # zu wenig zum Buendeln - oder kostenloses Modell (dann kein Geld zu sparen)
    weg_tok = plan.ersparnis / ZEICHEN_PRO_TOKEN
    if not cache_wirkt or cache_abgelaufen:
        return True    # der ganze Verlauf wird ohnehin voll bezahlt -> jede Kuerzung spart sofort
    if runden < r.min_runden:
        return False
    p_cache = min(preis_cache, preis_in)
    gewinn = runden * weg_tok * p_cache                    # so viele weitere Schritte wie bisher (vorsichtig)
    kosten = plan.danach / ZEICHEN_PRO_TOKEN * max(0.0, preis_in * schreib_aufschlag - p_cache)
    return gewinn >= r.faktor * kosten


# -- Anbindung an das Gehirn (providers/base.py ruft runde() vor jedem Modell-Durchlauf) -------------------------
def _preise(provider) -> tuple[float, float]:
    cfg = provider.config
    p_in, _ = cfg.cost_estimate(1_000_000, 0, 0, provider=provider.name)
    p_cache, _ = cfg.cost_estimate(0, 1_000_000, 0, provider=provider.name)
    return float(p_in), float(p_cache)


def _cache_wirkt(usage) -> bool:
    """Bringt der Cache bei diesem Gehirn ueberhaupt etwas? (Gemini lieferte hier kaum Cache-Treffer.)"""
    gesamt = int(getattr(usage, "input_full_tokens", 0) or 0) + int(getattr(usage, "cache_hit_tokens", 0) or 0)
    if gesamt < 50_000:
        return True    # noch zu wenig gesehen - vorsichtig: Cache annehmen
    return (getattr(usage, "cache_hit_tokens", 0) or 0) / gesamt >= 0.3


def runde(provider, jetzt: float | None = None) -> int:
    """Vor einem Modell-Durchlauf: Ersparnis verbuchen, ggf. verdichten. Gibt die gekuerzten Zeichen zurueck."""
    stufe = stufe_von(provider.config)
    r = regeln(stufe)
    jetzt = time.monotonic() if jetzt is None else jetzt
    letzte = getattr(provider, "_spar_letzte", None)
    provider._spar_letzte = jetzt
    messages = getattr(provider, "messages", None)
    if not isinstance(messages, list):
        return 0
    p_in, p_cache = _preise(provider)
    wirkt = _cache_wirkt(provider.usage)
    p_eff = p_cache if wirkt else p_in
    # Ersparnis verbuchen: was frueher verdichtet wurde und noch im Verlauf steht, faellt bei JEDEM Durchlauf weg
    weg: dict = getattr(provider, "_spar_weg", None) or {}
    da = {id(m) for m in messages}
    weg = {k: v for k, v in weg.items() if k in da}   # v[0] haelt die Nachricht am Leben -> id eindeutig
    provider._spar_weg = weg
    if weg:
        _verbuchen(provider, sum(v[1] for v in weg.values()) / ZEICHEN_PRO_TOKEN * p_eff / 1_000_000)
    if r is None or not r.verdichten:
        return 0
    plan = planen(messages, r)
    if not plan.neu:
        return 0
    ttl = CACHE_TTL.get(provider.name)
    abgelaufen = bool(ttl and letzte is not None and jetzt - letzte > ttl)
    aufschlag = CACHE_SCHREIB_AUFSCHLAG.get(provider.name, 1.0)
    runden = int(getattr(provider, "_spar_runden", 0) or 0)
    if not lohnt(plan, r, p_in, p_cache, runden, cache_wirkt=wirkt, cache_abgelaufen=abgelaufen,
                 schreib_aufschlag=aufschlag):
        return 0
    for i, kurz in plan.neu.items():
        alt = messages[i]
        messages[i] = kurz
        weg[id(kurz)] = (kurz, max(0, nachricht_zeichen(alt) - nachricht_zeichen(kurz)))
    if wirkt and not abgelaufen:   # der Rest des Verlaufs wird einmal voll statt guenstig bezahlt
        _verbuchen(provider, -plan.danach / ZEICHEN_PRO_TOKEN * max(0.0, p_in * aufschlag - p_cache) / 1_000_000)
    return plan.ersparnis


def _verbuchen(provider, usd: float) -> None:
    u = provider.usage
    try:
        u.gespart_usd = float(getattr(u, "gespart_usd", 0.0) or 0.0) + usd
    except Exception:  # noqa: BLE001 - Anzeige-Beiwerk
        pass
