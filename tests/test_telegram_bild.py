"""Bilder per Telegram ans Handy (Owner, 17.12.2026: "mach ein Bild vom gesamten Bildschirm / von dem Punkt") -
Bildschirm-Aufnahme, Versand als Foto/Datei, Sofort-Befehl /bild. Alles mit Attrappen: kein Bildschirm, kein Netz."""
import struct
import threading

import pytest

from assistant import bildschirm_foto as BF
from assistant import handy
from assistant.config import PermissionSettings
from assistant.permissions import PermissionManager
from assistant.tools import ToolContext, build_registry
from assistant.tools import telegram as tg_tool


def _png(breite=4, hoehe=3) -> bytes:
    """Ein (fuer die Groessenerkennung) gueltiger PNG-Kopf."""
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", breite, hoehe) + b"\x08\x02\0\0\0"


class FakeHochladen:
    def __init__(self, fehler_bei_foto: str | None = None):
        self.aufrufe = []
        self.fehler_bei_foto = fehler_bei_foto

    def __call__(self, token, method, felder, datei_feld, dateiname, inhalt, timeout):
        self.aufrufe.append({"method": method, "felder": dict(felder), "feld": datei_feld, "name": dateiname,
                             "bytes": len(inhalt)})
        if method == "sendPhoto" and self.fehler_bei_foto:
            raise handy.TelegramFehler(self.fehler_bei_foto)
        return {"message_id": 1}


def _relay(hoch=None, chat_id=111):
    return handy.HandyRelay("T", chat_id=chat_id, transport=lambda *a, **k: {"ok": True},
                            hochladen=hoch or FakeHochladen())


# -- Versand ---------------------------------------------------------------------------------------------------------
def test_bild_geht_als_foto_mit_unterschrift_nur_an_den_besitzer():
    hoch = FakeHochladen()
    vorher = handy.zuletzt_gesendet()
    art = _relay(hoch).sende_bild(_png(), text="Dein Bildschirm", dateiname="bildschirm.png")
    assert art == "foto"
    assert hoch.aufrufe == [{"method": "sendPhoto", "felder": {"chat_id": 111, "caption": "Dein Bildschirm"},
                             "feld": "photo", "name": "bildschirm.png", "bytes": len(_png())}]
    assert handy.zuletzt_gesendet() >= vorher


def test_als_datei_oder_zu_gross_fuer_ein_foto_geht_als_dokument():
    hoch = FakeHochladen()
    assert _relay(hoch).sende_bild(_png(), als_datei=True) == "datei"
    assert _relay(hoch).sende_bild(b"x" * (handy.MAX_FOTO + 1)) == "datei"
    assert [a["method"] for a in hoch.aufrufe] == ["sendDocument", "sendDocument"]
    assert all(a["feld"] == "document" for a in hoch.aufrufe)


def test_foto_mit_unpassendem_format_wird_als_datei_nachgeschickt():
    hoch = FakeHochladen(fehler_bei_foto="Telegram: Bad Request: PHOTO_INVALID_DIMENSIONS")
    assert _relay(hoch).sende_bild(_png()) == "datei"
    assert [a["method"] for a in hoch.aufrufe] == ["sendPhoto", "sendDocument"]


def test_echter_verbindungsfehler_wird_nicht_verschluckt():
    hoch = FakeHochladen(fehler_bei_foto="Keine Verbindung zu Telegram (URLError). Internet da?")
    with pytest.raises(handy.TelegramFehler):
        _relay(hoch).sende_bild(_png())
    assert [a["method"] for a in hoch.aufrufe] == ["sendPhoto"]


def test_ohne_gekoppeltes_handy_oder_ohne_inhalt_kein_versand():
    with pytest.raises(handy.TelegramFehler):
        _relay(chat_id=None).sende_bild(_png())
    with pytest.raises(handy.TelegramFehler):
        _relay().sende_bild(b"")
    with pytest.raises(handy.TelegramFehler):
        _relay().sende_bild(b"x" * (handy.MAX_DOKUMENT + 1))


def test_multipart_dateiname_wird_entschaerft():
    daten, typ = handy.multipart({"chat_id": 5}, "photo", 'a"b\r\n../x.png', b"PNG", "image/png")
    assert typ.startswith("multipart/form-data; boundary=")
    assert b'filename="ab..x.png"' in daten and b"\r\n\r\nPNG\r\n" in daten


# -- Aufnahme (reine Logik) --------------------------------------------------------------------------------------------
GESAMT = {"left": -1920, "top": 0, "width": 3840, "height": 1080}     # zweiter Monitor links vom Hauptmonitor


