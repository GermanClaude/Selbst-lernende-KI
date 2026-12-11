"""Text aus einem PDF lesen - ohne Zusatz-Bibliothek (reines Python + zlib).

Wofuer: Rechnungen kommen fast immer als PDF aus einem Rechnungsprogramm. Deren Text steht im PDF als
Text-Befehle in (meist komprimierten) Seiten-Streams. Dieser kleine Leser holt ihn heraus:

  * Streams mit /FlateDecode (zlib) oder unkomprimiert, auch Objekt-Streams (/ObjStm),
  * Text-Befehle Tj, TJ, ' und " - Zeilenwechsel ueber Td/TD/T*/Tm, Wortabstaende in TJ-Feldern,
  * Schriften mit /ToUnicode-Tabelle (bfchar/bfrange, 1- oder 2-Byte-Codes) - sonst WinAnsi (cp1252).

EHRLICHE Grenzen: verschluesselte PDFs und reine Scans (nur ein Bild, kein Text) gehen nicht - dann gibt
es '' zurueck bzw. einen PdfFehler mit Grund, und Nova erkennt den Text per Bilderkennung ('sehen').
Reine Logik, kein Netz - voll testbar.
"""
from __future__ import annotations

import re
import zlib

MAX_BYTES = 40 * 1024 * 1024      # groessere PDFs liest der kleine Leser nicht
MAX_TEXT = 200_000


class PdfFehler(Exception):
    """PDF nicht lesbar - mit verstaendlichem Grund."""


_OBJ_RE = re.compile(rb"(\d+)\s+(\d+)\s+obj\b(.*?)\bendobj", re.DOTALL)
_STREAM_RE = re.compile(rb"stream\r?\n(.*?)\r?\n?endstream", re.DOTALL)
_REF_RE = rb"(\d+)\s+\d+\s+R"


def _stream_daten(koerper: bytes) -> tuple[bytes, bytes | None]:
    """(Dictionary-Teil, entpackter Stream oder None) eines Objekt-Koerpers."""
    m = _STREAM_RE.search(koerper)
    if not m:
        return koerper, None
    kopf, roh = koerper[:m.start()], m.group(1)
    if b"/FlateDecode" in kopf or b"/Fl " in kopf or b"/Fl]" in kopf:
        try:
            roh = zlib.decompress(roh)
        except zlib.error:
            try:
                roh = zlib.decompressobj().decompress(roh)   # abgeschnittene Streams retten, was geht
            except zlib.error:
                return kopf, None
    elif b"/Filter" in kopf:
        return kopf, None              # andere Filter (Bilder: DCT/JBIG2 ...) brauchen wir fuer Text nicht
    return kopf, roh


def _objekte(daten: bytes) -> dict[int, tuple[bytes, bytes | None]]:
    """Alle Objekte: Nummer -> (Dictionary, Stream). Inklusive der Objekte in Objekt-Streams."""
    objekte: dict[int, tuple[bytes, bytes | None]] = {}
    for m in _OBJ_RE.finditer(daten):
        objekte[int(m.group(1))] = _stream_daten(m.group(3))
    for kopf, stream in list(objekte.values()):
        if stream is None or b"/ObjStm" not in kopf:
            continue
        n = re.search(rb"/N\s+(\d+)", kopf)
        first = re.search(rb"/First\s+(\d+)", kopf)
        if not (n and first):
            continue
        zahlen = stream[:int(first.group(1))].split()
        for i in range(0, min(len(zahlen), int(n.group(1)) * 2) - 1, 2):
            try:
                nr, versatz = int(zahlen[i]), int(zahlen[i + 1])
            except ValueError:
                break
            start = int(first.group(1)) + versatz
            ende = (int(first.group(1)) + int(zahlen[i + 3])) if i + 3 < len(zahlen) else len(stream)
            objekte.setdefault(nr, (stream[start:ende], None))
    return objekte


