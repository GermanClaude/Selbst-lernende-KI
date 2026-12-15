"""Programm zerlegen: was steckt in einer Windows-Programmdatei (.exe/.dll/...) wirklich drin, und was kann sie?

Fuer den Virenscanner (assistant/virenscan.py) und fuer "Zerlegen" auf Wunsch. Statt Textbausteinen ("klassische
Tarnung") liefert das hier BELEGE aus der Datei selbst:

- Aufbau: 32/64 Bit, Fenster oder Konsole, Bauzeit, digital signiert (Signatur-Block vorhanden), eigene Angaben
  (Firma, Produkt, urspruenglicher Dateiname), Abschnitte mit Zufaelligkeit (gepackt/verschluesselt?).
- Womit gebaut: Python (PyInstaller), .NET, Go, Rust, Delphi, AutoIt, UPX-gepackt, Installer (Inno/NSIS/WiX/7-Zip).
- Inhalt: bei PyInstaller die eingepackten Skripte/Bibliotheken (das Hauptskript wird entpackt und nach Adressen
  durchsucht - NIE ausgefuehrt, auch nicht per marshal geladen).
- Faehigkeiten: aus den Windows-Funktionen, die das Programm einbindet (Import-Tabelle), und aus Namen/Texten im
  Programm (fuer .NET/Python, deren Importe wenig sagen) - jeweils mit dem Beleg, an dem es erkannt wurde.
- Adressen: Internet-Adressen, IPs, Discord-Webhooks, Telegram-Bots, Pfade zu Passwort-Speichern.
- Einschaetzung: was es sein KOENNTE (Infostealer, Downloader, Fernsteuerung, Erpresser, Miner, Injector,
  Installer ...) - mit Begruendung, nicht als Urteil.

Reines Python, keine Zusatzpakete, fuehrt nichts aus. Kaputte/fremde Dateien liefern einfach weniger Angaben.
"""
from __future__ import annotations

import math
import re
import struct
import zlib
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

MAX_KOPF = 48 * 1024 * 1024        # so viel vom Anfang wird gelesen (Kopf, Abschnitte, Texte)
MAX_ENDE = 256 * 1024              # so viel vom Ende (Anhang/Installer/PyInstaller-Kennung)
MAX_SKRIPT = 4 * 1024 * 1024       # entpackte Groesse eines PyInstaller-Skripts hoechstens
MAX_ADRESSEN = 12

_MASCHINE = {0x14C: ("32-Bit", "x86"), 0x8664: ("64-Bit", "x64"), 0xAA64: ("64-Bit", "ARM64"), 0x1C4: ("32-Bit", "ARM")}
_OBERFLAECHE = {1: "Treiber/System", 2: "mit Fenster", 3: "Konsole (Textfenster)", 10: "EFI", 11: "EFI", 12: "EFI",
                14: "Xbox"}
_VERSION_FELDER = ("CompanyName", "FileDescription", "ProductName", "OriginalFilename", "InternalName",
                   "LegalCopyright", "FileVersion", "ProductVersion")
_MEI = b"MEI\x0c\x0b\x0a\x0b\x0e"   # PyInstaller-Kennung am Dateiende


# ================================================================================================ Hilfen
def entropie(daten: bytes) -> float:
    """Zufaelligkeit 0..8 Bit pro Byte. Ab ~7.2 ist ein Abschnitt meist gepackt oder verschluesselt."""
    if not daten:
        return 0.0
    n = len(daten)
    return -sum(c / n * math.log2(c / n) for c in Counter(daten).values())


def _asciiz(daten: bytes, pos: int, maxlen: int = 260) -> str:
    if pos < 0 or pos >= len(daten):
        return ""
    ende = daten.find(b"\0", pos, pos + maxlen)
    if ende < 0:
        ende = min(len(daten), pos + maxlen)
    return daten[pos:ende].decode("latin-1", errors="replace")


_ASCII_RUN = re.compile(rb"[\x20-\x7e]{5,}")
_UTF16_RUN = re.compile(rb"(?:[\x20-\x7e]\x00){5,}")


def texte(daten: bytes, *, max_anzahl: int = 400_000) -> list[str]:
    """Lesbare Zeichenketten (ASCII und UTF-16) - so wie 'strings' es macht."""
    aus: list[str] = []
    for m in _ASCII_RUN.finditer(daten):
        aus.append(m.group().decode("ascii"))
        if len(aus) >= max_anzahl:
            return aus
    for m in _UTF16_RUN.finditer(daten):
        aus.append(m.group().decode("utf-16-le", errors="ignore"))
        if len(aus) >= max_anzahl:
            break
    return aus


def groesse_text(n: int) -> str:
    if n >= 1024 * 1024:
        return f"{n / 1024 / 1024:.1f} MB".replace(".", ",")
    if n >= 1024:
        return f"{n / 1024:.0f} KB"
    return f"{n} Byte"


