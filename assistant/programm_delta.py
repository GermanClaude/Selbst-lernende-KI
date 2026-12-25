"""Teil-Update der Ordner-Installation (ab 3.1): nur die geaenderten Teile des Programms laden statt ~245 MB.

Owner-Wunsch (25.12.2026): "wenn man ein Novaupdate herunterlaedt, nur das Update und nicht die gesamte App".
Bisher kam bei jedem Update das ganze Nova-Programm.zip, obwohl sich meist nur wenige MB aendern. Gemessen
2.99.2 -> 3.0: 2182 von 2252 Dateien gleich; die beiden grossen exe (je ~38 MB, darin steckt Novas ganzer
Python-Code) sind zu ~90 % gleich - nur verschoben.

So geht es:
  * Zu jedem Release gibt es ein signiertes Verzeichnis (programm-dateien.json + programm-dateien.sig, erzeugt von
    packaging/update_signieren.py --release): jede Datei des Programm-Zips mit SHA-256, Groesse und Lage im Zip.
  * Gleiche Dateien kopiert Nova aus ihrem installierten Programmordner.
  * Geaenderte Dateien holt sie einzeln aus dem Zip auf GitHub - per HTTP-Range nur diesen Abschnitt.
  * Die grossen exe liegen im Zip unkomprimiert und sind in 16-KB-Bloecke zerlegt. Bloecke, die es in einer alten
    exe (oder der schon gebauten anderen neuen exe) schon gibt - auch an anderer Stelle -, kommen von dort; nur neue
    Bloecke kommen aus dem Netz (das Verfahren von rsync/zsync).
  * Jede fertige Datei wird gegen den SHA-256 aus dem signierten Verzeichnis geprueft. Was aus dem Netz kommt, ist
    so genauso sicher wie das ganze signierte Zip.
Geht irgendetwas schief (alter Stand ohne Verzeichnis, Server ohne Range, Pruefung scheitert, zu viel geaendert),
nimmt der Updater wie bisher das ganze Zip - an der Installation ist bis dahin nichts veraendert.

Nur Standardbibliothek, numpy optional: ohne numpy entfaellt die Blocksuche (die exe kommen dann ganz).
"""
from __future__ import annotations

import bisect
import hashlib
import json
import logging
import re
import struct
import threading
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from itertools import accumulate
from pathlib import Path
from typing import Callable

from . import ordnerinstallation as O

logger = logging.getLogger(__name__)

DATEIEN_NAME = "programm-dateien.json"
DATEIEN_SIG = "programm-dateien.sig"
FORMAT = 1
BLOCK = 16 * 1024                 # Blockgroesse der grossen exe (gemessen: 16 KB = ~3,6 MB statt 38 MB je Update)
BLOCK_AB = 1024 * 1024            # unkomprimierte Dateien ab dieser Groesse bekommen Bloecke
LUECKE = 64 * 1024                # naeher beieinander liegende Abschnitte in einem Rutsch holen
STUECK_MAX = 8 * 1024 * 1024      # groessere Abschnitte in Stuecke teilen (Speicher, Wiederholen)
PARALLEL = 4                      # gleichzeitige Abrufe
MAX_ANTEIL = 0.6                  # mehr als 60 % des Zips zu laden -> gleich das ganze Zip
_SUCH_STUECK = 1 << 20            # Blocksuche in 1-MB-Stuecken (Speicher bleibt klein)
_LOKAL = struct.Struct("<IHHHHHIIIHH")   # Kopf einer Datei im Zip (local file header, 30 Bytes)
_LOKAL_SIG = 0x04034B50
_HEX64 = re.compile(r"[0-9a-f]{64}")
_HEX32 = re.compile(r"[0-9a-f]{32}")
_MASKE = 0xFFFFFFFF


class TeilFehler(Exception):
    """Das Teil-Update geht hier nicht - der Updater nimmt das ganze Zip."""


# -- Bloecke ------------------------------------------------------------------------------------------------------
def block_schluessel(block: bytes) -> int:
    """Schwacher Schluessel eines Blocks: a = Summe der Bytes, b = Summe (W-i)*x_i (wie bei rsync, nur ohne
    Abschneiden). sum(accumulate(x)) ist genau b. Muss zu _fenster_schluessel passen (ein Test wacht darueber)."""
    a = sum(block)
    b = sum(accumulate(block))
    return ((a & _MASKE) << 32) | (b & _MASKE)