# -- ToUnicode-Tabellen -------------------------------------------------------------------------
def _hex(b: bytes) -> int:
    return int(b, 16) if b else 0


def _unicode_aus_hex(h: bytes) -> str:
    roh = bytes.fromhex(h.decode("ascii")) if len(h) % 2 == 0 else b""
    try:
        return roh.decode("utf-16-be")
    except UnicodeDecodeError:
        return ""


def cmap_lesen(text: bytes) -> tuple[dict[int, str], int]:
    """ToUnicode-CMap -> ({code: text}, Bytes je Code)."""
    tabelle: dict[int, str] = {}
    breite = 1
    raum = re.search(rb"begincodespacerange\s*<([0-9A-Fa-f]+)>", text)
    if raum and len(raum.group(1)) >= 4:
        breite = 2
    for block in re.findall(rb"beginbfchar(.*?)endbfchar", text, re.DOTALL):
        for code, ziel in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]*)>", block):
            tabelle[_hex(code)] = _unicode_aus_hex(ziel)
            if len(code) >= 4:
                breite = 2
    for block in re.findall(rb"beginbfrange(.*?)endbfrange", text, re.DOTALL):
        for m in re.finditer(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(<[0-9A-Fa-f]*>|\[[^\]]*\])", block):
            a, b, ziel = _hex(m.group(1)), _hex(m.group(2)), m.group(3)
            if len(m.group(1)) >= 4:
                breite = 2
            if b - a > 65535:
                continue
            if ziel.startswith(b"["):
                for i, h in enumerate(re.findall(rb"<([0-9A-Fa-f]*)>", ziel)):
                    tabelle[a + i] = _unicode_aus_hex(h)
            else:
                start = _unicode_aus_hex(ziel[1:-1])
                if not start:
                    continue
                for i in range(b - a + 1):
                    tabelle[a + i] = start[:-1] + chr(ord(start[-1]) + i)
    return tabelle, breite


class Schrift:
    """Was der Leser von einer Schrift braucht: Zeichen-Tabelle (ToUnicode), Bytes je Code, Breiten."""

    __slots__ = ("tabelle", "bytes_je_code", "breiten", "standard_breite")

    def __init__(self, tabelle=None, bytes_je_code=1, breiten=None, standard_breite=500.0):
        self.tabelle = tabelle            # {code: text} oder None (dann WinAnsi bzw. nichts bei CID)
        self.bytes_je_code = bytes_je_code
        self.breiten = breiten or {}      # {code: Breite in 1/1000 der Schriftgroesse}
        self.standard_breite = standard_breite

    def codes(self, roh: bytes) -> list[int]:
        if self.bytes_je_code == 2 and len(roh) % 2 == 0:
            return [roh[k] << 8 | roh[k + 1] for k in range(0, len(roh), 2)]
        return list(roh)

    def text(self, codes: list[int]) -> str:
        if self.tabelle is not None:
            return "".join(self.tabelle.get(c, "") for c in codes)
        if self.bytes_je_code == 2:
            return ""                     # CID-Schrift ohne Tabelle: lieber nichts als Zeichensalat
        return bytes(codes).decode("cp1252", errors="replace")

    def breite(self, code: int) -> float:
        return self.breiten.get(code, self.standard_breite)


_EINFACH = Schrift()


def _klammer_inhalt(text: bytes, start: int) -> bytes:
    """Inhalt eines [ ... ]-Feldes ab der oeffnenden Klammer bei `start` (verschachtelt erlaubt)."""
    tiefe = 0
    for i in range(start, len(text)):
        c = text[i:i + 1]
        if c == b"[":
            tiefe += 1
        elif c == b"]":
            tiefe -= 1
            if not tiefe:
                return text[start + 1:i]
    return text[start + 1:]


