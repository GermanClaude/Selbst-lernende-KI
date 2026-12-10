"""Waechter / Ausloeser (Roadmap CZ, Stufe 1 - sicher): Nova schaut im Hintergrund auf ein paar Dinge
am PC und MELDET sich von selbst, wenn ein von DIR gesetzter Ausloeser zutrifft (z. B. CPU zu hoch,
Akku niedrig, eine neue .exe im Download-Ordner, ein bestimmter Prozess laeuft).

Bewusst NUR beobachten + melden - kein Anrufen/Senden/Handeln nach aussen (das bliebe an die
Sicherheitsregeln gebunden und ist eine spaetere, eigene Stufe). Standardmaessig AUS. Alles lokal in
data/waechter.json. Die Ausloeser definierst DU; Nova erfindet sich keine.

Dieses Modul ist die reine Logik (CRUD + 'welche Regel feuert bei diesem Schnappschuss') - gut testbar.
Den Schnappschuss (CPU/RAM/Akku/Speicher/neue EXE/Prozesse) baut der Controller.
"""
from __future__ import annotations

import json
import os
import secrets
import time
from pathlib import Path

# typ -> (Anzeigename, Richtung, Standard-Schwelle, Einheit). Richtung 'ueber' feuert bei >= Schwelle,
# 'unter' bei <= Schwelle; 'text'/'ereignis' brauchen keine Zahl.
TYPEN = {
    "cpu":         ("CPU-Auslastung zu hoch",          "ueber",  90,  "%"),
    "ram":         ("Arbeitsspeicher zu voll",         "ueber",  90,  "%"),
    "akku":        ("Akku niedrig",                    "unter",  20,  "%"),
    "akku_voll":   ("Akku voll (Ladegeraet ziehen)",   "ueber",  80,  "%"),
    "speicher":    ("Wenig freier Speicher",           "unter",  10,  "GB"),
    "neue_exe":    ("Neue .exe (Downloads/Desktop)",   "ereignis", 0, ""),
    "prozess":     ("Bestimmter Prozess laeuft",       "text",   0,   ""),
    "prozess_weg": ("Bestimmter Prozess NICHT mehr da", "text",  0,   ""),
    # Stufe 2 (2026-12-10): alles weiter nur beobachten + melden.
    "prozess_ram": ("Ein Programm braucht viel Arbeitsspeicher", "ueber", 4, "GB"),
    "laufzeit":    ("PC laeuft schon lange (Neustart?)", "ueber", 72,  "h"),
    "datei_neu":   ("Neue Datei in einem Ordner",       "ordner", 0,  ""),
    "internet_weg":    ("Internet weg",                 "ereignis", 0, ""),
    "internet_wieder": ("Internet wieder da",           "ereignis", 0, ""),
}
# Typen, die eine Internet-Pruefung brauchen (der Controller prueft nur, wenn so eine Regel aktiv ist).
INTERNET_TYPEN = ("internet_weg", "internet_wieder")
# Halb fertige Downloads/temporaere Dateien zaehlen nicht als "neue Datei".
_TEILDATEI = (".crdownload", ".part", ".partial", ".tmp", ".download", ".opdownload", ".!ut")
_MAX_ORDNER_DATEIEN = 20000
_ORDNER_NAMEN = {
    "downloads": "Downloads", "download": "Downloads", "desktop": "Desktop", "schreibtisch": "Desktop",
    "dokumente": "Documents", "documents": "Documents", "bilder": "Pictures", "pictures": "Pictures",
    "musik": "Music", "music": "Music", "videos": "Videos",
}
MAX_REGELN = 40
MAX_ALARME = 50
STANDARD_COOLDOWN_MIN = 30
# Echte Einzel-Ereignisse melden sich gleich wieder (sonst gingen neue Dateien in der Ruhepause unter).
_KURZE_PAUSE = {"datei_neu": 1, "internet_wieder": 1}


def _pfad(root) -> Path:
    return Path(root) / "data" / "waechter.json"


def laden(root) -> dict:
    try:
        d = json.loads(_pfad(root).read_text(encoding="utf-8"))
        if isinstance(d, dict):
            d.setdefault("an", False)
            d.setdefault("regeln", [])
            d.setdefault("alarme", [])
            d.setdefault("gesehen_exe", [])
            if not isinstance(d.get("gesehen_ordner"), dict):
                d["gesehen_ordner"] = {}
            if isinstance(d["regeln"], list):
                return d
    except (OSError, ValueError):
        pass
    return {"an": False, "regeln": [], "alarme": [], "gesehen_exe": [], "gesehen_ordner": {}}


