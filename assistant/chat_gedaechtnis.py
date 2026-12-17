"""Chat-Gedaechtnis: Nova weiss, was in deinen ANDEREN Chats und Anwendungen zuletzt lief (Owner-Wunsch 16.12.2026).

"Nova soll sich die ganzen Sachen von anderen Chats merken koennen ... man soll es auch loeschen koennen, einfach den
Titel des Chats eingeben ... auch den Verlauf von Anwendungen (KI-Rat, Entwicklerteam) ... und einen Verlauf
vorschlagen, dass man ein Projekt nicht jedes Mal neu anfangen muss, sondern weitermachen kann."

- uebersicht(): je Chat Titel, wann zuletzt, worum es zuletzt ging (letzte eigene Nachrichten + Novas letzte Antwort,
  gekuerzt). Ohne Modellaufruf, nur aus data/gespraeche/ - schnell und kostenlos.
- team_berichte(): die letzten Laeufe des Entwickler-Teams (Berichte im Arbeitsordner). Der KI-Rat laeuft im Chat
  selbst und steckt damit schon in der Chat-Uebersicht.
- prompt_block(): kurzer Block im System-Prompt ("Andere Chats & Projekte") + die Bitte, passende Projekte zum
  Weitermachen VORZUSCHLAGEN. Einzelheiten holt Nova mit dem Werkzeug chat_verlauf.
- vergessen(): ein Chat (per Titel) fliegt aus Novas Gedaechtnis - der Chat selbst bleibt fuer dich sichtbar, und die
  Gespraechs-Zusammenfassungen aus diesem Chat werden geloescht.

Alles bleibt lokal. Abschaltbar: [conversation] chat_gedaechtnis = false.
"""
from __future__ import annotations

import time
from pathlib import Path

from . import gespraeche

MAX_IM_PROMPT = 6          # so viele andere Chats stehen kurz im System-Prompt
_SCHNIPSEL = 160           # Zeichen je Nachrichten-Schnipsel im Prompt
_LESEN_MAX = 8000          # so viel Text liefert "lesen" hoechstens
_cache: dict[str, tuple[float, dict]] = {}   # Pfad -> (mtime, Kurzfassung) - grosse Chats nicht jedes Mal parsen


def _eine_zeile(text, n: int) -> str:
    t = " ".join(str(text or "").split())
    return t if len(t) <= n else t[: n - 1].rstrip() + "\u2026"


def _kurzfassung(root, fid: str) -> dict:
    """Letzte eigene Nachrichten + letzte Antwort eines Chats (gecacht nach Datei-Zeitstempel)."""
    pfad = Path(root) / "data" / "gespraeche" / f"{fid}.json"
    try:
        mtime = pfad.stat().st_mtime
    except OSError:
        return {"du": [], "nova": "", "anzahl": 0}
    alt = _cache.get(str(pfad))
    if alt and alt[0] == mtime:
        return alt[1]
    daten = gespraeche.laden(root, fid) or {}
    anzeige = [m for m in daten.get("anzeige") or [] if isinstance(m, dict)]
    du = [str(m.get("text") or "") for m in anzeige if m.get("role") == "user" and str(m.get("text") or "").strip()]
    nova = [str(m.get("text") or "") for m in anzeige if m.get("role") == "assistant" and str(m.get("text") or "").strip()]
    kurz = {"du": du[-2:], "nova": nova[-1] if nova else "", "anzahl": len(anzeige)}
    _cache[str(pfad)] = (mtime, kurz)
    return kurz


