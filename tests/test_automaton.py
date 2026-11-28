"""Automaton-Modus: reine Simulation (kein echtes Geld, kein echtes Netz). Belohnung = verdoppeln bis zur
Obergrenze, Strafe = pleite -> raus. Alles deterministisch mit festem Zufall testbar."""
import random

from assistant import automaton as A


def test_neu_hat_director_und_grenzen():
    w = A.neu(ziel="Aus 100 mehr machen", start_guthaben=100, max_agenten=9999)
    assert len(w.agenten) == 1 and w.agenten[0].id == "director"
    assert w.max_agenten == A.MAX_AGENTEN_HART            # harte Obergrenze 150, nie mehr
    assert w.ziel == "Aus 100 mehr machen"


def test_obergrenze_wird_nie_ueberschritten():
    w = A.neu(start_guthaben=1000, verdopplungs_ziel=1001, pleite_schwelle=0, max_agenten=5)
    A.laufen(w, 200, random.Random(1))
    assert len(w.agenten) <= 5                            # eingestellte Grenze
    # auch wenn jemand eine absurde Grenze setzt, bremst die harte Obergrenze
    w2 = A.neu(start_guthaben=1e9, verdopplungs_ziel=1.0, pleite_schwelle=0, max_agenten=10_000)
    A.laufen(w2, 300, random.Random(2))
    assert len(w2.agenten) <= A.MAX_AGENTEN_HART


def test_belohnung_verdoppelt():
    # Agent weit ueber dem Ziel -> nach dem Schritt entsteht ein Kind (Belohnung), deterministisch
    w = A.Welt(verdopplungs_ziel=100.0, pleite_schwelle=0.0, max_agenten=50)
    w.agenten = [A.Agent(id="director", guthaben=100000.0)]
    A.schritt(w, random.Random(1))
    assert len(w.agenten) >= 2 and any(a.generation >= 1 for a in w.agenten)


def test_strafe_pleite_raus_aber_director_bleibt():
    # Pleite-Schwelle absurd hoch -> jeder NICHT-Director faellt nach einem Schritt raus, Director bleibt
    w = A.neu(start_guthaben=100, verdopplungs_ziel=1e12, pleite_schwelle=1e9, max_agenten=50)
    w.agenten.append(A.Agent(id="kind1", guthaben=50))
    w.agenten.append(A.Agent(id="kind2", guthaben=80))
    A.schritt(w, random.Random(3))
    assert [a.id for a in w.agenten] == ["director"]      # nur der Director ueberlebt


def test_speichern_laden(tmp_path):
    (tmp_path / "data").mkdir()
    w = A.neu(ziel="Test", start_guthaben=100, max_agenten=20)
    A.laufen(w, 20, random.Random(5))
    A.speichern(tmp_path, w)
    w2 = A.laden(tmp_path)
    assert w2 is not None and w2.runde == w.runde and len(w2.agenten) == len(w.agenten)
    assert w2.ziel == "Test"
    assert A.laden(tmp_path / "leer") is None


def test_plan_gate_blockt_ohne_bestaetigung():
    w = A.neu(ziel="Test", start_guthaben=100, max_agenten=20)
    assert A.plan_bestaetigt(w) is False                  # frische Welt: kein Plan -> nichts laeuft
    w.plan = {"schritte": ["Schritt 1"], "status": "entwurf"}
    assert A.plan_bestaetigt(w) is False                  # Entwurf reicht nicht
    w.plan["status"] = "bestaetigt"
    assert A.plan_bestaetigt(w) is True                   # bestaetigt -> darf laufen
