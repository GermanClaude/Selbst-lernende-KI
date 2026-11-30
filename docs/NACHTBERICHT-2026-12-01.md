# Nachtbericht – 2026-12-01 (autonome Sitzung)

Du warst AFK. Ich habe die Roadmap selbstständig weitergeführt, in deinem Interesse
entschieden und jede Version vor dem Ausliefern getestet. Nichts gelöscht, nichts nach
außen geschickt, keine Käufe, keine Builds.

## Heute Nacht ausgeliefert (getestet, committet, gepusht)

### 1.32.0 – Aktivitäts-Reiter (Roadmap **J**)
- Neuer Seitenleisten-Reiter **„Aktivität"**: ein durchsuchbarer, **lokaler** Verlauf dessen,
  was Nova tut – deine Nachrichten, genutzte Werkzeuge, Agenten und Hinweise.
- Filter nach **Zeitraum** (letzte Stunde / 24 h / 7 Tage / alles) und **Art** (anhaken).
- „Verlauf leeren" per Klick. Schlüssel/Passwörter und Befehls-Argumente werden bewusst
  **nicht** protokolliert. Speicherort `data/aktivitaet.json`, auf die neuesten Einträge gekappt.
- Technik: neues Modul `assistant/aktivitaet.py`; Erfassung in `controller._event` + `submit()`;
  `/api/aktivitaet` (lesen/leeren); Reiter in `app.js`/`index.html`/`app.css`.
- Tests: 10 neue, volle Suite grün (1748 passed).

### 1.33.0 – Nachrichten-Farben selbst einstellen (Roadmap **U**)
- Neuer Reiter **„Nachrichten-Farben"**: du wählst direkt (Farbwähler) die Farbe deiner
  eigenen Blasen, die Farbe von Novas Blasen und den Chat-Hintergrund – „Zurücksetzen" je Farbe.
- Textfarbe wird **automatisch** hell/dunkel für gute Lesbarkeit gewählt. Wirkt sofort, bleibt
  gespeichert, Update überschreibt dein Aussehen nie.
- Das war der fehlende Baustein zu U: Akzentfarbe/Hintergrundbild/eigenes CSS gab es schon,
  nur die **direkte UI-Auswahl** für Blasenfarbe + Hintergrund fehlte.
- Technik: `aussehen.py` (neue Hex-Keys + `_blasen_css` mit Auto-Kontrast); `appearance_setzen`
  + POST `/api/appearance`; Reiter in `app.js`/`index.html`/`app.css`.
- Tests: 4 neue, volle Suite grün (1752 passed).

(Die Reiter **V – Einstellungen (1.31.0)**, **/show (1.30.0)**, **Groq (1.29.0)** usw. stammen
aus dem früheren Teil der Nacht; die vollständige Liste 1.17.0–1.33.0 steht in `CHANGELOG.md`
und `docs/ENTWICKLUNG.md`.)

## Bewusst NICHT angefasst (und warum)

Die restlichen offenen Punkte habe ich nachts absichtlich liegen gelassen – sie sind in der
Wunschliste selbst als „groß/sensibel – nicht nebenbei nachts" markiert, blockiert, oder zu
riskant ohne dich:

- **H) Tempo + sichtbarer Langsam-Modus** – betrifft die PC-Steuerung; will beaufsichtigt
  getestet werden (echte Maus/Klicks), nicht blind nachts.
- **W) ECC Developer-Mode** – **blockiert**: ich brauche den Ort des ECC-Repos (Link/Pfad/Name).
- **X) Crowd-Bug-Sammlung** – lädt Nutzerdaten hoch (Datenschutz/Server), sensibel.
- **L) Webcrawler**, **M/O/P) Generator-Themen** – groß bzw. am Premium-Generator
  (privater Schlüssel/Signatur) – nur mit dir.
- **Update 3 (echte Stimme in der .exe)** und **Generator-Rebuild** – brauchen einen **Build**
  bzw. dein **Generator-Passwort**. Beides war für die Nacht ausgeschlossen.
- **I) Zeitstempel an Nachrichten** – klingt klein, berührt aber jeden History-Eintrag und
  den Pfad zum Modell; das wollte ich nicht unbeaufsichtigt riskieren.

## Was ich von dir brauche, um weiterzumachen
1. **ECC-Repo**: Link/Pfad/Name → dann kann ich W planen.
2. **Generator-Passwort** (nur lokal, nie gespeichert) → dann Generator-Rebuild + `.enc` (M).
3. **Freigabe für einen Build** → dann Update 3 (Stimme in der .exe).
4. Sag, ob ich **I) Zeitstempel** als nächstes sauber (mit dir) angehen soll.

Stand: alles grün getestet, committet und gepusht auf `ccr-cfa1ff8c-wgsyxb`. Aktuelle Version **1.33.0**.
