"""Lernspiele zu den Lernkarten (Lehrer): Runden fuer mehrere Spielarten, Antworten pruefen, Bestwerte.

Baut auf assistant/lernkarten.py auf (gleiche Stapel unter data/lernkarten/). Spielarten:
- karte:   klassische Karteikarte - nur FAELLIGE Karten, "gewusst/nicht gewusst" (Leitner)
- auswahl: Multiple Choice mit bis zu 4 Antworten aus dem eigenen Stapel
- tippen:  Antwort eintippen; kleine Tippfehler zaehlen als richtig (mit Hinweis)
- paare:   Fragen und Antworten zuordnen, auf Zeit
- blitz:   60 Sekunden Multiple Choice, so viele wie moeglich

Leitner-Regel fuer die Spiele: eine FALSCHE Antwort setzt die Karte immer zurueck (man kann sie nicht),
eine RICHTIGE zaehlt nur, wenn die Karte faellig war - sonst wuerde Ueben ausser der Reihe die
Wiederholung verfaelschen. Paare und Blitzrunde buchen nichts (Spiel-Charakter, Raten moeglich).
Reine Logik, kein Netz, Zufall per rng (testbar).
"""
from __future__ import annotations

import random
import re
import unicodedata

from . import lernkarten as L

MODI = {
    "karte": "Karteikarte",
    "auswahl": "Multiple Choice",
    "tippen": "Eintippen",
    "paare": "Paare finden",
    "blitz": "Blitzrunde",
}
# Diese Spielarten verbuchen Antworten im Leitner-System (siehe Moduldoku).
BUCHEN = ("karte", "auswahl", "tippen")
_STANDARD_ANZAHL = {"karte": 10, "auswahl": 10, "tippen": 10, "paare": 6, "blitz": 120}
_MAX_ANZAHL = 50
_MAX_BLITZ = 200        # 60 Sekunden: genug Fragen, dass auch Schnelle nicht vor Ablauf fertig sind
_MAX_PAARE = 8
_MAX_KARTEN_AUS_TEXT = 500
# Bestwerte: Paare = schnellste Zeit (Sekunden, kleiner ist besser), Blitz = meiste Punkte.
_BESTWERT_KLEINER_BESSER = {"paare": True, "blitz": False}

_ARTIKEL = {"der", "die", "das", "den", "dem", "des", "ein", "eine", "einen", "the", "a", "an",
            "le", "la", "les", "l", "el", "los", "las", "un", "une", "il", "lo", "gli"}
_TRENNER = ("\t", " | ", "|", " = ", "=", " :: ", "::", " ; ", ";", " - ")


def _rng(rng):
    return rng if rng is not None else random.Random()


def _faellig(karte: dict, heute: str) -> bool:
    return str(karte.get("faellig", heute)) <= heute


def _norm(text: str) -> str:
    t = str(text or "").strip().lower()
    t = t.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    t = unicodedata.normalize("NFKD", t)
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    t = re.sub(r"[^\w\s]", " ", t)
    return " ".join(t.split())


def _ohne_artikel(text: str) -> str:
    teile = text.split()
    if len(teile) > 1 and teile[0] in _ARTIKEL:
        return " ".join(teile[1:])
    return text


def _abstand(a: str, b: str) -> int:
    """Levenshtein-Abstand (kurze Texte, darum die einfache Tabelle)."""
    if a == b:
        return 0
    if not a or not b:
        return max(len(a), len(b))
    vorher = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        jetzt = [i]
        for j, cb in enumerate(b, 1):
            jetzt.append(min(vorher[j] + 1, jetzt[j - 1] + 1, vorher[j - 1] + (ca != cb)))
        vorher = jetzt
    return vorher[-1]


def _varianten(antwort: str) -> list[str]:
    """Mehrere erlaubte Antworten: 'Auto; Wagen' oder 'Auto / Wagen'."""
    teile = re.split(r";| / ", str(antwort or ""))
    return [t.strip() for t in teile if t.strip()] or [str(antwort or "")]


