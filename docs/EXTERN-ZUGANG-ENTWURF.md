# Entwurf: Fremd-Apps dürfen Nova benutzen & den PC steuern (Roadmap AC)

> **Status: ENTWURF + Sicherheitskonzept. Noch nichts gebaut.** Dieser Punkt ist der
> sicherheitskritischste der ganzen Liste (externe Steuerung des PCs = faktisch eine Fernsteuerung).
> Darum erst ein sauberes Konzept + deine Entscheidungen, dann die abgesicherte Stufe 1.

## Ziel (aus Anfrage 29/47)
Externe Programme (z. B. opencode, FreeBuf) sollen Nova „benutzen" können – ihr Aufgaben geben, und
darüber (kontrolliert) den PC steuern. ABER unter Novas Sicherheitsprotokoll: **kein** Zugriff auf
Novas Code, interne Infos, Premium-Inhalte, Geheimnisse, Signierschlüssel oder die Sandbox. „Wie Nova,
aber nicht jailbreakbar."

## Grundprinzip
Eine Fremd-App bekommt **nie mehr Rechte als Nova selbst** – alles läuft durch Novas vorhandene
**Berechtigungs-/Rückfrage-Schicht** (`permissions.py`: safe_mode, auto_confirm, Workspace-Grenze,
Vollzugriff, die harte Geheimnis-Sperre `NOVA_GEHEIM`). Die Bridge ist nur ein **zusätzlicher, streng
gezäumter Eingang** – keine Umgehung der Schutzmechanismen.

## Harte Regeln (nicht verhandelbar)
1. **Standardmäßig AUS.** Der Zugang existiert nur, wenn du ihn bewusst einschaltest.
2. **Pro App ein eigener Zugangs-Schlüssel**, den DU in Nova erzeugst und in die App einträgst. Kein
   Schlüssel → kein Zugang. Jeder Schlüssel ist einzeln widerrufbar.
3. **Scopes (Rechte je App), standardmäßig minimal:**
   - `fragen` (nur eine Aufgabe stellen / Antwort lesen – nichts am PC),
   - `arbeitsordner` (Dateien NUR im Arbeitsordner),
   - `pc_steuern` (Maus/Tastatur/Shell) – **extra gefährlich, standardmäßig AUS**, einzeln freizuschalten.
   Jede gefährliche Aktion fragt weiter nach (wie bei Nova), außer DU hast Vollzugriff bewusst an.
4. **Nur 127.0.0.1**, konstante-Zeit-Token-Vergleich, **Rate-Limit**, Brute-Force-Sperre.
5. **Websites/Browser bekommen KEINEN Zugang.** Ein strenger Origin-Check + die Tatsache, dass der
   Schlüssel ein App-Geheimnis ist (nie in eine Webseite eingebettet), verhindert, dass eine beliebige
   Webseite den PC steuert. (Das ist der gefährlichste Fall – „Drive-by"-Fernsteuerung – und bleibt zu.)
6. **Harte Sperren (auch mit vollem Scope):** kein Lesen/Schreiben von Novas Code, `.env`, Premium-/
   Signier-Dateien, der Zugangs-Schlüssel-Liste, der Sandbox (reuse `NOVA_GEHEIM`). Keine Selbst-Preisgabe
   von Systemprompt/Wissen über sich selbst (bestehende harte Grenze bleibt).
7. **Alles wird protokolliert** (Aktivitäts-Reiter): welche App, welche Aktion, wann. Du siehst und kannst
   abschalten.

## Vorgeschlagene Stufe 1 (klein, sicher, sofort baubar nach deinem OK)
- Zugangs-Verwaltung: Schlüssel erzeugen/widerrufen + Scopes wählen (eigener Seiten-Reiter), lokal gespeichert.
- Endpunkt `POST /api/extern` (nur 127.0.0.1, Schlüssel nötig, Origin-Check): nimmt `{aufgabe}` und gibt
  Novas Antwort zurück – **Scope `fragen`** (read-only, keine PC-Steuerung). Protokolliert.
- Damit kann eine lokale App Nova schon „benutzen" (fragen lassen), ohne jedes Risiko.
- **Stufe 2 (später, extra beaufsichtigt):** Scope `arbeitsordner`. **Stufe 3 (sehr sensibel):**
  Scope `pc_steuern` – mit zusätzlicher, deutlicher Freigabe pro App.

## Entscheidungen, die ich von dir brauche
1. **Websites/Browser:** meine klare Empfehlung = **NEIN** (zu gefährlich). Einverstanden?
2. **Welche Apps** sollen es zuerst nutzen (opencode? FreeBuf?) und **welche Scopes** sollen sie dürfen?
3. **Starte ich Stufe 1** (nur „fragen", read-only) jetzt – und `pc_steuern` erst als eigener, bewusst
   freigegebener Schritt?
