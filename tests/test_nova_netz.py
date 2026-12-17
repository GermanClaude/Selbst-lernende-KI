"""Nova-Netz (17.12.2026): Erkennen, Koppeln per Code (gegen Mithoerer), verschluesselte Nachrichten, Gedaechtnis
teilen, Auftraege. Zwei Novas im selben Prozess, das "Netz" ist eine eingesteckte Funktion - nichts geht ins echte Netz."""
from __future__ import annotations

import json

import pytest

from assistant import nova_netz as N


class Netz:
    """Leitet Anfragen an die Nova unter (adresse, port) weiter - wie HTTP, nur im Speicher."""

    def __init__(self):
        self.geraete: dict[tuple, N.NovaNetz] = {}
        self.mitschnitt: list = []

    def sender(self, von_adresse):
        def senden(adresse, port, pfad, body, timeout):
            ziel = self.geraete.get((adresse, port))
            if ziel is None:
                return {"ok": False, "error": "nicht erreichbar"}
            self.mitschnitt.append((pfad, json.dumps(body)))
            return ziel.anfrage(pfad, json.loads(json.dumps(body)), von_adresse)
        return senden


def _nova(tmp_path, netz, name, adresse, **kw):
    ereignisse = []
    n = N.NovaNetz(tmp_path / name, name=name, port=8767, ereignis=ereignisse.append,
                   sender=netz.sender(adresse), **kw)
    netz.geraete[(adresse, 8767)] = n
    n.ereignisse = ereignisse
    return n


def _sehen(a, b, adresse_b):
    assert a.ruf_empfangen(json.dumps(b.steckbrief()).encode(), adresse_b)


def _koppeln(a, b, adr_a="192.168.1.10", adr_b="192.168.1.20"):
    _sehen(a, b, adr_b)
    _sehen(b, a, adr_a)
    a.koppeln_start(b.id)
    code = [e for e in b.ereignisse if e["art"] == "kopplung_code"][-1]["code"]
    return code


def test_erkennen_nur_im_eigenen_netz(tmp_path):
    netz = Netz()
    a = _nova(tmp_path, netz, "Buero", "192.168.1.10")
    b = _nova(tmp_path, netz, "Wohnzimmer", "192.168.1.20")
    ruf = json.dumps(b.steckbrief()).encode()
    assert a.ruf_empfangen(ruf, "8.8.8.8") is None                 # aus dem Internet: nie
    assert a.ruf_empfangen(b"kein json", "192.168.1.20") is None
    assert a.ruf_empfangen(json.dumps(a.steckbrief()).encode(), "192.168.1.10") is None   # sich selbst nicht
    g = a.ruf_empfangen(ruf, "192.168.1.20")
    assert g["name"] == "Wohnzimmer" and a.sichtbare()[0]["gekoppelt"] is False
    assert [e["art"] for e in a.ereignisse] == ["gesehen"]
    assert a.anfrage("/netz/koppeln/1", {"id": b.id}, "203.0.113.5")["ok"] is False


def test_koppeln_mit_code_und_dann_verschluesselt_reden(tmp_path):
    netz = Netz()
    a = _nova(tmp_path, netz, "Buero", "192.168.1.10", auftrag=lambda von, text: f"{von} sagt: {text.upper()}")
    b = _nova(tmp_path, netz, "Wohnzimmer", "192.168.1.20", auftrag=lambda von, text: f"erledigt: {text}")
    code = _koppeln(a, b)
    assert len(code) == 6 and code.isdigit()
    assert b.zustand()["kopplungen"][0]["code"] == code          # B zeigt den Code
    with pytest.raises(ValueError, match="stimmt nicht"):
        a.koppeln_code(b.id, "000000" if code != "000000" else "111111")
    assert a.koppeln_code(b.id, code[:3] + " " + code[3:])["ok"]   # Leerzeichen egal
    assert b.id in a.partner and a.id in b.partner
    assert a.partner[b.id]["schluessel"] == b.partner[a.id]["schluessel"]
    # der Code ging nie uebers Netz, der Schluessel auch nicht
    for _pfad, roh in netz.mitschnitt:
        assert code not in roh and a.partner[b.id]["schluessel"] not in roh
    # Auftrag hin und zurueck, verschluesselt
    assert a.auftrag_senden(b.id, "Licht aus") == "erledigt: Licht aus"
    assert b.auftrag_senden(a.id, "hallo") == "Wohnzimmer sagt: HALLO"
    assert "Licht aus" not in netz.mitschnitt[-2][1]               # im Mitschnitt nur Zeichensalat
    # Neustart: Partner sind gespeichert
    a2 = N.NovaNetz(tmp_path / "Buero", name="Buero")
    assert b.id in a2.partner


