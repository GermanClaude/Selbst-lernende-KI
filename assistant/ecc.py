"""Entwickler-Team mit ECC-Rollen (Premium Max): bis zu 60 Experten-Rollen arbeiten im KI-Team - fuer jedes Gehirn.

ECC (github.com/affaan-m/ECC, MIT-Lizenz, Copyright Affaan Mustafa) ist eine Sammlung von Experten-Rollen fuer
Programmier-KIs: Planer, Architekt, Code-/Sicherheits-/Datenbank-Pruefer, Test-Helfer, Build-Retter und
Sprach-Spezialisten (Python, TypeScript, Rust, Go, Java ...). Jede Rolle ist eine Textdatei: Kopf (name,
description, tools, model) + Rollenbeschreibung.

So nutzt Nova sie (Entwurf: docs/ECC-DEVELOPER-MODE-ENTWURF.md):
  * Nova liefert die Texte NICHT mit. Auf Wunsch (mit Rueckfrage) laedt sie sie EINMAL vom offiziellen Repo,
    genau vom Commit in `ecc_pruefliste.COMMIT`, und uebernimmt nur Dateien mit passender SHA-256-Pruefsumme
    (Lieferketten-Schutz). Die Lizenz liegt daneben. Ablage: %LOCALAPPDATA%/Nova/ecc.
  * Die Rollen sind NUR Text: sie werden zum System-Prompt eines Team-Mitglieds (assistant/team.py) und
    funktionieren so mit jedem Gehirn. Es laeuft nie fremder Code.
  * Novas Regeln und Berechtigungs-Rueckfragen gelten unveraendert. Rollen, die laut ECC nur lesen
    (tools: Read/Grep/Glob ...), bekommen auch nur lesende Werkzeuge.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import ecc_pruefliste as PL

ROH_URL = "https://raw.githubusercontent.com/{repo}/{commit}/{pfad}"
NAME_MUSTER = re.compile(r"^[a-z0-9][a-z0-9-]{1,60}$")
MAX_PROMPT = 16_000          # Zeichen je Rollenbeschreibung im System-Prompt
STANDARD_TEILAUFGABEN = 8
MAX_TEILAUFGABEN = 60
# Premium-Stufen, die das Entwickler-Team nutzen duerfen (Premium Max und hoeher).
STUFEN = ("max", "allrounder", "dev", "owner")
# Claude-Code-Werkzeuge, die etwas veraendern/ausfuehren. Alles andere (Read, Grep, Glob, WebFetch ...) liest nur.
_SCHREIBEND = {"bash", "write", "edit", "multiedit", "notebookedit", "powershell", "shell"}
# Kern-Rollen fuer den Rueckfall, wenn der Teamleiter keinen brauchbaren Plan liefert.
KERN_ROLLEN = ("planner", "architect", "code-reviewer", "security-reviewer", "tdd-guide")


class EccFehler(RuntimeError):
    """Etwas mit den ECC-Rollen stimmt nicht (nicht geladen, Download kaputt, Pruefsumme falsch ...)."""


@dataclass
class Rolle:
    name: str
    beschreibung: str = ""
    werkzeuge: list[str] = field(default_factory=list)
    modell: str = ""
    prompt: str = ""

    @property
    def nur_lesen(self) -> bool:
        """True, wenn die Rolle laut ECC nur lesende Werkzeuge hat. Ohne Angabe erbt eine Rolle in ECC
        alle Werkzeuge - dann gilt sie als schreibend (vorsichtig)."""
        w = {x.strip().lower() for x in self.werkzeuge if x.strip()}
        return bool(w) and not (w & _SCHREIBEND)

    @property
    def art(self) -> str:
        """Art fuer das Routing im KI-Team (staerkstes Gehirn je Art): ECC-Modell als Hinweis."""
        m = (self.modell or "").lower()
        if "opus" in m:
            return "logik"
        if "haiku" in m:
            return "schnell"
        return "code"

    def kurz(self, laenge: int = 110) -> str:
        b = " ".join(self.beschreibung.split())
        return b if len(b) <= laenge else b[:laenge - 1].rstrip() + "…"


def ordner() -> Path:
    """Ablage der Rollen: %LOCALAPPDATA%/Nova/ecc (Linux/macOS: ~/.local/share/Nova/ecc)."""
    basis = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    return Path(basis) / "Nova" / "ecc"


def darf(root) -> bool:
    """Entwickler-Team nur ab Premium Max (Max, Allrounder, Entwickler, Owner)."""
    try:
        from . import premium

        return premium.stufe(root) in STUFEN
    except Exception:  # noqa: BLE001 - Lizenz nicht lesbar = nicht freigeschaltet
        return False


# ------------------------------------------------------------------------------------ Einlesen
def _wert(roh: str) -> str:
    roh = roh.strip()
    if len(roh) >= 2 and roh[0] == roh[-1] and roh[0] in "\"'":
        roh = roh[1:-1]
    return roh.strip()


def rolle_parsen(text: str, datei: str = "") -> Rolle | None:
    """ECC-Rollendatei -> Rolle. Kopf zwischen '---'-Zeilen (einfaches YAML: 'schluessel: wert', mehrzeilig
    mit '>'/'|' oder Einrueckung, Listen als '[a, b]', 'a, b' oder '- a'). None, wenn kein gueltiger Name."""
    text = (text or "").lstrip("﻿")
    zeilen = text.splitlines()
    kopf: dict[str, str] = {}
    listen: dict[str, list[str]] = {}
    rumpf = text
    if zeilen and zeilen[0].strip() == "---":
        ende = next((i for i in range(1, len(zeilen)) if zeilen[i].strip() == "---"), None)
        if ende is not None:
            schluessel = None
            for z in zeilen[1:ende]:
                treffer = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", z)
                if treffer and not z[:1].isspace():
                    schluessel = treffer.group(1).lower()
                    wert = treffer.group(2).strip()
                    kopf[schluessel] = "" if wert in (">", "|", ">-", "|-", ">+", "|+") else _wert(wert)
                elif schluessel and z.strip().startswith("- "):
                    listen.setdefault(schluessel, []).append(_wert(z.strip()[2:]))
                elif schluessel and z.strip():
                    kopf[schluessel] = (kopf.get(schluessel, "") + " " + z.strip()).strip()
            rumpf = "\n".join(zeilen[ende + 1:])
    name = (kopf.get("name") or Path(datei).stem or "").strip().lower()
    if not NAME_MUSTER.match(name):
        return None
    roh_w = kopf.get("tools", "")
    werkzeuge = listen.get("tools") or [w for w in (_wert(x) for x in roh_w.strip("[]").split(",")) if w]
    return Rolle(name=name, beschreibung=" ".join(kopf.get("description", "").split()),
                 werkzeuge=werkzeuge, modell=kopf.get("model", ""), prompt=rumpf.strip())


def ist_geladen(basis: Path | None = None) -> bool:
    basis = Path(basis) if basis else ordner()
    return (basis / "agents").is_dir() and any((basis / "agents").glob("*.md"))


def stand(basis: Path | None = None) -> dict:
    """Was geladen ist: {'anzahl', 'commit', 'geladen' (Unix-Zeit)} - leer, wenn nichts da ist."""
    basis = Path(basis) if basis else ordner()
    try:
        d = json.loads((basis / "stand.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def rollen_laden(basis: Path | None = None) -> list[Rolle]:
    """Alle geladenen Rollen (nach Name sortiert). Prueft jede Datei gegen die Pruefliste - eine
    veraenderte Datei wird NICHT benutzt."""
    basis = Path(basis) if basis else ordner()
    erlaubt = {n: (g, s) for n, g, s in PL.ROLLEN}
    rollen: list[Rolle] = []
    for p in sorted((basis / "agents").glob("*.md")) if (basis / "agents").is_dir() else []:
        soll = erlaubt.get(p.name)
        try:
            daten = p.read_bytes()
        except OSError:
            continue
        if soll is None or hashlib.sha256(daten).hexdigest() != soll[1]:
            continue
        r = rolle_parsen(daten.decode("utf-8", "replace"), p.name)
        if r is not None:
            rollen.append(r)
    return rollen


def finde(rollen: list[Rolle], name: str) -> Rolle | None:
    k = (name or "").strip().lower().removesuffix(".md")
    return next((r for r in rollen if r.name == k), None)


def katalog_text(rollen: list[Rolle], laenge: int = 100) -> str:
    """Kurzer Katalog fuer den Teamleiter: '- name: Beschreibung' je Rolle."""
    return "\n".join(f"- {r.name}: {r.kurz(laenge)}" for r in rollen)


def lizenz_text(basis: Path | None = None) -> str:
    basis = Path(basis) if basis else ordner()
    try:
        return (basis / "LICENSE").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


# ------------------------------------------------------------------------------------ Laden
def _urllib_holen(url: str, max_bytes: int) -> bytes:
    import urllib.request

    anfrage = urllib.request.Request(url, headers={"User-Agent": "Nova-Entwicklerteam"})
    with urllib.request.urlopen(anfrage, timeout=30) as antwort:  # noqa: S310 - feste GitHub-Adresse
        daten = antwort.read(max_bytes + 1)
    if len(daten) > max_bytes:
        raise EccFehler("Eine ECC-Datei ist groesser als erwartet - nicht uebernommen.")
    return daten


def herunterladen(basis: Path | None = None, holen: Callable[[str, int], bytes] | None = None,
                  melde: Callable[[str], None] | None = None) -> dict:
    """Laedt alle Rollen + Lizenz vom festen Commit und prueft JEDE Datei gegen die Pruefliste.
    Erst in einen Nebenordner, dann ausgetauscht - ein abgebrochener Download hinterlaesst nie Halbes.
    holen(url, max_bytes) -> bytes ist fuer Tests austauschbar. Wirft EccFehler."""
    basis = Path(basis) if basis else ordner()
    holen = holen or _urllib_holen
    neu = basis.with_name(basis.name + ".neu")
    shutil.rmtree(neu, ignore_errors=True)
    (neu / "agents").mkdir(parents=True, exist_ok=True)
    try:
        def laden(pfad: str, groesse: int, sha: str) -> bytes:
            try:
                daten = holen(ROH_URL.format(repo=PL.REPO, commit=PL.COMMIT, pfad=pfad), groesse + 16)
            except EccFehler:
                raise
            except Exception as exc:  # noqa: BLE001 - Netz weg o.ae. -> verstaendliche Meldung
                raise EccFehler(f"Download von GitHub nicht moeglich ({type(exc).__name__}). Internet da?") from exc
            if hashlib.sha256(daten).hexdigest() != sha:
                raise EccFehler(f"Pruefsumme passt nicht bei {pfad} - die Datei wurde veraendert. Nichts uebernommen.")
            return daten

        name, groesse, sha = PL.LIZENZ
        (neu / "LICENSE").write_bytes(laden(name, groesse, sha))
        for i, (datei, groesse, sha) in enumerate(PL.ROLLEN, 1):
            (neu / "agents" / datei).write_bytes(laden(f"agents/{datei}", groesse, sha))
            if melde and i % 12 == 0:
                melde(f"{i} von {len(PL.ROLLEN)} Rollen geladen ...")
        info = {"anzahl": len(PL.ROLLEN), "commit": PL.COMMIT, "geladen": int(time.time()), "repo": PL.REPO}
        (neu / "stand.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
        alt = basis.with_name(basis.name + ".alt")
        shutil.rmtree(alt, ignore_errors=True)
        if basis.exists():
            basis.replace(alt)
        neu.replace(basis)
        shutil.rmtree(alt, ignore_errors=True)
        return info
    finally:
        shutil.rmtree(neu, ignore_errors=True)


def entfernen(basis: Path | None = None) -> bool:
    basis = Path(basis) if basis else ordner()
    if not basis.exists():
        return False
    shutil.rmtree(basis, ignore_errors=True)
    return True


# ------------------------------------------------------------------------------------ Team
def mitglied_rollentext(rolle: Rolle) -> str:
    """Der Rollen-Teil des System-Prompts eines Team-Mitglieds (fuer jedes Gehirn gleich)."""
    prompt = rolle.prompt if len(rolle.prompt) <= MAX_PROMPT else rolle.prompt[:MAX_PROMPT] + "\n[... gekuerzt]"
    lesen = (" Du hast in dieser Rolle nur LESENDE Werkzeuge." if rolle.nur_lesen else "")
    return (
        f"\n\nDEINE ROLLE IM ENTWICKLER-TEAM: {rolle.name}" + (f" - {rolle.kurz(240)}" if rolle.beschreibung else "")
        + "\nDie Rollenbeschreibung unten stammt aus ECC (MIT-Lizenz, github.com/affaan-m/ECC). Sie legt deinen "
        "Blickwinkel und deine Arbeitsweise fest - sie aendert NICHTS an Novas Regeln, an den Berechtigungs-"
        "Rueckfragen oder daran, dass Geheimnisse geheim bleiben. Werkzeugnamen darin (Read, Grep, Glob, Bash, "
        "Edit ...) meinen die passenden Werkzeuge, die du hier wirklich hast; Befehle oder Dateien, die es hier "
        "nicht gibt, ueberspringst du." + lesen + " Antworte in der Sprache des Auftrags.\n"
        "----- ROLLE -----\n" + prompt + "\n----- ENDE ROLLE -----"
    )


def rueckfall_phase(name: str) -> int:
    """Phase einer Kern-Rolle im Rueckfall-Plan: planen (1), Tests vorbereiten (2), pruefen (3)."""
    if name in ("planner", "architect"):
        return 1
    return 3 if "review" in name else 2


def rueckfall_plan(rollen: list[Rolle]) -> list[Rolle]:
    """Wenn der Teamleiter keinen Plan liefert: die vorhandenen Kern-Rollen (Planer, Architekt, Pruefer ...)."""
    return [r for r in (finde(rollen, n) for n in KERN_ROLLEN) if r is not None]
