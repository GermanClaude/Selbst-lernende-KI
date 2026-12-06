# Nova-Handy (Android) – Bauen, Signieren, Verteilen

Die Handy-App (`de.nova.handy`, APK-Name **Nova-Handy.apk**) zeigt Novas Oberfläche in einer WebView
und kann – wenn der/die Nutzer:in es einschaltet – das Handy über einen Bedienungshilfe-Dienst steuern.
Wegen dieses Dienstes ist die App **nicht für den Google Play Store** gedacht (Play verbietet die
Nutzung der Bedienungshilfe zur Automatisierung). Verteilt wird sie als **Sideload-APK** über das
GitHub-Release, genau wie die PC-Version.

Dieses Dokument beschreibt, was du auf deinem **Build-Rechner** tust. In dieser Entwicklungsumgebung
gibt es kein Android-SDK und keinen Mac, also wurde hier nur Quellcode + Build-Konfiguration vorbereitet
und geprüft (die reine Logik ist per JVM-Test abgedeckt, siehe unten).

---

## 0. Was gebraucht wird (einmalig)

- **JDK 17** (Temurin/Adoptium). `java -version` muss 17 zeigen.
- **Android SDK** mit „Android 15 (API 35)" Platform + Build-Tools. Am einfachsten über **Android Studio**.
- **Gradle**: Entweder Android Studio nutzen (bringt Gradle mit) **oder** Gradle 8.9+ auf dem Pfad.
  Die CI baut mit **Gradle 8.11.1** – nimm am besten dieselbe Version.
  Es gibt bewusst **keinen eingecheckten Gradle-Wrapper**. Wenn du den CLI-Weg willst und keinen
  Wrapper hast, erzeuge ihn einmalig im Ordner `android/`:
  ```
  gradle wrapper --gradle-version 8.11.1
  ```
  Danach kannst du `./gradlew ...` statt `gradle ...` benutzen.

Die App zielt auf **compileSdk/targetSdk 35**, **minSdk 24** (Android 7.0 und neuer).

---

## 1. Signierschlüssel erzeugen (einmalig, geheim halten!)

Ein fester Schlüssel ist wichtig: nur mit **demselben** Schlüssel signierte APKs lassen sich als
**Update** installieren. Verlierst du ihn, müssen Nutzer:innen die App erst deinstallieren und neu
installieren (Daten weg). **Bewahre den Schlüssel sicher auf (Backup!).**

**Einfachster Weg (Windows):** im Ordner `android/` das Hilfsskript ausführen – es fragt dich nach
einem Passwort, erzeugt den Schlüssel und schreibt `keystore.properties` gleich mit:
```
powershell -ExecutionPolicy Bypass -File schluessel-erstellen.ps1
```
Das Skript erzeugt zusätzlich `nova.keystore.b64.txt` für das CI-Secret `NOVA_KEYSTORE_B64` (Abschnitt 2B);
brauchst du das nicht, lösch die Datei wieder (sie enthält den Schlüssel). Dein Passwort bleibt bei dir.

**Oder von Hand**, im Ordner `android/`:
```
keytool -genkeypair -v -keystore nova.keystore -storetype pkcs12 \
        -alias nova -keyalg RSA -keysize 2048 -validity 10000
```
Du vergibst dabei ein Passwort. Merke es dir gut. Danach `keystore.properties` aus
`keystore.properties.example` anlegen und das Passwort eintragen.

> Der Schlüssel `android/nova.keystore` steht in `.gitignore` und darf **nie** eingecheckt werden.

---

## 2. Die zwei Signatur-Wege

Beide sind so gebaut, dass **kein Geheimnis im Git** landet (siehe `app/build.gradle`).

### A) Lokal am Build-Rechner – `keystore.properties`
1. `android/keystore.properties.example` nach `android/keystore.properties` kopieren.
2. Werte eintragen (Passwort, ggf. Pfad/Alias).
3. Bauen (siehe unten). `keystore.properties` steht in `.gitignore`.