def test_mithoerer_in_der_mitte_kommt_nicht_durch(tmp_path):
    """M sitzt dazwischen und gibt sich A gegenueber als B aus. Der Mensch tippt bei A den Code ein, den B zeigt -
    M kennt ihn nicht, also scheitert A; B ist mit niemandem gekoppelt."""
    netz = Netz()
    a = _nova(tmp_path, netz, "A", "192.168.1.10")
    b = _nova(tmp_path, netz, "B", "192.168.1.20")
    m = _nova(tmp_path, netz, "M", "192.168.1.66")
    a.ruf_empfangen(json.dumps(dict(b.steckbrief(), id=m.id)).encode(), "192.168.1.66")   # "B" unter M's Adresse
    a.koppeln_start(m.id)
    _sehen(m, b, "192.168.1.20")
    m.koppeln_start(b.id)
    code_bei_b = [e for e in b.ereignisse if e["art"] == "kopplung_code"][-1]["code"]
    with pytest.raises(ValueError, match="stimmt nicht"):
        a.koppeln_code(m.id, code_bei_b)
    assert not a.partner and not b.partner and not m.partner
    # der Code ging nie uebers Netz
    assert all(code_bei_b not in roh for _p, roh in netz.mitschnitt)


def test_wer_den_bildschirm_nicht_sieht_kann_nicht_still_koppeln(tmp_path):
    """Frueherer Entwurf (Code aus dem Schluessel abgeleitet) liess das zu - mit SPAKE2 muss man den Code kennen."""
    netz = Netz()
    angreifer = _nova(tmp_path, netz, "Angreifer", "192.168.1.99")
    b = _nova(tmp_path, netz, "B", "192.168.1.20")
    _sehen(angreifer, b, "192.168.1.20")
    angreifer.koppeln_start(b.id)
    echter = [e for e in b.ereignisse if e["art"] == "kopplung_code"][-1]["code"]
    geraten = [c for c in ("000000", "123456", "999999", "111111") if c != echter][:3]
    for c in geraten[:2]:
        with pytest.raises(ValueError, match="stimmt nicht"):
            angreifer.koppeln_code(b.id, c)
    with pytest.raises(ValueError, match="abgebrochen"):
        angreifer.koppeln_code(b.id, geraten[2])
    assert not b.partner and not angreifer.partner
    assert b.zustand()["kopplungen"] == []                   # der Code ist verbrannt
    assert [e["art"] for e in b.ereignisse][-1] == "kopplung_abgebrochen"


def test_spake2_mathe():
    w = N.code_zu_w("123456", "a", "b")
    x, t = N.spake_start(w, "a")
    y, s = N.spake_start(w, "b")
    ka = N.spake_schluessel(w, x, s, "a", "a", "b", t, s)
    kb = N.spake_schluessel(w, y, t, "b", "a", "b", t, s)
    assert ka == kb
    falsch = N.code_zu_w("123457", "a", "b")
    assert N.spake_schluessel(falsch, x, s, "a", "a", "b", t, s) != kb
    with pytest.raises(PermissionError):
        N._element("1")
    with pytest.raises(PermissionError):
        N._element(format(N._P - 1, "x"))                    # Element der Ordnung 2: abgewiesen
    assert N._element(format(t, "x")) == t


