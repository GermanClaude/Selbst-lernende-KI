"""Selbstheilung beim Start: erkennt einen Absturz WAEHREND des Starts und rollt
automatisch auf die letzte funktionierende Version zurueck.

Hintergrund: Nova darf (mit Vollzugriff) ihren eigenen Code aendern und sich neue
Module bauen. Geht dabei etwas kaputt - ein fehlendes Paket, ein Import- oder ein
Syntaxfehler -, stuerzt die ganze App schon beim Start ab und laesst sich gar nicht
mehr oeffnen. Der normale Updater kann zwar zuruckrollen (/zurueck), aber dafuer muss
die App LAUFEN. Diese Wache greift davor: sie merkt sich, ob ein Start geglueckt ist,
und spielt bei einem Startabsturz von selbst die letzte gesicherte Version aus
'versionen/' zurueck. Der kaputte Stand wird vorher gesichert - es geht nichts verloren.

Ablauf (gesteuert von assistant/__main__.py):
  * vorherigen_ausgang_erfassen() - beim Start: lief der letzte Versuch nie "gesund"? -> Fehlversuch
  * pruefe_und_heile()            - genug Fehlversuche + Sicherung vorhanden -> zuruckrollen, neu starten
  * beginne_versuch()             - kurz vor dem eigentlichen Start: "Versuch laeuft" (data/boot.json)
  * gesund_nach(BOOT_FENSTER)     - haelt die App so lange durch, gilt der Start als geglueckt
  * melde_gesund()                - Start geschafft: Merker weg, alle Zaehler zurueck
  * behandle_absturz(exc)         - stuerzt der Start ab: wenn moeglich sofort heilen, sonst klar melden

Gegen Endlosschleifen: hoechstens MAX_HEILUNGEN Rueckrollungen hintereinander; danach wird nur noch
gemeldet. Ein geglueckter Start setzt alle Zaehler zurueck.

Gespeichert in data/boot.json (updater-geschuetzt, nie von einem Update angefasst).
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Callable

from .logging_setup import get_logger

logger = get_logger()

BOOT_FENSTER = 90.0      # so lange muss ein Start durchhalten, dann gilt er als geglueckt
SCHWELLE_HART = 3        # so viele Fehlstarts hintereinander (egal welche Ursache) -> zuruckrollen
MAX_HEILUNGEN = 2        # so oft hoechstens hintereinander zuruckrollen, sonst aufgeben (keine Endlosschleife)

# Fehler, die typisch dafuer sind, dass Nova ihren EIGENEN Code beschaedigt hat
# (fehlendes Paket, kaputter Import, Syntaxfehler). Nur dann wird sofort geheilt -
# ein Netz-/Port-/Datei-Problem rollt NICHT die Version zurueck.
_CODE_BRUCH = (ModuleNotFoundError, ImportError, SyntaxError)


def ist_code_bruch(exc: BaseException | None) -> bool:
    """Sieht der Absturz nach kaputtem eigenem Code aus? Prueft auch die Ursachenkette
    (raise ... from ... bzw. waehrend der Behandlung eines anderen Fehlers)."""
    gesehen: set[int] = set()
    while exc is not None and id(exc) not in gesehen:
        gesehen.add(id(exc))
        if isinstance(exc, _CODE_BRUCH):
            return True
        exc = exc.__cause__ or exc.__context__
    return False


class Startwache:
    """Haelt in data/boot.json fest, ob Starts gluecken, und entscheidet, wann geheilt wird."""

    def __init__(self, root, version: str, *, pid: int | None = None,
                 jetzt: Callable[[], float] = time.time):
        self.root = Path(root)
        self.version = str(version)
        self.pid = os.getpid() if pid is None else int(pid)
        self.jetzt = jetzt
        self.pfad = self.root / "data" / "boot.json"
        self._lock = threading.Lock()
        self._gesund = False   # wurde dieser Lauf schon als geglueckt gemeldet (dann kein Heilen mehr)?

    # -- Zustand ------------------------------------------------------------
    def _laden(self) -> dict:
        try:
            daten = json.loads(self.pfad.read_text(encoding="utf-8"))
            return daten if isinstance(daten, dict) else {}
        except (OSError, ValueError):
            return {}

    def _mutieren(self, aendere: Callable[[dict], None]) -> dict:
        with self._lock:
            daten = self._laden()
            aendere(daten)
            try:
                self.pfad.parent.mkdir(parents=True, exist_ok=True)
                self.pfad.write_text(json.dumps(daten, indent=2, ensure_ascii=False), encoding="utf-8")
            except OSError as exc:
                logger.info("boot.json nicht schreibbar: %s", exc)
            return daten

    def fehlversuche(self) -> int:
        return int(self._laden().get("fehlversuche", 0) or 0)

    def heilungen(self) -> int:
        return int(self._laden().get("heilungen", 0) or 0)

    # -- Ablauf -------------------------------------------------------------
    def vorherigen_ausgang_erfassen(self) -> bool:
        """Lief der letzte Start an, wurde aber nie "gesund"? Dann war es ein Fehlstart
        (z.B. hart abgestuerzt oder abgewuergt, bevor wir den Fehler fangen konnten)."""
        versuch = self._laden().get("versuch")
        if isinstance(versuch, dict) and int(versuch.get("pid", 0) or 0) != self.pid:
            self._zaehle_fehlversuch(code_fehler=bool(versuch.get("code_fehler")))
            return True
        return False

    def beginne_versuch(self, *, code_fehler: bool = False) -> None:
        self._mutieren(lambda d: d.__setitem__(
            "versuch", {"version": self.version, "pid": self.pid, "zeit": self.jetzt(),
                        "code_fehler": bool(code_fehler)}))

    def melde_gesund(self) -> None:
        """Start geschafft: Merker weg, alle Zaehler zurueck. Idempotent (auch aus dem Timer-Thread)."""
        self._gesund = True

        def _f(d: dict) -> None:
            d.pop("versuch", None)
            d["fehlversuche"] = 0
            d["heilungen"] = 0
            d.pop("letzter_code_fehler", None)
        self._mutieren(_f)

    def gesund_nach(self, sekunden: float = BOOT_FENSTER, *, timer=threading.Timer):
        """Startet einen Timer, der den Start nach 'sekunden' als geglueckt meldet."""
        t = timer(sekunden, self.melde_gesund)
        t.daemon = True
        t.start()
        return t

    def _zaehle_fehlversuch(self, *, code_fehler: bool) -> None:
        def _f(d: dict) -> None:
            d["fehlversuche"] = int(d.get("fehlversuche", 0) or 0) + 1
            d["letzter_code_fehler"] = bool(code_fehler)
            d.pop("versuch", None)
        self._mutieren(_f)

    def sollte_heilen(self, hat_backup: bool) -> bool:
        """Jetzt zuruckrollen? Nur mit Sicherung, nicht oefter als MAX_HEILUNGEN am Stueck."""
        if not hat_backup or self.heilungen() >= MAX_HEILUNGEN:
            return False
        daten = self._laden()
        if daten.get("letzter_code_fehler") and self.fehlversuche() >= 1:
            return True   # klarer Code-Bruch -> sofort heilen
        return self.fehlversuche() >= SCHWELLE_HART   # wiederholt gescheitert (auch unbekannte Ursache)

    def heile(self, updater, *, say: Callable[[str], None] = logger.info) -> str | None:
        """Rollt auf die neueste Sicherung zurueck. Gibt deren Version zurueck - oder None."""
        try:
            backups = updater.backups()
            if not backups:
                return None
            updater.restore("1", say=say)
        except Exception as exc:  # noqa: BLE001 - heilen darf selbst nie den Start verhindern
            logger.warning("Selbstheilung (Zuruckrollen) fehlgeschlagen: %s", exc)
            return None
        ziel = getattr(backups[0], "version", "") or "aeltere Version"

        def _f(d: dict) -> None:
            d["heilungen"] = int(d.get("heilungen", 0) or 0) + 1
            d["fehlversuche"] = 0   # der zurueckgerollte Stand bekommt eine saubere Chance zu starten
            d["geheilt_von"] = self.version
            d["geheilt_zeit"] = self.jetzt()
            d.pop("versuch", None)
            d.pop("letzter_code_fehler", None)
        self._mutieren(_f)
        logger.warning("Selbstheilung: auf Version %s zurueckgerollt (von %s)", ziel, self.version)
        return ziel


# ---------------------------------------------------------------------------
#  Orchestrierung (von __main__ aufgerufen) - Updater/Launcher nur bei Bedarf laden
# ---------------------------------------------------------------------------
def _melde(app_mode: bool, text: str) -> None:
    logger.warning("Selbstheilung meldet: %s", text.replace("\n", " "))
    if app_mode:
        try:
            from .app.launcher import message_box
            message_box(text)
            return
        except Exception:  # noqa: BLE001 - ohne Fenster bleibt der print unten
            pass
    try:
        print(text)
    except Exception:  # noqa: BLE001 - App ohne Konsole
        pass


def _updater(config):
    from .updater import Updater
    return Updater(config.update, config.project_root)


def _neu_starten(updater, config, *, app_mode: bool) -> int:
    """Startet Nova nach einer Heilung mit dem zurueckgerollten Stand neu."""
    from .selbststart import SILENT_EXIT_CODE
    from .updater import RESTART_EXIT_CODE
    if getattr(updater, "frozen", False):
        try:
            updater.restart_exe(["--app"] if app_mode else None)
            return SILENT_EXIT_CODE
        except Exception as exc:  # noqa: BLE001
            logger.warning("Neustart der .exe nach Heilung ging nicht: %s", exc)
            return 0
    if os.environ.get("KI_NEUSTART") == "1":   # ueber start.bat/start.sh gestartet
        return RESTART_EXIT_CODE
    try:   # Quellcode, nicht ueber start.bat: selbst einen frischen Prozess starten
        from .app.launcher import spawn_app, spawn_terminal
        ok = (spawn_app(config.project_root, wait_for_pid=os.getpid()) if app_mode
              else spawn_terminal(config.project_root, wait_for_pid=os.getpid()))
    except Exception as exc:  # noqa: BLE001
        logger.warning("Neustart nach Heilung ging nicht: %s", exc)
        ok = False
    return SILENT_EXIT_CODE if ok else 0


def _heile_und_neustart(wache: Startwache, updater, config, *, app_mode: bool) -> int | None:
    ziel = wache.heile(updater)
    if not ziel:
        return None
    _melde(app_mode,
           "Nova konnte nicht starten - vermutlich hat ein selbst gebautes Modul den Code beschaedigt.\n"
           f"Ich habe die letzte funktionierende Version ({ziel}) wiederhergestellt und starte neu.\n"
           "Dein letzter Stand ist in 'versionen/' gesichert und geht nicht verloren - danach kannst du "
           "normal wieder updaten.")
    return _neu_starten(updater, config, app_mode=app_mode)


def pruefe_und_heile(wache: Startwache, config, *, app_mode: bool) -> int | None:
    """VOR dem Start: ist der letzte Lauf wiederholt gescheitert, jetzt zuruckrollen und neu starten.
    Gibt einen Rueckgabecode zurueck, wenn geheilt wurde (dann beendet sich dieser Lauf) - sonst None."""
    if wache.fehlversuche() <= 0:
        return None   # normaler Fall: nichts zu tun
    try:
        updater = _updater(config)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Updater fuer Selbstheilung nicht verfuegbar: %s", exc)
        return None
    if not wache.sollte_heilen(bool(updater.backups())):
        return None
    return _heile_und_neustart(wache, updater, config, app_mode=app_mode)


def _absturz_text(exc: BaseException, hat_backup: bool) -> str:
    teile = [f"Nova konnte nicht starten. Grund: {type(exc).__name__}: {exc}"]
    if isinstance(exc, ModuleNotFoundError) and getattr(exc, "name", None):
        teile.append(f"Es fehlt das Paket '{exc.name}'. Nachinstallieren mit: pip install {exc.name}")
    if hat_backup:
        teile.append("Starte Nova noch einmal - dann rollt sie sich notfalls selbst auf die letzte "
                     "funktionierende Version zurueck.")
    else:
        teile.append("Es gibt noch keine gesicherte aeltere Version zum automatischen Zuruckrollen "
                     "(die entsteht bei jedem Update).")
    return "\n".join(teile)


def behandle_absturz(wache: Startwache, config, exc: BaseException, *, app_mode: bool) -> int | None:
    """Der Start ist abgestuerzt. Wenn es nach kaputtem eigenem Code aussieht und eine Sicherung da ist:
    sofort heilen und neu starten. Sonst eine klare Meldung zeigen und mit 1 beenden.
    Gibt None zurueck, wenn der Lauf schon "gesund" war (echter Laufzeitfehler) - dann weiterreichen."""
    if wache._gesund:
        return None   # lief schon laenger -> kein Startabsturz, nicht an der Version herumspielen
    code_fehler = ist_code_bruch(exc)
    wache._zaehle_fehlversuch(code_fehler=code_fehler)
    updater, hat_backup = None, False
    try:
        updater = _updater(config)
        hat_backup = bool(updater.backups())
    except Exception as uexc:  # noqa: BLE001
        logger.warning("Updater fuer Selbstheilung nicht verfuegbar: %s", uexc)
    if updater is not None and code_fehler and wache.sollte_heilen(hat_backup):
        geheilt = _heile_und_neustart(wache, updater, config, app_mode=app_mode)
        if geheilt is not None:
            return geheilt
    _melde(app_mode, _absturz_text(exc, hat_backup))
    return 1
