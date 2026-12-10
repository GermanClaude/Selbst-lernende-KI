"""Geraetemanager-Optimierungen (assistant/optimierung.py) + Reiter + Werkzeug 'pc_optimieren'.

Alles laeuft gegen ein FALSCHES System: keine Registry, kein powercfg, kein echter TEMP-Ordner.
"""
from __future__ import annotations

import os
import time

import pytest

from assistant import optimierung as O
from assistant.permissions import PermissionError_, Risk

AUSGEWOGEN = O.PLAN_AUSBALANCIERT
LEISTUNG = O.PLAN_HOECHSTLEISTUNG
SPAREN = O.PLAN_SPAREN


class FalschesSystem:
    """Merkt sich alles im Speicher; 'alle_benutzer'-Eintraege verlangen Adminrechte."""

    def __init__(self, temp):
        self.temp = temp
        self.aufrufe: list = []
        self.eintraege = {
            "hkcu_run|Spotify": {"name": "Spotify", "befehl": r"C:\Users\x\Spotify.exe /minimized", "quelle": "hkcu_run",
                                 "an": True, "alle_benutzer": False},
            "hklm_run|SecurityHealth": {"name": "SecurityHealth", "befehl": r"%windir%\system32\SecurityHealthSystray.exe",
                                        "quelle": "hklm_run", "an": True, "alle_benutzer": True},
            "hkcu_run|MeinTool": {"name": "MeinTool", "befehl": r"C:\Tools\mein.exe", "quelle": "hkcu_run", "an": False,
                                  "alle_benutzer": False},
        }
        self.aktiv = LEISTUNG

    def autostarts(self):
        aus = []
        for i, e in self.eintraege.items():
            art, grund = O.einordnen(e["name"], e["befehl"])
            aus.append({**e, "id": i, "einordnung": art, "grund": grund})
        return aus

    def autostart_setzen(self, eintrag_id, an):
        self.aufrufe.append(("autostart", eintrag_id, an))
        e = self.eintraege.get(eintrag_id)
        if e is None:
            raise OSError("weg")
        if e["alle_benutzer"]:
            raise PermissionError("Zugriff verweigert")
        e["an"] = an

    def energieplaene(self):
        plaene = [(AUSGEWOGEN, "Ausbalanciert"), (LEISTUNG, "H\u00f6chstleistung"), (SPAREN, "Energiesparmodus")]
        return {"aktiv": self.aktiv, "plaene": [{"guid": g, "name": n, "art": O.plan_art(g, n)} for g, n in plaene]}

    def energieplan_setzen(self, guid):
        self.aufrufe.append(("plan", guid))
        self.aktiv = guid

    def temp_ordner(self):
        return self.temp


@pytest.fixture
def temp(tmp_path):
    t = tmp_path / "AppData" / "Local" / "Temp"
    t.mkdir(parents=True)
    return t


@pytest.fixture
def sysm(temp):
    return FalschesSystem(temp)


def _alt(pfad, tage):
    zeit = time.time() - tage * 86400
    os.utime(pfad, (zeit, zeit))


# ------------------------------------------------------------------ Einordnung + powercfg lesen
def test_einordnen():
    assert O.einordnen("Spotify", "Spotify.exe")[0] == "verzichtbar"
    assert O.einordnen("Steam", r"C:\Steam\steam.exe -silent")[0] == "verzichtbar"
    assert O.einordnen("SecurityHealth", "SecurityHealthSystray.exe")[0] == "wichtig"
    assert O.einordnen("OneDrive", "OneDrive.exe /background")[0] == "wichtig"
    assert O.einordnen("NVIDIA Updater", "x")[0] == "wichtig"          # wichtig schlaegt 'updater'
    assert O.einordnen("MeinTool", "mein.exe")[0] == "unbekannt"


def test_plaene_lesen_deutsch_und_englisch():
    de = ("Bestehende Energieschemas (* Aktiv)\n-----------------------------------\n"
          f"GUID des Energieschemas: {AUSGEWOGEN}  (Ausbalanciert) *\n"
          f"GUID des Energieschemas: {LEISTUNG}  (H\u00f6chstleistung)\n")
    r = O.plaene_lesen(de)
    assert r["aktiv"] == AUSGEWOGEN
    assert [(p["name"], p["art"]) for p in r["plaene"]] == [("Ausbalanciert", "ausbalanciert"), ("H\u00f6chstleistung", "leistung")]
    en = f"Power Scheme GUID: {SPAREN.upper()}  (Power saver) *\nPower Scheme GUID: 11111111-2222-3333-4444-555555555555  (Mein Plan)\n"
    r = O.plaene_lesen(en)
    assert r["aktiv"] == SPAREN and r["plaene"][0]["art"] == "sparen" and r["plaene"][1]["art"] == "eigen"
    assert O.plaene_lesen("") == {"aktiv": "", "plaene": []}


