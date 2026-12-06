# Nova-Handy (Android) – Sicherheits- & Rechte-Audit

Stand: Release-Härtung von `de.nova.handy`. Dieses Dokument listet, was geprüft, was geändert und was
bewusst **nicht** geändert wurde (mit Begründung), plus eine manuelle Test-Checkliste für das Gerät.

---

## 1. Umgesetzte Fixes

### 1.1 JavaScript-Brücke nur noch auf der lokalen Hilfeseite  *(wichtigster Fix)*
**Vorher:** `web.addJavascriptInterface(new Bruecke(), "NovaApp")` hing **dauerhaft** an der WebView.
Die mächtigen Methoden (`verbinden`, `deinstallieren`, Bedienungshilfe-Einstellungen öffnen …) waren
damit von **jeder** geladenen Seite aus erreichbar – auch von einer über Klartext-LAN per MITM
eingeschleusten Seite oder einem Unterframe.

**Erkenntnis:** Die **Remote-Nova-UI** (`assistant/app/static/app.js`) bringt ihr **eigenes**
`window.NovaApp` mit (`Object.freeze({toast,name,…})`) und braucht die native Brücke gar nicht. Nur die
lokale `file:///android_asset/hilfe.html` nutzt die native Brücke.

**Fix** (`MainActivity.java`): Die Brücke wird nur noch für die Hilfeseite angehängt
(`brueckeNur(true)` vor `loadUrl(HILFE)`) und vor jedem Remote-Load entfernt (`brueckeNur(false)`).
Zusätzlich (Gürtel + Hosenträger) prüfen `verbinden()` und `deinstallieren()` per `hilfeAktiv()`, dass
wirklich die Hilfeseite offen ist. **Kein Funktionsverlust** – die Remote-Seite lief nie über die
native Brücke.

### 1.2 Keine stille Umleitung über den Start-Intent
**Vorher:** `MainActivity` ist `exported` (Termux startet sie mit `am start -d <url>`) und speicherte
**jede** `http(s)`-Adresse aus dem Intent als Nova-Server. Eine beliebige App hätte Nova so auf einen
fremden Internet-Server umbiegen können – und damit (bei eingeschalteter Bedienungshilfe) das Gerät
fernsteuern lassen.

**Fix** (`MainActivity.oeffne` + `istLoopback`): Aus dem Start-Intent werden nur noch **Loopback**-
Adressen übernommen (127.0.0.1/localhost/::1 – das ist der Termux-Fall). Fremde/LAN/Cloud-Adressen
müssen über die nutzergeführte Hilfeseite („Verbinden") gesetzt werden.

### 1.3 WebView-Härtung
- `setAllowContentAccess(false)` (vorher `true`; `content://` wird nicht geladen, Bild-Upload läuft
  weiter über den Dateiwähler).
- `setAllowFileAccess(false)` (bleibt; Assets gehen trotzdem), zusätzlich
  `setAllowFileAccessFromFileURLs(false)` und `setAllowUniversalAccessFromFileURLs(false)`.
- `setMixedContentMode(MIXED_CONTENT_NEVER_ALLOW)` – auf https-Seiten kein http-Nachladen.
- `setJavaScriptCanOpenWindowsAutomatically(false)`.
- `shouldOverrideUrlLoading`: „eigene" Seite nur bei **gleichem Schema + Host + Port** (vorher ohne
  Schema) – verhindert ein https→http-Downgrade in der WebView.
- **Kein** `onReceivedSslError`-Override: Zertifikatsfehler brechen sicher ab (keine Umgehung).

### 1.4 Least-Privilege bei den Rechten
- **`REQUEST_DELETE_PACKAGES` entfernt.** Das „Deinstallieren" läuft über `Intent.ACTION_DELETE`
  (öffnet nur Androids eigene Nachfrage) und braucht dieses Recht nicht.
- `uses-feature` für Mikrofon und Kamera-Blitz als `required="false"` ergänzt (Installierbarkeit).
- **`SYSTEM_ALERT_WINDOW` nachträglich ergänzt** – aber nur für das **opt-in** Mitschau-Fenster
  (`NovaFenster`): Es wird nicht automatisch genutzt; der Mensch schaltet das Recht „Über anderen Apps
  anzeigen" selbst über die Hilfeseite frei (`Settings.canDrawOverlays` + `ACTION_MANAGE_OVERLAY_PERMISSION`).
  Ohne Freigabe passiert nichts (kein Absturz). Das Fenster zeigt nur Novas eigene Schritt-Texte an,
  sendet nichts nach außen und sammelt nichts.

### 1.5 Signatur ohne Geheimnis im Git
`app/build.gradle`: Signatur über eine **nicht eingecheckte** `android/keystore.properties`
(Vorlage: `keystore.properties.example`), alternativ CI-Env + `nova.keystore`, sonst Debug-Fallback.
`.gitignore` deckt `keystore.properties`, `nova.keystore`, `*.keystore`, `*.jks` ab.

### 1.6 Release-Build: R8 + Keep-Regeln
`minifyEnabled true` + `shrinkResources true` + `app/proguard-rules.pro` (Keep für die
`@JavascriptInterface`-Brücke, `org.json`, die Android-Komponenten; Zeilennummern für Crash-Berichte).

---

## 2. Geprüft & in Ordnung (keine Änderung nötig)