def test_ausschnitt_wird_auf_den_bildschirm_begrenzt():
    assert BF.zuschneiden(1800, 1000, 500, 500, GESAMT) == (1800, 1000, 120, 80)
    with pytest.raises(BF.FotoFehler):
        BF.zuschneiden(5000, 5000, 100, 100, GESAMT)


def test_punkt_bleibt_am_rand_moeglichst_gross():
    assert BF.um_punkt(0, 540, 700, GESAMT) == (-350, 190, 700, 700)
    assert BF.um_punkt(1910, 5, 700, GESAMT) == (1220, 0, 700, 700)     # an den Rand geschoben, nicht beschnitten
    with pytest.raises(BF.FotoFehler):
        BF.um_punkt(9999, 5, 700, GESAMT)


FENSTER = [
    {"hwnd": 1, "titel": "Neuer Tab - Google Chrome", "exe": "chrome.exe", "vorne": False, "minimiert": False,
     "rechteck": (0, 0, 1920, 1080)},
    {"hwnd": 2, "titel": "#allgemein | Freunde - Discord", "exe": "discord.exe", "vorne": True, "minimiert": False,
     "rechteck": (100, 100, 800, 600)},
    {"hwnd": 3, "titel": "Rechner", "exe": "calculatorapp.exe", "vorne": False, "minimiert": True,
     "rechteck": (0, 0, 300, 400)},
]


def test_fenster_wahl_titel_programm_und_vorne():
    assert BF.fenster_waehlen(FENSTER, "")["hwnd"] == 2
    assert BF.fenster_waehlen(FENSTER, "vorne")["hwnd"] == 2
    assert BF.fenster_waehlen(FENSTER, "chrome")["hwnd"] == 1
    assert BF.fenster_waehlen(FENSTER, "DISCORD")["hwnd"] == 2
    assert BF.fenster_waehlen(FENSTER, "calculatorapp")["hwnd"] == 3   # ueber den Programmnamen
    assert BF.fenster_waehlen(FENSTER, "photoshop") is None


def _aufnahme(fenster_foto=lambda info: None):
    grabs = []

    def grab(x, y, b, h):
        grabs.append((x, y, b, h))
        return _png(b, h)

    monitore = [GESAMT, {"left": 0, "top": 0, "width": 1920, "height": 1080},
                {"left": -1920, "top": 0, "width": 1920, "height": 1080}]
    a = BF.Aufnahme(monitore=lambda: monitore, grab=grab, fenster_liste=lambda: FENSTER, fenster_foto=fenster_foto)
    return a, grabs


def test_bildschirm_alle_oder_ein_monitor():
    a, grabs = _aufnahme()
    alle = a.bildschirm()
    assert (alle.breite, alle.hoehe) == (3840, 1080) and "alle 2 Monitore" in alle.was
    zwei = a.bildschirm(2)
    assert grabs[-1] == (-1920, 0, 1920, 1080) and zwei.was == "Monitor 2"
    with pytest.raises(BF.FotoFehler, match="Monitor 5 gibt es nicht"):
        a.bildschirm(5)


def test_fenster_direkt_sonst_sichtbarer_bereich_minimiert_ehrlich():
    a, grabs = _aufnahme(fenster_foto=lambda info: _png(780, 590))
    foto = a.fenster("discord")
    assert (foto.breite, foto.hoehe) == (780, 590) and "Discord" in foto.was and grabs == []
    a2, grabs2 = _aufnahme()                                  # PrintWindow liefert nichts -> Bildschirmbereich
    foto2 = a2.fenster("chrome")
    assert grabs2 == [(0, 0, 1920, 1080)] and "so wie es gerade" in foto2.was
    with pytest.raises(BF.FotoFehler, match="minimiert"):
        a.fenster("rechner")
    with pytest.raises(BF.FotoFehler, match="Offen sind"):
        a.fenster("photoshop")


# -- Werkzeug ------------------------------------------------------------------------------------------------------------
def _ctx(tmp_path, aufnahme, confirm=lambda m, r: True):
    pm = PermissionManager(PermissionSettings(safe_mode=False, auto_confirm=False), tmp_path, confirm_fn=confirm)
    return ToolContext(permissions=pm, memory=None,
                       extra={"app_root": tmp_path, "bildschirm_aufnahme": aufnahme})