def _stark(daten) -> str:
    return hashlib.sha256(daten).hexdigest()[:32]


def bloecke_berechnen(daten: bytes, groesse: int = BLOCK) -> list[list]:
    """[[schwach, stark], ...] fuer alle vollen Bloecke (der Rest am Ende wird immer geladen)."""
    ansicht = memoryview(daten)
    return [[block_schluessel(ansicht[i:i + groesse]), _stark(ansicht[i:i + groesse])]
            for i in range(0, len(daten) - groesse + 1, groesse)]


def _fenster_schluessel(arr, w: int):
    """Schluessel fuer JEDES Fenster [k, k+w) von arr (numpy uint8) auf einmal - wie block_schluessel.
    a_k ueber Praefixsummen, b_k = (w+k)*a_k - (U[k+w]-U[k]) mit U = Praefixsumme von t*x_t."""
    import numpy as np

    x = arr.astype(np.int64)
    n = len(x) - w + 1
    s = np.zeros(len(x) + 1, dtype=np.int64)
    np.cumsum(x, out=s[1:])
    u = np.zeros(len(x) + 1, dtype=np.int64)
    np.cumsum(np.arange(len(x), dtype=np.int64) * x, out=u[1:])
    a = s[w:] - s[:n]
    b = (w + np.arange(n, dtype=np.int64)) * a - (u[w:] - u[:n])
    return ((a & _MASKE) << 32) | (b & _MASKE)


def numpy_da() -> bool:
    try:
        import numpy  # noqa: F401
    except Exception:  # noqa: BLE001 - ohne numpy: keine Blocksuche, sonst alles gleich
        return False
    return True


def bloecke_suchen(quelle: bytes, offen: dict[int, list[tuple[int, str]]], w: int,
                   gefunden: dict, quelle_id) -> int:
    """Sucht offene Bloecke in quelle (an JEDER Stelle, auch verschoben).
    offen: schwach -> [(schluessel_des_blocks, stark), ...]; gefunden[schluessel] = (quelle_id, stelle).
    Gibt die Zahl neu gefundener Bloecke zurueck."""
    import numpy as np

    if len(quelle) < w or not offen:
        return 0
    schwache = np.array(sorted(offen), dtype=np.int64)
    arr = np.frombuffer(quelle, dtype=np.uint8)
    neu = 0
    pos = 0
    while pos + w <= len(arr):
        ende = min(len(arr), pos + _SUCH_STUECK + w - 1)
        k = _fenster_schluessel(arr[pos:ende], w)
        idx = np.searchsorted(schwache, k)
        idx[idx >= len(schwache)] = 0
        for t in np.nonzero(schwache[idx] == k)[0]:
            kandidaten = [(z, s) for z, s in offen[int(k[t])] if z not in gefunden]
            if not kandidaten:
                continue
            stelle = pos + int(t)
            stark = _stark(quelle[stelle:stelle + w])
            for z, s in kandidaten:
                if s == stark:
                    gefunden[z] = (quelle_id, stelle)
                    neu += 1
        pos += _SUCH_STUECK
    return neu


