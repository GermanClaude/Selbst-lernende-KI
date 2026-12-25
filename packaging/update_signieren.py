"""update.sig erzeugen - die kryptografische Unterschrift fuer ein Update.

    python packaging/update_signieren.py <datei-oder-zip> --schluessel <privater.pem> [--version 1.96.0]
    python packaging/update_signieren.py --kanal <Kanal-Ordner> --schluessel <privater.pem>
    python packaging/update_signieren.py --release <dist-Ordner> --schluessel <privater.pem> --version 1.117.0

Der --release-Modus ist der uebliche Weg nach einem Release: er signiert JEDE gebaute .exe im Ordner
und schreibt update.sig (fuer KI-App.exe) und update-terminal.sig (fuer KI.exe). Diese .sig-Dateien
laedt man danach als Release-Assets hoch - erst dann nimmt der Updater das Release an (ohne gueltige
Signatur installiert er nichts).

Warum: Der Updater prueft seit 1.96.0 jede heruntergeladene Update-Datei gegen update.sig
(RSA-3072/SHA-256, derselbe Schluessel wie bei den Premium-Codes). Fehlt die Signatur, wird
NICHTS installiert. Das schuetzt davor, dass jemand das GitHub-Konto uebernimmt und ein Update
ausliefert, das Premium fuer alle freischaltet oder fremden Code startet.

Was hier passiert:
  1. SHA-256 der Datei bilden (bzw. des Zips, das GitHub aus dem Branch baut).
  2. Diesen SHA-256-Text mit dem PRIVATEN Schluessel signieren (PKCS#1 v1.5 / SHA-256).
  3. update.sig daneben schreiben: {"format": 1, "version": ..., "sha256": ..., "sig": ...}

Der private Schluessel liegt NUR beim Entwickler (im Codegenerator). Dieses Skript laeuft deshalb
nur auf seinem Rechner. Es liest den Schluessel aus einer PEM-Datei - entweder PKCS#1
("BEGIN RSA PRIVATE KEY") oder PKCS#8 ("BEGIN PRIVATE KEY"), ohne Passwort.

Ehrlich zur Grenze: Ein Zipball von GitHub laesst sich nicht byte-genau vorhersagen (GitHub packt
den obersten Ordner mit Commit-Kuerzel). Fuer Quellcode-Updates gibt es deshalb zwei Wege:
  a) Die Signatur ueber den INHALT: update.sig signiert eine Datei update.sha256, die die
     SHA-256 aller Programmdateien enthaelt (deterministisch, unabhaengig vom Zip-Container).
  b) Fuer die .exe (der Normalfall bei Nutzern): die Datei selbst signieren - das ist exakt und
     der empfohlene Weg.
Dieses Skript kann beides; --art inhalt fuer (a), --art datei fuer (b).
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import sys
from pathlib import Path

FORMAT = 1
# Release-Modus: jede gebaute .exe bekommt ihre eigene Signatur (verschiedene Bytes = verschiedener
# SHA-256). KI-App.exe (Haupt-/App-Fassung) -> update.sig, diesen Namen kennen auch Staende vor 1.117;
# KI.exe (Terminal-Fassung) -> update-terminal.sig.
# Ab 1.171 (Ordner-Installation): KI-App.exe/KI.exe sind die kleinen Starter; das Programm selbst kommt als
# Nova-Programm.zip -> programm.sig (prueft der Starter beim ersten Einrichten und der Updater).
RELEASE_SIGNATUREN = (("KI-App.exe", "update.sig"), ("KI.exe", "update-terminal.sig"),
                      ("Nova-Programm.zip", "programm.sig"))
# Ab 3.1 (Teil-Update): zum Programm-Zip ein signiertes Verzeichnis aller Dateien (SHA-256, Lage im Zip, Bloecke der
# grossen exe). Damit laedt der Updater nur noch Geaendertes (assistant/programm_delta.py).
VERZEICHNIS = ("programm-dateien.json", "programm-dateien.sig")
OEFFENTLICHER_KANAL = "GermanClaude/Selbst-lernende-KI"   # der oeffentliche Update-Kanal (Releases)


# ------------------------------------------------------------------ Schluessel lesen (ohne Zusatzpaket)
def _pem_lesen(pfad: Path) -> tuple[int, int, int]:
    """Liest einen unverschluesselten privaten RSA-Schluessel aus einer PEM-Datei -> (n, e, d)."""
    text = pfad.read_text(encoding="utf-8", errors="replace")
    if "ENCRYPTED" in text:
        raise SystemExit("Der Schluessel ist mit einem Passwort geschuetzt - bitte vorher entschluesseln "
                         "(openssl rsa -in alt.pem -out neu.pem).")
    koerper = "".join(line for line in text.splitlines() if line and not line.startswith("-----"))
    roh = base64.b64decode(koerper)
    if "BEGIN RSA PRIVATE KEY" in text:
        return _pkcs1(roh)
    if "BEGIN PRIVATE KEY" in text:
        return _pkcs8(roh)
    raise SystemExit("Unbekanntes Schluesselformat (erwartet BEGIN RSA PRIVATE KEY oder BEGIN PRIVATE KEY).")


def _der_lesen(daten: bytes, pos: int) -> tuple[int, int, bytes]:
    """Minimaler DER-Leser: liefert (tag, neue_position, inhalt)."""
    tag = daten[pos]
    pos += 1
    laenge = daten[pos]
    pos += 1
    if laenge & 0x80:
        anzahl = laenge & 0x7F
        laenge = int.from_bytes(daten[pos:pos + anzahl], "big")
        pos += anzahl
    return tag, pos + laenge, daten[pos:pos + laenge]


def _pkcs1(roh: bytes) -> tuple[int, int, int]:
    _, _, seq = _der_lesen(roh, 0)
    werte, pos = [], 0
    while pos < len(seq):
        _, pos, inhalt = _der_lesen(seq, pos)
        werte.append(int.from_bytes(inhalt, "big"))
    if len(werte) < 4:
        raise SystemExit("Der Schluessel sieht nicht wie ein RSA-Schluessel aus.")
    return werte[1], werte[2], werte[3]      # n, e, d


def _pkcs8(roh: bytes) -> tuple[int, int, int]:
    _, _, seq = _der_lesen(roh, 0)
    _, pos, _ = _der_lesen(seq, 0)           # Version
    _, pos, _ = _der_lesen(seq, pos)         # Algorithmus
    _, _, innen = _der_lesen(seq, pos)       # OCTET STRING mit dem PKCS#1-Schluessel
    return _pkcs1(innen)


# ------------------------------------------------------------------ Signieren
def _signieren(daten: bytes, n: int, e: int, d: int) -> bytes:
    """RSA-PKCS#1-v1.5/SHA-256 - genau das Format, das premium.signatur_ok prueft."""
    k = (n.bit_length() + 7) // 8
    # Der DigestInfo-Kopf fuer SHA-256 (RFC 8017, Abschnitt 9.2)
    kopf = bytes.fromhex("3031300d060960864801650304020105000420")
    t = kopf + hashlib.sha256(daten).digest()
    if k - len(t) < 11:
        raise SystemExit("Der Schluessel ist zu klein fuer PKCS#1-v1.5 mit SHA-256 (mind. 2048 Bit).")
    em = b"\x00\x01" + b"\xff" * (k - len(t) - 3) + b"\x00" + t
    return pow(int.from_bytes(em, "big"), d, n).to_bytes(k, "big")