def test_wiederholte_oder_gefaelschte_nachrichten_werden_abgelehnt(tmp_path):
    netz = Netz()
    a = _nova(tmp_path, netz, "A", "192.168.1.10")
    b = _nova(tmp_path, netz, "B", "192.168.1.20", auftrag=lambda v, t: "ok")
    a.koppeln_code(b.id, _koppeln(a, b))
    a.auftrag_senden(b.id, "einmal")
    letzte = json.loads([r for p, r in netz.mitschnitt if p == "/netz/nachricht"][-1])
    assert b.anfrage("/netz/nachricht", letzte, "192.168.1.10")["error"] == "Wiederholung"
    kaputt = dict(letzte, paket=dict(letzte["paket"], mac="0" * 64))
    assert b.anfrage("/netz/nachricht", kaputt, "192.168.1.10")["ok"] is False
    alt = N.versiegeln(bytes.fromhex(a.partner[b.id]["schluessel"]), {"art": "hallo"}, 1000.0)
    assert b.anfrage("/netz/nachricht", {"id": a.id, "paket": alt}, "192.168.1.10")["error"] == "zu alt"
    fremd = N.versiegeln(b"x" * 32, {"art": "hallo"}, a._uhr())
    assert b.anfrage("/netz/nachricht", {"id": a.id, "paket": fremd}, "192.168.1.10")["ok"] is False


def test_gedaechtnis_wird_geteilt_und_ist_abschaltbar(tmp_path):
    netz = Netz()
    speicher = {"A": {"fakten": ["mag Tee"]}, "B": {"fakten": ["hat einen Hund"]}}

    def bauen(name, adresse):
        def export():
            return {"fakten": list(speicher[name]["fakten"])}

        def importieren(d):
            neu = [f for f in d.get("fakten", []) if f not in speicher[name]["fakten"]]
            speicher[name]["fakten"] += neu
            return {"neu": len(neu)}
        return _nova(tmp_path, netz, name, adresse, sync_export=export, sync_import=importieren)

    a, b = bauen("A", "192.168.1.10"), bauen("B", "192.168.1.20")
    a.koppeln_code(b.id, _koppeln(a, b))
    assert a.abgleichen(b.id)["ergebnis"] == {"neu": 1}
    assert sorted(speicher["A"]["fakten"]) == sorted(speicher["B"]["fakten"]) == ["hat einen Hund", "mag Tee"]
    b.einstellen(a.id, False)
    speicher["A"]["fakten"].append("geheim")
    a.abgleichen(b.id)
    assert "geheim" not in speicher["B"]["fakten"]


def test_falscher_code_dreimal_bricht_ab_und_zu_viele_fehler_sperren(tmp_path):
    netz = Netz()
    a = _nova(tmp_path, netz, "A", "192.168.1.10")
    b = _nova(tmp_path, netz, "B", "192.168.1.20")
    code = _koppeln(a, b)
    falsch = "123456" if code != "123456" else "654321"
    with pytest.raises(ValueError, match="6 Ziffern"):
        a.koppeln_code(b.id, "12345")
    for _ in range(2):
        with pytest.raises(ValueError, match="stimmt nicht"):
            a.koppeln_code(b.id, falsch)
    assert a.koppeln_code(b.id, code)["ok"]                 # dritter Versuch richtig: klappt noch
    a.trennen(b.id)
    b.trennen(a.id)
    code = _koppeln(a, b)
    for _ in range(2):
        with pytest.raises(ValueError):
            a.koppeln_code(b.id, falsch)
    with pytest.raises(ValueError, match="abgebrochen"):
        a.koppeln_code(b.id, falsch)
    with pytest.raises(ValueError, match="Keine laufende"):
        a.koppeln_code(b.id, code)
    for _ in range(N.MAX_VERSUCHE):
        b.anfrage("/netz/nachricht", {"id": "x" * 8, "paket": {}}, "192.168.1.99")
    assert "Pause" in b.anfrage("/netz/koppeln/1", {"id": "y" * 8}, "192.168.1.99")["error"]


