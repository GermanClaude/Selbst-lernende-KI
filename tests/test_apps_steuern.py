"""Apps bedienen fuer jedes Modell - ohne echte Fenster (Attrappe statt PowerShell)."""
import base64
import json
import subprocess
import sys
from types import SimpleNamespace

import pytest

from assistant import windows_steuerung as W
from assistant.config import PermissionSettings
from assistant.permissions import PermissionManager
from assistant.tools import ToolContext, build_registry
from assistant.tools import apps

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows-Werkzeuge")


def _ctx(tmp_path, gefragt=None, safe=False):
    def confirm(m, r):
        if gefragt is not None:
            gefragt.append(m)
        return True
    pm = PermissionManager(PermissionSettings(safe_mode=safe, auto_confirm=False), tmp_path, confirm_fn=confirm)
    return ToolContext(permissions=pm, memory=None, extra={"app_root": tmp_path, "ki_name": lambda: "Nova"})


class Liste(list):
    pass


@pytest.fixture
def aufrufe2(monkeypatch):
    liste = Liste()
    liste.antworten = {}

    def fake(skript, argumente, timeout=W.TIMEOUT, ki_name="Nova"):
        liste.append((skript, argumente))
        a = liste.antworten.get(skript)
        if isinstance(a, Exception):
            raise a
        return a if a is not None else {"ok": True}
    monkeypatch.setattr(W, "ausfuehren", fake)
    return liste


def test_alle_werkzeuge_fuer_jedes_modell():
    reg = build_registry()
    namen = {"fenster", "app_bedienen", "programm_starten", "bildschirm_text", "maus", "tasten", "zwischenablage",
             "prozesse"}
    assert namen <= set(reg.names())
    openai = {s["function"]["name"] for s in reg.specs_openai()}          # DeepSeek, Gemini, Ollama ...
    assert namen <= openai


def test_angaben_gehen_nie_in_den_skripttext(monkeypatch):
    gesehen = {}

    def lauf(befehl, **kw):
        gesehen["befehl"], gesehen["env"] = befehl, kw["env"]
        return SimpleNamespace(returncode=0, stdout=b'{"ok": true}', stderr=b"")
    boese = "'; Remove-Item C:\\ -Recurse; '"
    W.ausfuehren("bedienen", {"aktion": "klicken", "element": boese}, lauf=lauf, ki_name="Nova")
    lader = base64.b64decode(gesehen["befehl"][-1]).decode("utf-16-le")
    assert lader == W._LADER                                  # auf der Befehlszeile nur der kleine Lader
    skript = gesehen["env"]["NOVA_SKRIPT"]
    assert skript.startswith(W._VORSPANN) and skript.endswith(W.SKRIPTE["bedienen"])
    assert boese not in skript and "Remove-Item" not in skript
    assert len(" ".join(gesehen["befehl"])) < 2000           # weit unter der Windows-Grenze (32 767 Zeichen)
    args = json.loads(gesehen["env"]["NOVA_ARGS"])
    assert args["element"] == boese and "Nova" in args["eigen_titel"]
    assert not any(k.endswith("_API_KEY") for k in gesehen["env"])


def test_fehlermeldung_wird_lesbar():
    clixml = ('#< CLIXML\n<Objs><S S="Error">Kein Fenster gefunden, das \'x\' heisst._x000D__x000A_</S>'
              '<S S="Error">In Zeile:12 Zeichen:5 + throw ...</S></Objs>').encode()

    def lauf(befehl, **kw):
        return SimpleNamespace(returncode=1, stdout=b"", stderr=clixml)
    with pytest.raises(W.SteuerFehler) as fehler:
        W.ausfuehren("fenster", {"aktion": "fokus"}, lauf=lauf)
    assert str(fehler.value) == "Kein Fenster gefunden, das 'x' heisst."


def test_elemente_als_text(tmp_path, aufrufe2):
    aufrufe2.antworten["bedienen"] = {"fenster": "Rechner", "gesamt": 3, "elemente": [
        {"nr": 1, "typ": "Button", "name": "Sieben", "id": "num7Button"},
        {"nr": 2, "typ": "Edit", "name": "Suche", "wert": "hallo"},
        {"nr": 3, "typ": "Edit", "name": "Kennwort", "passwort": True}]}
    out, _ = build_registry().execute(_ctx(tmp_path), "app_bedienen", {"aktion": "elemente", "fenster": "Rechner"})
    assert "[1] Button 'Sieben' id=num7Button" in out and "= 'hallo'" in out and "(Passwortfeld)" in out


def test_klicken_fragt_mit_klarem_text(tmp_path, aufrufe2):
    aufrufe2.antworten["bedienen"] = {"ok": True, "element": "Speichern", "typ": "Button", "wie": "invoke"}
    gefragt = []
    out, _ = build_registry().execute(_ctx(tmp_path, gefragt), "app_bedienen",
                                      {"aktion": "klicken", "fenster": "Editor", "element": "Speichern"})
    assert "Erledigt" in out and gefragt and "Editor" in gefragt[0] and "Speichern" in gefragt[0]
    assert aufrufe2[-1][1]["element"] == "Speichern" and "nr" not in aufrufe2[-1][1]