def _feld(kopf: bytes, schluessel: bytes, objekte) -> bytes | None:
    """Ein Feld '/Schluessel [ ... ]' - direkt im Dictionary oder als Verweis auf ein eigenes Objekt."""
    m = re.search(rb"/" + schluessel + rb"\s*\[", kopf)
    if m:
        return _klammer_inhalt(kopf, m.end() - 1)
    m = re.search(rb"/" + schluessel + rb"\s+" + _REF_RE, kopf)
    if m:
        ziel = objekte.get(int(m.group(1)))
        if ziel:
            k = ziel[0].find(b"[")
            return _klammer_inhalt(ziel[0], k) if k >= 0 else None
    return None


def _zahl_aus(kopf: bytes, schluessel: bytes, standard: float) -> float:
    m = re.search(rb"/" + schluessel + rb"\s+(-?\d+(?:\.\d+)?)", kopf)
    return float(m.group(1)) if m else standard


def _cid_breiten(w: bytes) -> dict[int, float]:
    """/W-Feld einer CID-Schrift: 'c [w1 w2 ...]' oder 'c_erster c_letzter w'."""
    breiten: dict[int, float] = {}
    teile = re.findall(rb"\[[^\]]*\]|-?\d+(?:\.\d+)?", w)
    i = 0
    while i < len(teile):
        if i + 1 < len(teile) and teile[i + 1].startswith(b"["):
            start = int(float(teile[i]))
            for k, wert in enumerate(re.findall(rb"-?\d+(?:\.\d+)?", teile[i + 1])):
                breiten[start + k] = float(wert)
            i += 2
        elif i + 2 < len(teile) and not teile[i + 2].startswith(b"["):
            a, b, wert = int(float(teile[i])), int(float(teile[i + 1])), float(teile[i + 2])
            for c in range(a, min(b, a + 65535) + 1):
                breiten[c] = wert
            i += 3
        else:
            break
    return breiten


def _schrift_lesen(kopf: bytes, objekte) -> Schrift:
    tabelle, bytes_je_code = None, 1
    m = re.search(rb"/ToUnicode\s+" + _REF_RE, kopf)
    if m:
        ziel = objekte.get(int(m.group(1)))
        if ziel and ziel[1]:
            tabelle, bytes_je_code = cmap_lesen(ziel[1])
    if re.search(rb"/Subtype\s*/Type0", kopf):
        bytes_je_code = 2 if tabelle is None else bytes_je_code
        nachfolger = _feld(kopf, b"DescendantFonts", objekte)
        cid = None
        if nachfolger:
            r = re.search(_REF_RE, nachfolger)
            cid = objekte.get(int(r.group(1))) if r else None
        breiten, standard = {}, 1000.0
        if cid:
            standard = _zahl_aus(cid[0], b"DW", 1000.0)
            w = _feld(cid[0], b"W", objekte)
            breiten = _cid_breiten(w) if w else {}
        return Schrift(tabelle, bytes_je_code, breiten, standard)
    erster = int(_zahl_aus(kopf, b"FirstChar", 0))
    w = _feld(kopf, b"Widths", objekte)
    breiten = {erster + k: float(x) for k, x in enumerate(re.findall(rb"-?\d+(?:\.\d+)?", w))} if w else {}
    standard = (sum(breiten.values()) / len(breiten)) if breiten else 500.0
    return Schrift(tabelle, bytes_je_code, breiten, standard)


