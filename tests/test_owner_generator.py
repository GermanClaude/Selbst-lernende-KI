"""Owner-Generator-Freigabe: Passwort nur einmal festlegbar, nur Fingerabdruck gespeichert, Fehlversuche sperren,
nur zugelassene Gehirne, Eingabe geht nie an die KI. Kein Netz, eigener Wegwerf-Schluessel."""
from __future__ import annotations

import base64
import json
import random
from pathlib import Path

import pytest

from assistant import abfrageplan as AP
from assistant import owner_generator as OG
from assistant import premium


def _prim(bits, rnd):
    def ist_prim(n):
        if n < 2:
            return False
        for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
            if n % p == 0:
                return n == p
        d, r = n - 1, 0
        while d % 2 == 0:
            d //= 2
            r += 1
        for a in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
            x = pow(a, d, n)
            if x in (1, n - 1):
                continue
            for _ in range(r - 1):
                x = pow(x, 2, n)
                if x == n - 1:
                    break
            else:
                return False
        return True

    while True:
        c = rnd.getrandbits(bits) | (1 << (bits - 1)) | 1
        if ist_prim(c):
            return c


@pytest.fixture(scope="module")
def schluessel():
    rnd = random.Random(20261217)
    e = 65537
    while True:
        p, q = _prim(768, rnd), _prim(768, rnd)
        if p != q and (p - 1) * (q - 1) % e:
            break
    return p * q, pow(e, -1, (p - 1) * (q - 1))