# ================================================================================================ PE-Kopf
def pe_lesen(daten: bytes) -> dict | None:
    """Liest den Programm-Kopf einer Windows-Datei. None = gar kein Programm (kein 'MZ')."""
    if daten[:2] != b"MZ":
        return None
    pe: dict = {"pe": False, "abschnitte": [], "importe": {}, "verzeichnisse": []}
    if len(daten) < 0x40:
        return pe   # nur "MZ" und ein paar Bytes: sieht aus wie ein Programm, ist aber keins
    try:
        e_lfanew = struct.unpack_from("<I", daten, 0x3C)[0]
        if not (0 < e_lfanew < len(daten) - 24) or daten[e_lfanew:e_lfanew + 4] != b"PE\0\0":
            return pe   # MZ ohne PE: altes DOS-Programm oder beschaedigt
        maschine, n_abschn, zeit, _, _, opt_groesse, merkmale = struct.unpack_from("<HHIIIHH", daten, e_lfanew + 4)
        opt = e_lfanew + 24
        magic = struct.unpack_from("<H", daten, opt)[0]
        plus = magic == 0x20B
        pe.update(pe=True, maschine=maschine, zeit=zeit, dll=bool(merkmale & 0x2000),
                  einstieg=struct.unpack_from("<I", daten, opt + 16)[0],
                  oberflaeche=struct.unpack_from("<H", daten, opt + 68)[0])
        n_off = opt + (108 if plus else 92)
        n_rva = struct.unpack_from("<I", daten, n_off)[0]
        for i in range(min(n_rva, 16)):
            pe["verzeichnisse"].append(struct.unpack_from("<II", daten, n_off + 4 + 8 * i))
        s_off = opt + opt_groesse
        for i in range(min(n_abschn, 96)):
            o = s_off + 40 * i
            if o + 40 > len(daten):
                break
            name = daten[o:o + 8].rstrip(b"\0").decode("latin-1", errors="replace")
            vgroesse, va, rohgroesse, rohpos = struct.unpack_from("<IIII", daten, o + 8)
            pe["abschnitte"].append({"name": name, "va": va, "vgroesse": vgroesse, "rohgroesse": rohgroesse,
                                     "rohpos": rohpos, "merkmale": struct.unpack_from("<I", daten, o + 36)[0]})
        pe["importe"] = _importe(daten, pe, plus)
    except (struct.error, IndexError, ValueError):
        pass
    return pe


def _rva_pos(pe: dict, rva: int) -> int:
    for s in pe["abschnitte"]:
        if s["va"] <= rva < s["va"] + max(s["vgroesse"], s["rohgroesse"]):
            return rva - s["va"] + s["rohpos"]
    return -1


def _verzeichnis(pe: dict, i: int) -> tuple[int, int]:
    v = pe.get("verzeichnisse") or []
    return v[i] if i < len(v) else (0, 0)


def _importe(daten: bytes, pe: dict, plus: bool) -> dict[str, list[str]]:
    rva, groesse = _verzeichnis(pe, 1)
    pos = _rva_pos(pe, rva) if rva else -1
    aus: dict[str, list[str]] = {}
    if pos < 0:
        return aus
    gesamt = 0
    for i in range(256):
        o = pos + 20 * i
        if o + 20 > len(daten):
            break
        orig, _, _, name_rva, erst = struct.unpack_from("<IIIII", daten, o)
        if not (orig or name_rva or erst):
            break
        dll = _asciiz(daten, _rva_pos(pe, name_rva), 128).lower()
        if not dll:
            continue
        funktionen = aus.setdefault(dll, [])
        t = _rva_pos(pe, orig or erst)
        breite = 8 if plus else 4
        ordinal_bit = 1 << (63 if plus else 31)
        for k in range(4000):
            if t < 0 or t + breite > len(daten) or gesamt > 20_000:
                break
            wert = struct.unpack_from("<Q" if plus else "<I", daten, t + k * breite)[0]
            if not wert:
                break
            if wert & ordinal_bit:
                funktionen.append(f"#{wert & 0xFFFF}")
            else:
                n = _asciiz(daten, _rva_pos(pe, wert & 0x7FFFFFFF) + 2, 128)
                if n:
                    funktionen.append(n)
            gesamt += 1
    return aus


def versions_angaben(daten: bytes, pe: dict) -> dict[str, str]:
    """Eigene Angaben des Programms (Firma, Produkt, urspruenglicher Name ...) aus der Versions-Ressource."""
    rva, groesse = _verzeichnis(pe, 2)
    bereich = b""
    pos = _rva_pos(pe, rva) if rva else -1
    if pos >= 0:
        for s in pe["abschnitte"]:
            if s["va"] <= rva < s["va"] + max(s["vgroesse"], s["rohgroesse"]):
                bereich = daten[s["rohpos"]:s["rohpos"] + s["rohgroesse"]]
                break
    if not bereich:
        return {}
    aus: dict[str, str] = {}
    for feld in _VERSION_FELDER:
        schluessel = (feld + "\0").encode("utf-16-le")
        i = bereich.find(schluessel)
        if i < 6:
            continue
        laenge = struct.unpack_from("<H", bereich, i - 4)[0]   # wValueLength (Zeichen inkl. Null)
        if not laenge:
            continue
        j = i + len(schluessel)
        j += (-j) % 4
        wert = bereich[j:j + 2 * laenge].decode("utf-16-le", errors="ignore").split("\0")[0].strip()
        if wert and wert.isprintable():
            aus[feld] = wert[:120]
    return aus