def test_usb_stick_wird_vollstaendig_beschrieben(tmp_path, monkeypatch):
    from assistant import usb_nova as U

    quelle = tmp_path / "programm"
    (quelle / "_internal").mkdir(parents=True)
    (quelle / "KI-App.exe").write_bytes(b"MZ" + b"0" * 1000)
    (quelle / "_internal" / "teil.dll").write_bytes(b"x" * 5000)
    stick = tmp_path / "stick"
    stick.mkdir()
    root = tmp_path / "pc"
    root.mkdir()
    (root / ".env").write_text("GEHEIM=1", encoding="utf-8")
    lw = str(stick)[:2]
    monkeypatch.setattr(U, "Path", lambda *a: __import__("pathlib").Path(*a) if a[0] != lw + "\\" else stick)
    fake = [{"laufwerk": lw, "name": "STICK", "frei": 10 ** 9, "gesamt": 10 ** 9, "hat_nova": False}]
    meldungen = []
    assert U.anlegen_starten("Z:", root, quelle=quelle, laufwerke_fn=lambda: fake)["ok"] is False   # kein Stick
    r = U.anlegen_starten(lw, root, quelle=quelle, laufwerke_fn=lambda: fake, melde=meldungen.append, im_thread=False)
    assert r["ok"], r
    ziel = stick / "Nova"
    assert (ziel / "programm" / "KI-App.exe").is_file() and (ziel / "programm" / "_internal" / "teil.dll").is_file()
    cmd = (ziel / "Nova starten.cmd").read_bytes().decode("ascii")
    assert "NOVA_DATEN=%~dp0daten" in cmd and "programm\\KI-App.exe" in cmd and "NOVA_STARTER" not in cmd
    assert cmd.count("\r\n") == cmd.count("\n") and "\r\r" not in cmd
    einst = (ziel / "daten" / "config" / "settings.toml").read_text(encoding="utf-8")
    assert "sichtbar = true" in einst and 'art = "usb"' in einst and 'modus = "aus"' in einst
    assert not (ziel / "daten" / ".env").exists()            # Schluessel nur auf ausdruecklichen Wunsch
    assert meldungen[-1]["fertig"] is True
    # zweites Mal (Update): Daten auf dem Stick bleiben, Schluessel jetzt erlaubt
    (ziel / "daten" / "config" / "settings.toml").write_text("[netz]\nname = \"Mein Stick\"\n", encoding="utf-8")
    U.anlegen_starten(lw, root, quelle=quelle, laufwerke_fn=lambda: fake, schluessel=True, im_thread=False)
    assert "Mein Stick" in (ziel / "daten" / "config" / "settings.toml").read_text(encoding="utf-8")
    assert (ziel / "daten" / ".env").read_text(encoding="utf-8") == "GEHEIM=1"
    assert not (ziel / "programm.neu").exists()


def test_usb_geht_nur_in_der_installierten_nova(tmp_path):
    from assistant import usb_nova as U

    assert U.programm_quelle() is None                    # Tests laufen aus dem Quellcode
    assert U.anlegen_starten("F:", tmp_path)["ok"] is False
    assert U.zustand()["moeglich"] is False


