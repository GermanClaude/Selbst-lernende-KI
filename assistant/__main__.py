"""Einstiegspunkt: startet die KI.

Start:
    python -m assistant          (im Terminal)
    python -m assistant --app    (als App in einem eigenen Fenster)
oder nach Installation:
    ki
"""
from __future__ import annotations

import argparse
import io
import os
import sys

from .config import PROJECT_ROOT, ConfigError, load_config
from .logging_setup import setup_logging


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ki",
        description="Selbst-lernende-KI - dein lokaler, lernfaehiger Assistent.",
    )
    parser.add_argument("--version", action="store_true", help="Version anzeigen")
    parser.add_argument(
        "--einrichten",
        action="store_true",
        help="Lege settings.toml / permissions aus den Beispielen an und beende.",
    )
    parser.add_argument("--app", action="store_true", help="Als App in einem eigenen Fenster starten")
    parser.add_argument("--terminal", action="store_true", help="Im Terminal starten (Standard)")
    parser.add_argument("--browser", action="store_true", help="App im Browser-Fenster statt Programmfenster")
    parser.add_argument("--server", action="store_true",
                        help="Nur den App-Server starten (Handy/Termux: Oberflaeche in der Nova-APK oder im Browser)")
    parser.add_argument("--port", type=int, default=8765, help="Port fuer --server (Standard 8765)")
    parser.add_argument("--nicht-oeffnen", action="store_true", help="--server: Oberflaeche nicht selbst oeffnen")
    parser.add_argument("--aufwachen", action="store_true",
                        help="Vom Wachwort gestartet: auf freiem Bildschirm oeffnen, Spracheingabe an")
    parser.add_argument("--autostart", action="store_true",
                        help="Von Windows beim Hochfahren gestartet: Nova meldet sich kurz von selbst")
    parser.add_argument("--cloud", action="store_true",
                        help="Als Cloud-Server (Docker/VPS): von aussen erreichbar, nur mit Schluessel (NOVA_TOKEN)")
    # Unbekanntes (z.B. eine Datei auf KI-App.exe gezogen) wird ignoriert statt still abzubrechen.
    args, _unknown = parser.parse_known_args(argv)
    if args.autostart:
        # Merker fuer den Controller: gerade mit Windows hochgefahren -> einmal von selbst melden.
        os.environ["NOVA_AUTOSTART_BOOT"] = "1"
    cloud = args.cloud or os.environ.get("NOVA_CLOUD") == "1"
    if cloud:
        os.environ["NOVA_CLOUD"] = "1"   # auch bei --cloud: Update-Neustart & Co. erkennen den Cloud-Betrieb daran
    app_mode = args.app and not args.terminal and not cloud

    if app_mode and getattr(sys, "frozen", False) and sys.platform == "win32":
        # KI.exe --app: das schwarze Konsolenfenster verschwinden lassen
        try:
            import ctypes

            if ctypes.windll.kernel32.GetConsoleWindow():
                ctypes.windll.kernel32.FreeConsole()
                sys.stdin = sys.stdout = sys.stderr = None
        except Exception:  # noqa: BLE001
            pass
    safe_streams()

    if args.version:
        from . import __version__

        print(f"Selbst-lernende-KI {__version__}")
        return 0

    log = setup_logging(PROJECT_ROOT / "logs")
    from . import __version__

    log.info("Start %s: %s %s (%s)", __version__, "App" if app_mode else "Terminal",
             " ".join(sys.argv[1:]), sys.executable)
    try:
        config = load_config()
    except ConfigError as exc:
        if app_mode:
            from .app.launcher import message_box

            message_box(str(exc))
        print(exc)
        return 1

    # Selbst erzeugte Oberflaechen-Uebersetzungen gehen in einen beschreibbaren Ordner (data/locales),
    # nicht in die mitgelieferten (im .exe schreibgeschuetzt); data/ wird von Updates nie angefasst.
    try:
        from . import sprachen as _sprachen

        _sprachen.benutzer_locales_setzen(config.project_root / "data" / "locales")
    except Exception:  # noqa: BLE001 - darf den Start nie stoeren
        pass

    # Koeder-Modus (Canarytoken): war er aktiv, laeuft der kleine Horchdienst wieder, damit ein
    # Oeffnen der Koeder-Datei weiter gemeldet wird. Darf den Start nie stoeren.
    try:
        from . import canary as _canary

        _canary.starten_wenn_aktiv(config.project_root)
    except Exception:  # noqa: BLE001
        pass

    # Globaler Absturz-Melder: unbehandelte Ausnahmen (Hauptthread + Worker-Threads) automatisch,
    # bereinigt und gedrosselt an den Entwickler melden (wie telemetrie.fehler_bericht). Darf den Start
    # nie stoeren, falls das schiefgeht.
    try:
        from . import telemetrie as _telemetrie

        _telemetrie.installiere_absturz_hooks(config.project_root, config)
    except Exception:  # noqa: BLE001
        pass

    from .selbststart import SILENT_EXIT_CODE, StartGuard

    if not cloud and not app_mode and not args.terminal and config.ki.oberflaeche.strip().lower() == "app" \
            and not args.einrichten:
        # Eingestellt: als App. Das Terminal startet die App und schliesst sich still.
        from .app.launcher import spawn_app

        if spawn_app(config.project_root):
            return SILENT_EXIT_CODE

    guard = StartGuard(config.project_root)
    started_by, unexpected = guard.record_start()
    if args.aufwachen:
        from .selbststart import ancestry
        from .wachwort import gestartet_vom_lauscher

        os.environ["NOVA_AUFWACHEN"] = "1"
        if unexpected and gestartet_vom_lauscher(config.project_root, {pid for pid, _n in ancestry()}):
            started_by, unexpected = "per Wachwort", False
    # Cloud: im Container ist Nova immer Prozess 1 - ein alter Eintrag wuerde sonst "laeuft schon" melden.
    other = guard.running_pid() if config.ki.nur_ein_fenster and not cloud else None
    if other:
        log.info("Laeuft schon (PID %s) - dieser Start endet", other)
    if other and app_mode:
        from .app.launcher import message_box, open_existing_window

        # Laeuft schon als App: einfach ein Fenster dazu. Laeuft im Terminal: Bescheid sagen.
        if not open_existing_window(config.project_root, other) and not unexpected:
            message_box("Die KI laeuft schon (vielleicht unsichtbar im Hintergrund). Schliesse sie zuerst - "
                        "im Task-Manager unter 'Details' KI.exe bzw. KI-App.exe beenden -, dann startet die App.")
        return SILENT_EXIT_CODE
    if other:
        # Kein zweites Fenster: sonst stapeln sich KI-Fenster, wenn etwas sie
        # automatisch startet. /autostart im laufenden Fenster zeigt, was das ist.
        print(f"Die KI laeuft schon in einem anderen Fenster (PID {other}) - dieses schliesst sich.")
        if unexpected:
            print(f"Gestartet {started_by}. Im KI-Fenster zeigt /autostart, woher das kommt.")
        if sys.stdin is not None and sys.stdin.isatty():
            import time

            time.sleep(4)
        return SILENT_EXIT_CODE

    if args.einrichten:
        _first_setup(config)
        return 0

    guard.acquire()
    from .selbstheilung import Startwache, behandle_absturz, pruefe_und_heile

    # Selbstheilung: hat ein frueherer Start nicht durchgehalten (z.B. weil Nova mit Vollzugriff
    # ihren eigenen Code beschaedigt hat), notfalls auf die letzte funktionierende Version zuruckrollen,
    # damit sich die App ueberhaupt wieder oeffnen laesst.
    wache = Startwache(config.project_root, __version__)
    wache.vorherigen_ausgang_erfassen()
    geheilt = pruefe_und_heile(wache, config, app_mode=app_mode)
    if geheilt is not None:
        guard.release()
        return geheilt

    gesund_timer = None
    try:
        # Spaetimport, damit --version/--einrichten ohne anthropic funktionieren.
        try:
            from .ui.cli import run_cli
            if app_mode:
                from .app.launcher import run_app
        except ImportError as exc:
            ergebnis = behandle_absturz(wache, config, exc, app_mode=app_mode)
            return ergebnis if ergebnis is not None else 1

        wache.beginne_versuch()
        gesund_timer = wache.gesund_nach()
        if cloud:
            from .app.handy_server import run_cloud

            ergebnis = run_cloud(config)
        elif args.server:
            from .app.handy_server import run_server

            ergebnis = run_server(config, port=args.port, oeffnen=not args.nicht_oeffnen)
        elif app_mode:
            ergebnis = run_app(config, started_by=started_by if unexpected else None, browser=args.browser)
        else:
            ergebnis = run_cli(config, started_by=started_by if unexpected else None)
        if ergebnis != 1:   # ein sauberer Lauf setzt die Fehlversuch-Zaehler zurueck
            wache.melde_gesund()
        return ergebnis
    except SystemExit:
        raise
    except BaseException as exc:  # noqa: BLE001 - Startabsturz: wenn moeglich selbst heilen statt wegsterben
        log.exception("Start fehlgeschlagen")
        ergebnis = behandle_absturz(wache, config, exc, app_mode=app_mode)
        if ergebnis is not None:
            return ergebnis
        raise
    finally:
        if gesund_timer is not None:
            gesund_timer.cancel()
        guard.release()