class _Schriften:
    """Schriften eines PDFs: je Objekt einmal gelesen; Namen (/F1) je Seite aus deren /Resources -
    verschiedene Seiten duerfen denselben Namen fuer verschiedene Schriften nutzen."""

    def __init__(self, objekte):
        self.objekte = objekte
        self._cache: dict[int, Schrift | None] = {}

    def schrift(self, nr: int) -> Schrift | None:
        if nr not in self._cache:
            ziel = self.objekte.get(nr)
            ok = ziel is not None and (b"/BaseFont" in ziel[0] or re.search(rb"/Type\s*/Font\b", ziel[0]))
            self._cache[nr] = _schrift_lesen(ziel[0], self.objekte) if ok else None
        return self._cache[nr]

    def _eintragen(self, block: bytes, namen: dict) -> None:
        for name, nr in re.findall(rb"/([^\s/<>\[\]()]+)\s+" + _REF_RE, block):
            s = self.schrift(int(nr))
            if s is not None:
                namen[name] = s

    def aus_dictionary(self, kopf: bytes) -> dict[bytes, Schrift]:
        """Schrift-Namen aus einem Dictionary mit /Resources bzw. /Font (inline oder als Verweis)."""
        namen: dict[bytes, Schrift] = {}
        res = kopf
        m = re.search(rb"/Resources\s+" + _REF_RE, kopf)
        if m and self.objekte.get(int(m.group(1))):
            res = self.objekte[int(m.group(1))][0]
        for block in re.findall(rb"/Font\s*<<(.*?)>>", res, re.DOTALL):
            self._eintragen(block, namen)
        m = re.search(rb"/Font\s+" + _REF_RE, res)
        if m and self.objekte.get(int(m.group(1))):
            self._eintragen(self.objekte[int(m.group(1))][0], namen)
        return namen

    def alle(self) -> dict[bytes, Schrift]:
        """Rueckfall: alle Schrift-Namen aus allen Objekten (z.B. Ressourcen beim Elternknoten /Pages)."""
        namen: dict[bytes, Schrift] = {}
        for kopf, _s in self.objekte.values():
            if b"/Font" in kopf:
                namen.update(self.aus_dictionary(kopf))
        return namen


def _schriften(objekte) -> dict[bytes, Schrift]:
    return _Schriften(objekte).alle()


# -- Text-Befehle in Seiten-Streams --------------------------------------------------------------
_ESC = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f", b"(": b"(", b")": b")", b"\\": b"\\"}


def _literal(daten: bytes, i: int) -> tuple[bytes, int]:
    """Liest (...) ab Position i (dort steht '('). -> (Bytes, Position danach)."""
    aus, tiefe, i = bytearray(), 1, i + 1
    while i < len(daten) and tiefe:
        c = daten[i:i + 1]
        if c == b"\\":
            n = daten[i + 1:i + 2]
            if n in _ESC:
                aus += _ESC[n]
                i += 2
                continue
            okt = re.match(rb"[0-7]{1,3}", daten[i + 1:i + 4])
            if okt:
                aus.append(int(okt.group(0), 8) & 0xFF)
                i += 1 + len(okt.group(0))
                continue
            i += 2 if n in (b"\n", b"\r") else 1
            continue
        if c == b"(":
            tiefe += 1
        elif c == b")":
            tiefe -= 1
            if not tiefe:
                return bytes(aus), i + 1
        aus += c
        i += 1
    return bytes(aus), i


def _token(daten: bytes):
    """Einfacher Tokenizer fuer Seiten-Streams: liefert (art, wert)."""
    i, n = 0, len(daten)
    while i < n:
        c = daten[i:i + 1]
        if c in b" \t\r\n\f\x00":
            i += 1
        elif c == b"%":
            while i < n and daten[i:i + 1] not in b"\r\n":
                i += 1
        elif c == b"(":
            s, i = _literal(daten, i)
            yield "str", s
        elif daten[i:i + 2] == b"<<":
            i += 2
            yield "op", b"<<"
        elif c == b"<":
            ende = daten.find(b">", i)
            ende = n if ende < 0 else ende
            h = re.sub(rb"\s", b"", daten[i + 1:ende])
            if len(h) % 2:
                h += b"0"
            try:
                yield "str", bytes.fromhex(h.decode("ascii"))
            except ValueError:
                pass
            i = ende + 1
        elif c in b"[]":
            i += 1
            yield c.decode(), c
        elif c == b"/":
            m = re.match(rb"/[^\s/<>\[\]()%{}]*", daten[i:])
            i += len(m.group(0))
            yield "name", m.group(0)[1:]
        else:
            m = re.match(rb"[^\s/<>\[\]()%{}]+", daten[i:])
            if not m:
                i += 1
                continue
            wort = m.group(0)
            i += len(wort)
            try:
                yield "num", float(wort)
            except ValueError:
                yield "op", wort


