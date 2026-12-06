"""Datei-Reparatur (best effort): beschaedigte Dateien so gut es geht retten - ohne das Original
anzufassen.

Das Original wird NIE veraendert; eine reparierte Kopie wird daneben als "<name>.repariert<endung>"
geschrieben. Die Verfahren sind bewusst konservativ und ehrlich als "best effort" gekennzeichnet:

  - Text (txt/log/csv/md/ini/xml/html ...): kaputte Kodierung erkennen und nach UTF-8 umsetzen,
    NUL-/Steuerzeichen entfernen.
  - JSON: BOM weg, haengende Kommas vor }/] entfernen, Muell hinter dem letzten }/] abschneiden -
    aber NUR wenn das Ergebnis danach wirklich gueltiges JSON ist.
  - ZIP-Pakete (zip/docx/xlsx/pptx/odt/jar/apk ...): heile Eintraege in eine neue, saubere ZIP kopieren,
    kaputte auslassen.
  - Bilder (png/jpg/gif/bmp/webp): abgeschnittene Bilder best effort neu speichern (nur wenn Pillow da ist).

Reine Logik (Bytes rein, Bytes raus) steht als _reparatur_* bereit - gut testbar. reparieren() macht die
Datei-Ein-/Ausgabe drumherum.
"""
from __future__ import annotations

import io
import json
import re
import zipfile
import zlib
from pathlib import Path

MAX_BYTES = 200 * 1024 * 1024  # groesser laden wir nicht in den Speicher (Schutz vor Blockade)

# Endungen, die wir als Text behandeln.
_TEXT_ENDUNGEN = {".txt", ".log", ".csv", ".tsv", ".md", ".markdown", ".ini", ".cfg", ".conf", ".xml",
                  ".html", ".htm", ".css", ".js", ".py", ".java", ".c", ".cpp", ".h", ".sql", ".yaml",
                  ".yml", ".srt", ".vtt", ".rtf"}
