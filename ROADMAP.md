# Nova – Roadmap aller Versionen

Erzeugt am 2026-12-03 aus `CHANGELOG.md` und den Git-Tags.
**232 Versionen** – jede einzeln auscheckbar.

## So lädst du eine Version

```
cd C:\Users\legen\Desktop\Claude\nova-git
git checkout v1.34.0      # Version ansehen (nur lesen)
git checkout ccr-cfa1ff8c-wgsyxb   # zurueck zum aktuellen Stand
```

Achtung: `git checkout` aendert die Dateien im Ordner. Vorher committen oder
in einen eigenen Ordner klonen (`git clone --branch v1.34.0 <pfad> ziel`).

## Startbarkeit (geprueft am 03.12.2026)

- **0.1.0 – 0.43.0**: reines Python, kein Premium-Schloss. Startet mit
  `py -3 run_ki.py` (Schluessel in `.env`), Abhaengigkeiten aus `requirements.txt`.
- **ab 0.44.0**: `assistant/premium.py` (das Schloss) kam dazu. Das Premium-Paket
  selbst liegt NICHT im Repo, sondern im privaten Repo `GermanClaude/Nova-Premium`.
  Beim Start laedt `_premium_laden()` nur, wenn `PM.stufe(root)` eine gueltige Lizenz
  meldet. Die Simulation (`/simulation`) laedt ausdruecklich NIE das echte Paket.
  Folge: Code ansehen geht immer, starten nur mit gueltigem Code fuer die eigene
  Geraete-Kennung.

Details und Belege: `STARTBARKEIT.md` im Arbeitsordner.

## Alle Versionen