class _Zustand:
    """Text-Zustand eines Seiten-Streams: Position (Textraum), Schrift, Abstaende - und was schon da steht."""

    def __init__(self, schriften: dict):
        self.schriften = schriften
        self.schrift = _EINFACH
        self.groesse = 12.0
        self.a = self.d = 1.0                 # Skalierung aus Tm
        self.zx = self.zy = 0.0               # Zeilen-Anfang
        self.x = self.y = 0.0                 # aktuelle Position
        self.tc = self.tw = self.tl = 0.0     # Zeichen-/Wortabstand, Zeilenabstand
        self.aus: list[str] = []
        self.ende_x: float | None = None      # wo das zuletzt geschriebene Stueck endete
        self.ende_y = 0.0

    def em(self) -> float:
        return abs(self.groesse * self.a) or 1.0

    def zeile(self, tx: float, ty: float) -> None:
        self.zx += tx * self.a
        self.zy += ty * self.d
        self.x, self.y = self.zx, self.zy

    def zeigen(self, roh: bytes) -> None:
        codes = self.schrift.codes(roh)
        text = self.schrift.text(codes)
        if text:
            if self.ende_x is not None and self.aus:
                if abs(self.y - self.ende_y) > 0.5 * abs(self.groesse * self.d or 1.0):
                    if not self.aus[-1].endswith("\n"):
                        self.aus.append("\n")
                elif self.x - self.ende_x > 0.2 * self.em() and not self.aus[-1].endswith((" ", "\n")) \
                        and not text.startswith(" "):
                    self.aus.append(" ")
                elif self.x - self.ende_x < -3 * self.em() and not self.aus[-1].endswith((" ", "\n")):
                    self.aus.append(" ")      # zurueckgesprungen (z.B. Tabellenspalte): trennen
            self.aus.append(text)
        for c in codes:
            w = self.schrift.breite(c) / 1000.0 * self.groesse + self.tc
            if c == 32 and self.schrift.bytes_je_code == 1:
                w += self.tw
            self.x += w * self.a
        if text:
            self.ende_x, self.ende_y = self.x, self.y

    def verschieben(self, zahl: float) -> None:
        """Zahl in einem TJ-Feld: negativ = nach rechts (in 1/1000 der Schriftgroesse)."""
        self.x -= zahl / 1000.0 * self.groesse * self.a


