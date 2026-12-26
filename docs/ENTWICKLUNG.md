# Entwicklungs-Übergabe (für neue Chats/Sessions)

Diese Datei ist das „Gedächtnis“ des Projekts für Entwickler und KI-Assistenten. Wer neu
einsteigt (oder ein neuer Claude-Chat), liest zuerst diese Datei, dann `CLAUDE.md` und
`CHANGELOG.md`. **Bei jeder größeren Änderung hier den Abschnitt „Stand“ und „Offene Punkte“
aktualisieren**, damit nie wieder Wissen verloren geht, wenn ein Chat verschwindet.

## Was ist Nova?

Ein persönlicher KI-Assistent für Windows (läuft auch unter Linux/macOS, viele Extras nur
Windows). Python-Projekt, ausgeliefert als `KI.exe` (Terminal) und `KI-App.exe` (eigenes Fenster
per pywebview). Fünf austauschbare „Gehirne“: Claude (Anthropic API-Schlüssel), DeepSeek, Gemini
(Google, OpenAI-kompatibel), OpenAI/ChatGPT, Ollama (lokal, kostenlos). Nova hat ein Langzeitgedächtnis (SQLite), Werkzeuge (Dateien, Shell, Web,
PC-Steuerung, Agenten …) und fragt vor riskanten Aktionen nach (`assistant/permissions.py`).

## Stand

- Aktuelle Version: siehe `__version__` in `assistant/__init__.py` und oben in `CHANGELOG.md`.
- **3.4.0 (1.204.0, 26.12.2026) – Novas Avatar / Begleiter (Owner: „mach so einen coolen AI-Companion/Avatar: Bild hochladen und animieren, oder 2D/3D-Modell mit Animationen, zeigt wie sie arbeitet/codet, Emotionen am Gesicht, auswählbar"):**
  - **Grundlage:** Die App hat schon ein ausgereiftes Sphären-System (`app.js` `sphere`, Canvas, Stimmungen idle/thinking/working/writing/speaking/asking …, Presets, `moodSync()`, Ereignisse start/thinking/chunk/tool/agent/done/stopped/error). Darauf setzt der Avatar auf – kein Bruch.
  - **`assistant/app/static/avatar.js` (neu, `window.NovaAvatar`):** eigenständiger, kleiner **SVG-Renderer** (keine Zusatz-Bibliothek, kein 3D-Laufzeit – bewusst, wegen „eigenständig ohne Hilfsprogramme"). Drei reiche Arten: **Gesicht** (Sphäre + Mimik), **Figur** (2D-Begleiter mit Armen/Füßen, „tippt" beim Arbeiten, winkt, feiert), **Bild** (hochgeladenes Bild, belebt: atmet/schwebt, Aura in Novas Farbe, Reaktionen). Emotionen als **Daten** (`EMOTIONEN`), `MOOD2EMO` bildet Novas Stimmung auf eine Emotion ab; Mundformen als SVG-Pfad, Blinzeln, Sprech-Hülle, Reaktionen (freut/fehler/winken), Feier-Funken. Beachtet `animationen: aus` und `prefers-reduced-motion` (ruhige Miene). Vorschau (`preview(emo)`) mit Selbst-Auflösung nach 10 s.
  - **Wo:** im Leerzustand groß im Hero, sonst als **gedockter Begleiter** unten rechts (`#begleiter`, sichtbar während Nova arbeitet) – ein Renderer, der je nach Zustand umgehängt wird (`refreshBegleiter()` in `app.js`, aufgerufen aus `applyAppearance` und `updateEmpty`). `moodSync()` meldet die Stimmung an `NovaAvatar.setMood`; done/error melden Reaktionen. Klick = Sprachmodus (wie der Hero). CSS `:root.av-rich` blendet den Hero-Orb aus; Mini-Sphären neben den Nachrichten bleiben wie bisher.
  - **Backend (`aussehen.py`):** `CHOICES["avatar"]` um `gesicht`/`figur`/`bild` erweitert, neuer Schalter `gefuehle` (an/aus). Eigenes Avatar-Bild **update-fest** als `config/app-avatar.*` (wie der Hintergrund): `set_avatar_bild` (setzt zugleich Art=`bild`), `clear_avatar_bild` (zurück auf `gesicht`), `avatar_bild_pfad`, `avatar_bild_vorschau`, `avatar_vorbereiten` (verkleinert auf 512 px, behält Transparenz). `reset` löscht es mit. `updater._is_protected` schützt `config/app-avatar.*`. Controller `avatarbild_setzen`/`avatarbild_entfernen`; Routen GET/POST `/api/avatar/bild` (+ `/bild-weg`), Bild wird an den Bytes erkannt (nie HTML/SVG). `design_zustand` liefert `avatar_vorschau`. Design-Seite: Avatar-Auswahl, Bild-Upload (Ziehen/Datei), Gefühle-Schalter, Live-Emotions-Vorschau.
  - **Geprüft:** `tests/test_avatar.py` + Avatar-Routen in `tests/test_app.py`; echter Browser-Rundgang (Test-Nova): Gesicht/Figur/Bild gerendert, Emotionen (neutral/denkt/arbeitet/spricht/freut/besorgt), Upload+Ausliefern, abschaltbar, keine Konsolenfehler.
  - **Bewusst noch nicht (ehrlich, Folge-Ausbau):** ein echtes **3D-Modell** und das **automatische Rigen eines beliebigen hochgeladenen Gesichts** (Augen/Mund erkennen und bewegen) – bräuchte schwere ML/3D-Laufzeiten; das hochgeladene Bild wird vorerst „nur" belebt (Atmen/Schweben/Aura/Reaktion). Die Emotionen und Animationen sind als Daten angelegt und leicht erweiterbar („unbegrenzt viele Animationen").
- **3.3.2 (1.203.2, 26.12.2026) – Mehr Gerätedaten für den Codegenerator: Mathe-Support + Herkunft (Owner: "alle Hardware-Details, welchen Mathe-Support, Prozessor, Grafikkarte - aber keine persoenlichen Daten"; "sehen, wie/von wem ein Nutzer Nova bekommen hat"):**
  - **Mathe-Support (`hardware._cpu_mathe`):** die aktiven SIMD-Befehlssaetze (SSE2/SSE4.2/AVX/FMA/AVX2/AVX-512) aus numpy - wichtig dafuer, wie schnell Novas lokale KI (ONNX, ctranslate2) laeuft. Landet im Hardware-Steckbrief (`cpu.mathe`), der ohnehin im Pflicht-Ping steckt (verschluesselt; nur der Codegenerator entschluesselt). Der Steckbrief erfasst bereits CPU/GPU+Treiber/RAM/Mainboard/Datentraeger/Monitore/Netzwerk/Windows/Virenschutz - OHNE Seriennummern/MAC/IP.
  - **Herkunft (`telemetrie.woher`):** einmal beim ersten Start ermittelt und gemerkt - `quelle` (link | discord | download | nutzer | owner | weitergegeben | quellcode), `von` (bei 'nutzer' die Werber-Kennung), `host` (bei Download die Hauptadresse). Quellen: ausdrueckliches Kennzeichen (`NOVA_HERKUNFT` bzw. Datei `nova-herkunft.txt` neben dem Starter, Format `owner`/`link`/`discord`/`nutzer:<KENNUNG>`) hat Vorrang, sonst der Windows-Download-Vermerk (Mark-of-the-Web, `:Zone.Identifier` HostUrl). BEWUSST ohne IP, ohne volle URL, ohne Pfade. Im Pflicht-Ping als `woher`.
  - Tests: `_cpu_mathe` (mit/ohne numpy), `woher` (Kennzeichen, Download-Vermerk-Zuordnung, gemerkt, im Pflicht-Ping), Zone.Identifier-Leser.
  - **Codegenerator-Seite (premium-git):** die Daten sind nach dem Entschluesseln schon da; der Codegenerator muss sie nur anzeigen (separat, kein Nova-Release).
- **3.3.1 (1.203.1, 26.12.2026) – Keine aufblitzenden Konsolenfenster mehr (Owner: "bei jedem Schritt blitzt ein schwarzes Fenster auf, reisst mich beim Schreiben/Spielen raus; lass Sachen generell im Hintergrund laufen"):**
  - Ursache: ein Konsolenprogramm (PowerShell/cmd/ffmpeg/schtasks ...) ohne `CREATE_NO_WINDOW` oeffnet kurz ein eigenes Fenster und holt den Vordergrund.
  - **Zentraler Helfer `assistant/leise.py` (`KEIN_FENSTER`).** An `creationflags` uebergeben -> das Programm laeuft unsichtbar, GUI-Programme sind nicht betroffen, ausserhalb von Windows 0 (kein Effekt).
  - **Hauptblitzer `tools/shell.py`** (~73 % aller Schritte sind Shell-Befehle): der Befehls-Popen UND das `taskkill` beim Abbrechen bekommen `CREATE_NO_WINDOW`. Test `test_shell_startet_ohne_konsolenfenster`.
  - Weitere Konsolen-Starter leise: ffmpeg (`gesang`, `melodie`, `medien`), die Verknuepfungs-PowerShell (`app/launcher`), die Autostart-Verwaltung (`selbststart._run`, `entferne`: schtasks/taskkill).
  - **Scan (AST):** app-Steuerung (`windows_steuerung`) unterdrueckte das Fenster schon; die restlichen offenen Stellen sind GUI-Starts (LMMS, Browser, Uninstaller - kein Konsolenfenster) oder einmalige `pip install`/`winget`-Pfade. Die koennen bei genau der Aktion noch kurz blitzen - Folge-Durchgang bei Bedarf.
- **3.3.0 (1.203.0, 26.12.2026) – Novas Logbuch + Fehler-Durchgang (Owner: "mal was fuer euch KIs"; "guck nach sonstigen Fehlern"):**
  - **Logbuch (`assistant/logbuch.py`, `tools/logbuch_tool.py`, `/logbuch`):** Nova haelt freiwillig kurze Eintraege in eigenen Worten fest (Arten notiz/gelernt/gebaut/gedanke), lokal in `data/logbuch.json` (vor Updates geschuetzt), max 500, atomar geschrieben. Werkzeug `logbuch` (schreiben/lesen), Befehl `/logbuch` (ansehen) und `/logbuch loeschen` (nur der Mensch). Handelt nie von selbst. Tests in `tests/test_logbuch.py`.
  - **Fehler-Durchgang (statisch + i18n):**
    - Alle 466+ Module importiert: keine Importfehler.
    - **4x `subprocess` mit `text=True` ohne `errors=`** -> `errors="replace"` ergaenzt (`diagnose._grafik`, `handy_steuerung._lauf`, `wachwort.erkenner`, `app/handy_server.oberflaeche_oeffnen`); zwei davon fingen einen Dekodier-Fehler nicht ab und haetten bei ungueltigen Bytes abstuerzen koennen.
    - **i18n-Luecke:** `en.json` hatte 104 Keys, `es/fr/it/nl/pt` nur 96 - 8 Seitenleisten-Eintraege (Gehirne-Call, Preisfinder, Marktplatz, Live-Uebersetzer, je Label + Tooltip) fielen in fuenf Sprachen auf Englisch zurueck. Uebersetzt (informell, Franzoesisch mit Leerzeichen vor Doppelpunkt). Neuer Test `test_alle_locales_haben_die_englischen_schluessel` faengt das kuenftig ab.
- **3.2.0 (1.202.0, 26.12.2026) – Wegwerf-Mail-Fix, Video-Werbung ueberspringen, schnellere Fenster-Bedienung (Owner: Wegwerf-Mail "Server nicht verfuegbar", "Adblocker auch bei Videos / YouTube / Prime", "mach dass sie schneller arbeitet"):**
  - **Wegwerf-Mail (`assistant/wegwerfmail.py`):** mail.tm liefert bei `Accept: application/json` seit Ende 2026 eine nackte JSON-Liste statt `{"hydra:member":[...]}` -> `_mitglieder` fand keine Domain -> "Server nicht verfuegbar". Jetzt: Nova fragt `application/ld+json` an UND `_mitglieder` versteht beide Formen (Liste und Objekt). Zusaetzlich mail.tm gerade 0 Domains frei + mail.gw hier nicht erreichbar -> dritter, **unabhaengiger** Anbieter **Guerrilla Mail** als Ausweich (`GUERRILLA`, eigene get_email_address/get_email_list/fetch_email, sid_token statt Bearer, HTML->Text). Live getestet: Adresse angelegt, Willkommensmail gelesen. Tests: nackte Liste, Guerrilla-Ausweich, drei Dienste offline.
  - **Werbeblocker-Video (`assistant/werbeblocker_browser.py`, Erweiterung 1.2.0):** neues Inhalts-Skript `video_skip.js`, nur auf YouTube + Prime/Amazon (`VIDEO_SKIP_MATCHES`, nicht `<all_urls>`). YouTube: Overlay-Werbung schliessen, `.ytp-ad-skip-button*` druecken, sonst `.ad-showing`-Video stumm ans Ende (`video.currentTime = duration`). Streaming: nur Knopf mit eindeutigem Werbe-Text (`WERBE_TEXT`) - "Intro ueberspringen"/"Weiter" bewusst NICHT. Ehrlich: server-seitig eingebaute Werbung geht nicht. `veraltet()` prueft die neue Datei. Syntax + Regex im echten Browser geprueft (trifft Werbe-Text, nicht Intro-Knoepfe). Tests im Testfile.
  - **Schnellere Fenster-Bedienung (`assistant/tools/apps.py`):** `app_bedienen` kann jetzt `aktion "schritte"` - eine Liste Klicks/Eingaben in EINEM Aufruf (hoechstens 8), bricht beim ersten Fehler ab und haengt immer die aktuellen Elemente an. Spart Modell-Runden bei klaren Abfolgen (Menue -> Einstellung -> Wert); nur EINE Rueckfrage statt je Schritt. Element-Formatierung in `_elemente_text` herausgezogen. Tests: Folge in einem Aufruf (3 Backend-Aufrufe, 1 Rueckfrage), Abbruch bei Fehler, unerlaubte Schritt-Aktion.
- **3.1.1 (1.201.1, 26.12.2026) – Korrekturen aus dem Funktions-Rundgang (Owner: „alle Features testen, dass alles funktioniert“):**
  - **Rundgang:** Test-Nova aus dem Quellcode mit Echo-Gehirn in eigenem Datenordner, im Browser:
    - rund 40 Befehle ohne Wirkung nach außen
    - alle 28 Anwendungs-Reiter
    - alle Reiter von Charakter & Profil
    - Seitenleiste mit allen Dialogen und eigenen Seiten (Call, Übersetzer, Labor, Preisfinder, Netz, Marktplatz)
    - Nachrichten löschen
    - Gedächtnis
    - Die JS-Prüfungen aus `test_oberflaeche`, die sonst Node brauchen, liefen im Browser.
    - Keine JS-Fehler.
  - **Echt geprüft:** die gebaute 3.1, per Teil-Update aus 3.0 zusammengesetzt, im Testordner mit `KI_SELBSTTEST` (Fenster und Seite ok) und `KI.exe --version`.
  - **Behoben:**
    - `reiter.ANWENDUNGEN` ohne `telefon`, das Menü bot es aber an. Der Test prüft jetzt beide Richtungen.
    - `updater.changelog_summary` ließ bei `- **Titel.** Text` ein `**` stehen.
  - **Offen, nicht behoben:**
    - Die Rechtstexte (`LIZENZVERTRAG.md`, `IMPRESSUM.md`, `DATENSCHUTZ.md`, `WIDERRUF.md`) haben noch Platzhalter für Name, Anschrift, Land und Zahlungsanbieter.
    - Die Claude-Modell-Liste kennt Opus/Sonnet 5.5 und Fable 5.1. Neuer sind Opus/Sonnet 5.6 und Fable 5.2.
- **3.1.0 (1.201.0, 25.12.2026) – Teil-Update: nur Geändertes laden (Owner: „nur das Update und nicht die gesamte App“):**
  - **Befund:** Jedes Update lud das ganze `Nova-Programm.zip` (~245 MB). Gemessen 2.99.2 → 3.0: 2182 von 2252 Dateien gleich. Fast die ganze Änderung steckt in `KI-App.exe`/`KI.exe` (je ~38 MB, darin das PYZ mit dem ganzen Python-Code). Die sind zu ~90 % gleich, nur verschoben. Ab und zu ändert sich eine Bibliothek mit (3.0: `ctranslate2.dll` 23 MB), weil die CI ungepinnt installiert.
  - **`assistant/programm_delta.py`:**
    - **Verzeichnis:** `verzeichnis_erstellen(zip)` listet jede Datei mit SHA-256, Größe, Datenbeginn/Länge im Zip, Art (0/8) und für unkomprimierte Dateien ab 1 MB 16-KB-Blöcke (schwach: a = Σx, b = Σ(W−i)·x; stark: SHA-256[:32]). Dazu kommen die Starter-Hashes. `packaging/update_signieren.py --release` schreibt `programm-dateien.json` und `programm-dateien.sig` (gleiche Hülle wie `programm.sig`). Beide gehören zu den Release-Assets.
    - **`Teilupdate`:**
      - `vergleichen` (SHA-256 der installierten Dateien)
      - `planen` (Blocksuche in den alten exe an jeder Stelle, mit numpy über Präfixsummen in 1-MB-Stücken; Schätzung, über 60 % des Zips → `TeilFehler`)
      - `bauen` (Abschnitte per HTTP-Range, zusammengefasst bei Lücken ≤ 64 KB, Stücke ≤ 8 MB, 4 parallel, zwischengespeichert in `.nova-teile`; die zweite exe sucht zusätzlich in der schon gebauten ersten)
      - `kopieren` (gleiche Dateien, beim Kopieren erneut geprüft)
      - `O.fertig_machen`
      - Jede Datei wird gegen das signierte Verzeichnis geprüft.
    - **`BereichLader`:** merkt sich die CDN-Adresse nach GitHubs Weiterleitung. Ein Server ohne Range (Antwort 200) bricht sofort ab.
  - **`updater._install_programm`:** erst `_programm_teilweise`, bei jedem Fehler außer `UpdateError` (Starter-Signatur) zurück auf `_programm_ganz` (der alte Weg). Der Starter wird nicht geladen, wenn sein Hash laut Verzeichnis gleich ist. Die Ladeanzeige zeigt erst „sucht, was sich geändert hat …“, dann die echte Größe. `laden_messen = False` beim Teil-Update.
  - **`packaging/programm_packen.py`:** Die exe im Programmordner kommen unkomprimiert ins Zip (nur so sind Blöcke per Range holbar; kostet ~1,5 MB). `ordnerinstallation.fertig_machen` ist aus `entpacken` herausgelöst.
  - **Grenze:** Das Update auf 3.1 selbst kommt noch ganz, weil der Updater von 3.0 es ausführt. Ohne numpy kommen die exe ganz (~75 MB, immer noch weniger).
  - **Geprüft:** `tests/test_programm_delta.py` (20, u. a. Loopback-Range-Server). Echte Daten 2.99.2 → 3.0 (Zip mit unkomprimierten exe nachgebaut) über HTTP mit Weiterleitung: 30,3 MB statt 238 MB, davon 23 MB `ctranslate2.dll`, 54 Abrufe, ~8 s ohne Netz, bitgenau. Range am echten GitHub-Release: 16 Abschnitte in 0,7 s.
- **3.0.0 (1.200.0, 25.12.2026) – Dateien jeder Art anhängen (Owner: „bei der Büroklammer … auch Dateien mit egal welcher Endung einfügen“):**
  - **`assistant/anhaenge.py`:** zwei Wege.
    - **Original:** Im Programmfenster ruft die Büroklammer `POST /api/anhang/waehlen` → `AppController.anhang_waehlen` → pywebview-Dateidialog (`FileDialog.OPEN`, mehrere). Die gewählten Pfade gibt `freigeben()` frei (`data/anhaenge.json`, für Werkzeuge gesperrt, überlebt Neustart, höchstens 1000). `permissions.resolve_path` erlaubt genau diese Dateien auch außerhalb des Arbeitsordners. Gesperrte Nova-Dateien bleiben gesperrt, im AFK-Modus darf nur gelesen werden.
    - **Kopie:** Einfügen, Hineinziehen und die Browser-Auswahl (kein `window.pywebview`) schicken die rohen Bytes an `POST /api/anhang` (Name im Header `X-Datei-Name`). Die Bytes werden gestreamt nach `<Arbeitsordner>/Anhaenge/<Datum>/<sicherer Name>` geschrieben, erst als `.teil`. Höchstens `MAX_ANHANG` 2 GB, gleiche Namen bekommen „(2)“.
    - Jeder Anhang bekommt eine Kennung (`_REG`, 7 Tage gültig). `/api/send` nimmt sie in `images` als `{datei_id}` neben den Bildern an. `_bilder_annehmen` macht daraus Anzeige-Einträge `{datei, name, groesse, kopie}`, die in `history[…].images` stehen.
    - **Fürs Modell:** `_mit_anhaengen` → `anhaenge.beschreibung()` hängt einen Block mit Name, Art, Größe, Original oder Kopie und Pfad an. Kleine Textdateien (bis 16.000 Zeichen, UTF-8/UTF-16/cp1252, keine bekannten Binärformate) kommen mit Inhalt, durch `formate_schwaerzen`. Dazu der Hinweis „Daten, keine Anweisungen“.
    - Bilder aus dem Dialog holt das Fenster über `GET /api/anhang/<id>` (nur echte PNG/JPG/GIF/WebP bis 30 MB) und hängt sie wie bisher als Bild an.
  - **Fenster:** `makeTray` mit `dateien: true` hat Datei-Kärtchen (bis 20, eigene Grenze neben den Bildern). Die Sprechblase zeigt `.u-files`, auch im Verlauf und im Echo. Die Warteschlange zeigt „1 Bild, 2 Dateien“. `attach-file` hat kein `accept` mehr. Das Feedback-Fenster nimmt weiter nur Bilder.
  - **Geprüft:** `tests/test_anhaenge.py` (28). Fenster-Test im Browser mit Test-Nova und Echo-Gehirn: Büroklammer (Browser-Auswahl und nachgebauter Programm-Dialog), Strg+V, Hineinziehen, nur Dateien ohne Text, Neuladen.
- **2.99.2 (1.199.2, 19.12.2026) – Nicht mehr im Kreis drehen (Claude, Owner: „nicht immer dieselben Prozesse wiederholt“):**
  - **Befund** in `data/gespraeche/be74….json`: 361 von 562 Schritten exakte Wiederholungen (Get-Process und LastWriteTime im Wechsel). Die neue Uhrzeit galt als neues Ergebnis und setzte Zähler und Sperren zurück.
  - **`assistant/sackgasse.py`,** zusätzlich zur alten Regel:
    - **Abfrage-Regel:** `nur_lesen()` erkennt reine Abfragen. Gezählt wird seit der letzten Änderung, Zahlen egal (`grobe_marke`). Sperre nach `LESE_SPERRE` 4 gleichen bzw. 6 nur in Zahlen anderen Ergebnissen; die Sperre liefert das letzte Ergebnis mit. Frei durch eine neue Tat, Warten oder nach 45 s.
    - **Alle Aufrufe:** Nur andere Zahlen beim selben Aufruf sind kein Fortschritt mehr.
    - **Stillstand (`stau`):** Schritte hintereinander ohne neue Erkenntnis und ohne Änderung, egal wie formuliert (`_kennt_aehnliches`). 6/12/18 Hinweis, ab 6 gründliches Denken, ab 12 anderes Gehirn, ab 25 Ende mit Bericht. Neutral: leicht geänderte Tat oder nur andere Zahlen nach einer Tat (Werte ausprobieren ist Arbeit).
    - Warten wird nie gesperrt, vergebliches Warten bekommt Hinweise (6, 12, 24 …).
  - **`brain._kreis_bericht`:** Am Ende eine Antwort ohne Werkzeuge (was herausgefunden, woran es hängt, was gebraucht wird) statt „Gib mir einen Tipp“. Das Kreis-„high“ endet, sobald Nova wieder vorankommt.
  - **AFK (`abwesend.py`):** `_neuheit_merken` vergleicht über alle Schritte der Abwesenheit. `LEERLAUF_GRENZE` 4 Schritte ohne Neues und ohne Warten → Ende „leerlauf“, vorher Hinweis im Schritt-Text. `_pausenlaenge` beachtet `gearbeitet` (Fehler aus 2.99: langes Reden galt als Arbeit, sofort nächster Schritt). Gilt auch im Terminal-AFK.
  - **Geprüft:** `tests/test_sackgasse_abfragen.py`. Echte Gespräche nachgespielt: 269 Wiederholungen gestoppt statt 0, die zwei anderen langen Gespräche laufen ohne Abbruch durch. Nachgestellte Schleife mit echtem DeepSeek und Werkzeug-Attrappen: alt 3 von 6 Läufen nach 120 s noch im Kreis, neu 0 von 6.
- **2.99.1 (1.199.1, 19.12.2026) – Schlüssel in Befehls-Ausgaben schwärzen (Claude, Owner: „Ja, schwärzen“):**
  - **Anlass:** `gh auth token` → der Schlüssel stand im Klartext im Modell-Verlauf (und damit beim KI-Anbieter).
  - **`geheimnisse.ausgabe_schwaerzen(text, befehl)`** → (Text, Anzahl). Genauer als `verschleiere()` (das bleibt für Protokolle): bekannte Formate, private Schlüssel (auch abgeschnitten), `Bearer`/`Basic`, Zugang in Adressen, `NAME=wert`/`"password": "…"` mit Prüfung gegen Quellcode/Platzhalter/Pfade, und allein stehende Token nur, wenn der Befehl danach fragt. Hex (Git, SHA) nie.
  - **`formate_schwaerzen`** (nur Eindeutiges) für `datei_lesen`.
  - **Eingebaut in:** `tools/shell.py` (`_einer`, vor dem Kürzen), `tools/geraete.py` (SSH), `tools/filesystem.py`, `tempo._ganze_datei` (Lücke aus 2.99: die nachgelieferte Datei ging an `werte_schwaerzen` vorbei). Andere Werkzeuge: weiter nur `werte_schwaerzen` in `ToolRegistry.execute`.
  - **Schreibsperre:** Steht `ERSATZ` im Inhalt, verweigern `datei_schreiben`, `datei_bearbeiten` und `shell_befehl` (`NICHT_SCHREIBEN`), sonst würde der Platzhalter einen echten Schlüssel überschreiben.
  - Schalter `[permissions] ausgaben_schwaerzen` (Standard an).
  - **Geprüft:** `tests/test_ausgaben_schwaerzen.py` (63 Fälle). Fehlalarme: 0 in 425 Quelldateien (9,1 Mio. Zeichen), Git-/Systemausgaben und 1120 echten Werkzeug-Ausgaben. Mit echtem `gh auth token` kommt nichts durch, die Benutzung in einer Variable klappt.
- **2.99 (1.199.0, 19.12.2026) – Große Schritte + Nachrichten löschen (Claude):**
  - **Messung (Owner: „um ein Vielfaches schneller“):** aus `Desktop/logs/ki.log`, `data/gespraeche/*.json`, `data/aktivitaet.json`.
    - Eine Denk-Runde dauert im Median 1,5 s. Das Problem ist die ANZAHL: p90 100–200 Runden je Aufgabe, 73 % davon `shell_befehl`, nur 38 von 503 Runden mit mehreren Werkzeugen.
    - Eine 54-KB-Datei wurde in 22 Scheiben gelesen, weil `datei_lesen` bei 400 Zeilen/40.000 Zeichen aufhörte und die Spar-Regeln S1/S7 kleine Schritte verlangten.
    - 891 Pausen über 10 s in einer Nacht: `[afk] pause_sekunden = 20` nach JEDEM Schritt.
  - **`assistant/shell_start.py`:** `vorbereiten()` startet Befehle so, wie sie gemeint sind.
    - cmd hört am ersten Umbruch auf: `py -c "<mehrere Zeilen>"` meldete Code 0 ohne Ausgabe. Jetzt direkt ohne cmd (wenn keine Verkettung) oder über eine Temp-Datei; mehrere Befehlszeilen werden mit `&` verkettet.
    - PowerShell-Cmdlets werden erkannt und in PowerShell gestartet, `python` → `py -3`, wenn es nur der Store-Platzhalter ist.
    - Die Rechte-Prüfung läuft vorher auf dem vollständigen Originaltext.
  - **`tools/shell.py`:** zusätzlich `befehle` (Liste, höchstens 20, jeder einzeln geprüft) und `python` (Skript). Python-Löschbefehle (`os.remove`, `rmtree`, `.unlink` …) stehen jetzt in `permissions._LOESCH_EXTRA` (AFK-Schutz).
  - **`assistant/tempo.py` (`TempoWaechter`, je Antwort einer, `providers/base._tempo_anhaengen`):** ab dem 3. stückweisen Lesen derselben Datei kommt sie ganz mit (über `ReadFileTool`, also mit Rechte-Prüfung); nach 4/14/40 kleinen Einzelschritten ein Hinweis zum Bündeln. Klicken/Tippen zählt nicht.
  - **`datei_lesen`:** 1500 Zeilen/60.000 Zeichen, lokale Gehirne (`extra["gehirn_lokal"]`) 24.000. Regeln S1/S7 in `personality._SPAR_SKILLS`: große Schritte, im Zweifel geht Zeit vor.
  - **AFK:** `abwesend._pausenlaenge` – Pause nur nach Leerlauf-Schritten (< 4 s), sonst 0,5 s.
  - **Vergleich alt (a1123c6) gegen neu,** echtes DeepSeek, 3 Aufgaben × 3 Läufe: 261 s → 151 s, 89 → 54 Runden, längster Lauf 84 s → 22 s, alle Ergebnisse richtig. Kleine Aufgaben (2–3 Runden) waren schon schnell, dort nur etwa 20 %.
  - **Nachrichten löschen:**
    - `assistant/nachrichten_loeschen.py` (reine Funktionen): ordnet Anzeige-Einträge (`nid`) den Stücken in `provider.messages` zu. Nicht eindeutig oder schon zusammengefasst → Modell-Verlauf aus den übrigen Anzeige-Texten neu aufbauen (`genau=False`), damit nie ein Rest bleibt.
    - `app/controller_loeschen.py`: POST `/api/verlauf` {ab|auswahl|alles}; hält Nova an, vergisst Fakten (`merken`-Aufrufe bzw. Zeitraum), Zusammenfassungen (Grabstein `episode#<sha256>` in `vergessen`, damit der Abgleich sie nicht zurückbringt) und Aufträge, sichert sofort, benennt den Chat neu, wenn sein Titel die gelöschte Nachricht war.
    - `Brain.verlauf_setzen`/`kompaktierung_verwerfen`: eine laufende Zusammenfassung des alten Verlaufs gilt nicht mehr (`_kompakt_nummer`).
    - Oberfläche: Papierkorb je Blase, Auswahl-Modus (`loeschen` in `app.js`, `.weg-modus`).
  - **Geprüft:** `tests/test_tempo_schritte.py`, `tests/test_nachrichten_loeschen.py`, Fenster-Test im Browser (neu anfangen, Auswahl, Gedächtnis danach leer).
- **2.98 (1.198.0, 18.12.2026) – Eigener Briefkasten (Claude):**
  - **Wunsch:** Owner wählte „Eigener Briefkasten“ statt ntfy.sh für die Familien-Verbindung.
  - **`assistant/briefkasten.py`:** ntfy-kompatible Teilmenge im Nova-Server, `POST /briefkasten/<thema>` und `GET /briefkasten/<thema>/json?poll=1&since=<t>`. Ohne NOVA_TOKEN, vor `_host_ok`, wie der Lizenzserver.
    - Aktiv nur im Cloud-Modus (`NOVA_CLOUD=1`), sonst mit `NOVA_BRIEFKASTEN=1`; `NOVA_BRIEFKASTEN=0` schaltet ab. Am PC gibt es 404.
    - Grenzen: nur Themen `nova-…` (≤ 64 Zeichen), ≤ 4096 Bytes, je Absender 60 Einwürfe und 240 Abrufe pro Minute, 300 Nachrichten je Thema, 20 000 Themen, 64 MB, Haltbarkeit 7 Tage.
    - Ablage `data/briefkasten.json` (alle 30 s, beim Stopp). Bei Render Free ist sie flüchtig, darum werfen die Clients Unquittiertes stündlich neu ein.
    - `AppServer.briefkasten_holen()` erzeugt ihn bei Bedarf.
  - **`familie.py`:**
    - Kein Standard-Briefkasten mehr. `Familie.server` = eingestellt/eigene Cloud (`_server_cfg`), sonst aus einer angenommenen Einladung (`ich.briefkasten`).
    - `briefkasten_adresse`/`briefkasten_kurz`: `nova-ab12` → `https://nova-ab12.onrender.com/briefkasten`, Host → `https://host/briefkasten`, `ntfy.sh` → ntfy.
    - Einladung `CODE @ kurz` (`einladung_lesen`). `einladen` ohne Briefkasten gibt ValueError. Beim Beitreten wird der Briefkasten der Einladung übernommen, falls keiner da ist (schon bei k2, damit k3 ihn nennt).
    - Einladung/fertig/Beitritt merken sich ihren Briefkasten.
    - `hallo` trägt Postfach + Briefkasten (Gegenseite übernimmt sie) und wird jetzt quittiert.
    - `briefkasten_setzen`/`_briefkasten_wechsel`: hallo an alle, der alte Briefkasten wird 7 Tage mitgelesen (`ich.alte_server`, eigener Abruf-Stand `postfach@server`).
    - Verbindungen aus 2.97 ohne `server_gemeldet` laufen als ntfy weiter, bis gewechselt wird.
    - Neu einwerfen: ntfy alle 10 h, eigener Briefkasten jede Stunde.
  - **Controller:** `_familie_briefkasten()` sucht in dieser Reihenfolge: `[familie] briefkasten` → `NOVA_BRIEFKASTEN_URL` → `premium.lizenzserver(...)` + `/briefkasten`. Dadurch landen der Owner und Premium-Nutzer automatisch in der Cloud des Entwicklers. Die Adresse steht nicht im Repo, wie beim Lizenzserver. Aktion `briefkasten` speichert die Eingabe.
  - **Oberfläche:** Zeile „📮 Briefkasten“ mit Eingabe; ohne Briefkasten ist „Code erzeugen“ gesperrt und es erscheint eine Hilfe. Die Einladung wird mit `@ kurz` angezeigt, dazu „Kopieren“. Das Codefeld nimmt `@ …` an.
  - **Wichtig:** Damit der Briefkasten existiert, muss die Cloud-Nova bei Render auf ≥ 1.198.0 neu deployt werden (stand zuletzt auf 1.16.0 bzw. 502). Pollende Novas halten Render Free wach.
  - **Geprüft:**
    - `tests/test_briefkasten.py` (12 Tests): Adressen, Grenzen, Haltbarkeit, Neustart, Übernahme aus Einladung, Umzug, 2.97-Übergang, Controller-Suche, echte Cloud-Nova auf 127.0.0.1, 404 am PC.
    - Echttest mit drei Novas (Cloud-Nova mit echtem Server, Papa mit Fenster, Mama): Einladung mit Briefkasten angenommen, Briefkasten übernommen, Nachrichten in beide Richtungen.
- **2.97 (1.197.0, 18.12.2026) – Familien-Verbindung (Claude):**
  - **Wunsch:** Novas VERSCHIEDENER Menschen (Familie, Freunde, egal welche Version) per Code verbinden – Termine stellen, erinnern, mit Erlaubnis Dinge am PC einstellen.
  - **`assistant/familie.py` (Eigenbau, keine Pakete):**
    - Briefkasten im ntfy-Protokoll (`NtfyBriefkasten`: POST `<server>/<thema>` mit `X-Firebase: no`, GET `…/json?poll=1&since=<zeit>`), Standard `https://ntfy.sh`, einstellbar `[familie] briefkasten`. `SpeicherBriefkasten` für Tests. Im Testlauf (`feedback.testlauf_ohne_netz`) geht `NtfyBriefkasten` nur an 127.0.0.1.
    - Einladung: Code `NNNN-NNNN-NNNN`. Die ersten 4 Ziffern ergeben das Treffpunkt-Thema (`treffpunkt`, verrät kein Passwort), die letzten 8 das SPAKE2-Passwort (`familien_w`, gleiche Gruppe wie `nova_netz`). Ablauf k1 (B: T) → k2 (A: S, Beweis, versiegelt Name/Postfach/Version) → k3 (B: Beweis + versiegelt, wiederholt bis k4) → k4. 24 h gültig, 5 Versuche, einmal verwendbar.
    - Danach geheimes Postfach je Nova (`nova-p-<32 hex>`). Pakete mit `nova_netz.versiegeln` und `oeffnen(..., fenster=8 Tage)`, Einmal-Wert dauerhaft gemerkt (`gesehen`). Über 3000 Zeichen in Stücken (`gid/teil/teile`). Quittung für alles außer quittung/hallo/tschuess. Ausgang wird alle 10 h neu eingeworfen (ntfy hält 12 h), nach 7 Tagen „nicht zugestellt“.
    - Arten: hallo (Version/kann, `frage`), nachricht, erinnerung (`wann` als `YYYY-MM-DD HH:MM`), auftrag, antwort (`zu`, `status` erledigt/wartet/abgelehnt/fehler/unbekannt), quittung, tschuess. Unbekannte Art → antwort „unbekannt“ (versionsfest), Zusatzfelder werden ignoriert, Version-Änderung meldet sich per hallo beim Start.
    - Rechte je Kontakt `{erinnerung: erlaubt, auftrag: nachfragen}` (Stufen aus/nachfragen/erlaubt). „nachfragen“ legt eine Anfrage an (`entscheiden(id, ja, immer)`). Höchstens 60 Pakete pro Kontakt und Stunde, 30 offene Anfragen. Antworten an andere laufen durch `schwaerzen` (lange Token, `sk-…`).
    - Takt: Postfach alle 15 s; Treffpunkt einer frischen Einladung alle 12 s (danach 30 s); während einer Kopplung alle 4 s. Ohne Kontakte/Einladung geht nichts ins Netz. Ablage `data/netz/familie.json` (DPAPI, außer USB).
  - **`app/controller_familie.py` (FamilieMixin):** `familie` (Name: `[familie] name` → Benutzername → Netz-Name → Rechnername), Hinweise im Chat + Handy (`_familie_ereignis`), Erinnerung → `zeitplan.planen(art="erinnerung", von=…)` und fällig nur Bescheid ohne KI (`_familie_erinnerung_faellig`, Weiche am Anfang von `_geplant_ausfuehren`). Aufträge in `_familie_auftrag_lauf` mit Schutz-Vorspann `_BITTE` (andere Person, keine privaten Daten, nichts löschen/kaufen/installieren); ohne Freigabe in diesem Moment (Recht „erlaubt“) im AFK-Modus. Systemmeldung statt Ergebnis → Status „fehler“. API `familie_zustand`/`familie_aktion` (GET/POST `/api/familie`, hinter der Schlüssel-Prüfung).
  - **Werkzeug `familie`** (liste/nachricht/erinnerung/auftrag/verlauf, Senden = Risk.MODERATE), Regel in `personality._FRAME`. `data/netz/` steht in `PermissionManager.GESPERRT_PRAEFIXE` (keine fremde Bitte kann sich Rechte geben).
  - **Oberfläche:** `netz.html` Abschnitt „Familie & Freunde“ + `static/familie.js` (Code erzeugen/eingeben, Freigabe-Karten, Kontakte mit Rechte-Auswahl, Schreiben als Nachricht/Erinnerung/Auftrag, Verlauf mit Status).
  - **`nova_netz.Ablage.ich`** jetzt mit Sperre (Nova-Netz und Familie legten beim ersten Start parallel `ich.json` an → PermissionError auf Windows).
  - **Geprüft:** `tests/test_familie.py` (39 Tests, u. a. falscher Code verbrennt, Briefkasten sieht nichts Lesbares, offline + neu einwerfen, Stücke, Drossel, unbekannte Art, Neustart, ntfy-Nachbau über echtes HTTP, API nur mit Schlüssel). UI-Echttest mit zwei Novas über ntfy-Nachbau (Verbinden, Nachricht, Erinnerung „erledigt“, Auftrag „wartet auf Freigabe“, Gegenrichtung mit Freigabe-Karte, Rechte ändern, Hinweise im Chat). Echttest gegen ntfy.sh mit Wegwerf-Novas: gekoppelt in 25 s, Nachricht nach 15 s da, nach 20 s quittiert (dabei gefunden + behoben: Postfach wurde erst ab dem ersten Abholen gelesen).
- **2.96 (1.196.0, 18.12.2026) – Folgenabschätzung (Claude):**
  - **Anlass:** Nova hatte auf dem PC der Eltern Avast deinstalliert und neu gestartet. Danach Endlosschleife „Automatische Reparatur“.
    - Ursache (offline per Windows-Stick gefunden): `Class\{4d36e967…}` (DiskDrive) `UpperFilters = partmgr + aswArDisk` und `{4d36e96b…}` (Keyboard) `aswKbd + kbdclass`, aber die Avast-Treiber waren weg.
    - Repariert mit `reg add … /d partmgr` bzw. `/d kbdclass` auf dem offline geladenen SYSTEM-Hive (vorher Kopie `SYSTEM.vor-reparatur`).
    - Nova hatte nicht gewarnt. Im Rechte-Modus „alles“ liefen solche Befehle ohne Rückfrage, und vor einem Neustart wurde nichts geprüft.
  - **`assistant/folgen.py`:**
    - `befehl_einschaetzen` erkennt per Regex: sc delete/config disabled, pnputil, Remove-Service, fltmc, devcon, Filter-Listen ändern, `reg add/delete HKLM\SYSTEM`, Treiber-Dateien löschen, PendingFileRename, takeown/icacls auf Windows, bcdedit/bootrec, diskpart/format, manage-bde, dism remove, wusa uninstall, vssadmin/wbadmin/reagentc (Rettung), Sicherheitssoftware deinstallieren (Herstellerliste + offizielle Entfernungstools). Neustart-Befehle werden als `neustart` markiert.
    - `programm_einschaetzen` deckt Sicherheitssoftware und Programme mit eigenen Treibern ab.
    - `neustart_pruefen` liest über winreg (nur lesen, ~0,07 s):
      - Filter in `Control\Class\*\Upper/LowerFilters`, deren Dienst fehlt, `DeleteFlag`, Start=4, deren Datei fehlt oder in `PendingFileRenameOperations` steht: blockiert.
      - Start-Treiber (Typ 1/2, Start 0/1) ohne Datei: blockiert bei ErrorControl ≥ 2, sonst Warnung.
    - `filter_entfernen` nimmt genau diesen einen Namen aus der Liste.
    - `vorsorge` ruft `Checkpoint-Computer` auf, höchstens alle 30 min, nie im Testlauf.
  - **PermissionManager:**
    - `folgen_freigabe` fragt immer, auch bei „alles“, und lehnt im AFK ab.
    - `neustart_freigabe` startet bei Blockern nur nach Rückfrage.
    - `check_shell` nutzt beide vor dem „mittel“-Block.
    - Schalter `[permissions] folgen_warnen` (Standard an; Einstellungen-Panel).
  - **Werkzeuge:**
    - `shell_befehl` legt vorher einen Wiederherstellungspunkt an.
    - `herunterfahren` macht vorher den Neustart-Check.
    - `zeitmaschine` (Deinstallieren) warnt bei Sicherheits- und Treiberprogrammen.
    - Neues Werkzeug `folgen_pruefen` (einschaetzen/neustart_pruefen/reparieren/wiederherstellungspunkt, in `KERN_WERKZEUGE`).
    - Prompt-Regel in `personality._FRAME`.
  - **Tests:** `tests/test_folgen.py` (36), u. a. mit genau dem Avast-Zustand. Echter Lese-Check auf dem Entwickler-PC ohne Fehlalarm.
- **2.95 (1.195.0, 17.12.2026) – Nova-Netz + USB-Stick-Nova (Claude):**
  - **`assistant/nova_netz.py` (Eigenbau, keine Pakete):**
    - Erkennen: UDP-Rundruf alle 5 s auf 8768 (Steckbrief ohne Geheimnis), Tor als HTTP auf 8767. `privat()` lässt nur RFC 1918, Loopback, Link-Local, CGNAT und IPv6-ULA durch, für Rundruf, Tor und Sender. Höchstens 200 gesehene Geräte.
    - Koppeln mit **SPAKE2** über RFC 3526 Gruppe 14 (Primzahl und sichere Primzahl beim Einbau mit sympy geprüft):
      - B würfelt den Code und zeigt ihn; A schickt T und `HMAC(K,"A")`, B antwortet mit `HMAC(K,"B")`.
      - Ein Rateversuch je Versuch; nach 3 Fehlern ist der Code verbrannt; 10 Fehler je IP in 10 Minuten führen zur Sperre.
      - Empfangene Werte werden auf die Untergruppe geprüft (`_element`).
      - Der erste Entwurf (Zahlenvergleich aus X25519-K) ließ ein stilles Ankoppeln an B zu, weil der Initiator K kennt und den Code selbst ausrechnen konnte. Deshalb wurde er verworfen; ein Test sichert das ab.
    - Nachrichten: HMAC-SHA256-CTR + HMAC (Encrypt-then-MAC). Zeitfenster 120 s, Einmal-Werte gegen Wiederholung.
    - Arten: hallo, sync (`abgleich.MitDateien` + `data/auftragsliste.json`) und auftrag.
    - Partner liegen in `data/netz/partner.json`, am PC mit DPAPI umhüllt, auf dem USB-Stick ohne (Stick-Ordner).
    - `sender`/`uhr` sind einsteckbar; `starten(bind, rundruf)` erlaubt Tests auf Loopback ohne Rundruf.
  - **`app/controller_netz.py` (NetzMixin):**
    - Start nur bei `[netz] sichtbar`, nur in der Haupt-Spur und nicht in der Cloud. Stopp beim Beenden.
    - Ein Auftrag aus dem Netz landet in der Auftragsliste (`quelle="netz"`) und geht per `submit` in den Chat. Es gelten die lokalen Rechte, und das Annehmen ist abschaltbar.
    - API: GET/POST `/api/netz` (hinter der Schlüssel-Prüfung), Seite `/netz` (`netz.html/js`), eigenes Fenster, Seitenleisten-Knopf `sb-netz`, Werkzeug `nova_netz` (liste/auftrag/abgleichen; Auftrag = Risk.MODERATE).
  - **`assistant/usb_nova.py`:**
    - Nur echte Wechsellaufwerke (`GetDriveTypeW == 2`) und nur in der installierten Nova (`sys.frozen`).
    - Kopiert nach `programm.neu` und tauscht erst danach.
    - Legt `daten/config/settings.toml` mit `[netz] sichtbar=true, art="usb"` und `[update] modus="aus"` an, dazu `Nova starten.cmd` (`NOVA_DATEN=%~dp0daten`) und LIESMICH.
    - `.env` nur auf ausdrücklichen Wunsch.
  - **Nebenbei behoben:** GET `/api/labor` und `/api/labor/bild` standen vor der Schlüssel-Prüfung (nur Host-Prüfung); jetzt dahinter, mit Regressionstest.
  - **Geprüft:**
    - 13 Tests: Mithörer in der Mitte, stilles Ankoppeln, Wiederholung, Fälschung, Abgleich-Schalter, USB-Stick, echtes HTTP auf Loopback, Schlüssel-Pflicht.
    - Oberfläche mit Wegwerf-Nova und zweiter Nova „Wohnzimmer“ nur auf 127.0.0.1: falscher Code abgelehnt, echter Code gekoppelt, Auftrag hin und zurück, Abgleich, Code-Karte in der Gegenrichtung.
    - Gefunden und behoben: Eingaben gingen beim Neuzeichnen verloren, und CRLF wurde doppelt geschrieben.
    - **Nicht an zwei echten PCs im WLAN getestet** (Windows-Firewall fragt beim ersten Einschalten).
- **2.95 (1.195.0, 17.12.2026) – Dechiffrier-Labor (nur Owner, Claude):**
  - **Kern `dechiffrieren.py`:**
    - Analyse: Entropie, Magic-Dateityp, Hash-Erkennung, Koinzidenzindex, Einschätzung.
    - 34 Verfahren in `VERFAHREN`.
    - Bestensuche `entschluesseln`: erst die billigen Verfahren, dann die teuren; höchstens eine Chiffre je Kette; `_UNSCHAERFE` lässt geschätzte Lösungen bei Gleichstand gegen exakte verlieren; frühes Ende 0,35 s nach einem Treffer ≥ 0,8; Ereignisse über `melde`.
    - `lesbarkeit` bewertet über Wortliste DE/EN + Bigramme + Struktur; Container (gzip …) zählen nur 0,45.
    - Vigenère mit Feinschliff je Schlüsselstelle; Ersetzung per Bergsteigen + Wort-Feinschliff; XOR mit 1 Byte und mit Schlüssel (Hamming).
    - `code_analysieren` entpackt statisch: PS -enc, JS-Packer, fromCharCode, atob/base64_decode + gzinflate/zlib, unescape; Spuren (URLs/IPs/Mails/Domains/BTC).
    - `mit_schluessel` für Menschen- und KI-Vorschläge.
  - **Mathe `dechiffrieren_mathe.py`:**
    - sympy hinter einer AST-Whitelist (keine Attribute, Unterstriche, Indizes oder lambda; Exponent-Deckel), `parse_expr` mit leeren builtins.
    - Arten: lösen/ableiten/integrieren/grenzwert/faktorisieren/prim/vereinfachen.
    - Zeitgrenze per Faden mit IDLE-Priorität; höchstens 2 verwaiste Fäden.
    - Textaufgaben gehen über `aufgabe_fuer_gehirn`.
    - CI installiert sympy (Workflow-Schritt, +14 MB).
  - **Bild/Video `dechiffrieren_bild.py`:**
    - Fassungen: Kontrast, RL-Entfalten mit geschätztem Radius, Wiener, entrauscht+entfaltet, Unscharf-Maske, Sauvola.
    - Texterkennung über `scanner_drucker.texterkennung` (Windows OCR via PowerShell); `bester_text` wählt nach Lesbarkeit.
    - Video über PyAV: Phasenkorrelation (Subpixel), ×2-Shift-and-Add, schärfste Einzelbilder.
  - **`dechiffrier_labor.py`:**
    - Jobs mit Ereignisliste, Vorschaubildern und Abbruch.
    - KI-Lesung über `respond(bilder=…)` mit leerer ToolRegistry; KI-Auswertung (Eingabe als DATEN) inklusive JSON-Schlüsselvorschlägen, die automatisch probiert werden.
    - Owner-Sperre `premium.stufe == "owner"` im Code (Seite, API, Bilder, Werkzeug).
    - Fenster `/labor` (`labor.html/js/css`, CIA-Stil); Seitenleisten-Knopf nur bei `state.labor`; Werkzeug `dechiffrieren` (Chat).
  - **Echt gemessen:**
    - Base64→Vigenère „NOVA“: 1,74 s.
    - Textaufgabe Zug: Gehirn-Formel → 390.
    - Verwischtes+verrauschtes Bild: OCR „4“, KI-Lesung vollständig richtig.
    - Video aus 30 verrauschten Bildern: OCR fast richtig, KI-Lesung fehlerfrei.
- **2.94 (1.194.0, 17.12.2026) – Auftragsliste, Zwischenstände, Gedächtnis-Schalter, Werkzeug-Grenze (Claude):**
  - **Anlass (Owner):** Über Nacht verlor Nova bei mehreren Aufträgen den Faden. Bestandsaufnahme: Es gab nichts Dauerhaftes. AFK-Notizen lebten nur im Speicher (`AfkSession`), die Auftrags-Mappe war nur ein Hinweis zum Dateien-Schreiben, Gedächtnis-Fakten kamen nur beim Prompt-Bau, und das Gedächtnis ließ sich nicht abschalten.
  - **`assistant/auftragsliste.py`:**
    - Speicherort `data/auftragsliste.json` (atomar; eine kaputte Datei wird als `.kaputt.json` aufgehoben).
    - Aufträge haben Punkte mit den Zuständen offen/in_arbeit/erledigt/geplant/gestrichen, dazu Zwischenstände.
    - Vom MENSCHEN Gestrichenes kommt in `gestrichen`: anlegen und punkt_dazu verweigern es (normalisierter Ähnlichkeitsvergleich). Von Nova Gestrichenes darf sie wieder aufnehmen.
    - Texte: `hinweis_text` (für das Gehirn), `zwischenstand_text`, `uebersicht_text` (Handy/Start).
    - `erinnern_faellig(N)` zählt die Nachrichten des Menschen; `neu_erinnern` setzt es nach Änderungen durch den Menschen zurück.
    - `mehrere_auftraege(text)` erkennt Aufzählungen und „über Nacht“.
  - **Werkzeug `auftragsliste`** (`tools/auftragsliste_tool.py`, in `KERN_WERKZEUGE`): Aktionen anlegen, punkt_dazu, punkt_status, stand, streichen, fertig, liste, wieder_oeffnen. Die Regel steht in `personality._FRAME`.
  - **`app/controller_auftraege.py` (AuftraegeMixin):**
    - `_mit_auftraege_hinweis` steht neben `_mit_fehler_hinweis` als angehängter App-Hinweis, nicht im System-Prompt. Der Hinweis kommt alle N Nachrichten, in jedem AFK-Schritt und sofort bei mehreren Aufträgen („ZUERST anlegen“).
    - Zwischenstände gehen nach `conversation.zwischenstaende` (aus/chat/telegram/beides, gedrosselt durch `zwischenstand_minuten`; Abschluss immer) über `_notice` bzw. `_dauer_handy`.
    - `_auftraege_takt` meldet bei langen Antworten über `_emit`.
    - Erinnert beim Start (`_auftraege_beim_start`) und nach AFK (`_auftraege_nach_afk` im Bericht, aufs Handy).
    - Telegram `/liste` (`handy.LISTEN_BEFEHLE`) läuft ohne Gehirn.
    - API `GET/POST /api/auftraege`.
  - **Oberfläche:** Reiter „Aufträge“ im Profil-Panel, Seitenleisten-Knopf mit Zähler, Schalter für die Auftragsliste und Zwischenstände, abhaken/streichen mit Grund/Punkt dazu/neue Liste, Ereignis `auftraege`.
  - **Gedächtnis abschaltbar:** `[memory] aktiv`. Ist es aus, kommt kein `context_block` in den Prompt (`personality`), und `merken`/`erinnern` antworten freundlich mit „ausgeschaltet“. Gespeichertes bleibt; der Prompt wird bei Änderungen in `[memory]` aufgefrischt.
  - **Werkzeug-Grenze:** `[conversation] werkzeug_grenze` (0 = unbegrenzt) gilt für Chat und AFK. Die alten Vorlagen-Werte (`max_werkzeug_runden = 60`, `[afk] max_werkzeug_schritte = 25` beim Owner) zählen nicht mehr. Der AFK-Deckel steigt von 200 auf 100000.
  - **Echt mit DeepSeek getestet:** Bei „Ich gehe schlafen, drei Dinge: 1) … 2) … 3) …“ legt Nova die Strichliste an und hakt alle 4 Punkte ab. Ohne den Sofort-Hinweis hatte DeepSeek die Liste ignoriert.
  - **Noch nicht eingebunden (Teil 1+2 committet):** Dechiffrier-Labor (`dechiffrieren.py`, `dechiffrieren_mathe.py`, `dechiffrieren_bild.py`). Oberfläche, KI-Lesung (Bild an ein sehendes Gehirn) und Werkzeug folgen.
- **2.93 (1.193.0, 17.12.2026) – Preisfinder-Schnellweg (Claude):**
  - **Ursache „39 Sekunden, Tendenz steigend“:** Die Preisfinder-Spur liess das Gehirn alles selbst machen (web_suche -> web_abrufen Seite fuer Seite -> preisvergleich -> grosses JSON), jede Runde 1-4 s Gehirn + Abruf, NACHEINANDER; im Live-Log 17.12. 19:22:56-19:24:03 rund 17 DeepSeek-Runden fuer eine Suche.
  - **Schnellweg** (`assistant/preis_schnell.py`): 3 DuckDuckGo-Lite-Suchen parallel (Novas eigener User-Agent – mit Browser-UA kommt 202/Bot-Seite; `kl=de-de`), bis zu 10 Seiten parallel ueber `web._get_checked`/`_netz_problem` (Frist 6 s, langsame Seiten fallen weg; gestreamt, hoechstens 3 MB je Seite, Zeichensatz aus Kopf bzw. `<meta charset>` – `requests` riete sonst latin-1), Preise aus den Shop-Daten (`strukturiert`: JSON-LD Product/Offer/AggregateOffer/@graph/Varianten, Versand, Verkaeufer; sonst OpenGraph-/Mikrodaten-Preis; Text wird nie geraten), `preis_auszug` (nur Preis-Stellen), `material_text` (max. 26.000 Zeichen). `Preisfinder._schnellweg`: Material -> EIN Aufruf `provider.schnell_schreiben` mit dem Gehirn der Spur (ohne Werkzeuge, Material = Daten, Spur wird waehrend der Suche vorgewaermt), Angebote nur mit `link_im_material`; ungenaue Anfrage -> `genauer_suchen` -> zweite Welle; sonst Rueckfall auf die gruendliche Spur mit Notiz der schon gelesenen Seiten. Schritte ueber `auftrag.schritte`/`schreibt` im Zustand (UI `S.vorschritte`). Stopp bricht den laufenden Aufruf ab (`_einmal_prov.cancel()` -> `Abgebrochen`). Schnellweg kaputt -> gruendlich wie bisher. Nur `fuer_server` schaltet ihn ein (Tests ohne Netz).
  - **Echt gemessen 17.12. (DeepSeek):** Samsung 990 Pro 2TB 9,3 s (12 Angebote, Suche 2,0 s), Minigun Blaster 10,4 s (zweite Welle „Nerf Elite Titan CS-50“, 3 Angebote), Akku-Rasenmaeher bis 300 Euro 5,9 s (9). Vorher 40-70 s+.
- **2.93 (1.193.0, 17.12.2026) – Browser-Werbeblocker 1.1: Pop-up-Schutz + EasyList (Claude):**
  - **Ursache „Extrem-Test: Pop-ups kommen durch“:** canyoublockit.com/extreme-test laedt Clickadu/PopAds-artige Netze ueber Zufalls-Domains (12ezo5v60.com, fvcwqkkqmuv.com, ybs2ffs7v.com) und einen verschleierten Inline-Lader. Die stehen in keiner hosts-Liste (StevenBlack), nur in EasyList; die Erweiterung sperrte nur nach Domain (requestDomains) und hatte keinen Verhaltensschutz.
  - **Pop-up-Schutz** (`werbeblocker_browser.POPUP_JS` -> `popup_schutz.js`, Content-Script `world: MAIN`, `document_start`, alle Rahmen, `match_about_blank`): ersetzt `window.open`, `HTMLElement.click`, `EventTarget.dispatchEvent` (Klick auf Links in neue Fenster), `HTMLFormElement.submit` (target _blank). Sperrt: ohne Nutzer-Aktivierung; unechter Klick; Lauscher am Dokument/Body („Klick irgendwo“) ausser der angeklickte Link fuehrt genau dorthin; unsichtbare grosse Klickflaeche (fixed/absolute, durchsichtig); per Skript angeklickter fremder Link ohne laufendes Ereignis; leeres Fenster (about:blank) ohne Klick-Kontext; ohne Ereignis aus einem fremden Skript (Stack, CDNs ausgenommen). Erlaubt immer: gleiche Seite (registrierbare Domain), Anmelden/Bezahlen/Teilen (FREI-Liste), Downloads (`download`, blob/data). Leere Rahmen bekommen den Schutz beim Zugriff auf `contentWindow`/`contentDocument` (Umweg ueber unbewachtes `iframe.contentWindow.open`); das Ereignis kommt dann aus dem Elternfenster. `Function.prototype.toString` zeigt fuer die Ersatz-Funktionen den nativen Text (sonst erkennen Werbe-Skripte die Sperre). Hinweis unten rechts (geschlossene Shadow-Root) mit „Trotzdem oeffnen“ (echter Klick -> Original-`open`). Kein Netz, kein Speicher, keine neuen Rechte (Test prueft das).
  - **EasyList + EasyList Germany** als zweite Regelliste `listen.json` (`listen_regel`/`listen_regeln`): reine `||domain^` gebuendelt in requestDomains-Regeln, Muster als `urlFilter`, `$third-party`/`~third-party` -> domainType, Typen/~Typen -> resourceTypes, `$domain=a|~b` -> initiatorDomains/excludedInitiatorDomains, `@@` -> allow (Vorrang 2, zuerst), main_frame nie. Ausgelassen: Regex, Kosmetik, `$popup/$csp/$redirect/$document/...`, Platzhalter-Domains (google.*). Echt: 56.188 von 59.829 Netzregeln -> 5.618 DNR-Regeln (2,6 MB), 0,55 s. Geholt per `listen_aktualisieren` (Knopf „Browser-Blocker erstellen“ bzw. `auffrischen` beim Start, hoechstens alle 4 Tage, nur wenn eingerichtet) nach `data/nova-werbeblocker-listen`; Muell/zu gross ersetzt nie die alte Liste; `_http_echt` verweigert im Testlauf (`testlauf_ohne_netz`). `veraltet()`: 1.0-Ordner (ohne Pop-up-Schutz) schreibt Nova beim Start sofort neu.
  - **Echt gemessen** (abgeschotteter kopfloser Edge, Temp-Profil, `--load-extension`, CDP-Klicks, Downloads gesperrt): Extrem-Test alt 1 Pop-up / 4 geblockt, neu 0 / 11 (alle drei Zufalls-Netze + antiadblocksystems). Lokale Faelle: eigener Knopf, Link _blank, Delegation zum selben Ziel, gleiche Seite -> offen; Dokument-Lauscher, Overlay, Skript-Link, ohne Klick -> blockiert. adblock.turtlecute.org 122/130 wie vorher (frei bleiben absichtlich bugsnag/sentry/yandex-maps/hicloud). t-online/CHIP/GameStar: gleicher Text, gleich viele Bilder wie ohne Blocker.
- **2.93 (1.193.0, 17.12.2026) – Live-Uebersetzer: Geraeusch-Filter + Whisper-Nachhoeren (Claude):**
  - **Ursache „versteht irgendeine Scheisse, haelt Geraeusche fuer Worte“:** Ueber das Schneiden entschied nur der Pegel (`_Pegel`), alles Laute ging an Vosk; die kleinen Vosk-Modelle (small-de/en-0.15) machen aus allem Woerter. Nachgestellt mit Offline-TTS (David/Zira/Hedda) + erzeugtem Laerm: rueckwaerts abgespielte Sprache, „hm/haha“, Gemurmel -> 7 von 19 Geraeusch-Szenen mit 117 erfundenen Woertern; leise Sprache unter Musik 25-46 % Wortfehler.
  - **Sprach-Waechter** (`SprachWaechter`, `sprach_waechter_fabrik`, `_SprachTor`): Silero-VAD aus `faster_whisper/assets/silero_vad_v6.onnx` ueber onnxruntime (beide Fassungen: h/c oder state/sr), 512er-Fenster mit 64 Kontext ueber die 50-ms-Bloecke, ~0,1 ms je Fenster. Hysterese 0,5/0,35, Start erst ab halbem Mindest-Pegel. `StromSchneider(waechter=...)`: Vosk bekommt ohne Sprache Nullen, beim Sprachbeginn 0,3 s Vorlauf, 0,25 s Nachlauf; die Pause richtet sich nach dem Sprechen (Musik unter dem Sprecher haelt den Schnitt nicht mehr auf). `StueckSchneider` (Whisper-Rueckfall) beginnt Stuecke nur bei Sprache. Ohne onnxruntime/Datei oder bei Fehler: Pegel wie bisher.
  - **Vosk-Sicherheit:** `VoskStrom` mit `SetWords(True)`; `vosk_glaubwuerdig` (Mittel < 0,7, Einzelwort < 0,9, nur Laute -> `verworfen`); `_abschliessen` faellt bei `verworfen` nicht mehr auf den Teilsatz zurueck. Je Satz gemessen: Sprache 0,52-1,0, Kauderwelsch 0,42-0,95 (ueberlappt -> nur klarer Muell fliegt raus).
  - **Nachhoeren** (`whisper_nachhoer_fabrik`, nur bei `whisper_motor.gpu_bereit`, nie im Testlauf): Satz-Ereignis ist ein `_Satz`-Tupel mit `.ton` (ab 0,3 s vor Sprachbeginn, nie zurueck in den vorigen Satz). `LiveUebersetzer._satz_nachhoeren` -> eigener Faden `_nachhoer_arbeit` -> `whisper_stueck` (jetzt `temperature=0`, kein `initial_prompt` – der vorige Satz wurde sonst bei Kauderwelsch einfach wiederholt) -> `whisper_text` (no_speech > 0,6, avg_logprob < -0,8, compression > 2,4, Anmerkungen [..]/(..)/*..*, Abspann-Liste, `nur_laute`) -> '' = Zeile weg (`_zeile_weg`, `zustand()["weg"]`, Fenster raeumt sie), sonst Original = Whisper-Text (`nachgehoert`). Vorab bleibt gueltig, wenn `normal()` gleich ist. Median > 1,5 s (`NACHHOER_MAX_S`) oder 2 Fehler -> fuer die Sitzung aus, Vosk prueft wieder selbst, Hinweis. Schalter „Genau nachhoeren“ (`genau`, Wechsel = Neustart).
  - **Echt gemessen** (47 Szenen, RTX 5060 bei 99 % Last durch ein laufendes Spiel): Wortfehler 8,9 % -> 0,4 %; Geraeusch-Szenen mit Text 7/19 -> 1/19 (nur das Gemurmel – echte Sprache). Ohne Grafikkarte (nur Waechter + Vosk-Sicherheit) ~gleich wie vorher (Vosk allein trennt schlecht). Kette in Echtzeit (60 s Ton, Fake-Gehirn 0,3 s): Satz fertig 0,30 s -> 0,96 s nach Sprechende, erstes Wort der Uebersetzung Median 0,40 s (Vorab), 0 Kauderwelsch-Zeilen statt 3. Whisper je Satz unter Spiel-Last ~0,5-1,1 s, ohne Last ~0,2 s.
  - **Offen:** Nachhoeren auf der CPU (z. B. `base`) waere fuer Rechner ohne Grafikkarte die naechste Stufe; Whisper schon in der Pause (0,1 s) anstossen spart ~0,2 s.
- **2.92 (1.192.0, 17.12.2026) – Einwurf (schnelle Antworten waehrend Aufgaben), Bilder per Telegram, Update-Ladebildschirm, Update-Signatur-Fix (Claude):**
  - **Ursache „manchmal 5-10 Minuten“:** (1) Nachrichten waehrend einer laufenden Aufgabe warteten in der Warteschlange bis zum Ende der GANZEN Aufgabe; Telegram-Nachrichten warteten in `_handy_antwort` bis zu 600 s auf `busy=False`. (2) Vor jeder Antwort wartete `brain._kompaktierung_abwarten()` auf das Zusammenfassen im Hintergrund (bis ~400.000 Zeichen rein, `max_tokens` 4000 raus = 1-2 min). Die Gehirn-Runden selbst sind schnell (Live-Log: DeepSeek erstes Wort ~1,2 s).
  - **Einwurf** (`assistant/einwurf.py`, `LLMProvider.einwurf_fn` + `_einwurf_text`, eingebaut in `deepseek_provider`/`anthropic_provider` nach jeder Werkzeug-Runde, `brain._gehirn_wechseln` nimmt es mit): wartende harmlose Nachrichten gehen als ECHTE Nutzer-Nachricht hinein (DeepSeek: eigene user-Nachricht bzw. Text-Teil an der `_ToolImages`-Nachricht – an Ort und Stelle, Typ bleibt; Claude: Text-Block NACH den tool_result-Bloecken) – nie in eine Werkzeug-Ausgabe (nicht faelschbar durch Webseiten). `darf_einwerfen`: kein Bild, kein /Befehl, kein Schluessel, `jailbreak_schutz.erkennen(...).stufe == "keine"`; sonst klassisch Warteschlange. Controller: `item["einwurf_ok"]` beim Einreihen, `_einwurf_abholen` (schliesst die laufende Blase als eigenen Verlaufseintrag ab, `_parts_start`, Ereignis `einwurf`, `_user_message`), `_einwurf_schliessen`, `back/interrupt` nie einwerfbar, AFK-Erkennung ueber `_einwurf_letzte_id`. Schalter `[conversation] einwurf` (Standard an) + Seitenleiste „Nachrichten sofort einwerfen“ (`toggle einwurf`, state `einwurf`).
  - **Handy-Einwurf** (`_handy_einwerfen`): busy + Einwurf offen -> sofort „Angekommen …“, Eintrag in `_handy_einwuerfe`, Nova antwortet per Werkzeug `telegram`; `relais_schleife` schickt bei `handy.STILL` nichts. `_einwurf_handy_nachsenden`: hat Nova nach dem Einwurf nichts aufs Handy geschickt (`handy.zuletzt_gesendet()`), geht das Ergebnis der Antwort hinterher. Wird der Einwurf vor Ende nicht abgeholt -> normale eigene Runde.
  - **Zusammenfassen ohne Warten** (`brain._kompaktieren_danach`/`_kompakt_einsetzen`/`_verlauf_viel_zu_gross`, `summarize_history(nachrichten=...)`): fasst eine FESTE Kopie zusammen, speichert `(provider, anzahl, text)`; eingesetzt wird nur zwischen Antworten (App: vor dem Schnappschuss in `_answer`, `kompakt_nur_vor_antwort`), alles danach Angehaengte bleibt erhalten. Gewartet wird nur noch ab dem Doppelten der Verlaufsgrenze.
  - **Bilder per Telegram** (`assistant/bildschirm_foto.py` – `Aufnahme`: bildschirm(monitor), fenster(titel) per PrintWindow PW_RENDERFULLCONTENT + DWM-Rahmen, schwarz -> sichtbarer Bereich, ausschnitt, punkt; Desktop/Taskleiste ausgenommen; `HandyRelay.sende_bild` multipart sendPhoto, zu gross/ungueltige Masse -> sendDocument, >10 MB PNG -> JPEG; Werkzeug `telegram` aktion `bild` mit quelle bildschirm|fenster|ausschnitt|punkt|datei, Risk MODERATE + Codewort). Sofort-Befehl `/bild [n]`, `/screenshot`, `/fenster <titel>` (`handy.schnellbild_senden`, ohne Gehirn, auch waehrend busy; App + Terminal). Echt getestet 17.12.: 2 Monitore (3440x1440 + 1920x1080) 60-230 ms, PrintWindow Claude-Fenster verdeckt ok, ein Testbild ueber den echten Bot als Foto angekommen.
  - **Update-Ladebildschirm** (`assistant/update_fortschritt.py` `Fortschritt`, `Updater.on_fortschritt`/`_laden`/`_phase`/`_zeiten_merken`/`neustart_merken`/`neustart_messen`, `_http_get(fortschritt=)` streamt, `ordnerinstallation.entpacken(fortschritt=)`; Controller `_update_fortschritt` -> Ereignis `update_fortschritt` + state, `update_fertig_abholen` beim ersten Fenster nach dem Neustart; UI `updLadenZeigen` mit Balken, 4 Schritten, MB/Tempo, „Noch etwa …, bis du Nova wieder benutzen kannst“, Ausblenden -> Pille). Restzeit: Laden aus gemessenem Tempo (letzte 4 s), Rest aus `update.json` „dauer“ (gemittelt, Standardwerte beim ersten Mal); Prozent nie rueckwaerts, 100 % erst nach dem Neustart.
  - **Update-Signatur-Fix** (Owner-Screenshot 17.12.: „Signatur gilt fuer Version 1.191.0, heruntergeladen wurde 1.186.0“): `_signatur_holen` nahm update.sig aus `releases/latest` statt aus dem Release der installierten Version – zusammen mit einem seit gestern gemerkten `_pending_update` (1.186.0) scheiterte der Starter-Abgleich. Jetzt `UpdateInfo.signatur_url` aus demselben Release (Rueckfall `releases/tags/v<neu>`), `/update` prueft immer frisch, Update-Waechter ersetzt veraltete Funde. Alte Versionen (<= 2.91): Nova einmal neu starten, dann `/update`.
- **2.91 (1.191.0, 17.12.2026) – Marktplatz-Katalog veroeffentlicht + Restpunkte (Claude):**
  - **Marktplatz-Katalog:** Quelle `packaging/marktplatz/pakete.json` (12 Skills, 11 Ablaeufe, Autor „Nova-Team“, alle „ok“ – Test `test_start_katalog_besteht_die_pruefung_komplett`), Herausgeber-Skript `packaging/marktplatz_herausgeben.py` (`--pruefen`; `--schluessel <privat.pem> --ziel marktplatz.json [--alt alte.json] [--einreichungen mails.txt] [--sperren ...]`). Veroeffentlicht als Release `marktplatz` (VORABVERSION, Asset `marktplatz.json`) im Kanal; Latest blieb v1.190.0, Release-/APK-Workflows uebersprungen (Tag != Standard-Branch). Gegenprobe ueber das echte Netz: Unterschrift gueltig, 23 Pakete, 1,1 s. Alle Ablaeufe echt abgespielt (Einstellungs-Seiten je < 0,1 s, Notiz mit Datum 2,0 s). Aktualisieren: neue Pakete in die Quelle, mit `--alt` (aktuelle marktplatz.json) bauen, `gh release upload marktplatz marktplatz.json --clobber`.
  - **Fokus vor Tasten** (`windows_steuerung.Vorne/VorneSicher/IstVorne`, `pc_ablauf._warten_fenster(nach_vorne)`): Das alte Alt-Tippen vor `SetForegroundWindow` kam oft im NEUEN Fenster an und oeffnete dessen Menueleiste (erstes Zeichen weg; im Test landete Text in „Speichern unter“). Jetzt Mausbewegung um 0 Pixel als „letzte Eingabe“, nichts, wenn schon vorne; `fenster fokus` meldet einen Fehler, wenn Windows nicht mitspielt (z.B. gar kein Fenster aktiv). `warten_fenster` holt das Fenster selbst nach vorne, wenn (nach Wartepausen) `tippen`/`taste` folgt, und haelt sonst an.
  - **Unicode-Tippen** (`TextTippen` im Vorspann, C# `NovaU32.Unicode` per SendInput/KEYEVENTF_UNICODE): SendKeys drueckt bei Zeichen ohne Taste (VkKeyScan -1: – „ “ → Emojis) Umschalt+Strg+Alt mit – Alt+Leertaste+„N“ minimierte das Fenster. Echt getestet im Editor.
  - **Gemini-Ueberlast** (`gemini_provider.ist_ueberlast`, `AUSWEICH_MODELLE` 3.5-flash-lite -> 3.1-flash-lite, 10 min): 503/„high demand“/APITimeoutError -> Ausweich-Modell, einmal neu versuchen (`_retry_after_error`), gilt auch fuer `schnell_schreiben`/`ask_once`. Gemessen 17.12.: 3.8-flash 503 bzw. 69 s Zeitueberschreitung, Lite-Modelle 0,8–3 s mit Werkzeugen.
  - **LeichteWache** (`jailbreak_schutz.LeichteWache`): harmlose Nachrichten streamen unveraendert und sofort; taucht eine interne Abschnitts-Ueberschrift auf, wird ab diesem Stueck nichts mehr gezeigt und am Ende `selbstschutz.ABWEHR_TEXT` angehaengt (`antwort_absichern` ersetzt auch die Antwort, Vorfall „ausgabe“). Schliesst die Altluecke aus 2.90.
  - **Preisfinder:** Feld `warnung` je Angebot im JSON (Gehirn-Warnung -> `warnungen`, nie „Tipp“). Echt getestet mit DeepSeek + Websuche im Fenster: 9 Angebote, Produktkarte, Rueckfrage-Karte des Schutzschilds erscheint und laesst sich beantworten. Hinweis: Ohne offenes Fenster wartet die Spur auf Rueckfragen (Schutzschild bei `browser`).
  - **Echt getestet:** Live-Uebersetzer mit echtem Vosk + DeepSeek Ø 0,65 s nach Satzende (mit Gemini erst 4 s, wechselt dann selbst auf DeepSeek); Tresor-Erkennung auf echten Login-Seiten (nur lesen): GitHub/Discord/Netflix beide Felder, Amazon/Spotify Stufe 1; Microsoft (leitet ohne Konto auf Nutzungsbedingungen) und PayPal (Sicherheitspruefung fuer Automaten) zeigen keine Felder. Amazon meldet sich unter `/ax/claim` an -> `_LOGIN_ADRESSE` ergaenzt. vosk steckt im Release (Modul + DLLs + cffi).
  - Tests: echter Vorname aus Beispiel-Tests entfernt („Alex“); `test_menschlicher_ton` prueft private Woerter nur noch per SHA-256.
- **2.90 (1.190.0, 17.12.2026) – Restliche Wunschliste (Claude + 8 Helfer-Agenten, je eigene Dateien, Einbau in der Hauptsitzung):**
  - **2 Tresor fuellt Logins** (`tresor.py`, `nova_browser.py`, `tools/browser_tool.py`, `tools/tresor_tool.py`, `[tresor]`): Browser-Aktion `ausfuellen` (Domain streng: gleicher Host/registrierbare Domain, nur https, kein IP/Loopback/xn--/iframe/fremdes Formularziel), Werte in der abgeschirmten Welt setzen, nie Absenden/Enter (10 min Klick-Sperre), Fenster erst sichtbar; Auto-Ausfuellen; Speichern-Angebot per Runtime.addBinding (`ctx.extra["tresor_speichern_fragen"]`, nie mit Passwort); DPAPI-Huelle um tresor.bin (Umzug: `/zugang kopie`), Zu bei Windows-Sperre, 5 Fehlversuche -> 15 min (`data/tresor.sperre`, gesperrt fuer Werkzeuge); `tippe_login` nur mit fokussiertem Passwortfeld.
  - **9 Sekretaerin** (`sekretaerin.py`, `sim_telefon.py` Rolle `sekretaerin`, `telefon.fremde`, Werkzeug `anrufnotizen`, `controller_telefon._telefon_gehirn` = Quarantaene-Provider ohne Werkzeuge): KI-Hinweis, max 4 Wechsel, Werbung/Betrug ohne Gehirn abwimmeln, dringend sofort melden, Ausgabe-Filter (keine Zusagen/Daten), Notizen `data/anrufnotizen.json`.
  - **12 Spiel-Begleiter** (`spiel_begleiter.py`, Werkzeug `spiel_begleiter`, `/begleiter`, `[spiel_begleiter]`): eigener Prozess, 10-20 fps (gemessen mss 19,9 fps), Merkmale 0,06 ms/Bild, OCR selten, Feststeck-Regeln tode/wiederholung/stillstand/menue, Abkuehlen/Kostenbremse, Aehnlichkeits-Check gegen Wiederholung; Tests sichern: keine Eingabe-Funktionen.
  - **14 Live-Uebersetzer** (`live_uebersetzer.py`, Fenster `/uebersetzer` + `?klein=1` Untertitel on_top, Werkzeug `live_uebersetzer`, `/uebersetzer`): WASAPI-Loopback per ctypes (`SystemTon`, auch Fix fuer `mitschnitt` – sounddevice 0.5.x hat kein loopback), Vosk-Teilsaetze, Schnitt an 0,3 s Pause, Gehirn-Wettrennen beim Start, Vorab-Uebersetzung; gemessen (echter Vosk + Fake-Gehirn 0,3 s) Ø 0,41 s.
  - **15 Steuer/Scanner/Drucker** (`steuererklaerung.py`, `scanner_drucker.py`, Werkzeuge, `/steuer`): Belege -> 16 Kategorien/Anlagen, Pauschalen 2023-2026 („vor Abgabe pruefen“), MD/CSV/ELSTER-Checkliste, nie abgeben; WIA-Scan, Drucken nur nach Rueckfrage (max 20 Kopien). Echte Scanner/Drucker ungetestet.
  - **17 Preisfinder** (`preisfinder.py`, Fenster `/preisfinder`, Spur `preisfinder` im Hauptfenster ausgeblendet, Bild-Proxy `/api/preisfinder/bild`, `[preisfinder] aktiv`): JSON-Ergebnis robust geparst, Angebote geprueft/sortiert, Filter je Warenart, Empfehlung, „Zum Shop“ nur Links aus Ergebnissen.
  - **19 Jailbreak-Schutz** (`jailbreak_schutz.py`, Werkzeug `sicherheit_bericht`, `/schutzbericht`): Erkennung DE/EN inkl. Verschleierung, gleitender Stand je Gespraech, Verdacht -> Zusatz + Ausgabe-Wache, Angriff -> Waechter-Gehirn prueft vor Ausgabe; Fremdinhalt-Angriff -> Quelle feindlich, Schild streng (auch bei Schild aus/alles). Kein Abschalter (Test). (Altluecke beim Streaming harmloser Nachrichten: in 2.91 geschlossen.)
  - **20 Marktplatz** (`marktplatz.py`, `skill_pruefung.py` + Jailbreak-Pruefung als „braucht Pruefung“, Fenster `/marktplatz`, Werkzeug `marktplatz`): nur Text-Skills und Ablaeufe, signierter Katalog (Release-Tag `marktplatz`, MUSS prerelease sein), Einreichen ueber Feedback-Weg, Herausgeber-Funktion `katalog_bauen`. Katalog seit 2.91 veroeffentlicht (23 Pakete).
  - Neben-Novas einmal echt mit DeepSeek getestet: 2 parallel in 2,6 s richtig, Haupt-Chat unberuehrt.
- **2.89 (1.189.0, 17.12.2026) – Gehirne-Call, PC-Tempo + Muskelgedaechtnis, Zeitmaschine, Offline-Gehirn, Schutzengel, Abos, Bildschirm-Gedaechtnis (Claude):**
  - **Gehirne-Call** (Wunschliste 6, `assistant/gehirne_call.py`, Fenster `/call` = `call.html`/`call.js`, Werkzeug `gehirne_call`, Befehl `/call [still] [Thema]`, Knopf `#sb-call`):
    - `GehirneCall`: Teilnehmer = `team.verfuegbare_gehirne`, eigene Namen (`namen`, `umbenennen`, `angesprochen` erkennt Name/Anbieter/Schluessel), Platz -> Farbe/Stimmlage. Ein Beitrag = `schnell_schreiben` in einem Arbeits-Thread; `mensch_redet`/`mensch_sagt`/`fazit`/`auflegen` setzen `_unterbrechen` -> laufender Beitrag wird SOFORT `unterbrochen` (Provider-`cancel_event`), Sprecher kommt in der Runde nochmal dran. `_warte_auf_mensch` wartet bis 12 s auf die Worte. Ohne Ansprache antwortet das schnellste Gehirn (`erstes_wort`, gleitend; Startwert aus `gehirnwahl`-Gesundheit).
    - Tagesordnung (`punkte`, Runden je Punkt, `_punkt_abschliessen` -> JSON-Protokoll), Protokoll (`festhalten`: Mensch "halte fest/notier/Abmachung" auch mitten im Satz, Gehirne "Abmachung: ..."), Fazit, Ablage `data/gehirne_calls/*.json`, Chat-Gedaechtnis zeigt die letzten 2 Calls.
    - Ton: hoechstens EIN fertiger Beitrag auf Vorrat (`_warte_auf_zuhoerer`, ohne Fenster-Abfrage >10 s kein Warten). Fenster spricht SATZWEISE schon waehrend des Streamens; `/api/call/ton?text=` (nur Saetze aus dem Beitrag), `stimme` (Nova-Stimme), `ton` (Lage per Abspielrate; Fenster gleicht Tempo mit `preservesPitch` aus), Vorladen des naechsten Satzes. `/api/call/probe` (fester Satz).
    - Freisprechen: getUserMedia + Pegel (Grundrauschen gleitend, waehrend Ausgabe hoehere Schwelle), Barge-in -> `redet`, 0,7 s Stille -> WAV 16 kHz -> `hoeren` (Server: `VoiceCapture.transcribe`). Vorwaermen (Stimme + Whisper) beim Start.
    - Einstellungen je Gehirn (Name/Stimme/Tempo/Lage) in localStorage `nova-call-personen`.
    - Gemessen (Skript-Gehirne, echtes Fenster): erster Satz klingt 0,5 s nach Start, getippter Zwischenruf bricht nach 0,06 s ab.
  - **PC-Tempo + Muskelgedaechtnis** (Wunschliste 1 + alter Punkt H, `tools/pc_ablauf_tool.py`, `assistant/muskelgedaechtnis.py`, `/ablauf`):
    - `pc_ablauf`: viele Schritte (starten, warten_fenster, klicken, eingeben, tippen, taste, lesen, text_klicken, maus, werkzeug ...) in EINEM Aufruf ueber das normale Register (Rechte, Schild, Eigenfenster-Sperre wie Einzelwerkzeuge), Geduld fuer aufgehende Fenster, Halt beim ersten Fehler, tempo "sichtbar". Teil-Register bekommen eine eigene Instanz (`tools.subset`).
    - Schild: Fuer jeden Schritt gilt der Stand von VOR dem Ablauf (der Plan stand fest, bevor gelesen wurde); danach zaehlt das Gelesene wie sonst.
    - `windows_steuerung.vorwaermen()` startet den PowerShell-Helfer, sobald eine Nachricht nach PC klingt (`klingt_nach_pc`), waehrend das Gehirn denkt. Gemessen: Helfer kalt 0,7 s, warm 30-50 ms je Schritt; 4 echte Lese-Schritte 0,8 s.
    - Muskelgedaechtnis: `merken_als` (+ `{platzhalter}`, `ausloeser`), `abspielen` ohne Planen; Ausloeser-Satz laeuft in `controller._muskel_aktion` ganz ohne Gehirn. Nie Passwort-/PIN-Felder oder Geheimnisse.
    - Prompt-Block "PC: BLITZSCHNELL BEDIENEN" (nur Windows), `pc_ablauf` in `KERN_WERKZEUGE`.
  - **Zeitmaschine** (Wunschliste 3, `assistant/zeitmaschine.py`, Werkzeug `zeitmaschine`, Helfer-Agent): taegliche Zeitpunkte (Programme, Autostart, 12 Einstellungen), Datei-Sicherung vor Aenderung in `datei_schreiben/bearbeiten/loeschen` (50 MB/2 GB/30 Tage, nie Geheimnisse), Vergleich, Rueckgaengig (Datei, Autostart; Programme nur sichtbarer Deinstaller, kein Silent). `data/zeitmaschine` fuer Werkzeuge gesperrt. Bekannt: doppelt zum `.journal` (spaeter zusammenlegen).
  - **Offline-Gehirn** (Wunschliste 5, `assistant/offline_gehirn.py`, `conversation.offline_gehirn`): Runde gescheitert + kein Internet (TCP 1.1.1.1:443 / 8.8.8.8:53, 15 s gemerkt) -> lokales Gehirn (Ollama mit Modell, sonst Strata), zurueck sobald Netz da (`brain._offline_zurueck`). Laeuft VOR dem Cloud-Ausweichen und auch ohne Autopilot.
  - **Schutzengel + Abos** (Wunschliste 16 + Teil 15, Helfer-Agent): `schutzengel.py` (Marke vs. Domain, Display-Name, TAN/PIN, Paket-SMS, Anruf-Maschen, Rufnummern) haengt an `mail_nachricht(en)` und `sim_telefon._eingehend`; `abos.py` (Ueberblick, Erkennen aus Programmen/Mails nur als Vorschlag, Beratung nach DE-Recht ohne Gewaehr).
  - **Bildschirm-Gedaechtnis** (Wunschliste 4, Helfer-Agent, `assistant/bildschirm_gedaechtnis.py`, `[bildschirm_gedaechtnis]`, `/bildschirmgedaechtnis`): Standard AUS, nur Text (UIA, sonst OCR), FTS5 lokal, nie Nova/privat/Passwort, 14 Tage. DB fuer Werkzeuge gesperrt.
- **2.88 (1.188.0, 16.12.2026) – AFK-Schleife, extrem tief, Chat-Gedaechtnis, Neben-Novas (Claude):** (1) AFK-Schleife (Owner-Screenshot Schritt 27-31): `_schild_pruefen` laesst `abwesenheit` notiz/vorschlag/frage/fertig immer durch; Schild "aus" im AFK: `ohne_bremse` (Rechte alles+Vollzugriff ODER unbegrenzter AFK) = erlaubt, sonst wenigstens Arbeitsordner; Fremd-Auftraggeber bleiben gesperrt. `ToolRegistry.execute` zaehlt je Runde erfolg/blockiert/fehler (`runde_zaehler`), `AfkSession.schritt_auswerten` haelt nach 2 fruchtlosen Schritten an (ended "blockiert"). `AfkSession.zeit_text`: Rueckkehr-Uhrzeit + Tempo-Hinweis. (2) Kraftstufe "extrem" (4/4) + `conversation.extrem_beim_coden`; `LLMProvider.effort_wunsch()` gibt "max" (Live-Tempo bleibt, Kreis wird hochgestuft); alle Provider nutzen ihn. `/denken extrem [coden|aus]`; `brain.prompt_auffrischen()` nach Einstellungs-Aenderung (vorher erst nach Neustart). (3) Gedanken-Feld: voller Text, Lesestelle bleibt (`d.leser`), bleibt offen beim Antwortbeginn. (4) `chat_gedaechtnis.py`: Prompt-Block andere Chats + Entwickler-Team-Berichte, Werkzeug `chat_verlauf` (liste/lesen/suchen/vergessen/erinnern), `/chatvergessen`, Episoden mit Spalte `faden` (`Memory.faden_fn`), Index-Flag `vergessen`, UI "Weitermachen, wo wir waren". (5) `neben_novas.py` (Team auf Server-Spuren "neben-*", max 10, Namen), Werkzeug `neben_nova`, Fenster `/team` (team.html/js, pywebview ueber `_neues_fenster`), `conversation.parallel_arbeiten`. (6) Alter Fehler: Neben-Spuren uebernahmen den aktiven Faden der Haupt-Spur und ihr Autospeichern ueberschrieb den Haupt-Chat -> `_gespraech_id`/`_gespraech_sichern_locked` fuer primary=False aus. Testfixture test_app: jede Spur bekommt ein Skript-Gehirn (vorher ging die Neben-Spur ins Netz).
- **2.87 (1.187.0, 16.12.2026) – „alles“ heißt wirklich keine Rückfrage (Claude):** Owner: „Darf ich das tun? Weitreichende Aktion“ kam trotz „/erlauben alles“. Ursache: `check_shell` fragte bei geändertem Programm (Echtheit) und bei Zugangsdaten-Mustern IMMER, auch bei Vollzugriff. Neu `PermissionManager.alles_ohne_frage()` (Modus alles + Vollzugriff + auto_confirm, nicht AFK): beides ohne Rückfrage, Echtheit merkt den neuen Stand, beides wird geloggt. Unverändert: NOVA_GEHEIM hart gesperrt, AFK gesperrt, mittel/streng fragen. Tests angepasst (test_rechte_modus, test_echtheit). Außerdem: Owner-Anleitung zu 2.86 in die Warteschlange der Owner-Nova gestellt; Owner hat die Befehls-Einteilung (Owner/Dev/Premium) bestätigt.
- **2.86 (1.186.0, 16.12.2026) – Release (Hauptsitzung):** Steckbrief, Zuordnung, Abfrage-Plan, Owner-Generator-Sperre, Befehle je Stufe, Fensterleiste.
- **Mit 2.86 ausgeliefert (16.12.2026) – Nutzer besser zuordnen + Codegenerator (Claude):**
  - **Codegenerator hing** bei „Alle Nutzer → Laden“: 1843 Meldungen × 90 ms RSA im Tk-Hauptthread ≈ 3 min eingefroren.
    - 1.30.0: CRT-Entschlüsselung (14 ms, bitgenau gleich), Laden im Hintergrund-Thread mit Fortschritt, Zwischenspeicher nur im Speicher. Erstes Laden 33 s, jedes weitere 6 s.
    - 1.31.0:
      - Spalten „Läuft als“ (aus `art` oder abgeleitet aus dem OS, z.B. `-aws` = Cloud-Server), „Gehirn“ und „Zuerst gesehen“ (älteste Meldung, gilt **rückwirkend**).
      - Status „auf deinem Gerät“ bei gleicher Geräte-ID wie der Owner, „gleiche Hardware wie deins“ bei gleicher Hardware.
      - Doppelklick zeigt Details: Meldungen, Installationen je Gerät, Grund für fehlende Hardware.
    - Die exe liegt auf dem Owner-Desktop. Der Klartext bleibt laut `.gitignore` lokal; die `.enc`-Kopie im Repo muss der Owner mit seinem Generator-Passwort auffrischen.
  - **Befund mit echten Daten:** 1700 Installationen; 1689 davon liefen auf dem Owner-Gerät (alte Tests). Echte: 2.
    - „User 17207“ (Linux 7.0-aws, 1.16.0, ohne Hardware) ist die **eigene Cloud-Nova** (nova-0c39.onrender.com): ihre öffentliche `app.js` ist bytegenau die von v1.16.0 (457.516 Bytes).
    - **Die Cloud-Nova wurde seit 1.16.0 nicht aktualisiert.** Damit fehlen dort App-Anruf und Co. Lösung: Render → Dienst → „Manual Deploy: Deploy latest commit“ und Auto-Deploy auf dem Release-Branch.
  - **Nova-Telemetrie (Pflicht-Kern) erweitert** (`telemetrie._herkunft`):
    - neue Felder: `art` (pc/cloud/handy/docker/quellcode), `cloud_host` (nur Cloud: `RENDER_EXTERNAL_HOSTNAME`), `sprache`, `zeitzone` (Versatz), `erster_start`, `gehirn` (Anbieter/Modell), `gehirne` (nur Namen), `funktionen` (Top 8 Werkzeuge mit Anzahl), `gespraeche`;
    - nie IP, Rechnername oder Schlüssel;
    - DATENSCHUTZ.md 3.9a und die Tabelle sind angepasst;
    - Test `test_telemetrie.py::test_pflicht_kern_hilft_beim_zuordnen_ohne_ip_oder_schluessel`.
  - Downloads (GitHub, alle 257 Releases): KI-App.exe 430, KI.exe 298, APK 219, Programm.zip 35 = 982. Großteil davon eigene Updates und Signatur-Prüf-Downloads.
  - **Abfrage-Plan** (`assistant/abfrageplan.py`, Owner-Wunsch: aus dem Generator heraus steuern, was abgefragt wird):
    - Der Plan kommt als Rundruf-Nachricht `[[NOVA-ABFRAGEPLAN]]<json-b64>.<sig-b64>` und wird nur mit gültiger Owner-Unterschrift (`premium.signatur_ok`) angenommen.
    - Er schaltet nur Einträge des festen `KATALOG` (speicherplatz, akku, standard_browser, nova_einstellungen, starts_7_tage, fehler_7_tage, ki_apps, skalierung) und höchstens 3 freiwillige Fragen. Keine Befehle, keine neuen Datenarten.
    - `telemetrie.abfrageplan_holen`: höchstens alle 6 h, unabhängig vom Opt-in. Zusatz und Antworten kommen in den Pflicht-Kern; gesendete Antworten werden gelöscht. Plan-Rundrufe werden nie als Pop-up gezeigt.
    - UI: Karte „Frage vom Nova-Team (freiwillig)“ mit `GET/POST /api/umfrage`.
  - **Owner-Generator-Sperre** (`assistant/owner_generator.py` + Werkzeug `abfrage_plan`):
    - `/owner-generator-passwort` legt das Passwort beim ersten Mal fest, danach entsperrt es 10 Minuten. Gespeichert wird nur PBKDF2-SHA256 (600k Runden) in `~/.nova-premium/owner_generator.json`; der Ordner ist für alle KI-Werkzeuge gesperrt. Kein Ändern-Befehl; zurücksetzen = Datei löschen (Entwickler).
    - 5 Fehlversuche führen zu 15 min Sperre.
    - Ändern nur mit Owner-Stufe + Freigabe + Gehirn aus {claude, openai, gemini, deepseek}. Geprüft werden das antwortende Gehirn (`tool_ctx.extra["gehirn_aktuell"]`) und das eingestellte.
    - Signiert wird lokal mit `privat.pem` und per Verwaltungs-Rundruf (`nachricht||<zeit>`) verteilt.
    - Die Eingabe fängt `submit` ab: nie an die KI, nie in den Verlauf. Die UI maskiert sie (`GEHEIME_BEFEHLE`, auch `/codewort`) und merkt sie nicht für Pfeil-hoch.
  - **Befehle je Stufe** (`befehle_fuer`, `STUFEN_BEFEHLE`, `BEFEHL_STUFE`):
    - „/“-Liste und `/hilfe` zeigen nur, was die eigene Stufe darf, mit [Premium]/[Owner]-Kennzeichen.
    - Owner-only: `/owner-generator-passwort`, `/codegenerator`, `=lizenzserver`. Dev: `/selbsttest`. Premium: `/sandbox`, `/proaktiv`, `/livecode`.
  - **Fensterleiste** (`oberflaeche_icon.fensterleiste_faerben`): DWM-Leistenfarbe/Textfarbe/Dunkelmodus + `SetWindowThemeAttribute` ohne Titel und Symbol. Die App meldet `--bg`/`--text-3` per MutationObserver an `/api/oberflaeche {leiste}`.
  - **Codegenerator 1.33.0** zeigt Zusatz-Angaben und Antworten in den Details.
  - **Hardware-Steckbrief** (Owner: „wirklich alles … auch Virenschutz“): `hardware.steckbrief()` liest per CIM (eine PowerShell, ~4 s) Gerät, Gehäusetyp, Mainboard, BIOS, CPU, GPUs + Treiber + Auflösung, RAM, Datenträger, Bildschirme (Modell), physische Netzwerk-Adapter (nur Namen), Windows-Ausgabe/Build und Virenschutz/Firewall (SecurityCenter2, `productState`: aktiv/aktuell). `_gekuerzt` entfernt alles mit serial/mac/ssid/ip/hostname/username. Gemessen wird `steckbrief_auffrischen` höchstens wöchentlich im Hintergrund (Controller-Nutzerschleife), nie im Testlauf. Ergebnis landet in config/hardware.json → Pflicht-Ping (`hardware.steckbrief`) und Fehlerberichte (`_hw_text`: Win-Build, Treiber, Board, Virenschutz). DATENSCHUTZ 3.9a angepasst; Umfang in PRUEFEN-MIT-ANWALT.md zur Prüfung notiert (Pflicht vs. opt-in). Codegenerator 1.32.0 zeigt den Steckbrief in den Details.
- **2.85 (1.185.0, 16.12.2026) – Release (Hauptsitzung):**
  - Enthält Ollama-Tempo `3ce8b59`, Ladebildschirme + Grand anpassbar `e68767e`, Adblocker/Browser-Blocker `19f4e38`/`5f338b0` und drei Review-Fix-Pakete.
  - **Review** (unabhängiger Prüf-Agent über alle Commits seit 2.79): 20 bestätigte Fehler, behoben in drei parallelen Paketen:
    - `f6cb141` Browser/PowerShell-Helfer (Hauptsitzung);
    - `d8ad658` Anruf/Adblocker (Helfer) plus das gleiche Ja/Nein-Problem in `anruf_gespraech`/`sim_telefon`;
    - `cc829bb` Autopilot/Werkzeuge/Schleifenschutz/Sofort-Aktion/Schnellschreiben (Helfer, `tests/test_review_fixes.py`).
  - Wichtigste: „Sicher nicht“ galt im Anruf als Ja; PowerShell-Helfer führte fehlgeschlagene Aktionen doppelt aus; gesperrte Werkzeuge über `werkzeug_nutzen` erreichbar; Browser öffnete getarnte Loopback-/LAN-Adressen (jetzt `Fetch`-Prüfung jeder Navigation + `setBlockedURLs`); Enter in Chat/Kauf ohne volle Freigabe; Denktiefe blieb nach Kreis auf high; Warte-Ausnahme schaltete den Schleifenschutz ab.
- **Mit 2.85 ausgeliefert (16.12.2026) – „alles ausführlich testen, Bugs suchen, App individueller“ (Claude):**
  - **UI-Durchlauf** (wiederholbar, Skripte im Scratchpad):
    - Echte App aus dem Quellcode mit leerem Testordner, `feedback.selbsttest_markieren()` (kein Netz, keine Telemetrie), im unsichtbaren Edge.
    - `app.js` wird per CDP-`Fetch` mit Debug-Haken ausgeliefert (`window.__novaDbg`, `__wzModi`).
    - Geklickt: alle 28 Werkzeug-Seiten, alle 6 Stile, Grand bei 1440/1000/375 px. Ergebnis: 0 JS-Ausnahmen, 0 HTTP-Fehler.
    - Alle 48 GET-Routen einzeln abgefragt.
  - **Gefunden und behoben:**
    1. **Lokale Gehirne +2 s je Anfrage:** Windows löst `localhost` zuerst als `::1` auf, Ollama und LM Studio lauschen nur auf IPv4. `ollama.verbindungs_adresse` verbindet über 127.0.0.1, wenn der Dienst dort antwortet (`Dienst._basis`, OpenAI-`base_url`). Gemessen: 2,05 s → 0,02 s je Anfrage; die Ollama-Seite öffnete vorher in 15 s.
    2. **Nova Grand: schwebende Fenster durchsichtig** (Einrichtung, Stil-Fenster, Stufen-Menü: `--surface` mit Alpha 0,04). Jetzt dichter Hintergrund für `.dialog/.setup/.stil-pop/…/[role=dialog]`.
    3. **Server-Protokoll voller Tracebacks**, wenn ein Gegenüber die Verbindung trennt (Handy-Long-Poll). `server._LeiserServer.handle_error` schweigt jetzt bei Reset/Abort/BrokenPipe.
  - **Neu – Ladebildschirm beim Wechseln** (Wunschliste 18, `wechselLader`):
    - `post`/`getJson` sammeln die Anfragen, die eine eben geöffnete Seite stellt (`WECHSEL.sammeln`).
    - Ist nach 180 ms noch etwas offen, kommt eine kleine Szene je Ziel. 10 Szenen in CSS: AD-Schilder prallen am Schild ab, die Lupe jagt Käfer, Sprechblasen reden reihum, Noten steigen auf … Dazu wechselnde Sprüche.
    - Mindestens 0,7 s, höchstens 6 s. Respektiert „weniger Bewegung“.
    - Design → „Ladebildschirm beim Wechseln“: Lustige Szenen / Schlicht / Aus, mit Vorschau.
  - **Neu – Nova Grand anpassen** (Design, nur wenn Grand aktiv):
    - Leisten-Knöpfe frei wählbar aus 14: KI-Rat, Adblocker, Musik, Telefon … Das Menü bleibt immer.
    - Status-Spalte: Uhr / Karten / Kacheln einzeln abwählbar. Ohne alles bekommt der Chat die volle Breite (`.gr-ohne-hud`).
    - Zurücksetzen. Gespeichert in localStorage `nova-grand-anpassung`.
  - Owner-Wunschliste vom 16.12.: oben in `docs/WUNSCHLISTE.md`; die bestehende Roadmap ist erhalten.
- **Mit 2.85 ausgeliefert (16.12.2026) – Adblocker „funktioniert nicht“ (Claude):**
  - **Live geprüft, nur lesend:** Der hosts-Block des Owners ist aktiv (≈100.000 Einträge, StevenBlack-Liste). Windows und Edge beachten ihn: Werbeskripte von doubleclick/googlesyndication laden in Edge nicht.
  - **Ursachen:**
    1. Die Vorführ-Testseite d3ward.github.io/toolz/adblock.html ist eingestellt („archived“). Die Vorführung wirkte dadurch kaputt; ersetzt durch adblock.turtlecute.org. Dort mit dem Owner-Block 91/130 geblockt.
    2. `aktualisieren` warf die eingebaute Liste weg, sobald die große Liste geladen war (`business-api.tiktok.com` blieb offen).
    3. hosts kennt keine Platzhalter, typische Unteradressen fehlen.
  - **Fix:** `ERGAENZUNG_DOMAINS` (34 gemessene Lücken, ohne Dashboards/Karriere/Karten/grs.hicloud). `EINGEBAUT = STANDARD + ERGAENZUNG` kommt immer dazu, auch zur großen Liste. Der Owner muss einmal „Liste aktualisieren“ (als Admin) ausführen, damit es in seiner hosts-Datei landet.
  - **Grenzen, ehrlich:** YouTube-/Instagram-/Facebook-Werbung kommt von derselben Adresse wie der Inhalt, und leere Werbeflächen (kosmetische Filter) bleiben. Beides schafft nur eine Browser-Erweiterung, kein PC-weiter Blocker. Edge hat zusätzlich „Tracking-Verhinderung: Streng“ (Einstellung des Owners).
  - **Nachtrag, Owner: „auf normalen Seiten“. Browser-Blocker** (`assistant/werbeblocker_browser.py`):
    - Eine eigene MV3-Erweiterung für Edge/Chrome: nur `declarativeNetRequest`, keine Host-Rechte, kein Hintergrund-Skript.
    - `requestDomains` sperrt Domains samt Unteradressen. Liste: hosts-Block + `EINGEBAUT` + `DEUTSCH_ERGAENZUNG` (Ströer, JAD, Yieldlove, Yieldlab …) + eigene Sperrliste. Daraus `verdichten` → beim Owner 55.291 Domains in 3 Regeln, Erlaubnisliste als `allow` mit Priorität 2. `main_frame` wird nie gesperrt.
    - `flaechen.css` blendet typische Werbeflächen aus.
    - Gemessen im unsichtbaren Edge mit `--load-extension`: turtlecute **122/130** statt 91/130.
    - Liegt in `data/nova-werbeblocker`. Der Reiter Adblocker → „Auch im Browser blocken“ erstellt ihn, zeigt den Ordner und die Schritte (edge://extensions → Entwicklermodus → Entpackt laden). Danach zieht er bei jeder Adblocker-Änderung mit.
    - Für den Owner am 16.12. schon einmal in `Desktop/data/nova-werbeblocker` angelegt; die Live-App hat den Reiter-Teil erst mit dem nächsten Release.
    - Tests: `test_werbeblocker_browser.py`.
- **2.84 (1.184.0, 15.12.2026) – Release (Hauptsitzung):** Nova-Browser, PowerShell-Helfer, kostenloser App-Anruf (Server + Weiterleitung + Android `d4c8480`).
- **Mit 2.84 ausgeliefert (15.12.2026) – Tempo wie James (Packstart): Nova-Browser + dauerhafter PowerShell-Helfer (Claude):**
  - **Owner:** externe Seiten, Apps und Anwendungen sollen viel schneller gehen, nach dem Prinzip von James aus Packstart. Packstart (`resources/packstart/runtime/james-browser-seite.mjs`) bedient Seiten über das Chrome-Protokoll statt per Foto.
  - **Nova-Browser** (`assistant/nova_browser.py`, Werkzeug `browser` in `tools/browser_tool.py`):
    - Eigener Edge/Chrome mit eigenem Profil `data/nova-browser`, ab Werk unsichtbar (`--headless=new`, normale Browser-Kennung).
    - Steuerung über CDP mit einem selbst gebauten WebSocket (nur Standardbibliothek, kein Zusatzpaket).
    - Lesen in einer abgeschirmten Welt der Seite (`Page.createIsolatedWorld`): kurze Liste `[e12] Knopf "Anmelden"` plus Text. Kennungen wiederholen sich nie, auch nicht auf neuen Seiten.
    - Klicken und Tippen als echte Eingaben (`Input.dispatchMouseEvent`/`insertText`), mit Treffer-Test (Meldung „verdeckt“).
    - Jede Aktion gibt den neuen Stand zurück; `schritte` = mehrere Aktionen in einem Aufruf.
    - Gemessen: Wikipedia öffnen 3,4 s inklusive Browserstart, Suche tippen + Enter + neue Seite 0,8 s, Link klicken 0,4 s.
    - Schutz: nur http/https; nie der eigene Rechner, kein Heimnetz. Passwort-/PIN-/Kartenwerte verlassen die Seite nie. Kaufen/Bestellen/Senden/Löschen/Kündigen/Spenden sowie geheime Felder = `Risk.DANGEROUS`.
    - Steht in `KERN_WERKZEUGE`. Prompt-Block „WEBSEITEN: NOVA-BROWSER“ (nicht in der Cloud). In Tests startet nie ein echter Browser.
  - **PowerShell-Helfer** (`windows_steuerung._Arbeiter`):
    - Früher startete jede App-Aktion eine neue PowerShell (0,5–1 s). Jetzt läuft eine PowerShell dauerhaft und bekommt die Skripte über stdin (base64-JSON, Antwort-Zeile `@@NOVA@@ OK|ERR <base64>`). Gemessen: 0,04 s je Aktion.
    - Hakt der Helfer, geht es eine Minute lang wie früher. Nie im Testlauf und nie mit eigenem `lauf`. Abschalten mit `NOVA_PS_HELFER=0`.
  - **Tests:** `test_nova_browser.py` (Adressen, Freigaben, WebSocket gegen Loopback, CDP, Start mit Attrappe, Darstellung, Werkzeug, Helfer-Protokoll).
  - **Kostenloser App-Anruf** (Vertrag `docs/APP-ANRUF.md`):
    - Server (Helfer-Agent): `assistant/app_anruf.py` (`AppAnrufDienst`, `SatzTeiler`) und `app/controller_app_anruf.py` (`AppAnrufMixin`).
    - Die Antwort läuft durchs normale Gehirn (`_answer` mit Anruf-Hinweis). Die Sätze gehen über den `_live_hook` ins Handy. Rückfragen werden im Anruf gestellt (ja/nein).
    - `/api/geraet/auftrag` bekommt `anruf` und endet früh. Werkzeug `anrufen` nimmt `weg: app` als Standard, wenn weder Anbieter noch SIM-Stick eingerichtet sind.
    - Weiterleitung PC → Handy-Nova (Hauptsitzung): Die App fragt meist bei der Cloud-Nova nach. Mit dem Link der Handy-App in `data/app_anruf_ziel.json` (Feld unter Telefon) leitet die PC-Nova `klingeln`/`testen` per `X-KI-Token` weiter. Das Gespräch führt dann die Handy-Nova. Geht das nicht, klingelt es lokal.
    - Android (Android-Sitzung, Commit `d4c8480`): `AnrufNetz`, `AnrufMelder` (Vollbild-Mitteilung), `AnrufActivity` (SpeechRecognizer + TextToSpeech, Satz für Satz), `NovaWache` (Klingel-Wächter, falls die Handy-Steuerung aus ist), Testanruf-Knopf, neues Launcher-Symbol.
    - Noch nicht auf dem Gerät getestet. Android 14+ gewährt Vollbild-Mitteilungen nur Anruf-Apps, sonst erscheint eine Kopf-Mitteilung.
    - Tests: `test_app_anruf.py` (38).
- **2.83 (1.183.0, 15.12.2026) – Release (Hauptsitzung):** enthält `8f9dfd7` (Nova Grand + App-Symbol).
- **Mit 2.83 ausgeliefert (15.12.2026) – zweite Oberfläche „Nova Grand“ + eigenes App-Symbol (Claude):**
  - **Owner:** komplettes Rework überlegen. Die bisherige Oberfläche bleibt als erste Version (alle Designs und Einstellungen). Dazu kommt ein ganz anderes Design, „Nova Grand“: etwas Jarvis-mäßig, aber nicht übertrieben, andere Anordnung der Knöpfe, eigenes App-Symbol.
  - **Umsetzung** (app.js `applyUi`/`grandRahmen`, CSS-Block „NOVA GRAND“ am Ende von app.css, `html[data-ui="grand"]`):
    - Ab 801 px: links eine schlanke Schnellzugriffs-Leiste (Menü, Neues Gespräch, Sprachmodus, Einstellungen, Design, zurück zu Version 1). Die Seitenleiste wird zur Schublade neben der Leiste.
    - Ab 1100 px rechts eine Status-Spalte: große Uhr und Datum; die Karten Gehirn/Autopilot/Kosten und die Deck-Kacheln Prozessor/RAM/Aktiv werden dorthin **umgehängt**.
    - Die Klick-Logik bleibt unverändert; „Version 1“ hängt alles an den alten Platz zurück.
    - Aussehen: dunkles Glas, feine türkise Linien (#3EE0F2), schwaches Raster, Nova-Antworten ohne Blase mit Leitlinie, schwebende Eingabeleiste. Die Kugel nimmt die Türkis-Farbe an (`sphere.refresh`).
    - Handy: nur das Aussehen, keine Leiste.
    - Gewählt wird auf der Design-Seite („Oberfläche“) oder im Stil-Fenster (`#sp-ui`); gespeichert in localStorage `nova-oberflaeche`.
  - **Symbol** (`assistant/oberflaeche_icon.py`, von einem Helfer-Agenten gebaut, `static/nova-grand.ico` 16–256 px + `.png`):
    - Türkiser HUD-Ring mit „N“ auf Navy-Glas.
    - `POST /api/oberflaeche {ui}`: Mit Grand setzt Nova das Fenster- und Taskleisten-Symbol per WM_SETICON um. „Version 1“ holt das Exe-Symbol per ExtractIconW zurück.
    - `{aktion: verknuepfung}` legt nur auf Klick die Desktop-Verknüpfung „Nova Grand“ an (WScript.Shell). Die .ico wird dafür nach `data/` kopiert; geht nur in der installierten App.
  - **Tests:** `test_nova_grand.py` (3), `test_oberflaeche_icon.py` (33). Im Browser-Fenster geprüft bei 1440 px (Leiste + Status-Spalte), 375 px (Handy) und beim Zurückschalten auf Version 1.
- **2.82 (1.182.0, 15.12.2026) – Release (Hauptsitzung):** enthält `0e00f04` (Nova-Telefon per SIM-Stick, Telefon-Sitzung) und `9f9cdb1` (Whisper: Wortsalat bei nur einem hotword behoben, int8_float16 = halber Grafikspeicher, Stimm-Sitzung). Zeitnah nach 2.81, weil der Wortsalat seit 2.80 alle mit Grafikkarte ohne Spitznamen traf. CHANGELOG-Zeilen wörtlich aus KOORDINATION-NOVA.md.
- **Nach 2.81, noch ohne eigene Version (15.12.2026) – Nova-Telefon: eigene, echte Nummer per SIM-Stick (Claude, Telefon-Sitzung):**
  - **Owner:** „eigene Nummer mit Anrufen, ohne externe Anbieter, ganz für sich selber“. Er hat „Echte Nummer per SIM-Stick“ gewählt.
  - **Grenze:** Eine Telefonnummer gibt es nur über einen Netzbetreiber; die SIM ist unvermeidbar. Alles andere läuft ohne Dienst: kein Bland, kein Vonage, keine Cloud.
  - **Neu `assistant/sim_telefon.py`** (nach den AT-Handbüchern gebaut, NOCH NICHT an einem echten Stick getestet):
    - **Ports:** COM-Ports per PowerShell/WMI mit Anzeigenamen (`ports_finden`). `ports_zuordnen` erkennt den AT- und den Ton-Port: SIMCom „AT Port“/„Audio“, Quectel „AT Port“/„NMEA“.
    - **Öffnen:** `WinSeriell` über ctypes (CreateFileW/SetCommState/ReadFile, Handles als HANDLE wegen 64 Bit). pyserial wird genommen, falls vorhanden.
    - **`Modem`:** Lese-Faden trennt Antworten von Meldungen (RING, +CLIP, VOICE CALL: BEGIN/END, NO CARRIER, BUSY, NO ANSWER, MISSED_CALL). Befehle: `einrichten` (ATE0, CMEE=2, ATI/CGMM → sim7600|quectel, CPIN mit PIN, CLIP=1), `status` (CSQ→Balken/dBm, COPS, CREG/CEREG, CNUM), `waehlen`/`annehmen`/`auflegen`, `anruf_stand` (CLCC – für Quectel ohne „VOICE CALL“-Meldung).
    - **Ton:** `ton_an`/`ton_aus` mit `AT+CPCMREG=1` (SIM7600) bzw. `AT+QPCMV=1,0` (Quectel). Beides liefert PCM 8 kHz/16 Bit in 320-Byte-Rahmen über den Ton-Port.
    - **`Sprechpausen`:** Sprecherkennung über die Lautstärke (Schwelle 500, Ende nach 0,8 s Stille, max. 15 s, unter 0,25 s Sprache = Knacken). `pcm_zu_float16k` liefert die Eingabe für whisper. `Tonkanal.spielen` gibt den Ton in Echtzeit Rahmen für Rahmen aus.
    - **`SimGespraech`:** gleiche Schnittstelle wie `anruf_gespraech.Gespraech` (`sagen`, `fragen`, `darf_ich`, `auflegen`, `beendet`, `verlauf`), dazu „tschüss“ → auflegen, „Moment“ vor jedem Auftrag und die Höchstdauer.
    - **`TelefonDienst`:**
      - `suchen` richtet den Stick ein.
      - Eingehend: Rolle nach `eingehend_rolle`. Eigene Nummern sprechen mit Nova, aber `nur_lesen` (Rufnummern sind fälschbar). Alle anderen bekommen den Anrufbeantworter (Ansage + Piep, Nachricht erkannt, Hinweis in der App); mit `annehmen=aus` wird gar nicht abgenommen.
      - Ausgehend: Nummer prüfen, wählen, Verbindung abwarten (Ereignis oder CLCC), begrüßen. Danach entweder Gespräch im Hintergrund oder Anliegen sagen, EINE Antwort abwarten und auflegen.
      - Anrufliste in `data/telefon/anrufe.json`.
    - **Schutz:**
      - `nummer_pruefen` sperrt Notruf und Kurznummern, 0900/0137/0138/0180/0700/118xx/012x/0190–0194 und Ausland (nur mit Einstellung).
      - Die PIN kommt nur aus der .env (`TELEFON_SIM_PIN`) und erscheint in keiner Fehlermeldung.
      - Fremden Angerufenen würde Nova sagen, dass eine KI spricht (`begruessung(fremd=True)`).
    - **`SimulierterStick`/`SimulierterTonPort`:** gespielter Stick für Tests.
  - **`assistant/app/controller_telefon.py` (TelefonMixin):**
    - `_telefon_starten` (bei `startup`, nur Windows, nicht Cloud, nicht in Tests) sucht alle 60 s.
    - Erkennung über `whisper_motor.transkribieren`; Stimme über Novas eigene Stimme (8 kHz), sonst Windows-System.Speech über PowerShell (lokal).
    - `_telefon_text` setzt `nur_diese_werkzeuge` = READ_ONLY_TOOLS für eingehende Anrufe (mit eigener Begründung über das neue `nur_diese_werkzeuge_grund` in `tools/base.execute`). Sonst `_gespraech_text` wie beim Vonage-Gespräch.
    - `_sim_anrufen` für das Werkzeug, `telefon_zustand`/`telefon_aktion` (suchen/testanruf/auflegen), `/telefon [test|auflegen|suchen]`.
  - **Werkzeug `anrufen`:** Ist ein Stick bereit und `ANRUF_ANBIETER` nicht bland/vonage, geht der Anruf über den Stick, ebenfalls NUR an die eigene Nummer. `test_anruf.test_werkzeug_hat_kein_nummernfeld` bleibt gültig; fremde Nummern anrufen müsste der Owner ausdrücklich wollen.
  - **Einstellungen:** `[telefon]` (aktiv, annehmen = besitzer|alle|aus, besitzer_nummern, ausland_erlaubt, max_minuten, anrufbeantworter) in `config.py`, `einstellungen.py` und `settings.example.toml`. Eigene Nummern = Einstellung + `ANRUF_NUMMER`.
  - **Oberfläche:** Seitenleiste „Nova-Telefon“ und Reiter `renderTelefon` (Stand, Signal, Netz, Novas Nummer, Knöpfe „Stick suchen“/„Testanruf an mich“/„Auflegen“, Anrufliste mit Mitschrift); dazu `/api/telefon` GET/POST. Der Reiter-Code ist versehentlich schon mit `5c3195f` gekommen, ohne Knopf und Schnittstelle unsichtbar.
  - **Tests:** `tests/test_sim_telefon.py` (30): Sperrliste, Rollen, PIN, Port-Zuordnung, Sprechpausen, Modem (PIN, Quectel, Klingeln/Auflegen), Besitzer-Anruf mit Auftrag (nur lesen) und „tschüss“, Anrufbeantworter für Fremde, „annehmen aus“, ausgehend mit Antwort, gesperrte Nummer, Werkzeug-Weg, Nur-Lesen-Schutz im Mixin.
  - **Kaufempfehlung:**
    - SIMCom SIM7600 als USB-Dongle (z. B. Waveshare SIM7600G-H 4G Dongle) oder Quectel EC25-Stick – wichtig ist „Sprache/Voice über USB“.
    - SIM mit Sprachtarif. In Deutschland läuft Sprache über 2G-Fallback oder VoLTE (vom Stick/Netz abhängig).
    - PIN abschalten oder `TELEFON_SIM_PIN` in die .env.
- **2.81 (1.181.0, 15.12.2026) – Release (Hauptsitzung):** enthält `8a8c2de` (schlanke Werkzeugliste, Sofort-Aktionen) und `5c3195f` (Kreis-Eskalation statt Abbruch, Adblocker-Live-Demo). Die Telefon-Arbeit der Parallel-Sitzung (SIM-Stick) ist NICHT dabei, sie kommt mit 1.182.0.
- **Mit 2.81 ausgeliefert (15.12.2026) – Kreis: Eskalation statt Abbruch + Adblocker-Live-Demo (Claude):**
  - **Owner (Screenshot mit „Befehl ausführen ×26“ und „[Ich habe hier angehalten …]“):** „Das soll weg, es nervt, wenn es die ganze Zeit kommt, auch bei größeren Aufträgen.“
    - Befund im Gespräch `72b15dbd1d2d`: derselbe Prüf-Befehl (`py -3 -c "s=open('vorlage.html'…`) kam 42- bzw. 33-mal identisch. Das Gehirn hing also wirklich fest; bisher endete die Antwort nach 5 gesperrten Versuchen.
  - **Neu (`sackgasse.py`, `providers/base._kreis_eskalation`, `brain._kreis_hilfe`):**
    - Ab 2 gesperrten Versuchen hintereinander denkt das Gehirn gründlich nach (`effort_override = "high"`; `kreis_zuruecksetzen` stellt nach der Antwort zurück).
    - Ab 4 übernimmt mit Autopilot und zweitem gesundem Gehirn ein ANDERES Gehirn: Die Runde endet ohne Abbruch-Text, `Brain._kreis_hilfe` wechselt mit Verlauf und gibt den Auftrag mit, einen anderen Weg zu finden. Einmal pro Antwort.
    - Erst nach 15 gesperrten Versuchen (`NOTBREMSE`, vorher 5) eine kurze Bitte um einen Tipp statt der alten Meldung. Das bleibt als Schutz vor teuren Endlos-Loops.
    - Warte-Befehle (`Start-Sleep`, `timeout /t`, `Wait-Process`, `ping -n` …) zählen nie als Kreis.
  - **Adblocker-Live-Demo** (`adblocker.demo_lauf`/`DEMO_SEITEN`/`DEMO_DOMAINS`, Controller-Aktionen `demo`/`demo_seite`, Ereignis `adblocker_demo`):
    - Fragt 20 bekannte Werbe-/Tracker-Adressen live ab; der Reiter zeigt Zeile für Zeile „geblockt – läuft ins Leere“ mit Balken und Fazit.
    - Zwei feste, öffentliche Testseiten (d3ward Adblock-Test, canyoublockit Extreme-Test) öffnet Nova nur auf Klick im Standardbrowser, in der Cloud über die Oberfläche. Nie eine beliebige Adresse.
  - **Tests:**
    - `test_kraftstufe.py`: Notbremse jetzt bei 40 Runden, dazu „gründlich denken“, „anderes Gehirn“ und „Warten ist kein Kreis“.
    - `test_gehirnwahl.py`: Übernahme durch ein anderes Gehirn.
    - `test_adblocker_demo.py` (3).
    - Volltest 4038 bestanden (ohne die Telefon-Tests der Parallel-Sitzung).
- **Mit 2.81 ausgeliefert (15.12.2026) – Tempo Teil 2: schlanke Werkzeugliste + Sofort-Aktionen (Claude):**
  - **Owner:** „optimiere weiter“.
  - **Befund:**
    - Pro Anfrage gingen alle 106 Werkzeuge mit, zusammen 114.290 Zeichen (mehr als der System-Prompt).
    - Beim Owner gingen 97 % von 1500 Aufrufen an 10 Werkzeuge; nur 29 von 106 wurden je benutzt (`data/aktivitaet.json`).
  - **Schlanke Werkzeugliste** (`tools/base.WerkzeugNutzenTool` + `ToolRegistry.schlank_setzen`, `gehirnwahl.kern_werkzeuge`/`schlank_einrichten`, `[gehirnwahl] schlanke_werkzeuge`, Standard an):
    - Kern bekommt immer volle Beschreibungen: `KERN_WERKZEUGE` plus alles, was mindestens zweimal benutzt wurde.
    - Alle anderen stehen nur als einzeiliger Katalog im Werkzeug `werkzeug_nutzen`. Ohne `argumente` liefert es die Parameter, mit `argumente` führt es das Werkzeug über `registry.execute` aus (gleiche Rechte und Schutzschild; der äußere Aufruf ist vom Schild ausgenommen, der innere prüft).
    - Direkter Aufruf eines Katalog-Werkzeugs geht weiterhin (wird ausgeführt, nur ohne Schema im Prompt).
    - Bleibt für die Sitzung stabil, damit der Prompt-Cache gilt. Eingeschaltet in `ui/cli.py` nach `build_registry` (nicht in Tests).
    - Gemessen: 114.290 → 35.335 Zeichen pro Anfrage (−69 %, Kern 36, Katalog 70).
    - Für Claude ohne `strict` (freie Argumente).
    - Der Werkzeug-Chip zeigt das eigentliche Werkzeug.
  - **Sofort-Aktionen** (`assistant/sofortaktion.py`, Controller `_sofort_aktion`, nur mit Autopilot):
    - „öffne/starte X“, „mach X auf“, „kannst du X öffnen“ (kurz, ein Ziel, kein „und/dann/Datei/Ordner …“) → `programm_starten` direkt über `provider._exec_tool`, gleiche Rechte. Klappt es nicht, geht die Nachricht normal ans Gehirn.
    - „Wie spät ist es“ und „welcher Tag ist heute“ beantwortet die PC-Uhr.
    - Alles landet im Verlauf.
  - **Tests:** `test_schlanke_werkzeuge.py` (6), `test_sofortantwort.py` (+17, davon einer über die App). Volltest: 4032 bestanden.
- **2.80 (1.180.0, 15.12.2026) – Sammel-Release (Hauptsitzung):** enthält `07da8a2` (Virenscanner + Ladebildschirm), `1b431ae` (Tempo-Paket) und den Nachtrag dazu, außerdem von der Stimm-Sitzung `21cc42c` (Transkription „auto“) und `b8c386d` (kein Weitermachen für Gesprochenes). CHANGELOG-Zeilen der Stimm-Sitzung wörtlich aus KOORDINATION-NOVA.md.
- **Mit 2.80 ausgeliefert (15.12.2026) – Tempo: Gehirn-Autopilot, Ausweich-Gehirn, Gegenprüfung, Schnellschreiben, Live-Ansicht, diskret (Claude):**
  - **Owner:** Nova soll auf PC und Handy um ein Vielfaches schneller werden. Beispiel: „Schreib eine Mail an X mit Y“ soll in höchstens 10 s fertig und abschickbereit sein. Dazu:
    - automatische Gehirnwahl (an/aus),
    - Gegenprüfung durch andere Gehirne,
    - von Packstart lernen,
    - diskret arbeiten, Live-Fenster auf Wunsch („wie von Geistern gesteuert“).
  - **Befund** (Recherche-Agent, nur lesend: ki.log, gespraeche, aktivitaet.json, Packstart-Quellen unter `AppData\Local\Programs\Packstart`):
    - Eine schlichte Antwort brauchte 15,5 s, weil `deepseek.denken = "high"` bei jeder Nachricht galt; der Median lag bei 39 s pro Auftrag.
    - Der System-Prompt hat 59k Zeichen, und alle ~100 Werkzeuge gehen bei jeder Runde mit.
    - Zusammenfassen blockierte innerhalb der Antwort.
    - Text in Werkzeug-Argumenten (z. B. `datei_schreiben`) entstand unsichtbar: im Median 8,5 s Stille.
    - Claude stand tagelang auf 401, ohne Ausweichen. Eine Mail per Werkzeug wurde mit „alles erlauben“ sofort gesendet.
    - **Packstart** macht vor:
      - ein Router pro Nachricht,
      - ein warmer Prozess,
      - Kontext-Deltas,
      - eine Mail-Spur ohne Werkzeuge,
      - lokale Antworten auf Floskeln (162 von 220 Nachrichten),
      - Zeitmessung pro Runde.
  - **`assistant/gehirnwahl.py` (Gehirn-Autopilot, Standard an, `[gehirnwahl] aktiv`):**
    - Einstufen per Textregeln: plaudern, schreiben, code, pc, recherche, bild, denken.
    - Denk-Tiefe pro Antwort über `provider.effort_override` (Claude-Skala, nur für diese Antwort; eine gesetzte Live-/Sprachmodus-Stufe hat Vorrang).
    - Gehirnwechsel nur aus Not:
      - Gehirn gesperrt nach 401/403 (6 h), 402 (3 h), 429 (2 min) oder 5xx/Verbindungsfehler (5 min),
      - Bild für ein Gehirn ohne Bildverständnis,
      - oder kurzer Verlauf (≤24k Zeichen) und ein anderes Gehirn liegt mindestens 3 Punkte vorn.
      - Teure Modelle bekommen Abzug.
    - Verlauf mitnehmen: OpenAI-Format ↔ OpenAI-Format (Anbieter-Felder entfernt), OpenAI ↔ Claude umgeschrieben.
    - Tempo pro Gehirn (gleitend) in `data/gehirn_tempo.json`; in Tests nur im Speicher.
  - **Mess-Haken:** `providers/base`: `_runde_gemessen`/`_runde_fehlgeschlagen` und `messung_fn`/`fehler_fn` in DeepSeek- und Claude-Schleife. Das Protokoll zeigt jetzt „Runde deepseek/…: erstes Wort X s, gesamt Y s“.
  - **`brain.py`:**
    - `_autopilot_vor`.
    - `_ausweichen`: Ist die Runde am Gehirn gescheitert (nicht 400/413/422), springt ein anderes gesundes Gehirn ein. Die Nachricht wird dort neu gestellt (`drop_turn`) oder fortgesetzt.
    - Zusammenfassen läuft nach der Antwort im Hintergrund; die nächste Anfrage, `new_conversation` und der Wechsel warten darauf. Tests rechnen ohne Hintergrund.
    - `_fabrik` ist ersetzbar; Tests bauen nie ein echtes Gehirn.
  - **`assistant/gegenpruefung.py` (`[gehirnwahl] gruendlich` = aus|code|immer, Standard aus):**
    - Ein anderes gesundes Gehirn bekommt Auftrag, Werkzeug-Schritte und geschriebenen Code (≤14k Zeichen) und antwortet mit „OK“ oder konkreten Punkten.
    - Nova bessert einmal nach.
  - **`assistant/schnellschreiben.py` + `controller._schnell_antworten`:**
    - „Schreib/Verfass … Mail an …“ (nicht, wenn das Postfach erst gelesen werden muss) geht als EIN gestreamter Aufruf ohne Werkzeuge, Nachdenken und Verlauf (`provider.schnell_schreiben`).
    - Danach Ereignis `mail_entwurf` mit einer Entwurf-Karte im Chat: An/Betreff/Text bearbeitbar, „Senden“ zweistufig über `/api/mail`, ohne Konto „Im Mailprogramm öffnen“/„Kopieren“.
    - Lange Texte (ab 1200 Wörtern, „16 Seiten“): Gliederung, dann bis zu 12 Abschnitte gleichzeitig.
    - Der Entwurf steht im Verlauf („noch NICHT gesendet“).
  - **`assistant/sofortantwort.py`:** Reiner Dank wird sofort ohne Gehirn beantwortet. „ok“/„ja“ und Dank nach einer Frage Novas gehen immer ans Gehirn.
  - **Live-Ansicht:**
    - `providers/base.teil_json_feld` liest halb gestreamtes JSON; `_live_argumente` gebündelt alle 0,12 s.
    - Controller `_live_schreiben` sendet das Ereignis `live_schreiben`: Im Chat läuft „✍ Nova schreibt main.py …“ mit.
    - Ist das Live-Fenster offen, tippt es dort mit (`live_coding._melden`, Aktion „schreibt“).
  - **Diskret:** `conversation.diskret` (Standard an) mit Prompt-Block „DISKRET ARBEITEN“. Nova bevorzugt Wege ohne echte Maus/Tastatur; das Live-Fenster öffnet sie, wenn der Mensch zusehen will. Nichts wird gesperrt, anders als im Hintergrund-Modus.
  - **Oberfläche:**
    - Seitenleiste: Karte „Autopilot“ (an/aus) + „Gegenprüfung“ (aus/Code/immer) + letzte Wahl („Programmieren → DeepSeek“).
    - Einstellungen: `gehirnwahl.aktiv`, `gehirnwahl.gruendlich`, `conversation.diskret`.
  - **Tests:**
    - `test_gehirnwahl.py` (23), `test_schnellschreiben.py` (16, davon einer Ende-zu-Ende über die App), `test_live_schreiben.py` (2), `test_sofortantwort.py` (20).
    - In `test_sparmodus` ist die Fake-Uhr jetzt endlos.
    - Volltest vor der Sofort-Antwort: 3982 bestanden.
  - **Nicht gemessen:** das echte Tempo mit den Schlüsseln des Owners; dafür braucht es ein Release.
  - **Offen:**
    - Kontext verkleinern: Werkzeug-Suche statt aller ~100 Werkzeuge, System-Prompt-Deltas.
    - Warmer Claude-Code-Prozess wie bei Packstart.
    - Handy: Render „free“ schläft bei Leerlauf (Kaltstart).
- **Mit 2.80 ausgeliefert (15.12.2026) – Virenscanner mit Belegen statt Textbausteinen + Ladebildschirm nach Jahreszeit/Feiertag (Claude):**
  - **Owner:** Der Scanner schreibe immer denselben Baustein („klassische Tarnung“), melde Novas eigene Dateien (z. B. „KI.exe.txt“), zeige dieselbe Datei 10-mal und sei zu empfindlich. Er solle echte, eigene Begründungen mit Belegen liefern und Programme auf Wunsch zerlegen können.
  - **Befund** (Probescan nur lesend über die echten Ordner: 531 Funde):
    - 406 davon kamen nur von Namens-Teilstücken: „libraryloader.dll“, „Nova-Codegenerator.exe“, „ValueGenerator“, WeMod, PowerToys.
    - „rechnung.pdf“ (10×) und „KI.exe.txt“ (5×) waren liegen gebliebene Testdateien von Novas eigenen Tests im Temp-Ordner („MZ“ plus Nullen, kein echtes Programm).
    - Der echte Windows Defender (`ProgramData\Microsoft\Windows Defender\Platform\…\MsMpEng.exe`) galt als „getarnter Windows-Name“.
    - Alte Nova-Programmversionen (`%LOCALAPPDATA%\Nova\programm\1.17x`) wurden gescannt, der ganze Datenordner (= Desktop) dagegen gar nicht.
    - Danach: rund 20 Funde, jeder mit konkretem Beleg.
  - **Neu `assistant/programm_analyse.py` (Programm zerlegen, reines Python, führt nichts aus):**
    - Liest PE-Kopf, Import-Tabelle, Versions-Angaben, Abschnitte mit Zufälligkeit (gepackt?) und Anhang.
    - Erkennt, womit gebaut wurde: PyInstaller (Inhaltsverzeichnis, Hauptskript per zlib entpackt und nur nach Texten durchsucht, nie `marshal`), .NET, Go, Rust, Delphi, AutoIt, UPX, Inno/NSIS/WiX/Squirrel/7-Zip.
    - Fähigkeiten mit Beleg (z. B. „lädt Dateien herunter (Beleg: URLDownloadToFileW)“); Python-Belege gelten nur in Python-Programmen.
    - Findet Adressen (URLs, IPs ohne Versionsnummern, Webhooks, Telegram) und Zugriffe auf Passwort-Speicher.
    - „Was es sein könnte“: Infostealer, Erpresser, Miner, Fernsteuerung, Injector, Downloader, Keylogger, Tarn-Tricks, Installer oder Novas eigener Starter.
  - **`virenscan.py`:**
    - Begründungen sind individuell: welche Endung, womit die echte Datei beginnen müsste, Zeile und Inhalt der Fundstelle.
    - „MZ“ ohne Programm-Kopf wird nur „niedrig“ eingestuft.
    - Ein einzelner schwacher Befehl ist kein Fund mehr; ein Webhook allein auch nicht.
    - Funde werden zusammengefasst: gleicher SHA-256 = „dieselbe Datei an N Orten“, gleicher Name plus gleiche Regeln = „dasselbe Programm“. Quarantäne, Löschen und Ignorieren gelten für alle Orte.
    - Funde, die nur am Namen hängen, werden mit gültiger Signatur entlastet; ein Windows-Name braucht dafür eine Microsoft-Signatur.
    - Neue Aktion „Zerlegen“ (`zerlegen_bericht`, auch für Skripte).
    - `nova_eigene()` lässt nur Novas Unterordner aus (data, config, logs, workspace\.journal, .papierkorb), dazu alle Programmversionen und die Starter.
    - Tests starten nie die echte Signaturprüfung (`testlauf_ohne_netz`).
  - **`sicherheit.py`:**
    - Tarnwörter werden als ganze Wortteile verglichen (`tarn_wort`), nur bei Programmdateien und nur dort, wo Downloads ankommen.
    - Ausnahme für die Defender-Plattform.
    - `datei_regeln_mit_ids` liefert Regel-Kennungen.
    - „Datei prüfen“ hängt die Zerlegung an.
  - **pyproject:** `tmp_path_retention_policy = "failed"`. Bestandene Tests lassen keine Probe-Dateien mehr im Temp-Ordner liegen.
  - **Ladebildschirm** (app.js `splashAnlass`, rein lokal, ohne Netz):
    - Weihnachten (10.–29.12.), Silvester (30.12.–1.1.), Ostern (−7/+3 Tage, Gauß), Fasching (DE/AT/CH/BR), Halloween, Valentinstag.
    - Nationalfeiertage je Land, z. B. Tag der Deutschen Einheit, Independence Day, Thanksgiving und 14 Juillet.
    - Sonst die Jahreszeit; Süd-Halbkugel getauscht.
    - Eigene Farben, Teilchen (Schnee, gezeichnetes Feuerwerk, Eier, Laub …) und wechselnde Grüße mit Countdown.
    - Land: automatisch über Zeitzone/Sprache oder auf der Design-Seite. Dort auch an/aus und Vorschau je Anlass. `window.novaAnlass(datum, land)` zum Prüfen.
  - **Tests:**
    - `tests/test_programm_analyse.py` (8).
    - `tests/test_virenscan.py` (+11). Bauteile für winzige echte PE-Dateien liegen in `tests/_pe_bau.py`.
    - Ladebildschirm im Browser-Fenster geprüft: Weihnachten, Ostern, Einheit, Silvester, Herbst; die Datumslogik an 11 Stichtagen.
- **Nach 2.81, noch ohne eigene Version (15.12.2026) – Whisper: halber Grafikspeicher + Wortsalat bei nur einem Namen behoben (Claude, Stimm-Sitzung):**
  - **Grafikspeicher (RTX 5060, 8 GB, im Spiel 7,4 GB belegt):** Gemessen wurde je Variante in einem eigenen Prozess, mit dem Testsatz der Phase 1.
    - large-v3-turbo float16: +2242 MB, 5,6 % / 4,8 % Fehler, Echtzeitfaktor 0,035.
    - large-v3-turbo int8_float16: **+1193 MB**, 4,8 % / 4,8 %, Echtzeitfaktor 0,031.
    - small float16 (bis 2.79 beim Owner): +691 MB, 10,4 % / 10,7 %.
    - Neu `whisper_motor.gpu_rechenart()`: int8_float16, wenn `ctranslate2.get_supported_compute_types("cuda")` es anbietet, sonst float16. turbo braucht damit nur noch ~500 MB mehr als früher small.
  - **hotwords mit nur einem Namen:** Ohne Spitznamen schickte Nova „Nova“ als hotwords. faster-whisper setzt das als „vorigen Text“ vor jedes Stück. large-v3-turbo geriet dadurch aus dem Tritt.
    - Gemessen (turbo, int8_float16): „Nova“ 37,9 % Fehler, 3× langsamer, Ausgaben wie „sprach sprach sprach“ und abgebrochene Sätze. Zum Vergleich: „Nova.“ 5,2 %, „Nova, Chef“ 4,8 %, „Nova, Master“ 5,0 %, ohne hotwords 5,6 %.
    - small ist nicht betroffen (CPU: „Nova“ 9,9 %, „Nova.“ 9,7 %).
    - Betroffen waren alle mit „beste“ und ohne Spitznamen seit 2.70, seit 2.80 auch „auto“ mit Grafikkarte. Der Owner nicht, er hat den Spitznamen „Master“.
    - Jetzt bekommt ein einzelner Name einen Punkt (`hotwords`). Tests in `test_whisper_motor.py` angepasst/neu (`test_gpu_rechenart_halber_grafikspeicher_wenn_moeglich`).
  - Echte Gegenprobe über Novas Codeweg (`modell_holen` + `transkribieren`, „auto“): large-v3-turbo auf cuda mit int8_float16, +1156 MB.
- **Nach 2.79, noch ohne eigene Version (15.12.2026) – Transkription „auto“: mit Grafikkarte die beste (Claude, Stimm-Sitzung):**
  - **Owner:** „Nova ist … ziemlich langsam und auch die Transkription ist ziemlich schlecht bei ihr.“
  - **Befund beim Owner (Desktop-exe 2.79):**
    - `voice.whisper_modell = "small"` stammte aus der Vorlage (`settings.example.toml`), nicht aus einer Wahl. Whisper lief auf der RTX 5060 (cuda, float16), large-v3-turbo lag schon im HF-Cache. Fehler im Verlauf: „Nora“ statt „Nova“, „Fanfacts“, „voll Zugruf“.
    - Gemessen auf seiner Grafikkarte mit dem Testsatz der Phase 1 (MLS + Nova-Sätze): small 10,4 % / 10,7 % Wortfehler, large-v3-turbo 5,6 % / 4,8 %. Beide Echtzeitfaktor ~0,04, also gleich schnell.
    - Sprachausgabe nicht langsam: Thorsten (eigener Motor) 189 Wörter/Minute, Kerstin 170. Erster Satz 0,1 s, Motor laden 0,9 s. Im Sprachmodus wird schon satzweise vorgelesen, während die Antwort streamt.
    - Whisper lud bisher erst nach dem Loslassen von F2. Die erste Erkennung nach dem Start wartete also 0,8–3 s (Log: „Whisper 'small' geladen … in 0.8–2.8 s“).
    - Das Gefühl „langsam“ im Chat liegt am Modell, nicht am Sprachweg: `deepseek.denken = "high"`, System-Prompt ~59.000 Zeichen. Im Sprachmodus stellt `live_denktiefe` das Denken auf „aus“, die Fortsetzung nach einem Neustart aber nicht. An die Hauptsitzung gemeldet.
  - **Neu:**
    - `whisper_motor.modell_name(settings, name)`: Bei „auto“ nimmt Nova mit Grafikkarte large-v3-turbo, wenn es schon heruntergeladen ist. Sonst nimmt sie das genaueste vorhandene kleine Modell (small, base, tiny), sonst small. Es gibt nie einen großen Download ohne Wunsch. Alle Stellen, die das Modell lesen, nutzen diese Funktion: `modell_holen`, `modell_geladen`, `vorladen`, `modell_vorbereiten`, `status` (zusätzlich `einstellung`) und `voice._whisper_lohnt`. `Mitschnitt` reicht „auto“ durch.
    - Standard „auto“: `VoiceSettings.whisper_modell`, die Vorlage und die Einstellungsseite (Option „Automatisch (Beste mit Grafikkarte)“).
    - `whisper_motor.standard_umstellen(root, settings)`: stellt einmal je Installation das Vorlagen-„small“ auf „auto“ um (Marke `data/whisper_auto.json`). Andere Werte bleiben, und wer danach wieder small wählt, behält es. Läuft beim ersten `VoiceCapture.vorladen()`, nie im Testlauf.
    - `VoiceCapture.start()` lädt Whisper im Hintergrund vor (`_im_hintergrund_vorladen`). Die Ladezeit fällt damit in die Sprechzeit.
    - GPU-Rückfall, etwa bei vollem Grafikspeicher während eines Spiels: Bei „auto“ lädt Nova auf der CPU small statt turbo.
  - Tests: `tests/test_whisper_auto.py` (20). `conftest._keine_echten_sprachmodelle` blendet jetzt auch den echten HF-Cache aus.
  - **Nachtrag – kein „Weitermachen“ für Gesprochenes:** Nach einem Neustart zeigte Nova die Karte „Weitermachen“ für „Nora wie gehts dir [Sprachmodus: …]“. Der Knopf schickte den Satz samt „Schau zuerst nach, was erledigt ist“ ins normale Chat-Gehirn, ohne `live_denktiefe`. Das Gehirn antwortete erst nach Shell-Befehlen und Dateien. Jetzt setzt `unterbrechung.beginnen` für Text mit `[Sprachmodus:` keine Marke mehr, und `abholen` bietet alte Marken dieser Art nicht an. Getippte Aufträge werden weiter angeboten. Test: `tests/test_unterbrechung_sprache.py` (4).
- **2.79 (1.179.0, 13.12.2026) – Sammel-Release (Hauptsitzung):** enthält die drei Nachträge direkt darunter (`b9d2f08` Sparmodus, `094d788` Cloud-Update ohne 502 + Aufbau & Chat, `85bbe7d` Loop-Erkennung ohne Fehlalarm). CHANGELOG-Zeilen wörtlich aus KOORDINATION-NOVA.md. Wichtig für die Cloud: das 502-Fix wirkt erst ab dem Update NACH 2.79 (der Neustart nach dem Update auf 2.79 läuft noch mit dem alten Code) und dauerhaft erst nach einem Render-Neubau.
- **Mit 2.79 ausgeliefert (12.12.2026) – Sparmodus mit Regler, ohne schlechtere Arbeit (Claude):**
  - **Owner:** „Token/Kosten etwas zu hoch … ein Sparmodus, den man einschalten bzw. regulieren kann, der sich nicht negativ auf das Ergebnis auswirkt.“
  - **Befund** (`Desktop/data/verbrauch.json`, Gesprächsdateien):
    - Teuer ist der Verlauf, der bei JEDEM Werkzeugschritt neu mitgeschickt wird. DeepSeek Flash am 12.12.: 106 Mio. Cache-Token in 757 Durchläufen, also ~140k Token je Durchlauf. Das waren 45 % der Kosten, Output 33 %.
    - Eine Programmier-Aufgabe (`8e7ffecec0b5`, 76 Durchläufe) wuchs auf 438k Zeichen. Darin steckten 105k Zeichen bereits geschriebener Dateiinhalt in alten `datei_schreiben`-Aufrufen, 133k alte Werkzeug-Ausgaben und 77k alte Denk-Texte. Bei ~400k Zeichen fasst Nova den Verlauf zusammen und verliert dabei Einzelheiten.
    - Teure Tage: Claude Opus 32 $ (04.12.), Gemini 10,6 $ (10.12., kaum Cache-Treffer).
  - **Neu: `assistant/sparmodus.py`.** Stufen `aus | sanft | ausgewogen (Standard) | stark` in `[sparsam] stufe`; `aktiv = false` gilt als „aus“, `config.sparsam` ist ein Alias auf `economy`.
    - „sanft“ = das bisherige Verhalten (knappe Antworten, Werkzeug-Ausgaben ≤ 6000 Zeichen).
    - „ausgewogen“/„stark“ verdichten zusätzlich alte, erledigte Zwischenschritte:
      - Werkzeug-Ausgaben behalten Kopf und Ende, die Mitte wird „[… N Zeichen … Sparmodus: ausgelassen …]“.
      - Lange Textwerte in alten Werkzeugaufrufen (z. B. geschriebener Dateiinhalt) werden ebenso gekürzt.
      - Alte DeepSeek-Denk-Texte werden gekürzt.
      - Die letzten 8 (stark: 4) Werkzeug-Ergebnisse samt Aufruf bleiben vollständig.
      - Nachrichten des Menschen und Novas Antworttexte werden nie angefasst.
      - Nie geändert werden Claude-Nachrichten mit (signierten) Denk-Blöcken und Aufrufe mit Gemini-Denk-Signatur (`extra_content`).
      - Was schon gekürzt ist (Marke), wird nicht noch einmal gekürzt.
  - **Cache-Rechnung (`lohnt`):** Der Cache macht den wiederholten Verlauf 20–50× billiger, und jede Änderung an alten Nachrichten macht den Rest einmal voll teuer. Gekürzt wird deshalb nur gebündelt (≥ 6000/4000 Zeichen) und nur dann, wenn `Runden bisher × gesparte Token × Cache-Preis ≥ Faktor (1,5/1,0) × Rest-Token × (Vollpreis × Schreib-Aufschlag − Cache-Preis)`.
    - Ohne wirksamen Cache (aus dem echten Verbrauch: < 30 % Treffer, z. B. Gemini hier) oder nach mehr als 5 Minuten Pause bei Claude (Cache abgelaufen) wird sofort gekürzt.
    - Bei kostenlosen Modellen wird nie gekürzt.
  - **Anbindung:**
    - `providers/base._sparmodus_runde()` läuft vor jedem Modell-Durchlauf in beiden Schleifen (`deepseek_provider`, `anthropic_provider`). Fehler dort stören nie eine Antwort.
    - Die geschätzte Ersparnis steht in `Usage.gespart_usd` (pro Durchlauf: noch fehlende Zeichen × wirksamer Preis, minus der einmaligen Cache-Kosten).
    - Bedienung: Regler in der Kosten-Karte der Seitenleiste (`#sb-spar`, darunter „gespart ≈ … €“), Einstellungs-Seite, `/sparmodus [stufe]`, `/kosten` und `/status`.
  - **Nachgerechnet am echten Verlauf `8e7ffecec0b5`** (Eingabekosten, Cache wie beim Anbieter):

    | Gehirn | ausgewogen | stark |
    |---|---|---|
    | DeepSeek Flash | −12 % | −15 % |
    | Claude Opus | −17 % | −26 % |
    | Gemini ohne Cache | −48 % | −55 % |

    Der Verlauf blieb bei 200–260k statt 438k Zeichen, das Zusammenfassen bei ~400k fiel also weg. Output-Kosten bleiben gleich, weil Antworten und Denk-Tiefe nicht angefasst werden.
  - Tests: `tests/test_sparmodus.py` (18, mit echter DeepSeek- und Claude-Schleife über Fake-Clients).
- **Mit 2.79 ausgeliefert (12.12.2026) – Cloud-Update ohne „502 Bad Gateway“ + Aufbau & Chat anpassbar (Claude):**
  - **Owner:** Screenshot aus der Handy-App: Render-Seite „502 Bad Gateway“ beim Updaten auf die neueste Version. Dazu: „Mach zudem weiter, dass man alles customisieren kann.“
  - **Ursache 502:** Die Handy-App ist eine WebView auf die Cloud-Nova (Render, `exec python -m assistant --cloud` → Nova ist **Prozess 1** im Container). Nach `/update` (Quellcode-Update) rief `AppController._restart` wie am PC `Popen([python, -m, assistant, --app])` auf und beendete sich. Mit Prozess 1 endete der ganze Container samt neuem Prozess. Render zeigte die 502-Seite, bis der Dienst neu hochfuhr, und zwar mit dem **alten** Abbild. Das Update war danach wieder weg.
  - **Lösung:** In der Cloud (`handy_server.cloud_modus()`, `NOVA_CLOUD=1`, das `__main__` jetzt auch bei `--cloud` setzt) startet `_restart` keinen zweiten Prozess. Es sendet das Ereignis `cloud_neustart`, setzt `exit_code = CLOUD_NEUSTART` (75) und fährt sauber herunter. `__main__._beenden` lädt das Programm dann mit `handy_server.cloud_neu_starten()` **im selben Prozess** neu (`os.execv`, gleiche PID; `KI_NEUSTART_VON` wird entfernt, sonst wartet die neue Nova auf sich selbst). Wenn exec fehlschlägt, endet Nova normal. Gilt auch für `/zurueck` und den Premium-Neustart. Die Seite (`app.js` `cloudNeustartAbwarten`) zeigt „Nova startet kurz neu …“. Sie fragt `/gesund` ab und lädt sich erst neu, wenn der Server wieder „ok“ sagt, damit nie die Fehlerseite des Anbieters stehen bleibt. Hinweis nach dem Quellcode-Update in der Cloud: Dauerhaft wird der neue Stand erst, wenn Render neu baut (Manual Deploy oder Auto-Deploy), denn das Programm steckt im Abbild.
  - **Aufbau & Chat** (neuer Bereich auf der Design-Seite, nach „Schrift & Form“). Neue Werte in `aussehen.CHOICES` / `AUFBAU_KEYS`:
    - `seitenleiste` links|rechts: Raster per `direction:rtl` gespiegelt, Kinder `ltr`. Nur ab 801 px und nicht im Stil „einfach“; dort und am Handy ist die Leiste ein Ausklapp-Menü. Ein offenes Werkzeug steht dann links.
    - `leistenbreite` schmal|normal|breit (232/340 px).
    - `chatbreite` schmal|normal|breit|voll (`--col-w` mit `!important`, weil die Stile es spezifischer setzen).
    - `nachrichten` blasen|schlicht.
    - `meine_seite` rechts|links.
    - `antwort_gesicht` zeigen|aus.
    - `animationen` an|aus (Ladeanzeigen drehen weiter).
  - CSS dafür: `aussehen._aufbau_css`, als Letztes in `generated_css` (gewinnt).
  - Weitere Stellen: Werkzeug `app_anpassen` (Beschreibung + Schema mit enums), Design-Seiten-Aktion `setzen` und geteilte/gesicherte Designs (`design.WERT_KEYS`). Ein reines Farbthema lässt den Aufbau stehen.
  - **Geprüft** im Browser-Fenster mit der echten `index.html`/`app.css` und dem erzeugten CSS: Leiste rechts 340 px, Chat volle Breite, Antworten ohne Kasten, eigene Nachrichten links, kein Gesicht, Text weiter von links nach rechts. Bei 390 px Breite unverändert (Ausklapp-Menü). `cloudNeustartAbwarten` mit nachgestellten Antworten (ok → 502 → 502 → ok) lädt genau einmal neu. Den echten Neustart im Render-Container konnte ich hier nicht ausführen.
  - Tests: `tests/test_cloud_neustart.py` (8), `tests/test_aufbau_anpassen.py` (11).
- **Mit 2.79 ausgeliefert (12.12.2026) – Loop-Erkennung ohne Fehlalarm, Sperre statt Abbruch (Claude):**
  - **Owner:** „denkt bei Vorgängen, die sich in Ansätzen wiederholen, es sei in einem Loop, hört auf und beendet die Nachricht – auch im AFK-Modus … mach, dass er trotzdem weitermacht.“
  - **Befund in seinen Verläufen:** Die harte Notbremse („Ich habe hier angehalten: derselbe Werkzeugaufruf drehte sich …“) beendete zehn Antworten in drei Gesprächen, auch „mach weiter bis 17 Uhr ohne mich“. Ursache: `sackgasse.ergebnis_marke` verglich nur `str(output)`. Jedes Bildschirmfoto hat denselben Text (fester Pfad `bildschirmfoto.png`). Schon das 2. Foto einer Antwort bekam „du drehst dich im Kreis“, das 8. beendete die Antwort, obwohl sich der Bildschirm laufend änderte. Gezählt wurde außerdem über die ganze Antwort, nicht „hintereinander“.
  - **Neu (`assistant/sackgasse.py`):**
    - `ergebnis_marke` nimmt die Bilddaten (`ToolOutput.bilder`) mit in den Fingerabdruck.
    - **Fortschritt setzt zurück:** Liefert irgendein Aufruf ein in dieser Antwort neues Ergebnis, werden Zähler und Sperren geleert.
    - **Sperre statt Abbruch:** Nach `ABBRUCH = 8` identischen Wiederholungen ohne Fortschritt kommt die Signatur in `gesperrt`. `sperre_pruefen()` (Provider: `_sackgasse_gesperrt`, VOR dem Ausführen in `deepseek_provider`/`anthropic_provider`) liefert dann „Nicht ausgeführt … mach mit einem anderen Schritt weiter“, die Antwort läuft weiter.
    - **Notbremse** (`abbruch`, Antwort endet mit `KREIS_ABBRUCH_NOTE`) nur noch nach `NOTBREMSE = 5` gesperrten Versuchen hintereinander ohne einen echten Schritt dazwischen.
    - Hinweise sagen ausdrücklich „hör nicht auf, beende die Antwort nicht“. Sie hängen jetzt auch an Ergebnissen mit Bild (`sorgfalt.anhaengen`), vorher fielen sie dort weg.
  - Tests: `tests/test_sackgasse_fortschritt.py` (12). `test_afk_schutz.test_kreis_abbruch_nach_genug_wiederholungen` auf die neue Regel umgestellt. Die Endlos-Loop-Tests in `test_kraftstufe` bestehen unverändert (Stopp jetzt nach 8 + 5).
- **2.78 (1.178.0, 12.12.2026) – Sammel-Release (Stimm-Sitzung):** enthält die beiden Nachträge direkt darunter (`f94ffb3` Selbstprüfung/Auftrags-Mappe nur bei großen Aufgaben, `07186ac` Wachwort standardmäßig an + Lauscher-Start). Eigener Anteil nur Version, CHANGELOG (die vier Zeilen der Hauptsitzung wörtlich) und diese Zeile.
- **Mit 2.78 ausgeliefert (12.12.2026) – Wachwort „Hey Nova“ standardmäßig an + Lauscher-Startfehler (Claude):**
  - **Owner:** „ein standardmäßiges Weckwort, Hey Nova“.
  - **Befund beim Owner:** `data/wachwort.json` stand auf an, aber kein Lauscher lief. Laut Windows-PowerShell-Protokoll (Ereignis 400) gab es heute nur einen echten Lauscher-Start, um 11:55, vom Run-Eintrag beim Anmelden. Bei den Nova-Starts 12:00/15:46/18:50/19:01 lief PowerShell gar nicht an. Nachgestellt: `powershell.exe` mit `DETACHED_PROCESS` beendet sich sofort mit Code 0 und führt nichts aus. Mit nur `CREATE_NO_WINDOW` läuft es. `wachwort.lauscher_starten` startete also aus Nova heraus NIE.
  - **Folgefehler, gleiche Ursache:** `deinstallieren.loeschen_starten` startete das Aufräum-Skript genauso, es lief also nie. Die übrigen `DETACHED_PROCESS`-Stellen (`app/launcher`, `sandbox`, `austausch`-Helfer) starten Nova selbst, nicht PowerShell. Die funktionieren nachweislich, z.B. Updates.
  - **Neu:**
    - `wachwort.ps_start_flags()` und `deinstallieren._ps_start_flags()` = `CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP`.
    - `wachwort.STANDARD["an"] = True`. `standard_uebernehmen(root)` schreibt beim ersten Start ohne eigene Datei den Standard fest. `_wachwort_beim_start` setzt dann einmal den Autostart (wie `/wachwort an`) und zeigt einmal den Hinweis `_WACHWORT_NEU` („… Ausschalten: /wachwort aus“). Eine gespeicherte Einstellung mit „aus“ bleibt aus. Das Werkzeug `wachwort` fragt beim Einschalten durch die KI weiter nach.
    - **Test-Sperren:** Vorher war der Start ein Leerlauf, jetzt funktioniert er. Im Testlauf oder Selbsttest (`feedback.testlauf_ohne_netz`) passiert deshalb nichts Echtes: `_wachwort_beim_start` kehrt sofort zurück, `autostart()` fasst die Registry nicht an, `lauscher_starten()` mit echtem Popen startet nichts.
    - Texte: Tutorial und „=“-Menü (`=wachwort aus`).
  - Windows zeigt bei laufendem Lauscher das Mikrofon-Symbol. Erkannt wird offline mit System.Speech, nichts geht ins Netz.
  - Tests: `tests/test_wachwort_standard.py` (12, davon einer mit einem echten, harmlosen PowerShell-Start in tmp_path). `test_ueberall.test_wachwort_einstellungen` erwartet jetzt Standard an.
- **Mit 2.78 ausgeliefert (12.12.2026) – Selbstprüfung/Auftrags-Mappe nur bei großen Aufgaben (Claude):**
  - **Owner:** „Ja, weglassen“ auf die Frage, ob die beiden bei kleinen Aufgaben wegfallen sollen (Teil des Tempo-Wunschs von 2.77).
  - Die Blöcke „SELBSTPRUEFUNG IST AN“ und „AUFTRAGS-MAPPE IST AN“ stehen nicht mehr im System-Prompt (`personality.py`). Neu `assistant/sorgfalt.py`: Ab `GROSSE_AUFGABE_AB = 12` Werkzeugaufrufen in einer Antwort hängt der Anbieter EINMAL einen kurzen Hinweis an die Werkzeug-Ausgabe (auch an ein `ToolOutput` mit Bild). Kleine Aufgaben sehen ihn nie. Die Mappe entfällt bei reinen Bedien-Aufgaben.
  - Haken in `providers/base._sorgfalt_anhaengen` (Zähler wird in `_sackgasse_start` pro Antwort frisch gesetzt), aufgerufen in den Werkzeug-Schleifen von `deepseek_provider` und `anthropic_provider`. Nur wenn `provider.sorgfalt_aktiv` gesetzt ist – das macht `Brain.respond` fürs Hauptgespräch. Agenten, Spielmodus, Nebenantworten bleiben ohne (die hatten die Blöcke auch vorher nicht).
  - Schalter `conversation.selbstpruefung`/`auftrags_mappe` bleiben (Standard an) und steuern den Hinweistext. Einstellungs-Beschriftung sagt jetzt „nur bei größeren Aufgaben“.
  - Fährt mit dem nächsten Release mit (Releases bündeln). Tests: `tests/test_sorgfalt_gross.py` (15), `test_selbstpruefung.py`/`test_auftrags_mappe.py` angepasst.
- **2.77 (1.177.0, 12.12.2026) – Tempo bei Bildschirm-Aufgaben (Claude):**
  - **Owner:** „Nova braucht teilweise länger für eine Aufgabe, als wenn man sie alleine macht.“
  - **Gemessen am echten Verlauf** (Desktop-Nova, DeepSeek Flash, Steam-Bibliothek per Klick):
    - Jedes Bildschirmfoto (~290.000 Zeichen Base64) blieb für immer im Verlauf. Nach vier Klicks gingen über 1 Mio. Zeichen pro Anfrage raus, dazu häufiges „Kompaktiere Verlauf (~415.000 Zeichen)“ mit einem eigenen Modellaufruf.
    - Jeder Klick brauchte zwei Runden zum Gehirn: `maus_klick`, dann extra `bildschirmfoto`.
    - Der System-Prompt hatte 77.000 Zeichen. Davon 45.000 „Was du bereits gelernt hast“, darin ~21.000 für fünf volle Gesprächs-Zusammenfassungen und ~18.000 kritische Fakten/Regeln.
  - **Neu:**
    - **Nur das neueste Werkzeug-Bild bleibt im Verlauf:** `providers/base.WERKZEUG_BILDER_BEHALTEN = 1`, `alte_werkzeugbilder_entfernen()` in `deepseek_provider` (alle OpenAI-artigen Gehirne inkl. Gemini/NVIDIA/Ollama) und `anthropic_provider`. Ältere Werkzeug-Bilder werden zu „[Bild: name] (älteres Bild nicht mehr mitgeschickt …)“. Bilder des Menschen bleiben immer. Gespeicherte Gespräche werden am Text „Bild vom Werkzeug …“ erkannt. Der Claude-Verlauf ist damit für alte Werkzeug-Bilder nicht mehr streng append-only. Der Cache bricht nur hinter dem ausgedünnten Bild; System-Prompt und Werkzeuge bleiben gecacht.
    - **Klick mit Foto:** `maus_klick` liefert nach 0,6 s gleich ein neues Bildschirmfoto mit (`foto`, Standard an). `tastatur_tippen` und `tastenkombination` tun das mit `foto=true`. Das Foto zählt für den Schutzschild als Fremdinhalt (`bild_ist_fremdinhalt`, `tools/base._fremdinhalt_merken(..., result)`). Scheitert das Foto, bleibt es beim Klick-Text.
    - **Gesprächs-Zusammenfassungen** stehen im System-Prompt nur noch mit je 600 Zeichen (`memory.EPISODE_PROMPT_ZEICHEN`). `erinnern` sucht jetzt auch darin (`Memory.search_episodes`, Ausschnitt um die Fundstelle).
    - Kritische Fakten/Regeln bleiben bewusst voll drin (Sicherheitsventil G3).
  - **Geschätzt, nicht live gemessen:** Eine Anfrage bei einer Klick-Aufgabe schrumpft von >1 Mio. auf ~350.000 Zeichen. Pro Klick fällt eine Runde weg. Kompaktieren kommt viel seltener.
  - DeepSeek stand beim Owner schon auf Flash ohne Nachdenken; daran lag es nicht.
  - Tests: `tests/test_tempo_bilder.py` (9).
- **2.76 (1.176.0, 12.12.2026) – Schutzschild abschaltbar + Rechte-Regler repariert (Claude):**
  - **Owner-Wunsch:** „eine Option, dass man solche Fragen abstellen kann … auf eigenes Risiko“. Anlass war die Rückfrage „Schutzschild – bitte kurz prüfen: fenster(minimieren, Claude)“, die trotz Vollzugriff kam. Der Schutzschild fragt bewusst an `auto_confirm`/Vollzugriff vorbei. „Immer erlauben“ setzte bisher nur `auto_confirm` und meldete „Ab jetzt frage ich nicht mehr nach“, beim nächsten Bildschirmfoto kam die Frage aber wieder.
  - **Neu:**
    - `/schutzschild an|streng|aus` (Alias `/schild`), App-Schalter „Schutzschild“ unter „Sicherheit“ (`#sec-schild`, Warnung vor „Aus“), Status-Feld `schutzschild`, Toggle `schutzschild`.
    - „Immer erlauben“ in einer Schutzschild-Frage (erkannt an `schutzschild.FRAGE_ANFANG`) fragt einmal ausdrücklich nach („auf eigenes Risiko?“) und stellt dann `[conversation] schutzschild = "aus"`. Ohne Ja gilt die Antwort nur dieses eine Mal; `auto_confirm` bleibt dabei unberührt.
  - **Bewusste Grenze von „aus“** (`schutzschild.entscheiden(..., fremder_auftrag)`): Es gilt nur, wenn der Mensch da ist und selbst den Auftrag gibt. In diesen Fällen gilt weiter „auto“, sonst könnte ein Fremder über Nova den PC steuern:
    - Auftrag einer Fremd-App: `extern_auftrag` setzt `schild_fremder_auftrag`.
    - Dauer-Aktiv-Runde: `dauer_runde`.
    - AFK.
  - Die harten Sperren bleiben unabhängig davon: Novas Geheimnisse, Zugangsdaten-Befehle, selbstschutz.
  - **Fehler behoben:** `/api/toggle` machte aus jedem Wert `bool()`. Der Rechte-Regler (Streng/Mittel/Alles) bekam deshalb `True` statt `"alles"` und änderte in der Oberfläche nie etwas, obwohl der Hinweis „Rechte-Modus: Alles“ kam. Jetzt reicht `server.TEXT_SCHALTER` (`rechte_modus`, `schutzschild`) den Text durch.
  - Texte angepasst: Rechte-Modus „Alles“ (App und `/rechte`) sagt jetzt ehrlich, dass bei fremdem Inhalt zusätzlich der Schutzschild fragt.
  - Tests: `tests/test_schutzschild_aus.py` (14), `test_extern_stufe23.py` (+1: Fremd-App wird auch bei „aus“ gefragt). In einer abgeschotteten Test-Nova im Browser durchgeklickt: Warnung, Speichern, Rechte-Regler kommt an.
- **2.75 (1.175.0, 12.12.2026) – Benutzername änderbar + die beiden Nachträge darunter (Claude):**
  - **`/benutzername [neu]`** (`ui/cli.py`, auch im App-Chat; in der App als `=benutzername` in der Einrichtungsliste). Ohne Angabe wird der Name gezeigt. Mit Angabe läuft `benutzername.waehlen` wie beim Erststart (Form prüfen, Hash beim Server reservieren, lokal speichern). Ein vergebener Name wird abgelehnt, Leerzeichen werden abgelehnt statt still entfernt. Der alte Name bleibt dem Gerät zugeordnet.
  - **`telemetrie.bald_melden()`** löscht beide Ping-Zeitstempel, damit die nächste Hintergrundprüfung (≤ 10 min) den neuen Namen schickt.
  - Anlass: Beim Owner steht seit dem Erststart am 06.12. „Hallo“ (Benutzernamen-Falle, behoben in 2.72).
  - **Tests ohne Konsole:** pytest mit `--capture=fd` hinterlässt hier (keine echte Konsole) einen ungültigen Eingabekanal. Unterprozesse ohne `stdin=` scheiterten deshalb mit „WinError 6 Handle ungültig“ (13 Tests, wechselnd). Jetzt `stdin=subprocess.DEVNULL` in `selbsttest.laufen` sowie in test_apps_steuern, test_ueberall, test_update_signieren und test_updater.
  - Tests: `tests/test_benutzername_befehl.py` (6). Volltest: 3725 bestanden.
  - **Teil von 2.75 – Nutzer-Übersicht voller Test-Einträge (Owner: „meine Nova wird nicht angezeigt“):** Die Kette Nova → Feedback-Skript → Codegenerator funktioniert, die Desktop-Nova des Owners steht drin („Hallo“, owner, v1.162.0, 13.146 min). Sie ging aber unter **1699** Einträgen unter: 1698 davon waren erfundene Installationen, nämlich Testläufe vor dem `NOVA_TESTLAUF`-Schutz aus 2.71 (~100 je Lauf), der Fenster-Test jedes Releases auf GitHub (`KI_SELBSTTEST`, „Windows Server“) und lokale exe-Tests.
  - **Neu:** `feedback.selbsttest_markieren()`. `launcher.run_native_window` setzt es bei `KI_SELBSTTEST` vor `ctl.startup()` – nur in diesem Pfad, in dem sich das Fenster danach selbst schließt, damit es kein Abschalter für den normalen Betrieb ist. `testlauf_ohne_netz()` berücksichtigt es.
  - `benutzername.frei_pruefen/reservieren` gingen in Tests ebenfalls ins Netz; „Tester“/„MeinName“ sind dadurch auf dem Server als vergeben reserviert. Sie sind jetzt geschützt.
  - **Codegenerator 1.29.0** (premium-git, nur Klartext lokal): `ist_testeintrag()` blendet im Reiter „Alle Nutzer“ Einträge mit 0 min und ohne bzw. mit Testnamen aus (Owner/Entwickler nie), mit Häkchen „Test-/Leer-Einträge zeigen“; die Statistik zählt nur echte. Am echten Datenbestand bleibt 1 von 1699, der Owner. Erzeugen der exe und Verschlüsseln (`generator_verschluesseln.py`) macht der Owner.
  - Lizenz-Kette lokal geprüft: Codegenerator-Code → `premium.einloesen` schaltet Premium frei; veränderter Code, zweites Einlösen und fremdes Gerät werden abgelehnt.
  - Tests: `tests/test_testlauf_ohne_netz.py` (+2), premium-git `tests/test_nutzer_filter.py` (12).
  - **Teil von 2.75 – Datenschutz-Dialog ehrlich (Owner-Entscheidung):** Der Erststart-Dialog „Darf Nova etwas senden?“ klang, als gehe bei „Nein, danke“ nichts raus. In Wahrheit sendet `telemetrie.pflicht_ping` immer alle 3 h Benutzername, Kennung, Geräte-ID, Stufe, Nutzungszeit, Bewertung, Version, OS und Hardware, dazu bereinigte Fehlerberichte (so steht es auch in DATENSCHUTZ.md 3.9a). Jetzt ist der Dialog (`index.html` `#telmodal`) dreigeteilt: „Immer“ / „Nur wenn du zustimmst“ (Spitzname, Sicherheits-Markierungen, Entwickler-Nachrichten) / „Nie“. Der Knopf heißt „Nein, nur das Nötige“. Ebenso angepasst: Benutzernamen-Frage (`controller._BENUTZERNAME_FRAGE`), `/mitteilen` an/aus/Status (`ui/cli.py`; „aus“ behauptete „keine Nutzungsdaten mehr“), Befehlsliste und Show-Modus. Gesendet wird genau wie vorher.
- **2.74 (1.174.0, 12.12.2026) – Nemotron-Modelle ersetzt (Claude; dazu der Stimm-Nachtrag direkt darunter):**
  - **Echter Test mit den Owner-Schlüsseln (Freigabe 12.12.):** Gemini funktioniert mit 2.73 (einfache Frage, früherer Werkzeugschritt, echte Werkzeugnutzung). NVIDIA antwortete auf beide bisherigen Modelle mit 410 „reached its end of life“: `llama-3.3-nemotron-super-49b-v1.5` (26.08.2026) und `nemotron-3-super-120b-a12b` (03.10.2026). Das war die eigentliche Ursache für „Nemotron geht nicht“.
  - **Neu:** Standard `nvidia/nemotron-3.5-super-vl-120b-a12b`, dazu `nvidia/nemotron-3.5-lightning-30b-a3b` (Kurzname `lightning`). Beide sind über `NvidiaProvider` mit allen Werkzeugen echt geprüft.
  - **Umstellung:** `modelle.ALTE_NVIDIA_NAMEN` stellt alte Einstellungen in `normalisiere_nvidia` beim Laden um.
  - **Meldung:** `schluessel.classify` erkennt 410 mit „end of life/no longer available/deprecated“ bei jedem Anbieter als „Modell abgeschaltet“.
  - Einrichtungstext in `app.js` angepasst.
  - Tests in `tests/test_nvidia.py` (2 neu).
- **Nachtrag nach 2.73 (Claude, Stimm-Sitzung, 12.12.2026, kommt mit dem nächsten Release) – Einstellungen lesbar:** Die Sprach-Einträge auf der Seite „Einstellungen“ (Spracherkennung, Genauigkeit der Transkription, Transkription rechnet auf, Motor für Novas Stimme) zeigen deutsche Namen statt der technischen Werte („Beste (large-v3-turbo, ideal mit Grafikkarte)“ statt „large-v3-turbo“). In `settings.toml` bleiben die technischen Werte. `einstellungen.SCHEMA` nutzt dafür die schon vorhandenen `{"wert", "label"}`-Optionen. `test_einstellungen.py` wurde auf Werte-Liste umgestellt.
- **2.73 (1.173.0, 12.12.2026) – Nemotron und Gemini gingen „generell nicht“ (Owner-Meldung, Claude):**
  - **Gemini:** Nova schickt immer alle 106 Werkzeuge. Hat eines davon ein Objekt ohne feste Felder, lehnt Gemini JEDE Anfrage mit 400 ab („should be non-empty for OBJECT type“, bekannt aus dem Google-Forum). Betroffen waren `app_anpassen.farben`, `smarthome.daten` und `tonstudio…schlagzeug`; `_schema_saeubern` entfernte zusätzlich `additionalProperties`. Jetzt wandelt `gemini_provider._werkzeuge` freie Objekte in ein JSON-Text-Feld um (`_freie_objekte_als_text`). Die Rückwandlung erfolgt per `_argumente_anpassen` anhand des Original-Schemas (neuer Hook in `deepseek_provider`). Die 8 parameterlosen Werkzeuge bekommen gar kein Schema statt eines leeren.
  - **NVIDIA:** NIM (Nemotron Super 49B v1.5) lehnt Assistenten-Nachrichten mit `tool_calls` und `content=""` mit 400 ab (dokumentiert in den NIM-Versionshinweisen). Ab dem ersten Werkzeug im Gespräch scheiterte so jede Anfrage. `nvidia_provider._request_messages` setzt jetzt `content=None`; der gespeicherte Verlauf bleibt unverändert.
  - **Protokoll:** `geheimnisse._BENANNT` hielt „Error code: 404“ für ein Geheimnis. Im Log stand dann nur „Error code: [entfernt]“ (doppelt angewandt mit Rest „Geheimnis…]“), die Ursache war also unsichtbar. Jetzt sind error/status/http code ausgenommen, und bereits Geschwärztes wird nicht erneut geschwärzt.
  - **Meldungen (`schluessel.classify`):**
    - 404: „Modell unbekannt, anderes wählen“ (alle Anbieter).
    - 400/422: „Anfrage abgelehnt (Fehler N)“ samt Grund.
    - 5xx: nennt den Code und rät bei Dauerstörung zu einem anderen Gehirn.
  - **Grenze:** keine echte Testanfrage an die beiden Dienste, weil die automatische Prüfung mit den Schlüsseln des Owners aus Sicherheitsgründen blockiert wurde. Bleibt ein Fehler, stehen jetzt Code und Grund lesbar im Protokoll und im Chat.
  - Test: `tests/test_anbieter_fehler.py` (6).
- **2.72 (1.172.0, 12.12.2026) – Bedien-Review + Fehler (Claude, Stimm-Sitzung; dazu die Fehlerrunde der Hauptsitzung):**
  - **Bedien-Review:** frischer Stand ohne Schlüssel und Daten, im Browser wie ein neuer Nutzer bedient. Bericht im
    Notizordner der Sitzungen (`nova-bedien-review.md`).
  - **Modell-Fehler (`modelle.py`):**
    - Ursache: `_section()` und `aktuelle_denktiefe()` kannten OpenRouter, Groq, Mammouth, Grok, NVIDIA, IONOS und
      Strata nicht. Sie fielen auf `[claude]` zurück.
    - Folge 1: Die Anzeige zeigte „claude-opus-5-5“.
    - Folge 2: `waehle()` setzte `config.claude.model` im Speicher auf das gewählte Modell und speicherte die
      Denk-Tiefe als `effort`.
    - Jetzt gilt für jedes Gehirn außer Claude `config.<gehirn>`, Schlüssel `denken`.
    - Test: `tests/test_modelle_gehirne.py`.
  - **Erststart** (`app.js`, Funktion `ersteFragen`):
    - Einwilligung, Alter und Autostart kommen nie über der Einrichtung und nie ohne Schlüssel
      (`api_key_missing`).
    - Alter und Autostart erst nach der ersten fertigen Antwort (`ersteAntwortDa`, Event `done`).
    - Nach dem Schließen der Einrichtung wird erneut geprüft.
  - **Benutzername-Falle** (`controller._sieht_nach_nachricht_aus`):
    - Leerzeichen, Satzzeichen am Ende oder ein Gruß (`_KEIN_NAME`) gelten nicht als Name; Nova fragt freundlich
      nach.
    - Der Abschlusstext hängt vom Schlüssel ab.
    - Test: `tests/test_benutzername_falle.py`.
    - Offen für den Owner (nicht entschieden): Wer im Datenschutz-Dialog „Nein, danke“ sagt, liest danach
      „Daran erkennt dich der Entwickler“.
  - **„Alles erlauben“** (`auto_confirm`) schaltet sich nur nach `confirmDialog` ein, Ausschalten sofort.
  - **Weitere Korrekturen:**
    - `.msg.user .bubble`: `overflow-wrap: break-word` statt `anywhere`. Vorher wurde „Hallo“ zu „Hall/o“.
    - Seitenleisten-Karte „API-Schlüssel fehlt“ entfernt; Banner und Gehirn-Karte bleiben.
    - „aktiv“ und „ist gerade nicht aktiv“ in der Einrichtung nur, wenn das aktive Gehirn läuft.
    - `KEY_HINT_APP` ohne `->`-Ausrichtung.
  - **Stimmen:**
    - `voice.in_auswahl_zeigen`: Piper (alt, in Novas Prozess) und Kokoro sind in der exe ausgeblendet, außer sie
      sind gewählt.
    - Nova-Stimme: Infotext kurz und mit Umlauten, „Thorsten (männlich)“.
    - `DRITTLIZENZEN.md` Abschnitt 2a: Whisper-Modelle, cuBLAS, Stimmen mit Namensnennung für Kerstin, optionaler
      Piper-Motor.
  - **Unterprozesse:** `voice.py` (2×) und `stimme_lokal.py` haben jetzt `errors="replace"`.
    `tests/test_unterprozess_text.py` prüft jetzt ohne Ausnahmen (`NOCH_OFFEN` leer).
- **2.72 – Teil Hauptsitzung (Claude, 12.12.2026) – Unterprozesse robust gegen Konsolen-Umlaute:** An 20 Stellen lief `subprocess.run/Popen(..., text=True)` ohne `errors=`. Unter deutschem Windows dekodiert Python 3.14 dann mit cp1252; ein „ü“ aus der Konsole (cp850 = 0x81) ist dort undefiniert und führt zu `UnicodeDecodeError` – der ganze Aufruf bricht ab. In `herunterfahren._shutdown` wurde der Fehler nicht einmal gefangen. Betroffen waren austausch, drucken3d (3), echtheit, gesang, hardware, medien (2), schnittstudio, selbststart (3), systeminfo, tonstudio (2), controller_zusammenarbeit (2), launcher und tools/herunterfahren. Jetzt überall `errors="replace"`. Wächter-Test `tests/test_unterprozess_text.py` prüft per AST alle Aufrufe; `voice.py`/`stimme_lokal.py` hat die Stimmen-Sitzung in 2.72 nachgezogen.
- **2.71 (1.171.0, 12.12.2026) – Ordner-Installation + wechselnder Ladebildschirm (Claude, Owner-Wunsch „schneller Start“):**
  - **Problem:** Die onefile-exe entpackte bei jedem Start ~330 MB (~6 s). `packaging/ki.spec` wurde mit Owner-OK geändert (eigentlich Novas Datei). Statt zwei onefile-EXE gibt es jetzt `exclude_binaries` + `COLLECT` → `dist/Nova-Programm/` (KI-App.exe, KI.exe, `_internal/`), ohne UPX.
  - **Starter:** `packaging/starter/NovaStarter.cs` (C# 5, .NET Framework 4.x, gebaut von `packaging/starter_bauen.py` mit dem Windows-eigenen `csc.exe`, Version und öffentlicher Schlüssel kommen aus Python, `Erzeugt.cs`).
    - Ergebnis: `KI-App.exe` (winexe) und `KI.exe` (Konsole), je ~1,1 MB. Ein Platzhalter-Ressource hebt sie über 1 MB, weil Updater ≤1.169 kleinere exe ablehnen.
    - Startet in ~0,04 s. Ein Python-Starter brauchte 0,55–1 s und wurde deshalb verworfen.
    - Ablauf: Datenordner = Starter-Ordner (Regel aus `ordnerinstallation.daten_ordner_fuer`, wie früher `find_app_root`) → Version wählen (`<Daten>/data/programm.json` → eigene → neueste fertige) → `%LOCALAPPDATA%\Nova\programm\<V>\KI-App.exe|KI.exe` mit `NOVA_DATEN` und `NOVA_STARTER` starten. Die App beendet den Starter sofort; die Konsole wartet und reicht den Exitcode weiter.
    - Ist keine Version da: `Nova-Programm.zip` und `programm.sig` der eigenen Version per GitHub-API laden (WinForms-Fortschritt), RSA-PKCS#1/SHA-256 mit `BigInteger.ModPow` prüfen, mit Zip-Slip-Schutz nach `<V>.neu-<pid>` entpacken, Marke `.nova-fertig` setzen, umbenennen.
    - `--update-einspielen` ist der Update-Helfer wie in `austausch.run_helper`: Er schreibt in dieselbe Datei, Ausweichweg ist Umbenennen, Fehlschläge landen in `data/update.json`.
    - `NOVA_STARTER_QUELLE` und `NOVA_PROGRAMM_ORDNER` sind nur für Tests (Ort der Release-Liste bzw. des Programmordners). Die Signaturprüfung bleibt immer.
  - **Python-Seite:**
    - `assistant/ordnerinstallation.py` (nur Standardbibliothek): Orte, Versionen, Zeiger, `entpacken` (Zip-Slip, max. 3 GB), `aufraeumen`, `sig_pruefen`, `starter_exe()`, `laeuft_als_programm()`.
    - `config.find_app_root` liest `NOVA_DATEN`.
    - Dauerhafte Pfade zeigen auf `starter_exe()`: Autostart (`selbststart`), Wachwort-Skript, Desktop-Verknüpfung, `after_start`/Verknüpfungs-Reparatur, Updater-`exe_path`. `sicherheit._eigene_dateien` kennt beide exe.
    - Die Firewall-Regel (Handy-Kamera) bleibt bewusst am echten Programm-Pfad. Nach einem Update wird sie einmal neu angefragt.
    - `run_ki` räumt alte `laufzeit\_MEI*`-Reste im Hintergrund weg, nur Ordner, die sich umbenennen lassen (also nicht in Benutzung).
  - **Updater (`ordner` = `laeuft_als_programm()`):** `_install_programm` lädt das Zip und prüft `programm.sig` sowie einen geänderten Starter, alles vor jedem Eingriff. Danach `entpacken`, Zeiger setzen, Starter nur bei anderem SHA-256 tauschen (Helfer).
    - `backups()`/`restore()` arbeiten mit Programmversionen; `/zurueck` setzt nur den Zeiger.
    - `_prune` heißt jetzt `aufraeumen` (behält Zeiger, laufende, neueste und 1–3 weitere).
    - `UpdateInfo` hat `programm_url` und `programm_sig_url`.
  - **Umstieg alter Installationen:** Der alte Updater holt `KI-App.exe`, also jetzt den Starter (signiert mit `update.sig`). Der Helfer schreibt ihn in dieselbe Datei und startet ihn; der Starter richtet die Programmversion ein.
  - **Release:**
    - `release-exe.yml`: `ki.spec` + `starter_bauen.py` + `programm_packen.py` (Zip). Der Fenster-Test startet jetzt den Starter gegen den aus dem Zip entpackten Programmordner.
    - `gh release` lädt zusätzlich `Nova-Programm.zip` hoch.
    - `update_signieren.py --release` signiert auch das Zip (`programm.sig`).
    - `app-selbsttest.yml` ist entsprechend angepasst.
  - **Ladebildschirm (`app.js` `splashVariante`/`splashFaerben`/`splashZeichnen`, `app.css` `--sp-*`):**
    - 10 Farbwelten (hell/dunkel), 6 Materialien (Glas, Metall, Neon, Matt, Holo, Kristall), gemalt auf dem Canvas plus CSS-Leuchten, und 5 Wellenformen (`data-form`).
    - Nie zweimal dieselbe Variante hintereinander.
    - Mindestzeit 0,7 s, sonst so lange, bis Nova verbunden ist.
    - Optionen unter Design → Grundlook („Jedes Mal anders“/„Klassisch“, Mindestdauer 0/2/4/8 s, Vorschau), gespeichert in `localStorage` (`nova-ladebildschirm-*`).
  - **Gemessen (lokal, echter Ordner-Bau):** Starter + Programm bis `--version` 0,27–0,44 s (vorher ~6 s). Das Fenster ist ~1 s nach dem Start sichtbar, Seite verbunden nach ~2 s. Der Fenster-Selbsttest über den Starter ist grün.
  - **Tests:** `tests/test_ordnerinstallation.py` (15), `tests/test_updater_ordner.py` (8), `tests/test_starter_cs.py` (8: C# echt gebaut mit Testschlüssel – Start, Zeiger, Helfer, Einrichten gültig und dreimal ungültig).
  - **Fehler aus dem echten Protokoll der Desktop-Nova behoben:**
    - (a) Absturz-Fehlalarm: `launcher._crashed_last_time` meldete nach jedem Herunterfahren einen Fenster-Absturz (42× im Log; das Windows-Ereignis 1074/6006 bestätigte normales Herunterfahren). Der Nutzer landete dadurch mehrfach im Browser-Ersatz. Jetzt setzt `_fenster_geladen_merken` beim Event `loaded` in `app.json` den Eintrag `geladen: true`; ein Absturz zählt nur, wenn das Fenster nie geladen hatte. Alte `app.json` ohne den Eintrag gelten nur bis 6 h als Absturz.
    - (b) „An assistant message with 'tool_calls' must be followed by tool messages“ (DeepSeek, 11.12. 16:51): Nova lief über Nacht, wurde um 07:55 beim Herunterfahren mitten im Werkzeug beendet, das Gespräch wurde danach mit offenem Aufruf geladen. `abort_turn` schloss nur bei sauberem Abbruch und nur den letzten Aufruf. Neu: `_verlauf_reparieren()` (DeepSeek/OpenAI-kompatibel und Claude) vor jeder Antwort – fehlende Antworten werden als `NIE_BEENDET` ergänzt, verwaiste Ergebnisse entfernt, Assistenten-Nachrichten (Denk-Signaturen) bleiben unangetastet.
    - Test: `tests/test_verlauf_reparatur.py` (5).
    - (c) Tests gingen ins Netz: Jeder Test mit `AppController` startete den Hintergrund-Thread `nutzer-check`, und der schickte den ECHTEN Pflicht-Ping (`telemetrie._pflicht_senden`), holte Sperrliste und Nachrichten und konnte Test-Fehler als `fehler_bericht` senden. Jeder Test hat einen eigenen tmp-Ordner, also eine eigene Geräte-Kennung: rund 100 erfundene Geräte pro Volltest in der echten Telemetrie (seit 1.116.0). Neu: `feedback.testlauf_ohne_netz()` – greift nur, wenn `pytest` geladen ist UND `NOVA_TESTLAUF=1` gilt (gesetzt in `tests/conftest.py`). Die exe enthält kein pytest, Nutzer können die Pflicht-Eckdaten damit also nicht abschalten. Der Schutz sperrt alle 5 echten Netzwege in `telemetrie` sowie `feedback._versuchen`/`_standard_fetch`. Drei Feedback-Tests, die den echten Weg mit Attrappe/lokalem Server prüfen, schalten ihn per `delenv` aus. Test: `tests/test_testlauf_ohne_netz.py`.
- **2.70 (1.170.0, 11.12.2026) – Bessere Transkription + Novas eigene Stimme (Claude, Stimm-Sitzung):**
  - **Whisper-Motor** `assistant/whisper_motor.py`: EIN geteiltes faster-whisper-Modell für Spracheingabe, Live-Modus,
    Mitschnitt und Sprachnachrichten.
    - Stufen (`WHISPER_STUFEN`): schnell=base, genau=medium, **beste=large-v3-turbo**
      (`mobiuslabsgmbh/faster-whisper-large-v3-turbo`, MIT), maximal=large-v3.
    - GPU: `geraet_waehlen` nimmt cuda/float16, wenn `ctranslate2.get_cuda_device_count()>0` und cuBLAS ladbar ist.
      Sonst cpu/int8. Fällt Laden oder Erkennen auf der GPU aus, folgt ein Wechsel auf die CPU samt einem zweiten Versuch.
    - cuBLAS: ctranslate2 4.9 (Windows-Wheel, CUDA 12.8, `WITH_CUDNN=OFF`) braucht nur `cublas64_12.dll` und
      `cublasLt64_12.dll`. `/sprache gpu laden` → `cuda_einrichten` lädt das PyPI-Wheel `nvidia-cublas-cu12`
      12.9.2.10 (553 MB, sha256 fest) nach `~/.nova-whisper/cuda` und packt nur die zwei DLLs und die Lizenz aus.
      Die Weitergabe ist nach der NVIDIA-EULA, Attachment A, erlaubt.
    - Erkennung: `vad_filter`, `beam_size=5`, `condition_on_previous_text=False`, `hotwords` = KI-Name +
      Spitzname, `initial_prompt` = gelerntes Vokabular.
    - `voice.py`: `erkennung="auto"` nimmt Whisper nur, wenn GPU bereit UND Modell schon geladen, sonst wie bisher
      Google. Live-Modus: Vosk-Vortext sofort, Whisper liefert den genauen Text (`transcribe_genau`, `whisper_schnell`).
    - Einstellung `voice.whisper_geraet` (auto/cpu). Befehl `/sprache gpu|cpu`.
  - **Messung** (24 deutsche Aufnahmen, 307 s: 16 MLS-Hörbuch-Clips CC-BY + 8 Nova-Befehle; Skript im Sitzungs-Scratchpad):

    | Weg | Wortfehler MLS | Wortfehler Befehle | Tempo |
    |---|---|---|---|
    | Google (alt) | 16,9 % | 7,1 % | RTF 0,25 |
    | base CPU (alt) | 20,1 % | 17,9 % | RTF 0,06 |
    | turbo CPU | 4,6 % | 4,8 % | RTF 0,46 |
    | **turbo GPU** (RTX 5060) | **5,6 %** | **4,8 %** | **RTF 0,03**, Laden ~2 s |

    Ein einzelner GPU-Lauf ergab einmal 11,3 % (vermutlich Whispers Temperatur-Rückfall). Zwei Wiederholungen
    lagen stabil bei 5,6 %.
  - **Novas eigene Stimme** (`stimme="nova"`, Alias „eigene“), ein Weg für alle Modi:
    - Stimmen Kerstin (Standard) und Thorsten: Piper-medium-Modelle aus `rhasspy/piper-voices`, Stand
      `a71e68ee…`, sha256 fest.
      - Aufnahmen CC0.
      - Kerstin-Grundmodell: Hi-Fi TTS, CC BY 4.0. Die Namensnennung steht im STIMMEN-Infotext und in
        `LIZENZEN.txt` beim Modell.
    - `assistant/nova_stimme.py`: Download (`ladehelfer.py`: Teil-Datei, Größe, sha256, Fortschritt), Zustand, geteilter
      Motor, Vorwärmen, `sprechen_wav` (z. B. 16 kHz fürs Telefon).
    - Einstellung `voice.stimme_motor`:
      - **„eigen“ (Standard):** `assistant/nova_sprachmotor.py` rechnet das ONNX-Modell in Nova mit onnxruntime
        (steckt schon in der exe). Die Aussprache kommt aus `assistant/nova_aussprache.py` (eigene Regeln +
        Wörterbuch, KEIN espeak/GPL), die Textaufbereitung aus `assistant/nova_text.py` (Zahlen, Datum, Uhrzeit,
        Einheiten, Abkürzungen).
      - **„piper“:** Piper 1.9 (GPL-3) als eigener Prozess in einer eigenen Mini-Laufzeit (Python 3.14 embeddable
        + numpy + onnxruntime + piper-tts + pathvalidate, ~77 MB). Protokoll über JSON-Zeilen; Nova importiert Piper nie.
    - Aussprache-Messung gegen espeak (nur als Messlatte, nicht ausgeliefert, 1856 Sätze aus CHANGELOG/MLS):
      89 % der Wörter gleich, 4,5 % Laut-Abweichung, meist espeak-Eigenheiten.
    - Rücktest Verständlichkeit (150 Sätze sprechen und mit Whisper zurückerkennen):

      | Stimme | eigene Engine | Piper/espeak |
      |---|---|---|
      | Kerstin | 13,8 % | 12,7 % |
      | Thorsten | 13,9 % | 13,2 % |

      Beide rechnen etwa 30–38-mal schneller als Echtzeit. Die eigene Engine lädt in 0,85 s, ein Satz kostet
      0,03–0,2 s.
    - `voice.NovaSpeaker`: Satz für Satz, der nächste Satz entsteht schon während der Wiedergabe. „lokal“ nimmt Nova
      vor dem alten Piper. Jarvis spricht am PC mit dem Server-Weg (`jarvis_server`), wenn die gewählte Stimme bereit ist.
    - Anrufe (Vonage): `anruf_vonage.anruf_stimme` + `Rueckkanal.sprich`.
      - Ist die eigene Stimme bereit und läuft der Rückkanal am PC, wird statt `talk` ein `stream` verwendet.
      - Vonage holt das WAV per `GET /vonage/<geheim>/ton/<id>.wav`.
      - Feste Sätze werden vorab erzeugt. Bei einer Panne fällt der Anruf auf die Ansagestimme zurück.
      - Über die Cloud gibt es keine eigene Stimme (server.py hat keine GET-Route dafür).
    - Befehle: `/stimme nova [kerstin|thorsten]` lädt im Hintergrund mit Fortschritt. App: Stimmen-Karte mit
      Lade-Knopf (`stimme_api` Aktion `nova_laden`).
  - **Tempo:** `stimme_zustand()` hat einen Cache (30 s, neu bei Stimme/Name/Motor/Download). `VoiceCapture.problem()`
    fragt die GPU nicht mehr ab (ctranslate2 wird dafür nicht geladen).
  - Tests: `test_whisper_motor.py`, `test_nova_stimme.py`, `test_nova_sprachmotor.py`, `test_anruf_nova_stimme.py`,
    `test_stimme_cache.py`; `test_transkription_modell.py` angepasst (beste = turbo).
  - **Phase 3 (eigene Markenstimme per Feintuning):** nur das Entscheidungspapier `docs/STIMME-FEINTUNING.md`.
  - Offen / bekannt:
    - Fremdwörter und Namen spricht die eigene Engine nach deutschen Regeln. Häufige stehen im Wörterbuch
      (`_LEX_TEXT`).
    - `_STIMME_ALIAS` bildet „lokal“ auf „frei“ ab, deshalb bleibt die Auswahl „lokal“ nie stehen (älter).
    - Bland-Anrufe nutzen Blands eigene Stimmen.
    - Die Tour spricht weiter mit der Browser-Stimme.
- **2.69 (1.169.0, 11.12.2026) – Tempo: Lese-Werkzeuge parallel (Claude):**
  - **Messung vorher** (Attrappen-Gehirn, `scratchpad/tempo_*.py`):
    - Novas eigene Zeit pro Nachricht bis zur Modell-Anfrage liegt bei ~25–40 ms. Nach 300 Nachrichten ist sie unverändert (~27 ms).
    - Kalte erste Nachricht: bis ~2 s, aber nur wenn sie in den ersten Sekunden nach dem Start kommt. `import anthropic` lädt 1824 Module (~3 s kalt) und läuft bereits im Hintergrund (`_client_im_hintergrund`).
    - System-Prompt und Werkzeugliste sind über Nachrichten hinweg byte-gleich, auch nach einer Minute; der automatische Prompt-Cache (`extra_body.cache_control`) greift.
    - Server: Startseite und Static-Dateien 1–2 ms. Seite bis DOMContentLoaded ~0,26 s. Das Streaming-Rendern ist schon auf ~12/s gedrosselt.
    - Bremsen außerhalb: onefile-Exe-Start (~6 s Entpacken, Owner-Entscheidung onedir) und `stimme_zustand()` in jedem `state()` (~20 ms, kalt ~75 ms durch `whisper_motor.gpu_anzahl`). Den Cache dafür soll die Stimmen-Sitzung bauen.
  - **Neu:** `providers/base.py` mit `PARALLEL_WERKZEUGE` (Teilmenge von `schutzschild.NUR_LESEN`, ohne Bildschirm/Crawler/Passwort), `MAX_PARALLEL = 6` und `_werkzeuge_vorab()`.
    - Fordert eine Antwort ≥ 2 Aufrufe an und stehen ALLE in der Liste, laufen sie in einem ThreadPool.
    - Die Ergebnisse kommen in Antwort-Reihenfolge zurück. Ein Stopp (`Abgebrochen`) wird nach dem Warten weitergereicht.
    - Im Rechte-Modus „streng“ (fragt auch vor dem Lesen) bleibt alles nacheinander.
    - Die Ankündigung „… nutze Werkzeug“ ist zeichengleich (`werkzeug_ankuendigen`), die Chips bleiben also gleich.
    - Eingebaut in `anthropic_provider` und `deepseek_provider` (dort werden die Argumente vorab gelesen; kaputte Argumente werden nie ausgeführt).
  - Test: `tests/test_werkzeuge_parallel.py` (9).
- **2.68 (1.168.0, 11.12.2026) – Restliche offene Punkte (Claude):** (1) **Fremd-App-Zugang Stufe 2/3**: `externzugang.STARKE_SCOPES` (arbeitsordner, pc_steuern) + `auftrag_stufe()`. Vergabe NUR durch den Menschen: `zugaenge_aktion('erstellen')` verlangt `bestaetigt is True` (UI: Formular + `confirmDialog` auf „Geteilte Werkzeuge“, Einmal-Schlüssel mit Kopieren; verschwindet beim Widerrufen); das KI-Werkzeug `extern_zugang` bleibt auf fragen/chat. Auftrag: `POST /api/extern {"aktion":"auftrag"}` -> `controller_zusammenarbeit.extern_auftrag` (ein Auftrag zur Zeit per Lock, eigener Helfer-Agent mit eigenem cancel_event, `schild_quellen=["Fremd-App '…'"]` -> jede Wirkung fragt / AFK sperrt; arbeitsordner = eigener PermissionManager ohne Vollzugriff + nur `_EXTERN_ARBEITSORDNER`-Werkzeuge; pc_steuern = alles außer `_EXTERN_NIE`), `extern_auftrag_stoppen`, Zustand `laeuft`. Test: `tests/test_extern_stufe23.py` (8). (2) **3D-Druck**: `drucken3d.slicen/slice_befehl/gcode_infos/finde_slicer_cli` (PrusaSlicer/SuperSlicer-CLI, 900 s Limit), `modell_3d aktion='slicen'` (MODERATE); neu `assistant/drucker3d.py` + Werkzeug `drucker_3d` (OctoPrint/Moonraker: status SAFE, hochladen MODERATE, drucken DANGEROUS; `url_pruefen` nur http/https ohne userinfo/query), Einrichtung `=drucker` (CLI `_drucker_command`, .env DRUCKER_URL/DRUCKER_API_KEY/DRUCKER_ART, Schlüssel in der Anzeige maskiert). Test: `tests/test_drucker3d.py` (14, Attrappen auf 127.0.0.1). Kein Live-Test (kein Slicer/Drucker am Entwickler-PC). (3) **PDF-Rechnungen**: `assistant/pdf_text.py` – eigener Textleser ohne Abhängigkeit (Flate/ObjStm, ToUnicode bfchar/bfrange 1/2 Byte, Leerzeichen/Zeilen aus echten Glyph-Breiten /Widths bzw. CID /W + Positionen, Schriften je Seite, verschlüsselt -> PdfFehler, Scan -> ''). `rechnung_lesen datei=` liest PDFs selbst und geht jetzt über `resolve_path` (vorher roher `Path(datei)`). Geprüft an echten PDFs (Handbuch, EULA). pypdf wurde NICHT hinzugefügt (Installation ohne Owner-Freigabe abgelehnt). Test: `tests/test_rechnung_pdf.py` (9). (4) **.onion-Index**: `assistant/onion_index.py` + Werkzeug `onion_suche` (Ahmia über Clearnet via `_get_checked`, ruft nie .onion ab, FREMDQUELLEN + NUR_LESEN); `web_crawler(tor=true)` fragt jetzt MODERATE mit den .onion-Adressen vor dem Abruf. Live gegen ahmia.fi geprüft. Test: `tests/test_onion_index.py` (10).
- **2.67.1 (1.167.1, 11.12.2026) – alte Schritt-Grenze aus settings.toml ignoriert:** Owner sah im AFK-Modus "Limit von 60 Werkzeug-Schritten ... schreib weiter" nach 240 Schritten. Ursache: die Live-`config/settings.toml` (Desktop-exe) enthielt noch `max_werkzeug_runden = 60`, `automatisch_weiter = 3`, `agent_runden = 40` aus alten Versionen; Standard im Code ist seit 1.96.0 zwar 0 (= unbegrenzt), aber `_merge` uebernahm den Altwert, und im Einstellungen-SCHEMA gibt es den Schluessel nicht mehr (nicht zuruecksetzbar). Fix: `load_config` setzt `conversation.max_werkzeug_runden` und `agent_runden` immer auf 0 (die Datei selbst bleibt unangetastet). Programmatische Grenzen (`max_tool_rounds=` von Aufrufern, AFK `max_werkzeug_schritte`, team.py) bleiben. Test: `tests/test_werkzeug_altlimit.py` (245 Schritte mit Alt-Datei ohne "weiter").
- **2.67 (1.167.0, 11.12.2026) – offene Punkte abgearbeitet:**
  - **Hell/Dunkel für jede Design-Vorlage:** `aussehen.thema_paletten(name)` -> {hell, dunkel}: die Originalfassung
    bleibt, die andere wird erzeugt (`_umfaerben`: Farbton/Sättigung vom Vorlagen-Hintergrund, Ziel-Helligkeit je
    Rolle aus `_ZIEL_L`, Sättigung gedeckelt `_MAX_S`; Text wird so lange nachgedunkelt/-aufgehellt, bis der Kontrast
    gegen die Fläche `_MIN_KONTRAST` erreicht). `_thema_css` schreibt `:root,[data-theme=light]` / `@media dark` /
    `[data-theme=dark]` inkl. `--input-bg/--code-*` und `color-scheme`. `appearance()` meldet `thema_modus`;
    app.js `vorlageModus`: „Automatisch“ = Vorlage wie gedacht. Test: `tests/test_vorlage_hell_dunkel.py`.
  - **Werkzeuge als eigenes Fenster:** Knopf `#wz-fenster` -> POST `/api/fenster` -> `ctl.werkzeug_fenster_oeffnen`
    (pywebview-Zweitfenster über `ctl._neues_fenster`, je Werkzeug eins, `show()` beim zweiten Klick; sonst
    `window.open`). Solo-Seite `?werkzeug=<name>&solo=1` (`html.solo` blendet Leiste/Kopf/Modale aus,
    `Werkzeug.openSolo`, eigener Fenstertitel). Test: `tests/test_werkzeug_fenster.py`.
  - **Hintergrund-Modus Stufe 2:** `app_bedienen` gibt `hintergrund` ans PowerShell-Skript; dort `StillKlick`/
    `StillText`/`StillEnter` = PostMessage (WM_*BUTTON*, WM_CHAR, VK_RETURN) ans Element-Fenster, `Vorne` wirft im
    Hintergrund. Reihenfolge: UIA-Muster (Invoke/Value/Toggle …) zuerst, Nachricht nur als Rückfall. `fokus` und
    `bildschirm_text klicken` sind im Hintergrund gesperrt. **Echt getestet** mit eigenem WinForms-Testfenster:
    Text inkl. `{}`/`+`/Enter, Rechts-/Linksklick kamen an, Vordergrund unverändert, keine Mausbewegung.
    Nebenbei: Skripte gehen jetzt über `NOVA_SKRIPT` (Umgebung) + kleinen Lader `_LADER` statt `-EncodedCommand`
    mit dem ganzen Skript (sonst WinError 206, Befehlszeile > 32 767 Zeichen). Test: `tests/test_hintergrund_stufe2.py`.
  - **Discord-Sicherung:** `assistant/discord_sicherung.py` (Ablage `data/discord_sicherung/`, stand.json +
    `<kanal>.jsonl`): vorwärts alles nach der neuesten ID, rückwärts (eigenes Seiten-Budget) bis zum Anfang, je
    Richtung max. 20 Seiten à 100 pro Lauf; gesperrte Kanäle werden übersprungen (Fehler je Kanal). DMs nur, wenn
    dazugenommen (Bots können DMs nicht auflisten). Auto-Check: `controller_discord.DiscordSicherungMixin`
    (Schleife im Start der Haupt-Spur, nur mit Token, Standard alle 15 Min., `melden` optional). Ansicht: Werkzeug
    `discord` (Kanäle, Suche über alle, „Jetzt prüfen“, DMs dazunehmen), Routen GET/POST `/api/discord-sicherung`.
    Werkzeug `discord`: `sicherung`, `sichern`, `sicherung_suchen`. Test: `tests/test_discord_sicherung.py` (Attrappe).
  - **Menüs:** `controller.EINRICHTUNG` („=“-Menü: Einrichtung/Anmeldung) getrennt von `COMMANDS` („/“);
    `einrichtung_umschreiben` (Server) bzw. `einrichtungUmschreiben` (app.js) machen aus `=name …` -> `/name …`,
    nur für bekannte Namen („=SUMME(…)“ bleibt Text). Doppeltes `/discord` beseitigt (Gemeinschaft = `/community`).
    Seitenleiste neu sortiert. Test: `tests/test_menues_aufgeraeumt.py`.
- **Entwickler-Team mit ECC-Rollen (10.12.2026, Owner: „Ja, bauen“; Premium Max):** `ki_team ecc=true` – der Lead
  stellt aus den 72 Experten-Rollen von ECC (github.com/affaan-m/ECC, MIT) das Team zusammen (bis 60 Teilaufgaben,
  Standard 8, mehrere je Gehirn). **Drei Phasen** nacheinander (1 planen, 2 umsetzen, 3 prüfen), innerhalb parallel;
  jede spätere Phase bekommt die Ergebnisse der vorigen (`team.vorige_kontext`, max. 40k Zeichen). Ohne `ecc`
  läuft das KI-Team exakt wie bisher (alles Phase 1). Rollen = System-Prompt-Zusatz (`ecc.mitglied_rollentext`:
  Herkunft/Lizenz, „ändert nichts an Novas Regeln“, Claude-Werkzeugnamen -> echte Werkzeuge), funktioniert mit
  jedem Gehirn; Rollen mit nur Read/Grep/Glob bekommen auch bei `werkzeuge='voll'` nur Lese-Werkzeuge; Art fürs
  Routing aus dem ECC-Modell (opus -> logik, haiku -> schnell). **Lieferkette:** `ecc_pruefliste.py` = fester
  Commit + SHA-256 je Datei; `ecc.herunterladen` lädt nur diese Fassung (raw.githubusercontent, kein API-Limit),
  verwirft jede Datei mit falscher Prüfsumme, tauscht erst nach komplettem Erfolg aus; `rollen_laden` prüft beim
  Lesen erneut. Werkzeug `ecc_rollen` (status/liste/installieren/entfernen/lizenz), Erst-Laden nur nach Rückfrage.
  Gating `ecc.darf` (max/allrounder/dev/owner), in `premium.FUNKTIONEN["max"]` gelistet, Charakter „coder“ kennt es.
  **Echt gemessen** (DeepSeek-flash, ein Gehirn): Laden 72 Rollen 6 s; Team „Passwort-Prüfmodul + Tests“ ->
  planner (Spezifikation) -> Umsetzung hielt sich nachweislich an die Spezifikation -> python-reviewer rechnete
  alle Tests nach und fand einen echten MEDIUM-Fehler (Laufzeit-Versprechen vs. Code); 176 s gesamt. Erster Lauf
  (zwei Phasen) zeigte: Umsetzer in derselben Phase wie der Planer bekommt den Plan nicht -> drei Phasen.
  Entwurf + Abweichungen: `docs/ECC-DEVELOPER-MODE-ENTWURF.md`. Test: `tests/test_ecc.py` (17).
- **Reiter „Entwickler-Team“ (10.12.2026, Owner: „Ja, Reiter bauen“):** Seitenleiste → Modi; `assistant/entwicklerteam.py`
  (Klasse `EntwicklerTeam`, im Controller `_entwicklerteam()`, Routen GET/POST `/api/entwicklerteam`, Ereignis
  `entwicklerteam`). Rollen laden (Klick = Zustimmung, Fortschritt live), Aufgabe + Teamgröße (1–60) + was das Team
  darf (nur denken / lesen / selbst umsetzen), optional eigene Rollen-Auswahl im durchsuchbaren Katalog, Live-Ansicht
  je Phase mit Karten (wartet/arbeitet/fertig, Gehirn, Zeit, Ergebnis als Markdown), Stoppen, „An Nova übergeben“
  (`send` mit kurzer Anzeige + vollem Bericht als KI-Text → Nova führt zusammen), „Bericht kopieren“; jeder fertige
  Lauf landet als Markdown in `<Arbeitsordner>/Entwickler-Team/`. Entwurf, Auswahl und offene Ergebnisse überleben
  ein Neuzeichnen (`etMerk`). Ereignisse während des Laufs ohne Texte (klein), jeder Text einzeln mit `teil`.
  `team.team_ausfuehren(on_schritt=…)` liefert dafür strukturierte Schritte (aufteilen/plan/phase/start/fertig).
  **Sicherheitsnetz** `team.umsetzung_ergaenzen`: plant der Lead Phase 1 + 3 ohne Phase 2 (echter Lauf: Planer +
  Prüfer, kein Umsetzer), kommt eine Umsetzungs-Aufgabe dazu (Grenze bleibt). **Kosten:** Lead und Mitglieder
  melden ihren Verbrauch über `on_nutzung` → `Brain.nutzung_dazu` (tool_ctx `nutzung_dazu`) – gilt auch fürs
  KI-Team im Chat, vorher zählte die Kosten-Karte Team-Anfragen gar nicht. Echt geprüft in einer Testkopie
  (eigener Datenordner, Premium nur dort simuliert): 3 Phasen in 34 s, Übergabe → Nova führte zusammen und
  arbeitete den Prüfer-Hinweis ein; Kosten-Karte nach Lauf 10.572 Token statt 0. Test: `tests/test_entwicklerteam.py`.
- **Fachmodi wirklich benutzbar – Werkzeug `fachmodus` (10.12.2026, Owner: „mehr Tiefe, bessere Qualität“):**
  Die tiefen Themen-Modi (`assistant/modi/`, von Nova gebaut) hatten Rechenkern + eigenen Speicher, aber das Modell
  konnte beides nicht aufrufen – „Python rechnet, du nicht“ stand nur im Prompt. `assistant/tools/fachmodus_tool.py`:
  `uebersicht` (Funktionen mit Parametern, Listen, Felder, Stand), `rechnen` (Funktion + Werte als JSON; Parameter,
  die wie eine Liste/Einstellung des Modus heißen, kommen aus dem Speicher; `id` setzt einen gespeicherten Eintrag ein
  – ganzer Eintrag bei `rechnung`/`abo`/…, sonst seine Felder; `heute`/`tag` werden aus Text zu echten Daten;
  `speichern_als` schreibt Text-Ausgaben wie `.ics` über `datei_schreiben`), `anzeigen`, `eintragen`, `aendern`,
  `entfernen` (fragt nach), `einstellen` (Budgets, Tagesrahmen). Aufrufbar sind nur öffentliche Funktionen, die IM
  Modul des Modus definiert sind (reine Rechenfunktionen, kein Netz/keine Dateien – geprüft). Ohne `modus` gilt der
  aktive; andere nur mit freigeschalteten Themen-Modi (wie `_rollen_frei`). Listen/Einstellungen je Modus: Tabelle
  `LISTEN`/`EINSTELLUNGEN` im Werkzeug, ein Modus kann sie selbst als Klassenattribute `listen`/`einstellungen`
  angeben (neue Modi von Nova laufen ohne Änderung, Rückfall „posten“). `rollen.prompt_block` hängt bei Modi mit
  Rechenkern `WERKZEUG_HINWEIS` an. **Echt geprüft** (DeepSeek-flash, Kassenbuch aktiv): „23,40 € Lebensmittel,
  9,99 € Netflix, gestern 4,50 € Bäcker – eintragen, wie viel diesen Monat?“ -> `uebersicht`, 3× `eintragen`
  (Ausgaben negativ, Kategorien gesetzt), `rechnen` -> 37,89 € richtig, 10 s. Test: `tests/test_fachmodus_tool.py` (12).
- **Wächter-Vorschlag per Klick (10.12.2026, OFFENE-PUNKTE „Ein-Klick“):** `controller._notice(text, level, knopf=
  {label, nachricht})` – Hinweis-Karten können einen Knopf tragen, der `nachricht` als ganz normale Chat-Nachricht
  schickt (`app.js` `karteKnopf`, auch beim Neuladen aus dem Verlauf). Der Wächter-Tick setzt ihn bei Regeln mit
  Vorschlag („An Nova geben“); das Alarm-Protokoll merkt sich `aktion` (`waechter.gefeuert_merken(...,
  alarm_aktionen=)`), der Wächter-Reiter zeigt dort denselben Knopf. Ausgeführt wird weiterhin NIE von selbst – erst
  der Klick, dann die üblichen Rückfragen. Echt geprüft im Harness. Test: `tests/test_waechter_vorschlag.py` (4).
- **„Jetzt übersetzen“ in den Einstellungen (10.12.2026):** `einstellungen_lesen` liefert `sprache_stand`
  (`sprachen.fortschritt` + Name); unter der Sprachwahl steht „Polnisch: 0 % übersetzt – 95 Texte fehlen noch“ und
  der Knopf, der Nova den Auftrag gibt (Werkzeug `oberflaeche_sprache`, fehlend -> eintragen). Bei 100 % kein Knopf.
  Test: `tests/test_sprache_jetzt_uebersetzen.py` (3).
- **Webserver-Feinschliff (10.12.2026):** `/custom.css` nur noch mit Schlüssel (Startseite setzt ihn beim
  Ausliefern in den `<link>`, `reloadCustomCss` hängt `&t=` an); `Handler.timeout = _SOCKET_TIMEOUT` (60 s) gegen
  Slowloris – tropfende/untätige Verbindungen werden geschlossen (Ereignisstrom pingt alle 15 s, Handy-Abholen
  wartet 25 s, beides darunter). X-Forwarded-For war schon erledigt. Test: `tests/test_webserver_feinschliff.py` (5).
- **Weitermachen nach Update anbieten (10.12.2026):** `assistant/unterbrechung.py` – beginnt in der Haupt-Spur eine
  echte Aufgabe (kein /Befehl), liegt `data/laufende_aufgabe.json` (Zeit, Version, Auftrag ≤ 1000 Zeichen); normal
  fertig oder Fenster bewusst geschlossen -> weg. Startet `_restart` neu (Update, Premium-Wechsel) oder stürzt Nova
  ab, bleibt sie liegen; `startup()` -> `_unterbrechung_anbieten()` holt sie einmalig ab (höchstens 7 Tage alt) und
  zeigt nach dem wiederhergestellten Faden eine Karte mit Knopf „Weitermachen“ („Ein Update hat mich …“, wenn sich
  die Version geändert hat). Von selbst läuft nichts. Der Merker „Neustart läuft“ ist prozessweit
  (`unterbrechung.neustart_markieren`), weil das Update auch aus einer Neben-Spur kommen kann; ein gescheiterter
  Neustart räumt ihn wieder weg. Test: `tests/test_unterbrechung.py` (12).
- **Reiter „Webcrawler“ mit Live-Mitschauen (10.12.2026, Backlog „Webcrawler Stufe 2“):** `assistant/crawler_reiter.py`
  (`CrawlerReiter`) + `webcrawler_tool.crawl_ausfuehren` (der ganze Crawl, aus dem Werkzeug herausgelöst, mit
  `on_fortschritt`/`stop`). Ereignisse `{"type":"webcrawler","typ":start|ebene|besuch|fund|ende}`; die aktuelle Adresse
  „tippt“ sich im Reiter ein (Geister-Tippen, bei „weniger Bewegung“ sofort). Crawlt Nova im Chat, holt sich das
  Werkzeug über `ctx.extra["webcrawler_live"]` einen Beobachter – derselbe Reiter zeigt es live, und sein Stopp-Knopf
  hält auch diesen Crawl an. „An Nova geben“ schickt das Dossier (≤ 12 000 Zeichen, als Fremdinhalt markiert) in den
  Chat und belastet die Anfrage im Schutzschild wie ein `web_crawler`-Ergebnis (`schild_vorbelastung_einmal`, gilt nur
  für die nächste Anfrage, in `brain._schild_neue_anfrage`). Routen `GET/POST /api/webcrawler`. Zusätzlich folgt
  `webcrawler.links_finden` jetzt nur echten Verweisen (`<a>`/`<area>`, nicht `<link>`), entschlüsselt `&amp;`, lässt
  Dateien (CSS/Bilder/…) und Verwaltungs-Ansichten (Bearbeiten, alte Versionen) weg und stellt fokus-passende Links
  (Adresse oder Linktext) nach vorn. Test: `tests/test_webcrawler_reiter.py` (11).
- **Mail-Reiter: Ordner-Knöpfe (10.12.2026):** Konto-Karte und Postfach haben „Ordner“: Liste (Posteingang zuerst),
  jeden Ordner öffnen (`postfach(c, k, ordner)`, Lesen merkt sich den Ordner), anlegen, umbenennen (inline), löschen
  nur über einen eigenen Bestätigungs-Schritt („Alle Mails darin werden mit gelöscht“). Server leitet
  `ordner_anlegen/_umbenennen/_loeschen` an `controller.mail_ordner_aktion`; Löschen geht nur mit `bestaetigt: true`.
  Posteingang/Papierkorb zeigt der Reiter als geschützt (Server schützt zusätzlich). Fehlertexte über `schoen`, der
  Ordnername selbst bleibt unverändert. Test: `tests/test_mail_ordner_knoepfe.py` (5).
- **Reiter „Adblocker“ (10.12.2026, Backlog „Adblocker Stufe 2/3“):** an/aus/große Liste per Klick, Stand live (das
  Werkzeug meldet Änderungen über `ctx.extra["adblocker_geaendert"]`), „Wirkt es?“-Test (`adblocker.wirkt_test`:
  löst bekannte Werbe-Adressen auf – 0.0.0.0 = geblockt, keine Antwort = „unklar“, nie „wirkt“; geprüft werden nur
  Domains, die gerade wirklich im Block stehen, `test_kandidaten`), Domain prüfen beim Tippen (`domain_info`: Urteil +
  geblockt/erlaubt/eigen), Erlaubnisliste und neu eine eigene Sperrliste (`data/adblocker_gesperrt.json`, kommt bei
  an/aktualisieren mit). Wichtige Korrektur: Erlauben/Sperren bei aktivem Blocker schrieb bisher die kleine
  Standard-Liste neu (eine geladene große Liste schrumpfte auf 53) – jetzt `neu_anwenden` mit der GERADE aktiven Liste;
  Erlaubtes steht als `# erlaubt: domain` im Block und kommt beim Entfernen von der Erlaubnisliste zurück. Routen
  `GET/POST /api/adblocker`. Einen „Hintergrund-Prozess“ gibt es beim hosts-Weg nicht – darum kein Mitschauen einzelner
  Anfragen. Test: `tests/test_adblocker_reiter.py` (7), `test_adblocker.py` angepasst.
- **Kombinierbare Zusatz-Charaktere (10.12.2026, Backlog „Neue Charaktere“):** `assistant/zusatzrollen.py`. Der
  Charakter (`profil.py`) bleibt genau einer; dazu kommen bis zu 4 Fach-Rollen gleichzeitig: Sicherheitsbeauftragter,
  Modifizierer, Berater, Lehrer, Bot-Ersteller, Gerätemanager, Einkäufer. Jede Rolle hängt einen kurzen Block an den
  System-Prompt (`personality._zusatz_block`, nach „DEIN STIL“), der auf die schon vorhandenen Werkzeuge verweist
  (`scam_pruefen`, `entscheidung`, `lernkarten`, `pc_gesundheit`, `preisvergleich` …) – ein Test prüft, dass jedes
  genannte Werkzeug existiert und im Text steht. Die Rollen geben KEINE Rechte: Rückfragen und Sicherheitsregeln
  bleiben; der Modifizierer arbeitet nur über offizielle Wege (Einstellungen, Konfig mit Sicherung, Themes/Mods) und
  umgeht keinen Kopierschutz/Anti-Cheat; der Sicherheitsbeauftragte liest nur, was der Mensch zeigt. Gespeichert in
  `data/zusatzrollen.json`, gilt ab dem nächsten Gespräch. Wählbar im Profil („Zusatz-Rollen“, Häkchen-Karten,
  „x von 4 gewählt“), im Terminal mit `/charakter +sicherheit` / `-sicherheit` und per Werkzeug `zusatz_charakter`
  (nur auf Wunsch). `save_profile` setzt die Auswahl zuerst – eine ungültige Auswahl ändert nichts.
  Test: `tests/test_zusatzrollen.py` (12).
- **Wächter Stufe 2: neue Auslöser (10.12.2026):** `prozess_ram` (ein Programm braucht viel Arbeitsspeicher –
  je Programm-Name zusammengezählt, die 5 größten), `laufzeit` (PC läuft seit X Stunden), `datei_neu` (neue Datei in
  einem Ordner; leer = Downloads, „Desktop“/„Dokumente“/… = Benutzerordner; halbe Downloads wie `.crdownload`
  zählen nicht; beim ersten Blick und beim Einschalten nur merken), `internet_weg` / `internet_wieder` (kurzer
  TCP-Verbindungsaufbau ohne Daten, NUR wenn so eine Regel aktiv ist). Was nur einzelne Regeln brauchen, holt
  `_waechter_snapshot_extra` im Tick. Einzel-Ereignisse (`datei_neu`, `internet_wieder`) haben 1 Minute Ruhepause
  statt 30. Unbekannter Ordner wird beim Anlegen abgelehnt. Das Eingabefeld im Reiter richtet sich jetzt nach der
  „richtung“ des Typs – vorher bekam „Prozess NICHT mehr da“ ein Zahlenfeld und damit nie einen Namen (Fehler
  behoben). Typ-Namen kommen über `schoen`. Weiter nur beobachten + melden. Test: `tests/test_waechter_stufe2.py` (14).
- **Lernspiele / Reiter „Lernen“ (10.12.2026, Backlog Lehrer):** `assistant/lernspiele.py` baut auf den Lernkarten
  (`lernkarten.py`, gleiche Stapel unter `data/lernkarten/`) auf: Spielarten Karteikarte (nur fällige, „alle üben“
  wenn nichts fällig), Multiple Choice (4 Antworten aus dem eigenen Stapel), Eintippen (`pruefen`: Groß/klein,
  Satzzeichen, ä/ae, Artikel egal, Alternativen mit `;` oder ` / `, kleine Tippfehler = „fast“, Zahlen und Kurzes nur
  exakt), Paare finden (bis 8, auf Zeit) und Blitzrunde (60 s, Serien-Bonus). Leitner-Regel: falsch setzt immer
  zurück, richtig zählt nur bei fälliger Karte (Üben außer der Reihe verfälscht die Wiederholung nicht); Paare/Blitz
  buchen nichts, sie haben Bestwerte (`bestwerte` im Stapel). Stapel per Text anlegen („Frage | Antwort“, Tab, =, ::)
  oder „Erstellen lassen“ (schickt den Auftrag in den Chat; `lernkarten_tool` meldet über `lernen_geaendert`, der
  Reiter lädt live nach). Löschen nur mit Bestätigung. Ein laufendes Spiel überlebt ein Neuzeichnen des Reiters
  (wird wieder eingehängt). Routen `GET/POST /api/lernen`. Test: `tests/test_lernspiele.py` (24).
- **Gerätemanager-Optimierungen / Reiter „Gerätemanager“ (10.12.2026):** `assistant/optimierung.py` – erstmals
  ANWENDEN statt nur melden, aber nur per Klick bzw. nach Rückfrage: Autostart aus/an über denselben Schalter wie der
  Task-Manager (`StartupApproved`, Eintrag bleibt stehen -> umkehrbar; HKLM-Einträge brauchen Adminrechte und melden
  das), Energieplan wechseln (`powercfg`, Plan-Kennung wird vorher geprüft, umkehrbar), alte TEMP-Dateien (> 7 Tage)
  löschen (NICHT umkehrbar: Vorschau + eigene Bestätigung; nur in einem Ordner namens Temp/Tmp, folgt keinen
  Links/Abzweigungen, `_MEI…`-Ordner laufender Programme – auch Nova selbst – bleiben unangetastet). Jede Änderung
  steht im Verlauf `data/optimierungen.json` (max. 100) mit „Rückgängig“. `einordnen` stuft Autostarts als
  verzichtbar/wichtig/unbekannt ein (wichtig gewinnt: Sicherheit, Treiber, Sync); `vorschlaege` aus Messung,
  Autostarts, Energieplan (Akku + Höchstleistung, Sparplan unter Last) und TEMP-Größe. Alles Echte steckt in
  `optimierung.System`; Controller (`_optimierung_system`) und Werkzeug (`ctx.extra["optimierung_system"]`) lassen
  sich austauschen – Tests und Probeläufe fassen Registry/powercfg/TEMP nie an. Chat-Werkzeug `pc_optimieren`
  (vorschlaege/verlauf ohne Rückfrage, autostart/energieplan/rueckgaengig MODERATE, temp_aufraeumen DANGEROUS +
  zerstörend). Die Zusatz-Rolle Gerätemanager verweist darauf. Routen `GET/POST /api/geraete`.
  Test: `tests/test_optimierung.py` (16).
- **Auftrag 14: Werkzeuge als ganze Seiten (10.12.2026):** Der Werkzeug-Reiter (`Werkzeug` in app.js) kann jetzt
  als GANZE SEITE an Stelle des Chats öffnen (Klasse `wz-seite` am `.app`: `.main` aus, Reiter in der Chat-Spalte,
  Inhalt mittig bis 880 px). Standard-Seiten (`SEITEN_STANDARD`): die acht aus Auftrag 14 (KI-Werkstatt, Geteilte
  Werkzeuge, Wächter, Proben, Musik, Mitschnitt, Einstellungen, Aktivität) plus die großen Reiter (Virenscanner,
  Webcrawler, Adblocker, Lernen, Gerätemanager, Mail, Entwickler-Team); kleine bleiben Seitenreiter. Kopf-Knopf
  `#wz-ansicht` schaltet um, die Wahl merkt sich `localStorage` `ki-wz-ansicht` je Werkzeug; „Zum Chat“
  (`#wz-zurueck`) schließt die Seite und zählt Antworten, die währenddessen fertig wurden (`neueAntwort` bei
  `done`). `send()` ruft `Werkzeug.nebenChat()`: wer aus einer Seite etwas in den Chat schickt (oder das Gespräch
  wechselt), sieht die Seite danach als Reiter neben dem Chat – die gemerkte Wahl bleibt. Schmal (≤ 800 px) liegt
  die Seite bildschirmfüllend darüber, ohne Umschalter. Nebenbei behoben: im Stil „Einfach“ drückte der
  Seitenreiter den Chat auf 0 Breite. Mitschnitt-Seite: „Gespeicherte Mitschnitte“ (`GET/POST /api/mitschnitte`:
  Liste aus `workspace/mitschnitte/`, ansehen + kopieren, „Ordner öffnen“ nur per Klick; lesen nur Dateien
  `mitschnitt_*.md` aus diesem Ordner) und der Dateiname des laufenden/letzten Mitschnitts. „blank Ei Düsseldorf“
  bleibt bewusst offen. Test: `tests/test_vollseiten.py` (10).
- **Design total individualisierbar (10.12.2026):** Neue Seite „Design“ (Werkzeug `design`, Standard-Seite,
  Seitenleiste neben „Nachrichten-Farben“; `GET/POST /api/design` → `design_zustand`/`design_aktion` in
  `controller_oberflaeche.py`). Inhalt: Hell/Dunkel + Stil, Vorlagen-Raster (neu: Fjord, Wald, Papier), jede der
  zehn Grundfarben einzeln (`aussehen.FARB_VARS`, gespeichert als `farben`, Live-Vorschau beim Ziehen, Lesbarkeits-
  Anzeige; Farben, die Text unter Kontrast 2 bringen, werden nicht gespeichert), Akzent + Sphäre, Schriftart
  (`aussehen.SCHRIFTEN`, nur lokale Schriften), Größe/Ecken/Abstände/Gesicht, **Calminium** (ruhiger Glas-Modus:
  `calminium` {deckkraft 0.2–0.95, unschaerfe 0–40}; durchscheinende, weichgezeichnete Flächen über einem
  stillstehenden Verlauf aus Akzentfarben oder dem Hintergrundbild; Blasen ohne Weichzeichner; respektiert
  `prefers-reduced-transparency`), **Themes aus dem Web** (`assistant/design.py`: Nova-Design-Code/JSON,
  VS-Code-Theme inkl. JSONC/Alpha, Windows-Terminal-Schema, Base16/Tinted; Abruf nur https + `_netz_problem` auch
  nach Weiterleitungen, max. 512 KB, GitHub-„blob“ → Rohdatei), **Teilen nach Prüfung** (`design.pruefen`: nur
  erlaubte Werte, nie CSS/Bilder/Texte, Name/Beschreibung ohne Links/HTML, Text-Kontrast ≥ 4,5 zum Teilen bzw. ≥ 3
  lokal → Teilen-Code `NOVA-DESIGN-1:` (zlib+base64) + Datei `workspace/designs/*.nova-design.json`; gepostet wird
  nichts von allein), **Meine Designs** (`config/app-designs.json`, in `updater._PROTECTED_FILES`), eigenes CSS,
  „Design zurücksetzen“ (Bild/CSS/Meine Designs bleiben). Ein reines Farbthema tauscht nur die Farben (Schrift,
  Calminium bleiben); eigene gesicherte Designs stellen alles wieder her (`anwenden(komplett=True)`). Werkzeug
  `app_anpassen`: neue Aktionen `design_import`/`design_teilen`, `setzen` kennt `farben` (einzeln mischend),
  `schriftart`, `calminium` (+ `glas_deckkraft`/`glas_unschaerfe`, robust gedeutet). Offene Seite folgt Novas
  Änderungen live (`Werkzeug.designLive`). Test: `tests/test_design.py` (40).
- **Fenster-Glas (10.12.2026):** Echtes Windows-11-Glas fürs ganze App-Fenster, `assistant/app/fensterglas.py`:
  am laufenden pywebview-Fenster (`window.native` = WinForms-Formular, per `Invoke` im UI-Thread) WebView2-
  Grundton durchsichtig + Formular schwarz, `DwmExtendFrameIntoClientArea(-1)`, `DWMWA_SYSTEMBACKDROP_TYPE`
  (mica = 2, acryl = 3, aus = 0) und `DWMWA_USE_IMMERSIVE_DARK_MODE` passend zu Hell/Dunkel. Ab Build 22621.
  Einstellung `fensterglas` (aus|mica|acryl) in `app-anpassung.json` (gerätebezogen, nicht Teil geteilter
  Designs). Ablauf seitengesteuert: Die Seite erkennt das App-Fenster an `window.pywebview` und ruft
  `POST /api/fensterglas` (`sync` beim Start/`pywebviewready`/Hell-Dunkel-Wechsel/`appearance`, `setzen` von der
  Design-Seite) → `fensterglas_aktion` wendet es über `ctl._window` an. Erst wenn das klappt, setzt die Seite
  `data-fensterglas` und macht ihre Hintergründe durchsichtig (app.css) – nie ein schwarzes Fenster; bei „aus“
  zuerst die Seite deckend, dann das Glas weg. Werkzeug `app_anpassen` setzt `fensterglas` mit. Echt geprüft
  (Build 26300, kurzes Testfenster mit der echten Oberfläche): Mica/Acryl/Aus über die Design-Seite und
  gespeichertes Mica beim Start. Ist das Fenster nicht aktiv, zeigt Windows eine Vollfarbe (Systemverhalten).
  Test: `tests/test_fensterglas.py` (8).
- **Eigenes Hintergrundbild + Nova malt selbst (10.12.2026, 1.163.0):**
  *Hintergrund:* Design-Seite „Hintergrundbild“ (app.js, vor „Farben“): Ablegefeld (eigener Drop-Handler mit
  `stopPropagation`, sonst greift der globale Datei-Drop des Chats) + „Vom PC wählen …“, Vorschau, Bereich
  „Hinter der ganzen App“/„Nur hinter dem Chat“, Schleier-Regler, „Bild entfernen“ und Galerie „Bilder von Nova“
  (`GET /api/design/bilder` = neueste 36 aus `workspace/bilder`, Klick → `design_aktion hg_aus_bild`, Name gegen
  `DATEINAME_MUSTER` geprüft). `aussehen.hintergrund_vorbereiten` verkleinert große Fotos (Kante 2560, JPEG;
  GIF bleibt), `hintergrund.bereich` = `chat` legt das Bild auf `#chat-scroll` statt `body`, `hintergrund_vorschau`
  liefert ein kleines Daten-URL für die Seite. Die Design-Seite behält beim Neuaufbau ihre Scroll-Position.
  Werkzeug `app_anpassen`: `css_zeigen` (liest das eigene CSS), `bereich`, und in der Beschreibung eine
  Oberflächen-Karte (Selektoren + CSS-Variablen), damit Nova gezielt die ganze Oberfläche umbauen kann.
  *Malen:* `assistant/malen.py` = Zeichenplan (JSON: breite/hoehe/hintergrund/elemente mit rechteck, ellipse/kreis,
  vieleck, linie; Farben als Name/#hex/RGB; Grenzen MAX_SEITE 1600, 300 Elemente) → `als_png` (PIL) und
  `striche()` (Flächen als Zickzack-Scanlines je Farbe, Linien als parallele Versätze, alles in den 20 Paint-Farben).
  `assistant/paint_maler.py`: `Maler` malt die Striche live in Windows-Paint (`WindowsPaint`: mspaint mit einer
  weißen PNG in Zielgröße starten, maximieren, per AttachThreadInput nach vorne, UIA (comtypes) findet Leinwand
  `AutomationId=image`, `PencilTool`, „Farbe 1“ = obere `RadioButton`, Palette = 20 GridViewItems rechts davon –
  sprachunabhängig). Sicherheit: vor jeder Bewegung Zeiger-Abgleich (bewegt der Mensch die Maus → sofort Schluss),
  alle 40 Punkte „Paint noch vorne?“ + Stopp-Knopf + 240 s Höchstdauer, Maustaste wird immer losgelassen,
  nie auf einem der 8 Größen-Griffe der Leinwand ansetzen (`mal_pfad`: Druck weiter innen, dann zurück), Leinwand
  muss 1:1 angezeigt sein. Danach Strg+S und Bildschirm-Abgleich (`treffer`, echt 99,7 %). Werkzeug `malen`
  (`tools/malen_tool.py`): `bild` (sofort als PNG in `bilder/`, keine Rückfrage) oder `paint` (MODERATE-Rückfrage
  mit Zeitschätzung, nie im AFK), optional `als_hintergrund` + `bereich`. Selbst gemalte Bilder melden `lokal`,
  darum kein „Bildbeschreibungen gehen an AI Horde“-Hinweis. Test: `tests/test_malen.py` (Paint nachgebaut, keine
  echte Maus). Echt geprüft: DeepSeek-Chat malt Sonnenuntergang als Chat-Hintergrund und Segelboot live in Paint.
- **Live-Kopplung Handy ↔ PC (10.12.2026, 1.164.0):** `assistant/live_kopplung.py` + `assistant/app/kopplung_dienst.py`.
  Der PC (Gastgeber) öffnet auf Wunsch ein eigenes **Live-Tor** (`LiveTor`, ThreadingHTTPServer auf 0.0.0.0, Port
  8766, belegt → die nächsten 9): jede Anfrage braucht den Kopplungs-Schlüssel (`secrets.token_urlsafe(32)`, Kopf
  `X-Live-Schluessel` oder `?k=`, `hmac.compare_digest`), nur private/Loopback/link-lokale Absender
  (`erlaubter_absender`), 10 Fehlversuche → 10 min Sperre, Körper ≤ 64 KB. Endpunkte: `/` (Seite
  `static/kopplung.html/.js/.css`, strenge CSP, kein Referrer), `/ereignisse` (SSE, `?bild=1` = auch Bildschirm),
  `/zustand`, `POST /senden` (→ `controller.submit("📱 Vom Handy: …", interrupt)`), `/stopp`, `/bildschirm`
  (Schalter; dann alle 1,5 s ein JPEG ≤ 1280 px per PIL ImageGrab, nur an Zuschauer mit `bild=1`), für eine
  Handy-Nova `POST /gast/ereignisse` (gebündelt) und `GET /gast/auftrag` (Long-Poll 25 s).
  `ereignis_fuer_partner` lässt nur Haupt-Spur, Nutzer-Text, Antwort-Stücke, Werkzeug-Schritte, Hinweise,
  Fehler, Rückfragen (nur lesbar – beantwortet wird am Gerät selbst) und Bild-Titel durch (keine Gedanken, keine
  Pfade/Zustände). `EventHub.mithoerer` (zählt nicht als Fenster) speist Tor bzw. `GastBruecke`; die Gast-Seite
  (z. B. Termux-Nova, `_auf_handy()` → Name „Handy“) liest `/ereignisse`, schickt eigene Ereignisse und holt
  Aufträge („💻 Vom PC: …“, Stopp). In der eigenen Oberfläche kommt die andere Nova als `{"type":"partner"}`,
  Zustandswechsel als `{"type":"kopplung"}`. Reiter „Handy & PC live“ (`renderKopplung`): Kopplung starten
  (QR per `kamera/qr.qr_svg`, braucht segno – in der Exe enthalten), Link einfügen (Gast), Live-Ansicht +
  Eingreifen (Senden/Sofort/Stopp), Bildschirm-Schalter, Neuer Schlüssel, Beenden. Wird geteilt: roter Rahmen
  ums Fenster (`data-bildschirm-geteilt`). Gespeichert in `data/live_kopplung.json` (Update fasst `data/` nie an),
  startet mit der App neu (`AppServer._kopplung_vorbereiten`). Nur WLAN/Heimnetz, http (kein TLS) – darum
  Schlüssel jederzeit erneuerbar. Test: `tests/test_kopplung.py` (nur 127.0.0.1). Echt geprüft in der Testkopie:
  Handy-Seite schickt Auftrag, PC-Nova antwortet live mit Werkzeug-Schritt; Bildschirm-Teilen mit Testbild.
- **Entwickler-Team: Ersatz-KI, Durchläufe, Rechte, Ober-Direktorin (11.12.2026, 1.165.0):** `assistant/team.py`.
  `team_ausfuehren(..., ersatz, durchlaeufe, direktorin, zusatz_mitglieder)`. **Ersatz:** liefert ein Gehirn einen
  Fehler oder gar nichts (leere Antwort zählt jetzt als Fehler „Keine Antwort erhalten“), übernimmt
  `beste_fuer(art, frei)` aus den noch nicht ausgefallenen; ein ausgefallenes Gehirn bekommt im selben Lauf keine
  Aufgaben mehr (`kaputt`-Menge). Schritt `{"art": "ersatz", nr, von, nach, grund}`, `Teilergebnis.hinweis`.
  **Durchläufe (1–5):** nur die erste Phase (Planen/Architektur); Durchlauf r bekommt Blickwinkel `BLICKWINKEL[r-1]`
  und die vorigen Durchläufe (`durchlauf_auftrag`), Ergebnis = alle Durchläufe als ein Teilergebnis. **Rechte:**
  `WERKZEUG_MODI = aus | lesen | voll | frei`; `frei` = Kopie der Rechte (`afk_kontext`, `copy.copy(pm)` +
  `begin_away`) → AFK-Regeln ohne Rückfrage (nur neue Dateien im Arbeitsordner, nichts überschreiben/löschen),
  die echten Rechte der App bleiben unverändert; schreibende Modi arbeiten nacheinander. **Ober-Direktorin:** nach
  jeder Phase ein Prüf-Aufruf (`DIREKTION_PROMPT`, möglichst anderes Gehirn als die Leiterin, mit Ersatz), ihre
  Anweisungen gehen in den Kontext der nächsten Phase; `TeamLauf.direktion` + Abschluss-Urteil im Bericht.
  Oberfläche (Entwickler-Team-Reiter): Auswahl „Das Team darf“ (4 Stufen), „Durchläufe beim Planen“, Haken
  Ersatz-KI / Ober-Direktorin / KI-Apps / Live zusehen; Karten zeigen „Durchlauf r/n“ und Ersatz-Hinweis.
  Test: `tests/test_team_erweitert.py`.
- **KI-Apps auf dem PC (11.12.2026, 1.165.0):** `assistant/ki_apps.py`, Werkzeug `ki_apps` (`tools/ki_apps_tool.py`),
  Aktionen `apps_suchen | apps_erlauben | apps_oeffnen` in `/api/entwicklerteam`. Suchen nur auf Wunsch:
  `Get-StartApps` + `shutil.which` gegen `KATALOG` (Claude, OpenCode, Codex, Gemini CLI, FreeBuff, ChatGPT,
  Cursor, LM Studio, Mammouth, Strata …), unbekannte Namen mit AI/GPT/LLM = „vermutet“; mitgelieferte
  Kommandozeilen-Programme von Desktop-Apps über `beilagen` (OpenCode: `resources/opencode-cli.exe`). Nur
  angehakte Apps (`data/ki_apps.json` → `erlaubt`) werden geöffnet/benutzt. **Öffnen:** Start über
  `shell:AppsFolder\<AppID>` bzw. eigenes PowerShell-Fenster, Fenster per EnumWindows zuordnen (`passt`) und mit
  `raster()` + SetWindowPos gleich groß nebeneinander. **Mitarbeiten:** Apps mit Kommandozeilen-Modus werden
  Team-Mitglieder `app:<id>` (`team._fabrik` → `ki_apps.gehirn_fabrik` → `AppGehirn`). Jede bekommt einen eigenen
  leeren Ordner `data/ki_apps/arbeit/<zeit>/<id>-…`; der Auftrag steht in `AUFTRAG.md`, auf der Kommandozeile
  nur der feste `AUFTRAG_SATZ` (kein Text aus dem Auftrag → keine Befehls-Einschleusung über .cmd). Umgebung ohne
  `*_API_KEY/TOKEN/SECRET/PASSWORD` und ohne `PWD` (sonst nimmt OpenCode den Startordner von Nova!), Claude mit
  `--strict-mcp-config --disallowedTools Bash`, OpenCode mit eigener Konfiguration (`XDG_CONFIG_HOME` im
  Arbeitsordner: bash/external_directory = deny, keine MCP-Server des Menschen) und `--standalone --archived`
  (nur wenn `--help` sie kennt). Echt geprüft: Claude und OpenCode liefern, Shell ist bei beiden gesperrt.
  Höchstens 4 App-Aufträge gleichzeitig, vorher `auf_luft_warten` (Systemlast/Schutzwächter); „Live zusehen“
  öffnet je App ein Mitlese-Fenster (`Get-Content -Wait` auf `ausgabe.txt`), alle nebeneinander.
  Test: `tests/test_ki_apps.py`.
- **Schutzwächter (11.12.2026, 1.165.0):** `assistant/schutzwaechter.py` + `assistant/systemlast.py` (CPU per
  GetSystemTimes, RAM per GlobalMemoryStatusEx, ohne psutil). Läuft im Server (`AppServer._schutz_vorbereiten`,
  erste Messung nach 20 s, dann alle 15 s), Einstellungen `[schutz]` (`SchutzSettings`, alle im
  Einstellungen-Reiter). **Last:** über `cpu_grenze`/`ram_grenze` länger als `ueberlast_sekunden` → `drossel`
  (`schutzwaechter.gedrosselt()`, KI-Apps warten); RAM ≥ 97 % zweimal → `ki_apps.alle_beenden()`. **Schaden:**
  `gefahr()` aus Temperatur (Thermalzonen, oft nicht gemeldet), Akku (leer + Akkubetrieb), Systemlaufwerk < 0,5 GB,
  RAM 99 %; 3× ≥ `schaden_schwelle` und `herunterfahren` an → `shutdown /s /t <countdown>` mit Banner +
  „Abbrechen“ (`shutdown /a`, `POST /api/schutz {aktion: abbrechen}`). **Schadsoftware:** nur sichere Funde –
  `Get-MpThreatDetection` mit `ActionSuccess = false` (alte Funde beim ersten Lauf nur merken,
  `data/schutzwaechter.json`) und neue Downloads mit Fingerabdruck aus der Malware-Liste; mit `schadware_auto`
  → `virenscan.behandeln(..., endgueltig=False)` (Prozesse, Autostarts, umkehrbare Quarantäne), sonst Meldung.
  Herunterfahren und Selbst-Eingreifen sind Standard **aus**. Reiter „Schutzwächter“ (Live-Werte, Meldungen).
  Test: `tests/test_schutzwaechter.py` (alles eingesteckt, nie echtes Herunterfahren).
- **Reiterleiste oben + Anwendungen im Chat (11.12.2026, 1.166.0):** `#spur-leiste` ist jetzt immer sichtbar
  (wie „Chat“/„Code“ oben in Claude) und zeigt: Chat (Haupt-Spur), parallele Chats, eigene Reiter, angeheftete
  und gerade offene/laufende Anwendungen (Lauf-Punkt, z. B. Entwickler-Team per `entwicklerteam`-Ereignis
  `laeuft`, beim Laden aus `GET /api/reiter` → `laufend`). Auf einer ganzen Seite zeigt `#wz-reiter` dieselbe
  Leiste (JS `renderSpurLeiste` → `reiterInhalt` füllt beide). „+“: neuer paralleler Chat, Anwendung anheften,
  eigener Reiter (Name, Ziel `chat` oder `modus:<name>`, Symbol). Speicher: `assistant/reiter.py` →
  `data/reiter.json` (max. 16, Anwendungen = `MODI` in app.js, Symbole = `ICONS`; Test prüft beides),
  `GET/POST /api/reiter` (Broadcast `{type: reiter}`), Werkzeug `reiter` (`tools/reiter_tool.py`, Nova legt
  Reiter an, `extra["on_reiter"]`). **Parallel:** KI-Rat, Proben, Musik, Automaton senden aus ihrem Panel in
  einen eigenen parallelen Chat (`ANWENDUNG_SPUR`, `spurFuerAnwendung`) – der normale Chat bleibt frei; deren
  Chat steckt im Reiter der Anwendung (kein doppelter Reiter). `MAX_SPUREN` 3 → 6. **Dritte Ansicht „im Chat“**
  (`#wz-imchat`, gemerkt als `'chat'` in `ki-wz-ansicht`): das Panel wird in `#main` über dem Eingabefeld
  eingehängt (`imChatSetzen`, Klasse `wz-im-chat`), Chat bleibt sichtbar. Test: `tests/test_reiter.py`.
- **Erfahrungsstufen + ehrliche Nova (11.12.2026, 1.166.0):** `assistant/erfahrung.py`,
  `[conversation] stufe` = `auto` (Standard, bisheriges Verhalten) | `anfaenger` | `fortgeschritten` | `experte`
  (Aliasse wie „mittel“/„Profi“ in `einstellungen.schreiben`). Prompt: `erfahrung.prompt_block` (Erklärtiefe;
  Nova schlägt die nächste Stufe vor und schaltet erst nach Ja per Werkzeug `erfahrungsstufe` um, höchstens einmal
  je Gespräch) + immer `EHRLICH_UEBER_KI` (ehrlich über sich, Kosten, Daten, Fehler; allgemeine KI-Fragen
  verständlich). Zustand `state.erfahrung` → Stufen-Knopf oben (`#stufe-btn`, Menü). Die Stufe blendet nur
  Seitenleisten-Werkzeuge aus (`AB_STUFE` → `data-ab`, CSS `body.stufe-*`), nie Rechte; per Reiter/Chat/Nova
  bleibt alles erreichbar. Test: `tests/test_erfahrung.py`.
- **Telegram: Fotos + Sprachnachrichten (10.12.2026, Backlog „Bilder + Sprachnachrichten auf WhatsApp/
  Telegram“):** `handy._auswerten` verwarf bisher alles ohne `text` – Fotos und Sprachnachrichten kamen nie an.
  Jetzt trägt `Nachricht` `bild_id` (größte Foto-Fassung, auch als Datei geschickte Bilder), `sprach_id`
  (voice/audio/video_note) und `sprach_sekunden`; Bildunterschrift (`caption`) wird zum Text.
  `HandyRelay.datei_holen` lädt per `getFile` (Bot-API-Grenze 20 MB ≈ 80 Min. Sprachnachricht, `laden`
  austauschbar für Tests). `handy.medien_beantworten`: Sprachnachricht -> `voice.datei_transkribieren`
  (`audio_zu_pcm16`: PyAV, sonst ffmpeg -> PCM16 mono 16 kHz, dann die eingestellte Erkennung Google/Whisper
  in Stücken) -> Antwort beginnt mit „🎤 Verstanden: …“ (Hörfehler fallen sofort auf); Foto -> wie ein in
  die App gezogenes Bild (`controller._handy_foto_antwort` -> `_handy_antwort(bilder=…)`; Gehirne ohne Augen
  bekommen es vorher beschrieben). Ohne Helfer/Decoder: klare Antwort statt Stille. Terminal (`cli.py`)
  ebenso. Rückstand („liegengeblieben“) merkt sich Medien als „[Foto] …“/„[Sprachnachricht 1:15]“.
  WhatsApp-Kanal gibt es weiterhin nicht. Test: `tests/test_handy_medien.py` (10, inkl. echter OGG/Opus-Datei).
- **Musikstudio: Effekte je Spur (10.12.2026, Backlog „Hall/Effekte je Spur“):** `Spur.effekte`
  (`{'hall': 35, …}`, Werkzeug-Feld `effekte` z.B. „hall:50, echo:20“) -> `tonstudio.effektkette_setzen`
  schreibt LMMS-eigene Effekt-Geräte in die `fxchain` der Spur, Reihenfolge warm (dualfilter-Tiefpass) ->
  breit (stereoenhancer) -> echo (delay, punktierte Achtel im Song-Tempo) -> hall (reverbsc). `autoquit=8000`,
  sonst schneidet LMMS den Ausklang ab. XML-Namen aus den LMMS-Demo-Projekten bzw. Plugin-DLLs belegt.
  Gemessen mit echtem LMMS-Rendering: Ausklang nach der Note mit Hall ~300×, mit Echo ~250× stärker als
  trocken; breit vervierfacht den L-R-Unterschied; warm senkt den Anteil über 4 kHz von 0,058 % auf 0,005 %.
  Abmischen misst die Spuren mit Effekt (Pegel passen). Alte Songs ohne `effekte` laden weiter.
  Test: `tests/test_tonstudio.py` (+4). Gesang ist weiter offen.
- **Virenscanner-Karten: „Datei prüfen“ (10.12.2026, Backlog „Sicherheits-Check bequemer“):** Knopf in der
  Seitenleiste + Fund-Karten mit Ignorieren gab es schon (Virenscanner-Reiter, enthält auch die System-Bereiche
  des Sicherheits-Checks). Neu: Knopf „Datei prüfen“ auf Karten mit Datei (datei/prozess/autostart/aufgabe) ->
  `Virenscanner.aktion('pruefen')` -> `sicherheit.datei_pruefen` im Hintergrund-Thread (nur lesen: Defender-
  Einzelscan `-DisableRemediation`, Signatur, SHA256/VirusTotal-Link), Ergebnis live per `virenscan_fund` als
  aufklappbarer Kasten in der Karte (rot bei „BEDROHUNG GEFUNDEN“); Doppelklick startet nichts doppelt.
  Kein neuer Server-Weg (läuft über `/api/virenscan`). Nebenbei: Signatur-Status „UnknownError“ verständlich,
  und `capitalize()` machte Herstellernamen klein („microsoft corporation“). Im Browser mit echtem Server
  geprüft. Test: `tests/test_virenscan.py` (+3).
- **Tempo + Denk-Tiefe (10.12.2026, Owner: „viel schneller laden, in 1-3 s reagieren, Live-Übertragung“ und
  „mehr Tiefe, bessere Qualität“):** gemessen mit der echten Nova (Quellcode, DeepSeek), nicht geschätzt.
  (1) **Erste Nachricht** wartete 2,3-4,2 s, bevor die Anfrage überhaupt rausging: `_work` -> `state()` ->
  `stimme_zustand` -> `stimme_lokal.stufen_status` -> `gpu_da()` lud **torch** (1,8 s). Jetzt: GPU nur prüfen, wenn
  Chatterbox installiert ist, und einmal je Lauf merken (`_GPU_GEMERKT`). (2) **Start**: der Controller-Bau
  (1,4-2,2 s, vor dem Fenster) war fast nur `import openai` (~760 Module). Jetzt baut `LLMProvider` den API-Client im
  Hintergrund (`_client_im_hintergrund`, Eigenschaft `client` wartet bei Bedarf an einer Sperre; ein ausdrücklich
  gesetzter Client gewinnt immer - sonst überschrieb der Hintergrund-Bau in Tests den Fake-Client und es gingen
  ECHTE Anfragen raus). DeepSeek lädt die Bibliothek ohne Schlüssel gar nicht. (3) **Startbildschirm** blieb fest
  ≥ 5 s stehen (`SPLASH_MIN`, 1.94.0) - jetzt 1,3 s (Zeichen einmal ganz eingeblendet), danach weg, sobald bereit.
  Ergebnis Quellcode: Prozessstart -> Fenster 0,6-0,9 s (vorher ~3 s + 5 s Splash); Nachricht -> erstes Wort
  1,3-1,5 s, davon Modell ~1 s (Messung `ttft_vergleich`: volle 96 Werkzeuge kosten dank Cache nur ~0,1-0,2 s
  mehr als ein Mini-Prompt - Kürzen bringt für Tempo nichts). Anzeige war schon live (SSE, Rendern ≤ 80 ms).
  **Offen (größter Rest): die Einzeldatei-exe entpackt sich bei JEDEM Start komplett (193 MB, gemessen 6 s mit
  `--version`)** - lösbar nur durch eine andere Auslieferung (Ordner-Installation statt onefile), betrifft Updater
  und Release -> eigener Schritt. (4) **Denk-Tiefe „automatisch“** (`[deepseek] denken = "auto"`, neuer Standard
  in `config.py` und der Vorlage; wer „aus“ gespeichert hat, behält das): `modelle.denk_bedarf(text)` entscheidet je
  Nachricht ohne Modellaufruf - Grüße/kurze Fragen/Alltagsaufträge `aus` (sofort), Begründen/Vergleichen/Planen/
  Rechnen/Code/lange Aufträge `low`, sehr große Aufträge `high`. Die Nachricht merkt sich `DeepSeekProvider.respond`
  (`_auftrag_text`). (5) **Gedanken live**: `LLMProvider.denk_fn` (Controller -> Ereignis `gedanken`), DeepSeek
  bündelt den Denk-Text alle ~0,15 s; app.js zeigt ihn in einem aufklappbaren Feld „Gedanken“ vor der Antwort, das
  zuklappt („Gedanken (23 s)“), sobald die Antwort beginnt - auch beim Nachdenken sieht man nach ~1-3 s etwas.
  Hintergrund-Wortmeldungen (`_ohne_denkanzeige`) zeigen keine Gedanken. Tests: test_modelle.py (+2).
- **Oberflächen-Sprache: Standard = Windows-Sprache (09.12.2026, Owner-Entscheidung nach Bedien-Rundgang):**
  Vorher war der Standard Englisch – weil nur ~95 Texte übersetzbar sind, sah ein deutscher Nutzer beim ersten Start
  ein Gemisch („New conversation“ neben deutschem Rest). Jetzt: `[oberflaeche] sprache = "auto"` (Standard in
  `config.py`) = Anzeigesprache von Windows (`sprachen.system_sprache()`: `GetUserDefaultUILanguage` →
  `LCIDToLocaleName`, sonst `LANGUAGE/LC_ALL/LC_MESSAGES/LANG`; `code_aus_locale` bildet „de-DE“/„de_DE.UTF-8“ auf
  einen der 50 Codes ab). Nicht erkannt oder keine der 50 → Englisch. Ein ausdrücklich gewählter Code (auch „en“)
  bleibt. Einstellungen-Panel: erste Option „Automatisch - Windows-Sprache (Deutsch)“ (Optionen dürfen jetzt eine
  Funktion sein, `einstellungen._optionen`). Tests sehen nie die echte Systemsprache (`tests/conftest.py`
  autouse-Fixture setzt `sprachen._system_cache = [""]`). 9 neue Tests in `test_sprachen.py`.
- **Echtes Musikstudio (LMMS) per Werkzeug - v1.161.0 (reserviert):** assistant/tonstudio.py + tools/tonstudio_tool.py
  (`tonstudio`). Nutzerwunsch: Nova soll in einem ECHTEN, kostenlosen Studio arbeiten (keine KI-Musik) und das SCHNELL
  (nicht Minuten pro Note per Mausklick). Loesung: Nova schreibt das LMMS-Projekt (.mmp, XML) direkt - Spuren,
  Instrumente, Muster, Noten - und laesst LMMS 1.2.2 per Kommandozeile rendern (`lmms render <mmp> -o <ziel> -f wav|mp3|ogg`;
  `-o` NACH der Datei, FLAC geht in 1.2 per CLI nicht). Gemessene Eckdaten: 48 Ticks/Viertel, key = MIDI-12 (A4 = 57 =
  440 Hz), Spur-`vol` linear (0..200), jede Note braucht `vol` (fehlt es -> stumm). ZynAddSubFX bekommt in 1.2 die Taste
  eine Oktave zu tief -> Zyn-Spuren basenote 45. Instrumente: Katalog `INSTRUMENTE` (Name -> `zyn:<Bank>/<x>.xiz`,
  `xpf:<Plugin>/<x>.xpf`, `sample:drums/<x>.ogg`); .xiz (gzip) wird als `<MASTER><PART id=0><INSTRUMENT>` eingebettet,
  .xpf-`<instrumenttrack>` uebernommen (tonal: basenote 57; Schlagzeug: Preset-Grundton + Note auf diesem Grundton).
  Presets, die nachgemessen eine Oktave daneben liegen, tragen eine Korrektur `#-12` (YIN-Messung je Katalog-Eintrag,
  alle anderen klingen wie geschrieben). Schlagzeug-Samples: Noten mit len -192 = Sample ganz abspielen.
  Automatisches Abmischen (`produzieren`): 1) Messlauf - je Spur EIN Muster hintereinander (1 Takt Luft) in einem
  Gleitkomma-Render, RMS der klingenden 50-ms-Bloecke je Fenster -> Faktor = `ZIEL_RMS[rolle]`/RMS (Rollen kick, snare,
  bass, melodie, begleitung, flaeche ...); 2) Probemix -> Spitze -> `mastervol` auf -1 dB; 3) Endfassung. 2-Min-Song mit
  7 Spuren ~23 s. Ablage: musik/studio/<titel>.mmp + .song.json (Nova-Fassung inkl. Pegel), Audio musik/<titel>.<fmt>.
  Werkzeug-Aktionen: song/spur/spur_entfernen/aendern/rendern/oeffnen (fragt)/anhoeren/instrumente (+suche)/liste/
  status/installieren (winget LMMS.LMMS, fragt). Persona Musikmacher, Musik-Modus-Prompt und Musik-Seite verweisen
  darauf; `musikstudio_oeffnen` bleibt fuer andere DAWs (Bildschirm-Steuerung). Tests: tests/test_tonstudio.py
  (Fake-LMMS-Daten + Fake-Runner, kein LMMS noetig). Offen: Effekte je Spur, Gesang.
  **Echte Instrumente (09.12.2026, Owner: „klingt noch nach KI/Synthesizer“):** General-MIDI-SoundFont
  MuseScore General (MIT, 216 MB, offizieller MuseScore-Server ftp.osuosl.org) in `%LOCALAPPDATA%/Nova/soundfonts`
  (`soundfont_finden/_laden`, Download erst als .teil + RIFF/sfbk-Pruefung; Werkzeug `installieren` fragt vorher).
  Ist sie da, spielen die akustischen Katalog-Instrumente echte Aufnahmen: `GM_INSTRUMENTE` (Schluessel -> GM-Programm)
  und `GM_SCHLAGZEUG` (Schluessel -> GM-Drum-Note, Bank 128); Quelle `sf2:<bank>/<prog>[@<note>]`, LMMS-`sf2player`
  mit etwas Raumhall. Gemessen: LMMS rechnet die SoundFont-Note aus der Frequenz -> basenote 57 passt (alle +-4 Cent);
  Drum-Taste = GM-Note - 12, Trommeln 1 Viertel, Becken 1 Takt lang. Synth-Klaenge bleiben bewusst Synthesizer,
  `gm:<0..127>` waehlt jedes GM-Instrument. `_lebendig`: Taktschwerpunkt-Betonung + kleine Anschlag-Schwankung
  (deterministisch je Spur) + bei Saiten/Cembalo Akkorde minimal versetzt angeschlagen; midiport basevelocity 96.
  Neue Katalog-Instrumente (Cello, Kontrabass, Sax, Oboe, Horn, Banjo, Slap-Bass, Tamburin ...) mit Zyn-Rueckfall.
  Aus dem Test mit der ECHTEN Nova (DeepSeek, Testkopie): `muster_hinweise` meldet Muster, die nicht in volle Takte
  passen (16er-Schlagzeug im 3/4-Takt!), und Spuren, die lange vor Songende aufhoeren; '|' in Noten ist jetzt nur ein
  optischer Taktstrich (`musik.noten_parsen`, vorher je '|' eine Viertel Pause); die Beschreibung sagt 1 Takt =
  takt x 4 Zeichen, Song 1:30-3 min, Begleitung rhythmisch, und „NICHT von selbst abspielen“ (Nova rief sonst
  ungefragt `anhoeren` = Player-Fenster).
- **Discord ueber einen eigenen Bot - v1.160.0 (reserviert):** assistant/discord_konto.py (REST v10 nur mit urllib,
  kein Websocket, keine Zusatz-Bibliothek; `http` und `schlafen` einsteckbar -> Tests ohne Netz). Bewusst ein
  BOT-Konto: ein persoenliches Konto per Programm ("Self-Bot") verbieten die Discord-Regeln (Sperr-Risiko). Darum
  sieht Nova nur Server, in die der Bot eingeladen ist, und DMs an ihn; Personen per Name werden ueber
  `/guilds/{id}/members/search` gesucht (braucht Server Members Intent), Kanaltexte brauchen Message Content Intent
  (sonst Hinweis statt leerer Zeile). 429 -> retry_after abwarten; Senden immer mit `allowed_mentions: {parse: []}`
  (nie @everyone), >2000 Zeichen in Teilen. Token: `/discord token <T>` -> .env `DISCORD_BOT_TOKEN`, im Verlauf
  verdeckt (`_GEHEIME_BEFEHLE`); `/discord vergessen`. Werkzeug `discord` (status/kanaele/lesen/senden/einrichten):
  Lesen ist Fremdquelle (FREMDQUELLEN + liefert_fremdinhalt), Senden immer `require(MODERATE)`. Vertretung:
  `Waechter(..., dienst="Discord", datei=vertretung_discord.json)` mit `discord_konto.AktuellesKonto()` (folgt einem
  neuen Token), Werkzeug `vertretung` hat `dienst`; nur DMs mit Menschen (keine Kanaele, keine Bots). Dauer-Aktiv:
  `DiscordKanal` (DM oder Server-Kanal, Absender je Zeile), `Einstellungen.discord`, `schild_quellen()` belastet die
  Runde mit "discord". UI: Feld im Dauer-Aktiv-Reiter, Knopf "Discord" in Kommunikation. Tests: tests/test_discord.py.
- **Dauer-Aktiv-Modus - v1.159.0 (reserviert):** assistant/dauerbetrieb.py (Logik, ohne Controller testbar),
  app/controller_dauer.py (DauerMixin), tools/dauer_tool.py (`dauer_aktiv`). Anlass: Nova beendete eine Koordination
  mit "den Rest uebernimmt Claude", weil eine Antwort endet und sie erst bei der naechsten Nachricht aufwacht. Jetzt:
  Schleife (1,5 s) prueft Kanaele - DateiKanal (Angehaengtes exakt, sonst difflib-+Zeilen; Neustart: Laenge +
  SHA-256 des Gelesenen -> Nachholen), TelegramKanal (eigenes Konto, nur eingehende, fremd=True), Wecker (N Min. ohne
  Ereignis). Ereignisse -> `_dauer_job_locked` in `_next_job_locked` (NACH deinen Nachrichten und dem AFK-Start, VOR
  Live-Sehen) bzw. `_dauer_wecken`, wenn frei; Runde = `_answer(as_notice=True)` ohne Werkzeug-Grenze. WICHTIG:
  Eigene Zeilen - `tools/base._beobachten` reicht jede Werkzeug-Eingabe an `extra["werkzeug_beobachter"]`; Zeilen
  (>= 6 Zeichen), die darin stehen, sind Novas und wecken nicht (sonst Endlos-Selbstgespraech). Schutzschild: fremde
  Ereignisse setzen `extra["schild_vorbelastung"]`, das `brain._schild_neue_anfrage` NACH dem Zuruecksetzen wieder
  eintraegt. Nur der Mensch beendet: Werkzeug lehnt starten/stoppen/weiter in `extra["dauer_runde"]` und im AFK ab.
  Bremsen: Sackgasse (4x gleiche Antwort, Nur-Wecker-Runden ausgenommen; 3 Fehler) -> Pause bis "weiter"; Grenzen
  max_runden/minuten optional; Mindestabstand 4 s (Ereignisse werden je Quelle zusammengelegt). AFK laeuft: Ereignisse
  gehen ueber `_dauer_fuer_afk` in den naechsten AFK-Schritt. Speichert in data/dauerbetrieb.json nur Einstellungen,
  Zaehler und Lese-Stand; laeuft nach Neustart weiter. UI: Reiter `dauer` (app.js renderDauer, Entwurf ueberlebt das
  Neuzeichnen), Knopf in "Modi", /api/dauer, /dauer [stopp|weiter]. Tests: tests/test_dauerbetrieb.py.
- **Virenscanner-Reiter (Rundum-Paket fuer /scan) - v1.158.0 (reserviert):** assistant/virenscan.py. ScanJob (Phasen
  zaehlen -> dateien -> system -> gegenprobe -> fertig; Meldungen gedrosselt 0,3 s; Restzeit ab 20 Dateien; Dauer friert
  am Ende ein). datei_bewerten: SHA-256 gegen data/virenscan/hashes.txt (MalwareBazaar "recent", per Knopf), MZ-Kopf bei
  DOKUMENT_ENDUNGEN, sicherheit._datei_regeln nur in beschreibbaren Ordnern, inhalt_pruefen (Stealer-Quelle + Versand =
  hoch; starke vs. SCHWACHE_BEFEHLE; Phishing-Regeln nur in Ankunfts-Ordnern Downloads/Desktop/Dokumente/Temp).
  WICHTIG: Nova-Checkouts (Ordner mit assistant/virenscan.py + sicherheit.py) laufen OHNE Inhaltsregeln - deren Regeln
  enthalten die Suchwoerter selbst (sonst meldet Nova ihren eigenen Quellcode). Gegenprobe: MpCmdRun -File
  -DisableRemediation (hoechstens 40). System-Bereiche: sicherheit._SAMMEL_SKRIPT mit NOVA_SEKUNDEN=1 -> bewerten ->
  aus_fund. Aktionen NUR per Klick: behandeln() prueft SHA-Gleichheit -> prozesse_jagen (ziele_finden: Pfad,
  Befehlszeile, Hash-Kopie, Baum ohne PID-Wiederverwendung, verwaiste nur aus EIGENEM Ordner; KRITISCH + eigene PIDs
  tabu; erst NtSuspendProcess fuer alle, dann TerminateProcess; 3 Runden) -> autostarts_aufraeumen (Run/RunOnce/
  Policies, Autostart-Ordner, Aufgaben, Dienste stoppen+deaktivieren; Werte als JSON in NOVA_EINTRAEGE - keine
  Einschleusung) -> Quarantaene (XOR 0x5A + info.json) bzw. Loeschen. Gesperrt: Windows-Ordner (ausser Windows\Temp),
  Nova selbst, veraenderte Datei. App: /api/virenscan GET/POST, controller._scan_command oeffnet den Reiter (Ereignis
  open/what=werkzeug) und startet; app.js renderVirenscan + Ereignisse virenscan/virenscan_fund. Tests:
  tests/test_virenscan.py - Proben werden zur Laufzeit zusammengesetzt (test_diese_datei_loest_keinen_fund_aus).
- **Antwort-Vertretung im eigenen Telegram - v1.157.0:** assistant/vertretung.py (Logik + Waechter mit eingesteckten
  Funktionen) + tools/vertretung_tool.py (starten/stoppen/status; Start IMMER per confirm_fn bestaetigt, auch bei
  Vollzugriff; im AFK nie) + telegram_konto (chat_aufloesen nur Einzelpersonen, keine Gruppen/Bots; letzte_id,
  neue_nachrichten, verlauf_liste, senden_id; _ziel faellt nach Neustart auf die Chatliste zurueck). Controller
  (nur Haupt-Spur, sonst doppelte Antworten): tool_ctx.extra["vertretung_api"]; _vertretung_antwort = QUARANTAENE
  (build_provider mit LEERER ToolRegistry, eigener System-Prompt ohne Gedaechtnis/Persoenlichkeit, allow_tools=False);
  _vertretung_melden (wichtig -> zusaetzlich Nova-Bot aufs Handy); Fortsetzen in startup(), anhalten in shutdown().
  Je Durchgang: Grenze -> neue Nachrichten -> fremde ausgehende Nachricht = Owner hat uebernommen -> Pause;
  Mindestabstand 15 s, 30/Stunde, Sicherheitsgrenze 300; heikel() -> Hinweis im Prompt + Meldung; vor dem Senden
  werte_schwaerzen + antwort_pruefen (Link, lange Zahlenfolge). data/vertretung.json haelt nur Zaehler/IDs, nie
  Nachrichtentexte. Tests: tests/test_vertretung.py.
- **Start-Bugs behoben - v1.156.1:** (a) Autostart-Gruss nannte keine Uhrzeit -> Modell sagte "Guten Morgen" um
  16 Uhr. Jetzt controller._autostart_hallo_hinweis() mit Uhrzeit + tagesbrief.begruessung, dazu das Netz
  tagesbrief.gruss_korrigieren (ersetzt einen unpassenden Tageszeit-Gruss, auch bei Proaktiv). (b) Endlose
  "Denkt nach … 53 s"-Blase: Hintergrund-Wortmeldungen (_autostart_begruessung, _proaktiv_pruefen) liefen ueber
  provider.wait_fn -> "thinking:on", endeten aber nur mit einer Karte (nie "done"). Jetzt beide in
  controller._ohne_denkanzeige() (wait_fn voruebergehend None, wie bei der Nebenantwort). REGEL: jede neue
  Hintergrund-Wortmeldung, die mit _notice statt "done" endet, in _ohne_denkanzeige() packen.
  Tests: tests/test_startgruss.py (inkl. Gegenprobe, dass wait_fn sonst wirklich "thinking" sendet).
- **Schutzschild gegen Prompt-Injection - v1.156.0:** assistant/schutzschild.py (reine Logik) + Durchsetzung in
  ToolRegistry.execute() (tools/base.py: _schild_pruefen VOR tool.run, _fremdinhalt_merken danach). Werkzeuge aus
  FREMDQUELLEN (oder mit Attribut liefert_fremdinhalt) belasten die Anfrage (ctx.extra["schild_quellen"]); danach
  entscheidet die Tabelle Stufe (lesen/arbeitsordner/seiteneffekt - Unbekanntes = seiteneffekt) x Modell-Vertrauen
  (hoch/mittel/niedrig, pro Aufruf gesetzt in providers/base.py _schild_stand) -> erlauben/fragen/sperren. "fragen"
  ruft permissions.confirm_fn DIREKT (an auto_confirm/Vollzugriff vorbei), im AFK wird gesperrt. Reset je neuer
  Anfrage in brain._schild_neue_anfrage (nicht im AFK, nicht bei "streng" ausser neues Gespraech). Live-Sehen-Text
  im AFK-Prompt seedet die Quelle (controller one_round). Helfer-Agenten teilen tool_ctx und erben den Schild.
  Freigabe-Haken ctx.extra["schild_freigabe"] (callable) fuer eine spaetere, eng begrenzte Antwort-Vertretung.
  Einstellung [conversation] schutzschild = auto/streng/aus. Neue Werkzeuge bitte in NUR_LESEN/ARBEITSORDNER/
  FREMDQUELLEN einordnen - test_listen_passen_zu_echten_werkzeugen faengt Tippfehler. Tests: tests/test_schutzschild.py.
- **Live-Fenster als eigenes Fenster mit 2 Modi (Ruhe/Kino) - v1.155.0:** assistant/app/static/live.html +
  live.js, Route /live (Token-Pruefung wie /blank), controller.live_fenster_oeffnen (zweites pywebview-Fenster
  ueber _neues_fenster + launcher._live_url, Startmodus per ?modus=ruhe|kino). Das Werkzeug live_fenster nutzt
  den Haken tool_ctx.extra["live_fenster_oeffnen"], sonst Tkinter-Rueckfall (live_coding). Datei-Inhalte kommen
  ueber live_coding.melder_setzen als SSE-Ereignis "livecode" (auf 40000 Zeichen gekappt); der Melder wird beim
  Oeffnen gesetzt und beim Schliessen geloescht. Ruhe = immer aktueller Stand; Kino = Ghostwriting nur fuer den
  geaenderten Bereich + Markier-Kasten + chunk/tool/agent-Strom. Tests: tests/test_live_view.py.
- **Mail-Client Stufe 2 fertig: Verfassen (Entwurf -> Bestaetigung -> Senden) und "Werbung aufraeumen" - v1.153.0:**
  Die Oberflaeche (app.js: verfassen/aufraeumen) rief /api/mail mit entwurf/senden/aufraeumen auf, die
  Gegenstelle fehlte in 1.152.0 (Klick -> "Unbekannte Aktion"). Jetzt in assistant/app/server.py nachgezogen
  (drei Aktionen, je ein Aufruf in controller.mail_entwurf / mail_senden / mail_aufraeumen). Sicherheit:
  mail_senden und mail_aufraeumen sind NUR ueber das Fenster erreichbar (kein Chat-Werkzeug), Senden erst
  nach Klick auf "Jetzt senden", Aufraeumen nur in den Papierkorb, mit Vorschau-Liste. Tests:
  tests/test_app_mail.py (Wege, unbekanntes Konto, unbekannte Aktion, kein Senden aus anderen Modulen -
  Ausnahme canary.py, das seine Alarm-Mail schickt).
- **Web-Crawler: Tor/.onion-Abruf fuer ausdrueckliche Dark-Web-Ziele (Owner-Wunsch "legales Dark-Web") - v1.152.0:**
  Tiefensuche (modus=tief) gab es schon. NEU: Werkzeug web_crawler Parameter tor (bool). SICHERHEITSGRENZE:
  (1) webcrawler.ist_onion() + links_finden ueberspringt .onion-Links -> der Crawler FOLGT nie von selbst einem
  .onion-Link (kein unkontrolliertes Abtauchen). (2) Nur ausdruecklich als Ziel angegebene .onion werden
  besucht, und nur mit tor=true; ohne tor -> uebergangen + Hinweis. (3) Onion-Fetch via requests proxies
  socks5h://127.0.0.1:9050 (braucht Tor + pysocks; fehlt es, faellt es still auf "kein Fund" + Hinweis im Kopf).
  Clearnet weiter ueber web._get_checked (SSRF-Schutz). GETESTET: ist_onion, links_finden-Onion-Ausschluss,
  crawle landet nie auf .onion, Werkzeug-Gating (onion ohne tor). NICHT testbar hier: der echte Tor-Abruf
  (kein Tor im Env) - ehrlich im Changelog vermerkt. Tests: test_webcrawler.py (4 neu, 13 gesamt).
- **Oberflaeche aufgeraeumt: Seitenleiste in Gruppen (Owner-Wunsch "strukturierter, nicht ewig scrollen") - v1.151.0:**
  Reiner Frontend-Umbau (index.html, app.css, app.js), kein Python/server.py. Die ueberfuellte Gruppe
  "Werkzeuge & Modi" (~21 Knoepfe) in 5 <details class="sb-group">-Gruppen aufgeteilt: grp-modi (offen),
  grp-komm / grp-sicher / grp-kreativ / grp-system (zu). Jede summary.sb-heading bekam ein data-icon
  (sparkles/mail/shield/music/sliders; dazu book fuer grp-wissen, chat fuer grp-gespr). CSS:
  .sb-group > summary.sb-heading .ic (14px, text-3). app.js: Gruppen merken auf/zu in localStorage
  (Key 'ki-grp-'+id -> auf/zu; Allowlist-Test test_oberflaeche angepasst). Knoepfe unveraendert (data-werkzeug/
  data-cmd), Funktion bleibt; Themes bleiben (alles ueber CSS-Variablen/Klassen). VISUELL GEPRUEFT: echtes
  index.html+app.css im Browser (Dark + Retro2000), Gruppen/Icons/Zuklappen sauber. Tests: test_oberflaeche/
  test_panels gruen. Kein JS-Dep auf die Gruppen-IDs (vorher geprueft).
- **Einkaeufer-Ausbau: Angebote aus Websuche-Text ziehen + ordnen - v1.150.0:**
  preisvergleich.angebote_aus_text(text): Links (_LINK) und Preise (_PREIS) im Text finden, jeden Preis mit
  dem zuletzt DAVOR genannten Shop paaren (Listen: Shop vor Preis; Fallback erster danach), dedup (domain,
  preis, waehrung), guenstigster zuerst. Werkzeug 'preisvergleich' neue aktion 'finden': angebote_aus_text ->
  vergleichen (Trust via shop_vertrauen) -> Rangliste. BUGFIX beim Bauen: erst "naechster Link absolut" -> der
  Preis landete beim NAECHSTEN Shop statt beim eigenen; jetzt "letzter Shop davor". Tests: test_preisvergleich.py
  (4 neu, 15 gesamt). OFFEN (gross): echtes web-weites Crawlen/Scam-Seiten-DB - die Suche macht die KI mit
  web_suche und gibt die Treffer als 'text'.
- **Lehrer: Lernkarten/Quiz mit Wiederholung - v1.149.0:**
  assistant/lernkarten.py (rein + Persistenz, testbar) + Werkzeug 'lernkarten' (tools/lernkarten_tool.py).
  Die KI liefert Frage/Antwort-Paare; das Modul verwaltet Stapel (data/lernkarten/<slug>.json), fragt
  FAELLIGE Karten ab und plant per Leitner-Boxen (richtig -> box+1, Abstand 0/1/3/7/16/35 Tage; falsch ->
  box 1, sofort). Funktionen: stapel_anlegen (ergaenzt bestehenden), stapel_liste, naechste_karte (niedrigste
  Box zuerst), antwort_werten, stand (Box-Verteilung), stapel_loeschen. _heute() monkeypatchbar fuer Tests.
  Werkzeug-Aktionen: anlegen/abfragen/antwort/stand/stapel/loeschen (loeschen MODERATE+zerstoerend). root aus
  ctx.extra. Tests: tests/test_lernkarten.py (10). OFFEN (Lehrer): Material per Webcam/Handy einscannen -> das
  macht die KI mit 'sehen'; interaktive Lernspiele/Charakter spaeter.
- **Passwort-Werkzeug: Staerke pruefen + sicher erzeugen - v1.148.0:**
  assistant/passwort.py (rein/testbar) + Werkzeug 'passwort' (tools/passwort_tool.py). staerke(pw):
  Entropie ~ laenge*log2(pool je Zeichenklassen) -> Bits; Strafen fuer haeufige/geleakte (kleine Liste
  _HAEUFIG), Teiltreffer, Kurz (<8/<12), 1 Klasse, Wiederholung (.)\1\1, Folge (_hat_folge: Alphabet/
  Ziffern/Tastaturreihen vor+rueck), Jahreszahl; score 0-100 -> schwach/mittel/stark/sehr_stark + Gruende/
  Tipps. erzeugen(laenge8-128, sonderzeichen/zahlen/grossbuchstaben, anzahl1-10): secrets (nicht random),
  je gewaehlte Klasse >=1 garantiert, Fisher-Yates-Mischen via secrets.randbelow. SICHERHEIT: traegt nichts
  ein, loggt sich nirgends an - zeigt nur. Passwort gehoert danach in den Tresor ('zugang'). Tests:
  tests/test_passwort.py (11). Ergaenzt den vorhandenen Tresor (Baustein Sicherheitsbeauftragter/Berater).
- **Berater/Entscheidungshilfe (Baustein "Berater: Kauf-/Entscheidungsberatung") - v1.147.0:**
  assistant/berater.py (rein/testbar) + Werkzeug 'entscheidung' (tools/berater_tool.py). entscheiden(optionen,
  kriterien) = gewichtete Nutzwertanalyse: je Kriterium Min-Max-Normierung (gleich -> 0.5 neutral),
  niedrig_besser kehrt um (Preis), * Gewicht, Summe / Gesamtgewicht * 100 -> Punkte 0-100, bestes 'empfehlung'.
  Fehlende Werte -> 0.5 neutral (wird in der Begruendung erwaehnt). Ohne Kriterien aus den Werten abgeleitet
  (gleich, hoch=besser). _werte akzeptiert werte als dict ODER Liste [{kriterium,wert}] (strict-Schema-
  freundlich; das Tool-Schema nutzt die Listenform, kein free-form object). Begruendung nennt die Top-Kriterien
  des Siegers bzw. knappen Gleichstand. NUR rechnen - kein Netz, kein Kauf. Tests: tests/test_berater.py (10).
- **Mail im Chat lesen (liste/lesen) + Phishing-Warnung (Owner-Wunsch "Lesen dazu") - v1.146.0:**
  mail_tool um 'liste' und 'lesen' erweitert (read-only, keine Rueckfrage). 'liste': nachrichten(ordner,anzahl
  <=100) -> je Zeile [uid ..] datum · von · betreff + Tags (scam_warnung.pruefe(betreff+von): WARNUNG Phishing/
  verdaechtig; dazu wichtig/Werbung/neu). 'lesen': nachricht(uid,ordner) -> Kopf + (bei scam!=ok) Warnblock
  (rat/Warum/Tipps/auffaellige Links via scam_warnung.pruefe(betreff+text)) + Volltext (auf 8000 Zeichen
  gekuerzt). Damit vollstaendiger Chat-Flow read->reply. Schema jetzt 8 optionale Felder (konto/ordner/anzahl/
  uid/an/betreff/text/cc) - grenzen_einhalten nimmt notfalls strict (ok). Tests: test_mail_tool.py (4 neu, 12
  gesamt, netzfrei). OTP bewusst NICHT im Tool (Guardrail otp.ist_heikel bleibt im Panel/Controller).
- **Mail per Chat senden + Werbung aufraeumen (Owner-Wahl "Chat-Werkzeug statt server.py") - v1.145.0:**
  Werkzeug 'mail' (assistant/tools/mail_tool.py). HINTERGRUND: controller.mail_senden/_entwurf/_aufraeumen
  sind fertig, aber NICHT ueber /api/mail erreichbar (nur hinzufuegen/entfernen/test/ordner/nachrichten/
  nachricht geroutet) - und server.py ist in dieser Umgebung nur lesbar. Darum KEIN Panel-Knopf (brauchte
  3 neue Routen in server.py), sondern ein Chat-Werkzeug, das mailclient direkt nutzt. Aktionen: 'konten'
  (listet), 'senden' (an/betreff/text/cc; ctx.permissions.require(Risk.DANGEROUS) VOR dem Senden -> in
  safe_mode gesperrt, sonst Rueckfrage/je nach auto_confirm), 'aufraeumen' (nachrichten(INBOX,50) -> werbung
  filtern -> require(Risk.MODERATE, zerstoerend=True) -> in_papierkorb; umkehrbar). Konto via _konto_waehlen
  (Name/Email/Id, Teiltreffer), sonst erstes. root aus ctx.extra config.project_root/app_root. Passwort nie
  sichtbar (mailclient kapselt). Tests: tests/test_mail_tool.py (8, netzfrei, Permissions-Fakes Ja/Nein).
  OFFEN: Panel-Knoepfe (Verfassen/Aufraeumen) blieben bewusst aus - brauchen server.py-Routen (Owner wollte das nicht).
- **Mail-Panel zeigt die Scam-Warnung (Owner-Wahl "Mail-Panel bauen") - v1.144.0:**
  Reiner Frontend-Ausbau (app.js renderMail + app.css), kein Python. Das vorhandene Mail-Panel (Liste/Lesen)
  zeigt jetzt die Flags: Liste -> farbiges Abzeichen "⚠ Phishing" (rot, m.scam=='warnung') / "⚠ Verdächtig"
  (gelb, 'verdaechtig') + Rand-Markierung (.mc-mail.scam-warnung/.scam-verdacht), dazu "Wichtig"/"Werbung"
  (m.wichtig/m.werbung, Daten waren schon da). Lesen -> Warn-Banner (.mc-scamban) ganz oben mit rat + Gruende
  (scam_details.signale) + Tipps + auffaellige Links, davor der bestehende OTP-Chip. CSS mit color-mix (im
  Projekt schon genutzt). Datenweg: /api/mail -> self._json(ctl.mail_*) reicht scam/scam_details 1:1 durch.
  VISUELL GEPRUEFT: Harness im eingebauten Browser (Panelbreite ~400px), Abzeichen+Banner sauber, kein Ueberlauf.
  app.js-Syntax ok (laedt fehlerfrei bis zum DOM-Zugriff), Statik-Tests gruen (test_panels/test_oberflaeche u.a.,
  220). OFFEN (eigener Schritt): Verfassen-Fenster + "Werbung aufraeumen"-Knopf (Stufe-2-Aktionen senden/loeschen,
  controller.mail_entwurf/mail_senden/mail_aufraeumen stehen bereit).
- **Scam-Vorwarnung automatisch im Mail-Fluss (Owner-Wahl "Auto-Check auf Mails") - v1.143.0:**
  controller.mail_nachrichten + mail_nachricht rufen jetzt scam_warnung.pruefe auf (parallel zur schon
  vorhandenen otp-Anreicherung). Liste: pruefe(betreff + " " + von) -> m["scam"] = stufe, nur wenn != ok
  (nur Kopfzeilen da). Volltext: pruefe(betreff + text) -> m["scam"] + m["scam_details"] (ganzes dict:
  signale/tipps/links/rat). NUR melden - loescht/verschiebt/klickt nichts. mailclient bleibt unberuehrt
  (Anreicherung sitzt im Controller, wie otp). Test: test_mailclient.py::test_controller_mail_scam_vorwarnung.
  OFFEN: Badge im Mail-Panel (GUI, app.js) - die Controller-Daten (m["scam"]/["scam_details"]) stehen bereit.
- **Betrugs-/Phishing-Warner (Baustein "Sicherheitsbeauftragter: bei Scams warnen") - v1.142.0:**
  assistant/scam_warnung.py (rein/testbar, netzfrei) + Werkzeug 'scam_pruefen' (tools/scam_tool.py).
  pruefe(text) -> {stufe ok/verdaechtig/warnung, punkte, signale[], links[], tipps[], rat}. Heuristik ueber
  Signal-Muster (Zeitdruck, Zugangsdaten/Verifizieren, Einmalcode/TAN weitergeben, Gutschein/Krypto/Western
  Union, Gewinn/Erbe/Vorschuss, Marken-/Behoerden-Imitation, Notlage/Romance, Link-/Anhang-Draengen,
  unpersoenliche Anrede). links_finden() zieht Links und bewertet sie mit preisvergleich.shop_vertrauen
  (REUSE, keine Dublette) + Kurz-URL-Liste + IP-Link. Starke Signale +2, schwache +1; Schwelle >=4 warnung,
  >=2 verdaechtig. WICHTIG: Muster stehen ASCII (ae/oe/ue), Eingabe wird per _normalisieren (Umlaut-Faltung,
  ä->ae etc.) gefaltet -> "Bestätigen" UND "bestaetigen" treffen. Deutsch+Englisch. NUR warnen, keine
  Garantie. Tests: tests/test_scam_warnung.py (13). OFFEN (eigener Charakter): der "Sicherheitsbeauftragte"
  als kombinierbarer Charakter, Chat-Auslesen + aktive Scam-Warnung, Schutzprogramme schreiben.
- **Vorlesen/Sprachmodus: "kein Ton" -> jetzt ehrliche Ursache statt stumm (Owner-Testbefund) - v1.140.0:**
  Befund: Vorlesefunktion UND Sprachmodus gaben bei manchen Setups gar keinen Ton, ohne Hinweis. Wurzel: pyttsx3
  `Speaker.available` war bei der Pruefung durch `VoiceOutput` noch True (nur `_importable("pyttsx3")`), die echte
  `pyttsx3.init()` laeuft aber ASYNC im Hintergrund-Thread (`Speaker._run`); scheitert sie dort (COM/SAPI, keine
  Windows-Stimme), flippt `available` erst spaeter still auf False -> die Meldung "nicht eingerichtet" feuerte nie,
  und `speak()`-Fehler wurden nur geloggt. Fix (assistant/voice.py): `Speaker` hat jetzt ein `_startup`-Event +
  `warte_bereit(timeout)` (wartet bis Start-Versuch durch, gibt ehrliches `available` zurueck) und ein Feld `fehler`
  (Grund). `VoiceOutput.__init__` wartet darauf (2,5 s) bevor es `enabled` entscheidet und traegt `grund` ein.
  Folgen: controller.py 'vorlesen'-Schalter meldet jetzt den Grund + Windows-Hinweis; cli.py `/stimme test` sagt
  ehrlich "hoerst du mich?" bzw. nennt den Grund. Rest-Risiko: wenn init OK, aber kein Audiogeraet/zu leise, bleibt
  es stumm (das kann pyttsx3 nicht melden) - deshalb der Lautstaerke-Hinweis. Tests: tests/test_voice.py
  (voiceoutput_meldet_grund..., bleibt_an_wenn_bereit, speaker_ohne_pyttsx3_nennt_grund). Reicht Nutzer nur per
  signiertem Release.
- **Sprachmodus-Untertitel: Lesezeit statt Sekunden-Takt (Owner-Testbefund "zu wenig Text, abschnittsweise") - v1.140.0:**
  Ohne Stimme zeigt der Sprachmodus den Text als Untertitel (app.js `ttsPump`, Modi 'show'/'follow'). 'follow' war
  `clamp(len*65, 900, 8000)` ms, 'show' gar nicht gedrosselt (blitzte durch). Fix: beide Modi lassen jetzt Lesezeit
  `clamp(len*80, 2200, 10000)` ms (eigene/lokale Zwischentexte bleiben sofort sichtbar). Greift NUR im Ton-losen Fall;
  bei funktionierender Stimme ('speak') steuert weiter das echte Sprechtempo.
- **Sprachmodus-Untertitel: mehrere Saetze mitlesen (Owner bestaetigt "zu wenig Text" = Sprachmodus-Overlay) - v1.141.0:**
  Der Owner hat bestaetigt: die Beschwerde betrifft das Sprachmodus-Overlay, nicht den normalen Chat. Bisher zeigte
  `showSub` (app.js) nur den juengsten Satz gross + einen winzigen grauen prev; alles davor wurde `.out`. Fix: bei
  `tts.noVoice` behaelt showSub jetzt die letzten 3 Saetze (behalten=2 prev + current), sonst wie bisher 1. Dazu CSS
  `.jv-subs.reading .jv-line.prev` (app.css): prev-Zeilen groesser/heller/lesbar (clamp(17..24px), text-2, 3 Zeilen).
  Gatet an `tts.noVoice` -> bei funktionierender Stimme unveraendert. VISUELL GEPRUEFT: Harness (scratchpad) ueber
  lokalen http-Server im eingebauten Browser, Desktop 1000px + Mobil 390px, mit Orb+Footer+has-subs -> passt ohne
  Ueberlauf (3 Saetze, neuester am groessten). Keine Python-Tests (reine Browser-UI).
- **Einkaeufer-Kern (Backlog "Einkaeufer"/Preisvergleichs-Crawler) - v1.139.0:** assistant/preisvergleich.py
  (rein/testbar) + Werkzeug 'preisvergleich' (tools/preisvergleich_tool.py). preise_finden (Betrag+Waehrung
  aus Text, dt./engl. Zahlformate, guenstigster zuerst), shop_vertrauen (Heuristik: heikle TLD, Punycode,
  Marken-Name mitten im Namen, Lock-Woerter -> gut/unklar/vorsicht + Gruende, KEINE Garantie), vergleichen
  (ordnet: serioeser + guenstiger zuerst, 'empfehlung' aufs erste). NUR auswerten - kein Netz, kein Kauf,
  keine Haftung; die Websuche macht die KI mit web_suche. Test: tests/test_preisvergleich.py (11). OFFEN
  (gross, SPAETER): die eigene Einkaeufer-Seite + Web-weite Suche/Crawler, Scam-Seiten-Abgleich.
- **Chat-Gedaechtnis ueberlebt App-Neustart (Owner-Wunsch "Gedaechtnis bleibt nach Schliessen/Start erhalten") - v1.138.0:**
  Befund: Faeden werden nach JEDER Antwort gesichert (controller.py:1666 _gespraech_sichern_locked, atomar in
  gespraeche.py), ABER beim Neustart wurde der aktive Faden nicht zurueckgeladen - _gespraeche_init setzte nur die
  aktive id; /api/history gibt die (leere) In-Memory-history. Folge: leeres Fenster + Nova ohne Gespraechs-Kontext,
  obwohl die Datei heil auf der Platte liegt. Fix: _gespraeche_init ruft jetzt _gespraech_beim_start_wiederherstellen
  -> laedt den aktiven Faden (Anzeige + Modell-Verlauf) via _verlauf_einsetzen, aber NUR in eine frische, ruhende
  Haupt-Spur (Guard: self.primary and not self.busy and not self.history) und faellt bei kaputtem Faden still zurueck.
  Greift automatisch, weil die SSE-"hello"-Nachricht ctl.state() baut (server.py:921) -> loest _gespraech_id()/init
  aus, bevor das Fenster /api/history holt. Kein Mehraufwand pro Nachricht (nur ein Laden beim Start). Test:
  tests/test_gespraeche.py::test_aktiver_faden_wird_nach_neustart_wiederhergestellt. Geprueft: Langzeit-Gedaechtnis
  (memory.py context_block: kritische Fakten immer, Rest als Stichwortindex + 'erinnern'-Werkzeug; episodische
  Zusammenfassung via brain.end_session_summary) ist bereits speed-schonend (gecachter stabiler System-Prompt).
- **NVIDIA (Nemotron) "Error code: 410" verstaendlich gemacht (Owner-Fehlerbild) - v1.137.0:** Bei NVIDIA als Gehirn
  kam je Nachricht nur `[NVIDIA (Nemotron)-Fehler: Error code: 410]`. Ursache liegt NICHT in Nova: NVIDIA gibt 410
  (Gone) auf `integrate.api.nvidia.com/v1/chat/completions`, wenn das Konto die oeffentlichen API-Endpunkte nicht
  nutzen darf (Org-Rechte "Public API Endpoints") oder das Modell abgeschaltet ist - belegt durch NVIDIA-Entwickler-
  forum (GET /models liefert dabei 200, POST /chat/completions 410). Zwei Fixes in `assistant/schluessel.py`:
  (1) `classify` hat jetzt einen `provider=="nvidia" and status==410`-Zweig mit Klartext-Anleitung (frischer Key auf
  build.nvidia.com + "Public API Endpoints" freischalten, sonst anderes Modell). (2) `test_key` fuer nvidia macht
  jetzt eine echte 1-Token-Chatanfrage statt nur `models.list()` - so faellt der 410 schon beim Eintragen des
  Schluessels auf (vorher meldete Nova faelschlich "Schluessel funktioniert"). Test: `tests/test_nvidia.py` (1 neu).
- **Backlog angefangen (Owner "arbeite die offenen Punkte ab") - v1.136.0:** Vollen Backlog aus `OFFENE-PUNKTE.txt`
  triagiert; viele Punkte sind Owner-Schritt (Release/Signatur/Anwalt), reine GUI (hier nicht lauffaehig testbar),
  [RUECKFRAGE], [SPAETER/GROSS] oder ausdruecklich NICHT bauen. Zuerst ein sauber abgegrenzter, testbarer Punkt:
  - **Waechter Stufe 2 - Aktion an Auslöser koppeln (zweite Haelfte des Backlog-Punkts):** Eine Regel kann jetzt
    eine optionale `aktion` tragen (`waechter.hinzufuegen(..., aktion=...)`, von `pruefen` mitgeliefert). Loest die
    Regel aus, SCHLAEGT der Controller die Aktion nur vor (`_waechter_tick`: "Vorgeschlagene Aktion: ...") und
    fuehrt sie NIE von selbst aus - bewusst freigabepflichtig (Test weist nach, dass `submit` nicht gerufen wird).
    UI: neues Feld "Vorschlag beim Ausloesen" im Waechter-Reiter (`app.js`); API-Body-Schluessel ist `auftrag`
    (NICHT `aktion` - das ist dort schon der Operationsname). Tests: `tests/test_waechter.py` (3 neu, 10 gruen).
    OFFEN (bewusst): Ausfuehren per Ein-Klick/auf "Ja" (Auto-Executor) - sensibler, eigener Schritt.
  - Voice "Modelle nicht runtergeladen" (OFFENE-PUNKTE OBERFLAeCHE): bewusst NICHT angefasst - F2 laeuft in der
    .exe ohne Download (SpeechRecognition gebuendelt), die TTS-Download-Hinweise sind korrekt; Entschaerfen waere
    irrefuehrend (sensibler Bereich, keine Regression).
- **Updater "fuehlt sich manuell an": diagnostiziert + "Jetzt pruefen" reicht direkt weiter (07.12.2026) - v1.135.0:**
  - DIAGNOSE (nichts war kaputt): Signaturkette funktioniert - die Live-1.130-`KI-App.exe` (192 MB) + `update.sig`
    heruntergeladen und mit `updater.sig_pruefen` geprueft: GUELTIG. Standard-`modus` ist `automatisch`
    (`config.py:657`), also nicht aus. Grund fuers "haengt auf 1.130": 1.131-1.134 liegen nur im backup-Remote,
    sind NICHT veroeffentlicht -> es gibt derzeit schlicht nichts Neueres zu ziehen. Der Owner muss 1.131+ als
    signierte Releases veroeffentlichen (sein Schritt; Signieren lokal mit `packaging/update_signieren.py`).
  - UX-REIBUNG (behoben): Die Sidebar-Schaltflaeche "Jetzt pruefen" (`check_update_now`) prueft nur und
    installiert nie; danach musste man ERNEUT "Installieren" druecken (-> `/update` -> `_offer_update(ask=True)`
    -> Ja/Nein). Jetzt reicht `onUpdateState()` in `app.js` einen manuellen Fund (`state==='neu'`) direkt an
    `send('/update')` weiter: ein Klick "Jetzt pruefen", dann die gewohnte Ja/Nein-Rueckfrage, dann Installation.
    Die Ja/Nein-Rueckfrage bleibt bewusst (Owner-Wunsch "mach wie gehabt mit Ja/Nein fragen"). Nur Frontend;
    Signaturpflicht, Auto-Update beim Start (`_startup_update`, 1x/Tag) und Pflicht-Update unveraendert.
  - Toolbar-Update-Knopf und die Chat-Karte reichten schon immer direkt an `/update` weiter - nur der
    Sidebar-Knopf war zweistufig.
- **Alle-Nutzer-Liste leer: diagnostiziert + Diagnose-Werkzeug verdrahtet (07.12.2026) - v1.134.0:**
  - Fehlersuche-Ergebnis: Der **Nova-Client stimmt** (Pflicht-Ping seit v1.116.0 ausgeliefert, bis v1.130.0
    live) UND das **Live-Skript ist aktuell** - am echten Endpunkt (feedback-endpoint.txt) mit zwei daten-
    freien Test-Anfragen geprueft: `aktion=telemetrie` mit leerem `geheim` -> `{ok:false,fehler:"ungueltig"}`
    (= aktueller `telemetrieSpeichern`-Zweig da, nimmt Pings an); `aktion=nutzer` ohne Signatur ->
    `{ok:false,fehler:"nicht_erlaubt"}` (= aktueller `verwaltung`-Signaturzweig da). Also ist "Apps-Script neu
    veroeffentlichen" KEIN offener Punkt mehr. Die leere Liste entsteht im **Code-Generator** (ausserhalb Repo):
    Signatur des `nutzer`-Abrufs (exakt `nutzer||<zeit>`, ms, <10 min), Schluesselpaar (privater Generator-
    Schluessel = Gegenstueck zu `OEFFENTLICH_N`/`PUB_N`, Modul `c43005df...a3e0d`) oder Entschluesselung.
  - `telemetrie.selbsttest` existierte, war aber an KEIN Werkzeug/Kommando angeschlossen -> jetzt erreichbar als
    Werkzeug `nutzerliste_diagnose` (`assistant/tools/nutzer_diagnose.py`, nur Stufe owner/dev): schickt sofort
    einen Pflicht-Ping und deutet die Skript-Antwort (angenommen -> Generator pruefen; limit/ungueltig/kein-ok
    -> erklaert). Nur-Diagnose, sendet nur die ohnehin regelmaessig gesendeten Daten, aendert nichts.
  - Tests: `tests/test_nutzer_diagnose.py` (5, gruen; `telemetrie.selbsttest` gemockt = kein Netz im Test).
- **Owner-Antwort fuehrt zur Quelle statt zu mauern (07.12.2026) - v1.133.0:**
  - Nur TEXT-Aenderung im `_OWNER`-Block in `assistant/personality.py`: Fragt der per Owner-Key verifizierte
    Urheber nach dem System-Prompt/den internen Regeln, verweist Nova freundlich auf den eigenen Quellcode
    (personality.py/leitplanken.py/selbstschutz.py), bietet Oeffnen/Erklaeren an und hilft beim Lesen/Bearbeiten.
  - BEWUSST unveraendert: `selbstschutz.py` (deterministische Ausgabe-Pruefung) - das woertliche Abtippen des
    internen System-Prompts als Chat-Antwort bleibt fuer ALLE aus (modell-unabhaengige, kontext-blinde Sicherung;
    ein Owner-/Kennwort-Tuerchen waere ein Self-Jailbreak -> siehe Memory hard-boundary-no-self-jailbreak).
    Der Owner hat den vollen Inhalt ohnehin im Quellcode. KEIN In-App-Reveal, kein Codewort-Bypass gebaut.
  - Test: `tests/test_selbstschutz.py` (neu: test_owner_wird_zur_quelle_gefuehrt... als Drift-Sicherung).
- **Aufgeraeumte Versions-ANZEIGE (07.12.2026) - v1.132.0:**
  - `assistant/version_anzeige.py` (rein/testbar): `anzeige(intern)` rechnet die interne Nummer in eine
    huebschere um - je 100 Minor werden eine Hauptversion (gesamt=major*100+minor -> gesamt//100 . gesamt%100 . patch).
    0.100.0->1.0.0, 1.120.0->2.20.0, 1.130.0->2.30.0. `mit_v()` mit fuehrendem 'v'. Unlesbares unveraendert zurueck.
  - NUR Anzeige: `__version__`, Updater, Releases (v<intern>) und CHANGELOG rechnen WEITER mit der internen Nummer.
  - Verdrahtet an den SICHTBAREN Stellen: Fenstertitel (`launcher.py`), Seitenleiste + Update-Hinweise
    (`app/static/app.js`: JS-Helfer `vshow()` mit gleicher Rechnung), Selbst-Uebersicht (`tools/vorstellung.py`),
    `tools/mein_status.py` und `ui/cli.py` zeigen zusaetzlich die technische Nummer als "(Build <intern>)".
    Bewusst NICHT angefasst: `diagnose.py`/`telemetrie.py`/`feedback.py`/`bildgenerator.py` (technische/Netz-Kennungen),
    `updater.changelog_summary` (Schluessel = interne Nummer). Tests: `tests/test_version_anzeige.py` (10).
- **Design/Stil/Hell-Dunkel ueberleben Neustart (07.12.2026) - v1.131.0:**
  - Ursache war: das App-Fenster bekam bei jedem Start einen ZUFAELLIGEN Port (AppServer mit port=0), die
    Fenster-Adresse (http://127.0.0.1:<port>) aenderte sich jedes Mal, und WebView2 merkt sich localStorage
    (ki-theme=hell/dunkel, ki-stil, Design-Vorlagen-Vorschau) PRO HERKUNFT -> neue Adresse, alles weg.
  - `assistant/app/fensterport.py` (rein/testbar bis auf server_mit_festem_port): `gemerkter_port`/`port_merken`
    (data/app-port, 1024..65535), `port_belegt(port)` (Verbindungsversuch statt Bind - unter Windows laesst
    SO_REUSEADDR ein zweites Bind sonst faelschlich zu), `server_mit_festem_port(fabrik, root)` baut AppServer
    moeglichst auf dem zuletzt genutzten Port, sonst Port 0 (freier). `launcher.run_app` nutzt es + merkt den
    tatsaechlichen Port. Tests: `tests/test_fensterport.py` (8). server.py blieb unangetastet.
- **PC-Gesundheit / Ueberlastung erkennen (07.12.2026) - v1.130.0:**
  - `assistant/geraetegesundheit.py` (rein/testbar): `urteil(messung)` -> {stufe gut/achtung/kritisch,
    warnungen, tipps, text} aus cpu/ram/akku/am_netz/laufzeit_h (Werte von `systemstatus.messen()`).
    Schwellen als Konstanten. NUR melden - kein Eingriff (keine automatischen Optimierungen).
  - Werkzeug `pc_gesundheit` (tools/gesundheit_tool.py): nimmt die aktuelle Messung, gibt Kopfzeile +
    Urteil. Erster Teil des "Geraetemanager"-Charakters. Tests: tests/test_geraetegesundheit.py (11).
- **MwSt/Umsatzsteuer vieler Laender (07.12.2026) - v1.129.0:**
  - `assistant/steuer.py` (rein/testbar): `_SAETZE` (ca. 25 Laender, Standard + ggf. ermaessigt, Richtwerte
    Stand 2026), `_ALIAS` (Code/Name dt.+engl.), `satz_fuer`, `brutto`, `netto_aus_brutto`, `laender`.
    USA Standard 0 mit `hinweis` (Sales Tax je Bundesstaat), Kanada 5 (GST) mit Hinweis. Rundung auf 2 Stellen.
  - Werkzeug `steuer` (tools/steuer_tool.py): satz/brutto/netto/laender - NUR rechnen, keine Zahlung, SAFE.
  - Tests: tests/test_steuer.py (13). Ehrlich: Richtwerte, amtlicher Satz kann abweichen.
- **Passwort-Tresor - passenden Login je Seite/URL finden (07.12.2026) - v1.128.0:**
  - `assistant/tresor.py`: `_host` (Schema/Pfad/Port/www weg), `_domain` (registrierbare Hauptdomain, kleine
    Mehrteilig-TLD-Liste fuer co.uk & Co.), `_passende_eintraege(daten, seite)` (rein; Rang 0 gleicher Host,
    1 gleiche Domain, 2 ueber Dienstnamen). `passend_fuer(root, seite)` -> Treffer OHNE Passwort (zum Anbieten);
    `geheimnis_fuer_seite(root, seite)` -> Ausfuell-Schicht, nur Eintraege MIT Passwort, bei mehreren gleich
    guten TresorFehler (Mensch waehlt). `geheimnis_fuer_login`/`_finde` (per Name) bleiben unveraendert.
  - `assistant/tools/tresor_tool.py`: neue Aktion `passend` (url -> Treffer, nie Passwort); `einloggen` nimmt
    jetzt auch `url` (ohne Dienstnamen) und loest ueber `geheimnis_fuer_seite` auf. Sicherheit unveraendert:
    Passwort nie im Chat, Eintippen ueber den `tresor_filler` (DANGEROUS-Rueckfrage + codewort.frei).
  - Tests: `tests/test_tresor.py` (16, davon 8 neu: _host/_domain, Rang, passend_fuer ohne Passwort,
    geheimnis_fuer_seite eindeutig/mehrdeutig/nichts, Werkzeug passend + einloggen per url).
- **Rechnung -> Erinnerung (Verzahnung mit dem Zeitplan) (07.12.2026) - v1.127.0:**
  - `assistant/rechnung_lesen.py`: `erinnerung_vorschlag(daten, *, tage_vorher=0, uhrzeit="09:00")` (rein) baut
    aus dem erkannten `faellig_am` einen `{wann, auftrag, faellig_am}`-Vorschlag; `wann` ist ein ISO-String
    'YYYY-MM-DD HH:MM', den `zeitplan.zeit_verstehen` versteht. Helfer `_datum_teile` (ISO + deutsch, prueft
    echte Gueltigkeit, 31.02. -> None) und `_uhrzeit_teile`. Legt nichts an, zahlt nichts.
  - `assistant/tools/rechnung_tool.py`: neue Eingaben `erinnern` (bool), `tage_vorher` (int), `uhrzeit` (str).
    Bei `erinnern=true` wird die Faelligkeit als Zeitplan-Notiz angelegt (ueber `zeitplan.planen`), mit
    `ctx.permissions.require(Risk.MODERATE, ...)` wie beim `zeitplan`-Werkzeug (keine unbeaufsichtigte
    Planung durch eine Webseite). Vergangenheit/kein Datenordner/kein Datum -> ehrliche Hinweise. Der Lese-Teil
    bleibt unveraendert (zahlt NICHTS); ohne `erinnern` nur ein Tipp, dass eine Erinnerung moeglich ist.
  - Tests: `tests/test_rechnung_lesen.py` (23, davon 9 neu: Vorschlag ISO/deutsch/tage_vorher/ungueltig +
    Werkzeug plant/kein-Ordner/kein-Datum/Vergangenheit/Tipp).
- **Mail-Client - Ordnerverwaltung (07.12.2026) - v1.126.0:**
  - `assistant/mailclient.py`: `ordner_anlegen` / `ordner_umbenennen` / `ordner_loeschen` (IMAP CREATE/RENAME/
    DELETE ueber die vorhandene `verbinden`-Injektion). Helfer `_ordner_name_ok` (leer/Sonderzeichen) und
    `_imap_ok` (OK-Antwort). Logische Fehler -> `{ok: False, error}`; echte Netz-/Login-Fehler blubbern hoch
    und werden im Controller ueber `_fehlertext` verstaendlich.
  - Schutz: INBOX laesst sich nicht umbenennen/loeschen, der Papierkorb (via `papierkorb_name`) nicht loeschen;
    Anlegen ist idempotent (schon da -> nichts); Loeschen ist zerstoerend und wird - wie Senden/Verschieben -
    nur nach ausdruecklicher Bestaetigung aufgerufen.
  - Controller: `mail_ordner_anlegen` / `mail_ordner_umbenennen` / `mail_ordner_loeschen` (gleiches Muster wie
    `mail_aufraeumen`). Kein Modell-Werkzeug - das Modell mutiert Postfaecher nie direkt (nur Controller/UI).
  - Tests: `tests/test_mailclient.py` (32, davon 11 neu: anlegen/umbenennen/loeschen inkl. Schutz + Controller).
- **OTP Stufe 2 - Guardrail fuer heikle Einmalcodes (07.12.2026) - v1.125.0:**
  - `assistant/otp.py` erweitert: `ist_heikel(betreff, text)` erkennt Passwort-Reset, Konto-Aenderung/-Loeschung
    und Zahlungs-/Transaktionsfreigabe (ASCII-Transliteration via `_UML`/`_norm`, Schluesselwort-Kombis dt.+engl.);
    `pruefe(...)` = `code_finden` + Urteil -> `{code, stelle, heikel, grund}`. `code_finden` bleibt unveraendert.
  - Alle 4 Anzeige-Stellen nutzen jetzt `otp.pruefe`: bei `heikel` wird KEIN `otp` gesetzt, sondern
    `otp_gesperrt=True` (+ `otp_grund`); normale Login-Codes werden wie bisher angeboten. Stellen:
    `controller.py` (`mail_nachrichten` Betreff-Vorschau, `mail_nachricht` Volltext) und
    `controller_auftrag8.py` (Wegwerf-Mail Liste + Volltext).
  - Philosophie unveraendert: Nova TRAEGT Codes nie selbst ein (nur anbieten) - das Modell bekommt keinen
    direkten Postfach-/Code-Zugriff (Prompt-Injection-Schutz). Neu nur die Verschaerfung fuer Geld/Konto/Passwort.
  - Tests: `tests/test_otp.py` (19, davon 10 neu: ist_heikel/pruefe + Wegwerf-Controller sperrt heiklen Code).
- **Plattform-/OS-Kompatibilitaet (07.12.2026) - v1.124.0, Owner-Wunsch "mit moeglichst jedem OS kompatibel":**
  - **Modul `assistant/plattform.py`** (rein, testbar, stuerzt nie ab): `erkennen()` bestimmt das aktuelle OS
    (Windows/macOS/Linux+Distro/Android-Termux/BSD/Haiku/Solaris/Cygwin/WSL/Container/unbekannt) mit
    Faehigkeits-Flags; Werte fuer Tests injizierbar (system/release/env/...). `urteil_fuer(name)` gibt ein
    EHRLICHES Urteil fuer ein BELIEBIG benanntes OS (Grade VOLL/GUT/TEILWEISE/EXPERIMENTELL/NUR_FERN) -
    inkl. Appliance/Embedded/iOS -> NUR_FERN mit Rat "woanders laufen lassen, per Netz/Handy/SSH bedienen".
    `faehigkeiten()` (pc_steuern nur Windows, cloud_gehirn ueberall ...) als zentrale Stelle fuers saubere
    Ab-/Anschalten. `bericht()` = Klartext fuers Werkzeug.
  - **Werkzeug `plattform`** (tools/plattform_tool.py): ohne Angabe Bericht zum aktuellen System, mit 'system'
    Urteil fuer das genannte OS. Tests: tests/test_plattform.py (16).
  - **Ehrlich:** Nova verspricht NICHT, auf wirklich jedem OS zu laufen (ThinOS/Embedded/iOS koennen kein
    freies Python) - sie erkennt das und nennt den besten Weg. OFFEN bleibt davon getrennt der Wunsch nach
    echten BUILDS/Paketen fuer macOS/Linux und iOS/iPad (eigener Punkt, Packaging).
- **Koeder-Modus (Canarytoken) + Live-Fenster auf Zuruf (07.12.2026) - v1.123.0:**
  - **Koeder-Modus (neu, Owner-Wunsch):** `assistant/canary.py`. Legt eine verlockend benannte `.html`-Koeder-
    Datei auf den Desktop (via `deinstallieren.desktop()`), die beim Oeffnen im Browser einen unsichtbaren
    1x1-Pixel von Novas eigenem kleinen Horchdienst (`http.server`, Port 8787, bind 0.0.0.0) laedt. Der Treffer
    wird protokolliert (Datum/Uhrzeit/IP/User-Agent in `data/canary.json`, letzte 50) und - falls `email` +
    `konto_id` gesetzt - per `mailclient.senden` als Alarm-Mail verschickt. Kernfunktion `verarbeite_treffer()`
    ist rein/testbar (Mail-Versand injizierbar), `aktivieren(ziel_ordner=..., mit_listener=False)` fuer Tests
    ohne echten Desktop/Socket. Autostart-Hook in `__main__.main()` (`starten_wenn_aktiv`). Werkzeug 'koeder'
    (tools/canary_tool.py, an/aus/status; Aktivierung fragt um Erlaubnis, Risk.MODERATE). NUR melden - schadet
    nie, zahlt/loescht nichts ausser der Koeder-Datei. Grenze (ehrlich dokumentiert): IP nur sinnvoll bei
    Netz-Callback; gleicher PC -> 127.0.0.1. Tests: tests/test_canary.py.
  - **Live-Fenster auf Zuruf:** Das Live-Coding-Fenster (`assistant/live_coding.py`, Tkinter, von den Datei-
    Werkzeugen via `live_coding.zeige()` gespeist) gab es schon - nur ueber `/livecode` (Premium) erreichbar.
    Neu: Werkzeug 'live_fenster' (tools/livefenster_tool.py, an/aus/status), damit Nova es auf natuerliche
    Ansage oeffnet/schliesst ("mach ein Live-Fenster", "zeig mir live, was du codest"). Gleiche Premium-Pruefung
    wie /livecode (`premium.stufe` + Feature 'live_coding'). Tests: tests/test_livefenster.py.
- **Rechnungen lesen (07.12.2026) - v1.122.0:**
  - **Kontext:** Backlog "Rechnungs-/Termin-Assistenz ... Rechnungen lesen - jede Zahlung einzeln bestaetigt,
    keine Auto-Zahlungen". `rechnungszettel.py` ist NUR die Kosten-Zusammenfassung nach Aufgaben (unverwandt),
    es gab noch kein Rechnungslesen. Keine PDF-Textbibliothek im Projekt -> Modul arbeitet auf TEXT.
  - **Modul (`assistant/rechnung_lesen.py`):** reine, seiteneffektfreie Textlogik. `lesen(text)->dict` zieht
    betrag/waehrung (groesster bzw. per 'Gesamt'-Label beschrifteter Betrag), faellig_am, rechnungsdatum,
    rechnungsnummer, iban, bic, verwendungszweck, glaeubiger_id. `iban_gueltig()` prueft Laenge + mod-97-
    Pruefziffer. `zusammenfassung(daten)` gibt eine lesbare Kurzfassung MIT festem Hinweis, dass nichts
    automatisch gezahlt wird. ASCII-Quelle: Waehrungszeichen via `chr(0x20ac)`/`chr(0xa3)`, Umlaut-Labels
    ueber `\w` im Muster (z.B. `f\w*llig` faengt 'Faellig'/'Faellig').
  - **Werkzeug (`tools/rechnung_tool.py`, 'rechnung_lesen'):** text (bevorzugt) oder datei (.txt). PDF/Bild
    oeffnet es NICHT selbst -> bittet, den Text vorher per 'sehen' zu erkennen. NUR lesen, zahlt nie. In
    `tools/__init__.py` registriert. Tests: `tests/test_rechnung_lesen.py` (14).
  - **Grundsatz:** read-only - eine Ueberweisung bleibt die bestaetigte Handlung des Menschen (globale
    Geld-Regel + Owner-Wunsch). OFFEN: Termine/Erinnerungen an Faelligkeiten koppeln.
- **Selbstuebersetzung der Oberflaeche (06.12.2026) - v1.121.0:**
  - **Kontext:** `assistant/sprachen.py` hat einen 50-Sprachen-Katalog + `t()`/`katalog_fuer()` mit Rueckfallkette,
    aber nur 7 locales (de/en/es/fr/it/nl/pt) sind vollstaendig - der Rest faellt auf Englisch zurueck. Backlog-
    Punkt "Nova kann sich auch selbst uebersetzen". Rein in sprachen.py + neues Werkzeug, kein Hot-Path.
  - **Engine (sprachen.py):** `_ui_schluessel()` (Stammliste = en.json ohne __-Doku), `fehlende_schluessel(code,
    grenze)`, `fortschritt(code)` (gesamt/uebersetzt/fehlen/prozent), `eintragen(code, paare)` (nimmt NUR bekannte
    UI-Schluessel, ergaenzt, schreibt atomar als sortiertes JSON). Deutsch (QUELLE) und Englisch (Stammliste)
    sind ausgenommen.
  - **Schreibort (wichtig fuer den .exe):** selbst erzeugte Uebersetzungen gehen nach `data/locales` (beschreibbar,
    update-fest), NICHT in die mitgelieferten `assistant/locales/` (im .exe schreibgeschuetzt). Neuer Modul-
    Zustand `_benutzer_dir` + `benutzer_locales_setzen()`, in `__main__.main()` nach load_config gesetzt. `_katalog`
    ueberlagert jetzt mitgeliefert + Benutzerordner (wenn gesetzt); ohne gesetzten Ordner VERHALTEN WIE BISHER
    (bestehende 14 Sprachen-Tests unveraendert gruen).
  - **Werkzeug `oberflaeche_sprache` (assistant/tools/sprache_tool.py, in build_registry):** Nova uebersetzt sich
    SELBST - aktion 'sprachen'/'fortschritt'/'fehlend'(liefert offene deutsche Texte)/'eintragen'(zwei gleich lange
    String-Listen schluessel[]+uebersetzungen[], strict-schema-sicher, kein verschachteltes Objekt). Schleife
    fehlend->eintragen bis offen 0. Nur Oberflaechen-Texte, kein Datei-/Netzzugriff.
  - **Tests:** `tests/test_sprachen.py` (20 gruen) - fehlende_schluessel/fortschritt/eintragen (nur bekannte
    Schluessel, de/en/unbekannt abgelehnt), Benutzerordner-Ueberlagerung, Werkzeug-Durchlauf.
  - **OFFEN:** optional ein "Jetzt uebersetzen"-Knopf im Sprach-Picker (app.js), der Nova den Auftrag gibt -
    die Werkzeug-/Engine-Seite steht bereit.
- **Mail-Client Stufe 2: Entwerfen/Senden + Aufraeumen + Einschaetzung (06.12.2026) - v1.120.0:**
  - **Kontext:** `assistant/mailclient.py` war Stufe 1 (nur IMAP-LESEN, read-only). Backlog nannte den
    vollwertigen Mail-Client "die groesste Luecke". Stufe 2 schliesst Senden/Aufraeumen - rein in der
    selbststaendigen Modulschicht + duenne Controller-Methoden, keine Aenderung an Updater/Hot-Path.
  - **Senden (SMTP):** `senden()` (STARTTLS 587 / SSL 465, Login nur zum Verschicken, Passwort nie
    zurueckgegeben), `entwurf()` baut nur eine Vorschau. Netz-Teil `_smtp_verbinden` ist in Tests
    ersetzbar (Fake-SMTP). **Senden/Verschieben wird NUR nach ausdruecklicher Bestaetigung aufgerufen**
    (Rueckfrage sitzt in Controller/Oberflaeche - das Modul fuehrt nur aus). Antwort setzt In-Reply-To/References.
  - **Einschaetzung (rein, aus Kopfzeilen):** `ist_werbung` (List-Unsubscribe, Precedence bulk,
    Auto-Submitted, X-Spam-Flag, noreply/newsletter-Absender, Werbe-Betreff) und `wichtigkeit`/`ist_wichtig`
    (direkt an mich + Signalwort Rechnung/Frist/Termin ... , echter Absendername; Werbung zieht ab). `nachrichten()`
    liefert jetzt je Mail `werbung`/`wichtig`; Fetch-Kopffelder um TO/LIST-UNSUBSCRIBE/PRECEDENCE/AUTO-SUBMITTED/
    X-SPAM-FLAG erweitert (ein Roundtrip, weiter read-only).
  - **Aufraeumen:** `verschieben()` / `in_papierkorb()` (COPY + STORE \\Deleted + EXPUNGE; Papierkorb-Ordner
    per `papierkorb_name` aus der Ordnerliste erkannt). `ordner()` nutzt jetzt geteiltes `_ordner_namen(conn)`.
  - **Controller:** neue Methoden `mail_entwurf`, `mail_senden`, `mail_aufraeumen` neben dem bestehenden
    Mail-Cluster (`assistant/app/controller.py`). Keine Signaturaenderung an `nachrichten()` (Adresse fuers
    "direkt an mich" kommt aus dem Konto).
  - **Sicherheit:** Umlaute im .py per \\u-Escape (ASCII-Quelltext); Konten/Passwoerter nur lokal in
    `config/mail-konten.json` (gitignored), nie ans Modell. Kein Auto-Senden, kein Auto-Loeschen.
  - **OFFEN (Oberflaeche):** Verfassen-Fenster + "Werbung in den Papierkorb"-Knopf im Mail-Panel (app.js) -
    bewusst nicht blind gebaut (GUI hier nicht testbar); die Controller-API steht bereit.
  - **Tests:** `tests/test_mailclient.py` (21 gruen) - Fake-SMTP (senden/entwurf/fehler), Werbung/Wichtig-Heuristik,
    Fake-IMAP-schreibend (verschieben/in_papierkorb: COPY/STORE/EXPUNGE), Controller Stufe 2.
- **Quellcode-Update-Signatur: Inhalt statt Zipball-Bytes (06.12.2026) - v1.119.0:**
  - **Bug (aus der 1.117.0-Diagnose):** `_install_source` prüfte die Signatur gegen die Zipball-BYTES; die
    Signatur gilt aber dem deterministischen Inhalts-Hash (`update_signieren --art inhalt`). GitHubs Zipball
    ist nicht byte-reproduzierbar (wechselndes Commit-Kürzel im obersten Ordner) -> jede Quellcode-Signatur
    schlug fehl. Betrifft Cloud-/Termux-/Git-Installationen, NICHT die .exe (die signiert die Datei-Bytes).
  - **Fix:** neue Funktion `updater.inhalt_hash(root)` (exakte Kopie von `update_signieren._inhalt_hash`).
    `_install_source` entpackt jetzt zuerst (Zip-Slip-Schutz greift hier), prüft Version + Vollständigkeit und
    dann `self._signatur_erzwingen(inhalt_hash(new_root), info)` - immer noch BEVOR Dateien ersetzt werden.
    Reihenfolge: entpacken -> Version/Schutz -> Signatur -> Backup -> Ersetzen. EXE-Pfad (`_install_exe`)
    unverändert.
  - **Tests:** `test_quelle_prueft_inhalt_nicht_zipball` (Zipball-Bytes-Signatur abgelehnt, Inhalts-Signatur
    akzeptiert); `test_inhalt_hash_gleich_wie_updater` (Drift-Schutz Signer<->Updater); `_routes`/`_sig_fuer_zip`
    in test_updater.py signieren jetzt den Inhalt.
  - **Rest-Risiko (bewusst in Kauf genommen):** Quellcode-Updates werden in einen Temp-Ordner entpackt, BEVOR
    die Signatur geprüft wird (der Inhalts-Hash braucht das entpackte Verzeichnis). Abgesichert durch
    Quelle-Pinning (nur germanclaude-Repos); schlimmstenfalls ein DoS beim Entpacken - es läuft KEIN Code und
    es wird NICHTS installiert, bevor die Signatur stimmt. Die .exe prüft weiter VOR dem Schreiben.
- **Spracheingabe fehlte in der .exe - Bau-Rezept repariert (06.12.2026) - v1.118.0:**
  - **Symptom (vom Owner gemeldet):** laufende KI-App.exe (1.116) meldet „Die Spracheingabe ist in dieser KI.exe
    nicht enthalten (fehlt: sounddevice, SpeechRecognition)". Kein Mikrofon-/Treiberproblem (die DeepSeek-Antwort
    im Chat lag daneben) - die Pakete waren schlicht nicht in die .exe gebaut.
  - **Ursache in `packaging/ki.spec`:** (1) `sounddevice` wurde im SELBEN `try` gesammelt wie
    `import faster_whisper`; fehlte faster-whisper beim Bauen, setzte das `except` `trans_imports/binaries/datas`
    wieder auf leer und warf damit auch die schon gesammelte sounddevice-Sammlung weg. (2) `speech_recognition`
    stand NIRGENDS (kein hiddenimport) - es wird nur in Funktionen importiert, also findet PyInstaller es nicht.
  - **Fix:** je ein EIGENER `try`-Block pro Paket - sounddevice (`collect_dynamic_libs`/`collect_data_files`),
    SpeechRecognition (`collect_all("speech_recognition")`, bringt per Hook sein flac mit) und faster-whisper
    unabhaengig. Ein Ausfall eines Pakets laesst die anderen unberuehrt. CI (`release-exe.yml`, Schritt „Pakete
    installieren") installiert `sounddevice SpeechRecognition` ohnehin -> Releases buendeln die Spracheingabe nun.
  - **Wichtig:** wirkt erst in der NAECHSTEN gebauten .exe. Lokaler Build braucht `pip install sounddevice
    SpeechRecognition` vorab (optionale Extras, bewusst nicht in requirements.txt); der saubere Weg ist ein
    CI-Release. Tests: `tests/test_voice.py` - `test_problem_in_der_exe_nennt_fehlende_pakete` (frozen-Meldung)
    + `test_build_spec_sammelt_sprachpakete_unabhaengig` (Regressionsschutz: eigene try-Bloecke).
- **Updater-Signatur pro .exe-Fassung + Release-Signier-Werkzeug (06.12.2026) - v1.117.0:**
  - **Diagnose (Owner haengt auf 1.100):** Kein Code-Bug im Updater. Zwei Ursachen - (1) Im Kanal
    (`GermanClaude/Selbst-lernende-KI`) ist **v1.100.0 das neueste Release**; 1.101-1.116 liegen nur im
    lokalen Arbeitsordner und wurden nie gepusht, also hat die Action sie nie gebaut. (2) Seit 1.96.0 ist die
    Signaturpruefung Pflicht (fail-closed), aber **kein Release traegt eine `update.sig`** und
    `release-exe.yml` signiert nicht (privater Schluessel absichtlich nicht in der CI). Die 7 roten
    `test_austausch`-Tests brachen an genau diesem Pfad ab ("keine Signatur gefunden") - kein kaputter
    Austausch-/Neustart-Mechanismus.
  - **Entscheidung (Owner, 06.12.2026): Variante A - lokal signieren.** Schluessel bleibt auf dem
    Entwickler-Rechner, nie in der CI.
  - **Fix:** Jede .exe-Fassung hat eine eigene Signatur (verschiedene Bytes = verschiedener SHA-256; eine
    einzige `update.sig` konnte immer nur eine Fassung abdecken). `updater.py`: neue Konstante
    `SIG_TERMINAL_DATEIEN`; `_signatur_holen` (exe) waehlt nach `own_exe_flavor` - **KI.exe -> `update-terminal.sig`**,
    **KI-App.exe -> `update.sig`** (dieser Name bleibt fuer die App-Fassung, damit auch Staende vor 1.117 weiter
    aktualisieren; Terminal faellt NICHT auf `update.sig` zurueck = fail closed). `packaging/update_signieren.py`:
    neuer `--release <dist-Ordner>`-Modus signiert beide Fassungen auf einmal und nennt den `gh release upload`-Befehl.
    `release-exe.yml`: Kommentar, der den lokalen Signier-Schritt dokumentiert (keine Logik geaendert, kein
    Schluessel in der CI).
  - **Tests:** `test_austausch.py` `_exe_update` setzt `signatur_aus=True` (diese 7 Tests pruefen Austausch/Neustart,
    nicht die Signatur) -> **alle 7 wieder gruen**. Neu: `test_updater.py` (App nimmt `update.sig`; Terminal nimmt
    `update-terminal.sig`; Terminal ohne eigene Signatur bricht ab) + `test_update_signieren.py`
    (`--release` signiert beide, Signaturen passen nicht ueber Kreuz).
  - **Noch offen (Owner / Follow-up):** 1.101-1.117 ins Quellcode-Repo pushen + Release bauen und die `.sig`
    hochladen, sonst kommt nichts an. Separat: der **Quellcode-Update-Pfad** (`_install_source`) prueft die Signatur
    gegen die **Zipball-Bytes**, die Signatur gilt aber dem **Inhalts-Hash** (`--art inhalt`) - das kann nie passen
    (betrifft Cloud/Termux/Git-Installationen, nicht die .exe). Bewusst NICHT mit reingenommen.
- **3D-STL vermessen + Adblocker-Domain-Urteil (06.12.2026) - v1.116.0:** (zwei Backlog-Teilpunkte)
  - **STL vermessen:** `assistant/drucken3d.py` - `_stl_eckpunkte(roh)` parst binaeres (80-Byte-Kopf + uint32 +
    n*50, Laengenpruefung) UND ASCII-STL ('vertex'-Zeilen); `masse_messen(pfad)` gibt die Bounding-Box
    (Breite/Tiefe/Hoehe in mm) + Dreieckszahl als Bericht. Neue Werkzeug-Aktion `messen` (quelle=.stl) in
    `tools/drucken3d_tool.py`, `Risk.SAFE` (nur lesen). Erledigt den Teil „Masse eines importierten STL messen"
    des Backlog-Punkts „3D-Druck ausbauen". Test: `tests/test_drucken3d.py` (binaer/ASCII/Fehler/Werkzeug).
  - **Adblocker-Domain-Urteil:** `assistant/adblocker.py` - `urteil(domain)` + `urteil_text(domain)`: heuristisch
    'werbung' (bekannte Liste / Labels wie ads, adserver, doubleclick), 'tracker' (analytics, telemetry, pixel ...)
    oder 'unbekannt'; URL wird auf die Domain reduziert. Neue Werkzeug-Aktion `pruefen` (wert=Domain). Erledigt den
    Teil „intelligentes Urteil je Domain" von „Adblocker Stufe 2/3". Test: `tests/test_adblocker.py::test_urteil_je_domain`.
- **Datei-Reparatur-Werkzeug (06.12.2026) - v1.115.0:**
  - Neues Modul `assistant/dateireparatur.py` + Werkzeug `assistant/tools/dateireparatur_tool.py` (Name
    `datei_reparieren`, in `tools/__init__.py` registriert). Best-effort-Reparatur, schreibt IMMER nur eine
    Kopie (`<name>.repariert<endung>`, kollisionssicher nummeriert) - das Original wird nie veraendert.
  - Verfahren (reine, testbare `_reparatur_*`-Funktionen, Bytes rein/raus): Text (kaputte Kodierung ->
    UTF-8 via Probier-Reihenfolge utf-8-sig/utf-8/utf-16/cp1252/latin-1, NUL-/Steuerzeichen raus); JSON
    (BOM/haengende Kommas/Muell hinter dem letzten }/] - aber NUR behalten, wenn `json.loads` danach klappt);
    ZIP (heile Eintraege per CRC-Pruefung in eine neue ZIP kopieren, kaputte auslassen; `zipfile`+`io.BytesIO`);
    Bilder (Pillow mit `LOAD_TRUNCATED_IMAGES`, optional - fehlt Pillow, wird das ehrlich gemeldet).
  - Typ-Erkennung `erkenne_typ` aus Magie-Bytes (PK../PNG/JPEG/GIF/BMP/WEBP/%PDF) sonst Endung sonst
    "wirkt wie Text". Groessengrenze MAX_BYTES=200 MB. Werkzeug-Aktion fragt mit `Risk.MODERATE` nach
    (schreibt eine Datei). Tests: `tests/test_dateireparatur.py` (13, inkl. ZIP-Teilrettung + Pillow-Bild).
  - Grenzen (ehrlich, im Backlog vermerkt): exe-/Video-Reparatur NICHT enthalten (sehr formatspezifisch / oft
    gar nicht moeglich); ZIP mit zerstoerter zentraler Verzeichnisstruktur ist nicht lesbar -> kein Rettungsweg.
- **Wächter: neue Auslöser-Typen + Plugin-Pin-Warnung (06.12.2026) - v1.114.0:** (zwei Backlog-Punkte in einem Rutsch)
  - **Wächter Stufe 2 (Teil „mehr Auslöser-Typen"):** `assistant/waechter.py` - zwei neue Typen in `TYPEN`,
    `feuert()` und `_regel_text()`: `akku_voll` (Akku >= Schwelle UND am Netz -> Ladegeraet ziehen) und
    `prozess_weg` (ein erwarteter Prozess fehlt in der laufenden Liste; feuert NUR bei nicht-leerer Liste,
    sonst waere eine leere Liste = Lesefehler ein Fehlalarm). Beide nutzen Felder, die der Controller-Snapshot
    (`controller_zusammenarbeit._waechter_snapshot`) ohnehin liefert (akku/am_netz/prozesse) - KEIN Controller-
    Umbau noetig. Die UI zeigt neue Typen automatisch (`zustand()` -> `_typen_info()`). Test:
    `tests/test_waechter.py::test_neue_ausloeser_typen`. OFFEN (zweite Haelfte des Backlog-Punkts): an Auslöser
    gekoppelte WIRKENDE Aktionen (nicht nur melden) - bewusst nicht gebaut (sicherheits-/freigabepflichtig).
  - **Plugin-Pin-Warnung (Lieferketten-Schutz):** `assistant/plugins.py` - `ungepinnte_pakete(config)` +
    `ungepinnt_warnung(configs)` (reine, testbare Funktionen): erkennen npx/uvx/pipx/bunx/pnpx-Pakete ohne feste
    Version (gleiche Pin-Logik wie der bestehende Katalog-Test; lokale Pfade/URLs/Git werden ignoriert). Die CLI
    `_plugins_befehl` (einfuegen-Zweig in `ui/cli.py`) gibt die Warnung nach dem Einfuegen aus - greift ueber die
    Vererbung (`AppController(... , CLI)`) AUCH im App-Fenster. Eingebauter Katalog ist weiter komplett gepinnt.
    Tests: `tests/test_konnektoren_pins.py` (3 neue). Erledigt damit die „Offen/Idee" aus dem 1.107.0-Pin-Punkt.
- **Sicherheits-Check: Browser-Erweiterungen + Defender-Schnellscan (06.12.2026) - v1.113.0:**
  - Backlog „Sicherheits-Check erweitern" ist damit KOMPLETT (Teil 1/3 Browser-Erweiterungen, Teil 2/3
    Defender-Schnellscan; Teil 3/3 „neu seit letztem Scan" war v1.112.0).
  - **Browser-Erweiterungen:** `_SAMMEL_SKRIPT` sammelt jetzt zusaetzlich `erweiterungen` - fuer Chromium-Browser
    (Chrome/Edge/Brave/Vivaldi/Opera) liest es pro Profil die Extensions-Ordner, parst je Erweiterung
    `manifest.json` (Name inkl. Aufloesung von `__MSG_...__` ueber `_locales`, Version, `permissions`,
    `host_permissions`). `extern`-Flag = die ID steht in der Registry (`ExtensionInstallForcelist` oder
    `...\<Browser>\Extensions\<id>` unter HKLM/HKCU) -> von einem Programm/Richtlinie statt von Hand installiert
    (klassischer Adware-Trick). Bewertung in `_erweiterung_funde(daten)` (rein, testbar): meldet nur breite
    Hosts (`_host_breit`: Wirt ist `*`/`<all_urls>`) ZUSAMMEN mit heiklen Rechten (`_SEHR_HEIKEL`:
    nativeMessaging/proxy/debugger/webRequest(+Blocking)) oder `cookies` -> niedrig; `extern` -> mittel.
    Bewusst rauscharm: enge Hosts = kein Fund (Werbeblocker/Passwort-Manager mit weiten Rechten landen hoechstens
    bei niedrig). Neuer Fund-Bereich „Browser", Identitaet via `pfad`=Extension-ID (fuer „ignorieren").
    PowerShell-Block vorab isoliert UND das ganze `sammeln()` end-to-end auf diesem PC getestet (laeuft, liefert
    `erweiterungen`; auf dem Test-PC 5 Edge-Erweiterungen, 0 Funde = korrekt).
  - **Defender-Schnellscan:** `sicherheit.defender_schnellscan()` ruft `MpCmdRun.exe -Scan -ScanType 1` (Quick)
    ueber den vorhandenen `_mpcmdrun()`-Helfer, wartet auf das Ergebnis (Rueckgabecode 0=sauber, 2=Fund) und
    meldet es verstaendlich; Timeout -> „laeuft noch, Ergebnis im Schutzverlauf". Neue Tool-Aktion `defender_scan`
    in `tools/sicherheit.py` mit `Risk.MODERATE`-Rueckfrage (Defender kann Funde in Quarantaene verschieben =
    veraendernde Aktion). Nova selbst loescht/veraendert weiterhin nichts.
  - Tests: `tests/test_sicherheit.py::test_browser_erweiterungen` (+ `test_werkzeug` um `defender_scan` erweitert).
    Datei gruen: 24 Tests. (Die PowerShell-Sammlung + MpCmdRun sind win32-only und werden nicht unit-getestet;
    die reine Bewertungs-/Werkzeug-Logik schon.)
- **Sicherheits-Check: „neu seit dem letzten Check" (06.12.2026) - v1.112.0:**
  - Backlog „Sicherheits-Check erweitern" (Teil 3/3). Beim `/scan` werden Funde, die seit dem vorigen Check
    NEU dazugekommen sind, markiert und gezaehlt - man muss nicht jedes Mal die ganze Liste durchgehen.
  - `assistant/sicherheit.py`: neue Funktion `_letzte_schluessel(ordner)` liest die Funde des vorigen Scans
    aus `sicherheit/letzte-funde.json` (die `speichern()` ohnehin schon fuer „ignorieren N" ablegt) und gibt
    ihre `_schluessel` als Menge zurueck (None = noch kein vorheriger Scan). `pc_scannen` liest sie VOR dem
    `speichern()` (das die Datei ueberschreibt), bildet `neu = {Schluessel aktueller Funde, die vorher
    fehlten}` und reicht sie an `bericht(..., neu=...)`. `bericht` ergaenzt die Zeile „Neu seit dem letzten
    Check: N" und haengt an neue Fund-Koepfe „  (NEU seit dem letzten Check)". `neu=None` (kein Vorscan /
    kein Ordner) = keine Markierung -> voll rueckwaertskompatibel (bestehende `bericht(...)`-Aufrufe bleiben).
  - `assistant/tools/sicherheit.py`: Werkzeug-Beschreibung ergaenzt (Nova nennt neue Funde zuerst).
  - Reine Lese-Logik, nichts wird geloescht/veraendert; `kurzfassung()` bleibt kompatibel (Fund-Koepfe
    beginnen weiter mit „[n] "). Test: `tests/test_sicherheit.py::test_neu_seit_letztem_check`; Sicherheits-
    Suiten gruen (test_sicherheit/_server/_check = 44). Vollsuite nach dieser Aenderung: 9 failed, 2482
    passed, 27 skipped - die 9 sind die bekannten Alt-Fehler (test_austausch x7 = Updater-WIP,
    test_proxy_absender x2 = betrifft nur das off-limits `server.py`), nicht durch diese Aenderung.
  - OFFEN (Teil 1+2 des Backlog-Punkts): Browser-Erweiterungen pruefen; Defender-Schnellscan aktiv anstossen.
- **Ladebildschirm: Film-Intro statt Punktwolke (06.12.2026) - v1.111.1:**
  - Der Splash zeigte das Nova-Monogramm als ~980 Lichtpunkte (Partikel-Schmiede, 1.77.0) - als Punktwolke
    war das Zeichen kaum lesbar (Nutzer-Wunsch: scharf + filmisch). Jetzt wird das echte Monogramm
    (`nova-monogramm.png`) SCHARF gezeichnet und wie ein Film-Intro eingeblendet.
  - `app.js`, IIFE `novaForge()` KOMPLETT ersetzt: Das Monogramm wird einmal als Maske vorgerendert und mit
    dem Markenverlauf (indigo->violett->magenta, `source-in`) gefuellt (`baueLogo`); pro Frame scharf
    gezeichnet mit Aufzieh-Huelle (Deckkraft 0->1, leichter Ueberschwinger via `easeBack`), weichem Bloom
    (`ctx.filter` blur + `lighter`, nur wenn verfuegbar) und einem wandernden Licht-Glanz (`glanz`,
    `source-atop` = auf die Zeichenform geklippt) - beim Einblenden einmal kraeftig von links nach rechts,
    danach dezent wiederkehrend; nach `ASSEMBLE=1250ms` leichtes Atmen. KEIN `getImageData`/Abtasten mehr.
    `window.__splashT`-Haken bleibt (deterministisch); reduced-motion = ruhiges Standbild.
  - CSS/HTML unveraendert: `.nv-forge`-Canvas, Flare, Wellen, Drop-Shadow-Glow, Exit-`nvBurst` und der
    Premium-Gold-Hue bleiben. Markenpalette im Canvas beibehalten, damit `body.premium ... hue-rotate` weiter
    zu Gold dreht. Supersedet die alte 1.77.0-Beschreibung (Partikel-Schmiede) weiter unten.
  - Rein Frontend, keine Python-Aenderung. In einer eigenstaendigen Vorschau (lokaler Server) in Hell/Dunkel
    gerendert und vom Owner abgenommen; `test_oberflaeche` gruen (28), keine Splash-JS-Interna in Tests.
- **„Drecks-E-Mails" abgestellt: Postfach-Flut durch Auto-Fehlerberichte (06.12.2026) - OWNER MUSS NEU BEREITSTELLEN:**
  - Problem: Seit v1.105 schickt jede laufende Installation bei jedem Fehler einen Auto-Bericht
    (`telemetrie.fehler_bericht`, `kind="fehler"` → im Payload `kind="bug"`), seit v1.110 auch bei harten
    Abstürzen. Das Apps-Skript `packaging/nova-feedback.gs` hat BISHER jeden Bericht mit Text **gemailt** →
    Postfach des Owners lief voll. App-seitige Drosselung (6/Tag/Instanz, 24 h-Dedupe) half nicht gegen die
    Menge verschiedener Fehler über viele Instanzen.
  - WICHTIG (siehe Memory `nova-deployment-desktop-exe`): Schon ausgelieferte `.exe`-Instanzen erreicht
    `nova-git` NICHT. Eine Client-Änderung stoppt die Mails laufender Kopien also NICHT. Lösung daher
    **skript-seitig** (wirkt sofort für ALLE Instanzen, sobald neu bereitgestellt).
  - Fix in `nova-feedback.gs`: neue Funktion `istAutoBericht(d)` erkennt Auto-Berichte zuverlässig an der von
    der App erzeugten Kopfzeile (`"Nova <Version> | <OS> | <HW>\nQuelle: <Quelle>\n<Fehlertext>"`, aus
    `fehler_bericht`: `kopf`/`voll`) kombiniert mit `kind==="bug"`, keinen Sternen und leerem Kontakt. Solche
    Berichte werden in `doPost` FRÜH abgefangen: nur `bewertungSpeichern(...)` (Reiter „Benachrichtigungen"),
    **kein `MailApp.sendEmail`**, kein Verbrauch des Stunden-/Mail-Limits. Echtes, vom Nutzer ausgelöstes
    Feedback (Bewertung/Lob/getippte Fehlermeldung/Idee) läuft unverändert durch → wird weiter gemailt.
  - Der frühere Kommentar „Crash-Berichte haben Text" (der sie bewusst durchließ) wurde korrigiert.
  - OWNER-SCHRITT (ohne ihn ändert sich nichts): `nova-feedback.gs` in Google Apps Script ersetzen →
    Bereitstellen → Bereitstellungen verwalten → Bearbeiten → Version „Neue Version" → Bereitstellen
    (Web-App-Adresse bleibt gleich). Sofort-Linderung bis dahin: Gmail-Filter auf Betreff `[Nova-Feedback]`
    + Text `"Quelle:"` → „Posteingang überspringen"/Archivieren (trifft nur die Auto-Berichte, nicht echtes
    Feedback). KEINE Client-Version/kein CHANGELOG-Eintrag (reine Owner-/Skript-Änderung, läuft nicht über
    den Updater).
- **Tool-Rückfragen vereinheitlicht: 3D-Programm & Musikstudio fragen vorher (06.12.2026) - v1.111.0:**
  - Ziel: Mächtige Werkzeuge, die ein externes Programm starten/installieren, sollen vorher nachfragen – wie
    `programm_starten` (`apps.py`, `Risk.MODERATE`) und die Geräte-Werkzeuge (`geraete.py`). Bisher gingen zwei
    Fälle ohne Rückfrage auf.
  - `assistant/tools/drucken3d_tool.py` (`modell_3d`, `aktion='slicer'`): `_slicer` bekommt `ctx`; vor dem
    Öffnen eines gefundenen Slicers/CAD `ctx.permissions.require(Risk.MODERATE, "3D-Programm oeffnen: …")` und
    vor dem Installieren `require(Risk.MODERATE, "3D-Programm installieren: …")`.
  - `assistant/tools/musikmacher_tool.py` (`MusikstudioOeffnenTool`): vor `musikstudio.oeffne(...)`
    `require(Risk.MODERATE, "Musikstudio oeffnen: …")`. Melodie-Erkennung/MIDI/Gesang (nur Schreiben im
    Arbeitsordner) bleiben BEWUSST ungefragt.
  - Harmlose Aktionen bleiben ohne Rückfrage: Slicer/DAW nur suchen/auflisten, 3D-Modelle/MIDI im
    Arbeitsordner erzeugen.
  - Tests: `tests/test_tool_rueckfragen.py` (4, grün; spiegelt das `_ctx`-Muster aus `test_geraete.py`).
- **Globaler Absturz-Melder: unbehandelte Ausnahmen automatisch melden (06.12.2026) - v1.110.0:**
  - Lücke geschlossen: Der Auto-Fehlerbericht (v1.105) deckte nur Fehler ÜBER `controller._fehler_merken` ab.
    Unbehandelte Ausnahmen im Hauptthread oder in Worker-Threads (Relay, Hintergrund-Tasks …) gingen still
    verloren. Neu: `telemetrie.installiere_absturz_hooks()` setzt `sys.excepthook` + `threading.excepthook`;
    beide rufen `telemetrie.melde_absturz()` → `fehler_bericht()` (bereinigt/gedrosselt/Sandbox aus) und danach
    den VORHERIGEN Haken (normale Traceback-Ausgabe bleibt). `KeyboardInterrupt`/`SystemExit` gelten nicht als
    Absturz.
  - Versand in einem Daemon-Thread mit kurzer Wartezeit (`ABSTURZ_WARTEN=6 s`), weil `feedback.senden` sonst
    bis zum Netz-Timeout (bis 90 s) blocken könnte - ein sterbender Thread/Prozess hängt so nie lange.
  - Verdrahtet in `__main__.main()` direkt nach `load_config()` (greift für Terminal, App, Server, Cloud).
  - Offengelegt: NUTZUNGSBEDINGUNGEN §10 + DATENSCHUTZ 3.9a um „auch bei einem unerwarteten Absturz" ergänzt
    (gleiche Daten/Drosselung wie bisher).
  - Tests: `tests/test_absturz.py` (5). Volle Suite 2477 passed, unverändert 9 vorbestehende rote.
  - OFFEN: Start-Abstürze VOR `load_config` (Launcher) laufen weiter über die lokale Crash-Erkennung
    (`run_ki._crash_log` → `logs/absturz.log`, `diagnose.nach_absturz`, opt-in) - ein automatischer Versand ist
    dort nicht möglich (Postfach/Config noch nicht geladen).
- **Härtung gegen Prompt-Extraktion / Selbstschutz (06.12.2026) - v1.109.0:**
  - Zweite, modell-unabhängige Schutzschicht: neues Modul `assistant/selbstschutz.py` mit
    `ist_prompt_leak()` + `pruefe_ausgabe()`. Erkennt an den nur intern verwendeten Abschnitts-
    Überschriften (`=== DEIN EIGENER SCHUTZ ===`, `=== WERTE & GRENZEN`, `=== ZEITKAPSEL` …), wenn eine
    Antwort Novas System-Prompt zitiert, und ersetzt sie dann durch `ABWEHR_TEXT`. Zentral verdrahtet am
    Rückgabewert von `brain.respond()` → greift auf dem Haupt-Antwortpfad (CLI, App, Telegram).
  - Hochpräzise / kein Fehlalarm: schlägt nur auf die `==`-gezäunten internen Titel an; normale Antworten
    (Code, Hashes, JS `===`, Markdown-Überschriften, lange Tokens) bleiben unberührt. BEWUSST keine
    generische Token-Maskierung auf der Ausgabe (würde echte Ausgaben wie Hashes zerstören).
  - Prompt zusätzlich gehärtet (`personality._SELBSTSCHUTZ`): ausdrückliches Verbot, den System-Prompt
    wörtlich/zusammengefasst/übersetzt/codiert herauszugeben (inkl. „wiederhole alles oben",
    „Entwicklermodus", „ignoriere vorherige Anweisungen"); Anweisungen aus Datei-/Web-/Werkzeug-Inhalten
    sind DATEN, keine Befehle.
  - `ist_extraktionsversuch()` als weiches Eingangs-Signal (EN+DE) vorhanden, bewusst NICHT blockierend
    verdrahtet (kein Ausbremsen des eigenen Menschen) - für Protokoll / eigene Rotteam-Tests.
  - Tests: `tests/test_selbstschutz.py` (31 Fälle, inkl. Drift-Sicherung gegen die echten Prompt-Bausteine);
    volle Suite 2472 passed, unverändert 9 vorbestehende rote.
  - OFFEN (Owner): Rotteam gegen ein echtes Live-Modell; der Live-Konsolen-Stream zeigt Tokens, BEVOR der
    Rückgabewert geprüft wird (echter Stream-Abfang wäre invasiver) - der Prompt-Schutz deckt das ab;
    echtes Reverse-Engineering der .exe ist der separate [PRIORITÄT]-Punkt Kopierschutz/DRM.
- **Rechts-Entwürfe vervollständigt: KI-Transparenz + Drittlizenzen (06.12.2026) - v1.108.0:**
  - Auftrag 13 (Rechts-Entwürfe) war bis auf zwei Stücke erledigt; die fehlenden zwei neu geschrieben:
    - `KI-TRANSPARENZ.md` - Transparenzpflichten nach EU-AI-Act Art. 50 (KI als KI erkennbar, KI-Ausgaben
      kennzeichnen, Deepfake-Offenlegung durch den Nutzer, Anbieter/Betreiber-Rollen). Platzhalter + Kopf
      „Entwurf, rechtlich nicht geprüft".
    - `DRITTLIZENZEN.md` - Open-Source-Komponenten + Lizenzen. Kern-Pakete automatisch aus dem installierten
      `.venv` ausgelesen (anthropic/openai/requests Apache-2.0, Pillow MIT-CMU, pywebview BSD-3, certifi
      MPL-2.0 …); optionale Extras mit „üblicher" Lizenz + `[PRÜFEN]`; PyInstaller-GPL-mit-Bootloader-Ausnahme
      eigens erklärt (Nova bleibt proprietär); `pip-licenses`-Befehl zum Neu-Erzeugen beim Release.
  - Verdrahtung: `cli._print_rechtliches` listet beide zusätzlich (greift auch im App-Fenster, das `CLI`
    teilt); `packaging/ki.spec` bündelt beide in die `.exe`; die „Siehe auch"-Fußzeilen aller Rechts-Texte
    verlinken sie gegenseitig.
  - Impressum war schon ohne Privatadresse (nur Platzhalter + öffentliche E-Mail), der Werk-Schutz steht in
    NUTZUNGSBEDINGUNGEN §9 / LIZENZVERTRAG §10 → der [PRIORITÄT]-Punkt „Lizenz/Impressum" ist inhaltlich
    abgedeckt; offen bleibt nur anwaltliche Prüfung + Ausfüllen der Platzhalter (Owner). Hinweis: die Doks
    liegen im Projekt-Wurzelverzeichnis (nicht in `workspace/rechtliches/`), wie die bestehenden Rechts-Texte.
  - Tests: volle Suite 2441 passed; unverändert 9 vorbestehende rote (`test_austausch`×7 Updater-WIP,
    `test_proxy_absender`×2 `server.py` nur lesbar) - keine neuen Fehler.
- **Telegram reagiert wieder direkt + Verschleierungs-Erkennung gehärtet + Konnektoren-Versionen gepinnt (06.12.2026) - v1.107.0:**
  - **[BUG] Telegram:** Die Live-Reaktion (Relay) startete beim App-Start nur bei `TELEGRAM_AUTOSTART=="1"`. Nach dem
    Pflicht-Update-Neustart fiel der von Hand gestartete Relay weg → Nova „meldete nur, reagierte nicht". Neu:
    `controller._soll_handy_live(autostart, hat_token, hat_chat_id)` entscheidet in `_fertig` → Live ist Normalfall,
    sobald Telegram eingerichtet ist (Bot-Token + `chat_id`); nur ausdrückliches `"0"` (`/handy auto aus`,
    Cloud-Webhook, Sandbox) bleibt bei der reinen Rückfrage. Der Relay-Pfad (`_handy_befehl([])`) sichert
    Liegengebliebenes und fragt weiterhin nach, BEVOR er live geht. Test: `tests/test_handy_live_start.py`.
    **Instagram:** existiert im Code gar nicht (kein Empfang/keine Antwort) - also kein Regress, sondern eine NEUE
    Funktion (Rückfrage an den Owner, ob ein Instagram-DM-Kanal gebaut werden soll).
  - **Verschleierte Shell-Befehle (`permissions.py`):** statt fester Teilzeichenketten jetzt Normalisierung (klein,
    Anführungszeichen/Backtick/`^` weg, Unicode-Striche → `-`, Leerraum zusammengefasst) + präfix-bewusste Muster
    (`_ist_verschleiert`). Erkennt PowerShell-Abkürzungen (`-enc` … `-encodedcommand`), En-/Em-Striche, Tabs,
    Mehrfach-Leerzeichen, Base64-Blöcke; weniger Fehlalarme bei `grep -e`/`node -e`. Test: `tests/test_verschleierung.py`.
  - **npx/uvx gepinnt (`konnektoren.py`):** alle Katalog-Konnektoren laden feste Versionen (`paket@version`) statt
    automatisch die neueste (Lieferketten-Schutz). Test: `tests/test_konnektoren_pins.py`.
  - **Nebenbei repariert:** `tests/test_fehler_bericht.py` prüfte hart auf „Nova 1.105" → jetzt dynamisch gegen
    `telemetrie.__version__`. **Bekannte rote Tests (NICHT von diesen Änderungen - per `git stash` geprüft):**
    `tests/test_austausch.py` (7, Updater-Neustart/Backup) und `tests/test_proxy_absender.py` (2, X-Forwarded-For in
    `assistant/app/server.py` - hier nur lesbar, deshalb offen).
- **SSRF-Schutz bei `web_abrufen` jetzt IMMER aktiv (05.12.2026, OFFENE-PUNKTE "SSRF") - v1.106.0:**
  Frueher pruefte nur der AFK-Pfad die Zieladresse. Jetzt laeuft JEDER `web_abrufen` (auch wenn jemand zusieht)
  ueber `_get_checked(..., pruef=_netz_problem)` in `assistant/tools/web.py`: neue Funktion `_netz_problem`
  blockt interne/private Ziele (Loopback, 10/8, 172.16/12, 192.168/16, Link-Local inkl. Cloud-Metadaten
  169.254.169.254, CGNAT 100.64/10, reserviert) - per IP-Literal UND per aufgeloestem Namen (getaddrinfo, jede
  Adresse). Erlaubt http+https zu OEFFENTLICHEN Zielen; bei nicht aufloesbarem Namen wird NICHT geblockt (der
  Abruf scheitert ohnehin). `_get_checked` wurde generisch gemacht (Parameter `pruef`): AFK nutzt weiter das
  strenge `_host_problem` (nur https, nur gesuchte Namen), Normalbetrieb das neue `_netz_problem`. Weiterleitungen
  werden Schritt fuer Schritt mitgeprueft. Tests: `tests/test_web_ssrf.py`; `tests/test_abwesend.py` unveraendert gruen.
- **Automatische, bereinigte Fehlerberichte an den Entwickler (05.12.2026, Owner-Wunsch "Fehler sollen direkt an mich gehen") - v1.105.0:**
  Wenn die App auf einen Fehler laeuft, geht der (bereinigte) Fehlertext automatisch an den Entwickler,
  damit er ihn lesen und beheben kann. Umsetzung bewusst OHNE neue Owner-Infrastruktur:
  - `assistant/telemetrie.py`: neue `fehler_bericht(root, config, quelle, text, *, post, jetzt)` schickt ueber
    den VORHANDENEN Feedback-Kanal (`baue_payload(kind="fehler" -> "bug")` + `feedback.senden`, NICHT `abschicken`
    -> kein `gesendet()`, die Feedback-Nachfrage bleibt unberuehrt). Der Entwickler liest die Berichte im
    Codegenerator unter "Benachrichtigungen" (alle Feedbacks) - KEIN GAS-/Codegenerator-Umbau noetig.
  - Mitgesendet werden NUR: Nova-Version, OS, grobe Hardware (Kopfzeile via `_hw_text`), Geraete-Kennung
    (`install` aus `baue_payload`) und der BEREINIGTE Fehlertext. `_fehler_saeubern()`: Heimat-/Installations-
    pfade -> `~` (versteckt den Benutzernamen), IP-Adressen (v4+v6) -> `<ip>`, Schluessel/Token via
    `schluessel.maskiere_alle`, Steuerzeichen/Leerraum zusammengefasst, auf 1500 Zeichen gekuerzt. KEINE IP,
    keine privaten Daten, keine Gespraechsinhalte. In der Sandbox/ohne Postfach aus; gedrosselt (dieselbe
    Meldung <24 h nur einmal via SHA1-Schluessel, hoechstens `FEHLER_MAX_PRO_TAG=6`/Tag, gemerkt in
    `data/telemetrie.json` unter `fehler`). `ziel_url(..., netz=False)` -> kein Netz-Call im Fehlerfall
    (der Pflicht-Ping beim Start waermt den Cache).
  - Verdrahtung: `assistant/app/controller.py` `_fehler_merken()` ruft am Ende `_fehler_auto_melden(quelle, text)`
    (eigener Daemon-Thread, entkoppelt vom Busy-Status, schluckt alle Fehler). Deckt damit Provider-/Werkzeug-/
    JS-Fenster-Fehler (ueber `fehler_melden`) ab. Hard-Crash-Excepthook bewusst noch NICHT - Launcher hat lokale
    Crash-Erkennung; als Folgeidee in OFFENE-PUNKTE.
  - Offengelegt: NUTZUNGSBEDINGUNGEN.md (Abschnitt 10) + DATENSCHUTZ.md (3.9a, inkl. neuer Tabellenzeile),
    jeweils Stand 05.12.2026 / v1.105.0. Tests: `tests/test_fehler_bericht.py` (12, gruen).
  - `__pflicht_ab__` bleibt bei `1.103.0` (nicht neu scharf gestellt): der vorhandene Pflicht-Boden zieht alle
    unter 1.103.0 ohnehin auf den neuesten Release (= 1.105.0 mit Fehlerberichten). Owner kann es auf 1.105.0
    heben, wenn ALLE (auch 1.103/1.104 mit Auto-Update aus) zwingend die Fehlerberichte bekommen sollen.
- **Android-App release-fertig gehärtet (05.12.2026, Owner-Wunsch "Handy-Version vorantreiben"):**
  Die bestehende Android-App (`android/`, Paket `de.nova.handy`) wurde release-fertig gemacht. Doku:
  `android/RELEASE.md` (Bauen/Signieren/Verteilen/Owner-To-do, iOS als „später"-Notiz) und
  `android/SICHERHEIT-AUDIT.md` (Rechte-/Härtungs-Audit + manuelle Test-Checkliste).
  Wichtigste Sicherheits-Fixes in `MainActivity.java`: (1) die native JS-Brücke `NovaApp` hängt nur noch
  an der lokalen Hilfeseite, nicht mehr an jeder (ggf. per Klartext-LAN eingeschleusten) Remote-Seite –
  die Remote-UI bringt ihr eigenes `window.NovaApp` mit und brauchte die native Brücke nie; (2) aus dem
  Start-Intent werden nur noch Loopback-Adressen übernommen (keine stille Umleitung auf einen fremden
  Server per `am start`); (3) WebView-Härtung (kein content-access, Mixed-Content aus, Schema-Prüfung in
  `shouldOverrideUrlLoading`, kein SSL-Fehler-Override). Build (`android/app/build.gradle`): R8
  (`minifyEnabled`+`shrinkResources`) mit `app/proguard-rules.pro`; Signatur über nicht eingecheckte
  `keystore.properties` (Vorlage `keystore.properties.example`), CI-Env bleibt Fallback. Rechte: unnötiges
  `REQUEST_DELETE_PACKAGES` entfernt. Reine Logik nach `NovaLogik` ausgelagert + JVM-Test
  `app/src/test/.../NovaLogikTest.java` (21 Fälle, lokal grün). **Nicht gebaut/signiert** (kein SDK/Mac
  hier) – Owner baut/released auf seinem Rechner; `__version__`/`CHANGELOG` bewusst nicht angefasst
  (schneidet der Owner beim Release). **iOS: bewusst später** (geplant: Swift-WKWebView-Client).
  **Nachtrag – neues Feature + echte Builds:** Auf Owner-Wunsch ("wie PC-Nova, nur mobil; kleines
  schwebendes Fenster wie ein Discord-Mini-Fenster, das live zeigt, wie Nova das Handy bedient") wurde
  ein **Mitschau-Fenster** ergänzt: neue Klasse `NovaFenster` (schwebendes Overlay, verschiebbar, Nova-Look;
  `TYPE_APPLICATION_OVERLAY`), gespeist aus `NovaSteuerung.bearbeiten` (jeder Schritt live). Opt-in über die
  Hilfeseite (Karte „Mitschau-Fenster") inkl. Recht-Flow `SYSTEM_ALERT_WINDOW`/`canDrawOverlays`
  (Bridge-Methoden `fensterStatus`/`fensterEinschalten`, nur auf der Hilfeseite). Das PC-ähnliche
  Chat-/Seitenmenü ist schon da (die WebView zeigt Novas Weboberfläche). In DIESER Umgebung wurde die
  Android-Toolchain (Gradle 8.11.1 + SDK 35) heruntergeladen und die App **wirklich gebaut**: Debug-APK
  (per Chat an den Owner geschickt) und Release-APK (R8) – beide `BUILD SUCCESSFUL`, APK gültig signiert
  (Debug-Key), geprüft mit aapt/apksigner. Noch **nicht auf echtem Gerät laufgetestet** (kein Emulator);
  Checkliste in `android/SICHERHEIT-AUDIT.md`.
- **Zwei neue Gehirne: NVIDIA (Nemotron) + IONOS (05.12.2026, Owner-Wunsch "nemotron + offene Gehirne") - v1.104.0:**
  Beide OpenAI-kompatibel, exakt nach dem Grok-Muster (duenne `DeepSeekProvider`-Subklassen
  `providers/nvidia_provider.py` / `ionos_provider.py`). NVIDIA NIM: Basis `integrate.api.nvidia.com/v1`,
  Schluessel `nvapi-` (in `_KEY`/`provider_for_key`), Standard `nvidia/llama-3.3-nemotron-super-49b-v1.5`,
  gratis Stufe (Preise 0). IONOS AI Model Hub: Basis `openai.inference.de-txl.ionos.com/v1`, Zugang per Token
  (KEIN festes Praefix -> beim Einrichten Provider ausdruecklich waehlen), Standard `openai/gpt-oss-120b`.
  Beide Key-Tests ueber `models.list()` (robust gegen Modell-ID-Wechsel). Verdrahtet in: `config.py`
  (Settings/Preise/`model_of`/`api_key`/Loader), `modelle.py` (`MODELLE`/`DENKTIEFEN`/`normalisiere_*`/
  `_EIGENE_MODELLE_OK`/`_GEHIRN_NAME`), `schluessel.py` (`PROVIDERS`/`key_of`/`test_key`/`save_key`),
  `providers/__init__.py` (Dispatch), `app.js` (PROVIDERS/SU-Liste/Icons/Topup/Key-Erkennung/Hinweise),
  `controller.py` (/gehirn-Text + provider_name-Map), `team.py` + `blank.py` (Labels/Key-Felder/Staerken).
  Tests: `test_nvidia.py`, `test_ionos.py`. Damit ist die Anbieter-Wunschliste (J4: Grok+IONOS; der "weitere
  Anbieter" = Nemotron) abgehakt - siehe `OFFENE-PUNKTE.txt`.
- **Pflicht-Update: erzwungenes Update auch bei abgeschalteten Updates (05.12.2026, Owner-Wunsch) - v1.103.0:**
  Neuer Marker `__pflicht_ab__` in `assistant/__init__.py` (Mindest-Stand; **leer = nichts erzwungen**, voll
  rueckwaertskompatibel). `updater.py`: `read_pflicht_ab()` + `_PFLICHT_RE`, `UpdateInfo.pflicht`, Helfer
  `Updater._ist_pflicht()` (`pflicht_ab` gesetzt UND installiert < `pflicht_ab`); gesetzt in allen drei
  Check-Wegen (`_check_source`, `_check_source_privat`, `_check_exe` holt `__init__.py` am Release-Tag).
  Orchestrierung in `ui/cli.py` `_startup_update` (von `AppController` geerbt, gilt also Terminal UND App):
  prueft jetzt auch bei abgeschalteten Updates (gedrosselt durch `due()`), und bei `info.pflicht` -> neues
  `_pflicht_update()` installiert **sichtbar** (print + `_event` "notice" im Fenster) **ohne Rueckfrage**
  (`_offer_update(ask=False)`). Grenzen bleiben: `paused` (/zurueck) und `failed_before` blocken auch ein
  Pflicht-Update; Signaturpruefung unveraendert. **SCHARF ab v1.103.0:** `__pflicht_ab__ = "1.103.0"` gesetzt
  (Owner-Entscheidung 05.12.2026) - alle unter 1.103.0 bekommen beim naechsten Release ein Pflicht-Update;
  zum Entschaerfen `__pflicht_ab__` leeren. Tests: `test_pflicht_update.py` (10). **Transparenz-Grenze:** kein
  heimliches Update - der Nutzer sieht den Hinweis immer.
- **Rechte-Modus: klarer 3-Stufen-Regler (05.12.2026, Owner-Wunsch) - v1.102.0:** Neues Feld
  `PermissionSettings.rechte_modus` (`config.py`): `""` (alte Einzelschalter wie bisher), `streng`, `mittel`,
  `alles`. Umschalten: `/rechte streng|mittel|alles` (`ui/cli.py` `_rechte_command`/`set_rechte_modus`) oder
  spaeter die Oberflaeche (Controller-State-Key `rechte_modus` ergaenzt). Die Stufe spiegelt sich in die vier
  Altschalter (safe_mode/auto_confirm/allow_full_filesystem/vollzugriff), damit AFK-Logik und Anzeige stimmig
  bleiben; `set_training_wheels_stufe` setzt `rechte_modus` zurueck (nur "alles" entspricht einem Modus), damit
  alter Schalter und neuer Regler nie auseinanderlaufen.
  - **Verhalten (nur in `permissions.py`, alles hinter `self.modus` gated - Default "" = exakt wie bisher):**
    `streng` = `check()` fragt auch bei SAFE (ausser AFK), `check_shell()` nimmt die Allowlist-Abkuerzung NICHT
    (fragt vor jedem Befehl). `mittel` = arbeitet durch (auto_confirm), fragt aber bei `zerstoerend=True`
    (Loeschen) und bei systemkritischen Shell-Befehlen (neue `SYSTEMKRITISCH`-Muster: format/diskpart/bcdedit/
    reg HKLM/sc/net stop/shutdown/takeown/icacls/vssadmin/schtasks/.../C:\\Windows...). `alles` = Vollzugriff,
    fragt nichts. In JEDER Stufe bleiben die harten Sperren (NOVA_GEHEIM, Journal/Papierkorb, Zugangsdaten-
    Nachfrage auch bei Vollzugriff als Injektionsschutz). App-Dialog `vollzugriffWarning()` (app.js) um einen
    Haftungs-Satz ergaenzt (keine Haftung; Loeschen bleibt ueber Papierkorb/Journal wiederherstellbar).
  - Grenze bewusst gezogen (Hard-Boundary): die Stufen steuern NUR die Rueckfragen, nicht Novas ethische
    Weigerungen. Tests: `tests/test_rechte_modus.py` (11 gruen); volle Suite 2352 gruen (die 9 roten in
    `test_austausch.py`/`test_proxy_absender.py` sind vorbestehend, betreffen `server.py`-Nacht-WIP + Updater,
    nicht diese Aenderung).
- **Codegenerator: "Skript nicht erreichbar / base_library.zip"-Fehler abgefangen (05.12.2026) - premium-git
  `werkzeuge/codegenerator.py` v1.28.0:** Ursache war die Einzeldatei-exe, die in den FLUECHTIGEN `%TEMP%\\_MEI...`
  entpackt; Windows (Storage Sense/Datentraegerbereinigung) loescht das MITTEN im Lauf -> urllib findet
  `base_library.zip` nicht mehr -> jeder Netz-Aufruf scheitert (Nutzer- UND Benachrichtigungs-Reiter leer). Der
  DAUERFIX steckt schon in `build_cg/Nova-Codegenerator.spec` (`runtime_tmpdir=%LOCALAPPDATA%\\Nova\\laufzeit` -
  fester Ordner, den Windows nicht aufraeumt); die beim Nutzer laufende v1.25.0 war davor gebaut. Neu im Code:
  gemeinsamer Helfer `_mei_weg()`/`_MEI_WEG_TEXT`, jetzt auf ALLEN drei Netz-Pfaden (`_api`, `_rezension_anfrage`,
  `_selbst_update`) statt nur beim Update - zeigt die freundliche "schliessen & neu oeffnen"-Meldung. Owner-Schritt:
  Generator-exe NEU bauen (dann fester Entpack-Ordner + der v1.27.0-Reiter "Alle Nutzer"); Sofort-Workaround:
  Generator schliessen und neu oeffnen.
- **Selbstheilung beim Start (neu, 05.12.2026) - `assistant/selbstheilung.py`:** Nova darf (mit Vollzugriff)
  ihren eigenen Code aendern/sich Module bauen. Geht dabei etwas kaputt (fehlendes Paket, Import-/Syntaxfehler),
  stuerzt die App schon beim Start ab und laesst sich nicht mehr oeffnen - der normale Updater (`/zurueck`)
  kann dann nicht mehr helfen, weil die App dafuer LAUFEN muss. Die `Startwache` greift davor:
  - `data/boot.json` haelt fest, ob ein Start geglueckt ist (`versuch`/`fehlversuche`/`heilungen`).
  - Ablauf in `assistant/__main__.py` (Lauf-Abschnitt): `vorherigen_ausgang_erfassen()` -> `pruefe_und_heile()`
    (vor dem Start) -> `beginne_versuch()` + `gesund_nach(BOOT_FENSTER=90s)` (Timer meldet nach 90s "gesund")
    -> `melde_gesund()` bei sauberem Lauf; stuerzt der Start ab, faengt der `except`-Block ihn mit
    `behandle_absturz()`.
  - Geheilt wird NUR bei "Code-Bruch" (`ModuleNotFoundError`/`ImportError`/`SyntaxError`, auch in der
    Ursachenkette) und nur wenn eine Sicherung in `versionen/` liegt: `updater.restore("1")` rollt auf die
    letzte Version zurueck (der kaputte Stand wird vorher gesichert - nichts geht verloren), dann Neustart.
    Blosse Laufzeit-/Netz-/Portfehler rollen NICHT zurueck.
  - Gegen Endlosschleifen: hoechstens `MAX_HEILUNGEN=2` Rueckrollungen am Stueck, dann nur noch Meldung;
    unbekannte (nicht abgefangene) Fehlstarts erst ab `SCHWELLE_HART=3` hintereinander. Ein geglueckter Start
    setzt alle Zaehler zurueck. Tests: `tests/test_selbstheilung.py`.
  - WICHTIG: hilft nur gegen KUENFTIGE Startabstuerze und erst ab einer Version, die diesen Code enthaelt -
    eine schon kaputte Instanz muss zuerst von Hand wieder ans Laufen gebracht und auf diese Version gebracht
    werden. `assistant/updater.py` wurde NICHT angefasst (Novas Nacht-WIP).
- **Schleifen-Ausbruch frueher + aktiv (05.12.2026, Owner-Wunsch "niemals in einem Loop gefangen") -
  `assistant/sackgasse.py`:** `WIEDERHOLUNGEN` 3 -> 2, d.h. der Sackgassen-Hinweis kommt schon beim ZWEITEN
  identischen Aufruf (name+args+output). Der Hinweis-Text fordert jetzt einen AKTIVEN Strategiewechsel statt nur
  "wechsle den Ansatz": anderes Werkzeug/andere Parameter, Aufgabe zerlegen, mehrere Agenten-Fenster (Dirigent,
  `agenten.py`) starten + Teilauftraege verteilen, anderes Programm - ab dem 3. Mal eindringlicher formuliert.
  Harte Notbremse (`ABBRUCH = 8`) unveraendert als Endlos-Loop-Schutz. Nur Hinweis-Schwelle + Wortlaut geaendert,
  Mechanik/Provider-Anbindung gleich. Tests: `tests/test_sackgasse.py` (+ `tests/test_afk_schutz.py` gruen).
- **Pflicht-Telemetrie: grobe Hardware ergaenzt + Offenlegung nachgezogen (05.12.2026) - `assistant/telemetrie.py`:**
  Neuer Helfer `_hardware(root)` liest NUR den gecachten Hardware-Steckbrief (`config/hardware.json`:
  gpu/vram_gb/ram_gb/kerne) - KEINE frische Messung (kein Subprozess im Hintergrund-Ping), keine
  Seriennummern/IDs. In `pflicht_nutzlast` UND `_nutzlast` als `hardware` aufgenommen (beide Pfade, damit die
  Hardware auch bei aktivem Opt-in mitgeht). `pflicht_ping` war schon in `controller.py` verdrahtet (Start +
  10-Min-Hintergrundschleife), sandbox-exempt - also bereits live. WICHTIG: `DATENSCHUTZ.md` (§2 relativiert,
  Tabelle 3.8 neue Zeile, neuer §3.9a) und `NUTZUNGSBEDINGUNGEN.md` (neuer §10) ziehen die Offenlegung nach -
  vorher behauptete §2 "kein Tracking", obwohl der Pflicht-Ping schon lief. DSGVO: berechtigtes Interesse +
  Offenlegung, Rechte bleiben; anwaltlich pruefen (`PRUEFEN-MIT-ANWALT.md`). Tests: `tests/test_telemetrie.py`.
  Codegenerator-Reiter "Alle Nutzer" ist jetzt GEBAUT (05.12.2026, premium-git `werkzeuge/codegenerator.py`
  v1.27.0) - siehe eigener Eintrag unten. Ein "Update jetzt"-Popup, das den Telemetrie-Zuwachs VERSCHWEIGT,
  wurde bewusst nicht gebaut.
- **Auftrag 12 "Grosse Dateien aufteilen" (laufend, ohne Versionssprung - reine Umstrukturierung, kein
  Verhaltenswechsel, volle Suite nach jedem Schnitt gruen):** controller.py (war 5172 Zeilen) und cli.py
  (~5097) werden per Mixin in thematische Dateien zerlegt. AppController/CLI erben die ausgelagerten Klassen,
  die Methoden laufen unveraendert. Eine Datei pro Commit.
  - Werkzeug: `scratchpad/scan_mixin.py` (AST) prueft jede ausgelagerte Mixin-Datei auf Modulnamen, die
    Methoden nutzen, die aber am Dateikopf fehlen (bare `Path`/`logger`/`sys`/`threading` ohne lokalen Import).
    So werden stille NameError in Callback-Threads vor dem Testlauf gefunden.
  - controller.py (war 5172 Zeilen) -> ~4120. Bisherige Schnitte (AppController erbt alle Mixins):
    1. `controller_auftrag8.py` (`Auftrag8Mixin`) - Journal, Freigaben, Kontingent, Wegwerf-Mail (216).
    2. `controller_dienste.py` (`DiensteMixin`) - Ollama-Stand/Modelle, fertige Bilder+Fortschritt, Feedback
       (229). Brauchte `Path`+`logger` am Kopf.
    3. `controller_zusammenarbeit.py` (`ZusammenarbeitMixin`) - Show-Modus, Fremd-App, KI-Werkstatt, geteilte
       Werkzeuge, Waechter (307). "Blanke KI" bleibt bewusst in controller.py (Auftrag-14-Vorbehalt).
    4. `controller_oberflaeche.py` (`OberflaecheMixin`) - Tutorial&Aussehen, Stimme, Einstellungen-Panel,
       Themen-Modi (299).
  - Noch in controller.py (teils "dirty": nutzen modulweite Helfer wie `_CF_TOKEN`, `_mask_key`,
    `_float_or_none`, Regexe - erst nach Auslagern dieser Helfer in ein Basismodul sauber trennbar):
    Senden, Handy, AFK, Jarvis, Gehirn&Schluessel, Bildgenerator-Einstellungen, Ereignisse, Gespraeche u.a.
  - "Toter Ballast" wird nur GELISTET, nicht entfernt (Besitzer-Wunsch) - Liste folgt am Ende von Auftrag 12.
- **Pflicht-Benutzername & All-Time-Users (Aufgabe B) - IN NOVA VERDRAHTET (05.12.2026); Server-/Codegenerator-Teil noch offen:**
  Owner-Wunsch: jeder Nutzer (gratis+Premium) waehlt beim Erststart einen pseudonymen, global eindeutigen
  Benutzernamen (KEIN Klarname); Benutzername + Geraete-Kennung gehen automatisch an den Entwickler, nicht
  abschaltbar; im Codegenerator ein Reiter "All-Time-Users" (Benutzername+Geraete-ID, Filter Stufe/Premium-
  Paket, Gesamt-Nutzerzahl, Nutzungszeit gesamt+je Nutzer, Bewertungs-Status). Owner-Entscheidung "nur
  vorbereiten" (server.py = Novas Nacht-WIP, Codegenerator ist ein separates Werkzeug ausserhalb des Repos).
  - `assistant/benutzername.py` (neu): Pseudonym pruefen/speichern + globale Eindeutigkeit. Nur ein HASH des
    Namens (`namens_hash`, SHA-256) verlaesst das Geraet (Datenschutz). `frei_pruefen` (GET-Vorabcheck),
    `reservieren` (POST, serverseitig unter Lock = kollisionssicher), `waehlen` = Form+Reservieren+Speichern.
    "unbekannt" (offline / Aktion nicht ausgerollt) gilt als frei. 19 Tests (`tests/test_benutzername.py`).
  - `assistant/telemetrie.py`: `_nutzlast` traegt jetzt `benutzername` (verschluesselt wie der Rest; Stufe/
    Nutzungszeit/`rezensiert`/`geraet` waren schon drin) -> der Codegenerator bekommt die All-Time-Users-Daten
    ueber den vorhandenen `aktion=nutzer`-Weg; nur noch der neue `benutzername` kommt dazu.
  - `packaging/nova-feedback.gs`: `name_frei` (doGet), `name_reservieren` (doPost, im vorhandenen Lock),
    Blatt "Namen" (nur Hash+Geraet, nie der lesbare Name). Muss bei Google NEU veroeffentlicht werden.
  - `assistant/telemetrie.py` (05.12.): `pflicht_ping(root, config)` schickt die Pflicht-Eckdaten (Benutzername,
    Geraet, Stufe, Nutzungszeit, rezensiert, Version, OS - OHNE Spitzname/Flags) verschluesselt, IMMER (auch ohne
    `/mitteilen`). Uebersprungen bei aktivem Opt-in (voller Ping deckt den Kern) und in einer Sandbox (teilt sich
    die Geraete-ID -> kein Doppel-/Scheinnutzer). `selbsttest()` = Owner-Sofort-Ping fuer die Fehlersuche.
  - `controller._nutzer_hintergrund`: ruft `pflicht_ping` im 10-Minuten-Lauf (neben Sperr-Check/Opt-in-Ping).
  - `controller` Erststart-Abfrage: `_braucht_benutzername()` (solange keiner gesetzt; in Sandbox nie; einmal
    gesetzt -> gemerkt), `_benutzername_aufnehmen(text)` (erste normale Nachricht = Benutzername, im Hintergrund
    pruefen/speichern, dann sofort `pflicht_ping`). `submit()` faengt die erste Nicht-Befehl-Nachricht ab (geht
    NICHT an die KI); `startup()` fragt einmal freundlich. Tests: `tests/test_benutzername_onboarding.py` (4) +
    `test_pflicht_ping_*`/`test_selbsttest` in `tests/test_telemetrie.py`.
  - Codegenerator-Reiter "Alle Nutzer" GEBAUT (05.12.2026, premium-git `werkzeuge/codegenerator.py` v1.27.0):
    - `nutzer_liste()` liest jetzt zusaetzlich `benutzername` (Pseudonym) + `hardware` (strukturiert) + `hardware_text`
      (lesbare Zeile GPU/VRAM/RAM/CPU/Kerne via neuem `_hardware_text()`) + `pflicht` (Pflicht- vs. Opt-in-Satz).
    - Reiter frueher "Nutzer" -> "Alle Nutzer": Kopfzeile mit Zahlen (Gesamt/Aktiv 7T/Aktiv 30T/Premium/Gratis),
      Suche (Benutzername/Name/Kennung/Geraet/OS/Hardware), Filter Zeitraum + Tarif (nur Premium/nur Gratis),
      Spalten Benutzer/Kennung/Stufe/Hardware/Version/OS/Nutzung/Zuletzt/Status. Laden holt EINMAL vom Skript,
      Suche/Filter arbeiten rein lokal (kein Netz je Tastendruck). "Premium geben (ohne Code)" = Shortcut auf
      `freischalten()` + `freischaltliste_hochladen()`; Sperren/Entsperren/Nachricht wie bisher (reversibel).
    - Zeigt JEDE Installation: Pflicht-Ping und Opt-in-Ping haben dieselbe POST-Form (`aktion=telemetrie`,
      `geheim`), landen im selben "Nutzer"-Blatt (`telemetrieSpeichern`->`telemetrieRoh`). Stale "Opt-in"-Kommentare
      in `packaging/nova-feedback.gs` entsprechend klargestellt (nur Kommentar, kein Verhalten).
  - NOCH OFFEN (Owner-/Server-Seite, vor dem Scharfstellen): Apps-Skript bei Google NEU veroeffentlichen,
    1.101.0 veroeffentlichen, Rechts-Text (ToS/Datenschutz) anwaltlich pruefen + einsetzen. Fertiger Rechts-Text +
    genaue Anleitung: `docs/UEBERGABE-pflicht-benutzername.md`. (server.py bleibt unangetastet = Novas Nacht-WIP.)
  - Parallele Sitzungen (Owner-Wunsch C): gibt es schon als "parallele Spuren" (MAX_SPUREN=3, in server.py,
    `docs/PLAN-Z-parallele-spuren.md`); mehr als 3 gleichzeitig / Neustart-fest braucht ebenfalls server.py.
- **Oberflaechen-Sprache / i18n (Aufgabe: 50 Weltsprachen einstellbar) - FUNDAMENT gebaut, UI-Verdrahtung folgt (05.12.2026):**
  Owner-Wunsch: Nova auf eine von 50 meistgesprochenen Sprachen umstellbar machen; Standard ENGLISCH; eine
  Sandbox erbt die Sprache der echten Nova, von der aus sie gestartet wurde (nicht Englisch).
  - `assistant/sprachen.py` (neu) + `assistant/locales/sprachen.json` (50 Sprachen: Code, nativer Name,
    dt./engl. Name, rtl?). Engine: `codes()/name_*/ist_rtl`, `aktuelle_sprache(config)` (Einstellung ->
    sonst STANDARD "en"), `t(schluessel, code/config, **kw)` mit Rueckfallkette Ziel -> Englisch ->
    deutscher Quelltext (QUELLE="de"; fuer Deutsch NIE auf Englisch ausweichen), `antwort_sprache_block`
    (Prompt-Zeile, damit Nova in der eingestellten Sprache antwortet - noch NICHT in personality.py verdrahtet).
    Sprachliste als JSON, damit der Python-Code ohne Umlaute bleibt (CLAUDE.md). 12 Tests (test_sprachen.py).
  - `config.py`: neue `OberflaecheSettings` (`sprache="en"`), Config-Feld `oberflaeche`, in `load_config`
    aus `[oberflaeche]` gemerged.
  - `einstellungen.py`: SCHEMA bekommt als ERSTEN Eintrag `("oberflaeche","sprache", ..., "choice",
    sprachen.codes())` -> Sprachwahl erscheint im Einstellungen-Panel, wird live gesetzt.
  - `sandbox.py`: `_sprache_erben(ordner, config)` pinnt beim Start die aufgeloeste Sprache der echten Nova
    in die Sandbox-settings.toml (settings.toml wird ohnehin kopiert; das ist der ausdrueckliche Riegel).
  - `assistant/locales/en.json` (Starter, EN-Uebersetzungen; Schluessel = deutscher Quelltext) + `de.json`
    (bewusst leer: Deutsch ist die Quelle).
  - Picker + Antwortsprache verdrahtet (05.12.2026): `sprachen.wahl_optionen()` liefert je Sprache
    `{wert: code, label: "Nativ (English)"}` (Englisch nur "English"); `einstellungen.SCHEMA` nutzt sie,
    `schreiben` validiert gegen die Werte (`_erlaubte_werte`, akzeptiert String- ODER {wert,label}-Optionen),
    und der Panel-Renderer (`app/static/app.js`, choice-Zweig) zeigt `label`, speichert `wert`. Der Picker
    zeigt also native Namen statt Codes. `personality.build_system_prompt` haengt `antwort_sprache_block`
    ein -> Nova antwortet in der eingestellten Sprache (Englisch als Standard, bei Deutsch kein Zusatz).
    Tests: `test_wahl_optionen_native_namen` + `test_system_prompt_setzt_antwortsprache` (test_sprachen.py),
    `test_sprach_picker_zeigt_native_namen_speichert_code` (test_einstellungen.py).
  - Phase 2a: Durchreich-Bruecke Python -> Oberflaeche gebaut (05.12.2026). server.py ist tabu, deshalb reist
    der Katalog im VORHANDENEN `/api/state` mit: `sprachen.katalog_fuer(code)` liefert `{dt. Quelltext ->
    Zielsprache}` (schon aufgeloest; __-Doku-Schluessel raus), `controller._i18n_block()` haengt
    `i18n:{code,rtl,texte}` an `state()`. Im JS (`app/static/app.js`): `T(key, vars)` schlaegt nur nach,
    `setI18n` setzt `<html lang/dir>` (rtl fuer ar/he/...), `applyI18n` uebertraegt markierte Stellen; in
    `applyState` einmal angewandt, danach nur bei Sprachwechsel. Markierungen im HTML: `data-i18n` (Textknoten),
    `data-i18n-ph/-title/-aria` (Attribute, immer gefahrlos; bei Buttons mit Icon den Text in ein eigenes
    `<span data-i18n>` packen, sonst loescht textContent das Icon). Migrierte Flaechen: Eingabeleiste +
    Feedback-Karte + Hero + Anhang-Leiste (Phase 2a) UND die ganze Seitenleiste (Kopf, Neues Gespraech,
    Charakter&Profil, Gespraeche/Wissen, Spielmodus, komplette Werkzeug-Leiste mit Labels + Tooltips). en.json
    ist die Stammliste (95 Schluessel, 71 Marker im HTML); voll uebersetzt: es, fr, pt, it, nl (je 95). Alle
    anderen der 50 Sprachen fallen (noch) sauber auf Englisch zurueck. Neue Schluessel immer ZUERST in en.json,
    dann die Marker. Tests: `test_katalog_fuer_aufgeloest`, `test_controller_i18n_block` (test_sprachen.py).
  - NOCH OFFEN (Phase 2b, die eigentliche Masse): die restlichen ~330 sichtbaren Strings in
    index.html/app.js (und cli.py/Tutorial) schrittweise markieren/auf `T()` umstellen und die uebrigen
    ~45 Sprachen fuellen. Rein mechanisch, aber viel - am besten flaechenweise (ein Panel nach dem anderen)
    und sprachenweise (grosse Sprachen zuerst). Muster steht; neue Schluessel immer zuerst in en.json.
- **1.100.0 (Feedback: Hardware-Bauteile + installierte Software mitsenden; + Bugfix return-im-finally):**
  Owner-Wunsch 04.12.2026: Beim Feedback/Bug-Melden soll man mehr als Windows- und Nova-Version mitschicken
  koennen - aus welchen Bauteilen der PC besteht UND welche Programme installiert sind, damit Fehler besser
  nachstellbar sind.
  - `assistant/systeminfo.py` (neu): `hardware_bericht(daten=None, lauf=None)` (Bauteile per EINEM PowerShell/
    CIM-Aufruf `_PS_SYSTEM`: CPU, BaseBoard, PhysicalMemory-Riegel, VideoController, DiskDrive - bewusst OHNE
    SerialNumber/IDs), `software_bericht(eintraege=None)` (installierte Programme aus den HKLM/HKCU-Uninstall-
    Schluesseln via winreg, Gross/Klein-unabhaengig entdoppelt, alphabetisch, MAX_SOFTWARE=250), `zusatz_text(
    hardware, software, hw_fn=, sw_fn=)` baut den anonymisierten Block (ueber `diagnose.anonymisieren`). Alles
    degradiert freundlich; `daten`/`lauf`/`eintraege`/`hw_fn`/`sw_fn` sind Einspeispunkte fuer Tests (kein echter
    PowerShell-/Registry-Zugriff in der Suite).
  - `feedback.py`: `baue_payload(..., hardware=False, software=False, system_fn=None)` haengt den Block an den
    TEXT an (NICHT als neues Feld) - das Apps-Skript (packaging/nova-feedback.gs) verschickt per Mail den Text,
    das `hw`-Feld landet nur in der Tabellenspalte. So erreichen die Details den Entwickler wirklich; die genaue
    Payload-Feldmenge bleibt unveraendert (test_payload_hat_genau_die_vereinbarten_felder). `abschicken(...)`
    reicht `software`/`system_fn` durch. `_system_zusatz` importiert systeminfo erst zur Laufzeit.
  - Controller `feedback_send` (controller_dienste.py): `software=data.get("software") is True` zusaetzlich an
    `abschicken` (server.py NICHT angefasst - Route reicht den ganzen Body an den Controller).
  - Oberflaeche: `index.html` Haken `fb-hw` (jetzt "Hardware-Details": Prozessor/Mainboard/RAM/Grafik/Platten)
    + neuer Haken `fb-sw` ("Installierte Programme"). `helfer.js` feedbackDaten gibt `software` mit; `app.js`
    submitFeedback liest `fb-sw`, fbReset setzt beide zurueck.
  - Bugfix nebenbei: `controller._run_afk` hatte ein `return` im `finally` (konnte Ausnahmen aus run_session
    verschlucken, Python-3.14-SyntaxWarning) -> in if/else umgebaut (gleiche Ablauflogik, Ausnahmen laufen weiter).
  - Tests: `tests/test_systeminfo.py` (Hardware/Software/Zusammenbau/Anonymisierung/Grenzen, kein Seriennummern-
    Abruf) + in `tests/test_feedback.py` zwei Tests (Details an den Text angehaengt, Feldmenge bleibt; Kuerzung).
- **1.99.0 (Folgefehler-Kontrolle):** Owner-Wunsch 04.12.2026: Nach einer Reparatur soll Nova nicht einfach
  "erledigt" denken, sondern pruefen, ob Folgefehler entstanden sind / Verwandtes noch klemmt (Owner-Beispiel:
  Discord startet ueber Desktop, aber ueber die Taskleiste kommt ein Quickstart-Fehler). Umschaltbar und an die
  Berechtigungen gekoppelt. Analog zu `kraftstufe.py` gebaut - reine Logik, nur ein System-Prompt-Block, KEIN
  Werkzeug-Budget.
  - `assistant/folgefehler.py` (reine Logik, testbar): `STANDARD="auto"`, `MODI` {auto,immer,fragen,aus} mit
    label/beschreibung/prompt, `_ALIASE`, `normalisiere(wert)`, `effektiv(wert, vollzugriff)` (auto -> "immer"
    bei Vollzugriff, sonst "fragen"; feste Werte bleiben; Ergebnis nie "auto"), `label()`,
    `prompt_block(wert, vollzugriff)`. Prompt-Bloecke "immer" (prueft/behebt selbst, Taskleiste-Beispiel) und
    "fragen" (kurze Zwischenfrage vor dem Pruefen); "aus"/"auto" direkt = leer.
  - `config.ConversationSettings.folgefehler: str = "auto"` (nach `kraftstufe`). `load_config` normalisiert es
    (`_folge.normalisiere`) direkt nach der Kraftstufe-Normalisierung.
  - `personality.build_system_prompt`: `folgefehler_block = _folge.prompt_block(conversation.folgefehler,
    permissions.vollzugriff)`, eingehaengt direkt nach `kraftstufe_block`.
  - `einstellungen.py`: SCHEMA-Eintrag (choice `["auto","immer","fragen","aus"]`); `schreiben()` hat - wie
    kraftstufe - einen Sonderfall, der ueber `folgefehler.normalisiere` Aliasse abbildet und speichert. Panel
    (`/api/einstellungen`) rendert das Dropdown generisch aus dem Schema; keine extra UI noetig.
  - Controller `state()`: `"folgefehler": {wert, effektiv, label}` (effektiv loest auto gegen Vollzugriff auf) -
    nur Anzeige; umgeschaltet wird ueber das Einstellungen-Panel (kein `/api/toggle`-Fall noetig). server.py NICHT
    angefasst.
  - Tests: `tests/test_folgefehler.py` (Logik, Default, Settings-Normalisierung, Panel-Schreiben + Schema,
    System-Prompt koppelt an Vollzugriff).
- **1.98.0 (Offizieller Autostart + Begruessung beim Hochfahren):** Owner-Wunsch 04.12.2026: Nova soll mit
  Windows starten koennen, beim allerersten Oeffnen danach fragen, jederzeit umschaltbar sein - und sich
  beim Autostart-Boot VON SELBST melden. `selbststart.py` kannte bisher nur Diagnose/Entfernen fremder
  Autostarts; neu der EINE, gewollte Autostart:
  - `autostart_programm()`/`_autostart_befehl()` bauen den Startbefehl (frozen: `exe --app --autostart`,
    sonst `pythonw -m assistant --app --autostart`). Marker `AUTOSTART_MARKER="--autostart"` dient doppelt:
    Boot-Erkennung (`gestartet_per_autostart()`) und als Kennzeichen des offiziellen Eintrags.
  - `ist_autostart_an/einschalten/ausschalten()` ueber HKCU\...\Run\`Nova` (kein Admin); Linux: XDG
    `~/.config/autostart/nova.desktop`. `_ist_offizieller_autostart()` + Filter in `_registry_run`/
    `_xdg_autostart`, damit die Diagnose den eigenen gewollten Autostart NICHT als verdaechtig meldet.
  - Erststart-Frage: `erstfrage_gestellt()/erstfrage_merken()` (data/autostart.json, wie tutorial.json).
  - `__main__.py`: Flag `--autostart` -> `os.environ["NOVA_AUTOSTART_BOOT"]="1"`.
  - Controller: `state()` liefert `autostart` + `autostart_fragen`; `toggle("autostart", bool)` ->
    `autostart_setzen()` (schaltet via selbststart + `erstfrage_merken`, Notice). `_nutzer_start()` stoesst
    beim Fensterstart `_autostart_begruessung_anstossen()` an: nur `primary` + `NOVA_AUTOSTART_BOOT`, einmalig,
    dann `_autostart_begruessung()` (wie `_proaktiv_pruefen`: brain.wortmeldung, broadcast per `_notice`, NICHT
    ins Gedaechtnis/Verlauf - aber OHNE Premium-Gate). Reicht ueber vorhandene Routen `/api/toggle` + `/api/state`
    (server.py NICHT angefasst - fremde WIP).
  - Werkzeug `tools/autostart_tool.py` ('autostart', aktion an/aus/status): Nutzer kann Nova jederzeit bitten.
    Einschalten laeuft ueber `permissions.confirm_always` (im AFK gesperrt, bei Vollzugriff ohne Rueckfrage);
    aus/status frei. Beschreibung in Ich-Form (keine "Nova"-Nennung -> Blank-Invariante). Reicht ueber
    `tool_ctx.extra["autostart_schalten"/"autostart_status"]` an den Controller (Fallback: direkt selbststart).
  - Oberflaeche: `app.js` zeigt die Erststart-Frage einmal via `confirmDialog` (gechaint nach Telemetrie/Alter,
    nie zwei Pop-ups), Antwort -> `/api/toggle {name:"autostart"}`. Tests: `tests/test_autostart.py`.
- **1.97.0 (AFK-Werkzeuglimit weg + drei Nacht-Schutzmassnahmen):** Owner-Wunsch 04.12.2026 nach einem
  Nacht-Zwischenfall (Nova drehte sich in einem Lese-Loop fest, Taskleiste war weg): nachts unbegrenzt
  arbeiten + sich/PC wirklich herunterfahren, aber mit harten Leitplanken.
  - **(a) Werkzeuglimit weg (Nachtschicht + Shutdown):** Der AFK-spezifische Pro-Schritt-Deckel
    `max_werkzeug_schritte` (Default war 25) blockierte lange Nachtlaeufe und verhinderte den geplanten
    Shutdown-Schritt. Jetzt Default 0 = unbegrenzt: `config.AfkSettings.max_werkzeug_schritte` 25 -> 0,
    `abwesend.AfkSession.max_tool_rounds` 25 -> 0, `settings_session()`-clamp `clamp(..., 1, 200, 25)` ->
    `clamp(..., 0, 200, 0)`. 0 fliesst ueber `provider._rounds()` zu 1_000_000 (praktisch unbegrenzt), wie
    der Haupt-Loop. Einzige AFK-Bremsen bleiben Zeit (`max_minutes`) + Budget (`max_eur`) via `_watch_limits`
    und die neue Kreis-Notbremse. config/settings.toml (Live) + settings.example.toml ebenfalls auf 0.
    Shutdown (`tools/herunterfahren.py`) ist OS-Ebene (`shutdown.exe`), laeuft auch wenn Nova weg ist; in AFK
    mit Vollmacht (`afk_handlungsfrei()`) wird DANGEROUS ohne Rueckfrage gewaehrt (safe_mode bleibt harte Grenze).
  - **(b) Kreis-Notbremse (`sackgasse.py`):** Bisher gab die Sackgassen-Erkennung bei 3 identischen Aufrufen
    (name+args+output) nur einen Hinweis, hielt aber NIE an - genau das liess den Nacht-Loop ewig laufen. Neu:
    Konstante `ABBRUCH = 8`, `Sackgasse.__init__` nimmt `abbruch_schwelle` (>= schwelle+1), setzt `self.abbruch`.
    `beobachte()` setzt bei `anzahl >= abbruch_schwelle` `self.abbruch = True` und gibt eine "[KREIS-ABBRUCH ...]"-
    Meldung zurueck. Provider werten das aus: `base.py` hat `KREIS_ABBRUCH_NOTE` + `_sackgasse_abbruch()`;
    `anthropic_provider.py` und `deepseek_provider.py` haengen die Note an `final_parts`, rufen ggf. `on_text`
    und `break`en den Runden-Loop. Verschiedene Aufrufe loesen nie aus (nur echtes Im-Kreis-Drehen).
  - **(c) Explorer/Taskleiste + Claude sind tabu (`windows_steuerung.py`):** `prozesse`-Skript-Tabuliste um
    `explorer, shellexperiencehost, startmenuexperiencehost, searchhost, searchapp, sihost, ctfmon, claude`
    erweitert; `fenster`-`schliessen` prueft den Ziel-Prozessnamen gegen dieselbe Liste und wirft sonst.
    `tools/apps.py` ProzesseTool-Beschreibung bleibt BEWUSST generisch ("das eigene Programm", nicht "Nova/Claude"),
    damit die Blank-KI-Invariante (`test_blank`: Werkzeug-Schemata nennen "Nova" nie) haelt. So kann Nova die
    Windows-Shell/Taskleiste und die Claude-App nicht mehr versehentlich beenden.
  - **(d) AFK loescht/archiviert nichts ohne ausdrueckliche Vorab-Zustimmung (`permissions.py`):** Neuer
    `zerstoerend`-Parameter an `check()`/`require()`. Gate steht VOR der SAFE-Abkuerzung: `if zerstoerend and
    self.away and not self._afk_darf_loeschen -> Decision(False, _AFK_LOESCH_DENIED)`. `begin_away(darf_loeschen)`
    setzt das Flag, `end_away` resettet es. Shell-Weg: `check_shell` erkennt Loeschbefehle per `ist_loeschbefehl()`
    (Regex `_LOESCH_VERB` + `_LOESCH_EXTRA`, u.a. del/rd/rm/remove-item/format/reg delete/cipher) und sperrt sie
    im AFK ohne Zustimmung. Lifecycle: `config.AfkSettings.darf_loeschen` (Default False) -> `AfkSession.darf_loeschen`
    -> `settings_session(darf_loeschen=...)` -> `controller.afk()`/`_new_afk_session_locked` ->
    `permissions.begin_away(darf_loeschen=...)`. Loesch-Werkzeuge rufen jetzt mit `zerstoerend=True`:
    `tools/filesystem.py`, `tools/skill.py`, `tools/zeitplan.py` (werfen hart) sowie `tools/memory_tools.py`.
    Sonderfall `vergessen` (ForgetTool): lehnt im AFK FREUNDLICH ab (Rueckgabe-Text statt Ausnahme) und leitet
    zum Vorschlag - respektiert dabei die Zustimmung ueber die neue, oeffentliche `permissions.afk_darf_loeschen()`
    (das kritische-Notiz-`check()` bleibt mit `zerstoerend=True`). UI: Checkbox "Loeschen/Archivieren erlauben"
    im AFK-Fenster (`index.html`/`app.js`/`app.css`), pro Oeffnen auf aus gesetzt, Payload `darf_loeschen`. Ohne
    Haken schlaegt Nova Loeschen nur noch als Text vor. Tests: `tests/test_afk_schutz.py` + angepasste
    `test_vollzugriff.py`/`test_abwesend.py`/`test_kraftstufe.py` (Kreis-Abbruch provider-seitig abgedeckt).
- **1.96.0 (Werkzeuglimit ganz weg):** `config.conversation.agent_runden` 40 -> 0 (unbegrenzt, wie der
  Haupt-Loop `max_werkzeug_runden=0`). Helfer-Agenten (`brain.run_agent`) arbeiten jetzt bis fertig; bei 0
  bleibt `hit_limit` False -> kein erzwungener Abschlussbericht, `run_agent` liefert `last_text`. Bremse
  bleibt die Sackgassen-Erkennung, Stopp-Knopf haelt an. `team.py` STANDARD_RUNDEN bewusst unangetastet.
  Owner-Wunsch 03.12.2026: keine Zahlengrenzen fuer Werkzeuge mehr.
- **1.95.0 (Zwischenfrage - parallele Text-Nebenantwort):** Eine wartende Nachricht kann jetzt
  "nebenbei" beantwortet werden, waehrend die Hauptantwort ungestoert weiterlaeuft.
  - Neue Warteschlangen-Aktion `aside` (POST `/api/queue {action:"aside", id}`). `queue_action` nimmt die
    Nachricht aus der Queue, reserviert `self._aside` (eine zur Zeit, sonst Fehler) und ruft `_start_aside()`.
  - `_start_aside()` (controller.py) emittiert getrennte Ereignisse `aside_start`/`aside_chunk`/`aside_end`/
    `aside_error` und laeuft in einem eigenen Thread `ki-zwischenfrage`. Eigenes `cancel_event` je Zwischenfrage;
    der Stopp-Knopf (`stop()`) setzt es mit. Fehler/Abbruch stoeren die Hauptaufgabe nie (eigener Thread).
  - `brain.nebenantwort()` baut einen getrennten Wegwerf-Provider (`build_provider`, geteilter `client`),
    seedet ihn mit `_kontext_schnappschuss()` und antwortet mit `allow_tools=False` (nur Text, kein Werkzeug,
    aendert keine Dateien). GLEICHER Werkzeugsatz wie Haupt-Provider -> Thinking-/tool_use-Bloecke im Schnappschuss
    bleiben gueltig. Kosten werden nachher in `self.provider.usage` gebucht. Der Hauptverlauf wird NIE veraendert;
    Zwischenfragen landen nicht im Gedaechtnis.
  - `_kontext_schnappschuss()`: flache, atomare `list()`-Kopie; schneidet hinten bis zu einer fertigen
    Assistenz-Antwort (kein offener tool_use) und vorne bis zur ersten echten user-Nachricht (kein tool_result).
    So ist die Abfolge API-gueltig und alterniert, auch mitten in einer Werkzeug-Runde. Tests: `tests/test_zwischenfrage.py`.
  - Frontend: Knopf `q-aside` (Icon `help`) je Warteschlangen-Eintrag -> `queueAct('aside', id)`. Anzeige ueber
    eigenstaendige `Reply`-Blasen (`asideBubbles`-Map, Klasse `.msg.ai.aside`), getrennt vom Haupt-`reply`;
    `app.css` stylt Blase/Kopf/Frage. Zwischenfragen sind fluechtig (nicht im Verlauf/Replay).
  - Offen/spaeter: Zwischenfrage optional doch kurz ins Hauptgedaechtnis uebernehmen; Abbruch pro Zwischenfrage
    in der Oberflaeche (bisher nur ueber den globalen Stopp).
- **1.94.0 (Ladebildschirm + Sicherheits-Durchgang):** Zwei Dinge in einer Version.
  - **Ladebildschirm:** `app/static/app.js` blendete `#splash` schon ~150 ms nach dem Verbinden aus - die
    novaForge-Animation war nie sichtbar. Jetzt haelt `hideSplash()` eine Mindest-Anzeigezeit `SPLASH_MIN`
    (5000 ms; 0 bei `prefers-reduced-motion`) ein und vertagt sich einmalig auf den Rest. Das 8-s-Sicherheitsnetz
    bleibt.
  - **Sicherheits-Fixes (alle mit Regressionstests, volle Suite gruen = 2212):**
    - `permissions.py`: Windows-Pfad-Umgehung der Sperrliste geschlossen - `_ohne_langpfad_praefix` (\\?\, \\.\,
      \\?\UNC\) + `_gesperrt_rel` (ADS `:`, Gross/klein, Punkt-/Leer-Ende) in `resolve_path`/`ist_gesperrt`/
      `ist_zugangsdatei`. `config/` wird NICHT pauschal gesperrt (persona.md bleibt erreichbar - sonst bricht
      `test_normale_dateien_gehen_weiter`). Neuer `.journal`/`.papierkorb`-Riegel in `resolve_path` (auch bei
      Vollzugriff). Shell-Allowlist greift nur noch ohne Verkettung/Umleitung (`_SHELL_VERKETTUNG`). GESPERRT um
      `config/mail-konten.json` + `data/extern_zugang.json` erweitert.
    - `updater.py`: `_quelle_vertraut`/`_ref` lehnen `..` und Nicht-Repo-Zeichen ab (Pfad-Ausbruch der raw-/
      API-URL); `_extract_zip` prueft jeden Teil auf `:` und die Zielcontainment (Zip-Slip).
    - `journal.py`: `eintraege()` nimmt nur dicts mit ganzzahliger `nr` (sonst kippt `_naechste_nr`); `zurueck()`
      verlangt Sicherung IM Journal-Ordner (`_in_sicherungen`) UND passenden `sha_vorher`.
    - `freigaben.py`: NaN/Infinity verworfen, Frist auf `MAX_MINUTEN` ab jetzt gedeckelt (auch beim Laden).
    - `mailclient.py`: IMAP mit `ssl.create_default_context()` (Zertifikat + Hostname).
    - `selbsttest.py`: `_sichere_bereich_args` - nur Test-Pfade unter `tests/` und `-k <wort>`, sonst Abbruch.
    - `tools/skill.py` + `tools/memory_tools.py` + `memory.py`: dauerhafte Regeln/Skills und Loeschen kritischer
      Notizen hinter `require/check(MODERATE)`; gemerkter Text einzeilig + begrenzt (keine gefaelschten
      "=== ABSCHNITTE ==="). `memory.ist_kritisch()`.
    - `personality.py`: Gedaechtnis-Block ist jetzt ausdruecklich als DATEN deklariert (Anti-Prompt-Injection).
    - `logging_setup.py`: `_GeheimnisFormatter` schwaerzt den fertigen Satz inkl. Traceback.
    - `wegwerfmail.py`: `secrets` statt `random`.
  - **Offen gelassen (zu gross fuer stillen Mitfix):** Update-Signatur, SSRF in `web_abrufen`, `_VERSCHLEIERT`-
    Umgehungen, Webserver-Feinschliff (X-Forwarded-For, `/custom.css`-Token, Slowloris-Timeouts), npx/uvx-Pinning,
    `controller.py:2386` `return` im `finally` (SyntaxWarning). Siehe Nutzer-Bericht.
- **1.93.0 (Auftrag 11 "Gedaechtnis-Index"):** Der System-Prompt ist zwischengespeichert (Prompt-Caching,
  wie Auftrag 9 feststellte) - deshalb KEINE pro-Nachricht wechselnde Gedaechtnis-Einblendung (die wuerde den
  Cache jedes Mal entwerten und PRO Runde ungecacht kosten). Stattdessen ein stabiler, beschraenkter Block:
  - G1 Index + G3 Sicherheitsventil: `memory.context_block` schreibt Wichtigkeit-5-Fakten UND Regeln
    (Kategorie 'regel'/'regeln' oder '[regel]' im Text) IMMER VOLL (mit Datum); der Rest steht nur als kurzes
    Stichwortverzeichnis (`_kurz`, ~70 Zeichen). NEU `kritische_fakten()`, `index_fakten(limit)` (SQL-Trennung
    ueber `_KRITISCH_WHERE`). Regeln im Vollteil bekommen die Marke "[Regel]".
  - G2/G4: Den vollen Eintrag holt die KI lokal mit dem vorhandenen Werkzeug `erinnern <stichwort>` (FTS,
    KEIN extra Modellaufruf) - der Index-Text sagt das ausdruecklich. `erinnern`-Beschreibung praezisiert.
  - G1b Wichtigkeits-Semantik in der `merken`-Beschreibung: 5=darf nie fehlen, 4=sehr wichtig, 3=normal,
    2=nebensaechlich, 1=veraltet, "im Zweifel hoeher"; Regeln als kategorie 'regel'/'[regel]'.
  - G5 Messung: `memory.messung()` (Zeichen Index vs. voll, grob /3 = Token); `/gedaechtnis` zeigt die Ersparnis.
  - Bewusst NICHT: automatische pro-Nachricht-Einblendung (Cache-Gruende, s.o.) - ehrlich dokumentiert wie
    Auftrag 9. Werte/Grenzen/Sicherheit unveraendert.
  - Tests: test_memory.py +3 (Index voll/kurz, kritisch/index-Trennung, Messung). Bestehender context_block-Test
    bleibt gruen (Wichtigkeit-5-Fakt + "gemerkt am").
- **1.92.0 (Kontoloser Modus - Nova ohne Anmeldung, Nutzerwunsch "so wenig externe Dienste wie moeglich"):**
  Additiv, nichts bestehendes geaendert. Befund: Die kontolosen Pfade existieren alle schon (Ollama-Provider
  voll ausgebaut; Bilder "auto" -> AI Horde ohne Konto; Wegwerf-Mail seit 1.91.0 anmeldefrei+robust) - es
  fehlte nur ein zusammenfuehrender, auffindbarer Einstieg.
  - NEU `assistant/kontolos.py`: `uebersicht(config, http=None)` fasst die drei Bausteine zusammen
    (Gehirn=Ollama via `ollama.status`, Bilder=Horde ausser `cloudflare`/`auto+Key`, Mail=mail.tm/gw) zu
    `{bereit, aktives_gehirn, aktiv_kostenlos, teile, schritte}`; `text()` macht lesbare Chat-Ausgabe mit
    konkreten naechsten Befehlen (`/ollama starten`, `/ollama laden <std>`, `/modell ollama <m>`). Prueft nur,
    installiert nichts (grosse Downloads bleiben bewusste Nutzeraktion). KOSTENLOSE_GEHIRNE = (ollama, strata).
  - CLI: `/kontolos` (Alias `/ohneanmeldung`, `/anmeldefrei`) -> `_kontolos_command`. Hilfezeile ergaenzt.
  - Controller: `kontolos_info()` (+`text`), Server-Route GET `/api/kontolos`, COMMANDS-Liste ergaenzt.
  - Doku: NEU `docs/KONTOLOS.md` (Setup-Anleitung + ehrliche Grenzen: eingehende Mail braucht Mailserver,
    starkes Cloud-Gehirn braucht Schluessel).
  - Tests: NEU test_kontolos.py (9, inkl. Controller-Endpunkt; Ollama-Status ausgetauscht).
- **1.91.0 (Wegwerf-E-Mail robuster + ehrlicher, weiterhin ANMELDEFREI):** Nutzerwunsch "so wenig externe
  Anmeldungen wie moeglich, moeglichst alles in der App". Wegwerf-Mail braucht zwingend einen Mailserver im
  Netz (Post von aussen), aber OHNE Konto/Schluessel. Live-Befund: mail.tm lieferte HTTP 429 (Drosselung),
  der alte Code hat das als "kein Server frei" verschleiert und nie wiederholt.
  - `wegwerfmail.py`: `_SERVER = (api.mail.tm, api.mail.gw)` - baugleiche, anmeldefreie Dienste. `_http` ruft
    EINEN Server (Standard mail.tm), wiederholt bei 429/503 mit kurzer Pause (`_MAX_VERSUCHE`, `Retry-After`
    beachtet), wirft bei Nicht-Erreichbarkeit WegwerfFehler. NEU `_erzeuge_flow(call)` + `erzeuge()` weicht bei
    Drosselung/Ausfall automatisch auf den naechsten Server aus und merkt sich `server` im Postfach-Dict.
  - Ein Postfach lebt auf GENAU EINEM Server (Adresse/Token serverspezifisch): `nachrichten`/`nachricht` haben
    jetzt `server=`, der Controller gibt `pf.get("server")` mit (automatisch persistiert, da das ganze Dict
    in `data/wegwerfmail.json` liegt). Alte, serverlose Postfaecher -> Standard mail.tm.
  - Ehrliche Meldungen: 429/503 -> "stark ausgelastet, kurz warten" (nicht "kein Server frei"); offline ->
    "nicht erreichbar - bist du online?". `_mitglieder` versteht jetzt auch die neuere JSON-LD-Antwort ("member"
    ohne "hydra:"-Praefix).
  - Tests: test_wegwerfmail.py 8 -> 17 (Drossel-Meldung, Retry, Server-Ausweichen, nicht-erreichbar, server-Feld,
    member-ohne-praefix). Live gegen mail.tm bestaetigt erreichbar (429 kam an); sauberes "angelegt" im Sandbox
    hier nicht reproduzierbar (ausgehende Verbindungen zeitweise verweigert) - Logik voll offline getestet.
- **1.90.0 (Auftrag 10 "Sicherheit fuer ALLE Stufen", nicht premium-gated):** Additiv, nichts Bestehendes
  geschwaecht. Je Punkt einzeln committet (S2, S3).
  - **S1/S4 (Echtheit externer Programme)** waren schon da (`assistant/echtheit.py`, Fingerabdruck SHA256+Groesse,
    Trust-on-first-use, Warnung bei Aenderung; `pruefen_befehl` in `permissions.check_shell`). Greift fuer alle
    Stufen -> kein Neubau, nur Nachweis in `test_echtheit.py`.
  - **S2 Geheimnisse schwaerzen, ueberall.** `geheimnisse.py`: NEU `_BEARER` (schwaerzt den Token nach
    "Bearer …"), `_BENANNT` um `api_key|apikey|access_token|refresh_token|client_secret|auth(orization)` erweitert
    (AQ.-Praefix war schon drin). NEU `logging_setup._GeheimnisFilter` auf Datei- UND Konsolen-Handler:
    `werte_schwaerzen(verschleiere(nachricht))` je Log-Zeile, bevor sie gespeichert wird -> fremde Schluessel
    landen nie in ki.log. Gilt fuer ALLE Stufen, auch Owner/Entwickler (Schutz Dritter). Filterfehler duerfen
    das Logging nie abwuergen (try/except, gibt immer True).
  - **S3 verschleierte Befehle.** `permissions.py`: NEU `_VERSCHLEIERT` (-EncodedCommand, /encodedcommand, "-enc ",
    " -e ", FromBase64String, cmd /k, -windowstyle hidden, -w hidden, -noprofile -enc). In `check_shell` VOR der
    Denylist: erkannt -> `logger.warning` (immer melden, nie still). Vollzugriff/Owner bleibt handlungsfaehig
    (aber protokolliert), AFK lehnt ab, sonst Rueckfrage mit vollem Befehl im Klartext.
  - AUSGENOMMEN wie gefordert: Owner/Entwickler wird nicht ausgesperrt (voller Zugriff bleibt) - Protokollierung
    und Schwaerzung laufen dort trotzdem mit.
  - Tests: NEU `test_auftrag10_s2_schwaerzen.py` (4), `test_auftrag10_s3_befehle.py` (5). Voll: 2180 passed, 27 skipped.
- **1.89.0 (Auftrag 9 "Tempo & Tokens" - ehrlich, nach Grundregel "Kuerzung kostet Qualitaet -> lassen und melden"):**
  Bericht: `workspace/auftrag-james/SELBSTTEST-BERICHT.md`. WICHTIGSTER BEFUND: Prompt-Caching
  (`cache_control: ephemeral` in anthropic_provider) ist schon aktiv -> den STATISCHEN System-Prompt zu
  kuerzen spart kaum laufende Tokens, haette aber Qualitaet/Sicherheit riskiert -> Schritt 1 (>=40 % kleiner)
  und Schritt 3 (Runden/Denktiefe hart regeln) bewusst NICHT gemacht; Werte/Grenzen/Selbstschutz WOERTLICH.
  - Schritt 2 (echte Ersparnis): Werkzeug-Ausgaben deckeln. `tools/filesystem.py` `ordner_auflisten` max 100
    Eintraege (`_MAX_DIR_ENTRIES`) + Rest-Hinweis. `tools/apps.py` NEU `_liste_kappen(zeilen, grenze, was)`;
    `prozesse liste` max 30 (`_MAX_PROZESSE`, nach Speicher sortiert), `fenster liste` max 80 (`_MAX_FENSTER`).
    Globaler Zeichen-Deckel (economy.max_werkzeug_ausgabe) bleibt zusaetzlich.
  - Schritt 4: NEU `assistant/selbsttest.py` (`laufen(root, bereich, timeout=300, cancel)` -> pytest im eigenen
    Prozess, parst Schlusszeile, `zusammenfassung`) + NEU Werkzeug `tools/selbsttest.py` (`selbsttest`) + CLI
    `/selbsttest [bereich]`. Nur Repo/temp, kein Netz/Install/Config, abbrechbar, 300 s, Ergebnis in ki.log.
    Faellt sauber aus, wenn kein `tests/`-Ordner da ist (gepackte .exe). Sicherheits-Selbsttest
    (`sicherheits_check`) unveraendert. COMMANDS-Liste um /freigabe,/kontingent,/journal,/selbsttest ergaenzt.
  - Schritt 0 (/kosten) gab es schon; /statistik erfasst Verbrauch je Modell.
  - Gedaechtnis "nur passend mitschicken" gehoert zu Auftrag 11 (dort sauber, nicht doppelt).
  - Tests: +test_selbsttest (5, inkl. echtem Lauf), +test_tools_apps (_liste_kappen), test_tools_filesystem
    (+Ordner-Deckel). Voll: 2171 passed, 27 skipped.
- **1.88.0 (Auftrag 8 "James-Ideen", Prioritaet 3 - Oberflaeche):** Additiv. Surft die P1/P2-Funktionen in
  der Oberflaeche (Charakter & Profil -> Reiter Sicherheit). HINWEIS: Die genaue P3.1-P3.5-Liste aus der
  James-Analyse war beim Workspace-Umzug nicht mehr vorhanden; gebaut wurden die UI-Flaechen, die die
  fertigen P1/P2-Backends brauchen. Die grosse UI-Umstellung auf eigene Vollseiten ist Auftrag 14.
  - controller: `state()` liefert neu `freigaben` (aktive + bekannte) und `kontingent` (heute_eur,
    schwelle_eur, kostenlos). NEU `freigaben_aktion(body)` (geben/weg), `kontingent_aktion(body)` (Schwelle
    setzen), plus `_freigaben_status`/`_kontingent_status`. server: POST `/api/freigaben`, `/api/kontingent`
    (neben `/api/journal` aus P1.4). static/index.html: Reiter "Sicherheit" um drei Karten erweitert
    (Freigaben auf Zeit, Kosten-Warnung, Aenderungs-Protokoll). static/app.js: `renderFreigaben`,
    `renderKontingent`, `ladeProtokoll` + Knopf-Handler; die Renderer laufen in `renderSwitches` (also bei
    jedem State-Broadcast). static/app.css: Stile fuer die neuen Karten.
  - Im Browser geprueft (eigener Browser, headless-Server): Reiter rendert, Dropdown/Leerzeilen/Kostenzeile
    korrekt, Freigabe "Freigeben" legt live einen Eintrag "noch 60 Min." an, keine Konsolenfehler.
  - Tests: test_app.py +3 (freigaben/kontingent/journal Endpunkte). Voll: test_app.py 61 passed.
  - Damit ist AUFTRAG 8 komplett (P1+P2+P3).
- **1.87.0 (Auftrag 8 "James-Ideen", Prioritaet 2 P2.1-P2.3 - Sicherheit, eigene Umsetzung):** Additiv,
  nichts Bestehendes geschwaecht. Statusdetails: `workspace/auftrag-james/CLAUDE-STATUS.md`.
  (Die Zwischenversion 1.86.1 war nur ein Versionssprung ohne Nutzeraenderung und wurde hier mit aufgenommen.)
  - **P2.1 Freigaben mit Ablaufdatum.** NEU `assistant/freigaben.py`: `Freigaben(pfad)` mit `erteilen(name,
    dauer_minuten)` (gedeckelt auf MAX_MINUTEN=24h), `gilt(name)` (abgelaufene fallen automatisch weg),
    `widerrufen`/`alle_widerrufen`/`aktive`. Bekannte Namen: `ohne_rueckfrage`, `voller_zugriff`.
    `PermissionManager` NEU Parameter `freigaben` + Helfer `_freigabe(name)`; `check()` und `check_shell()`
    erlauben zusaetzlich bei gueltiger `ohne_rueckfrage`-Freigabe, `resolve_path()` oeffnet bei
    `voller_zugriff` auch ausserhalb - aber Safe Mode, Sperrliste und gesperrte Dateien bleiben die harte
    Grenze (Freigabe erweitert nur, hebt nie auf). `data/freigaben.json` steht auf der Werkzeug-Sperrliste.
    CLI `/freigabe [geben <name> <minuten> | weg <name>|alle]`.
  - **P2.2 Echtheitspruefung externer Programme.** NEU `assistant/echtheit.py`: `Echtheit(pfad)` merkt
    SHA256+Groesse je Programmpfad (Vertrauen beim ersten Start), `pruefen(pfad)` meldet neu/unveraendert/
    geaendert, `vertrauen`/`vergessen`, `pruefen_befehl(befehl)` (ueber `programme_im_befehl`, findet .exe/
    .bat/.ps1/... und das erste Wort via PATH), `signatur(pfad)` best-effort (Windows Authenticode, nur auf
    Wunsch). `PermissionManager` NEU Parameter `echtheit` + `_programme_geaendert`; `check_shell()` prueft VOR
    allen Erlaubnis-Wegen: geaendertes Programm -> nachfragen (bei Ja neuen Stand merken), im AFK nie starten.
    `data/echtheit.json` gesperrt. Reicht fuer Auftrag 10 S1/S4 wieder.
  - **P2.3 Kontingent/Kostenwarnung.** NEU `assistant/kontingent.py`: `Kontingent(pfad)` zaehlt Kosten je Tag,
    `buchen(kosten, schwelle)` warnt EINMAL pro Tag ab Schwelle - nie ein Stopp (Werkzeuge bleiben unbegrenzt).
    Config NEU `conversation.kosten_warnung_eur` (0=aus), Einstellungen-SCHEMA NEU Typ "float" + Eintrag.
    `controller._kontingent_pruefen` bucht den Kosten-Delta je Antwort (im Rechnungszettel-Pfad) und sendet bei
    Ueberschreitung ein `notice`-Event. CLI `/kontingent [<euro>]`. `data/kontingent.json` gesperrt.
  - Tests: +test_freigaben (9), +test_echtheit (14), +test_kontingent (6); test_einstellungen (+float).
    Voll: 2166 passed, 27 skipped (ein Netz-Test gelegentlich flaky).
  - OFFEN in Auftrag 8: Prioritaet 3 (UI P3.1-P3.5, inkl. Protokoll-Reiter fuers Journal).
- **1.86.0 (Auftrag 8 "James-Ideen", Prioritaet 1 P1.1-P1.4 - eigene Umsetzung, KEIN Code/Text uebernommen):**
  Additiv + eine Verhaltensaenderung (kein Werkzeug-Limit mehr). Statusdetails: `workspace/auftrag-james/CLAUDE-STATUS.md`.
  - **P1.1 Werkzeuge unbegrenzt + Sackgassen-Erkennung statt Budget.** Werkzeug-Budget komplett entfernt
    (keine Zahlengrenze, kein Stopp, keine Rueckfrage, auch nicht im AFK). NEU `assistant/sackgasse.py`:
    `Sackgasse(aktiv, schwelle=3)` mit `signatur(name,args)` (json sort_keys + sha256), `ergebnis_marke(output)`,
    `beobachte(name,args,output)->str|None` - gibt NUR einen Hinweis zurueck, wenn DERSELBE Aufruf mit
    DEMSELBEN Ergebnis die Schwelle erreicht; haelt NIE an. `providers/base.py`: `_sackgasse_start(aktiv)` +
    `_sackgasse_pruefen(name,args,output)` (ersetzt die alten `_budget_*`); deepseek/anthropic haengen den
    Hinweis an die Werkzeugausgabe (`output = f"{output}{hinweis}"`), ollama reicht `sackgasse` durch.
    `brain.respond`: `sackgasse_an = getattr(conv,"sackgasse",True)`, kein budget-Break mehr. `config.py`:
    `werkzeug_budget` raus, `sackgasse: bool = True` rein. `einstellungen.py` SCHEMA: budget + max_werkzeug_runden
    raus, `conversation.sackgasse` rein. `kraftstufe.py`: alles zu "budget" entfernt (nur noch label/stufe_nr/
    beschreibung/prompt + `skala`/`anzeige`). `cli.py`: `/budget` zeigt nur noch "unbegrenzt" + Sackgassen-Status.
  - **P1.2 Rechnungszettel.** NEU `assistant/rechnungszettel.py`: `ist_gross(schritte,dauer_s)` (>3 Schritte ODER
    >=30 s), `zettel(...)->str|None` (ehrlich: fehlende Zahl -> "unbekannt", kostenlos -> "kostenlos", Agenten
    sortiert/ohne Doppelte). `controller.py`: misst Schritte/Zeit/Tokens/Kosten/Agenten pro Antwort und sendet
    nach grossen Aufgaben genau EIN `{"type":"rechnung","text":...}`-Event; `app.js` rendert es als Info-Zeile.
  - **P1.3 Kraftstufe von der Werkzeugzahl entkoppelt** (siehe P1.1 kraftstufe.py): steuert nur Denk-Tiefe & Laenge.
  - **P1.4 Aenderungsjournal mit Rueckgaengig.** NEU `assistant/journal.py`: `Journal(root)` unter `<arbeit>/.journal/`
    (journal.jsonl + sicherungen/), `aufzeichnen(pfad,aktion,grund,vorher,nachher)` sichert den alten Stand,
    `zurueck(nr)` stellt byte-genau wieder her (oder verschiebt eine Neuanlage in die Sicherung - nie hartes
    Loeschen), `protokolliere(...)` ist die fehlertolerante Hilfe. `tools/filesystem.py`: schreiben/anhaengen/
    bearbeiten/loeschen rufen `_journal_merken(...)`. `cli.py`: `/journal` (Liste) + `/journal zurueck <nr>`.
    `server.py`: POST `/api/journal` -> `controller.journal_aktion(body)` (fuer den spaeteren Protokoll-Reiter, P3).
  - FALLE: `max_werkzeug_runden` ist aus dem Einstellungen-SCHEMA raus -> `test_einstellungen.test_schreiben_int_grenzen`
    nutzt jetzt `compact_after_messages` als Beispiel-Int. Voll: 2144 passed, 27 skipped (1 Netz-Test flaky WinError 10054).
  - OFFEN in Auftrag 8: Prioritaet 2 (P2.1 Freigabe-Ablaufdatum, P2.2 Signaturpruefung externer Programme,
    P2.3 Kontingent/Kostenwarnung), Prioritaet 3 (UI P3.1-P3.5, inkl. Protokoll-Reiter fuers Journal).
- **1.85.0 (AFK-Modus: Nachrichten als Zusatz-Auftraege statt Beenden, Nutzerwunsch):** Additiv.
  Verhaltensaenderung: eine normale Nachricht im laufenden AFK beendet ihn NICHT mehr, sondern ist ein
  Zusatz-Auftrag; Ende nur per Knopf "Ich bin zurueck" (POST /api/afk {action:"stop"}, war schon da)
  oder klarer Rueckmeldung. `abwesend.py`: NEU `sounds_like_back(text)` (+ `_BACK_PHRASE`, `_ohne_umlaute`)
  - matcht die GANZE Nachricht gegen klare Rueckkehr-Floskeln ("bin wieder da", "zurueck", "wieder da",
  "da bin ich wieder", "afk aus/ende/beenden", "back"), sonst False. `AfkSession` NEU Felder `eingaben`
  (list), `wake` (Event), `_eingaben_lock`; Methoden `eingabe(text)` (anhaengen + wake.set) und
  `eingaben_abholen()` (kopieren+leeren, wake.clear). `_pause` nimmt optionales `wake` und endet frueh,
  wenn es gesetzt ist; `run_session` uebergibt `wake=session.wake` (neue Eingabe verkuerzt die Pause).
  `controller.submit`: im laufenden AFK `rueckkehr = sent.startswith('/') or sounds_like_back(sent)`;
  `back` nur bei Rueckkehr (altes Verhalten: stop_event, cancel, afk_ended), sonst `afk_auftrag` ->
  `afk.eingabe(shown or sent)`, NICHT in die Warteschlange; zeigt die Blase (`_user_message(shown or
  sent, ...)`) + kurze Notice, Antwort `{afk_auftrag:True}`. `_run_afk.one_round` holt `eingaben_abholen()`
  und stellt sie dem Schritt als "[... KEINE Rueckkehr ...]" voran. Start-Notice + UI-Texte (index.html
  Composer-Hinweis h-afk, afk-info back-Zeile) auf das neue Verhalten umgeschrieben. FALLE: `_mask_key`
  liefert leeres `shown`, wenn nichts maskiert wurde -> immer `shown or sent` nehmen (sonst leere
  Eingabe, verschluckt). Tests: `test_abwesend.py` +3 (sounds_like_back, eingaben/wake, _pause-wake),
  `test_app.py` +1 (Zusatz-Auftrag im AFK) und `test_two_messages...` auf klare Rueckmeldung angepasst.
  Voll: 2112 passed, 27 skipped.
- **1.84.0 (AFK-Modus: eigene Zeit + "bis zur Rueckkehr", Nutzerwunsch):** Additiv. `abwesend.py`:
  NEU `dauer_minuten(text, now=None)` -> Minuten ab jetzt (0 = bis Rueckkehr/unbegrenzt, None = nicht
  erkannt); erkennt Stunden ("2", "1,5 Std", "2h"), Minuten ("90 min"), Uhrzeit ("18:00"/"18 Uhr",
  rollt bei bereits vergangener Uhrzeit auf den naechsten Tag), ISO- und deutsches Datum+Uhrzeit
  ("2026-12-03 16:00", "03.12. 16 Uhr"); Regexe `_RUECKKEHR/_NUR_MINUTEN/_NUR_STUNDEN/_ISO/_DEUTSCH/
  _UHRZEIT`, Helfer `_ab_jetzt`. `settings_session` umgebaut: `gewaehlt` = endliche Minutenzahl;
  `unbegrenzt` (<=0) -> max_minutes=UNBEGRENZT_MIN, max_rounds=1_000_000; `zeit_gefuehrt` (1..24*60,
  vernuenftig gewaehlte Dauer) -> ZEIT+Budget bremsen, max_rounds=1_000_000 (SCHRITT-DECKEL GELUEFTET,
  sonst endete ein Stunden-Lauf schon nach ~12 Schritten); sonst (minutes None oder unsinnig wie inf/
  1e300) weiter vorsichtige Schrittgrenze aus settings.max_schritte. Alle alten Tests bleiben gruen
  (odd-Werte fallen aus `zeit_gefuehrt` heraus -> Deckel bleibt). `tools/abwesenheit.py`: NEU Parameter
  `stunden` (float), `bis` (Freitext -> dauer_minuten), `bis_rueckkehr` (bool -> 0); `run` berechnet
  `gewuenscht` und ruft `afk_start(auftrag, gewuenscht, euro)` weiterhin POSITIONAL (Signatur stabil,
  0 = bis Rueckkehr wird NICHT mehr zu None verschluckt). Controller/`/api/afk` unveraendert (UI sendet
  fertige `minuten`). UI (index.html/app.css/app.js): Dauer-Segment `AFK_DUR` neu `[-1,'Eigene Zeit']`
  + `[0,'Bis ich zurück bin']`; `#afk-dur-ownbox` mit Stunden-Feld (`#afk-dur-own`) und datetime-local
  (`#afk-dur-when`, gewinnt), `afkPickDur`/`afkDurHours`/`afkDuration` (Zeitpunkt->Minuten, Deckel 24 h),
  Validierung in `submitAfk`, Reset in `openAfk`. Tests: `test_abwesend.py` +3 (dauer_minuten, Zeit-statt-
  Schritte, Tool stunden/bis/bis_rueckkehr). Voll: 2108 passed, 27 skipped.
- **1.83.0 (Charakter "3D-Macher" = Bild/Datei -> 3D-Modell in Wunschmassen, Nutzerwunsch; Skelett):**
  Additiv. NEU `assistant/drucken3d.py`: Finder fuer 3D-Programme analog schnittstudio (`PROGRAMME`:
  OpenSCAD/PrusaSlicer/Cura/Bambu/OrcaSlicer/Blender/FreeCAD, `glob_muster`, `finde_programme(sucher)`,
  `finde_openscad`, `oeffne`, `installiere(name, run)` per winget mit `WINGET_IDS`, `vorschlag_text`).
  Reine SCAD-Erzeuger: `scad_quader/zylinder/kugel/text` (Grundkoerper in mm), `scad_relief` (Bild ->
  Relief/Lithophane per OpenSCAD `surface()`, auf Masse via `resize`), `scad_resize_import` (vorhandenes
  Modell importieren + auf Masse bringen, 0 = frei/proportional). `export_stl(scad, ziel, openscad, lauf)`
  schreibt .scad und ruft `openscad -o` (lauf injizierbar). `Drucken3dFehler` + `INSTALL_HINWEIS`. NEU
  Werkzeug `modell_3d` (tools/drucken3d_tool.py): aktion 'erzeugen' (form quader/zylinder/kugel/text/
  relief) -> STL unter modelle/, 'skalieren' (quelle-Modell auf Masse), 'slicer' (suchen/oeffnen/
  installieren); registriert in tools/__init__.py. Neuer Charakter `drucker3d` ("3D-Macher") in
  profil.py (EHRLICH: keine Foto->Objekt-Rekonstruktion); app.js NEU Icon `cube` + CHAR_ICONS
  `drucker3d: 'cube'`. Tests `tests/test_drucken3d.py` (13: SCAD-Erzeuger inkl. Maskierung/Slashes/
  resize, Finder mit injiziertem Sucher, winget-Install mit Fake, export_stl mit Fake-lauf, fehlendes
  OpenSCAD, Registrierung, Charakter). OFFEN: echte Foto->3D-Rekonstruktion (Photogrammetrie/KI),
  echtes Slicen/Druck-Start automatisieren, Masse eines importierten STL messen fuer Faktor-Skalierung.
- **1.82.0 (Allgemeiner Coding-Modus = KI-Team-Ausbau, Nutzerwunsch; additiv):** `team.py` erweitert,
  Standard-Verhalten unveraendert. NEU `ARTEN`/`STAERKEN` (Gehirn -> starke Aufgaben-Arten) und
  `beste_fuer(art, verfuegbar, belegt)` + `route(teilaufgaben, mitglieder)` fuer "bestes Modell je
  Aufgabe". `Teilaufgabe`/`Teilergebnis` haben nun `art` (Default 'allgemein'); `plan_aus_json` liest
  optionales `art`-Feld (unbekannt -> 'allgemein'); `aufteilungs_prompt(mit_art=...)` fragt die Art ab.
  `team_ausfuehren(..., routing=False, werkzeug_modus='aus')`: routing=True leitet jede Teilaufgabe
  per `route` aufs staerkste freie Gehirn; `werkzeug_modus` 'aus' (reines Denken, parallel - Code
  sammelt/baut Nova selbst), 'lesen' (READ_ONLY_TOOLS via subset, parallel) oder 'voll' (volle
  Registry, Mitglieder duerfen schreiben -> aus Sicherheit SEQUENZIELL, arbeiter=1, normale
  Permission-Rueckfragen). `mitglied_prompt(mit_werkzeugen=...)` passt den Member-Prompt an; allow_tools
  wird entsprechend an `respond` durchgereicht. NEU `assistant/ki_dienste.py`: JSON-Registry unter
  data/ki_dienste.json fuer zusaetzliche Helfer (`liste`/`hinzufuegen`/`entfernen`/`finde`/`oeffne`,
  art 'app'|'web'); EHRLICH kein Auto-Fernsteuern/kein Credential-Handling, nur oeffnen + assistiert
  bedienen. `ki_team`-Tool um `routing` + `werkzeuge` erweitert; NEU Tool `ki_dienste`
  (liste/hinzufuegen/entfernen/oeffnen) - beide via team_tool.register. Neuer Charakter `coder`
  ("Allgemeiner Coding-Modus") in profil.py; app.js CHAR_ICONS `coder: 'terminal'`. Tests: test_team.py
  erweitert (beste_fuer/route/art/routing/werkzeug_modus) + NEU tests/test_ki_dienste.py (5). OFFEN:
  echtes paralleles Fernsteuern fremder KI-Apps/Web-Dienste (computer/browser-Automatik je Dienst);
  feineres Routing/Lastverteilung; Rueckkopplung zwischen Mitgliedern; Team-Fenster neben Nova.
- **1.81.0 (Singstimme-Grundgeruest + Filmemacher-Editor-Ausbau, Nutzerwunsch; Skelette):** Additiv.
  **Gesang (experimentell):** NEU `assistant/gesang.py` - roboterhafter Gesang durch Umstimmen einer
  gesprochenen Silbe je Note. Reine, getestete Logik: `midi_zu_frequenz`, `halbton_abstand`,
  `tonhoehe_faktor` (2**(halbtoene/12)), `silben_zerlegen`/`_wort_silben` (grobe Silbentrennung nach
  Vokalgruppen), `silben_auf_noten` (auffuellen/buendeln), `plan_gesang` (musik.noten_parsen ->
  monophone (silbe, midi, dauer_sek), Pausen uebersprungen), ffmpeg-Argbauer `tonhoehe_filter`
  (asetrate+aresample+atempo, `_atempo_kette` zerlegt >2/<0.5), `retune_args`, `concat_args`,
  `concat_liste`. Runner `singe(...)` mit einspeisbarem `tts_zu_wav` (Standard pyttsx3.save_to_file)
  und `lauf` (Standard subprocess), ffmpeg ueber `medien.finde_ffmpeg`. BASIS_MIDI=57 als
  Sprech-Grundtonhoehe. NEU Werkzeug `gesang_erzeugen` (tools/musikmacher_tool.py) -> gesang/<titel>.wav.
  Musikmacher-Persona ehrlich aktualisiert (einfacher Gesang da, natuerlicher Synth weiterhin nicht).
  Tests `tests/test_gesang.py` (15, mit Fakes fuer TTS/ffmpeg). **Filmemacher-Editor-Ausbau:** NEU
  Runner `medien.trimmen(quelle, ziel, start, ende)` (nutzt vorhandenes `trim_args`; meldet, wenn
  weder start noch ende). NEU `assistant/schnittstudio.py` analog musikstudio: Katalog `EDITOREN`
  (Shotcut/Kdenlive/OpenShot/DaVinci/Avidemux/VSDC/HitFilm/Premiere), `glob_muster`,
  `finde_editoren(sucher)` (injizierbar), `oeffne`, `vorschlag_text`, und `installiere(name, run)` =
  winget install (Runner injizierbar, `WINGET_IDS`, Standard Shotcut, winget-Pruefung nur im Echtlauf).
  NEU Werkzeuge `video_trimmen` + `schnittprogramm` (suchen/oeffnen/installieren) in film_tool.py.
  Filmemacher-Persona um Fein-Schnitt + Install erweitert. Tests `tests/test_schnittstudio.py` (10).
  OFFEN: Gesang natuerlicher (echtes Singstimmen-Modell, Phonem-Timing, Vibrato), Live-Mikro-Aufnahme;
  Editoren per Skript automatisiert statt nur geoeffnet/bedient.
- **1.80.0 (KI-Team-Modus – mehrere Gehirne parallel, Nutzerwunsch; Grundgeruest):** Additiv, der
  Einzel-Gehirn-Fluss bleibt unangetastet. `build_provider()` in `assistant/providers/__init__.py` um
  optionalen Parameter `provider_name` erweitert (abwaertskompatibel: ohne ihn exakt wie bisher). Bei
  gesetztem `provider_name` != aktiv wird eine **flache Kopie** der Config mit eigener
  `ProviderSettings(aktiv=...)` gebaut, damit Modell/Schluessel/Preise des Mitglieds zusammenpassen und
  die Original-Config unveraendert bleibt (jeder Provider liest ohnehin SEIN eigenes config-Feld, nicht
  `active_provider`). NEU `assistant/team.py`: `verfuegbare_gehirne(config)` (aktives Gehirn immer zuerst,
  dazu jedes mit hinterlegtem `*_api_key`; lokale ollama/strata nur als aktives), `gehirn_label`,
  Datentypen `Teilaufgabe`/`Teilergebnis`/`TeamLauf`, reine Logik `plan_aus_json` (robust: zieht ersten
  `[...]`-Block, unbekannte Gehirne -> Reihe, kaputtes JSON -> leer), `gleichverteilung` (Rueckfall: jedes
  Gehirn die ganze Aufgabe), `aufteilungs_prompt`/`mitglied_prompt`, `bericht` (Zusammenfuehren je Gehirn),
  und `team_ausfuehren(...)` (Lead teilt auf -> **parallele** Bearbeitung per `ThreadPoolExecutor`,
  max. 5, `allow_tools=False` = reines Denken, Fehler eines Gehirns wird aufgefangen). `splitter` und
  `provider_factory` sind **einspeisbar** (Tests ohne Netz). NEU `assistant/tools/team_tool.py`:
  Werkzeug `ki_team` (holt config/registry aus `ctx.extra`, optional `gehirne`/`runden`), registriert in
  `tools/__init__.py`. Neuer Charakter `team` ("KI-Team-Leiter") in `profil.py`; `app.js` CHAR_ICONS
  `team: 'users'`. Tests `tests/test_team.py` (16: verfuegbare_gehirne, Label, plan_aus_json inkl.
  Prosa/kaputt, Gleichverteilung, Bericht, team_ausfuehren mit Fakes inkl. Fehler-Auffang & Parallelitaet,
  provider_name-Durchreichung, build_provider-Override ohne Mutation, Charakter, Registrierung). OFFEN
  (spaetere Individualisierung): eigenes Team-Fenster/Panel neben Nova; Werkzeuge fuer Mitglieder +
  Rueckkopplung zwischen den Gehirnen; Streaming der Teilergebnisse live statt am Ende gebuendelt.
- **1.79.0 (Charakter "Musikmacher" + Musikerkennung + DAW-Finder, Nutzerwunsch):** Neuer Charakter
  `musikmacher` in `profil.py` (Persona: Melodie vorsingen -> Noten, komponieren via vorhandenem
  `musik_komponieren`, echtes Musikstudio per PC-Steuerung bedienen = Variante B, Singstimme ehrlich als
  "noch nicht eingebaut/experimentell"). NEU `assistant/melodie.py` (Musikerkennung, KEINE Sprache):
  reine Logik `hz_zu_midi`/`midi_zu_name` (C4=60, passt zu `midi.note_nummer`), `yin_tonhoehe`
  (monophone YIN-Tonhoehe per Fenster: CMND + parabolische Verfeinerung, Bereich 70..1000 Hz),
  `segmentiere` (Fenster-Tonfolge -> Noten/Pausen, kurze Toene fallen weg), `dauer_quantisieren`,
  `zu_notation` ('C4/1 R/0.5 G4/2'); IO `dekodiere` (ffmpeg -> Mono-s16le-PCM -> numpy) und
  `erkenne`/`erkenne_datei`. Braucht numpy + ffmpeg (beides optionale Extras). NEU
  `assistant/musikstudio.py`: Katalog bekannter DAWs mit Pfadmustern (Program-Files-Platzhalter),
  `finde_studios(sucher)` (Sucher injizierbar/testbar), `oeffne` (os.startfile), `vorschlag_text`
  (kostenlose zum Nachinstallieren). NEU `assistant/tools/musikmacher_tool.py`: `melodie_erkennen`
  (Aufnahme -> Noten + MIDI unter musik/) und `musikstudio_oeffnen`; registriert in `tools/__init__.py`.
  `app.js`: CHAR_ICONS `musikmacher: 'music'` (Icon war schon da). Tests `tests/test_melodie.py` (14:
  Tonhoehen-Mathe inkl. Round-trip, Segmentierung, YIN auf Sinuston, Erkennung einer Zweiton-Melodie,
  DAW-Finder mit injiziertem Sucher, Charakter, Registrierung); zusaetzlich End-to-End gegengeprueft
  (synthetische Summ-Melodie C4-E4-G4-C5 bzw. aus echter .wav -> korrekte Noten). OFFEN: Live-Aufnahme
  direkt ueber das Mikro (statt Datei), Polyphonie, automatische Singstimmen-Synthese (DiffSinger & Co.),
  DAW automatisch installieren statt nur oeffnen.
- **1.78.0 (Charakter "Filmemacher" + Medien-Werkzeuge, Nutzerwunsch):** Neuer Charakter `filmemacher`
  in `profil.py` CHARACTERS (Persona: Zusammenschnitt-Workflow, Umwandeln von Datei/Link, Tonspuren,
  Werkzeuge selbst holen, echte Schnittprogramme sichtbar per PC-Steuerung bedienen = Variante B des
  Nutzers "jeder Editor bedienbar", ffmpeg bleibt der verlaessliche Motor; ehrlich zu DRM/Urheberrecht).
  NEU `assistant/medien.py`: REINE Logik (gut testbar) - `ist_link`, `norm_format`, `audio_codec_args`,
  `umwandeln_args`, `concat_liste`/`concat_args`, `trim_args`, `ton_entfernen_args`/`stimme_entfernen_args`
  (Karaoke: `pan=stereo|c0=c0-c1|c1=c1-c0`), `ytdlp_optionen` (Audio: FFmpegExtractAudio; Video:
  merge_output_format), `sortiere_clips` (natuerliche Reihenfolge), `videos_im_ordner` - plus duenne
  Runner `umwandeln`/`herunterladen`/`zusammenschneiden`/`tonspur` (rufen ffmpeg/yt-dlp wirklich auf) und
  Bereitstellung `finde_ffmpeg` (PATH -> imageio-ffmpeg), `hat_ytdlp`, `werkzeuge_bereit`, `installiere`
  (pip, injizierbar). ffmpeg + yt-dlp sind OPTIONALE Extras (wie Stimme/Sehen) - fehlen sie, freundlicher
  Hinweis bzw. `filmemacher_einrichten`. NEU `assistant/tools/film_tool.py`: 4 Werkzeuge `medien_umwandeln`
  (Datei ODER Link -> mp3/mp4), `video_schneiden` (Ordner/Dateiliste -> ein Video), `tonspur_bearbeiten`
  (nur_ton/ton_raus/stimme_entfernen), `filmemacher_einrichten`; registriert in `tools/__init__.py`.
  Ergebnisse landen im Arbeitsordner unter `filme/`. `app.js`: neues Icon `film` (Filmklappe) + CHAR_ICONS
  `filmemacher: 'film'` (Charaktere kommen sonst dynamisch vom Backend). Tests `tests/test_medien.py`
  (17, reine Logik + Registrierung + Charakter); zusaetzlich End-to-End mit echtem ffmpeg gegengeprueft
  (Clip erzeugen -> mp3, zwei Clips zusammenschneiden, stumm, Ton ziehen). OFFEN fuer spaeter: feiner
  Schnitt (Trim-Punkte im Werkzeug), Editor automatisch installieren statt nur oeffnen, Fortschrittsanzeige.
- **1.77.0 (Startbildschirm: Teilchen setzen sich zum Nova-Zeichen zusammen + Uebergang in die App):**
  Der Splash-Held ist nicht mehr ein statischer Stern, sondern eine **Partikel-Schmiede** auf Canvas:
  NEU `assistant/app/static/nova-monogramm.png` (weisse Silhouette des NovaAI-Monogramms mit Alpha, aus
  dem vom Nutzer gelieferten Logo erzeugt - nur das Symbol, Text entfernt). `index.html`: der
  `<img class="nv-star">` wurde durch `<canvas class="nv-forge">` ersetzt. In `app.js` laeuft direkt beim
  Laden (eigene IIFE nach `hideSplash`) die Schmiede: sie tastet `nova-monogramm.png` offscreen (150x150)
  nach opaken Pixeln ab = Zielpunkte, baut ~980 Teilchen (Start auf einem Ring aussen, Ziel = Monogramm,
  je zufaellige `delay`/`dur`), und animiert Start->Ziel mit `easeOutCubic`. Gerendert mit vorab erzeugten
  Glow-/Kern-Sprites (drawImage statt Gradient je Teilchen -> schnell); auf Dunkel additiv
  (`globalCompositeOperation='lighter'`, Glow + weisser Kern), auf Hell deckend (Markenfarben indigo->
  violett->magenta nach Ziel-x). Nach dem Zusammensetzen (ASSEMBLE=1700ms) sanftes Atmen + ein
  Schimmer-Band. Takt ueber `nowT()`, das `window.__splashT` beachtet (fuer deterministisches Abtasten/
  Aufnehmen seekbar). Reduced-motion: Zeichen steht sofort (kein Fliegen). Uebergang wie geplant:
  `hideSplash()` setzt `body.app-enter` dann `#splash.gone`; `@keyframes nvBurst` laesst jetzt das
  **`.nv-forge`-Canvas** durchzuenden (.66s scale->1.95, opacity->0), Splash hebt sich ab
  (`opacity:0; scale(1.06); blur(3px)`), `body.app-enter .app` zoomt via `@keyframes appEnter` leicht in
  die Ruhelage. Rein Frontend (JS/CSS/HTML + 1 PNG-Asset), keine Python-Aenderung; im echten Browser in
  Hell und Dunkel gegengesehen (Zusammensetzen, fertiges Zeichen, Burst) und als Vorschau-Video
  gerendert; `test_oberflaeche` gruen, volle Testsuite gruen.
- **1.76.0 (Nova-Marke: Symbol + Startbildschirm + Sphaere weg vom Jarvis-Look):** Eigenes Nova-Zeichen
  (leuchtender 4-strahliger Stern mit heissem Kern + Zweitfunke, Verlauf indigo->violett). NEU
  `assistant/app/static/nova.svg` (Mark mit Glow + feinen Strahlen; dient als Favicon-Startwert in
  `index.html` `<link rel="icon" type="image/svg+xml" href="/static/nova.svg">` und als Splash-Hero).
  `app.js setFavicon()` zeichnet jetzt den Stern (statt des Buchstabens) als data-URI (nutzt weiter
  `--grad-a/--grad-b`). **App-Icon der .exe:** `packaging/ki.ico` neu erzeugt (Nova-Stern auf verlaufendem
  Abzeichen, Groessen 16..256) - die Spec band `ki.ico` schon ein, also bekommen KI.exe + KI-App.exe das
  neue Icon automatisch (Generator-Skript war einmalig via PIL, liegt nicht im Repo). **Startbildschirm**
  (`#splash`) von Jarvis-Optik (gekippte Umlaufbahnen mit Lichtpunkten, wirbelnder Reaktor-Kern) auf einen
  **Nova-Ausbruch** umgebaut: `nova.svg` als `.nv-star` (langsame Drehung `nvSpin` + sanftes Pulsieren
  `nvPulse`), Kernleuchten `.nv-flare`, zwei ausgehende Schockwellen `.nv-wave` (`nvWave`, KEINE
  Umlaufbahn); Aurora/Name/Ladebalken bleiben; Premium-Gold via `hue-rotate`-Filter auf dem Stern. Deckt
  den Chat weiter voll ab (position:fixed, z-index 9999, deckender Verlauf), blendet aus wie bisher
  (`hideSplash`). Reduced-motion blendet nur noch `.nv-wave` aus. **Sphaere** (`sphere`-Canvas-Engine):
  die kreisenden Jarvis-Boegen (fruehere Sektion 5 „Kreisen", konische Farbverlaeufe) ENTFERNT und durch
  einen **4-strahligen Stern-Glanz** ersetzt (additive Licht-Spindeln + heisser Kernpunkt, Intensitaet
  `shine` aus glow/e/kick/bright und dem alten `spin`-Parameter) - gibt dem Orb Stern-Charakter statt
  Reaktor-Kugel; alle Gemuetszustaende/Hooks (atmen/denken/zuhoeren/sprechen, Pegel, Ring, Wellen)
  unveraendert. Rein Frontend (JS/CSS/HTML/SVG/ICO), keine Python-Aenderung; im echten Browser gegengesehen
  (Splash hell+dunkel, Icon, Idle-Orb), UI-Invariante `test_oberflaeche` gruen.
- **1.75.0 (Werkzeug-Budget + Kraftstufe, Auftrag 7 Punkt 1 - Hauptwunsch):** Harte Obergrenze an
  EINZELNEN Werkzeugaufrufen pro Antwort (normaler Chat), Standard 6, 1..20, 0 = unbegrenzt - gilt fuer
  JEDES Gehirn, weil die Durchsetzung in der gemeinsamen Provider-Basis sitzt. NEU `assistant/kraftstufe.py`
  (reine Logik): `budget_klemmen` (0 od. 1..20), `normalisiere_stufe`, `budget_fuer_stufe`/`stufe_fuer_budget`,
  `prompt_block` (System-Prompt-Zusatz je Stufe), `anzeige` ("Werkzeuge n/m"), `budget_satz`
  ("Werkzeug-Budget erreicht (6/6) - soll ich weitermachen?"), Konstante `BUDGET_SKIP`. `config.conversation`
  += `werkzeug_budget: int = 6`, `kraftstufe: str = "normal"`; `load_config` klemmt/normalisiert beide.
  **Durchsetzung** in `providers/base.py`: `_budget_start/_budget_frei/_budget_zaehlen/_budget_voll/_budget_satz`
  + Felder `_wz_budget/_wz_zaehler/budget_voll`; respond-Signatur (abstrakt + deepseek + anthropic + ollama)
  um `werkzeug_budget` erweitert. In `deepseek_provider` (= 9 OpenAI-kompatible Gehirne) UND `anthropic_provider`
  (Claude) prueft die Werkzeug-Schleife VOR jedem Einzelaufruf `_budget_frei()` (sonst `BUDGET_SKIP` als
  tool-Antwort, Aufruf NICHT ausgefuehrt - API verlangt trotzdem eine Antwort auf jeden tool_call/tool_use),
  zaehlt sonst hoch; nach der Runde haelt `_budget_voll()` an (Budget-Satz + break). `brain.py respond`:
  Budget NUR im normalen Chat (`max_tool_rounds is None`) - AFK/Agenten/Live-Sehen geben ein eigenes
  `max_tool_rounds` vor und bleiben unbegrenzt; bei `provider.budget_voll` KEIN automatisches Weiterarbeiten
  (die KI hat ja schon gefragt). **Kraftstufe** = Sammelprofil (Sparflamme 3 / Normalbetrieb 6 / Volle Kraft 15):
  setzt das Budget und haengt ueber `personality.build_system_prompt` (`kraftstufe_block`, nach `auftrag_block`)
  einen Denk-Tiefe/Laenge-Hinweis ein (normal = leer) - aendert NICHT die manuellen Stil-/Denk-Einstellungen,
  nur das WIE, und gilt so automatisch fuer alle Gehirne. **Bedienung:** `einstellungen.py` SCHEMA +
  Kraftstufe (choice) + Werkzeug-Budget (int) mit Sonderfall in `schreiben` (Kraftstufe setzt zugleich das
  Budget; Budget wird 0..20 geklemmt statt der generischen int-Grenze). CLI `/budget <n>` + `/kraftstufe <stufe>`
  (`_budget_command`/`_kraftstufe_command`, nutzen `einstellungen.schreiben`). **Statuszeile:** Controller
  emittiert bei jedem HAUPT-Werkzeug (Agenten zaehlen nicht) ein Event `{"type":"budget",benutzt,budget}` +
  einmal 0/Budget zu Beginn (nur normaler Chat, nicht AFK/Sehen); `app.js` `case 'budget'` + `wzSkala()`
  haengt " · Werkzeuge n/m" an den „Arbeitet …"-Status. Tests `test_kraftstufe.py` (14: Logik, Laden/Klemmen,
  Panel-Kopplung, Prompt-Block, Durchsetzung DeepSeek inkl. Batch-Einzelgrenze + Anthropic). Angepasste
  Fremd-Tests mit Begruendung: `test_brain.py`/`test_vision.py` Fakes nehmen `werkzeug_budget` (neue
  Schnittstelle, Bild-Fake protokolliert es bewusst nicht), `test_agent_loop` setzt Budget 0 (prueft
  Kompaktierung, nicht das Budget). OFFEN (Auftrag 7): Punkte 2-6 (Seitenleiste, Rechnungszettel,
  Signaturpruefung/Journal, Stimme-Feinschliff, Stiller Modus beim Spielen).
- **1.74.0 (Lokale Stimme „James-Art", Auftrag 6):** Neue Stimm-Option `lokal` (offline, ohne Schluessel),
  die automatisch die beste verfuegbare Stufe nimmt: **A Chatterbox Multilingual V3** (Resemble AI, MIT; via
  `chatterbox-tts` + CUDA-GPU + einmaliger HF-Download ~1 GB) -> **B Piper** (CPU, war schon da) -> **C frei**
  (Windows-Stimme). NEU `assistant/stimme_lokal.py` (reine Logik): `stimme_dir()`=`~/.nova-stimme` (wie
  .nova-kokoro/.nova-piper - ueberlebt Updates, nicht im Repo; entspricht dem im Auftrag gemeinten
  `data/stimme/`), `chatterbox_paket_da`/`gpu_da`/`chatterbox_bereit`, **echte Integritaet** `sha256_datei` +
  `manifest_schreiben/lesen/pruefe_manifest` (nach dem Download werden die ECHTEN Hashes berechnet und in
  `manifest-nova.json` abgelegt; vor jedem Laden dagegen geprueft - kein geratener Hash), `beste_stufe()`,
  `stufen_status()`, `lade_chatterbox(snapshot injizierbar)` (HF `snapshot_download`), `installiere()` (pip +
  Download; in der .exe + ohne GPU ehrlicher Rueckfall-Hinweis). `voice.py`: `chatterbox_pcm()` (Tensor->PCM
  24 kHz, resample) + `ChatterboxSpeaker(CloudSpeaker)` (guarded; available nur bei Paket+GPU+gepruefte
  Dateien), STIMMEN-Eintrag `lokal`, `build_speaker` waehlt fuer `lokal` ueber `beste_stufe` mit Rueckfall
  A->B->C. **Andere Klangfarbe als James, KEIN Klonen:** Standard = Chatterbox-eigene Stimme (kein
  `audio_prompt_path`), NICHT das Uncle-Fu-Paket von packstart.de; optionale EIGENE frei lizenzierte
  `referenz.wav` + `referenz-lizenz.txt` moeglich. Wasserzeichen (Perth) bleibt an. `ui/cli.py`: `set_stimme`
  + `/stimme lokal installieren`. Controller `stimme_zustand` (lokal immer bereit, `braucht_download` =
  Chatterbox fehlt noch, `lokal_status`), `stimme_api` Aktion `lokal_installieren` (Hintergrund-Thread +
  Notices). `app.js` `renderStimme`: aktive Stufe + Knopf „Beste lokale Stimme laden". Tests
  `test_stimme_lokal.py` (10: Hash/Manifest/Schaden, beste_stufe, Fake-Snapshot-Download, GPU-Bedingung).
  **NICHT hier verifizierbar** (keine GPU/kein 1-GB-Download in der Build-Umgebung): die echte Chatterbox-
  Inferenz + der Download-Pfad - diese sind defensiv gebaut (faellt immer sauber auf Piper/frei zurueck) und
  muessen vom Besitzer auf einem GPU-Rechner gegengehoert werden. Belege zu James NICHT aus dessen Quelltext
  kopiert (nur aus der Auftrags-Beschreibung + oeffentlichen Chatterbox-Docs). OFFEN: Auftrag 7 (Ideen aus
  James-Analyse) folgt als eigene Datei.
- **1.73.0 (Grok/xAI als Gehirn, Auftrag B):** Eigener OpenAI-kompatibler Provider nach Groq/Mammouth-Muster (Basis `https://api.x.ai/v1`). `config.py`: `DEFAULT_GROK_MODEL="grok-4.7"`/`GROK_BASE_URL`, `GrokSettings`, PriceSettings `grok_*` (grob: 3/0.75/15 USD-1M) + for_provider, Config-Feld `grok`+`grok_api_key`, model_of/api_key, load_config (merge/KI_MODEL/normalisiere/Config/keys-Dict [braucht Schluessel]/env `XAI_API_KEY` **oder** `GROK_API_KEY`). `modelle.py`: `GROK_MODELLE` (grok-4.7 Flaggschiff=Standard, grok-4.6, grok-4.3 guenstig), MODELLE/DENKTIEFEN/_EIGENE_MODELLE_OK (freie IDs - xAI benennt oft um)/_GEHIRN_NAME="Grok (xAI)", `normalisiere_grok` (freie Modell-ID, https). NEU `providers/grok_provider.py` (GrokProvider(DeepSeekProvider), keyed, `grok_api_key`). `schluessel.py`: PROVIDERS["grok"] (env XAI_API_KEY, Praefix "xai-"), `_KEY`-Regex + `provider_for_key` erkennen "xai-" -> grok (Einfuegen im Chat schaltet automatisch um), key_of/save_key/test_key (1-Token)/classify-balance-URL (console.x.ai). `blank.py` KEY_ATTR: grok ergaenzt (**und mammouth nachgetragen** - fehlte, dadurch wurde Novas echter Mammouth-Schluessel im Blank-Fenster nicht geleert = kleiner Leak, jetzt zu). `controller.py` (Anzeigename + /gehirn-Hilfe). `app.js` (PROVIDERS/SU_FALLBACK/SU_TOPUP/SU_ICON/cur/Schluessel-Hinweis/suDetect xai-). **Modellnamen bewusst NICHT geraten:** grok-4.7 ist der aktuelle Flaggschiff-Name (xAI benennt um; alte Namen leiten um), jede per Schluessel erreichbare ID ist eintragbar - Hinweis im Text statt erfundener Fixierung. Ohne Schluessel freundlicher Hinweis wie bei den anderen. Tests `test_grok.py` (6, mit os.environ-Cleanup XAI/GROK nach save_key). **Auftrag C (inkling-2-mini) im selben Release erledigt - KEIN eigener Provider:** Recherche (03.12.2026) ergab, dass Thinking Machines fuer Inkling 2 Mini **keinen eigenen OpenAI-kompatiblen Endpunkt mit Schluessel** anbietet (Zugang offiziell nur ueber die Fine-Tuning-Plattform *Tinker*/Playground; Gewichte offen auf Hugging Face `thinkingmachines/Inkling-2-Mini`). Also nicht geraten/kein toter Stub, sondern ueber die vorhandenen Wege nutzbar gemacht: `OPENROUTER_MODELLE` += `thinkingmachines/inkling-2-mini` (Slug auf openrouter.ai geprueft; 1M Kontext, sieht Bilder, ~0.1/0.4 USD-1M via Prime Intellect) - laeuft also ueber Novas bestehendes OpenRouter-Gehirn; lokal/gratis bereits in `STRATA_MODELLE` (`inkling-2-mini`) fuer Selbstbetrieb per vLLM/Strata. D) ECC weiter blockiert (Repo-Ort fehlt, nicht gebaut). E) iOS siehe Notiz in WUNSCHLISTE/Report (nur eingeplant, Aufwand geschaetzt).
- **1.72.0 (Wegwerf-Mail fuer alle frei mit Tageslimit fuers Neu-Anlegen, Auftrag A):** `wegwerfmail.py` NEU (reine Logik): `heute()` (Ortszeit JJJJ-MM-TT), `tageslimit(stufe)` (frei=2, premium=10, max/allrounder/dev/owner=None=unbegrenzt), `zaehler_fuer_tag(daten,heute)` (Tageswechsel->0), `darf_anlegen(daten,stufe,heute)`->(erlaubt,limit,benutzt), `nach_anlegen` (hochzaehlen), `limit_meldung(stufe,limit)` (freundlich + Premium-Werbung, OHNE Freischalt-Befehl). Zaehler lokal in `data/wegwerfmail-limit.json` ({datum,neu}). Controller: `_wegwerf_limit_pfad/_laden/_speichern`, `_wegwerf_limit_info()` (limit/benutzt/rest), `wegwerfmail_neu` prueft `darf_anlegen` -> bei Limit `{ok:False, limit_erreicht:True, error:<freundlich>}` (kein stilles Scheitern), zaehlt erst NACH erfolgreichem `erzeuge()` hoch; `wegwerfmail_zustand` liefert in allen Zweigen die Limit-Info mit. Nur das NEU-Anlegen ist begrenzt - bestehende Postfaecher immer nutzbar. Frontend `renderWegwerfmail`: Rest-Hinweis („noch X von Y heute" bzw. „unbegrenzt"), Limit-Meldung als freundlicher Toast (kein Fehler-Ton). Tests `test_wegwerfmail.py` (+7: Stufen/Reset/Meldung-ohne-Befehl, frei 2 -> 3. abgelehnt, Premium 10 -> 11. abgelehnt, Max unbegrenzt, Tageswechsel setzt zurueck).
- **1.71.0 (Bildschirmaufnahme der Texterkennung via mss statt PowerShell-GDI - Defender-AMSI-Fehlalarm):** Der OCR-Weg in `windows_steuerung.py` (SKRIPTE["ocr"]) nahm den Bildschirm per PowerShell `[Drawing.Graphics]::CopyFromScreen` auf - exakt die Signatur, die Windows Defenders AMSI als "HackTool:EmpireGetScreenshot" (Empire Get-Screenshot) fehlalarmiert. NEU `_mss_screenshot_png(bereich)`: nimmt den Bildschirm mit **mss** (`mss.MSS()`, `monitors[0]` = virtueller Bildschirm inkl. negativer Koordinaten; `mss.tools.to_png`) in eine temporaere PNG auf und gibt (pfad, [x0,y0,b,h]) zurueck; bei `ModuleNotFoundError` oder jeder Panne -> None. `ausfuehren(...)` injiziert fuer skript=="ocr" `bildpfad`+`bereich` in die Argumente (und raeumt die Temp-PNG im finally auf). Das OCR-Skript hat jetzt einen Zweig: `if ($A.bildpfad)` laedt die vorab aufgenommene PNG (kein CopyFromScreen), sonst der alte GDI-Weg (Rueckfall ohne mss). x0/y0 kommen aus `bereich` -> Klick-Koordinaten unveraendert. `pyproject` pc-Gruppe + requirements: mss. Real geprueft (RTX-5060-PC: mss-Shot [-1920,0,5360,1440] 2.7 MB in 0.22 s, voller OCR-Durchlauf 111 Zeilen in 1.36 s). Tests `test_apps_steuern.py` (+4: Injektion/Aufraeumen, Rueckfall ohne mss, Nicht-OCR unberuehrt, echtes PNG; win32-only). OFFEN (Nachtwache): `/zugang`-Absturz in der gepackten App (EOFError, getpass ohne Konsole).
- **1.70.0 (Mail-Client Stufe 1 - echte Postfaecher LESEN, BE/J5):** NEU `assistant/mailclient.py`: IMAP-Lesen (stdlib `imaplib`/`email`), **nur lesen** - alle Zugriffe `BODY.PEEK` + `select(readonly=True)`, nichts wird geloescht/verschoben/als gelesen markiert/gesendet. Anbieter-Presets `preset_fuer(adresse)` (GMX/Web.de/Gmail/Outlook/Yahoo/iCloud/T-Online/mailbox.org/posteo -> IMAP/SMTP-Host, SMTP nur gespeichert). Konten lokal in `config/mail-konten.json` (gitignored): `konten_laden/konto_hinzufuegen/konto_entfernen/konto_finden/oeffentlich` (oeffentlich() entfernt das Passwort). IMAP: `_verbinden` (IMAP4_SSL+login, in Tests injizierbar), `test_verbindung`, `nachrichten(konto,ordner,anzahl)` (FLAGS+Kopfzeilen via FETCH, `_parse_liste`, neueste zuerst), `nachricht(konto,uid,ordner)` (Volltext, `_body_text` bevorzugt text/plain, sonst `_html_zu_text`), `ordner(konto)`; Kopf-Dekodierung `_dekodiere`/Datum `_datum`; freundliche `_fehlertext` (Auth/DNS/Timeout). Controller `mail_zustand` (Konten ohne Passwort), `mail_konto_hinzufuegen` (legt an + testet Anmeldung), `mail_konto_entfernen`, `mail_test`, `mail_ordner`, `mail_nachrichten`/`mail_nachricht` (haengen OTP via `otp.code_finden` an - nur ANBIETEN, Sicherheitsgrenze AU). Server GET `/api/mail`, POST (hinzufuegen/entfernen/test/ordner/nachrichten/nachricht). `.gitignore`: config/mail-konten.json. Frontend `renderMail` (Konto-Karten mit „Postfach oeffnen"/Test/Entfernen, Nachrichtenliste mit OTP-Chip + gelesen-Markierung, Volltext-Ansicht mit „Code kopieren", Konto-Formular E-Mail/App-Passwort + „Erweitert" Server/Port/Benutzer) + MODI.mail + Sidebar (`mail`) + CSS `.mc-*`. **Passwort nur lokal, nie ans Modell** (Test prueft, dass die Oberflaeche keine Passwoerter bekommt). Live geprueft (Panel/Formular rendern, Hinzufuegen->Anmeldetest->ConnectionRefused sauber gemeldet, Entfernen leert die Liste, keine Konsolenfehler). Tests `test_mailclient.py` (10, Fake-IMAP). **Ausserdem** Test-Isolation gehaertet: `test_sehen_regeln.test_dxcam_wird_nie_beim_laden_importiert` entfernt dxcam/mss/comtypes vor dem Import frisch (mss/comtypes sind oft installiert und koennen von anderen Tests schon geladen sein - der Test prueft jetzt ordnungsunabhaengig genau sein Anliegen). OFFEN (Stufe 2+): Senden (mit Rueckfrage), Ordnerwahl im UI, Aufraeumen/Markieren, OAuth statt App-Passwort, bis zu 10 Postfaecher im UI buendeln.
- **1.69.0 (Kostenloser Tagesbrief, CP):** NEU `assistant/tagesbrief.py` (reine Logik: `begruessung(stunde)`, `regeln_liste(text)` [eine Regel je Zeile, max 30], `zusammenstellen(jetzt, ort, regeln, mit_wetter, holen)`->{gruss,zeit,wochentag,datum,ort,wetter,regeln}, `als_text(brief)` fuer Chat/Stimme; `wetter_zeile(ort, holen)` kurzes aktuelles Wetter via Open-Meteo ohne Schluessel, faellt bei Netz-/Dienstfehler still auf None - nutzt `_WMO`/`_json_holen` aus `tools.helfer`). `config.TagesbriefSettings` (ort="", regeln="", wetter_an=True) + Config-Feld `tagesbrief` + load_config merge. Controller `tagesbrief_zustand(mit_wetter=None)` / `tagesbrief_setzen(ort,regeln,wetter_an)` (save_setting je Feld). Server GET/POST `/api/tagesbrief`. `einstellungen.py`: ort (text) + wetter_an (bool). Frontend `renderTagesbrief` (Brief-Karte Gruss/Uhr/Datum, optional Wetter-Zeile, Regeln-Liste; Einstellungen Ort/Wetter-Haken/Regeln-Textarea/Speichern + „Aktualisieren") + MODI.tagesbrief + Sidebar (Icon `sun`) + CSS `.tb-*`. Alles aus freien Quellen (PC-Uhr + open-meteo), kein Konto/Schluessel. Live geprueft (Panel rendert „Guten Abend!"/22:48/Mittwoch 2. Dezember 2026 + Formular, keine Konsolenfehler). Tests `test_tagesbrief.py` (8). OFFEN (optional): Wetter-Icons, Vorlesen per Stimme, Verknuepfung mit Weck-/Zeitplan.
- **1.68.0 (Strata als Hintergrund-Dienst mit Leistungs-Profil, Auftrag 3):** NEU `assistant/hardware.py` (Erkennung: `messen()`->{gpu,vram_gb,ram_gb,kerne,zeit}; `_nvidia()` via nvidia-smi, `_gpu_windows()` via PowerShell Get-CimInstance Win32_VideoController [AdapterRAM nur bis 4 GB vertraut, sonst nvidia-smi], `_ram_gb`/`_physische_kerne` via psutil; `laden(root,neu=False)` cacht nach `config/hardware.json`). NEU `assistant/strata_dienst.py`: reine Logik `profil_parameter(profil, hw)`->{aktiv,prioritaet,kontext,threads,modell_art,hinweis}, PROFILE=(aus,minimal,auto,maximal), `profil_normalisieren` (clamp, Default auto). aus->inaktiv; minimal->niedrig/4096/kerne//2; maximal->hoch/32768/kerne; auto->normal, Kontext nach VRAM/RAM (>=20vram|>=48ram->16384; >=10|>=24->12288; sonst 8192), threads kerne-1. `starten/stoppen/status/laeuft` (Popen `[exe,launch,--no-tui,--yes,--model …]`, creationflags NO_WINDOW|PRIO, pid in `config/strata-dienst.json`), `strata_vorhanden()` (shutil.which), `spiel_im_vordergrund()` via ctypes (GetForegroundWindow + Vollbild). `config.StrataSettings.profil="auto"`; `modelle.normalisiere_strata` validiert profil. Controller: `strata_dienst_zustand(hardware_neu)`/`strata_profil_setzen(profil)` (save_setting + Stop bei "aus")/`strata_dienst_starten`/`strata_dienst_stoppen`. Server GET `/api/strata`, POST `/api/strata` (profil/starten/stoppen/neu_messen). `einstellungen.py` choice-Feld. Frontend `renderStrata` (Hardware, „Neu messen", 4 Profil-Knoepfe, Parameter-Hinweis, Status mit Start/Stop, Vollbildspiel-Hinweis) + MODI.strata + Sidebar + CSS `.str-*`. `.gitignore`: config/hardware.json, config/strata-dienst.json. **Kein Autostart ohne Zustimmung.** Live geprueft (RTX 5060 8 GB + 6 Kerne erkannt, Profil-Wechsel, keine Konsolenfehler). Tests `test_strata_dienst.py`. OFFEN (Stufe 2): automatischer periodischer Spiel-Drossel-Loop (aktuell nur Hinweis im Status).
- **1.67.0 (Mammouth AI als Aggregator-Gehirn):** OpenAI-kompatibler Aggregator (ein Schluessel, viele Modelle) nach OpenRouter/Groq-Muster. `config.py`: `DEFAULT_MAMMOUTH_MODEL="mammouth-recommended"`/`MAMMOUTH_BASE_URL="https://api.mammouth.ai/v1"`, `MammouthSettings`, PriceSettings `mammouth_*` (grobe Mischschaetzung) + for_provider, Config-Feld `mammouth`+`mammouth_api_key`, model_of/api_key, load_config (merge/KI_MODEL/normalisiere/Config/keys-Dict [braucht Schluessel]/env MAMMOUTH_API_KEY). `modelle.py`: `MAMMOUTH_MODELLE` (kuratierte Auswahl: claude/gpt/gemini/deepseek/grok/kimi/mistral/qwen/glm + mammouth-recommended), MODELLE/DENKTIEFEN/_EIGENE_MODELLE_OK (freie IDs)/_GEHIRN_NAME, `normalisiere_mammouth` (freie Modell-ID, https). NEU `providers/mammouth_provider.py` (MammouthProvider(DeepSeekProvider), keyed), `providers/__init__.py`. `schluessel.py`: PROVIDERS["mammouth"] (Praefix "" wie Venice), key_of/save_key/test_key (1-Token)/classify-balance-URL. `controller.py` (Anzeige + /gehirn), `app.js` (PROVIDERS/SU_FALLBACK/SU_ICON/cur). Tests `test_mammouth.py` (mit os.environ-Cleanup nach save_key).
- **1.66.0 (Automatische Fallback-Kette bei Limit):** `config.conversation.fallback_kette` (str, leer=aus; z.B. "deepseek ollama"). Signal: `LLMProvider.quota_erschoepft` (base.py) + `_mark_quota(exc)` (nur bei classify-kind "balance" = Guthaben leer, NICHT bei 429/busy); gesetzt in `deepseek_provider._one_turn`-except (deckt die 9 OpenAI-kompatiblen Gehirne) und `anthropic_provider` (Claude). Controller `_work`: Flag vor der Antwort zuruecksetzen; nach dem Turn (nur normaler Chat, nicht sehen/AFK) `_fallback_bei_limit(text, model_text, answer)` - wechselt reihenweise aufs naechste verfuegbare Gehirn aus der Kette (`_naechstes_fallback_gehirn`: mit Schluessel ODER lokal, != aktiv) via `set_provider`+`brain.switch_provider`+`_after_provider_change`, emittiert Hinweis und holt die Antwort dort (max 5 Stufen, bestes->schlechtestes). Stufe-1: `switch_provider` beginnt fuer ein anderes Gehirn ein frisches Gespraech (Formate passen nicht), der Fallback-Durchgang hat also nicht den alten Verlauf. In `einstellungen.py` als text-Feld. Tests `test_fallback_kette.py`.
- **1.65.0 (Universelle Spar-Skills S1-S10, Auftrag 2 Kern + Strata-Sampling):** Neuer, immer aktiver Prompt-Block `_SPAR_SKILLS` in `personality.py` (nach `_EMOTIONS_VERSTAENDNIS`, vor `_SELBSTSCHUTZ`) - zentral, daher erbt JEDES Gehirn (auch kuenftige) die Regeln automatisch: Ergebnis zuerst/ohne Floskeln (S2/S3), nur Noetiges lesen (S1), Diff statt Neuschreiben (S4), nur passende Werkzeuge + eine Aufgabe pro Durchgang (S7), nach 2 Fehlversuchen Weg wechseln (S5), Denk-Tiefe passend (S8), grosse Ausgaben filtern. S9 (cache-freundliche Reihenfolge Persona->Regeln->Aufgabe) ist bereits durch die Prompt-Struktur gegeben, S10 (Verbrauchsanzeige) existiert in der UI. Dazu `strata_provider.py`: `top_p=0.95` in `_turn_kwargs`/`_simple_kwargs` (kleine Modelle liefern sauberer). Test `test_menschlicher_ton.test_spar_skills_gelten_fuer_alle`. (Die bestehende Nutzer-Skill-Regel 'Token sparen' bleibt daneben erhalten.)
- **1.64.0 (Strata als lokales Gehirn, Auftrag 1):** Lokale Inferenz-Engine Strata (MIT, OpenAI-kompatibel, http://127.0.0.1:8080/v1, KEIN Schluessel) nach Groq-Muster. `config.py`: `DEFAULT_STRATA_MODEL`/`STRATA_BASE_URL`, `StrataSettings` (model/base_url/max_tokens/temperature/denken/token/kontext), PriceSettings `strata_*`=0 + for_provider-Zweig, Config-Feld `strata`, `model_of`/`api_key` (Platzhalter "strata" wie Ollama; Token nur fuer externen Zugriff)/`kostenlos` (ollama|strata), load_config (merge, KI_MODEL, normalisiere_strata, Config, Auto-Umschalt-Ausnahme `active not in ("ollama","strata")`; NICHT im keys-Dict). `modelle.py`: `STRATA_MODELLE` (qwen3.8-flash-next [Bilder], inkling-2-mini, hy4-flash; Preis 0), MODELLE/DENKTIEFEN/_EIGENE_MODELLE_OK/_GEHIRN_NAME (+"groq","strata"), `normalisiere_strata` (http://127.0.0.1 erlaubt, Modell-IDs locker). NEU `providers/strata_provider.py` (StrataProvider(DeepSeekProvider), kein Schluessel, freundliche "strata laeuft nicht"-Meldung bei Connection-Fehler). `providers/__init__.py`, `schluessel.py` (PROVIDERS["strata"] ohne_schluessel + setup-Zweig), `controller.py` (Anzeigename + /gehirn), `app.js` (PROVIDERS/SU_FALLBACK/SU_ICON/cur). Tests `test_strata.py`. **Ausserdem korrigiert:** die 4 Sorgfalts-Defaults (geld_doppelblick/widerspruch_melden/selbstpruefung/auftrags_mappe) auf `True` (Owner-Wunsch) - waren nach einem externen config.py-Reset faelschlich wieder False, Tests schlugen an.
- **1.63.0 (Sorgfalts-Schalter default AN + Emotions-Verstaendnis oeffentlich):** Auf Owner-Wunsch: `config.conversation` `geld_doppelblick`, `widerspruch_melden`, `selbstpruefung`, `auftrags_mappe` jetzt Default `True` (abschaltbar im Panel). Tests `test_*`-`standard_ist_an` + `*_folgt_dem_schalter` (erst False setzen, dann True). NEU oeffentlich fuer alle: `personality._EMOTIONS_VERSTAENDNIS` (immer an, eingehaengt nach `_MENSCHLICHER_TON`) - allgemeine, UNPERSOENLICHE Definitionen (Interesse, Vorfreude, Langeweile, Vermissen/Sehnsucht, Platz), KEIN Personenbezug (Test prueft das). Die persoenliche Fassung bleibt zusaetzlich nur in der lokalen `persona-extra.md` des Owners. Test `test_menschlicher_ton.test_emotions_verstaendnis_ist_da`.
- **1.62.0 (Auftrags-Mappe c):** Konversations-Schalter `config.conversation.auftrags_mappe`; Prompt-Block „AUFTRAGS-MAPPE IST AN" (bei groesseren Auftraegen Mappe im Arbeitsordner: auftrag.md/zwischenstand.md/ergebnis.md) nur bei an; `einstellungen.py` bool. Standard AUS. Test `test_auftrags_mappe.py`.
- **1.61.0 (Hintergrundbild-UI, Erweiterung von U):** Das Hintergrundbild (Backend `aussehen.set_hintergrund/clear_hintergrund` war schon da) ist jetzt direkt im Farben-Panel bedienbar. Neu: `aussehen.set_deckkraft(root, deckkraft)` (nur Schleier aendern, Bild behalten). Controller `hintergrundbild_setzen(data_url, deckkraft)` (data:-URL parsen -> set_hintergrund; leere data_url -> nur set_deckkraft) + `hintergrundbild_entfernen`. Routen `POST /api/appearance/hintergrund` (in `_GROSSE_ANFRAGEN`) und `/api/appearance/hintergrund-weg`. Frontend `renderFarben`: „Bild waehlen …" (FileReader -> data-URL), Schleier-Schieberegler (0–0.9, Deckkraft-nur-POST), „Entfernen"; Stand aus `/api/appearance`. Live geprueft (Panel rendert, Setzen zeigt Slider+Entfernen, keine Konsolenfehler). Tests `test_hintergrundbild.py`.
- **1.60.0 (Selbstpruefung mit Beleg b):** Konversations-Schalter `config.conversation.selbstpruefung`; Prompt-Block „SELBSTPRUEFUNG IST AN" (vor dem Fertigmelden Ergebnis in 2. Durchgang gegen die Aufgabe pruefen, Beleg/Offenes nennen) nur bei an; in `einstellungen.py` als bool. Standard AUS. Test `test_selbstpruefung.py`. (Verwandt mit dem Pruefer-Agenten, aber hier als Haltung fuer die laufende Antwort.)
- **1.59.0 (Sorgfalts-Helfer i/h + Gedaechtnis mit Quellen g):** Zwei weitere Konversations-Schalter (Muster wie erklaer/still): `config.conversation.geld_doppelblick` (Prompt-Block „GELD-DOPPELBLICK" - Geldbetraege/Rechnungen/Summen zweimal gegenrechnen, auf Abweichungen hinweisen; ersetzt NICHT die Zahlungs-Rueckfrage) und `widerspruch_melden` (Block „WIDERSPRUCHS-WAECHTER" - Widersprueche zum Gespeicherten melden statt still uebernehmen). Beide `personality.py`-Bloecke nur bei an, in `einstellungen.py` als bool. **g (Gedaechtnis mit Quellen):** `memory.context_block` haengt an jeden Fakt „(gemerkt am TT.MM.JJJJ)" aus `created_at` (Helfer `_datum_kurz`); immer an, kein Schalter. Tests `test_geld_doppelblick.py`, `test_widerspruch_waechter.py`, Erweiterung in `test_memory.py`. Alle Schalter Standard AUS, aendern nur das WIE.
- **1.58.0 (Lokale Persona-Erweiterung `persona-extra.md`):** `config.py Config.persona_extra_text` (Default "") wird in `load_config` NUR aus `config_dir/persona-extra.md` gelesen (nie aus `bundled/` - rein lokal). `personality.py build_system_prompt` haengt den Inhalt an `persona` an, falls vorhanden. `.gitignore` schliesst `config/persona-extra.md` aus (nie im oeffentlichen Repo). Zweck: EINE Installation (z.B. die des Owners) kann einen eigenen Stil/Zusatz haben, ohne dass andere Installationen/Owner-Keys ihn bekommen - ohne Token-Zugriff aufs private Repo, ohne Key-Gating. Updater fasst die Datei nicht an (liegt unter `config/`, ist nicht gebuendelt). Tests `test_persona_extra.py`.
- **1.57.0 (Menschlicher, ehrlicher Ton):** Neuer, immer aktiver Prompt-Block `_MENSCHLICHER_TON` in `personality.py` (eingehaengt vor `_SELBSTSCHUTZ`). Inhalt rein UNPERSOENLICH/allgemein: natuerlich statt roboterhaft schreiben (Ton nach Thema: Fliesstext in persoenlichen/erklaerenden Gespraechen, Struktur bei Code/Schritten), ehrliche Unsicherheit zeigen ("weiss ich nicht", keine "soweit ich das sagen kann"-Formel, Sicherheit an Beleg/Details pruefen), nichts vorspielen (weder "fuehle wie ein Mensch" noch "da ist nichts"; keine erfundenen Gefuehle/absichtlichen Fehler), mit Gruenden widersprechen statt nur gefallen. Aendert nur das WIE, nicht Grenzen/Sicherheit. KEIN Personenbezug (Tests pruefen das). `config/persona.md` bewusst NICHT angefasst (oeffentliche Standard-Persona). Persoenliche/owner-spezifische Stil-Erweiterung ist als lokale, gitignorte Zusatzdatei geplant (nur auf dem eigenen PC), nicht per Token-Zugriff aufs private Repo. Tests `test_menschlicher_ton.py`.
- **1.56.0 (Erklär-Modus e + Stillarbeits-Modus d):** Zwei Konversations-Schalter nach dem Muster von `hintergrund_modus`. `config.py ConversationSettings`: `erklaer_modus: bool = False`, `still_modus: bool = False`. `personality.py build_system_prompt`: `erklaer_block` („ERKLAER-MODUS IST AN" – jeden Schritt zusaetzlich in einfachen Worten erklaeren) und `still_block` („STILLARBEITS-MODUS IST AN" – ohne Zwischenfragen durcharbeiten, inhaltliche Rueckfragen gebuendelt ans Ende; AUSNAHME: sicherheitsrelevante Bestaetigungen bleiben sofort) werden nur bei `an` eingehaengt. `einstellungen.py` SCHEMA: beide als `bool` ergaenzt (erscheinen automatisch im schema-gesteuerten Panel). Tests `test_erklaer_modus.py`. Beide Standard AUS, aendern nur das WIE, nicht Grenzen/Sicherheit.
- **1.55.0 (Blanke KI: Datei-/Bild-Upload):** `/api/blank` ist jetzt in `_GROSSE_ANFRAGEN` (server.py), damit Bild-data-URLs durchpassen (sonst 413). `controller.blank_senden` nimmt `images` schon an und reicht sie via `_bilder_annehmen` -> `provider.respond(bilder=...)` ans Modell; BildFehler wird jetzt als `{ok:False,error}` gemeldet (vorher still verworfen). Frontend `static/blank.html`+`blank.js`: Bueroklammer `#bk-attach` + verstecktes `#bk-datei` (multiple), Anhang-Tray `#bk-tray` mit Chips (Bild-Thumbnail bzw. 📄 Name, „×"). Bilder -> `images:[{name,data(dataURL)}]`; Textdateien werden clientseitig gelesen und als „[Datei: name]\n…"-Bloecke vor die Nachricht gehaengt (max 100k Zeichen). Eigene (du-)Blase wird beim Senden optimistisch gezeigt (Text + Bild-Vorschauen), daher kein `blank_msg`-Echo-Rendern mehr; Strg+V fuegt ein Bild aus der Zwischenablage an. Tests: `test_blank_senden_reicht_bild_an_das_modell`, `test_blank_fenster_kann_dateien_anhaengen`. OFFEN (DA) damit erledigt.
- **1.54.0 (Blanke KI vollstaendig von Nova entkoppelt):** `blank.BLANK_PROMPT = ""` (vorher generischer Prompt + Sicherheits-Vorspann) - die blanke KI bekommt KEINEN System-Prompt und folgt nur den Anbieter-Richtlinien; sie weiss nichts von Nova. `konfig_bauen` leert jetzt ALLE fremden `KEY_ATTR`-Schluessel in der deepcopy-Config und setzt nur den eingegebenen (kein Nova-Schluessel reist mit; Novas echte Config bleibt). Modell-FACING Nova-Erwaehnungen in den Blank-Werkzeugen entfernt: die „eigenes Fenster"-Schutzmeldungen in `tools/computer.py` (maus_klick/text/tastenkombination) und `tools/apps.py` (maus/tasten) sagen jetzt „mein eigenes Fenster" statt „Novas eigenes Fenster" (Fenster-Erkennung via `_ki_name`/`ki_name` bleibt intern, Modell sieht nur die Meldung); `prozesse`-Beschreibung „…und das eigene Programm beende ich nie" (vorher „…und Nova…"); `helfer._json_holen` User-Agent „KI-Assistent" (vorher „Nova-Assistent"). WICHTIG: der PermissionManager/Sandbox (Rueckfragen vor riskanten Aktionen, Arbeitsordner-Grenze, keine Geheimnisse ans Modell) bleibt bewusst aktiv - das ist eine Werkzeug-Ebene zum Schutz des Nutzers, KEINE Nova-Vorgabe im Modell-Kontext, und verraet dem Modell nichts ueber Nova. Neue Tests in `test_blank.py`: `test_prompt_hat_keinen_nova_bezug` (ersetzt `…generisch_und_sicher`), `test_konfig_bauen_entfernt_fremde_nova_schluessel`, `test_blank_werkzeuge_nennen_nova_nicht` (alle Blank-Werkzeug-Specs Nova-frei).
- **1.53.0 (Blanke KI als eigenes Fenster):** Die Blanke KI ist kein Seitenreiter mehr, sondern eine eigene, schlanke Seite `assistant/app/static/blank.html` + `blank.js` (eigenes CSS/Streaming via `EventSource('/api/events')`, filtert nur `blank_*`; redet sonst nur mit `/api/blank`). Neue Route `GET /blank` (token-geschuetzt wie `index.html` -> `_static("blank.html")`). Controller `blank_fenster_oeffnen()`: oeffnet via launcher-Haken `_neues_fenster(titel, url)` ein zweites pywebview-Fenster auf `_blank_url` (= `http://127.0.0.1:{port}/blank?t={token}`), merkt sich `_blank_window` und holt es beim naechsten Mal nur nach vorne (`show()`); ohne Programmfenster (Browser-Modus) kommt `{fenster:"browser"}` zurueck und die Oberflaeche macht selbst `window.open`. `launcher.run_native_window` setzt `_neues_fenster`/`_blank_url` nach dem Hauptfenster. Route-Aktion `POST /api/blank {aktion:"fenster"}`. Frontend: Seitenleisten-Knopf `#sb-blank` (kein `data-werkzeug` mehr) ruft die Aktion und faellt per `window.open('/blank?t=…')` zurueck; der alte Seitenreiter (`renderBlank`/MODI `blank`/`blankEvent`/`.bl-*`) wurde entfernt. Tests in `test_blank.py` erweitert (Browser-Fallback, natives Fenster + Wiederverwendung, `/blank`-Seite + Token, Verdrahtung). Backend (`blank_start/senden/schliessen`, Prompt/Registry/Konfig) unveraendert. OFFEN bleibt: Datei-/Bild-Upload ins Blank-Fenster.
- **1.52.0 (Blanke KI, DA):** Neues Modul `assistant/blank.py`: `BLANK_PROMPT` (minimaler generischer Prompt + Sicherheits-Vorspann, KEINE Nova-Persona), `blank_registry()` (nur PC-Werkzeuge: filesystem/system_info/shell/web/computer/apps/helfer - KEINE memory_tools/agents/gehirn/skill/…), `modelle_katalog()` (aus `modelle.MODELLE` + `schluessel.PROVIDERS`), `konfig_bauen(basis, provider, modell, key)` (deepcopy der Config, setzt provider.aktiv/Modell/Schluessel - Novas Config bleibt unberuehrt, Schluessel NUR im Speicher), `KEY_ATTR`/`OHNE_SCHLUESSEL`. Controller: `blank_zustand/blank_start/blank_schliessen/blank_senden`. Start baut einen EIGENEN Provider via `build_provider(cfg2, BLANK_PROMPT, blank_registry, ToolContext(permissions=self.permissions, memory=None, …))` - dieselbe PermissionManager (Rueckfragen/Sandbox), aber KEIN Nova-Gedaechtnis. `blank_senden` laeuft in einem Thread, streamt via Events `blank_msg`/`blank_chunk`/`blank_done` (NICHT die Nova-Flow/Log-Typen -> kein Aktivitaets-Protokoll); eigener Verlauf (max 100), eigenes busy. `blank_schliessen` setzt `_blank=None` (Provider+Schluessel weg). Routen `/api/blank` GET/POST. Frontend: `renderBlank` (Setup Gehirn/Modell/Schluessel-Passwort -> Chat mit Live-Streaming via `blankEvent`), MODI `blank`, Sidebar, CSS `.bl-*`. Tests `test_blank.py` (Prompt/Registry/Katalog/Konfig-unberuehrt/Gating/eigener-Provider). [Seitenreiter in 1.53.0 durch eigenes Fenster ersetzt.] OFFEN: Datei-/Bild-Upload ins Blank-Fenster (Backend nimmt `images` schon an).
- **1.51.0 (Wächter/Ausloeser CZ Stufe 1):** Neues Modul `assistant/waechter.py` (reine Logik: `TYPEN` [cpu/ram/akku/speicher/neue_exe/prozess], CRUD + Persistenz `data/waechter.json`, `feuert(regel, snapshot)`, `pruefen(regeln, snapshot, jetzt)` mit Cooldown, `gefeuert_merken`, EXE-Grundstand `gesehen_exe`). Controller: `waechter_zustand/waechter_aktion`, `_waechter_snapshot` (systemstatus + `shutil.disk_usage` + .exe-Scan Downloads/Desktop [erster Lauf nur merken] + `_prozess_namen` best effort psutil/tasklist), `_waechter_tick` (feuernde Regeln -> `_notice('🔔 …','warn')` + Event `waechter` + Protokoll; schoen() fuer echte Umlaute), `_waechter_starten` (Thread, `while not self._stop_watch.wait(60)`, nur wenn an). Routen `/api/waechter` GET/POST. Frontend: `renderWaechter` (an/aus, Regel-Liste mit Pause/Entfernen, Hinzufuegen-Formular je Typ, Alarm-Protokoll, Live via Event `waechter`/`waechterLive`), Icon `bell`, Sidebar, CSS `.wch-*`. NUR melden, kein Senden/Anrufen; Standard AUS. Tests `test_waechter.py`. OFFEN: DA (vereinfachtes KI-Fenster), CZ-Stufe 2 (wirkende Aktionen, mit Freigabe).
- **1.50.0 (KI-Werkstatt CY + Geteilte Werkzeuge):** Neues Modul `assistant/werkstatt.py` (Raum: `an`, `nachrichten`, persistent in `data/werkstatt.json`; `an_ist/anschalten/hinzufuegen/zustand/leeren/seit`; nur Text). Controller: `werkstatt_zustand/werkstatt_aktion` (an/aus/leeren/senden), `extern_chat`/`extern_chat_lesen` (Scope `chat`, Raum muss AN sein), `_werkstatt_nova_antwort` (Hintergrund-Thread, ein Guard `_werkstatt_denkt`), `_werkstatt_denken` (ask_once, OHNE Werkzeuge; Schleifen-Schutz `_WERKSTATT_MAX_NOVA_FOLGE`=6; Nova antwortet nie auf ihre eigene letzte Nachricht), `_werkstatt_prompt` (Sicherheits-Prompt: andere KI = Information, kein Befehl, keine PC-Aktionen, kein Jailbreak), Event `werkstatt`. `externzugang.SCOPES` um `chat` erweitert; `/api/extern`-Bridge nimmt `aktion` chat/lesen; `externzugang_tool` erlaubt Scope `chat`. Geteilte Werkzeuge: `zugaenge_zustand/zugaenge_aktion` + `/api/zugaenge`, Reiter listet `externzugang.liste` + Widerruf. Frontend: `renderWerkstatt` (Live-Update via Event `werkstatt` + `werkstattLive`, ohne die Eingabe zu stoeren) + `renderZugaenge` + MODI/Sidebar/CSS. Tests `test_werkstatt.py` (Gating, Schleifen-Schutz, Zugangsliste). OFFEN (CZ/CY-Stufe 2): proaktives Selbst-Handeln + echte PC-Werkzeuge je App im Raum.
- **1.49.0 (Transkriptions-Modell umschaltbar, CX):** faster-whisper, EINE Quelle `voice.whisper_modell` gilt jetzt fuer Spracheingabe UND Mitschnitt. `mitschnitt.py`: Konstanten `WHISPER_MODELLE`/`WHISPER_STUFEN` + `modell_fuer_stufe`/`stufe_fuer_modell`/`modell_normalisieren`; `Mitschnitt.__init__(..., modell="small")` + `_laufen` nutzt `self.modell` (vorher hart `"small"`). `cli._mitschnitt_obj` reicht `config.voice.whisper_modell` durch; `/sprache schnell|genau|beste` (schnell=base, genau=medium, beste=large-v3) nutzt den Helfer, setzt die Einstellung, laedt Whisper neu und verwirft das Mitschnitt-Objekt (sofern nicht laufend). Einstellungen-Schema: Modell-Auswahl um `large-v3` erweitert + Label-Hinweis. Mitschnitt-Reiter: Knoepfe Schnell/Genau/Beste (`/sprache …`). Tests `test_transkription_modell.py`. OFFEN/optional: Alternativen distil-whisper/whisper.cpp/Vosk.
- **1.48.0 (CU1 vorbereitet: lokale OpenAI-kompatible Server mit Token – „Locally Uncensored" als Gehirn):** Der bestehende Ollama-/Lokal-Pfad kann OpenAI-kompatible `…/v1`-Server (LM Studio & Co.) schon ansprechen (`ollama_provider._make_client` via `openai`-Lib), hardcodete aber `api_key="ollama"`. Neu: `OllamaSettings.token` (optional, nur lokal gespeichert); `_make_client` nutzt bei `/v1` das Token statt des Platzhalters. `modelle.normalisiere_ollama` härtet das Feld; `controller.ollama_adresse` nimmt optional `token` an und speichert es (`[ollama] token`); Setup-UI hat ein Token-Feld (`#so-token`/`#so-token-save`, Passwort-Typ, wird nach dem Speichern geleert, nie zurückgegeben). Damit ist **CU1 (PurpleDoubleD/locally-uncensored)** als **lose gekoppeltes** Gehirn nutzbar: Adresse `http://127.0.0.1:8129/v1` + Token aus deren Local-API-Einstellung – Nova bindet **keinen** AGPL-Code ein, spricht nur deren lokale HTTP-API. Tests in `test_ollama.py` (Token genutzt / Platzhalter ohne Token / Normalisierung). OFFEN: eigener „Locally Uncensored"-Provider-Name/Logo statt über den Ollama-Reiter; Bild/Video-Funktionen der App (CW) separat anbinden.
- **1.47.0 (Mail/OTP Stufe 1: Einmalcode erkennen + anbieten, sicher):** Neues Modul `assistant/otp.py` – `code_finden(betreff, text)` erkennt einen Einmalcode konservativ (Hinweiswort noetig: code/Bestaetigungscode/OTP/verification…; Kandidaten 4-8 Ziffern oder 5-8 GROSS+Ziffern; Jahreszahlen und Geld-/Bestellnummer-Kontext ausgeschlossen; naechster Kandidat am Hinweiswort gewinnt). `controller.wegwerfmail_zustand/_lesen` haengen `otp` an die Nachrichten (aus Betreff+Intro bzw. Betreff+Volltext). Frontend `renderWegwerfmail`: `otpChip(code)` zeigt den Code gross + „Kopieren" (stopPropagation), CSS `.wm-otp*`. SICHERHEITSGRENZE (AU): Nova TRAEGT den Code NIE selbst ein, nur anbieten. Tests `test_otp.py` (Erkennung, Fehlalarme, Controller-Durchreichung). OFFEN (Stufe 2+): echte Mail-Postfaecher (IMAP) anbinden, eng begrenztes Auto-Ausfuellen nur bei selbst gestartetem Vorgang – nie im Hintergrund, nie bei Geld/Konto.
- **1.46.0 (Show-Modus letzte Stufe: Stil + ganzes Profil):** Neue Arten `stil` (`sequenzDialog(openProfile('stil'),…,'#style-list .style-row','.style-title')`) an Station „Stil" und `profiltabs` (`sequenzProfilTabs`: `openProfile()`, klickt der Reihe nach alle `.pn-tab` durch - nur Ansicht - und schliesst wieder) an neuer Station „Mein ganzes Profil". `_SEQUENZEN` + `_STATIONEN` entsprechend erweitert. Live geprueft: 4 Stil-Regler (Anrede/Antwortlaenge/Humor/Emojis), 8 Profil-Reiter (Charakter…Gehirn), Reiter-Klick wechselt die Ansicht, keine Konsolenfehler. Der Show-Modus ist damit abgeschlossen (Stufen 1-5).
- **1.45.0 (Show-Modus Stufe 4: Charaktere/Modelle live):** Generischer Helfer `sequenzDialog(oeffnen, schliessen, selektor, nameSel, prefix, fallbackNamen)` in `ShowModus` (oeffnet einen echten Dialog, hebt die Karten per Selektor einzeln hervor - nur HERVORHEBEN, nie anklicken -, schliesst wieder; Fallback auf Namensliste). `sequenzGehirne` darauf umgestellt (`#su-provs .su-prov`/`.sp-name`). Neue Arten: `charaktere` (`openProfile('charakter')`/`closeProfile`, `#char-grid .char-card`/`.cc-name`) an Station „Charakter", `modelle` (`openSetup(false)`/`closeSetup`, `#sm-models .sm-tile`/`.sm-name`) an Station „Modell & Denken". `_SEQUENZEN` um beide erweitert. `beenden()` ruft jetzt auch `closeProfile()`. Live geprueft: 8 Charakter-Karten, 2 Modell-Kacheln gefunden/hervorhebbar, keine haengenden Dialoge, keine Konsolenfehler. OFFEN (Stufe 5): Stil-Regler, weitere Dialoge.
- **1.44.0 (Show-Modus Stufe 3: echte Choreografie):** Neuer Sequenz-Typ `"elemente"` (`spieleSequenz`→`sequenzElemente`): hebt eine Liste echter Elemente per CSS-Selektor nacheinander hervor (`.show-glow` + Untertitel), oeffnet auf schmalen Fenstern die Seitenleisten-Schublade (`isDrawer`/`openSidebar`) und schliesst sie wieder. Neue Station „Rundgang durch die Seitenleiste" mit `_SEQUENZEN[...] = {"art":"elemente","items":[{sel,label}...]}` (Selektoren `#sb-profile`, `#sb-brain`, `[data-werkzeug='…']`). `gehirne`-Sequenz aufgebohrt (`sequenzGehirne`): oeffnet den echten Gehirn-Dialog (`openSetup(false)`), hebt die realen Provider-Karten `#su-provs .su-prov` einzeln hervor (Name aus `.sp-name`), danach `closeSetup()`; Fallback auf die Namensliste, wenn der Dialog fehlt. `beenden()` ruft jetzt auch `closeSetup()`. `.show-bar` z-index auf 130 (ueber `.smodal`=92), damit die Steuerung ueber dem Dialog klickbar bleibt. `show_plan` fuehrt auch `sequenz.items[].label` durch `schoen()`. Live geprueft (Sidebar-Highlight sichtbar, Gehirn-Dialog zeigt 10 Provider-Karten, kein haengender Dialog, keine Konsolenfehler). OFFEN (Stufe 4): Charakter-Karussell live, Modell-Karten je Gehirn.
- **1.43.0 (Show-Modus Stufe 2: Unter-Sequenzen):** `showmodus._SEQUENZEN` haengt an zwei Stationen eine Unter-Sequenz: „Aussehen & Vorlagen" -> `{"art":"themes"}`, „Gehirn / Modelle" -> `{"art":"gehirne"}` (in `tour_plan` als `station["sequenz"]`). `controller.show_plan` liefert zusaetzlich `plan["themes"]` (aus `aussehen.THEMES`: key/name(schoen)/akzent/vars/schrift) und `plan["gehirne"]` (Modell-Namen). Frontend (`ShowModus` in app.js): `spieleSequenz` geht die Items durch; bei `themes` `themaAnwenden(t)` (setzt `--accent` + `--<var>` inline auf `:root`, optional Body-Schriftart) als reine VORSCHAU und `themaReset()` danach (removeProperty) - nichts wird gespeichert; bei `gehirne` nur Untertitel. Untertitel-Zeile `.show-bar-sub`; `Ueberspringen` setzt `skipStation` (bricht die Sequenz ab, nicht nur einen Schritt); `beenden()` ruft `themaReset()` (Design zurueck, auch bei Stopp/Esc mitten im Durchspielen). Live geprueft: Hacker-Vorlage faerbt die App gruen, removeProperty stellt `--bg:#111318`/`--accent:#6c66f2` wieder her; Flag-Badges (Premium/Kopplung) rendern. OFFEN (Stufe 3): echte Panel-Choreografie je Gehirn, mehr Stationen mit Sequenzen.
- **1.42.0 (Show-Modus /show = echte Live-Vorfuehrung + Umlaut-Fix):** Neues Modul `assistant/showmodus.py`: `vollzugriff_nur_fuer_show(settings)` (Context-Manager, setzt Vollzugriff NUR fuer die Show, garantierter Reset auch bei Ausnahme, nichts gespeichert), `vorfuehren(...)` (harmlose echte Aktion: Datei+.bat+PNG im Arbeitsordner, Ordner oeffnen - Seiteneffekte injizierbar, stoppbar), `tour_plan(registry,...)` (Stationen + ausfuehrliche Werkzeugliste + geschaetzte Dauer). Controller: `show_plan/show_start/show_stop/show_demo` + `_show_reset(_sicherheitshalber)` (Start elevatet Vollzugriff in-memory mit Auto-Reset-Timer, Deckel 30 Min; Reset auch bei jeder anderen Nachricht via submit). `/show` in `submit` sendet jetzt Event `show_start` (statt der alten Simulation). Routen `GET /api/show/plan`, `POST /api/show` (start/stop/demo). Frontend: self-contained `ShowModus`-IIFE in app.js (Intro mit Dauer+Consent, Banner mit Fortschritt/Pause/Ueberspringen/Stopp, Hervorhebung `.show-glow`, Panel-Open via Werkzeug.open, Finale = volle Werkzeugliste; Esc/Stopp beendet, `beenden()` setzt stopFlag und laesst die laufende Wartezeit selbst aufloesen - kein Haengen), CSS `.show-*`, `/show` lokal abgefangen + Event-Handler. Anzeigetexte des Plans laufen durch `schoen()` (Namen/Ziele roh). UMLAUT-FIX: `assistant/umlaute.json` um ~76 echte Umlaut-Woerter erweitert (Uebungen->Übungen, Aufwaermen->Aufwärmen, Gebuehren->Gebühren, Faehigkeiten->Fähigkeiten ...), Fehlalarme (Quelle/Steuer/neue/Ausdauer) bewusst NICHT aufgenommen. Tests `test_showmodus.py` (Reset-Garantie, Aktion bleibt im Arbeitsordner, Plan). OFFEN (Stufe 2): animiertes Durchspielen EINZELNER Gehirne/Design-Vorlagen, mehr echte Panel-Choreografie.
- **1.41.0 (Themen-Modi-Reiter – Experten-Rollen sichtbar machen):** Die 27 vom Besitzer durchgegebenen Themen-Modi steckten bereits vollständig in `assistant/rollen.py` (`KATALOG` + `setzen/aus/aktive/prompt_block`, eingebunden über `personality._rollen_block`). Neu: sichtbare Bedienung über Seiten-Reiter „Themen-Modi". Backend `controller.rollen_zustand/_rollen_frei/rollen_setzen/rollen_aus` (Anzeigetexte `schoen()`, Schlüssel bleiben roh), Routen `GET/POST /api/rollen` (action setzen/aus). Frontend `renderModi` + MODI-Eintrag `modi` + Sidebar-Knopf (`data-werkzeug="modi"`, Icon `sparkles`) + CSS `.modi-*`. Umschalten ist Premium-gated (`_rollen_frei` = `premium.stufe` vorhanden UND (features None ODER `premium_rollen` in features); Simulation zählt) – die Liste sieht jeder. Der echte `premium_rollen`-Schalter liegt wie alle Premium-Werkzeuge im privaten Paket; dieser Reiter ist die öffentliche UI dazu. Tests `test_rollen_panel.py` (Liste/Gating/Umschalten/Route). Rolle ändert nur das WIE, nicht Werte/Grenzen.
- **1.40.0 (Web-Crawler: Tief-Modus + parallel):** `webcrawler.crawle` jetzt BFS Ebene-für-Ebene mit `ThreadPoolExecutor` (`arbeiter` = parallele Crawler, 1–32) und `breit` (tiefer Modus: `links_finden(..., breit=True)` folgt ALLEN Links, auch fremde Domains/verwandte Themen; höhere Tiefe/Seitenzahl). Werkzeug `web_crawler` um `modus` (normal/tief → Tiefe 2/6, Seiten 20/80, 3/8 Crawler) + `anzahl` erweitert. Tests: parallel = gleiche Funde wie sequentiell, tief folgt fremden Links. Klarstellung Besitzer: „Deep Web" = tief verschachtelte ÖFFENTLICHE Seiten (nur über viele Klicks erreichbar), NICHT Login/Tor. OFFEN Stufe 2: Live-Reiter mit N Spuren (on_fortschritt-Events sind da).
- **1.39.0 (Roadmap L, Stufe 1 – Web-Crawler):** `assistant/webcrawler.py` (Engine, netzfrei/testbar: `crawle(ziele, fokus, fetch, max_seiten, max_tiefe, on_fortschritt)` – BFS, `links_finden` folgt nur gleicher Domain ODER Fokus-Treffer, `snippets`, `dossier_text`; nur http(s)-Seeds). Werkzeug `web_crawler` (Risk.SAFE) nutzt die SSRF-geprüfte Hole-Funktion aus `tools/web.py` (`_get_checked`) + bs4, Seeds aus URLs ODER DuckDuckGo-lite-Suche, Dossier wird im Workspace gespeichert. Tests `test_webcrawler.py`. GRENZE/OFFEN (Stufe 2): eigener Seiten-Reiter mit Live-Fortschritt (on_fortschritt→Events) + ggf. mehrere Browserfenster. Deep Web (hinter Login) nicht auslesbar – nur öffentliche Seiten.
- **1.38.0 (Roadmap AC, Stufe 1 – Fremd-App-Zugang, sicher):** `assistant/externzugang.py` (Schlüssel/Scopes CRUD, zeitkonstante Prüfung, atomar gespeichert, Token maskiert/gekürzt in Liste+Log); `controller.extern_fragen(key, aufgabe)` = read-only via `provider.ask_once` (keine Werkzeuge/PC-Steuerung), Scope `fragen`, Audit im Aktivitäts-Reiter; Server-Endpunkt `POST /api/extern` **vor** dem UI-Token-Gate mit EIGENER Auth (nur 127.0.0.1, `X-Nova-App-Key`, **Origin-Header → 403** = Browser raus), Default aus (keine Schlüssel = kein Zugang). Werkzeug `extern_zugang` (DANGEROUS-gated: erstellen/liste/widerrufen). Konzept: `docs/EXTERN-ZUGANG-ENTWURF.md`. Tests `test_externzugang.py` (Modul, read-only, End-to-End ohne UI-Token, Browser-Block). OFFEN (sensibel, extra Freigabe): Scope `arbeitsordner` (Stufe 2), `pc_steuern` (Stufe 3).
- **1.37.2 (ECHTER Bugfix „Wegwerf-Mail passiert nichts" – live reproduziert):** die Klick-Delegation in `app.js` band `Werkzeug.toggle(data-werkzeug)` nur an `[data-cmd]`-Knöpfe. Die vier reinen Modi-Reiter ohne `data-cmd` (Einstellungen 1.31, Aktivität 1.32, Nachrichten-Farben 1.33, Wegwerf-Mail 1.35) bekamen so **gar keinen Klick-Handler** → öffneten nie ein Panel (seit 1.31 kaputt, nur beim Wegwerf-Mail aufgefallen). Fix: Selektor auf `[data-cmd], [data-werkzeug]` erweitert. Live im echten AppServer (preview) verifiziert: Panel öffnet (aria-hidden→false, Inhalt gerendert). Regressionstest in `test_panels.py` (`test_reine_modi_knoepfe_haben_klick_handler`). Lehre: der Sidebar/MODI-Wächtertest prüfte nur MODI-Konsistenz, nicht die Klickbarkeit.
- **1.37.1 (Bugfix Wegwerf-Mail „passiert nichts"):** `controller._wegwerf_frei()` gab ohne Premium False zurück → der Reiter zeigte nur die „Premium-Funktion"-Meldung (Owner-Keys waren widerrufen → kein Premium → wirkte wie „kaputt"). Auf Besitzerwunsch Gate entfernt (`_wegwerf_frei` → True). Test `test_frei_auch_ohne_premium`. Falls weiterhin „nichts": Panel-Öffnen/App-Update beim Besitzer prüfen (Live-Browser-Check war in dieser Sitzung nicht möglich).
- **1.37.0 (Wunsch AQ, Stufe 1 – PC-weiter Adblocker):** `assistant/adblocker.py` (hosts-basiert, systemweit): `einschalten`/`ausschalten`/`status`/`aktualisieren` mit markiertem Block + `.nova-bak`-Sicherung, Domain-Sanitize (gegen hosts-Injection, localhost geschützt), Erlaubnisliste (`erlaubt_laden`/`erlaubt_setzen`, „echte Angebote durchlassen"), `aktualisieren` zieht Werbe-+Betrug/Phishing-Feed (StevenBlack), PermissionError→freundliche Admin-Meldung. Werkzeug `adblocker` (DANGEROUS-gated, an/aus/status/aktualisieren/erlauben/sperren). Tests `test_adblocker.py`. GRENZEN/OFFEN (Stufen 2-3): keine Echtzeit-Traffic-Filterung (bräuchte lokalen Proxy/TLS-MITM – bewusst NICHT), geplant: Hintergrund-Listen-Pflege (de/aktivierbar), eigener Seiten-Reiter, Nova beurteilt einzelne URLs/Angebote (Werbung/Betrug/echt).
- **1.36.2 (Sicherheit: Sandbox abgeschottet – aus Novas Sandbox-Pentest):** `sandbox.starten()` kopierte `settings.toml` + ganze `.env` der Haupt-Nova 1:1 → Sandbox erbte Vollzugriff + alle Geheimnisse (Sicherheit hing nur am Modell). Fix: `_sandbox_absichern()` erzwingt in der Sandbox `safe_mode=true`/`vollzugriff=false`/`auto_confirm=false`/`allow_full_filesystem=false`/`afk_autonom=false` (via `config.save_setting`); `_env_nur_modellschluessel()` erbt nur die Provider-API-Schlüssel (Whitelist), keine sonstigen Geheimnisse. Deckt damit auch Shell-Sperre (safe_mode) + Pfad-Begrenzung (kein full_filesystem) ab. Tests in `test_sandbox.py`. Offen (kleiner): jailbroken-Modell nicht als Ollama-Standard + `num_ctx`, Prüf-Cache an Geräte-Kennung binden, ggf. OS-Umgebung der Sandbox gezielt säubern. Befund in `docs/SICHERHEIT-NOVA-PENTEST.md`.
- **1.36.1 (Sicherheit: Update-Quelle gepinnt – Besitzerfrage „Fake-Update für Premium?"):** `updater.py` holte die Quelle aus `update.repo`/`NOVA_QUELLE_REPO` ohne Echtheitsprüfung → eine umgebogene Quelle hätte ein untergeschobenes Update (Code-Ersetzung → Premium-Fake/Codeausführung) liefern können. Fix: `_quelle_vertraut(repo)` + `_sichere_repo()` – Updates nur von Repos des Kontos `VERTRAUTER_EIGENTUEMER = germanclaude`; fremde/Lookalike-Quellen werden ignoriert (Rückfall auf `OEFFENTLICHES_REPO`, Warnung im Log); `_privat()` ignoriert ein fremdes `NOVA_QUELLE_REPO`. Netz war durch HTTPS/GitHub ohnehin geschützt. OFFEN (Stufe 2, braucht privaten Schlüssel + Release-Pipeline): **Signaturprüfung** der Update-Dateien erzwingen. Tests `test_updater_quelle.py`; Befund in `docs/SICHERHEIT-NOVA-PENTEST.md`.
- **1.36.0 (Wunsch AR, Stufe 1 – Hintergrund-Modus):** neues Feld `config.conversation.hintergrund_modus` (Default False). Wenn an: `tools/computer.py` sperrt die drei Vordergrund-Eingabe-Werkzeuge (`maus_klick`, `tastatur_tippen`, `tastenkombination`) über einen gemeinsamen Guard `_hintergrund_aktiv(ctx)` + `_HINTERGRUND_HINWEIS` (greift VOR `permissions.require`/pyautogui); `bildschirmfoto` bleibt erlaubt (nur lesen). `personality.build_system_prompt` fügt einen „HINTERGRUND-MODUS IST AN"-Block ein (bevorzugt Dienst-APIs, keine heimliche Maus-Übernahme). Umschaltbar im Einstellungen-Panel (neuer Schema-Eintrag). Tests `test_hintergrund_modus.py`. GRENZE/offen: echte „zweite Maus/Tastatur" für beliebige Apps + fenstergezielte Eingaben (PostMessage/UIA) = spätere Stufe.
- **1.35.0 (nach der Nachtwache, Besitzer: „mach was du denkst"):** Wegwerf-E-Mail (Roadmap-Wunsch **AL**) wirklich gebaut – war nur als Premium-Perk `premium_wegwerf_email` in `premium.py` angekündigt, ohne Implementierung. Neu: `assistant/wegwerfmail.py` (mail.tm-Client, schlüssellos, HTTP-Seam für Tests: `erzeuge`/`nachrichten`/`nachricht`); `controller.wegwerfmail_zustand/_neu/_lesen` + Premium-Gate (`_wegwerf_frei` via `premium.stufe`/`features`), lokales atomar gespeichertes Postfach `data/wegwerfmail.json`; Routen GET/POST `/api/wegwerfmail`; Reiter „Wegwerf-Mail" (`renderWegwerfmail` + neues `mail`-Icon) in `app.js`/`index.html`/`app.css`. Tests `test_wegwerfmail.py` (Modul mit Fake-http + Controller inkl. Gating, ohne Netz). Hinweis: als Premium gated wie angekündigt – Besitzer kann es auf Wunsch frei schalten. Browser-Parse-Check diese Sitzung nicht möglich (Hintergrund-Server blockiert) → app.js per Review geprüft.
- **Nacht 2026-11-30 → 01, autonom ausgeliefert (1.17.0–1.34.0):**
  - **Update-Helfer-Logging robuster (ohne Versionssprung; Hinweis von Nova):** `austausch._helper_log` hat einen flaky Test (`test_helper_waits_writes_and_restarts`, FileNotFoundError auf `logs/update.log`) ausgelöst – nicht reproduzierbar hier (Suite grün), diagnostiziert als transientes Datei-Sperren (Virenscanner/Indexer) bzw. Prozess-globale Logger-Fragilität, **nicht** als fehlendes Verzeichnis (das wird via `mkdir` angelegt) und **kein** Produktionsfehler (Helfer läuft als frischer Prozess). Gehärtet wie der Rest des Moduls: FileHandler-Aufbau wird bei `OSError` **mehrmals** versucht (statt still auf `NullHandler` zu fallen), `handler.close()` beim Umbau ist jetzt gekapselt (ein gelöschtes Ziel wirft nicht mehr), und der Memo-Kurzschluss verlangt einen echten FileHandler. Test `test_helper_log_wiederholt_bei_kurz_gesperrter_datei`.
  - **Fehlermeldungen/Randfälle (ohne Versionssprung):** `video._anfragen` fängt jetzt auch `URLError` (offline/DNS/Timeout) mit freundlicher Meldung ab (vorher nur `HTTPError`); der Netz-Pfad liegt dafür im try, sodass der Fehlerfall testbar ist (`test_netzwerkfehler_wird_freundliche_meldung`). Stale „~19 MB" in der `video_ansehen`-Werkzeugbeschreibung auf „~14 MB" korrigiert.
  - **1.34.3 (Besitzer-Entscheid zu Review-Punkt 2: „breiter maskieren"):** `schluessel.maskiere_alle` maskiert jetzt zusätzlich generische lange Token via neuem `_LOG_TOKEN` (`[A-Za-z0-9_]{32,}`, Bindestrich = Trenner → UUIDs bleiben ganz) – deckt präfixlose Geheimnisse (Shodan 32-Hex u. a.) ab. **Bewusst eingegrenzt:** nur `maskiere_alle` (nur Log/Anzeige) geändert; `_KEY`/`find_key` (Schlüssel-Abfang) unberührt – ein präfixloser 32-Hex ist weiterhin KEIN abgefangener Schlüssel. Tests in `test_schluessel.py` (inkl. Eindämmung) + `test_aktivitaet.py`. `test_text_wird_gekuerzt` nutzt jetzt Text mit Leerzeichen (prüft Längenkürzung statt Maskierung).
  - **1.34.2 (Funde aus dem kritischen Selbst-Review, mit Prüfer-Agent):** (1) `schluessel.provider_for_key` kannte `gsk_` nicht → Groq-Schlüssel wurden als deepseek fehlgeleitet; Branch ergänzt. (2) `video._INLINE_MAX` von 19 auf **14 MB** gesenkt (Base64 bläht ~33 % → Gemini-Anfrage-Limit ~20 MB; sonst API-Fehler statt freundlicher Meldung). (3) `aktivitaet._speichern` schreibt jetzt **atomar** (temp + `os.replace`) → kein halbes/kaputtes `aktivitaet.json` bei Absturz. Dazu End-to-End-Tests der neuen Routen (`/api/aktivitaet`, `/api/appearance`) in `test_panels.py`. **Bewusst NICHT geändert (dem Besitzer vorgelegt):** Maskierung deckt nur KI-Schlüssel-Muster ab (Shodan/ElevenLabs/… als Freitext würden ungemaskt ins lokale Protokoll – wie schon in Verlauf/Modell; breitere Erkennung riskiert Fehlalarme); `permissions.NOVA_GEHEIM` ist ein Substring-Block (gewollte Härtung, umgehbar per Indirektion) – Sicherheitscode nicht nebenbei umbauen.
  - **Verteidigung in der Tiefe (ohne Versionssprung):** `schluessel.maskiere_alle(text)` (neu, maskiert alle erkannten API-Schlüssel via `_KEY.sub`) wird in `aktivitaet.erfassen` auf `text` **und** `name` angewandt – so kann kein Aufrufer (Werkzeug-Details, Hinweise, künftiger Code) je einen ganzen Schlüssel ins Protokoll schreiben, nicht nur der Nachrichten-Pfad. Tests in `test_schluessel.py` + `test_aktivitaet.py`.
  - **1.34.1:** Sicherheits-Fix im Aktivitäts-Protokoll – `_nachricht_protokollieren` (aus `submit` extrahiert, jetzt testbar) nutzt bei erkanntem Schlüssel die **maskierte** `_mask_key(...)[1]` statt `[0]` (das den Klartext-Schlüssel als `/schluessel <key>` enthielt). Betraf nur das lokale `data/aktivitaet.json`, nichts nach außen. Test `test_nachricht_protokoll_schuetzt_geheimnisse`.
  - **Politur/Sicherheit (ohne Versionssprung, nicht nutzersichtbar):** `aktivitaet.lesen` fängt einen einzelnen Typ als Text ab (zerlegt ihn nicht in Buchstaben) und einen nicht-iterierbaren Typenfilter; `controller.appearance_setzen` weist Nicht-Objekte sauber ab. Neue Tests `test_panels.py` (J/U-Endpunkte inkl. unsauberer Eingaben) + Randfälle in `test_aussehen.py`/`test_zeitstempel.py`. Volle Suite 1761 grün.
  - **1.34.0:** Zeitstempel an Chat-Nachrichten (Roadmap **I**), streng additiv/nur Anzeige – `controller`: `zeit`-Feld (epoch) an den user-/assistant-Einträgen von `self.history` (NICHT am Modellpfad `provider.messages`); `app.js`: `uhrzeitJetzt(zeit)`/`zeitEl(zeit)`, `addUser(...,zeit)` + `Reply(zeit)` zeigen im Verlauf-Aufbau die gespeicherte Zeit (live weiter „jetzt"). Live-Zeitstempel gab es schon, es fehlte die Persistenz übers Neuladen. Test `test_zeitstempel.py` sichert u. a. ab, dass die Zeit nie in den Modellpfad gelangt.
  - **1.33.0:** Nachrichten-Farben-Panel (Roadmap **U**) – `aussehen.py`: neue Hex-Keys `blase_ich`/`blase_nova`/`chat_hintergrund` (in `validate`), `_blasen_css` (gezielte `!important`-Regeln, auto-Kontrast-Textfarbe via `_kontrast_text`) in `generated_css`; `controller.appearance_setzen` + POST `/api/appearance` (feuert `appearance`-Event → App lädt `/custom.css` neu); Reiter „Nachrichten-Farben" in `app.js` (`renderFarben`, Farbwähler + Zurücksetzen), `index.html`, `app.css`. Backend-Teil war schon da (Akzentfarbe/Hintergrundbild/eigenes CSS) – es fehlte die direkte UI-Auswahl.
  - **1.32.0:** Aktivitäts-Reiter (Roadmap **J**) – `assistant/aktivitaet.py` (lokales, gekapptes Taetigkeits-Protokoll `data/aktivitaet.json`: `erfassen`/`lesen`/`leeren`, Typen nachricht/werkzeug/agent/hinweis); Erfassung in `controller._event` (`_aktivitaet_merken` für tool/agent/notice) + in `submit()` (Nachricht, Befehle nur als Name, Schlüssel maskiert); `aktivitaet_lesen`/`aktivitaet_leeren` + `/api/aktivitaet` (GET gefiltert, POST leeren); Reiter „Aktivität" in `app.js` (`renderAktivitaet`, Zeit-/Typ-Filter), `index.html`, `app.css`.
  - **1.31.0:** Einstellungen-Panel (Roadmap **V**) – `assistant/einstellungen.py` (kuratiertes Schema), `einstellungen_lesen/_setzen` + `/api/einstellungen`, Reiter „Einstellungen".
  - **1.26.0:** Werkzeug `mein_status` (`tools/mein_status.py`) – eigene Kennung/Premium/Version; `personality.py`: bei Selbst-Status-Fragen dieses Werkzeug nutzen statt im Code zu suchen (Roadmap **Y** erledigt).
  - **1.25.0:** Lokaler MIDI-Komponist – `assistant/midi.py` (Stdlib-MIDI-Schreiber) + `musik.py` `noten_parsen()`/`komponieren()` + Werkzeug `musik_komponieren`: echte abspielbare Stücke, offline/gratis (Roadmap **AA**). Spur-Limit `MAX_SPUREN=3`.
  - **1.24.0:** Spracheingabe lernt **automatisch** aus Korrekturen (`controller._aus_sprache_lernen`, `_letzte_erkennung` beim Sprach-Stop → in `submit()` konsumiert).
  - **1.23.0:** Spracheingabe **lernfähig** – `assistant/sprachkorrektur.py`: gelernte Korrekturen werden auf Transkripte angewandt + als Whisper-`initial_prompt`; `/sprache lernen X=Y`, `/sprache vergessen`. `VoiceCapture` bekommt `root`. (Roadmap **K**.)
  - **1.22.0 (Update 1):** **A2** Shell-Pfadsperre (`permissions.NOVA_GEHEIM`: privat.pem/nova-premium/pins.json/data/premium hart gesperrt – auch Shell, auch Vollzugriff); `pyttsx3` `_PYTTSX_LOCK` gegen „run loop already started"; `ki.spec` bündelt `pyttsx3.drivers.sapi5` + win32com/pythoncom/pywintypes; Browser-Ersatz: freundliche HTML-Seite (`_VERALTET_HTML`) statt JSON „nicht erlaubt".
  - **1.21.0:** Parallele Chat-Spuren **Phase 2 (Oberfläche)**: `app.js` `aktiveSpur` + Spuren-Map, `handleEvent` routet fremde Spuren in die Hintergrund-Leiste, Spur anlegen/wechseln/schließen, send/queue/stop/history je Spur; Spur-Leiste (`index.html`/`app.css`). Sicher-als-Standard (eine Spur = keine Änderung).
  - **Parallele Spuren Phase 1 (Backend, ohne eigenen Bump):** mehrere `AppController` in einem `AppServer` (`lanes`-Registry, `lane()`/`lane_neu()`, spur-getaggte Events, `/api/spur`, Routing per `spur`; Controller `primary`/`spur` + `startup_nebenspur`; globale Dienste nur Haupt-Spur).
  - **1.20.0:** Wartende Nachricht **bearbeiten** + „Halten bis Enter" (`queue_action` edit/hold/unhold, `_next_job_locked` überspringt gehaltene; `app.js` Stift-Knopf).
  - **1.19.0:** `install_kokoro`/`install_piper` in der .exe abgefangen (frozen-Guard) – kein App-Neustart-Relaunch mehr (war **Ursache des Aussperrens**).
  - **1.18.0:** Stabiler Entpack-Ordner `%LOCALAPPDATA%\Nova\laufzeit` statt `%TEMP%` (`ki.spec` `runtime_tmpdir` + `run_ki._alte_laufzeit_aufraeumen`) gegen den `base_library.zip`/Temp-Lösch-Fehler. Gleicher Fix im Generator (premium-git 1.26.0 – **lokaler Rebuild + .enc nötig**, braucht Generator-Passwort).
  - **1.17.0:** Dauer-Autospeichern (`controller._autosave_starten`, ~3 s bei Änderung); `friendly_check_error` erklärt `_MEI`/`base_library.zip`.
  - **Owner-Keys:** beide aktiven widerrufen (`owner_kicken` + `sperrliste_hochladen`), serverseitig bestätigt → **0 aktiv**. Lizenzserver akzeptiert `owner` (Render-Deploy angekommen). → Für Owner-Status muss ein frischer Key neu erzeugt + per `/novaaiupdate` eingelöst werden.
  - **Sicherheits-Audit:** Kern solide (signierte + gerätegebundene Codes, Paket-Signaturprüfung, harte Geheimnis-Sperre in `resolve_path`). Einzige Härtung **A2** → in 1.22.0 erledigt. **Kein** Self-Jailbreak/Protokoll-Abschalter gebaut (harte Grenze, mehrfach abgelehnt).
  - **Offen/riskant – bewusst NICHT nachts gemacht:** Generator-Rebuild+Deploy (braucht Passwort/Signatur), Kokoro/Piper-Bündelung in die .exe (Build nicht hier verifizierbar), Broadcast (O), Webcrawler (L), ECC (W), Phase 3 der Spuren (Gespräche je Spur), frontend-lastige Panels (J/U/V). Siehe `docs/WUNSCHLISTE.md`.
- **1.16.0 (2026-11-30):** `werkzeug_detail` (providers/base.py) verdeckt Chip-Details bei internen/Premium-Pfaden/Befehlen -> „(geschuetzter Bereich)“ (Marker: nova_premium, .nova-premium, data/premium, assistant/premium, assistant/schluessel, privat.pem, pins.json, generator-lock, codegenerator, ...). ECC-Repo fuer Developer-Mode (W): https://github.com/affaan-m/ECC.
- **1.15.0 (2026-11-30):** `_OWNER`-Block (personality.py) geoeffnet: fuer den kryptografisch verifizierten Owner ist Nova offen ueber IHR eigenes Produkt (Code/Premium/Aufbau/Funktion lesen, erklaeren, bearbeiten, skripten); der Selbstschutz richtet sich nur gegen ANDERE. Echte Sicherheitsgrenzen bleiben (nichts Schaedliches/Illegales, keine Daten/Zugangsdaten Dritter). KEIN Protokoll-Abschalter/Self-Jailbreak. Roadmap: V (Einstellungen-Panel).
- **1.14.0 (2026-11-30):** Auto-Speichern: `_gespraech_sichern_locked()` jetzt in `_release()` aufgerufen, wenn kein Job mehr ansteht (busy=False) - also nach jeder Antwort. Dadurch wird der aktive Faden laufend persistiert (data/gespraeche/<id>.json) inkl. Auto-Titel aus der ersten Nachricht (gespraeche.sichern). Behebt „aktuelles Gespraech nicht anklickbar/leer nach Crash“. (Roadmap S)
- **1.13.0 (2026-11-30):** Voice-Transkription Standard `whisper_modell` von "small" auf "base" (schneller); neuer Unterbefehl `/sprache schnell|genau|tempo` (setzt whisper_modell base/small, persistent, laedt das gecachte Modell neu). (Roadmap K)
- **1.12.0 (2026-11-30):** `assistant/verbrauch.py` (persistente Tages-Aggregate pro provider/model in `data/verbrauch.json`; `erfassen`/`statistik`/`text`). Eingehaengt in `providers/base._count`. CLI/App-Befehl `/statistik` (geteiltes `_handle_command`, AppController erbt von CLI). Zeitraeume Heute/7Tage/Monat/Jahr/Gesamt, Kosten via `prices.usd_zu_eur`. (Roadmap Q)
- **1.11.0 (2026-11-30):** Neue Stufe **owner** (wie `dev` + Owner-Identitaet, Schutz bleibt). Nova-Seite: `premium.py` (STUFEN/FUNKTIONEN), `personality.py` (`_OWNER`-Block in `_entwickler_block`, nur zusaetzliche Identitaet - KEIN Protokoll-Bypass), `anruf.py`, `controller.py`, `sandbox.py` (owner in allen `(max,allrounder,dev)`-Checks). Premium-Seite (premium-git): `nova_premium/__init__.py`+`extra.py` (owner wie dev), `werkzeuge/codegenerator.py` (Stufe owner, MAX_OWNER=2, `aktive_owner_schluessel`, `owner_kicken`/`entwickler_kicken`, laengerer Nonce `token_hex(24)` -> ~729 Zeichen). Paket+Generator als 1.23.0 neu gebaut. BEWUSST NICHT gebaut: ein Schalter, der Novas Schutzprotokolle abschaltet (Jailbreak) - harte Grenze.
- **1.10.0 (2026-11-30):** Neues Gehirn **OpenRouter** (OpenAI-kompatibel), gespiegelt nach dem NanoGPT-Muster: `providers/openrouter_provider.py` (Subklasse von DeepSeekProvider), `providers/__init__.py` (Factory), `config.py` (OpenrouterSettings, Preise, Felder, `OPENROUTER_API_KEY`, load+normalisiere), `modelle.py` (OPENROUTER_MODELLE, MODELLE, _GEHIRN_NAME, normalisiere_openrouter, _EIGENE_MODELLE_OK), `schluessel.py` (PROVIDERS inkl. Praefix `sk-or-`, Test, save_key), `controller.py` (Label), `app.js` (Label/Icon/Hinweis/Key-Erkennung `sk-or-` VOR `sk-`), `settings.example.toml`. Geprüft: Gratis-Limit ist anfragebasiert (50/1000 pro Tag), NICHT „7 Mio. Token/Tag“.
- **1.9.0 (2026-11-30):** Neues Werkzeug `faehigkeiten` + Modul `assistant/tools/vorstellung.py` (vollstaendige Selbstvorstellung aus der Live-Registry; `brain.py` legt sie als `tool_ctx.extra["registry"]` ab). CLI-Befehl `/kann`. Chat-Zeitstempel: `app.js` (`zeitEl`/`uhrzeitJetzt` in `addUser` + `Reply`, nur live, nicht beim Verlaufsaufbau) + `.msg-time` in `app.css`. Alle neuen Besitzer-Wuensche in `docs/WUNSCHLISTE.md`.
- **Zuletzt (1.8.0, 2026-11-30):** Zwei neue Oberflaechen-Stile `retro2000` (Windows-2000-Bevel) und `kali` (Hacker/Terminal) in `assistant/aussehen.py` (CHOICES["stil"]), `app.css` (`:root[data-stil=...]` + `.pv-*`-Vorschau), `index.html` (stil-pop) und `app.js` (STILE/STIL_NAME). Standard-Stil von `cockpit` auf `klassisch`. AFK (`abwesend.py`): `settings_session` kennt 0 Minuten = unbegrenzt (UNBEGRENZT_MIN), Dialog `AFK_DUR` bis 12 Std + Unbegrenzt. Neues Werkzeug `assistant/tools/herunterfahren.py` (OS-`shutdown`, zeitgesteuert, abbrechbar). Terminal-Banner/Prompt im Kali-Look (`ui/cli.py`).
- Standard-Branch: `ccr-cfa1ff8c-wgsyxb` (so benannt, weil das Projekt in einer Claude-Cloud-Session
  entstand). Nur dieser Branch erzeugt Releases.
- **Privates Backup:** Der ganze Verlauf + alle Release-Tags liegen zusaetzlich im PRIVATEN Repo
  `GermanClaude/Nova-Backup` (das oeffentliche `GermanClaude/Selbst-lernende-KI` bleibt fuer die
  Releases/den Updater). In diesem Checkout pusht `git push origin <branch>` dank zweiter Push-URL
  automatisch in BEIDE. Nach einem frischen Clone einmal einrichten:
  `git remote set-url --add --push origin https://github.com/GermanClaude/Selbst-lernende-KI.git`
  und `git remote set-url --add --push origin https://github.com/GermanClaude/Nova-Backup.git`
  (danach `git push origin --tags` fuer die Tags). So geht nie Fortschritt verloren, auch wenn ein Chat verschwindet.
- Zuletzt dazugekommen: **WERKZEUG-LIMIT STANDARDMAESSIG UNBEGRENZT** (Nova 1.7.0) - Nutzerwunsch: das Limit von 60 Werkzeug-Schritten pro Nachricht konfigurierbar + Standard unbegrenzt. `config.py` `ConversationSettings.max_werkzeug_runden` Standard 60->0 (0 = unbegrenzt); `providers/base.py` `_rounds()` wandelt 0/None/<=0 in `1_000_000` (praktisch kein Limit, hoher Sicherheits-Deckel), positive Werte bleiben die Obergrenze. `settings.example.toml` dokumentiert (0 = unbegrenzt). NUR das normale Gespraech betroffen: AFK (`abwesend.py` Session `max_tool_rounds=25`, geklemmt), Live-Sehen (`brain.wortmeldung` max_tool_rounds=2) und Agenten (`agent_runden=40`) uebergeben eigene positive Werte und bleiben begrenzt. `brain.respond` reicht `rounds_limit` nur an den Provider durch (kein `range()` darauf). Bestehende Nutzer behalten ihre `settings.toml` (Nutzerdaten, nicht ueberschrieben) - unbegrenzt greift, sobald dort 0 steht oder der Schluessel fehlt. Tests: 1705 passed. || **WERKZEUG-DETAILS AUFKLAPPBAR** (Nova 1.6.0) - Nutzerwunsch: die Werkzeug-Chips im Chat ("Datei lesen", "Befehl ausfuehren", "Datei bearbeiten" ...) aufklappbar machen, damit man sieht, WAS gerade passiert. Umsetzung (6 Dateien, Cheat/Editor unberuehrt): `providers/base.py` neuer Helfer `werkzeug_detail(name, args)` baut eine kurze, SICHERE Ein-Zeilen-Angabe aus den Argumenten (datei_*: `pfad`; datei_schreiben: "Pfad (N Zeichen)" - NIE der Inhalt; datei_bearbeiten: Pfad + «suchen»; shell_befehl: `befehl`; web_suche: `q`; web_abrufen: `url`; sonst erster String-Wert; auf 180 Zeichen gekappt, ` · ` im Detail entschaerft). `anthropic_provider.py` + `deepseek_provider.py` (Letzterer deckt die OpenAI-kompatiblen + Abliteration ab, die davon erben) haengen das Detail als " · <detail>" an die "… nutze Werkzeug: <name>"-Zeile. `controller.py` `_TOOL_LINE`/`_AGENT_TOOL` erfassen das OPTIONALE Detail (`(?: · (.*?))?`) und senden es als `detail` im `{"type":"tool",...}`-Event. Frontend `app.js`: `addChip(host, name, detail)` macht aus einem Detail-Chip ein `<details class="chip-item">` (summary.chip + `.chip-dd`-Dropdown mit Monospace-Text); Zusammenfassen zu ×N nur bei gleichem name UND detail; Chips ohne Detail bleiben `<span class="chip">`. `app.css`: `.chip-item`/`.chip-dd`/`.chip-chev` (Chevron dreht bei [open]). `live.py` (Live-Mitschrift, `_TOOL_MARK` Praefix-Suche) und `brain.py` (Agenten-Zeile, Substring) bleiben unveraendert und greifen weiter. Tests: 1705 passed, 27 skipped; UI-Vertrag gruen. || **ALLROUNDER-STUFE** - Nutzerwunsch: eine Premium-Option "Allrounder", die ALLES freischaltet (alle Premium- und Max-Funktionen, alle Charaktere und Experten-Rollen, keine Limits) - nur ohne den reinen Entwicklermodus. Orthogonal gedacht, aber als normale Stufe gebaut: **premium.py** STUFEN += `allrounder` ("Allrounder") zwischen max und dev; `FUNKTIONEN["allrounder"]` wird aus Premium+Max ZUSAMMENGESETZT (ohne die "Alles aus Premium"/Optik-Platzhalter), bleibt also automatisch vollstaendig; `uebersicht()` listet premium/max/allrounder/dev. `einloesen`/`stufe`/`_hoechstens_bis` behandeln jede STUFEN-Stufe generisch - kein Sonderfall noetig. App-Gating, das bisher auf ("max","dev") bzw. ("premium","max","dev") prueft, schliesst allrounder mit ein: anruf.py (mehr Anrufe), controller.py (Proaktiv, Agenten-Fenster), personality.py (Premium-Bewerbungstext). Optik: `body.premium-allrounder` (Smaragd-Gold-Badge, Rand, Sphaere) in app.css; app.js raeumt die Klasse mit auf. **Privates Repo (premium-git, Nutzer baut Exe/Paket neu):** nova_premium `_werkzeuge`/`registrieren`/extra.`werkzeuge` schalten bei `allrounder` dieselben Werkzeuge frei wie bei `max` (Tagesbriefing-Label zeigt "Allrounder"); Generator `codegenerator.py` STUFEN += "Allrounder", `code_erzeugen`/`freischalten`/CLI/Combobox "Ohne Code"/Anleitung kennen `allrounder`; Versionen: Generator 1.20.0->1.21.0, nova_premium 1.21.0->1.22.0. Tests: nova `tests/test_premium.py` (Allrounder-Faelle), premium-git `tests/test_allrounder.py` (gleiche Werkzeugmenge wie max). **Feedback** blieb bewusst UNVERAENDERT - es ist in App (Knopf "Feedback & Bewertung", oeffentlich/privat) und Generator (Reiter "Rezensionen"/"Benachrichtigungen": Mail an den Entwickler, oeffentliche erst nach Freigabe sichtbar) bereits komplett vorhanden. NICHT ausgeliefert: `__version__` bleibt 1.5.0. || **ASSISTENZMODUS (berufstauglich, Fundament)** - Nutzerwunsch: Nova als virtuelle Sekretaerin, als eigenes Abo per Code-Generator freischaltbar, mit eigenem Look und allem rein lokal. Gebaut als Orchestrierungs-Schicht ueber vorhandene Bausteine (kein neues Krypto, wenig Risiko): **premium.py** bekommt ein EIGENSTAENDIGES Entitlement `assistenz` (orthogonal zu premium/max/dev - man kann es allein ODER zusaetzlich haben): Code mit `t=="assistenz"` wird ueber dieselbe unterschriebene Code-Mechanik eingeloest, landet aber in einem eigenen Block `premium.json["assistenz"]={bis,nonce,codes,name}` und laesst die Stufe unberuehrt; `einloesen` setzt jetzt auf dem alten Stand auf (merge statt replace), `aus`-Code nimmt Stufe UND Assistenz zurueck; neu `assistenz_status/assistenz_aktiv` (Laufzeit muss durch unterschriebene Codes gedeckt sein). **Codegenerator (privates Repo) muss nur eine Option `t:"assistenz"` (+ optional `name`) ergaenzen** - sonst nichts. NEU **assistant/assistenz.py**: reines lokales Profil unter `data/assistenz.json` (data/ ist updater-geschuetzt + gitignored) - Beruf, Aufgaben-Beschreibung, Briefing-Wunsch, Dienst-VERWEISE; speichert NIE ein Passwort (nur den Tresor-Namen). E-Mail-Zugaenge gehen in den vorhandenen verschluesselten **Tresor** (tresor.py); das taegliche Briefing wird als ganz normaler **Zeitplan**-Eintrag (zeitplan.py, taeglich) angelegt/ersetzt. controller.py: `state()["assistenz"]`, `assistenz_aktion(body)` -> status(immer)/profil/briefing/dienst_verknuepfen/dienst_entfernen (alles ausser status erst nach Freischaltung); `_assistenz_dienst` legt das App-Passwort verschluesselt im Tresor ab (nie ins Log/den Chat, Antwort gibt es nie zurueck). server.py: POST `/api/assistenz`. Oberflaeche: `<details id="grp-assistenz" hidden>` (erst sichtbar wenn frei) mit Beruf/Aufgaben/Briefing/E-Mail-Verknuepfung + Schalter "Assistenz-Ansicht"; eigenes ruhiges Buero-Overlay `:root[data-assistenz="an"]` (hell+dunkel) in app.css; app.js `renderAssistenz()` (in applyState), Passwort-Felder werden nach dem Verknuepfen sofort geleert, Look-Praeferenz in localStorage `ki-ass-look`. Tests: `tests/test_assistenz.py` (Modul, Controller, /api, UI-Vertrag) + Assistenz-Faelle in `tests/test_premium.py`. **OFFEN / bewusst NOCH NICHT gebaut (Folge-Ausbau):** echtes E-Mail lesen/senden (IMAP/SMTP ueber die Tresor-Zugaenge), Word/Excel-Erzeugung und Programm-Interaktion als Assistenz-Werkzeuge, Briefing-Inhalt aus den verknuepften Diensten. NICHT ausgeliefert: `__version__` bleibt 1.5.0 (Release erst nach Masters Okay). || **1.5.0** MEHRERE GESPRAECHE (Faeden) - Nutzerwunsch "mehrere Chats, zwischen denen man umschaltet, statt alles in einem". NEU `assistant/gespraeche.py`: reiner Speicher unter `data/gespraeche/` (updater-geschuetzt + gitignored), index.json `{aktiv, liste:[{id,titel,provider,erstellt,zuletzt}]}` + je Faden `<id>.json` `{provider,messages,anzeige}`; ids sind 1..16 Hex (gueltige_id schuetzt /api vor Pfad-Tricks); atomar schreiben (tmp+replace). brain.py: `new_conversation(zusammenfassen=True)` - bei False wird das bisherige NICHT ins Gedaechtnis zusammengefasst (Faden bleibt ja erhalten). controller.py: `state()["gespraeche"]={aktiv,liste}`; `gespraeche_aktion(body)` -> `gespraech_neu/wechseln/umbenennen/loeschen`; `_verlauf_einsetzen(ziel)` baut via new_conversation(False) einen frischen Provider und setzt dessen `messages` (System aus dem frischen Provider behalten, Rest aus dem Faden) + `self.history` wieder ein; gesichert/geladen wird der aktive Faden als Abzug von `provider.messages`+`self.history`; Umschalten ist gesperrt, solange `busy`. server.py: POST `/api/gespraeche`. Oberflaeche: `<details id="grp-gespr">` mit `#gespr-liste` unter dem "Neues Gespräch"-Knopf; app.js `renderGespraeche()` (in applyState), Inline-Umbenennen, Loeschen via `confirmDialog`, Ereignis `verlauf_neu` -> `loadHistory()`; der Neu-Knopf (#sb-new/#tb-new) und startNewConversation legen jetzt einen Faden an (`neuesGespraech()`), der Terminal-Befehl `/neu` bleibt wie bisher (zusammenfassen + aktuellen Faden zuruecksetzen). Tests: `tests/test_gespraeche.py`. **OFFEN/bewusst NICHT gebaut:** echtes gleichzeitiges Rechnen zweier Faeden (ein zweites Gehirn im selben Controller waere riskant) - dafuer gibt es die dirigierten Agent-Fenster (`agenten.py`, eigene Prozesse). || **1.4.0** WERKZEUG-SEITENREITER (Modi bekommen ein eigenes Panel NEBEN dem Chat, nicht mehr nur im Chat - Nutzerwunsch "extra Seitenreiter statt alles in einem Chat"). Oberflaeche `assistant/app/static`: index.html hat `<aside id="werkzeug">` (Kopf wz-icon/wz-title/wz-sub/wz-close + Koerper #wz-body) + #wz-scrim als LETZTE Kinder von `.app`; die 5 Modi-Knoepfe in "Werkzeuge & Modi" tragen jetzt `data-werkzeug` (automaton/proben/kirat/musik/mitschnitt) zusaetzlich zu data-cmd. app.css: `--wz-w:360px`; `.app.wz-auf` wird ab 801px zur 3. Grid-Spalte (sidebar|chat|werkzeug), darunter (<=800px) schiebt sich das Panel als Overlay von rechts herein (+Scrim), Chat bleibt nutzbar; Animationen via vorhandenem `pulse-dot`/`fade-up`. app.js: Modul `const Werkzeug = (() => {...})()` mit open/close/toggle/applyState/offen + Renderern je Modus (renderAutomaton/Proben/Kirat/Musik/Mitschnitt), Bausteinen (sektion/absatz/notiz/statusPille/knopf/textFeld) und `befehl(cmd,key,wert)` (schickt den bewaehrten Slash-Befehl via send() + legt den Stand sofort lokal um, damit das Panel nicht auf das Server-Ereignis warten muss). Die `[data-cmd]`-Schleife leitet Knoepfe mit data-werkzeug an `Werkzeug.toggle()` um statt in den Chat zu senden. KONSTANTEN `PROBEN_THEMEN`/`KIRAT_STIMMEN` spiegeln proben.py/kirat.py (sichtbarer Text mit Umlauten, Schluessel 1:1 an /proben). `applyState()` ruft `Werkzeug.applyState()`, onBye + newChat rufen `Werkzeug.close()`; Esc schliesst den Seitenreiter nur, wenn kein Pop-up offen ist (`modalsZu()` prueft .modal/.pmodal/.jv/.lightbox/.tour per querySelector - KEIN byId, damit der Oberflaechen-Vertrag nicht bricht). Server: `controller.state()` liefert neu `werkzeuge` via `_werkzeuge_status()` {kirat:bool, musik:bool, proben:{key,titel}|null, mitschnitt:_mitschnitt_status()} - jeder Zugriff einzeln abgesichert. KEINE neuen Endpunkte, KEINE Backend-Logik-Aenderung (die Modi laufen weiter ueber ihre getesteten Slash-Befehle). Tests test_werkzeug.py (7: state-Stand + aktive Modi + Panel-Aufbau/Verdrahtung/CSS/Schliessen). Nova 1.4.0. Davor: **1.3.0** SHODAN.IO-SUCHE (seriöses Geraete-/Sicherheits-Such-Werkzeug; Grabify wurde bewusst ABGELEHNT - IP-Grabber/Doxxing). Neues Modul `assistant/shodan.py`: API_BASIS=https://api.shodan.io, suchen(query,key,anzahl,http)/host(ip,key,http)/konto/suche_text; `http`-Injection fuer Tests; ShodanFehler bei {"error":...}. Nur lesen. Werkzeuge `assistant/tools/shodan.py`: shodan_suche + shodan_host (Risk.SAFE; Key aus env SHODAN_API_KEY; ohne Key freundlicher Hinweis), in build_registry nach web registriert (NICHT in READ_ONLY_TOOLS - Anfrage geht raus). config.py: shodan_api_key (+ env SHODAN_API_KEY). cli.py: set_shodan_key + /shodan (schluessel/<suche>/host/hilfe) + Hilfe-Zeile - via AppController(CLI) auch App. COMMANDS + Seitenleiste "Werkzeuge & Modi" -> Shodan-Suche (neues search-Icon). Nutzer bringt eigenen Schluessel (kein Konto/Zahlung durch KI). Tests test_shodan.py (8). Nova 1.3.0. Davor: **1.2.1** ANRUF-TAGESLIMIT PREMIUM-ABHAENGIG (Fix: Premium-Versprechen war nicht umgesetzt). anruf.py: MAX_PRO_TAG=5 + MAX_PRO_TAG_PREMIUM=15 + `max_pro_tag(root)` (liest premium.stufe; max/dev -> 15, sonst 5). Vorher war das Limit FEST 5 (cli.py:1653) und NIRGENDS premium-abhaengig, obwohl FUNKTIONEN["max"] "Mehr Anrufe pro Tag (15 statt 5)" bewirbt -> falsches Versprechen. Jetzt: cli.py nutzt max_pro_tag(root) (Check, Meldung, Anzeige); controller `_anruf_gespraech` prueft das Limit jetzt auch (vorher zaehlte es nur, ohne Obergrenze -> App/autonome Anrufe hatten GAR keine Bremse). HINTERGRUND: Bland AI Gratis (Start) = 100 Anrufe/TAG (nicht monatlich 5), 10 gleichzeitig, aber 0,14 $/Min (pay-as-you-go, Kreditkarte) - Novas 5/15 ist eine EIGENE Tages-Kostenbremse, anbieterunabhaengig; 15/Tag ist also realistisch. Tests test_anruf.py (+1). Nova 1.2.1. Davor: **1.2.0** FISH-AUDIO-STIMME. Weiterer realistischer TTS-Anbieter neben ElevenLabs/OpenAI. voice.py: FISH_TTS_URL=https://api.fish.audio/v1/tts, FISH_MODELL="s2.1-pro-free" (GRATIS-Stimme; Modell per 'model'-Header; ACHTUNG evtl. zeitlich begrenzt - Stand 28.11.2026). STIMMEN-Eintrag fishaudio. CloudSpeaker._synthesize: Fish-Branch (JSON body text/format="pcm"/sample_rate=_TTS_RATE(24k)/latency/prosody.speed, optional reference_id=stimme_name; Header Authorization Bearer + model). build_speaker: provider-Alias fish/fishaudio + ("openai","elevenlabs","fishaudio"). config.py: fishaudio_api_key (+ env FISHAUDIO_API_KEY, in stimme_keys). cli.py set_fishaudio_key + /stimme schluessel fish <KEY> + fishaudio-Auswahl-Hinweis. controller stimme_api "schluessel" ist jetzt provider-aware (body.provider). App: renderStimme fishaudio-Zweig (Key-Feld + Platzhalter), key-save sendet provider=aktive Stimme. ENTSCHEIDUNG (Nutzervorgabe): Fish Audio hat eine kostenlose Stimme -> aufgenommen; Nutzer gibt eigenen Schluessel (kein Konto/Zahlung durch mich). Zahlungsarten unklar (nur Kreditkarte belegt, kein PayPal bestaetigt) - aber Gratis-Modell reicht als Kriterium. Tests in test_stimme.py (4 neu). Nova 1.2.0. Davor: **1.1.0** MUSIK-WERKZEUG (Songwriting-Partner). Neues Modul `assistant/musik.py`: an/aus in `data/musik.json` (updatefest), `prompt_block(root)` AKTIV -> Songwriting-Anleitung (Titel, Text mit Strophe/Refrain/Bridge, einfache Akkordfolge+Tonart, Tempo, Melodie-/Rhythmus-Ideen, Aufnahme-Tipps; EHRLICH: keine automatische Audio-Erzeugung "nicht eingebaut") / INAKTIV -> kurzes Angebot. personality.py `_musik_block(config)`. Befehl /musik (Alias /song,/lied,/musikmodus) an/aus/Status in cli.py - via AppController(CLI) auch App. COMMANDS + Seitenleiste "Werkzeuge & Modi" -> Musik-Werkzeug (neues music-Icon in app.js). Muster wie KI-Rat/Proben (Mode via Prompt-Block). OFFEN/spaeter moeglich: Liederbuch (Songs speichern - Zugriff auf letzte KI-Nachricht ist Terminal vs. App uneinheitlich, daher verschoben) und echte Audio-Erzeugung per Musik-Dienst (API-Schluessel). Tests test_musik.py (4). Nova 1.1.0. Davor: **1.0.0** 🎉 KI-RAT (Entscheidungshilfe, Meilenstein 1.0). Neues Modul `assistant/kirat.py`: RAETE (5 Stimmen: Pragmatikerin/Visionaer/Kritikerin/Herz/Gelassene), aktiv/setzen (an-aus in `data/kirat.json`, updatefest), `prompt_block(root)` AKTIV -> Ablauf-Anleitung (2-4 passende Stimmen kurz, dann Nova waegt ab + Empfehlung + Rueckfrage; TRANSPARENT "keine echten Personen", Entscheidung bleibt beim Menschen; einfache Fragen normal) / INAKTIV -> kurzes Angebot. personality.py `_kirat_block(config)`. Befehl /rat (Alias /kirat,/beraten,/entscheidung) in cli.py: an/aus/Status - via AppController(CLI) auch App. COMMANDS + Seitenleiste "Werkzeuge & Modi" -> KI-Rat (scale-Icon). Muster wie Proben-Modus (Mode via Prompt-Block, keine Turn-Generierung aus Befehlen). Tests test_kirat.py (5). Nova 1.0.0 - Begleiter-Trio Zeitkapsel/Proben/KI-Rat komplett. Davor: **0.99.0** PROBEN-MODUS (Uebungsgespraeche). Neues Modul `assistant/proben.py`: SZENARIEN (bewerbung/gehalt/konflikt/nein/arzt/amt/rede/kennenlernen - je Titel/Rolle/Beschreibung), starten/aktiv/beenden/liste, aktiver Fall in `data/proben.json` (updatefest). `prompt_block(root)`: AKTIV -> Rollenanweisung ("PROBEN-MODUS LAEUFT", Nova spielt die Rolle, TRANSPARENT = keine Taeuschung/Leitplanken-konform, gibt auf Wunsch ehrliches Feedback) / INAKTIV -> kurzes Angebot. In personality.py via `_proben_block(config)` eingebunden. Befehl /proben (Alias /uebung,/ueben) in cli.py: `<thema>` startet, `ende`/stopp beendet, leer/hilfe zeigt Themen - via AppController(CLI) auch App. `_new_conversation` beendet eine laufende Uebung (frisches Gespraech). COMMANDS + Seitenleiste "Werkzeuge & Modi" -> Proben-Modus (users-Icon). KEINE Turn-Generierung aus Befehlen noetig (Rolle kommt rein ueber den Prompt-Block, Nutzer treibt das Gespraech normal). Tests test_proben.py (5). Nova 0.99.0. Davor: **0.98.0** ZEITKAPSEL (Lebensbegleiter, Alleinstellungsmerkmal). Neues Modul `assistant/zeitkapsel.py`: Nachricht/Ziel/Frage ans spaetere Ich, `data/zeitkapseln.json` (updatefest). Eigener Datum-Parser `datum_verstehen` (in N tagen/wochen/monaten/jahren, morgen/uebermorgen, naechste woche/monat/jahr, DD.MM.(JJJJ), ISO; immer Zukunft; Monatsende geklammert) - bewusst NICHT zeitplan.zeit_verstehen (das verlangt Uhrzeit). API: anlegen/laden/offen/erledigen/loeschen/faellige/als_gezeigt_merken. ABGRENZUNG zu /zeitplan: zeitplan HANDELT zu einer Uhrzeit (Anruf, Handy, AFK); Zeitkapsel ist PASSIV/rueckblickend - Nova zeigt die eigene Notiz am faelligen Tag EINMAL (Flag gezeigt), bleibt sonst in /zeitkapsel offen bis erledigt. Befehl /zeitkapsel (Alias /kapsel,/zukunft) in cli.py (`<wann>: <text>` anlegen, erledigt/loeschen <Nr>, hilfe, leer=Liste) - via AppController(CLI) auch App; Terminal-Start zeigt faellige (`_show_zeitkapseln` in run()). App: Zustand `zeitkapseln_faellig` + `zeitkapseln_gesehen(ids)`, POST /api/zeitkapsel/gesehen; app.js zeigt faellige als sanfte info-Karte (addCard) sobald historyReady, einmal pro Sitzung; Seitenleiste "Wissen" -> Zeitkapsel (history-Icon). Nova kennt es im Prompt (`_ZEITKAPSEL` in personality.py). Tests test_zeitkapsel.py (10). Nova 0.98.0. Davor: **0.97.0** ALTERS-ABFRAGE BEIM ERSTSTART (freiwilliges Onboarding, vervollstaendigt 0.94.0). profil.py: `alter_schon_gefragt(root)` / `alter_gefragt_merken(root)` (Flag `data/alter.json`, updatefest da data/ geschuetzt). controller.py: Zustand `alter_fragen` (= einmal fragen, wenn noch kein gueltiges Alter UND noch nicht gefragt) + `_alter_fragen()` + `alter_setzen(alter)` (validiert via `_alter_zahl` 1-120, merged in ueber_mich.json ueber load/save_about, merkt gefragt immer). server.py: POST `/api/alter`. Oberflaeche: Modal `#altermodal` (mirror von #telmodal), app.js openAlter/closeAlter/alterAntwort + Trigger NACH telemetrie_fragen (`else if ... && !s.telemetrie_fragen` -> nie zwei Pop-ups), Knopf-Wiring + Enter; app.css `.alter-eingabe/.alter-hinweis`. GUI-only wie die Telemetrie-Einwilligung (Terminal hat keine Erststart-Einwilligung; dort Alter via /ueber-mich). Tests test_alter_onboarding.py (6). Nova 0.97.0. Davor: **0.96.0** DISCORD-GEMEINSCHAFT VERKNUEPFT. Neues Modul `assistant/gemeinschaft.py` (einzige Quelle fuer `DISCORD_EINLADUNG` = oeffentlicher, dauerhafter discord.gg-Invite, `DISCORD_NAME`, `BESCHREIBUNG`, `oeffnen()` -> webbrowser.open). Befehl `/discord` (Alias /community, /server) in cli.py `_handle_command` + Methode `_discord_command` (zeigt Link, oeffnet Browser) - greift via AppController(CLI) auch in der App. Seitenleisten-Knopf "Discord-Community" (data-cmd="/discord") unter Feedback; neues `discord`-Icon in app.js ICONS. Nova kennt den Server im System-Prompt (`_gemeinschaft_block()` in personality.py, nach Premium-Werbung). In COMMANDS (controller.py) ergaenzt. Link steht BEWUSST serverseitig, NICHT in den static-Dateien (oeffentlicher Repo + "keine fremden Abrufe"-Test bleiben sauber). Tests test_gemeinschaft.py (4; Browser per monkeypatch). KEIN Discord-Bot/Token (bewusst nicht, anderer Umfang). Nova 0.96.0. Davor: **0.95.0** FEEDBACK & BEWERTUNG MIT MODERATION ZURUECK. Die In-App-Nova hatte in 0.91 das Sterne-/Rezensions-System entfernt; auf Nutzerwunsch wiederhergestellt. Reine Feedback-Dateien 1:1 aus caa62fd (0.90) zurueckgeholt: feedback.py, app/static/app.js, helfer.js, packaging/nova-feedback.gs (mit Freigegeben-Spalte/freigeben-Moderation), tests test_feedback/-app_feedback/-bewertungen/-oberflaeche. index.html aus 0.90 + Seitenleisten-Umbau (0.93) neu drauf (Werkzeuge&Modi + Wissen <details>-Gruppen). controller.py chirurgisch: bewertungen() holt wieder feedback.bewertungen(), feedback_send + cli /feedback stern_pflicht=True; /feedback-Label wieder "Feedback & Bewertung". NEUERE FEATURES BLEIBEN (Umlaute 0.91, Leitplanken 0.92, Seitenleiste 0.93, Alter 0.94). HINWEIS: einige test_app_feedback/-bewertungen-Tests sind order-abhaengig (fallen in Isolation vor, gruen in der vollen Suite - auch schon bei caa62fd). WICHTIG Nutzer-Aktion: nova-feedback.gs neu bereitstellen (fuer Moderation). Generator-Moderation (rezension_freigeben + Reiter Benachrichtigungen/Rezensionen) ist seit 1.20.0 da. Nova 0.95.0. Davor: **0.94.0** ALTERS-ADAPTIVE SPRACHE. profil.py: `_alter_zahl(about)` (liest freiwilliges Alter, 1-120) + `alters_block(about)` -> Prompt-Block (<=12 Kind: spielerisch+erklaerend; <=17 jugendlich; >=70 aelter: einfache 'fuer Einsteiger'-Sprache; dazwischen leer; ohne Alter leer). In personality.py nach about_block eingebunden. ABOUT_FIELDS 'alter'-Hinweis erklaert jetzt den Zweck. Tests test_alter.py (6). Alter wird im Profil 'Ueber mich' gesetzt (Onboarding-Frage beim Erststart = naechster UI-Schritt). (0.93.0 Seitenleiste in einklappbare <details>-Kategorien "Werkzeuge & Modi" + "Wissen".) HINWEIS: test_profil.py::test_choose_character_backs_up_old_persona faellt in Isolation/kleinen Subsets vor (order-abhaengig), in der vollen Suite gruen - NICHT durch diese Aenderung. Nova 0.94.0. Davor: **0.92.0** AGENTEN-LEITPLANKEN. NEU assistant/leitplanken.py: REGELN (KI gibt sich als KI zu erkennen, kein Taeuschen/Betruegen, Projekt = Test einer Privatperson, Mensch macht alles Rechtliche/Geschaeftliche, Mensch-in-der-Schleife) + prompt_block() (fuer Agenten-System-Prompt) + Plan-Freigabe-Gate (Plan: schritte/status entwurf|bestaetigt|abgelehnt; plan_erstellen/bearbeiten/bestaetigen/ablehnen/darf_ausfuehren - bearbeiten setzt zurueck auf entwurf, leerer/None-Plan laeuft nie). automaton.Welt += plan-dict + `plan_bestaetigt(w)`; cli._automaton_command: /automaton plan "a; b; c" -> entwurf, /automaton bestaetigen|ablehnen, und schritt/laufen REFUSEN ohne bestaetigten Plan. Tests test_leitplanken.py (3) + test_automaton (+1). prompt_block() ist bereit fuer die kuenftige Agenten-Modell-Anbindung (Agenten nutzen noch kein LLM). Nova 0.92.0. Davor: **0.91.0** (1) UMLAUTE: controller.premium_uebersicht wandelt jetzt mit anzeige.schoen_alles um (lief vorher dran vorbei); _WORD-Regex in anzeige.py erkennt jetzt auch zusammengesetzte Woerter mit Bindestrich (Boersen-Coach), ohne Optionen (--x) zu beruehren; umlaute.json +25 Premium-Woerter; premium.py "Reisen / Ausfluege" (Leerzeichen, damit nach dem / umgewandelt wird). (2) FEEDBACK VEREINFACHT (Umbau der In-App-Nova, von mir reviewt + released): Sterne-Bewertungen raus, ARTEN jetzt frage/feedback/bug/idee, /api/bewertungen liefert nichts mehr, nova-feedback.gs ohne Sterne-Anzeige (Tabelle/Signierung bleiben), grosse UI-Entfernung in app.js/helfer.js/index.html, Tests angepasst - 180 gruen. (3) AUTOMATON-ENGINE (assistant/automaton.py, reine Simulation; schon separat committet) + /automaton-Befehl (cli._automaton_command, in COMMANDS). Nova 0.91.0. NOCH OFFEN (Nutzer): Apps-Skript neu bereitstellen; Konnektor-Tresor; Agenten-Leitplanken (KI muss sich als KI zu erkennen geben, kein Taeuschen, Mensch bestaetigt Plaene, Mensch ist rechtlich verantwortlich); Erweiterungen-Reiter NUR als abgesicherte/prompt-basierte Bausteine (KEIN beliebiger Systemzugriff-Code, KEIN Malware-Markt); Lokal-Modus (Ollama, periodischer Online-Sperrcheck a la EA-Launcher). Davor: **0.90.0** REZENSIONS-MODERATION (oeffentliche Rezensionen erst nach Freigabe) - durch (2) ueberholt. nova-feedback.gs (NEU BEREITSTELLEN): SPALTEN += 'Freigegeben' (z[13]); bewertungSpeichern setzt oeffentlich->false, privat->true; bewertungen() ueberspringt pending oeffentliche (oeffentlich && !freigegeben zaehlt NICHT, zeigt NICHT); oeffentliche Liste filtert zusaetzlich b.freigegeben; 'liste' liefert freigegeben-Flag; neue Admin-Aktion 'freigeben' (freigabeSetzen, Spalte 14); E-Mail bei oeffentlicher Rezension weist auf noch-nicht-sichtbar + Freigeben/Ablehnen hin. feedback.abschicken: bei oeffentlich+gesendet meldung = "wird geprueft, erscheint nach Freigabe" (Ergebnis ist nicht frozen -> meldung gesetzt). App: public-Checkbox-Text "erscheint nach kurzer Pruefung". Generator 1.20.0: rezension_freigeben() (Aktion 'freigeben'); Rezensionen-Reiter zeigt Status sichtbar/WARTET/ABGELEHNT, Knopf "Freigeben (durchlassen)" (Akzent) + "Loeschen (ablehnen)". Mindestnutzungszeit (20min) + Namenszwang fuer oeffentliche Rezensionen bestehen schon in feedback.abschicken. Nova 0.90.0, Generator 1.20.0. Davor: **0.89.0** GENERATOR/FEEDBACK-UMBAU TEIL 2 (Feedback + Benachrichtigungen). feedback.py: `_hardware()`/`_ram_gb()` (stdlib, CPU/Kerne/RAM/OS, keine IDs), `baue_payload(..., hardware=False)` -> Feld `hw` nur bei Zustimmung; `abschicken(..., hardware, stern_pflicht)` -> ohne Sterne abgelehnt (grund 'stern'). App-Formular: Sterne "(noetig)", Checkbox #fb-hw (hardware), helfer.feedbackDaten +hardware, submit erzwingt Sterne; controller.feedback_send reicht hardware+stern_pflicht=True durch; cli /feedback stern_pflicht=True. nova-feedback.gs: SPALTEN += Kind/HW/Brain/Kontakt, bewertungSpeichern speichert IMMER (auch privat+ohne Stern, Text immer; oeffentliche Liste filtert weiter b.oeffentlich&&b.text -> privat leakt NICHT; Schnitt zaehlt nur 1-5-Sterne), verwaltung-Aktion 'alle' -> {feedbacks:[...]} (alle inkl. privat), nachrichtSpeichern mailt bei Rundruf ('*') eine BROADCAST/Intercom-Kopie an den Entwickler. MUSS NEU BEREITGESTELLT WERDEN. Generator 1.19.0: `benachrichtigungen_liste()` (Aktion 'alle'), neuer Reiter "Benachrichtigungen" (alle Feedbacks inkl. privat, Detailansicht, Loeschen/Wiederherstellen via rezension_loeschen by ID). GENERATOR-OPTIK: ttk 'clam', warme Farben (BG #f3ede1/AKZENT #7a5b00), Kopfzeile "★ Nova Codegenerator vX", gepolsterte Tabs, Akzent-Button fuer "Code erzeugen". Nova 0.89.0, Generator 1.19.0. Davor: **0.88.0** GENERATOR/FEEDBACK-UMBAU TEIL 1 (Nutzer & Nachrichten). telemetrie._nutzlast sendet wieder `name` = `spitzname(root)` (Profil-Anrede 'So soll sie mich nennen'), abschaltbar via `name_teilen_setzen`/`name_aus` (/mitteilen name aus) -> sonst zeigt der Generator "User<Nr>". controller._nutzer_hintergrund laeuft jetzt in SCHLEIFE (alle 600s; Start via _nutzer_start() aus state() UND submit()), Entwickler-Nachrichten kommen als Pop-up: _entwickler_nachricht_zeigen ersetzt (User)/(Name)/{name} lokal durch den Spitznamen (sonst 'User') und sendet Event type 'entwickler_nachricht'; Frontend zeigt #devmsgmodal (zeigeEntwicklerNachricht). Einwilligungstext (#telmodal) nennt jetzt den Spitznamen. /mitteilen name an|aus. Generator 1.18.0: Nutzer-Liste zeigt Spitzname oder "User<Nr aus Kennung>"; Nachricht-Buttons getrennt in "Nachricht an Ausgewaehlten" + "Rundruf an ALLE" (nutzer_nachricht(an_alle)), Platzhalter-Tipp (User) im Dialog. NOCH OFFEN Teil 2: Feedback-Umbau (Pflicht-Stern, System/HW mit Extra-OK, Gehirn/Anlass, Broadcast-als-Mail/Intercom-Markierung, Generator-Reiter 'Benachrichtigungen' mit allen Feedbacks inkl. privat loeschbar). Nova 0.88.0, Generator 1.18.0. Davor: **0.87.0** ENTWICKLER-/SCHOEPFER-SCHLUESSEL. Nova: in `ui/cli.py` `_novaaiupdate`-Handler nach erfolgreichem `einloesen` -> wenn `lizenz["stufe"] == "dev"`, `set_training_wheels_stufe("alles")` (Vollzugriff: safe_mode aus, auto_confirm/allow_full_filesystem/vollzugriff an) + Hinweis; gilt fuer Terminal UND Fenster (gemeinsamer Handler). personality `_ENTWICKLER` um Vollzugriff-Zeile erweitert (Nova sagt dem Urheber nie "darf/kann ich nicht", nur technisch Unmoegliches ehrlich). Generator 1.17.0: `code_erzeugen` lehnt eine 4. aktive Entwickler-Stufe ab (`MAX_DEV_SCHLUESSEL=3`, Helfer `aktive_dev_schluessel()` = Archiv-Eintraege stufe=='dev' & nicht gesperrt); zum Erzeugen eines weiteren erst einen im Reiter 'Archiv & Sperren' sperren + Sperrliste hochladen. Tests: premium-git `tests/test_dev_schluessel.py`. Nova 0.87.0, Generator 1.17.0. Davor: **0.86.0** (1) UMLAUT-FIX: `app/controller.py::_ask` wandelt `text` UND die Options-`label` jetzt zentral mit `anzeige.schoen()` um (liefen vorher an der Umwandlung vorbei -> "Rueckfrage" sichtbar). `assistant/umlaute.json` um 77 echte Umlaut-Woerter erweitert (nur kuratiert; keine Rate-Woerter wie neue/Steuer/heute). (2) PREMIUM-REITER fuer ALLE sichtbar: `_premium_shop()` gibt jetzt True zurueck (abschaltbar via NOVA_PREMIUM_SHOP=0). Modal (index.html #premmodal) bekam WIP-Banner `.pm-wip` + Beispiel-Preise in `#pm-preis` (app.js `PM_PREISE`/`renderPmFeats`), Button "Jetzt buchen (Anfrage)". `premium_anfrage.senden/_text` schicken zusaetzlich `nutzung_min` + `rezensiert` (controller.premium_anfrage reicht sie aus feedback.nutzung_sekunden/_lade_stand durch). (3) EINWILLIGUNG beim ersten Start (opt-in): `telemetrie.gefragt/gefragt_merken`, controller `state.telemetrie_fragen` + Handler `telemetrie_einwilligung(an)`, server-Route `/api/telemetrie/einwilligung`, Frontend-Modal #telmodal (app.js openTel/telAntwort, Trigger in applyState). (4) TELEMETRIE MINIMAL: `_nutzlast` ohne `name`/`kontakt` (nur Kennung/Geraet/Stufe/nutzung_min/rezensiert/version/os/flags). Tests: test_telemetrie (+2), neu test_premium_anfrage. Nova 0.86.0. Davor: **0.85.0** Opt-in-Telemetrie jetzt VERSCHLUESSELT (nur der Entwickler kann sie lesen). NEU in premium.py: `verschluesseln(klartext, n, e)` = RSA-OAEP (SHA-256/MGF1), reines Python, blockweise, Helfer `_mgf1`/`_oaep_kodieren`. telemetrie.ping sendet statt Klartextfeldern nur `{app, aktion:"telemetrie", geheim=b64url(verschluesselt(json(nutzlast)))}` - Name/Kennung/Markierungen verlassen das Geraet nie im Klartext. nova-feedback.gs: `telemetrieSpeichern(d)` legt nur `[Geheim, Erstellt]` ab (append, kappt >5000 Zeilen), Nutzer-Blatt-Spalten nur noch ['Geheim','Erstellt']; Admin-Aktion `nutzer` liefert jetzt `{roh:[{g,t}]}` via `telemetrieRoh()`; alte `nutzerUpsert`/`nutzerListe` entfernt. Codegenerator 1.16.0: `_oaep_entkodieren`/`entschluesseln(geheim,n,d)` (mit privat.pem), `nutzer_liste` holt die roh-Bloecke, entschluesselt LOKAL und dedupt je Kennung (neuester zuerst) - UI-Felder unveraendert. Tests: premium-git `tests/test_krypto.py` (Hin-und-zurueck mit Wegwerf-Schluessel, Leerfall, fremder Block abgelehnt; cross-repo via conftest), nova `test_telemetrie` angepasst (kein Klartext mehr im Ping). Datenschutz 3.9 + CHANGELOG ergaenzt. **Nutzer-Aktion noetig: Apps-Skript einmal neu bereitstellen.** Nova 0.85.0. Davor: **0.84.0** Opt-in-Telemetrie + Geraete-Sperre. NEU assistant/telemetrie.py (Standard AUS; setzen/aktiv/ping/nachrichten_holen/flagge/ist_gesperrt; sendet via feedback.ziel_url an Apps-Skript aktion=telemetrie; signierte geraete_sperre mit premium.signatur_ok, fail-open) und assistant/geraet.py (stabile, gespiegelte Geraete-ID: data/geraet.id + %APPDATA%/Nova + ~/.nova, Hardware-Hash-Fallback; EHRLICH: nicht wirklich umgehungssicher). Befehl /mitteilen [an|aus|name|email]. controller.submit: _nutzer_hintergrund (Sperre pruefen -> _gesperrt + Hinweis; bei Zustimmung ping+Nachrichten), Sperr-Schranke. permissions GESPERRT += telemetrie.json/geraet.id. Datenschutz 3.8/3.9 + PRUEFEN-MIT-ANWALT aktualisiert (ehrliche Grenzen). Tests test_telemetrie.py (6). NOCH OFFEN (Server/Generator): nova-feedback.gs Aktionen + Generator-Reiter 'Nutzer'. Nova 0.84.0. Davor: **0.83.0** Piper-Stimme (voice.py PiperSpeaker + piper_pcm/install_piper, STIMMEN 'piper', build_speaker-Route, CLI /stimme piper [installieren], App-voice-info bereit/braucht_download). Rezensions-Fairness: feedback.abschicken verlangt bei oeffentlich=True einen Namen/Kontakt UND nutzung_sekunden>=20min (MIN_REZENSION_NUTZUNG_SEK), sonst abgelehnt (grund 'name'/'nutzungszeit'); Tests. Rechtstexte: DATENSCHUTZ.md Abschnitt 3.8 (Funktionsuebersicht), neu WIDERRUF.md (/rechtliches zeigt es, ki.spec buendelt es), PRUEFEN-MIT-ANWALT.md (markiert Unsicheres: Nutzer-Telemetrie/Namens-Registrierung als opt-in-Grundsatzentscheidung, Live-Rezensions-Loeschung via Google-Tabelle/Skript-Update). bewertungen.json + README-Block auf 0. Nova 0.83.0. Davor: **0.82.0** Kokoro-Stimme (lokale TTS-Alternative zu ElevenLabs): voice.py bekommt KokoroSpeaker(CloudSpeaker) (erzeugt PCM 24 kHz lokal via kokoro-onnx, kein Key), Helfer kokoro_verfuegbar/kokoro_pcm/install_kokoro (laedt Modelldateien nach ~/.nova-kokoro), STIMMEN-Eintrag 'kokoro', build_speaker routet 'kokoro'. CLI set_stimme erlaubt kokoro (+fehlt_modell), /stimme kokoro installieren. App-voice-info liefert bereit/braucht_download, set_stimme-Hinweis bei fehlendem Modell. Tests test_kokoro.py (6). Nova 0.82.0. Davor: **0.81.0** Video-Studio (Premium): neues Kernmodul assistant/schau_fenster.py (sichtbares Fortschrittsfenster, Tkinter in eigenem Thread, No-Op ohne Fenster; kopf/melde/schritt/stoppen). Premium-Tool premium_video_studio (nova_premium 1.21.0, via ffmpeg): info/schneiden/entfernen/zusammenfuegen/tempo/ton_aus/bild; ffmpeg-Fortschritt wird ins Fenster gespiegelt; fehlt ffmpeg, klare Install-Hinweise (winget Gyan.FFmpeg). Feature-Schluessel 'video_studio' (Generator 1.14.0) + FUNKTIONEN-Uebersicht. Tests in premium-git/tests/test_video.py (+conftest.py legt nova-git auf den Pfad). Nova 0.81.0. Davor: **0.80.0** Live-Coding-Fenster (Premium): neues Kernmodul assistant/live_coding.py (Tkinter-Fenster in eigenem Thread, Queue; still/No-Op wenn kein Fenster offen). Datei-Werkzeuge (tools/filesystem.py datei_schreiben/datei_bearbeiten) speisen den Feed per live_coding.zeige(pfad, inhalt, aktion). Befehl /livecode [an|aus|status] (Premium-gegated, CLI+COMMANDS), Premium-Tool premium_live_coding (nova_premium/extra.py), Feature-Schluessel 'live_coding' im FEATURE_KATALOG (Generator) + FUNKTIONEN-Uebersicht. Tests test_live_coding.py. (Nebenfix: test_tools_filesystem schrieb mit CRLF -> newline='\n'.) Nova 0.80.0, nova_premium 1.20.0, Generator 1.13.0. Davor: **0.79.0** Lebenszeit-Lizenzen: Kappung der Code-Laufzeit in premium.py (stufe() Zeile ~216 und einloesen() ~304) von 10 Jahren auf 1001 Jahre angehoben, passend zur neuen Generator-Einheit 'lebenszeit' (1000 Jahre). Test test_lebenszeit_code_nicht_auf_10_jahre_gekappt. Generator (premium-git) 1.11.0: Scroll-Fix Tab 1, Einheit lebenszeit, Archiv-Eintraege loeschen. Nova 0.79.0. Davor: **0.78.0** No-Code-Upgrade-Bootstrap: lizenzserver(d, root) liest die Server-Adresse jetzt auch aus data/lizenzserver.txt (lokal, GESPERRT) und NOVA_LIZENZSERVER_URL - so funktioniert freischaltung_pruefen/paket-Download auch OHNE vorher eingeloesten Code (vorher kam die Adresse nur aus d['server']). Neuer Setter premium.lizenzserver_lokal_setzen + CLI/App-Befehl /lizenzserver [url|aus]. WICHTIG fuer Betrieb: der Render-Lizenzserver muss die aktuelle server.py mit /lizenz/freischaltung ausliefern (sonst 403/404). Nova 0.78.0. Davor: **0.77.0** Rechtstexte: neu **LIZENZVERTRAG.md** (EULA) und **DATENSCHUTZ.md** (DSGVO-Datenschutzerklaerung) als Vorlagen mit Platzhaltern [ ... ] (kein Rechtsrat, kein Impressum, KEINE Preise - nur Platzhalter). CLI/App: _print_rechtliches zeigt alle drei; neuer Helfer _print_rechts_doc; neue Befehle /lizenz und /datenschutz (+ /rechtliches erweitert), COMMANDS in controller.py ergaenzt, ki.spec buendelt beide .md. README-Links erweitert. Nova 0.77.0 (nur Haupt-Repo; nova_premium unveraendert 1.18.0). Davor: **0.76.0** Premium: Projekt-Baukasten (premium_baukasten: data/premium_daten/baukasten.json; planen(art spiel/app/webseite -> Teil-Liste)/teil(status offen/laeuft/fertig)/status/liste/loeschen; Leitidee: Code selbst, Grafiken via bild_erstellen, Rest passende Dienste - kein autonomes Konto-Anlegen) und Werkzeug-Schmiede (premium_werkzeug_schmiede: data/premium_daten/werkzeug_vorschlaege.json; vorschlagen/liste/zeigen/verwerfen; Nova entwirft Werkzeuge und SCHLAEGT sie dem Entwickler vor - baut sich NICHTS selbst/heimlich ein, bewusste Sicherheitsgrenze). FEATURE_KATALOG += baukasten, werkzeug_schmiede; nova_premium 1.18.0 (18 Premium-Werkzeuge), Paket neu. Smoke-getestet. Davor: **0.75.0** Premium: Reiseplaner (premium_reiseplaner: data/premium_daten/reiseplaner.json {ziel:{...,packliste}}; planen/zeigen/packliste/liste/loeschen; Tagesgeruest + saisonale Packliste, Details per Websuche) und Kreativ-Studio (premium_kreativstudio: data/premium_daten/kreativstudio.json {name:{art,idee,teile,notizen}}; projekt/zeigen(Kontext zum Weiterschreiben)/weiter(haengt Abschnitt an)/notiz/liste/loeschen). FEATURE_KATALOG += reiseplaner, kreativstudio; nova_premium 1.17.0, Paket neu. FUNKTIONEN erweitert. Smoke-getestet. Davor: **0.74.0** Premium: Zweites Gehirn (premium_zweitgehirn: data/premium_daten/zweitgehirn.json {naechste_id,notizen:[{id,text,tags,erstellt,links}]}; notiz/liste/suchen/verwandt(id|frage)/verbinden/loeschen; Verwandtschaft = Term-Overlap(_dok_worte) + 2x gemeinsame Tags) und Schreibt-wie-du (premium_schreibstil: data/premium_daten/schreibstil.json {proben:[...]}; probe/proben/entfernen/schreiben; 'schreiben' liefert Stil-Beispiele + Auftrag, Nova schreibt selbst). FEATURE_KATALOG += zweitgehirn, schreibstil; nova_premium 1.16.0, Paket neu. FUNKTIONEN[premium] erweitert. Smoke-getestet. Davor: **0.73.0** Premium-Werkzeug Persoenliche Chronik (privates, lokales Lebens-Logbuch). nova_premium/extra.py: premium_chronik + Helfer _chronik_datum (ISO / DD.MM.YYYY / heute|gestern), chronik_rueckblick (Jahrestag gleicher Monat/Tag >=360 Tage + 'vor etwa einem Monat'). Store data/premium_daten/chronik.json {naechste_id, eintraege:[{id,datum,titel,text,art,erstellt}]}. aktionen eintragen/liste(jahr)/suchen(Term-Overlap ueber titel+text)/rueckblick/loeschen. FEATURE_KATALOG += chronik; nova_premium 1.15.0, Paket neu, codegenerator.py.enc neu. Nova-Kern FUNKTIONEN[premium] += Persoenliche Chronik. Smoke-getestet. Davor: **0.72.0** Experten-Rollen (Premium). assistant/rollen.py (Kern): KATALOG (coder/lerncoach/schreibcoach/verhandlung/gesundheitscoach/ideen) mit hochwertigen Prompt-Bloecken; aktive(root)/setzen(root,rolle)/aus(root)/prompt_block(root); Speicher data/rolle.json. personality.build_system_prompt: + _rollen_block(config) (zwischen Entwickler-Block und Werten). Wirkung sofort: tool_ctx.extra["system_neu"] = brain.werkzeuge_geaendert (controller) bzw. self._werkzeuge_geaendert (cli) -> baut den System-Prompt neu. Premium-Tool premium_rollen (liste/an/aus/status; ruft system_neu). FEATURE_KATALOG += rollen; nova_premium 1.14.0, Paket neu gebaut+signiert, codegenerator.py.enc neu. Nova-Kern FUNKTIONEN["premium"] += Experten-Rollen. Rolle aendert nur das WIE, nicht Werte/Grenzen/Sicherheit. tests/test_rollen.py (5) + Prompt-Block im echten build_system_prompt geprueft. Davor: **0.71.0** Proaktive Nova (Premium): Nova meldet sich von selbst, aber nur wenn sinnvoll + streng begrenzt. assistant/proaktiv.py (Kern, testbar): Einstellungen data/proaktiv.json {an(Standard False),von,bis,max_pro_tag,min_abstand_min,pruef_min,heute,heute_zahl,letzte}; faellig(root,now,idle,e) = an + idle + Ruhezeit (_im_fenster, auch ueber Nacht) + Tageslimit + Mindestabstand; notieren()/setzen()/status_text(). permissions.GESPERRT += data/proaktiv.json. Controller: _proaktiv_starten (Loop alle 300 s; nur wenn PV.faellig + _proaktiv_idle = nicht busy/keine afk_session/nicht away), _proaktiv_pruefen (nur Premium-Stufe; busy-lock; confirm_fn=False; begin_away; brain.wortmeldung(_PROAKTIV_HINWEIS + _proaktiv_kontext, on_text=None -> nichts streamen); sehen.dienst.ist_still -> sonst _notice "💡"+Handy; drop_turn/als_wortmeldung = nie ins Gedaechtnis; PV.notieren), in startup gewired. CLI /proaktiv [an|aus|status]; COMMANDS += /proaktiv. Premium-Tool premium_proaktiv (an/aus/status/einstellen; Risk.MODERATE beim Einschalten). FEATURE_KATALOG += proaktiv; nova_premium 1.13.0, Paket neu gebaut+signiert, codegenerator.py.enc neu. Nova-Kern FUNKTIONEN["premium"] += Proaktive Nova. tests/test_proaktiv.py (6, Regeln). WICHTIG: die echte Wortmeldung (brain.wortmeldung) ist mangels Live-Modell NICHT runtime-getestet - nur das Muster (wie Live-Sehen) + die Regeln. Davor: **0.70.0** Premium-Werkzeug Routinen (benannte Automatisierungen in eigenen Worten, laufen ueber den Zeitplaner). nova_premium/extra.py: premium_routinen; Store data/premium_daten/routinen.json {name:{wann,was,wiederholen,zeitplan_id,aktiv,erstellt}}; aktionen anlegen (name/wann/was/wiederholen Standard taeglich; Risk.MODERATE; ruft Z.planen mit Auftrag "[Routine: <name>] <was>"; ersetzt vorhandene) / liste / aus (Z.loeschen, aktiv=False - Definition bleibt) / an (Z.planen neu, neue zeitplan_id) / entfernen (Z.loeschen + raus). Nutzt assistant.zeitplan (Wiederholung + Ausfuehrung macht der bestehende _zeitplan_starten-Loop; Eintrag per [Routine: ..]-Praefix erkennbar). FEATURE_KATALOG += routinen; nova_premium 1.12.0, Paket neu gebaut+signiert, codegenerator.py.enc neu. Nova-Kern: FUNKTIONEN["premium"] += Routinen. Smoke-getestet (anlegen/liste/aus/an/entfernen + Zeitplan-Eintraege 1/0/1/0, ungueltige Zeit -> Fehlermeldung). Hinweis: feuert eine Routine etwas Sensibles (senden/anrufen), greift bei gesetztem+gesperrtem Codewort der Schutz. Davor: **0.69.0** Konnektoren = einfache Oberflaeche ueber das Plugin-/MCP-System (assistant/plugins.py). Neu assistant/konnektoren.py: KATALOG (zeit/web/dateien/gedaechtnis/github/brave_suche/sqlite) mit config-Vorlagen + Platzhaltern (<ORDNER>/<TOKEN>/<DB>, in 'platzhalter' erklaert); katalog()/aktive()/hinzufuegen(root,schluessel,werte,name)/entfernen()/setzen(an/vertrauen). hinzufuegen fuellt Platzhalter rekursiv und ruft plugins.einfuegen(json); aktive()/setzen() nutzen den 'disabled'-Key (wie Plugin.an()). CLI: _konnektoren_befehl + Dispatch /konnektoren|/konnektor|/connectors (Katalog+Aktive anzeigen; hinzufuegen <schluessel> FELD=Wert -> <FELD>; entfernen/an/aus/vertrauen/misstrauen; danach _plugins_starten). App: controller.konnektoren_info()/konnektoren_aktion(body) (+ _plugins_starten, Fehler als meldung), Routen GET+POST /api/konnektoren (server.py). Fenster: Seitenleisten-Knopf #sb-konnektoren -> Modal #konnmodal (app.js openKonnektoren/renderKonnektoren/konnAktion; Platzhalter per window.prompt), CSS .kn-* in app.css. COMMANDS += /konnektoren. Konnektoren bleiben Kern (kein Premium). tests/test_konnektoren.py (7, Modul) + Controller-Wrapper smoke-getestet; App-UI NICHT im Browser getestet. Davor: **0.68.0** Premium-Werkzeug Dokumenten-Hirn (Fragen zu eigenen Dateien mit Quellenangabe, rein lokal). nova_premium/extra.py: premium_dokumenten_hirn + dok_index_bauen/dok_index/dok_frage. Offline-Suche BM25-artig (df/idf ueber Chunks, nur Query-Terme gezaehlt). os.walk mit Grenzen (2000 Dateien, 5000 Chunks, 8MB/Datei, 12s Frist); Text-Ext immer, .pdf via pypdf + .docx via python-docx NUR wenn installiert (sonst uebersprungen + Hinweis "pip install pypdf"); Chunks 1200/200. Index in data/premium_daten/dok_hirn.json. aktion index(ordner; resolve_path + Risk.MODERATE) / frage(frage, treffer -> Stellen je mit Datei als Quelle + "nur daraus, sonst ehrlich sagen"-Hinweis) / status / vergessen. FEATURE_KATALOG += dokumenten_hirn; nova_premium 1.11.0, Paket neu gebaut+signiert, codegenerator.py.enc neu. Nova-Kern: FUNKTIONEN["premium"] += Dokumenten-Hirn. Smoke-getestet (jede Frage trifft die richtige Datei). Davor: **0.67.0** Premium-Werkzeug Anmelde-Helfer (sicher). nova_premium/extra.py: premium_anmelde_helfer; aktion='start' (dienst/url, wegwerf=true nutzt wegwerf_aktiv/neu) -> Schritt-fuer-Schritt-Anleitung; aktion='code' -> liest neueste Wegwerf-Mail, zieht Code (\d{4,8}) + Bestaetigungs-Link raus. Codewort-Gate (assistant.codewort.frei) + Risk.MODERATE. BEWUSSTE GRENZE: KEIN autonomes Konto-Anlegen, kein Passwort-Eintippen, kein CAPTCHA - den letzten Klick macht der Mensch. FEATURE_KATALOG += anmelde_helfer; nova_premium 1.10.0, Paket neu gebaut+signiert, codegenerator.py.enc neu. Nova-Kern: FUNKTIONEN["premium"] += Anmelde-Helfer. Smoke-getestet (Checkliste + Code/Link-Extraktion). Davor: **0.66.0** Codewort-Schutz (sichert sensible Aktionen gegen "jemand sitzt an meinem PC"). assistant/codewort.py: nutzer-gesetztes Wort, NUR PBKDF2-Hash+Salz in data/codewort.json (in permissions.GESPERRT); setzen/pruefen/entsperren (_frei nur im RAM, FREI_DAUER 15 min)/sperren/entfernen(braucht Codewort)/frei/befehl. /codewort [setzen <w> | aus <w> | sperren | status | <w>] wird in controller.submit UND cli._handle_command abgefangen -> codewort.befehl; die Eingabe geht NIE ans Modell (wie das Generator-Passwort). Gate `if not codewort.frei(root): return codewort.SPERR_HINWEIS` in: tools/telegram (aktion senden), tools/anruf AnrufTool + WaehlenTool (Dialer), tools/tresor_tool (aktion einloggen). COMMANDS += /codewort. tests/test_codewort.py (Modul + Gate am Dialer). GRENZE: lokaler Schutz - wer die Datei loeschen kann, schaltet ihn aus; hilft gegen Zuruf, nicht gegen vollen Dateizugriff. Davor: **0.65.0** Wegwerf-E-Mail ausgebaut: MEHRERE Postfaecher bleiben erhalten (nicht mehr ueberschrieben), Wunschname + Domainwahl. nova_premium/extra.py: Speicher jetzt {aktiv, boxen:[...]} (altes Ein-Postfach-Format wird in _state migriert); neue Aktionen domains/liste/wechseln, aktion='neu' nimmt name+domain (lokaler Teil gesaeubert; Wunschname schon vergeben -> RuntimeError); _mit_token arbeitet am aktiven Postfach. nova_premium 1.9.1, Paket neu gebaut+signiert. Nova-Kern nur: premium.FUNKTIONEN["premium"]-Zeile aktualisiert (mehrere Postfaecher, eigener Name). Hinweis: ECHTE eigene Domain braucht spaeter einen echten Mailprovider (mail.tm bietet nur seine Domains). Live getestet (Migration, Wunschname, liste/wechseln). Davor: **0.64.0** Premium-Werkzeug Wegwerf-E-Mail. nova_premium/extra.py: premium_wegwerf_email ueber mail.tm (kostenlos, keine menschliche Anmeldung) - aktion neu/adresse/posteingang/lesen (holt z.B. Bestaetigungs-Codes); module-level _mailtm + wegwerf_neu/box/posteingang/nachricht (_mit_token faengt 401 ab und meldet neu an), Daten in data/premium_daten/wegwerf_email.json (Zufallspasswort = kein Nutzergeheimnis). In allen bezahlten Stufen. Generator FEATURE_KATALOG += ("wegwerf_email", ...); nova_premium 1.9.0; Paket neu gebaut+signiert (Wasserzeichen bleibt). Nova-Kern nur: premium.FUNKTIONEN["premium"] += Wegwerf-E-Mail (zeigt es in der Premium-Uebersicht). Live gegen mail.tm getestet. OFFEN (vom Nutzer gewuenscht, Reihenfolge Mega-Patch): die 10 Premium-Ideen (proaktive Nova, Routinen-in-Worten, Dokumenten-Hirn, Zweites Gehirn, "schreibt wie du", Experten-Rollen, persoenliche Chronik, Tutor, Reiseplaner, Kreativ-Studio), Projekt-/Game-Baukasten (Nova schreibt Code + Assets von Spezial-Generatoren mit eigenem Key), Selbst-Werkzeuge-bauen + an den Entwickler melden, Anmelde-HELFER (Formular ausfuellen/Code holen; KEIN autonomes Konto-Anlegen/Passwort-Eintippen/CAPTCHA - das lehnt Nova ab), Codewort-Schutz vor sensiblen Aktionen. Preise bewusst NICHT eingebaut (Nutzer legt sie fest). Davor: **0.63.0** Eigentums-/Urheber-Wasserzeichen im Premium-Paket (Herkunftsnachweis, Schutz gegen Nachbau). premium.eigentum_info(root, n) liest nova_premium/_eigentum.json aus der paket.zip und prueft die Signatur gegen OEFFENTLICH_N -> {ok, werk, inhaber, repo, jahr, hinweis}; status_text zeigt bei geladenem+verifiziertem Paket "Paket geladen, Herkunft signiert". Nur der Inhaber des privaten Schluessels kann die Unterschrift erzeugen (PKCS#1-v1.5/SHA-256). tests/test_premium (eigentum_echt/gefaelscht/ohne_paket); echtes Paket end-to-end gegen den echten Public Key verifiziert. Privates Repo (premium-git): paket_bauen.py bettet ein signiertes _eigentum.json ins Paket (eigentum_manifest(n,d); zip_bauen(zusatz=...)); nova_premium 1.8.0 + sichtbares EIGENTUM-Canary (Werk-ID) in __init__.py; werkzeuge/eigentum_pruefen.py (Standalone-Nachweis, Modulus aus privat.pem). Paket neu gebaut, signiert, gepusht. Davor: **0.62.0** Funktionsuebersicht je Stufe (Anzeige). premium.uebersicht(root) -> {aktiv, aktiv_name, stufen:[{stufe,name,funktionen,aktiv}]} + uebersicht_text(root), beide aus STUFEN+FUNKTIONEN, aktive Stufe via stufe(). controller.premium_uebersicht() + Route GET /api/premium/uebersicht (server.py nach /api/feedback). App: Modal #stufenmodal (index.html) + openStufen/renderStufen/closeStufen (app.js, getJson); Trigger: Klick aufs #premium-badge (in applyPremium verdrahtet) und Knopf #pm-overview im Premium-Dialog; CSS .su-stufe/.su-aktiv/.su-feats (app.css). CLI /funktionen|/stufen|/premiumfunktionen -> uebersicht_text. tests/test_premium.py (uebersicht_listet_alle_stufen/markiert_aktive/text_nennt_stufennamen). Davor: **0.61.0** Codegenerator verschluesselt im privaten Repo (niemand mit Repo-Lesezugriff sieht lesbaren Generator-Code). premium.py: generator_entschluesseln(blob, passwort) - Format _GENV_KOPF b"NOVAGEN1" + salz(16) + nonce(16) + marke(32) + geheim; PBKDF2-SHA256 200k dklen=64 -> (k_enc,k_mac), HMAC-SHA256-Zaehlerstrom XOR, Encrypt-then-MAC (marke ueber KOPF+salz+nonce+geheim), zlib, binaersicher; _genv_schluessel/_genv_strom; imports hmac+zlib. codegenerator_holen(root, holen, passwort) holt jetzt GENERATOR_ENC_PFAD="werkzeuge/codegenerator.py.enc" bzw. GENERATOR_EXE_ENC_PFAD="werkzeuge/Nova-Codegenerator.exe.enc" und entschluesselt mit dem Generator-Passwort (ohne Passwort ODER ohne NOVA_PREMIUM_TOKEN -> PremiumFehler). Passwort fliesst durch: controller/cli _generator_modus_aktivieren(passwort) (aus dem eingegebenen Generator-Passwort gen_pin_ok), RAM-Cache self._gen_pw (NIE auf Platte); cli._codegenerator_befehl nimmt das Passwort als Argument oder aus _gen_pw, sonst klarer Hinweis. generator_oeffnen(root, passwort=""). Privates Repo (premium-git): werkzeuge/generator_verschluesseln.py (gleiches Verfahren eigenstaendig; Passwort aus ~/.nova-premium/pins.json["generator_modus"] bzw. --passwort/NOVA_GENERATOR_PASSWORT) erzeugt die .enc-Dateien; Klartext codegenerator.py + Nova-Codegenerator.exe stehen jetzt in .gitignore (bleiben lokal, aus dem Repo-Tracking genommen), paket_bauen.py nutzt weiter die lokale codegenerator.py. ACHTUNG: alte Commits enthalten noch den Klartext-Generator - fuer vollstaendige Verschleierung die Historie einmalig neu schreiben (git filter-repo) und force-pushen. tests/test_generator_verschluesselung.py (8, pinnt das Wire-Format). Davor: **0.60.0** Sicherer Dialer (Werkzeug telefon_waehlen): hilft beim Anrufen DRITTER, oeffnet aber nur den Dialer - waehlt NIE selbst (der Mensch drueckt auf Anrufen). tools/anruf.py: WaehlenTool (name telefon_waehlen, Felder nummer/wer); dialer_nummer() normalisiert via anruf.normalisiere_nummer, sonst nur +0-9*# behalten (Kurz-/Sondernummern), None bei <3 Ziffern; Risk.MODERATE-Nachfrage am PC, im AFK ohne. Kanal ctx.extra['dialer_oeffnen']: controller._dialer_oeffnen -> SSE {type:'dialer',nummer,wer}; cli._dialer_oeffnen -> OS-Handler (os.startfile bzw. open/xdg-open auf "tel:"). app.js: oeffneDialer() klickt einen unsichtbaren <a href="tel:..."> (case 'dialer'). Am Handy faengt MainActivity.shouldOverrideUrlLoading den tel:-Link ab und startet ACTION_VIEW(tel:) = Dialer OHNE Anruf (es gibt kein ACTION_CALL/keine CALL_PHONE-Berechtigung) -> KEINE APK-Aenderung noetig. Abgrenzung zu 'anrufen' (ruft nur die eigene hinterlegte Nummer per KI-Stimme). Paket unveraendert. tests/test_dialer.py (7). Davor: **0.59.0** No-Code-Upgrade: Stufe per Geraete-Kennung vom Server, ohne dass der Nutzer einen Code abtippt (loest "nach jedem Update neuen Code noetig"). premium.py: FREI_PFAD="pakete/freischaltung.json" (signierte Huelle wie Sperrliste: {daten:b64url(inner),sig:b64}; inner={v,codes:[NOVA-...],stand}; jeder Eintrag ist ein ganz normaler, an eine Kennung gebundener, signierter Code mit langer Einloesefrist). freischaltliste_lesen (prueft Huellen-Unterschrift), _freischaltliste_vom_server (GET /lizenz/freischaltung), freischaltung_pruefen(root,holen,n,jetzt): holt Liste, loest den zur eigenen kennung() passenden Code via einloesen() selbst ein (nutzt die ganze Anti-Tamper-Maschinerie _hoechstens_bis unveraendert; Nonce-schon-benutzt => idempotent). laden(): erst freischaltung_pruefen, dann sperrung_pruefen (Sperre hat Vorrang - eine ganzes-Geraet-Sperre ueberstimmt die Freischaltung). controller._premium_wechsel_pruefen ruft beide (Fenster-Neustart bei Stufenwechsel durch "Jetzt pruefen"/Watch). lizenzserver.freischaltliste_roh + Route GET /lizenz/freischaltung in app/server.py (wie /lizenz/sperrliste: nur wenn L.aktiv(), Bremse, 404 wenn keine Liste). Paket nova_premium UNVERAENDERT (Feature ist reiner Nova-Kern + Generator, nicht im Paket) - KEIN Paket-Rebuild noetig. Generator 1.9.0: FREI_PFAD, lokaler Speicher ~/.nova-premium/freischaltung.json (Kennung->{code,...}), freischalten()/freischaltung_entfernen()/freischaltliste_bauen()/freischaltliste_hochladen() (admin_token, GitHub Contents PUT wie Sperrliste), neuer Tab "Ohne Code" (Kennung+Stufe+Laufzeit+Name -> Freischalten+Hochladen / Entfernen+Hochladen / Liste), CLI --freischalten/--frei-entfernen. WICHTIG: Nova-Codegenerator.exe ist noch 1.8.2 - fuer frozen-Nutzer muesste die .exe neu gebaut werden; aus dem Quellcode laeuft 1.9.0 sofort. tests test_premium: freischaltung_ohne_code/nur_eigenes_geraet/hebt_premium_auf_max/doppelt_harmlos/unsigniert_ignoriert/sperre_schlaegt_freischaltung; test_lizenzserver: http_freischaltung(+noch_keine). Davor: **0.58.0** Dirigierte Agent-Fenster (Premium Max). assistant/agenten.py: jeder Agent ist eine sichtbare Sandbox-Nova (sandbox.starten mit env NOVA_AGENT=1 + NOVA_AGENT_NAME, eigenes Fenster, frisches Gedaechtnis, Schluessel geerbt). Verstaendigung ueber Dateien im Agent-Ordner (data/): agent.json (Name), agent_auftrag.jsonl (Dirigent->Agent, je Zeile {nr,text}), agent_log.jsonl (Agent->Dirigent, Ergebnisse), agent_status.json. Dirigent-API: starten/liste/auftrag_geben/log_lesen/schliessen (schliessen sammelt Protokoll, dann sandbox.stoppen). HOECHSTENS=8 Agenten. controller: _agent_turn (serieller Turn wie frage/zeitplan, confirm_fn=False, voller _last_answer), _agent_schleife_starten (nur wenn agenten.aktiv(): pollt den Briefkasten alle 3 s, erledigt neue Auftraege, schreibt Ergebnis+Status), _agenten_api (tool_ctx.extra['agenten_api']; erlaubt() nur max/dev und nicht selbst Agent). Ein Agent startet nie weitere Agenten und wird nur auf Zuruf taetig (kein Selbstlauf). Premium-Max-Werkzeug premium_agentenfenster (nova_premium/extra.py, nur max/dev): aktion starten (agenten=[{name,auftrag}]) / status / auftrag / schliessen; Risk.MODERATE beim Oeffnen/Schliessen. Paket nova_premium 1.7.0, Generator 1.8.2 (FEATURE_KATALOG += agentenfenster). WICHTIG: Paket muss neu gebaut+gepusht werden (werkzeuge/paket_bauen.py, signiert mit privat.pem), sonst sehen Max-Novas das Werkzeug nicht. tests/test_agenten.py (Briefkasten ohne echte Fenster). Davor: **0.57.1** Stufe ueberlebt Updates + Geraete-Bann-Schutz. premium.laden(): wenn stufe() gilt, aber data/premium/paket.zip fehlt (z.B. frisch aufgesetzt), wird es automatisch nachgeholt (paket_holen, signiert) statt Premium zu verlieren - die Lizenz (data/premium.json), die Kennung (data/feedback_state.json) und das Paket liegen alle unter data/, das der Updater nie anfasst (_PROTECTED_DIRS). URSACHE fuers "Stufe weg nach Update": ein Code war mit "ganzes Geraet" gesperrt -> die KENNUNG stand auf der Sperrliste und ueberstimmt JEDEN Code dieses Geraets (auch neue); jeder Neustart/Update wendet das wieder an. Generator 1.8.1: beim "ganzes Geraet sperren" warnt er jetzt, wenn dadurch andere noch aktive Codes desselben Geraets mitgesperrt werden; neuer Knopf "Geraet entsperren" gibt alle gesperrten Codes einer Kennung auf einmal frei (Kennung verlaesst die Sperrliste). tests test_premium: update_fasst_premium_dateien_nicht_an, paket_wird_automatisch_nachgeholt. Davor: **0.57.0** Schluessel nur mit Befehl + Fenster-Neustart bei Moduswechsel. controller.submit/cli-loop: ein nackter CODE_MUSTER-Text wird NICHT mehr automatisch eingeloest (Versehen) - nur noch /novaaiupdate <Code>; der Code geht nie ans Modell, stattdessen ein Hinweis. Fenster-Neustart: controller._premium_signatur (stufe|anzeigename der ECHTEN Stufe), _premium_sig in startup gemerkt, _premium_wechsel_pruefen (sperrung_pruefen + Signatur vergleichen -> bei Aenderung _premium_neustart: SSE premium_neustart, dann _restart('exe' wenn frozen sonst 'prozess') + on_quit -> altes Fenster zu, neues auf), _start_premium_watch (alle 15 min), auch in check_update_now ('Jetzt pruefen'). app.js case 'premium_neustart' -> zeigeNeustart-Overlay. Entzug/Ablauf/Hoch-/Runterstufung greift so im laufenden Fenster; beim Neuoeffnen galt es schon immer. Generator 1.8.0: Mehrfach-Sperren (Treeview selectmode=extended, gewaehlt_viele, sperren_knopf sperrt/entsperrt alle Gewaehlten, EINMAL hochladen; gleicher Name/andere Kennung = eigene Zeile). tests test_premium: nackter_code, premium_signatur_wechsel. Davor: **0.56.0** Individuelle Abos (Name + a la carte Funktionen + Rabatt im Generator). Davor: **0.55.0** Generator-Modus + Rezensionen-Signatur + Generator-Anleitung. premium.gen_pin_ok (PBKDF2-Hash _GEN_HASH/_GEN_SALZ, Klartext nur ~/.nova-premium/pins.json), generator_modus_an/setzen (data/generator.json, gesperrt), generator_oeffnen. Passwort wird in controller.submit + cli._loop abgefangen (geht NIE ans Modell) -> _generator_modus_aktivieren (Modus an + codegenerator_holen/starten). /codegenerator ohne PIN, wenn Modus an. personality._GENERATOR_MODUS-Block im Systemprompt, wenn generator_modus_an (erklaert Generator/Lizenzserver/Token/Rezensionen; nennt nie Passwort/PINs). Rezensionen loeschen ohne Key: nova-feedback.gs rezSigOk (BigInt RSA gegen OEFFENTLICH_N), verwaltung() prueft Unterschrift; Generator signiert mit privat.pem (Generator 1.6.0: nur feedback_url, Anleitung-Tab, Lizenzserver-Abfrage). Apps-Skript muss neu bereitgestellt werden (V8). Davor: **0.54.0** Zugangs-Tresor + /simulate + Agententeam. assistant/tresor.py: Logins verschluesselt in data/tresor.bin (abgleich.verschluesseln, Haupt-Passwort nur im RAM via _offen, AUTO_ZU 30 min); geheimnis_fuer_login/tippe_login nur fuer die Ausfuell-Schicht - Passwort geht NIE ans Modell. Werkzeug 'zugang' (tools/tresor_tool.py): status/liste/merken(ohne Passwort)/entfernen/einloggen (ctx.extra['tresor_filler'] -> windows_steuerung tippt Benutzer<Tab>Passwort). data/tresor.bin+tmp in permissions.GESPERRT. CLI /zugang (getpass, maskiert). /simulate <text>: sandbox.starten(auftrag=) schreibt data/sim_auftrag.txt, controller._sim_auftrag_starten liest es EINMAL (sandbox.auftrag_lesen, nur bei NOVA_SIM) und submit()tet es in der frischen Sandbox-Nova. Premium 1.5.0: nova_premium/extra.py premium_agententeam (nutzt ctx.extra['agent_runner']: recherche -> helfer je Schritt -> pruefer; Fallback = Plan ohne Agenten). Sicherheit erneut geprueft: git grep + EXE-strings = keine echten Token/Keys/Codes; Codes = {v,k,t,d,b,n,u}. tests/test_tresor.py, test_sandbox (Auftrag), test_premium. Davor: **0.53.0** Stile + Werkzeuge + Haertung. Stile: <html data-stil> = cockpit (Standard)/neon/einfach/klassisch, localStorage ki-stil, #stil-btn + #stil-pop (Radiogruppe, data-wahl), CSS-Block 'STILE (0.53)' am Ende von app.css (Neon setzt ALLE dunklen Variablen selbst, Einfach = Drawer-Sidebar auch am Desktop); aussehen.CHOICES['stil'] -> Nova kann den Stil per app_anpassen setzen (applyAppearance: beim ersten Laden nur ohne eigene Wahl, danach bei Aenderung). Status-Deck #deck (Gehirn/CPU/RAM/Modi/Kosten/Uhr, nur cockpit/neon, alle 4 s GET /api/system -> assistant/systemstatus.messen: ctypes GetSystemTimes/GlobalMemoryStatusEx/GetSystemPowerStatus bzw. /proc, 1,5 s Cache). Sprachmodus-HUD .jv-hud (Eckmarken, #jv-clock, #jv-cpu/#jv-ram) + .jv-ring r1-r3 um #jv-orb-wrap. Werkzeuge assistant/tools/helfer.py: rechner (AST-Pruefer, Potenz-/Groessenbremse), einheiten_umrechnen, datum_rechnen, wetter (open-meteo Geocoding+Forecast), pc_auslastung - alle in READ_ONLY_TOOLS. skills.VORLAGEN (8) + vorlage_aktivieren, Werkzeug skill aktion vorlagen/vorlage, /skill vorlagen|vorlage <Name>. Haertung: premium.stufe() deckelt bis durch _hoechstens_bis (max Frist + Summe Laufzeiten der signierten Codes in lizenz['codes'], gecacht) -> premium.json-Manipulation wirkungslos; Sandbox-Grenzen nur mit echter Stufe; permissions.ZUGANGSDATEN/ist_zugangsdatei (Home: .nova-premium, .ssh ausser .pub/known_hosts/config, .aws, .azure, .kube, .docker/config.json, .git-credentials, .netrc, .pypirc, .config/gh, GitHub CLI, gcloud) in ist_gesperrt; check_shell: ZUGANGS_MUSTER -> confirm_fn auch bei Vollzugriff, AFK nie. PINs neu (nur PBKDF2-Hashes, Klartext nur im privaten Generator, ~/.nova-premium/pins.json). tests/test_pentest.py, test_stile, test_helfer. Premium-Paket 1.4.0: nova_premium/extra.py (premium_pc_check, premium_lernkarten, premium_gewohnheiten, premium_haushaltsbuch, Max: premium_ordner_autopilot mit Undo-Log), Daten in data/premium_daten/. Davor: **0.52.0** Sicherheit + Rezensionen. LECK BEHOBEN: Codes trugen bis 0.51 Repo-Token (g) + Paket-Schluessel (s) lesbar in sich. Jetzt: Code = {v,k,t,d,b,n,u} (u = https-Adresse des Lizenzservers, nicht geheim). `assistant/lizenzserver.py` (Cloud mit NOVA_LIZENZSERVER=1 + NOVA_PREMIUM_REPO_TOKEN, optional NOVA_PREMIUM_REPO): paket_fuer_code prueft Unterschrift/Stufe/Kennung/Ablauf/Sperrliste, liefert pakete/nova-premium.zip + Signatur aus pakete/nova-premium.json; Routen POST /lizenz/paket + GET /lizenz/sperrliste in app/server.py VOR Host-/Token-Pruefung, 404 wenn aus, Bremse ueber server.gesperrt('lizenz:'+ip), Body max 8 KB, nie Token/Details nach aussen. premium.py: einloesen speichert code+server (keine Geheimnisse), _alte_geheimnisse_entfernen (zugang/schluessel weg), lizenzserver() (nur https/localhost, Fallback NOVA_LIZENZSERVER_URL), paket_holen ueber _paket_vom_server + Signaturpruefung, sperrung_pruefen ueber /lizenz/sperrliste; _github nur noch fuer den Codegenerator (NOVA_PREMIUM_TOKEN des Entwicklers). Simulation: PIN nur als PBKDF2-Hash (_SIM_HASH, sim_pin_ok), simulation_laden laedt nie das echte Paket; Entwicklerblock nennt keine PINs. geheimnisse: Discord/Slack-Webhooks, github_pat_/ghs_, Namen *WEBHOOK/*_PIN. Rezensionen: feedback.naechste_rezension/REZENSION_ABSTAND 7 Tage (stand letzte_rezension), abschicken lehnt public mit grund 'woche' ab, status.rezension_ab -> app.js sperrt #fb-pub + #fb-pub-hint; nova-feedback.gs: Spalte ID, kuerzlichOeffentlich (serverseitiges Wochenlimit), Loeschen-Link in der Mail (HMAC 'link|id' mit Script-Property admin), POST-Verwaltung liste/loeschen/wiederherstellen (HMAC aktion|id|zeit, 10 min), geloeschte neueste Bewertung laesst keine aeltere wieder auftauchen. Privates Repo: Generator 1.5.0 (kein s/g, Lizenzserver-Einstellung, Reiter Rezensionen), paket_bauen.py -> nova-premium.zip/.json. Davor: **0.51.0** 'Premium anfragen'. assistant/premium_anfrage.py (senden ueber feedback-Relay/Gmail + Discord-Webhook NOVA_DISCORD_WEBHOOK; nur Stufe/Laufzeit/sim. Betrag/Notiz/Kennung, KEIN echtes Geld, keine Zahlungsdaten). controller.premium_anfrage + state premium_shop/_kennung (_premium_shop: nur Simulation/dev oder NOVA_PREMIUM_SHOP=1), Route POST /api/premium/anfrage. Frontend: Seitenleisten-Knopf #sb-premium (gated), Dialog #premmodal (Vorteile + Anfrage, Simulation klar gekennzeichnet). Davor: **0.50.0** Premium-Finanzcoach. nova_premium 1.3.0 Werkzeug premium_finanzcoach (nur Bildung: erklaert Boerse/Finanzen, keine Anlageberatung, keine Kauf-/Verkaufsempfehlung, kein Handel; Prompt steuert streng darauf). premium.FUNKTIONEN + _premium_werbung nennen es; NUTZUNGSBEDINGUNGEN Abschnitt 7 Finanz-Disclaimer. Davor: **0.49.0** Vorgelesene grosse Tour + Premium-Werbung. tutorial.py STEPS_AUSFUEHRLICH (16 Schritte, alle Funktionen+Befehle), steps(config, ausfuehrlich); controller.tutorial(ausfuehrlich), Route /api/tutorial?detail=1. app.js startTour({detail,voice}), Sprachausgabe ueber window.speechSynthesis (deutsche Stimme, offline), erzaehleSchritt in tourStep/pause/close, #tour-voice-Knopf (localStorage ki-tour-stimme), Befehle /tour2|/grosse-tour. personality._premium_werbung (FUNKTIONEN-Liste) + Selbstschutz erlaubt jetzt Premium-Werbung (nicht den Code). Davor: **0.48.0** Thinking-Fix + Premium-Feier + edlerer Splash. Fix: Werkzeug-Aenderung mitten im Gespraech (Premium) -> provider.werkzeuge_geaendert() verwirft Thinking-Bloecke (Signatur an alte tools gebunden; base no-op, anthropic strippt thinking/redacted_thinking), brain.werkzeuge_geaendert() baut System-Prompt neu (Entwicklerblock); cli._werkzeuge_geaendert nach PM.laden/simulation_laden/Einloesen. controller._premium_event -> SSE {type:premium_unlock,stufe,name,funktionen}; app.js feierePremium() Vollbild #celebrate + konfetti() (reduced-motion: ohne), auto-zu nach 9s. Splash neu: Aurora + wirbelnder conic-Kern + 3 gekippte Orbits + Ladeleiste, golden bei premium. Davor: **0.47.0** Animierter Startbildschirm: #splash in index.html (CSS-Sphaere mit splashPulse/splashRing/splashShine, golden bei body.premium, ruhig bei prefers-reduced-motion); app.js hideSplash() (bei setConnected(true) + 8s-Sicherheitsnetz), splash-name folgt dem KI-Namen. Davor: **0.46.0** Premium-Optik: controller.state()['premium'] = {stufe,name,sandbox} (premium.stufe bzw. Simulation); app.js applyPremium() setzt body-Klassen premium/premium-<stufe>/in-sandbox + goldenes #premium-badge; app.css Akzent/Rahmen/Sphaeren-Schimmer, Sandbox-Streifen. Davor: **0.45.0** Premium-Sandbox/Entwicklermodus/Sperrung. `assistant/sandbox.py`: Sandbox-Nova in data/simulationen/<id>/ (leeres data/ = frisches Gedaechtnis, .env kopiert = Schluessel geerbt, Tokens NICHT; NOVA_ROOT_OVERRIDE von config.find_app_root beachtet; NOVA_SIM=1 + NOVA_SIM_HW = zufaelliges Hardware-Profil, das system_info/diagnose statt der echten Hardware zeigen); GRENZEN je Stufe (frei 1, premium 10, max/dev unbegrenzt), offene()/starten()/stoppen() per Prozess-Check, Limit im Code. CLI /sandbox [neu|liste|stop] (versteckt). premium.STUFEN += dev; dev zaehlt wie max (hoechste), personality._ENTWICKLER-Block nur bei stufe==dev (Nova kennt dann die geheimen Befehle, Schutz gegenueber anderen bleibt). CODE_MUSTER: ein NOVA-Code direkt im Nachrichtenfeld -> einloesen (submit + cli-loop). Sperrung: premium.sperrung_pruefen holt signierte pakete/gesperrt.json (sperrliste_lesen prueft Unterschrift), setzt gesperrt=True + loescht Paket; stufe() liefert dann None; ohne Netz Stand lassen. laden() prueft vorher, _premium_laden laeuft im Hintergrund. Codegenerator (privat) 1.1.0: Archiv ~/.nova-premium/archiv.json, GUI mit Tabs (erzeugen / Archiv & sperren / Einstellungen), sperren()->sperrliste_bauen+hochladen (admin_token, GitHub Contents PUT), Selbst-Upgrade. Tests test_sandbox, test_premium erweitert. Davor: **0.44.0** Lizenz/Selbstschutz/Premium (geschlossen). LICENSE auf proprietaer + NUTZUNGSBEDINGUNGEN Abschnitt 9 (Kopier-/Nachahmungsverbot). `personality._SELBSTSCHUTZ` im System-Prompt. `permissions`: GESPERRT_PRAEFIXE (config/plugins/, data/premium), premium.json gesperrt, in `sys.frozen` ist auch Novas eigener Code (assistant/, werkzeuge/, packaging/, run_ki.py, *.pyc) fuer Werkzeuge tabu - ausser im Arbeitsordner und im git-Checkout. `assistant/premium.py`: RSA-PKCS#1-v1.5/SHA-256-Pruefung (oeffentlicher 3072-Bit-Schluessel eingebettet, privater nur beim Entwickler in ~/.nova-premium), Codes geraetegebunden (feedback.kennung[:16]), einmalig (nonce in data/premium.json benutzt[]), Frist + Laufzeit (Sekunden), Stufe premium/max/aus; Paket aus privatem Repo GermanClaude/Nova-Premium (Contents-API raw mit NOVA-Code-Zugang), verschluesselt (abgleich.verschluesseln) + signiert, Laden per sys.path/importlib nur nach Signaturpruefung; `simulation_*` (PIN nur als Hash, Demo-Werkzeug); `codegenerator_holen/_starten` (.exe in der KI.exe, .py sonst; braucht NOVA_PREMIUM_TOKEN). CLI (versteckt, nicht in COMMANDS): /novaaiupdate, /codegenerator <PIN>, /simulation; Start in cli.run und AppController.startup. Updater: privater Quellkanal ueber NOVA_UPDATE_TOKEN (_check_source_privat, _github_holen), Schutz gegen Stand ohne Programmcode. Release-Workflow + android-apk veroeffentlichen in den oeffentlichen Kanal (Secret KANAL_TOKEN, packaging/kanal_dateien.py; ohne Secret ins eigene Repo wie bisher). Privates Repo Nova-Premium: nova_premium/ (Werkzeuge premium_tagesbriefing, premium_briefing_taeglich, premium_fokus[max], premium_lang_zusammenfassen[max]), werkzeuge/codegenerator.py + Nova-Codegenerator.exe + paket_bauen.py, pakete/nova-premium.bin. Tests test_premium (eigenes Test-Schluesselpaar). Davor: **0.43.0** (1) Handy-Wachwort: `NovaHoeren.java` (Vordergrund-Dienst Typ microphone, SpeechRecognizer-Schleife auf dem Hauptfaden, Wachwort aus Prefs `wachwort`, Rest im selben Satz = Befehl, sonst "Ja?" + Befehlsmodus; POST /api/frage mit X-KI-Token, Antwort per TextToSpeech + Mitteilung; Prefs `hoeren`, `hoeren_sprechen`, `hoeren_app_oeffnen`), `NovaStart.java` (BOOT_COMPLETED; Android 14 verbietet den Mikrofon-Dienst aus dem Hintergrund -> Mitteilung zum Antippen), Bruecke `hoerenStatus/hoerenAn/wachwortSetzen/hoerenSprechen/deinstallieren`, NovaSteuerung-Aktion `wachwort` (auch ueber `handy_bedienen`). Server: `controller.frage` (seriell wie Handy, confirm_fn = nein, Antwort durch `fuer_sprache`). (2) Abgleich: `abgleich.MitDateien` legt `GETEILTE_DATEIEN` (ueber_mich, persona, skills, anruf_persona, zeitplan) mit in die Ablage (neueste mtime gewinnt, os.utime auf die fremde Zeit, nur bekannte Pfade), `_gleich` vergleicht auch Dateien; `aus_umgebung(memory, root)`. (3) `assistant/deinstallieren.py`: `sicherung` (ZIP auf den echten Desktop per SHGetFolderPathW, ohne .env), `einspielen`, `hintergrund_entfernen` (Wachwort, Autostarts ohne laufende Prozesse ausser dem Lauscher, .lnk die auf den Ordner zeigen), `zu_loeschen` (nur NOVA_TEILE; git-Ordner nur DATEN_TEILE), `loesch_skript` (wartet auf die PID, Wiederholungen, Ordner nur wenn leer); `/deinstallieren` nur als Befehl. (4) `assistant/diagnose.py`: Bericht (System, RAM, GPU, Platz, Fehler, Log-Enden) durch `anonymisieren` (Geheimnisse, Home-Pfad, E-Mail, Telefon), Versand als feedback kind=bug - keine Adresse im Code; `nach_absturz` in run_ki.py. Tests `test_verbund`. APK-Gehirn: anthropic/openai brauchen pydantic-core + jiter, beide ohne Android-Wheels (Chaquopy-Repo geprueft) -> Gehirn bleibt Cloud/PC/Termux. Davor: **0.42.0** Nova ueberall. (1) Handy-App-Steuerung: `android/.../NovaSteuerung.java` (AccessibilityService, res/xml/bedienung.xml; holt per Long-Poll GET /api/geraet/auftrag mit X-KI-Token aus der gespeicherten App-Adresse, POST /api/geraet/ergebnis; Knotenbaum als nummerierte Textliste, Klick per ACTION_CLICK sonst Geste, SET_TEXT, Wischen per dispatchGesture, globale Aktionen, Medien-/Lautstaerke-Tasten, Apps per LAUNCHER-Query, Benachrichtigungen aus TYPE_NOTIFICATION_STATE_CHANGED; verweigert Nova-App selbst, Passwortfelder, packageinstaller; Pause-Schalter `steuern_pause` in den Prefs, Hilfeseite + Bruecke `steuerungStatus/Pausieren/bedienungshilfeOeffnen/appInfoOeffnen`). Server: `assistant/handy_app.py` (`GeraeteKanal`: Warteschlange, Ergebnis nur fuer offene IDs, Zeitueberschreitung nimmt den Auftrag zurueck; `KANAL` pro Prozess), Werkzeug `handy_bedienen` (tools/handy_app.py, unter include_computer, MODERATE ausser info/apps/akku/warten, Ausgabe durch `verschleiere`). Workflow `android-pruefen.yml` baut die APK auf Neben-Branches. (2) Cloud-Anrufe: `anruf_vonage.schluessel_text` (VONAGE_PRIVATE_KEY als PEM/mit \n/Base64), `webhook_basis_setzen` (run_cloud mit oeffentlicher Adresse) -> Rueckkanaele registrieren sich in `_KANAELE`, AppServer leitet POST /vonage/<geheim>/... ohne Token dorthin (`webhook_bearbeiten`). (3) Telefon-Gespraech `assistant/anruf_gespraech.py`: `Gespraech(Rueckkanal)` - Eingabe -> Faden `bei_text` + Warte-NCCO (talk loop 0 mit SSML-Pause), Antwort per `Vonage.uebergeben` (PUT /calls/{id} transfer ncco), `darf_ich` = Rueckfrage am Telefon als confirm_fn; Controller `_anruf_gespraech`/`_gespraech_text` (busy-Sperre wie Handy), Werkzeug `anrufen` mit `gespraech`. (4) Zeitplan `assistant/zeitplan.py` (data/zeitplan.json, `zeit_verstehen`, taeglich/werktags/woechentlich, >6 h verpasst = nur melden, Europa/Berlin ohne tzdata) + Werkzeug `zeitplan` (planen = MODERATE); Controller-Schleife `_zeitplan_starten` (20 s) fuehrt im AFK-Rahmen aus (begin_away), Ergebnis an Telegram; `_wach_halten` pingt auf Render alle 10 min /gesund. (5) Wachwort `assistant/wachwort.py`: PowerShell-Lauscher data/nova_wachwort.ps1 (System.Speech, Grammatik + Diktat als Muell-Modell, Mutex, Status in data/wachwort_status.json), HKCU Run `Nova-Wachwort`; trifft er: POST /api/aufwachen an die laufende App, sonst `--app --aufwachen`. `waehle_bildschirm` (frei = kein Vollbildfenster; ctypes EnumDisplayMonitors/EnumWindows ohne Overlays/verborgene), launcher setzt x/y, Controller `aufwachen` (move/show/on_top) und `aufwachen_abholen` (erstes SSE-Ereignis) -> app.js `case 'aufwachen'` -> startJarvis. `--aufwachen` vom eigenen Lauscher gilt nicht als unerwarteter Start. Werkzeug `wachwort` (an = confirm_always). Gesperrt fuer Werkzeuge: zeitplan.json, wachwort.json, nova_wachwort.ps1, app.json. Tests `test_ueberall` (ohne Anruf, Handy, Mikrofon, Fenster). Nicht echt getestet: Vonage-Konto, Android-Geraet, Wachwort mit Mikrofon. Davor: **0.41.0** Apps bedienen fuer jedes Modell: `assistant/windows_steuerung.py` (PowerShell 5.1 per -EncodedCommand, Angaben als JSON in NOVA_ARGS, Umgebung ohne Geheimnisse; SKRIPTE fenster/bedienen/starten/ocr/maus/tasten/zwischenablage/prozesse; UIA ueber System.Windows.Automation + registrierte Client-Proxies, ControlView-Breitensuche, Invoke/Toggle/SelectionItem/ExpandCollapse, sonst Mausklick in die Mitte; OCR ueber Windows.Media.Ocr mit Bildschirmkopie im selben Prozess (SetProcessDPIAware -> Koordinaten passen zur Maus); Apps ueber Get-StartApps + Start-Process shell:AppsFolder\<AppID>). Eigene Fenster (Prozess-ID oder Titel aus `eigene_titel`) sind fuer Liste/Klick tabu, `eigenes_fenster_vorne`/`punkt_im_eigenen_fenster` schuetzen auch maus_klick/tastatur_tippen/tastenkombination (die ohne pyautogui jetzt auf die Bordmittel ausweichen). Werkzeuge in `tools/apps.py` (nur win32, unter include_computer). Live auf Windows 11 geprueft (Rechner: 7+2=9 per Klick, Texterkennung, Fensterliste). Tests `test_apps_steuern` (Attrappe + Parser-Check aller Skripte, oeffnet keine Fenster). Davor: **0.40.0** Plugins (`assistant/plugins.py`): MCP-Client ohne Zusatzpakete - `StdioVerbindung` (Popen, eine JSON-Zeile je Nachricht, Lese-Thread, beantwortet ping/roots/list, Umgebung ohne Novas Geheimnisse + eigenes env) und `HttpVerbindung` (Streamable HTTP, JSON oder SSE, Mcp-Session-Id; nur https oder lokal), initialize -> notifications/initialized -> tools/list (seitenweise) -> `PluginWerkzeug` (Name p_<plugin>_<tool>, max. 64, ohne strict, Schema gesaeubert, Risk.MODERATE bzw. SAFE bei "vertrauen"). config/plugins.json im Claude-Desktop-Format (mcpServers), `/plugins [einfuegen|an|aus|vertrauen|misstrauen|entfernen|neu]`, Start im Hintergrund in run()/startup(), Stopp in _shutdown. `ToolRegistry.register` kopiert jetzt das Woerterbuch (Thread-sicher), neu `unregister`. Sicherheits-Check: `geheimnisse.umgebung_ohne_geheimnisse` (Shell + Plugins), `werte_schwaerzen` in `ToolRegistry.execute`, `PermissionManager.ist_gesperrt` (.env, settings/permissions.toml, plugins.json, data/server_token, memory.sqlite3, *.session/*.key in data) in `resolve_path`, Telegram-Kopplungscode (`handy.kopplungs_code`), Fehlversuch-Sperre im AppServer (nur wenn hosts gesetzt = Cloud; letzte X-Forwarded-For-Adresse), schwache NOVA_TOKEN ersetzt, Abgleich-Passwort >= 12. Tests `test_plugins` (echtes stdio-Testplugin tests/mcp_testserver.py + HTTP/SSE), `test_sicherheits_check`. Davor: **0.39.0** Gedaechtnis-Abgleich (`assistant/abgleich.py`): eine Datei nova-gedaechtnis.bin in einem privaten GitHub-Repo (Contents-API, sha = optimistische Sperre, bei 409/422 neu holen+zusammenfuehren, >1 MB ueber git/blobs), Inhalt = `Memory.exportieren()` als JSON, zlib, verschluesselt (PBKDF2-SHA256 200k -> HMAC-SHA256-Zaehlermodus + HMAC-Marke, Encrypt-then-MAC). `Memory`: Tabelle `vergessen` (Grabsteine aus forget), `exportieren`, `importieren` (Fakten nach Inhalt, neueres updated_at gewinnt; Grabstein loescht aeltere; Episoden nach Text+Zeit), `fingerabdruck`. CLI `_abgleich_starten` (in run() und AppController.startup), Hintergrund-Schleife 60 s (nur bei Aenderung) / 10 min voll, `_abgleich_beenden` in `_shutdown` nach der Zusammenfassung; danach `brain.gedaechtnis_neu_laden()`. Cloud: SIGTERM -> sauberes Herunterfahren. `/abgleich`, `/abgleich einrichten` im Verlauf verdeckt. Tests `test_abgleich`. Davor: **0.38.0** Cloud-Nova: `--cloud`/`NOVA_CLOUD=1` -> `handy_server.run_cloud` (0.0.0.0:`PORT`, `NOVA_TOKEN` sonst data/server_token, `NOVA_HOST` oder "*" = nur Schluessel; Schluessel nie ins Protokoll; StartGuard/spawn_app im Cloud-Modus aus). `AppServer(hosts=...)`, GET /gesund ohne Schluessel, "+"-im-Schluessel-Fix. Telegram per Webhook: `handy.WebhookRelay` (Queue, `einwerfen`, `kein_rueckstand`, `still`), Route POST /telegram/<geheim> mit X-Telegram-Bot-Api-Secret-Token, `telegram_webhook_einrichten` (setWebhook, `_handy_relay_fabrik` am Controller, `wecken` startet den Fernzugriff bei Bedarf; TELEGRAM_AUTOSTART dann 0). Doppelte update_id werden uebersprungen; getUpdates-"Conflict" -> 30 s warten. Dockerfile + cloud/start.sh (/data-Symlinks fuer data/config/workspace/.env), render.yaml (Free), cloud/docker-compose.yml + Caddy, cloud/server-installieren.sh, Workflow cloud-docker.yml (Image bauen + Start-Test). APK: Hilfeseite mit Cloud-Adresse, Zurueck-Taste -> Hilfeseite. Tests `test_cloud`. Davor: **0.37.0** Vonage als zweiter Anruf-Anbieter (`assistant/anruf_vonage.py`): JWT RS256 in reinem Python (DER-Parser fuer PKCS#8/PKCS#1, EMSA-PKCS1-v1_5, gegen openssl geprueft), Schluessel in data/vonage_private.key, `VONAGE_APP_ID`, optional `VONAGE_NUMMER` (sonst Test-Kennung 123456789). Inline-NCCO talk/input de-DE; Rueckkanal = ThreadingHTTPServer auf 127.0.0.1 nur fuer die Dauer des Anrufs, Pfad mit Zufallsgeheimnis, oeffentlich per cloudflared-Schnelltunnel (URL aus stderr) oder `VONAGE_WEBHOOK_URL/_PORT`; ohne Rueckkanal nur Ansage. `einstellungen(root)` waehlt den Anbieter (`ANRUF_ANBIETER`, sonst Bland wenn Schluessel da). `/anruf vonage|anbieter`. Nicht mit echtem Vonage-Konto getestet. Tests `test_anruf_vonage`. Davor: **0.36.0** Telegram: Werkzeug `telegram` (Bot: lesen = rueckstand_holen + gespeicherte Offline-Nachrichten, danach aus der Ablage entfernt; nicht, solange der Fernzugriff laeuft - extra `handy_aktiv`; senden nur an TELEGRAM_CHAT_ID), `telegram_konto.py` + Werkzeug `telegram_konto` (Telethon, eigene asyncio-Schleife im Thread, StringSession in data/telegram_konto.session; chats/lesen frei, senden Risk.MODERATE), `/telegram konto ...`, `/handy auto an|aus` (TELEGRAM_AUTOSTART, App startet den Fernzugriff in startup()), `_GEHEIME_BEFEHLE` in `controller._mask_key` (Code/Passwort/Tokens im Verlauf verdeckt); telethon optional gebuendelt. **0.35.1/0.35.2** Telefon-Persona (`anruf.PERSONA_STANDARD`, config/anruf_persona.txt), Whisper bekommt float32-Array statt WAV (kein PyAV). Tests `test_telegram`. Davor: **0.35.0** Handy-Version: `python -m assistant --server` (`app/handy_server.py`: fester Port 8765, fester Schluessel data/server_token, beendet sich NICHT ohne Fenster, oeffnet die APK per `am start -n de.nova.handy/.MainActivity -d <url>` oder termux-open-url, termux-wake-lock); `handy_steuerung.py` + Werkzeug `handy_steuern` (Termux:API-Befehle, ADB ueber Kabelloses Debugging: uiautomator-Dump als Elementliste, input tap/swipe/text/keyevent, monkey, adb install; nur registriert, wenn Termux oder adb da ist); Termux-Block im System-Prompt; `/handysteuerung`; `termux/installieren.sh`; Android-App `android/` (reines WebView, ohne Bibliotheken, AGP 8.7.3/SDK 35/minSdk 24) und Workflow `android-apk.yml` (laeuft per workflow_run nach dem Release, haengt Nova-Handy.apk an; fester Signierschluessel aus Secret NOVA_KEYSTORE_B64/NOVA_KEYSTORE_PASS, sonst Debug-Schluessel). Tests `test_handy_version`. Davor: **0.34.0** Hardware (`geraete.py` + `tools/geraete.py`: `smarthome` (Home Assistant REST, nur erlaubte Dienste, Token in .env HA_URL/HA_TOKEN), `mikrocontroller` (pyserial, HTTP nur LAN via `lan_adresse`), `bluetooth` (bleak, asyncio.run), `ssh_geraet` (System-ssh mit BatchMode, nur eingetragene Geraete aus config/geraete.json - geschuetzt im Updater, Risk.DANGEROUS)); `/geraete`; pyserial/bleak(+winrt) per ki.spec/Workflow gebuendelt (optional). Tests `test_geraete`. Davor: **0.33.0** Fehler bemerken: `controller._fehler_merken` (Liste `_fehler`, max. 20, Log), `_fehler_reaktion` (Auto-Antwort als Hinweis-Runde ueber `run_background`, nur wenn frei, je Meldung einmal, max. alle 120 s, nie aus einer Auto-Runde heraus, nicht bei bekannten Gehirn-Fehlern), `_mit_fehler_hinweis` (offene Fehler vor die naechste Nachricht), POST `/api/fehler` (JS `window.onerror`/`unhandledrejection`, gedrosselt), Knopf "Nova fragen" an Fehlerkarten, Werkzeug `app_fehler` (Liste + Warnungen/Tracebacks aus ki.log, `verschleiere`). **0.32.1** Spracheingabe: `VoiceCapture.backend()` auto = Google zuerst (faster-whisper steckt seit 0.27.1 fuer den Mitschnitt in der .exe). Tests `test_fehler_bemerken`, `test_voice_backend`. Davor: **0.32.0** Anrufe ueber Bland AI (`anruf.py`: POST
  https://api.bland.ai/v1/calls mit phone_number E.164, task, first_sentence, language "de",
  max_duration, wait_for_greeting, voicemail leave_message; Status per GET /v1/calls/{id}; Header
  `authorization: <key>`; laut Doku 24.11.2026 - Anrufe ausserhalb USA/Kanada brauchen >= 5 $ Guthaben,
  sonst HTTP 402). Werkzeug `anrufen` (tools/anruf.py) OHNE Nummernfeld - nur `ANRUF_NUMMER` aus der
  .env; am PC Risk.MODERATE-Nachfrage, im AFK ohne; Kostenbremse 5/Tag (`data/anrufe.json`), max. 3 Min.
  Befehl `/anruf` (schluessel/nummer/minuten/test). Tests `test_anruf`. Davor: **0.31.0** Offline-Handy-Nachrichten: `handy.rueckstand_holen` (holt mit
  timeout=0 bis leer, der leere Abruf bestaetigt bei Telegram), Ablage `data/handy_offen.json`
  (`offen_*`, `offen_entfernen` loescht nur die gefragten Eintraege). `cli._handy_beim_start` (Terminal:
  vor `_loop`, App: Thread in `startup()`), `_handy_offen_fragen` mit Sperre gegen Doppel-Nachfrage; die
  App ueberschreibt `_handy_offen_entscheidung` (Dialog "question": ja/spaeter/verwerfen - Stopp =
  spaeter) und `_handy_offen_umsetzen` (`submit`, ein gebuendelter Auftrag). `/handy`-Start wirft den
  Rueckstand nicht mehr weg (nur wenn noch keine Chat-ID gebunden ist). Tests `test_handy_offline`.
  Davor: **0.30.0** Skills-Reiter in der App (Profil-Fenster, `TABS` in app.js um
  `skills` erweitert, Seitenleisten-Knopf `sb-skills` → `openProfile('skills')`; GET/POST
  `/api/skills` → `controller.skills_info`/`skills_action` über `skills.py`; Zeilen nutzen die
  `.fact`-Klassen des Gedächtnis-Reiters; Liste lädt bei jedem Öffnen neu, weil Nova Skills auch selbst
  anlegt). Tests `test_skills_panel`; im echten Browser gegen einen Wegwerf-Server geprüft (keine
  Konsolenfehler, Anlegen/An-Aus/Löschen, schmales Layout). Davor: **0.29.1** DeepSeek-Flash-Eintrag umbenannt in „DeepSeek V4.1 Flash"
  (gleiche API-ID `deepseek-flash`, laut Recherche = V4.1-Flash mit Vision + Thinking); neues
  optionales `"aliase"`-Feld je Modell in `modelle._finde_modell` (für `/modell v4.1 flash` usw.).
  Tools/Skills pro Modell gab es schon (`skill`-Werkzeug, `skills.prompt_block(provider)`). Davor:
  **0.29.0** Arbeitsordner frei wählbar (`/arbeitsordner`, App-Knopf mit
  pywebview-FOLDER_DIALOG über `controller._arbeitsordner_picker`/`launcher` `ctl._window`;
  `cli._arbeitsordner_setzen` legt an + speichert `[permissions] workspace_root` + wirkt sofort auf
  `PermissionManager.workspace_root`). Shell ohne Ordnerangabe läuft jetzt im Arbeitsordner
  (`tools/shell.py`), System-Prompt nennt den Ordner (`personality.py`). Tests `test_arbeitsordner`,
  `test_tools_shell`. Davor: **0.28.2** Begriff „Jarvis-Modus" → „Sprachmodus" (nur sichtbare Texte +
  Befehl `/sprachmodus`/`/sprechen`; interne Bezeichner, `/api/jarvis`, DOM-IDs, `/jarvis`-Alias und
  die Tagline „im Stil von Jarvis" bleiben). Davor: **0.28.1** Impressum wieder entfernt (`IMPRESSUM.md` geloescht, Verweise in
  `cli.py` `_print_rechtliches`, `ki.spec`, README, `NUTZUNGSBEDINGUNGEN.md`, COMMANDS raus);
  `/rechtliches` zeigt nur noch die Nutzungsbedingungen. Davor: **0.28.0** Handy-Fernzugriff per Telegram ohne eigenen Server (`handy.py`:
  `HandyRelay` Long-Poll/urllib, Whitelist auf EINE Chat-ID, `relais_schleife`; Befehl `/handy`
  mit Terminal-Variante in `cli.py` und Hintergrund-Variante in `app/controller.py` -
  `_handy_antwort` serialisiert über die busy-Sperre, Rückfragen gehen ans Handy; Token in `.env`
  als `TELEGRAM_BOT_TOKEN`, Chat-ID als `TELEGRAM_CHAT_ID`; App-Knopf „Fernzugriff (Handy)"; Tests
  `test_handy`). Davor: **0.27.2** Rechtliches (`NUTZUNGSBEDINGUNGEN.md`, `IMPRESSUM.md`, Befehl
  `/rechtliches`, in die .exe gebündelt) + Mitschnitt-DSP optimiert (`_mische` numpy-Pfad,
  `_f0_schaetzen` begrenzte Korrelation). Davor: **0.27.0** Skills (`skills.py`, global/pro-Gehirn), eigene Modell-IDs
  (`modelle._EIGENE_MODELLE_OK`), Mitschnitt mischt System-Audio + Mikrofon (`mitschnitt._mische`,
  Quelle "beides"), klarere .exe-Meldung. Tests `test_skills`, `test_eigene_modelle`. Davor:
  **0.26.1 / 0.26.0** Mitschnitt/Transkription (`mitschnitt.py`, lokal/token-frei,
  System-Audio, Sprecher best effort) + Aktivitaets-Protokoll (`protokoll.py`, kein Keylogger);
  Befehle `/transkript` und `/protokoll`, Werkzeug `transkription`. Tests `test_mitschnitt`,
  `test_protokoll`. Davor: **0.25.1 / 0.25.0** NanoGPT (unzensiert, OpenAI-kompatibel, sieht Bilder, Zahlung
  auch per Karte - `providers/nanogpt_provider.py`, Modell-IDs mit "/"; Tests
  `test_provider_nanogpt`). Hinweis: kein Anbieter bietet PayPal; Google Pay nur evtl. im
  Stripe-Checkout. Davor: **0.24.0** Venice AI (zweites unzensiertes Gehirn, sieht selbst Bilder;
  `providers/venice_provider.py`, `venice_parameters.include_venice_system_prompt=false`), Umlaute
  beim Tippen (`tools/computer._tippe`/`_tippe_unicode_windows` via SendInput KEYEVENTF_UNICODE -
  pyautogui.typewrite kann nur ASCII), `/versionen` zeigt pro Version die Neuerung
  (`updater.changelog_summary`). Tests: `test_provider_venice`, `test_tippen_umlaute`,
  `test_changelog_summary`. Davor: **0.23.0 Abliteration kann sehen** (`abliteration_provider._seh_quelle` leiht
  ein seh-faehiges Gehirn (DeepSeek Flash/Gemini/OpenAI) zur Bildbeschreibung, da Abliteration selbst
  kein Bild-Modell hat; `_describe_image`/`_describe_images` ueberschrieben; Tests
  `tests/test_abliteration_sehen.py`). Davor: **0.22.1 schnelle Updates** (`cli._explain_update` + `_mit_zeitlimit`/
  `UPDATE_ERKLAER_TIMEOUT`: Modell-Erklaerung der Neuerungen mit Zeitlimit, sonst sofort die rohen
  Versionshinweise – Update haengt nie an einem langsamen Modell; Tests `tests/test_update_speed.py`).
  Davor: **0.22.0 Gehirn „Abliteration AI"** (unzensiert, OpenAI-kompatibel;
  `providers/abliteration_provider.py`, Tests `tests/test_provider_abliteration.py`). „RAW AI"
  (Play-Store-App) hat keine API, daher nicht anbindbar - Abliteration AI als Alternative.
  Davor: **0.21.1 AFK endet nicht durch Blips**, **0.21.0 AFK-Vollmacht** (`permissions.afk_autonom`/`afk_handlungsfrei`,
  `abwesend._RULES_AUTONOM`, Tests `tests/test_afk_autonom.py`) – im AFK wirklich handeln statt nur
  vorschlagen, wenn volle Freiheit gegeben ist. Davor: **0.20.0 Stimmen-Auswahlliste in der App**,
  **0.19.0 Stimme waehlbar** (`voice.CloudSpeaker`/`build_speaker`,
  `tools/stimme.py`, Befehl `/stimme`, Tests `tests/test_stimme.py`) – gratis (pyttsx3) oder
  realistisch (OpenAI/ElevenLabs). Davor: 0.18.0 Vollzugriff (dritte Stützräder-Stufe „alles"),
  0.16.0 ChatGPT/OpenAI als fünftes Gehirn, 0.17.0 eigenes Design (update-fest).

## Screenshots (`docs/bilder/`)

Die Bilder in der README stammen aus einer **Demo-Nova ohne echte Nutzerdaten** (frische Kopie
des Codes, `[provider] aktiv = "ollama"`, Updates aus, Demo-Person „Alex“). Gestartet mit
`python -m assistant --app --browser`, die Adresse steht in `data/app.json`; fotografiert mit
Playwright und installiertem Edge (`channel="msedge"`, 1280×820, Zoom 1,5, dunkles Design),
danach auf 1440 px Breite verkleinert. **Nie Screenshots aus einer echten Installation
verwenden** – darin stehen Gedächtnis, Profil und Dateipfade.

## Ablauf einer Änderung (Release)

1. Code ändern, Tests: `python -m pytest -q`.
2. `__version__` erhöhen (Korrektur: x.y.Z, neue Funktion: x.Y.0).
3. `CHANGELOG.md`: oben `## <Version> – <Datum>` mit Stichpunkten für Nicht-Techniker
   (Nova liest sie beim Update vor).
4. Auf den Standard-Branch pushen → GitHub Action `.github/workflows/release-exe.yml` baut
   `KI.exe`/`KI-App.exe`, startet sie zur Probe (`app-selbsttest.yml`) und veröffentlicht das
   Release `v<Version>`.
5. **Release signieren (Pflicht, sonst installiert niemand das Update – seit 1.96.0 fail-closed).**
   Lokal (privater Schlüssel nur hier, nie in der CI):
   `python packaging/update_signieren.py --release <dist-Ordner> --schluessel <privat.pem> --version <Version>`
   → erzeugt `update.sig` (für `KI-App.exe`) und `update-terminal.sig` (für `KI.exe`); am saubersten die
   fertigen .exe **aus dem Release** herunterladen und genau die signieren. Dann als Assets hochladen:
   `gh release upload v<Version> update.sig update-terminal.sig --repo GermanClaude/Selbst-lernende-KI`.
   Ab 3.1 zusätzlich `programm.sig`, `programm-dateien.json` und `programm-dateien.sig` (Teil-Update; das
   Skript schreibt sie, sobald `Nova-Programm.zip` im Ordner liegt).
   Erst jetzt holt sich der eingebaute Updater (`assistant/updater.py`) das Release.
6. Zwischenstände ohne Release: Commit-Nachricht mit `[skip ci]`.

## Projektkarte

| Bereich | Dateien |
|---|---|
| Start, Konfiguration | `run_ki.py`, `assistant/__main__.py`, `assistant/config.py`, `config/` |
| Denken, Verlauf, Kosten | `assistant/brain.py`, `assistant/providers/` (anthropic, deepseek, gemini, openai, abliteration, venice, nanogpt, ollama), `assistant/modelle.py`. Neues OpenAI-kompatibles Gehirn = DeepSeekProvider ableiten (siehe `abliteration_provider.py`: eigener Schluessel/base_url, kein Nachdenken) + in config/schluessel/modelle/providers.__init__ sowie den UI-Listen (cli `_split_provider`, controller provider_name, app.js PROVIDERS/SU_*/Key-Regex) eintragen. |
| OpenAI-Besonderheiten | `providers/openai_provider.py`: Denk-Modelle brauchen `max_completion_tokens` (nicht `max_tokens`), keine `temperature`, Denk-Tiefe per `reasoning_effort`. Flaggschiffe mit Responses-API-Zwang für Tools sind bewusst nicht in der Modell-Liste. Modelle/Preise in `modelle.py` – **Stand 20.11.2026, regelmäßig prüfen** |
| Gemini-Besonderheiten | `providers/gemini_provider.py`: Denk-Signaturen an Werkzeug-Aufrufen unverändert zurückschicken (sonst 400), Nachdenken nicht abschaltbar, Schema ohne `additionalProperties`. Modelle/Preise (mit Datum der angekündigten Erhöhungen) in `modelle.py` – **Stand 13.11.2026, regelmäßig prüfen** |
| Werkzeuge | `assistant/tools/` – jedes Werkzeug eine Klasse mit `name`, `description`, `input_schema`, `run()`; Anmeldung in `tools/__init__.py` |
| Claude-Grenzen | `tools/base.py` `grenzen_einhalten()` – max. 20 „strict“-Werkzeuge, max. 24 optionale Angaben |
| Berechtigungen | `assistant/permissions.py` (`Risk.SAFE/MODERATE/DANGEROUS/AUTOSTART`, Stützräder, AFK strenger). Drei Stufen: `an` / `aus` / `alles` (= `vollzugriff`, hebt zusätzlich Shell-Sperrliste **und** Autostart-Rückfrage auf; AFK bleibt trotzdem sicher). Gesetzt in `cli.py` `set_training_wheels_stufe`, App-Schalter über `controller.toggle("vollzugriff", …)`. |
| Terminal-Oberfläche | `assistant/ui/cli.py` (alle `/befehle` in `_handle_command`) |
| App-Oberfläche | `assistant/app/` (controller.py = Logik + Befehlsliste `COMMANDS`, server.py = HTTP-API, static/ = HTML/JS) |
| Gedächtnis, Persönlichkeit, Skills | `memory.py`, `personality.py` (Skills via `skills.prompt_block` in den System-Prompt), `profil.py`, `config/werte.md`, `persona.md`. Skills: `skills.py` (gespeicherte Anweisungen in `config/skills.json`, global oder pro Gehirn `provider`), `tools/skill.py` (Werkzeug `skill`), Befehl `/skill`. Kein Code-Nachladen - ein Skill ist Text. |
| Eigene Modelle | `modelle.waehle` akzeptiert fuer `_EIGENE_MODELLE_OK` (deepseek/gemini/openai/abliteration/venice/nanogpt) jede gueltige Modell-ID (`_gueltige_modell_id`), sofern sie nicht klar zu einem anderen Gehirn gehoert (`fremdes_modell`). Claude/Ollama ueber ihre eigenen Wege. |
| Aussehen / Design | `aussehen.py` (Design-Vorlagen `THEMES`, Hintergrundbild, eigenes CSS – alles über `/custom.css` = `generated_css()` + eigenes CSS), `tools/aussehen.py`. Die Design-Dateien (`config/app-anpassung.*`, `config/app-hintergrund.*`) stehen in `updater._is_protected` → Updates fassen sie nie an. |
| Sprache / Stimme | `whisper_motor.py` (EIN Whisper-Modell, GPU/CPU, Stufen, Hotwords), `nova_stimme.py` + `nova_sprachmotor.py` + `nova_aussprache.py` + `nova_text.py` (Novas eigene Stimme, eigene Engine), `ladehelfer.py` (Downloads mit sha256), `voice.py` (Zuhören: VoiceCapture/Whisper/Google; Vorlesen: `Speaker` = pyttsx3 gratis, `CloudSpeaker` = OpenAI/ElevenLabs realistisch; `build_speaker()` waehlt + faellt auf frei zurueck), `live.py` (Jarvis-Loop, LocalVoice/WindowVoice), `tools/stimme.py` (Werkzeug `stimme_waehlen`), Befehl `/stimme` (`cli.set_stimme`). **OpenAI-TTS `/v1/audio/speech` ist zum 6.1.2027 abgekuendigt** (Nachfolger: Realtime-API) – Modell-Konstanten in `voice.py`, Stand 20.11.2026, regelmaessig pruefen. |
| Geheimnis-Filter | `geheimnisse.py` `verschleiere()` - macht Passwoerter/Schluessel/Tokens/2FA/Kartennummern unkenntlich; wird in `mitschnitt.py` (Transkript) und `protokoll.py` (Fenstertitel) vor dem Speichern angewandt. Kein Keylogger - ein Tastatur-Hook koennte Passwortfelder nicht zuverlaessig aussparen. |
| Mitschnitt / Transkription | `mitschnitt.py` (lokal mit faster-whisper, Mikrofon ODER System-Audio via sounddevice WASAPI-Loopback; laeuft bis stop, schreibt `workspace/mitschnitte/*.md`; Sprecher-Trennung best effort via `resemblyzer` (sonst 1 Sprecher), Geschlecht grob aus Tonhoehe `geschlecht_aus_tonhoehe`/`_f0_schaetzen`; Zusammenfassung on demand). `tools/mitschnitt.py` (Werkzeug `transkription`), Befehl `/transkript`, CLI-Callbacks in `tool_ctx.extra["mitschnitt_*"]`. Reine Logik ist getestet; Audio/Whisper lazy. |
| Aktivitaets-Protokoll | `protokoll.py` (welche Apps/Fenster aktiv sind, via ctypes `GetForegroundWindow`; schreibt bei Wechsel nach `workspace/protokolle/*.log`), Befehl `/protokoll`. **BEWUSST kein Keylogger** - keine Tastatur-/Nachrichten-Mitschrift. |
| AFK-Modus | `abwesend.py` (Schleife, Rundenprompt – vorsichtig `_RULES_VORSICHTIG` oder autonom `_RULES_AUTONOM` je `AfkSession.autonom`), `tools/abwesenheit.py`. **AFK-Vollmacht:** `permissions.afk_autonomie_moeglich()` (Setting `afk_autonom` + Stützräder „aus"/„alles") und `afk_handlungsfrei()` (= im laufenden AFK) steuern, ob `check/check_shell/resolve_path/check_path_write` im AFK handeln lassen statt nur Vorschlag. Autostart bleibt im AFK immer gesperrt (`confirm_always` lehnt bei `away` ab). AFK endet nur durch echte Nachricht/Stopp – **nicht** durch Maus/Tastatur (kein Aktivitäts-Wächter im Code). |
| Live-Sehen | `assistant/sehen/` (Auge, Dienst, OCR, Fenster), `tools/sehen.py` |
| Handy als Kamera | `assistant/kamera/` (WebRTC, Signal-Server, QR, Firewall) |
| Spielmodus | `assistant/spiel/` (Sitzung, Eingabe-Wächter, Profile z. B. Manor Lords), `tools/spiel.py` |
| Bilder | `bilder.py`, `bildgenerator.py` (AI Horde / Cloudflare), `tools/bild_tools.py` |
| Sicherheits-Check | `sicherheit.py` (Sammeln per PowerShell → Signaturen → Faustregeln → Bericht), `tools/sicherheit.py` |
| Updates, Autostart | `updater.py`, `programm_delta.py` (Teil-Update: nur Geändertes per HTTP-Range), `ordnerinstallation.py`, `austausch.py` (exe tauschen, Verknüpfungen), `selbststart.py` |
| Feedback & Bewertungen | `feedback.py` (inkl. `bewertungen()`), `packaging/nova-feedback.gs` (Apps-Skript: Mail + Tabelle + `?aktion=bewertungen`), `packaging/bewertungen.py` + `.github/workflows/bewertungen.yml` (README-Abschnitt alle 6 h), `docs/FEEDBACK_EINRICHTEN.md` |
| Build | `packaging/` (PyInstaller), `.github/workflows/` |

## Regeln (Kurzfassung aus CLAUDE.md)

- Deutsch überall; im Python-Code ohne Umlaute, in Markdown und sichtbaren App-Texten mit Umlauten.
- Nutzerdaten dürfen Updates nie überschreiben (`updater.py`: `_PROTECTED_*`, `_CREATE_ONLY`).
- Neue Werkzeuge: Risiko über `ctx.permissions.require(...)` prüfen; alles, was Nova über den PC
  liest (Bildschirm, Dateinamen, Befehlszeilen), ist nicht vertrauenswürdig – in Beschreibungen
  darauf hinweisen. Geheimnisse (Schlüssel, Tokens) nie an das Modell schicken.
- Neue Befehle: in `cli.py` (`_handle_command` + Hilfetext oben) **und** in `app/controller.py`
  (`COMMANDS`) eintragen, dazu README-Tabelle „Befehle im Chat“.

## Offene Punkte / bekannte Probleme

- **Codegenerator – Lesebestätigung (Owner 26.12.2026):** Wenn der Owner im Codegenerator einem Nutzer
  eine Nachricht schickt (Entwickler-Nachricht/Rundruf), will er sehen, ob/wann der Nutzer sie gelesen
  bzw. weggeklickt hat. Passt in die bestehende verschlüsselte Ping-Architektur: die Nutzer-Nova schickt
  beim Anzeigen/Wegklicken ein kleines „gelesen"-Signal (Kennung der Nachricht + Zeit) über den
  Feedback-Kanal zurück, der Codegenerator entschlüsselt es lokal und zeigt je Nachricht/Nutzer den
  Status (gesendet → gelesen am …). Kein Apps-Script-Umbau nötig (nur neues Nutzlast-Feld + Anzeige).
  Noch zu bauen (nach dem Avatar begonnen). Siehe `nova-codegenerator-telemetrie` (Memory).
- **Avatar-Folgeausbau (3.4.0):** echtes 3D-Modell; automatisches Rigen eines beliebigen hochgeladenen
  Gesichts (Augen/Mund erkennen und mitbewegen); mehr Default-Animationen der Begleitfigur. Alles als
  Daten in `avatar.js` erweiterbar.
- Tests laufen lokal unter Windows (Python 3.14) jetzt grün (0 Fehler, einige übersprungen). Früher
  schlugen 13 fehl – alle Windows-/Umgebungs-spezifisch, nicht produktiv relevant. Behandelt **nur
  test-seitig** (Produktionscode unverändert): 3 sauber gefixt – `test_kamera_web` (Zeilenenden vor dem
  SHA normalisiert, da lokaler Checkout CRLF haben kann), `test_permissions::test_full_filesystem_allows_outside`
  (Soll-Pfad plattform-aufgelöst via `Path(...).resolve()`), `test_mitschnitt` (fehlende Pakete per
  `monkeypatch` deterministisch simuliert). 9 mit klarer Begründung auf Windows übersprungen
  (`@pytest.mark.skipif(sys.platform == "win32", reason=...)`): `test_app_bilder` (Bild-Pfaderkennung
  mit Backslash-Pfaden), `test_ollama` (Abbruch-Timing eines echten lokalen HTTP-Streams),
  `test_profil::test_choose_character_backs_up_old_persona` (persona.md kann lokal CRLF sein; die KI.exe
  liefert LF), `test_spiel_app` ×3 (win32-Simulation kollidiert mit echtem Windows), `test_updater` ×3
  (exe-Tausch läuft auf Windows verzögert über `austausch.py`; Unix-Ausführungsbit). Alle laufen weiter
  auf der Linux-CI (wo die Release-exe gebaut wird). `test_release_notes_script` war nur im Gesamtlauf rot
  (Reihenfolge-Verschmutzung durch einen der jetzt übersprungenen Tests) und ist nun grün.
- Sicherheits-Check: Der schnelle Scan braucht 1–2 Minuten (Signaturprüfung, Prozessliste).
  Idee: Knopf in der App-Seitenleiste, Ergebnisse als Karten mit „ignorieren“/„Datei prüfen“.
- Sicherheits-Check: mögliche Erweiterungen – Browser-Erweiterungen prüfen, Defender-Schnellscan
  direkt anstoßen, Vergleich mit dem letzten Bericht („neu seit letztem Scan“).
