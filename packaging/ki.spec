# -*- mode: python ; coding: utf-8 -*-
#
# PyInstaller-Spezifikation fuer die Selbst-lernende-KI.
# Baut zwei Programme aus demselben Code:
#   KI.exe      - im Terminal (Konsolenfenster)
#   KI-App.exe  - als App in einem eigenen Programmfenster (ohne Konsole)
#
# Seit 1.171 (Owner-Wunsch: schneller Start) als ORDNER-Installation statt Einzeldatei: beide Programme
# teilen sich dist/Nova-Programm/ (KI.exe, KI-App.exe, _internal/). Das Einzeldatei-Format packte sich bei
# JEDEM Start ~330 MB aus (~6 s). Ausgeliefert wird der Ordner als Nova-Programm.zip; gestartet wird er
# ueber den kleinen Starter (packaging/starter.spec, assistant/starter.py, assistant/ordnerinstallation.py).
#
# Bauen (im Projektordner, venv aktiv, 'pip install pyinstaller'):
#     pyinstaller packaging/ki.spec
#     pyinstaller packaging/starter.spec --distpath dist/starter --workpath build/starter
#     python packaging/programm_packen.py
# Ergebnis: dist/Nova-Programm.zip und dist/KI-App.exe + dist/KI.exe (die Starter)

import sys
from pathlib import Path

block_cipher = None

# Projektordner = Ordner ueber dieser .spec-Datei. (Pfade in Analysis() wuerden
# sonst relativ zu packaging/ aufgeloest -> "run_ki.py not found".)
project_root = Path(SPECPATH).resolve().parent  # SPECPATH setzt PyInstaller

# Beispiel-Konfiguration mit ins Paket legen, damit die .exe beim ersten Start
# etwas zum Kopieren hat.
added_files = [
    (str(project_root / "config" / "settings.example.toml"), "config"),
    (str(project_root / "config" / "persona.md"), "config"),
    (str(project_root / "config" / "werte.md"), "config"),
    (str(project_root / ".env.example"), "."),
    (str(project_root / "assistant" / "app" / "static"), "assistant/app/static"),  # App-Oberflaeche
    (str(project_root / "assistant" / "umlaute.json"), "assistant"),  # schoene Texte in der App
    (str(project_root / "assistant" / "spiel" / "profile"), "assistant/spiel/profile"),  # Spielwissen (.md)
    (str(project_root / "CHANGELOG.md"), "."),  # fuer /versionen in der .exe
    (str(project_root / "NUTZUNGSBEDINGUNGEN.md"), "."),  # fuer /rechtliches
    (str(project_root / "LIZENZVERTRAG.md"), "."),  # fuer /lizenz und /rechtliches
    (str(project_root / "DATENSCHUTZ.md"), "."),  # fuer /datenschutz und /rechtliches
    (str(project_root / "WIDERRUF.md"), "."),  # fuer /rechtliches
    (str(project_root / "KI-TRANSPARENZ.md"), "."),  # fuer /rechtliches (EU-AI-Act Art. 50)
    (str(project_root / "DRITTLIZENZEN.md"), "."),  # fuer /rechtliches (Open-Source-Lizenzen)
]

# Live-Mitschrift im Jarvis-Modus (Vosk): die DLL liegt im Paketordner.
extra_binaries = []
try:
    import vosk  # noqa: F401
    from PyInstaller.utils.hooks import collect_dynamic_libs

    extra_binaries += collect_dynamic_libs("vosk")
except Exception:  # noqa: BLE001 - ohne vosk: Jarvis-Modus ohne Live-Mitschrift
    pass

# Live-Sehen (Bildschirm, Texterkennung): nur, wenn die Pakete beim Bauen installiert sind.
# Die Pakete werden erst zur Laufzeit geladen - deshalb hier ausdruecklich. Kein OpenCV.
sehen_imports = []
try:
    from PyInstaller.utils.hooks import collect_submodules

    import numpy  # noqa: F401
    sehen_imports += ["numpy", "mss", "mss.windows"]
    try:
        import dxcam  # noqa: F401
        sehen_imports += collect_submodules("dxcam")
    except Exception:  # noqa: BLE001 - z.B. ARM-PC: dann mss
        pass
    try:
        import comtypes.client  # noqa: F401
        comtypes.client.GetModule("UIAutomationCore.dll")  # UIA-Huelle schon beim Bauen erzeugen
        sehen_imports += ["comtypes", "comtypes.client"] + collect_submodules("comtypes.gen")
    except Exception:  # noqa: BLE001
        pass
    # winrt bringt einen eigenen PyInstaller-Hook mit
    sehen_imports += ["winrt.windows.media.ocr", "winrt.windows.globalization", "winrt.windows.graphics.imaging",
                      "winrt.windows.storage.streams", "winrt.windows.foundation",
                      "winrt.windows.foundation.collections"]
