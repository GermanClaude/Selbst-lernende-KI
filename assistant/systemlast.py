"""Wie stark ist der PC gerade ausgelastet? (CPU, Arbeitsspeicher, Datentraeger) - ohne Zusatzpakete.

Unter Windows direkt ueber die Systemfunktionen (ctypes); sonst ueber psutil, falls vorhanden. Jede Messung
darf scheitern - dann steht None im Ergebnis und niemand bremst wegen einer kaputten Messung.
Wird vom Entwickler-Team (nicht zu viele KI-Apps gleichzeitig) und vom Schutzwaechter benutzt.
"""
from __future__ import annotations

import shutil
import sys
import time
from pathlib import Path


def ram() -> dict | None:
    """{"gesamt_gb", "frei_gb", "prozent"} - belegter Arbeitsspeicher in Prozent."""
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes as w

            class _Status(ctypes.Structure):
                _fields_ = [("dwLength", w.DWORD), ("dwMemoryLoad", w.DWORD), ("ullTotalPhys", ctypes.c_ulonglong),
                            ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong),
                            ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                            ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

            s = _Status()
            s.dwLength = ctypes.sizeof(_Status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)):
                gb = 1024 ** 3
                return {"gesamt_gb": round(s.ullTotalPhys / gb, 1), "frei_gb": round(s.ullAvailPhys / gb, 2),
                        "prozent": int(s.dwMemoryLoad)}
        except Exception:  # noqa: BLE001
            pass
    try:
        import psutil

        v = psutil.virtual_memory()
        return {"gesamt_gb": round(v.total / 1024 ** 3, 1), "frei_gb": round(v.available / 1024 ** 3, 2),
                "prozent": int(v.percent)}
    except Exception:  # noqa: BLE001
        return None


def _cpu_zeiten() -> tuple[int, int] | None:
    """(leerlauf, gesamt) in 100-ns-Schritten seit dem Start."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes as w

        leer, kern, nutzer = w.FILETIME(), w.FILETIME(), w.FILETIME()
        if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(leer), ctypes.byref(kern), ctypes.byref(nutzer)):
            return None

        def zahl(ft) -> int:
            return (ft.dwHighDateTime << 32) | ft.dwLowDateTime
        # Kernel-Zeit enthaelt die Leerlaufzeit schon.
        return zahl(leer), zahl(kern) + zahl(nutzer)
    except Exception:  # noqa: BLE001
        return None


def cpu_prozent(warte: float = 0.4) -> int | None:
    """Prozessor-Auslastung in Prozent, gemessen ueber `warte` Sekunden."""
    a = _cpu_zeiten()
    if a is not None:
        time.sleep(max(0.05, warte))
        b = _cpu_zeiten()
        if b is not None:
            gesamt = b[1] - a[1]
            if gesamt > 0:
                return max(0, min(100, round(100 * (1 - (b[0] - a[0]) / gesamt))))
    try:
        import psutil

        return int(psutil.cpu_percent(interval=max(0.05, warte)))
    except Exception:  # noqa: BLE001
        return None


def datentraeger(pfad: str | Path | None = None) -> dict | None:
    """{"frei_gb", "prozent"} fuer das Laufwerk von `pfad` (Standard: Systemlaufwerk)."""
    try:
        ziel = Path(pfad) if pfad else Path(Path.home().anchor or "/")
        u = shutil.disk_usage(ziel)
        return {"frei_gb": round(u.free / 1024 ** 3, 1), "prozent": round(100 * u.used / u.total) if u.total else 0}
    except Exception:  # noqa: BLE001
        return None


def lage(warte: float = 0.4) -> dict:
    """Momentaufnahme: {"cpu": %, "ram": %, "ram_frei_gb": GB, "platte": %, "platte_frei_gb": GB}."""
    r = ram() or {}
    d = datentraeger() or {}
    return {"cpu": cpu_prozent(warte), "ram": r.get("prozent"), "ram_frei_gb": r.get("frei_gb"),
            "platte": d.get("prozent"), "platte_frei_gb": d.get("frei_gb")}


def zu_voll(l: dict, cpu: int = 92, ram_prozent: int = 90, ram_frei_gb: float = 1.0) -> str:
    """Grund, warum JETZT nichts Neues mehr starten sollte ('' = alles gut). Fehlende Werte bremsen nicht."""
    if l.get("ram") is not None and l["ram"] >= ram_prozent:
        return f"Arbeitsspeicher zu {l['ram']} % belegt"
    if l.get("ram_frei_gb") is not None and l["ram_frei_gb"] < ram_frei_gb:
        return f"nur noch {l['ram_frei_gb']} GB Arbeitsspeicher frei"
    if l.get("cpu") is not None and l["cpu"] >= cpu:
        return f"Prozessor zu {l['cpu']} % ausgelastet"
    return ""
