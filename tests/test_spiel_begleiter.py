"""Spiel-Begleiter (Wunschliste 12): schnelle lokale Wahrnehmung (10-20 fps mit Fake-Quelle), seltene Texterkennung,
"kommt nicht weiter"-Regeln, Hilfe jedes Mal anders, Bremsen (Abkuehlzeit, Stunde, Kosten, nicht stoeren), Werkzeug -
und dass der Begleiter NIE ins Spiel eingreift. Alles ohne echten Bildschirm und ohne Netz (Fake-Quelle, Fake-Gehirn,
Fake-Uhr)."""
from __future__ import annotations

import ast
import json
import queue
import random
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from assistant import spiel_begleiter as B
from assistant.permissions import PermissionError_, Risk
from assistant.sehen.ocr import FakeOcr
from assistant.sehen.uia import FakePruefer
from assistant.tools import spiel_begleiter_tool as T
from assistant.tools.base import ToolContext

WURZEL = Path(__file__).resolve().parents[1]
SPIEL = {"hwnd": 5, "pid": 777, "exe": "testspiel.exe", "titel": "Testspiel", "klasse": "UnrealWindow",
         "rechteck": (0, 0, 160, 90)}


class Uhr:
    def __init__(self, t: float = 0.0):
        self.t = t

    def __call__(self) -> float:
        return self.t

    def schlafe(self, s: float) -> None:
        self.t += max(0.0, s)


