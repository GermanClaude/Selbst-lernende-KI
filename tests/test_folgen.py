"""Folgenabschaetzung (18.12.2026, nach dem Avast-Vorfall auf dem PC der Eltern): Nova warnt vor Eingriffen in den
Windows-Start (auch im Modus "alles"), legt vorher einen Wiederherstellungspunkt an und prueft vor jedem Neustart,
ob Treiber-Reste den Start verhindern wuerden. Alles mit nachgebauter Registry - nichts am echten System."""
from __future__ import annotations

import pytest

from assistant import folgen as F
from assistant.config import PermissionSettings
from assistant.permissions import PermissionError_, PermissionManager
from assistant.tools.base import ToolContext

SR = r"C:\Windows"
DISK = F.KLASSEN + r"\{4d36e967-e325-11ce-bfc1-08002be10318}"
KBD = F.KLASSEN + r"\{4d36e96b-e325-11ce-bfc1-08002be10318}"


class Reg:
    """Nachgebaute Registry (Pfade relativ zu HKLM, wie in folgen.Registry)."""

    def __init__(self, schluessel: dict):
        self.s = {k.lower(): (k, dict(v)) for k, v in schluessel.items()}

    def unterschluessel(self, pfad):
        p = pfad.lower() + "\\"
        namen = {e[0][len(p):].split("\\")[0] for k, e in self.s.items() if k.startswith(p)}
        return sorted(namen)

    def werte(self, pfad):
        e = self.s.get(pfad.lower())
        return None if e is None else dict(e[1])

    def setzen_liste(self, pfad, name, liste):
        self.s[pfad.lower()][1][name] = list(liste)


def _avast_pc(**extra):
    """Genau der Zustand vom PC der Eltern: Avast-Filter haengen noch, der Treiber ist weg."""
    s = {
        DISK: {"Class": "DiskDrive", "UpperFilters": ["partmgr", "aswArDisk"]},
        KBD: {"Class": "Keyboard", "UpperFilters": ["aswKbd", "kbdclass"]},
        F.DIENSTE + r"\partmgr": {"Type": 1, "Start": 0, "ErrorControl": 3, "ImagePath": r"System32\drivers\partmgr.sys"},
        F.DIENSTE + r"\kbdclass": {"Type": 1, "Start": 3, "ImagePath": r"\SystemRoot\System32\drivers\kbdclass.sys"},
        F.DIENSTE + r"\aswKbd": {"Type": 1, "Start": 1, "DeleteFlag": 1},
        F.SESSION: {},
    }
    s.update(extra)
    return Reg(s)


DATEIEN = {SR.lower() + r"\system32\drivers\partmgr.sys", SR.lower() + r"\system32\drivers\kbdclass.sys",
           SR.lower() + r"\system32\drivers\aswkbd.sys"}


def _da(pfad):
    return pfad.lower() in DATEIEN


# ------------------------------------------------------------------ Einschaetzen
@pytest.mark.parametrize("befehl, art", [
    ("sc delete aswArDisk", "start"),
    ("sc.exe config aswSP start= disabled", "start"),
    ("pnputil /delete-driver oem42.inf /uninstall /force", "start"),
    (r'reg add "HKLM\SYSTEM\CurrentControlSet\Control\Class\{4d36e967-e325-11ce-bfc1-08002be10318}" /v UpperFilters '
     r"/t REG_MULTI_SZ /d partmgr /f", "start"),
    (r"del /f C:\Windows\System32\drivers\aswArDisk.sys", "start"),
    (r"Remove-Item C:\Windows\System32\drivers\aswSP.sys -Force", "start"),
    ("bcdedit /set {default} recoveryenabled No", "start"),
    ("vssadmin delete shadows /all /quiet", "rettung"),
    (r'"C:\Program Files\Avast Software\Avast\setup\instup.exe" /control_panel /uninstall', "sicherheit"),
    ("avastclear.exe", "sicherheit"),
    ("AvastClear.exe /clear", "sicherheit"),
    ("shutdown /r /t 0", "neustart"),
    ("Restart-Computer -Force", "neustart"),
    ("shutdown /a", None),
    ("dir C:\\Windows", None),
    (r"reg query HKLM\SYSTEM\CurrentControlSet\Control\Class /s /f asw /d", None),
    ("copy model.sys backup", None),
    ("del notizen.txt", None),
    ("python -m pytest -q", None),
    ("git status", None),
    ("Get-Service | Where-Object Status -eq Running", None),
])
def test_befehl_einschaetzen(befehl, art):
    folge = F.befehl_einschaetzen(befehl)
    assert (folge.art if folge else None) == art