- **Token nur im Header/über TLS in der Cloud.** Server prüft mit `hmac.compare_digest` und bremst
  Fehlversuche, wenn Nova von außen erreichbar ist (`assistant/app/server.py:_token_ok`).
- **Bedienungshilfe-Dienst** ist mit `BIND_ACCESSIBILITY_SERVICE` geschützt und nur nach manueller
  Einschaltung aktiv; der Dienst verweigert selbst: Eingaben in die Nova-App, Passwortfelder, den
  App-Installierer (`NovaSteuerung.geschuetzt`/`schreiben`).
- **SMS/Anruf** werden nur vorbereitet (ACTION_SENDTO / ACTION_DIAL), nie automatisch gesendet/gewählt.
- **Foreground-Service-Typ** `microphone` korrekt gesetzt; Start aus dem Hintergrund (Boot) wird bei
  Fehlschlag sauber über eine Mitteilung aufgefangen (`NovaStart`).
- **Reconnect/Backoff** im Steuerungs-Dienst vorhanden (2 s → ×2 → max. 60 s), Body-Größe begrenzt.
- **`allowBackup="false"`** – der gespeicherte Token wird nicht in Cloud-Backups gezogen.

---

## 3. Bewusste Auslassungen (mit Begründung)

- **Klartext (http) bleibt generell erlaubt** (`res/xml/netzwerk.xml`). Grund: Nova läuft auf dem Handy
  (127.0.0.1) oder auf einem PC im selben WLAN (beliebige private IP) ohne TLS. Androids
  network-security-config kann Klartext nur pro Domain/IP freigeben, **nicht** für ganze private
  Bereiche (192.168.*, 10.*). Die Cloud nutzt immer https (System-CA-Prüfung aktiv). Empfehlung an die
  Nutzer:innen in Doku/Hilfeseite: für alles außer Handy/Heim-WLAN https.
- **Loopback-Server-Risiko (Rest):** Eine bereits installierte bösartige App, die selbst einen Server
  auf 127.0.0.1 betreibt, könnte per Start-Intent dorthin zeigen. Das ist kaum von legitimem Termux-Nova
  zu unterscheiden und setzt eine schon installierte App **und** eine vom Menschen aktiv eingeschaltete
  Bedienungshilfe voraus. Die gefährlichere Variante (Umleitung auf einen **Internet**-Server) ist durch
  Fix 1.2 ausgeschlossen.
- **Unterframe-Rest bei der Brücke:** entfällt praktisch, weil die Brücke jetzt nur auf der lokalen
  Hilfeseite hängt (die keine Remote-Inhalte/Iframes lädt).
- **`REQUEST_INSTALL_PACKAGES` / In-App-Updater:** bewusst nicht eingebaut (sensibles Recht), siehe
  `RELEASE.md` Abschnitt 5.
- **Battery-Optimization-Recht** nicht angefragt (Least-Privilege) – nur als Hinweis dokumentiert.

---

## 4. Manuelle Test-Checkliste (echtes Gerät, nach dem ersten R8-Release-Build)

**Grundfunktion / Brücke (Hilfeseite):**
- [ ] App frisch installieren, ohne gespeicherte Adresse öffnen → **Hilfeseite** erscheint.
- [ ] „Termux öffnen", „Nochmal versuchen" funktionieren.
- [ ] Cloud-Adresse (`https://…/?t=…`) eintragen → verbindet, Nova-Oberfläche lädt.
- [ ] Zurück-Taste auf der Nova-Seite → zurück zur Hilfeseite; „Verbinden" wechselt die Adresse.
- [ ] „Sprachaktivierung einschalten": Mikrofon-Abfrage kommt, Wachwort setzen, „Hey Nova" löst aus.
- [ ] „Handy-Steuerung einschalten" öffnet die Bedienungshilfe-Einstellungen; nach dem Einschalten
      zeigt die Hilfeseite „An"; „Pausieren" wirkt.
- [ ] „Nova-App deinstallieren" öffnet Androids Deinstallations-Nachfrage.

**Sicherheits-Checks:**
- [ ] Auf der **Remote-Nova-Seite** ist die native Brücke **nicht** erreichbar: In der DevTools-Konsole
      (oder testweise) `NovaApp.deinstallieren` existiert dort nicht als native Methode (nur das
      JS-Objekt der Seite). Deinstallation/Umleiten von der Remote-Seite aus ist nicht möglich.
- [ ] Start per `adb shell am start -n de.nova.handy/.MainActivity -d "https://example.com/?t=x"` ändert
      die gespeicherte Adresse **nicht** (nur Loopback wird übernommen).
- [ ] Start per `… -d "http://127.0.0.1:8765/?t=abc"` wird übernommen (Termux-Fall).

**Dienste / Robustheit:**
- [ ] Nach Neustart des Handys startet „Hey Nova" wieder (bzw. Mitteilung „Tippen, damit Nova wieder
      hört", wenn Android den Mikrofonstart aus dem Hintergrund verbietet).
- [ ] Netz kurz trennen → Steuerungs-Dienst verbindet sich automatisch wieder (Backoff).
- [ ] Handy-Steuerung: Bildschirm lesen, tippen, schreiben, wischen, App öffnen; Schreiben in ein
      Passwortfeld wird verweigert; Eingaben in die Nova-App selbst werden verweigert.

**Build:**
- [ ] `gradle test` grün (JVM-Logik).
- [ ] `apksigner verify` bestätigt die Signatur; Fingerabdruck = dein fester Schlüssel.
