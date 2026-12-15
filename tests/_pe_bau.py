"""Baukasten fuer winzige, gueltige Windows-Programmdateien (PE32+) - nur fuer Tests von Virenscanner und
programm_analyse. Die Dateien laufen nicht (der Code-Abschnitt ist leer), haben aber einen echten Programm-Kopf,
eine Import-Tabelle, eine Versions-Ressource und beliebige Texte - genau das, was die Zerlegung liest.
"""
from __future__ import annotations

import struct

DATEI_AUSRICHTUNG = 0x200
ABSCHNITT_AUSRICHTUNG = 0x1000


def _ausrichten(n: int, a: int) -> int:
    return (n + a - 1) // a * a


def _version_blob(angaben: dict[str, str]) -> bytes:
    """Nur die String-Eintraege einer Versions-Ressource (das, was die Zerlegung sucht)."""
    blob = b""
    for schluessel, wert in angaben.items():
        k = (schluessel + "\0").encode("utf-16-le")
        v = (wert + "\0").encode("utf-16-le")
        kopf_und_key = 6 + len(k)
        pad = (-kopf_und_key) % 4
        eintrag = struct.pack("<HHH", kopf_und_key + pad + len(v), len(wert) + 1, 1) + k + b"\0" * pad + v
        eintrag += b"\0" * ((-len(eintrag)) % 4)
        blob += eintrag
    return blob


def mini_pe(importe: dict[str, list[str]] | None = None, texte: list[bytes] | None = None,
            angaben: dict[str, str] | None = None, *, oberflaeche: int = 2, zeit: int = 1_700_000_000,
            anhang: bytes = b"", abschnitt_namen: tuple[str, str, str] = (".text", ".rdata", ".rsrc"),
            text_inhalt: bytes = b"\xc3") -> bytes:
    importe = importe or {"kernel32.dll": ["ExitProcess"]}
    texte = texte or []
    # --- .rdata: Import-Tabelle + Texte ---------------------------------------------------------
    rdata_va = 2 * ABSCHNITT_AUSRICHTUNG
    deskriptoren_len = 20 * (len(importe) + 1)
    teile = bytearray(b"\0" * deskriptoren_len)
    deskriptoren = []
    for dll, funktionen in importe.items():
        namen_rva = []
        for f in funktionen:
            namen_rva.append(rdata_va + len(teile))
            teile += struct.pack("<H", 0) + f.encode("ascii") + b"\0"
            if len(teile) % 2:
                teile += b"\0"
        while len(teile) % 8:
            teile += b"\0"
        int_rva = rdata_va + len(teile)
        for r in namen_rva:
            teile += struct.pack("<Q", r)
        teile += struct.pack("<Q", 0)
        dll_rva = rdata_va + len(teile)
        teile += dll.encode("ascii") + b"\0"
        deskriptoren.append(struct.pack("<IIIII", int_rva, 0, 0, dll_rva, int_rva))
    for i, d in enumerate(deskriptoren):
        teile[20 * i:20 * i + 20] = d
    for t in texte:
        teile += b"\0" + t + b"\0"
    rdata = bytes(teile)
    rsrc = _version_blob(angaben or {})
    roh = [text_inhalt, rdata, rsrc or b"\0"]
    # --- Kopf ------------------------------------------------------------------------------------
    e_lfanew = 0x80
    n = 3
    opt_groesse = 240
    kopf_len = _ausrichten(e_lfanew + 24 + opt_groesse + 40 * n, DATEI_AUSRICHTUNG)
    pos = kopf_len
    abschnitte = []
    for i, daten in enumerate(roh):
        groesse = _ausrichten(len(daten), DATEI_AUSRICHTUNG)
        abschnitte.append((abschnitt_namen[i], (i + 1) * ABSCHNITT_AUSRICHTUNG, len(daten), pos, groesse))
        pos += groesse
    dos = bytearray(b"MZ" + b"\x90\0" + b"\0" * (e_lfanew - 4))
    dos[0x3C:0x40] = struct.pack("<I", e_lfanew)
    coff = b"PE\0\0" + struct.pack("<HHIIIHH", 0x8664, n, zeit, 0, 0, opt_groesse, 0x22)
    opt = bytearray(opt_groesse)
    struct.pack_into("<H", opt, 0, 0x20B)
    struct.pack_into("<I", opt, 16, ABSCHNITT_AUSRICHTUNG)                 # Einstieg
    struct.pack_into("<H", opt, 68, oberflaeche)
    struct.pack_into("<I", opt, 108, 16)
    struct.pack_into("<II", opt, 112 + 8 * 1, rdata_va, deskriptoren_len)  # Importe
    if rsrc:
        struct.pack_into("<II", opt, 112 + 8 * 2, 3 * ABSCHNITT_AUSRICHTUNG, len(rsrc))
    tabelle = b""
    for name, va, vgroesse, rohpos, rohgroesse in abschnitte:
        tabelle += name.encode("ascii")[:8].ljust(8, b"\0") + struct.pack("<IIII", vgroesse, va, rohgroesse, rohpos)
        tabelle += b"\0" * 12 + struct.pack("<I", 0x60000020 if name == abschnitt_namen[0] else 0x40000040)
    kopf = bytes(dos) + coff + bytes(opt) + tabelle
    datei = kopf.ljust(kopf_len, b"\0")
    for (_n, _va, _vg, _rp, rg), daten in zip(abschnitte, roh):
        datei += daten.ljust(rg, b"\0")
    return datei + anhang


def pyinstaller_anhang(eintraege: list[tuple[str, str, bytes, bool]], pyver: int = 314) -> bytes:
    """Ein CArchive wie von PyInstaller (Daten, Inhaltsverzeichnis, 88-Byte-Kennung am Ende).
    eintraege: (name, typ, daten, gepackt)."""
    import zlib

    daten = b""
    toc = b""
    for name, typ, inhalt, gepackt in eintraege:
        roh = zlib.compress(inhalt) if gepackt else inhalt
        n = name.encode("utf-8") + b"\0"
        n += b"\0" * ((-(18 + len(n))) % 16)
        toc += struct.pack("!IIIIBc", 18 + len(n), len(daten), len(roh), len(inhalt), int(gepackt),
                           typ.encode("latin-1")) + n
        daten += roh
    toc_pos = len(daten)
    paket_len = len(daten) + len(toc) + 88
    kennung = struct.pack("!8sIIII64s", b"MEI\x0c\x0b\x0a\x0b\x0e", paket_len, toc_pos, len(toc), pyver,
                          b"python314.dll")
    return daten + toc + kennung