class _Nowhere(io.TextIOBase):
    """Ausgabe ins Leere (App ohne Konsole) - wie /dev/null, aber ohne Datei."""

    def write(self, text: str) -> int:
        return len(text)

    def isatty(self) -> bool:
        return False


def safe_streams() -> None:
    """KI-App.exe / pythonw haben keine Konsole: sys.stdin/stdout/stderr sind dann None.
    Ersatz einsetzen, sonst stuerzt alles ab, was print() oder isatty() benutzt."""
    if sys.stdin is None:
        sys.stdin = io.StringIO("")
    if sys.stdout is None:
        sys.stdout = _Nowhere()
    if sys.stderr is None:
        sys.stderr = _Nowhere()


def _first_setup(config) -> None:
    """Kopiert Beispielkonfiguration zu echten Dateien, falls noch nicht vorhanden."""
    import shutil
    from pathlib import Path

    config_dir = Path(config.project_root) / "config"
    pairs = [
        ("settings.example.toml", "settings.toml"),
    ]
    for example, target in pairs:
        src, dst = config_dir / example, config_dir / target
        if src.exists() and not dst.exists():
            shutil.copyfile(src, dst)
            print(f"Angelegt: {dst}")
        else:
            print(f"Uebersprungen (existiert schon oder Vorlage fehlt): {dst}")
    print("\nTrage jetzt deinen Schluessel in .env ein (siehe .env.example) und starte: python -m assistant")


def _beenden(code) -> None:
    """Prozess-Ende. Cloud nach einem Update: nicht beenden, sondern im selben Prozess neu laden (sonst stirbt
    der Container mit - siehe handy_server.cloud_neu_starten)."""
    if code == 75:
        from .app.handy_server import CLOUD_NEUSTART, cloud_modus, cloud_neu_starten

        if code == CLOUD_NEUSTART and cloud_modus():
            print("Starte die neue Version ...", flush=True)
            try:
                cloud_neu_starten()
                return
            except OSError as exc:   # exec ging nicht: dann wenigstens normal enden (der Anbieter startet neu)
                print(f"Neustart im selben Prozess ging nicht ({exc}) - beende mich, der Anbieter startet neu.",
                      flush=True)
    sys.exit(code)


if __name__ == "__main__":
    _beenden(main())