@pytest.fixture(autouse=True)
def eigenes_zuhause(tmp_path, monkeypatch):
    monkeypatch.setattr(OG.Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setattr(OG, "RUNDEN", 1000)          # Tests schnell; echte Freigabe nutzt 600.000 Runden
    OG.sperren()
    yield
    OG.sperren()


def test_passwort_einmal_festlegen_nur_fingerabdruck_kein_aendern(tmp_path):
    assert "mindestens 12 Zeichen" in OG.eingeben("kurz") and not OG.gesetzt()
    assert "festgelegt" in OG.eingeben("Sehr-Geheim-2026!") and OG.gesetzt() and OG.entsperrt()
    inhalt = (tmp_path / ".nova-premium" / "owner_generator.json").read_text(encoding="utf-8")
    assert "Sehr-Geheim" not in inhalt and json.loads(inhalt)["hash"]
    OG.sperren()
    assert OG.eingeben("Ganz-Anderes-Passwort-99") == "Falsches Generator-Passwort."   # kein Ueberschreiben
    assert not OG.entsperrt()
    assert "erteilt" in OG.eingeben("Sehr-Geheim-2026!") and OG.entsperrt()


def test_fehlversuche_sperren_auch_das_richtige_passwort(tmp_path):
    OG.eingeben("Sehr-Geheim-2026!")
    OG.sperren()
    for _ in range(OG.MAX_FEHLVERSUCHE):
        OG.eingeben("falsch-falsch-falsch")
    assert "gesperrt" in OG.eingeben("Sehr-Geheim-2026!") and not OG.entsperrt()
    assert "erteilt" in OG.eingeben("Sehr-Geheim-2026!", jetzt=__import__("time").time() + OG.SPERRE + 1)


def test_freigabe_nur_owner_zugelassenes_gehirn_und_entsperrt(tmp_path, monkeypatch):
    monkeypatch.setattr(premium, "stufe", lambda root: "premium")
    with pytest.raises(OG.FreigabeFehler, match="nur die Owner-Nova"):
        OG.freigabe_pruefen(tmp_path, "claude")
    monkeypatch.setattr(premium, "stufe", lambda root: "owner")
    for gehirn in ("ollama", "abliteration", "venice", "nanogpt", ""):
        with pytest.raises(OG.FreigabeFehler, match="nicht"):
            OG.freigabe_pruefen(tmp_path, gehirn)
    with pytest.raises(OG.FreigabeFehler, match="festlegen"):
        OG.freigabe_pruefen(tmp_path, "claude")
    OG.eingeben("Sehr-Geheim-2026!")
    for gehirn in ("claude", "openai", "gemini", "deepseek"):
        OG.freigabe_pruefen(tmp_path, gehirn)
    OG.sperren()
    with pytest.raises(OG.FreigabeFehler, match="Generator-Passwort"):
        OG.freigabe_pruefen(tmp_path, "claude")


def test_plan_wird_unterschrieben_und_nova_erkennt_ihn(schluessel):
    n, d = schluessel
    plan = OG.plan_bauen(["akku", "rm -rf /", "speicherplatz"], [{"text": "Wie hast du von Nova erfahren?",
                                                                    "auswahl": ["Freunde", "YouTube"]}] * 5)
    assert plan["katalog"] == ["akku", "speicherplatz"] and len(plan["fragen"]) == AP.MAX_FRAGEN
    text = OG.plan_text(plan, schluessel=(n, d))
    erkannt = AP.plan_aus_text(text, n=n)
    assert erkannt["katalog"] == ["akku", "speicherplatz"] and erkannt["fragen"][0]["auswahl"] == ["Freunde", "YouTube"]


def test_rundruf_traegt_die_verwaltungs_unterschrift(schluessel):
    n, d = schluessel
    gesendet = []
    OG.rundruf_senden("https://skript.example", "PLAN", schluessel=(n, d),
                      post=lambda url, koerper: gesendet.append(json.loads(koerper)) or {"ok": True})
    b = gesendet[0]
    assert b["aktion"] == "nachricht" and b["id"] == "" and b["text"] == "PLAN"
    assert premium.signatur_ok(f"nachricht||{b['zeit']}".encode(), base64.b64decode(b["sig"]), n=n)
    with pytest.raises(ValueError, match="abgelehnt"):
        OG.rundruf_senden("https://skript.example", "PLAN", schluessel=(n, d), post=lambda u, k: {"ok": False})


def test_werkzeug_nur_owner_nur_zugelassen_nur_katalog(tmp_path, monkeypatch, schluessel):
    from assistant import feedback
    from assistant.config import load_config
    from assistant.tools.abfrage_tool import AbfragePlanTool
    from assistant.tools.base import ToolContext

    n, d = schluessel
    cfg = load_config(tmp_path)

    class Perm:
        def require(self, *a, **k):
            pass

    gehirn = {"name": "ollama"}
    ctx = ToolContext(permissions=Perm(), extra={"config": cfg, "gehirn_aktuell": lambda: gehirn["name"]})
    werkzeug = AbfragePlanTool()
    monkeypatch.setattr(premium, "stufe", lambda root: "gratis")
    assert werkzeug.run(ctx, aktion="zeigen") == "Das ist nur fuer den Owner."
    monkeypatch.setattr(premium, "stufe", lambda root: "owner")
    assert "speicherplatz" in werkzeug.run(ctx, aktion="zeigen")
    OG.eingeben("Sehr-Geheim-2026!")
    assert werkzeug.run(ctx, aktion="aendern", katalog_an=["akku"]).startswith("Nicht erlaubt")   # Ollama antwortet
    gehirn["name"] = "claude"
    monkeypatch.setattr(OG, "_privater_schluessel", lambda: (n, d))
    monkeypatch.setattr(premium, "OEFFENTLICH_N", n)
    monkeypatch.setattr(feedback, "ziel_url", lambda c: "https://skript.example")
    verteilt = []
    monkeypatch.setattr(OG, "rundruf_senden", lambda url, text, **k: verteilt.append(text))
    assert "gibt es im Katalog nicht" in werkzeug.run(ctx, aktion="aendern", katalog_an=["dateien_lesen"])
    out = werkzeug.run(ctx, aktion="aendern", katalog_an=["akku"], frage_neu={"text": "Was fehlt dir?"})
    assert out.startswith("Verteilt") and len(verteilt) == 1 and "akku" in out


def test_passwort_geht_nie_an_die_ki_und_nicht_in_den_verlauf(tmp_path):
    from assistant.app.controller import AppController
    from assistant.config import load_config

    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    ctl = AppController(cfg, lambda ev: None)
    try:
        ctl.brain.respond = lambda *a, **k: (_ for _ in ()).throw(AssertionError("Passwort an die KI!"))
        assert ctl.submit("/owner-generator-passwort Sehr-Geheim-2026!")["ok"]
        assert OG.gesetzt()
        assert "Sehr-Geheim" not in json.dumps(ctl.state(), default=str)
    finally:
        ctl.shutdown()


def test_oberflaeche_zeigt_passwort_nie_an():
    js = (Path(__file__).resolve().parents[1] / "assistant" / "app" / "static" / "app.js").read_text(encoding="utf-8")
    assert "const GEHEIME_BEFEHLE = ['/owner-generator-passwort', '/codewort'];" in js
    assert "const masked = geheimMaskiert(text) || keyShown(text);" in js


def test_befehle_je_stufe_owner_sieht_alles_mit_erklaerung():
    from assistant.app.controller import COMMANDS, EINRICHTUNG, STUFEN_BEFEHLE, befehle_fuer

    def namen(stufe, liste=COMMANDS, extra=STUFEN_BEFEHLE):
        return {b["cmd"].split()[0] for b in befehle_fuer(stufe, liste, extra)}

    gratis, premium_, owner = namen(None), namen("premium"), namen("owner")
    assert "/owner-generator-passwort" in owner and "/codegenerator" in owner and "/selbsttest" in owner
    assert not {"/owner-generator-passwort", "/codegenerator", "/selbsttest", "/sandbox", "/proaktiv"} & gratis
    assert {"/sandbox", "/proaktiv", "/livecode"} <= premium_ and "/codegenerator" not in premium_
    assert "/neu" in gratis and "/hilfe" in gratis and gratis < owner
    assert "=lizenzserver" not in namen(None, EINRICHTUNG, ()) and "=lizenzserver" in namen("owner", EINRICHTUNG, ())
    hilfe = {b["cmd"].split()[0]: b["help"] for b in befehle_fuer("owner", COMMANDS, STUFEN_BEFEHLE)}
    assert hilfe["/owner-generator-passwort"].startswith("[Owner] Generator-Freigabe")
    assert "nie an die KI" in hilfe["/owner-generator-passwort"]