| Version | Datum | Tag | Commit | Was drin war |
|---|---|---|---|---|
| 1.93.0 | 2026-12-03 | ja | `64fb7502` | Gedächtnis als Stichwortverzeichnis – spart Platz, vergisst nichts Wichtiges. Statt bei jedem Start *alle* gemerkten Dinge in voller Länge mitzuschick |
| 1.92.0 | 2026-12-03 | ja | `cefeb66b` | Neuer Befehl /kontolos: Nova ganz ohne Anmeldung. Er zeigt auf einen Blick, ob Nova komplett ohne Konto und ohne API-Schlüssel laufen kann – mit lokal |
| 1.91.0 | 2026-12-03 | ja | `79cc1e12` | Wegwerf-E-Mail läuft zuverlässiger – ganz ohne Anmeldung. Die temporäre Adresse nutzt weiterhin einen kostenlosen, anmeldefreien Dienst (mail.tm). Neu |
| 1.90.0 | 2026-12-03 | ja | `82dcb534` | Schutz fremder Geheimnisse – überall, auch im Protokoll. Nova macht Passwörter, Schlüssel und Tokens jetzt noch gründlicher unkenntlich: zusätzlich zu |
| 1.89.0 | 2026-12-03 | ja | `94cd02c5` | Weniger Tokens bei langen Listen. Sehr lange Ausgaben blähen das Gespräch nicht mehr auf: Ordner-Listen zeigen höchstens 100 Einträge, laufende Progra |
| 1.88.0 | 2026-12-03 | ja | `33002af5` | Alles aus einer Oberfläche: Charakter & Profil → Sicherheit. Die neuen Schutz- und Komfort-Funktionen haben jetzt eine Stelle zum Anfassen – im Fenste |
| 1.87.0 | 2026-12-03 | ja | `ffeff70d` | Freigaben mit Ablaufdatum. Erhöhte Rechte kannst du jetzt zeitlich begrenzt vergeben, statt sie dauerhaft einzuschalten. Beispiel: „ohne Rückfrage han |
| 1.86.0 | 2026-12-03 | ja | `85d5b850` | Werkzeuge ohne Limit – aber mit Schutz vor Endlosschleifen. Nova darf jetzt in einer Antwort so viele Schritte machen, wie die Aufgabe braucht – es gi |
| 1.85.0 | 2026-12-03 | ja | `65542d24` | AFK-Modus: dazwischenreden, ohne ihn zu beenden. Bisher hat jede Nachricht während des AFK-Modus bedeutet „ich bin zurück" und alles gestoppt. Jetzt i |
| 1.84.0 | 2026-12-03 | ja | `37a7856b` | AFK-Modus: du bestimmst die Zeit genauer. Wenn du weggehst und Nova allein weiterarbeiten lässt, kannst du jetzt neben den festen Zeiten (30 Min, 1 St |
| 1.83.0 | 2026-12-03 | ja | `a39451d8` | Neuer Charakter: „3D-Macher & Drucker-Helfer". Nova kann jetzt einfache 3D-Modelle in genau den Maßen bauen, die du willst, und beim 3D-Druck helfen ( |
| 1.82.0 | 2026-12-03 | ja | `8fc7d2a3` | Allgemeiner Coding-Modus – noch mehr aus dem KI-Team herausholen. Der Team-Modus kann jetzt mehr (neuer Charakter „Allgemeiner Coding-Modus", oder ein |
| 1.81.0 | 2026-12-03 | ja | `a7fad78c` | Musikmacher: einfacher Gesang (experimentell). Der Musikmacher kann jetzt aus einer Melodie + einem Text einen gesungenen Ton machen: die Computerstim |
| 1.80.0 | 2026-12-03 | ja | `a4bafe14` | Neu: KI-Team-Modus – mehrere Gehirne arbeiten gleichzeitig. Du kannst Nova jetzt ein ganzes Team aus KIs zusammenstellen und sie gemeinsam an einer Au |
| 1.79.0 | 2026-12-03 | ja | `4ff168a6` | Neuer Charakter: „Musikmacher & Produzent". Wie der Filmemacher, nur für Musik (Einstellungen → Charakter): |
| 1.78.0 | 2026-12-03 | ja | `bc42e2ea` | Neuer Charakter: „Filmemacher & Cutter". Du kannst Nova jetzt in den Filmemacher verwandeln (unter Einstellungen → Charakter). Der ist fürs Video gema |
| 1.77.0 | 2026-12-03 | ja | `0adfba9c` | Der Startbildschirm setzt sich zum Nova-Zeichen zusammen. Beim Hochfahren fliegen jetzt viele kleine Lichtteilchen von außen herein und setzen sich St |
| 1.76.0 | 2026-12-03 | ja | `865db284` | Neues Aussehen: eigenes Nova-Zeichen, neuer Startbildschirm, neue „Kugel". Nova hat jetzt ein eigenes Symbol – einen leuchtenden Stern (eine „Nova" is |
| 1.75.0 | 2026-12-03 | ja | `b7ea644e` | Neu: Werkzeug-Budget – Nova fragt nach, statt endlos weiterzuwerkeln. Du kannst jetzt festlegen, wie viele Werkzeug-Schritte Nova in EINER Antwort höc |
| 1.74.0 | 2026-12-03 | ja | `7473763d` | Neu: „Lokale Stimme" – realistisch vorlesen, komplett offline & gratis. Unter „Stimme" gibt es jetzt die Option Lokale Stimme. Sie läuft ohne Konto un |
| 1.73.0 | 2026-12-03 | ja | `338de3fc` | Neu: Grok (xAI) als Gehirn. Du kannst Nova jetzt auch mit den Grok-Modellen von xAI betreiben. Such dir unter „Gehirn & Schlüssel" Grok (xAI) aus, füg |
| 1.72.0 | 2026-12-03 | ja | `edef82fc` | Wegwerf-E-Mail jetzt für alle frei – mit fairem Tageslimit. Die Wegwerf-Mail ist nicht mehr nur Premium: Jeder kann sie nutzen. Begrenzt wird nur das |
| 1.71.0 | 2026-12-03 | ja | `b0df47d4` | Bildschirm-Texterkennung ohne Virenscanner-Fehlalarm. Wenn Nova den Bildschirm „liest" (Texterkennung, um z. B. auf einen bestimmten Text zu klicken), |
| 1.70.0 | 2026-12-02 | ja | `98405d70` | Neu: Mail-Client – lies deine echten Postfächer direkt in Nova (erste Stufe). Unter „Mail-Client" kannst du mehrere E-Mail-Konten einrichten (GMX, Gma |
| 1.69.0 | 2026-12-02 | ja | `167e9ef4` | Neu: Tagesbrief – ein kurzer Blick auf den Tag, kostenlos. Unter „Tagesbrief" zeigt dir Nova auf einen Blick die Uhrzeit, den Wochentag und das Datum, |
| 1.68.0 | 2026-12-02 | ja | `60baee6f` | Strata als Hintergrund-Dienst – mit Leistungs-Profil, das deinen PC schont. Unter „Strata-Dienst" kannst du die lokale KI-Engine jetzt direkt aus Nova |
| 1.67.0 | 2026-12-02 | ja | `fae26572` | Neues Gehirn: Mammouth AI – ein Schlüssel, viele Modelle. Mammouth ist ein Sammeldienst: Mit einem Schlüssel erreichst du Modelle von vielen Anbietern |
| 1.66.0 | 2026-12-02 | ja | `75ed1f25` | Kein harter Stopp mehr, wenn ein Gehirn am Limit ist: automatische Fallback-Kette. Du kannst jetzt in den Einstellungen eine Reihenfolge von Gehirnen |
| 1.65.0 | 2026-12-02 | ja | `8c957795` | Nova arbeitet sparsamer – mit jedem Gehirn. Ein fester Teil von Novas Haltung sorgt jetzt dafür, dass sie effizienter antwortet und arbeitet: Ergebnis |
| 1.64.0 | 2026-12-02 | ja | `7d4ae91e` | Neues Gehirn: Strata (lokal & kostenlos). Du kannst jetzt Strata als Gehirn wählen – eine lokale KI-Engine (wie Ollama/LM Studio), die ohne Konto und |
| 1.63.0 | 2026-12-02 | ja | `59284c3d` | Nova ist von Haus aus sorgfältiger. Vier Helfer sind jetzt standardmäßig an (vorher optional): Geld-Doppelblick (Beträge zweimal gegenrechnen), Widers |
| 1.62.0 | 2026-12-02 | ja | `775605c4` | Auftrags-Mappe (neuer Schalter in den Einstellungen). Ist er an, legt Nova bei größeren oder mehrstufigen Aufträgen im Arbeitsordner eine eigene Mappe |
| 1.61.0 | 2026-12-02 | ja | `7a9e5d4c` | Hintergrundbild direkt im Farben-Panel wählbar. Bisher konntest du ein Hintergrundbild nur über Nova setzen – jetzt gibt es im Reiter „Nachrichten-Far |
| 1.60.0 | 2026-12-02 | ja | `067c60cb` | Selbstprüfung mit Beleg (neuer Schalter in den Einstellungen). Ist er an, prüft Nova ein größeres Ergebnis vor dem „fertig" noch einmal gegen die ursp |
| 1.59.0 | 2026-12-02 | ja | `cd8b6f2a` | Drei neue Sorgfalts-Helfer (in den Einstellungen). |
| 1.58.0 | 2026-12-02 | ja | `9af04943` | Eigener Persönlichkeits-Zusatz, nur für deinen PC. Legst du eine Datei config/persona-extra.md an, hängt Nova deren Inhalt an ihre Persönlichkeit an – |
| 1.57.0 | 2026-12-02 | ja | `bef22513` | Nova schreibt menschlicher und ehrlicher. Ein neuer, fester Teil von Novas Haltung: Sie schreibt natürlicher statt roboterhaft (ganze Sätze in persönl |
| 1.56.0 | 2026-12-02 | ja | `432078e3` | Zwei neue Arbeits-Modi (in den Einstellungen umschaltbar). |
| 1.55.0 | 2026-12-02 | ja | `94bfce13` | Blanke KI: Dateien und Bilder anhängen. Im blanken KI-Fenster gibt es jetzt eine Büroklammer: du kannst Bilder anhängen (die KI sieht sie, wenn ihr Mo |
| 1.54.0 | 2026-12-02 | ja | `a7fd2e72` | Blanke KI jetzt wirklich losgelöst von Nova. Die blanke KI bekommt keinen System-Prompt mehr und keinerlei Nova-Vorgaben: sie weiß nicht, dass sie aus |
| 1.53.0 | 2026-12-02 | ja | `1677693d` | Blanke KI öffnet jetzt ein eigenes Fenster statt eines Seitenreiters. Ein Klick auf „Blanke KI" in der Seitenleiste macht die schlichte Extra-KI in ei |
| 1.52.0 | 2026-12-02 | ja | `b631525d` | Blanke KI: ein einfaches Extra-Chatfenster mit eigenem Modell & Schlüssel. Neuer Reiter „Blanke KI": du wählst ein Modell (dieselben wie im Gehirn) un |
| 1.51.0 | 2026-12-02 | ja | `c0df00fb` | Wächter: Nova meldet sich von selbst. Neuer Reiter „Wächter": du legst Auslöser fest, und Nova schaut im Hintergrund danach und meldet sich von selbst |
| 1.50.0 | 2026-12-02 | ja | `acc96acb` | KI-Werkstatt: Nova und eine externe KI-App reden gemeinsam – du moderierst. Neuer Reiter „KI-Werkstatt": ein gemeinsames Chatfenster, in dem Nova und |
| 1.49.0 | 2026-12-02 | ja | `65d7ef60` | Transkription: schnell ↔ genau umschaltbar. Die Spracherkennung (Spracheingabe F2 und Mitschnitt) läuft lokal mit Whisper. Du kannst jetzt zwischen Sc |
| 1.48.0 | 2026-12-02 | ja | `c5375a7c` | Lokale KI-Studios mit Anmeldung als Gehirn – u. a. „Locally Uncensored". Nova kann sich jetzt mit lokalen, OpenAI-kompatiblen Servern verbinden, die e |
| 1.47.0 | 2026-12-02 | ja | `ad217d4f` | Einmalcodes aus der Wegwerf-Mail – erkannt und angeboten (sicher). Wenn in deinem Wegwerf-Postfach eine Mail mit einem Bestätigungs-/Einmalcode (OTP, |
| 1.46.0 | 2026-12-01 | ja | `d6dd0d32` | Show-Modus – letzte Stufe: Stil & das ganze Profil-Fenster. Bei der Station „Stil" öffnet Nova das Profil-Fenster und zeigt die Stil-Regler (Anrede, A |
| 1.45.0 | 2026-12-01 | ja | `09eb1067` | Show-Modus Stufe 4: Charaktere und Modelle live durchspielen. Bei der Station „Charakter" öffnet Nova jetzt das Charakter-Fenster und geht die Persönl |
| 1.44.0 | 2026-12-01 | ja | `0abf7861` | Show-Modus Stufe 3: echter Rundgang durch die App. Die Show beginnt jetzt mit einem Rundgang durch die Seitenleiste – Nova hebt die wichtigsten Stelle |
| 1.43.0 | 2026-12-01 | ja | `83ba97c3` | Show-Modus Stufe 2: Design-Vorlagen live durchspielen + Modelle nennen. Bei der Station „Aussehen" wendet Nova jetzt jede Design-Vorlage wirklich live |
| 1.42.0 | 2026-12-01 | ja | `5af3c2ee` | Show-Modus (/show) ist jetzt eine ECHTE Live-Vorführung. Statt nur Text zu zeigen, führt Nova dich sichtbar durch fast alles, was sie kann: Sie fragt |
| 1.41.0 | 2026-12-01 | ja | `9b9b1f54` | Themen-Modi zum Anklicken (neuer Reiter „Themen-Modi"). Nova kann in Fach-Rollen schlüpfen und dann wie ein Profi für genau dieses Thema arbeiten – z. |
| 1.40.0 | 2026-12-01 | ja | `7e190be7` | Web-Crawler: Tief-Modus + mehrere parallele Crawler. Sag „durchsuche das tief" – dann folgt Nova auch verwandten und weiterführenden Links viel tiefer |
| 1.39.0 | 2026-12-01 | ja | `6e21e977` | Web-Crawler (1. Stufe): Ziele durchsuchen und ein Dossier erstellen. Gib Nova ein oder mehrere Ziele (ganze Webadressen ODER Suchbegriffe) und einen F |
| 1.38.0 | 2026-12-01 | ja | `2d93254f` | Fremd-Apps dürfen Nova benutzen (1. Stufe, sicher). Externe Programme (z. B. opencode) können Nova jetzt eine Aufgabe stellen und bekommen eine Antwor |
| 1.37.2 | 2026-12-01 | ja | `94615f3b` | Behoben: die Seiten-Reiter „Einstellungen", „Aktivität", „Nachrichten-Farben" und „Wegwerf-Mail" öffneten sich nicht. Ein Klick auf diese Knöpfe tat b |
| 1.37.1 | 2026-12-01 | ja | `96183c75` | Wegwerf-Mail ist jetzt für alle nutzbar (war versehentlich gesperrt). Der Reiter „Wegwerf-Mail" verlangte bisher Premium – war bei dir kein Premium ak |
| 1.37.0 | 2026-12-01 | ja | `8d52adfd` | PC-weiter Adblocker (1. Stufe). Nova kann ab sofort Werbung/Tracker systemweit blocken – für ALLE Programme, nicht nur den Browser –, indem sie bekann |
| 1.36.2 | 2026-12-01 | ja | `dc7cebc4` | Sicherheit: Test-Novas (Sandbox) sind jetzt richtig abgeschottet. Startet Nova eine Sandbox/Test-Nova, bekam diese bisher deine vollen Rechte und alle |
| 1.36.1 | 2026-12-01 | ja | `a3400fef` | Sicherheit: Updates kommen jetzt nachweislich nur noch von der offiziellen Quelle. Nova lädt Aktualisierungen ab sofort ausschließlich von ihrem offiz |
| 1.36.0 | 2026-12-01 | ja | `340d06d7` | Hintergrund-Modus (1. Stufe): Nova stört dein Spielen/Schreiben nicht mehr. Neuer Schalter im Reiter „Einstellungen" → *„Hintergrund-Modus (echte Maus |
| 1.35.0 | 2026-12-01 | ja | `a5711111` | Wegwerf-E-Mail – endlich wirklich eingebaut (Premium). Neuer Reiter „Wegwerf-Mail" in der Seitenleiste: Nova legt dir auf Knopfdruck eine temporäre E- |
| 1.34.3 | 2026-12-01 | ja | `2cc7690b` | Aktivitäts-Verlauf schützt jetzt auch andere Geheimnisse. Bisher wurden dort nur KI-Schlüssel gekürzt. Jetzt werden auch andere lange Geheimnisse (z. |
| 1.34.2 | 2026-12-01 | ja | `ea483d97` | Groq-Schlüssel wird jetzt beim Einfügen richtig erkannt. Fügtest du einen Groq-Schlüssel (beginnt mit „gsk_") direkt ins Fenster ein, wurde er bisher |
| 1.34.1 | 2026-12-01 | ja | `4c2e9a84` | Kleiner Sicherheits-Feinschliff am Aktivitäts-Verlauf. Fügst du aus Versehen einen API-Schlüssel direkt in eine Nachricht ein, wird er im neuen Aktivi |
| 1.34.0 | 2026-12-01 | ja | `fd9afd89` | Uhrzeit an jeder Chat-Nachricht – auch nach dem Neuladen. Deine Nachrichten und Novas Antworten zeigten die Uhrzeit bisher nur, solange das Fenster of |
| 1.33.0 | 2026-12-01 | ja | `1e065ea5` | Nachrichten-Farben selbst einstellen (ohne Nova fragen zu müssen). Neuer Reiter „Nachrichten-Farben" in der Seitenleiste: dort wählst du mit einem Kli |
| 1.32.0 | 2026-12-01 | ja | `ea292bb7` | Aktivitäts-Reiter: ein Verlauf dessen, was Nova tut. Neuer Reiter „Aktivität" in der Seitenleiste – dort siehst du einen durchsuchbaren Verlauf: deine |
| 1.31.0 | 2026-12-01 | ja | `581d879e` | Einstellungen-Panel: die wichtigsten Einstellungen direkt umstellen. Neuer Reiter „Einstellungen" in der Seitenleiste – dort kannst du die nützlichste |
| 1.30.0 | 2026-12-01 | ja | `beef8bdf` | /show – Nova führt dir live vor, was sie alles kann (als Simulation). Tipp /show, und Nova macht eine kleine Bühnenshow: sie geht ihre Fähigkeiten leb |
| 1.29.0 | 2026-12-01 | ja | `9b4e5d53` | Neues Gehirn: Groq – gratis und extrem schnell. Ein neues kostenloses Gehirn, das sehr schnell antwortet (damit Nova zügiger arbeitet – auch bei PC-St |
| 1.28.0 | 2026-12-01 | ja | `d7db80e1` | Nova kann jetzt Videos ansehen – als Ganzes, nicht Bild für Bild. Schick ihr einen YouTube-Link (oder den Pfad zu einem kurzen Video, < ~19 MB) und ei |
| 1.27.0 | 2026-12-01 | ja | `7ca2664d` | Parallele Spuren robuster. War eine Neben-Spur aktiv und Nova wurde neu gestartet (Neben-Spuren leben nur im Arbeitsspeicher), konnte ein „toter" Reit |
| 1.26.0 | 2026-11-30 | ja | `bd4a5279` | Fragen zu Novas eigener Kennung/Status: direkte Antwort statt Code-Durchsuchen. Fragst du nach Novas Geräte-Kennung, ihrem Premium-Status/Rang oder ih |
| 1.25.0 | 2026-11-30 | ja | `540b0815` | Musik: Nova komponiert jetzt echte, abspielbare Stücke – kostenlos und offline. Bisher hat Nova im Musik-Modus nur Texte, Akkorde und Ideen geschriebe |
| 1.24.0 | 2026-11-30 | ja | `6bb0c1cb` | Spracheingabe lernt jetzt automatisch aus deinen Korrekturen. Korrigierst du ein gerade gesprochenes Wort, bevor du die Nachricht absendest, merkt sic |
| 1.23.0 | 2026-11-30 | ja | `42c47629` | Spracheingabe lernt mit. Du kannst Nova Wörter beibringen, die sie beim Zuhören oft falsch versteht: /sprache lernen Klaut = Claude. Ab dann ersetzt N |
| 1.22.0 | 2026-11-30 | ja | `ed578886` | Freie Computerstimme repariert. Das „Anhören" / Vorlesen scheiterte in der .exe manchmal still („run loop already started"), weil zwei Stimmen gleichz |
| 1.21.0 | 2026-11-30 | ja | `a55e65de` | Parallele Chat-Spuren: mehrere Unterhaltungen gleichzeitig. Oben im Chat kannst du jetzt mit „+" eine zweite Spur öffnen – z. B. eine „Schnell"-Spur f |
| 1.20.0 | 2026-11-30 | ja | `701bcc60` | Wartende Nachrichten bearbeiten – „Halten bis Enter". Tippst du etwas, während Nova noch arbeitet, wartet es in der Warteschlange. Diese wartende Nach |
| 1.19.0 | 2026-11-30 | ja | `c78db175` | Fix: „Kokoro/Piper installieren" konnte die App lahmlegen. In der fertigen KI.exe startete der Installieren-Versuch der lokalen Realistik-Stimmen in W |
| 1.18.0 | 2026-11-30 | ja | `c2eb721f` | Der base_library.zip-Fehler kann jetzt gar nicht mehr auftreten. Nova (Einzeldatei-EXE) entpackt sich beim Start in einen Arbeitsordner. Bisher lag de |
| 1.17.0 | 2026-11-30 | ja | `748ace81` | Dauer-Autospeichern: dein Gespräch wird jetzt alle paar Sekunden gesichert. Bisher wurde ein Gespräch erst nach einer fertigen Antwort bzw. beim Wechs |
| 1.16.0 | 2026-11-30 | ja | `512b10e6` | Schutz: interne/Premium-Aktivitaet wird im Chat verdeckt. Fasst Nova Dateien oder Befehle an, die ihr Premium oder ihren internen Code betreffen, zeig |
| 1.15.0 | 2026-11-30 | ja | `0ade155b` | Owner-Modus ist offen fuer DEIN eigenes Produkt: Mit einem gueltigen Owner-Key (nur du kannst ihn erzeugen) behandelt Nova dich als den kryptografisch |
| 1.14.0 | 2026-11-30 | ja | `761e5893` | Sofort-Speichern (crash-sicher): Nova sichert jedes Gespraech jetzt nach jeder Antwort automatisch – nicht mehr erst beim Wechseln oder bei „Neues Ges |
| 1.13.0 | 2026-11-30 | ja | `f28608ac` | Schnellere Spracheingabe: Die Offline-Transkription nutzt jetzt standardmaessig das schnellere Modell „base“ statt „small“ – deutlich flotter, gerade |
| 1.12.0 | 2026-11-30 | ja | `5fd5186e` | Verbrauchs-Statistik (/statistik): Nova merkt sich jetzt dauerhaft und nur lokal, wie viele Token du pro Modell verbrauchst – aufgeschluesselt nach He |
| 1.11.0 | 2026-11-30 | ja | `24bb5135` | Owner-Stufe (nur fuer den Besitzer): Nova erkennt jetzt einen Owner-Key als persoenliche Hoechststufe – volle Zugriffsrechte wie der Entwicklermodus, |
| 1.10.2 | 2026-11-30 | ja | `8675853e` | Premium-Freischaltung bleibt diskret: Nova bewirbt Premium weiterhin gerne (was es kann und bringt), nennt aber von sich aus nicht mehr den Freischalt |
| 1.10.1 | 2026-11-30 | ja | `27b18c28` | Impressum-Vorlage ergänzt (IMPRESSUM.md) und in Datenschutz, AGB und Lizenzvertrag verlinkt. Wichtig für den kommerziellen Verkauf (§ 5 DDG): echter N |
| 1.10.0 | 2026-11-30 | ja | `1076d065` | Neues Gehirn: OpenRouter. Ein einziger Schlüssel gibt dir Zugang zu hunderten Modellen (DeepSeek, Llama, Gemini, Claude u.v.m.) über einen Anbieter. E |
| 1.9.0 | 2026-11-30 | ja | `4b75bed9` | „Was kannst du?" / „Was ist neu?" – die große Show: Frag Nova einfach, was sie alles kann – |
| 1.8.0 | 2026-11-30 | ja | `586bd4f6` | Zwei neue Looks zum Umschalten (oben rechts auf das Paletten-Symbol → Stil): |
| 1.7.0 | 2026-11-29 | ja | `18117696` | Kein starres Werkzeug-Limit mehr pro Nachricht: Bisher hielt Nova nach 60 Werkzeug-Schritten |
| 1.6.0 | 2026-11-29 | ja | `bbfd542b` | Sieh, was Nova gerade tut – zum Aufklappen: Wenn Nova während einer Antwort Werkzeuge |
| 1.5.0 | 2026-11-29 | ja | `4de52252` | Mehrere Gespräche nebeneinander: Nova merkt sich jetzt mehrere Gespräche als |
| 1.4.0 | 2026-11-29 | ja | `eb6e2d49` | Werkzeug-Seitenreiter: Die Modi öffnen jetzt ein eigenes Panel neben dem Chat, |
| 1.3.0 | 2026-11-28 | ja | `a448441c` | Neu: Shodan.io-Suche. Nova kann jetzt Shodan.io durchsuchen – die Suchmaschine für ins Internet |
| 1.2.1 | 2026-11-28 | ja | `d1d46c12` | Premium „mehr Anrufe pro Tag" wirkt jetzt wirklich. Das Tageslimit für Telefonanrufe war fest auf 5 |
| 1.2.0 | 2026-11-28 | ja | `7ca2664d` | Neue Stimme: Fish Audio. Zusätzlich zu ElevenLabs, OpenAI und den kostenlosen lokalen Stimmen |
| 1.1.0 | 2026-11-28 | ja | `d7db80e1` | Neu: Musik-Werkzeug – Nova wird dein Songwriting-Partner. Mit /musik an (oder in der Seitenleiste |
| 1.0.0 | 2026-11-28 | ja | `beef8bdf` | Nova erreicht Version 1.0 – vom Werkzeug zum echten Begleiter. |
| 0.99.0 | 2026-11-28 | ja | `b0df47d4` | Proben-Modus – schwierige Gespräche gefahrlos üben: Mit /proben <thema> (oder in der Seitenleiste |
| 0.98.0 | 2026-11-28 | ja | `edef82fc` | Zeitkapsel – Nova wird dein Lebensbegleiter: Du kannst dir selbst eine Nachricht, ein Ziel oder eine |
| 0.97.0 | 2026-11-28 | ja | `338de3fc` | Beim ersten Start fragt Nova freiwillig nach deinem Alter: Ein kleines Fenster fragt einmalig, wie alt |
| 0.96.0 | 2026-11-28 | ja | `0d9d2dad` | Nova hat jetzt einen Discord-Server: Über die Seitenleiste („Discord-Community") oder den Befehl |
| 0.95.0 | 2026-11-28 | ja | `406179d8` | Feedback & Bewertung ist zurück – mit deiner Freigabe: Sterne-Bewertungen und öffentliche Rezensionen |
| 0.94.0 | 2026-11-28 | ja | `2b64c231` | Nova passt sich deinem Alter an (freiwillig): Wenn du im Profil („Über mich") dein Alter angibst – |
| 0.93.0 | 2026-11-28 | ja | `7dd4d273` | Aufgeräumte Seitenleiste: Die Knöpfe sind jetzt in einklappbare Kategorien gruppiert, damit die |
| 0.92.0 | 2026-11-28 | ja | `2d58e090` | Agenten-Leitplanken (Sicherheit): Für den Automaton-Modus (und künftige Agenten) gelten jetzt feste |
| 0.91.0 | 2026-11-28 | ja | `9c52924b` | Umlaute überall: Nova zeigt jetzt auch in der Premium-Übersicht und in zusammengesetzten Wörtern |
| 0.90.0 | 2026-11-28 | ja | `caa62fd1` | Öffentliche Rezensionen werden geprüft: Eine öffentliche Bewertung erscheint nicht mehr sofort, |
| 0.89.0 | 2026-11-28 | ja | `fbcd8588` | Feedback überarbeitet: Eine Sterne-Bewertung ist jetzt Pflicht – auch wenn du einen Fehler/Absturz |
| 0.88.0 | 2026-11-28 | ja | `a3541c66` | Nachrichten vom Entwickler als Pop-up: Schickt dir der Entwickler (Kundendienst oder einen Rundruf |
| 0.87.0 | 2026-11-28 | ja | `465921a8` | Entwickler-/Schöpfer-Schlüssel: Löst du einen Entwickler-Code ein (/novaaiupdate <Code>), schaltet |
| 0.86.0 | 2026-11-28 | ja | `4b996c30` | Umlaute: Nova zeigt in Rückfragen und Hinweisen jetzt überall echte Umlaute (ü/ö/ä) statt „ue/oe/ae". |
| 0.85.0 | 2026-11-28 | ja | `1aef2102` | Die freiwilligen Nutzungsdaten (opt-in, /mitteilen) werden jetzt verschlüsselt gesendet: |
| 0.84.1 | 2026-11-28 | ja | `3902dc85` | Entwickler-Seite der Nutzer-Rückmeldung: das Feedback-Skript (packaging/nova-feedback.gs) kann |
| 0.84.0 | 2026-11-28 | ja | `c3fdea31` | Freiwillige Nutzer-Rückmeldung (opt-in, Standard AUS): Mit /mitteilen an [Name] kannst du dem |
| 0.83.0 | 2026-11-28 | ja | `d8904f6b` | Weitere lokale Stimme „Piper" (Open-Source): zusätzlich zu Kokoro jetzt auch Piper |
| 0.82.0 | 2026-11-28 | ja | `baf2b22d` | Neue Stimme „Kokoro" (lokal & gratis): eine realistische Vorlese-/Sprachstimme, die |
| 0.81.0 | 2026-11-28 | ja | `82dd5f79` | Video-Studio (Premium): Nova schneidet Videos jetzt schnell und zeigt es dir auf Wunsch |
| 0.80.0 | 2026-11-28 | ja | `d0520992` | Live-Coding-Fenster (Premium): Auf Wunsch öffnet Nova ein eigenes Fenster, das live |
| 0.79.0 | 2026-11-28 | ja | `d438129d` | Lebenszeit-Lizenzen möglich: Codes dürfen jetzt eine Laufzeit bis „Lebenszeit" |
| 0.78.0 | 2026-11-28 | ja | `0a93dfc7` | No-Code-Upgrade repariert: Premium ohne Code klappt jetzt auch, wenn du noch nie |
| 0.77.0 | 2026-11-28 | ja | `61ee0c0e` | Rechtstexte erweitert: Nova bringt jetzt neben den Nutzungsbedingungen auch einen |
| 0.76.0 | 2026-11-28 | ja | `52f7595a` | Projekt-Baukasten (Premium): Für größere Vorhaben (Spiel, App, Webseite) gibt Nova eine klare |
| 0.75.0 | 2026-11-28 | ja | `15b049b7` | Reiseplaner (Premium): Nova plant Reisen und Ausflüge – Tag-für-Tag-Gerüst und eine passende |
| 0.74.0 | 2026-11-28 | ja | `abd41fc7` | Zweites Gehirn (Premium): Nova hält deine Gedanken und Ideen als vernetzte Notizen fest, |
| 0.73.0 | 2026-11-28 | ja | `0316fb91` | Persönliche Chronik (Premium): Nova führt auf Wunsch ein privates, lokales Lebens-Logbuch – |
| 0.72.0 | 2026-11-28 | ja | `13368074` | Experten-Rollen (Premium): Lass Nova in eine Rolle schlüpfen – Coder, Lerncoach, |
| 0.71.0 | 2026-11-28 | ja | `8b7308f8` | Proaktive Nova (Premium): Auf Wunsch meldet sich Nova von selbst zur passenden Zeit – |
| 0.70.0 | 2026-11-28 | ja | `cb8f0e86` | Routinen (Premium): Beschreib eine wiederkehrende Aufgabe in eigenen Worten |
| 0.69.0 | 2026-11-28 | ja | `b6773ca8` | Konnektoren – externe Dienste anbinden: Nova lässt sich jetzt einfach mit externen |
| 0.68.0 | 2026-11-28 | ja | `c8e625d7` | Dokumenten-Hirn (Premium): „Chatte mit deinen Dateien" – Nova liest einen Ordner |
| 0.67.0 | 2026-11-28 | ja | `b59ea870` | Anmelde-Helfer (Premium): Nova hilft dir beim Anmelden bei einem Dienst – sie gibt |
| 0.66.0 | 2026-11-28 | ja | `4eec6fdf` | Codewort-Schutz: Du kannst ein geheimes Codewort setzen (/codewort setzen <wort>). |
| 0.65.0 | 2026-11-28 | ja | `f907137a` | Wegwerf-E-Mail: mehrere Postfächer (Premium): Deine Wegwerf-Postfächer bleiben |
| 0.64.0 | 2026-11-28 | ja | `5d2ab015` | Wegwerf-E-Mail (Premium): Nova kann dir ein temporäres Postfach anlegen und |
| 0.63.0 | 2026-11-28 | ja | `5e72a5b8` | Echtheits-Nachweis fürs Premium-Paket (Wasserzeichen): Das Premium-Paket trägt |
| 0.62.0 | 2026-11-28 | ja | `7e69e80b` | Premium-Übersicht – was jede Stufe kann: Eine neue Übersicht zeigt alle Stufen |
| 0.61.0 | 2026-11-28 | ja | `61cdbaeb` | Codegenerator verschlüsselt abgelegt (nur Entwickler): Der private Codegenerator |
| 0.60.0 | 2026-11-28 | ja | `2c18b1b0` | Jemanden anrufen – sicherer Dialer: Nova hilft dir jetzt beim Anrufen |
| 0.59.0 | 2026-11-28 | ja | `f5e271f5` | Stufe ohne Code freischalten (No-Code-Upgrade): Der Entwickler kann einem |
| 0.58.0 | 2026-11-27 | ja | `11c6679e` | Agenten-Fenster (Premium Max): Für eine große Aufgabe kann Nova jetzt mehrere |
| 0.57.1 | 2026-11-27 | ja | `1819aa4f` | Dein Zugang bleibt über Updates erhalten: Deine gekaufte Stufe (und wie lange |
| 0.57.0 | 2026-11-27 | ja | `0c8508ca` | Schlüssel nur noch mit Befehl einlösen: Wenn du nur einen Schlüssel ins Feld |
| 0.56.0 | 2026-11-27 | ja | `2eb96f52` | Individuelle Premium-Abos |
| 0.55.1 | 2026-11-27 | ja | `979f4408` | Fehler behoben |
| 0.55.0 | 2026-11-27 | ja | `6fe5f623` | Unter der Haube |
| 0.54.1 | 2026-11-27 | ja | `66df95d6` | Fehler behoben: „Charakter & Profil" und App-Freeze |
| 0.54.0 | 2026-11-27 | ja | `928bfced` | Zugangs-Tresor: Nova kann sich für dich anmelden – deine Passwörter bleiben lokal |
| 0.53.0 | 2026-11-27 | ja | `abeed763` | Neues Aussehen: Nova als Kommandozentrale |
| 0.52.0 | 2026-11-27 | ja | `cca96d8f` | Sicherheit: Premium-Codes enthalten nichts Geheimes mehr |
| 0.51.0 | 2026-11-26 | ja | `f6c21007` | Premium anfragen (Test-Ablauf, noch nicht für alle sichtbar) |
| 0.50.0 | 2026-11-26 | ja | `0d01c865` | Premium: Finanz- & Börsen-Coach für Einsteiger |
| 0.49.0 | 2026-11-26 | ja | `24f0dc2d` | Große Tour mit Sprachausgabe + Nova darf Premium erklären |
| 0.48.0 | 2026-11-26 | ja | `593e78a4` | Premium-Feier, edlerer Startbildschirm, Fehler nach dem Freischalten behoben |
| 0.47.0 | 2026-11-26 | ja | `096a7adb` | Animierter Startbildschirm |
| 0.46.0 | 2026-11-26 | ja | `224d98dd` | Premium sieht man jetzt |
| 0.45.0 | 2026-11-26 | ja | `f61fd2e1` | Premium: Sandbox-Nova, Entwicklermodus, Codes sperren |
| 0.44.0 | 2026-11-26 | ja | `1885c88c` | Rechtliches, Selbstschutz und (geschlossenes) Premium |
| 0.43.0 | 2026-11-26 | ja | `911d48b0` | Sprachaktivierung auf dem Handy, ein Speicher für alle, sauber deinstallieren, Diagnose-Bericht |
| 0.42.0 | 2026-11-26 | ja | `20976aba` | Nova überall – auch ohne PC, auch ohne geöffnete App |
| 0.41.0 | 2026-11-26 | ja | `2bdddd5c` | Nova bedient jede App – mit jedem KI-Modell |
| 0.40.0 | 2026-11-26 | ja | `4cf2117b` | Plugins für alle KI-Modelle |
| 0.39.0 | 2026-11-25 | ja | `7f442665` | Ein Gedächtnis für alle deine Novas – PC und Cloud wissen dasselbe |
| 0.38.0 | 2026-11-25 | ja | `3cc78efb` | Nova in der Cloud – die Handy-App läuft auch, wenn dein PC aus ist |
| 0.37.0 | 2026-11-25 | ja | `d9655913` | Anrufe jetzt auch ohne Kreditkarte – über Vonage |
| 0.36.0 | 2026-11-25 | ja | `a5b497fc` | Nova liest Telegram – deinen Bot und auf Wunsch auch deine eigenen Chats |
| 0.35.2 | 2026-11-25 | ja | `39e352fb` | Fehler „open() got an unexpected keyword argument 'metadata_errors'“ behoben |
| 0.35.1 | 2026-11-25 | ja | `672b1b4c` | Nova stellt sich am Telefon richtig vor |
| 0.35.0 | 2026-11-25 | ja | `5fc7088b` | Nova auf dem Handy (Android) |
| 0.34.0 | 2026-11-25 | ja | `1cdbea7e` | Nova steuert jetzt auch Hardware |
| 0.33.0 | 2026-11-25 | ja | `d1c4bcc7` | Nova bemerkt Fehler und kümmert sich darum |
| 0.32.1 | 2026-11-25 | ja | `6170f114` | Spracheingabe repariert |
| 0.32.0 | 2026-11-24 | ja | `66ef9c9e` | Nova kann dich anrufen (Bland AI) |
| 0.31.0 | 2026-11-24 | ja | `8ccf4338` | Handy-Nachrichten gehen nicht mehr verloren, wenn der PC aus ist |
| 0.30.0 | 2026-11-24 | ja | `e708d06b` | Skills jetzt per Klick verwalten |
| 0.29.1 | 2026-11-24 | ja | `5356af1d` | DeepSeek V4.1 Flash klar als Modell wählbar |
| 0.29.0 | 2026-11-24 | ja | `eb55d7d8` | Arbeitsordner frei wählbar – leg Nova Dateien hin |
| 0.28.2 | 2026-11-24 | ja | `8ca929a3` | „Jarvis-Modus" heißt jetzt „Sprachmodus" |
| 0.28.1 | 2026-11-24 | ja | `b61b10a1` | Impressum wieder entfernt |
| 0.28.0 | 2026-11-24 | ja | `5844104a` | Nova per Handy fernsteuern – über Telegram, ohne eigenen Server |
| 0.27.2 | 2026-11-24 | ja | `6cae8970` | Rechtliches & ein schnellerer Mitschnitt |
| 0.27.1 | 2026-11-24 | ja | `60bd3e89` | Transkription jetzt direkt in der App (ohne Zusatz-Installation) |
| 0.27.0 | 2026-11-24 | ja | `59e36da8` | Skills, eigene Modelle und Mitschnitt von System-Audio + Mikrofon zusammen |
| 0.26.1 | 2026-11-23 | ja | `db950c2e` | Passwort-/Geheimnis-Schutz beim Mitschreiben |
| 0.26.0 | 2026-11-23 | ja | `2ab57f3d` | Mitschnitt/Transkription und ein Aktivitäts-Protokoll |
| 0.25.1 | 2026-11-23 | ja | `c8f80f93` | NanoGPT: Google Pay bestätigt |
| 0.25.0 | 2026-11-23 | ja | `9ccb7720` | Neues Gehirn NanoGPT – unzensiert und ohne Krypto-Zwang bezahlbar |
| 0.24.1 | 2026-11-23 | ja | `8faa31a6` | Tippen noch robuster (Umlaute überall) |
| 0.24.0 | 2026-11-23 | ja | `16e13dc4` | Neues Gehirn Venice AI, Umlaute beim Tippen, und „Versionen" zeigt die Neuerungen |
| 0.23.0 | 2026-11-23 | ja | `6c485321` | Abliteration AI kann jetzt Bilder „sehen" |
| 0.22.1 | 2026-11-22 | ja | `d6270141` | Updates gehen jetzt schnell – egal welches Modell |
| 0.22.0 | 2026-11-21 | ja | `e01f8340` | Neues Gehirn: Abliteration AI (unzensiert) |
| 0.21.1 | 2026-11-21 | ja | `2ef92c9b` | AFK-Modus endet nicht mehr aus Versehen |
| 0.21.0 | 2026-11-21 | ja | `608e8a07` | AFK-Modus arbeitet jetzt wirklich weiter – ohne Dauerfragen |
| 0.20.0 | 2026-11-21 | ja | `759c44d4` | Stimme bequem in der App auswählen |
| 0.19.0 | 2026-11-20 | ja | `df122457` | Mit Nova reden – und sie antwortet mit einer Stimme deiner Wahl |
| 0.18.0 | 2026-11-20 | ja | `643e26ff` | Neue Stufe „Vollzugriff" – Nova darf wirklich alles |
| 0.17.0 | 2026-11-20 | ja | `c19ec555` | Dein eigenes Design – und Updates lassen es in Ruhe |
| 0.16.0 | 2026-11-20 | ja | `b805e3a7` | Neues Gehirn: ChatGPT (OpenAI) |
| 0.15.0 | 2026-11-13 | ja | `4e247a7f` | Bewertungen: Sterne für alle sichtbar |
| 0.14.0 | 2026-11-13 | ja | `05b10360` | Neues Gehirn: Google Gemini |
| 0.13.1 | 2026-11-13 | ja | `b60535a5` | Sicherheits-Check: kurz und übersichtlich |
| 0.13.0 | 2026-11-09 | ja | `b355d8c8` | Sicherheits-Check: Nova sucht nach Schadsoftware |
| 0.12.0 | 2026-11-09 | ja | `39590ec5` | Handy als Kamera verbindet zuverlässiger: Nova wartet jetzt geduldiger auf das Handy und |
| 0.11.1 | 2026-11-09 | ja | `c9f98045` | Korrektur „Handy als Kamera“: Im Kopplungs-Fenster erschien statt des QR-Codes nur ein |
| 0.11.0 | 2026-11-08 | ja | `e3d1cd2a` | Spielmodus: Nova spielt selbst – auch über Nacht |
| 0.10.2 | 2026-11-08 | ja | `f4bf03ef` | Zweite Korrektur für Claude: Nach 0.10.1 kam bei Claude noch die Meldung „too many |
| 0.10.1 | 2026-11-08 | ja | `2281b9ae` | Wichtige Korrektur für Claude: Seit den neuen Werkzeugen (Bilder erstellen, Live-Sehen) |
| 0.10.0 | 2026-11-08 | ja | `50841a86` | Dein Handy als Kamera |
| 0.9.0 | 2026-11-08 | ja | `064577ff` | Live-Sehen: Nova sieht mit |
| 0.8.1 | 2026-11-08 | ja | `f71fe9b5` | AFK-Modus: eigenes Budget. Im Dialog „Ich bin weg“ kannst du jetzt unter „Eigener“ |
| 0.8.0 | 2026-11-08 | ja | `8dd48b0c` | Neues kostenloses Gehirn: Ollama |
| 0.7.0 | 2026-11-08 | ja | `84d6c030` | Bilder zeigen – Nova sieht mit |
| 0.6.1 | 2026-11-08 | ja | `9614aec5` | Verknüpfungen bleiben nach einem Update richtig: Hast du die App auf den Desktop |
| 0.6.0 | 2026-11-08 | ja | `cd97b4f0` | Schnell oder gründlich – du bestimmst, wie Nova denkt |
| 0.5.1 | 2026-11-08 | ja | `3eaa2fe8` | Die Beispiele im Fenster „Über mich“ (Name, Alter, Wohnort …) sind jetzt allgemein |
| 0.5.0 | 2026-11-08 | ja | `9f7761a4` | Nova hat jetzt ein Gesicht: eine leuchtende Sphäre |
| 0.4.3 | 2026-11-08 | ja | `b01c78c0` | Die App verschwindet nicht mehr still. Stürzt das App-Fenster ab oder bleibt es |
| 0.4.2 | 2026-11-08 | ja | `1b77dbc9` | KI-App.exe startet auch mit anderem Namen. Lädt man sie zweimal herunter, nennt |
| 0.4.1 | 2026-11-08 | ja | `19d3ce14` | KI-App.exe startet wieder. Sie brach beim Öffnen mit einer Fehlermeldung |
| 0.4.0 | 2026-11-07 | ja | `d1a58052` | Die KI als App |
| 0.3.2 | 2026-11-07 | ja | `71f43860` | Einmal zustimmen reicht: Bei jeder Rückfrage kannst du jetzt a eingeben |
| 0.3.1 | 2026-11-07 | ja | `6391e5a9` | /autostart findet jetzt auch ein Hintergrund-Skript, das genau dieses |
| 0.3.0 | 2026-11-07 | ja | `43db9e62` | Öffnet sich nicht mehr von selbst |
| 0.2.0 | 2026-11-07 | ja | `cead1f08` | Sprechen per F2 |
| 0.1.0 | 2026-10-03 | ja | `37acee80` | Erste Version: lernfähiger Assistent mit Claude oder DeepSeek, Gedächtnis, |