def test_echtes_system_lehnt_unsinnige_plan_kennung_ab():
    with pytest.raises(OSError):
        O.System().energieplan_setzen("& del *")      # wird VOR jedem powercfg-Aufruf abgewiesen


# ------------------------------------------------------------------ Autostart + Rueckgaengig
def test_autostart_aus_und_rueckgaengig(tmp_path, sysm):
    r = O.autostart_setzen(tmp_path, sysm, "hkcu_run|Spotify", False)
    assert r["ok"] and r["eintrag"]["umkehrbar"] and sysm.eintraege["hkcu_run|Spotify"]["an"] is False
    assert "ausgeschaltet" in r["eintrag"]["text"]
    assert O.autostart_setzen(tmp_path, sysm, "hkcu_run|Spotify", False)["unveraendert"]
    zurueck = O.rueckgaengig(tmp_path, sysm, r["eintrag"]["id"])
    assert zurueck["ok"] and sysm.eintraege["hkcu_run|Spotify"]["an"] is True
    assert not O.rueckgaengig(tmp_path, sysm, r["eintrag"]["id"])["ok"]       # nur einmal
    assert O.verlauf(tmp_path)[0]["rueckgaengig"]


def test_autostart_fehlerfaelle(tmp_path, sysm):
    assert not O.autostart_setzen(tmp_path, sysm, "hkcu_run|Gibtsnicht", False)["ok"]
    admin = O.autostart_setzen(tmp_path, sysm, "hklm_run|SecurityHealth", False)
    assert not admin["ok"] and "Administratorrechte" in admin["error"]
    assert O.verlauf(tmp_path) == []                        # Fehlschlag landet nicht im Verlauf
    assert not O.rueckgaengig(tmp_path, sysm, "nichtda")["ok"]


def test_energieplan_und_rueckgaengig(tmp_path, sysm):
    r = O.energieplan_setzen(tmp_path, sysm, AUSGEWOGEN.upper())
    assert r["ok"] and sysm.aktiv == AUSGEWOGEN
    assert "H\u00f6chstleistung" in r["eintrag"]["text"] and "Ausbalanciert" in r["eintrag"]["text"]
    assert O.energieplan_setzen(tmp_path, sysm, AUSGEWOGEN)["unveraendert"]
    assert not O.energieplan_setzen(tmp_path, sysm, "11111111-2222-3333-4444-555555555555")["ok"]
    assert O.rueckgaengig(tmp_path, sysm, r["eintrag"]["id"])["ok"] and sysm.aktiv == LEISTUNG


def test_verlauf_ist_begrenzt(tmp_path, sysm):
    for i in range(O.MAX_VERLAUF + 5):
        O.energieplan_setzen(tmp_path, sysm, AUSGEWOGEN if i % 2 == 0 else LEISTUNG)
    assert len(O.verlauf(tmp_path)) == O.MAX_VERLAUF


# ------------------------------------------------------------------ TEMP
def test_temp_vorschau_und_aufraeumen(tmp_path, temp):
    alt = temp / "alt.log"; alt.write_bytes(b"x" * 1000); _alt(alt, 30)
    neu = temp / "neu.log"; neu.write_bytes(b"y" * 500)
    unter = temp / "setup123"; unter.mkdir()
    alt2 = unter / "paket.cab"; alt2.write_bytes(b"z" * 2000); _alt(alt2, 10); _alt(unter, 10)
    mei = temp / "_MEI4711"; mei.mkdir()
    laeuft = mei / "python314.dll"; laeuft.write_bytes(b"d" * 3000); _alt(laeuft, 40)

    v = O.temp_vorschau(temp)
    assert v["ok"] and v["anzahl"] == 2 and v["bytes"] == 3000
    r = O.temp_aufraeumen(tmp_path, temp)
    assert r["ok"] and r["geloescht"] == 2 and r["bytes"] == 3000
    assert not alt.exists() and not alt2.exists()
    assert neu.exists() and laeuft.exists()                  # neue Dateien und _MEI-Ordner bleiben
    e = O.verlauf(tmp_path)[-1]
    assert e["art"] == "temp" and not e["umkehrbar"]
    assert not O.rueckgaengig(tmp_path, None, e["id"])["ok"]


