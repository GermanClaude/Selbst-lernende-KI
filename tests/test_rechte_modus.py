"""Der klare 3-Stufen-Rechte-Modus (streng | mittel | alles).

streng = fragt vor JEDEM Schritt (auch Lesen); mittel = arbeitet durch, fragt nur vor Loeschen und
systemkritischen Befehlen; alles = Vollzugriff, fragt nichts - aber die harten Sperren bleiben.
"""
from assistant.config import PermissionSettings, load_config
from assistant.permissions import PermissionManager, Risk
from assistant.ui import cli as cli_mod

# Die vier Einzelschalter je Stufe (so, wie set_rechte_modus sie setzt).
_BOOL = {
    "streng": dict(safe_mode=False, auto_confirm=False, allow_full_filesystem=False, vollzugriff=False),
    "mittel": dict(safe_mode=False, auto_confirm=True,  allow_full_filesystem=True,  vollzugriff=False),
    "alles":  dict(safe_mode=False, auto_confirm=True,  allow_full_filesystem=True,  vollzugriff=True),
}


def _pm(tmp_path, modus, antwort=True, **extra):
    asked = []

    def confirm(message, risk):
        asked.append((message, risk))
        return antwort

    settings = PermissionSettings(rechte_modus=modus, **_BOOL[modus], **extra)
    return PermissionManager(settings, tmp_path, confirm_fn=confirm), asked


# -- streng: fragt bei allem -------------------------------------------------
def test_streng_fragt_auch_beim_lesen(tmp_path):
    pm, asked = _pm(tmp_path, "streng", antwort=True)
    assert pm.check(Risk.SAFE, "Datei lesen").allowed          # erst nach Zustimmung
    assert len(asked) == 1                                      # auch SAFE wurde gefragt


def test_streng_lehnt_ab_wenn_nein(tmp_path):
    pm, asked = _pm(tmp_path, "streng", antwort=False)
    assert not pm.check(Risk.SAFE, "Datei lesen").allowed
    assert not pm.check(Risk.MODERATE, "Datei schreiben").allowed
    assert len(asked) == 2


def test_streng_nimmt_keine_allowlist_abkuerzung(tmp_path):
    pm, asked = _pm(tmp_path, "streng", antwort=True, shell_allowlist=["dir"])
    assert pm.check_shell("dir").allowed                        # erlaubt, aber nur nach Nachfrage
    assert len(asked) == 1


# -- mittel: nur Loeschen + Systemkritisches ---------------------------------
def test_mittel_arbeitet_durch(tmp_path):
    pm, asked = _pm(tmp_path, "mittel")
    assert pm.check(Risk.MODERATE, "Datei schreiben").allowed and asked == []
    assert pm.check_shell("echo hallo").allowed and asked == []


def test_mittel_fragt_vor_loeschen(tmp_path):
    pm, asked = _pm(tmp_path, "mittel", antwort=True)
    assert pm.check(Risk.DANGEROUS, "Ordner loeschen", zerstoerend=True).allowed
    assert len(asked) == 1
    pm2, _ = _pm(tmp_path, "mittel", antwort=False)
    assert not pm2.check(Risk.MODERATE, "Datei loeschen", zerstoerend=True).allowed


def test_mittel_fragt_vor_systemkritischem_befehl(tmp_path):
    pm, asked = _pm(tmp_path, "mittel", antwort=True)
    assert pm.check_shell("shutdown /s /t 0").allowed
    assert len(asked) == 1
    pm2, _ = _pm(tmp_path, "mittel", antwort=False)
    assert not pm2.check_shell("reg delete HKLM\\SOFTWARE\\Foo /f").allowed


# -- alles: fragt nichts, aber die harten Sperren bleiben --------------------
def test_alles_fragt_nichts(tmp_path):
    pm, asked = _pm(tmp_path, "alles", antwort=False)   # Antwort egal: es wird nicht gefragt
    assert pm.check(Risk.DANGEROUS, "Shell").allowed
    assert pm.check(Risk.MODERATE, "Ordner loeschen", zerstoerend=True).allowed
    assert pm.check_shell("shutdown /s /t 0").allowed   # systemkritisch wird NICHT mehr gefragt
    assert asked == []


def test_alles_sperrt_novas_geheimnisse_weiterhin(tmp_path):
    pm, _ = _pm(tmp_path, "alles", antwort=True)
    assert not pm.check_shell("type data\\premium\\pins.json").allowed   # harte Sperre, ohne Nachfrage


def test_alles_fragt_wirklich_nichts_mehr_auch_nicht_bei_zugangsdaten(tmp_path):
    # Owner-Entscheidung 16.12.2026: "alles" heisst wirklich keine Rueckfrage mehr (eigenes Risiko, steht im
    # Protokoll). Novas eigene Geheimnisse bleiben trotzdem hart gesperrt (Test oben), AFK bleibt gesperrt.
    pm, asked = _pm(tmp_path, "alles", antwort=False)
    assert pm.check_shell("cat ~/.ssh/id_rsa").allowed and asked == []
    pm.begin_away()
    assert not pm.check_shell("cat ~/.ssh/id_rsa").allowed


def test_mittel_fragt_weiter_bei_zugangsdaten(tmp_path):
    pm, asked = _pm(tmp_path, "mittel", antwort=False)
    assert not pm.check_shell("cat ~/.ssh/id_rsa").allowed
    assert len(asked) == 1


# -- Umschalten speichert und spiegelt die Einzelschalter --------------------
def _cli(tmp_path):
    (tmp_path / "config").mkdir(exist_ok=True)
    c = cli_mod.CLI.__new__(cli_mod.CLI)
    c.config = load_config(tmp_path)
    c.permissions = PermissionManager(PermissionSettings(), tmp_path, confirm_fn=lambda m, r: False)
    return c


def test_set_rechte_modus_spiegelt_und_speichert(tmp_path):
    c = _cli(tmp_path)
    c.set_rechte_modus("mittel")
    p = c.permissions.settings
    assert (p.rechte_modus, p.safe_mode, p.auto_confirm, p.allow_full_filesystem, p.vollzugriff) \
        == ("mittel", False, True, True, False)
    neu = load_config(tmp_path).permissions
    assert neu.rechte_modus == "mittel" and neu.auto_confirm is True and neu.vollzugriff is False


def test_legacy_stuetzraeder_setzt_rechte_modus_zurueck(tmp_path):
    c = _cli(tmp_path)
    c.set_rechte_modus("streng")
    assert c.permissions.settings.rechte_modus == "streng"
    c.set_training_wheels_stufe("aus")          # klassischer Schalter -> Modus zuruecksetzen
    assert c.permissions.settings.rechte_modus == ""
    c.set_training_wheels_stufe("alles")        # nur "alles" entspricht einem Modus
    assert c.permissions.settings.rechte_modus == "alles"