def seiten_text(stream: bytes, schriften: dict) -> str:
    """Text eines Seiten-Streams (in der Reihenfolge des Streams). Leerzeichen und Zeilenwechsel ergeben
    sich aus den echten Positionen und Buchstabenbreiten - nicht aus jedem einzelnen Text-Befehl."""
    z = _Zustand(schriften)
    stapel: list = []
    feld: list | None = None

    def zahlen(n: int) -> list[float] | None:
        werte = [w for a, w in stapel[-n:] if a == "num"] if len(stapel) >= n else []
        return werte if len(werte) == n else None

    for art, wert in _token(stream):
        if art == "[":
            feld = []
            continue
        if art == "]":
            stapel.append(("arr", feld or []))
            feld = None
            continue
        if feld is not None:
            feld.append((art, wert))
            continue
        if art != "op":
            stapel.append((art, wert))
            continue
        op = wert
        if op == b"BT":
            z.a = z.d = 1.0
            z.zx = z.zy = z.x = z.y = 0.0
        elif op == b"Tf" and len(stapel) >= 2 and stapel[-2][0] == "name" and stapel[-1][0] == "num":
            z.schrift = schriften.get(stapel[-2][1], _EINFACH)
            z.groesse = stapel[-1][1] or 12.0
        elif op == b"Tm" and zahlen(6):
            a, _b, _c, d, e, f = zahlen(6)
            z.a, z.d = (a or 1.0), (d or 1.0)
            z.zx, z.zy = e, f
            z.x, z.y = e, f
        elif op in (b"Td", b"TD") and zahlen(2):
            tx, ty = zahlen(2)
            if op == b"TD":
                z.tl = -ty
            z.zeile(tx, ty)
        elif op == b"TL" and zahlen(1):
            z.tl = zahlen(1)[0]
        elif op == b"Tc" and zahlen(1):
            z.tc = zahlen(1)[0]
        elif op == b"Tw" and zahlen(1):
            z.tw = zahlen(1)[0]
        elif op == b"T*":
            z.zeile(0, -z.tl)
        elif op == b"'" and stapel and stapel[-1][0] == "str":
            z.zeile(0, -z.tl)
            z.zeigen(stapel[-1][1])
        elif op == b'"' and len(stapel) >= 3 and stapel[-1][0] == "str":
            if stapel[-3][0] == "num" and stapel[-2][0] == "num":
                z.tw, z.tc = stapel[-3][1], stapel[-2][1]
            z.zeile(0, -z.tl)
            z.zeigen(stapel[-1][1])
        elif op == b"Tj" and stapel and stapel[-1][0] == "str":
            z.zeigen(stapel[-1][1])
        elif op == b"TJ" and stapel and stapel[-1][0] == "arr":
            for a, w in stapel[-1][1]:
                if a == "str":
                    z.zeigen(w)
                elif a == "num":
                    z.verschieben(w)
        stapel = []
    return "".join(z.aus)


def text_aus_pdf(daten: bytes) -> str:
    """Der lesbare Text eines PDFs ('' = kein Text darin, z.B. ein Scan)."""
    if not daten.startswith(b"%PDF"):
        raise PdfFehler("Das ist keine PDF-Datei.")
    if len(daten) > MAX_BYTES:
        raise PdfFehler("Das PDF ist zu gross fuer den eingebauten Leser (ueber 40 MB).")
    if re.search(rb"/Encrypt\s+\d+\s+\d+\s+R", daten):
        raise PdfFehler("Das PDF ist verschluesselt/passwortgeschuetzt - das kann ich nicht lesen.")
    objekte = _objekte(daten)
    schriften = _Schriften(objekte)
    global_namen: dict | None = None
    teile: list[str] = []
    seiten = [(nr, kopf) for nr, (kopf, _s) in sorted(objekte.items()) if re.search(rb"/Type\s*/Page\b", kopf)]
    for _nr, kopf in seiten:
        inhalte: list[int] = []
        m = re.search(rb"/Contents\s+" + _REF_RE, kopf)
        if m:
            inhalte.append(int(m.group(1)))
        arr = re.search(rb"/Contents\s*\[(.*?)\]", kopf, re.DOTALL)
        if arr:
            inhalte += [int(x) for x in re.findall(_REF_RE, arr.group(1))]
        namen = schriften.aus_dictionary(kopf)
        if not namen:
            if global_namen is None:
                global_namen = schriften.alle()
            namen = global_namen
        stuecke = [objekte[i][1] for i in inhalte if i in objekte and objekte[i][1] is not None]
        if stuecke:
            t = seiten_text(b"\n".join(stuecke), namen)
            if t.strip():
                teile.append(t)
        if sum(len(x) for x in teile) > MAX_TEXT:
            break
    if not seiten:                     # kein Seitenbaum gefunden: alle Streams mit Text-Befehlen
        namen = schriften.alle()
        for _nr, (kopf, stream) in sorted(objekte.items()):
            if stream is not None and b"BT" in stream:
                t = seiten_text(stream, namen)
                if t.strip():
                    teile.append(t)
    text = "\n".join(teile)
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()[:MAX_TEXT]