except Exception:  # noqa: BLE001 - ohne numpy: Live-Sehen nur mit Webcam
    sehen_imports = []

# Handy als Kamera (aiortc/WebRTC, PyAV, cryptography, segno): nur, wenn beim Bauen installiert.
handy_imports, handy_binaries = [], []
try:
    from PyInstaller.utils.hooks import collect_dynamic_libs, collect_submodules

    import aiortc  # noqa: F401
    import av  # noqa: F401
    handy_imports += collect_submodules("aiortc") + collect_submodules("av")
    handy_binaries += collect_dynamic_libs("av")
    try:
        import pylibsrtp  # noqa: F401
        handy_binaries += collect_dynamic_libs("pylibsrtp")
        handy_imports += ["pylibsrtp"]
    except Exception:  # noqa: BLE001
        pass
except Exception:  # noqa: BLE001 - ohne aiortc: keine Handy-Kamera in dieser exe
    handy_imports, handy_binaries = [], []
for _modul in ("segno", "cryptography.hazmat.primitives.ciphers.aead"):
    try:
        __import__(_modul)
        handy_imports.append(_modul)
    except Exception:  # noqa: BLE001
        pass
extra_binaries += handy_binaries

# Spracheingabe (F2-Sprechtaste) UND Transkription/Mitschnitt: sounddevice (Mikrofon-Aufnahme),
# SpeechRecognition (Google-Erkennung, der Standard der Sprechtaste) und optional faster-whisper
# (Offline-Erkennung). WICHTIG: jedes Paket in einem EIGENEN try - faellt eins aus, fehlt nur dieser
# Teil und reisst die anderen NICHT mit. (Frueher steckte sounddevice im selben try wie
# 'import faster_whisper'; war faster-whisper beim Bauen nicht da, loeschte das except die schon
# gesammelte sounddevice-Sammlung wieder -> keine Spracheingabe in der .exe. SpeechRecognition fehlte
# ganz, weil es nur in Funktionen importiert wird und PyInstaller es ohne hiddenimport nicht findet.)
trans_imports, trans_binaries, trans_datas = [], [], []
try:
    from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_dynamic_libs, collect_submodules
except Exception:  # noqa: BLE001 - ohne PyInstaller-Hooks geht hier gar nichts
    collect_all = collect_data_files = collect_dynamic_libs = collect_submodules = None

if collect_dynamic_libs is not None:
    # Mikrofon-Aufnahme (fuer F2-Sprechtaste UND Mitschnitt)
    try:
        import sounddevice  # noqa: F401
        trans_binaries += collect_dynamic_libs("sounddevice")
        trans_datas += collect_data_files("sounddevice")
        trans_imports += ["sounddevice", "_sounddevice", "cffi", "_cffi_backend"]
    except Exception:  # noqa: BLE001 - ohne sounddevice: keine Mikrofon-Aufnahme in dieser exe
        pass
    # Google-Spracherkennung (Standard der Sprechtaste) - der Hook bringt ihr flac mit
    try:
        import speech_recognition  # noqa: F401
        _d, _b, _h = collect_all("speech_recognition")
        trans_datas += _d
        trans_binaries += _b
        trans_imports += _h + ["speech_recognition"]
    except Exception:  # noqa: BLE001 - ohne SpeechRecognition: Sprechtaste nur mit faster-whisper
        pass
    # Offline-Erkennung (optional, gross): faster-whisper zieht ctranslate2/tokenizers/onnxruntime/
    # huggingface_hub nach - darum collect_all, jedes Teilpaket einzeln abgesichert.
    try:
        import faster_whisper  # noqa: F401
        for _pkg in ("faster_whisper", "ctranslate2", "tokenizers", "onnxruntime", "av", "huggingface_hub"):
            try:
                _d, _b, _h = collect_all(_pkg)
                trans_datas += _d
                trans_binaries += _b
                trans_imports += _h
            except Exception:  # noqa: BLE001 - ein Teilpaket fehlt/haengt -> ohne es weiter
                pass
    except Exception:  # noqa: BLE001 - ohne faster-whisper: Spracheingabe laeuft ueber Google
        pass
