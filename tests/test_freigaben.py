"""Freigaben mit Ablaufdatum (Auftrag 8, P2.1).

Kernregeln: eine Freigabe laeuft nach der Zeit automatisch ab; sie ist nur eine ZUSATZ-Erlaubnis und
hebt NIE eine harte Grenze auf (Safe Mode, gesperrte Dateien). Werkzeuge koennen sie nicht erteilen -
die Datei steht auf der Sperrliste.
"""
from assistant import freigaben
from assistant.config import PermissionSettings
from assistant.freigaben import Freigaben, OHNE_RUECKFRAGE, VOLLER_ZUGRIFF
from assistant.permissions import PermissionManager, Risk, PermissionError_


class _Uhr:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


# -- reine Logik ------------------------------------------------------------------

def test_erteilen_gilt_dann_abgelaufen(tmp_path):
    uhr = _Uhr()
    f = Freigaben(tmp_path / "freigaben.json", jetzt=uhr)
    assert not f.gilt(OHNE_RUECKFRAGE)
    res = f.erteilen(OHNE_RUECKFRAGE, 10)       # 10 Minuten
    assert res["ok"] and f.gilt(OHNE_RUECKFRAGE)
    uhr.t += 9 * 60
    assert f.gilt(OHNE_RUECKFRAGE)               # kurz vor Ablauf noch gueltig
    uhr.t += 2 * 60
    assert not f.gilt(OHNE_RUECKFRAGE)           # nach Ablauf automatisch weg


def test_unbekannte_freigabe_abgelehnt(tmp_path):
    f = Freigaben(tmp_path / "f.json")
    assert not f.erteilen("gibtsnicht", 10)["ok"]
    assert not f.erteilen(OHNE_RUECKFRAGE, 0)["ok"]       # 0 Minuten -> abgelehnt
    assert not f.erteilen(OHNE_RUECKFRAGE, "abc")["ok"]   # keine Zahl -> abgelehnt


def test_dauer_gedeckelt(tmp_path):
    uhr = _Uhr()
    f = Freigaben(tmp_path / "f.json", jetzt=uhr)
    res = f.erteilen(VOLLER_ZUGRIFF, 10 ** 9)   # absurd lang
    assert res["minuten"] == freigaben.MAX_MINUTEN


def test_nicht_endliche_frist_abgelehnt(tmp_path):
    uhr = _Uhr()
    f = Freigaben(tmp_path / "f.json", jetzt=uhr)
    assert not f.erteilen(OHNE_RUECKFRAGE, float("nan"))["ok"]   # NaN -> abgelehnt
    assert not f.erteilen(OHNE_RUECKFRAGE, float("inf"))["ok"]   # Infinity -> abgelehnt
    assert not f.gilt(OHNE_RUECKFRAGE)


def test_unendliche_frist_aus_datei_laeuft_nicht_nie_ab(tmp_path):
    import json
    pfad = tmp_path / "f.json"
    pfad.write_text(json.dumps({OHNE_RUECKFRAGE: float("inf")}), encoding="utf-8")
    # Eine von Hand geschriebene "Infinity"-Frist wuerde NIE ablaufen - beim Laden verwerfen.
    assert not Freigaben(pfad).gilt(OHNE_RUECKFRAGE)


def test_frist_aus_datei_wird_gedeckelt(tmp_path):
    import json
    uhr = _Uhr()
    pfad = tmp_path / "f.json"
    pfad.write_text(json.dumps({VOLLER_ZUGRIFF: uhr() + 10 ** 9}), encoding="utf-8")
    f = Freigaben(pfad, jetzt=uhr)
    assert f.gilt(VOLLER_ZUGRIFF)                       # gilt jetzt ...
    uhr.t += freigaben.MAX_MINUTEN * 60 + 1
    assert not f.gilt(VOLLER_ZUGRIFF)                   # ... aber nie laenger als MAX_MINUTEN


def test_widerrufen_und_persistenz(tmp_path):
    pfad = tmp_path / "f.json"
    f = Freigaben(pfad)
    f.erteilen(OHNE_RUECKFRAGE, 60)
    assert Freigaben(pfad).gilt(OHNE_RUECKFRAGE)   # von Platte neu geladen -> noch da
    f.widerrufen(OHNE_RUECKFRAGE)
    assert not Freigaben(pfad).gilt(OHNE_RUECKFRAGE)


def test_kaputte_datei_ergibt_leere_freigaben(tmp_path):
    pfad = tmp_path / "f.json"
    pfad.write_text("kein json", encoding="utf-8")
    assert Freigaben(pfad).aktive() == []


# -- Zusammenspiel mit dem PermissionManager --------------------------------------

def _pm(tmp_path, freig, **kw):
    defaults = dict(safe_mode=False, auto_confirm=False, allow_full_filesystem=False)
    defaults.update(kw)
    return PermissionManager(PermissionSettings(**defaults), tmp_path,
                             confirm_fn=lambda m, r: False, freigaben=freig)


def test_ohne_rueckfrage_freigabe_erlaubt_ohne_nachfrage(tmp_path):
    uhr = _Uhr()
    f = Freigaben(tmp_path / "f.json", jetzt=uhr)
    pm = _pm(tmp_path, f)
    # Ohne Freigabe und mit confirm_fn=False -> MODERATE wird abgelehnt.
    assert not pm.check(Risk.MODERATE, "test").allowed
    f.erteilen(OHNE_RUECKFRAGE, 30)
    assert pm.check(Risk.MODERATE, "test").allowed       # mit Freigabe: ohne Nachfrage erlaubt
    uhr.t += 31 * 60
    assert not pm.check(Risk.MODERATE, "test").allowed   # nach Ablauf wieder streng


def test_freigabe_hebt_safe_mode_nicht_auf(tmp_path):
    f = Freigaben(tmp_path / "f.json")
    f.erteilen(OHNE_RUECKFRAGE, 60)
    pm = _pm(tmp_path, f, safe_mode=True)
    # DANGEROUS trotz gueltiger Freigabe gesperrt - Safe Mode bleibt die harte Grenze.
    d = pm.check(Risk.DANGEROUS, "loeschen")
    assert not d.allowed and "Safe Mode" in d.reason


def test_voller_zugriff_freigabe_oeffnet_pfad_aber_nicht_gesperrte(tmp_path):
    aussen = tmp_path.parent / "ausserhalb"
    aussen.mkdir(exist_ok=True)
    (aussen / "x.txt").write_text("hallo", encoding="utf-8")
    f = Freigaben(tmp_path / "f.json")
    pm = _pm(tmp_path, f)
    # Ohne Freigabe: ausserhalb des Arbeitsordners gesperrt.
    try:
        pm.resolve_path(str(aussen / "x.txt"))
        raise AssertionError("sollte gesperrt sein")
    except PermissionError_:
        pass
    f.erteilen(VOLLER_ZUGRIFF, 30)
    assert pm.resolve_path(str(aussen / "x.txt")).name == "x.txt"   # jetzt erlaubt


def test_freigabe_datei_steht_auf_sperrliste(tmp_path):
    # Kein Werkzeug darf die Freigaben-Datei schreiben (sonst koennte die KI sich selbst Rechte geben).
    pm = PermissionManager(PermissionSettings(allow_full_filesystem=True), tmp_path,
                           app_root=tmp_path)
    try:
        pm.resolve_path(str(tmp_path / "data" / "freigaben.json"))
        raise AssertionError("freigaben.json muss gesperrt sein")
    except PermissionError_ as exc:
        assert "geschuetzte Datei" in str(exc)