def bauzeit(zeit: int) -> datetime | None:
    """Bauzeit aus dem Kopf - None, wenn offensichtlich falsch (0, Zukunft, vor 1995) oder 'reproduzierbar' gesetzt."""
    if not zeit:
        return None
    try:
        t = datetime.fromtimestamp(zeit, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None
    if t.year < 1995 or t > datetime.now(timezone.utc):
        return None
    return t


# ================================================================================================ Gebaut mit
def gebaut_mit(daten: bytes, ende: bytes, pe: dict) -> list[str]:
    namen = {s["name"].lower() for s in pe.get("abschnitte", [])}
    dlls = set(pe.get("importe", {}))
    aus: list[str] = []
    if _MEI in ende:
        aus.append("Python (PyInstaller)")
    elif b"NUITKA_ONEFILE_PARENT" in daten or b"__nuitka" in daten:
        aus.append("Python (Nuitka)")
    if _verzeichnis(pe, 14)[0]:
        aus.append(".NET")
    if b"Go build ID: \"" in daten or b"runtime.gopanic" in daten:
        aus.append("Go")
    if b"/rustc/" in daten or b"rust_panic" in daten:
        aus.append("Rust")
    if b"Embarcadero" in daten or b"Borland" in daten[:4 * 1024 * 1024]:
        aus.append("Delphi")
    if b"AU3!EA06" in daten or b">>>AUTOIT SCRIPT<<<" in daten:
        aus.append("AutoIt-Skript")
    if "msvbvm60.dll" in dlls:
        aus.append("Visual Basic 6")
    if b"electron.asar" in daten or b"ELECTRON_RUN_AS_NODE" in daten:
        aus.append("Electron (Webseite als Programm)")
    if {"upx0", "upx1"} & namen or b"UPX!" in daten[:4096]:
        aus.append("UPX-gepackt")
    if b"Inno Setup Setup Data" in daten or b"InnoSetupLdrWindow" in daten:
        aus.append("Installer (Inno Setup)")
    elif b"NullsoftInst" in daten or b"Nullsoft Install System" in daten:
        aus.append("Installer (NSIS)")
    elif ".wixburn" in namen:
        aus.append("Installer (WiX)")
    elif b"InstallShield" in daten[:8 * 1024 * 1024]:
        aus.append("Installer (InstallShield)")
    elif b"7z\xbc\xaf\x27\x1c" in daten[-MAX_KOPF:] and b"7-Zip" in daten:
        aus.append("selbstentpackendes 7-Zip-Archiv")
    elif b"Rar!\x1a\x07" in ende or b"WinRAR SFX" in daten:
        aus.append("selbstentpackendes RAR-Archiv")
    elif b"SquirrelSetup" in daten or b"Squirrel.Windows" in daten:
        aus.append("Installer (Squirrel)")
    return aus


# ======================================================================================= PyInstaller-Inhalt
_TYP = {"s": "Skript", "m": "Modul", "M": "Paket", "b": "Bibliothek", "z": "Python-Archiv", "Z": "Zip",
        "x": "Daten", "d": "Abhaengigkeit", "o": "Option", "n": "Verknuepfung", "l": "Startbild"}


def pyinstaller_inhalt(lesen, groesse: int) -> dict | None:
    """Inhaltsverzeichnis eines PyInstaller-Programms. `lesen(pos, n)` liefert Bytes aus der Datei.
    Hauptskripte werden entpackt (zlib) und nur nach Texten durchsucht - nie geladen oder ausgefuehrt."""
    n_ende = min(groesse, MAX_ENDE)
    ende = lesen(groesse - n_ende, n_ende)
    i = ende.rfind(_MEI)
    if i < 0 or i + 24 > len(ende):
        return None
    try:
        _, paket_len, toc_pos, toc_len, pyver = struct.unpack_from("!8sIIII", ende, i)
    except struct.error:
        return None
    cookie_pos = groesse - n_ende + i
    neu = i + 88 <= len(ende) and b"python" in ende[i + 24:i + 88].lower()
    start = cookie_pos + (88 if neu else 24) - paket_len
    if start < 0 or toc_len <= 0 or toc_len > 16 * 1024 * 1024:
        return None
    toc = lesen(start + toc_pos, toc_len)
    eintraege = []
    p = 0
    while p + 18 <= len(toc) and len(eintraege) < 20_000:
        e_len, d_pos, d_len, u_len, gepackt, typ = struct.unpack_from("!IIIIBc", toc, p)
        if e_len < 18:
            break
        name = toc[p + 18:p + e_len].rstrip(b"\0").decode("utf-8", errors="replace")
        eintraege.append({"name": name, "typ": typ.decode("latin-1"), "pos": start + d_pos, "len": d_len,
                          "gepackt": bool(gepackt), "ulen": u_len})
        p += e_len
    if not eintraege:
        return None
    skripte = [e for e in eintraege if e["typ"] == "s" and not e["name"].startswith(("pyiboot", "pyi_rth_", "pyimod"))]
    skript_texte: list[str] = []
    for e in skripte[:6]:
        roh = lesen(e["pos"], min(e["len"], MAX_SKRIPT))
        if e["gepackt"]:
            try:
                roh = zlib.decompressobj().decompress(roh, MAX_SKRIPT)
            except zlib.error:
                roh = b""
        skript_texte += texte(roh, max_anzahl=50_000)
    zaehler = Counter(e["typ"] for e in eintraege)
    py = f"{pyver // 100}.{pyver % 100}" if pyver >= 100 else (f"{pyver // 10}.{pyver % 10}" if pyver else "")
    return {"python": py, "skripte": [e["name"] for e in skripte],
            "anzahl": {(_TYP.get(t, t)): n for t, n in zaehler.most_common()},
            "bibliotheken": sorted(e["name"] for e in eintraege if e["typ"] == "b")[:60],
            "daten": sorted(e["name"] for e in eintraege if e["typ"] == "x")[:40],
            "skript_texte": skript_texte}


# ================================================================================================ Faehigkeiten
# (Schluessel, Beschreibung, Belege). Ein Beleg ist ein Funktions-/Klassenname (Import-Tabelle oder Text im
# Programm) - "+" verbindet Namen, die ZUSAMMEN vorkommen muessen. Formuliert als "kann", nicht "tut".
FAEHIGKEITEN: list[tuple[str, str, tuple[str, ...]]] = [
    ("laden", "l\u00e4dt Dateien aus dem Internet herunter",
     ("URLDownloadToFileA", "URLDownloadToFileW", "URLDownloadToCacheFileA", "URLDownloadToCacheFileW",
      "InternetReadFile", "WinHttpReadData", "DownloadFile", "DownloadString", "DownloadData", "DownloadFileAsync",
      "GetByteArrayAsync", "py:urlretrieve")),
    ("netz", "baut eigene Internet-/Netzwerkverbindungen auf",
     ("WSAStartup+connect", "InternetOpenA", "InternetOpenW", "WinHttpOpen", "HttpClient", "WebClient",
      "TcpClient", "HttpWebRequest", "py:urlopen", "py:requests+post", "py:socket+connect")),
    ("starten", "startet andere Programme oder Befehle",
     ("CreateProcessA", "CreateProcessW", "ShellExecuteA", "ShellExecuteW", "ShellExecuteExA", "ShellExecuteExW",
      "WinExec", "ProcessStartInfo", "py:Popen", "py:subprocess")),
    ("einschleusen", "kann eigenen Code in andere laufende Programme einschleusen",
     ("WriteProcessMemory+CreateRemoteThread", "WriteProcessMemory+CreateRemoteThreadEx",
      "WriteProcessMemory+NtCreateThreadEx", "WriteProcessMemory+QueueUserAPC", "WriteProcessMemory+SetThreadContext",
      "WriteProcessMemory+RtlCreateUserThread", "NtWriteVirtualMemory+NtCreateThreadEx")),
    ("tastatur", "kann abfragen, welche Tasten gedr\u00fcckt werden (Baustein eines Keyloggers \u2013 aber auch "
                 "von Spielen und Tastenk\u00fcrzel-Programmen)",
     ("GetAsyncKeyState", "SetWindowsHookExA", "SetWindowsHookExW", "py:pynput", "py:on_press")),
    ("bildschirm", "kann Bildschirmfotos machen",
     ("BitBlt+GetDesktopWindow", "CopyFromScreen", "py:ImageGrab", "py:mss+grab", "py:pyautogui+screenshot")),
    ("zwischenablage", "liest die Zwischenablage",
     ("GetClipboardData", "py:pyperclip", "py:win32clipboard", "Clipboard+GetText")),
    ("entschluesseln", "kann von Windows gesch\u00fctzte Daten entschl\u00fcsseln \u2013 so liest man gespeicherte "
                       "Browser-Passw\u00f6rter aus",
     ("CryptUnprotectData", "ProtectedData+Unprotect", "py:win32crypt")),
    ("dienst", "kann einen Windows-Dienst anlegen (l\u00e4uft dann bei jedem Start im Hintergrund)",
     ("CreateServiceA", "CreateServiceW")),
    ("debugrecht", "fordert das Debug-Recht an (darf dann in fremde Programme hineinschauen)", ("SeDebugPrivilege",)),
    ("geraete", "kann Mikrofon oder Kamera ansprechen",
     ("waveInOpen", "capCreateCaptureWindowA", "capCreateCaptureWindowW", "py:VideoCapture", "py:pyaudio", "py:sounddevice")),
    ("versteckt", "versteckt sein eigenes Fenster", ("GetConsoleWindow+ShowWindow",)),
    ("herunterfahren", "kann den PC herunterfahren oder neu starten",
     ("ExitWindowsEx", "InitiateSystemShutdownA", "InitiateSystemShutdownW", "InitiateSystemShutdownExW")),
    ("python_versteckt", "f\u00fchrt versteckten (verschl\u00fcsselten) Python-Code aus",
     ("py:exec+b64decode", "py:exec+decompress", "py:marshal+exec")),
]

# Texte (Teilstuecke, klein geschrieben) -> (Schluessel, Beschreibung). Der gefundene Text ist der Beleg.
TEXT_MUSTER: list[tuple[str, re.Pattern, str]] = [
    ("autostart", re.compile(r"software\\+microsoft\\+windows\\+currentversion\\+run(once)?\b", re.I),
     "kann sich in den Autostart eintragen"),
    ("aufgabe", re.compile(r"schtasks(\.exe)?\s+/create", re.I), "legt geplante Aufgaben an (startet sich so immer wieder)"),
    ("schattenkopien", re.compile(r"vssadmin(\.exe)?\s+delete\s+shadows|shadowcopy\s+delete|"
                                  r"bcdedit.{0,40}recoveryenabled\s+no|wbadmin\s+delete", re.I),
     "l\u00f6scht Windows-Sicherungskopien (typisch f\u00fcr Erpresser-Software)"),
    ("defender_aus", re.compile(r"set-mppreference.{0,60}disable|disablerealtimemonitoring|"
                                r"add-mppreference.{0,40}exclusion", re.I),
     "versucht Windows Defender abzuschalten oder sich davon auszunehmen"),
    ("uac", re.compile(r"ms-settings\\+shell\\+open\\+command|fodhelper\.exe|computerdefaults\.exe|"
                       r"mscfile\\+shell\\+open\\+command", re.I),
     "umgeht die Windows-Nachfrage nach Admin-Rechten (UAC-Trick)"),
    ("selbstloeschen", re.compile(r"ping\s+(-n\s+\d+\s+)?(127\.0\.0\.1|localhost).{0,60}\bdel\b|"
                                  r"timeout\s+/t\s+\d+.{0,40}\bdel\b", re.I),
     "l\u00f6scht sich nach dem Start selbst (verwischt Spuren)"),
    ("analyse_erkennung", re.compile(r"\b(vboxservice|vboxtray|vmtoolsd|sbiedll\.dll|wireshark|processhacker|"
                                     r"x64dbg|ollydbg|ida64|procmon)\b", re.I),
     "pr\u00fcft, ob es gerade untersucht wird (sucht nach Analyse-Werkzeugen und virtuellen Maschinen)"),
    ("mining", re.compile(r"stratum\+(tcp|ssl)://|\bxmrig\b|--donate-level|cryptonight|nicehash", re.I),
     "enth\u00e4lt Einstellungen f\u00fcr Krypto-Mining (rechnet heimlich mit deinem PC)"),
    ("erpressung", re.compile(r"your (important )?files (have been|are) encrypted|decrypt(ion)? (tool|key).{0,60}"
                              r"(bitcoin|btc|monero)|ihre dateien wurden verschl", re.I),
     "enth\u00e4lt einen Erpresser-Text (Dateien verschl\u00fcsselt, Zahlung gefordert)"),
    ("tor", re.compile(r"\b[a-z2-7]{56}\.onion\b", re.I), "enth\u00e4lt eine Adresse im Tor-Netz (.onion)"),
    ("tasten_protokoll", re.compile(r"\[(enter|backspace|tab|caps ?lock|shift|ctrl|esc)\].{0,40}\[(enter|backspace|tab|caps ?lock|shift|ctrl|esc)\]", re.I),
     "schreibt Tasten wie [ENTER]/[BACKSPACE] mit \u2013 so sehen Keylogger-Protokolle aus"),
]

_URL = re.compile(r"\bhttps?://[^\s\"'<>\\^`{|}();]{4,200}", re.I)
_IP = re.compile(r"(?<![\d.])((?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3})(?::\d{2,5})?(?![\d.])")
# Diese Adressen stehen in fast jedem Programm (Zertifikate, Schemas) und sagen nichts.
_HARMLOSE_HOSTS = re.compile(r"^([\w-]+\.)*(localhost|opengis\.net|openxmlformats\.org|w3\.org|microsoft\.com|digicert\.com|verisign\.com|symantec\.com|"
                             r"globalsign\.(com|net)|sectigo\.com|usertrust\.com|comodoca\.com|thawte\.com|"
                             r"entrust\.net|godaddy\.com|letsencrypt\.org|python\.org|openssl\.org|"
                             r"schemas\.(microsoft|openxmlformats)\.(com|org)|crl\.|ocsp\.|apache\.org|"
                             r"xmlsoap\.org|adobe\.com|mozilla\.org|gnu\.org|purl\.org|ietf\.org|unicode\.org|"
                             r"github\.com/python|pyinstaller\.org|json-schema\.org)", re.I)
_VERSAND_MUSTER = [
    (re.compile(r"discord(app)?\.com/api/webhooks/\d+/[\w-]+", re.I), "Discord-Webhook"),
    (re.compile(r"api\.telegram\.org/bot[\w:-]+", re.I), "Telegram-Bot"),
    (re.compile(r"\b(pastebin\.com|transfer\.sh|anonfiles\.com|gofile\.io|file\.io|webhook\.site|ngrok\.(io|app))"
                r"[^\s\"']*", re.I), "Upload-/Tunnel-Dienst"),
]
_DATEN_MUSTER = [
    (re.compile(r"local storage[\\/]+leveldb", re.I), "Discord-/Browser-Anmeldedaten (Local Storage)"),
    (re.compile(r"\b(login data|web data)\b", re.I), "gespeicherte Browser-Passw\u00f6rter"),
    (re.compile(r"\bcookies\b.{0,30}(network|default)|(network|default)[\\/]+cookies", re.I), "Browser-Cookies"),
    (re.compile(r"\blocal state\b", re.I), "den Browser-Schl\u00fcssel (Local State)"),
    (re.compile(r"wallet\.dat|exodus[\\/]|electrum[\\/]|metamask|nkbihfbeogaeaoehlefnkodbefgpgknn|"
                r"atomic[\\/]+local storage", re.I), "Krypto-Wallets"),
    (re.compile(r"telegram desktop[\\/]+tdata", re.I), "die Telegram-Sitzung"),
    (re.compile(r"steam[\\/]+config[\\/]+loginusers|\bssfn\d", re.I), "die Steam-Anmeldung"),
    (re.compile(r"filezilla[\\/]+(recentservers|sitemanager)\.xml", re.I), "FileZilla-Zug\u00e4nge"),
]
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,60}")


