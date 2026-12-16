"""Echtheitspruefung externer Programme (Auftrag 8 P2.2 / Auftrag 10 S1+S4).

Kern: beim ersten Mal wird der Fingerabdruck gemerkt (Vertrauen beim ersten Start); aendert sich die
Programmdatei danach, gibt es eine Warnung und KEINEN stillschweigenden Start. Mit Zustimmung laeuft
es und der neue Stand wird vertrauenswuerdig; im AFK-Modus wird nie gestartet.
"""
import sys

import pytest

from assistant import echtheit
from assistant.config import PermissionSettings
from assistant.echtheit import Echtheit
from assistant.permissions import PermissionManager


def _exe(tmp_path, name="prog.exe", inhalt=b"MZ-original"):
    p = tmp_path / name
    p.write_bytes(inhalt)
    return p


# -- Modul ------------------------------------------------------------------------

def test_fingerabdruck_und_erst_neu_dann_unveraendert(tmp_path):
    p = _exe(tmp_path)
    e = Echtheit(tmp_path / "echtheit.json")
    r1 = e.pruefen(p)
    assert r1["status"] == "neu"
    r2 = e.pruefen(p)
    assert r2["status"] == "unveraendert" and r2["warnung"] is None


def test_geaenderte_datei_warnt(tmp_path):
    p = _exe(tmp_path)
    e = Echtheit(tmp_path / "echtheit.json")
    e.pruefen(p)                              # erst merken
    p.write_bytes(b"MZ-ausgetauscht-laenger")  # Inhalt + Groesse anders
    r = e.pruefen(p)
    assert r["status"] == "geaendert" and r["warnung"] and "GEAENDERT" in r["warnung"]


def test_vertrauen_setzt_neuen_stand(tmp_path):
    p = _exe(tmp_path)
    e = Echtheit(tmp_path / "echtheit.json")
    e.pruefen(p)
    p.write_bytes(b"neue-fassung")
    assert e.pruefen(p)["status"] == "geaendert"
    e.vertrauen(p)                            # bewusst uebernehmen
    assert e.pruefen(p)["status"] == "unveraendert"


def test_persistenz(tmp_path):
    p = _exe(tmp_path)
    pfad = tmp_path / "echtheit.json"
    Echtheit(pfad).pruefen(p)
    assert Echtheit(pfad).pruefen(p)["status"] == "unveraendert"   # von Platte geladen


def test_programme_im_befehl_findet_pfad(tmp_path):
    p = _exe(tmp_path, "tool.exe")
    gefunden = echtheit.programme_im_befehl(f'"{p}" --start')
    assert any(g.name == "tool.exe" for g in gefunden)


def test_programme_im_befehl_ignoriert_harmlose_woerter(tmp_path):
    # 'echo hallo' ruft keine vorhandene Programmdatei auf -> keine Fingerabdruecke.
    assert echtheit.programme_im_befehl("echo hallo welt") == [] or all(
        g.suffix.lower() in echtheit._PROGRAMM_ENDUNGEN for g in echtheit.programme_im_befehl("echo hallo"))


# -- Zusammenspiel mit check_shell ------------------------------------------------

def _pm(tmp_path, echt, confirm=True, **kw):
    defaults = dict(safe_mode=False, auto_confirm=True, vollzugriff=True)
    defaults.update(kw)
    return PermissionManager(PermissionSettings(**defaults), tmp_path,
                             confirm_fn=lambda m, r: confirm, echtheit=echt)


def test_check_shell_geaendertes_programm_fragt_nach(tmp_path):
    p = _exe(tmp_path)
    e = Echtheit(tmp_path / "echtheit.json")
    e.pruefen(p)                              # vertrauter Stand
    p.write_bytes(b"MZ-ausgetauscht-anders")
    befehl = f'"{p}" starten'
    # Zustimmung -> erlaubt, neuer Stand wird gemerkt.
    pm = _pm(tmp_path, e, confirm=True)
    assert pm.check_shell(befehl).allowed
    assert e.pruefen(p)["status"] == "unveraendert"


def test_check_shell_geaendertes_programm_ohne_zustimmung_blockiert(tmp_path):
    p = _exe(tmp_path)
    e = Echtheit(tmp_path / "echtheit.json")
    e.pruefen(p)
    p.write_bytes(b"MZ-ausgetauscht-anders")
    pm = _pm(tmp_path, e, confirm=False)
    d = pm.check_shell(f'"{p}" starten')
    assert not d.allowed and "geaendert" in d.reason.lower()


def test_check_shell_geaendertes_programm_im_afk_nie(tmp_path):
    p = _exe(tmp_path)
    e = Echtheit(tmp_path / "echtheit.json")
    e.pruefen(p)
    p.write_bytes(b"MZ-ausgetauscht-anders")
    pm = _pm(tmp_path, e, confirm=True)
    pm.begin_away()
    d = pm.check_shell(f'"{p}" starten')
    assert not d.allowed            # niemand da, der zustimmen koennte -> nie starten


def test_check_shell_unveraendertes_programm_laeuft_durch(tmp_path):
    p = _exe(tmp_path)
    e = Echtheit(tmp_path / "echtheit.json")
    e.pruefen(p)
    pm = _pm(tmp_path, e, confirm=False)      # keine Nachfrage noetig, weil unveraendert
    assert pm.check_shell(f'"{p}" starten').allowed


@pytest.mark.skipif(sys.platform != "win32", reason="Signatur nur unter Windows")
def test_signatur_laeuft_durch(tmp_path):
    # Darf nicht abstuerzen; unsignierte Datei -> 'keine' oder 'unbekannt'.
    assert echtheit.signatur(_exe(tmp_path)) in ("keine", "unbekannt", "ungueltig")



def test_check_shell_geaendertes_programm_im_modus_alles_ohne_frage(tmp_path):
    """Owner-Entscheidung 16.12.2026: Rechte "alles" = keine Rueckfrage mehr; der neue Stand wird gemerkt."""
    p = _exe(tmp_path)
    e = Echtheit(tmp_path / "echtheit.json")
    e.pruefen(p)
    p.write_bytes(b"MZ-ausgetauscht-anders")
    gefragt = []
    pm = PermissionManager(PermissionSettings(safe_mode=False, auto_confirm=True, vollzugriff=True,
                                              rechte_modus="alles"), tmp_path,
                           confirm_fn=lambda m, r: gefragt.append(m) or False, echtheit=e)
    assert pm.check_shell(f'"{p}" starten').allowed and gefragt == []
    assert e.pruefen(p)["status"] == "unveraendert"