### B) Im CI (GitHub Action „Handy-App bauen")
Die Action `/.github/workflows/android-apk.yml` baut automatisch nach jedem Release und lädt die APK
ans Release. Dafür sind zwei **GitHub-Secrets** nötig:
- `NOVA_KEYSTORE_B64` – der Keystore als Base64 (`base64 -w0 nova.keystore`).
- `NOVA_KEYSTORE_PASS` – das Keystore-Passwort.

Fehlen die Secrets (z. B. im Prüf-Workflow `android-pruefen.yml`), wird mit einem **Debug-Schlüssel**
signiert – nur zum Testen, **nicht** verteilen.

Reihenfolge der Auswahl in `build.gradle`: `keystore.properties` → sonst `nova.keystore`+Env → sonst Debug.

---

## 3. Bauen

Im Ordner `android/`:

- **Release-APK** (zum Verteilen/Sideload):
  ```
  gradle assembleRelease
  ```
  Ergebnis: `app/build/outputs/apk/release/app-release.apk` → umbenennen in **Nova-Handy.apk**.

- **AAB** (nur falls du je einen Store-Weg brauchst – für Sideload nicht nötig):
  ```
  gradle bundleRelease
  ```

Der Release-Build nutzt **R8** (`minifyEnabled true` + `shrinkResources true`). Die Keep-Regeln für die
JavaScript-Brücke und die Android-Komponenten stehen in `app/proguard-rules.pro`.

