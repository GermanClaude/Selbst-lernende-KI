"""Schreibt den IST-Zustand des Warteschlangen-/Sende-Pfads fest (Z2: bearbeiten + 'Halten bis Enter').
Nur Tests - kein Produktionscode wird geaendert. Bricht eine spaetere Z-Erweiterung das Verhalten,
schlagen diese Tests an."""
from assistant.app.controller import AppController
from assistant.config import load_config


def _ctl(tmp_path):
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda *_: None)


def _einreihen(ctl, text):
    """Ein Item so in die Warteschlange legen, wie submit() es baut (ohne den ganzen Sende-Pfad)."""
    qid = next(ctl._queue_ids)
    ctl._last_qid = qid
    item = {"id": qid, "text": text, "model_text": None, "shown": text,
            "bilder": [], "images": [], "client_id": None}
    ctl._queue.append(item)
    return item


def test_edit_aendert_text_und_anzeige(tmp_path):
    ctl = _ctl(tmp_path)
    it = _einreihen(ctl, "alt")
    r = ctl.queue_action("edit", it["id"], "neuer Text")
    assert r["ok"] and r["shown"] == "neuer Text"
    assert it["text"] == "neuer Text"
    # leerer Text wird abgelehnt, der alte bleibt
    r2 = ctl.queue_action("edit", it["id"], "   ")
    assert r2["ok"] is False
    assert it["text"] == "neuer Text"


def test_hold_haelt_und_naechster_job_ueberspringt(tmp_path):
    ctl = _ctl(tmp_path)
    a = _einreihen(ctl, "erste")
    b = _einreihen(ctl, "zweite")
    assert ctl.queue_action("hold", a["id"])["ok"]
    assert a.get("held") is True
    # der naechste Job ueberspringt die gehaltene -> nimmt 'zweite'
    with ctl._lock:
        job = ctl._next_job_locked()
    assert job is not None and job["message"]["id"] == b["id"]
    assert a in ctl._queue and b not in ctl._queue   # gehaltene bleibt liegen
    # ist alles gehalten, kommt nichts dran (wartet aufs Enter)
    with ctl._lock:
        assert ctl._next_job_locked() is None


def test_unhold_gibt_wieder_frei(tmp_path):
    ctl = _ctl(tmp_path)
    a = _einreihen(ctl, "nachricht")
    ctl.queue_action("hold", a["id"])
    ctl.queue_action("unhold", a["id"])
    assert a.get("held") is False
    with ctl._lock:
        job = ctl._next_job_locked()
    assert job is not None and job["message"]["id"] == a["id"]


def test_remove_und_clear(tmp_path):
    ctl = _ctl(tmp_path)
    a = _einreihen(ctl, "a")
    b = _einreihen(ctl, "b")
    assert ctl.queue_action("remove", a["id"])["ok"]
    assert a not in ctl._queue and b in ctl._queue
    # unbekannte id
    assert ctl.queue_action("remove", 999999)["ok"] is False
    # clear leert alles und setzt _front zurueck
    ctl._front = 1
    assert ctl.queue_action("clear")["ok"]
    assert ctl._queue == [] and ctl._front == 0


def test_unbekannte_aktion_abgelehnt(tmp_path):
    ctl = _ctl(tmp_path)
    _einreihen(ctl, "x")
    assert ctl.queue_action("quatsch", 1)["ok"] is False


def test_state_spiegelt_warteschlange(tmp_path):
    ctl = _ctl(tmp_path)
    a = _einreihen(ctl, "sichtbar")
    ctl.queue_action("hold", a["id"])
    q = ctl.state()["queue"]
    assert len(q) == 1
    eintrag = q[0]
    assert eintrag["id"] == a["id"]
    assert eintrag["text"] == "sichtbar"      # text = shown oder text
    assert eintrag["held"] is True
    assert eintrag["images"] == []
