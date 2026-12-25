"""Nach dem Bauen: den Programmordner zippen (Ordner-Installation, ab 1.171).

    python packaging/programm_packen.py [--dist dist]

Erwartet:  dist/Nova-Programm/   (pyinstaller packaging/ki.spec)
Erzeugt:   dist/Nova-Programm.zip
Die Starter (dist/KI-App.exe + dist/KI.exe) baut packaging/starter_bauen.py. Veroeffentlicht und mit
update_signieren.py --release signiert werden genau diese drei Dateien (dazu entsteht dort das signierte
Datei-Verzeichnis programm-dateien.json fuer das Teil-Update).

Ab 3.1 liegen die beiden grossen exe im Programmordner (KI-App.exe/KI.exe, darin steckt der ganze Python-Code)
UNKOMPRIMIERT im Zip: sie lassen sich ohnehin kaum packen (~2 %), und nur so kann das Teil-Update einzelne
16-KB-Bloecke daraus holen statt der ganzen 38 MB (assistant/programm_delta.py).
"""
from __future__ import annotations

import argparse
import shutil
import sys
import zipfile
from pathlib import Path

PFLICHT = ("KI-App.exe", "KI.exe")


def unkomprimiert(pfad: Path, ordner: Path) -> bool:
    """Die exe direkt im Programmordner (nicht unter _internal) kommen unkomprimiert ins Zip."""
    return pfad.parent == ordner and pfad.suffix.lower() == ".exe"


def packen(dist: Path) -> Path:
    ordner = dist / "Nova-Programm"
    for name in PFLICHT:
        if not (ordner / name).is_file():
            raise SystemExit(f"{ordner / name} fehlt - erst 'pyinstaller packaging/ki.spec' laufen lassen.")
    ziel = dist / "Nova-Programm.zip"
    ziel.unlink(missing_ok=True)
    dateien = sorted(p for p in ordner.rglob("*") if p.is_file())
    with zipfile.ZipFile(ziel, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in dateien:
            info = zipfile.ZipInfo(p.relative_to(ordner).as_posix(), date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED if unkomprimiert(p, ordner) else zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with open(p, "rb") as fh, zf.open(info, "w") as out:
                shutil.copyfileobj(fh, out, 1 << 20)
    return ziel


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--dist", default="dist")
    args = p.parse_args(argv)
    dist = Path(args.dist)
    z = packen(dist)
    print(f"{z}: {z.stat().st_size // 1048576} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
