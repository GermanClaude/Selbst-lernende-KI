"""App-Symbol "Nova Grand": Zeichnung, .ico/.png und die Laufzeit-Helfer.

Die Helfer laufen hier NUR mit Attrappen (falsches user32, falsches lauf) - kein echtes
Fenster-Symbol, keine echte Verknuepfung, nichts ausserhalb von tmp_path.
"""
import subprocess
from types import SimpleNamespace

import pytest
from PIL import Image

from assistant import oberflaeche_icon as O


def _pixel(bild):
    daten = bild.convert("RGBA").tobytes()
    return [tuple(daten[i:i + 4]) for i in range(0, len(daten), 4)]


def _tuerkis(bild) -> int:
    return sum(1 for r, g, b, a in _pixel(bild) if a > 200 and r < 110 and g > 120 and b > 130)


def _hell(bild) -> int:
    return sum(1 for r, g, b, a in _pixel(bild) if a > 200 and r > 180 and g > 200 and b > 200)


# --- Zeichnung -------------------------------------------------------------------------

@pytest.mark.parametrize("groesse", [16, 24, 32, 48, 64, 128, 256])
def test_groesse_und_modus(groesse):
    bild = O.zeichnen(groesse)
    assert bild.mode == "RGBA"
    assert bild.size == (groesse, groesse)


@pytest.mark.parametrize("groesse", [0, 4, 5000])
def test_unsinnige_groesse(groesse):
    with pytest.raises(ValueError):
        O.zeichnen(groesse)


def test_16px_nicht_leer():
    bild = O.zeichnen(16)
    assert _tuerkis(bild) >= 12          # Ring sichtbar tuerkis
    assert _hell(bild) >= 12             # N sichtbar hell
    r, g, b, a = bild.getpixel((8, 8))   # Mitte gehoert zum N/zur Flaeche, nicht durchsichtig
    assert a == 255


def test_ecken_rund_mitte_deckend():
    bild = O.zeichnen(256)
    assert bild.getpixel((0, 0))[3] == 0
    assert bild.getpixel((255, 255))[3] == 0
    assert bild.getpixel((128, 20))[3] == 255
    assert _tuerkis(bild) > 500


def test_gross_hat_mehr_hud_als_klein():
    # Ab 33 px kommen Boegen/Markierungen dazu: relativ mehr tuerkise Flaeche am Rand.
    klein, gross = O.zeichnen(32), O.zeichnen(64)
    assert _tuerkis(gross) > _tuerkis(klein)


# --- Dateien ---------------------------------------------------------------------------

def test_ico_enthaelt_groessen(tmp_path):
    pfad = O.ico_speichern(tmp_path / "nova-grand.ico")
    assert pfad.is_file()
    with Image.open(pfad) as ico:
        groessen = set(ico.info["sizes"])
        assert {(16, 16), (32, 32), (48, 48), (256, 256)} <= groessen
        assert {(16, 16), (32, 32), (48, 48), (256, 256)} <= set(ico.ico.sizes())
        klein = ico.ico.getimage((16, 16)).convert("RGBA")
    # Die 16er-Stufe ist die eigene, vereinfachte Zeichnung - nicht nur verkleinert.
    assert klein.tobytes() == O.zeichnen(16).tobytes()
    assert _tuerkis(klein) >= 12


def test_ico_nur_gewuenschte_groessen(tmp_path):
    pfad = O.ico_speichern(tmp_path / "x.ico", groessen=(16, 32))
    with Image.open(pfad) as ico:
        assert set(ico.info["sizes"]) == {(16, 16), (32, 32)}
    with pytest.raises(ValueError):
        O.ico_speichern(tmp_path / "leer.ico", groessen=(1, 999))


def test_png_speichern(tmp_path):
    pfad = O.png_speichern(tmp_path / "sub" / "nova-grand.png")
    with Image.open(pfad) as bild:
        assert bild.size == (256, 256)
        assert bild.mode == "RGBA"


def test_assets_erzeugen_in_ordner(tmp_path):
    erg = O.assets_erzeugen(tmp_path)
    assert erg["ico"] == tmp_path / "nova-grand.ico"
    assert erg["png"] == tmp_path / "nova-grand.png"
    assert erg["ico"].is_file() and erg["png"].is_file()


def test_ausgelieferte_dateien_vorhanden():
    # Nur lesen: die fertigen Dateien liegen fuer die Oberflaeche in static/.
    ico = O.STATIC_ORDNER / O.ICO_DATEI
    png = O.STATIC_ORDNER / O.PNG_DATEI
    assert ico.is_file() and png.is_file()
    with Image.open(png) as bild:
        assert bild.size == (256, 256)
    with Image.open(ico) as bild:
        assert (16, 16) in bild.info["sizes"]