# -- Verzeichnis (beim Signieren) ---------------------------------------------------------------------------------
def verzeichnis_erstellen(zip_pfad, version: str, starter: dict[str, str] | None = None,
                          block: int = BLOCK) -> dict:
    """Das Verzeichnis eines Programm-Zips: jede Datei mit SHA-256, Groesse, Lage im Zip (Datenbeginn + Laenge,
    Art 0 = unkomprimiert, 8 = deflate) und - fuer grosse unkomprimierte Dateien - ihre Bloecke."""
    zip_pfad = Path(zip_pfad)
    eintraege = []
    with open(zip_pfad, "rb") as roh, zipfile.ZipFile(roh) as zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        namen = [i.filename for i in infos]
        praefix = ""
        oben = {n.split("/", 1)[0] for n in namen}
        if len(oben) == 1 and all("/" in n for n in namen):
            kandidat = next(iter(oben)) + "/"
            if kandidat + O.APP_EXE in namen:
                praefix = kandidat       # Zip mit einem obersten Ordner (z.B. "Nova-Programm/")
        for info in infos:
            if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise ValueError(f"{info.filename}: Packart {info.compress_type} wird nicht unterstuetzt")
            if info.flag_bits & 0x1:
                raise ValueError(f"{info.filename}: verschluesselt")
            roh.seek(info.header_offset)
            kopf = _LOKAL.unpack(roh.read(_LOKAL.size))
            if kopf[0] != _LOKAL_SIG:
                raise ValueError(f"{info.filename}: kein gueltiger Dateikopf im Zip")
            start = info.header_offset + _LOKAL.size + kopf[9] + kopf[10]
            h = hashlib.sha256()
            daten = bytearray() if info.compress_type == zipfile.ZIP_STORED and info.file_size >= BLOCK_AB else None
            with zf.open(info) as quelle:
                for stueck in iter(lambda: quelle.read(1 << 20), b""):
                    h.update(stueck)
                    if daten is not None:
                        daten.extend(stueck)
            eintrag = {"pfad": info.filename[len(praefix):], "groesse": info.file_size, "sha256": h.hexdigest(),
                       "start": start, "laenge": info.compress_size, "art": info.compress_type}
            if daten is not None:
                eintrag["bloecke"] = bloecke_berechnen(bytes(daten), block)
            eintraege.append(eintrag)
    return {"format": FORMAT, "version": str(version), "block": block,
            "zip": {"groesse": zip_pfad.stat().st_size, "sha256": O.sha256_datei(zip_pfad)},
            "starter": dict(starter or {}), "dateien": eintraege}


def verzeichnis_bytes(verzeichnis: dict) -> bytes:
    return json.dumps(verzeichnis, ensure_ascii=True, separators=(",", ":")).encode("ascii")


# -- Verzeichnis (beim Update) ------------------------------------------------------------------------------------
def verzeichnis_lesen(roh: bytes, huelle, version: str) -> dict:
    """Signatur pruefen (Entwickler-Schluessel, genau diese Version) und das Verzeichnis streng lesen."""
    ok, grund = O.sig_pruefen(bytes(roh or b""), huelle, version)
    if not ok:
        raise TeilFehler(f"Verzeichnis nicht vertrauenswuerdig: {grund}")
    try:
        v = json.loads(bytes(roh).decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise TeilFehler("Verzeichnis unlesbar") from exc
    if not isinstance(v, dict) or v.get("format") != FORMAT or str(v.get("version")) != str(version):
        raise TeilFehler("Verzeichnis passt nicht zu dieser Version")
    block = v.get("block")
    zip_groesse = (v.get("zip") or {}).get("groesse") if isinstance(v.get("zip"), dict) else None
    if not isinstance(block, int) or not 4096 <= block <= (1 << 20) or not isinstance(zip_groesse, int):
        raise TeilFehler("Verzeichnis unvollstaendig")
    dateien = v.get("dateien")
    if not isinstance(dateien, list) or not dateien:
        raise TeilFehler("Verzeichnis ohne Dateien")
    gesehen: set[str] = set()
    summe = 0
    for e in dateien:
        if not isinstance(e, dict):
            raise TeilFehler("Verzeichnis-Eintrag kaputt")
        pfad = e.get("pfad")
        zahlen = [e.get(k) for k in ("groesse", "start", "laenge")]
        if not isinstance(pfad, str) or not pfad or not O._sicherer_name(pfad) or pfad.endswith("/") \
                or not all(isinstance(z, int) and z >= 0 for z in zahlen) or e.get("art") not in (0, 8) \
                or not isinstance(e.get("sha256"), str) or not _HEX64.fullmatch(e["sha256"]):
            raise TeilFehler(f"Verzeichnis-Eintrag ungueltig: {pfad!r}")
        if e["start"] + e["laenge"] > zip_groesse or (e["art"] == 0 and e["laenge"] != e["groesse"]):
            raise TeilFehler(f"Verzeichnis-Eintrag passt nicht ins Zip: {pfad}")
        schluessel = pfad.replace("\\", "/").lower()
        if schluessel in gesehen:
            raise TeilFehler(f"Datei doppelt im Verzeichnis: {pfad}")
        gesehen.add(schluessel)
        if "bloecke" in e:
            bl = e["bloecke"]
            if e["art"] != 0 or not isinstance(bl, list) or len(bl) != e["groesse"] // block or not all(
                    isinstance(x, list) and len(x) == 2 and isinstance(x[0], int) and 0 <= x[0] < (1 << 64)
                    and isinstance(x[1], str) and _HEX32.fullmatch(x[1]) for x in bl):
                raise TeilFehler(f"Bloecke ungueltig: {pfad}")
        summe += e["groesse"]
    if summe > O.MAX_ENTPACKT:
        raise TeilFehler("Das Programm ist unplausibel gross")
    if O.APP_EXE.lower() not in gesehen or O.TERMINAL_EXE.lower() not in gesehen:
        raise TeilFehler("Im Verzeichnis fehlen KI-App.exe/KI.exe")
    return v