def test_temp_nur_im_echten_temp_ordner(tmp_path):
    anders = tmp_path / "Dokumente"; anders.mkdir()
    (anders / "wichtig.docx").write_bytes(b"x"); _alt(anders / "wichtig.docx", 400)
    assert not O.temp_vorschau(anders)["ok"]
    assert not O.temp_aufraeumen(tmp_path, anders)["ok"]
    assert (anders / "wichtig.docx").exists()


def test_temp_folgt_keinen_verknuepfungen(tmp_path, temp):
    ziel = tmp_path / "Fotos"; ziel.mkdir()
    foto = ziel / "urlaub.jpg"; foto.write_bytes(b"f"); _alt(foto, 100)
    try:
        os.symlink(ziel, temp / "link", target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks gehen hier nicht (Rechte)")
    O.temp_aufraeumen(tmp_path, temp)
    assert foto.exists()


# ------------------------------------------------------------------ Vorschlaege
def test_vorschlaege(sysm):
    autos = sysm.autostarts()
    vor = O.vorschlaege({"am_netz": False, "cpu": 20}, autos, sysm.energieplaene(),
                        {"ok": True, "bytes": 2 * 1024 ** 3, "anzahl": 900})
    arten = [v["art"] for v in vor]
    assert arten.count("autostart") == 1 and vor[0]["id"] == "hkcu_run|Spotify"    # nur an + verzichtbar
    assert any(v["art"] == "energieplan" and v["guid"] == AUSGEWOGEN for v in vor)  # Akku + Hoechstleistung
    assert any(v["art"] == "temp" and "2,0 GB" in v["titel"] for v in vor)
    sysm.aktiv = SPAREN
    vor2 = O.vorschlaege({"am_netz": True, "cpu": 95}, [], sysm.energieplaene())
    assert [v["art"] for v in vor2] == ["energieplan"]
    assert O.vorschlaege({"am_netz": True, "cpu": 10}, [], sysm.energieplaene()) == []


# ------------------------------------------------------------------ Reiter (Controller)
def _ctl(tmp_path, sysm, monkeypatch):
    from assistant.app.controller import AppController
    from assistant.config import load_config
    from assistant import systemstatus
    monkeypatch.setattr(systemstatus, "messen", lambda *a, **k: {"cpu": 12.0, "ram": 40.0, "akku": 55.0,
                                                                  "am_netz": False, "laufzeit_h": 3.0})
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    events: list = []
    ctl = AppController(cfg, events.append)
    monkeypatch.setattr(ctl, "_optimierung_system", lambda: sysm)
    return ctl, events


def test_controller_geraete(tmp_path, sysm, temp, monkeypatch):
    ctl, events = _ctl(tmp_path, sysm, monkeypatch)
    z = ctl.geraete_zustand()
    assert z["ok"] and z["urteil"]["stufe"] == "gut" and len(z["autostarts"]) == 3
    assert z["energie"]["aktiv"] == LEISTUNG and z["temp"] is None
    assert any(v["art"] == "autostart" for v in z["vorschlaege"])
    r = ctl.geraete_aktion({"aktion": "autostart", "id": "hkcu_run|Spotify", "an": False})
    assert r["ok"] and "ausgeschaltet" in r["text"] and {"type": "geraete"} in events
    eid = r["zustand"]["verlauf"][0]["id"]
    admin = ctl.geraete_aktion({"aktion": "autostart", "id": "hklm_run|SecurityHealth", "an": False})
    assert not admin["ok"] and "Administratorrechte" in admin["error"]
    assert ctl.geraete_aktion({"aktion": "energieplan", "guid": SPAREN})["ok"] and sysm.aktiv == SPAREN
    assert ctl.geraete_aktion({"aktion": "rueckgaengig", "id": eid})["ok"]
    assert sysm.eintraege["hkcu_run|Spotify"]["an"] is True
    (temp / "alt.tmp").write_bytes(b"x"); _alt(temp / "alt.tmp", 20)
    tp = ctl.geraete_aktion({"aktion": "temp_pruefen"})
    assert tp["temp"]["anzahl"] == 1
    nein = ctl.geraete_aktion({"aktion": "temp_aufraeumen"})
    assert not nein["ok"] and (temp / "alt.tmp").exists() and "best\u00e4tigen" in nein["error"]
    ja = ctl.geraete_aktion({"aktion": "temp_aufraeumen", "bestaetigt": True})
    assert ja["ok"] and ja["geloescht"] == 1 and not (temp / "alt.tmp").exists()
    assert "tempor\u00e4re" in ja["text"]
    assert not ctl.geraete_aktion({"aktion": "quatsch"})["ok"]


# ------------------------------------------------------------------ Werkzeug pc_optimieren
class _Rechte:
    def __init__(self, erlauben=True):
        self.erlauben = erlauben
        self.gefragt: list = []

    def require(self, risk, beschreibung, zerstoerend=False):
        self.gefragt.append((risk, beschreibung, zerstoerend))
        if not self.erlauben:
            raise PermissionError_("abgelehnt")


def _werkzeug_ctx(tmp_path, sysm, rechte):
    from assistant.tools.base import ToolContext
    return ToolContext(permissions=rechte, extra={"app_root": tmp_path, "optimierung_system": lambda: sysm})


def test_werkzeug_vorschlaege_fragen_nicht(tmp_path, sysm, monkeypatch):
    from assistant import systemstatus
    from assistant.tools.optimierung_tool import PcOptimierenTool
    monkeypatch.setattr(systemstatus, "messen", lambda *a, **k: {"cpu": 5.0, "am_netz": True})
    rechte = _Rechte()
    text = PcOptimierenTool().run(_werkzeug_ctx(tmp_path, sysm, rechte), aktion="vorschlaege")
    assert "Spotify" in text and "verzichtbar" in text and "Ausbalanciert" in text
    assert rechte.gefragt == [] and sysm.aufrufe == []


def test_werkzeug_fragt_vor_jeder_aenderung(tmp_path, sysm, temp):
    from assistant.tools.optimierung_tool import PcOptimierenTool
    tool = PcOptimierenTool()
    rechte = _Rechte()
    ctx = _werkzeug_ctx(tmp_path, sysm, rechte)
    text = tool.run(ctx, aktion="autostart_aus", name="spotify")
    assert "ausgeschaltet" in text and rechte.gefragt[-1][0] == Risk.MODERATE
    eid = O.verlauf(tmp_path)[-1]["id"]
    assert "Rueckgaengig gemacht" in tool.run(ctx, aktion="rueckgaengig", id=eid)
    assert "Ausbalanciert" in tool.run(ctx, aktion="energieplan", name="ausbalanciert")
    (temp / "alt.tmp").write_bytes(b"x"); _alt(temp / "alt.tmp", 20)
    assert "1 Dateien" in tool.run(ctx, aktion="temp_pruefen")
    tool.run(ctx, aktion="temp_aufraeumen")
    assert rechte.gefragt[-1][0] == Risk.DANGEROUS and rechte.gefragt[-1][2] is True
    assert not (temp / "alt.tmp").exists()
    assert "nicht umkehrbar" in tool.run(ctx, aktion="verlauf")
    assert "eindeutig" in tool.run(ctx, aktion="autostart_aus", name="gibtsnicht")


def test_werkzeug_abgelehnt_aendert_nichts(tmp_path, sysm, temp):
    from assistant.tools.optimierung_tool import PcOptimierenTool
    tool = PcOptimierenTool()
    ctx = _werkzeug_ctx(tmp_path, sysm, _Rechte(erlauben=False))
    (temp / "alt.tmp").write_bytes(b"x"); _alt(temp / "alt.tmp", 20)
    for aktion, name in (("autostart_aus", "Spotify"), ("energieplan", "Ausbalanciert"), ("temp_aufraeumen", "")):
        with pytest.raises(PermissionError_):
            tool.run(ctx, aktion=aktion, name=name)
    assert sysm.aufrufe == [] and (temp / "alt.tmp").exists() and O.verlauf(tmp_path) == []


def test_werkzeug_ist_registriert():
    from assistant.tools import build_registry
    assert "pc_optimieren" in build_registry().names()