def test_werkzeug_bild_vom_bildschirm_punkt_und_ausschnitt(tmp_path, monkeypatch):
    hoch = FakeHochladen()
    monkeypatch.setattr(tg_tool, "_bot", lambda: _relay(hoch))
    a, grabs = _aufnahme()
    reg = build_registry()
    out, fehler = reg.execute(_ctx(tmp_path, a), "telegram", {"aktion": "bild", "quelle": "bildschirm",
                                                               "monitor": 1, "text": "So sieht es aus"})
    assert not fehler and "Monitor 1" in out and "geschickt" in out
    assert hoch.aufrufe[-1]["felder"]["caption"] == "So sieht es aus"
    out, _ = reg.execute(_ctx(tmp_path, a), "telegram", {"aktion": "bild", "quelle": "punkt", "x": 500, "y": 500})
    assert grabs[-1] == (150, 150, 700, 700) and "Bereich um (500, 500)" in out
    out, _ = reg.execute(_ctx(tmp_path, a), "telegram",
                         {"aktion": "bild", "quelle": "ausschnitt", "x": 10, "y": 20, "breite": 300, "hoehe": 200})
    assert grabs[-1] == (10, 20, 300, 200)
    out, _ = reg.execute(_ctx(tmp_path, a), "telegram", {"aktion": "bild", "quelle": "ausschnitt", "x": 10})
    assert "fehlt" in out and len(hoch.aufrufe) == 3


def test_werkzeug_bild_braucht_die_erlaubnis(tmp_path, monkeypatch):
    hoch = FakeHochladen()
    monkeypatch.setattr(tg_tool, "_bot", lambda: _relay(hoch))
    a, grabs = _aufnahme()
    out, _ = build_registry().execute(_ctx(tmp_path, a, confirm=lambda m, r: False), "telegram",
                                      {"aktion": "bild"})
    assert hoch.aufrufe == [] and grabs == []


def test_werkzeug_bild_aus_datei_nur_bilder(tmp_path, monkeypatch):
    hoch = FakeHochladen()
    monkeypatch.setattr(tg_tool, "_bot", lambda: _relay(hoch))
    (tmp_path / "katze.png").write_bytes(_png(10, 10))
    (tmp_path / "geheim.txt").write_text("nein", encoding="utf-8")
    a, _ = _aufnahme()
    reg = build_registry()
    out, _ = reg.execute(_ctx(tmp_path, a), "telegram", {"aktion": "bild", "quelle": "datei", "pfad": "katze.png"})
    assert "katze.png" in out and hoch.aufrufe[-1]["name"] == "katze.png"
    out, _ = reg.execute(_ctx(tmp_path, a), "telegram", {"aktion": "bild", "quelle": "datei", "pfad": "geheim.txt"})
    assert "keine Bilddatei" in out and len(hoch.aufrufe) == 1


# -- Sofort-Befehl /bild (ohne Gehirn) --------------------------------------------------------------------------------
def test_schnellbefehl_erkennen():
    assert handy.schnellbefehl("/bild") == ("bild", "")
    assert handy.schnellbefehl("/bild 2") == ("bild", "2")
    assert handy.schnellbefehl("/screenshot@NovaBot") == ("bild", "")
    assert handy.schnellbefehl("/fenster Discord PTB") == ("fenster", "Discord PTB")
    assert handy.schnellbefehl("bild vom Bildschirm") is None


def test_schnellbild_sendet_ohne_gehirn(tmp_path):
    hoch = FakeHochladen()
    a, grabs = _aufnahme()
    erg = handy.schnellbild_senden(_relay(hoch), "/bild 2", tmp_path, aufnahme=a)
    assert erg.ok and erg.text == "Monitor 2" and grabs == [(-1920, 0, 1920, 1080)]
    assert hoch.aufrufe[0]["method"] == "sendPhoto"
    erg = handy.schnellbild_senden(_relay(hoch), "/bild 7", tmp_path, aufnahme=a)
    assert not erg.ok and "Monitor 7" in erg.text
    assert handy.schnellbild_senden(_relay(hoch), "hallo", tmp_path, aufnahme=a) is None


class _Relais:
    """Liefert nacheinander Nachrichten und merkt sich alles Gesendete."""

    def __init__(self, texte, stop):
        self.texte, self.stop, self.gesendet = list(texte), stop, []

    def naechste(self, timeout=30.0):
        if not self.texte:
            self.stop.set()
            return None
        return handy.Nachricht(1, 111, self.texte.pop(0))

    def sende(self, text, chat_id=None):
        self.gesendet.append(text)

    def tippt(self, chat_id=None):
        pass


def test_relais_schleife_sofortbefehl_und_still():
    stop = threading.Event()
    relay = _Relais(["/bild", "Wie weit bist du?", "Und sonst?"], stop)
    gehirn = []

    def beantworte(text):
        gehirn.append(text)
        return handy.STILL if text.startswith("Wie weit") else "Gut!"

    handy.relais_schleife(relay, beantworte, stop, befehl=lambda t: "" if handy.schnellbefehl(t) else None)
    assert gehirn == ["Wie weit bist du?", "Und sonst?"]      # /bild lief ohne Gehirn
    assert relay.gesendet == ["Gut!"]                         # STILL: nichts geschickt (Nova antwortet selbst)
