"""Pflicht-Update: ein erforderliches Update (installierte Version unter __pflicht_ab__) wird auch
dann geholt, wenn automatische Updates aus sind oder niemand auf 'Jetzt pruefen' gedrueckt hat -
immer sichtbar, nie heimlich; ein /zurueck (Rollback) und eine zuletzt gescheiterte Version bleiben aus.
"""
import assistant.ui.cli as cli_mod
from assistant.config import UpdateSettings
from assistant.updater import Updater, UpdateInfo, read_pflicht_ab

from tests.test_updater import REPO, RAW, FakeFetch, CHANGELOG  # noqa: F401


# -- 1) Erkennung: __pflicht_ab__ lesen und als Pflicht markieren --------------------------
def _init_mit(version, pflicht_ab=""):
    return f'"""KI"""\n\n__version__ = "{version}"\n__pflicht_ab__ = "{pflicht_ab}"\n'


def test_read_pflicht_ab_liest_oder_leer():
    assert read_pflicht_ab('__version__="1.0"\n__pflicht_ab__ = "1.2.0"') == "1.2.0"
    assert read_pflicht_ab('__version__ = "1.0"') == ""          # Eintrag fehlt (aeltere Staende)
    assert read_pflicht_ab('__pflicht_ab__ = ""') == ""          # ausdruecklich leer -> kein Zwang


def _quelle_updater(tmp_path, current, version, pflicht_ab):
    routes = {RAW + "assistant/__init__.py": _init_mit(version, pflicht_ab),
              RAW + "CHANGELOG.md": CHANGELOG}
    return Updater(UpdateSettings(), tmp_path, fetch=FakeFetch(routes), current_version=current, frozen=False)


def test_check_markiert_pflicht_wenn_unter_mindeststand(tmp_path):
    info = _quelle_updater(tmp_path, current="0.1.0", version="0.3.0", pflicht_ab="0.3.0").check()
    assert info and info.new == "0.3.0" and info.pflicht is True


def test_check_ohne_mindeststand_kein_zwang(tmp_path):
    info = _quelle_updater(tmp_path, current="0.1.0", version="0.3.0", pflicht_ab="").check()
    assert info and info.new == "0.3.0" and info.pflicht is False


def test_check_mindeststand_schon_erreicht_kein_zwang(tmp_path):
    # installiert == Mindeststand -> nicht darunter -> normales, aber kein Pflicht-Update
    info = _quelle_updater(tmp_path, current="0.2.0", version="0.3.0", pflicht_ab="0.2.0").check()
    assert info and info.new == "0.3.0" and info.pflicht is False


# -- 2) Entscheidung in _startup_update ----------------------------------------------------
def _info(new="0.3.0", pflicht=False):
    return UpdateInfo(current="0.1.0", new=new, notes="", download_url="u", kind="quelle", pflicht=pflicht)


class _FakeUp:
    def __init__(self, info, *, enabled=True, automatic=True, paused=False, due=True, failed=False):
        self._info, self.enabled, self.automatic = info, enabled, automatic
        self.paused, self._due, self._failed = paused, due, failed
        self.checked = False

    def due(self):
        return self._due

    def check(self):
        self.checked = True
        return self._info

    def failed_before(self, version):
        return self._failed


def _cli(up):
    c = cli_mod.CLI.__new__(cli_mod.CLI)
    c.updater = up
    c._pending_update = None
    aufrufe = []
    c._offer_update = lambda info, ask: aufrufe.append(("offer", info.new, ask)) or True
    c._pflicht_update = lambda info: aufrufe.append(("pflicht", info.new)) or True
    return c, aufrufe


def test_pflicht_update_auch_wenn_updates_aus(tmp_path):
    up = _FakeUp(_info(pflicht=True), enabled=False, automatic=False)
    c, aufrufe = _cli(up)
    assert c._startup_update() is True
    assert up.checked and aufrufe == [("pflicht", "0.3.0")]


def test_freiwilliges_update_bei_aus_bleibt_aus(tmp_path):
    up = _FakeUp(_info(pflicht=False), enabled=False)
    c, aufrufe = _cli(up)
    assert c._startup_update() is False
    assert up.checked and aufrufe == []            # geprueft, aber nicht aufgedraengt


def test_normales_update_bei_eingeschaltet(tmp_path):
    up = _FakeUp(_info(pflicht=False), enabled=True, automatic=True)
    c, aufrufe = _cli(up)
    assert c._startup_update() is True
    assert aufrufe == [("offer", "0.3.0", False)]  # ask = not automatic = False


def test_rollback_blockt_auch_ein_pflicht_update(tmp_path):
    up = _FakeUp(_info(pflicht=True), paused=True)
    c, aufrufe = _cli(up)
    assert c._startup_update() is False
    assert not up.checked and aufrufe == []        # /zurueck -> gar nicht erst geprueft


def test_gescheiterte_version_wird_nicht_erzwungen(tmp_path):
    up = _FakeUp(_info(pflicht=True), enabled=False, failed=True)
    c, aufrufe = _cli(up)
    assert c._startup_update() is False
    assert c._pending_update is not None and aufrufe == []   # nur gemerkt, kein Zwang (keine Schleife)


# -- 3) Das Pflicht-Update wird sichtbar angekuendigt und ohne Rueckfrage installiert -------
def test_pflicht_update_ist_sichtbar_und_ohne_rueckfrage(capsys):
    c = cli_mod.CLI.__new__(cli_mod.CLI)
    c.updater = _FakeUp(_info(pflicht=True))
    gemerkt = []
    c._offer_update = lambda info, ask: gemerkt.append(ask) or True
    assert c._pflicht_update(_info(new="0.3.0", pflicht=True)) is True
    assert gemerkt == [False]                       # ohne Rueckfrage installiert
    assert "Pflicht-Update auf 0.3.0" in capsys.readouterr().out   # sichtbar angesagt
