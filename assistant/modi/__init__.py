"""Register der tiefen Themen-Modi.

Ein Modus hier ist ein kleiner Facharbeitsplatz mit eigenem Rechenkern, eigenem Speicher
(``data/modi/<schluessel>.json``), festen Werkzeugen, gefuehrtem Ablauf und fertigen Ausgaben -
nicht nur ein Prompt-Absatz. Die Rolle aendert weiterhin nur, WIE Nova hilft.

Neue Modi: eigene Datei unter ``assistant/modi/`` anlegen, von :class:`basis.Modus` erben und in
``_BAU`` eintragen. Wer einen Modus baut, fasst nur seine eigene Datei an - so kollidieren zwei
Sitzungen nicht.
"""
from __future__ import annotations

from .basis import Modus
from .belegordnung import Belegordnung
from .fristenbuch import Fristenbuch
from .kassenbuch import Kassenbuch
from .rechnungsbuch import Rechnungsbuch
from .tagesanker import Tagesanker
from .zielrechner import Zielrechner

_BAU: dict[str, type[Modus]] = {
    "belegordnung": Belegordnung,
    "fristenbuch": Fristenbuch,
    "kassenbuch": Kassenbuch,
    "rechnungsbuch": Rechnungsbuch,
    "tagesanker": Tagesanker,
    "zielrechner": Zielrechner,
}


def schluessel() -> list[str]:
    """Alle Modi, die einen echten Rechenkern haben."""
    return sorted(_BAU)


def bauen(root, schluessel_: str) -> Modus | None:
    """Modus-Objekt fuer einen Schluessel (oder None, wenn dieser Modus noch keinen Kern hat)."""
    klasse = _BAU.get(str(schluessel_ or "").strip().lower())
    return klasse(root) if klasse else None


def alle(root) -> dict:
    """Alle tiefen Modi als Objekte - fuer Anzeige und Pruefung."""
    return {k: klasse(root) for k, klasse in _BAU.items()}


def hat_tiefe(schluessel_: str) -> bool:
    return str(schluessel_ or "").strip().lower() in _BAU


def prompt_block(root, schluessel_: str = "") -> str:
    """Der Betriebsblock des aktiven Modus - leer, wenn er keinen Rechenkern hat."""
    modus = bauen(root, schluessel_)
    return modus.prompt_block() if modus else ""


def kurzstand(root, schluessel_: str = "") -> str:
    modus = bauen(root, schluessel_)
    return modus.kurzstand() if modus else ""


def stand_felder(root, schluessel_: str = "") -> dict:
    """Kurzstand als Felder fuer die Modus-Karte in der App."""
    modus = bauen(root, schluessel_)
    return modus.stand_felder() if modus else {}


def faehigkeiten(root, schluessel_: str = "") -> dict:
    """Was dieser Modus wirklich kann: Rechenkern, Werkzeuge, Ablauf, Ausgaben (fuer die App)."""
    modus = bauen(root, schluessel_)
    if not modus:
        return {}
    return {"schluessel": modus.schluessel, "name": modus.name, "beruf": modus.beruf,
            "beschreibung": modus.beschreibung,
            "rechenkern": list(modus.rechenkern), "werkzeuge": list(modus.werkzeuge),
            "ablauf": list(modus.ablauf), "ausgaben": list(modus.ausgaben),
            "grenzen": modus.grenzen, "stand": modus.stand_felder()}