def _speichern(root, d: dict) -> None:
    p = _pfad(root)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        pass


def zustand(root) -> dict:
    d = laden(root)
    return {"an": bool(d.get("an")), "regeln": list(d.get("regeln") or []),
            "alarme": list(d.get("alarme") or [])[-MAX_ALARME:], "typen": _typen_info()}


def _typen_info() -> list[dict]:
    return [{"typ": t, "name": v[0], "richtung": v[1], "standard": v[2], "einheit": v[3]}
            for t, v in TYPEN.items()]


def an_ist(root) -> bool:
    return bool(laden(root).get("an"))


def an_setzen(root, an: bool) -> dict:
    d = laden(root)
    d["an"] = bool(an)
    _speichern(root, d)
    return zustand(root)


def hinzufuegen(root, typ: str, schwelle=None, wert: str = "", cooldown_min: int | None = None,
                aktion: str = "") -> dict:
    typ = (str(typ or "")).strip().lower()
    if typ not in TYPEN:
        return {}
    d = laden(root)
    if len(d.get("regeln") or []) >= MAX_REGELN:
        return {}
    try:
        sch = float(schwelle) if schwelle not in (None, "") else float(TYPEN[typ][2])
    except (TypeError, ValueError):
        sch = float(TYPEN[typ][2])
    if cooldown_min is None:
        cooldown_min = _KURZE_PAUSE.get(typ, STANDARD_COOLDOWN_MIN)
    try:
        cd = max(1, min(1440, int(cooldown_min)))
    except (TypeError, ValueError):
        cd = STANDARD_COOLDOWN_MIN
    # 'aktion' (optional): ein in eigenen Worten beschriebener Auftrag, den Nova beim Ausloesen VORSCHLAEGT
    # (nicht selbst ausfuehrt) - bewusst freigabepflichtig: nichts laeuft unbeaufsichtigt.
    # Ordner-Pfade duerfen laenger sein als Prozess-Namen.
    wert_max = 260 if TYPEN[typ][1] == "ordner" else 80
    regel = {"id": secrets.token_hex(4), "typ": typ, "schwelle": sch,
             "wert": (str(wert or "")).strip()[:wert_max], "aktiv": True, "cooldown_min": cd, "letzte": 0.0,
             "aktion": (str(aktion or "")).strip()[:200]}
    d["regeln"] = list(d.get("regeln") or []) + [regel]
    _speichern(root, d)
    return regel


def entfernen(root, regel_id: str) -> int:
    d = laden(root)
    vorher = len(d.get("regeln") or [])
    d["regeln"] = [r for r in (d.get("regeln") or []) if r.get("id") != str(regel_id)]
    weg = vorher - len(d["regeln"])
    if weg:
        _speichern(root, d)
    return weg


def umschalten(root, regel_id: str) -> dict:
    d = laden(root)
    for r in d.get("regeln") or []:
        if r.get("id") == str(regel_id):
            r["aktiv"] = not r.get("aktiv", True)
    _speichern(root, d)
    return zustand(root)


def ordner_pfad(wert) -> Path:
    """Ordner einer 'datei_neu'-Regel: leer = Downloads; 'Desktop', 'Dokumente' ... = der Benutzerordner;
    relative Angaben gelten ab dem Benutzerordner (z.B. 'Downloads/Rechnungen')."""
    w = str(wert or "").strip().strip('"').strip()
    if not w:
        return Path.home() / "Downloads"
    if w.lower() in _ORDNER_NAMEN:
        return Path.home() / _ORDNER_NAMEN[w.lower()]
    p = Path(os.path.expandvars(os.path.expanduser(w)))
    if not p.is_absolute():
        teile = p.parts
        if teile and teile[0].lower() in _ORDNER_NAMEN:
            p = Path(_ORDNER_NAMEN[teile[0].lower()], *teile[1:])
        p = Path.home() / p
    return p


def ordner_schluessel(wert) -> str:
    return os.path.normcase(os.path.normpath(str(ordner_pfad(wert))))


