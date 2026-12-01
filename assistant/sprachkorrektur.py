"""Die Spracheingabe lernt mit.

Was Nova beim Zuhoeren falsch versteht, kann der Mensch korrigieren - und Nova merkt es sich:
  * gelernte Korrekturen werden auf KUENFTIGE Transkripte angewandt ("Klaut" -> "Claude"),
  * und als Vokabular-Hinweis (initial_prompt) an Whisper gegeben, damit es die Begriffe eher trifft.

Alles bleibt lokal in data/sprachkorrektur.json (Nutzerdaten, vor Updates geschuetzt). Keine Cloud.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

_MAX = 500          # hoechstens so viele gemerkte Korrekturen (aelteste fallen raus)
_MAX_VOKABULAR = 60  # so viele Begriffe als Whisper-Hinweis (kurz halten)


def _pfad(root) -> Path:
    return Path(root) / "data" / "sprachkorrektur.json"


def laden(root) -> dict:
    try:
        d = json.loads(_pfad(root).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _speichern(root, d: dict) -> None:
    try:
        p = _pfad(root)
        p.parent.mkdir(parents=True, exist_ok=True)
        # Atomar schreiben (temp + ersetzen): ein Absturz mitten im Schreiben darf die gelernten
        # Korrekturen (Nutzerdaten, sammeln sich an) nie halb/kaputt zuruecklassen.
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        pass


def lernen(root, falsch: str, richtig: str) -> bool:
    """Eine Korrektur merken: 'falsch' (so hat Nova verstanden) -> 'richtig'. True, wenn gespeichert."""
    falsch = " ".join((falsch or "").split())
    richtig = " ".join((richtig or "").split())
    if not falsch or not richtig or falsch.lower() == richtig.lower() or len(falsch) > 80:
        return False
    d = laden(root)
    ersetzungen = dict(d.get("ersetzungen") or {})
    schluessel = falsch.lower()
    if schluessel not in ersetzungen and len(ersetzungen) >= _MAX:
        ersetzungen.pop(next(iter(ersetzungen)), None)  # aeltesten Eintrag verwerfen
    ersetzungen[schluessel] = richtig
    d["ersetzungen"] = ersetzungen
    _speichern(root, d)
    return True


def vergessen(root, falsch: str) -> bool:
    d = laden(root)
    ersetzungen = dict(d.get("ersetzungen") or {})
    if ersetzungen.pop(" ".join((falsch or "").split()).lower(), None) is None:
        return False
    d["ersetzungen"] = ersetzungen
    _speichern(root, d)
    return True


def anwenden(root, text: str) -> str:
    """Gelernte Korrekturen auf einen Transkript-Text anwenden (ganze Woerter/Wortgruppen)."""
    ersetzungen = laden(root).get("ersetzungen") or {}
    if not text or not ersetzungen:
        return text
    schluessel = sorted(ersetzungen, key=len, reverse=True)  # laengste zuerst (Wortgruppen vor Einzelwort)
    muster = re.compile(r"\b(" + "|".join(re.escape(k) for k in schluessel) + r")\b", re.IGNORECASE)

    def ersetze(m: re.Match) -> str:
        richtig = ersetzungen.get(m.group(0).lower())
        if richtig is None:
            return m.group(0)
        if m.group(0)[:1].isupper() and richtig[:1].islower():  # Satzanfang/Name gross lassen
            return richtig[:1].upper() + richtig[1:]
        return richtig

    try:
        return muster.sub(ersetze, text)
    except re.error:
        return text


def vokabular(root) -> str:
    """Kurzer Vokabular-Hinweis fuer Whisper (initial_prompt): die richtig geschriebenen Begriffe."""
    d = laden(root)
    begriffe: list[str] = []
    for w in list(d.get("begriffe") or []) + list((d.get("ersetzungen") or {}).values()):
        w = " ".join(str(w or "").split())
        if w and w not in begriffe:
            begriffe.append(w)
    return ", ".join(begriffe[:_MAX_VOKABULAR])


def aus_korrektur(root, erkannt: str, gesendet: str) -> int:
    """Lernt aus einer Korrektur: Nova verstand 'erkannt', der Mensch schickte 'gesendet'. Nur wenn beide
    aehnlich lang sind (echte Korrektur, keine neue Nachricht), werden die abweichenden EINZELNEN Woerter
    gemerkt. Gibt die Anzahl neu gelernter Korrekturen zurueck. Vorsichtig - lieber nichts als Unsinn."""
    e = (erkannt or "").split()
    g = (gesendet or "").split()
    if not e or not g or abs(len(e) - len(g)) > 2 or len(e) > 40:
        return 0
    # Nur bei gleicher Wortzahl 1:1 vergleichen (robuster Fall); sonst nichts lernen.
    if len(e) != len(g):
        return 0
    gelernt = 0
    for we, wg in zip(e, g):
        a = re.sub(r"[^\wäöüß]", "", we, flags=re.IGNORECASE)
        b = re.sub(r"[^\wäöüß]", "", wg, flags=re.IGNORECASE)
        if a and b and a.lower() != b.lower() and len(a) >= 3 and len(b) >= 2:
            if lernen(root, a, b):
                gelernt += 1
    return gelernt