def test_programm_einschaetzen():
    assert F.programm_einschaetzen("Avast Free Antivirus").art == "sicherheit"
    assert F.programm_einschaetzen("AVG AntiVirus FREE").art == "sicherheit"
    assert F.programm_einschaetzen("Oracle VM VirtualBox 7.0.14").art == "start"
    assert F.programm_einschaetzen("Mozilla Firefox (x64 de)") is None
    assert F.programm_einschaetzen("Average Calculator") is None
    frage = F.programm_einschaetzen("Avast Free Antivirus").frage("Deinstallationsprogramm starten")
    assert "Folgenabsch\u00e4tzung" in frage and "Wiederherstellungspunkt" in frage and "Trotzdem" in frage


# ------------------------------------------------------------------ Neustart-Check
def test_neustart_check_findet_den_avast_fall():
    befunde = F.neustart_pruefen(reg=_avast_pc(), datei_da=_da, systemroot=SR)
    blocker = F.blockierend(befunde)
    namen = {(b["name"], b["liste"]) for b in blocker if b["art"] == "filter"}
    assert namen == {("aswArDisk", "UpperFilters"), ("aswKbd", "UpperFilters")}
    text = F.befunde_text(befunde)
    assert "aswArDisk" in text and "Festplatten" in text and "NICHT MEHR" in text
    assert "Tastatur" in text and "reparieren" in text


def test_reparieren_entfernt_nur_den_haengenden_eintrag():
    reg = _avast_pc()
    for b in F.blockierend(F.neustart_pruefen(reg=reg, datei_da=_da, systemroot=SR)):
        F.filter_entfernen(b, reg=reg)
    assert reg.werte(DISK)["UpperFilters"] == ["partmgr"]
    assert reg.werte(KBD)["UpperFilters"] == ["kbdclass"]
    assert F.neustart_pruefen(reg=reg, datei_da=_da, systemroot=SR) == []
    with pytest.raises(ValueError):
        F.filter_entfernen({"art": "starttreiber", "name": "x"}, reg=reg)


def test_neustart_check_kennt_geloeschte_und_abgeschaltete_treiber():
    datei = SR + r"\System32\drivers\aswArDisk.sys"
    reg = _avast_pc(**{
        F.DIENSTE + r"\aswArDisk": {"Type": 1, "Start": 0, "ErrorControl": 1},
        F.SESSION: {"PendingFileRenameOperations": ["\\??\\" + datei, "", r"\??\C:\temp\x.tmp", ""]},
    })
    befunde = F.neustart_pruefen(reg=reg, datei_da=lambda p: True, systemroot=SR)
    disk = [b for b in befunde if b.get("name") == "aswArDisk" and b["art"] == "filter"]
    assert disk and "beim Neustart gel\u00f6scht" in disk[0]["text"] and disk[0]["schwere"] == "blockiert"
    start = [b for b in befunde if b["art"] == "starttreiber" and b["name"] == "aswArDisk"]
    assert start and start[0]["schwere"] == "warnung"           # ErrorControl 1: startet trotzdem
    reg2 = _avast_pc(**{F.DIENSTE + r"\aswArDisk": {"Type": 1, "Start": 4}})
    assert any("abgeschaltet" in b["text"] for b in F.neustart_pruefen(reg=reg2, datei_da=lambda p: True,
                                                                       systemroot=SR))


def test_kritischer_starttreiber_ohne_datei_blockiert():
    reg = Reg({F.DIENSTE + r"\speicher": {"Type": 1, "Start": 0, "ErrorControl": 3,
                                          "ImagePath": r"System32\drivers\speicher.sys"},
               F.DIENSTE + r"\egal": {"Type": 16, "Start": 2, "ImagePath": r"C:\fehlt.exe"},
               F.DIENSTE + r"\manuell": {"Type": 1, "Start": 3}})
    befunde = F.neustart_pruefen(reg=reg, datei_da=lambda p: False, systemroot=SR)
    assert [(b["name"], b["schwere"]) for b in befunde] == [("speicher", "blockiert")]


