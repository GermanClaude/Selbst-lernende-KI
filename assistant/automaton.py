"""Automaton-Modus - ein kleines virtuelles Wirtschafts-Experiment (Sandbox-Spiel).

WICHTIG: ALLES hier ist eine SIMULATION. Die "Waehrung" ist virtuell, es fliesst KEIN echtes Geld, und es
wird NICHTS im echten Netz gehandelt. Die Agenten verhalten sich, als waere es echt (das macht den Reiz) -
real passiert aber nur Rechnen. Wer gut wirtschaftet, darf sich als Belohnung VERDOPPELN (bis zu einer
Obergrenze); wer sich verzockt, verliert Budget und faellt irgendwann raus (Strafe). Startbudget, Ziel und
Grenzen legt der Nutzer fest. Es gibt eine harte Sicherheits-Obergrenze von 150 Agenten.

Bewusst NICHT Teil davon (und wird auch nicht gebaut): echtes Geld/Wallet/PayPal, autonomes Handeln im echten
Netz, Darknet/Tor. Das hier ist ein Spiel - kein Finanz-Agent.
"""
from __future__ import annotations

import json
import random
from dataclasses import asdict, dataclass, field
from pathlib import Path

PFAD = "data/automaton.json"
MAX_AGENTEN_HART = 150          # Sicherheits-Obergrenze: NIE mehr Agenten als das, egal was eingestellt ist


@dataclass
class Agent:
    id: str
    guthaben: float
    generation: int = 0
    eltern: str = ""
    leistung: float = 0.0        # gleitender Erfolg (nur Statistik)
    aktiv: bool = True


@dataclass
class Welt:
    ziel: str = ""                      # was die Agenten erreichen sollen (frei vom Nutzer gesetzt)
    start_guthaben: float = 100.0
    verdopplungs_ziel: float = 200.0    # ab diesem Guthaben darf sich ein Agent verdoppeln (Belohnung)
    pleite_schwelle: float = 10.0       # darunter faellt ein Agent raus (Strafe)
    max_agenten: int = 20
    runde: int = 0
    agenten: list = field(default_factory=list)
    log: list = field(default_factory=list)
    plan: dict = field(default_factory=dict)   # Mensch-in-der-Schleife: {schritte, status, anmerkung}


def plan_bestaetigt(w: "Welt") -> bool:
    """Leitplanke: es darf erst laufen, wenn der Mensch einen Plan BESTAETIGT hat."""
    from . import leitplanken

    p = w.plan or {}
    return leitplanken.darf_ausfuehren(
        leitplanken.Plan(schritte=list(p.get("schritte") or []), status=str(p.get("status") or "entwurf"),
                         anmerkung=str(p.get("anmerkung") or "")))


def neu(ziel: str = "", start_guthaben: float = 100.0, verdopplungs_ziel: float = 200.0,
        pleite_schwelle: float = 10.0, max_agenten: int = 20) -> Welt:
    """Eine neue Welt mit genau einem Agenten (dem 'Director')."""
    max_agenten = max(1, min(int(max_agenten), MAX_AGENTEN_HART))
    start_guthaben = max(1.0, float(start_guthaben))
    w = Welt(ziel=str(ziel or "")[:200], start_guthaben=start_guthaben,
             verdopplungs_ziel=max(start_guthaben * 1.1, float(verdopplungs_ziel)),
             pleite_schwelle=max(0.0, min(float(pleite_schwelle), start_guthaben * 0.9)),
             max_agenten=max_agenten)
    w.agenten = [Agent(id="director", guthaben=start_guthaben)]
    return w


def _handel(agent: Agent, rng: random.Random) -> float:
    """Ein simulierter 'Handel': zufaelliger Gewinn/Verlust auf das Guthaben. Nichts davon ist echt."""
    faktor = rng.uniform(-0.25, 0.30)          # leicht positiver Erwartungswert, aber mit echtem Risiko
    gewinn = agent.guthaben * faktor
    agent.guthaben = max(0.0, agent.guthaben + gewinn)
    agent.leistung = 0.8 * agent.leistung + 0.2 * faktor
    return gewinn


def schritt(w: Welt, rng: random.Random | None = None) -> list[dict]:
    """Eine Runde: handeln -> Pleiten aussortieren (Strafe) -> Gute verdoppeln (Belohnung)."""
    rng = rng or random.Random()
    w.runde += 1
    ereignisse: list[dict] = []

    for a in w.agenten:
        if a.aktiv:
            g = _handel(a, rng)
            ereignisse.append({"typ": "handel", "agent": a.id, "gewinn": round(g, 2),
                               "guthaben": round(a.guthaben, 2)})

    # Strafe: pleite -> raus (der Director bleibt immer, sonst waere das Spiel vorbei)
    for a in w.agenten:
        if a.id != "director" and a.aktiv and a.guthaben <= w.pleite_schwelle:
            a.aktiv = False
            ereignisse.append({"typ": "raus", "agent": a.id})
    w.agenten = [a for a in w.agenten if a.aktiv]

    # Belohnung: Ziel erreicht -> verdoppeln (Kind), solange unter der Obergrenze
    grenze = min(w.max_agenten, MAX_AGENTEN_HART)
    for a in list(w.agenten):
        if a.guthaben >= w.verdopplungs_ziel and len(w.agenten) < grenze:
            kind = Agent(id=f"a{w.runde}-{len(w.agenten)}", guthaben=a.guthaben / 2,
                         generation=a.generation + 1, eltern=a.id)
            a.guthaben /= 2
            w.agenten.append(kind)
            ereignisse.append({"typ": "verdoppelt", "agent": a.id, "kind": kind.id,
                               "generation": kind.generation})

    w.log = (w.log + ereignisse)[-500:]
    return ereignisse


def laufen(w: Welt, runden: int, rng: random.Random | None = None) -> list[dict]:
    """Mehrere Runden am Stueck."""
    rng = rng or random.Random()
    alle: list[dict] = []
    for _ in range(max(0, int(runden))):
        alle += schritt(w, rng)
    return alle


def stand(w: Welt) -> dict:
    """Kurzer Ueberblick fuer die Anzeige."""
    return {
        "runde": w.runde,
        "ziel": w.ziel,
        "agenten": len(w.agenten),
        "max_agenten": min(w.max_agenten, MAX_AGENTEN_HART),
        "gesamt_guthaben": round(sum(a.guthaben for a in w.agenten), 2),
        "bester": round(max((a.guthaben for a in w.agenten), default=0.0), 2),
        "generationen": max((a.generation for a in w.agenten), default=0),
    }


# -- Speichern / Laden (data/automaton.json) ------------------------------------------
def _pfad(root) -> Path:
    return Path(root) / "data" / "automaton.json"


def speichern(root, w: Welt) -> None:
    p = _pfad(root)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"welt": asdict(w)}, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass


def laden(root) -> Welt | None:
    try:
        d = json.loads(_pfad(root).read_text(encoding="utf-8")).get("welt") or {}
        w = Welt(**{k: v for k, v in d.items() if k in Welt.__dataclass_fields__ and k != "agenten"})
        w.agenten = [Agent(**{k: v for k, v in a.items() if k in Agent.__dataclass_fields__})
                     for a in d.get("agenten", []) if isinstance(a, dict)]
        return w
    except (OSError, ValueError, TypeError):
        return None
