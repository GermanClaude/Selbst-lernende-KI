"""Baut den Nova-Starter (KI-App.exe + KI.exe der Ordner-Installation) aus packaging/starter/NovaStarter.cs.

    python packaging/starter_bauen.py [--ziel dist]

Mit dem C#-Compiler, der in jedem Windows steckt (.NET Framework 4.x: %WINDIR%\\Microsoft.NET\\Framework64\\
v4.0.30319\\csc.exe) - keine Zusatz-Software. Version (assistant/__init__.py) und oeffentlicher Schluessel
(assistant/ordnerinstallation.py) werden in eine erzeugte Datei geschrieben, damit es nur EINE Quelle gibt.

Mindestgroesse: Updater bis 1.169 nehmen nur exe-Dateien ab 1 MB an (Schutz vor Fehlseiten statt Programm).
Damit alte Installationen den Starter bekommen, enthaelt er einen gut 1 MB grossen, harmlosen Platzhalter
(eingebettete Ressource, wird nie gelesen).
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
QUELLE = WURZEL / "packaging" / "starter" / "NovaStarter.cs"
VERWEISE = ("System.dll", "System.Core.dll", "System.Numerics.dll", "System.IO.Compression.dll",
            "System.IO.Compression.FileSystem.dll", "System.Web.Extensions.dll", "System.Windows.Forms.dll",
            "System.Drawing.dll")
MIN_GROESSE = 1_100_000


def csc_pfad() -> Path | None:
    win = Path(os.environ.get("WINDIR") or os.environ.get("SystemRoot") or r"C:\Windows")
    for rahmen in ("Framework64", "Framework"):
        p = win / "Microsoft.NET" / rahmen / "v4.0.30319" / "csc.exe"
        if p.is_file():
            return p
    return None


def version_lesen() -> str:
    text = (WURZEL / "assistant" / "__init__.py").read_text(encoding="utf-8")
    m = re.search(r"""__version__\s*=\s*["']([0-9.]+)["']""", text)
    if not m:
        raise SystemExit("Keine __version__ in assistant/__init__.py gefunden.")
    return m.group(1)


def erzeugt_cs(version: str, n: int | None = None) -> str:
    """n: NUR fuer Tests ein anderer (Test-)Schluessel - Release-Builds nehmen immer den echten."""
    sys.path.insert(0, str(WURZEL))
    from assistant import ordnerinstallation

    schluessel = n or ordnerinstallation.OEFFENTLICH_N

    if not re.fullmatch(r"\d+(\.\d+){1,3}", version):
        raise SystemExit(f"Ungueltige Version: {version}")
    return (
        "// ERZEUGT von packaging/starter_bauen.py - nicht von Hand aendern.\n"
        '[assembly: System.Reflection.AssemblyTitle("Nova")]\n'
        '[assembly: System.Reflection.AssemblyDescription("Nova - Starter")]\n'
        '[assembly: System.Reflection.AssemblyProduct("Nova - Selbst-lernende KI")]\n'
        f'[assembly: System.Reflection.AssemblyFileVersion("{version}")]\n'
        f'[assembly: System.Reflection.AssemblyVersion("{version}")]\n'
        "static partial class NovaStarter\n{\n"
        f'    const string Version = "{version}";\n'
        f'    const string OeffentlichN = "{schluessel:x}";\n'
        "}\n"
    )


def platzhalter(pfad: Path) -> Path:
    zeile = (b"Nova-Starter: Platzhalter, damit auch aeltere Nova-Updater (bis 1.169, Mindestgroesse 1 MB) "
             b"diesen Starter annehmen. Wird nie gelesen.\n")
    pfad.write_bytes(zeile * (MIN_GROESSE // len(zeile) + 1))
    return pfad


def bauen(ziel: Path, version: str | None = None, arbeit: Path | None = None, csc: Path | None = None,
          n: int | None = None) -> list[Path]:
    csc = csc or csc_pfad()
    if csc is None:
        raise SystemExit("Kein C#-Compiler gefunden (.NET Framework 4.x fehlt?).")
    version = version or version_lesen()
    arbeit = Path(arbeit or (WURZEL / "build" / "starter"))
    arbeit.mkdir(parents=True, exist_ok=True)
    ziel.mkdir(parents=True, exist_ok=True)
    erzeugt = arbeit / "Erzeugt.cs"
    erzeugt.write_text(erzeugt_cs(version, n), encoding="ascii")
    fuell = platzhalter(arbeit / "platzhalter.bin")
    icon = WURZEL / "packaging" / "ki.ico"
    gebaut = []
    for name, art, define in (("KI-App.exe", "winexe", "/define:APP"), ("KI.exe", "exe", "")):
        aus = ziel / name
        cmd = [str(csc), "/nologo", "/optimize+", "/warn:3", "/codepage:65001", f"/target:{art}", f"/out:{aus}",
               f"/resource:{fuell},Nova.Platzhalter"]
        if define:
            cmd.append(define)
        if icon.is_file():
            cmd.append(f"/win32icon:{icon}")
        cmd += [f"/reference:{v}" for v in VERWEISE]
        cmd += [str(QUELLE), str(erzeugt)]
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              stdin=subprocess.DEVNULL)
        if proc.returncode != 0 or not aus.is_file():
            raise SystemExit(f"C#-Compiler fehlgeschlagen fuer {name}:\n{proc.stdout}\n{proc.stderr}")
        if aus.stat().st_size < 1_000_000:
            raise SystemExit(f"{aus} ist kleiner als 1 MB - alte Updater wuerden ihn ablehnen.")
        gebaut.append(aus)
    return gebaut


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Nova-Starter (KI-App.exe/KI.exe) bauen")
    p.add_argument("--ziel", default="dist")
    p.add_argument("--version", default=None)
    p.add_argument("--arbeit", default=None)
    args = p.parse_args(argv)
    for exe in bauen(Path(args.ziel), args.version, Path(args.arbeit) if args.arbeit else None):
        print(f"{exe}: {exe.stat().st_size / 1048576:.2f} MB (Starter)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
