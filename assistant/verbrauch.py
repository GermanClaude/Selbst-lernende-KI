"""Persistenter Token-/Kosten-Verbrauch pro Modell und Tag - lokal, pro Nutzer.

Jede Nutzung (siehe providers/base._count) wird in ein Tages-Aggregat gebucht:
  data/verbrauch.json = {"tage": {"YYYY-MM-DD": {"<provider>/<model>": {i, c, o, usd, n}}}}
Aus den Tages-Aggregaten lassen sich Heute / Woche / Monat / Jahr / Gesamt ableiten - pro Modell
und ueber alle Modelle zusammen, inklusive Kosten (USD und EUR). Alles bleibt auf dem Geraet.
"""
from __future__ import annotations

import json
import threading
from datetime import date, datetime
from pathlib import Path

_LOCK = threading.Lock()
_ZEITRAEUME = ("heute", "woche", "monat", "jahr", "gesamt")


def _pfad(root) -> Path:
    return Path(root) / "data" / "verbrauch.json"


def _laden(root) -> dict:
    try:
        d = json.loads(_pfad(root).read_bytes().decode("utf-8-sig"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _speichern(root, d: dict) -> None:
    p = _pfad(root)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(d, separators=(",", ":")), encoding="utf-8")
    except OSError:
        pass


def erfassen(root, provider: str, model: str | None, input_full: int = 0, cache_hit: int = 0,
             output: int = 0, usd: float = 0.0) -> None:
    """Eine Nutzung ins heutige Tages-Aggregat (pro provider/model) buchen. Fehler werden still geschluckt."""
    if root is None:
        return
    try:
        i, c, o = int(input_full or 0), int(cache_hit or 0), int(output or 0)
        usd = float(usd or 0.0)
        if i + c + o <= 0 and usd <= 0:
            return
        schluessel = f"{provider}/{model}" if model else str(provider or "?")
        tag = date.today().isoformat()
        with _LOCK:
            d = _laden(root)
            heute = d.setdefault("tage", {}).setdefault(tag, {})
            e = heute.setdefault(schluessel, {"i": 0, "c": 0, "o": 0, "usd": 0.0, "n": 0})
            e["i"] += i
            e["c"] += c
            e["o"] += o
            e["usd"] += usd
            e["n"] += 1
            _speichern(root, d)
    except Exception:  # noqa: BLE001 - Statistik darf eine Antwort nie stoeren
        pass


def _passt(tag: date, heute: date, zeitraum: str) -> bool:
    if zeitraum == "gesamt":
        return True
    if zeitraum == "heute":
        return tag == heute
    if zeitraum == "woche":
        return 0 <= (heute - tag).days < 7
    if zeitraum == "monat":
        return tag.year == heute.year and tag.month == heute.month
    if zeitraum == "jahr":
        return tag.year == heute.year
    return False


def statistik(root, usd_zu_eur: float = 0.92, jetzt: datetime | None = None) -> dict:
    """Aggregierter Verbrauch. Gibt pro Modell und ueber alle Modelle je Zeitraum tokens/usd/eur zurueck."""
    d = _laden(root)
    tage = d.get("tage") or {}
    heute = (jetzt or datetime.now()).date()

    def leer() -> dict:
        return {z: {"tokens": 0, "usd": 0.0} for z in _ZEITRAEUME}

    modelle: dict[str, dict] = {}
    gesamt = leer()
    seit = None
    for tag_str in sorted(tage):
        try:
            t = date.fromisoformat(tag_str)
        except ValueError:
            continue
        seit = seit or tag_str
        for schluessel, e in (tage[tag_str] or {}).items():
            if not isinstance(e, dict):
                continue
            tok = int(e.get("i", 0)) + int(e.get("c", 0)) + int(e.get("o", 0))
            usd = float(e.get("usd", 0.0))
            m = modelle.setdefault(schluessel, leer())
            for z in _ZEITRAEUME:
                if _passt(t, heute, z):
                    m[z]["tokens"] += tok
                    m[z]["usd"] += usd
                    gesamt[z]["tokens"] += tok
                    gesamt[z]["usd"] += usd
    for eimer in list(modelle.values()) + [gesamt]:
        for z in _ZEITRAEUME:
            eimer[z]["eur"] = round(eimer[z]["usd"] * usd_zu_eur, 4)
            eimer[z]["usd"] = round(eimer[z]["usd"], 4)
    # Modelle nach Gesamt-Tokens sortiert
    geordnet = dict(sorted(modelle.items(), key=lambda kv: kv[1]["gesamt"]["tokens"], reverse=True))
    return {"modelle": geordnet, "gesamt": gesamt, "seit": seit, "zeitraeume": list(_ZEITRAEUME)}


def _tok(n: int) -> str:
    """1234567 -> '1,23 Mio.'; 12345 -> '12,3 Tsd.'; sonst die Zahl."""
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}".replace(".", ",") + " Mio."
    if n >= 1_000:
        return f"{n / 1_000:.1f}".replace(".", ",") + " Tsd."
    return str(n)


def _eur(v: float) -> str:
    return f"{v:.2f}".replace(".", ",") + " €"


def text(root, usd_zu_eur: float = 0.92, jetzt: datetime | None = None) -> str:
    """Eine lesbare Verbrauchs-Uebersicht fuers Terminal."""
    st = statistik(root, usd_zu_eur, jetzt)
    if not st["modelle"]:
        return "Noch kein Verbrauch aufgezeichnet. Sobald du mit einem Cloud-Modell sprichst, erscheint hier deine Statistik."
    zr = [("heute", "Heute"), ("woche", "7 Tage"), ("monat", "Monat"), ("jahr", "Jahr"), ("gesamt", "Gesamt")]
    zeilen = [f"Dein Verbrauch (seit {st['seit']}) - Tokens und geschaetzte Kosten:"]
    for schluessel, eimer in st["modelle"].items():
        zeilen.append(f"\n  {schluessel}")
        for key, name in zr:
            b = eimer[key]
            if b["tokens"] or b["eur"]:
                zeilen.append(f"     {name:<7} {_tok(b['tokens']):>12}  ~ {_eur(b['eur'])}")
    g = st["gesamt"]
    zeilen.append("\n  ALLE MODELLE zusammen")
    for key, name in zr:
        b = g[key]
        zeilen.append(f"     {name:<7} {_tok(b['tokens']):>12}  ~ {_eur(b['eur'])}")
    zeilen.append("\n(Kosten sind Schaetzungen auf Basis der hinterlegten Modellpreise; lokale Modelle wie Ollama kosten nichts.)")
    return "\n".join(zeilen)
