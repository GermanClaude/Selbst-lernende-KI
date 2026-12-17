"""Update-Ladebildschirm (Owner, 17.12.2026): Schritt, Bytes, Tempo und eine ehrliche Restzeit bis Nova wieder
benutzbar ist - ohne Netz, mit einer kuenstlichen Uhr."""
import json

from assistant import update_fortschritt as UF
from assistant.config import UpdateSettings
from assistant.updater import Updater
from tests.test_updater_ordner import _aufbau, _testschluessel  # noqa: F401 - Testschluessel (autouse)

MB = 1024 * 1024


class Uhr:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def test_restzeit_aus_dem_gemessenen_tempo_plus_den_uebrigen_schritten():
    uhr, meldungen = Uhr(), []
    f = UF.Fortschritt(meldungen.append, "1.191.0", "1.192.0", gesamt_bytes=200 * MB,
                       zeiten={"pruefen_s": 2, "entpacken_s_je_mb": 0.05, "neustart_s": 10}, jetzt=uhr)
    f.entpacken_mb = 200
    assert f.stand()["rest_s"] is None                       # ganz am Anfang: "wird berechnet", nicht geraten
    for sekunde in range(1, 5):                               # 10 MB/s
        uhr.t += 1
        f.bytes("programm", sekunde * 10 * MB, 200 * MB)
    st = f.stand()
    # noch 160 MB bei 10 MB/s = 16 s, + Pruefen 2 s + Entpacken 10 s + Neustart 10 s
    assert abs(st["rest_s"] - 38) < 1.5
    assert st["phase"] == "laden" and st["tempo"] == 10 * MB and st["geladen"] == 40 * MB
    assert 0 < st["prozent"] <= 20                            # nie vor die echten Bytes
    assert [p["status"] for p in st["phasen"]] == ["laeuft", "offen", "offen", "offen"]
    assert meldungen and meldungen[-1]["nach"] == "1.192.0"


def test_schritte_und_gemessene_dauern():
    uhr = Uhr()
    f = UF.Fortschritt(None, "1.0.0", "1.1.0", gesamt_bytes=100 * MB, jetzt=uhr)
    f.entpacken_mb = 100
    uhr.t += 10
    f.bytes("programm", 100 * MB, 100 * MB)
    f.phase_setzen("pruefen")
    uhr.t += 2
    f.phase_setzen("entpacken")
    uhr.t += 4
    f.entpacken_anteil(50, 100)
    assert abs(f.rest_s() - (4 + f.zeiten["neustart_s"])) < 0.5   # aus dem echten Entpack-Tempo
    uhr.t += 4
    f.phase_setzen("neustart")
    assert f.gemessen == {"mb_s": 10.0, "pruefen_s": 2.0, "entpacken_s_je_mb": 0.08}
    st = f.stand()
    assert [p["status"] for p in st["phasen"]] == ["fertig", "fertig", "fertig", "laeuft"]
    assert st["prozent"] < 100                                # 100 % erst, wenn Nova wieder da ist


def test_prozent_laeuft_nie_rueckwaerts():
    uhr = Uhr()
    f = UF.Fortschritt(None, "1", "2", gesamt_bytes=100 * MB, jetzt=uhr)
    werte = []
    for schritt, tempo in enumerate([10, 10, 1, 1, 30]):    # Netz wird kurz langsam - der Balken bleibt stehen
        uhr.t += 1
        f.bytes("programm", min(100, (schritt + 1) * tempo) * MB, 100 * MB)
        werte.append(f.prozent())
    assert werte == sorted(werte)


def test_dauer_text_fuer_menschen():
    assert UF.dauer_text(None).startswith("wird berechnet")
    assert UF.dauer_text(4) == "wenige Sekunden"
    assert UF.dauer_text(42) == "etwa 40 Sekunden"
    assert UF.dauer_text(70) == "etwa 1 Minute"
    assert UF.dauer_text(200) == "etwa 3 Minuten"


def test_unsinnige_gespeicherte_werte_fallen_weg():
    z = UF.zeiten_lesen({"mb_s": "kaputt", "neustart_s": -5, "pruefen_s": 4, "fremd": 1})
    assert z["mb_s"] == UF.STANDARD["mb_s"] and z["neustart_s"] == UF.STANDARD["neustart_s"]
    assert z["pruefen_s"] == 4.0 and "fremd" not in z


def test_echtes_update_meldet_alle_schritte_und_merkt_sich_die_dauer(tmp_path):
    up, root, starter, wurzel = _aufbau(tmp_path)
    staende = []
    up.on_fortschritt = staende.append
    info = up.check()
    up.install(info, say=lambda m: None)
    phasen = [s["phase"] for s in staende]
    assert phasen[0] == "laden" and phasen[-1] == "neustart"
    assert {"pruefen", "entpacken"} <= set(phasen)
    assert all(s["aktiv"] and not s["fehler"] for s in staende)
    dauer = json.loads((root / "data" / "update.json").read_text(encoding="utf-8")).get("dauer", {})
    assert "pruefen_s" in dauer and "entpacken_s_je_mb" in dauer


def test_fehlgeschlagenes_update_schliesst_den_ladebildschirm_ehrlich(tmp_path):
    from assistant.updater import UpdateError
    from tests.test_updater import _sig_datei

    up, root, starter, wurzel = _aufbau(tmp_path, programm_sig=_sig_datei(b"anderes", "1.171.0"))
    staende = []
    up.on_fortschritt = staende.append
    try:
        up.install(up.check(), say=lambda m: None)
    except UpdateError:
        pass
    assert staende[-1]["aktiv"] is False and "Signatur" in staende[-1]["fehler"]


def test_neustart_wird_von_der_neuen_version_gemessen(tmp_path, monkeypatch):
    import assistant.updater as U

    root = tmp_path / "KI"
    (root / "data").mkdir(parents=True)
    alt = Updater(UpdateSettings(), root, current_version="1.191.0", frozen=True, exe_path=root / "KI-App.exe",
                  inplace=False, ordner=False)
    alt._target_version = "1.192.0"
    monkeypatch.setattr(U.time, "time", lambda: 1000.0)
    alt.neustart_merken()
    neu = Updater(UpdateSettings(), root, current_version="1.192.0", frozen=True, exe_path=root / "KI-App.exe",
                  inplace=False, ordner=False)
    monkeypatch.setattr(U.time, "time", lambda: 1008.5)
    assert neu.neustart_messen() == 8.5
    assert neu.neustart_messen() is None                     # nur einmal
    stand = json.loads((root / "data" / "update.json").read_text(encoding="utf-8"))
    assert stand["dauer"]["neustart_s"] == 8.5 and "neustart_beginn" not in stand