def test_tippen_nie_ins_eigene_fenster(tmp_path, aufrufe2, monkeypatch):
    monkeypatch.setattr(W, "eigenes_fenster_vorne", lambda name="Nova": True)
    out, _ = build_registry().execute(_ctx(tmp_path), "tasten", {"aktion": "tippen", "text": "/stuetzraeder alles\n"})
    assert "eigenes Fenster" in out and aufrufe2 == []


def test_maus_nie_ins_eigene_fenster(tmp_path, aufrufe2, monkeypatch):
    monkeypatch.setattr(W, "punkt_im_eigenen_fenster", lambda x, y, name="Nova": True)
    out, _ = build_registry().execute(_ctx(tmp_path), "maus", {"aktion": "klicken", "x": 10, "y": 10})
    assert "eigenes Fenster" in out and aufrufe2 == []


def test_alte_werkzeuge_auch_geschuetzt(tmp_path, monkeypatch):
    monkeypatch.setattr(W, "eigenes_fenster_vorne", lambda name="Nova": True)
    out, _ = build_registry().execute(_ctx(tmp_path), "tastatur_tippen", {"text": "/stuetzraeder alles"})
    assert "eigenes Fenster" in out


def test_gefaehrliches_nur_ohne_stuetzraeder(tmp_path, aufrufe2):
    out, _ = build_registry().execute(_ctx(tmp_path, safe=True), "prozesse", {"aktion": "beenden", "pid": 1234})
    assert aufrufe2 == [] and "safe_mode" in out


def test_bildschirm_text_und_zwischenablage_schwaerzen(tmp_path, aufrufe2):
    aufrufe2.antworten["ocr"] = {"zeilen": [{"text": "Passwort: hunter2geheim", "x": 5, "y": 6}]}
    out, _ = build_registry().execute(_ctx(tmp_path), "bildschirm_text", {"aktion": "lesen"})
    assert "hunter2geheim" not in out and "(5, 6)" in out
    aufrufe2.antworten["zwischenablage"] = {"text": "sk-ant-api03-abcdefghijklmnopqrstuvwxyz123456"}
    out, _ = build_registry().execute(_ctx(tmp_path), "zwischenablage", {"aktion": "lesen"})
    assert "abcdefghijklmnop" not in out


def test_fehler_wird_freundlich(tmp_path, aufrufe2):
    aufrufe2.antworten["fenster"] = W.SteuerFehler("Kein Fenster gefunden, das 'Spotify' heisst.")
    out, _ = build_registry().execute(_ctx(tmp_path), "fenster", {"aktion": "fokus", "fenster": "Spotify"})
    assert out.startswith("Ging nicht: Kein Fenster")


@pytest.mark.parametrize("skript", sorted(W.SKRIPTE))
def test_powershell_skripte_ohne_syntaxfehler(skript, tmp_path):
    """Nur pruefen (Parser), nichts ausfuehren - es oeffnet sich kein Fenster."""
    datei = tmp_path / "s.ps1"
    datei.write_text(W._VORSPANN + W.SKRIPTE[skript], encoding="utf-8-sig")
    pruefung = ("$f=$null; [void][System.Management.Automation.Language.Parser]::ParseFile($args[0],[ref]$null,[ref]$f);"
                " $f | ForEach-Object { $_.Message + ' @' + $_.Extent.StartLineNumber }")
    r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", pruefung, str(datei)],
                       capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    assert r.stdout.strip() == "", r.stdout


# -- Bildschirmaufnahme fuer die Texterkennung: mss statt PowerShell-GDI (Defender-AMSI-Fehlalarm) ----
def _env_args(gesehen):
    return json.loads(gesehen["env"]["NOVA_ARGS"])


def test_ocr_nutzt_mss_statt_gdi_screenshot(monkeypatch, tmp_path):
    # mss-Aufnahme vortaeuschen: eine echte (leere) PNG-Datei, die ausfuehren danach aufraeumen soll.
    fake_png = tmp_path / "shot.png"
    fake_png.write_bytes(b"\x89PNG\r\n")
    monkeypatch.setattr(W, "_mss_screenshot_png", lambda bereich: (str(fake_png), [-1920, 0, 5360, 1440]))
    gesehen = {}

    def lauf(befehl, **kw):
        gesehen["env"] = kw["env"]
        gesehen["png_da_waehrend_lauf"] = fake_png.exists()
        return SimpleNamespace(returncode=0, stdout=b'{"zeilen": []}', stderr=b"")

    W.ausfuehren("ocr", {"aktion": "lesen"}, lauf=lauf)
    args = _env_args(gesehen)
    assert args["bildpfad"] == str(fake_png) and args["bereich"] == [-1920, 0, 5360, 1440]
    assert gesehen["png_da_waehrend_lauf"] is True       # PowerShell bekommt das Bild
    assert not fake_png.exists()                          # danach aufgeraeumt