def neue_dateien(root, ordner_liste: dict) -> dict:
    """ordner_liste: {ordner_schluessel: [aktuelle Dateinamen]} -> {ordner_schluessel: [neue Namen]}.

    Vergleicht mit dem gemerkten Stand (data/waechter.json). Beim ERSTEN Blick auf einen Ordner wird nur
    gemerkt (kein Fehlalarm fuer alles, was schon da war). Ordner ohne Regel fallen aus dem Gedaechtnis.
    Halb fertige Downloads (.crdownload/.part ...) zaehlen nicht - erst die fertige Datei."""
    d = laden(root)
    alt = d.get("gesehen_ordner") if isinstance(d.get("gesehen_ordner"), dict) else {}
    stand, funde = {}, {}
    for schluessel, namen in (ordner_liste or {}).items():
        jetzt = {str(n) for n in (namen or []) if n and not str(n).lower().endswith(_TEILDATEI)
                 and not str(n).startswith(("~$", ".")) and str(n).lower() != "desktop.ini"}
        if len(jetzt) > _MAX_ORDNER_DATEIEN:
            continue                      # riesiger Ordner: lieber nichts melden als staendig falsch
        vorher = alt.get(schluessel)
        if isinstance(vorher, list):
            frisch = sorted(jetzt - set(vorher))
            if frisch:
                funde[schluessel] = frisch
        stand[schluessel] = sorted(jetzt)
    if stand != alt:
        d["gesehen_ordner"] = stand
        _speichern(root, d)
    return funde


def ordner_vergessen(root) -> None:
    """Beim Einschalten: Ordner neu einlesen statt alles zu melden, was in der Pause dazukam."""
    d = laden(root)
    if d.get("gesehen_ordner"):
        d["gesehen_ordner"] = {}
        _speichern(root, d)


def _zahl(x) -> str:
    try:
        f = float(x)
    except (TypeError, ValueError):
        return str(x)
    return str(int(f)) if f == int(f) else f"{f:.1f}".replace(".", ",")   # deutsch: 6,8 GB


def _ram_treffer(regel: dict, snapshot: dict) -> list:
    """[(programm, GB)] ueber der Grenze, groesster zuerst."""
    sch = float(regel.get("schwelle", 0) or 0)
    aus = []
    for eintrag in snapshot.get("prozess_ram") or []:
        try:
            name, gb = eintrag[0], float(eintrag[1])
        except (TypeError, ValueError, IndexError):
            continue
        if gb >= sch:
            aus.append((str(name), gb))
    return sorted(aus, key=lambda x: -x[1])


def _regel_text(regel: dict, snapshot: dict) -> str:
    typ = regel.get("typ")
    name = TYPEN.get(typ, (typ,))[0]
    if typ == "cpu":
        return f"{name}: jetzt {snapshot.get('cpu')} % (Grenze {int(regel.get('schwelle', 0))} %)."
    if typ == "ram":
        return f"{name}: jetzt {snapshot.get('ram')} % (Grenze {int(regel.get('schwelle', 0))} %)."
    if typ == "akku":
        return f"{name}: jetzt {snapshot.get('akku')} % (Grenze {int(regel.get('schwelle', 0))} %)."
    if typ == "akku_voll":
        return f"{name}: jetzt {snapshot.get('akku')} % und am Netz - du kannst das Ladegeraet ziehen."
    if typ == "speicher":
        return f"{name}: nur noch {snapshot.get('speicher_gb')} GB frei (Grenze {int(regel.get('schwelle', 0))} GB)."
    if typ == "neue_exe":
        namen = ", ".join((snapshot.get("neue_exe") or [])[:6])
        return f"{name}: {namen}"
    if typ == "prozess":
        return f"{name}: '{regel.get('wert')}' laeuft gerade."
    if typ == "prozess_weg":
        return f"{name}: '{regel.get('wert')}' laeuft nicht (mehr)."
    if typ == "prozess_ram":
        treffer = _ram_treffer(regel, snapshot)
        teile = ", ".join(f"{p} {_zahl(round(gb, 1))} GB" for p, gb in treffer[:3])
        return f"{name}: {teile} (Grenze {_zahl(regel.get('schwelle', 0))} GB)."
    if typ == "laufzeit":
        return (f"{name}: seit {_zahl(int(snapshot.get('laufzeit_h') or 0))} Stunden an - ein Neustart "
                f"raeumt den Speicher auf (Grenze {_zahl(regel.get('schwelle', 0))} h).")
    if typ == "datei_neu":
        neu = (snapshot.get("neue_dateien") or {}).get(ordner_schluessel(regel.get("wert"))) or []
        mehr = f" und {len(neu) - 6} weitere" if len(neu) > 6 else ""
        ordner = ordner_pfad(regel.get("wert"))
        return f"{name} ({ordner.name or ordner}): {', '.join(neu[:6])}{mehr}"
    if typ == "internet_weg":
        return f"{name}: gerade keine Verbindung ins Internet."
    if typ == "internet_wieder":
        return f"{name}: die Verbindung steht wieder."
    return name


