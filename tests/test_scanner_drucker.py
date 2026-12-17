"""Scanner und Drucker (assistant/scanner_drucker.py) und Werkzeug 'scanner_drucker'.

Nur Fakes: kein echtes PowerShell, kein Scanner, kein Drucker, kein Netz. Die festen Skripte werden nur als Text
geprueft; ausgefuehrt wird ein Fake, der Dateien so anlegt, wie es das echte Skript taete.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

from assistant import scanner_drucker as SD
from assistant import steuererklaerung as ST
from assistant.config import PermissionSettings
from assistant.permissions import PermissionError_, PermissionManager, Risk
from assistant.tools.base import ToolContext, ToolRegistry
from assistant.tools.scanner_drucker_tool import ScannerDruckerTool, register


def _jpeg(breite: int = 2480, hoehe: int = 3508, kanaele: int = 3) -> bytes:
    """Kleinster JPEG-Kopf mit SOF0 (reicht fuer Groesse/Farbkanaele)."""
    app0 = b"\xff\xe0" + (16).to_bytes(2, "big") + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    sof = (b"\xff\xc0" + (8 + 3 * kanaele).to_bytes(2, "big") + b"\x08" + hoehe.to_bytes(2, "big")
           + breite.to_bytes(2, "big") + bytes([kanaele]) + b"\x01\x11\x00" * kanaele)
    return b"\xff\xd8" + app0 + sof + b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00" + b"\x00" * 16 + b"\xff\xd9"


class FakePS:
    """Steht fuer _powershell: merkt sich jeden Aufruf und antwortet wie die echten Skripte."""

    def __init__(self):
        self.aufrufe: list[tuple[str, dict]] = []
        self.scanner = [{"id": "{6BDD1FC6-0001}", "name": "Canon LiDE 400", "hersteller": "Canon"}]
        self.drucker = [{"name": "Microsoft Print to PDF", "standard": False, "offline": False, "netzwerk": False},
                        {"name": "HP LaserJet Buero", "standard": True, "offline": False, "netzwerk": True},
                        {"name": "Brother HL-L2350", "standard": False, "offline": True, "netzwerk": False}]
        self.ocr_text = "UNICEF\n12.12.2026\nSpende 50,00 EUR"
        self.seiten = 3
        self.scan_fehler: Exception | None = None

    def namen(self) -> list[str]:
        return [a for a, _ in self.aufrufe]

    def __call__(self, skript, argumente, timeout=60.0):
        assert skript in SD.SKRIPTE
        self.aufrufe.append((skript, dict(argumente)))
        if skript == "scanner_liste":
            return {"ok": True, "scanner": self.scanner}
        if skript == "scannen":
            Path(argumente["pfad"]).write_bytes(b"\x89PNG\r\n\x1a\nFAKE")
            if argumente.get("jpeg_pfad"):
                Path(argumente["jpeg_pfad"]).write_bytes(_jpeg())
            if self.scan_fehler:
                raise self.scan_fehler
            return {"ok": True, "pfad": argumente["pfad"], "breite": 2480, "hoehe": 3508, "geraet": "Canon LiDE 400"}
        if skript == "texterkennung":
            return {"ok": True, "texte": {p: self.ocr_text for p in argumente["pfade"]}, "fehler": {}}
        if skript == "drucker_liste":
            return {"ok": True, "drucker": self.drucker}
        if skript == "drucken":
            return {"ok": True, "seiten": self.seiten, "drucker": argumente["drucker"], "kopien": argumente["kopien"],
                    "printto": False, "geprueft": bool(argumente.get("nur_pruefen"))}
        raise AssertionError(skript)


@pytest.fixture
def fake(monkeypatch):
    f = FakePS()
    monkeypatch.setattr(SD, "_powershell", f)
    monkeypatch.setattr(SD, "verfuegbar", lambda: True)
    return f


# ====================================================================== PowerShell-Aufruf
class _Ergebnis:
    def __init__(self, stdout=b"", stderr=b"", returncode=0):
        self.stdout, self.stderr, self.returncode = stdout, stderr, returncode


def test_angaben_nur_als_json_in_der_umgebung(monkeypatch):
    monkeypatch.setattr(SD, "verfuegbar", lambda: True)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-geheim-1234567890")
    gesehen = {}

    def lauf(cmd, **kw):
        gesehen["cmd"], gesehen["env"] = cmd, kw["env"]
        return _Ergebnis(stdout=b'{"ok":true,"drucker":[]}\n')

    boese = "x'; Remove-Item C:\\ -Recurse; '"
    SD._powershell("drucken", {"pfad": boese, "drucker": boese}, lauf=lauf)
    befehl = " ".join(gesehen["cmd"])
    assert boese not in befehl and "Remove-Item" not in befehl
    assert gesehen["cmd"][:2] == ["powershell.exe", "-NoProfile"] and "-EncodedCommand" in gesehen["cmd"]
    assert json.loads(gesehen["env"]["NOVA_ARGS"])["pfad"] == boese
    assert boese not in gesehen["env"]["NOVA_SKRIPT"]                     # fester Skripttext
    assert "PrintDocument" in gesehen["env"]["NOVA_SKRIPT"]
    assert "OPENAI_API_KEY" not in gesehen["env"]                         # keine Schluessel an PowerShell


def test_nur_feste_skripte(monkeypatch):
    monkeypatch.setattr(SD, "verfuegbar", lambda: True)
    with pytest.raises(SD.GeraetFehler, match="Unbekanntes Skript"):
        SD._powershell("Remove-Item", {}, lauf=lambda *a, **k: _Ergebnis())
    assert set(SD.SKRIPTE) == {"scanner_liste", "scannen", "texterkennung", "drucker_liste", "drucken"}
    for text in SD.SKRIPTE.values():
        assert "Invoke-Expression" not in text and "iex " not in text.lower()
        assert all(ord(c) < 128 for c in text)


def test_fehler_aus_dem_skript_werden_verstaendlich(monkeypatch):
    monkeypatch.setattr(SD, "verfuegbar", lambda: True)
    antwort = _Ergebnis(stdout=b'{"ok":false,"fehler":"WIA","code":"80210003"}')
    with pytest.raises(SD.GeraetFehler, match="Kein Papier"):
        SD._powershell("scannen", {}, lauf=lambda *a, **k: antwort)
    clixml = _Ergebnis(stderr=b'#< CLIXML <S S="Error">Etwas ging_x000D__x000A_ schief</S>', returncode=1)
    with pytest.raises(SD.GeraetFehler, match="Etwas ging schief"):
        SD._powershell("drucker_liste", {}, lauf=lambda *a, **k: clixml)

    def zu_langsam(*_a, **_k):
        raise subprocess.TimeoutExpired("powershell.exe", 5)

    with pytest.raises(SD.GeraetFehler, match="nicht rechtzeitig"):
        SD._powershell("drucker_liste", {}, timeout=5, lauf=zu_langsam)
    assert "Code 8021FFFF" in SD.fehlertext("8021FFFF", "Seltsam")


def test_ohne_windows(monkeypatch):
    monkeypatch.setattr(SD, "verfuegbar", lambda: False)
    with pytest.raises(SD.GeraetFehler, match="nur unter Windows"):
        SD._powershell("drucker_liste", {}, lauf=lambda *a, **k: _Ergebnis())
    out = ScannerDruckerTool().run(ToolContext(permissions=None), "drucker_liste")
    assert "nur unter Windows" in out


# ====================================================================== Scannen
def test_dpi_und_dateiname(tmp_path):
    assert SD.dpi_waehlen(300) == 300 and SD.dpi_waehlen(250) == 200 and SD.dpi_waehlen(5000) == 600
    assert SD.dpi_waehlen("quatsch") == 300
    p = SD.scan_ziel(tmp_path, "../../Windows/evil name", "pdf")
    assert p.parent == tmp_path and p.suffix == ".pdf" and ".." not in p.name and "/" not in p.name
    p.write_bytes(b"x")
    assert SD.scan_ziel(tmp_path, "../../Windows/evil name", "pdf") != p       # nie ueberschreiben
    assert re.match(r"scan_\d{4}-\d{2}-\d{2}_", SD.scan_ziel(tmp_path).name)


def test_scannen_png_mit_texterkennung(tmp_path, fake):
    ziel = tmp_path / "Scans" / "quittung.png"
    erg = SD.scannen(ziel, geraet="{6BDD1FC6-0001}", dpi=250, farbe="grau", lesen=True)
    assert erg["pfad"] == ziel and ziel.exists() and erg["dpi"] == 200
    assert erg["text"].startswith("UNICEF") and erg["text_datei"].read_text(encoding="utf-8").startswith("UNICEF")
    skript, args = fake.aufrufe[0]
    assert skript == "scannen" and args["intent"] == SD.FARBEN["grau"] and args["dpi"] == 200
    assert args["jpeg_pfad"] == ""
    assert fake.namen() == ["scannen", "texterkennung"]


def test_scannen_als_pdf_raeumt_hilfsdateien_weg(tmp_path, fake):
    ziel = tmp_path / "beleg.pdf"
    erg = SD.scannen(ziel, dpi=300)
    daten = ziel.read_bytes()
    assert daten.startswith(b"%PDF-1.4") and b"/DCTDecode" in daten and b"/MediaBox [0 0 595.20 841.92]" in daten
    assert sorted(p.name for p in tmp_path.iterdir()) == ["beleg.pdf"]   # PNG/JPEG-Zwischendateien weg
    assert erg["text"] == "" and erg["text_datei"] is None


def test_scannen_fehler_raeumt_auf(tmp_path, fake):
    fake.scan_fehler = SD.GeraetFehler(SD.fehlertext("80210003"))
    with pytest.raises(SD.GeraetFehler, match="Kein Papier"):
        SD.scannen(tmp_path / "x.pdf")
    assert list(tmp_path.iterdir()) == []


def test_texterkennung_in_bloecken(fake):
    pfade = [Path(f"C:/b/{i}.png") for i in range(60)]
    texte = SD.texterkennung(pfade)
    assert len(texte) == 60 and fake.namen() == ["texterkennung"] * 3


# ====================================================================== PDF selbst bauen
def test_jpeg_masse():
    assert SD.jpeg_masse(_jpeg(100, 50, 1)) == (100, 50, 1)
    with pytest.raises(SD.GeraetFehler):
        SD.jpeg_masse(b"\x89PNG")
    with pytest.raises(SD.GeraetFehler):
        SD.jpeg_masse(b"\xff\xd8\xff\xd9" + b"\x00" * 20)


def test_pdf_aus_jpegs_gueltige_struktur():
    pdf = SD.pdf_aus_jpegs([(_jpeg(), 300.0), (_jpeg(1240, 1754, 1), 150.0)])
    assert pdf.startswith(b"%PDF-1.4") and pdf.rstrip().endswith(b"%%EOF")
    assert b"/Count 2" in pdf and b"/DeviceGray" in pdf and b"/DeviceRGB" in pdf
    # Jede xref-Stelle zeigt wirklich auf "n 0 obj".
    start = int(re.search(rb"startxref\n(\d+)", pdf).group(1))
    assert pdf[start:start + 4] == b"xref"
    for nr, stelle in enumerate(re.findall(rb"(\d{10}) 00000 n", pdf), 1):
        assert pdf[int(stelle):].startswith(b"%d 0 obj" % nr)
    from assistant import pdf_text

    assert pdf_text.text_aus_pdf(pdf) == ""        # ein Scan: kein Text, aber lesbar
    with pytest.raises(SD.GeraetFehler):
        SD.pdf_aus_jpegs([])


# ====================================================================== Drucker
def test_drucker_liste_und_waehlen(fake):
    liste = SD.drucker_liste()
    assert [d["virtuell"] for d in liste] == [True, False, False]
    assert SD.drucker_waehlen(liste)["name"] == "HP LaserJet Buero"
    assert SD.drucker_waehlen(liste, "brother")["name"] == "Brother HL-L2350"
    assert SD.drucker_waehlen(liste, "hp laserjet buero")["name"] == "HP LaserJet Buero"
    with pytest.raises(SD.GeraetFehler, match="zu keinem"):
        SD.drucker_waehlen(liste, "Epson")
    with pytest.raises(SD.GeraetFehler, match="zu mehreren"):
        SD.drucker_waehlen(liste, "r")
    with pytest.raises(SD.GeraetFehler, match="Kein Drucker"):
        SD.drucker_waehlen([], "")
    with pytest.raises(SD.GeraetFehler, match="kein Standarddrucker"):
        SD.drucker_waehlen([{"name": "A", "standard": False}], "")


def test_druck_argumente_grenzen(tmp_path):
    d = {"name": "HP LaserJet Buero"}
    txt = tmp_path / "a.txt"
    txt.write_bytes("Gr\u00fc\u00dfe".encode("cp1252"))
    args = SD._druck_argumente(txt, d, 2, True)
    assert args["art"] == "text" and args["kodierung"] == "cp1252" and args["nur_pruefen"] is True
    for kopien in (0, SD.MAX_KOPIEN + 1):
        with pytest.raises(SD.GeraetFehler, match="Kopien"):
            SD._druck_argumente(txt, d, kopien, False)
    for endung in (".exe", ".bat", ".ps1", ".lnk", ".html", ".vbs", ".doc", ".xls", ".docm"):
        with pytest.raises(SD.GeraetFehler, match="Dateiart"):
            SD._druck_argumente(tmp_path / f"x{endung}", d, 1, False)
    with pytest.raises(SD.GeraetFehler, match="Druckername"):
        SD._druck_argumente(txt, {"name": 'A" & calc "'}, 1, False)
    assert SD.druck_art(Path("x.PDF")) == "pdf" and SD.druck_art(Path("x.docx")) == "programm"


# ====================================================================== Werkzeug
def _ctx(tmp_path, antworten=None, mit_root=True):
    gefragt = []

    def bestaetigen(text, risk):
        gefragt.append((int(risk), text))
        return True if antworten is None else antworten.pop(0)

    ws = tmp_path / "arbeit"
    ws.mkdir(exist_ok=True)
    pm = PermissionManager(PermissionSettings(), workspace_root=ws, confirm_fn=bestaetigen)
    root = tmp_path / "nova"
    root.mkdir(exist_ok=True)
    ctx = ToolContext(permissions=pm, extra={"app_root": root} if mit_root else {})
    return ctx, gefragt, ws, root


def test_werkzeug_registriert():
    reg = ToolRegistry()
    register(reg)
    t = reg.get("scanner_drucker")
    assert t is not None and t.liefert_fremdinhalt and "IMMER" in t.description


def test_werkzeug_listen(tmp_path, fake):
    ctx, gefragt, _ws, _root = _ctx(tmp_path)
    t = ScannerDruckerTool()
    out = t.run(ctx, "drucker_liste")
    assert "HP LaserJet Buero [Standard, Netzwerk]" in out and "offline" in out and "virtuell" in out
    assert "Canon LiDE 400 (Canon)" in t.run(ctx, "scanner_liste")
    fake.scanner = []
    assert "keinen Scanner" in t.run(ctx, "scanner_liste")
    assert gefragt == []                                  # nur lesen: keine Rueckfrage


def test_werkzeug_scannen_ohne_scanner_ehrlich(tmp_path, fake):
    fake.scanner = []
    ctx, gefragt, ws, _root = _ctx(tmp_path)
    out = ScannerDruckerTool().run(ctx, "scannen")
    assert "keinen Scanner" in out and gefragt == [] and "scannen" not in fake.namen()
    assert not (ws / "Scans").exists()


def test_werkzeug_scannen_als_beleg(tmp_path, fake):
    ctx, gefragt, ws, root = _ctx(tmp_path)
    out = ScannerDruckerTool().run(ctx, "scannen", name="Spende Unicef", format="pdf", als_beleg=True)
    assert gefragt and gefragt[0][0] == int(Risk.MODERATE) and "Canon LiDE 400" in gefragt[0][1]
    pdfs = list((ws / "Scans").glob("*.pdf"))
    assert len(pdfs) == 1 and pdfs[0].name.startswith("Spende_Unicef_")
    assert (ws / "Scans" / (pdfs[0].stem + ".txt")).exists()
    assert "Als Beleg eingetragen" in out and "Spenden" in out
    belege = ST.belege(root)
    assert len(belege) == 1 and belege[0]["quelle"] == "scan" and belege[0]["kategorie"] == "spenden"
    out2 = ScannerDruckerTool().run(ctx, "scannen", name="Spende Unicef", format="pdf", als_beleg=True)
    assert "gab es schon" in out2 and len(ST.belege(root)) == 1      # gleicher Inhalt: nichts doppelt


def test_werkzeug_scannen_abgelehnt_scannt_nicht(tmp_path, fake):
    ctx, _gefragt, ws, _root = _ctx(tmp_path, antworten=[False])
    with pytest.raises(PermissionError_):
        ScannerDruckerTool().run(ctx, "scannen")
    assert "scannen" not in fake.namen()
    assert not (ws / "Scans").exists()


def test_werkzeug_drucken_fragt_mit_allen_angaben(tmp_path, fake):
    ctx, gefragt, ws, _root = _ctx(tmp_path)
    (ws / "rechnung.pdf").write_bytes(b"%PDF-1.4 egal")
    out = ScannerDruckerTool().run(ctx, "drucken", datei="rechnung.pdf", kopien=2)
    assert len(gefragt) == 1
    risk, frage = gefragt[0]
    assert risk == int(Risk.MODERATE)
    assert "rechnung.pdf" in frage and "HP LaserJet Buero" in frage and "2 Kopie(n)" in frage and "6 Blatt" in frage
    assert fake.namen()[-2:] == ["drucken", "drucken"]
    assert fake.aufrufe[-2][1]["nur_pruefen"] is True and fake.aufrufe[-1][1]["nur_pruefen"] is False
    assert "Druckauftrag an 'HP LaserJet Buero'" in out


def test_werkzeug_drucken_abgelehnt_druckt_nicht(tmp_path, fake):
    ctx, _gefragt, ws, _root = _ctx(tmp_path, antworten=[False])
    (ws / "a.txt").write_text("Hallo", encoding="utf-8")
    with pytest.raises(PermissionError_):
        ScannerDruckerTool().run(ctx, "drucken", datei="a.txt", drucker="brother")
    wirklich = [a for s, a in fake.aufrufe if s == "drucken" and not a["nur_pruefen"]]
    assert wirklich == []


def test_werkzeug_drucken_hinweise_offline_und_virtuell(tmp_path, fake):
    ctx, gefragt, ws, _root = _ctx(tmp_path)
    (ws / "bild.png").write_bytes(b"\x89PNG")
    ScannerDruckerTool().run(ctx, "drucken", datei="bild.png", drucker="brother")
    ScannerDruckerTool().run(ctx, "drucken", datei="bild.png", drucker="Microsoft Print to PDF")
    assert "offline" in gefragt[0][1] and "virtueller Drucker" in gefragt[1][1]


def test_werkzeug_drucken_grenzen_ohne_powershell(tmp_path, fake):
    ctx, gefragt, ws, _root = _ctx(tmp_path)
    (ws / "a.txt").write_text("x", encoding="utf-8")
    (ws / "boese.bat").write_text("echo", encoding="utf-8")
    t = ScannerDruckerTool()
    assert "1 bis 20" in t.run(ctx, "drucken", datei="a.txt", kopien=21)
    assert "1 bis 20" in t.run(ctx, "drucken", datei="a.txt", kopien=0)
    assert "Dateiart" in t.run(ctx, "drucken", datei="boese.bat")
    assert "datei fehlt" in t.run(ctx, "drucken")
    assert fake.aufrufe == [] and gefragt == []
    draussen = tmp_path / "draussen.txt"
    draussen.write_text("x", encoding="utf-8")
    with pytest.raises(PermissionError_):
        t.run(ctx, "drucken", datei=str(draussen))


def test_werkzeug_drucken_im_afk_gesperrt(tmp_path, fake):
    ctx, gefragt, ws, _root = _ctx(tmp_path)
    (ws / "a.txt").write_text("x", encoding="utf-8")
    ctx.permissions.begin_away()
    try:
        with pytest.raises(PermissionError_):
            ScannerDruckerTool().run(ctx, "drucken", datei="a.txt")
    finally:
        ctx.permissions.end_away()
    assert gefragt == [] and not [a for s, a in fake.aufrufe if s == "drucken" and not a["nur_pruefen"]]


def test_werkzeug_text_lesen(tmp_path, fake):
    ctx, _gefragt, ws, _root = _ctx(tmp_path)
    (ws / "foto.jpg").write_bytes(b"\xff\xd8")
    out = ScannerDruckerTool().run(ctx, "text_lesen", datei="foto.jpg")
    assert "UNICEF" in out and fake.namen() == ["texterkennung"]
    (ws / "notiz.docx").write_bytes(b"PK")
    assert "Fotos/Scans" in ScannerDruckerTool().run(ctx, "text_lesen", datei="notiz.docx")


def test_quelltexte_sind_ascii():
    wurzel = Path(__file__).resolve().parent.parent
    for rel in ("assistant/scanner_drucker.py", "assistant/tools/scanner_drucker_tool.py",
                "tests/test_scanner_drucker.py"):
        assert all(b < 128 for b in (wurzel / rel).read_bytes()), rel