# --- Fenster-Symbol (nur Attrappe) -------------------------------------------------------

class FalschesUser32:
    def __init__(self, hwnd=0, hicon=(111, 222)):
        self.hwnd = hwnd
        self._icons = list(hicon)
        self.aufrufe = []

    def FindWindowW(self, klasse, titel):
        self.aufrufe.append(("FindWindowW", klasse, titel))
        return self.hwnd

    def LoadImageW(self, inst, pfad, typ, cx, cy, flags):
        self.aufrufe.append(("LoadImageW", inst, pfad, typ, cx, cy, flags))
        return self._icons.pop(0) if self._icons else 0

    def SendMessageW(self, hwnd, msg, wparam, lparam):
        self.aufrufe.append(("SendMessageW", hwnd, msg, wparam, lparam))
        return 0

    def namen(self, name):
        return [a for a in self.aufrufe if a[0] == name]


@pytest.fixture
def ico(tmp_path):
    return O.ico_speichern(tmp_path / "nova-grand.ico", groessen=(16, 32))


def test_fenster_nicht_gefunden(ico):
    u = FalschesUser32(hwnd=0)
    assert O.fenster_icon_setzen("Nova Grand", ico, user32=u) is False
    assert u.namen("FindWindowW") == [("FindWindowW", None, "Nova Grand")]
    assert u.namen("SendMessageW") == []


def test_fenster_symbol_gesetzt(ico):
    u = FalschesUser32(hwnd=4242, hicon=(111, 222))
    assert O.fenster_icon_setzen("Nova Grand", ico, user32=u) is True
    laden = u.namen("LoadImageW")
    assert len(laden) == 2
    for _, inst, pfad, typ, _cx, _cy, flags in laden:
        assert inst is None and pfad == str(ico) and typ == O.IMAGE_ICON
        assert flags & O.LR_LOADFROMFILE
    assert laden[0][4:6] == (0, 0) and laden[0][6] & O.LR_DEFAULTSIZE
    assert laden[1][4:6] == (16, 16)
    senden = u.namen("SendMessageW")
    assert senden == [
        ("SendMessageW", 4242, 0x80, O.ICON_GROSS, 111),
        ("SendMessageW", 4242, 0x80, O.ICON_KLEIN, 222),
    ]
    assert O.WM_SETICON == 0x80 and O.ICON_GROSS == 1 and O.ICON_KLEIN == 0


def test_fenster_kleines_symbol_faellt_auf_grosses_zurueck(ico):
    u = FalschesUser32(hwnd=7, hicon=(111,))          # zweites LoadImage liefert 0
    assert O.fenster_icon_setzen("Nova Grand", ico, user32=u) is True
    assert [a[4] for a in u.namen("SendMessageW")] == [111, 111]


def test_fenster_symbol_laden_scheitert(ico):
    u = FalschesUser32(hwnd=7, hicon=())
    assert O.fenster_icon_setzen("Nova Grand", ico, user32=u) is False
    assert u.namen("SendMessageW") == []


def test_fenster_ohne_ico_datei(tmp_path):
    u = FalschesUser32(hwnd=7)
    assert O.fenster_icon_setzen("Nova Grand", tmp_path / "fehlt.ico", user32=u) is False
    assert u.aufrufe == []


def test_fenster_nicht_windows(ico, monkeypatch):
    monkeypatch.setattr(O, "_ist_windows", lambda: False)
    monkeypatch.setattr(O, "_user32_laden", lambda: pytest.fail("darf nicht laden"))
    assert O.fenster_icon_setzen("Nova Grand", ico) is False


def test_fenster_attrappe_wirft(ico):
    class Kaputt(FalschesUser32):
        def FindWindowW(self, klasse, titel):
            raise OSError("kaputt")
    assert O.fenster_icon_setzen("Nova Grand", ico, user32=Kaputt()) is False


# --- Desktop-Verknuepfung (nur Attrappe) -------------------------------------------------

class FalschesLauf:
    def __init__(self, returncode=0, stdout="", stderr="", fehler=None):
        self.ergebnis = SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)
        self.fehler = fehler
        self.aufrufe = []

    def __call__(self, befehl, **kw):
        self.aufrufe.append((befehl, kw))
        if self.fehler:
            raise self.fehler
        return self.ergebnis


@pytest.fixture
def dateien(tmp_path):
    # Absichtlich boesartiger Ordnername: darf nie im Skripttext landen.
    ordner = tmp_path / "a'b $(boese) & c"
    ordner.mkdir()
    exe = ordner / "KI.exe"
    exe.write_bytes(b"MZ")
    ico = O.ico_speichern(ordner / "nova-grand.ico", groessen=(16,))
    desktop = tmp_path / "Desktop"
    desktop.mkdir()
    return exe, ico, desktop


