"""Selbsttest: Nova prueft ihren eigenen Programmcode (Auftrag 9, Schritt 4).

Faehrt die mitgelieferte Testsammlung (pytest) in einem EIGENEN Prozess und liefert eine kurze,
ehrliche Zusammenfassung (wie viele bestanden/fehlgeschlagen, welche fehlgeschlagen). Bewusst
begrenzt und sicher:
  - laeuft nur im Programm-/Repo-Ordner und in temporaeren Ordnern, nie in Nutzerdaten;
  - kein Installieren, kein Netz, keine Aenderung an Einstellungen (nur Tests ausfuehren);
  - eigenes Zeitlimit (Standard 300 s) und abbrechbar (Stopp-Knopf).

Der bestehende Sicherheits-Selbsttest (Werkzeug sicherheits_check) bleibt davon unberuehrt - das hier
ist der CODE-Selbsttest.
"""
from __future__ import annotations

import logging
import re
import subprocess
import sys
import time
from pathlib import Path

logger = logging.getLogger("ki.selbsttest")

STANDARD_TIMEOUT = 300.0
_ZUSAMMENFASSUNG = re.compile(
    r"(?:(\d+) failed)?[,\s]*(?:(\d+) passed)?[,\s]*(?:(\d+) skipped)?[,\s]*(?:(\d+) error)?", re.I)


def _zahlen(ausgabe: str) -> dict:
    """Aus der pytest-Schlusszeile (z.B. '3 failed, 120 passed, 2 skipped') die Zahlen holen."""
    bestanden = fehlgeschlagen = uebersprungen = fehler = 0
    for zeile in reversed(ausgabe.splitlines()):
        z = zeile.strip().strip("=").strip()
        if "passed" in z or "failed" in z or "error" in z:
            for n, wort in re.findall(r"(\d+)\s+(passed|failed|skipped|error|errors)", z):
                n = int(n)
                if wort == "passed":
                    bestanden = n
                elif wort == "failed":
                    fehlgeschlagen = n
                elif wort == "skipped":
                    uebersprungen = n
                else:
                    fehler = n
            if bestanden or fehlgeschlagen or fehler:
                break
    return {"bestanden": bestanden, "fehlgeschlagen": fehlgeschlagen,
            "uebersprungen": uebersprungen, "fehler": fehler}


def _fehlgeschlagene_namen(ausgabe: str, grenze: int = 15) -> list[str]:
    namen = [z.split(" ", 1)[1].split(" - ")[0].strip()
             for z in ausgabe.splitlines() if z.startswith("FAILED ")]
    return namen[:grenze]


def _sichere_bereich_args(teil: str, root: Path) -> list[str] | None:
    """Nur ungefaehrliche pytest-Argumente erlauben: Test-Pfade UNTER root/tests und '-k <stichwort>'.
    Alles andere (z.B. --basetemp=<Ordner> loescht diesen Ordner, -p/-c laden fremden Code, Pfade
    ausserhalb von tests/ fuehren fremden Code aus) wird abgelehnt -> gibt None zurueck."""
    if not teil:
        return []
    tokens = teil.split()
    tests_dir = (root / "tests").resolve()
    out: list[str] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok == "-k":                                   # Filter: '-k <stichwort>'
            if i + 1 >= len(tokens) or not re.match(r"^[A-Za-z0-9_.\-]+$", tokens[i + 1]):
                return None
            out += ["-k", tokens[i + 1]]
            i += 2
            continue
        if tok.startswith("-k") and re.match(r"^[A-Za-z0-9_.\-]+$", tok[2:]):
            out.append(tok)
            i += 1
            continue
        if tok.startswith("-"):                           # keine sonstigen Optionen
            return None
        pfad_teil = tok.split("::", 1)[0]                 # Test-Pfad, evtl. mit ::test_name
        p = Path(pfad_teil)
        try:
            ziel = (p if p.is_absolute() else root / p).resolve()
            ziel.relative_to(tests_dir)
        except (OSError, ValueError):
            return None
        out.append(tok)
        i += 1
    return out