def _namen_aus_texten(liste: list[str], grenze: int = 600_000) -> set[str]:
    aus: set[str] = set()
    for t in liste:
        aus.update(_NAME.findall(t))
        if len(aus) > grenze:
            break
    return aus


def faehigkeiten(namen: set[str], py_namen: set[str] = frozenset()) -> list[dict]:
    """Welche Faehigkeiten belegen diese Funktions-/Klassennamen? -> [{schluessel, text, belege}].
    Belege mit 'py:' gelten nur fuer Namen aus eingepacktem Python-Code (`py_namen`)."""
    aus = []
    for schluessel, text, belege in FAEHIGKEITEN:
        treffer = [b.removeprefix("py:") for b in belege
                   if all(t in (py_namen if b.startswith("py:") else namen) for t in b.removeprefix("py:").split("+"))]
        if treffer:
            aus.append({"schluessel": schluessel, "text": text, "belege": [t.replace("+", " + ") for t in treffer[:3]]})
    return aus


def _kurz(s: str, n: int = 70) -> str:
    return s if len(s) <= n else s[:n - 1] + "\u2026"


def adressen(liste: list[str]) -> dict:
    """Internet-Adressen, nackte IPs, Versand-Ziele und Datenquellen (Passwort-Speicher) in den Texten."""
    urls: list[str] = []
    ips: list[str] = []
    versand: list[tuple[str, str]] = []
    daten: dict[str, str] = {}
    gesehen: set[str] = set()
    for t in liste:
        for m, art in _VERSAND_MUSTER:
            for v in m.findall(t) and [x.group() for x in m.finditer(t)] or []:
                if v.lower() not in gesehen:
                    gesehen.add(v.lower())
                    versand.append((art, v))
        for m, art in _DATEN_MUSTER:
            if art not in daten:
                x = m.search(t)
                if x:
                    daten[art] = _kurz(t.strip(), 90)
        if len(urls) < 200:
            for u in _URL.findall(t):
                host = re.sub(r"^https?://", "", u, flags=re.I)
                if _HARMLOSE_HOSTS.match(host) or u.lower() in gesehen:
                    continue
                gesehen.add(u.lower())
                urls.append(u.rstrip(".,;)"))
        if len(ips) < 50:
            for m in _IP.finditer(t):
                ip = m.group(1)
                if ip.startswith(("0.", "127.", "255.", "10.", "192.168.")) or ip.count(".") != 3:
                    continue
                im_kontext = re.match(r":\d{2,5}\b", t[m.end(1):]) or t[max(0, m.start() - 8):m.start()].endswith(
                    ("://", "@"))
                teile = ip.split(".")
                if not im_kontext and (int(teile[0]) < 5 or teile[-1] == "0" or any(len(x) > 1 and x[0] == "0"
                                                                                    for x in teile)):
                    continue   # Versionsnummern wie 1.179.0.0 oder 2.33.66.07 sind keine Adressen
                if not im_kontext and re.search(r"[a-z]", t, re.I):
                    continue   # Versionsnummern wie 'Version 1.2.3.4' in Fliesstext
                if ip not in ips:
                    ips.append(ip)
    return {"urls": urls[:MAX_ADRESSEN], "ips": ips[:MAX_ADRESSEN], "versand": versand[:MAX_ADRESSEN],
            "daten": daten}


