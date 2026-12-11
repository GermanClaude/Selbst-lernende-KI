"""Werkzeug als eigenes Programmfenster: zweites pywebview-Fenster im Solo-Modus (ohne echtes Fenster)."""
from __future__ import annotations

from pathlib import Path

from assistant.app.controller import AppController as Controller


class _Ereignisse:
    def __init__(self):
        self.closed = _Haken()


class _Haken:
    def __init__(self):
        self.fns = []

    def __iadd__(self, fn):
        self.fns.append(fn)
        return self


class _Fenster:
    def __init__(self, titel, adresse):
        self.titel, self.adresse, self.gezeigt = titel, adresse, 0
        self.events = _Ereignisse()

    def show(self):
        self.gezeigt += 1


class _Ctl:
    """Nur die Felder, die werkzeug_fenster_oeffnen braucht."""
    werkzeug_fenster_oeffnen = Controller.werkzeug_fenster_oeffnen


def test_oeffnet_solo_fenster_und_holt_es_nur_nach_vorne():
    offen = []
    c = _Ctl()
    c._neues_fenster = lambda titel, adresse: offen.append(_Fenster(titel, adresse)) or offen[-1]
    c._haupt_url = "http://127.0.0.1:5000/?t=abc"
    r = c.werkzeug_fenster_oeffnen("kirat", "KI-Rat<script>")
    assert r == {"ok": True, "fenster": "nativ"} and len(offen) == 1
    assert offen[0].adresse == "http://127.0.0.1:5000/?t=abc&werkzeug=kirat&solo=1"
    assert offen[0].titel == "Nova – KI-Ratscript"
    assert c.werkzeug_fenster_oeffnen("kirat")["fenster"] == "nativ" and len(offen) == 1 and offen[0].gezeigt == 1
    for fn in offen[0].events.closed.fns:     # Fenster zu -> naechstes Mal wieder ein neues
        fn()
    c.werkzeug_fenster_oeffnen("kirat")
    assert len(offen) == 2


def test_unbekanntes_werkzeug_und_browser_ersatz():
    c = _Ctl()
    assert c.werkzeug_fenster_oeffnen("../etc")["ok"] is False
    assert c.werkzeug_fenster_oeffnen("virenscan") == {"ok": True, "fenster": "browser"}   # kein Programmfenster


def test_oberflaeche_hat_solo_modus():
    js = (Path(__file__).resolve().parents[1] / "assistant" / "app" / "static" / "app.js").read_text(encoding="utf-8")
    assert "solo') === '1'" in js and "openSolo" in js and "/api/fenster" in js