def test_ocr_faellt_auf_powershell_zurueck_ohne_mss(monkeypatch):
    monkeypatch.setattr(W, "_mss_screenshot_png", lambda bereich: None)   # mss fehlt / Panne
    gesehen = {}

    def lauf(befehl, **kw):
        gesehen["env"] = kw["env"]
        return SimpleNamespace(returncode=0, stdout=b'{"zeilen": []}', stderr=b"")

    W.ausfuehren("ocr", {"aktion": "lesen"}, lauf=lauf)
    assert "bildpfad" not in _env_args(gesehen)           # dann nutzt das Skript CopyFromScreen


def test_nicht_ocr_bekommt_keinen_bildpfad(monkeypatch):
    def nie(bereich):
        raise AssertionError("mss darf nur fuer OCR aufgenommen werden")
    monkeypatch.setattr(W, "_mss_screenshot_png", nie)
    gesehen = {}

    def lauf(befehl, **kw):
        gesehen["env"] = kw["env"]
        return SimpleNamespace(returncode=0, stdout=b'{"ok": true}', stderr=b"")

    W.ausfuehren("maus", {"aktion": "bewegen", "x": 1, "y": 2}, lauf=lauf)
    assert "bildpfad" not in _env_args(gesehen)


def test_mss_screenshot_erzeugt_echtes_png():
    pytest.importorskip("mss")
    r = W._mss_screenshot_png(None)
    if r is None:
        pytest.skip("kein Bildschirm fuer mss (z.B. headless)")
    pfad, bereich = r
    try:
        import os
        assert os.path.getsize(pfad) > 100          # echte PNG-Daten
        assert len(bereich) == 4 and bereich[2] > 0 and bereich[3] > 0
        assert open(pfad, "rb").read(4) == b"\x89PNG"
    finally:
        import os
        try:
            os.remove(pfad)
        except OSError:
            pass


def test_schritte_in_einem_aufruf(tmp_path, aufrufe2, monkeypatch):
    """aktion 'schritte': mehrere Klicks/Eingaben in EINEM Aufruf (spart Modell-Runden); am Ende kommen
    die aktuellen Elemente zurueck, und es wird nur EINMAL gefragt."""
    # Je Schritt eine Backend-Antwort, am Ende die Element-Liste:
    folgen = iter([
        {"ok": True, "element": "Einstellungen", "typ": "MenuItem", "wie": "invoke"},
        {"ok": True, "element": "Dunkel", "typ": "MenuItem", "wie": "invoke"},
        {"fenster": "OpenCode", "gesamt": 1, "elemente": [{"nr": 1, "typ": "Button", "name": "Fertig"}]},
    ])

    def fake(skript, argumente, timeout=W.TIMEOUT, ki_name="Nova"):
        aufrufe2.append((skript, argumente))
        return next(folgen)
    monkeypatch.setattr(W, "ausfuehren", fake)
    gefragt = []
    out, _ = build_registry().execute(_ctx(tmp_path, gefragt), "app_bedienen", {
        "aktion": "schritte", "fenster": "OpenCode",
        "schritte": [{"aktion": "klicken", "element": "Einstellungen"},
                     {"aktion": "klicken", "element": "Dunkel"}]})
    assert "Alle 2 Schritte erledigt" in out
    assert "Fenster 'OpenCode' - 1 Elemente" in out and "[1] Button 'Fertig'" in out
    assert len(gefragt) == 1 and "2 Schritte" in gefragt[0]      # nur EINE Rueckfrage
    # 2 Klicks + 1 Elemente-Abruf = 3 Backend-Aufrufe
    bedien = [a for a in aufrufe2 if a[0] == "bedienen"]
    assert len(bedien) == 3 and bedien[-1][1]["aktion"] == "elemente"


def test_schritte_bricht_bei_fehler_ab(tmp_path, aufrufe2, monkeypatch):
    folgen = iter([
        {"ok": True, "element": "Menue", "typ": "MenuItem", "wie": "invoke"},
        W.SteuerFehler("Element 'Dunkel' nicht gefunden"),
        {"fenster": "OpenCode", "gesamt": 0, "elemente": []},
    ])

    def fake(skript, argumente, timeout=W.TIMEOUT, ki_name="Nova"):
        aufrufe2.append((skript, argumente))
        v = next(folgen)
        if isinstance(v, Exception):
            raise v
        return v
    monkeypatch.setattr(W, "ausfuehren", fake)
    out, _ = build_registry().execute(_ctx(tmp_path), "app_bedienen", {
        "aktion": "schritte", "fenster": "OpenCode",
        "schritte": [{"aktion": "klicken", "element": "Menue"},
                     {"aktion": "klicken", "element": "Dunkel"},
                     {"aktion": "klicken", "element": "Speichern"}]})
    assert "Schritt 2" in out and "FEHLER" in out and "Abgebrochen nach Schritt 1" in out
    assert "Schritt 3" not in out.split("Abgebrochen")[0]        # dritter Schritt lief nicht
    assert "Elemente" in out                                     # trotzdem die aktuelle Lage


def test_schritte_unerlaubte_aktion(tmp_path, aufrufe2):
    out, _ = build_registry().execute(_ctx(tmp_path), "app_bedienen", {
        "aktion": "schritte", "schritte": [{"aktion": "lesen", "element": "x"}]})
    assert "geht hier nicht" in out