def test_verknuepfung_env_und_skript(dateien):
    exe, ico, desktop = dateien
    lauf = FalschesLauf()
    erg = O.desktop_verknuepfung(exe, ico, desktop=desktop, lauf=lauf)
    assert erg["ok"] is True
    assert erg["pfad"].endswith("Nova Grand.lnk")
    assert erg["pfad"] == str(desktop / "Nova Grand.lnk")

    assert len(lauf.aufrufe) == 1
    befehl, kw = lauf.aufrufe[0]
    assert befehl[0].lower().startswith("powershell")
    skript = befehl[-1]
    assert "WScript.Shell" in skript and "CreateShortcut" in skript
    for var in ("NOVA_GRAND_ZIEL", "NOVA_GRAND_ICON", "NOVA_GRAND_ARBEIT",
                "NOVA_GRAND_NAME", "NOVA_GRAND_ORDNER"):
        assert f"$env:{var}" in skript
    assert "TargetPath" in skript and "IconLocation" in skript and "WorkingDirectory" in skript
    # Keine Pfade im Skripttext (Injektionsschutz)
    for teil in (str(exe), str(ico), str(desktop), "boese", "a'b"):
        assert teil not in skript
    assert all(teil not in " ".join(befehl[:-1]) for teil in ("boese", str(exe)))

    env = kw["env"]
    assert env["NOVA_GRAND_ZIEL"] == str(exe)
    assert env["NOVA_GRAND_ICON"] == str(ico)
    assert env["NOVA_GRAND_ARBEIT"] == str(exe.parent)
    assert env["NOVA_GRAND_NAME"] == "Nova Grand"
    assert env["NOVA_GRAND_ORDNER"] == str(desktop)
    assert kw["timeout"] == 30
    assert kw["creationflags"] == getattr(subprocess, "CREATE_NO_WINDOW", 0)
    # Die Attrappe legt nichts an - es darf auch nichts entstanden sein.
    assert list(desktop.iterdir()) == []


def test_verknuepfung_ohne_desktop_nimmt_skript_ausgabe(dateien, monkeypatch):
    exe, ico, _ = dateien
    monkeypatch.setenv("NOVA_GRAND_ORDNER", r"C:\irgendwo")
    lauf = FalschesLauf(stdout="\r\nC:\\Users\\x\\Desktop\\Nova Grand.lnk\r\n")
    erg = O.desktop_verknuepfung(exe, ico, lauf=lauf)
    assert erg == {"ok": True, "pfad": "C:\\Users\\x\\Desktop\\Nova Grand.lnk"}
    env = lauf.aufrufe[0][1]["env"]
    assert "NOVA_GRAND_ORDNER" not in env      # Skript bestimmt den echten Desktop selbst


def test_verknuepfung_name_ohne_pfadtrenner(dateien):
    exe, ico, desktop = dateien
    lauf = FalschesLauf()
    erg = O.desktop_verknuepfung(exe, ico, name="..\\..\\Boese:Name", desktop=desktop, lauf=lauf)
    assert erg["ok"] is True
    env = lauf.aufrufe[0][1]["env"]
    assert "\\" not in env["NOVA_GRAND_NAME"] and ":" not in env["NOVA_GRAND_NAME"]
    assert str(desktop) in erg["pfad"] and erg["pfad"].endswith(".lnk")


def test_verknuepfung_fehler_von_powershell(dateien):
    exe, ico, desktop = dateien
    lauf = FalschesLauf(returncode=1, stderr="Zeile 1\nZugriff verweigert")
    erg = O.desktop_verknuepfung(exe, ico, desktop=desktop, lauf=lauf)
    assert erg["ok"] is False
    assert "Zugriff verweigert" in erg["error"]


def test_verknuepfung_zeitueberschreitung(dateien):
    exe, ico, desktop = dateien
    lauf = FalschesLauf(fehler=subprocess.TimeoutExpired("powershell", 30))
    erg = O.desktop_verknuepfung(exe, ico, desktop=desktop, lauf=lauf)
    assert erg["ok"] is False and erg["error"]


def test_verknuepfung_ziel_fehlt(dateien, tmp_path):
    _, ico, desktop = dateien
    lauf = FalschesLauf()
    erg = O.desktop_verknuepfung(tmp_path / "fehlt.exe", ico, desktop=desktop, lauf=lauf)
    assert erg["ok"] is False and "fehlt.exe" in erg["error"]
    assert lauf.aufrufe == []


