"""Datei-Werkzeuge: lesen, schreiben, bearbeiten, auflisten, loeschen.

Alle Pfade laufen durch die Sandbox-Pruefung des PermissionManagers.
Loeschen verschiebt standardmaessig in einen Quarantaene-Ordner ("Papierkorb"),
damit nichts unwiederbringlich verloren geht.
"""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from .. import journal, live_coding
from ..geheimnisse import ERSATZ, NICHT_SCHREIBEN, SCHWAERZ_HINWEIS, formate_schwaerzen
from ..permissions import Risk
from .base import Tool, ToolContext

_MAX_READ_BYTES = 5_000_000
# So viele Zeilen liefert datei_lesen hoechstens auf einmal ...
_LINES_PER_READ = 1500
_CHARS_PER_READ = 60_000    # ... und hoechstens so viele Zeichen (19.12.2026: 40.000 war zu knapp - Nova las in Scheiben)
_CHARS_LOKAL = 24_000       # lokale Gehirne (Ollama, Strata) haben einen kleinen Kontext
_MAX_DIR_ENTRIES = 100      # so viele Eintraege zeigt ordner_auflisten hoechstens (Rest als Hinweis)


def _zeitmaschine_sichern(ctx: ToolContext, path: Path, grund: str, art: str | None = None) -> None:
    """Zeitmaschine (Wunschliste 3): Stand VOR der Aenderung versioniert sichern (fehlertolerant - nie ein
    Abbruchgrund). Mit Grenzen (50 MB je Datei, 2 GB gesamt, 30 Tage) und nie fuer Schluessel/Geheimnisse."""
    extra = ctx.extra if isinstance(ctx.extra, dict) else {}
    root = extra.get("app_root") or getattr(ctx.permissions, "app_root", None)
    if root is None:
        return
    try:
        from .. import zeitmaschine

        zeitmaschine.sichern_vor_aenderung(root, path, grund, art=art)
    except Exception:  # noqa: BLE001
        pass


def _journal_merken(ctx: ToolContext, path: Path, aktion: str, grund: str,
                    vorher: bytes | None) -> None:
    """Eine Dateiaenderung ins Aenderungsjournal schreiben (fehlertolerant).

    `vorher` sind die Bytes VOR der Aenderung (None = Datei gab es nicht). Den Stand NACHHER lesen
    wir hier frisch von der Platte. Ein Fehler darf die eigentliche Dateiaktion nie scheitern lassen -
    darum ist `journal.protokolliere` selbst fehlertolerant, und auch das Lesen faengt Fehler ab.
    """
    root = getattr(getattr(ctx, "permissions", None), "workspace_root", None)
    if root is None:
        return
    try:
        nachher = path.read_bytes() if path.exists() else None
    except OSError:
        nachher = None
    journal.protokolliere(root, path, aktion, grund, vorher, nachher)