def _pruefen(daten: bytes, signatur: bytes, n: int, e: int) -> bool:
    """Gegenprobe mit dem OEFFENTLICHEN Teil - faellt sofort auf, wenn etwas nicht zusammenpasst."""
    k = (n.bit_length() + 7) // 8
    if len(signatur) != k:
        return False
    em = pow(int.from_bytes(signatur, "big"), e, n).to_bytes(k, "big")
    kopf = bytes.fromhex("3031300d060960864801650304020105000420")
    t = kopf + hashlib.sha256(daten).digest()
    return em == b"\x00\x01" + b"\xff" * (k - len(t) - 3) + b"\x00" + t


def _sig_schreiben(ziel: Path, version: str, daten: bytes, n: int, e: int, d: int) -> dict:
    # Unterschrieben wird der SHA-256 der Datei als Hex-TEXT - genau das prueft der Updater
    # (sig_pruefen: signatur_ok(sha256_hex.encode())). Die Datei selbst waere auch moeglich, aber
    # so ist die Signatur an eine kurze, gut lesbare Angabe gebunden.
    sha_text = hashlib.sha256(daten).hexdigest().encode("ascii")
    signatur = _signieren(sha_text, n, e, d)
    if not _pruefen(sha_text, signatur, n, e):
        raise SystemExit("Die Gegenprobe ist fehlgeschlagen - Schluessel passt nicht zur Signatur? "
                         "Nichts geschrieben.")
    inhalt = {"format": FORMAT, "version": version,
              "sha256": hashlib.sha256(daten).hexdigest(),
              "sig": base64.b64encode(signatur).decode("ascii")}
    ziel.write_text(json.dumps(inhalt, indent=1) + "\n", encoding="utf-8")
    return inhalt