def laufen(root: Path | str, bereich: str = "", timeout: float = STANDARD_TIMEOUT,
           cancel=None) -> dict:
    """pytest im Ordner `root` ausfuehren. `bereich`: optionaler Test-Pfad/-Filter (z.B. 'tests/test_app.py'
    oder '-k sicherheit'). Gibt ein Ergebnis-Dict zurueck; wirft nie, meldet Fehler im Dict."""
    root = Path(root)
    tests = root / "tests"
    if not tests.is_dir():
        return {"ok": False, "grund": "keine_tests",
                "text": "Hier liegt keine Testsammlung (Ordner 'tests' fehlt) - der Code-Selbsttest "
                        "ist nur in einer Entwickler-/Repo-Umgebung moeglich."}
    argv = [sys.executable, "-m", "pytest", "-p", "no:randomly", "-q", "--no-header"]
    sicher = _sichere_bereich_args((bereich or "").strip(), root)
    if sicher is None:
        return {"ok": False, "grund": "ungueltiger_bereich",
                "text": "Der Bereich darf nur ein Test UNTER 'tests/' sein (z.B. tests/test_app.py oder "
                        "tests/test_app.py::test_x) oder ein Filter '-k <stichwort>'. Andere pytest-Optionen "
                        "sind hier nicht erlaubt."}
    argv += sicher
    start = time.perf_counter()
    try:
        proc = subprocess.Popen(argv, cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL,   # ohne gueltige Konsole sonst "Handle ungueltig"
                                text=True, encoding="utf-8", errors="replace",
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError as exc:
        return {"ok": False, "grund": "start_fehlgeschlagen", "text": f"pytest liess sich nicht starten: {exc}"}

    frist = time.perf_counter() + float(timeout or STANDARD_TIMEOUT)
    while True:
        try:
            ausgabe = proc.communicate(timeout=0.3)[0]
            break
        except subprocess.TimeoutExpired:
            if cancel is not None and getattr(cancel, "is_set", lambda: False)():
                proc.kill()
                return {"ok": False, "grund": "abgebrochen", "text": "Selbsttest abgebrochen."}
            if time.perf_counter() >= frist:
                proc.kill()
                try:
                    proc.communicate(timeout=5)
                except Exception:  # noqa: BLE001
                    pass
                return {"ok": False, "grund": "zeitlimit",
                        "text": f"Selbsttest nach {int(timeout)} s abgebrochen (Zeitlimit)."}
    dauer = time.perf_counter() - start
    zahlen = _zahlen(ausgabe or "")
    gruen = proc.returncode == 0
    ergebnis = {
        "ok": True, "gruen": gruen, "returncode": proc.returncode, "dauer_s": round(dauer, 1),
        **zahlen, "fehlgeschlagene": _fehlgeschlagene_namen(ausgabe or ""),
    }
    ergebnis["text"] = zusammenfassung(ergebnis)
    try:
        logger.info("Selbsttest: %s", ergebnis["text"].replace("\n", " | "))
    except Exception:  # noqa: BLE001
        pass
    return ergebnis


def zusammenfassung(e: dict) -> str:
    if not e.get("ok"):
        return e.get("text", "Selbsttest nicht moeglich.")
    teile = [f"{e['bestanden']} bestanden"]
    if e.get("fehlgeschlagen"):
        teile.append(f"{e['fehlgeschlagen']} FEHLGESCHLAGEN")
    if e.get("fehler"):
        teile.append(f"{e['fehler']} Fehler")
    if e.get("uebersprungen"):
        teile.append(f"{e['uebersprungen']} uebersprungen")
    kopf = ("Selbsttest gruen: " if e.get("gruen") else "Selbsttest MIT PROBLEMEN: ") + ", ".join(teile)
    kopf += f" (in {e.get('dauer_s', 0)} s)."
    if e.get("fehlgeschlagene"):
        kopf += "\nFehlgeschlagen:\n- " + "\n- ".join(e["fehlgeschlagene"])
    return kopf