class ReadFileTool(Tool):
    name = "datei_lesen"
    description = (
        "Liest den Textinhalt einer Datei. Lange Dateien kommen abschnittsweise "
        f"(hoechstens {_LINES_PER_READ} Zeilen); den Rest liest du mit 'ab_zeile'. "
        "Lies eine Datei nur einmal und am Stueck - du behaeltst den Inhalt. Mehrere Dateien: mehrere Aufrufe in "
        "EINER Antwort (laufen gleichzeitig)."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "pfad": {"type": "string", "description": "Pfad zur Datei"},
            "ab_zeile": {
                "type": "integer",
                "description": "Erste zu lesende Zeile (ab 1). Nur fuer lange Dateien noetig.",
            },
        },
        "required": ["pfad"],
    }
    # Liefert selbst passende Abschnitte -> der Sparmodus soll nicht zusaetzlich kuerzen.
    sparmodus_kuerzen = False

    def run(self, ctx: ToolContext, pfad: str, ab_zeile: int = 1) -> str:
        path = ctx.permissions.resolve_path(pfad, must_exist=True)
        ctx.permissions.require(Risk.SAFE, f"Datei lesen: {path}")
        data = path.read_bytes()[:_MAX_READ_BYTES]
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            return f"(Binaerdatei, {path.stat().st_size} Bytes - kann nicht als Text angezeigt werden.)"
        geheim = 0
        if getattr(getattr(ctx.permissions, "settings", None), "ausgaben_schwaerzen", True):
            text, geheim = formate_schwaerzen(text)      # nur eindeutige Schluessel-Formate, Quellcode bleibt unberuehrt
        hinweis = SCHWAERZ_HINWEIS.format(n=geheim) if geheim else ""

        extra = ctx.extra if isinstance(ctx.extra, dict) else {}
        max_zeichen = _CHARS_LOKAL if extra.get("gehirn_lokal") else _CHARS_PER_READ
        lines = text.splitlines(keepends=True)
        total = len(lines)
        start = max(1, int(ab_zeile or 1))
        if total and start > total:
            return f"{path.name} hat nur {total} Zeilen - ab Zeile {start} gibt es nichts mehr."

        chunk: list[str] = []
        size = 0
        cut_lines: list[str] = []
        for number, line in enumerate(lines[start - 1 : start - 1 + _LINES_PER_READ], start=start):
            if chunk and size + len(line) > max_zeichen:
                break
            if len(line) > max_zeichen:
                cut_lines.append(f"Zeile {number} hat {len(line)} Zeichen, gezeigt: {max_zeichen}")
                line = line[:max_zeichen] + "\u2026\n"
            chunk.append(line)
            size += len(line)
        end = start - 1 + len(chunk)
        cut_note = f"\n\u2026(Zeile gekuerzt: {'; '.join(cut_lines)})" if cut_lines else ""

        if start == 1 and end >= total and path.stat().st_size <= _MAX_READ_BYTES and not cut_lines:
            return f"Inhalt von {path.name}:\n{''.join(chunk)}{hinweis}"
        header = f"Inhalt von {path.name} (Zeilen {start}-{end} von {total}):\n"
        if end < total:
            footer = f"\n\u2026(noch {total - end} Zeilen - weiterlesen mit ab_zeile={end + 1})"
        elif path.stat().st_size > _MAX_READ_BYTES:
            footer = "\n\u2026(Datei ist zu gross, der Rest wird nicht angezeigt)"
        else:
            footer = "\n(Ende der Datei)"
        return header + "".join(chunk) + cut_note + footer + (hinweis if ERSATZ in "".join(chunk) else "")


class WriteFileTool(Tool):
    name = "datei_schreiben"
    description = (
        "Schreibt Text in eine Datei (ueberschreibt vorhandenen Inhalt). "
        "Legt fehlende Ordner an. Nur im Arbeitsordner, ausser voller Zugriff ist erlaubt. "
        "Grosse Dateien in mehreren Teilen schreiben: erster Teil normal, weitere Teile "
        "mit anhaengen=true."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "pfad": {"type": "string"},
            "inhalt": {"type": "string"},
            "anhaengen": {
                "type": "boolean",
                "description": "true = Text ans Dateiende anhaengen statt zu ueberschreiben",
            },
        },
        "required": ["pfad", "inhalt"],
    }

    def run(self, ctx: ToolContext, pfad: str, inhalt: str, anhaengen: bool = False) -> str:
        if ERSATZ in str(inhalt or ""):          # geschwaerzter Schluessel: nie den Platzhalter in die Datei schreiben
            return NICHT_SCHREIBEN
        path = ctx.permissions.resolve_path(pfad)
        decision = ctx.permissions.check_path_write(path)
        if not decision.allowed:
            return f"Nicht ausgefuehrt: {decision.reason}"
        existed = path.exists()
        if anhaengen and existed:
            action = "Anhaengen an"
        else:
            action = "Ueberschreiben" if existed else "Neu anlegen"
        ctx.permissions.require(Risk.MODERATE, f"{action}: {path}")
        _zeitmaschine_sichern(ctx, path, action)
        vorher = path.read_bytes() if existed else None     # Stand VOR der Aenderung (fuers Journal)
        path.parent.mkdir(parents=True, exist_ok=True)
        if anhaengen:
            with path.open("a", encoding="utf-8") as fh:
                fh.write(inhalt)
            _journal_merken(ctx, path, "anhaengen", action, vorher)
            try:
                live_coding.zeige(path, path.read_text(encoding="utf-8", errors="replace"), "h\u00e4ngt an")
            except OSError:
                pass
            return f"Angehaengt an {path} ({len(inhalt)} Zeichen, jetzt {path.stat().st_size} Bytes)"
        path.write_text(inhalt, encoding="utf-8")
        _journal_merken(ctx, path, "schreiben", action, vorher)
        live_coding.zeige(path, inhalt, "erstellt" if not existed else "schreibt")
        return f"{'Aktualisiert' if existed else 'Erstellt'}: {path} ({len(inhalt)} Zeichen)"


