"""Die heute Nacht neuen Seiten-Reiter auf Controller-Ebene: Aktivitaets-Reiter (J),
Nachrichten-Farben (U). Prueft die Endpunkte inkl. unsauberer Eingaben (Politur/Sicherheit)
sowie End-to-End ueber den echten AppServer (Query-Parsing der Routen)."""
import json
import urllib.error
import urllib.request

import pytest

from assistant.app.controller import AppController
from assistant.app.server import AppServer
from assistant.config import load_config


def _ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda *_: None)


@pytest.fixture
def server(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    srv = AppServer(lambda broadcast: AppController(cfg, broadcast))
    srv.start()
    try:
        yield srv
    finally:
        srv.controller.shutdown()
        srv.stop()


def _req(server, path, body=None):
    headers = {"Content-Type": "application/json", "X-KI-Token": server.token}
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"http://127.0.0.1:{server.port}{path}", data=data,
                                 headers=headers, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as exc:
        return exc.code, None


# -- Aktivitaets-Reiter (J) ---------------------------------------------------------
def test_aktivitaet_lesen_und_leeren(tmp_path):
    from assistant import aktivitaet
    ctl = _ctl(tmp_path)
    root = ctl.config.project_root
    aktivitaet.erfassen(root, "werkzeug", "etwas getan", name="datei_lesen")
    aktivitaet.erfassen(root, "hinweis", "ein hinweis")
    r = ctl.aktivitaet_lesen()
    assert r["ok"] and len(r["eintraege"]) == 2
    assert "werkzeug" in r["typen"]
    # Filtern auf einen Typ
    nur = ctl.aktivitaet_lesen(typen=["werkzeug"])
    assert [e["typ"] for e in nur["eintraege"]] == ["werkzeug"]
    # Leeren
    assert ctl.aktivitaet_leeren()["ok"]
    assert ctl.aktivitaet_lesen()["eintraege"] == []


def test_aktivitaet_typ_als_string_haerte(tmp_path):
    """Randfall: ein einzelner Typ als Text darf NICHT in Buchstaben zerlegt werden."""
    from assistant import aktivitaet
    ctl = _ctl(tmp_path)
    aktivitaet.erfassen(ctl.config.project_root, "werkzeug", "x")
    r = ctl.aktivitaet_lesen(typen="werkzeug")   # String statt Liste
    assert [e["typ"] for e in r["eintraege"]] == ["werkzeug"]


def _eintraege(ctl):
    return ctl.aktivitaet_lesen(limit=50)["eintraege"]


def test_nachricht_protokoll_schuetzt_geheimnisse(tmp_path):
    """Sicherheit: ins Aktivitaets-Protokoll darf NIE ein ganzer Schluessel/ein Befehls-Argument,
    das ein Geheimnis sein koennte."""
    ctl = _ctl(tmp_path)
    ctl._nachricht_protokollieren("/novaaiupdate GEHEIMER-CODE-123")   # Befehl: nur der Name
    fake = "sk-" + "a" * 48                                            # erkannter API-Schluessel
    ctl._nachricht_protokollieren("mein key ist " + fake)
    ctl._nachricht_protokollieren("Hallo wie gehts")                   # normal: unveraendert
    ctl._nachricht_protokollieren("")                                  # leer: nichts
    texte = [e["text"] for e in ctl.aktivitaet_lesen(typen=["nachricht"])["eintraege"]]
    assert "/novaaiupdate" in texte
    assert all("GEHEIMER-CODE-123" not in t for t in texte)   # kein Befehls-Argument
    assert all(fake not in t for t in texte)                  # nie der ganze Schluessel
    assert "Hallo wie gehts" in texte
    assert "" not in texte


def test_erfassung_aus_ereignissen(tmp_path):
    """Die Capture-Logik (_aktivitaet_merken in _event) haelt Werkzeug/Agent/Hinweis fest -
    und ignoriert haeufige Ereignisse (mic/thinking/state)."""
    ctl = _ctl(tmp_path)
    ctl._event({"type": "tool", "name": "datei_lesen", "detail": "liest README", "agent": None})
    ctl._event({"type": "tool", "name": "web", "detail": "sucht", "agent": "recherche"})
    ctl._event({"type": "agent", "phase": "start", "role": "pruefer", "task": "prueft Modul"})
    ctl._event({"type": "agent", "phase": "end", "role": "pruefer", "task": ""})   # Ende: NICHT erfassen
    ctl._event({"type": "notice", "level": "info", "text": "ein Hinweis"})
    ctl._event({"type": "notice", "level": "afk", "text": "AFK-Rauschen"})          # afk: NICHT erfassen
    ctl._event({"type": "mic", "level": 0.4})                                       # haeufig: NICHT erfassen
    ctl._event({"type": "thinking", "on": True})                                    # haeufig: NICHT erfassen

    eintraege = _eintraege(ctl)
    typen = [e["typ"] for e in eintraege]
    # 2x werkzeug, 1x agent (nur start), 1x hinweis (nicht afk) = 4
    assert typen.count("werkzeug") == 2
    assert typen.count("agent") == 1
    assert typen.count("hinweis") == 1
    assert len(eintraege) == 4
    # Agenten-Name steckt im werkzeug-Detail
    wz = [e for e in eintraege if e["typ"] == "werkzeug"]
    assert any(e.get("name") == "web" and "[recherche]" in e["text"] for e in wz)


def test_erfassung_ohne_projektpfad_stuerzt_nicht(tmp_path):
    ctl = _ctl(tmp_path)
    ctl.config.project_root = None
    ctl._event({"type": "tool", "name": "x", "detail": "y", "agent": None})   # darf nicht krachen
    # (nichts zu pruefen ausser: kein Absturz)


# -- Nachrichten-Farben (U) ---------------------------------------------------------
def test_appearance_setzen_gut(tmp_path):
    from assistant import aussehen
    ctl = _ctl(tmp_path)
    r = ctl.appearance_setzen({"blase_ich": "#112233", "chat_hintergrund": "#000000"})
    assert r["ok"]
    css = aussehen.generated_css(ctl.config.project_root)
    assert "#112233" in css and ".chat-scroll{background:#000000 !important}" in css


def test_appearance_setzen_zuruecksetzen(tmp_path):
    from assistant import aussehen
    ctl = _ctl(tmp_path)
    ctl.appearance_setzen({"blase_ich": "#112233"})
    ctl.appearance_setzen({"blase_ich": ""})   # leer = zuruecksetzen
    assert aussehen.generated_css(ctl.config.project_root) == ""


def test_eigenes_css_gewinnt_ueber_blasenfarbe(tmp_path):
    """Invariante: von Nova erzeugtes CSS (Blasenfarbe) kommt VOR dem eigenen CSS des Nutzers,
    damit dessen handgeschriebenes CSS gewinnt."""
    from assistant import aussehen
    ctl = _ctl(tmp_path)
    ctl.appearance_setzen({"blase_ich": "#112233"})
    aussehen.set_css(ctl.config.project_root, ".msg.user .bubble{background:#998877 !important}")
    css = ctl.custom_css()
    i_erzeugt = css.find("#112233")
    i_eigen = css.find("#998877")
    assert i_erzeugt != -1 and i_eigen != -1
    assert i_erzeugt < i_eigen   # erzeugt zuerst, eigenes danach -> eigenes gewinnt


def test_appearance_setzen_schlechte_eingaben(tmp_path):
    ctl = _ctl(tmp_path)
    assert ctl.appearance_setzen({})["ok"] is False           # nichts angegeben
    assert ctl.appearance_setzen(["nope"])["ok"] is False     # gar kein Objekt
    assert ctl.appearance_setzen({"blase_ich": "rot"})["ok"] is False   # keine Hex-Farbe
    # ein unbekannter Schluessel wird schlicht ignoriert (kein Absturz)
    assert ctl.appearance_setzen({"foo": "#112233"})["ok"] is False


# -- End-to-End ueber den echten AppServer (Routen + Query-Parsing) -----------------
def test_api_aktivitaet_route_filtert_und_leert(server):
    from assistant import aktivitaet
    root = server.controller.config.project_root
    aktivitaet.erfassen(root, "werkzeug", "w1")
    aktivitaet.erfassen(root, "hinweis", "h1")
    code, r = _req(server, "/api/aktivitaet?typ=werkzeug")
    assert code == 200 and [e["typ"] for e in r["eintraege"]] == ["werkzeug"]
    _, r = _req(server, "/api/aktivitaet?limit=1")
    assert len(r["eintraege"]) == 1
    # mehrere Typen per Mehrfach-Parameter
    _, r = _req(server, "/api/aktivitaet?typ=werkzeug&typ=hinweis")
    assert len(r["eintraege"]) == 2
    code, r = _req(server, "/api/aktivitaet/leeren", {})
    assert code == 200 and r["ok"]
    _, r = _req(server, "/api/aktivitaet")
    assert r["eintraege"] == []


def test_api_aktivitaet_route_haelt_muellparameter_aus(server):
    from assistant import aktivitaet
    aktivitaet.erfassen(server.controller.config.project_root, "hinweis", "x")
    # limit kein Integer, seit Unsinn -> kein Absturz, sinnvolle Standardwerte
    code, r = _req(server, "/api/aktivitaet?limit=abc&seit=xyz")
    assert code == 200 and r["ok"] and len(r["eintraege"]) == 1


def test_api_appearance_route_setzt_blasenfarbe(server):
    code, r = _req(server, "/api/appearance", {"blase_ich": "#123456"})
    assert code == 200 and r["ok"]
    assert "#123456" in server.controller.custom_css()   # Route -> aussehen.save -> /custom.css


def test_jeder_sidebar_reiter_hat_ein_panel():
    """Jeder Seitenleisten-Knopf (data-werkzeug=...) muss ein Panel im MODI-Objekt haben -
    sonst waere es ein toter Knopf, der nichts oeffnet."""
    import re
    from pathlib import Path
    static = Path(__file__).resolve().parent.parent / "assistant" / "app" / "static"
    html = (static / "index.html").read_text(encoding="utf-8")
    js = (static / "app.js").read_text(encoding="utf-8")
    werkzeuge = set(re.findall(r'data-werkzeug="([a-z]+)"', html))
    assert {"aktivitaet", "farben"} <= werkzeuge        # die heute Nacht neuen Reiter
    block = re.search(r"const MODI = \{(.*?)\n    \};", js, re.S)
    assert block, "MODI-Objekt nicht gefunden"
    modi_keys = set(re.findall(r"\n      ([a-z]+): \{", block.group(1)))
    fehlend = werkzeuge - modi_keys
    assert not fehlend, f"Sidebar-Knopf ohne passendes Panel: {sorted(fehlend)}"


def test_reine_modi_knoepfe_haben_klick_handler():
    """Regression: Sidebar-Reiter ohne data-cmd (Einstellungen/Aktivität/Farben/Wegwerf-Mail) brauchen
    einen Klick-Handler - der Delegations-Selektor muss [data-werkzeug] einschliessen, sonst öffnet
    ein Klick NICHTS (genau der Wegwerf-Mail-Bug)."""
    import re
    from pathlib import Path
    static = Path(__file__).resolve().parent.parent / "assistant" / "app" / "static"
    html = (static / "index.html").read_text(encoding="utf-8")
    js = (static / "app.js").read_text(encoding="utf-8")
    reine = [m.group(0) for m in re.finditer(r"<button[^>]*data-werkzeug=\"[a-z]+\"[^>]*>", html)
             if "data-cmd" not in m.group(0)]
    assert reine, "Annahme: es gibt reine data-werkzeug-Knöpfe (ohne data-cmd)"
    assert "querySelectorAll('[data-cmd], [data-werkzeug]')" in js, \
        "Klick-Delegation muss auch [data-werkzeug] abdecken, sonst öffnen reine Modi-Knöpfe nichts"