# -- Abschnitte per HTTP-Range ------------------------------------------------------------------------------------
_lokal = threading.local()


def _http_bereich(url: str, start: int, ende: int, timeout: float) -> tuple[bytes, str]:
    """Holt [start, ende) per Range. (Daten, Adresse nach Weiterleitungen). Antwortet der Server mit der ganzen
    Datei statt dem Abschnitt, bricht das sofort ab (TeilFehler) - sonst kaemen doch alle 245 MB."""
    import requests

    sitzung = getattr(_lokal, "sitzung", None)
    if sitzung is None:
        sitzung = _lokal.sitzung = requests.Session()
    r = sitzung.get(url, headers={"User-Agent": "Selbst-lernende-KI-Updater", "Range": f"bytes={start}-{ende - 1}"},
                    timeout=timeout, stream=True)
    try:
        if r.status_code == 200:
            raise TeilFehler("Der Server liefert keine Teilstuecke")
        r.raise_for_status()
        if r.status_code != 206:
            raise TeilFehler(f"unerwartete Antwort {r.status_code}")
        m = re.match(r"bytes (\d+)-(\d+)/", r.headers.get("Content-Range", ""))
        if not m or int(m.group(1)) != start or int(m.group(2)) != ende - 1:
            raise TeilFehler("Der Server lieferte einen anderen Abschnitt")
        puffer = bytearray()
        for stueck in r.iter_content(1 << 16):
            puffer.extend(stueck)
            if len(puffer) > ende - start:
                raise TeilFehler("Der Server lieferte zu viel")
        return bytes(puffer), str(r.url or url)
    finally:
        r.close()


class BereichLader:
    """Holt Abschnitte einer Datei per HTTP-Range, thread-sicher. Merkt sich die Adresse nach der Weiterleitung
    (GitHub leitet auf einen CDN-Link um, der einige Minuten gilt) - scheitert sie, wieder ueber die Ausgangsadresse.
    holen(url, start, ende, timeout) -> (daten, endadresse) ist austauschbar (Tests)."""

    def __init__(self, url: str, holen: Callable | None = None, versuche: int = 3, timeout: float = 60):
        self.url = url
        self._holen = holen or _http_bereich
        self.versuche = max(1, int(versuche))
        self.timeout = timeout
        self._ziel: str | None = None
        self.abrufe = 0

    def __call__(self, start: int, ende: int) -> bytes:
        letzter: Exception | None = None
        for _ in range(self.versuche):
            url = self._ziel or self.url
            try:
                daten, endadresse = self._holen(url, start, ende, self.timeout)
            except TeilFehler as exc:
                if url == self.url:
                    raise
                letzter = exc
                self._ziel = None             # die gemerkte CDN-Adresse macht Aerger: wieder von vorn
                continue
            except Exception as exc:  # noqa: BLE001 - Netzfehler: nochmal (ggf. ueber die Ausgangsadresse)
                letzter = exc
                self._ziel = None
                continue
            self.abrufe += 1
            if len(daten) != ende - start:
                letzter = TeilFehler("Abschnitt unvollstaendig")
                continue
            if endadresse and endadresse != url:
                self._ziel = endadresse
            return daten
        raise TeilFehler(f"Abschnitt {start}-{ende} nicht ladbar: {letzter}")


def bereiche_bilden(stuecke: list[tuple[int, int]], luecke: int = LUECKE,
                    stueck_max: int = STUECK_MAX) -> list[tuple[int, int]]:
    """Benoetigte Abschnitte [start, ende) zusammenfassen (kleine Luecken mitnehmen spart Abrufe) und lange in
    Stuecke teilen."""
    zusammen: list[list[int]] = []
    for s, e in sorted((s, e) for s, e in stuecke if e > s):
        if zusammen and s - zusammen[-1][1] <= luecke:
            zusammen[-1][1] = max(zusammen[-1][1], e)
        else:
            zusammen.append([s, e])
    aus = []
    for s, e in zusammen:
        while e - s > stueck_max:
            aus.append((s, s + stueck_max))
            s += stueck_max
        aus.append((s, e))
    return aus


