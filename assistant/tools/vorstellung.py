"""Vorstellung / Faehigkeiten-Show: eine vollstaendige Uebersicht aller Werkzeuge.

Damit kann Nova auf "was kannst du?" / "was ist neu?" eine komplette, aktuelle Demo liefern -
jedes Werkzeug mit Kurzbeschreibung, die Gesamtzahl und die Neuigkeiten der aktuellen Version.
Die Liste kommt aus der echten, laufenden Werkzeug-Registry (tool_ctx.extra["registry"]), ist also
immer aktuell - auch wenn spaeter Werkzeuge dazukommen.
"""
from __future__ import annotations

from pathlib import Path

from ..permissions import Risk
from .base import Tool, ToolContext

# Grobe Gruppen nach Namensmustern - nur fuer eine schoenere Anzeige, nicht fuer die Logik.
_GRUPPEN = [
    ("Dateien & Ordner", ("datei_", "ordner_", "dokument")),
    ("Befehle & System", ("befehl", "shell", "system_info", "herunterfahren", "app")),
    ("Web & Recherche", ("web_", "recherche", "shodan")),
    ("PC steuern & sehen", ("computer", "maus", "tastatur", "sehen", "bild", "screenshot")),
    ("Erinnern & Planen", ("erinner", "gedaecht", "zeitplan", "notiz", "memory")),
    ("Telefon & Handy", ("anruf", "handy", "telegram", "geraet")),
    ("Premium", ("premium_",)),
]


def _kurz(text: str) -> str:
    """Erster Satz der Beschreibung, ohne das fuehrende 'PREMIUM: ' usw., gekuerzt."""
    t = " ".join((text or "").split())
    for marke in ("PREMIUM MAX:", "PREMIUM:", "PREMIUM"):
        if t.upper().startswith(marke):
            t = t[len(marke):].strip()
            break
    satz = t.split(". ")[0].rstrip(".")
    return satz[:120] + ("…" if len(satz) > 120 else "")


def neuigkeiten(root: Path | None) -> str:
    """Der oberste Abschnitt aus CHANGELOG.md (die neueste Version). Best effort."""
    kandidaten = []
    if root is not None:
        kandidaten.append(Path(root) / "CHANGELOG.md")
    try:
        from ..config import bundle_dir

        kandidaten.append(bundle_dir() / "CHANGELOG.md")
    except Exception:  # noqa: BLE001
        pass
    for pfad in kandidaten:
        try:
            text = pfad.read_text(encoding="utf-8-sig")
        except OSError:
            continue
        blocks = [b for b in text.split("\n## ") if b.strip()]
        for b in blocks:
            if b[:1].isdigit():   # beginnt mit einer Versionsnummer
                kopf, _, rest = b.partition("\n")
                return f"Neu in Version {kopf.strip()}:\n{rest.strip()}"
    return ""


def uebersicht(registry, version: str = "", root: Path | None = None, mit_neu: bool = True) -> str:
    """Komplette Faehigkeiten-Uebersicht als Text (Gesamtzahl + Werkzeuge nach Gruppen)."""
    namen = list(registry.names())
    zeilen: list[str] = []
    kopf = f"Nova kann gerade **{len(namen)} Werkzeuge** benutzen"
    if version:
        from ..version_anzeige import anzeige as _va
        kopf += f" (Version {_va(version)})"
    zeilen.append(kopf + ".")
    if mit_neu:
        neu = neuigkeiten(root)
        if neu:
            zeilen.append("\n" + neu)

    rest = set(namen)
    for titel, muster in _GRUPPEN:
        treffer = sorted(n for n in namen if any(m in n for m in muster))
        treffer = [n for n in treffer if n in rest]
        if not treffer:
            continue
        rest.difference_update(treffer)
        zeilen.append(f"\n**{titel}** ({len(treffer)}):")
        for n in treffer:
            t = registry.get(n)
            zeilen.append(f"  • {n} — {_kurz(getattr(t, 'description', ''))}")
    if rest:
        zeilen.append(f"\n**Weitere** ({len(rest)}):")
        for n in sorted(rest):
            t = registry.get(n)
            zeilen.append(f"  • {n} — {_kurz(getattr(t, 'description', ''))}")
    return "\n".join(zeilen)