def test_verknuepfung_nicht_windows(dateien, monkeypatch):
    exe, ico, desktop = dateien
    monkeypatch.setattr(O, "_ist_windows", lambda: False)
    monkeypatch.setattr(O.subprocess, "run", lambda *a, **k: pytest.fail("darf nicht laufen"))
    erg = O.desktop_verknuepfung(exe, ico, desktop=desktop)
    assert erg["ok"] is False and "Windows" in erg["error"]


def test_fenster_icon_zuruecksetzen_holt_das_exe_symbol():
    from assistant.oberflaeche_icon import WM_SETICON, fenster_icon_zuruecksetzen

    class U32:
        def __init__(self, hwnd):
            self.hwnd, self.gesendet = hwnd, []

        def FindWindowW(self, klasse, titel):
            return self.hwnd

        def SendMessageW(self, hwnd, msg, art, wert):
            self.gesendet.append((hwnd, msg, art, wert))

    class S32:
        def ExtractIconW(self, inst, pfad, nr):
            return 777

    u = U32(42)
    assert fenster_icon_zuruecksetzen("Nova", "C:/x/KI-App.exe", user32=u, shell32=S32())
    assert u.gesendet == [(42, WM_SETICON, 1, 777), (42, WM_SETICON, 0, 777)]
    assert not fenster_icon_zuruecksetzen("Nova", "C:/x/KI-App.exe", user32=U32(0), shell32=S32())


# --- Symbol-Handles: beim Wechsel freigeben (sonst bleibt bei jedem Wechsel ein Satz liegen) -------------------

class Icon32(FalschesUser32):
    def __init__(self, hwnd=99, hicon=(), kaputt=False):
        super().__init__(hwnd=hwnd, hicon=hicon)
        self.zerstoert = []
        self.kaputt = kaputt

    def DestroyIcon(self, h):
        self.zerstoert.append(h)
        if self.kaputt:
            raise OSError("kaputt")
        return 1


class Shell32:
    def __init__(self, *icons):
        self.icons = list(icons)

    def ExtractIconW(self, inst, pfad, nr):
        return self.icons.pop(0)


@pytest.fixture
def frische_handles(monkeypatch):
    monkeypatch.setattr(O, "_eigene_icons", {})


def test_wechsel_gibt_alte_symbole_frei_aber_nie_das_gesetzte(ico, frische_handles):
    u = Icon32(hicon=(111, 222, 333, 444, 555, 666))
    s = Shell32(777, 778)
    assert O.fenster_icon_setzen("Nova Grand", ico, user32=u) and u.zerstoert == []    # nichts Eigenes davor
    assert O.fenster_icon_setzen("Nova Grand", ico, user32=u) and sorted(u.zerstoert) == [111, 222]
    assert O.fenster_icon_zuruecksetzen("Nova Grand", "C:/x/KI.exe", user32=u, shell32=s)
    assert sorted(u.zerstoert) == [111, 222, 333, 444]           # Grand frei, das exe-Symbol (777) bleibt gesetzt
    assert O.fenster_icon_zuruecksetzen("Nova Grand", "C:/x/KI.exe", user32=u, shell32=s)
    assert u.zerstoert[-1] == 777 and 778 not in u.zerstoert    # erst frei, wenn ersetzt
    assert O.fenster_icon_setzen("Nova Grand", ico, user32=u)
    assert u.zerstoert[-1] == 778 and not {555, 666} & set(u.zerstoert)


def test_gleiches_handle_gross_und_klein_nur_einmal_frei(ico, frische_handles):
    u = Icon32(hicon=(111, 0, 222, 0))                            # kleines Symbol faellt aufs grosse zurueck
    assert O.fenster_icon_setzen("Nova Grand", ico, user32=u)
    assert O.fenster_icon_setzen("Nova Grand", ico, user32=u)
    assert u.zerstoert == [111]


def test_freigeben_wirft_nie_und_ungesetztes_wird_sofort_frei(ico, frische_handles):
    u = Icon32(hicon=(111, 222, 333, 444), kaputt=True)
    assert O.fenster_icon_setzen("Nova Grand", ico, user32=u)
    assert O.fenster_icon_setzen("Nova Grand", ico, user32=u) is True     # DestroyIcon wirft - egal

    class LadenKaputt(Icon32):
        def LoadImageW(self, *a):
            if self.namen("LoadImageW"):
                raise OSError("kaputt")
            return super().LoadImageW(*a)

    v = LadenKaputt(hwnd=5, hicon=(901,))
    assert O.fenster_icon_setzen("Nova Grand", ico, user32=v) is False
    assert v.zerstoert == [901] and v.namen("SendMessageW") == []         # nie gesetzt -> gleich wieder frei
