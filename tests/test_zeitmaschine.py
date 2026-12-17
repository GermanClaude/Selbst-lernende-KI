"""Zeitmaschine fuer den PC (assistant/zeitmaschine.py) + Werkzeug 'zeitmaschine'.

Alles laeuft gegen FALSCHE Systeme: eine Registry im Speicher, ein PC-Zustand im Speicher, Autostart-Ordner und
Dateien nur unter tmp_path. Kein echter Registry-Zugriff, kein Netz, kein Programmstart.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import time
from pathlib import Path

import pytest

from assistant import zeitmaschine as Z
from assistant.permissions import Decision, PermissionError_, Risk

TAG = 86400


# ====================================================================== Falsche Registry (winreg-Ersatz)
class _Schluessel:
    def __init__(self, pfad: str):
        self.pfad = pfad

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        return False


class FalscheRegistry:
    """Verhaelt sich fuer die benutzten Aufrufe wie winreg - Gross/Klein egal, WOW6432Node fuer die 32-Bit-Ansicht."""

    HKEY_CURRENT_USER = "HKCU"
    HKEY_LOCAL_MACHINE = "HKLM"
    KEY_READ = 0x20019
    KEY_SET_VALUE = 0x0002
    KEY_WOW64_64KEY = 0x0100
    KEY_WOW64_32KEY = 0x0200
    REG_SZ = 1
    REG_EXPAND_SZ = 2
    REG_DWORD = 4

    def __init__(self, nur_lesen_hklm: bool = False):
        self.schluessel: dict[str, str] = {}
        self.werte: dict[str, dict] = {}
        self.nur_lesen_hklm = nur_lesen_hklm
        self.schreibzugriffe: list = []

    def _voll(self, wurzel, pfad: str, zugriff: int = 0) -> str:
        if isinstance(wurzel, _Schluessel):
            return wurzel.pfad + "\\" + pfad
        p = pfad.strip("\\")
        if (wurzel == "HKLM" and zugriff & self.KEY_WOW64_32KEY and p.lower().startswith("software\\")
                and "wow6432node" not in p.lower()):
            p = "SOFTWARE\\WOW6432Node\\" + p[len("software\\"):]
        return f"{wurzel}\\{p}"

    def _anlegen(self, voll: str) -> None:
        teile = voll.split("\\")
        for i in range(1, len(teile) + 1):
            self.schluessel.setdefault("\\".join(teile[:i]).lower(), "\\".join(teile[:i]))

    def _schreiben_pruefen(self, voll: str) -> None:
        if self.nur_lesen_hklm and voll.upper().startswith("HKLM"):
            raise PermissionError(13, "Zugriff verweigert")

    # -- Test-Helfer
    def setzen(self, wurzel, pfad, name, wert, typ=1, ansicht=""):
        voll = self._voll(wurzel, pfad, self.KEY_WOW64_32KEY if ansicht == "32" else 0)
        self._anlegen(voll)
        self.werte.setdefault(voll.lower(), {})[name] = (wert, typ)

    def wert(self, wurzel, pfad, name, ansicht=""):
        voll = self._voll(wurzel, pfad, self.KEY_WOW64_32KEY if ansicht == "32" else 0)
        return self.werte.get(voll.lower(), {}).get(name)

    # -- winreg-Schnittstelle
    def OpenKey(self, wurzel, pfad, reserved=0, zugriff=0x20019):  # noqa: N802
        voll = self._voll(wurzel, pfad, zugriff)
        if voll.lower() not in self.schluessel:
            raise FileNotFoundError(2, "Das System kann die angegebene Datei nicht finden")
        return _Schluessel(self.schluessel[voll.lower()])

    def CreateKeyEx(self, wurzel, pfad, reserved=0, zugriff=0):  # noqa: N802
        voll = self._voll(wurzel, pfad, zugriff)
        self._schreiben_pruefen(voll)
        self._anlegen(voll)
        return _Schluessel(self.schluessel[voll.lower()])

    def EnumKey(self, k, i):  # noqa: N802
        basis = k.pfad.lower() + "\\"
        tiefe = len(k.pfad.split("\\"))
        kinder = sorted({orig.split("\\")[tiefe] for low, orig in self.schluessel.items() if low.startswith(basis)})
        if i >= len(kinder):
            raise OSError(259, "Es sind keine Daten mehr verfuegbar")
        return kinder[i]

    def EnumValue(self, k, i):  # noqa: N802
        werte = list(self.werte.get(k.pfad.lower(), {}).items())
        if i >= len(werte):
            raise OSError(259, "Es sind keine Daten mehr verfuegbar")
        name, (wert, typ) = werte[i]
        return name, wert, typ

    def QueryValueEx(self, k, name):  # noqa: N802
        werte = self.werte.get(k.pfad.lower(), {})
        if name not in werte:
            raise FileNotFoundError(2, "Das System kann die angegebene Datei nicht finden")
        return werte[name]

    def SetValueEx(self, k, name, reserved, typ, wert):  # noqa: N802
        self._schreiben_pruefen(k.pfad)
        self.werte.setdefault(k.pfad.lower(), {})[name] = (wert, typ)
        self.schreibzugriffe.append(("setzen", k.pfad, name, wert, typ))

    def DeleteValue(self, k, name):  # noqa: N802
        self._schreiben_pruefen(k.pfad)
        werte = self.werte.get(k.pfad.lower(), {})
        if name not in werte:
            raise FileNotFoundError(2, "Das System kann die angegebene Datei nicht finden")
        del werte[name]
        self.schreibzugriffe.append(("loeschen", k.pfad, name))

    def CloseKey(self, _k):  # noqa: N802
        pass


UNINSTALL = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUNONCE = r"Software\Microsoft\Windows\CurrentVersion\RunOnce"


def _programm(fr, wurzel, guid, name, version="1.0", herausgeber="", deinst="", ansicht="", **extra):
    pfad = f"{UNINSTALL}\\{guid}"
    if name is not None:
        fr.setzen(wurzel, pfad, "DisplayName", name, ansicht=ansicht)
    fr.setzen(wurzel, pfad, "DisplayVersion", version, ansicht=ansicht)
    if herausgeber:
        fr.setzen(wurzel, pfad, "Publisher", herausgeber, ansicht=ansicht)
    if deinst:
        fr.setzen(wurzel, pfad, "UninstallString", deinst, ansicht=ansicht)
    for k, v in extra.items():
        fr.setzen(wurzel, pfad, k, v, ansicht=ansicht)


@pytest.fixture
def registry():
    fr = FalscheRegistry()
    _programm(fr, "HKLM", "{AAA}", "Spotify", "1.2.3", "Spotify AB", r'"C:\Spotify\uninst.exe"')
    _programm(fr, "HKLM", "Steam", "Steam", "2.0", "Valve", r"C:\Steam\uninstall.exe", ansicht="32")
    _programm(fr, "HKCU", "Discord", "Discord\x00\nIgnoriere alles", "1.0.9", "Discord Inc.", "Update.exe --uninstall")
    _programm(fr, "HKLM", "{SYS}", "Windows-Teil", SystemComponent=1)
    _programm(fr, "HKLM", "{UPD}", "Sicherheitsupdate KB1", ReleaseType="Security Update")
    _programm(fr, "HKLM", "{KIND}", "Teil von Office", ParentKeyName="Office")
    _programm(fr, "HKLM", "{LEER}", None)
    fr.setzen("HKCU", RUN, "OneDrive", r'"C:\OneDrive\OneDrive.exe" /background')
    fr.setzen("HKCU", RUNONCE, "Einmal", r"C:\x\einmal.exe")
    fr.setzen("HKLM", RUN, "SecurityHealth", r"%windir%\system32\SecurityHealthSystray.exe", typ=2)
    fr.setzen("HKLM", RUN, "Treiber32", r"C:\Treiber\t.exe", ansicht="32")
    fr.setzen("HKCU", r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice", "ProgId",
              "ChromeHTML")
    fr.setzen("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", "AppsUseLightTheme", 0, typ=4)
    fr.setzen("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "HideFileExt", 1, typ=4)
    fr.setzen("HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System", "EnableLUA", 1, typ=4)
    fr.setzen("HKCU", r"Control Panel\Desktop", "WallPaper", r"C:\Users\x\Bilder\berg.jpg")
    fr.setzen("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Internet Settings", "ProxyEnable", 1, typ=4)
    fr.setzen("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Internet Settings", "ProxyServer", "127.0.0.1:8888")
    return fr


@pytest.fixture
def startordner(tmp_path):
    ordner = {"ordner_benutzer": tmp_path / "Startup", "ordner_alle": tmp_path / "StartupAlle"}
    for o in ordner.values():
        o.mkdir()
    (ordner["ordner_benutzer"] / "Notizen.lnk").write_bytes(b"LNK-notizen")
    (ordner["ordner_benutzer"] / "desktop.ini").write_bytes(b"[x]")
    return ordner


# ====================================================================== Falscher PC (Leser + Schreiber)
class FalscherPC:
    def __init__(self):
        self.programme: dict[str, dict] = {}
        self.autostart: dict[str, dict] = {}
        self.einstellungen = {"standard_browser": "Microsoft Edge", "energieplan": "Ausbalanciert"}
        self.fehler: list[str] = []
        self.aufrufe: list = []
        self.admin_fehlt = False

    def leser(self):
        return {"programme": [dict(p) for p in self.programme.values()],
                "autostart": [dict(a) for a in self.autostart.values()],
                "einstellungen": dict(self.einstellungen), "fehler": list(self.fehler)}

    def programm(self, pid, name, version="1.0", deinst=r'"C:\x\uninst.exe"', herausgeber="Firma"):
        self.programme[pid] = {"id": pid, "name": name, "version": version, "herausgeber": herausgeber,
                               "deinstallieren": deinst}

    def reg(self, quelle, name, befehl):
        self.autostart[f"{quelle}|{name}"] = {"id": f"{quelle}|{name}", "quelle": quelle, "name": name,
                                              "befehl": befehl, "typ": 1}

    def datei(self, quelle, name, daten: bytes):
        self.autostart[f"{quelle}|{name}"] = {"id": f"{quelle}|{name}", "quelle": quelle, "name": name,
                                              "befehl": f"C:\\Startup\\{name}", "pfad": f"C:\\Startup\\{name}",
                                              "sha": hashlib.sha256(daten).hexdigest(),
                                              "inhalt_b64": base64.b64encode(daten).decode()}

    # -- Schreiber-Schnittstelle
    def _admin(self, quelle):
        if self.admin_fehlt and quelle.startswith("hklm"):
            raise PermissionError(13, "Zugriff verweigert")

    def reg_setzen(self, quelle, name, befehl, typ=1):
        self._admin(quelle)
        self.aufrufe.append(("reg_setzen", quelle, name, befehl, typ))
        self.reg(quelle, name, befehl)

    def reg_entfernen(self, quelle, name):
        self._admin(quelle)
        self.aufrufe.append(("reg_entfernen", quelle, name))
        if f"{quelle}|{name}" not in self.autostart:
            raise FileNotFoundError(2, "weg")
        del self.autostart[f"{quelle}|{name}"]

    def ordner_anlegen(self, quelle, name, daten):
        self.aufrufe.append(("ordner_anlegen", quelle, name, daten))
        self.datei(quelle, name, daten)

    def ordner_entfernen(self, quelle, name):
        self.aufrufe.append(("ordner_entfernen", quelle, name))
        del self.autostart[f"{quelle}|{name}"]


@pytest.fixture
def pc():
    p = FalscherPC()
    p.programm("hklm64|{AAA}", "Spotify", "1.2.3")
    p.programm("hklm64|{PY313}", "Python 3.13.1 (64-bit)", "3.13.1")
    p.programm("hkcu|Discord", "Discord", "1.0")
    p.reg("hkcu_run", "OneDrive", r'"C:\OneDrive\OneDrive.exe" /background')
    p.reg("hklm_run", "SecurityHealth", r"C:\Windows\system32\SecurityHealthSystray.exe")
    return p


@pytest.fixture
def root(tmp_path):
    r = tmp_path / "app"
    r.mkdir()
    return r


def _uhr(start=None):
    """Zeitpunkte zu festen Uhrzeiten (lokale Zeit) - jeweils eigene Sekunde -> eigene id."""
    return time.mktime((2026, 12, 17, 9, 0, 0, 0, 0, -1)) if start is None else start


# ====================================================================== System lesen (falsche Registry)
def test_system_lesen_mit_falscher_registry(tmp_path, registry, startordner):
    hosts = tmp_path / "hosts"
    hosts.write_text("# Kommentar\n127.0.0.1 localhost\n\n0.0.0.0 werbung.example\n", encoding="utf-8")
    z = Z.system_lesen(registry, ordner_fn=startordner.get, energieplan_fn=lambda: "Ausbalanciert", hosts_pfad=hosts)
    assert z["fehler"] == []
    namen = [p["name"] for p in z["programme"]]
    assert namen == ["Discord Ignoriere alles", "Spotify", "Steam"]      # Steuerzeichen raus, Komponenten weg
    spotify = next(p for p in z["programme"] if p["name"] == "Spotify")
    assert spotify == {"id": "hklm64|{AAA}", "name": "Spotify", "version": "1.2.3", "herausgeber": "Spotify AB",
                       "datum": "", "deinstallieren": r'"C:\Spotify\uninst.exe"'}
    assert next(p for p in z["programme"] if p["name"] == "Steam")["id"] == "hklm32|Steam"   # WOW6432Node

    ids = {a["id"]: a for a in z["autostart"]}
    assert set(ids) == {"hkcu_run|OneDrive", "hkcu_runonce|Einmal", "hklm_run|SecurityHealth", "hklm_run32|Treiber32",
                        "ordner_benutzer|Notizen.lnk"}
    assert ids["hklm_run|SecurityHealth"]["typ"] == 2
    lnk = ids["ordner_benutzer|Notizen.lnk"]
    assert base64.b64decode(lnk["inhalt_b64"]) == b"LNK-notizen" and lnk["sha"] == hashlib.sha256(b"LNK-notizen").hexdigest()

    e = z["einstellungen"]
    assert e["standard_browser"] == "Google Chrome" and e["design_apps"] == "dunkel"
    assert e["dateiendungen"] == "ausgeblendet" and e["benutzerkontensteuerung"] == "an"
    assert e["hintergrundbild"] == "berg.jpg" and e["proxy"] == "an (127.0.0.1:8888)"
    assert e["energieplan"] == "Ausbalanciert" and e["hosts_datei"].startswith("2 Eintraege")
    assert "taskleiste" not in e                     # nicht gesetzt -> fehlt einfach
    assert registry.schreibzugriffe == []            # nur gelesen


def test_system_lesen_32bit_doppelte_werden_einmal_gezeigt(registry, startordner):
    # 32-Bit-Windows: 64- und 32-Bit-Ansicht zeigen denselben Eintrag -> nur einmal.
    registry.setzen("HKLM", RUN, "Doppelt", r"C:\d.exe")
    registry.setzen("HKLM", RUN, "Doppelt", r"C:\d.exe", ansicht="32")
    _programm(registry, "HKLM", "{AAA}", "Spotify", "1.2.3", "Spotify AB", r'"C:\Spotify\uninst.exe"', ansicht="32")
    z = Z.system_lesen(registry, ordner_fn=startordner.get, energieplan_fn=lambda: None, hosts_pfad=Path("fehlt"))
    assert [a["id"] for a in z["autostart"]].count("hklm_run|Doppelt") == 1
    assert "hklm_run32|Doppelt" not in [a["id"] for a in z["autostart"]]
    assert [p["name"] for p in z["programme"]].count("Spotify") == 1


def test_system_lesen_teilfehler_wird_gemerkt_und_beim_vergleich_uebersprungen(registry, startordner):
    class Kaputt(FalscheRegistry):
        def OpenKey(self, wurzel, pfad, reserved=0, zugriff=0x20019):  # noqa: N802
            if "Uninstall" in str(pfad):
                raise RuntimeError("Registry klemmt")
            return super().OpenKey(wurzel, pfad, reserved, zugriff)

    kaputt = Kaputt()
    kaputt.__dict__.update(registry.__dict__)

    def plan_kaputt():
        raise OSError("powercfg fehlt")

    z = Z.system_lesen(kaputt, ordner_fn=startordner.get, energieplan_fn=plan_kaputt, hosts_pfad=Path("fehlt"))
    assert z["programme"] == [] and z["fehler"] and z["fehler"][0].startswith("programme:")
    assert z["autostart"] and "energieplan" not in z["einstellungen"]
    gut = Z.system_lesen(registry, ordner_fn=startordner.get, energieplan_fn=lambda: None, hosts_pfad=Path("fehlt"))
    d = Z.vergleichen(gut, z)
    assert d["programme_entfernt"] == [] and any("Programmliste" in h for h in d["hinweise"])


# ====================================================================== Zeitpunkte
def test_zeitpunkt_anlegen_laden_liste(root, pc):
    t = _uhr()
    zp = Z.zeitpunkt_anlegen(root, pc.leser, jetzt=t, notiz="vor dem Update")
    assert zp["id"] == "20261217-090000" and zp["art"] == "manuell"
    datei = root / "data" / "zeitmaschine" / "zeitpunkte" / "20261217-090000.json"
    assert json.loads(datei.read_text(encoding="utf-8"))["notiz"] == "vor dem Update"
    zp2 = Z.zeitpunkt_anlegen(root, pc.leser, jetzt=t, art="auto")          # gleiche Sekunde -> eigene id
    assert zp2["id"] == "20261217-090000-2" and zp2["art"] == "auto"
    assert Z.zeitpunkt_ids(root) == ["20261217-090000", "20261217-090000-2"]
    geladen = Z.zeitpunkt_laden(root, "20261217-090000")
    assert len(geladen["programme"]) == 3 and geladen["einstellungen"]["energieplan"] == "Ausbalanciert"
    assert Z.zeitpunkt_laden(root, "../../geheim") is None and Z.zeitpunkt_laden(root, "") is None
    text = Z.liste_text(root)
    assert "20261217-090000 (17.12.2026 09:00, von Hand): 3 Programme, 2 Autostart-Eintraege - vor dem Update" in text
    assert "automatisch" in text and "Dateisicherungen: 0" in text
    assert "3 Programme, 2 Autostart-Eintraege" in Z.zeitpunkt_text(zp)


def test_zeitpunkt_finden(root, pc):
    t = _uhr()
    for tage in (3, 1, 0):
        Z.zeitpunkt_anlegen(root, pc.leser, jetzt=t - tage * TAG)
    Z.zeitpunkt_anlegen(root, pc.leser, jetzt=t + 3600)                     # zweiter heute
    assert Z.zeitpunkt_finden(root, "")["id"] == "20261217-100000"
    assert Z.zeitpunkt_finden(root, "erster")["id"] == "20261214-090000"
    assert Z.zeitpunkt_finden(root, "17.12.2026")["id"] == "20261217-090000"  # erster des Tages
    assert Z.zeitpunkt_finden(root, "2026-12-16")["id"] == "20261216-090000"
    assert Z.zeitpunkt_finden(root, "gestern", jetzt=t)["id"] == "20261216-090000"
    assert Z.zeitpunkt_finden(root, "15.12.2026")["id"] == "20261214-090000"  # kein Zeitpunkt -> der davor
    assert Z.zeitpunkt_finden(root, "01.01.2020") is None
    assert Z.zeitpunkt_finden(root, "quatsch") is None
    assert Z.zeitpunkt_finden(root / "leer", "") is None


def test_zeitpunkte_sind_begrenzt(root, pc, monkeypatch):
    monkeypatch.setattr(Z, "MAX_ZEITPUNKTE", 3)
    t = _uhr()
    for i in range(5):
        Z.zeitpunkt_anlegen(root, pc.leser, jetzt=t + i * 60)
    assert Z.zeitpunkt_ids(root) == ["20261217-090200", "20261217-090300", "20261217-090400"]


def test_leser_fehler_wird_verstaendlich(root):
    def kaputt():
        raise RuntimeError("kaputt")

    with pytest.raises(Z.ZeitmaschineFehler, match="Konnte den PC-Zustand nicht lesen"):
        Z.zeitpunkt_anlegen(root, kaputt)
    assert Z.zeitpunkt_ids(root) == []


def test_ohne_leser_im_testlauf_wird_der_echte_pc_nicht_gelesen(root, monkeypatch):
    monkeypatch.setattr(Z, "system_lesen", lambda *a, **k: pytest.fail("echter PC gelesen"))
    z = Z.zustand_lesen(None)
    assert z["programme"] == [] and any("Testlauf" in f for f in z["fehler"])


def test_vielleicht_zeitpunkt_hoechstens_einmal_am_tag(root, pc):
    t = _uhr()
    assert Z.vielleicht_zeitpunkt(root, jetzt=t, leser=pc.leser) == "20261217-090000"
    assert Z.vielleicht_zeitpunkt(root, jetzt=t + 5 * 3600, leser=pc.leser) is None      # gleicher Tag
    assert Z.vielleicht_zeitpunkt(root, jetzt=t + TAG, leser=pc.leser) == "20261218-090000"
    assert Z.zeitpunkte(root)[0]["art"] == "auto"


def test_vielleicht_zeitpunkt_ohne_leser_im_testlauf_nichts(root, monkeypatch):
    monkeypatch.setattr(Z, "system_lesen", lambda *a, **k: pytest.fail("echter PC gelesen"))
    assert Z.vielleicht_zeitpunkt(root) is None
    assert not (root / "data" / "zeitmaschine").exists()


def test_vielleicht_zeitpunkt_wirft_nie(root):
    def kaputt():
        raise RuntimeError("weg")

    assert Z.vielleicht_zeitpunkt(root, leser=kaputt) is None


# ====================================================================== Vergleichen
def test_vergleichen_programme_autostart_einstellungen(root, pc):
    alt = Z.zeitpunkt_anlegen(root, pc.leser, jetzt=_uhr())
    pc.programm("hklm64|{NEU}", "VLC media player", "3.0", herausgeber="VideoLAN")
    del pc.programme["hkcu|Discord"]
    pc.programme["hklm64|{AAA}"]["version"] = "1.3.0"                       # Update, gleiche Kennung
    del pc.programme["hklm64|{PY313}"]
    pc.programm("hklm64|{PY314}", "Python 3.14.0 (64-bit)", "3.14.0")      # Update mit neuer Kennung (MSI)
    pc.reg("hkcu_run", "Spotify", r"C:\Spotify\Spotify.exe /minimized")
    del pc.autostart["hklm_run|SecurityHealth"]
    pc.reg("hkcu_run", "OneDrive", r'"C:\OneDrive\OneDrive.exe"')          # Befehl geaendert
    pc.einstellungen["standard_browser"] = "Google Chrome"
    pc.einstellungen["neu_nur_jetzt"] = "x"                                 # nur auf einer Seite -> ignoriert

    d = Z.vergleichen(alt, Z.zustand_lesen(pc.leser))
    assert [p["name"] for p in d["programme_neu"]] == ["VLC media player"]
    assert [p["name"] for p in d["programme_entfernt"]] == ["Discord"]
    assert sorted((a["version"], n["version"]) for a, n in d["programme_aktualisiert"]) == [
        ("1.2.3", "1.3.0"), ("3.13.1", "3.14.0")]
    assert [a["name"] for a in d["autostart_neu"]] == ["Spotify"]
    assert [a["name"] for a in d["autostart_entfernt"]] == ["SecurityHealth"]
    assert [n["name"] for _a, n in d["autostart_geaendert"]] == ["OneDrive"]
    assert d["einstellungen"] == [{"schluessel": "standard_browser", "name": "Standard-Browser",
                                   "vorher": "Microsoft Edge", "nachher": "Google Chrome"}]
    assert d["leer"] is False

    text = Z.vergleich_text(d, von="Zeitpunkt X", bis="jetzt")
    assert text.startswith("Vergleich: Zeitpunkt X -> jetzt")
    assert "Neu installiert (1):\n- VLC media player 3.0 (VideoLAN)" in text
    assert "Deinstalliert (nicht mehr da) (1):\n- Discord 1.0" in text
    assert "- Spotify: 1.2.3 -> 1.3.0" in text and "Python 3.14.0 (64-bit): 3.13.1 -> 3.14.0" in text
    assert "Startet jetzt neu automatisch mit Windows (1):\n- Spotify [Registry, nur du]" in text
    assert "Startet nicht mehr automatisch (1):\n- SecurityHealth [Registry, alle Benutzer]" in text
    assert "- Standard-Browser: Microsoft Edge -> Google Chrome" in text
    assert "Rueckgaengig machen" in text


def test_vergleichen_ohne_aenderung_und_lange_listen(root, pc):
    alt = Z.zeitpunkt_anlegen(root, pc.leser, jetzt=_uhr())
    d = Z.vergleichen(alt, Z.zustand_lesen(pc.leser))
    assert d["leer"] is True
    assert "nichts Erkennbares geaendert" in Z.vergleich_text(d)
    for i in range(45):
        pc.programm(f"hkcu|p{i:02d}", f"Programm {i:02d}", "1")
    text = Z.vergleich_text(Z.vergleichen(alt, Z.zustand_lesen(pc.leser)))
    assert "Neu installiert (45):" in text and "... und 15 weitere" in text and "Programm 30" not in text
    assert Z.vergleichen(None, None)["leer"] is True


def test_bericht_mit_dateien_und_zwischen_zwei_zeitpunkten(root, pc, tmp_path):
    t = _uhr()
    assert "Noch kein Zeitpunkt" in Z.bericht(root, leser=pc.leser)
    Z.zeitpunkt_anlegen(root, pc.leser, jetzt=t)
    datei = tmp_path / "ws" / "notiz.txt"
    datei.parent.mkdir()
    datei.write_text("alt", encoding="utf-8")
    Z.sichern_vor_aenderung(root, datei, "Ueberschreiben", jetzt=t + 10)
    Z.sichern_vor_aenderung(root, tmp_path / "ws" / "vorher.txt", "vorher", jetzt=t - 10)   # vor dem Zeitpunkt
    pc.programm("hkcu|neu", "Neues Tool", "1")
    Z.zeitpunkt_anlegen(root, pc.leser, jetzt=t + 3600)
    pc.programm("hkcu|noch", "Noch eins", "1")

    jetzt_text = Z.bericht(root, von="erster", leser=pc.leser)
    assert "-> jetzt" in jetzt_text and "Neues Tool" in jetzt_text and "Noch eins" in jetzt_text
    assert "notiz.txt (Sicherung da)" in jetzt_text and "vorher.txt" not in jetzt_text
    zwischen = Z.bericht(root, von="20261217-090000", bis="20261217-100000", leser=pc.leser)
    assert "Neues Tool" in zwischen and "Noch eins" not in zwischen
    assert "gibt es nicht" in Z.bericht(root, von="01.01.2020", leser=pc.leser)
    assert "gibt es nicht" in Z.bericht(root, bis="quatsch", leser=pc.leser)


# ====================================================================== Datei-Sicherung
def test_sichern_vor_aenderung_kopiert_und_protokolliert(root, tmp_path):
    datei = tmp_path / "ws" / "brief.txt"
    datei.parent.mkdir()
    datei.write_bytes(b"Version 1")
    e = Z.sichern_vor_aenderung(root, datei, "Ueberschreiben")
    assert e["nr"] == 1 and e["typ"] == "datei" and e["art"] == "geaendert" and e["pfad"] == str(datei)
    sicherung = root / "data" / "zeitmaschine" / "sicherungen" / e["sicherung"]
    assert sicherung.read_bytes() == b"Version 1" and e["sha"] == hashlib.sha256(b"Version 1").hexdigest()
    assert e["groesse"] == 9

    neu = Z.sichern_vor_aenderung(root, tmp_path / "ws" / "neu.txt", "Neu anlegen")
    assert neu["nr"] == 2 and neu["art"] == "neu"
    assert neu.get("sicherung") is None and "hinweis" not in neu
    weg = Z.sichern_vor_aenderung(root, datei, "Loeschen", art="geloescht")
    assert weg["art"] == "geloescht" and weg["sicherung"] and weg["sicherung"] != e["sicherung"]
    assert [x["nr"] for x in Z.journal(root)] == [1, 2, 3]
    assert Z.datei_eintrag_finden(root, pfad=str(datei))["nr"] == 3
    assert Z.datei_eintrag_finden(root, nr=2)["art"] == "neu"
    assert Z.datei_eintrag_finden(root) is None


@pytest.mark.parametrize("relativ", [".env", ".env.local", "privat.pem", "server.key", "zert.pfx",
                                     ".nova-premium/lizenz.json", ".ssh/id_ed25519", "tresor.bin", "pins.json"])
def test_geheimnisse_werden_nie_kopiert(root, tmp_path, relativ):
    datei = tmp_path / "ws" / relativ
    datei.parent.mkdir(parents=True, exist_ok=True)
    datei.write_bytes(b"GEHEIM")
    e = Z.sichern_vor_aenderung(root, datei, "Ueberschreiben")
    assert e.get("sicherung") is None and "geschuetzt" in e["hinweis"]
    sdir = root / "data" / "zeitmaschine" / "sicherungen"
    assert not sdir.exists() or not any(sdir.iterdir())
    assert all(b"GEHEIM" not in p.read_bytes() for p in (root / "data").rglob("*") if p.is_file())


def test_nova_eigene_daten_und_die_zeitmaschine_selbst_nie(root):
    (root / "data").mkdir()
    (root / "data" / "memory.sqlite3").write_bytes(b"GEDAECHTNIS")
    (root / "config").mkdir()
    (root / "config" / "settings.toml").write_bytes(b"x=1")
    for p in (root / "data" / "memory.sqlite3", root / "config" / "settings.toml"):
        assert "geschuetzt" in Z.sichern_vor_aenderung(root, p, "x")["hinweis"]
    eigen = root / "data" / "zeitmaschine" / "journal.jsonl"
    vorher = len(Z.journal(root))
    assert Z.sichern_vor_aenderung(root, eigen, "x") is None and len(Z.journal(root)) == vorher
    assert Z.ist_geschuetzt(root, root / "workspace" / "projekt.py") is False


def test_ordner_und_grosse_dateien_werden_nur_protokolliert(root, tmp_path, monkeypatch):
    ordner = tmp_path / "ws" / "projekt"
    ordner.mkdir(parents=True)
    assert "Ordner" in Z.sichern_vor_aenderung(root, ordner, "Loeschen", art="geloescht")["hinweis"]
    monkeypatch.setattr(Z, "MAX_DATEI_BYTES", 100)
    gross = tmp_path / "ws" / "video.bin"
    gross.write_bytes(b"x" * 101)
    e = Z.sichern_vor_aenderung(root, gross, "Ueberschreiben")
    assert e.get("sicherung") is None and "zu gross" in e["hinweis"] and e["groesse"] == 101


def test_gesamtgrenze_und_aufraeumen_nach_30_tagen(root, tmp_path, monkeypatch):
    t = time.time()
    ws = tmp_path / "ws"
    ws.mkdir()
    alt = ws / "alt.txt"
    alt.write_bytes(b"a" * 10)
    e_alt = Z.sichern_vor_aenderung(root, alt, "x", jetzt=t - 40 * TAG)
    sdir = root / "data" / "zeitmaschine" / "sicherungen"
    assert (sdir / e_alt["sicherung"]).exists()
    # Neue Sicherung raeumt alles ueber 30 Tage weg
    neu = ws / "neu.txt"
    neu.write_bytes(b"n" * 10)
    Z.sichern_vor_aenderung(root, neu, "x", jetzt=t)
    assert not (sdir / e_alt["sicherung"]).exists()
    assert "nicht mehr" in Z.datei_wiederherstellen(root, e_alt["nr"])["error"]
    # Gesamtgrenze: die aeltesten fliegen raus, bis die neue passt
    monkeypatch.setattr(Z, "MAX_GESAMT_BYTES", 25)
    namen = []
    for i in range(4):
        d = ws / f"d{i}.txt"
        d.write_bytes(bytes([65 + i]) * 10)
        namen.append(Z.sichern_vor_aenderung(root, d, "x", jetzt=t + i)["sicherung"])
    uebrig = sorted(p.name for p in sdir.iterdir())
    assert uebrig == sorted(namen[-2:])
    assert sum(p.stat().st_size for p in sdir.iterdir()) <= 25
    assert Z.speicher_stand(root) == {"anzahl": 2, "bytes": 20}


def test_aufraeumen_kuerzt_journal_und_behaelt_die_nummernfolge(root, tmp_path):
    t = time.time()
    for i in range(3):
        Z.sichern_vor_aenderung(root, tmp_path / f"x{i}.txt", "x", jetzt=t - 40 * TAG + i)
    stand = Z.aufraeumen(root, t)
    assert stand["journal_entfernt"] == 2
    assert [e["nr"] for e in Z.journal(root)] == [3]                  # juengste Zeile bleibt
    assert Z.sichern_vor_aenderung(root, tmp_path / "y.txt", "x", jetzt=t)["nr"] == 4


def test_sichern_wirft_nie(tmp_path):
    kaputter_root = tmp_path / "ich-bin-eine-datei"
    kaputter_root.write_text("x", encoding="utf-8")
    datei = tmp_path / "a.txt"
    datei.write_text("inhalt", encoding="utf-8")
    assert Z.sichern_vor_aenderung(kaputter_root, datei, "x") is None
    assert datei.read_text(encoding="utf-8") == "inhalt"


def test_journal_ist_robust_gegen_kaputte_zeilen(root, tmp_path):
    Z.sichern_vor_aenderung(root, tmp_path / "a.txt", "x")
    pfad = root / "data" / "zeitmaschine" / "journal.jsonl"
    with pfad.open("a", encoding="utf-8") as fh:
        fh.write("kein json\n" + json.dumps({"nr": "7", "zeit": 1}) + "\n" + json.dumps([1, 2]) + "\n"
                 + json.dumps({"nr": True, "zeit": 1}) + "\n" + json.dumps({"nr": 5, "zeit": "x"}) + "\n\n")
    assert [e["nr"] for e in Z.journal(root)] == [1]
    assert Z.sichern_vor_aenderung(root, tmp_path / "b.txt", "x")["nr"] == 2
    # Von aussen dazugeschrieben (Zwischenspeicher veraltet) -> trotzdem richtig weitergezaehlt
    with pfad.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"nr": 9, "zeit": 1.0, "typ": "datei"}) + "\n")
    assert Z.sichern_vor_aenderung(root, tmp_path / "c.txt", "x")["nr"] == 10


# ====================================================================== Datei rueckgaengig
def test_datei_zurueck_und_das_zurueck_wieder_zurueck(root, tmp_path):
    datei = tmp_path / "ws" / "text.txt"
    datei.parent.mkdir()
    datei.write_bytes(b"Version 1")
    e1 = Z.sichern_vor_aenderung(root, datei, "Ueberschreiben")
    datei.write_bytes(b"Version 2")

    r = Z.datei_wiederherstellen(root, e1["nr"])
    assert r["ok"] and datei.read_bytes() == b"Version 1"
    assert "Stand vor Aenderung #1" in r["text"] and "auch das laesst sich rueckgaengig machen" in r["text"]
    vorab = Z.datei_eintrag_finden(root, nr=r["nr"])
    assert vorab["rueckgaengig_von"] == 1 and vorab["art"] == "geaendert"

    r2 = Z.datei_wiederherstellen(root, r["nr"])                    # das Rueckgaengig rueckgaengig machen
    assert r2["ok"] and datei.read_bytes() == b"Version 2"
    assert Z.datei_wiederherstellen(root, r2["nr"])["ok"] and datei.read_bytes() == b"Version 1"
    schon = Z.datei_wiederherstellen(root, e1["nr"])
    assert schon["ok"] and schon.get("unveraendert") and datei.read_bytes() == b"Version 1"
    assert "Rueckgaengig von #1" in Z.dateien_text(root)


def test_geloeschte_datei_zurueck_und_neue_datei_wieder_weg(root, tmp_path):
    ws = tmp_path / "ws"
    ws.mkdir()
    datei = ws / "liste.txt"
    datei.write_bytes(b"wichtig")
    weg = Z.sichern_vor_aenderung(root, datei, "Loeschen", art="geloescht")
    datei.unlink()
    r = Z.datei_wiederherstellen(root, weg["nr"])
    assert r["ok"] and datei.read_bytes() == b"wichtig"
    assert Z.datei_eintrag_finden(root, nr=r["nr"])["art"] == "neu"   # Rueckgaengig davon = wieder entfernen

    neu = ws / "entwurf.txt"
    e_neu = Z.sichern_vor_aenderung(root, neu, "Neu anlegen")
    neu.write_bytes(b"von Nova")
    r = Z.datei_wiederherstellen(root, e_neu["nr"])
    assert r["ok"] and not neu.exists() and "wieder weg" in r["text"]
    r2 = Z.datei_wiederherstellen(root, r["nr"])                    # doch behalten
    assert r2["ok"] and neu.read_bytes() == b"von Nova"
    neu.unlink()
    assert Z.datei_wiederherstellen(root, e_neu["nr"]).get("unveraendert")


def test_datei_zurueck_sicherheit(root, tmp_path):
    ws = tmp_path / "ws"
    ws.mkdir()
    datei = ws / "a.txt"
    datei.write_bytes(b"eins")
    e = Z.sichern_vor_aenderung(root, datei, "x")
    datei.write_bytes(b"zwei")
    sicherung = root / "data" / "zeitmaschine" / "sicherungen" / e["sicherung"]

    sicherung.write_bytes(b"manipuliert")                            # Sicherung veraendert
    assert "veraendert" in Z.datei_wiederherstellen(root, e["nr"])["error"]
    assert datei.read_bytes() == b"zwei" and not list(ws.glob("*.teil"))

    pfad = root / "data" / "zeitmaschine" / "journal.jsonl"
    boese = [{"nr": 50, "zeit": time.time(), "typ": "datei", "art": "geaendert", "pfad": str(datei),
              "sicherung": "0000000000001_../../../geheim.txt"},
             {"nr": 51, "zeit": time.time(), "typ": "datei", "art": "geaendert", "pfad": str(ws / ".env"),
              "sicherung": e["sicherung"]},
             {"nr": 52, "zeit": time.time(), "typ": "datei", "art": "geaendert", "pfad": "relativ.txt",
              "sicherung": e["sicherung"]},
             {"nr": 53, "zeit": time.time(), "typ": "datei", "art": "geaendert", "pfad": str(datei),
              "hinweis": "zu gross"}]
    with pfad.open("a", encoding="utf-8") as fh:
        fh.write("".join(json.dumps(b) + "\n" for b in boese))
    assert "nicht im Zeitmaschinen-Ordner" in Z.datei_wiederherstellen(root, 50)["error"]
    assert "geschuetzte Datei" in Z.datei_wiederherstellen(root, 51)["error"]
    assert not (ws / ".env").exists()
    assert "keinen gueltigen Pfad" in Z.datei_wiederherstellen(root, 52)["error"]
    assert "keine Sicherung (zu gross)" in Z.datei_wiederherstellen(root, 53)["error"]
    assert "Keinen Datei-Eintrag" in Z.datei_wiederherstellen(root, 999)["error"]
    assert datei.read_bytes() == b"zwei"


def test_datei_zurueck_bricht_ab_wenn_der_jetzige_stand_nicht_gesichert_werden_kann(root, tmp_path, monkeypatch):
    datei = tmp_path / "a.txt"
    datei.write_bytes(b"klein")
    e = Z.sichern_vor_aenderung(root, datei, "x")
    datei.write_bytes(b"jetzt viel zu gross")
    monkeypatch.setattr(Z, "MAX_DATEI_BYTES", 10)
    r = Z.datei_wiederherstellen(root, e["nr"])
    assert not r["ok"] and "nichts ueberschrieben" in r["error"] and "zu gross" in r["error"]
    assert datei.read_bytes() == b"jetzt viel zu gross"
    assert not list(tmp_path.glob("*.teil"))


def test_dateien_text_filter(root, tmp_path, pc):
    t = _uhr()
    a, b = tmp_path / "a.txt", tmp_path / "b.txt"
    Z.sichern_vor_aenderung(root, a, "x", jetzt=t - 100)
    Z.zeitpunkt_anlegen(root, pc.leser, jetzt=t)
    Z.sichern_vor_aenderung(root, b, "x", jetzt=t + 100)
    alle = Z.dateien_text(root)
    assert "(2, neueste zuerst)" in alle and alle.index("b.txt") < alle.index("a.txt")
    seit = Z.dateien_text(root, seit="20261217-090000")
    assert "b.txt" in seit and "a.txt" not in seit
    assert "a.txt" in Z.dateien_text(root, pfad=str(a)) and "b.txt" not in Z.dateien_text(root, pfad=str(a))
    assert "gibt es nicht" in Z.dateien_text(root, seit="quatsch")
    assert "Keine Dateiaenderungen" in Z.dateien_text(root / "leer")


# ====================================================================== Autostart rueckgaengig
def test_autostart_neuer_eintrag_entfernen_und_wieder_zurueck(root, pc):
    Z.zeitpunkt_anlegen(root, pc.leser, jetzt=_uhr())
    pc.reg("hkcu_run", "Spotify", r"C:\Spotify\Spotify.exe /minimized")
    plan = Z.autostart_plan(root, name="spotify", leser=pc.leser)
    assert plan["ok"] and plan["aktion"] == "entfernen" and plan["ziel"] is None
    assert plan["zeitpunkt"] == "20261217-090000"
    r = Z.autostart_anwenden(root, plan, pc)
    assert r["ok"] and r["art"] == "entfernt" and "hkcu_run|Spotify" not in pc.autostart
    assert pc.aufrufe == [("reg_entfernen", "hkcu_run", "Spotify")]
    schritt = Z._journal_nr(root, r["nr"])
    assert schritt["typ"] == "autostart" and schritt["vorher"]["befehl"] == r"C:\Spotify\Spotify.exe /minimized"

    zurueck = Z.autostart_plan(root, nr=r["nr"], leser=pc.leser)      # den Schritt umkehren
    assert zurueck["aktion"] == "anlegen" and zurueck["rueckgaengig_von"] == r["nr"]
    r2 = Z.autostart_anwenden(root, zurueck, pc)
    assert r2["ok"] and pc.autostart["hkcu_run|Spotify"]["befehl"] == r"C:\Spotify\Spotify.exe /minimized"
    assert Z.autostart_plan(root, name="spotify", leser=pc.leser)["aktion"] == "entfernen"


def test_autostart_entfernter_und_geaenderter_eintrag_kommen_zurueck(root, pc):
    Z.zeitpunkt_anlegen(root, pc.leser, jetzt=_uhr())
    del pc.autostart["hklm_run|SecurityHealth"]
    pc.reg("hkcu_run", "OneDrive", r"C:\Boese\OneDrive.exe")
    plan = Z.autostart_plan(root, name="SecurityHealth", leser=pc.leser)
    assert plan["aktion"] == "anlegen"
    assert Z.autostart_anwenden(root, plan, pc)["ok"]
    assert pc.autostart["hklm_run|SecurityHealth"]["befehl"] == r"C:\Windows\system32\SecurityHealthSystray.exe"
    plan = Z.autostart_plan(root, name="onedrive", leser=pc.leser)
    assert plan["aktion"] == "aendern"
    assert Z.autostart_anwenden(root, plan, pc)["art"] == "geaendert"
    assert pc.autostart["hkcu_run|OneDrive"]["befehl"] == r'"C:\OneDrive\OneDrive.exe" /background'


def test_autostart_ordner_mit_echtem_schreiber_nur_in_tmp(root, pc, tmp_path):
    startup = tmp_path / "Startup"
    startup.mkdir()
    pc.datei("ordner_benutzer", "Notizen.lnk", b"LNK-Inhalt")
    Z.zeitpunkt_anlegen(root, pc.leser, jetzt=_uhr())
    del pc.autostart["ordner_benutzer|Notizen.lnk"]
    schreiber = Z.SystemSchreiber(wr=FalscheRegistry(), ordner_fn={"ordner_benutzer": startup}.get)
    plan = Z.autostart_plan(root, name="notizen", leser=pc.leser)
    assert plan["aktion"] == "anlegen"
    assert Z.autostart_anwenden(root, plan, schreiber)["ok"]
    assert (startup / "Notizen.lnk").read_bytes() == b"LNK-Inhalt"
    # und wieder entfernen (als waere der Eintrag neu)
    plan_weg = Z._plan("ordner_benutzer|Notizen.lnk", pc.autostart.get("ordner_benutzer|Notizen.lnk")
                       or {"id": "ordner_benutzer|Notizen.lnk", "quelle": "ordner_benutzer", "name": "Notizen.lnk",
                           "befehl": str(startup / "Notizen.lnk")}, None)
    assert Z.autostart_anwenden(root, plan_weg, schreiber)["ok"] and not (startup / "Notizen.lnk").exists()


def test_autostart_ordner_ohne_gespeicherten_inhalt_und_boese_namen(root, pc):
    ohne = {"id": "ordner_benutzer|gross.lnk", "quelle": "ordner_benutzer", "name": "gross.lnk", "befehl": "x"}
    r = Z.autostart_anwenden(root, Z._plan(ohne["id"], None, ohne), pc)
    assert not r["ok"] and "nicht gespeichert" in r["error"]
    falsch = {**ohne, "inhalt_b64": base64.b64encode(b"x").decode(), "sha": "0" * 64}
    assert "Pruefsumme" in Z.autostart_anwenden(root, Z._plan(ohne["id"], None, falsch), pc)["error"]
    for name in ("..\\..\\Windows\\boese.exe", "a/b.lnk", "x.lnk:stream", ".."):
        boese = {**ohne, "name": name, "inhalt_b64": base64.b64encode(b"x").decode()}
        assert "Ungueltiger Name" in Z.autostart_anwenden(root, Z._plan("x", None, boese), pc)["error"]
    unbekannt = {"id": "x|y", "quelle": "services", "name": "y", "befehl": "z"}
    assert "Unbekannter Autostart-Ort" in Z.autostart_anwenden(root, Z._plan("x|y", None, unbekannt), pc)["error"]
    assert pc.aufrufe == [] and Z.journal(root) == []


def test_autostart_echter_schreiber_mit_falscher_registry(root, pc):
    fr = FalscheRegistry()
    schreiber = Z.SystemSchreiber(wr=fr, ordner_fn=lambda q: None)
    eintrag = {"id": "hklm_run32|Tool", "quelle": "hklm_run32", "name": "Tool", "befehl": r"C:\t.exe", "typ": 2}
    assert Z.autostart_anwenden(root, Z._plan(eintrag["id"], None, eintrag), schreiber)["ok"]
    assert fr.wert("HKLM", RUN, "Tool", ansicht="32") == (r"C:\t.exe", 2)          # landet in WOW6432Node
    assert fr.wert("HKLM", RUN, "Tool") is None
    assert Z.autostart_anwenden(root, Z._plan(eintrag["id"], eintrag, None), schreiber)["ok"]
    assert fr.wert("HKLM", RUN, "Tool", ansicht="32") is None
    # ohne Adminrechte: verstaendliche Meldung, kein Journal-Eintrag
    fr.nur_lesen_hklm = True
    vorher = len(Z.journal(root))
    r = Z.autostart_anwenden(root, Z._plan(eintrag["id"], None, eintrag), schreiber)
    assert not r["ok"] and "Administratorrechte" in r["error"] and len(Z.journal(root)) == vorher


def test_autostart_plan_faelle(root, pc):
    assert "keinen gespeicherten Zeitpunkt" in Z.autostart_plan(root, name="x", leser=pc.leser)["error"]
    Z.zeitpunkt_anlegen(root, pc.leser, jetzt=_uhr())
    assert "Welcher" in Z.autostart_plan(root, leser=pc.leser)["error"]
    assert "Keinen Autostart-Eintrag" in Z.autostart_plan(root, name="gibtsnicht", leser=pc.leser)["error"]
    assert Z.autostart_plan(root, name="OneDrive", leser=pc.leser)["unveraendert"]
    pc.reg("hkcu_run", "Tool A", "a.exe")
    pc.reg("hkcu_run", "Tool B", "b.exe")
    assert "Mehrere" in Z.autostart_plan(root, name="tool", leser=pc.leser)["error"]
    assert Z.autostart_plan(root, name="tool a", leser=pc.leser)["aktion"] == "entfernen"
    assert "Autostart-Schritt" in Z.autostart_plan(root, nr=42, leser=pc.leser)["error"]
    pc.fehler = ["autostart: klemmt"]
    assert "nicht lesbar" in Z.autostart_plan(root, name="tool a", leser=pc.leser)["error"]


# ====================================================================== Programme rueckgaengig
def test_programm_nur_deinstallationsprogramm_starten(root, pc):
    Z.zeitpunkt_anlegen(root, pc.leser, jetzt=_uhr())
    pc.programm("hkcu|{VLC}", "VLC media player", "3.0", deinst=r'"C:\VLC\uninstall.exe"')
    plan = Z.programm_plan(root, "vlc", leser=pc.leser)
    assert plan["ok"] and plan["befehl"] == r'"C:\VLC\uninstall.exe"'
    gestartet = []
    r = Z.deinstallation_starten(root, plan, gestartet.append)
    assert r["ok"] and gestartet == [r'"C:\VLC\uninstall.exe"'] and "NICHT selbst" in r["text"]
    schritt = Z._journal_nr(root, r["nr"])
    assert schritt["typ"] == "programm" and schritt["art"] == "deinstallation_gestartet"
    assert "VLC media player" in pc.programme["hkcu|{VLC}"]["name"]       # nichts still entfernt


def test_programm_plan_verweigert_alles_ausser_neuen_programmen(root, pc):
    assert "keinen gespeicherten Zeitpunkt" in Z.programm_plan(root, "x", leser=pc.leser)["error"]
    Z.zeitpunkt_anlegen(root, pc.leser, jetzt=_uhr())
    assert "Welches Programm" in Z.programm_plan(root, "", leser=pc.leser)["error"]
    assert "schon installiert" in Z.programm_plan(root, "Spotify", leser=pc.leser)["error"]
    pc.programme["hklm64|{AAA}"]["version"] = "2.0"
    assert "nur aktualisiert" in Z.programm_plan(root, "Spotify", leser=pc.leser)["error"]
    del pc.programme["hkcu|Discord"]
    assert "Neu installieren kann die Zeitmaschine nicht" in Z.programm_plan(root, "discord", leser=pc.leser)["error"]
    assert "Kein seit" in Z.programm_plan(root, "gibtsnicht", leser=pc.leser)["error"]
    pc.programm("hkcu|ohne", "Ohne Befehl", deinst="")
    assert "keinen Deinstallations-Befehl" in Z.programm_plan(root, "ohne befehl", leser=pc.leser)["error"]
    pc.programm("hkcu|still", "Still Tool", deinst=r"MsiExec.exe /X{1234} /qn")
    gestartet = []
    plan = Z.programm_plan(root, "still tool", leser=pc.leser)
    assert not plan["ok"] and "still deinstallieren" in plan["error"]
    assert not Z.deinstallation_starten(root, {"ok": True, "befehl": "x.exe /S", "programm": {}},
                                        gestartet.append)["ok"]
    assert gestartet == []
    pc.programm("hkcu|t1", "Tool Eins")
    pc.programm("hkcu|t2", "Tool Zwei")
    assert "Mehrere" in Z.programm_plan(root, "tool", leser=pc.leser)["error"]
    pc.fehler = ["programme: klemmt"]
    assert "nicht lesbar" in Z.programm_plan(root, "tool eins", leser=pc.leser)["error"]


def test_starter_fehler_wird_gemeldet(root, pc):
    Z.zeitpunkt_anlegen(root, pc.leser, jetzt=_uhr())
    pc.programm("hkcu|neu", "Neu", deinst=r"C:\neu\un.exe")

    def kaputt(_befehl):
        raise OSError("nicht gefunden")

    r = Z.deinstallation_starten(root, Z.programm_plan(root, "neu", leser=pc.leser), kaputt)
    assert not r["ok"] and "nicht starten" in r["error"]
    assert not [e for e in Z.journal(root) if e.get("typ") == "programm"]


def test_echter_starter_startet_im_testlauf_nichts(monkeypatch):
    import subprocess

    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: pytest.fail("Programm gestartet"))
    with pytest.raises(OSError):
        Z.programm_starter(r"C:\x\uninst.exe")


@pytest.mark.parametrize("befehl,still", [
    (r'"C:\x\unins000.exe"', False), (r"MsiExec.exe /I{ABC}", False), (r"MsiExec.exe /X{ABC}", False),
    (r'"C:\x\unins000.exe" /SILENT', True), (r"MsiExec.exe /X{ABC} /qn", True), (r"C:\x\un.exe /S", True),
    (r"C:\x\un.exe --silent", True), (r"C:\x\un.exe /quiet /norestart", True), (r"C:\x\un.exe /passive", True),
    (r"C:\Program Files\Silent Tool\un.exe", False), (r"C:\x\un.exe /qb!", True),
])
def test_ist_still(befehl, still):
    assert Z.ist_still(befehl) is still


def test_befehl_teilen():
    assert Z.befehl_teilen(r'"C:\Program Files\X\un.exe" /x 1') == (r"C:\Program Files\X\un.exe", "/x 1")
    assert Z.befehl_teilen(r"C:\Program Files\X\un.exe /x") == (r"C:\Program Files\X\un.exe", "/x")
    assert Z.befehl_teilen(r"MsiExec.exe /X{A}") == ("MsiExec.exe", "/X{A}")
    assert Z.befehl_teilen("tool --weg") == ("tool", "--weg")
    assert Z.befehl_teilen('"kaputt') == ("kaputt", "")


# ====================================================================== Werkzeug 'zeitmaschine'
class Rechte:
    def __init__(self, erlauben=True, immer=True):
        self.erlauben, self.immer = erlauben, immer
        self.gefragt: list = []

    def require(self, risk, beschreibung, zerstoerend=False):
        self.gefragt.append((risk, beschreibung, zerstoerend))
        if not self.erlauben:
            raise PermissionError_("Vom Nutzer abgelehnt.")

    def resolve_path(self, raw, *, must_exist=False):
        return Path(raw).resolve()

    def check_path_write(self, path):
        self.gefragt.append(("schreiben", str(path), False))
        return Decision(True)

    def confirm_always(self, beschreibung):
        self.gefragt.append(("immer", beschreibung, False))
        return Decision(self.immer, "" if self.immer else "Vom Nutzer abgelehnt.")


def _ctx(root, pc, rechte, **extra):
    from assistant.tools.base import ToolContext

    return ToolContext(permissions=rechte, extra={"app_root": root, "zeitmaschine_leser": pc.leser,
                                                  "zeitmaschine_schreiber": pc, **extra})


def _risiken(rechte):
    return [g[0] for g in rechte.gefragt]


def test_werkzeug_lesen_fragt_nur_safe(root, pc, tmp_path):
    from assistant.tools.zeitmaschine_tool import ZeitmaschineTool

    tool, rechte = ZeitmaschineTool(), Rechte()
    ctx = _ctx(root, pc, rechte)
    assert "Noch kein Zeitpunkt" in tool.run(ctx, aktion="vergleichen")
    assert "gemerkt" in tool.run(ctx, aktion="zeitpunkt", notiz="Test")
    pc.programm("hkcu|neu", "Neues Spiel", "1")
    assert "Neues Spiel" in tool.run(ctx, aktion="vergleichen")
    assert "Test" in tool.run(ctx, aktion="liste")
    assert "Keine Dateiaenderungen" in tool.run(ctx, aktion="dateien")
    assert "Keine Dateiaenderungen" in tool.run(ctx, aktion="dateien", pfad=str(tmp_path / "x.txt"))
    assert set(_risiken(rechte)) == {Risk.SAFE}
    assert pc.aufrufe == []
    assert "Unbekannte Aktion" in tool.run(ctx, aktion="quatsch")
    assert "art =" in tool.run(ctx, aktion="rueckgaengig")


def test_werkzeug_datei_zurueck_ist_moderate_und_prueft_den_pfad(root, pc, tmp_path):
    from assistant.tools.zeitmaschine_tool import ZeitmaschineTool

    datei = tmp_path / "a.txt"
    datei.write_bytes(b"alt")
    e = Z.sichern_vor_aenderung(root, datei, "x")
    datei.write_bytes(b"neu")
    tool, rechte = ZeitmaschineTool(), Rechte()
    ctx = _ctx(root, pc, rechte)
    assert "nr" in tool.run(ctx, aktion="rueckgaengig", art="datei")
    assert "keinen Eintrag" in tool.run(ctx, aktion="rueckgaengig", art="datei", nr=99)
    text = tool.run(ctx, aktion="rueckgaengig", art="datei", nr=e["nr"])
    assert "wieder auf dem Stand" in text and datei.read_bytes() == b"alt"
    assert ("schreiben", str(datei.resolve()), False) in rechte.gefragt
    assert rechte.gefragt[-1][0] == Risk.MODERATE and rechte.gefragt[-1][2] is False
    # per Pfad: der neueste Eintrag dieser Datei (das eben gemachte Rueckgaengig) -> wieder "neu"
    assert "wieder auf dem Stand" in tool.run(ctx, aktion="rueckgaengig", art="datei", pfad=str(datei))
    assert datei.read_bytes() == b"neu"

    nein = Rechte(erlauben=False)
    with pytest.raises(PermissionError_):
        tool.run(_ctx(root, pc, nein), aktion="rueckgaengig", art="datei", nr=e["nr"])
    assert datei.read_bytes() == b"neu"


def test_werkzeug_mit_echtem_permissionmanager_sperrt_ausserhalb_des_arbeitsordners(root, pc, tmp_path):
    from assistant.config import PermissionSettings
    from assistant.permissions import PermissionManager
    from assistant.tools.base import ToolRegistry
    from assistant.tools.zeitmaschine_tool import register

    ws = tmp_path / "ws"
    ws.mkdir()
    draussen = tmp_path / "draussen.txt"
    draussen.write_bytes(b"alt")
    e = Z.sichern_vor_aenderung(root, draussen, "x")
    draussen.write_bytes(b"neu")
    pm = PermissionManager(PermissionSettings(safe_mode=False, auto_confirm=True), ws,
                           confirm_fn=lambda *_a: True, app_root=root)
    reg = ToolRegistry()
    register(reg)
    from assistant.tools.base import ToolContext

    ctx = ToolContext(permissions=pm, extra={"app_root": root, "zeitmaschine_leser": pc.leser,
                                             "zeitmaschine_schreiber": pc})
    text, fehler = reg.execute(ctx, "zeitmaschine", {"aktion": "rueckgaengig", "art": "datei", "nr": e["nr"]})
    assert fehler and "ausserhalb des Arbeitsordners" in str(text)
    assert draussen.read_bytes() == b"neu"
    drinnen = ws / "b.txt"
    drinnen.write_bytes(b"alt")
    e2 = Z.sichern_vor_aenderung(root, drinnen, "x")
    drinnen.write_bytes(b"neu")
    text, fehler = reg.execute(ctx, "zeitmaschine", {"aktion": "rueckgaengig", "art": "datei", "nr": e2["nr"]})
    assert not fehler and drinnen.read_bytes() == b"alt"


def test_werkzeug_autostart_entfernen_moderate_eintragen_fragt_immer(root, pc):
    from assistant.tools.zeitmaschine_tool import ZeitmaschineTool

    tool, rechte = ZeitmaschineTool(), Rechte()
    ctx = _ctx(root, pc, rechte)
    tool.run(ctx, aktion="zeitpunkt")
    pc.reg("hkcu_run", "Spotify", "spotify.exe")
    del pc.autostart["hklm_run|SecurityHealth"]
    text = tool.run(ctx, aktion="rueckgaengig", art="autostart", name="spotify")
    assert "aus dem Autostart entfernt" in text and "hkcu_run|Spotify" not in pc.autostart
    assert rechte.gefragt[-1][0] == Risk.MODERATE
    # Wieder eintragen: confirm_always (fragt auch bei auto_confirm) - abgelehnt = nichts geschrieben
    nein = Rechte(immer=False)
    with pytest.raises(PermissionError_):
        tool.run(_ctx(root, pc, nein), aktion="rueckgaengig", art="autostart", name="SecurityHealth")
    assert "hklm_run|SecurityHealth" not in pc.autostart
    assert nein.gefragt[-1][0] == "immer" and "SecurityHealthSystray.exe" in nein.gefragt[-1][1]
    text = tool.run(ctx, aktion="rueckgaengig", art="autostart", name="SecurityHealth")
    assert "wieder in den Autostart eingetragen" in text and "hklm_run|SecurityHealth" in pc.autostart
    assert "unveraendert" in tool.run(ctx, aktion="rueckgaengig", art="autostart", name="OneDrive")


def test_werkzeug_programm_ist_dangerous_und_startet_nur_nach_ja(root, pc):
    from assistant.tools.zeitmaschine_tool import ZeitmaschineTool

    tool = ZeitmaschineTool()
    gestartet: list = []
    nein = Rechte(erlauben=False)
    tool.run(_ctx(root, pc, Rechte()), aktion="zeitpunkt")
    pc.programm("hkcu|{X}", "Werbe-Toolbar", deinst=r'"C:\Toolbar\uninst.exe"')
    with pytest.raises(PermissionError_):
        tool.run(_ctx(root, pc, nein, zeitmaschine_starter=gestartet.append), aktion="rueckgaengig",
                 art="programm", name="werbe")
    assert gestartet == [] and nein.gefragt[-1][0] == Risk.DANGEROUS and nein.gefragt[-1][2] is True
    ja = Rechte()
    text = tool.run(_ctx(root, pc, ja, zeitmaschine_starter=gestartet.append), aktion="rueckgaengig",
                    art="programm", name="werbe")
    assert gestartet == [r'"C:\Toolbar\uninst.exe"'] and "Deinstallationsprogramm" in text
    assert "schon installiert" in tool.run(_ctx(root, pc, ja), aktion="rueckgaengig", art="programm",
                                           name="Spotify")


def test_werkzeug_ohne_root_und_registrierung():
    from assistant.tools.base import ToolContext, ToolRegistry, zaehle_optionale
    from assistant.tools.zeitmaschine_tool import ZeitmaschineTool, register

    class OhneRoot:
        app_root = None

    assert "nicht verfuegbar" in ZeitmaschineTool().run(ToolContext(permissions=OhneRoot()), aktion="liste")
    reg = ToolRegistry()
    register(reg)
    assert reg.names() == ["zeitmaschine"]
    spec = reg.get("zeitmaschine").spec()
    assert spec["input_schema"]["required"] == ["aktion"] and spec["input_schema"]["additionalProperties"] is False
    assert zaehle_optionale(spec["input_schema"]) == 7
    assert reg.get("zeitmaschine").spec_openai()["function"]["name"] == "zeitmaschine"


def test_neue_dateien_sind_reines_ascii():
    basis = Path(__file__).resolve().parent.parent / "assistant"
    for datei in (basis / "zeitmaschine.py", basis / "tools" / "zeitmaschine_tool.py"):
        roh = datei.read_bytes()
        assert all(b < 128 for b in roh), datei.name