def show_auftrag(registry, version: str = "", root: Path | None = None) -> str:
    """Auftrag an Nova fuer eine LIVE-Faehigkeiten-Show (/show): vorfuehren statt auflisten - und ALLES
    nur simulieren, nichts wirklich ausfuehren. Enthaelt die echte Faehigkeiten-Liste als Grundlage."""
    liste = uebersicht(registry, version=version, root=root, mit_neu=False)
    return (
        "[SHOW-MODUS] Dein Mensch hat /show eingegeben und moechte eine LIVE-VORFUEHRUNG all deiner "
        "Faehigkeiten sehen - wie eine kleine Buehnenshow. Fuehre sie JETZT auf, lebendig und mit Schwung.\n\n"
        "SO machst du es:\n"
        "- Sag ZUERST einen Satz: 'Ich zeige dir jetzt als SIMULATION, was ich alles kann - keine Sorge, "
        "nichts davon passiert wirklich.'\n"
        "- Geh dann deine Faehigkeiten in kurzen, lebendigen Abschnitten durch (z.B. PC steuern & sehen, "
        "Web & Recherche, Dateien & Ordner, Erinnern & Planen, Telefon & Handy, Bilder/Musik/Video, "
        "Premium). Kein trockenes Auflisten - erzaehl es wie eine Vorfuehrung.\n"
        "- Zeig fuer die spannendsten ein kurzes, konkretes BEISPIEL, als wuerdest du es gerade tun - z.B. "
        "'Stell dir vor, du sagst: Kopiere den Desktop und schick ihn Max auf Discord. Dann wuerde ich: "
        "1) ein Bildschirmfoto machen, 2) Discord oeffnen, 3) den Chat mit Max waehlen, 4) das Bild "
        "anhaengen und abschicken.' - aber beschreibe es nur, fuehr es NICHT aus.\n"
        "- GANZ WICHTIG (Sicherheit): Das ist eine reine SIMULATION. Rufe dabei KEINE Werkzeuge wirklich "
        "auf, oeffne/sende/klicke/steuere NICHTS in echt, aendere nichts. Du spielst nur vor, was du "
        "KOENNTEST. Nichts davon darf tatsaechlich passieren.\n"
        "- Zum Schluss: 'Wenn du mir vollen Zugriff gibst, mache ich all das wirklich fuer dich.'\n\n"
        "Deine aktuellen Faehigkeiten (Grundlage fuer die Show, nicht 1:1 abtippen):\n" + liste
    )


class FaehigkeitenTool(Tool):
    name = "faehigkeiten"
    description = (
        "Zeigt eine vollstaendige, aktuelle Uebersicht ALLER Werkzeuge und Faehigkeiten von Nova: "
        "die Gesamtzahl, jedes Werkzeug mit Kurzbeschreibung (nach Themen gruppiert) und was in der "
        "neuesten Version neu ist. Nutze es, wenn dein Mensch fragt 'was kannst du?', 'was ist neu?', "
        "'zeig mir alles, was du kannst' oder eine Vorstellung/Demo deiner Faehigkeiten moechte - und "
        "stelle das Ergebnis dann lebendig und freundlich vor (nicht nur die Liste abtippen)."
    )
    input_schema = {"type": "object", "properties": {}}

    def run(self, ctx: ToolContext) -> str:
        registry = ctx.extra.get("registry")
        if registry is None:
            return "Ich kann die Werkzeugliste gerade nicht lesen."
        config = ctx.extra.get("config")
        version = ""
        root = None
        if config is not None:
            root = getattr(config, "project_root", None)
            try:
                from .. import __version__ as v
                version = v
            except Exception:  # noqa: BLE001
                pass
        ctx.permissions.require(Risk.SAFE, "die eigene Faehigkeiten-Uebersicht zusammenstellen")
        return uebersicht(registry, version=version, root=root)


def register(registry) -> None:
    registry.register(FaehigkeitenTool())
