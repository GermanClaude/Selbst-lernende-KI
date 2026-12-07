"""Plattform-Erkennung + ehrliches Kompatibilitaets-Urteil: auf welchem OS laeuft Nova, und was geht hier.

Nova ist ein Python-Programm und laeuft darum auf sehr vielen Systemen - Windows, macOS, Linux (alle
Distributionen), Android/Termux, den BSDs, und mit Abstrichen auf exotischeren wie Haiku, Solaris/
illumos, ChromeOS, im WSL oder im Container. Dieses Modul

  * erkennt das aktuelle System moeglichst genau (auch unbekannte) -> erkennen(),
  * gibt ein ehrliches Urteil fuer EIN BELIEBIG benanntes OS ("laeufst du auf Haiku/iOS/ThinOS?")
    -> urteil_fuer(name),
  * liefert Faehigkeits-Flags, an denen sich andere Teile ausrichten koennen, damit plattform-
    spezifische Dinge sauber ABGESCHALTET statt abgestuerzt werden -> faehigkeiten().

Ehrlich: Abgeschottete Appliance-Systeme (Thin-Client-ThinOS, Smart-TV, Konsolen), reine Embedded-/
Mikrocontroller-Systeme oder iOS koennen KEIN freies, dauerhaft laufendes Python-Programm ausfuehren.
Die erkennt Nova und nennt den besten Weg (woanders laufen lassen und per Netz/Handy/SSH bedienen),
statt etwas Unmoegliches zu versprechen.
"""
from __future__ import annotations

import os
import platform
import sys

# Unterstuetzungsgrade (von voll bis "hier nicht direkt").
VOLL = "voll"
GUT = "gut"
TEILWEISE = "teilweise"
EXPERIMENTELL = "experimentell"
NUR_FERN = "nur_fern"

_GRAD_TEXT = {
    VOLL: "voll unterstuetzt (inkl. App-Fenster und PC-Steuerung)",
    GUT: "gut unterstuetzt (Kern + Fenster; einige Windows-Extras entfallen)",
    TEILWEISE: "teilweise (laeuft, meist im Terminal; diverse PC-Extras aus)",
    EXPERIMENTELL: "experimentell (sollte laufen, wenn Python 3 da ist; kaum getestet)",
    NUR_FERN: "hier nicht direkt - besser woanders laufen lassen und per Netz/Handy/SSH bedienen",
}


