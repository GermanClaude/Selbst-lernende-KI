"""Show-Modus (/show): die ECHTE, harmlose Live-Vorfuehrung. Prueft vor allem die Sicherheit:
Vollzugriff wird NUR fuer die Show eingeschaltet und GARANTIERT wieder zurueckgesetzt, und die
Aktionen bleiben im Arbeitsordner."""
import types

import pytest

from assistant import showmodus as S
from assistant.app.controller import AppController
from assistant.config import load_config


# -- Vollzugriff-Schutzschalter --------------------------------------------------
class _S:
    def __init__(self, voll=False):
        self.vollzugriff = voll


def test_vollzugriff_wird_nur_fuer_die_show_gesetzt_und_zurueck():
    s = _S(False)
    with S.vollzugriff_nur_fuer_show(s):
        assert s.vollzugriff is True
    assert s.vollzugriff is False


def test_vollzugriff_reset_auch_bei_fehler():
    s = _S(False)
    with pytest.raises(RuntimeError):
        with S.vollzugriff_nur_fuer_show(s):
            assert s.vollzugriff is True
            raise RuntimeError("mittendrin kaputt")
    assert s.vollzugriff is False   # trotz Ausnahme wieder aus


def test_vollzugriff_wird_auf_vorherigen_stand_gesetzt():
    s = _S(True)                    # war vorher schon an
    with S.vollzugriff_nur_fuer_show(s):
        pass
    assert s.vollzugriff is True    # bleibt dann an (vorheriger Stand)


# -- Echte, harmlose Aktion ------------------------------------------------------
def test_vorfuehren_legt_dateien_im_arbeitsordner_an(tmp_path):
    geoeffnet = []
    gemeldet = []
    r = S.vorfuehren(tmp_path, lambda t, d: gemeldet.append(t),
                     oeffnen=lambda p: geoeffnet.append(p),
                     zeichnen=lambda p: p.write_bytes(b"PNG"))
    assert r["ok"] and not r["fehler"]
    ordner = tmp_path / S.SHOW_ORDNER
    assert ordner.is_dir()
    assert (ordner / "hallo.txt").exists()
    assert (ordner / "demo.bat").exists()
    assert (ordner / "demo.png").exists()
    assert set(r["dateien"]) == {"hallo.txt", "demo.bat", "demo.png"}
    assert geoeffnet == [ordner]            # genau der Demo-Ordner wurde geoeffnet
    assert len(gemeldet) >= 4               # jeder Schritt wurde gemeldet


def test_vorfuehren_bleibt_im_arbeitsordner(tmp_path):
    r = S.vorfuehren(tmp_path, lambda *a: None, oeffnen=lambda p: None, zeichnen=lambda p: p.write_bytes(b"x"))
    for name in r["dateien"]:
        p = (tmp_path / S.SHOW_ORDNER / name).resolve()
        assert str(p).startswith(str(tmp_path.resolve()))   # nichts ausserhalb


def test_vorfuehren_stoppt_sauber(tmp_path):
    r = S.vorfuehren(tmp_path, lambda *a: None, oeffnen=lambda p: None,
                     zeichnen=lambda p: p.write_bytes(b"x"), soll_stoppen=lambda: True)
    # sofort gestoppt -> keine Dateien, aber kein Absturz
    assert r["dateien"] == []


def test_vorfuehren_einzelner_fehler_haelt_nicht_auf(tmp_path):
    def kaputt(_p):
        raise RuntimeError("kein Bild")
    r = S.vorfuehren(tmp_path, lambda *a: None, oeffnen=lambda p: None, zeichnen=kaputt)
    assert "hallo.txt" in r["dateien"] and "demo.bat" in r["dateien"]   # Rest lief weiter
    assert r["ok"] is False and any("Demo-Bild" in f for f in r["fehler"])


# -- Tour-Plan -------------------------------------------------------------------
def _fake_registry(namen):
    reg = types.SimpleNamespace()
    reg.names = lambda: list(namen)
    reg.get = lambda n: types.SimpleNamespace(description=f"macht {n}.")
    return reg