def _wann(zeit: float, jetzt: float | None = None) -> str:
    jetzt = time.time() if jetzt is None else jetzt
    tage = int((jetzt - float(zeit or 0)) // 86400)
    if tage <= 0:
        return "heute"
    if tage == 1:
        return "gestern"
    if tage < 14:
        return f"vor {tage} Tagen"
    return time.strftime("%d.%m.%Y", time.localtime(zeit))


def uebersicht(root, ohne_id: str | None = None, max_chats: int = MAX_IM_PROMPT) -> list[dict]:
    """Andere Chats (zuletzt benutzte zuerst), ohne den aktuellen, ohne vergessene, ohne leere."""
    raus = []
    for e in gespraeche.liste(root)["liste"]:
        if e["id"] == ohne_id or e.get("vergessen"):
            continue
        kurz = _kurzfassung(root, e["id"])
        if not kurz["du"]:
            continue
        raus.append({"id": e["id"], "titel": e["titel"] or _eine_zeile(kurz["du"][0], 60), "zuletzt": e["zuletzt"],
                     "du": kurz["du"], "nova": kurz["nova"], "anzahl": kurz["anzahl"]})
        if len(raus) >= max_chats:
            break
    return raus


def team_berichte(workspace, max_n: int = 3) -> list[dict]:
    """Die letzten Laeufe des Entwickler-Teams (Markdown-Berichte im Arbeitsordner)."""
    if not workspace:
        return []
    ordner = Path(workspace) / "Entwickler-Team"
    try:
        dateien = sorted(ordner.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)[:max_n]
    except OSError:
        return []
    raus = []
    for d in dateien:
        try:
            kopf = d.read_text(encoding="utf-8", errors="replace")[:1500]
        except OSError:
            continue
        aufgabe = ""
        for zeile in kopf.splitlines():
            if zeile.startswith("Aufgabe:"):
                aufgabe = zeile[len("Aufgabe:"):].strip()
                break
        raus.append({"datei": str(d), "name": d.stem, "aufgabe": _eine_zeile(aufgabe or d.stem, 140),
                     "zuletzt": d.stat().st_mtime})
    return raus


def prompt_block(config, aktiver_faden: str | None = None) -> str:
    """Kurzer System-Prompt-Block. Leer, wenn abgeschaltet oder es nichts gibt."""
    conv = getattr(config, "conversation", None)
    if not bool(getattr(conv, "chat_gedaechtnis", True)):
        return ""
    root = getattr(config, "project_root", None)
    if root is None:
        return ""
    try:
        chats = uebersicht(root, ohne_id=aktiver_faden)
        team = team_berichte(getattr(config, "workspace_path", None))
        from . import gehirne_call

        calls = gehirne_call.zuletzt(root, 2)
    except Exception:  # noqa: BLE001 - das Gedaechtnis darf den Start nie verhindern
        return ""
    if not chats and not team and not calls:
        return ""
    zeilen = ["=== ANDERE CHATS & PROJEKTE (dein Chat-Gedaechtnis) ===",
              "Das lief zuletzt in den anderen Chats deines Menschen (nur kurz; Einzelheiten: Werkzeug chat_verlauf, "
              "aktion 'lesen' mit dem Titel, oder 'suchen'):"]
    for c in chats:
        teil = f"- \"{c['titel']}\" ({_wann(c['zuletzt'])}): zuletzt er: " + " / ".join(
            _eine_zeile(t, _SCHNIPSEL) for t in c["du"])
        if c["nova"]:
            teil += f" | du: {_eine_zeile(c['nova'], _SCHNIPSEL)}"
        zeilen.append(teil)
    if team:
        zeilen.append("Entwickler-Team (letzte Laeufe, Bericht im Arbeitsordner):")
        zeilen.extend(f"- {_wann(t['zuletzt'])}: {t['aufgabe']}" for t in team)
    if calls:
        zeilen.append("Gehirne-Call (die Gehirne haben miteinander geredet):")
        zeilen.extend(f"- {_wann(c['start'])}: {_eine_zeile(c['thema'], 90)} -> Fazit: "
                      f"{_eine_zeile(c['fazit'], 160)}" for c in calls)
    zeilen.append(
        "Passt eine Nachricht zu einem dieser Chats oder Projekte, schlag kurz vor, DORT weiterzumachen bzw. "
        "an den bisherigen Stand anzuknuepfen, statt neu anzufangen (hol dir vorher mit chat_verlauf die "
        "Einzelheiten). Sagt dein Mensch, du sollst einen Chat vergessen: chat_verlauf aktion 'vergessen' mit dem "
        "Titel. Was er dir in einem Chat anvertraut hat, erwaehnst du in einem anderen nur, wenn es dort hilft.")
    return "\n".join(zeilen) + "\n\n"


# ------------------------------------------------------------------------------------------ Werkzeug-Helfer
def finde(root, titel: str, auch_vergessene: bool = False) -> tuple[dict | None, list[dict]]:
    """Chat per Titel finden: genau (ohne Gross/Klein) > eindeutiger Teil. -> (Treffer, Kandidaten)."""
    such = " ".join(str(titel or "").split()).lower().strip("\"'\u201e\u201c ")
    if not such:
        return None, []
    alle = [e if e["titel"] else dict(e, titel=_eine_zeile((_kurzfassung(root, e["id"])["du"] or [""])[0], 60))
            for e in gespraeche.liste(root)["liste"] if auch_vergessene or not e.get("vergessen")]
    genau = [e for e in alle if (e["titel"] or "").lower() == such]
    if len(genau) == 1:
        return genau[0], genau
    teil = [e for e in alle if such in (e["titel"] or "").lower()]
    if len(teil) == 1:
        return teil[0], teil
    return None, (genau or teil)


def lesen(root, fid: str, max_nachrichten: int = 30) -> str:
    daten = gespraeche.laden(root, fid) or {}
    anzeige = [m for m in daten.get("anzeige") or [] if isinstance(m, dict) and m.get("role") in ("user", "assistant")]
    zeilen = []
    for m in anzeige[-max_nachrichten:]:
        wer = "Er" if m.get("role") == "user" else "Du"
        zeilen.append(f"{wer}: {_eine_zeile(m.get('text'), 700)}")
    text = "\n".join(zeilen)
    return text[-_LESEN_MAX:] if len(text) > _LESEN_MAX else text


def suchen(root, stichwort: str, max_treffer: int = 8) -> list[str]:
    such = str(stichwort or "").strip().lower()
    if not such:
        return []
    raus = []
    for e in gespraeche.liste(root)["liste"]:
        if e.get("vergessen"):
            continue
        daten = gespraeche.laden(root, e["id"]) or {}
        for m in reversed(daten.get("anzeige") or []):
            if not isinstance(m, dict):
                continue
            text = " ".join(str(m.get("text") or "").split())
            pos = text.lower().find(such)
            if pos < 0:
                continue
            a, b = max(0, pos - 160), min(len(text), pos + len(such) + 160)
            wer = "er" if m.get("role") == "user" else "du"
            raus.append(f"\"{e['titel'] or '(ohne Titel)'}\" ({_wann(e['zuletzt'])}, {wer}): "
                        + ("\u2026" if a else "") + text[a:b] + ("\u2026" if b < len(text) else ""))
            if len(raus) >= max_treffer:
                return raus
    return raus


def vergessen(root, fid: str, memory=None) -> int:
    """Chat aus dem Gedaechtnis nehmen + seine Gespraechs-Zusammenfassungen loeschen. -> Anzahl geloeschter."""
    gespraeche.vergessen_setzen(root, fid, True)
    weg = 0
    loesch = getattr(memory, "episoden_vergessen", None)
    if callable(loesch):
        try:
            weg = int(loesch(fid) or 0)
        except Exception:  # noqa: BLE001
            weg = 0
    for pfad in list(_cache):
        if pfad.endswith(f"{fid}.json"):
            _cache.pop(pfad, None)
    return weg
