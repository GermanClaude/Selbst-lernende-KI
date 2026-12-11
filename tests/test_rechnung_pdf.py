"""Rechnungen direkt aus PDF: der eingebaute PDF-Textleser (assistant/pdf_text.py, ohne Zusatz-Bibliothek)
und das Werkzeug 'rechnung_lesen' mit datei=<pdf>. Die PDFs werden hier von Hand gebaut - einfach,
komprimiert, mit Unicode-Schrift (ToUnicode), als Scan ohne Text und verschluesselt."""
import zlib

import pytest

from assistant import pdf_text as P
from assistant.tools.base import ToolContext
from assistant.tools.rechnung_tool import RechnungLesenTool


def _pdf(objekte: list[bytes]) -> bytes:
    """Minimales, gueltiges PDF aus Objekt-Koerpern (Nummer = Position + 1) inkl. xref."""
    aus = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    versatz = []
    for i, koerper in enumerate(objekte, 1):
        versatz.append(len(aus))
        aus += f"{i} 0 obj\n".encode() + koerper + b"\nendobj\n"
    xref = len(aus)
    aus += f"xref\n0 {len(objekte) + 1}\n0000000000 65535 f \n".encode()
    for v in versatz:
        aus += f"{v:010d} 00000 n \n".encode()
    aus += f"trailer\n<< /Size {len(objekte) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(aus)


def _stream(inhalt: bytes, komprimiert: bool = False, extra: bytes = b"") -> bytes:
    if komprimiert:
        inhalt = zlib.compress(inhalt)
        extra += b" /Filter /FlateDecode"
    return b"<< /Length %d%s >>\nstream\n" % (len(inhalt), extra) + inhalt + b"\nendstream"


def _seite(inhalt: bytes, komprimiert=False, schrift: bytes = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
           mehr: list[bytes] | None = None) -> bytes:
    return _pdf([
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        _stream(inhalt, komprimiert),
        schrift,
        *(mehr or []),
    ])


_RECHNUNG_STREAM = (
    b"BT /F1 11 Tf 50 800 Td (RECHNUNG) Tj\n"
    b"0 -14 Td (Stromwerke Musterstadt GmbH) Tj\n"
    b"0 -14 Td (Rechnungsnummer: 2027-000042) Tj\n"
    b"0 -14 Td (F\\344llig am 17.12.2027) Tj\n"
    b"0 -14 Td [(Gesamt)-20(betrag:)-250(1.234,56 EUR)] TJ\n"
    b"0 -14 Td (IBAN: DE89 3704 0044 0532 0130 00) Tj\n"
    b"0 -14 Td (Verwendungszweck: Kundennr 55512 \\(Strom\\)) Tj ET"
)


def test_einfaches_pdf_mit_umlaut_und_tj_feld():
    text = P.text_aus_pdf(_seite(_RECHNUNG_STREAM))
    assert "RECHNUNG" in text and "Stromwerke Musterstadt GmbH" in text
    assert "F\u00e4llig am 17.12.2027" in text                  # \344 = ae (WinAnsi)
    assert "Gesamtbetrag: 1.234,56 EUR" in text                  # -20 = kein Wortabstand, -250 = Leerzeichen
    assert "Kundennr 55512 (Strom)" in text                      # \( \) im Text
    assert text.splitlines()[0] == "RECHNUNG"                    # Td mit Zeilenvorschub -> neue Zeile


def test_komprimierter_stream():
    text = P.text_aus_pdf(_seite(_RECHNUNG_STREAM, komprimiert=True))
    assert "IBAN: DE89 3704 0044 0532 0130 00" in text