def text_treffer(liste: list[str]) -> list[dict]:
    aus = []
    for schluessel, muster, text in TEXT_MUSTER:
        for t in liste:
            m = muster.search(t)
            if m:
                aus.append({"schluessel": schluessel, "text": text, "belege": [_kurz(m.group(0), 80)]})
                break
    return aus


# ================================================================================================ Gesamt
def analysieren(pfad: str | Path) -> dict:
    """Zerlegt eine Datei (nur lesen). Ergebnis ist ein dict - auch fuer Nicht-Programme (dann pe=None)."""
    p = Path(pfad)
    groesse = p.stat().st_size
    with p.open("rb") as f:
        daten = f.read(MAX_KOPF)

        def lesen(pos: int, n: int) -> bytes:
            if pos < 0 or n <= 0:
                return b""
            f.seek(pos)
            return f.read(n)

        n_ende = min(groesse, MAX_ENDE)
        ende = lesen(groesse - n_ende, n_ende)
        pe = pe_lesen(daten)
        py = pyinstaller_inhalt(lesen, groesse) if (pe and _MEI in ende) else None
    a: dict = {"pfad": str(p), "name": p.name, "groesse": groesse, "pe": bool(pe and pe.get("pe")),
               "programm": pe is not None}
    if pe is None:
        return a
    a["bits"], a["cpu"] = _MASCHINE.get(pe.get("maschine", 0), ("", ""))
    a["art"] = "Bibliothek (.dll)" if pe.get("dll") else "Programm"
    a["oberflaeche"] = _OBERFLAECHE.get(pe.get("oberflaeche", 0), "")
    t = bauzeit(pe.get("zeit", 0))
    a["gebaut"] = t.strftime("%d.%m.%Y") if t else ""
    sig_pos, sig_len = _verzeichnis(pe, 4)
    a["signatur_block"] = bool(sig_pos and sig_len and sig_pos + sig_len <= groesse)
    a["angaben"] = versions_angaben(daten, pe) if pe.get("pe") else {}
    a["gebaut_mit"] = gebaut_mit(daten, ende, pe) if pe.get("pe") else []
    abschnitte = []
    ende_bild = 0
    for s in pe.get("abschnitte", []):
        roh = daten[s["rohpos"]:s["rohpos"] + min(s["rohgroesse"], 4 * 1024 * 1024)]
        abschnitte.append({"name": s["name"] or "?", "groesse": s["rohgroesse"], "entropie": round(entropie(roh), 2),
                           "ausfuehrbar": bool(s["merkmale"] & 0x20000000)})
        ende_bild = max(ende_bild, s["rohpos"] + s["rohgroesse"])
    a["abschnitte"] = abschnitte
    anhang = groesse - ende_bild - (sig_len if a["signatur_block"] and sig_pos >= ende_bild else 0)
    a["anhang"] = anhang if ende_bild and anhang > 4096 else 0
    a["importe"] = {dll: fn[:400] for dll, fn in list(pe.get("importe", {}).items())[:120]}
    alle_texte = texte(daten)
    if py:
        alle_texte += py["skript_texte"]
        a["pyinstaller"] = {k: v for k, v in py.items() if k != "skript_texte"}
    namen = {f for fn in pe.get("importe", {}).values() for f in fn} | _namen_aus_texten(alle_texte)
    py_namen = _namen_aus_texten(py["skript_texte"]) if py else set()
    a["faehigkeiten"] = faehigkeiten(namen, py_namen) + text_treffer(alle_texte)
    a["adressen"] = adressen(alle_texte)
    a["gepackt"] = [s["name"] for s in abschnitte if s["entropie"] >= 7.2 and s["groesse"] >= 16 * 1024
                    and s["name"].lower() not in (".rsrc", ".reloc")]
    a["einschaetzung"] = einschaetzen(a)
    return a


