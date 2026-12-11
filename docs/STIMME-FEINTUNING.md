# Entscheidungspapier: eine ganz eigene Stimme für Nova (Phase 3)

Stand 11.12.2026 (zu Version 2.70). Dieses Papier ist eine Vorlage für den Owner. Gebaut wird noch nichts.

## Worum es geht

Seit 2.70 spricht Nova lokal mit einer fertigen Piper-Stimme: **Kerstin** (weiblich) oder **Thorsten** (männlich).
Abgespielt wird sie mit Novas **eigener Sprach-Engine**, also ohne Hilfsprogramm und ohne espeak oder GPL.
Beide sind frei und kommerziell nutzbar. Sie gehören aber nicht Nova allein, denn jede andere Software kann sie
ebenfalls nutzen.

Mit etwa 1–2 Stunden eigener Sprachaufnahmen lässt sich eine dieser Stimmen „umlernen“ (Feintuning). Das Ergebnis
ist eine Modelldatei von etwa 63 MB. Sie klingt wie die aufgenommene Person und läuft genauso schnell wie heute.

## 1. Wessen Stimme?

| Möglichkeit | Rechte | Kosten | Bemerkung |
|---|---|---|---|
| **A. Owner selbst** | Zustimmung liegt vor; schriftlich festhalten | 0 € plus Mikrofon | Novas Stimme ist dann öffentlich die Stimme des Owners, auch in allen verkauften Kopien |
| **B. Beauftragte Sprecher:in** (empfohlen, wenn eine Markenstimme gewünscht ist) | schriftlicher Vertrag nötig (siehe unten) | grob einige Hundert bis wenige Tausend € (Aufnahme plus Buy-out für die KI-Nutzung) | Eine professionelle Stimme gibt die beste Qualität |
| **C. Keine neue Stimme** | Kerstin/Thorsten sind schon geklärt | 0 € | Heute schon fertig |

**Tabu:** Eine echte fremde Stimme ohne Zustimmung, zum Beispiel einen Promi, Synchronsprecher oder eine Figur aus
Film und Spiel, wird nicht nachgebaut. Ebenso tabu sind Stimmklon-Modelle mit nicht-kommerzieller Lizenz, etwa
XTTS oder F5-TTS.

**Pflichtinhalte im Vertrag mit Sprecher:in (Variante B):**

- ausdrückliche Einwilligung, dass aus den Aufnahmen eine synthetische Stimme trainiert wird;
- kommerzielle Nutzung in einem verkauften Produkt, zeitlich und räumlich unbegrenzt;
- einmalige Vergütung (Buy-out);
- klare Regel zum Widerruf;
- Nennung ja oder nein;
- Ausschluss bestimmter Inhalte (z. B. Werbung für Politik).

Die Stimme ist ein personenbezogenes Datum (DSGVO). Der Vertrag sollte deshalb einmal juristisch geprüft werden.

## 2. Was gemacht werden muss

1. **Texte:** etwa 1.000–1.500 deutsche Sätze von 3–10 Sekunden. Sie decken alle Laute ab und enthalten typische
   Nova-Sätze, zum Beispiel „Moment, ich kümmere mich darum.“ Die Liste kann ich erstellen.
2. **Aufnahme:** ein leiser Raum und ein gutes USB-Mikrofon (etwa 100 €), 22.050 Hz mono WAV.
   - 1–2 Stunden fertiges Audio brauchen etwa 4–8 Stunden Aufnahmezeit, verteilt auf mehrere Tage, damit die
     Stimme frisch bleibt.
   - Danach werden die Aufnahmen geprüft: Versprecher, Rauschen, Text stimmt.
3. **Training:** Piper-Feintuning von einem fertigen Startpunkt aus. Empfohlen ist der **Thorsten-medium-Checkpoint**:
   CC0, ohne Fremd-Erbe. Der Kerstin-Checkpoint stammt von einer CC-BY-Stimme ab und bräuchte eine Namensnennung.
   Die Lizenz des Checkpoints prüfe ich vor dem Download noch einmal.
   - Vorteil der eigenen Engine: Die Lautschrift der Trainingssätze kann aus Novas **eigenen** Aussprache-Regeln
     kommen (`nova_aussprache.py`), nicht aus espeak. Dann passt die neue Stimme genau zu dem, was Nova beim
     Sprechen erzeugt. Fremdwörter und Namen klingen dadurch eher besser als bei Kerstin und Thorsten.
4. **Einbau:** Die neue Datei kommt als dritte Stimme „nova“ zu Kerstin und Thorsten. Das ist der Weg, der schon
   existiert; im Code sind dafür nur wenige Zeilen nötig.

## 3. Aufwand und Rechenzeit

| Schritt | Wer | Aufwand |
|---|---|---|
| Satzliste, Aufnahme-Hilfe, Prüfskript | Claude | etwa 1 Tag |
| Aufnehmen | Owner oder Sprecher:in | 4–8 h verteilt |
| Training auf dem Entwickler-PC (RTX 5060, 8 GB) | PC über Nacht | grob 1–3 Nächte (≈ 20–60 h GPU, ≈ 3–9 kWh Strom) |
| alternativ: gemietete Cloud-GPU (RTX 4090-Klasse) | — | grob 10–20 h, einstelliger bis niedriger zweistelliger €-Betrag |
| Abhören, Nachtrainieren, Einbau | Claude plus Owner | etwa 1 Tag |

**Zum Training braucht es neue Pakete.** Dazu gehören PyTorch mit CUDA 12.8 (die RTX 50 braucht mindestens diese
Version, Download etwa 3 GB) und Piper mit Trainingsteil. Das geht nur mit ausdrücklichem OK, und zwar in einer
eigenen, getrennten Umgebung, nicht in Novas Python.

## 4. Lizenzen auf einen Blick

- **Trainings-Werkzeug** (piper1-gpl): GPL-3. Es läuft nur bei uns zum Trainieren und wird **nicht** mit Nova
  ausgeliefert.
- **Ergebnis-Modell:** Es gehört dem, dem die Aufnahmen und der Startpunkt gehören. Mit Thorsten-Checkpoint (CC0)
  und eigenen Aufnahmen ist es Novas eigene Stimme, frei verkaufbar.
- **Wiedergabe in Nova:** derselbe Weg wie heute, also Novas eigene Sprach-Engine mit onnxruntime (MIT) und eigenen
  Aussprache-Regeln. Kein GPL-Teil wird ausgeliefert. Der Piper-Hilfsprozess (GPL) bleibt nur eine Option in den
  Einstellungen.
- **Rechtlicher Hinweis, unabhängig von der Stimme:** Die EU-KI-Verordnung (Art. 50) verlangt von Anbietern
  KI-erzeugter Audio-Ausgaben eine maschinenlesbare Kennzeichnung. Das gilt für jede Sprachausgabe von Nova, auch
  für die heutigen Stimmen. Bitte einmal prüfen lassen, ob und ab wann das für Nova gilt.

## 5. Empfehlung

- **Jetzt:** mit Kerstin oder Thorsten ausliefern (fertig, frei, schnell).
- **Wenn eine Markenstimme gewünscht ist:** Variante B mit Vertrag. Training vom Thorsten-Checkpoint auf dem eigenen
  PC über Nacht, in einer getrennten Trainingsumgebung (Pakete nur nach OK).
- **Variante A** nur, wenn der Owner bewusst mit der eigenen Stimme öffentlich in Nova sein will.

**Entscheidung des Owners:** A, B oder C? Bei B: Wer sucht die Sprecher:in, und ist das Budget für Buy-out und
Mikrofon frei?
