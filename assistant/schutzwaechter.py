"""Schutzwaechter: beobachtet laufend den PC und schuetzt Nova, den PC und seine Hard- und Software.

1. Last: Prozessor und Arbeitsspeicher werden alle paar Sekunden gemessen. Ist der PC laenger am Anschlag
   (Grenzen und Dauer einstellbar), drosselt Nova ihre eigene Arbeit (KI-Apps und Team warten, bis wieder Luft ist).
   Ist der Arbeitsspeicher kritisch voll, beendet Nova auf Wunsch ihre eigenen Zusatz-Programme (KI-Apps).
2. Schaden: Aus Temperatur (wenn der PC sie meldet), Akku (leer und nicht am Strom) und freiem Platz auf dem
   Systemlaufwerk schaetzt Nova die Schadensgefahr in Prozent. Erreicht sie die Schwelle (Standard 90 %) mehrmals
   hintereinander und ist 'herunterfahren' an, faehrt der PC herunter - IMMER mit sichtbarem Countdown, den man
   in Nova (oder mit 'shutdown /a') abbrechen kann. Standard: aus.
3. Schadsoftware: Nur SICHERE Funde - Windows Defender meldet eine Bedrohung, die er NICHT entfernen konnte, oder
   eine neue Datei in Downloads hat den Fingerabdruck bekannter Malware. Ist 'schadware_auto' an, greift Nova
   selbst ein (Prozesse einfrieren/beenden, Autostarts weg, Datei in die umkehrbare Quarantaene - wie im
   Virenscan). Sonst meldet sie den Fund. Nova selbst und der Windows-Ordner werden nie angefasst.

Alles, was den PC beruehrt (Messen, PowerShell, Herunterfahren, Quarantaene), ist einsteckbar - voll testbar.
"""
from __future__ import annotations

import json
import logging
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Callable

from . import systemlast

logger = logging.getLogger(__name__)

DATEI = "schutzwaechter.json"
TAKT = 15.0                  # Sekunden zwischen zwei Messungen
DEFENDER_TAKT = 120.0        # so oft werden Defender-Funde gelesen
DOWNLOAD_TAKT = 60.0         # so oft werden neue Downloads geprueft
SCHADEN_MESSUNGEN = 3        # so oft hintereinander ueber der Schwelle, bevor heruntergefahren wird
KRITISCH_RAM = 97            # ab hier gilt der Arbeitsspeicher als kritisch voll
START_VERZOEGERUNG = 20.0    # erste Messung erst nach dem Start der App
_ENDUNGEN = {".exe", ".dll", ".scr", ".bat", ".cmd", ".ps1", ".vbs", ".js", ".jse", ".msi", ".hta", ".com", ".pif",
             ".lnk", ".jar"}

_aktiv: "Schutzwaechter | None" = None


def gedrosselt() -> bool:
    """Soll Nova gerade kuerzer treten? (fragt z.B. ki_apps vor jedem App-Start)"""
    w = _aktiv
    return bool(w is not None and w.drossel)


# -- Messungen (einzeln austauschbar) ----------------------------------------------------------------------

