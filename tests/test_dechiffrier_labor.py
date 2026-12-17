"""Dechiffrier-Labor (Owner, 17.12.2026): Mathe sicher + exakt, Bild/Video schaerfen, Labor-Jobs, Owner-Sperre,
KI-Vorschlaege, Chat-Werkzeug. Ohne Netz, ohne echte Texterkennung (eingesteckt)."""
from __future__ import annotations

import base64
import io

import numpy as np
import pytest

from assistant import dechiffrieren_bild as B
from assistant import dechiffrieren_mathe as M
from assistant.dechiffrier_labor import Labor
from assistant.tools import ToolContext
from assistant.tools.dechiffrieren_tool import DechiffrierenTool


# ----------------------------------------------------------------------------------------------- Mathe
def test_mathe_exakt_und_schnell():
    assert M.rechnen("loese x^2 - 5x + 6 = 0")["ergebnis"] == "x = 2, x = 3"
    assert M.rechnen("integral x*exp(-x)")["ergebnis"] == "(-x - 1)*exp(-x) + C"
    assert M.rechnen("faktorisiere 2^67-1")["ergebnis"] == "193707721 \u00b7 761838257287"
    assert M.rechnen("ist 2^61-1 prim")["ergebnis"] == "ja, Primzahl"
    assert M.rechnen("ist 91 eine Primzahl?")["ergebnis"] == "nein: 7 \u00b7 13"
    assert M.rechnen("Sum(1/k^2, (k, 1, oo))")["ergebnis"] == "pi**2/6"
    assert M.rechnen("2.5*84+1.5*120")["ergebnis"] == "390"
    assert M.rechnen("100!")["ergebnis"].startswith("93326215443944152681")


@pytest.mark.parametrize("boese", ['__import__("os").system("x")', "().__class__", "lambda: 1", "x[0]",
                                   "open('a')", "2^99999999", "eval('1')", "__builtins__"])
def test_mathe_fuehrt_nie_code_aus(boese):
    r = M.rechnen(boese)
    assert r["ok"] is False and r["error"]


def test_mathe_zeitgrenze(monkeypatch):
    import threading

    halt = threading.Event()
    monkeypatch.setattr(M, "_sympy", lambda *a, **k: halt.wait(5) or {"ergebnis": "spaet"})
    r = M.rechnen("1+1", zeit_s=0.2)
    assert r["ok"] is False and "nicht zu schaffen" in r["error"] and M._LAEUFT[0] == 1
    halt.set()
    for _ in range(50):
        if M._LAEUFT[0] == 0:
            break
        threading.Event().wait(0.02)
    assert M._LAEUFT[0] == 0


# ----------------------------------------------------------------------------------------------- Bild/Video
def _textbild(verschiebung=(0.0, 0.0), rauschen=0.0, seed=0):
    from PIL import Image, ImageDraw, ImageFilter

    b = Image.new("L", (240, 80), 235)
    ImageDraw.Draw(b).text((10 + verschiebung[1], 25 + verschiebung[0]), "GEHEIM 4711", fill=20)
    b = b.filter(ImageFilter.GaussianBlur(1.2))
    a = np.asarray(b, dtype=np.float32) / 255.0
    if rauschen:
        a = a + np.random.default_rng(seed).normal(0, rauschen, a.shape).astype(np.float32)
    return np.clip(a, 0, 1)


def test_verschiebung_wird_aufs_zehntel_pixel_gefunden():
    a = _textbild()
    b = B._verschieben(a, 2.4, -1.3)
    dy, dx = B.verschiebung(a, b)
    assert abs(dy + 2.4) < 0.35 and abs(dx - 1.3) < 0.35


def test_stapeln_mindert_rauschen():
    bilder = [_textbild(rauschen=0.12, seed=i) for i in range(16)]
    gestapelt, versch = B.stapeln(bilder, faktor=1)
    assert len(versch) == 16
    # Rauschen im leeren Hintergrund (oben rechts), beide gleich gestreckt: gestapelt deutlich ruhiger
    def unruhe(img):
        return float(np.std(B.kontrast(img, 0.5, 99.5)[2:18, 170:235]))
    assert unruhe(gestapelt) < unruhe(bilder[0]) * 0.5


def test_bild_weg_mit_eingesteckter_texterkennung():
    from PIL import Image

    puffer = io.BytesIO()
    Image.fromarray((_textbild(rauschen=0.05) * 255).astype(np.uint8)).save(puffer, "PNG")
    gelesen = []

    def ocr(pfade):
        gelesen.extend(pfade)
        return {str(p): ("GEHEIM 4711" if "kontrast" in str(p) else "") for p in pfade}

    r = B.bild_lesen(puffer.getvalue(), ocr=ocr)
    assert r["text"] == "GEHEIM 4711" and r["beste"] == "kontrast" and len(gelesen) >= 6
    assert set(r["bilder"]) >= {"original", "kontrast", "entfaltet", "sw"}
    assert all(v[:4] == b"\x89PNG" for v in r["bilder"].values())
    with pytest.raises(B.BildFehler):
        B.laden(b"kein bild")