def _verzeichnis_schreiben(ordner: Path, ziel_ordner: Path, version: str, n: int, e: int, d: int) -> str:
    """programm-dateien.json aus dem Programm-Zip bauen (mit den Starter-Hashes) und signieren."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from assistant import programm_delta

    starter = {name: hashlib.sha256((ordner / name).read_bytes()).hexdigest()
               for name in ("KI-App.exe", "KI.exe") if (ordner / name).is_file()}
    verzeichnis = programm_delta.verzeichnis_erstellen(ordner / "Nova-Programm.zip", version, starter=starter)
    roh = programm_delta.verzeichnis_bytes(verzeichnis)
    (ziel_ordner / VERZEICHNIS[0]).write_bytes(roh)
    inhalt = _sig_schreiben(ziel_ordner / VERZEICHNIS[1], version, roh, n, e, d)
    mit_bloecken = sum(1 for x in verzeichnis["dateien"] if x.get("bloecke"))
    print(f"{VERZEICHNIS[0]}: {len(verzeichnis['dateien'])} Dateien, {mit_bloecken} mit Bloecken, "
          f"{len(roh) // 1024} KB")
    return inhalt["sha256"]


def _version_aus_repo(wurzel: Path) -> str:
    import re

    text = (wurzel / "assistant" / "__init__.py").read_text(encoding="utf-8")
    treffer = re.search(r'__version__\s*=\s*["\']([^"\']+)["\']', text)
    return treffer.group(1) if treffer else "0.0.0"


def _inhalt_hash(wurzel: Path) -> bytes:
    """Deterministische Kennung des PROGRAMMS (unabhaengig vom Zip-Container).

    Genau das, was der Updater einspielt: alle Dateien unter assistant/, tests/, packaging/ plus
    die Dateien im Wurzelverzeichnis - sortiert, je Datei 'pfad<TAB>sha256'. Daten und
    Einstellungen (data/, workspace/, .env ...) zaehlen nicht mit, die fasst ein Update nie an.
    """
    ordner = ("assistant", "tests", "packaging")
    zeilen = []
    for ordner_name in ordner:
        basis = wurzel / ordner_name
        if not basis.is_dir():
            continue
        for datei in basis.rglob("*"):
            if datei.is_file() and "__pycache__" not in datei.parts and datei.suffix != ".pyc":
                rel = datei.relative_to(wurzel).as_posix()
                zeilen.append(f"{rel}\t{hashlib.sha256(datei.read_bytes()).hexdigest()}")
    for datei in wurzel.iterdir():
        if datei.is_file() and datei.suffix in (".py", ".txt", ".md", ".toml", ".bat", ".sh", ".spec"):
            zeilen.append(f"{datei.name}\t{hashlib.sha256(datei.read_bytes()).hexdigest()}")
    zeilen.sort()
    return ("\n".join(zeilen) + "\n").encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="update.sig fuer ein Nova-Update erzeugen")
    p.add_argument("datei", nargs="?", help="die Datei (z.B. KI.exe), die signiert wird")
    p.add_argument("--kanal", help="Kanal-Ordner: signiert den Programm-Inhalt (deterministisch)")
    p.add_argument("--release", help="Ordner mit den gebauten Programmen (KI-App.exe/KI.exe): signiert "
                                     "jede Fassung und schreibt update.sig + update-terminal.sig")
    p.add_argument("--schluessel", required=True, help="privater RSA-Schluessel als PEM")
    p.add_argument("--version", help="Version fuer update.sig (sonst aus assistant/__init__.py)")
    p.add_argument("--art", choices=("datei", "inhalt"), help="datei = Bytes signieren, inhalt = Programm-Inhalt")
    p.add_argument("--ausgabe", help="Zielpfad (sonst update.sig neben der Datei / im Kanal-Ordner)")
    args = p.parse_args(argv)

    schluessel = Path(args.schluessel).expanduser()
    if not schluessel.is_file():
        raise SystemExit(f"Schluessel nicht gefunden: {schluessel}")
    n, e, d = _pem_lesen(schluessel)

    if args.kanal:
        wurzel = Path(args.kanal).resolve()
        art = args.art or "inhalt"
        version = args.version or _version_aus_repo(wurzel)
        daten = _inhalt_hash(wurzel) if art == "inhalt" else None
        if daten is None:
            raise SystemExit("Im Kanal-Ordner bitte --art inhalt verwenden.")
        ziel = Path(args.ausgabe) if args.ausgabe else wurzel / "update.sig"
        inhalt = _sig_schreiben(ziel, version, daten, n, e, d)
        print(f"update.sig geschrieben: {ziel}")
        print(f"  Version {inhalt['version']}, SHA-256 {inhalt['sha256']}")
        print(f"  Signiert: {art} ({len(daten)} Bytes Beschreibung)")
        return 0

    if args.release:
        ordner = Path(args.release).resolve()
        version = args.version or _version_aus_repo(Path.cwd())
        if version == "0.0.0":
            raise SystemExit("Bitte --version <Release-Version> angeben (kein assistant/__init__.py "
                             "im aktuellen Ordner gefunden).")
        ziel_ordner = Path(args.ausgabe).resolve() if args.ausgabe else ordner
        geschrieben = []
        for exe_name, sig_name in RELEASE_SIGNATUREN:
            exe = ordner / exe_name
            if not exe.is_file():
                continue
            inhalt = _sig_schreiben(ziel_ordner / sig_name, version, exe.read_bytes(), n, e, d)
            geschrieben.append((exe_name, sig_name, inhalt["sha256"]))
        if not geschrieben:
            raise SystemExit(f"Im Ordner {ordner} liegt keine KI-App.exe/KI.exe/Nova-Programm.zip.")
        if (ordner / "Nova-Programm.zip").is_file():
            sha = _verzeichnis_schreiben(ordner, ziel_ordner, version, n, e, d)
            geschrieben.append((VERZEICHNIS[0], VERZEICHNIS[1], sha))
        for exe_name, sig_name, sha in geschrieben:
            print(f"{sig_name} fuer {exe_name} geschrieben (Version {version}, SHA-256 {sha})")
        hochladen = [sig for _, sig, _ in geschrieben]
        if any(sig == VERZEICHNIS[1] for _, sig, _ in geschrieben):
            hochladen.append(VERZEICHNIS[0])
        print(f"Jetzt als Release-Assets hochladen, z.B.:  gh release upload v{version} "
              + " ".join(hochladen) + f" --repo {OEFFENTLICHER_KANAL}")
        return 0

    if not args.datei:
        raise SystemExit("Bitte eine Datei angeben (oder --kanal <Ordner> / --release <Ordner>).")
    quelle = Path(args.datei).expanduser()
    if not quelle.is_file():
        raise SystemExit(f"Datei nicht gefunden: {quelle}")
    daten = quelle.read_bytes()
    version = args.version or "0.0.0"
    ziel = Path(args.ausgabe) if args.ausgabe else quelle.with_name("update.sig")
    inhalt = _sig_schreiben(ziel, version, daten, n, e, d)
    print(f"update.sig geschrieben: {ziel}")
    print(f"  Datei {quelle.name} ({len(daten)} Bytes), Version {inhalt['version']}")
    print(f"  SHA-256 {inhalt['sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