def akku() -> dict | None:
    """{"prozent", "am_strom"} oder None (kein Akku / unbekannt)."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes

        class _Status(ctypes.Structure):
            _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                        ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                        ("BatteryLifeTime", ctypes.c_ulong), ("BatteryFullLifeTime", ctypes.c_ulong)]

        s = _Status()
        if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)):
            return None
        if s.BatteryFlag & 128 or s.BatteryLifePercent == 255:      # kein Akku / unbekannt
            return None
        return {"prozent": int(s.BatteryLifePercent), "am_strom": s.ACLineStatus == 1}
    except Exception:  # noqa: BLE001
        return None


def _powershell(skript: str, timeout: float = 40.0, lauf=subprocess.run) -> str:
    if sys.platform != "win32":
        return ""
    try:
        r = lauf(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                  "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + skript],
                 capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                 stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.stdout or ""
    except Exception:  # noqa: BLE001
        return ""


def temperatur(ps=_powershell) -> float | None:
    """Hoechste gemeldete Temperatur in Grad Celsius (Thermalzonen) - None, wenn der PC keine meldet."""
    text = ps("Get-CimInstance -Namespace root/cimv2 -ClassName "
              "Win32_PerfFormattedData_Counters_ThermalZoneInformation -ErrorAction Stop | "
              "Select-Object HighPrecisionTemperature, Temperature | ConvertTo-Json -Compress", 30)
    try:
        daten = json.loads(text or "null")
    except ValueError:
        return None
    if isinstance(daten, dict):
        daten = [daten]
    werte = []
    for z in daten or []:
        hp = z.get("HighPrecisionTemperature")
        if hp:
            werte.append(hp / 10.0 - 273.15)
        elif z.get("Temperature"):
            werte.append(float(z["Temperature"]) - 273.15)
    werte = [w for w in werte if 0 < w < 150]
    return round(max(werte), 1) if werte else None


def defender_funde(ps=_powershell) -> list[dict]:
    """Defender-Funde: [{"id", "zeit", "entfernt", "dateien", "prozess"}] (ohne Admin lesbar)."""
    text = ps("Get-MpThreatDetection -ErrorAction Stop | Select-Object DetectionID, ThreatID, ActionSuccess, "
              "Resources, ProcessName, @{n='Zeit';e={$_.InitialDetectionTime.ToString('o')}} | "
              "ConvertTo-Json -Compress -Depth 3", 60)
    try:
        daten = json.loads(text or "null")
    except ValueError:
        return []
    if isinstance(daten, dict):
        daten = [daten]
    funde = []
    for d in daten or []:
        if not isinstance(d, dict):
            continue
        dateien = []
        for r in d.get("Resources") or []:
            r = str(r or "")
            if r.lower().startswith("file:_"):
                dateien.append(r[6:])
        funde.append({"id": str(d.get("DetectionID") or f"{d.get('ThreatID')}-{d.get('Zeit')}"),
                      "bedrohung": str(d.get("ThreatID") or ""), "zeit": str(d.get("Zeit") or ""),
                      "entfernt": bool(d.get("ActionSuccess")), "dateien": dateien,
                      "prozess": str(d.get("ProcessName") or "")})
    return funde


def gefahr(messung: dict, temp_grenze: int = 100) -> tuple[int, list[str]]:
    """Geschaetzte Gefahr eines Hardware-/Software-Schadens in Prozent (0..100) mit Gruenden."""
    stufen: list[tuple[int, str]] = []
    t = messung.get("temp")
    if t is not None:
        if t >= temp_grenze + 5:
            stufen.append((97, f"Temperatur {t}  GradC - weit ueber der kritischen Grenze ({temp_grenze}  GradC)"))
        elif t >= temp_grenze:
            stufen.append((92, f"Temperatur {t}  GradC - kritische Grenze ({temp_grenze}  GradC) erreicht"))
        elif t >= temp_grenze - 8:
            stufen.append((60, f"Temperatur {t}  GradC - nahe der kritischen Grenze"))
    a = messung.get("akku")
    if a and not a.get("am_strom"):
        if a["prozent"] <= 2:
            stufen.append((93, f"Akku fast leer ({a['prozent']} %), nicht am Strom - Datenverlust droht"))
        elif a["prozent"] <= 5:
            stufen.append((70, f"Akku sehr schwach ({a['prozent']} %), nicht am Strom"))
    frei = messung.get("platte_frei_gb")
    if frei is not None and frei < 0.5:
        stufen.append((65, f"Systemlaufwerk fast voll ({frei} GB frei) - Windows und Programme koennen Schaden nehmen"))
    ram = messung.get("ram")
    if ram is not None and ram >= 99:
        stufen.append((45, f"Arbeitsspeicher zu {ram} % belegt - Programme koennen abstuerzen"))
    if not stufen:
        return 0, []
    stufen.sort(key=lambda s: -s[0])
    # Mehrere Gefahren zugleich erhoehen die Gesamtgefahr etwas.
    wert = min(100, stufen[0][0] + 3 * (len(stufen) - 1))
    return wert, [s[1] for s in stufen]


def herunterfahren_echt(sekunden: int, grund: str) -> bool:
    if sys.platform != "win32":
        return False
    text = ("Nova-Schutzwaechter: " + grund)[:500].replace('"', "'")
    try:
        r = subprocess.run(["shutdown.exe", "/s", "/t", str(max(30, int(sekunden))), "/c", text], capture_output=True,
                           timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.returncode == 0
    except Exception:  # noqa: BLE001
        return False


def herunterfahren_abbrechen_echt() -> bool:
    if sys.platform != "win32":
        return False
    try:
        r = subprocess.run(["shutdown.exe", "/a"], capture_output=True, timeout=30,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.returncode == 0
    except Exception:  # noqa: BLE001
        return False


def _download_ordner() -> list[Path]:
    home = Path.home()
    return [p for p in (home / "Downloads", home / "Desktop") if p.is_dir()]


class Schutzwaechter:
    def __init__(self, root, einstellungen: Callable[[], object], melden: Callable[[dict], None], *,
                 messen: Callable[[], dict] | None = None, temp_fn=temperatur, akku_fn=akku,
                 defender_fn=defender_funde, herunterfahren_fn=herunterfahren_echt,
                 abbrechen_fn=herunterfahren_abbrechen_echt, behandeln_fn=None, hashliste_fn=None,
                 download_ordner_fn=_download_ordner, last_abwerfen_fn=None, uhr=time.monotonic,
                 eigene: tuple = ()):
        self.root = Path(root) if root else None
        self._einst = einstellungen
        self._melden = melden
        self._messen = messen or (lambda: systemlast.lage(0.5))
        self._temp_fn, self._akku_fn, self._defender_fn = temp_fn, akku_fn, defender_fn
        self._runter, self._abbrechen = herunterfahren_fn, abbrechen_fn
        self._behandeln = behandeln_fn
        self._hashliste_fn = hashliste_fn
        self._download_fn = download_ordner_fn
        self._abwerfen = last_abwerfen_fn
        self._uhr = uhr
        self.eigene = tuple(eigene)
        self.drossel = False
        self.letzte: dict = {}
        self.gefahr = 0
        self.gefahr_gruende: list[str] = []
        self.ereignisse: list[dict] = []
        self.herunterfahren_bis: float | None = None
        self._ueber_seit: float | None = None
        self._kritisch_zaehler = 0
        self._schaden_zaehler = 0
        self._letzte_temp = (-1e9, None)
        self._letzte_defender = -1e9
        self._letzte_downloads = -1e9
        self._download_stand = time.time()
        self._stopp = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._gesehen = self._laden().get("gesehen")    # None = erster Lauf: alte Funde nur merken

    # -- Speicher --------------------------------------------------------------------------------------------
    def _datei(self) -> Path | None:
        return self.root / "data" / DATEI if self.root else None

    def _laden(self) -> dict:
        p = self._datei()
        try:
            d = json.loads(p.read_text(encoding="utf-8")) if p else {}
            return d if isinstance(d, dict) else {}
        except Exception:  # noqa: BLE001
            return {}

    def _speichern(self) -> None:
        p = self._datei()
        if not p:
            return
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({"gesehen": sorted(self._gesehen or [])[-500:]}), encoding="utf-8")
        except Exception:  # noqa: BLE001
            logger.debug("Schutzwaechter: Speichern ging nicht", exc_info=True)

    # -- Melden ----------------------------------------------------------------------------------------------
    def _ereignis(self, art: str, text: str, **extra) -> None:
        ev = {"art": art, "text": text, "zeit": time.time(), **extra}
        with self._lock:
            self.ereignisse = (self.ereignisse + [ev])[-30:]
        try:
            self._melden({"type": "schutz", **ev, "zustand": self.zustand()})
        except Exception:  # noqa: BLE001
            logger.debug("Schutzwaechter: Melden ging nicht", exc_info=True)

    def _e(self, name: str, standard):
        try:
            wert = getattr(self._einst(), name)
        except Exception:  # noqa: BLE001
            return standard
        if isinstance(standard, bool):
            return bool(wert)
        if isinstance(standard, int):
            try:
                return int(wert)
            except (TypeError, ValueError):
                return standard
        return wert

    # -- Eine Runde --------------------------------------------------------------------------------------------
    def pruefen(self) -> dict:
        """Eine Messung samt aller Folgen (drosseln, abwerfen, herunterfahren, Schadware). Gibt die Messung zurueck."""
        jetzt = self._uhr()
        m = dict(self._messen() or {})
        if jetzt - self._letzte_temp[0] >= 60:          # Temperatur seltener (kostet eine PowerShell)
            self._letzte_temp = (jetzt, self._temp_fn())
        m["temp"] = self._letzte_temp[1]
        m["akku"] = self._akku_fn()
        self.letzte = m
        if self._e("an", True):
            self._last(m, jetzt)
        elif self.drossel:
            self.drossel = False
        self._schaden(m)
        if jetzt - self._letzte_defender >= DEFENDER_TAKT:
            self._letzte_defender = jetzt
            self._defender()
        if jetzt - self._letzte_downloads >= DOWNLOAD_TAKT:
            self._letzte_downloads = jetzt
            self._downloads()
        return m

    def _last(self, m: dict, jetzt: float) -> None:
        cpu_g = max(50, min(100, self._e("cpu_grenze", 95)))
        ram_g = max(50, min(100, self._e("ram_grenze", 92)))
        dauer = max(0, self._e("ueberlast_sekunden", 60))
        ueber = systemlast.zu_voll(m, cpu=cpu_g, ram_prozent=ram_g, ram_frei_gb=0.0)
        if ueber:
            if self._ueber_seit is None:
                self._ueber_seit = jetzt
            if not self.drossel and jetzt - self._ueber_seit >= dauer:
                self.drossel = True
                self._ereignis("drossel", f"Der PC ist am Anschlag ({ueber}). Ich trete kuerzer: neue KI-Apps und "
                                          "Team-Schritte warten, bis wieder Luft ist.")
        else:
            self._ueber_seit = None
            if self.drossel:
                self.drossel = False
                self._ereignis("ok", "Der PC hat wieder Luft - ich arbeite normal weiter.")
        ram = m.get("ram")
        if ram is not None and ram >= KRITISCH_RAM:
            self._kritisch_zaehler += 1
        else:
            self._kritisch_zaehler = 0
        if self._kritisch_zaehler == 2 and self._e("last_abwerfen", True) and self._abwerfen is not None:
            try:
                n = int(self._abwerfen() or 0)
            except Exception:  # noqa: BLE001
                n = 0
            if n:
                self._ereignis("abgeworfen", f"Arbeitsspeicher kritisch voll ({ram} %) - ich habe {n} meiner eigenen "
                                             "Zusatz-Programme beendet, damit der PC nicht einfriert.")

    def _schaden(self, m: dict) -> None:
        wert, gruende = gefahr(m, max(60, min(130, self._e("temp_grenze", 100))))
        self.gefahr, self.gefahr_gruende = wert, gruende
        schwelle = max(50, min(100, self._e("schaden_schwelle", 90)))
        if wert >= schwelle:
            self._schaden_zaehler += 1
        else:
            self._schaden_zaehler = 0
            return
        if self.herunterfahren_bis is not None:
            return
        if self._schaden_zaehler == 1:
            self._ereignis("gefahr", f"Schadensgefahr {wert} %: " + "; ".join(gruende)
                           + (" - wenn das so bleibt, fahre ich den PC herunter." if self._e("herunterfahren", False)
                              else " - Herunterfahren ist in den Einstellungen aus."))
        if self._schaden_zaehler >= SCHADEN_MESSUNGEN and self._e("herunterfahren", False):
            sek = max(30, min(600, self._e("countdown", 120)))
            if self._runter(sek, f"Schadensgefahr {wert} % ({gruende[0]})"):
                self.herunterfahren_bis = time.time() + sek
                self._ereignis("herunterfahren", f"Ich fahre den PC in {sek} Sekunden herunter: {gruende[0]}. "
                                                 "Speichere deine Arbeit - oder brich das Herunterfahren ab.",
                               countdown=sek)

    def abbrechen(self) -> dict:
        ok = bool(self._abbrechen())
        self.herunterfahren_bis = None
        self._schaden_zaehler = 0
        self._ereignis("abgebrochen", "Herunterfahren abgebrochen." if ok else
                       "Abbrechen hat nicht geklappt - in Windows mit 'shutdown /a' abbrechen.")
        return {"ok": ok}

    # -- Schadsoftware ---------------------------------------------------------------------------------------
    def _defender(self) -> None:
        try:
            funde = self._defender_fn()
        except Exception:  # noqa: BLE001
            return
        erster = self._gesehen is None
        gesehen = set(self._gesehen or [])
        neu = [f for f in funde if f["id"] not in gesehen]
        self._gesehen = sorted(gesehen | {f["id"] for f in funde})
        if neu or erster:
            self._speichern()
        if erster:
            return                                     # alte Funde aus der Zeit vor dem Waechter nur merken
        for f in neu:
            if f["entfernt"]:
                continue                               # Defender hat es schon erledigt
            for datei in f["dateien"] or []:
                self._sicherer_fund(datei, f"Windows Defender (Bedrohung {f['bedrohung']}, nicht entfernt)")

    def _downloads(self) -> None:
        if self._hashliste_fn is None:
            return
        try:
            liste = self._hashliste_fn()
        except Exception:  # noqa: BLE001
            return
        stand, self._download_stand = self._download_stand, time.time()
        if not liste:
            return
        from . import virenscan

        for ordner in self._download_fn():
            try:
                dateien = [p for p in ordner.iterdir() if p.is_file() and p.suffix.lower() in _ENDUNGEN]
            except OSError:
                continue
            for p in dateien[:400]:
                try:
                    st = p.stat()
                    if st.st_mtime < stand - 5 or st.st_size > 200 * 1024 * 1024:
                        continue
                    if virenscan.sha256_datei(str(p)) in liste:
                        self._sicherer_fund(str(p), "Malware-Datenbank (Fingerabdruck bekannter Schadsoftware)")
                except OSError:
                    continue

    def _sicherer_fund(self, pfad: str, quelle: str) -> None:
        name = Path(pfad).name
        if not self._e("schadware_auto", False) or self._behandeln is None:
            self._ereignis("schadware", f"Sicher erkannte Schadsoftware: {name} ({quelle}). Selbst eingreifen ist "
                                        "aus - im Virenscan in Quarant\u00e4ne schieben?", pfad=pfad)
            return
        from . import virenscan

        b = virenscan.Befund(id=virenscan.befund_id("datei", pfad, name), art="datei", stufe="hoch",
                             titel=f"Schadsoftware: {name}", pfad=pfad, gruende=[quelle], quelle=quelle,
                             bestaetigt=True, empfehlung="quarantaene")
        try:
            r = self._behandeln(b)
        except Exception as exc:  # noqa: BLE001
            r = {"ok": False, "error": str(exc)}
        if r.get("ok"):
            self._ereignis("schadware", f"Schadsoftware gestoppt: {r.get('text') or name}. Liegt umkehrbar in der "
                                        "Quarant\u00e4ne.", pfad=pfad)
        else:
            self._ereignis("schadware", f"Schadsoftware {name} erkannt, Eingreifen ging nicht: {r.get('error')}",
                           pfad=pfad)

    # -- Hintergrund -------------------------------------------------------------------------------------------
    def zustand(self) -> dict:
        m = self.letzte or {}
        return {"an": self._e("an", True), "gedrosselt": self.drossel, "cpu": m.get("cpu"), "ram": m.get("ram"),
                "ram_frei_gb": m.get("ram_frei_gb"), "platte_frei_gb": m.get("platte_frei_gb"), "temp": m.get("temp"),
                "akku": m.get("akku"), "gefahr": self.gefahr, "gefahr_gruende": list(self.gefahr_gruende),
                "herunterfahren": self._e("herunterfahren", False), "schadware_auto": self._e("schadware_auto", False),
                "schwelle": self._e("schaden_schwelle", 90),
                "countdown_bis": self.herunterfahren_bis, "ereignisse": list(self.ereignisse[-10:])}

    def starten(self, verzoegerung: float = START_VERZOEGERUNG) -> None:
        global _aktiv
        _aktiv = self
        if self._thread and self._thread.is_alive():
            return

        def schleife():
            if self._stopp.wait(verzoegerung):
                return
            while not self._stopp.is_set():
                try:
                    self.pruefen()
                except Exception:  # noqa: BLE001 - der Waechter darf nie abstuerzen
                    logger.debug("Schutzwaechter: Runde ging nicht", exc_info=True)
                if self._stopp.wait(TAKT):
                    return

        self._thread = threading.Thread(target=schleife, name="schutzwaechter", daemon=True)
        self._thread.start()

    def stoppen(self) -> None:
        global _aktiv
        self._stopp.set()
        if _aktiv is self:
            _aktiv = None
