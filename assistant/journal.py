"""Aenderungsjournal mit Rueckgaengig (Auftrag 8, P1.4).

Jede Dateiaenderung, die Nova vornimmt (schreiben, anhaengen, bearbeiten, loeschen), wird hier
protokolliert: Zeit, Pfad, Grund, Groesse vorher/nachher, SHA256 vorher/nachher. VOR der Aenderung
wird der alte Stand in eine Quarantaene gesichert (nie geloescht), damit sich jede Aenderung
byte-genau zurueckholen laesst - per Befehl `/journal zurueck <nr>` oder im Protokoll-Reiter.

Liegt unter <Arbeitsordner>/.journal/ (journal.jsonl + sicherungen/). Reine, gut testbare Logik;
die Dateizugriffe sind bewusst einfach gehalten. Ein Fehler beim Protokollieren darf die eigentliche
Dateiaktion NIE scheitern lassen - die Aufrufer fangen ihn ab.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import time
from pathlib import Path

ORDNER = ".journal"


class JournalFehler(Exception):
    pass


def _sha(daten: bytes | None) -> str | None:
    return hashlib.sha256(daten).hexdigest() if daten is not None else None


class Journal:
    def __init__(self, root, jetzt=None):
        self.root = Path(root)
        self.dir = self.root / ORDNER
        self.sicherungen = self.dir / "sicherungen"
        self.pfad = self.dir / "journal.jsonl"
        self._jetzt = jetzt or time.time

    # -- lesen ---------------------------------------------------------------
    def eintraege(self) -> list[dict]:
        """Alle Journal-Eintraege, aelteste zuerst."""
        if not self.pfad.exists():
            return []
        out: list[dict] = []
        for zeile in self.pfad.read_text(encoding="utf-8", errors="replace").splitlines():
            zeile = zeile.strip()
            if not zeile:
                continue
            try:
                e = json.loads(zeile)
            except ValueError:
                continue
            # Nur wohlgeformte Eintraege (dict mit ganzzahliger nr). Sonst koennte eine untergeschobene
            # Zeile wie {"nr":"x"} das Durchzaehlen (_naechste_nr) zum Absturz bringen und damit das
            # Journal still abschalten - jede weitere Aenderung liefe dann ohne Sicherung.
            if isinstance(e, dict) and isinstance(e.get("nr"), int) and not isinstance(e.get("nr"), bool):
                out.append(e)
        return out

    def eintrag(self, nr: int) -> dict | None:
        return next((e for e in self.eintraege() if int(e.get("nr", 0)) == int(nr)), None)

    # -- schreiben -----------------------------------------------------------
    def _naechste_nr(self) -> int:
        return max((int(e.get("nr", 0)) for e in self.eintraege()), default=0) + 1

    def _anhaengen(self, eintrag: dict) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        with self.pfad.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(eintrag, ensure_ascii=False) + "\n")

    def _sichern(self, nr: int, name: str, vorher: bytes | None) -> str | None:
        """Den Stand VOR der Aenderung in die Quarantaene legen (nie geloescht)."""
        if vorher is None:
            return None
        self.sicherungen.mkdir(parents=True, exist_ok=True)
        ziel = self.sicherungen / f"{nr:06d}_{name}.bak"
        ziel.write_bytes(vorher)
        return str(ziel)

    def aufzeichnen(self, pfad, aktion: str, grund: str,
                    vorher: bytes | None, nachher: bytes | None) -> dict:
        """Eine Aenderung protokollieren. `vorher`/`nachher` sind die Datei-Bytes (None = gab/gibt
        es nicht). Gibt den Eintrag zurueck. Sichert `vorher` fuer das Rueckgaengig."""
        nr = self._naechste_nr()
        sicherung = self._sichern(nr, Path(pfad).name, vorher)
        eintrag = {
            "nr": nr,
            "zeit": float(self._jetzt()),
            "pfad": str(pfad),
            "aktion": str(aktion),
            "grund": str(grund or ""),
            "groesse_vorher": (len(vorher) if vorher is not None else None),
            "groesse_nachher": (len(nachher) if nachher is not None else None),
            "sha_vorher": _sha(vorher),
            "sha_nachher": _sha(nachher),
            "sicherung": sicherung,
        }
        self._anhaengen(eintrag)
        return eintrag

    def _in_sicherungen(self, p: Path) -> bool:
        """Liegt p (aufgeloest) im Quarantaene-Ordner self.sicherungen?"""
        try:
            p.resolve().relative_to(self.sicherungen.resolve())
            return True
        except (ValueError, OSError):
            return False

    # -- rueckgaengig --------------------------------------------------------
    def zurueck(self, nr: int) -> dict:
        """Stellt den Stand VOR Eintrag `nr` byte-genau wieder her. Das Rueckgaengig selbst wird als
        neuer Eintrag protokolliert, ist also ebenfalls umkehrbar. Wirft JournalFehler bei Unbekanntem."""
        ziel_eintrag = self.eintrag(nr)
        if ziel_eintrag is None:
            raise JournalFehler(f"Kein Journal-Eintrag Nr. {nr}.")
        pfad = Path(ziel_eintrag["pfad"])
        sicherung = ziel_eintrag.get("sicherung")
        # Sicherheit: die Sicherung MUSS im Quarantaene-Ordner liegen, und ihr Inhalt MUSS zum
        # protokollierten sha_vorher passen. Sonst koennte ein untergeschobener/geaenderter Eintrag das
        # "Rueckgaengig" missbrauchen, um eine beliebige (fremde) Datei als "alten Stand" einzuspielen.
        if sicherung is not None and not self._in_sicherungen(Path(sicherung)):
            raise JournalFehler("Die Sicherung dieses Eintrags liegt nicht im Journal - nicht zurueckgenommen.")
        aktuell = pfad.read_bytes() if pfad.exists() else None

        if sicherung and Path(sicherung).exists():
            daten = Path(sicherung).read_bytes()
            erwartet = ziel_eintrag.get("sha_vorher")
            if erwartet and _sha(daten) != erwartet:
                raise JournalFehler("Die Sicherung dieses Eintrags wurde veraendert - nicht zurueckgenommen.")
            pfad.parent.mkdir(parents=True, exist_ok=True)
            pfad.write_bytes(daten)
            aktion, nachher = "zurueck-wiederhergestellt", daten
        else:
            # Es gab vorher keine Datei (Neuanlage) -> Rueckgaengig = Datei wieder entfernen,
            # aber nie hart loeschen: in die Quarantaene verschieben.
            if pfad.exists():
                self.sicherungen.mkdir(parents=True, exist_ok=True)
                shutil.move(str(pfad), str(self.sicherungen / f"entfernt_{int(self._jetzt())}_{pfad.name}"))
            aktion, nachher = "zurueck-entfernt", None

        self.aufzeichnen(pfad, aktion, f"Rueckgaengig von #{nr}", aktuell, nachher)
        return {"ok": True, "nr": int(nr), "pfad": str(pfad), "aktion": aktion,
                "byte_gleich": (nachher is not None)}


def protokolliere(root, pfad, aktion: str, grund: str,
                  vorher: bytes | None, nachher: bytes | None) -> None:
    """Bequeme, FEHLERTOLERANTE Hilfe fuer die Werkzeuge: protokolliert eine Aenderung und
    schluckt dabei jeden Fehler (das Protokoll darf die eigentliche Dateiaktion nie scheitern lassen)."""
    try:
        Journal(root).aufzeichnen(pfad, aktion, grund, vorher, nachher)
    except Exception:  # noqa: BLE001 - Protokoll ist Beiwerk, nie der Grund fuer einen Abbruch
        pass