extra_binaries += trans_binaries
added_files += trans_datas

# Hardware (Arduino/ESP32 per USB: pyserial, Bluetooth LE: bleak) - nur, wenn beim Bauen installiert.
hw_imports = []
for _pkg in ("serial", "bleak", "telethon"):
    try:
        from PyInstaller.utils.hooks import collect_all

        __import__(_pkg)
        _d, _b, _h = collect_all(_pkg)
        added_files += _d
        extra_binaries += _b
        hw_imports += _h
    except Exception:  # noqa: BLE001 - fehlt das Paket, fehlt nur diese Geraeteart
        pass
try:  # bleak nutzt unter Windows die WinRT-Pakete
    from PyInstaller.utils.hooks import collect_submodules

    import winrt  # noqa: F401
    hw_imports += collect_submodules("winrt")
except Exception:  # noqa: BLE001
    pass

a = Analysis(
    [str(project_root / "run_ki.py")],
    pathex=[str(project_root)],
    binaries=extra_binaries,
    datas=added_files,
    # Optionale Extras werden nur eingebunden, wenn sie installiert sind.
    # PIL: Bilder verkleinern/pruefen (nur bei Bedarf importiert, deshalb hier ausdruecklich).
    hiddenimports=["anthropic", "openai", "requests", "bs4", "webview", "PIL", "PIL.Image", "PIL.ImageOps",
                   "PIL.ImageGrab", "PIL.ImageDraw",
                   "assistant.spiel.profile.manor_lords",
                   # Themen-Modi mit eigenem Rechenkern: werden erst im Rollen-Prompt zur Laufzeit
                   # importiert (assistant/modi/__init__.py) - darum hier ausdruecklich, sonst fehlen
                   # sie in der .exe ("No module named assistant.modi").
                   "assistant.modi", "assistant.modi.basis", "assistant.modi.belegordnung",
                   "assistant.modi.fristenbuch",
                   "assistant.modi.kassenbuch", "assistant.modi.rechnungsbuch", "assistant.modi.tagesanker",
                   "assistant.modi.zielrechner",
                   "assistant.premium", "assistant.diagnose", "assistant.deinstallieren", "assistant.wachwort",
                   "assistant.zeitplan", "assistant.anruf_gespraech", "assistant.handy_app",
                   # Freie Computerstimme (pyttsx3): der SAPI5-Treiber wird zur Laufzeit per Name geladen,
                   # darum hier ausdruecklich - sonst fehlt die Stimme in der .exe ("pywintypes ...").
                   "pyttsx3", "pyttsx3.drivers", "pyttsx3.drivers.sapi5",
                   "win32com", "win32com.client", "pythoncom", "pywintypes",
                   "tkinter"] + sehen_imports + handy_imports + trans_imports
                  + hw_imports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["cv2"],  # OpenCV nie mitnehmen (dxcam braucht es mit processor_backend="numpy" nicht)
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

icon_file = project_root / "packaging" / "ki.ico"
icon = str(icon_file) if icon_file.exists() else None

# Versionsnummer in die .exe schreiben (Eigenschaften -> Details -> Dateiversion)
sys.path.insert(0, str(project_root / "packaging"))
from versionsinfo import version_info  # noqa: E402

ki_version = version_info(project_root, "KI", "Nova - Selbst-lernende KI (Terminal)")
app_version = version_info(project_root, "KI-App", "Nova - Selbst-lernende KI (App)")

# Ordner-Format: die exe enthaelt nur Startcode + Python-Module; Bibliotheken und Daten liegen daneben in
# _internal/ (einmal entpackt, kein Auspacken bei jedem Start). Ohne UPX: unkomprimierte DLLs laden schneller
# und Virenscanner stoeren sich weniger daran (das Zip komprimiert ohnehin).
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="KI",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,  # Konsolenfenster (die KI redet dort mit dir)
    disable_windowed_traceback=False,
    icon=icon,
    version=ki_version,
)

app_exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="KI-App",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # eigenes Programmfenster, keine Konsole
    disable_windowed_traceback=False,
    icon=icon,
    version=app_version,
)

programm = COLLECT(
    exe,
    app_exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name="Nova-Programm",
)