def _ist_nova(a: dict) -> str:
    """Novas eigener Starter/Programm? Nur wenn Produktname UND offizielle Update-Adresse zusammenpassen."""
    ang = a.get("angaben") or {}
    urls = " ".join((a.get("adressen") or {}).get("urls", [])).lower()
    if "selbst-lernende ki" in (ang.get("ProductName", "") + ang.get("FileDescription", "")).lower() \
            and "github.com/germanclaude/selbst-lernende-ki" in urls:
        return ("Novas eigenes Programm: Produktname \u201eNova \u2013 Selbst-lernende KI\u201c und die Update-Adresse "
                "github.com/GermanClaude/Selbst-lernende-KI passen zusammen. Es l\u00e4dt Nova-Updates und startet Nova.")
    return ""


def _hat(a: dict, *schluessel: str) -> bool:
    da = {f["schluessel"] for f in a.get("faehigkeiten", [])}
    return any(s in da for s in schluessel)


def _beleg(a: dict, schluessel: str) -> str:
    for f in a.get("faehigkeiten", []):
        if f["schluessel"] == schluessel:
            return ", ".join(f["belege"])
    return ""


def einschaetzen(a: dict) -> list[dict]:
    """Was koennte das sein? -> [{art, text, stark}] - stark=True heisst: das sieht nach Schadsoftware aus."""
    aus: list[dict] = []
    adr = a.get("adressen") or {}
    versand = adr.get("versand") or []
    quellen = list((adr.get("daten") or {}).keys())
    weg = bool(versand) or _hat(a, "netz", "laden")
    if (_hat(a, "entschluesseln") or quellen) and weg and (quellen or versand):
        was = ", ".join(quellen[:3]) or "gespeicherte Passw\u00f6rter"
        ziel = f" an {versand[0][0]} ({_kurz(versand[0][1], 50)})" if versand else " \u00fcbers Internet"
        aus.append({"art": "Infostealer", "stark": True,
                    "text": f"Infostealer: Es enth\u00e4lt Zugriffe auf {was} und kann Daten{ziel} verschicken. "
                            "Genau so arbeiten Programme, die Passw\u00f6rter, Discord-Konten oder Wallets stehlen."})
    if _hat(a, "schattenkopien", "erpressung"):
        aus.append({"art": "Erpresser-Software", "stark": True,
                    "text": "Erpresser-Software (Ransomware): " + "; ".join(
                        f["text"] for f in a["faehigkeiten"] if f["schluessel"] in ("schattenkopien", "erpressung"))
                    + ". So etwas verschl\u00fcsselt deine Dateien und verlangt L\u00f6segeld."})
    if _hat(a, "mining"):
        aus.append({"art": "Krypto-Miner", "stark": True,
                    "text": f"Krypto-Miner: enth\u00e4lt Mining-Einstellungen ({_beleg(a, 'mining')}). Rechnet heimlich "
                            "mit deinem Prozessor/Grafikkarte \u2013 der PC wird langsam und laut."})
    nova = _ist_nova(a)
    if nova:
        aus.append({"art": "Nova", "stark": False, "text": nova})
    if _hat(a, "netz") and _hat(a, "starten") and _hat(a, "bildschirm", "tastatur", "geraete") \
            and not a.get("signatur_block"):
        teile = [t for k, t in (("bildschirm", "Bildschirm"), ("tastatur", "Tastatur"), ("geraete", "Mikrofon/Kamera"))
                 if _hat(a, k)]
        aus.append({"art": "Fernsteuerung", "stark": True,
                    "text": "Fernsteuerung (RAT) m\u00f6glich: Netzwerk, Programme starten und Zugriff auf "
                            + "/".join(teile) + " in einem Programm. Fernwartungs-Programme (TeamViewer & Co.) "
                            "k\u00f6nnen das auch \u2013 die sind aber digital signiert."})
    if _hat(a, "einschleusen"):
        aus.append({"art": "Injector", "stark": False,
                    "text": f"Injector: kann Code in andere Programme einschleusen ({_beleg(a, 'einschleusen')}). "
                            "Das machen Cheats und Mod-Lader, aber auch Trojaner, die sich in harmlosen "
                            "Programmen verstecken."})
    if _hat(a, "laden") and _hat(a, "starten") and a.get("groesse", 0) < 3 * 1024 * 1024 and not nova \
            and not a.get("signatur_block") and not any(g.startswith("Installer") for g in a.get("gebaut_mit", [])):
        aus.append({"art": "Downloader", "stark": False,
                    "text": "Downloader m\u00f6glich: klein, nicht signiert, l\u00e4dt etwas aus dem Internet "
                            f"({_beleg(a, 'laden')}) und startet Programme. So kommen Trojaner oft "
                            "\u201eauf Raten\u201c auf den PC."})
    if _hat(a, "tastatur") and (versand or _hat(a, "tasten_protokoll")) and not a.get("signatur_block") \
            and not any(x["art"] == "Fernsteuerung" for x in aus):
        aus.append({"art": "Keylogger", "stark": True,
                    "text": f"Keylogger: fragt Tasten ab ({_beleg(a, 'tastatur')}) und "
                            + ("schickt Daten an " + versand[0][0] if versand else "schreibt ein Tasten-Protokoll")
                            + " \u2013 so werden Passw\u00f6rter beim Tippen mitgeschnitten."})
    if _hat(a, "defender_aus", "uac", "analyse_erkennung", "selbstloeschen"):
        tricks = [f["text"] for f in a["faehigkeiten"]
                  if f["schluessel"] in ("defender_aus", "uac", "analyse_erkennung", "selbstloeschen")]
        aus.append({"art": "Tarn-Tricks", "stark": True,
                    "text": "Tarn-Tricks, die normale Programme nicht brauchen: " + "; ".join(tricks) + "."})
    installer = [g for g in a.get("gebaut_mit", []) if g.startswith(("Installer", "selbstentpackend"))]
    if installer and not any(x["stark"] for x in aus):
        aus.append({"art": "Installationsprogramm", "stark": False,
                    "text": f"Installationsprogramm ({installer[0]}): packt beim Start andere Dateien aus und "
                            "installiert sie. Meist harmlos, wenn du es selbst von der Seite des Herstellers "
                            "geladen hast."})
    return aus