> **Wichtig – einmalige Rauchprobe nach dem ersten minifizierten Build** (siehe Checkliste unten):
> Weil R8 Code/Ressourcen entfernt, den ersten Release-Build unbedingt auf einem echten Gerät testen
> (Hilfeseite-Knöpfe, „Hey Nova", Handy-Steuerung). Danach ist es verlässlich.

---

## 4. Signatur prüfen

```
# Ist die APK gültig signiert und für alle minSdk ok?
apksigner verify --verbose --print-certs app/build/outputs/apk/release/app-release.apk

# Fingerabdruck des Schlüssels (beim Update muss er GLEICH bleiben):
keytool -list -v -keystore nova.keystore -alias nova
```
`apksigner` liegt im Android-SDK unter `build-tools/<version>/`.

> **Fingerabdruck dieses Schlüssels** (Zertifikat `CN=Nova, O=Nova, C=DE`, Alias `nova`, erstellt 2026-12-06).
> Jede echte Nova-Handy-APK **muss** diesen Wert zeigen – weicht er ab, wurde mit einem anderen/falschen
> Schlüssel signiert und das „Update" würde auf dem Gerät scheitern:
> ```
> SHA-256: 51:E8:9B:F5:AE:4C:FB:14:1C:E0:5E:CA:FA:EB:82:C3:88:CE:E3:25:7E:09:E3:F4:27:C5:BF:9C:C1:33:DD:13
> SHA-1:   D6:E1:FF:4A:36:21:6C:BE:77:13:36:C3:C3:60:FE:CE:67:B2:E2:16
> ```
> (Nur der Fingerabdruck – der ist öffentlich und steckt in jeder signierten APK. `nova.keystore` und
> das Passwort bleiben geheim und gehören nie ins Git.)

---

## 5. Verteilen (Sideload)

1. **Nova-Handy.apk** ans GitHub-Release `v<Version>` hängen (macht die Action automatisch, oder
   manuell per `gh release upload`).
2. Nutzer:innen laden die APK aufs Handy und installieren sie (einmalig „Unbekannte Quellen/diese
   Quelle erlauben" bestätigen – das macht der Mensch selbst).
3. **Erst-Einrichtung** (steht auch auf der Hilfeseite der App):
   - App öffnen → mit Nova verbinden (Cloud-Adresse `https://…/?t=…`, oder in Termux `nova` tippen).
   - Für die Handy-Steuerung: Hilfeseite → „Handy-Steuerung einschalten" → in den Android-
     **Bedienungshilfen** „Nova – Handy-Steuerung" einschalten. Bei Android 13+ ggf. vorher in der
     App-Info „Eingeschränkte Einstellungen zulassen".
   - Der Einwilligungs-/Transparenztext zum Bedienungshilfe-Recht steht in `strings.xml`
     (`bedienung_beschreibung`) und auf der Hilfeseite: Nova fragt vor dem Handeln nach; nie
     Passwortfelder, nie Eingaben in die Nova-App selbst, nie Apps installieren.

### Battery-Optimization (nur bei Bedarf)
Bei aggressiven Herstellern (Xiaomi/MIUI, Samsung, Huawei, OnePlus …) kann das System „Hey Nova" oder
die Handy-Steuerung nach längerer Ruhe beenden. Dann in den Handy-Einstellungen für **Nova** die
**Akku-Optimierung ausschalten** / „Nicht optimieren" wählen. Die App fordert dieses Recht bewusst
**nicht** selbst an (Least-Privilege) – es ist ein optionaler Hinweis an die Nutzer:innen.

### Optionaler In-App-Update-Pfad (später, noch nicht gebaut)
Die App schickt ihre Version beim Verbinden mit (`app=<versionName>`). Ein künftiger, **optionaler**
Weg: Nova meldet, wenn eine neuere APK im Release liegt, und bietet den Download/Installation an.
Das würde das sensible Recht `REQUEST_INSTALL_PACKAGES` brauchen und ist deshalb bewusst noch nicht
eingebaut. Bis dahin: Update = neue APK aus dem Release installieren (als Update, dank festem Schlüssel
ohne Datenverlust).

---

## 6. Tests ohne Gerät

Die reine, sicherheits-/verbindungskritische Logik (Adresse zerlegen, Wachwort normalisieren) steckt
in `de.nova.handy.NovaLogik` und hat einen echten JVM-Test:
```
gradle testReleaseUnitTest      # oder: gradle test
```
(Datei: `app/src/test/java/de/nova/handy/NovaLogikTest.java`.) Alles andere (WebView, Bedienungshilfe,
Mikrofon) braucht ein Gerät – dafür die manuelle Checkliste in `SICHERHEIT-AUDIT.md`.

---

## 7. Owner-To-do (auf dem Build-Rechner)

1. **Version setzen (nötig fürs Release):** `assistant/__init__.py` `__version__` erhöhen und oben in
   `CHANGELOG.md` einen Abschnitt ergänzen (die CI leitet daraus versionName + versionCode ab). Siehe
   die Projekt-Regeln in `CLAUDE.md`. *(Bewusst hier nicht gemacht – das Release schneidest du.)*
2. **Schlüssel:** `nova.keystore` erzeugen (Abschnitt 1) und sicher sichern. GitHub-Secrets
   `NOVA_KEYSTORE_B64` + `NOVA_KEYSTORE_PASS` setzen (für die CI), **oder** lokal `keystore.properties`.
3. **Bauen:** `gradle assembleRelease` (und einmalig `gradle test` laufen lassen).
4. **Rauchprobe auf echtem Gerät** (erster minifizierter Build): Checkliste in `SICHERHEIT-AUDIT.md`.
5. **Signatur prüfen** (Abschnitt 4), in **Nova-Handy.apk** umbenennen, ans Release hängen.
6. Fertig – oder die Action „Handy-App bauen" macht Schritt 3+5 automatisch, sobald das Release steht.

---

## 8. iOS (SPÄTER – nur Notiz, nicht jetzt bauen)

Geplant als eigener, nativer **Client** (kein Teil dieses Android-Builds):
- **Swift + WKWebView**, der dieselbe Nova-Oberfläche zeigt wie die Android-App.
- Fernsteuerung von **PC und Android-Handy** über dieselben Nova-Endpunkte.
- **Mitteilungen** (Push/lokal) für „Hey Nova"-Antworten und Hinweise.
- **Begrenzte Automation** über Apples Kurzbefehle/App Intents (iOS erlaubt keine der Android-
  Bedienungshilfe vergleichbare System-Automation – entsprechend eingeschränkt).
- Verteilung über TestFlight/App Store bzw. Ad-hoc; braucht einen Mac + Apple-Developer-Konto.

> iOS ist bewusst **zurückgestellt**, bis die Android-App draußen und stabil ist.
