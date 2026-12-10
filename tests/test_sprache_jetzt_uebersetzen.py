"""Einstellungen: Uebersetzungsstand der Oberflaechen-Sprache + Knopf "Jetzt uebersetzen".

Der Knopf gibt Nova nur den Auftrag (normale Chat-Nachricht); uebersetzt wird mit dem vorhandenen Werkzeug
'oberflaeche_sprache'. Offline, ohne Netz.
"""
from pathlib import Path

from assistant import sprachen
from assistant.app.controller import AppController
from assistant.config import load_config

STATIC = Path(__file__).resolve().parents[1] / "assistant" / "app" / "static"


def _ctl(tmp_path, sprache):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    cfg.oberflaeche.sprache = sprache
    return AppController(cfg, lambda *_: None)


def test_stand_fuer_unfertige_sprache(tmp_path):
    # Eine Sprache suchen, der noch Texte fehlen (die 7 vollstaendigen liefern 0).
    code = next((c for c in sprachen.codes() if sprachen.fortschritt(c)["fehlen"] > 0), "")
    if not code:
        return                       # alle fertig uebersetzt - dann gibt es keinen Knopf, auch gut
    r = _ctl(tmp_path, code).einstellungen_lesen()
    st = r["sprache_stand"]
    assert r["ok"] and st["code"] == code and st["fehlen"] > 0
    assert 0 <= st["prozent"] < 100 and st["name"]


def test_deutsch_braucht_nichts(tmp_path):
    st = _ctl(tmp_path, "de").einstellungen_lesen()["sprache_stand"]
    assert st["code"] == "de" and st["fehlen"] == 0 and st["prozent"] == 100


def test_panel_hat_knopf_der_nova_den_auftrag_gibt():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "function spracheStand(box, st)" in js
    assert "spracheStand(stand, r.sprache_stand)" in js
    block = js.split("function spracheStand(box, st)", 1)[1].split("const AKT_TYPEN", 1)[0]
    assert "Jetzt übersetzen" in block and "oberflaeche_sprache" in block
    assert "send(" in block and "post(" not in block   # nur ein Auftrag im Chat, kein Direkt-Endpunkt
