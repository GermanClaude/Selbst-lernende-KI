"""Schutzwaechter: Ueberlast drosseln, Last abwerfen, bei Schadensgefahr herunterfahren (Countdown, abbrechbar),
sichere Schadsoftware-Funde behandeln. Alles mit Attrappen - nichts faehrt wirklich herunter."""
from __future__ import annotations

import dataclasses
import hashlib

from assistant import einstellungen, ki_apps, schutzwaechter
from assistant.config import SchutzSettings


class _Uhr:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def _waechter(tmp_path, messungen, **kw):
    e = SchutzSettings(**kw.pop("einst", {}))
    gemeldet, runter, abbr, behandelt, abgeworfen = [], [], [], [], []
    werte = iter(messungen)
    uhr = _Uhr()
    w = schutzwaechter.Schutzwaechter(
        tmp_path, lambda: e, gemeldet.append, messen=lambda: next(werte), temp_fn=kw.pop("temp_fn", lambda: None),
        akku_fn=kw.pop("akku_fn", lambda: None), defender_fn=kw.pop("defender_fn", lambda: []),
        herunterfahren_fn=lambda s, g: runter.append((s, g)) or True, abbrechen_fn=lambda: abbr.append(1) or True,
        behandeln_fn=kw.pop("behandeln_fn", lambda b: behandelt.append(b) or {"ok": True, "text": b.pfad}),
        hashliste_fn=kw.pop("hashliste_fn", None), download_ordner_fn=kw.pop("download_ordner_fn", lambda: []),
        last_abwerfen_fn=lambda: abgeworfen.append(1) or 2, uhr=uhr)
    return w, e, uhr, {"gemeldet": gemeldet, "runter": runter, "abbr": abbr, "behandelt": behandelt,
                       "abgeworfen": abgeworfen}


def test_gefahr_schaetzung():
    assert schutzwaechter.gefahr({}) == (0, [])
    assert schutzwaechter.gefahr({"temp": 101}, 100)[0] == 92
    assert schutzwaechter.gefahr({"temp": 110}, 100)[0] == 97
    assert schutzwaechter.gefahr({"temp": 80}, 100)[0] == 0
    assert schutzwaechter.gefahr({"akku": {"prozent": 2, "am_strom": False}})[0] == 93
    assert schutzwaechter.gefahr({"akku": {"prozent": 2, "am_strom": True}})[0] == 0
    wert, gruende = schutzwaechter.gefahr({"temp": 101, "platte_frei_gb": 0.2}, 100)
    assert wert == 95 and len(gruende) == 2 and "Temperatur" in gruende[0]


def test_drosselt_erst_nach_der_dauer_und_gibt_wieder_frei(tmp_path):
    voll = {"cpu": 99, "ram": 50}
    w, e, uhr, l = _waechter(tmp_path, [voll, voll, voll, {"cpu": 20, "ram": 40}], einst={"ueberlast_sekunden": 30})
    w.pruefen()
    assert not w.drossel
    uhr.t += 20
    w.pruefen()
    assert not w.drossel
    uhr.t += 15
    w.pruefen()
    assert w.drossel and l["gemeldet"][-1]["art"] == "drossel" and l["gemeldet"][-1]["type"] == "schutz"
    w.starten(verzoegerung=3600)
    try:
        assert schutzwaechter.gedrosselt()
    finally:
        w.stoppen()
    assert not schutzwaechter.gedrosselt()
    uhr.t += 15
    w.pruefen()
    assert not w.drossel and l["gemeldet"][-1]["art"] == "ok"


def test_aus_drosselt_nie(tmp_path):
    w, e, uhr, l = _waechter(tmp_path, [{"cpu": 99}] * 3, einst={"an": False, "ueberlast_sekunden": 0})
    for _ in range(3):
        w.pruefen()
        uhr.t += 100
    assert not w.drossel and not l["gemeldet"]


def test_kritischer_speicher_wirft_novas_last_einmal_ab(tmp_path):
    w, e, uhr, l = _waechter(tmp_path, [{"ram": 98}] * 4)
    for _ in range(4):
        w.pruefen()
        uhr.t += 15
    assert l["abgeworfen"] == [1]
    assert any(m["art"] == "abgeworfen" and "2" in m["text"] for m in l["gemeldet"])
    w2, *_rest, l2 = _waechter(tmp_path, [{"ram": 98}] * 3, einst={"last_abwerfen": False})
    for _ in range(3):
        w2.pruefen()
    assert l2["abgeworfen"] == []