class _Teile:
    """Die geladenen Abschnitte des Zips in einer Datei (nicht im Speicher) - lesen(start, n) ueber Abschnittsgrenzen."""

    def __init__(self, pfad: Path):
        self.pfad = pfad
        self._index: list[tuple[int, int, int]] = []     # (zip_start, zip_ende, datei_stelle), nach zip_start
        self._fh = open(pfad, "w+b")
        self._lock = threading.Lock()
        self._ende = 0

    def platz(self, s: int, e: int) -> int:
        stelle = self._ende
        self._ende += e - s
        bisect.insort(self._index, (s, e, stelle))
        return stelle

    def schreiben(self, stelle: int, daten: bytes) -> None:
        with self._lock:
            self._fh.seek(stelle)
            self._fh.write(daten)

    def lesen(self, start: int, n: int) -> bytes:
        aus = bytearray()
        pos = start
        with self._lock:
            while len(aus) < n:
                i = bisect.bisect_right(self._index, (pos, float("inf"), 0)) - 1
                while i >= 0 and not (self._index[i][0] <= pos < self._index[i][1]):
                    i -= 1                       # ueberlappende Abschnitte (zweite Runde): weiter vorn suchen
                if i < 0:
                    raise TeilFehler("Abschnitt fehlt")
                s, e, stelle = self._index[i]
                anzahl = min(n - len(aus), e - pos)
                self._fh.seek(stelle + pos - s)
                stueck = self._fh.read(anzahl)
                if len(stueck) != anzahl:
                    raise TeilFehler("Abschnitt unvollstaendig")
                aus.extend(stueck)
                pos += anzahl
        return bytes(aus)

    def schliessen(self) -> None:
        try:
            self._fh.close()
        except OSError:
            pass