def _hat_display(env) -> bool:
    return bool(env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"))


def _container(env) -> bool:
    if env.get("container") or env.get("KUBERNETES_SERVICE_HOST"):
        return True
    try:
        return os.path.exists("/.dockerenv")
    except OSError:
        return False


def _linux_distro(env) -> str:
    try:
        f = getattr(platform, "freedesktop_os_release", None)
        if f:
            d = f()
            return (d.get("PRETTY_NAME") or d.get("NAME") or "").strip()
    except (OSError, AttributeError):
        pass
    return (env.get("DISTRO") or "").strip()


def _erkennen(system, release, machine, env, python, frozen) -> dict:
    system = (system if system is not None else platform.system()) or ""
    release = release if release is not None else platform.release()
    machine = (machine if machine is not None else platform.machine()) or ""
    python = python or platform.python_version()
    env = env if env is not None else os.environ
    frozen = bool(getattr(sys, "frozen", False)) if frozen is None else frozen
    s = system.lower()

    termux = bool(env.get("TERMUX_VERSION") or ("com.termux" in (env.get("PREFIX") or "")))
    wsl = ("microsoft" in (release or "").lower()) or bool(env.get("WSL_DISTRO_NAME"))

    name, variante, grad, gui = system or "unbekannt", "", EXPERIMENTELL, False
    hinweise: list[str] = []

    if termux:
        name, variante, grad, gui = "Android", "Termux", TEILWEISE, False
        hinweise.append("Android/Termux: laeuft im Terminal; PC-Fenster und PC-Steuerung entfallen, "
                        "Cloud-Gehirne gehen. Die Handy-App koppelt mit dem PC.")
    elif s.startswith("win") or s == "windows":
        name, grad, gui = "Windows", VOLL, True
    elif s == "darwin":
        name, variante, grad, gui = "macOS", (platform.mac_ver()[0] or ""), GUT, True
        hinweise.append("macOS: Kern und App-Fenster gehen; einige Windows-spezifische Extras entfallen.")
    elif s == "linux":
        name, variante = "Linux", _linux_distro(env)
        gui = _hat_display(env)
        grad = GUT if gui else TEILWEISE
        if not gui:
            hinweise.append("Kein Grafik-Server erkannt -> Terminalbetrieb; App-Fenster nicht, Cloud-Gehirne ja.")
        if wsl:
            variante = (variante + " / WSL").strip(" /")
            hinweise.append("WSL erkannt: Fenster nur mit WSLg/X-Server, sonst Terminal.")
    elif "bsd" in s or s == "dragonfly":
        name = system
        gui = _hat_display(env)
        grad = GUT if gui else TEILWEISE
        hinweise.append("BSD: der Python-Kern laeuft; manche Linux/Windows-Extras fehlen.")
    elif s.startswith("haiku") or s == "beos":
        name, grad = "Haiku", EXPERIMENTELL
    elif s in ("sunos", "solaris") or "illumos" in s:
        name, grad = system, EXPERIMENTELL
    elif s.startswith(("cygwin", "msys", "mingw")):
        name, variante, grad, gui = "Windows", "Cygwin/MSYS", TEILWEISE, False
        hinweise.append("Cygwin/MSYS: laeuft im Terminal; fuer das App-Fenster besser das echte Windows nutzen.")
    elif not system:
        name, grad = "unbekannt", EXPERIMENTELL
        hinweise.append("System nicht erkannt - da Python laeuft, startet Nova im Terminal-Modus.")
    else:
        name, grad = system, EXPERIMENTELL
        hinweise.append(f"'{system}' ist mir unbekannt - da hier Python 3 laeuft, sollte Nova im "
                        "Terminal starten; PC-spezifische Extras bleiben vorsichtshalber aus.")

    if _container(env):
        hinweise.append("Container erkannt (Docker/Podman/K8s): ohne Anzeige -> Terminal-/Serverbetrieb.")
        gui = False
        if grad == VOLL:
            grad = GUT

    paket = "exe" if frozen else ("termux" if termux else "quelle")
    return {"system": name, "variante": variante, "roh": system, "maschine": machine, "python": python,
            "grad": grad, "gui_moeglich": gui, "paket": paket, "termux": termux, "wsl": wsl,
            "hinweise": hinweise}


def erkennen(*, system=None, release=None, machine=None, env=None, python=None, frozen=None) -> dict:
    """Das aktuelle (oder per Argument vorgegebene) System erkennen. Stuerzt nie ab."""
    try:
        return _erkennen(system, release, machine, env, python, frozen)
    except Exception:  # noqa: BLE001 - Erkennung darf den Aufrufer nie stoeren
        return {"system": system or (platform.system() or "unbekannt"), "variante": "", "roh": system or "",
                "maschine": machine or "", "python": python or platform.python_version(),
                "grad": EXPERIMENTELL, "gui_moeglich": False, "paket": "quelle", "termux": False,
                "wsl": False, "hinweise": ["Erkennung unvollstaendig - Nova startet im Terminal-Modus."]}


# -- Urteil fuer ein BELIEBIG benanntes OS (auch unbekannte/exotische) ----------------------------

# Schluesselwort -> (Grad, kurze ehrliche Notiz). Erst spezifische (Appliance/gesperrt) pruefen.
_FERN = (NUR_FERN, "kein freies, dauerhaft laufendes Python-Programm moeglich - Nova woanders laufen "
         "lassen (PC/Server) und von hier per Netz/Handy bedienen.")
_REGELN = [
    (("thinos", "thin client", "igel os", "igelos", "smart tv", "tizen", "webos", "android tv",
      "playstation", "ps4", "ps5", "xbox", "nintendo", "switch", "wii", "kindle", "fire tv",
      "freertos", "zephyr", "arduino", "esp32", "esp8266", "micropython", "circuitpython", "rtos",
      "templeos", "freedos", "ms-dos", "msdos", "dos"), _FERN),
    (("ios", "ipados", "iphone", "ipad"),
     (NUR_FERN, "Apple erlaubt kein frei laufendes Hintergrund-Python - stattdessen Nova auf einem "
      "PC/Server/Mac laufen lassen und per App/Netz bedienen.")),
    (("windows", "win11", "win10", "win 11", "win 10", "win7", "winxp"),
     (VOLL, "volle Heimat-Plattform (App-Fenster, PC-Steuerung, Auto-Updater).")),
    (("macos", "mac os", "osx", "os x", "darwin", "macbook", "imac"),
     (GUT, "laeuft gut inkl. Fenster; einzelne Windows-spezifische Extras entfallen.")),
    (("android", "termux"),
     (TEILWEISE, "ueber Termux im Terminal; Cloud-Gehirne gehen, PC-Fenster/-Steuerung nicht. Die "
      "Handy-App koppelt mit dem PC.")),
    (("chromeos", "chrome os", "chromebook"),
     (TEILWEISE, "ueber die Linux-Umgebung (Crostini) im Terminal moeglich.")),
    (("wsl",), (GUT, "laeuft wie Linux; Fenster mit WSLg/X-Server, sonst Terminal.")),
    (("ubuntu", "debian", "fedora", "arch", "manjaro", "mint", "suse", "opensuse", "centos", "rocky",
      "alma", "gentoo", "void", "nixos", "kali", "pop!_os", "pop os", "popos", "elementary", "zorin",
      "raspbian", "raspberry pi os", "raspberry", "linux"),
     (GUT, "Linux laeuft gut; mit Grafik-Oberflaeche auch das App-Fenster, headless im Terminal.")),
    (("freebsd", "openbsd", "netbsd", "dragonfly", "bsd", "ghostbsd", "truenas"),
     (TEILWEISE, "BSD: der Kern laeuft; einige Linux/Windows-Extras fehlen.")),
    (("haiku", "beos"), (EXPERIMENTELL, "Haiku: experimentell - wenn Python 3 da ist, laeuft der Kern im Terminal.")),
    (("solaris", "illumos", "openindiana", "smartos", "sunos"),
     (EXPERIMENTELL, "Solaris/illumos: experimentell - mit vorhandenem Python 3 im Terminal.")),
    (("riscos", "amigaos", "morphos", "aros", "serenityos", "redox", "plan9", "plan 9"),
     (EXPERIMENTELL, "exotisch - nur, wenn dort ein aktuelles Python 3 existiert; dann im Terminal.")),
]


def urteil_fuer(name: str) -> dict:
    """Ehrliches Kompatibilitaets-Urteil fuer ein benanntes OS. Gibt {name, grad, text, notiz}."""
    roh = (name or "").strip()
    s = roh.lower()
    if not s:
        info = erkennen()
        return {"name": info["system"], "grad": info["grad"], "notiz": " ".join(info["hinweise"]),
                "text": _GRAD_TEXT.get(info["grad"], info["grad"])}
    for schluessel, (grad, notiz) in _REGELN:
        if any(w in s for w in schluessel):
            return {"name": roh, "grad": grad, "notiz": notiz, "text": _GRAD_TEXT.get(grad, grad)}
    return {"name": roh, "grad": EXPERIMENTELL,
            "notiz": "unbekanntes System - wenn dort ein aktuelles Python 3 laeuft, sollte Nova im Terminal "
                     "starten; sonst woanders laufen lassen und per Netz bedienen.",
            "text": _GRAD_TEXT[EXPERIMENTELL]}


def faehigkeiten(info=None) -> dict:
    """Was auf dieser Plattform geht (fuer sauberes Ab-/Anschalten von Funktionen)."""
    info = info or erkennen()
    s = (info.get("system") or "").lower()
    win = s.startswith("windows")
    gui = bool(info.get("gui_moeglich"))
    return {
        "app_fenster": gui,
        "terminal": True,
        "cloud_gehirn": True,          # ueberall mit Internet
        "lokales_gehirn": True,        # technisch ueberall - ob sinnvoll, haengt an RAM/CPU
        "shell": True,
        "pc_steuern": win,             # Fenster/Apps steuern: derzeit Windows
        "autostart": win or s == "macos" or s == "linux",
        "updater_exe": win and info.get("paket") == "exe",
    }


def bericht(info=None, name: str = "Nova") -> str:
    """Ehrlicher Klartext: auf welchem OS laeuft Nova hier und was geht."""
    info = info or erkennen()
    variante = f" ({info['variante']})" if info.get("variante") else ""
    f = faehigkeiten(info)
    geht = [k for k, v in (("App-Fenster", f["app_fenster"]), ("PC-Steuerung", f["pc_steuern"]),
                           ("Auto-Updater", f["updater_exe"])) if v]
    aus = [k for k, v in (("App-Fenster", f["app_fenster"]), ("PC-Steuerung", f["pc_steuern"]),
                          ("Auto-Updater", f["updater_exe"])) if not v]
    zeilen = [f"{name} laeuft auf: {info['system']}{variante}  (Python {info['python']}, {info['paket']}).",
              f"Kompatibilitaet: {_GRAD_TEXT.get(info['grad'], info['grad'])}.",
              "Immer dabei: Terminal/Chat, Cloud-Gehirne, Shell, Dateien."]
    if geht:
        zeilen.append("Hier zusaetzlich: " + ", ".join(geht) + ".")
    if aus:
        zeilen.append("Hier aus: " + ", ".join(aus) + ".")
    for h in info.get("hinweise") or []:
        zeilen.append("Hinweis: " + h)
    return "\n".join(zeilen)