# ================================================================================================ Texte
def _was_es_ist(a: dict) -> str:
    teile = [x for x in (a.get("bits"), "Windows-" + ("Bibliothek" if "Bibliothek" in a.get("art", "") else
                                                       "Programm")) if x]
    s = " ".join(teile)
    if a.get("oberflaeche"):
        s += f" ({a['oberflaeche']})"
    s += f", {groesse_text(a.get('groesse', 0))}"
    if a.get("gebaut"):
        s += f", gebaut am {a['gebaut']}"
    if a.get("gebaut_mit"):
        s += ", gebaut mit " + ", ".join(a["gebaut_mit"])
    s += ", mit eingebauter digitaler Signatur" if a.get("signatur_block") else ", ohne eingebaute digitale Signatur"
    return s


def kurzbefund(a: dict) -> list[str]:
    """Wenige Saetze mit Belegen fuer eine Fund-Karte des Virenscanners."""
    if not a.get("programm"):
        return []
    zeilen = [f"Was drinsteckt: {_was_es_ist(a)}."]
    ang = a.get("angaben") or {}
    eigen = ang.get("OriginalFilename") or ang.get("InternalName")
    wer = " \u00b7 ".join(x for x in (ang.get("ProductName"), ang.get("CompanyName")) if x)
    if eigen and eigen.lower() != a.get("name", "").lower():
        zeilen.append(f"Eigentlicher Name laut Datei: \u201e{eigen}\u201c" + (f" ({wer})" if wer else "") + ".")
    elif wer:
        zeilen.append(f"Angaben in der Datei: {wer}.")
    elif a.get("pe"):
        zeilen.append("Die Datei nennt weder Hersteller noch Produkt (die meisten echten Programme tun das).")
    if a.get("gepackt"):
        zeilen.append("Verschl\u00fcsselt/gepackt: Abschnitt " + ", ".join(a["gepackt"][:3])
                      + " sieht wie Zufall aus \u2013 der eigentliche Code ist versteckt.")
    f = a.get("faehigkeiten") or []
    if f:
        zeilen.append("Was es kann: " + "; ".join(f"{x['text']} (Beleg: {x['belege'][0]})" for x in f[:5]) + ".")
    adr = a.get("adressen") or {}
    ziele = [f"{art}: {_kurz(v, 60)}" for art, v in adr.get("versand", [])[:2]]
    ziele += [_kurz(u, 60) for u in adr.get("urls", [])[:3]] + adr.get("ips", [])[:2]
    if ziele:
        zeilen.append("Enthaltene Adressen: " + ", ".join(ziele) + ".")
    if adr.get("daten"):
        zeilen.append("Greift auf " + ", ".join(list(adr["daten"])[:4]) + " zu.")
    for e in a.get("einschaetzung") or []:
        zeilen.append(f"Was es sein k\u00f6nnte: {e['text']}")
    if not a.get("einschaetzung"):
        zeilen.append("Was es sein k\u00f6nnte: Keine typischen Schadsoftware-Bausteine gefunden. Das beweist keine "
                      "Harmlosigkeit (Code kann verschl\u00fcsselt sein) \u2013 Windows Defender pr\u00fcft gegen.")
    return zeilen


