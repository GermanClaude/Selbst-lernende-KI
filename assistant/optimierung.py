"""Geraetemanager: PC-Optimierungen ANWENDEN - nur per Klick bzw. nach Freigabe, umkehrbar wo es geht.

Drei Stellschrauben, bewusst klein und nachvollziehbar:
- Autostart: Programme nicht mehr mit Windows starten - ueber denselben Schalter wie der Task-Manager
  (StartupApproved). Der Eintrag selbst bleibt stehen, darum jederzeit umkehrbar.
- Energieplan: zwischen den vorhandenen Windows-Energieplaenen wechseln (powercfg) - umkehrbar.
- Temporaere Dateien: alte Dateien (Standard: aelter als 7 Tage) im TEMP-Ordner loeschen. NICHT umkehrbar,
  darum erst Vorschau, dann ausdrueckliche Bestaetigung. Ordner entpackter Programme (_MEI...) werden nie
  angefasst - sonst koennte ein laufendes Programm (auch Nova selbst) kaputtgehen.

Jede Aenderung landet im Verlauf data/optimierungen.json; umkehrbare lassen sich dort rueckgaengig machen.
Die Logik ist rein; alles Echte steckt in der Klasse System (Tests und Probelaeufe setzen ein eigenes ein).
"""
from __future__ import annotations

import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path

MAX_VERLAUF = 100
TEMP_MIN_ALTER_TAGE = 7
_TEMP_HINWEIS_BYTES = 500 * 1024 ** 2

# Bekannte Energieplaene (Windows-Standard-GUIDs) - Namen sind je nach Sprache verschieden.
PLAN_AUSBALANCIERT = "381b4222-f694-41f0-9685-ff5bb260df2e"
PLAN_HOECHSTLEISTUNG = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
PLAN_SPAREN = "a1841308-3541-4fab-bc81-f71556f20b4a"

# Faustregeln fuer Autostarts: was meist verzichtbar ist (Updater, Launcher, Chat) und was man besser
# laesst (Sicherheit, Treiber, Eingabe, Sync). Alles andere: "unbekannt" - der Mensch entscheidet.
_VERZICHTBAR = ("spotify", "discord", "steam", "epicgames", "epic games", "battle.net", "origin", "eadesktop",
                "ubisoft", "teams", "skype", "zoom", "slack", "whatsapp", "telegram", "itunes", "adobe",
                "acrobat", "ccleaner", "opera browser assistant", "edgeupdate", "googleupdate", "update",
                "updater", "launcher", "cortana", "dropbox", "messenger", "logi options", "razer", "icue",
                "wallpaper")
_WICHTIG = ("securityhealth", "windows defender", "defender", "antivirus", "virus", "malwarebytes",
            "realtek", "rtkaud", "nvidia", "amd", "radeon", "igfx", "intel", "synaptics", "elan", "touchpad",
            "bluetooth", "onedrive", "audio", "treiber", "driver", "vpn", "keepass", "bitwarden", "1password",
            "backup")


def einordnen(name: str, befehl: str = "") -> tuple[str, str]:
    """('verzichtbar' | 'wichtig' | 'unbekannt', kurzer Grund)."""
    text = f"{name} {befehl}".lower()
    for w in _WICHTIG:
        if w in text:
            return "wichtig", "Sicherheit, Treiber oder Synchronisation - besser anlassen."
    for w in _VERZICHTBAR:
        if w in text:
            return "verzichtbar", "Startet meist nur mit, damit es schneller da ist - laesst sich auch von Hand oeffnen."
    return "unbekannt", "Nicht sicher einzuordnen - nur ausschalten, wenn du das Programm kennst."


def plan_art(guid: str, name: str = "") -> str:
    g, n = str(guid or "").lower(), str(name or "").lower()
    if g == PLAN_HOECHSTLEISTUNG or any(w in n for w in ("hoechst", "h\u00f6chst", "high perf", "ultimat")):
        return "leistung"
    if g == PLAN_SPAREN or any(w in n for w in ("energiespar", "power saver", "sparen")):
        return "sparen"
    if g == PLAN_AUSBALANCIERT or any(w in n for w in ("ausbalanciert", "balanced", "ausgeglichen")):
        return "ausbalanciert"
    return "eigen"


