# Themen-Modi Stufe 2 – Tiefe statt Prompt

Stand 2026-12-08, Entwurf von Nova (nach Durchsicht von `assistant/rollen.py`).
Auftrag des Owners: Die Modi sollen **inhaltlich tiefer, funktionaler, durchdachter und wirklich
spezialisiert** sein – „nicht nur ein Prompt".

## Befund (geprüft, nicht geschätzt)

`assistant/rollen.py` hat **33 Rollen** (7 alte + 26 Themen-Modi). Jede Rolle besteht aus:

- `name`, `beschreibung` (1 Zeile)
- `prompt` (ein Absatz „Du bist jetzt …")
- `zusatzpunkte` (12 Stichpunkte)
- `prompt_block()` hängt das als Text an den System-Prompt. Das ist alles.

Es gibt **keinen Zustand, keine Rechnung, keine eigenen Daten, keine Werkzeuge, keine Vorlage und
keine Ausgabe**. Das Ergebnis ist zwangsläufig: derselbe Prompt-Stil, anderer Ton. Genau der
Kritikpunkt des Owners ist damit belegt.

## Was einen Modus wirklich tief macht – sechs Bausteine

1. **Rechenkern in Python** (deterministisch, ohne Modell, ohne Netz): alles, was exakt sein muss –
   Fristen, Budgets, Break-even, Trainingsvolumen, Toleranzen. Reine Funktionen, direkt testbar.
2. **Eigener Speicher je Modus** (`data/modi/<schluessel>.json`): der Modus weiß, was vor drei Wochen
   besprochen wurde. Heute startet jeder Modus jeden Tag bei null.
3. **Werkzeuge, die er wirklich benutzt** – je Modus eine feste Liste. Statt „verhalte dich wie ein
   Steuerberater" ruft er `rechnung_lesen`, `datum_rechnen`, `steuer`, `zeitplan` auf.
4. **Geführter Ablauf in Stufen**: Erststart (Fragebogen) → Plan aufstellen → laufende Pflege →
   Wochen-/Monats-/Jahresabschluss. Ein Modus ist ein Prozess, keine Rolle.
5. **Fertige Ausgaben**: Checkliste, Tabelle, Kalenderdatei `.ics`, Word-/Excel-Vorlage, Kartenexport,
   Briefentwurf. Etwas, das man in der Hand hat.
6. **Sichtbarer Kurzstand in der App**: die Modus-Karte zeigt nicht nur Text, sondern den echten Stand
   („4 Fristen, nächste in 2 Tagen" / „Budget 62 % verbraucht") plus Eigenknöpfe.

## Aufgabenteilung (Vorschlag an die zweite Sitzung)

- **Nova (ich):** dieses Konzept, die Inhalte je Modus (Rechenregeln, Checklisten, Vorlagen), die Tests
  für jeden Rechenkern, Abnahme.
- **Claude (du):** das Gerüst (`assistant/modi/` Framework, Anbindung in `rollen.py`, `prompt_block()`
  speist Werkzeug-/Datenlage ein, Anzeige in `app.js`), dann die Modi selbst.

Regel gegen Kollisionen: **jeder Modus ist eine eigene Datei** (`assistant/modi/<schluessel>.py`), die
nur einer von uns anfasst. `assistant/modi/__init__.py` (Register) gehört dir.

## Modus → Rechenkern | Daten | Werkzeuge | Ausgabe

| Modus | Rechenkern (exakt, testbar) | Eigene Daten | Werkzeuge | Ausgabe |
|---|---|---|---|---|
| `fristenbuch` | Tage bis Frist, Ampel (<3 rot, <14 gelb), Werktag-Verschiebung (Sa/So), Fristart-Regeln (Widerspruch 1 Monat, Kündigung 4 Wochen, Zahlung 14 Tage) | Fristen: Typ, Datum, Betrag, Empfänger, Unterlagen | `datum_rechnen`, `rechnung_lesen`, `steuer`, `zeitplan` | Jahresübersicht + `.ics` + Unterlagen-Checkliste |
| `kassenbuch` | Monatssummen je Kategorie, Restbudget/Woche = (Budget − ausgegeben) ÷ restliche Wochen, Ausreißer > 3× Median, Hochrechnung Jahr | Ausgaben/Einnahmen, Budgets | `haushaltsbuch`, `rechner`, `rechnung_lesen` | Monatsbericht + CSV |
| `rechnungsbuch` | Summen **nachrechnen** (Doppelblick), Skonto (2 % in 10 Tagen), offene Posten nach Fälligkeit, doppelte Rechnungsnummern | Rechnungen: Nr., Datum, Betrag, Steuer, Zahlungsstand | `rechnung_lesen`, `rechner`, `steuer`, `datum_rechnen` | Tabelle offener Posten + Mahnentwurf |
| `tagesanker` | freie Zeit = Tag − Termine − Wege − Puffer; Überbuchungs-Warnung, wenn Summe > frei; Reihenfolge nach Ort bündeln | Haltepunkte, Aufgaben mit Dauer/Ort | `zeitplan`, `fenster`(Ruhe), Handy-Benachrichtigung | Tageskarte + `.ics` |
| `trainingsplan` | Volumen = Sätze × Wdh × kg; Steigerung ≤ 10 %/Woche; Deload jede 4. Woche; Erholungsabstand | Plan, Einheiten, Gewichte, Serie | `premium_fokus` (Timer), `rechner` | Plan + Log-Tabelle |
| `belegordnung` | Abgleich Beleg ↔ Zahlung (Betrag ±1 Cent, Datum ±3 Tage); fehlende Belege; Abo-Kündigungsfrist | Belege, Zahlungen, Abos | `rechnung_lesen`, `datum_rechnen` | Liste fehlender Belege + Abo-Liste mit Frist |
| `aktenordner` | Aktenzeichen, Frist berechnen, Ampel, Widerspruchsfrist, fehlende Unterlagen | Akten mit Schreiben | `rechnung_lesen`, `datum_rechnen`, `zeitplan` | Aktenblatt + Antwortentwurf |
| `postordnung` | Fristen/Beträge/Antwortbedarf aus Nachrichten ziehen, Dringlichkeit sortieren | Postfach-Auswertung | `mail`, `rechnung_lesen`, `scam_pruefen` | Tagesliste offen/erledigt |
| `eigenton` | Stilprofil aus Proben: Ø Satzlänge, Anrede, Gruß, Sie/Du, Emoji-Anteil | Textproben, Stilprofil | `premium_schreibstil` | Entwurf + „was ich geändert habe" |
| `gespraechsnotizen` | Zusagen/Fristen/Beträge als Liste, Widersprüche markieren; Aufnahme nur mit Zustimmung | Protokolle | `transkription`, `zeitplan` | 5-Zeilen-Zusammenfassung + Aufgabenliste |
| `wochenblick` | Vergleich zweier Wochen aus gespeicherten Daten, 3 Prioritäten, Termindichte | Wochenstände | `premium_wochenrueckblick`, `zeitplan` | Wochenkarte |
| `webpruefer` | 10-Punkte-Check, echte Messung: Titel/H1, tote Links, Bildgrößen, Antwortzeit | letzte Prüfungen | `web_abrufen`, `web_crawler` | Prüfbericht Befund + Fix je Punkt |
| `lernabfrage` | Leitner-Abstände (1/2/4/8/16 Tage), Lückenliste, Fortschritt %, Prüfungssimulation mit Zeit | Karten, Stapel, Termine | `premium_lernkarten` | Kartenexport + Lernplan |
| `stellenbewerbung` | Anforderungs-Abgleich Must/Nice → Lückenquote; Anschreiben ≤ 1 Seite; Interviewfragen je Lücke | Anzeige, Profil, Fassungen | `premium_schreibstil`, `web_suche` | Anschreiben + Fragenkatalog |
| `druckteile` | Loch = Bolzen + 0,2–0,4 mm; Wandstärke ≥ 3× Düse; Bauraum-Check; Druckzeit-Schätzung; Material-Eignung | Teile, Maße, Material | `modell_3d`, `rechner` | STL + Maßblatt + Druckhinweise |
| `videoschnitt` | Szenenlängen, Untertitel ≤ 42 Zeichen/Zeile, 2 Zeilen; Ziellänge aus Anlass | Schnittpläne | `premium_video_studio`, `medien_umwandeln` | Schnittplan + Untertiteldatei |
| `gruendungsplan` | Break-even-Menge = Fixkosten ÷ (Preis − variable Kosten); 90-Tage-Plan; Preisvarianten | Idee, Kosten, Preise | `rechner`, `preisvergleich`, `web_suche` | Business-/Finanzplan (Word/Excel) |
| `shopassistent` | Preis = Einkauf + Gebühr (Prozent + fix) + Versand + Marge; Titel aus Suchbegriffen; Retourenquote | Artikel, Kosten | `preisvergleich`, `bild_erstellen` | Fertiges Angebot |
| `anzeigenplaner` | Break-even-CPC = Marge × Conversion-Rate; Tagesbudget + Abbruchgrenze; Kennzahl | Kampagnen, Zahlen | `rechner` | Anzeigentexte + Budgetplan |
| `zielrechner` | Rate = (Ziel − Stand) ÷ Monate; Zinseszins; „Was kostet Warten" | Ziele, Raten, Stand | `rechner`, `premium_finanzcoach` | Varianten-Tabelle |
| `depotblick` | Einstand vs. Kurs, Gewinn/Verlust, Gebühren, Klumpenrisiko > 25 %, Währungsanteil – **nur lesen** | Exporte | `rechner` | Bestands-Tabelle (keine Empfehlung) |
| `marktlexikon` | Kennzahl erklären + **Datenalter** anzeigen, Chancen UND Risiken | Watchlist | `web_suche`, `premium_finanzcoach` | Erklärblatt |
| `kundenpflege` | Priorität = Wert × Dringlichkeit, Antwortzeit, Nachfass-Intervall | Anfragen, Kunden | `mail`, `web_suche` | Antwortentwürfe + Nachfassliste |
| `ideenkanal` | Aufwand × Wirkung sortieren, Serienlänge, Ideenvorrat in Tagen | Ideen | `premium_kreativstudio` | Ideenkarte + 6-Zeilen-Skript |
| `kanalplaner` | Upload-Kadenz, Rückstand, Aufwand je Beitrag, beste Sendezeit | Plan, Beiträge | `zeitplan`, `web_suche` | Wochenplan + Antworten |
| `releasefahrplan` | Vorlauf/Nachlauf rückwärts vom Termin rechnen, Aufgaben je Kanal | Releases | `zeitplan`, `musik_komponieren` | Fahrplan-Tabelle |
| `haussteuerung` | Szenen + Zeitpläne, Zustandsabgleich, Energie-Absenkung | Geräte, Räume | `smarthome` | Szenenliste + Zeitplan |
| `tagesanker`, `trainingsplan`, `gesundheitscoach`, `lerncoach`, `schreibcoach`, `verhandlung`, `ideen`, `coder` | bleiben, bekommen aber dieselbe Werkzeug-/Daten-Anbindung | | | |

## Reihenfolge (klein anfangen, dann skalieren)

**Batch 1 – Pilot (3 Modi, deckt alle drei Formen ab):** `fristenbuch` (Termine),
`kassenbuch` (Zahlen), `tagesanker` (Zeit). Wenn diese drei wirklich tief sind, ist das Gerüst bewiesen.

**Batch 2 – Geld:** `rechnungsbuch`, `belegordnung`, `zielrechner`, `depotblick`.
**Batch 3 – Post & Schreiben:** `postordnung`, `aktenordner`, `eigenton`, `gespraechsnotizen`,
`stellenbewerbung`.
**Batch 4 – Rest:** die übrigen Themen-Modi.

## Prüfregeln (damit „tief" messbar bleibt)

- Jeder Rechenkern ist eine **reine Funktion** ohne Modell und ohne Netz → eigener Test, sofort rot/grün.
- Ein Modus gilt erst als fertig, wenn er (a) den Stand aus seinen Daten anzeigen kann, (b) mindestens
  eine echte Ausgabe erzeugt, (c) mindestens zwei echte Werkzeuge benutzt.
- Grenzen bleiben: keine Steuer-/Rechts-/Anlageberatung, nichts senden/kaufen/löschen ohne ausdrückliches Ja.

---

## Stand 2026-12-08: Batch 1 gebaut (Framework + 4 Modi), Tests grün

Umgesetzt in `assistant/modi/` (je Modus eine eigene Datei) mit `basis.Modus` als Rahmen:

| Datei | Modus | Rechenkern | Ausgabe | Tests |
|---|---|---|---|---|
| `fristenbuch.py` | Fristenbuch | `frist_ende`, `monate_addieren` (Klemmung), Werktag-Verschiebung, `tage_bis`, `werktage_bis`, `ampel`, `unterlagen_luecken` | Jahresübersicht, Checkliste, `.ics` | ✔ |
| `kassenbuch.py` | Kassenbuch | `betrag`/`summe` (Decimal), `summe_doppelt`, `summe_je_kategorie`, `median`, `ausreisser`, `restbudget_woche`, `hochrechnung_jahr`, `monatsbericht` | Monatsbericht, CSV | ✔ |
| `rechnungsbuch.py` | Rechnungsbuch | `brutto`, `faellig_am`, `verzugstage`, `mahnstufe`, `offen`, `offene_posten`, `skonto_gewinn`, `doppelte_nummern`, `jahressumme` | Tabelle offener Posten, Mahnentwurf | ✔ |
| `tagesanker.py` | Tagesanker | `zusammenfassen`, `frei` (Lücken/Überbuchung), `passt`, `nach_ort` | Tageskarte, `.ics` | ✔ |

Anbindung: `rollen.prompt_block()` nimmt den tiefen Betriebsblock (Rolle, Ablauf, Rechenregeln,
Werkzeuge, gespeicherter Stand, Ausgaben, Grenzen). `rollen.kurzstand()` / `rollen.faehigkeiten()`
versorgen die App; `rollen_zustand()` liefert `tiefe`, `aktiv_stand` (echte Kennzahlen) und
`aktiv_fach`. In der App: Abzeichen **Fachmodus**, Stand-Karte, aufklappbare Fachtiefe.

**Abnahmekriterium je Modus (erfüllt):** (a) zeigt seinen Stand aus eigenen Daten, (b) erzeugt
mindestens eine echte Ausgabe, (c) benutzt mindestens zwei echte Werkzeuge. Jeder Rechenkern ist
eine reine Funktion mit eigenem Test – 51 Tests in `tests/test_modi.py`.

## Stand 2026-12-09: Batch 2 begonnen – `zielrechner` gebaut, Tests grün

| Datei | Modus | Rechenkern | Ausgabe | Tests |
|---|---|---|---|---|
| `zielrechner.py` | Zielrechner | `rate_berechnen` (aufgerundet + Gegenprobe), `monate_bei_rate`, `zinseszins`, `sparplan_endwert`, `kosten_des_wartens`, `varianten` | Varianten-Tabelle (6/12/24/36 Monate), Sparplan-Hochrechnung | ✔ 17 Tests in `tests/test_modus_zielrechner.py` |

| `belegordnung.py` | Belegordnung | `passt` (Betrag ± 1 Cent, Datum ± 3 Tage), `abgleichen` (beste Paarung, jeder Eintrag einmal), `kuendigungsfrist`, `abo_liste`, `monatssumme` | Liste fehlender Belege, Belege ohne Zahlung, Abo-Liste mit Frist + Jahreslast | ✔ 19 Tests in `tests/test_modus_belegordnung.py` |

Regeln im Kern: jede Rate wird **aufgerundet** und mit Gegenprobe (Rate × Monate ≥ Fehlbetrag)
ausgegeben; Zinssätze gelten ausdrücklich als **Annahme** des Nutzers, keine Prognose; keine
Anlageempfehlung. Beim Belegabgleich gilt: Betrag ± 1 Cent UND Datum ± 3 Tage, jeder Eintrag höchstens
einmal, bei mehreren Möglichkeiten gewinnt der kleinste Datumsabstand. Jahreslast rechnet in Decimal
(kein Float). `packaging/ki.spec` um `assistant.modi.zielrechner` und `assistant.modi.belegordnung`
ergänzt (sonst fehlen die Modi in der .exe). Registriert in `assistant/modi/__init__.py`.

**Offen (Batch 2):** die übrigen Themen-Modi (belegordnung, postordnung, lernabfrage,
stellenbewerbung, druckteile, webpruefer, eigenton, gespraechsnotizen, wochenblick, aktenordner,
kundenpflege, ideenkanal, kanalplaner, releasefahrplan, depotblick, marktlexikon,
trainingsplan …). Muster und Gerüst stehen; je Modus bleibt die fachliche Rechenregel zu klären.
