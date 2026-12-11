"""Hardware-Erkennung (vor allem Windows) fuer das Strata-Leistungs-Profil: GPU-Name, VRAM, RAM, physische
Kerne. Die Werte werden gecacht (config/hardware.json); 'neu messen' erzwingt eine frische Messung. Alles
degradiert freundlich: laesst sich etwas nicht ermitteln, steht dort None/null, nichts stuerzt ab.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

HARDWARE_JSON = "hardware.json"
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)   # unter Windows kein Konsolenfenster aufblitzen


def _run(cmd: list[str], timeout: float = 8.0) -> str:
    """Ein Hilfsprogramm aufrufen und die Ausgabe holen; bei jedem Problem leer."""
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout,
                             creationflags=_NO_WINDOW)
        return out.stdout or ""
    except Exception:  # noqa: BLE001 - Programm fehlt / Timeout / kein Windows
        return ""


def _nvidia() -> tuple[str | None, float | None]:
    """(Name, VRAM in GB) der NVIDIA-GPU via nvidia-smi - die zuverlaessigste Quelle, wenn vorhanden."""
    out = _run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"])
    for line in out.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 2 and parts[1].replace(".", "", 1).isdigit():
            return parts[0] or None, round(float(parts[1]) / 1024, 1)   # MiB -> GB
    return None, None


def _gpu_windows() -> tuple[str | None, float | None]:
    """GPU-Name + VRAM (GB) ueber Windows (CIM/PowerShell), falls kein nvidia-smi. AdapterRAM ist bei
    >4 GB oft zu klein (alter 32-Bit-Wert) - dann ist VRAM eben unbekannt (None)."""
    ps = ("Get-CimInstance Win32_VideoController | Sort-Object AdapterRAM -Descending | "
          "Select-Object -First 1 Name,AdapterRAM | ConvertTo-Json -Compress")
    out = _run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps])
    name, vram = None, None
    try:
        d = json.loads(out) if out.strip() else {}
        if isinstance(d, list):
            d = d[0] if d else {}
        name = (str(d.get("Name") or "")).strip() or None
        ram = d.get("AdapterRAM")
        if isinstance(ram, (int, float)) and ram > 0:
            gb = ram / (1024 ** 3)
            if 0.3 <= gb <= 4.05:   # ueber ~4 GB ist der 32-Bit-Wert unglaubwuerdig -> lieber unbekannt
                vram = round(gb, 1)
    except Exception:  # noqa: BLE001
        pass
    return name, vram


def _ram_gb() -> float | None:
    try:
        import psutil

        return round(psutil.virtual_memory().total / (1024 ** 3), 1)
    except Exception:  # noqa: BLE001
        return None


def _physische_kerne() -> int | None:
    try:
        import psutil

        kerne = psutil.cpu_count(logical=False)
        if kerne:
            return int(kerne)
    except Exception:  # noqa: BLE001
        pass
    log = os.cpu_count()
    return max(1, log // 2) if log else None   # grobe Schaetzung ohne psutil (meist 2 Threads/Kern)


def messen() -> dict:
    """Frisch messen (ohne Cache). Gibt {gpu, vram_gb, ram_gb, kerne, zeit}; Unbekanntes = None."""
    name, vram = _nvidia()
    if not name:
        wname, wvram = _gpu_windows()
        name = name or wname
        vram = vram if vram is not None else wvram
    return {"gpu": name, "vram_gb": vram, "ram_gb": _ram_gb(),
            "kerne": _physische_kerne(), "zeit": time.time()}


def _pfad(root: str | Path) -> Path:
    return Path(root) / "config" / HARDWARE_JSON


def laden(root: str | Path, neu: bool = False) -> dict:
    """Gecachte Hardware-Infos lesen; neu=True misst frisch und speichert (fuer den Knopf 'neu messen').
    Fehlt die Datei, wird einmal gemessen und gespeichert."""
    pfad = _pfad(root)
    if not neu:
        try:
            daten = json.loads(pfad.read_text(encoding="utf-8"))
            if isinstance(daten, dict) and (daten.get("gpu") is not None or daten.get("ram_gb")):
                return daten
        except Exception:  # noqa: BLE001
            pass
    hw = messen()
    try:
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_text(json.dumps(hw, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return hw