def feuert(regel: dict, snapshot: dict) -> bool:
    """Trifft die Bedingung der Regel JETZT zu (ohne Cooldown)? snapshot: cpu/ram/akku (%),
    speicher_gb, am_netz, neue_exe (Liste), prozesse (Menge kleingeschriebener Namen), laufzeit_h,
    prozess_ram ([(name, GB)]), neue_dateien ({ordner_schluessel: [namen]}), online (True/False/None),
    online_wieder (bool)."""
    if not regel.get("aktiv", True):
        return False
    typ = regel.get("typ")
    sch = regel.get("schwelle", 0)

    def num(k):
        v = snapshot.get(k)
        return float(v) if isinstance(v, (int, float)) else None

    if typ == "cpu":
        v = num("cpu"); return v is not None and v >= sch
    if typ == "ram":
        v = num("ram"); return v is not None and v >= sch
    if typ == "akku":
        v = num("akku")
        return v is not None and v <= sch and not snapshot.get("am_netz")   # am Netz ist niedrig egal
    if typ == "akku_voll":
        v = num("akku")
        return v is not None and v >= sch and bool(snapshot.get("am_netz"))  # voll UND noch am Netz
    if typ == "speicher":
        v = num("speicher_gb"); return v is not None and v <= sch
    if typ == "neue_exe":
        return bool(snapshot.get("neue_exe"))
    if typ == "prozess":
        w = (regel.get("wert") or "").strip().lower()
        return bool(w) and w in {str(p).lower() for p in (snapshot.get("prozesse") or [])}
    if typ == "prozess_weg":
        # Nur bei vorhandener (nicht-leerer) Prozessliste; leere Liste = Lesefehler, kein Fehlalarm.
        w = (regel.get("wert") or "").strip().lower()
        procs = snapshot.get("prozesse")
        return bool(w) and bool(procs) and w not in {str(p).lower() for p in procs}
    if typ == "prozess_ram":
        return bool(_ram_treffer(regel, snapshot))
    if typ == "laufzeit":
        v = num("laufzeit_h"); return v is not None and v >= sch
    if typ == "datei_neu":
        return bool((snapshot.get("neue_dateien") or {}).get(ordner_schluessel(regel.get("wert"))))
    if typ == "internet_weg":
        return snapshot.get("online") is False          # None = unbekannt -> kein Fehlalarm
    if typ == "internet_wieder":
        return bool(snapshot.get("online_wieder"))
    return False


def pruefen(regeln: list, snapshot: dict, jetzt: float | None = None) -> list[dict]:
    """Welche Regeln feuern JETZT (Bedingung erfuellt UND Cooldown vorbei)? Gibt [{id, typ, text}]
    zurueck. Aendert nichts - der Aufrufer merkt sich 'letzte' fuer die gefeuerten Regeln."""
    jetzt = jetzt if jetzt is not None else time.time()
    aus = []
    for r in regeln or []:
        if not feuert(r, snapshot):
            continue
        cd = max(1, int(r.get("cooldown_min") or STANDARD_COOLDOWN_MIN)) * 60
        if jetzt - float(r.get("letzte") or 0) < cd:
            continue
        aus.append({"id": r.get("id"), "typ": r.get("typ"), "text": _regel_text(r, snapshot),
                    "aktion": (r.get("aktion") or "")})
    return aus


def gefeuert_merken(root, ids: list, jetzt: float | None = None, alarm_texte: list | None = None,
                    alarm_aktionen: list | None = None) -> None:
    """'letzte' der gefeuerten Regeln setzen + die Meldungen ins Alarm-Protokoll (fuer die UI).
    'alarm_aktionen' (parallel zu den Texten): der vorgeschlagene Schritt - die App zeigt dazu einen
    Knopf, der ihn als normale Chat-Nachricht an Nova gibt (ausgefuehrt wird nie von selbst)."""
    jetzt = jetzt if jetzt is not None else time.time()
    d = laden(root)
    ids = set(ids or [])
    for r in d.get("regeln") or []:
        if r.get("id") in ids:
            r["letzte"] = jetzt
    aktionen = list(alarm_aktionen or [])
    for i, text in enumerate(alarm_texte or []):
        eintrag = {"zeit": int(jetzt), "text": text}
        aktion = str(aktionen[i] if i < len(aktionen) else "").strip()
        if aktion:
            eintrag["aktion"] = aktion[:200]
        d["alarme"] = (list(d.get("alarme") or []) + [eintrag])[-MAX_ALARME:]
    _speichern(root, d)


def gesehen_exe(root) -> set:
    return {str(x) for x in (laden(root).get("gesehen_exe") or [])}


def gesehen_exe_setzen(root, pfade) -> None:
    d = laden(root)
    d["gesehen_exe"] = sorted({str(p) for p in pfade})[-2000:]
    _speichern(root, d)
