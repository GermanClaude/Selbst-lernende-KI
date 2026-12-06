# Lizenzen Dritter (Open-Source-Komponenten)

> **Entwurf, rechtlich nicht geprüft.** Diese Liste nennt die wichtigsten fremden
> Programmbibliotheken, die Nova mitbenutzt, und ihre Lizenz. Sie ersetzt **keine** Rechtsberatung.
> Die **verbindlichen** Lizenztexte liegen jeweils im Paket selbst (im Quellcode unter
> `.venv/Lib/site-packages/<paket>*/` in den `LICENSE`-Dateien, in der `.exe` im mitgelieferten
> Programmordner). Prüfe die Liste vor einer Veröffentlichung und **aktualisiere sie bei jedem Build**
> (siehe unten „Liste neu erzeugen").

Stand: 2026-12-06.

---

## Worum es geht

**Nova selbst ist nicht quelloffen** – alle Rechte am eigenen Werk liegen beim Herausgeber
(siehe [`LICENSE`](LICENSE), [Nutzungsbedingungen §9](NUTZUNGSBEDINGUNGEN.md) und
[Lizenzvertrag §10](LIZENZVERTRAG.md)). Nova **nutzt** aber freie Open-Source-Bibliotheken. Deren
Lizenzen (meist MIT, BSD, Apache 2.0) erlauben die Mitverwendung – verlangen dafür aber, dass der
**Lizenz- und Urhebervermerk erhalten bleibt**. Dieses Dokument erfüllt diese Hinweispflicht.

Die meisten Lizenzen (MIT/BSD/Apache) verlangen **keine** Offenlegung deines eigenen Codes. Eine
Ausnahme ist das reine **Build-Werkzeug PyInstaller** – dazu unten ein eigener Abschnitt.

---

## 1. Immer enthalten (Kern)

| Paket | Lizenz |
|---|---|
| anthropic (Claude-SDK) | Apache-2.0 |
| openai (SDK, auch für DeepSeek/kompatible) | Apache-2.0 |
| requests | Apache-2.0 |
| beautifulsoup4 | MIT |
| soupsieve | MIT |
| Pillow (PIL) | MIT-CMU (HPND) |
| pywebview (App-Fenster, nur Windows) | BSD-3-Clause |
| pydantic / pydantic-core | MIT |
| httpx / httpcore | BSD-3-Clause |
| anyio | MIT |
| sniffio | MIT OR Apache-2.0 |
| certifi (Wurzelzertifikate) | MPL-2.0 |
| charset-normalizer | MIT |
| idna | BSD-3-Clause |
| urllib3 | MIT |
| h11 | MIT |
| jiter | MIT |
| typing-extensions | PSF-2.0 |
| typing-inspection | MIT |
| annotated-types | MIT |
| pythonnet / clr-loader (für pywebview .NET-Backend) | MIT |
| cffi | MIT |
| pycparser | BSD-3-Clause |
| docstring-parser | MIT |
| bottle (lokaler App-Webserver) | MIT |
| tomli (nur unter Python < 3.11; ab 3.11 Standardbibliothek `tomllib`) | MIT |

---

## 2. Optionale Zusatzfunktionen (nur wenn installiert / mitgebaut)

Diese Pakete sind **nicht** fester Bestandteil – sie kommen nur in die `.exe`, wenn sie beim Bauen
installiert sind, bzw. werden lokal per „einrichten"-Befehl nachinstalliert. Welche genau in einem
bestimmten Build stecken, hängt vom Build-Rechner ab.

> **Hinweis:** Die folgenden Lizenzangaben sind die **üblichen** Lizenzen dieser Projekte. Da die
> Pakete in dieser Arbeitsumgebung nicht installiert sind, wurden sie **nicht** automatisch
> ausgelesen – bitte vor Veröffentlichung aus dem jeweiligen Paket bestätigen. `[PRÜFEN]`

| Funktion | Pakete | übliche Lizenz |
|---|---|---|
| Sprechtaste / Spracherkennung | SpeechRecognition, pyttsx3, sounddevice | BSD-3-Clause / MPL-2.0 / MIT `[PRÜFEN]` |
| Offline-Transkription | faster-whisper, ctranslate2, tokenizers, onnxruntime, huggingface-hub, av (PyAV) | MIT / MIT / Apache-2.0 / MIT / Apache-2.0 / BSD-3-Clause `[PRÜFEN]` |
| Live-Mitschrift (Jarvis) | vosk | Apache-2.0 `[PRÜFEN]` |
| PC-Steuerung | pyautogui, mss | BSD-3-Clause / MIT `[PRÜFEN]` |
| Live-Sehen (Bildschirm/Webcam) | numpy, mss, dxcam, comtypes, winrt-* | BSD-3-Clause / MIT / MIT / MIT / MIT `[PRÜFEN]` |
| Handy als Kamera (WebRTC) | aiortc, av, cryptography, segno, pylibsrtp | BSD-3-Clause / BSD-3-Clause / Apache-2.0 OR BSD-3-Clause / BSD-3-Clause / BSD-3-Clause `[PRÜFEN]` |
| Hardware (USB/Bluetooth) | pyserial, bleak | BSD-3-Clause / MIT `[PRÜFEN]` |
| Eigenes Telegram-Konto | telethon (+ ggf. numpy, resemblyzer) | MIT / … `[PRÜFEN]` |

---

## 3. Build-Werkzeug: PyInstaller (wichtig)

Die `.exe` wird mit **PyInstaller** gepackt. PyInstaller steht unter **GPLv2-or-later – mit einer
ausdrücklichen Ausnahme (Bootloader-Exception)**: Programme, die man **mit** PyInstaller packt, dürfen
unter einer **eigenen, auch unfreien** Lizenz weitergegeben werden. Der kleine Start-Code („Bootloader"),
den PyInstaller in jede `.exe` einbettet, fällt ebenfalls unter diese Ausnahme.

**Folge für Nova:** Das Packen mit PyInstaller zwingt dich **nicht**, Novas Quellcode offenzulegen –
Nova bleibt proprietär. Erhalten bleiben muss nur der **Lizenz- und Copyright-Hinweis von PyInstaller**
(dieser Abschnitt erfüllt das). `pyinstaller-hooks-contrib` steht unter Apache-2.0 / GPLv2.

- pyinstaller — GPLv2-or-later **mit Bootloader-Ausnahme**
- pyinstaller-hooks-contrib — Apache-2.0 / GPLv2
- setuptools (nur beim Bauen) — MIT

---

## 4. Python selbst

Nova läuft auf **Python** (© Python Software Foundation), lizenziert unter der **PSF License** –
eine freizügige, mit proprietärer Nutzung vereinbare Lizenz. In der `.exe` ist die Python-Laufzeit
eingebettet.

---

## Liste neu erzeugen

Diese Datei sollte bei jedem Release mit dem **tatsächlichen** Build-Umfang abgeglichen werden. Mit der
aktiven `.venv` des Build-Rechners:

```
pip install pip-licenses
pip-licenses --format=markdown --with-urls --with-license-file --output-file DRITTLIZENZEN-roh.md
```

Die Rohliste dann in die obigen Abschnitte einpflegen (Kern / Optional / Build) und die `[PRÜFEN]`-
Markierungen auflösen.

---

*Siehe auch:* [Lizenzvertrag (EULA)](LIZENZVERTRAG.md) ·
[Nutzungsbedingungen & Haftungsausschluss](NUTZUNGSBEDINGUNGEN.md) ·
[Datenschutzerklärung](DATENSCHUTZ.md) · [KI-Transparenzhinweis](KI-TRANSPARENZ.md) ·
[Impressum](IMPRESSUM.md)