# -- Verlauf -----------------------------------------------------------------------------------------
def _verlauf_pfad(root) -> Path:
    return Path(root) / "data" / "optimierungen.json"


def verlauf(root) -> list[dict]:
    try:
        d = json.loads(_verlauf_pfad(root).read_text(encoding="utf-8"))
        return [e for e in d if isinstance(e, dict)] if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def _verlauf_speichern(root, eintraege: list[dict]) -> None:
    p = _verlauf_pfad(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(eintraege[-MAX_VERLAUF:], ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def _merken(root, **eintrag) -> dict:
    e = {"id": secrets.token_hex(4), "zeit": int(time.time()), **eintrag}
    _verlauf_speichern(root, verlauf(root) + [e])
    return e


# -- Anwenden / Rueckgaengig -------------------------------------------------------------------------
def autostart_setzen(root, system, eintrag_id: str, an: bool) -> dict:
    eintrag = next((a for a in system.autostarts() if a.get("id") == eintrag_id), None)
    if eintrag is None:
        return {"ok": False, "error": "Diesen Autostart-Eintrag gibt es nicht (mehr)."}
    if bool(eintrag.get("an")) == bool(an):
        return {"ok": True, "unveraendert": True, "eintrag": None}
    try:
        system.autostart_setzen(eintrag_id, bool(an))
    except PermissionError:
        return {"ok": False, "error": "Dafuer braucht Windows Administratorrechte (Eintrag gilt fuer alle "
                                      "Benutzer). Im Task-Manager unter 'Autostart' geht es mit Adminrechten."}
    except OSError as exc:
        return {"ok": False, "error": f"Ging nicht: {exc}"}
    text = f"Autostart '{eintrag.get('name')}' " + ("wieder eingeschaltet" if an else "ausgeschaltet")
    e = _merken(root, art="autostart", ziel=eintrag_id, name=eintrag.get("name"), vorher=bool(eintrag.get("an")),
                nachher=bool(an), umkehrbar=True, text=text)
    return {"ok": True, "eintrag": e}


def energieplan_setzen(root, system, guid: str) -> dict:
    stand = system.energieplaene()
    plaene = {p["guid"].lower(): p for p in stand.get("plaene") or []}
    ziel = plaene.get(str(guid or "").lower())
    if ziel is None:
        return {"ok": False, "error": "Diesen Energieplan gibt es auf diesem PC nicht."}
    vorher = str(stand.get("aktiv") or "").lower()
    if vorher == ziel["guid"].lower():
        return {"ok": True, "unveraendert": True, "eintrag": None}
    try:
        system.energieplan_setzen(ziel["guid"])
    except OSError as exc:
        return {"ok": False, "error": f"Ging nicht: {exc}"}
    alt = plaene.get(vorher, {}).get("name") or vorher
    e = _merken(root, art="energieplan", ziel=ziel["guid"], name=ziel["name"], vorher=vorher, nachher=ziel["guid"],
                umkehrbar=bool(vorher), text=f"Energieplan von '{alt}' auf '{ziel['name']}' umgestellt")
    return {"ok": True, "eintrag": e}


def rueckgaengig(root, system, eintrag_id: str) -> dict:
    alle = verlauf(root)
    e = next((x for x in alle if x.get("id") == eintrag_id), None)
    if e is None:
        return {"ok": False, "error": "Diesen Verlaufseintrag gibt es nicht."}
    if not e.get("umkehrbar"):
        return {"ok": False, "error": "Das laesst sich nicht rueckgaengig machen."}
    if e.get("rueckgaengig"):
        return {"ok": False, "error": "Schon rueckgaengig gemacht."}
    try:
        if e.get("art") == "autostart":
            system.autostart_setzen(e["ziel"], bool(e.get("vorher")))
        elif e.get("art") == "energieplan":
            system.energieplan_setzen(e["vorher"])
        else:
            return {"ok": False, "error": "Unbekannte Art."}
    except PermissionError:
        return {"ok": False, "error": "Dafuer braucht Windows Administratorrechte."}
    except OSError as exc:
        return {"ok": False, "error": f"Ging nicht: {exc}"}
    e["rueckgaengig"] = int(time.time())
    _verlauf_speichern(root, alle)
    return {"ok": True, "eintrag": e}


# -- Temporaere Dateien ------------------------------------------------------------------------------
def _ist_link(pfad: str) -> bool:
    try:
        return os.path.islink(pfad) or bool(getattr(os.path, "isjunction", lambda _p: False)(pfad))
    except OSError:
        return True


def _temp_sicher(ordner: Path) -> bool:
    """Nur ein echter TEMP-Ordner - nie ein Laufwerk, der Benutzerordner oder irgendein anderer Ort."""
    try:
        p = Path(ordner).resolve()
    except OSError:
        return False
    return p.name.lower() in ("temp", "tmp") and len(p.parts) >= 3 and p != Path.home().resolve()


def _temp_dateien(ordner: Path, min_alter_tage: float, jetzt: float):
    """(pfad, groesse) aller Dateien aelter als min_alter_tage - ohne Links/Abzweigungen zu folgen und ohne
    Ordner entpackter Programme (_MEI...: PyInstaller, darunter Nova selbst)."""
    grenze = jetzt - float(min_alter_tage) * 86400
    for wurzel, ordner_liste, dateien in os.walk(str(ordner), topdown=True, followlinks=False):
        ordner_liste[:] = [o for o in ordner_liste
                           if not o.startswith("_MEI") and not _ist_link(os.path.join(wurzel, o))]
        for name in dateien:
            pfad = os.path.join(wurzel, name)
            try:
                st = os.lstat(pfad)
            except OSError:
                continue
            if _ist_link(pfad) or st.st_mtime > grenze:
                continue
            yield pfad, int(st.st_size)


def temp_vorschau(ordner, min_alter_tage: float = TEMP_MIN_ALTER_TAGE, jetzt: float | None = None) -> dict:
    ordner = Path(ordner)
    if not _temp_sicher(ordner) or not ordner.is_dir():
        return {"ok": False, "error": "Den TEMP-Ordner finde ich nicht."}
    anzahl = groesse = 0
    for _p, g in _temp_dateien(ordner, min_alter_tage, jetzt if jetzt is not None else time.time()):
        anzahl += 1
        groesse += g
    return {"ok": True, "ordner": str(ordner), "anzahl": anzahl, "bytes": groesse, "min_alter_tage": min_alter_tage}


def temp_aufraeumen(root, ordner, min_alter_tage: float = TEMP_MIN_ALTER_TAGE, jetzt: float | None = None) -> dict:
    """Loescht alte Dateien im TEMP-Ordner (NICHT umkehrbar - der Aufrufer hat vorher bestaetigen lassen).
    Dateien, die gerade benutzt werden, bleiben einfach liegen."""
    ordner = Path(ordner)
    if not _temp_sicher(ordner) or not ordner.is_dir():
        return {"ok": False, "error": "Den TEMP-Ordner finde ich nicht."}
    jetzt = jetzt if jetzt is not None else time.time()
    geloescht = groesse = belegt = 0
    for pfad, g in list(_temp_dateien(ordner, min_alter_tage, jetzt)):
        try:
            os.remove(pfad)
            geloescht += 1
            groesse += g
        except OSError:
            belegt += 1
    # leere, alte Unterordner mitnehmen (von innen nach aussen; der TEMP-Ordner selbst bleibt)
    grenze = jetzt - float(min_alter_tage) * 86400
    for wurzel, ordner_liste, dateien in os.walk(str(ordner), topdown=False, followlinks=False):
        if Path(wurzel) == ordner or Path(wurzel).name.startswith("_MEI") or _ist_link(wurzel):
            continue
        try:
            if not os.listdir(wurzel) and os.lstat(wurzel).st_mtime <= grenze:
                os.rmdir(wurzel)
        except OSError:
            pass
    e = _merken(root, art="temp", ziel=str(ordner), name="Temporaere Dateien", umkehrbar=False,
                text=f"{geloescht} alte temporaere Dateien geloescht ({_mb(groesse)})")
    return {"ok": True, "geloescht": geloescht, "bytes": groesse, "belegt": belegt, "eintrag": e}


def _mb(b: int) -> str:
    mb = b / 1024 ** 2
    return f"{mb / 1024:.1f} GB".replace(".", ",") if mb >= 1024 else f"{mb:.0f} MB"


# -- Vorschlaege -------------------------------------------------------------------------------------
def vorschlaege(messung: dict | None, autostarts: list[dict], energie: dict | None,
                temp: dict | None = None) -> list[dict]:
    """Was sich lohnen koennte - jeweils mit der Aktion, die der Knopf ausloest. Aendert nichts."""
    aus: list[dict] = []
    for a in autostarts or []:
        if a.get("an") and a.get("einordnung") == "verzichtbar":
            aus.append({"art": "autostart", "id": a["id"], "an": False,
                        "titel": f"'{a.get('name')}' nicht mehr mit Windows starten",
                        "grund": "Der PC startet schneller; das Programm laesst sich weiter von Hand oeffnen. Umkehrbar."})
    m = messung or {}
    plaene = (energie or {}).get("plaene") or []
    aktiv = str((energie or {}).get("aktiv") or "").lower()
    aktiv_art = next((p.get("art") for p in plaene if p["guid"].lower() == aktiv), "")
    ausgewogen = next((p for p in plaene if p.get("art") == "ausbalanciert"), None)
    if ausgewogen and aktiv_art == "leistung" and m.get("am_netz") is False:
        aus.append({"art": "energieplan", "guid": ausgewogen["guid"], "titel": f"Energieplan '{ausgewogen['name']}'",
                    "grund": "Im Akkubetrieb kostet Hoechstleistung viel Laufzeit. Umkehrbar."})
    cpu = m.get("cpu")
    if ausgewogen and aktiv_art == "sparen" and m.get("am_netz") is True and isinstance(cpu, (int, float)) and cpu >= 85:
        aus.append({"art": "energieplan", "guid": ausgewogen["guid"], "titel": f"Energieplan '{ausgewogen['name']}'",
                    "grund": "Am Netz und stark ausgelastet - der Sparplan bremst gerade. Umkehrbar."})
    if temp and temp.get("ok") and int(temp.get("bytes") or 0) >= _TEMP_HINWEIS_BYTES:
        aus.append({"art": "temp", "titel": f"Alte temporaere Dateien loeschen ({_mb(int(temp['bytes']))})",
                    "grund": "Gibt Speicherplatz frei. NICHT umkehrbar - du bestaetigst vorher."})
    return aus


# -- Das echte Windows -------------------------------------------------------------------------------
_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN32 = r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run"
_APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved"


def _ordner_start_benutzer() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"


def _ordner_start_alle() -> Path:
    return Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "Microsoft" / "Windows" / "Start Menu" / \
        "Programs" / "StartUp"


class System:
    """Das echte Windows: Registry (winreg), powercfg, TEMP. Nur auf Windows sinnvoll."""

    def _quellen(self):
        import winreg
        hkcu, hklm = winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE
        # (quelle, Ort zum Lesen, Ort der An/Aus-Schalter, Wurzel der Schalter, Unterschluessel)
        return [("hkcu_run", (hkcu, _RUN), (hkcu, _APPROVED + r"\Run")),
                ("hklm_run", (hklm, _RUN), (hklm, _APPROVED + r"\Run")),
                ("hklm_run32", (hklm, _RUN32), (hklm, _APPROVED + r"\Run32")),
                ("ordner_benutzer", _ordner_start_benutzer(), (hkcu, _APPROVED + r"\StartupFolder")),
                ("ordner_alle", _ordner_start_alle(), (hklm, _APPROVED + r"\StartupFolder"))]

    @staticmethod
    def _schalter(ort, name: str):
        import winreg
        try:
            with winreg.OpenKey(ort[0], ort[1]) as k:
                wert, _typ = winreg.QueryValueEx(k, name)
            return bytes(wert) if wert else None
        except OSError:
            return None

    def autostarts(self) -> list[dict]:
        if not sys.platform.startswith("win"):
            return []
        import winreg
        aus = []
        for quelle, ort, schalter in self._quellen():
            eintraege = []
            if isinstance(ort, Path):
                try:
                    eintraege = [(p.name, str(p)) for p in ort.iterdir() if p.is_file() and p.name.lower() != "desktop.ini"]
                except OSError:
                    eintraege = []
            else:
                try:
                    with winreg.OpenKey(ort[0], ort[1]) as k:
                        i = 0
                        while True:
                            try:
                                name, wert, _typ = winreg.EnumValue(k, i)
                            except OSError:
                                break
                            eintraege.append((name, str(wert)))
                            i += 1
                except OSError:
                    eintraege = []
            for name, befehl in eintraege:
                roh = self._schalter(schalter, name)
                an = roh is None or not (roh[0] & 1)
                art, grund = einordnen(name, befehl)
                aus.append({"id": f"{quelle}|{name}", "name": name, "befehl": befehl[:300], "quelle": quelle,
                            "an": an, "alle_benutzer": quelle in ("hklm_run", "hklm_run32", "ordner_alle"),
                            "einordnung": art, "grund": grund})
        return aus

    def autostart_setzen(self, eintrag_id: str, an: bool) -> None:
        import winreg
        quelle, _, name = str(eintrag_id).partition("|")
        schalter = next((s for q, _o, s in self._quellen() if q == quelle), None)
        if schalter is None or not name:
            raise OSError("Unbekannter Eintrag")
        if an:
            wert = bytes([2, 0, 0, 0]) + bytes(8)
        else:
            # wie der Task-Manager: Kennung 3 + Zeitpunkt (FILETIME, 100-ns seit 1601)
            ft = int((time.time() + 11644473600) * 10_000_000)
            wert = bytes([3, 0, 0, 0]) + ft.to_bytes(8, "little")
        try:
            with winreg.CreateKeyEx(schalter[0], schalter[1], 0, winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, name, 0, winreg.REG_BINARY, wert)
        except PermissionError:
            raise
        except OSError as exc:
            if getattr(exc, "winerror", None) == 5:
                raise PermissionError(str(exc)) from exc
            raise

    @staticmethod
    def _powercfg(*args: str) -> str:
        r = subprocess.run(["powercfg", *args], capture_output=True, timeout=15,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        for enc in ("oem", "cp850", "utf-8"):
            try:
                text = r.stdout.decode(enc)
                break
            except (LookupError, UnicodeDecodeError):
                continue
        else:
            text = r.stdout.decode("utf-8", errors="replace")
        if r.returncode != 0:
            raise OSError(text.strip() or f"powercfg Fehler {r.returncode}")
        return text

    def energieplaene(self) -> dict:
        if not sys.platform.startswith("win"):
            return {"aktiv": "", "plaene": []}
        return plaene_lesen(self._powercfg("/list"))

    def energieplan_setzen(self, guid: str) -> None:
        if not re.fullmatch(r"[0-9a-fA-F-]{36}", str(guid or "")):
            raise OSError("Ungueltige Plan-Kennung")
        self._powercfg("/setactive", guid)

    @staticmethod
    def temp_ordner() -> Path:
        return Path(tempfile.gettempdir())


def plaene_lesen(text: str) -> dict:
    """Ausgabe von 'powercfg /list' -> {aktiv, plaene: [{guid, name, art}]} (jede Sprache)."""
    plaene, aktiv = [], ""
    for zeile in str(text or "").splitlines():
        m = re.search(r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\s*\((.+?)\)\s*(\*)?",
                      zeile)
        if not m:
            continue
        guid, name = m.group(1).lower(), m.group(2).strip()
        plaene.append({"guid": guid, "name": name, "art": plan_art(guid, name)})
        if m.group(3):
            aktiv = guid
    return {"aktiv": aktiv, "plaene": plaene}