_ZIP_ENDUNGEN = {".zip", ".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".jar", ".apk", ".epub"}
_BILD_ENDUNGEN = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tiff"}

# Erlaubte Steuerzeichen in Text (Tab, Zeilenumbruch, Wagenruecklauf) - der Rest wird entfernt.
_ERLAUBTE_STEUER = {0x09, 0x0A, 0x0D}
_STEUER = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_KODIERUNGEN = ("utf-8-sig", "utf-8", "utf-16", "cp1252", "latin-1")


def erkenne_typ(roh: bytes, endung: str = "") -> str:
    """Grobe Typ-Erkennung aus Magie-Bytes, sonst aus der Endung. -> 'zip'|'bild'|'pdf'|'text'|'unbekannt'."""
    endung = (endung or "").lower()
    if roh[:4] in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"):
        return "zip"
    if roh[:8] == b"\x89PNG\r\n\x1a\n" or roh[:3] == b"\xff\xd8\xff" or roh[:6] in (b"GIF87a", b"GIF89a") \
            or roh[:2] == b"BM" or roh[:4] == b"RIFF" and roh[8:12] == b"WEBP":
        return "bild"
    if roh[:5] == b"%PDF-":
        return "pdf"
    if endung in _ZIP_ENDUNGEN:
        return "zip"
    if endung in _BILD_ENDUNGEN:
        return "bild"
    if endung in _TEXT_ENDUNGEN or _wirkt_wie_text(roh):
        return "text"
    return "unbekannt"


def _wirkt_wie_text(roh: bytes) -> bool:
    """Ist der Inhalt ueberwiegend Text (druckbar), auch wenn die Kodierung kaputt ist?"""
    if not roh:
        return True
    probe = roh[:4096]
    druckbar = sum(1 for b in probe if b in _ERLAUBTE_STEUER or 0x20 <= b <= 0x7E or b >= 0xA0)
    return druckbar / len(probe) >= 0.85


# --------------------------------------------------------------------------- Text
def _reparatur_text(roh: bytes) -> tuple[bytes, list[str]]:
    aenderungen: list[str] = []
    text = None
    for kod in _KODIERUNGEN:
        try:
            text = roh.decode(kod)
        except (UnicodeDecodeError, LookupError):
            continue
        if kod not in ("utf-8", "utf-8-sig"):
            aenderungen.append(f"Kodierung {kod} erkannt und nach UTF-8 umgesetzt")
        break
    if text is None:
        text = roh.decode("latin-1", errors="replace")
        aenderungen.append("unlesbare Zeichen ersetzt (Kodierung nicht eindeutig)")
    bereinigt, n = _STEUER.subn("", text)
    if n:
        aenderungen.append(f"{n} NUL-/Steuerzeichen entfernt")
    return bereinigt.encode("utf-8"), aenderungen


# --------------------------------------------------------------------------- JSON
def _reparatur_json(roh: bytes) -> tuple[bytes, list[str]]:
    """Haeufige JSON-Schaeden best effort beheben - aber nur behalten, wenn das Ergebnis gueltig ist."""
    try:
        roh.decode("utf-8-sig")
    except UnicodeDecodeError:
        pass
    text = roh.decode("utf-8-sig", errors="replace")
    if _ist_json(text):
        return roh, []   # schon in Ordnung
    aenderungen: list[str] = []
    kandidat = text
    # Muell hinter dem letzten schliessenden Klammerzeichen abschneiden.
    ende = max(kandidat.rfind("}"), kandidat.rfind("]"))
    if 0 <= ende < len(kandidat) - 1 and kandidat[ende + 1:].strip():
        kandidat = kandidat[: ende + 1]
        aenderungen.append("Text hinter dem Ende des JSON abgeschnitten")
    # Haengende Kommas vor } oder ] entfernen.
    ohne_komma, n = re.subn(r",(\s*[}\]])", r"\1", kandidat)
    if n:
        kandidat = ohne_komma
        aenderungen.append(f"{n} haengende(s) Komma(s) entfernt")
    if _ist_json(kandidat):
        return kandidat.encode("utf-8"), aenderungen
    return roh, []   # nicht automatisch reparierbar -> Original unveraendert lassen


def _ist_json(text: str) -> bool:
    try:
        json.loads(text)
        return True
    except (json.JSONDecodeError, ValueError):
        return False


# --------------------------------------------------------------------------- ZIP
def _reparatur_zip(roh: bytes) -> tuple[bytes, list[str]]:
    """Heile Eintraege in eine neue ZIP kopieren, kaputte auslassen."""
    try:
        quelle = zipfile.ZipFile(io.BytesIO(roh))
    except zipfile.BadZipFile:
        return roh, ["kein lesbares ZIP-Archiv (Kopfdaten zerstoert) - nicht automatisch reparierbar"]
    gut, schlecht = 0, 0
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as ziel:
        for info in quelle.infolist():
            try:
                daten = quelle.read(info.filename)   # prueft die CRC
            except (zipfile.BadZipFile, OSError, RuntimeError, zlib.error):
                schlecht += 1
                continue
            ziel.writestr(info, daten)
            gut += 1
    if schlecht == 0:
        return roh, []   # alles heil
    return puffer.getvalue(), [f"{gut} heile Eintraege gerettet, {schlecht} beschaedigte ausgelassen"]


# --------------------------------------------------------------------------- Bild
def _reparatur_bild(roh: bytes, endung: str) -> tuple[bytes, list[str]]:
    try:
        from PIL import Image, ImageFile
    except ImportError:
        return roh, ["fuer Bild-Reparatur fehlt Pillow (pip install pillow)"]
    ImageFile.LOAD_TRUNCATED_IMAGES = True
    try:
        bild = Image.open(io.BytesIO(roh))
        bild.load()   # erzwingt das Dekodieren (auch abgeschnitten, dank LOAD_TRUNCATED_IMAGES)
    except Exception:  # noqa: BLE001 - kaputtes Bild
        return roh, ["Bild liess sich nicht dekodieren - nicht automatisch reparierbar"]
    fmt = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".gif": "GIF", ".bmp": "BMP",
           ".webp": "WEBP", ".tiff": "TIFF"}.get(endung.lower(), "PNG")
    puffer = io.BytesIO()
    try:
        if fmt == "JPEG" and bild.mode in ("RGBA", "P"):
            bild = bild.convert("RGB")
        bild.save(puffer, fmt)
    except Exception as exc:  # noqa: BLE001
        return roh, [f"Bild liess sich nicht neu speichern ({exc})"]
    return puffer.getvalue(), ["Bild neu aufgebaut und gespeichert (best effort)"]