def test_bilddatei_schreibweisen():
    assert F.bilddatei("x", None, SR) == SR + r"\System32\drivers\x.sys"
    assert F.bilddatei("x", r"\SystemRoot\System32\drivers\y.sys", SR) == SR + r"\System32\drivers\y.sys"
    assert F.bilddatei("x", r"system32\DRIVERS\z.sys", SR) == SR + r"\system32\DRIVERS\z.sys"
    assert F.bilddatei("x", r"\??\D:\Treiber\a.sys", SR) == r"D:\Treiber\a.sys"
    assert F.bilddatei("x", r"%SystemRoot%\System32\drivers\b.sys", SR) == SR + r"\System32\drivers\b.sys"


# ------------------------------------------------------------------ Rechte-Pruefung
_ALLES = dict(rechte_modus="alles", safe_mode=False, auto_confirm=True, allow_full_filesystem=True, vollzugriff=True)


def _pm(tmp_path, antwort=True, **extra):
    gefragt = []

    def confirm(text, risk):
        gefragt.append(text)
        return antwort

    einst = dict(_ALLES)
    einst.update(extra)
    pm = PermissionManager(PermissionSettings(**einst), tmp_path, confirm_fn=confirm)
    pm.neustart_pruefer = lambda: []
    return pm, gefragt


def test_auch_im_modus_alles_wird_vor_startgefaehrdenden_befehlen_gewarnt(tmp_path):
    pm, gefragt = _pm(tmp_path, antwort=False)
    d = pm.check_shell("sc delete aswArDisk")
    assert not d.allowed and "Folgenabsch" in d.reason
    assert len(gefragt) == 1 and "NICHT MEHR STARTET" in gefragt[0] and "Wiederherstellungspunkt" in gefragt[0]
    pm2, gefragt2 = _pm(tmp_path, antwort=True)
    assert pm2.check_shell("sc delete aswArDisk").allowed and len(gefragt2) == 1
    assert pm2.check_shell("dir").allowed and len(gefragt2) == 1          # harmloses: weiter ohne Frage


def test_folgen_warnen_aus_ist_der_alte_stand(tmp_path):
    pm, gefragt = _pm(tmp_path, folgen_warnen=False)
    assert pm.check_shell("sc delete aswArDisk").allowed and gefragt == []


def test_im_afk_nie_auch_mit_vollmacht(tmp_path):
    pm, gefragt = _pm(tmp_path, antwort=True)
    pm.begin_away()
    assert pm.afk_handlungsfrei()
    d = pm.check_shell("bcdedit /set {default} recoveryenabled No")
    assert not d.allowed and "AFK" in d.reason and gefragt == []


def test_neustart_nur_nach_check(tmp_path):
    befund = {"art": "filter", "schwere": "blockiert", "name": "aswArDisk", "klasse": DISK, "liste": "UpperFilters",
              "text": "Der Filter \u201easwArDisk\u201c h\u00e4ngt noch an \u201eFestplatten\u201c ..."}
    pm, gefragt = _pm(tmp_path, antwort=False)
    pm.neustart_pruefer = lambda: [befund]
    d = pm.check_shell("shutdown /r /t 0")
    assert not d.allowed and "reparieren" in d.reason and "NICHT MEHR" in gefragt[0]
    pm.neustart_pruefer = lambda: []
    assert pm.check_shell("shutdown /r /t 0").allowed          # nichts gefunden: Modus "alles" fragt nicht
    assert len(gefragt) == 1


def test_herunterfahren_werkzeug_prueft_vorher(tmp_path, monkeypatch):
    import os

    from assistant.tools import herunterfahren as H

    aufrufe = []
    monkeypatch.setattr(H, "_shutdown", lambda args: (aufrufe.append(args), (True, ""))[1])
    monkeypatch.setattr(os, "name", "nt")
    pm, gefragt = _pm(tmp_path, antwort=False)
    pm.neustart_pruefer = lambda: [{"art": "filter", "schwere": "blockiert", "name": "aswKbd", "text": "Tastatur"}]
    antwort = H.HerunterfahrenTool().run(ToolContext(permissions=pm), aktion="neustart", in_minuten=0)
    assert "Nicht neu gestartet" in antwort and aufrufe == [] and len(gefragt) == 1
    pm.neustart_pruefer = lambda: []
    antwort = H.HerunterfahrenTool().run(ToolContext(permissions=pm), aktion="neustart", in_minuten=0)
    assert "startet neu" in antwort and aufrufe and aufrufe[0][0] == "/r"