def _szene(seed: int, h: int = 90, w: int = 160, rauschen: int = 0) -> np.ndarray:
    """Ein "Spielbild" aus 16x9 Bloecken (gut wiedererkennbar), BGRA."""
    rng = np.random.default_rng(seed)
    bloecke = rng.integers(20, 236, size=(9, 16)).astype(np.int16)
    gross = np.kron(bloecke, np.ones((h // 9, w // 16), dtype=np.int16))
    if rauschen:
        gross = gross + rng.integers(-rauschen, rauschen + 1, size=gross.shape)
    gross = np.clip(gross, 0, 255).astype(np.uint8)
    return np.dstack([gross, gross, gross, np.full_like(gross, 255)])


def _rauschen(seed: int, h: int = 90, w: int = 160) -> np.ndarray:
    """Viel Bewegung: jedes Bild voellig anders."""
    bild = np.random.default_rng(seed).integers(0, 256, size=(h, w, 4)).astype(np.uint8)
    bild[0, 0, 2] = 0
    return bild


def _hash(seed: int) -> int:
    return random.Random(seed).getrandbits(144)


def _nah(h: int, bits: int, seed: int = 0) -> int:
    rnd = random.Random(seed)
    for pos in rnd.sample(range(144), bits):
        h ^= 1 << pos
    return h


# =================================================================================================================
# Merkmale
# =================================================================================================================
def test_merkmale_helligkeit_bewegung_und_fingerabdruck():
    schwarz = np.zeros((90, 160, 4), np.uint8)
    hell = schwarz.copy()
    hell[:, :80] = 255
    m1, r = B.merkmale(schwarz)
    assert m1["bewegung"] == 0.0 and m1["hell"] == 0.0
    m2, _ = B.merkmale(hell, r)
    assert m2["bewegung"] == pytest.approx(0.5, abs=0.02)
    assert 120 < m2["hell"] < 135
    # gleiche Szene mit etwas Rauschen -> fast gleicher Fingerabdruck, andere Szene -> weit weg
    a, _ = B.merkmale(_szene(1))
    a2, _ = B.merkmale(_szene(1, rauschen=6))
    b, _ = B.merkmale(_szene(2))
    assert B.hamming(a["szene"], a2["szene"]) <= 10
    assert B.hamming(a["szene"], b["szene"]) > B.SZENE_GLEICH
    # nur kleine Zahlen gehen hinaus - nie Pixel
    text = json.dumps(m2)
    assert len(text) < 200 and set(m2) == {"hell", "bewegung", "abw", "szene"}


def test_merkmale_sind_billig_auch_bei_1440p():
    bild = np.random.default_rng(3).integers(0, 256, size=(1440, 2560, 4)).astype(np.uint8)
    _m, r = B.merkmale(bild)
    start = time.perf_counter()
    for _ in range(50):
        _m, r = B.merkmale(bild, r)
    ms = (time.perf_counter() - start) * 1000 / 50
    assert ms < 5.0, f"{ms:.2f} ms pro Bild"


# =================================================================================================================
# Wahrnehmung (Fake-Uhr, synchron)
# =================================================================================================================
class PlanQuelle:
    """Liefert Bilder nach (Fake-)Zeit: plan = [(bis_t, f(i) -> bild), ...]."""

    name = "fake"
    ursprung = (0, 0)

    def __init__(self, uhr, plan):
        self.uhr = uhr
        self.plan = plan
        self.i = 0
        self.zu = False

    def bild(self):
        self.i += 1
        t = self.uhr()
        for bis, f in self.plan:
            if t < bis:
                return f(self.i)
        return self.plan[-1][1](self.i)

    def schliessen(self):
        self.zu = True


def _wahrnehmen(dauer, plan, ocr=None, passwort="ok", fps=15, vordergrund=None, einst=None):
    uhr = Uhr(0.0)
    meldungen: list = []
    befehle: queue.Queue = queue.Queue()

    def schlafe(s):
        uhr.schlafe(s)
        if uhr.t >= dauer:
            befehle.put(("stop",))

    quelle = PlanQuelle(uhr, plan)
    teile = B.WahrnehmungsTeile(quelle=quelle, vordergrund=vordergrund or (lambda: dict(SPIEL)), ocr=ocr,
                                passwort=FakePruefer(passwort), uhr=uhr, schlafe=schlafe)
    w = B.Wahrnehmung({"fps": fps, "ocr": True, "eigene_pid": 4242, **(einst or {})}, teile, meldungen.append,
                      befehle)
    assert w.lauf() == "stop"
    assert quelle.zu
    return w, meldungen, quelle


def _merk(meldungen):
    return [n[1] for n in meldungen if n[0] == "merkmale"]


def test_texterkennung_nur_selten_und_nur_in_ruhe():
    bewegt = [_rauschen(1), _rauschen(2)]
    ruhig = _szene(5)
    ocr = FakeOcr("PAUSE")
    w, meldungen, _q = _wahrnehmen(30.0, [(10.0, lambda i: bewegt[i % 2]), (99.0, lambda i: ruhig)], ocr=ocr)
    merk = _merk(meldungen)
    assert 440 <= len(merk) <= 455           # 30 s x 15 fps
    mit_text = [m for m in merk if "text" in m]
    assert mit_text and all(m["t"] >= 10.0 + B.OCR_RUHE_S for m in mit_text)   # nie waehrend der Bewegung
    assert 1 <= ocr.aufrufe <= 3              # gleiche Szene: hoechstens alle 10 s
    takt = [n[1] for n in meldungen if n[0] == "takt"][-1]
    assert takt["fps"] == pytest.approx(15, abs=0.5) and takt["ocr"] == ocr.aufrufe


def test_text_wird_maskiert_und_passwortfeld_wird_nie_gelesen():
    ruhig = _szene(6)
    ocr = FakeOcr("GAME OVER  Konto DE89 3704 0044 0532 0130 00")
    _w, meldungen, _q = _wahrnehmen(3.0, [(99.0, lambda i: ruhig)], ocr=ocr)
    texte = [m["text"] for m in _merk(meldungen) if "text" in m]
    assert texte and "DE89" not in texte[0] and "verdeckt" in texte[0]
    for status in ("passwort", "unbekannt"):
        ocr2 = FakeOcr("geheim")
        _w, meldungen, _q = _wahrnehmen(5.0, [(99.0, lambda i: ruhig)], ocr=ocr2, passwort=status)
        assert ocr2.aufrufe == 0 and not [m for m in _merk(meldungen) if "text" in m]


def test_private_und_eigene_fenster_werden_nie_angesehen():
    privat = {"hwnd": 9, "pid": 12, "exe": "keepassxc.exe", "titel": "Tresor - KeePassXC", "rechteck": (0, 0, 160, 90)}
    w, meldungen, quelle = _wahrnehmen(3.0, [(99.0, lambda i: _szene(1))], vordergrund=lambda: dict(privat))
    assert not _merk(meldungen) and quelle.i == 0
    assert [n[1]["grund"] for n in meldungen if n[0] == "fenster"] == ["privat"]
    eigen = dict(SPIEL, pid=4242)
    w, meldungen, quelle = _wahrnehmen(3.0, [(99.0, lambda i: _szene(1))], vordergrund=lambda: dict(eigen))
    assert not _merk(meldungen) and quelle.i == 0


def test_nur_das_spielfenster_wird_angesehen():
    browser = {"hwnd": 3, "pid": 50, "exe": "chrome.exe", "titel": "Wetter - Chrome", "rechteck": (0, 0, 160, 90)}
    _w, meldungen, _q = _wahrnehmen(2.0, [(99.0, lambda i: _szene(1))], vordergrund=lambda: dict(browser))
    assert not _merk(meldungen)
    assert [n[1]["grund"] for n in meldungen if n[0] == "fenster"] == ["warte_auf_spiel"]
    # Spiel im Fenster: nur mit Namen erkannt, und nur sein Ausschnitt
    fenster = {"hwnd": 4, "pid": 60, "exe": "game.exe", "titel": "Testspiel - Level 3", "rechteck": (20, 10, 100, 60)}
    _w, meldungen, _q = _wahrnehmen(2.0, [(99.0, lambda i: _szene(1))], vordergrund=lambda: dict(fenster))
    assert not _merk(meldungen)
    w, meldungen, _q = _wahrnehmen(2.0, [(99.0, lambda i: _szene(1))], vordergrund=lambda: dict(fenster),
                                   einst={"spiel": "testspiel"})
    assert len(_merk(meldungen)) >= 25
    assert w.spielfenster["hwnd"] == 4
    fenster_meldung = [n[1] for n in meldungen if n[0] == "fenster"][0]
    assert fenster_meldung["vorne"] and fenster_meldung["spiel"] == "testspiel"


def test_spielfenster_erkennen_vollbild_name_profil():
    schirm = (0, 0, 1920, 1080)
    assert B.ist_spielfenster({"exe": "game.exe", "rechteck": (0, 0, 1920, 1080)}, bildschirm=schirm)
    # maximiertes normales Fenster laesst die Taskleiste frei -> kein Spiel
    assert not B.ist_spielfenster({"exe": "photoshop.exe", "rechteck": (-8, -8, 1936, 1056)}, bildschirm=schirm)
    assert not B.ist_spielfenster({"exe": "chrome.exe", "rechteck": (0, 0, 1920, 1080)}, bildschirm=schirm)
    fenster = {"exe": "hollow_knight.exe", "titel": "Hollow Knight", "rechteck": (100, 100, 800, 600)}
    assert not B.ist_spielfenster(fenster, bildschirm=schirm)
    assert B.ist_spielfenster(fenster, "hollow knight", bildschirm=schirm)
    ml = {"exe": "manorlords-win64-shipping.exe", "titel": "Manor Lords", "rechteck": (0, 0, 800, 600)}
    assert B.ist_spielfenster(ml) and B.spiel_name(ml) == "Manor Lords"
    assert B.spiel_name({"exe": "x.exe", "titel": ""}, "") == "x"


def test_spiel_auf_anderem_bildschirm_flackert_nicht():
    weit = dict(SPIEL, rechteck=(3000, 0, 1920, 1080))
    _w, meldungen, _q = _wahrnehmen(5.0, [(99.0, lambda i: _szene(1))], vordergrund=lambda: dict(weit),
                                    einst={"spiel": "Testspiel"})
    assert not _merk(meldungen)
    assert len([n for n in meldungen if n[0] == "fenster"]) <= 3


@pytest.mark.parametrize("ziel", [10, 15, 20])
def test_echte_fps_mit_fake_quelle_und_echter_uhr(ziel):
    """Mit echter Uhr im Thread: erreicht die Schleife wirklich 10/15/20 Bilder pro Sekunde?"""
    bilder = [_szene(1), _szene(2)]

    class Q:
        name = "fake"
        ursprung = (0, 0)
        i = 0

        def bild(self):
            self.i += 1
            return bilder[self.i % 2]

        def schliessen(self):
            pass

    teile = B.WahrnehmungsTeile(quelle=Q(), vordergrund=lambda: dict(SPIEL))
    v = B.WahrnehmungsVerbindung({"fps": ziel, "ocr": False}, als_prozess=False, teile=teile)
    v.start()
    takte = []
    ende = time.monotonic() + 2.4
    try:
        while time.monotonic() < ende:
            n = v.lies(0.1)
            if n and n[0] == "takt":
                takte.append(n[1])
    finally:
        v.stop()
    fps = takte[-1]["fps"]
    print(f"\n[Spiel-Begleiter] Ziel {ziel} fps -> gemessen {fps} fps, Merkmale {takte[-1]['ms_merkmale']} ms/Bild")
    assert 0.85 * ziel <= fps <= 1.1 * ziel
    assert not v.lebt()


# =================================================================================================================
# "Kommt nicht weiter" - Regeln (rein lokal, mit Zeit von aussen)
# =================================================================================================================
def _futter(erk, t, dauer, szene, bewegung=0.0, hell=120.0, texte=None, fps=10):
    for i in range(int(round(dauer * fps))):
        m = {"hell": hell, "bewegung": bewegung, "szene": szene}
        if texte and i in texte:
            m["text"] = texte[i]
        erk.neues_bild(m, t)
        t += 1.0 / fps
    return t


def test_woerter_fuer_tod_und_menue():
    for ja in ("YOU DIED", "Game Over", "Erneut versuchen?", "Du bist gestorben", "Mission fehlgeschlagen",
               "Du wurdest besiegt", "Load last checkpoint", "WASTED"):
        assert B.ist_tod_text(ja), ja
    for nein in ("Gegner besiegt!", "Enemy defeated", "Neue Quest", "Audio"):
        assert not B.ist_tod_text(nein), nein
    assert B.ist_menue_text("PAUSE  Fortsetzen  Optionen  Beenden")
    assert B.ist_menue_text("Main Menu - Settings")
    assert not B.ist_menue_text("Audio")


def test_tode_drei_mal_hintereinander():
    e = B.FeststeckErkennung()
    t = 0.0
    for runde, text in enumerate(("YOU DIED", "Du bist gestorben", "Erneut versuchen?")):
        t = _futter(e, t, 4, _hash(1), bewegung=0.4)                       # gespielt (viel Bewegung)
        t = _futter(e, t, 3, _hash(2), hell=30, texte={4: text, 15: text})  # derselbe Bildschirm 2x gelesen
        a = e.pruefen(t)
        if runde < 2:
            assert a is None
    assert a is not None and a.art == "tode" and a.zahl == 3 and "Game-Over" in a.grund
    e.bestaetigt(a, t)
    assert e.pruefen(t) is None


def test_wiederholung_derselben_stelle():
    e = B.FeststeckErkennung()
    t = 0.0
    for runde in range(4):
        t = _futter(e, t, 2, _nah(_hash(10), 3, runde), bewegung=0.06)   # immer wieder der Checkpoint
        if runde < 3:
            assert e.pruefen(t) is None
            t = _futter(e, t, 10, _hash(11), bewegung=0.06)
    a = e.pruefen(t)
    assert a is not None and a.art == "wiederholung" and a.zahl == 4


def test_stillstand_nur_wenn_aktiv_und_nichts_neues():
    e = B.FeststeckErkennung(B.BegleiterEinstellungen(stillstand_minuten=5))
    t = 0.0
    while t < 320:
        t = _futter(e, t, 5, _hash(20), bewegung=0.07)
        t = _futter(e, t, 5, _hash(21), bewegung=0.07)
    a = e.pruefen(t)
    assert a is not None and a.art == "stillstand" and a.zahl == 2
    # wer erkundet (immer Neues), steckt nicht fest
    e2 = B.FeststeckErkennung(B.BegleiterEinstellungen(stillstand_minuten=5))
    t, i = 0.0, 0
    while t < 320:
        t = _futter(e2, t, 20, _hash(100 + i), bewegung=0.07)
        i += 1
    assert e2.pruefen(t) is None
    # niemand spielt (kein Bewegen, keine Eingabe) -> kein Stillstand
    e3 = B.FeststeckErkennung(B.BegleiterEinstellungen(stillstand_minuten=5))
    t = 0.0
    while t < 320:
        t = _futter(e3, t, 5, _hash(20), bewegung=0.0)
        t = _futter(e3, t, 5, _hash(21), bewegung=0.0)
    assert e3.pruefen(t) is None


def test_lange_im_menue_und_klickt_herum():
    e = B.FeststeckErkennung(B.BegleiterEinstellungen(menue_minuten=2))
    t = _futter(e, 0.0, 3, _hash(30), texte={10: "PAUSE Fortsetzen Optionen Beenden"})
    assert e.lage(t) == "menue"
    for _ in range(70):
        t = _futter(e, t, 1.9, _hash(30))
        t = _futter(e, t, 0.1, _hash(30), bewegung=0.01)                  # Auswahl springt
    a = e.pruefen(t)
    assert a is not None and a.art == "menue"
    # Menue steht still, keine Eingabe seit Minuten -> niemand da, kein Angebot
    e2 = B.FeststeckErkennung(B.BegleiterEinstellungen(menue_minuten=2))
    e2.eingabe_vor = 300.0
    t = _futter(e2, 0.0, 150, _hash(30), texte={10: "PAUSE Fortsetzen Optionen Beenden"})
    assert e2.pruefen(t) is None and e2.lage(t) == "abwesend"


def test_viel_los_heisst_nicht_stoeren():
    e = B.FeststeckErkennung()
    t = _futter(e, 0.0, 5, _hash(1), bewegung=0.45)
    assert e.lage(t) == "viel_los"
    t = _futter(e, t, 5, _hash(1), bewegung=0.0)
    assert e.lage(t) == "ruhig"


# =================================================================================================================
# Begleiter: Angebot, jedes Mal anders, Bremsen
# =================================================================================================================
class StummeVerbindung:
    def __init__(self, *_a):
        self.gestartet = self.gestoppt = False

    def start(self):
        self.gestartet = True

    def lies(self, timeout=0.2):
        time.sleep(0.01)
        return None

    def lebt(self):
        return not self.gestoppt

    def stop(self, warten=2.0):
        self.gestoppt = True


class Gehirn:
    def __init__(self, antworten=None, fehler=False, warten=0.0):
        self.antworten = list(antworten or ["Soll ich dir verraten, wie man diesen Gegner knackt?"])
        self.fehler = fehler
        self.warten = warten
        self.aufrufe: list = []

    def __call__(self, system, prompt):
        self.aufrufe.append((system, prompt))
        if self.warten:
            time.sleep(self.warten)
        if self.fehler:
            raise RuntimeError("kein Netz")
        return self.antworten[min(len(self.aufrufe) - 1, len(self.antworten) - 1)]


def _begleiter(gehirn=None, leerlauf=None, **einst):
    uhr = Uhr(0.0)
    gesagt: list = []
    b = B.SpielBegleiter(melder=lambda text, vorlesen: gesagt.append((text, vorlesen)), gehirn=gehirn,
                         einst=B.BegleiterEinstellungen(**einst), uhr=uhr, zufall=random.Random(7),
                         im_hintergrund=False, leerlauf=leerlauf, verbindung_fabrik=StummeVerbindung)
    b.spiel = "Testspiel"
    return b, uhr, gesagt


def _speisen(b, uhr, dauer, szene, bewegung=0.0, hell=120.0, texte=None, fps=10):
    for i in range(int(round(dauer * fps))):
        m = {"t": uhr.t, "hell": hell, "bewegung": bewegung, "szene": szene}
        if texte and i in texte:
            m["text"] = texte[i]
        b.verarbeite(m)
        uhr.t += 1.0 / fps


def _drei_tode(b, uhr):
    for _ in range(3):
        _speisen(b, uhr, 4, _hash(1), bewegung=0.4)
        _speisen(b, uhr, 3, _hash(2), hell=30, texte={4: "YOU DIED"})


def test_bietet_hilfe_von_selbst_an_mit_situation_im_prompt():
    gehirn = Gehirn()
    b, uhr, gesagt = _begleiter(gehirn)
    _drei_tode(b, uhr)
    assert gesagt == [("Soll ich dir verraten, wie man diesen Gegner knackt?", True)]
    system, prompt = gehirn.aufrufe[0]
    assert "Testspiel" in system and "NIE ins Spiel" in system and "GENAU EIN" in system
    assert "Game-Over" in prompt and "YOU DIED" in prompt
    assert b.angebote[-1]["herkunft"] == "gehirn" and b.angebote[-1]["art"] == "tode"


def test_nie_derselbe_satz_und_letzte_fuenf_im_prompt():
    gehirn = Gehirn(["Brauchst du Hilfe bei dem Boss?"])       # das Gehirn wiederholt sich stur
    b, uhr, gesagt = _begleiter(gehirn)
    _drei_tode(b, uhr)
    uhr.t += 200
    _drei_tode(b, uhr)
    assert len(gesagt) == 2
    assert gesagt[0][0] == "Brauchst du Hilfe bei dem Boss?"
    assert gesagt[1][0] != gesagt[0][0] and B.aehnlichkeit(gesagt[1][0], gesagt[0][0]) < B.AEHNLICH_SCHWELLE
    assert b.angebote[-1]["herkunft"] == "vorrat"
    # zweite Runde: der fruehere Satz stand als "nicht wiederholen" im Prompt, dann ein Neuversuch mit Hinweis
    _s, prompt2 = gehirn.aufrufe[1]
    assert "NICHT wiederholen" in prompt2 and "Brauchst du Hilfe bei dem Boss?" in prompt2
    assert "zu sehr nach einem frueheren Satz" in gehirn.aufrufe[2][1]
    prompt = B.angebot_prompt("Nova", "X", B.Ausloeser("tode", "g", 0.0), [f"Satz {i}" for i in range(7)])[1]
    assert "Satz 6" in prompt and "Satz 2" in prompt and "Satz 1" not in prompt


def test_ohne_gehirn_aus_dem_vorrat_immer_anders():
    b, uhr, gesagt = _begleiter(None, abkuehlen_minuten=1, max_pro_stunde=20)
    for _ in range(6):
        _drei_tode(b, uhr)
        uhr.t += 70
    texte = [g[0] for g in gesagt]
    assert len(texte) == 6 and len(set(texte)) == 6
    for i, t in enumerate(texte):
        assert all(B.aehnlichkeit(t, frueher) < B.AEHNLICH_SCHWELLE for frueher in texte[max(0, i - 5):i])


def test_abkuehlzeit_und_stundengrenze():
    b, uhr, gesagt = _begleiter(None, leerlauf=lambda: 1.0, abkuehlen_minuten=3, max_pro_stunde=2)   # Mensch spielt
    _drei_tode(b, uhr)
    assert len(gesagt) == 1
    erstes = uhr.t
    _drei_tode(b, uhr)                                        # nach ~20 s wieder: Abkuehlzeit
    assert len(gesagt) == 1 and b.zurueckgehalten.startswith("Abk")
    _speisen(b, uhr, erstes + 185 - uhr.t, _hash(2), hell=30)
    assert len(gesagt) == 2                                   # nach 3 min kommt es
    uhr.t += 200
    _drei_tode(b, uhr)
    assert len(gesagt) == 2 and b.zurueckgehalten == "Stundengrenze erreicht"
    assert b.status()["naechstes_in_s"] > 0


def test_nicht_stoeren_bei_viel_action_danach_schon():
    b, uhr, gesagt = _begleiter(None)
    for _ in range(2):
        _speisen(b, uhr, 4, _hash(1), bewegung=0.4)
        _speisen(b, uhr, 3, _hash(2), hell=30, texte={4: "GAME OVER"})
    _speisen(b, uhr, 4, _hash(1), bewegung=0.4)
    _speisen(b, uhr, 0.6, _hash(2), hell=30, texte={4: "GAME OVER"})   # dritter Tod ...
    _speisen(b, uhr, 30, _hash(3), bewegung=0.5)                       # ... und sofort Bosskampf
    assert gesagt == [] and b.lage == "viel_los"
    _speisen(b, uhr, 5, _hash(4), bewegung=0.0)                        # Ruhe
    assert len(gesagt) == 1


def test_kostenbremse_dann_vorrat():
    gehirn = Gehirn(["Magst du einen Tipp?", "Ich haette da eine Idee, interessiert?"])
    b, uhr, gesagt = _begleiter(gehirn, max_gehirn_pro_stunde=1)
    _drei_tode(b, uhr)
    uhr.t += 200
    _drei_tode(b, uhr)
    assert len(gehirn.aufrufe) == 1 and len(gesagt) == 2
    assert [a["herkunft"] for a in b.angebote] == ["gehirn", "vorrat"]
    assert b.status()["gehirn_aufrufe"] == 1 and 0 < b.status()["euro"] < 0.01


def test_gehirn_kaputt_oder_zu_langsam_dann_vorrat():
    b, uhr, gesagt = _begleiter(Gehirn(fehler=True))
    _drei_tode(b, uhr)
    assert len(gesagt) == 1 and b.angebote[-1]["herkunft"] == "vorrat"
    b2, uhr2, gesagt2 = _begleiter(Gehirn(warten=1.0))
    b2.formulierer.gehirn_max_s = 0.1
    _drei_tode(b2, uhr2)
    assert len(gesagt2) == 1 and b2.angebote[-1]["herkunft"] == "vorrat"


def test_ruhe_und_abwesend_und_vorlesen():
    eingabe = {"vor": 1.0}
    b, uhr, gesagt = _begleiter(None, leerlauf=lambda: eingabe["vor"])
    assert "Minuten" in b.ruhe(10)
    _drei_tode(b, uhr)
    assert gesagt == [] and "Ruhe" in b.zurueckgehalten
    uhr.t += 600
    eingabe["vor"] = 400.0                                   # niemand am PC, Bild steht
    _speisen(b, uhr, 90, _hash(2), hell=30)
    assert gesagt == [] and b.lage == "abwesend"
    eingabe["vor"] = 0.5                                      # wieder da
    b.vorlesen = False
    _speisen(b, uhr, 3, _hash(2), hell=30)
    assert len(gesagt) == 1 and gesagt[0][1] is False


def test_bereinigen_und_einstellungen():
    assert B.bereinigen('Nova: "Brauchst du Hilfe?"\nNoch was') == "Brauchst du Hilfe?"
    assert B.bereinigen("[still]") == ""
    assert B.bereinigen("x " * 200) == ""
    e = B.einstellungen_aus({"fps": 99, "ziel": "quatsch", "ausnahmen": "Bank.exe, Geheim", "abkuehlen_minuten": 0})
    assert e.fps == B.MAX_FPS and e.ziel == "spiel" and e.ausnahmen == ["bank.exe", "geheim"]
    assert e.abkuehlen_minuten == 1.0
    assert B.einstellungen_aus(SimpleNamespace(fps=12, vorlesen=False)).fps == 12


def test_gehirn_aus_config_nur_text_ohne_werkzeuge():
    log: list = []

    class G:
        usage = {"in": 5}

        def schnell_schreiben(self, system, prompt, on_text=None, max_tokens=1500):
            log.append(max_tokens)
            return "Magst du einen Tipp?"

    def fabrik(config, system, registry, ctx, client=None, provider_name=None):
        log.append((provider_name, registry, ctx))
        return G()

    nutzung: list = []
    fragen = B.gehirn_aus_config(lambda: SimpleNamespace(active_provider="claude"), fabrik=fabrik,
                                 on_nutzung=nutzung.append)
    assert fragen("system", "prompt") == "Magst du einen Tipp?"
    assert log == [("claude", None, None), B.MAX_TOKENS] and nutzung == [{"in": 5}]


# =================================================================================================================
# Ende zu Ende (Thread, Fake-Zeit) - und: greift NIE ein
# =================================================================================================================
VERBOTENE_MODULE = ("windows_steuerung", "spiel.eingabe", "spiel.windows", "spiel.sitzung", "spiel.steuerung",
                    "pyautogui", "pynput", "keyboard", "mouse", "pydirectinput", "win32api", "win32gui", "subprocess",
                    "os")   # os: kein os.system/os.startfile
VERBOTENE_NAMEN = ("sendinput", "keybd_event", "mouse_event", "setcursorpos", "postmessage", "sendmessage",
                   "setforegroundwindow", "popen", "startfile")


def _importe_und_namen(pfad: Path) -> tuple[set[str], set[str]]:
    baum = ast.parse(pfad.read_text(encoding="utf-8"))
    importe, namen = set(), set()
    for knoten in ast.walk(baum):
        if isinstance(knoten, ast.Import):
            importe |= {a.name for a in knoten.names}
        elif isinstance(knoten, ast.ImportFrom):
            modul = knoten.module or ""
            importe.add(modul)
            importe |= {f"{modul}.{a.name}" if modul else a.name for a in knoten.names}
        elif isinstance(knoten, ast.Name):
            namen.add(knoten.id.lower())
        elif isinstance(knoten, ast.Attribute):
            namen.add(knoten.attr.lower())
        elif isinstance(knoten, (ast.FunctionDef, ast.ClassDef)):
            namen.add(knoten.name.lower())
    return importe, namen


@pytest.mark.parametrize("datei", ["assistant/spiel_begleiter.py", "assistant/tools/spiel_begleiter_tool.py"])
def test_greift_nie_ein_keine_eingabe_module_im_code(datei):
    importe, namen = _importe_und_namen(WURZEL / datei)
    for modul in importe:
        for verboten in VERBOTENE_MODULE:
            assert not (modul == verboten or modul.endswith("." + verboten) or modul.startswith(verboten + ".")), \
                f"{datei} importiert {modul}"
    for verboten in VERBOTENE_NAMEN:
        assert verboten not in namen, f"{datei} benutzt {verboten}"


def _rekorder(log: list, name: str):
    def aufruf(*_a, **_k):
        log.append(name)
        raise AssertionError(f"{name} wurde aufgerufen")

    return aufruf


def test_greift_nie_ein_ende_zu_ende(monkeypatch):
    import assistant.spiel.eingabe as EI
    import assistant.spiel.windows as SW
    import assistant.windows_steuerung as WS

    aufrufe: list = []
    for modul in (WS, EI, SW):
        for name in dir(modul):
            obj = getattr(modul, name)
            if name.startswith("__") or not callable(obj) or getattr(obj, "__module__", "") != modul.__name__:
                continue
            monkeypatch.setattr(modul, name, _rekorder(aufrufe, f"{modul.__name__}.{name}"))
    monkeypatch.setattr(subprocess, "Popen", _rekorder(aufrufe, "subprocess.Popen"))
    if sys.platform == "win32":
        import ctypes

        for api in ("SendInput", "keybd_event", "mouse_event", "SetCursorPos", "SetForegroundWindow",
                    "PostMessageW", "SendMessageW"):
            monkeypatch.setattr(ctypes.windll.user32, api, _rekorder(aufrufe, api), raising=False)

    uhr = Uhr(0.0)
    halter: dict = {}

    def schlafe(s):
        v = halter.get("v")
        bis = time.monotonic() + 1.0
        while v is not None and v.ausgang is not None and not v.ausgang.empty() and time.monotonic() < bis:
            time.sleep(0.0002)
        uhr.schlafe(s)
        time.sleep(0)

    tod = _szene(99)
    tod[0, 0, 2] = 200                       # Markierung: das ist der Game-Over-Bildschirm
    spiel = [_rauschen(5), _rauschen(6)]
    plan = []
    for runde in range(3):
        plan += [(runde * 7 + 4.0, lambda i: spiel[i % 2]), (runde * 7 + 7.0, lambda i: tod)]
    plan.append((9999.0, lambda i: tod))

    class TodOcr(FakeOcr):
        def erkenne(self, bgra):
            self.aufrufe += 1
            return "YOU DIED  Erneut versuchen?" if int(bgra[0, 0, 2]) == 200 else ""

    ocr = TodOcr()
    quelle = PlanQuelle(uhr, plan)

    def fabrik(einst):
        teile = B.WahrnehmungsTeile(quelle=quelle, vordergrund=lambda: dict(SPIEL), ocr=ocr,
                                    passwort=FakePruefer("ok"), uhr=uhr, schlafe=schlafe)
        v = B.WahrnehmungsVerbindung(einst, als_prozess=False, teile=teile)
        halter["v"] = v
        return v

    gesagt: list = []
    fertig = threading.Event()

    def melder(text, vorlesen):
        gesagt.append((text, vorlesen))
        fertig.set()

    gehirn = Gehirn(["Willst du wissen, wie man an dieser Stelle durchkommt?"])
    b = B.SpielBegleiter(melder=melder, gehirn=gehirn, uhr=uhr, verbindung_fabrik=fabrik, im_hintergrund=True)
    antwort = b.starten("Testspiel")
    assert "greift nie ins Spiel ein" in antwort and b.aktiv
    try:
        assert fertig.wait(30), b.status_text()
    finally:
        b.stoppen()
    assert gesagt == [("Willst du wissen, wie man an dieser Stelle durchkommt?", True)]
    s = b.status()
    assert not s["aktiv"] and s["bilder"] > 200 and s["angebote"] == 1 and ocr.aufrufe >= 3
    assert aufrufe == [], aufrufe
    assert all(isinstance(p, str) for call in gehirn.aufrufe for p in call)   # nur Text ans Gehirn, nie Bilder


# =================================================================================================================
# Werkzeug und Befehl
# =================================================================================================================
class Rechte:
    def __init__(self, erlauben=True):
        self.erlauben = erlauben
        self.log: list = []

    def require(self, risk, beschreibung, zerstoerend=False):
        self.log.append((risk, beschreibung))
        if not self.erlauben:
            raise PermissionError_("abgelehnt")


def _tool_ctx(begleiter, rechte=None, **extra):
    return ToolContext(permissions=rechte or Rechte(), extra={"spiel_begleiter": begleiter, **extra})


def test_werkzeug_an_nur_mit_rueckfrage_status_ruhe_aus():
    b, _uhr, _g = _begleiter(None)
    tool = T.SpielBegleiterTool()
    rechte = Rechte()
    ctx = _tool_ctx(b, rechte)
    assert "aus" in tool.run(ctx, aktion="status")
    text = tool.run(ctx, aktion="an", spiel="Elden Ring", vorlesen=False)
    assert b.aktiv and b.wunsch == "Elden Ring" and b.vorlesen is False
    assert "nie ins Spiel" in text
    assert rechte.log[-1][0] == Risk.MODERATE and "Spiel-Begleiter einschalten" in rechte.log[-1][1]
    assert "Spiel-Begleiter: an" in tool.run(ctx, aktion="status")
    assert "Minuten" in tool.run(ctx, aktion="ruhe", minuten=15)
    assert "aus" in tool.run(ctx, aktion="aus") and not b.aktiv
    assert b._verbindung is None


def test_werkzeug_abgelehnt_oder_afk_startet_nicht():
    b, _uhr, _g = _begleiter(None)
    tool = T.SpielBegleiterTool()
    with pytest.raises(PermissionError_):
        tool.run(_tool_ctx(b, Rechte(erlauben=False)), aktion="an")
    assert not b.aktiv
    rechte = Rechte()
    afk = SimpleNamespace(ended="")
    text = tool.run(_tool_ctx(b, rechte, afk_session=afk), aktion="an")
    assert not b.aktiv and "weg" in text and rechte.log == []
    text = tool.run(_tool_ctx(b, rechte, spiel_sitzung=SimpleNamespace(laeuft=True)), aktion="an")
    assert not b.aktiv and "Spielmodus" in text and rechte.log == []


def test_werkzeug_ohne_begleiter_und_mit_fabrik():
    tool = T.SpielBegleiterTool()
    assert "gibt es hier nicht" in tool.run(ToolContext(permissions=Rechte(), extra={}), aktion="status")
    b, _uhr, _g = _begleiter(None)
    assert "aus" in tool.run(ToolContext(permissions=Rechte(), extra={"spiel_begleiter": lambda: b}), aktion="status")
    assert tool.spec()["name"] == "spiel_begleiter"


def test_befehl_fuers_terminal():
    b, _uhr, _g = _begleiter(None)
    assert "AFK" in B.befehl(["an"], b, abwesend=lambda: True) and not b.aktiv
    assert "nie ins Spiel" in B.befehl(["an", "Hollow", "Knight"], b) and b.wunsch == "Hollow Knight"
    assert "nur angezeigt" in B.befehl(["vorlesen", "aus"], b)
    assert "15" in B.befehl(["ruhe", "15"], b)
    assert "Spiel-Begleiter: an" in B.befehl([], b)
    assert "aus" in B.befehl(["aus"], b) and not b.aktiv
    assert "gibt es hier nicht" in B.befehl(["an"], None)