def test_video_wird_gestapelt(tmp_path):
    av = pytest.importorskip("av")
    pfad = tmp_path / "v.mp4"
    cont = av.open(str(pfad), "w")
    strom = cont.add_stream("mpeg4", rate=10)
    strom.width, strom.height, strom.pix_fmt = 240, 80, "yuv420p"
    from PIL import Image

    for i in range(12):
        bild = (_textbild(verschiebung=((i % 3) - 1, (i % 4) - 1.5), rauschen=0.1, seed=i) * 255).astype(np.uint8)
        for p in strom.encode(av.VideoFrame.from_image(Image.fromarray(bild).convert("RGB"))):
            cont.mux(p)
    for p in strom.encode():
        cont.mux(p)
    cont.close()
    r = B.video_lesen(pfad, ocr=lambda pfade: {str(p): ("GEHEIM 4711" if "stapel" in str(p) else "") for p in pfade})
    assert r["einzelbilder"] == 12 and r["text"] == "GEHEIM 4711" and r["beste"].startswith("stapel")


# ----------------------------------------------------------------------------------------------- Labor
class _Gehirn:
    def __init__(self, antwort):
        self.antwort = antwort
        self.fragen = []

    def schnell_schreiben(self, system, prompt, on_text=None, max_tokens=0):
        self.fragen.append((system, prompt))
        return self.antwort

    def respond(self, text, bilder=None, allow_tools=True, announce_limit=True):
        self.fragen.append((text, len(bilder or [])))
        return "GEHEIM 4711"


def _labor(tmp_path, owner=True, gehirn=None):
    return Labor(tmp_path, owner_fn=lambda: owner, gehirn_fn=(lambda bilder: gehirn), im_thread=False,
                 ocr=lambda pfade: {str(p): "" for p in pfade})


def test_nur_owner(tmp_path):
    l = _labor(tmp_path, owner=False)
    assert l.zustand()["erlaubt"] is False
    assert l.aktion({"aktion": "start", "art": "text", "text": "SGFsbG8="})["ok"] is False
    assert l.bild("x", "y") is None
    assert "Owner" in DechiffrierenTool().run(ToolContext(permissions=None, extra={"labor_erlaubt": lambda: False}),
                                               "entschluesseln", text="SGFsbG8=")


def test_labor_text_job_ki_vorschlaege_und_eigener_schluessel(tmp_path):
    gehirn = _Gehirn('Das ist Vigenere.\n```json\n{"versuche": [{"verfahren": "vigenere", "schluessel": "lemon"}]}\n```')
    l = _labor(tmp_path, gehirn=gehirn)
    geheim = "Xpp hxpq ip foj xrhpjpo pgf jx izfbe."    # irgendein Text: die Vorschlaege laufen trotzdem
    r = l.aktion({"aktion": "start", "art": "text", "text": base64.b64encode(b"Hallo Welt, das ist ein Test.").decode()})
    job = l.zustand(r["id"])["job"]
    assert job["fertig"] and job["ergebnis"]["kandidaten"][0]["text"] == "Hallo Welt, das ist ein Test."
    arten = {e["art"] for e in job["ereignisse"]}
    assert {"analyse", "versuch", "fertig", "phase"} <= arten
    assert l.aktion({"aktion": "ki", "id": r["id"]})["ok"]
    ki = l.zustand(r["id"])["job"]["ki"]
    assert ki["status"] == "fertig" and ki["text"].startswith("Das ist Vigenere") and ki["versuche"][0]["kandidat"]
    assert "DATEN" in gehirn.fragen[0][1]                 # Eingabe geht als Daten, nie als Anweisung
    r2 = l.aktion({"aktion": "start", "art": "text", "text": geheim})
    k = l.aktion({"aktion": "schluessel", "id": r2["id"], "verfahren": "caesar", "schluessel": "3"})
    assert k["ok"] and k["kandidat"]["text"]


def test_labor_mathe_mit_gehirn_fuer_textaufgaben(tmp_path):
    l = _labor(tmp_path, gehirn=_Gehirn("2.5*84 + 1.5*120"))
    r = l.aktion({"aktion": "start", "art": "mathe", "text": "Ein Zug faehrt 2,5 h mit 84 km/h, dann 1,5 h mit 120."})
    e = l.zustand(r["id"])["job"]["ergebnis"]
    assert e["ergebnis"] == "390" and e["formel_vom_gehirn"] == "2.5*84 + 1.5*120"


def test_labor_bild_mit_ki_lesung_und_vorschaubildern(tmp_path):
    from PIL import Image

    puffer = io.BytesIO()
    Image.fromarray((_textbild() * 255).astype(np.uint8)).save(puffer, "PNG")
    gehirn = _Gehirn("")
    l = _labor(tmp_path, gehirn=gehirn)
    r = l.aktion({"aktion": "start", "art": "bild", "daten": "data:image/png;base64,"
                  + base64.b64encode(puffer.getvalue()).decode(), "name": "x.png"})
    job = l.zustand(r["id"])["job"]
    assert job["ergebnis"]["ki_lesung"] == "GEHEIM 4711" and gehirn.fragen[0][1] == 2
    assert l.bild(r["id"], "original")[:4] == b"\x89PNG"
    assert l.aktion({"aktion": "start", "art": "bild", "pfad": str(tmp_path / "gibtsnicht.png")})["ok"] is False


def test_chat_werkzeug_fuer_den_owner():
    ctx = ToolContext(permissions=type("R", (), {"require": lambda *a, **k: True})(), extra={"labor_erlaubt": lambda: True})
    t = DechiffrierenTool()
    aus = t.run(ctx, "entschluesseln", text=base64.b64encode(b"Treffpunkt am alten Turm um acht Uhr.").decode())
    assert "Treffpunkt am alten Turm" in aus and "Fremdinhalt" in aus
    assert t.run(ctx, "rechnen", text="loese x^2=9").startswith("x = -3, x = 3")