def bericht(a: dict) -> dict:
    """Ausfuehrliche Zerlegung fuer die Anzeige ("Zerlegen"): Abschnitte mit Ueberschrift und Zeilen."""
    teile: list[dict] = []
    if not a.get("programm"):
        return {"titel": a.get("name", ""), "teile": [{"titel": "Kein Programm",
                "zeilen": ["Die Datei beginnt nicht mit dem Kopf eines Windows-Programms (\u201eMZ\u201c) \u2013 "
                           "sie l\u00e4sst sich nicht direkt starten."]}]}
    teile.append({"titel": "\u00dcberblick", "zeilen": [_was_es_ist(a) + "."]
                  + [f"{k}: {v}" for k, v in (a.get("angaben") or {}).items()]})
    if a.get("einschaetzung"):
        teile.append({"titel": "Was es sein k\u00f6nnte", "zeilen": [e["text"] for e in a["einschaetzung"]]})
    f = a.get("faehigkeiten") or []
    teile.append({"titel": "Was es kann", "zeilen": [f"{x['text']} \u2013 Beleg: {', '.join(x['belege'])}" for x in f]
                  or ["Keine auff\u00e4lligen F\u00e4higkeiten erkannt."]})
    adr = a.get("adressen") or {}
    z = [f"{art}: {v}" for art, v in adr.get("versand", [])] + adr.get("urls", []) + adr.get("ips", [])
    z += [f"Zugriff auf {k}: \u201e{v}\u201c" for k, v in (adr.get("daten") or {}).items()]
    if z:
        teile.append({"titel": "Adressen und Datenquellen", "zeilen": z})
    py = a.get("pyinstaller")
    if py:
        zeilen = [f"Python {py.get('python') or '?'} \u2013 Hauptskript(e): " + (", ".join(py["skripte"]) or "?"),
                  "Inhalt: " + ", ".join(f"{n} \u00d7 {t}" for t, n in py.get("anzahl", {}).items())]
        if py.get("bibliotheken"):
            zeilen.append("Bibliotheken: " + ", ".join(py["bibliotheken"][:25]))
        if py.get("daten"):
            zeilen.append("Daten: " + ", ".join(py["daten"][:20]))
        teile.append({"titel": "Eingepackt (PyInstaller)", "zeilen": zeilen})
    if a.get("abschnitte"):
        teile.append({"titel": "Aufbau (Abschnitte)", "zeilen": [
            f"{s['name']}: {groesse_text(s['groesse'])}, Zufaelligkeit {s['entropie']:.1f}/8".replace("Zufaelligkeit",
                                                                                                    "Zuf\u00e4lligkeit")
            + (" \u2013 ausf\u00fchrbarer Code" if s["ausfuehrbar"] else "")
            + (" \u2013 gepackt/verschl\u00fcsselt?" if s["name"] in a.get("gepackt", []) else "")
            for s in a["abschnitte"][:24]]
            + ([f"Angeh\u00e4ngte Daten hinter dem Programm: {groesse_text(a['anhang'])} (typisch f\u00fcr Installer und "
                "gepackte Programme)"] if a.get("anhang") else [])})
    imp = a.get("importe") or {}
    if imp:
        teile.append({"titel": f"Genutzte Windows-Bibliotheken ({len(imp)})", "zeilen": [
            f"{dll}: " + ", ".join(fn[:14]) + (f" \u2026 (+{len(fn) - 14})" if len(fn) > 14 else "")
            for dll, fn in list(imp.items())[:40]]})
    return {"titel": a.get("name", ""), "teile": teile}