# -- Teil-Update --------------------------------------------------------------------------------------------------
class Teilupdate:
    """Baut die neue Programmversion in ziel (einem Nebenordner) aus dem alten Programmordner und geladenen
    Abschnitten. Ablauf: vergleichen() -> planen() (Bytes zum Laden) -> bauen() (laden + geaenderte Dateien) ->
    kopieren() (gleiche Dateien). Jeder Fehler ist ein TeilFehler; ziel raeumt der Aufrufer weg."""

    def __init__(self, verzeichnis: dict, alt: Path, ziel: Path, holen: Callable[[int, int], bytes],
                 melde_bytes: Callable[[int, int], None] | None = None,
                 melde_kopieren: Callable[[int, int], None] | None = None, bloecke: bool | None = None):
        self.v = verzeichnis
        self.alt = Path(alt)
        self.ziel = Path(ziel)
        self.holen = holen
        self.melde_bytes = melde_bytes
        self.melde_kopieren = melde_kopieren
        self.w = int(verzeichnis["block"])
        self.dateien: list[dict] = list(verzeichnis["dateien"])
        self.gleich: list[int] = []          # lokal vorhanden und gleich
        self.ganz: list[int] = []            # ganz laden
        self.block: list[int] = []           # blockweise bauen
        self.gefunden: dict[tuple[int, int], tuple[str, int]] = {}
        self.bloecke = numpy_da() if bloecke is None else bool(bloecke)
        self.zu_laden = 0                    # Schaetzung (planen) - wird beim Bauen meist kleiner
        self.geladen = 0
        self._lock = threading.Lock()
        self._teile: _Teile | None = None

    # -- 1. vergleichen ---------------------------------------------------------------------------------------
    def _alt_pfad(self, e: dict) -> Path:
        return self.alt / e["pfad"]

    def vergleichen(self) -> None:
        for i, e in enumerate(self.dateien):
            alt = self._alt_pfad(e)
            try:
                gleich = alt.is_file() and alt.stat().st_size == e["groesse"] and O.sha256_datei(alt) == e["sha256"]
            except OSError:
                gleich = False
            if gleich:
                self.gleich.append(i)
            elif e.get("bloecke") and self.bloecke:
                self.block.append(i)
            else:
                self.ganz.append(i)

    # -- 2. planen --------------------------------------------------------------------------------------------
    def _offen(self, nummern: list[int]) -> dict[int, list[tuple[tuple[int, int], str]]]:
        offen: dict[int, list] = {}
        for i in nummern:
            for j, (schwach, stark) in enumerate(self.dateien[i]["bloecke"]):
                if (i, j) not in self.gefunden:
                    offen.setdefault(schwach, []).append(((i, j), stark))
        return offen

    def _suchen_in(self, quellen: list[Path], nummern: list[int]) -> None:
        for quelle in quellen:
            offen = self._offen(nummern)
            if not offen:
                return
            try:
                daten = quelle.read_bytes()
            except OSError:
                continue
            bloecke_suchen(daten, offen, self.w, self.gefunden, str(quelle))

    def _fehlende_stuecke(self, i: int) -> list[tuple[int, int]]:
        e = self.dateien[i]
        n = len(e["bloecke"])
        stuecke = [(e["start"] + j * self.w, e["start"] + (j + 1) * self.w)
                   for j in range(n) if (i, j) not in self.gefunden]
        if e["groesse"] > n * self.w:                  # der Rest hinter dem letzten vollen Block
            stuecke.append((e["start"] + n * self.w, e["start"] + e["groesse"]))
        return stuecke

    def planen(self) -> int:
        """Sucht die Bloecke der grossen Dateien in den ALTEN Dateien (gleicher Name und die anderen grossen) und
        schaetzt, wie viele Bytes zu laden sind. Zu viel -> TeilFehler (dann lohnt sich das ganze Zip)."""
        if self.block:
            quellen = [self._alt_pfad(self.dateien[i]) for i in self.block]
            quellen += [self._alt_pfad(e) for e in self.dateien if e.get("bloecke") and
                        self._alt_pfad(e) not in quellen]
            self._suchen_in([q for q in quellen if q.is_file()], self.block)
        gesamt = sum(self.dateien[i]["laenge"] for i in self.ganz)
        for i in self.block:
            gesamt += sum(e - s for s, e in self._fehlende_stuecke(i))
        self.zu_laden = gesamt
        if gesamt > MAX_ANTEIL * max(1, int(self.v["zip"]["groesse"])):
            raise TeilFehler(f"zu viel geaendert ({gesamt // 1048576} MB) - das ganze Programm ist einfacher")
        return gesamt

    # -- 3. bauen ---------------------------------------------------------------------------------------------
    def _laden(self, stuecke: list[tuple[int, int]]) -> None:
        bereiche = bereiche_bilden(stuecke)
        if not bereiche:
            return
        if self._teile is None:
            self._teile = _Teile(self.ziel / ".nova-teile")
        stellen = [self._teile.platz(s, e) for s, e in bereiche]
        stopp = threading.Event()

        def eins(k: int) -> None:
            if stopp.is_set():
                return
            s, e = bereiche[k]
            try:
                daten = self.holen(s, e)
                if len(daten) != e - s:
                    raise TeilFehler("Abschnitt unvollstaendig")
                self._teile.schreiben(stellen[k], daten)
            except BaseException:
                stopp.set()
                raise
            with self._lock:
                self.geladen += len(daten)
                if self.melde_bytes is not None:
                    try:
                        self.melde_bytes(self.geladen, max(self.zu_laden, self.geladen))
                    except Exception:  # noqa: BLE001 - die Anzeige darf nie stoeren
                        pass

        with ThreadPoolExecutor(max_workers=PARALLEL) as pool:
            for f in [pool.submit(eins, k) for k in range(len(bereiche))]:
                f.result()

    def _schreiben_pruefen(self, e: dict, stuecke) -> None:
        """Schreibt die Datei aus einer Folge von Bytes-Stuecken und prueft Groesse + SHA-256."""
        ziel = self.ziel / e["pfad"]
        ziel.parent.mkdir(parents=True, exist_ok=True)
        h = hashlib.sha256()
        n = 0
        with open(ziel, "wb") as fh:
            for stueck in stuecke:
                h.update(stueck)
                n += len(stueck)
                if n > e["groesse"]:
                    raise TeilFehler(f"{e['pfad']}: zu gross")
                fh.write(stueck)
        if n != e["groesse"] or h.hexdigest() != e["sha256"]:
            raise TeilFehler(f"{e['pfad']}: passt nicht zum signierten Verzeichnis")

    def _ganz_stuecke(self, e: dict):
        pos, ende = e["start"], e["start"] + e["laenge"]
        entpacker = zlib.decompressobj(-15) if e["art"] == 8 else None
        while pos < ende:
            roh = self._teile.lesen(pos, min(1 << 20, ende - pos))
            pos += len(roh)
            if entpacker is None:
                yield roh
                continue
            try:
                stueck = entpacker.decompress(roh, e["groesse"] + 1)
            except zlib.error as exc:
                raise TeilFehler(f"{e['pfad']}: beschaedigt ({exc})") from exc
            if entpacker.unconsumed_tail:
                raise TeilFehler(f"{e['pfad']}: entpackt zu gross")
            yield stueck
        if entpacker is not None:
            try:
                yield entpacker.flush()
            except zlib.error as exc:
                raise TeilFehler(f"{e['pfad']}: beschaedigt ({exc})") from exc

    def _block_stuecke(self, i: int):
        e = self.dateien[i]
        offen: dict[str, object] = {}
        try:
            for j in range(len(e["bloecke"])):
                quelle = self.gefunden.get((i, j))
                if quelle is None:
                    yield self._teile.lesen(e["start"] + j * self.w, self.w)
                    continue
                pfad, stelle = quelle
                fh = offen.get(pfad)
                if fh is None:
                    fh = offen[pfad] = open(pfad, "rb")
                fh.seek(stelle)
                daten = fh.read(self.w)
                if len(daten) != self.w:
                    raise TeilFehler(f"{e['pfad']}: Quelle hat sich veraendert")
                yield daten
            rest = e["groesse"] - len(e["bloecke"]) * self.w
            if rest > 0:
                yield self._teile.lesen(e["start"] + len(e["bloecke"]) * self.w, rest)
        finally:
            for fh in offen.values():
                fh.close()

    def bauen(self) -> None:
        """Laedt und baut alle geaenderten Dateien. Die grossen nacheinander: jede schon gebaute neue Datei ist
        fuer die naechste eine weitere Quelle (KI.exe und KI-App.exe tragen denselben Python-Code)."""
        erste = self.block[:1]
        stuecke = [(self.dateien[i]["start"], self.dateien[i]["start"] + self.dateien[i]["laenge"])
                   for i in self.ganz if self.dateien[i]["laenge"]]
        for i in erste:
            stuecke += self._fehlende_stuecke(i)
        self._laden(stuecke)
        for i in self.ganz:
            self._schreiben_pruefen(self.dateien[i], self._ganz_stuecke(self.dateien[i]))
        fertig: list[Path] = []
        for i in self.block:
            if i not in erste:
                self._suchen_in(fertig, [i])
                rest = [i] + self.block[self.block.index(i) + 1:]
                self.zu_laden = self.geladen + sum(e - s for k in rest for s, e in self._fehlende_stuecke(k))
                self._laden(self._fehlende_stuecke(i))
            self._schreiben_pruefen(self.dateien[i], self._block_stuecke(i))
            fertig.append(self.ziel / self.dateien[i]["pfad"])
        if self._teile is not None:
            self._teile.schliessen()
            try:
                self._teile.pfad.unlink()
            except OSError:
                pass
            self._teile = None

    # -- 4. kopieren ------------------------------------------------------------------------------------------
    def kopieren(self) -> None:
        """Die unveraenderten Dateien aus dem alten Programmordner - beim Kopieren nochmal geprueft."""
        summe = sum(self.dateien[i]["groesse"] for i in self.gleich)
        fertig = 0
        for i in self.gleich:
            e = self.dateien[i]

            def lesen(pfad=self._alt_pfad(e)):
                with open(pfad, "rb") as fh:
                    for stueck in iter(lambda: fh.read(1 << 20), b""):
                        yield stueck

            try:
                self._schreiben_pruefen(e, lesen())
            except OSError as exc:
                raise TeilFehler(f"{e['pfad']}: {exc}") from exc
            fertig += e["groesse"]
            if self.melde_kopieren is not None:
                try:
                    self.melde_kopieren(fertig, summe)
                except Exception:  # noqa: BLE001
                    pass

    def schliessen(self) -> None:
        if self._teile is not None:
            self._teile.schliessen()
            self._teile = None