def test_tour_plan_hat_stationen_und_werkzeuge():
    p = S.tour_plan(_fake_registry(["datei_lesen", "web_suche", "premium_x", "komisch"]), None, version="9.9")
    assert p["ok"] and p["version"] == "9.9"
    assert len(p["stationen"]) >= 20
    assert p["dauer"] > 0
    namen = {w["name"] for w in p["werkzeuge"]}
    assert namen == {"datei_lesen", "web_suche", "premium_x", "komisch"}
    # jede Station hat die erwarteten Felder
    s0 = p["stationen"][0]
    assert {"titel", "text", "dauer", "flag", "ziel"} <= set(s0)
    # genau eine echte Aktion ist markiert
    assert sum(1 for s in p["stationen"] if s["flag"] == "aktion") == 1
    # Stufe-2-Sequenzen haengen an den richtigen Stationen
    arten = {s["titel"]: (s.get("sequenz") or {}).get("art") for s in p["stationen"] if s.get("sequenz")}
    assert arten.get("Gehirn / Modelle") == "gehirne"
    assert arten.get("Aussehen & Vorlagen") == "themes"
    assert arten.get("Rundgang durch die Seitenleiste") == "elemente"
    assert arten.get("Charakter") == "charaktere"
    assert arten.get("Stil") == "stil"
    assert arten.get("Mein ganzes Profil") == "profiltabs"
    assert arten.get("Modell & Denken") == "modelle"
    rund = next(s for s in p["stationen"] if s["titel"] == "Rundgang durch die Seitenleiste")
    items = rund["sequenz"]["items"]
    assert items and all(it.get("sel") and it.get("label") for it in items)


# -- Controller: Start/Stop schaltet Vollzugriff sicher ---------------------------
def _ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda *_: None)


def test_controller_show_start_stop(tmp_path):
    ctl = _ctl(tmp_path)
    s = ctl.permissions.settings
    assert s.vollzugriff is False
    r = ctl.show_start(dauer=30)
    try:
        assert r["ok"] and s.vollzugriff is True      # an - nur fuer die Show
    finally:
        ctl.show_stop()
    assert s.vollzugriff is False                     # garantiert wieder aus


def test_controller_show_sicherheits_reset(tmp_path):
    ctl = _ctl(tmp_path)
    ctl.show_start(dauer=30)
    assert ctl.permissions.settings.vollzugriff is True
    ctl._show_reset_sicherheitshalber()               # der Auto-Reset (Timer) wuerde genau das tun
    assert ctl.permissions.settings.vollzugriff is False


def test_controller_show_demo_setzt_nichts_dauerhaft(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    ctl.permissions.workspace_root = tmp_path
    geoeffnet = []
    monkeypatch.setattr(ctl, "_show_oeffnen", lambda p: geoeffnet.append(p))
    r = ctl.show_demo()
    assert r["ok"] and (tmp_path / S.SHOW_ORDNER / "hallo.txt").exists()
    assert geoeffnet                                   # Ordner wurde (ueber den injizierten Opener) geoeffnet
    assert ctl.permissions.settings.vollzugriff is False   # Demo laesst nichts an


def test_controller_show_plan_route(tmp_path):
    ctl = _ctl(tmp_path)
    p = ctl.show_plan()
    assert p["ok"] and p["stationen"] and "werkzeuge" in p
    # Stufe 2: Vorlagen (mit CSS-Variablen) + Gehirn-Namen fuer die Unter-Sequenzen
    assert p["themes"] and all(t.get("vars") and t.get("akzent") for t in p["themes"])
    assert any(t["key"] == "hacker" for t in p["themes"])
    assert p["gehirne"] and "Groq" in p["gehirne"]
    # Umlaute auch in den Vorlagen-Namen (Terminal-Gruen -> Grün)
    assert any("ü" in t["name"] or "ä" in t["name"] or "ö" in t["name"] for t in p["themes"])