def pruefen(eingabe: str, antwort: str) -> dict:
    """Ist die eingetippte Antwort richtig? {richtig, fast, hinweis}. Gross/klein, Satzzeichen, Umlaut-
    Schreibweise und ein Artikel am Anfang sind egal; kleine Tippfehler zaehlen (fast=True), Zahlen nicht."""
    ein = _ohne_artikel(_norm(eingabe))
    if not ein:
        return {"richtig": False, "fast": False, "hinweis": "Keine Antwort eingegeben."}
    for v in _varianten(antwort):
        soll = _ohne_artikel(_norm(v))
        if not soll:
            continue
        if ein == soll:
            return {"richtig": True, "fast": False, "hinweis": ""}
        if re.search(r"\d", soll) or len(soll) < 4:
            continue                         # Zahlen und sehr kurze Antworten: nur exakt
        erlaubt = max(1, len(soll) // 6)
        if _abstand(ein, soll) <= erlaubt:
            return {"richtig": True, "fast": True, "hinweis": f"Fast genau - richtig geschrieben: {v}"}
    return {"richtig": False, "fast": False, "hinweis": ""}


def _ordnen(karten: list[dict], heute: str, rng) -> list[dict]:
    """Faellige zuerst (schwaechste Box zuerst), dann der Rest - innerhalb gleicher Box gemischt."""
    gemischt = list(karten)
    rng.shuffle(gemischt)
    return sorted(gemischt, key=lambda k: (0 if _faellig(k, heute) else 1, int(k.get("box", 1) or 1)))


def _optionen(karte: dict, alle: list[dict], n: int, rng) -> list[str]:
    richtig = str(karte.get("antwort", ""))
    gesehen = {_norm(richtig)}
    andere = []
    for k in alle:
        a = str(k.get("antwort", ""))
        if _norm(a) and _norm(a) not in gesehen:
            gesehen.add(_norm(a))
            andere.append(a)
    rng.shuffle(andere)
    opt = [richtig] + andere[: max(0, n - 1)]
    rng.shuffle(opt)
    return opt


def runde(root, stapel_id: str, modus: str, anzahl: int | None = None, alle: bool = False,
          rng=None) -> dict:
    """Eine Spielrunde zusammenstellen. Bei 'karte' nur faellige Karten (ausser alle=True)."""
    modus = str(modus or "").strip().lower()
    if modus not in MODI:
        return {"ok": False, "error": f"Unbekannte Spielart. Moeglich: {', '.join(MODI)}"}
    d = L._laden(root, stapel_id)      # noqa: SLF001 - gleiches Paket, gleiche Dateien
    if not d:
        return {"ok": False, "error": "Diesen Lernstapel gibt es nicht."}
    karten = [k for k in d.get("karten", []) if k.get("frage") and k.get("antwort")]
    if not karten:
        return {"ok": False, "error": "Der Stapel ist leer."}
    rng = _rng(rng)
    heute = L._heute().isoformat()     # noqa: SLF001
    try:
        n = int(anzahl) if anzahl not in (None, "") else _STANDARD_ANZAHL[modus]
    except (TypeError, ValueError):
        n = _STANDARD_ANZAHL[modus]
    n = max(1, min(_MAX_BLITZ if modus == "blitz" else _MAX_ANZAHL, n))
    kopf = {"ok": True, "modus": modus, "name": MODI[modus],
            "stapel": {"id": d.get("id", stapel_id), "name": d.get("name", stapel_id)},
            "bestwert": (d.get("bestwerte") or {}).get(modus), "bucht": modus in BUCHEN}

    if modus == "karte":
        auswahl = [k for k in karten if alle or _faellig(k, heute)]
        if not auswahl:
            naechste = min(str(k.get("faellig", heute)) for k in karten)
            return {**kopf, "items": [], "nichts_faellig": True, "naechste_faellig": naechste}
        auswahl = _ordnen(auswahl, heute, rng)[:n]
        return {**kopf, "items": [{"nr": k["nr"], "frage": k["frage"], "antwort": k["antwort"],
                                   "box": k.get("box", 1)} for k in auswahl]}

    if modus in ("auswahl", "blitz"):
        verschieden = {_norm(k["antwort"]) for k in karten}
        if len(verschieden) < 2:
            return {"ok": False, "error": "Fuer Multiple Choice braucht der Stapel mindestens 2 Karten mit "
                                          "verschiedenen Antworten."}
        reihe = _ordnen(karten, heute, rng)
        if modus == "blitz":
            reihe = (reihe * (n // len(reihe) + 1))[:n]      # kurze Stapel kommen mehrfach dran
        else:
            reihe = reihe[:n]
        items = []
        for k in reihe:
            opt = _optionen(k, karten, 4, rng)
            items.append({"nr": k["nr"], "frage": k["frage"], "antwort": k["antwort"], "optionen": opt,
                          "richtig_index": opt.index(k["antwort"])})
        return {**kopf, "items": items}

    if modus == "tippen":
        reihe = _ordnen(karten, heute, rng)[:n]
        return {**kopf, "items": [{"nr": k["nr"], "frage": k["frage"], "antwort": k["antwort"]} for k in reihe]}

    # paare
    if len(karten) < 2:
        return {"ok": False, "error": "Zum Paare-Finden braucht der Stapel mindestens 2 Karten."}
    reihe = _ordnen(karten, heute, rng)[: max(2, min(_MAX_PAARE, n))]
    fragen = [{"nr": k["nr"], "text": k["frage"]} for k in reihe]
    antworten = [{"nr": k["nr"], "text": k["antwort"]} for k in reihe]
    rng.shuffle(fragen)
    rng.shuffle(antworten)
    return {**kopf, "fragen": fragen, "antworten": antworten, "paare": len(reihe)}


def werten(root, stapel_id: str, nr: int, richtig: bool) -> dict:
    """Spiel-Antwort verbuchen: falsch immer (zurueck in Box 1), richtig nur bei faelliger Karte."""
    d = L._laden(root, stapel_id)      # noqa: SLF001
    if not d:
        return {"ok": False, "error": "Diesen Lernstapel gibt es nicht."}
    karte = next((k for k in d.get("karten", []) if k.get("nr") == nr), None)
    if karte is None:
        return {"ok": False, "error": f"Karte {nr} gibt es in diesem Stapel nicht."}
    heute = L._heute().isoformat()     # noqa: SLF001
    if richtig and not _faellig(karte, heute):
        return {"ok": True, "gebucht": False, "nr": nr, "box": karte.get("box", 1),
                "naechste_faellig": karte.get("faellig")}
    r = L.antwort_werten(root, stapel_id, nr, bool(richtig))
    return {**r, "gebucht": bool(r.get("ok"))}


def bestwert(root, stapel_id: str, modus: str, wert) -> dict:
    """Bestwert merken (Paare: Sekunden, kleiner besser; Blitz: Punkte, groesser besser)."""
    modus = str(modus or "").strip().lower()
    if modus not in _BESTWERT_KLEINER_BESSER:
        return {"ok": False, "error": "Fuer diese Spielart gibt es keinen Bestwert."}
    try:
        w = round(float(wert), 1)
    except (TypeError, ValueError):
        return {"ok": False, "error": "Ungueltiger Wert."}
    if w < 0:
        return {"ok": False, "error": "Ungueltiger Wert."}
    d = L._laden(root, stapel_id)      # noqa: SLF001
    if not d:
        return {"ok": False, "error": "Diesen Lernstapel gibt es nicht."}
    best = dict(d.get("bestwerte") or {})
    alt = best.get(modus)
    kleiner = _BESTWERT_KLEINER_BESSER[modus]
    neu = alt is None or (w < alt if kleiner else w > alt)
    if neu:
        best[modus] = w
        d["bestwerte"] = best
        L._speichern(root, d)          # noqa: SLF001
    return {"ok": True, "neu": neu, "best": best.get(modus), "vorher": alt}


def karten_aus_text(text: str) -> tuple[list[dict], list[str]]:
    """'Frage | Antwort' je Zeile (auch Tab, =, ::, ; oder ' - ') -> (karten, nicht erkannte Zeilen)."""
    karten, fehler = [], []
    for zeile in str(text or "").splitlines():
        z = zeile.strip()
        if not z or z.startswith("#"):
            continue
        for t in _TRENNER:
            if t in z:
                frage, _, antwort = z.partition(t)
                if frage.strip() and antwort.strip():
                    karten.append({"frage": frage.strip(), "antwort": antwort.strip()})
                    break
        else:
            fehler.append(z[:80])
        if len(karten) >= _MAX_KARTEN_AUS_TEXT:
            break
    return karten, fehler


def stapel_aus_text(root, name: str, text: str) -> dict:
    karten, fehler = karten_aus_text(text)
    if not karten:
        return {"ok": False, "error": "Keine Karte erkannt - schreib je Zeile: Frage | Antwort",
                "nicht_erkannt": fehler[:10]}
    r = L.stapel_anlegen(root, name, karten)
    if r.get("ok"):
        r["nicht_erkannt"] = fehler[:10]
    return r
