"""Tests fuer die drei AFK-/Nacht-Schutzmassnahmen (1.97.0):

1. Kreis-Abbruch: derselbe Aufruf im Kreis -> harte Notbremse (nicht nur Hinweis).
2. AFK loescht/archiviert nichts ohne ausdrueckliche Vorab-Zustimmung.
3. Loesch-Shell-Befehle werden im AFK ohne Zustimmung erkannt und verweigert.
"""
from assistant.config import PermissionSettings
from assistant.permissions import PermissionManager, Risk, ist_loeschbefehl
from assistant.sackgasse import ABBRUCH, NOTBREMSE, Sackgasse


# -- 1. Kreis-Sperre + Notbremse gegen Endlos-Loops --------------------------
def test_kreis_abbruch_nach_genug_wiederholungen():
    # Seit 12.12.2026: nach ABBRUCH identischen Wiederholungen wird der Aufruf nur GESPERRT (die Antwort
    # laeuft weiter). Hart gestoppt wird erst, wenn danach NOTBREMSE-mal hintereinander nur Gesperrtes kommt.
    s = Sackgasse(aktiv=True)
    msg = None
    for _ in range(ABBRUCH):
        msg = s.beobachte("shell_befehl", {"befehl": "gleich"}, "immer dasselbe")
    assert s.abbruch is False
    assert msg and "KREIS-SPERRE" in msg
    for _ in range(NOTBREMSE):
        assert s.sperre_pruefen("shell_befehl", {"befehl": "gleich"})
    assert s.abbruch is True


def test_hinweis_aber_kein_abbruch_unter_der_schwelle():
    s = Sackgasse(aktiv=True)  # schwelle 2, abbruch 8
    msgs = [s.beobachte("t", {"a": 1}, "r") for _ in range(3)]
    assert s.abbruch is False
    assert msgs[-1] and "Sackgassen-Hinweis" in msgs[-1]


def test_verschiedene_aufrufe_loesen_nie_abbruch_aus():
    s = Sackgasse(aktiv=True)
    for i in range(ABBRUCH * 3):
        s.beobachte("shell_befehl", {"befehl": f"cmd{i}"}, f"out{i}")
    assert s.abbruch is False


# -- 2. AFK: kein Loeschen/Archivieren ohne Vorab-Zustimmung ----------------
def _pm_afk(tmp_path, darf_loeschen=False):
    pm = PermissionManager(
        PermissionSettings(safe_mode=False, auto_confirm=True, allow_full_filesystem=True, afk_autonom=True),
        tmp_path, confirm_fn=lambda m, r: True,
    )
    pm.begin_away(darf_loeschen=darf_loeschen)
    assert pm.afk_handlungsfrei()  # volle Vollmacht - trotzdem darf geloescht nur mit Zustimmung werden
    return pm


def test_afk_loeschen_ohne_zustimmung_gesperrt(tmp_path):
    pm = _pm_afk(tmp_path, darf_loeschen=False)
    assert not pm.check(Risk.DANGEROUS, "Loeschen: x", zerstoerend=True).allowed
    # Auch als SAFE eingestuftes Loeschen bleibt haengen (Gate steht vor der SAFE-Abkuerzung).
    assert not pm.check(Risk.SAFE, "Aus dem Gedaechtnis loeschen", zerstoerend=True).allowed


def test_afk_loeschen_mit_zustimmung_erlaubt(tmp_path):
    pm = _pm_afk(tmp_path, darf_loeschen=True)
    assert pm.check(Risk.DANGEROUS, "Loeschen: x", zerstoerend=True).allowed


def test_afk_nicht_zerstoerend_bleibt_erlaubt(tmp_path):
    pm = _pm_afk(tmp_path, darf_loeschen=False)
    # Normale (nicht loeschende) Handlung ist mit Vollmacht weiter erlaubt.
    assert pm.check(Risk.DANGEROUS, "Maus bewegen", zerstoerend=False).allowed


def test_zerstoerend_sperrt_nur_im_afk(tmp_path):
    # Mensch da (kein AFK): zerstoerend blockiert NICHT (confirm_fn sagt ja).
    pm = PermissionManager(
        PermissionSettings(safe_mode=False, auto_confirm=False), tmp_path, confirm_fn=lambda m, r: True,
    )
    assert pm.check(Risk.DANGEROUS, "Loeschen: x", zerstoerend=True).allowed


# -- 3. Loesch-Shell-Befehle im AFK erkennen --------------------------------
def test_afk_shell_loeschen_ohne_zustimmung_gesperrt(tmp_path):
    pm = _pm_afk(tmp_path, darf_loeschen=False)
    for befehl in ("del wichtig.txt", "rd /s /q ordner", "Remove-Item x -Recurse",
                   "format D:", "reg delete HKCU\\Software\\X", "rm -rf build"):
        assert not pm.check_shell(befehl).allowed, befehl
    # Harmloses bleibt erlaubt.
    assert pm.check_shell("dir").allowed


def test_afk_shell_loeschen_mit_zustimmung_erlaubt(tmp_path):
    pm = _pm_afk(tmp_path, darf_loeschen=True)
    assert pm.check_shell("del wichtig.txt").allowed


def test_ist_loeschbefehl_erkennt_das_richtige():
    for ja in ("del x", "DEL x", "erase y", "rd /s z", "rmdir z", "rm -rf z",
               "remove-item z", "format c:", "reg delete HKCU\\X", "cipher /w:c"):
        assert ist_loeschbefehl(ja), ja
    for nein in ("dir", "echo hallo", "python app.py", "format-table", "npm install",
                 "git status", "type datei.txt", "modell laden"):
        assert not ist_loeschbefehl(nein), nein
