"""Discord-Sicherung: eine lokale Kopie aller Discord-Nachrichten, die der Nova-Bot sehen kann - plus Auto-Check.

Gesichert wird ueber das Bot-Konto (discord_konto.py), also nur das, was der Bot sieht: Text-Kanaele der Server,
in denen er ist, und Direktnachrichten, die ausdruecklich dazugenommen wurden (Bots koennen ihre DMs nicht
auflisten). Jeder Lauf holt nur das NEUE (nach der neuesten gesicherten Nachricht) und arbeitet sich in Etappen
durch die aeltere Geschichte zurueck, bis der Anfang erreicht ist - so bleibt jeder Lauf kurz und Discord wird
nicht ueberlastet.

Ablage: data/discord_sicherung/ (der Updater fasst data/ nie an)
  stand.json        - Kanaele (Name, Server, neueste/aelteste ID, Anzahl, neu), Auto-Check-Einstellungen
  <kanal_id>.jsonl  - eine Nachricht je Zeile: id, zeit, von, von_id, text, medien, bot

Nachrichteninhalte sind fremde Daten - die Ansicht zeigt sie als Text an (nie als HTML), Nova liest sie als Daten.
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

ORDNER = "discord_sicherung"
SEITE = 100                    # Discord liefert hoechstens 100 Nachrichten je Abruf
MAX_SEITEN_JE_KANAL = 20       # je Kanal, Richtung und Lauf hoechstens 2000 Nachrichten - Rest beim naechsten Lauf
INTERVALL_MIN = 15             # Auto-Check: so oft (Minuten) schaut Nova nach Neuem
INTERVALLE = (5, 15, 30, 60, 180)
ANZEIGE_GRENZE = 400           # so viele Nachrichten zeigt die Ansicht je Kanal (die neuesten)
DM_ART = "Direktnachricht"

_LOCK = threading.Lock()       # nie zwei Laeufe gleichzeitig (Auto-Check + "Jetzt pruefen")


def _ordner(root) -> Path:
    return Path(root) / "data" / ORDNER


def _datei(root, kanal_id) -> Path:
    return _ordner(root) / f"{int(kanal_id)}.jsonl"


def stand_laden(root) -> dict:
    try:
        d = json.loads((_ordner(root) / "stand.json").read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            d = {}
    except Exception:  # noqa: BLE001
        d = {}
    d.setdefault("kanaele", {})
    d.setdefault("auto", True)
    d.setdefault("intervall", INTERVALL_MIN)
    d.setdefault("melden", False)
    d.setdefault("letzter_lauf", 0)
    d.setdefault("letzter_fehler", "")
    return d


def _stand_speichern(root, stand: dict) -> None:
    p = _ordner(root) / "stand.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(stand, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def _zeile(m: dict) -> dict:
    """Rohe Discord-Nachricht -> das, was gesichert wird (ohne Token, ohne Rohdaten-Ballast)."""
    autor = m.get("author") or {}
    medien = [str(a.get("filename") or "Datei") for a in (m.get("attachments") or []) if isinstance(a, dict)]
    if m.get("sticker_items"):
        medien.append("Sticker")
    if m.get("embeds") and not medien:
        medien.append("Vorschau/Einbettung")
    return {"id": int(m.get("id") or 0), "zeit": str(m.get("timestamp") or "")[:19],
            "von": str(autor.get("global_name") or autor.get("username") or autor.get("id") or "?"),
            "von_id": str(autor.get("id") or ""), "text": str(m.get("content") or ""), "medien": medien,
            "bot": bool(autor.get("bot"))}


def _anhaengen(root, kanal_id: int, zeilen: list[dict]) -> None:
    if not zeilen:
        return
    p = _datei(root, kanal_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        for z in zeilen:
            f.write(json.dumps(z, ensure_ascii=False) + "\n")


def _kanal_sichern(konto, root, eintrag: dict) -> int:
    """Einen Kanal fortschreiben. Gibt die Zahl NEUER Nachrichten zurueck (Nachgeholtes zaehlt nicht als neu)."""
    kid = int(eintrag["id"])
    neu = 0
    seiten = 0
    # 1) Vorwaerts: alles nach der neuesten gesicherten Nachricht
    while eintrag.get("neueste") and seiten < MAX_SEITEN_JE_KANAL:
        roh = konto._roh_nachrichten(kid, nach=int(eintrag["neueste"]), anzahl=SEITE)
        roh = [m for m in roh if int(m.get("id") or 0) > int(eintrag["neueste"])]
        seiten += 1
        if not roh:
            break
        zeilen = [_zeile(m) for m in roh]
        _anhaengen(root, kid, zeilen)
        eintrag["neueste"] = max(z["id"] for z in zeilen)
        eintrag["anzahl"] = int(eintrag.get("anzahl") or 0) + len(zeilen)
        neu += len(zeilen)
        if len(roh) < SEITE:
            break
    # 2) Rueckwaerts: aeltere Geschichte nachholen, bis der Anfang erreicht ist (eigenes Seiten-Budget, damit der
    #    Vorwaerts-Check das Nachholen nie aushungert)
    seiten = 0
    while not eintrag.get("komplett") and seiten < MAX_SEITEN_JE_KANAL:
        vor = int(eintrag.get("aelteste") or 0) or None
        roh = konto._roh_nachrichten(kid, vor=vor, anzahl=SEITE)
        if vor:
            roh = [m for m in roh if int(m.get("id") or 0) < vor]
        seiten += 1
        if roh:
            zeilen = [_zeile(m) for m in roh]
            _anhaengen(root, kid, zeilen)
            ids = [z["id"] for z in zeilen]
            eintrag["aelteste"] = min(ids)
            eintrag["neueste"] = max(int(eintrag.get("neueste") or 0), max(ids))
            eintrag["anzahl"] = int(eintrag.get("anzahl") or 0) + len(zeilen)
        if len(roh) < SEITE:
            eintrag["komplett"] = True
    eintrag["neu"] = int(eintrag.get("neu") or 0) + neu
    return neu


def sichern(konto, root, *, jetzt=time.time) -> dict:
    """Ein Lauf ueber alle Kanaele, die der Bot sieht (+ dazugenommene Direktnachrichten)."""
    if not _LOCK.acquire(blocking=False):
        return {"ok": False, "laeuft": True, "error": "Die Sicherung laeuft gerade schon."}
    try:
        problem = konto.problem()
        if problem:
            return {"ok": False, "error": "Discord ist noch nicht eingerichtet (kein Bot-Token)."}
        stand = stand_laden(root)
        kanaele = stand["kanaele"]
        fehler: list[str] = []
        try:
            for g in konto.server():
                for k in konto.kanaele(g["id"]):
                    e = kanaele.setdefault(str(k["id"]), {"id": k["id"]})
                    e.update({"name": k["name"], "server": g["name"], "art": k["art"]})
        except Exception as exc:  # noqa: BLE001 - z.B. Discord nicht erreichbar
            stand["letzter_fehler"] = str(exc)[:300]
            stand["letzter_lauf"] = jetzt()
            _stand_speichern(root, stand)
            return {"ok": False, "error": stand["letzter_fehler"]}
        neu_gesamt = 0
        neu_wo: list[str] = []
        for e in kanaele.values():
            try:
                n = _kanal_sichern(konto, root, e)
                e.pop("fehler", None)
            except Exception as exc:  # noqa: BLE001 - ein gesperrter Kanal haelt die anderen nicht auf
                e["fehler"] = str(exc)[:200]
                fehler.append(f"{e.get('name') or e['id']}: {e['fehler']}")
                continue
            if n:
                neu_gesamt += n
                neu_wo.append(anzeigename(e))
        stand["letzter_lauf"] = jetzt()
        stand["letzter_fehler"] = "; ".join(fehler)[:300]
        _stand_speichern(root, stand)
        return {"ok": True, "neu": neu_gesamt, "wo": neu_wo, "kanaele": len(kanaele), "fehler": fehler}
    finally:
        _LOCK.release()


def laeuft() -> bool:
    return _LOCK.locked()


def anzeigename(e: dict) -> str:
    if e.get("art") == DM_ART:
        return f"{e.get('name') or e.get('id')} (Direktnachricht)"
    return f"{e.get('server') or '?'} / #{e.get('name') or e.get('id')}"


def dm_dazunehmen(konto, root, person: str) -> dict:
    """Direktnachrichten mit einer Person in die Sicherung aufnehmen (Bots koennen ihre DMs nicht auflisten)."""
    kid, name = konto.ziel(person)
    stand = stand_laden(root)
    e = stand["kanaele"].setdefault(str(kid), {"id": kid})
    if not e.get("server"):
        e.update({"name": name, "art": DM_ART, "server": ""})
    _stand_speichern(root, stand)
    return {"ok": True, "kanal": kid, "name": anzeigename(e)}


def faellig(root, *, jetzt=time.time) -> bool:
    """Auto-Check: ist wieder ein Lauf dran?"""
    stand = stand_laden(root)
    if not stand.get("auto"):
        return False
    return jetzt() - float(stand.get("letzter_lauf") or 0) >= int(stand.get("intervall") or INTERVALL_MIN) * 60


def einstellen(root, *, auto=None, intervall=None, melden=None) -> dict:
    stand = stand_laden(root)
    if auto is not None:
        stand["auto"] = bool(auto)
    if intervall is not None:
        stand["intervall"] = min(INTERVALLE, key=lambda i: abs(i - int(intervall)))
    if melden is not None:
        stand["melden"] = bool(melden)
    _stand_speichern(root, stand)
    return {"ok": True, "auto": stand["auto"], "intervall": stand["intervall"], "melden": stand["melden"]}


def _alle(root, kanal_id) -> list[dict]:
    p = _datei(root, kanal_id)
    if not p.exists():
        return []
    gesehen: dict[int, dict] = {}
    with p.open(encoding="utf-8") as f:
        for zeile in f:
            try:
                z = json.loads(zeile)
                gesehen[int(z["id"])] = z
            except Exception:  # noqa: BLE001 - eine kaputte Zeile kostet nicht die ganze Sicherung
                continue
    return [gesehen[i] for i in sorted(gesehen)]


def uebersicht(root) -> dict:
    stand = stand_laden(root)
    liste = []
    for e in stand["kanaele"].values():
        liste.append({"id": str(e["id"]), "name": e.get("name") or str(e["id"]), "server": e.get("server") or "",
                      "art": e.get("art") or "", "anzahl": int(e.get("anzahl") or 0), "neu": int(e.get("neu") or 0),
                      "komplett": bool(e.get("komplett")), "fehler": e.get("fehler") or "",
                      "anzeige": anzeigename(e)})
    liste.sort(key=lambda k: (k["art"] == DM_ART, k["server"].lower(), k["name"].lower()))
    return {"ok": True, "kanaele": liste, "gesamt": sum(k["anzahl"] for k in liste),
            "neu": sum(k["neu"] for k in liste), "auto": stand["auto"], "intervall": stand["intervall"],
            "intervalle": list(INTERVALLE), "melden": stand["melden"], "letzter_lauf": stand["letzter_lauf"],
            "letzter_fehler": stand["letzter_fehler"], "laeuft": laeuft()}


def nachrichten(root, kanal_id: str = "", suche: str = "", grenze: int = ANZEIGE_GRENZE) -> dict:
    """Nachrichten eines Kanals (die neuesten `grenze`) - oder mit `suche` und ohne Kanal: Suche ueber alle."""
    stand = stand_laden(root)
    suche = (suche or "").strip().lower()
    if kanal_id:
        e = stand["kanaele"].get(str(kanal_id))
        if not e:
            return {"ok": False, "error": "Diesen Kanal gibt es in der Sicherung nicht."}
        kanaele = [e]
    else:
        if not suche:
            return {"ok": False, "error": "Kanal oder Suchbegriff fehlt."}
        kanaele = list(stand["kanaele"].values())
    treffer = []
    for e in kanaele:
        for z in _alle(root, e["id"]):
            if suche and suche not in (z.get("text") or "").lower() and suche not in (z.get("von") or "").lower():
                continue
            treffer.append({**z, "id": str(z["id"]), "kanal": anzeigename(e)})
    treffer.sort(key=lambda z: int(z["id"]))
    gesamt = len(treffer)
    return {"ok": True, "nachrichten": treffer[-max(1, int(grenze)):], "gesamt": gesamt,
            "gekuerzt": gesamt > int(grenze)}


def gesehen(root, kanal_id: str) -> dict:
    stand = stand_laden(root)
    e = stand["kanaele"].get(str(kanal_id))
    if e is not None and e.get("neu"):
        e["neu"] = 0
        _stand_speichern(root, stand)
    return {"ok": True}


def kurzbericht(root) -> str:
    """Fuer Nova (Werkzeug discord, aktion 'sicherung')."""
    u = uebersicht(root)
    if not u["kanaele"]:
        return ("Die Discord-Sicherung ist noch leer. aktion 'sichern' startet den ersten Lauf (holt alles, was "
                "der Bot sehen kann).")
    zeilen = [f"Discord-Sicherung: {u['gesamt']} Nachrichten in {len(u['kanaele'])} Kanaelen, davon {u['neu']} "
              f"neu seit dem letzten Ansehen. Auto-Check: "
              + (f"alle {u['intervall']} Min." if u["auto"] else "aus") + "."]
    if u["letzter_lauf"]:
        zeilen.append("Letzter Lauf: " + time.strftime("%d.%m. %H:%M", time.localtime(u["letzter_lauf"])))
    for k in u["kanaele"][:60]:
        z = f"- {k['anzeige']}: {k['anzahl']}" + (f" ({k['neu']} neu)" if k["neu"] else "")
        if not k["komplett"]:
            z += " - aeltere werden noch nachgeholt"
        if k["fehler"]:
            z += f" - Problem: {k['fehler']}"
        zeilen.append(z)
    return "\n".join(zeilen)
