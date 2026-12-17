"""Hintergrund-Modus Stufe 2: Apps bedienen ohne echte Maus/Tastatur und ohne Fenster nach vorne zu holen.

Die Werkzeuge geben das Merkmal 'hintergrund' an das PowerShell-Skript weiter; das Skript nutzt dann
Bedienungshilfen bzw. Fenster-Nachrichten (PostMessage) statt Maus/Tastatur. Alles mit Attrappe - kein echtes
Fenster, keine echte Eingabe."""
import sys
from types import SimpleNamespace

import pytest

from assistant import windows_steuerung as W
from assistant.config import PermissionSettings
from assistant.permissions import PermissionManager
from assistant.tools import ToolContext
from assistant.tools import apps

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows-Werkzeuge")


def _ctx(tmp_path, hintergrund):
    pm = PermissionManager(PermissionSettings(safe_mode=False, auto_confirm=False), tmp_path,
                           confirm_fn=lambda m, r: True)
    config = SimpleNamespace(conversation=SimpleNamespace(hintergrund_modus=hintergrund))
    return ToolContext(permissions=pm, memory=None,
                       extra={"app_root": tmp_path, "ki_name": lambda: "Nova", "config": config})


@pytest.fixture
def aufrufe(monkeypatch):
    liste = []

    def fake(skript, argumente, timeout=W.TIMEOUT, ki_name="Nova"):
        liste.append((skript, argumente))
        return {"ok": True, "element": "Senden", "typ": "Button", "wie": "nachricht"}
    monkeypatch.setattr(W, "ausfuehren", fake)
    return liste


def test_bedienen_gibt_hintergrund_weiter(tmp_path, aufrufe):
    t = apps.AppBedienenTool()
    antwort = t.run(_ctx(tmp_path, True), aktion="klicken", fenster="Editor", element="Senden")
    assert aufrufe[-1][1]["hintergrund"] is True
    assert "im Hintergrund" in antwort and "lesen" in antwort
    t.run(_ctx(tmp_path, False), aktion="klicken", fenster="Editor", element="Senden")
    assert "hintergrund" not in aufrufe[-1][1]             # aus -> wie bisher (darf Maus/Vordergrund nutzen)


def test_fokus_und_maus_wege_sind_im_hintergrund_gesperrt(tmp_path, aufrufe):
    ctx = _ctx(tmp_path, True)
    assert "Hintergrund-Modus" in apps.AppBedienenTool().run(ctx, aktion="fokus", fenster="Editor", element="x")
    assert "Hintergrund-Modus" in apps.FensterTool().run(ctx, aktion="fokus", fenster="Editor")
    assert "Hintergrund-Modus" in apps.BildschirmTextTool().run(ctx, aktion="klicken", text="Weiter")
    assert aufrufe == []                                    # nichts wurde ausgefuehrt
    apps.FensterTool().run(ctx, aktion="minimieren", fenster="Editor")   # stoert nicht -> erlaubt
    assert aufrufe[-1][1]["aktion"] == "minimieren"


def test_skript_nutzt_fenster_nachrichten_statt_maus():
    s = W.SKRIPTE["bedienen"]
    for teil in ("function StillKlick", "function StillText", "function StillEnter", "elseif ($A.hintergrund)"):
        assert teil in s
    still = s.split("function StillKlick")[1].split("function Vorne")[0]
    assert "PostMessage" in still and "SetCursorPos" not in still and "Klick " not in still
    assert "SendKeys" not in still and "SetForegroundWindow" not in still
    vorne = s.split("function Vorne($w) {")[1]
    assert vorne.lstrip().startswith("if ($A.hintergrund) { throw")    # nie ein Fenster nach vorne holen
    assert "PostMessage" in W._VORSPANN and "WindowFromPoint" in W._VORSPANN


def test_grosse_skripte_passen_auf_die_befehlszeile(monkeypatch):
    gesehen = {}

    def lauf(befehl, **kw):
        gesehen["befehl"], gesehen["env"] = befehl, kw["env"]
        return SimpleNamespace(returncode=0, stdout=b'{"ok": true}', stderr=b"")
    for name in W.SKRIPTE:
        W.ausfuehren(name, {"aktion": "liste"}, lauf=lauf)
        assert len(" ".join(gesehen["befehl"])) < 2000
        assert len(gesehen["env"]["NOVA_SKRIPT"]) < 30000      # Umgebungsvariable: hoechstens 32 767 Zeichen


def test_fenster_nach_vorne_ohne_alt_taste():
    """2.91: Das kurze Alt kam oft im NEUEN Fenster an und oeffnete dort die Menueleiste - erstes Zeichen weg, Enter
    oeffnete 'Datei' (im Test landete Text in 'Speichern unter'). Jetzt: Mausbewegung um 0 Pixel, und gar nichts,
    wenn das Fenster schon vorne ist. 'fokus' meldet ehrlich einen Fehler, wenn Windows nicht mitspielt."""
    s = W.SKRIPTE["fenster"]
    vorne = s.split("function Vorne($w) {")[1].split("\nfunction ")[0]
    assert "keybd_event(0x12" not in vorne
    assert "if (IstVorne $h) { return }" in vorne and "mouse_event(0x1, 0, 0, 0" in vorne
    assert "'fokus' { VorneSicher $w }" in s
    sicher = s.split("function VorneSicher($w) {")[1].split("\nfunction ")[0]
    assert "throw" in sicher and "IstVorne" in sicher


def test_tippen_schickt_zeichen_ohne_taste_als_unicode():
    """2.91: SendKeys drueckt bei Zeichen ohne eigene Taste (Gedankenstrich, Pfeile, Emojis) Umschalt+Strg+Alt mit -
    Alt+Leertaste+'N' hat so das Fenster minimiert. Solche Zeichen gehen jetzt per SendInput als Unicode raus."""
    assert "VkKeyScanW" in W._VORSPANN and "SendInput" in W._VORSPANN and "public static uint Unicode" in W._VORSPANN
    assert "function TextTippen" in W._VORSPANN
    assert "TextTippen ([string]$A.text)" in W.SKRIPTE["tasten"]
    assert "SendKeys]::SendWait($t)" not in W.SKRIPTE["tasten"]
    assert "TextTippen ([string]$A.text) -OhneEnter" in W.SKRIPTE["bedienen"]
