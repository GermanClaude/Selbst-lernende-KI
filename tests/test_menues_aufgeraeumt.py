"""Menues aufgeraeumt: "/" nur fuer echte Befehle, "=" fuer Einrichtung/Anmeldung; Seitenmenue geordnet."""
import re
from pathlib import Path

from assistant.app import controller as C

STATIC = Path(__file__).resolve().parents[1] / "assistant" / "app" / "static"


def test_einrichtung_ist_eigenes_menue():
    befehle = {c.split()[0] for c, _h in C.COMMANDS}
    assert all(c.startswith("/") for c, _h in C.COMMANDS)
    assert all(c.startswith("=") for c, _h in C.EINRICHTUNG)
    for weg in ("/gehirn", "/plugins", "/konnektoren", "/lizenzserver", "/telegram", "/verknuepfung"):
        assert weg not in befehle                               # Einrichtung steht nicht mehr im "/"-Menue
    assert "=discord token <TOKEN>" in [c for c, _h in C.EINRICHTUNG]
    namen = [c for c, _h in C.COMMANDS]
    assert len(namen) == len(set(namen))                         # keine doppelten Eintraege mehr (frueher 2x /discord)
    assert "/community" in befehle and "/discord" not in befehle


def test_gleich_wird_nur_fuer_bekannte_namen_zum_befehl():
    u = C.einrichtung_umschreiben
    assert u("=discord token abc") == "/discord token abc"
    assert u("=Gehirn") == "/gehirn"
    assert u("=wachwort an") == "/wachwort an"
    for bleibt in ("=SUMME(A1:A3)", "=2+2", "= hallo", "=discordx", "normal", "", "/status"):
        assert u(bleibt) == bleibt


def test_geheime_angaben_bleiben_verdeckt_auch_mit_gleich():
    text = C.einrichtung_umschreiben("=discord token GEHEIM123")
    _verarbeitet, anzeige = C._mask_key(text)
    assert anzeige and "GEHEIM123" not in anzeige


def test_oberflaeche_kennt_das_gleich_menue():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert "s.einrichtung" in js and "function einrichtungUmschreiben" in js
    assert "einrichtung.filter((c) => c.cmd.toLowerCase().startsWith('=' + q.slice(1)))" in js   # /gehirn -> =gehirn
    assert "text = einrichtungUmschreiben(" in js and "'Einrichtung & Anmeldung'" in js
    assert "<kbd>=</kbd> Einrichtung" in html
    gemeinschaft = [z for z in html.split("\n") if "Discord-Gemeinschaft" in z and "data-cmd=" in z]
    assert gemeinschaft and all('data-cmd="/community"' in z for z in gemeinschaft)   # nicht die Bot-Einrichtung


def test_seitenmenue_gruppen():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    gruppen, aktuell = {}, None
    for zeile in html.split("\n"):
        k = re.search(r'class="sb-heading">.*data-i18n="([^"]+)"', zeile)
        if k:
            aktuell = k.group(1)
        w = re.search(r'class="sb-btn" type="button" data-werkzeug="([a-z]+)"', zeile)
        if w and aktuell:
            gruppen.setdefault(aktuell, []).append(w.group(1))
    assert gruppen["Sicherheit &amp; Netz"][:2] == ["virenscan", "schutz"]
    assert "tagesbrief" in gruppen["Wissen"] and "discord" in gruppen["Kommunikation"]
    alle = [w for ws in gruppen.values() for w in ws]
    assert len(alle) == len(set(alle))                             # jedes Werkzeug genau einmal