def test_deinstallation_von_sicherheitssoftware_warnt(tmp_path):
    from assistant.tools.zeitmaschine_tool import ZeitmaschineTool

    class Z:
        gestartet = []

        @staticmethod
        def programm_plan(root, name, zeitpunkt="", leser=None):
            return {"ok": True, "programm": {"name": name}, "befehl": "uninstall.exe"}

        @staticmethod
        def deinstallation_starten(root, plan, starter):
            Z.gestartet.append(plan["programm"]["name"])
            return {"ok": True, "text": "Deinstallationsprogramm gestartet."}

    pm, gefragt = _pm(tmp_path, antwort=False)
    ctx = ToolContext(permissions=pm)
    with pytest.raises(PermissionError_):
        ZeitmaschineTool._programm(ctx, Z, tmp_path, "Avast Free Antivirus", "", None)
    assert Z.gestartet == [] and "Sicherheitsprogramm" in gefragt[0]
    pm2, gefragt2 = _pm(tmp_path, antwort=True)
    text = ZeitmaschineTool._programm(ToolContext(permissions=pm2), Z, tmp_path, "Avast Free Antivirus", "", None)
    assert Z.gestartet == ["Avast Free Antivirus"] and "neustart_pruefen" in text
    text = ZeitmaschineTool._programm(ToolContext(permissions=pm2), Z, tmp_path, "Mozilla Firefox", "", None)
    assert len(gefragt2) == 1 and "Folgenabschaetzung" not in text      # normales Programm: wie bisher


# ------------------------------------------------------------------ Werkzeug + Vorsorge
def test_werkzeug_prueft_und_repariert(tmp_path):
    from assistant.tools.folgen_tool import FolgenTool

    pm, _ = _pm(tmp_path)
    reg = _avast_pc()
    ctx = ToolContext(permissions=pm, extra={"folgen_registry": reg, "folgen_datei_da": _da})
    tool = FolgenTool()
    assert "aswArDisk" in tool.run(ctx, "neustart_pruefen")
    assert "Sicherheitsprogramm" in tool.run(ctx, "einschaetzen", text="Avast Free Antivirus")
    assert "Keine besonderen Folgen" in tool.run(ctx, "einschaetzen", text="git status")
    antwort = tool.run(ctx, "reparieren")
    assert "alles in Ordnung" in antwort
    assert reg.werte(DISK)["UpperFilters"] == ["partmgr"] and reg.werte(KBD)["UpperFilters"] == ["kbdclass"]
    assert "nichts zu reparieren" in tool.run(ctx, "reparieren")
    assert "Testlauf" in tool.run(ctx, "wiederherstellungspunkt")


def test_vorsorge_hoechstens_alle_30_minuten(monkeypatch):
    monkeypatch.setitem(F._letzter_punkt, "zeit", 0.0)
    aufrufe = []

    def anlegen(text):
        aufrufe.append(text)
        return True, "Wiederherstellungspunkt angelegt."

    assert F.vorsorge("Treiber entfernen", anlegen=anlegen) == "Vorsorge: Wiederherstellungspunkt angelegt."
    F.vorsorge("noch was", anlegen=anlegen)
    assert aufrufe == ["Treiber entfernen"]
    monkeypatch.setitem(F._letzter_punkt, "zeit", 0.0)
    assert "trotzdem" in F.vorsorge("x", anlegen=lambda t: (False, "Systemwiederherstellung ist aus."))
    assert F.vorsorge("im Testlauf ohne echtes System") == ""     # ohne Einspeisung: nichts am echten PC


def test_wiederherstellungspunkt_meldungen(monkeypatch):
    import subprocess
    import sys

    monkeypatch.setattr(sys, "platform", "win32")

    def lauf(stdout="", stderr="", rc=0):
        return lambda *a, **k: subprocess.CompletedProcess(a, rc, stdout, stderr)

    assert F.wiederherstellungspunkt("x", run=lauf("OK")) == (True, "Wiederherstellungspunkt angelegt.")
    ok, text = F.wiederherstellungspunkt("x", run=lauf("WARNUNG: ... within the past 1440 minutes"))
    assert ok and "schon" in text
    ok, text = F.wiederherstellungspunkt("x", run=lauf("", "Access is denied", 1))
    assert not ok and "Administrator" in text