def test_werkzeug_und_controller_anbindung(tmp_path):
    from assistant.app.controller_netz import NetzMixin
    from assistant.tools.base import ToolContext
    from assistant.tools.nova_netz_tool import NovaNetzTool

    netz = Netz()
    a = _nova(tmp_path, netz, "Buero", "192.168.1.10")
    b = _nova(tmp_path, netz, "Wohnzimmer", "192.168.1.20", auftrag=lambda von, text: f"mach ich: {text}")
    a.koppeln_code(b.id, _koppeln(a, b))

    class Rechte:
        def __init__(self):
            self.gefragt = []

        def require(self, risk, beschreibung):
            self.gefragt.append((int(risk), beschreibung))

    class Ctl:
        pass

    ctl = Ctl()
    ctl.netz = a
    rechte = Rechte()
    ctx = ToolContext(permissions=rechte)
    ctx.extra["netz_api"] = lambda: ctl
    tool = NovaNetzTool()
    assert "Wohnzimmer" in tool.run(ctx, "liste")
    assert tool.run(ctx, "auftrag", ziel="wohnz", text="Video rendern") == "Wohnzimmer antwortet: mach ich: Video rendern"
    assert rechte.gefragt[-1][0] == 1                     # Auftrag an andere Nova = mittleres Risiko (fragt ggf.)
    assert "Keine gekoppelte" in tool.run(ctx, "auftrag", ziel="Keller", text="x")
    # Mixin: Auftrag aus dem Netz landet in Auftragsliste + Chat, abschaltbar
    from types import SimpleNamespace

    m = NetzMixin.__new__(NetzMixin)
    eingereicht, notizen, angelegt = [], [], []
    m.config = SimpleNamespace(netz=SimpleNamespace(auftraege_annehmen=True))
    m.__dict__["_netz"] = a
    m.submit = eingereicht.append
    m._notice = lambda t, k="info": notizen.append(t)
    m.auftraege = SimpleNamespace(anlegen=lambda *x, **k: angelegt.append((x, k)))
    assert "Angenommen" in m._netz_auftrag("Wohnzimmer", "Backup machen")
    assert "Wohnzimmer" in eingereicht[0] and "Backup machen" in eingereicht[0] and angelegt[0][1]["quelle"] == "netz"
    m.config.netz.auftraege_annehmen = False
    assert "keine Auftraege" in m._netz_auftrag("Wohnzimmer", "noch was")
    assert len(eingereicht) == 1


def test_echt_ueber_http_auf_loopback(tmp_path):
    """Zwei echte Tore (HTTP) auf 127.0.0.1 - ohne Rundruf, nichts geht ins Heimnetz."""
    a = N.NovaNetz(tmp_path / "A", name="A", port=0, auftrag=lambda von, t: "A: " + t)
    codes = []
    b = N.NovaNetz(tmp_path / "B", name="B", port=0, auftrag=lambda von, t: f"B hat '{t}' von {von}",
                   ereignis=lambda e: codes.append(e.get("code")) if e["art"] == "kopplung_code" else None)
    try:
        assert a.starten(bind="127.0.0.1", rundruf=False) and b.starten(bind="127.0.0.1", rundruf=False)
        a.ruf_empfangen(json.dumps(b.steckbrief()).encode(), "127.0.0.1")
        a.koppeln_start(b.id)
        assert a.koppeln_code(b.id, codes[-1])["ok"]
        assert a.auftrag_senden(b.id, "Licht an") == "B hat 'Licht an' von A"
        assert b.auftrag_senden(a.id, "hallo") == "A: hallo"      # B kennt A (Adresse + Port) aus der Kopplung
    finally:
        a.stoppen()
        b.stoppen()


def test_netz_und_labor_apis_nur_mit_schluessel(tmp_path):
    """Regression: /api/netz, /api/labor, /api/labor/bild standen kurz VOR der Schluessel-Pruefung."""
    import urllib.error
    import urllib.request

    from assistant.app.controller import AppController
    from assistant.app.server import AppServer
    from assistant.config import load_config

    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    srv = AppServer(lambda broadcast: AppController(cfg, broadcast))
    srv.start()
    try:
        basis = f"http://127.0.0.1:{srv.port}"
        for pfad in ("/api/netz", "/api/labor", "/api/labor/bild?id=x&name=y"):
            with pytest.raises(urllib.error.HTTPError) as fehler:
                urllib.request.urlopen(basis + pfad, timeout=10)
            assert fehler.value.code == 403, pfad
        anfrage = urllib.request.Request(basis + "/api/netz", headers={"X-KI-Token": srv.token})
        with urllib.request.urlopen(anfrage, timeout=10) as r:
            z = json.loads(r.read())
        assert z["ok"] and z["sichtbar"] is False and z["laeuft"] is False and z["usb"]["moeglich"] is False
        with urllib.request.urlopen(f"{basis}/netz?t={srv.token}", timeout=10) as r:
            assert "Nova-Netz" in r.read().decode("utf-8")
    finally:
        srv.controller.shutdown()
        srv.stop()