def test_herunterfahren_nur_wenn_an_mehrmals_und_mit_countdown(tmp_path):
    heiss = {"cpu": 10}
    w, e, uhr, l = _waechter(tmp_path, [heiss] * 6, temp_fn=lambda: 104)
    for _ in range(4):
        w.pruefen()
        uhr.t += 61
    assert l["runter"] == [] and w.gefahr == 92                              # Standard: aus -> nur warnen
    assert any(m["art"] == "gefahr" and "aus" in m["text"] for m in l["gemeldet"])

    w, e, uhr, l = _waechter(tmp_path, [heiss] * 6, temp_fn=lambda: 104,
                             einst={"herunterfahren": True, "countdown": 90})
    w.pruefen()
    uhr.t += 61
    w.pruefen()
    assert l["runter"] == []                                                  # erst nach 3 Messungen in Folge
    uhr.t += 61
    w.pruefen()
    assert l["runter"][0][0] == 90 and "Temperatur" in l["runter"][0][1]
    assert l["gemeldet"][-1]["art"] == "herunterfahren" and l["gemeldet"][-1]["countdown"] == 90
    uhr.t += 61
    w.pruefen()
    assert len(l["runter"]) == 1                                              # nicht doppelt
    assert w.abbrechen()["ok"] and l["abbr"] == [1] and w.herunterfahren_bis is None


def test_schwelle_einstellbar(tmp_path):
    w, e, uhr, l = _waechter(tmp_path, [{}] * 3, akku_fn=lambda: {"prozent": 4, "am_strom": False},
                             einst={"herunterfahren": True, "schaden_schwelle": 99})
    for _ in range(3):
        w.pruefen()
    assert l["runter"] == [] and w.gefahr == 70


def _fund(i, entfernt=False, datei="C:\\Users\\x\\Downloads\\boese.exe"):
    return {"id": i, "bedrohung": "2147", "zeit": "", "entfernt": entfernt, "dateien": [datei], "prozess": ""}


def test_defender_alte_funde_nur_merken_neue_behandeln(tmp_path):
    funde = [[_fund("alt")], [_fund("alt"), _fund("neu"), _fund("weg", entfernt=True)]]
    w, e, uhr, l = _waechter(tmp_path, [{}] * 2, defender_fn=lambda: funde.pop(0), einst={"schadware_auto": True})
    w.pruefen()
    assert l["behandelt"] == []
    uhr.t += schutzwaechter.DEFENDER_TAKT
    w.pruefen()
    assert [b.pfad for b in l["behandelt"]] == ["C:\\Users\\x\\Downloads\\boese.exe"]
    assert l["behandelt"][0].bestaetigt and "Defender" in l["behandelt"][0].quelle
    assert any(m["art"] == "schadware" and "gestoppt" in m["text"] for m in l["gemeldet"])
    # gemerkt: ein neuer Waechter behandelt "neu" nicht noch einmal
    w2, *_r, l2 = _waechter(tmp_path, [{}], defender_fn=lambda: [_fund("neu")], einst={"schadware_auto": True})
    w2.pruefen()
    assert l2["behandelt"] == []


def test_ohne_freigabe_nur_melden(tmp_path):
    funde = [[], [_fund("neu")]]
    w, e, uhr, l = _waechter(tmp_path, [{}] * 2, defender_fn=lambda: funde.pop(0))
    w.pruefen()
    uhr.t += schutzwaechter.DEFENDER_TAKT
    w.pruefen()
    assert l["behandelt"] == [] and any("Selbst eingreifen ist aus" in m["text"] for m in l["gemeldet"])


def test_neuer_download_mit_bekanntem_fingerabdruck(tmp_path):
    dl = tmp_path / "Downloads"
    dl.mkdir()
    boese = dl / "rechnung.exe"
    boese.write_bytes(b"MZ boese")
    harmlos = dl / "tool.exe"
    harmlos.write_bytes(b"MZ gut")
    liste = frozenset({hashlib.sha256(b"MZ boese").hexdigest()})
    w, e, uhr, l = _waechter(tmp_path, [{}], hashliste_fn=lambda: liste, download_ordner_fn=lambda: [dl],
                             einst={"schadware_auto": True})
    w._download_stand = 0
    w.pruefen()
    assert [b.pfad for b in l["behandelt"]] == [str(boese)]


def test_zustand_und_einstellungen():
    s = SchutzSettings()
    assert s.an and not s.herunterfahren and not s.schadware_auto and s.schaden_schwelle == 90
    felder = {f.name for f in dataclasses.fields(SchutzSettings)}
    schema = {k for sec, k, *_ in einstellungen.SCHEMA if sec == "schutz"}
    assert schema == felder


def test_ki_apps_warten_wenn_gedrosselt(monkeypatch):
    zustaende = iter([True, True, False])
    monkeypatch.setattr(schutzwaechter, "gedrosselt", lambda: next(zustaende))
    geschlafen = []
    assert ki_apps.auf_luft_warten(lage_fn=lambda: {}, schlafen=geschlafen.append) == ""
    assert len(geschlafen) == 2