def test_unicode_schrift_mit_tounicode_zwei_byte():
    cmap = (b"/CIDInit /ProcSet findresource begin 12 dict begin begincmap\n"
            b"1 begincodespacerange <0000> <FFFF> endcodespacerange\n"
            b"2 beginbfchar <0001> <00DC> <0002> <20AC> endbfchar\n"
            b"1 beginbfrange <0010> <0019> <0030> endbfrange\n"
            b"1 beginbfrange <0020> <0022> [<0062> <0065> <0072>] endbfrange\n"
            b"endcmap CMapName currentdict /CMap defineresource pop end end")
    # "Ue" "ber" "1" "2" "?" -> Codes 0001 0020 0021 0022 0011 0012 0002
    inhalt = b"BT /F1 12 Tf 1 0 0 1 50 700 Tm <0001002000210022> Tj 1 0 0 1 50 680 Tm <001100120002> Tj ET"
    pdf = _seite(inhalt, komprimiert=True,
                 schrift=b"<< /Type /Font /Subtype /Type0 /BaseFont /Arial /Encoding /Identity-H /ToUnicode 6 0 R >>",
                 mehr=[_stream(cmap, komprimiert=True)])
    text = P.text_aus_pdf(pdf)
    assert text == "\u00dcber\n12\u20ac"


def test_cmap_lesen_ein_byte():
    tabelle, breite = P.cmap_lesen(b"1 begincodespacerange <00> <FF> endcodespacerange "
                                   b"1 beginbfchar <41> <0058> endbfchar")
    assert breite == 1 and tabelle[0x41] == "X"


def test_scan_ohne_text_gibt_leer():
    bild = _stream(b"\xff\xd8\xff\xe0 ganz viele bilddaten", extra=b" /Type /XObject /Subtype /Image /Filter /DCTDecode")
    pdf = _pdf([
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /Resources << /XObject << /Im1 5 0 R >> >> /Contents 4 0 R >>",
        _stream(b"q 595 0 0 842 0 0 cm /Im1 Do Q"),
        bild,
    ])
    assert P.text_aus_pdf(pdf) == ""


def test_kein_pdf_und_verschluesselt():
    with pytest.raises(P.PdfFehler, match="keine PDF"):
        P.text_aus_pdf(b"Hallo")
    verschluesselt = _seite(_RECHNUNG_STREAM).replace(b"/Root 1 0 R", b"/Root 1 0 R /Encrypt 9 0 R")
    with pytest.raises(P.PdfFehler, match="verschluesselt"):
        P.text_aus_pdf(verschluesselt)


def test_kaputter_stream_stuerzt_nicht_ab():
    kaputt = _seite(b"x").replace(b"/Length 1", b"/Length 1 /Filter /FlateDecode")
    assert P.text_aus_pdf(kaputt) == ""


# -- Werkzeug ----------------------------------------------------------------------------------
class _PM:
    def __init__(self, ws):
        self.workspace_root = ws

    def resolve_path(self, p, must_exist=False):
        from pathlib import Path
        q = Path(p)
        q = q if q.is_absolute() else self.workspace_root / q
        if must_exist and not q.exists():
            raise FileNotFoundError(str(q))
        return q


def test_werkzeug_liest_rechnung_aus_pdf(tmp_path):
    (tmp_path / "rechnung.pdf").write_bytes(_seite(_RECHNUNG_STREAM, komprimiert=True))
    out = RechnungLesenTool().run(ToolContext(permissions=_PM(tmp_path)), datei="rechnung.pdf")
    assert "aus dem PDF 'rechnung.pdf'" in out
    assert "1234.56 EUR" in out and "DE89370400440532013000" in out
    assert "NICHTS automatisch" in out


def test_werkzeug_scan_pdf_verweist_auf_sehen(tmp_path):
    pdf = _pdf([b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
                b"<< /Type /Page /Parent 2 0 R /Contents 4 0 R >>", _stream(b"q Q")])
    (tmp_path / "scan.pdf").write_bytes(pdf)
    out = RechnungLesenTool().run(ToolContext(permissions=_PM(tmp_path)), datei="scan.pdf")
    assert "Scan" in out and "sehen" in out
    assert "finde ich nicht" in RechnungLesenTool().run(ToolContext(permissions=_PM(tmp_path)), datei="fehlt.pdf")