class EditFileTool(Tool):
    name = "datei_bearbeiten"
    description = (
        "Ersetzt in einer Datei einen exakten Textabschnitt durch einen neuen. "
        "Der zu ersetzende Text muss genau einmal vorkommen."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "pfad": {"type": "string"},
            "suchen": {"type": "string", "description": "exakt vorhandener Text"},
            "ersetzen": {"type": "string", "description": "neuer Text"},
        },
        "required": ["pfad", "suchen", "ersetzen"],
    }

    def run(self, ctx: ToolContext, pfad: str, suchen: str, ersetzen: str) -> str:
        if ERSATZ in str(ersetzen or "") or ERSATZ in str(suchen or ""):
            return NICHT_SCHREIBEN
        path = ctx.permissions.resolve_path(pfad, must_exist=True)
        decision = ctx.permissions.check_path_write(path)
        if not decision.allowed:
            return f"Nicht ausgefuehrt: {decision.reason}"
        ctx.permissions.require(Risk.MODERATE, f"Bearbeiten: {path}")
        text = path.read_text(encoding="utf-8")
        count = text.count(suchen)
        if count == 0:
            return "Der zu ersetzende Text wurde nicht gefunden - nichts geaendert."
        if count > 1:
            return f"Der Text kommt {count}-mal vor; er muss eindeutig sein. Nichts geaendert."
        _zeitmaschine_sichern(ctx, path, f"Bearbeiten: {path.name}")
        vorher = text.encode("utf-8", "replace")            # Stand VOR der Aenderung (fuers Journal)
        neuer = text.replace(suchen, ersetzen, 1)
        path.write_text(neuer, encoding="utf-8")
        _journal_merken(ctx, path, "bearbeiten", f"Bearbeiten: {path.name}", vorher)
        live_coding.zeige(path, neuer, "\u00e4ndert")
        return f"Geaendert: {path}"


class ListDirTool(Tool):
    name = "ordner_auflisten"
    description = "Listet Dateien und Unterordner eines Verzeichnisses auf."
    input_schema = {
        "type": "object",
        "properties": {"pfad": {"type": "string", "description": "Ordnerpfad (Standard: Arbeitsordner)"}},
        "required": [],
    }

    def run(self, ctx: ToolContext, pfad: str = ".") -> str:
        path = ctx.permissions.resolve_path(pfad, must_exist=True)
        ctx.permissions.require(Risk.SAFE, f"Auflisten: {path}")
        if not path.is_dir():
            return f"{path} ist kein Ordner."
        entries = sorted(path.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
        if not entries:
            return f"{path} ist leer."
        gesamt = len(entries)
        gezeigt = entries[:_MAX_DIR_ENTRIES]        # lange Ordner kappen (Token sparen, Auftrag 9)
        lines = [f"Inhalt von {path}:"]
        for e in gezeigt:
            marker = "/" if e.is_dir() else ""
            size = f" ({e.stat().st_size} B)" if e.is_file() else ""
            lines.append(f"  {e.name}{marker}{size}")
        if gesamt > _MAX_DIR_ENTRIES:
            lines.append(f"  \u2026({gesamt - _MAX_DIR_ENTRIES} weitere von {gesamt} - mit einem Filter/Unterordner "
                         "genauer nachsehen)")
        return "\n".join(lines)


class DeleteFileTool(Tool):
    name = "datei_loeschen"
    description = (
        "Loescht eine Datei oder einen Ordner. Standardmaessig wird in die "
        "Quarantaene verschoben (wiederherstellbar), nicht endgueltig vernichtet."
    )
    input_schema = {
        "type": "object",
        "properties": {"pfad": {"type": "string"}},
        "required": ["pfad"],
    }

    def run(self, ctx: ToolContext, pfad: str) -> str:
        path = ctx.permissions.resolve_path(pfad, must_exist=True)
        ctx.permissions.require(Risk.DANGEROUS, f"Loeschen: {path}", zerstoerend=True)
        _zeitmaschine_sichern(ctx, path, f"Loeschen: {path.name}", art="geloescht")
        vorher = path.read_bytes() if path.is_file() else None   # Stand VOR dem Loeschen (fuers Journal)
        if ctx.permissions.settings.use_quarantine:
            quarantine = ctx.permissions.workspace_root / ".papierkorb"
            quarantine.mkdir(parents=True, exist_ok=True)
            target = quarantine / f"{int(time.time())}_{path.name}"
            shutil.move(str(path), str(target))
            _journal_merken(ctx, path, "loeschen", f"Loeschen: {path.name}", vorher)
            return f"In Quarantaene verschoben (wiederherstellbar): {target}"
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
        _journal_merken(ctx, path, "loeschen", f"Loeschen: {path.name}", vorher)
        return f"Endgueltig geloescht: {path}"


def register(registry) -> None:
    for tool in (ReadFileTool(), WriteFileTool(), EditFileTool(), ListDirTool(), DeleteFileTool()):
        registry.register(tool)