# --------------------------------------------------------------------------- Orchestrierung
def _reparatur_bytes(roh: bytes, endung: str) -> tuple[bytes, str, list[str]]:
    """-> (neue_bytes, typ, aenderungen). Waehlt das Verfahren nach Typ."""
    typ = erkenne_typ(roh, endung)
    endung = (endung or "").lower()
    if typ == "zip":
        neu, aender = _reparatur_zip(roh)
    elif typ == "bild":
        neu, aender = _reparatur_bild(roh, endung)
    elif typ == "text" or endung == ".json":
        if endung == ".json":
            neu, aender = _reparatur_json(roh)
            if not aender:                 # JSON unauffaellig/nicht reparierbar -> wenigstens Text saeubern
                neu, aender = _reparatur_text(neu)
        else:
            neu, aender = _reparatur_text(roh)
    else:
        neu, aender = roh, []
    return neu, typ, aender


def _zielpfad(quelle: Path, ziel: str | None) -> Path:
    if ziel:
        return Path(ziel)
    kandidat = quelle.with_name(quelle.stem + ".repariert" + quelle.suffix)
    n = 2
    while kandidat.exists():
        kandidat = quelle.with_name(f"{quelle.stem}.repariert{n}{quelle.suffix}")
        n += 1
    return kandidat


def reparieren(pfad: str, ziel: str | None = None) -> dict:
    """Eine Datei best effort reparieren. Schreibt eine reparierte KOPIE (Original bleibt unangetastet).
    -> {ok, typ, ziel, bericht, aenderungen}."""
    quelle = Path(str(pfad).strip().strip('"'))
    if not quelle.exists():
        return {"ok": False, "bericht": f"Die Datei gibt es nicht: {quelle}"}
    if quelle.is_dir():
        return {"ok": False, "bericht": "Das ist ein Ordner - bitte eine einzelne Datei angeben."}
    groesse = quelle.stat().st_size
    if groesse > MAX_BYTES:
        return {"ok": False, "bericht": f"Datei zu gross fuer die Reparatur ({groesse // 1024 // 1024} MB, "
                                        f"Grenze {MAX_BYTES // 1024 // 1024} MB)."}
    try:
        roh = quelle.read_bytes()
    except OSError as exc:
        return {"ok": False, "bericht": f"Datei nicht lesbar: {exc}"}
    neu, typ, aenderungen = _reparatur_bytes(roh, quelle.suffix)
    if not aenderungen or neu == roh:
        return {"ok": True, "typ": typ, "ziel": None, "aenderungen": [],
                "bericht": f"Keine automatische Reparatur noetig oder moeglich (Typ: {typ}). "
                           "Das Original wurde nicht veraendert."}
    zielpfad = _zielpfad(quelle, ziel)
    if zielpfad.resolve() == quelle.resolve():
        return {"ok": False, "bericht": "Die reparierte Kopie darf nicht das Original ueberschreiben."}
    try:
        zielpfad.parent.mkdir(parents=True, exist_ok=True)
        zielpfad.write_bytes(neu)
    except OSError as exc:
        return {"ok": False, "bericht": f"Reparierte Kopie liess sich nicht schreiben: {exc}"}
    return {"ok": True, "typ": typ, "ziel": str(zielpfad), "aenderungen": aenderungen,
            "bericht": f"Repariert (Typ: {typ}): " + "; ".join(aenderungen)
                       + f". Gespeichert als: {zielpfad} (Original unveraendert)."}
