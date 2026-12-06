# Release-Checkliste (Nova)

Kurzanleitung, um einen neuen Stand so zu veröffentlichen, dass die laufenden Instanzen ihn
**wirklich** einspielen. Der entscheidende, bisher fehlende Schritt ist das **Signieren** (Schritt 3+4).

## Ausgangslage (Stand 2026-12-06)

- Code lokal auf `__version__ = 1.119.0`. Enthält u. a.:
  - **1.117.0** – Update-Signatur pro .exe-Fassung (App: `update.sig`, Terminal: `update-terminal.sig`) + Signier-Werkzeug `--release`.
  - **1.118.0** – Spracheingabe (sounddevice + SpeechRecognition) wieder in der .exe.
  - **1.119.0** – Quellcode-Update-Signatur prüft den Inhalt statt der Zipball-Bytes.
- Neuester veröffentlichter Release im Kanal `GermanClaude/Selbst-lernende-KI`: **v1.116.0**.
- **WICHTIG:** Die bisherigen Releases (auch v1.116.0) haben **keine** `update.sig`. Seit 1.96.0 ist die
  Signatur aber Pflicht (fail-closed) – ohne sie verweigert eine Nutzer-Instanz das Update. Deshalb ist
  das Signieren (Schritt 3+4) ab jetzt **zwingend**, sonst kommt nichts an.
- Der private Schlüssel bleibt auf deinem Rechner – **nie** in die CI / als GitHub-Secret (Variante A).

---

## 1. Code veröffentlichen (Push → Build)

- Die Änderungen committen und auf den Branch bringen, den die Release-Action baut (den Standard-Branch
  deines Quellcode-Repos – so wie du bisher releast). Diese Arbeitskopie liegt gerade auf dem Branch
  `ccr-cfa1ff8c-wgsyxb`; bring die Dateien auf deinen Release-Branch.
- Die Action `.github/workflows/release-exe.yml` baut dann `KI.exe` + `KI-App.exe`, macht den
  Fenster-Selbsttest und veröffentlicht den Release `v1.119.0` im Kanal `GermanClaude/Selbst-lernende-KI`.
- **Prüfen:** Action grün? Release `v1.119.0` da, mit den Assets `KI.exe` + `KI-App.exe`?

## 2. Die veröffentlichten .exe herunterladen

Signiert wird **genau die Datei, die die Nutzer bekommen** – also die fertigen .exe aus dem Release
ziehen (nicht eine lokal neu gebaute, die hätte andere Bytes und die Signatur würde nicht passen):

```
gh release download v1.119.0 --repo GermanClaude/Selbst-lernende-KI --pattern "KI*.exe" --dir dist-release
```

## 3. Signieren (lokal, privater Schlüssel)

```
python packaging/update_signieren.py --release dist-release --schluessel <pfad\zum\privaten.pem> --version 1.119.0
```

Ergebnis: `dist-release\update.sig` (für KI-App.exe) und `dist-release\update-terminal.sig` (für KI.exe).
Das Werkzeug macht die Zuordnung automatisch und nennt am Ende den passenden Upload-Befehl.

## 4. Signaturen als Release-Assets hochladen

```
gh release upload v1.119.0 dist-release\update.sig dist-release\update-terminal.sig --repo GermanClaude/Selbst-lernende-KI
```

Erst jetzt nimmt eine Nutzer-Instanz das Update an.

## 5. Prüfen

- Der Release `v1.119.0` hat jetzt vier relevante Assets: `KI.exe`, `KI-App.exe`, `update.sig`,
  `update-terminal.sig`.
- Deine laufende Nova (1.116): **„Jetzt prüfen"** bzw. `/update` → sie sollte 1.119.0 finden, laden,
  die Signatur prüfen, installieren und neu starten.
- Danach: **Spracheingabe/F2 testen** – sollte jetzt funktionieren.

---

## Optional: Quellcode-Updates (Cloud / Termux / Git)

Nur falls du solche Installationen über `NOVA_UPDATE_TOKEN` aus dem privaten Quellcode-Repo versorgst.
Dort gilt die Signatur dem **Inhalt** (nicht einer .exe):

```
python packaging/update_signieren.py --kanal <quellcode-repo-ordner> --art inhalt --schluessel <pfad\zum\privaten.pem> --version 1.119.0
```

Die erzeugte `update.sig` ins Wurzelverzeichnis des Quellcode-Repos legen und mitpushen. Der Updater
prüft seit 1.119.0 den Inhalts-Hash des entpackten Updates gegen diese Signatur.

---

## Merksätze

- **Ohne hochgeladene `.sig` kommt kein Update an** – das war die Ursache dafür, dass neuere Stände nicht
  ankamen.
- Zuordnung (macht `--release` automatisch): `KI-App.exe → update.sig`, `KI.exe → update-terminal.sig`.
- Schlüssel bleibt lokal, niemals in die CI.
- Bei jeder künftigen Version: `__version__` + `CHANGELOG.md` sind beim Entwickeln schon erhöht – danach
  immer Schritt 1–4 durchziehen (Build **und** Signatur).
