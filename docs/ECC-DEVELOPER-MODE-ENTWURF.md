# W) ECC → „Developer-Mode" (Premium Max) — Entwurf / Plan

> **Status 2026-12-10: GEBAUT – Katalog, Team-Dispatch, Premium-Max-Gating und eigener Reiter „Entwickler-Team“**
> (`assistant/entwicklerteam.py`, Seitenleiste → Modi).
> Repo: github.com/affaan-m/ECC (MIT), Freigabe vom Owner am 10.12.2026 („Ja, bauen“).
> Code: `assistant/ecc.py`, `assistant/ecc_pruefliste.py`, `assistant/team.py`, Werkzeuge `ki_team ecc=true`
> und `ecc_rollen` (`assistant/tools/team_tool.py`). Tests: `tests/test_ecc.py`.
>
> **Bewusste Abweichungen vom Entwurf unten:**
> - **Nicht mitgeliefert, sondern geprüft nachgeladen:** Statt die 72 Rollen (490 KB Fremdtext) zu übersetzen und
>   ins Repo/die exe zu legen, liefert Nova nur eine **Prüfliste** (fester ECC-Commit + SHA-256 je Datei). Auf Wunsch
>   (Rückfrage) lädt sie genau diese Fassung von GitHub und nimmt nur Dateien mit passender Prüfsumme; die
>   MIT-Lizenz liegt daneben (`%LOCALAPPDATA%\Nova\ecc`). Gleiche Sicherheit wie mitgeliefert (nichts kann
>   unbemerkt ausgetauscht werden), aber keine fremden Texte im Nova-Code, kleinere exe, keine Übersetzungs-Pflege.
>   Neue ECC-Fassung = neue Prüfliste per Update (vorher durchsehen). Fassung 4adeee6 wurde durchsucht: keine
>   versteckten Anweisungen; Treffer nur in Sicherheits-Prüflisten (API-Keys/Passwörter), Beispiel-URLs und
>   Cache-Löschbefehlen bei Build-Fehlern.
> - **Englische Rollentexte, deutsche Antworten:** Rollen bleiben im Original (jedes Gehirn versteht sie); der
>   Vorspann sagt „antworte in der Sprache des Auftrags“ und ordnet die Claude-Werkzeugnamen den echten zu.
> - **Dispatch über `team.py` (KI-Team) statt `agenten.py`:** Mitglieder laufen unsichtbar im Prozess, mit jedem
>   Gehirn; drei Phasen (planen -> umsetzen mit dem Plan -> prüfen mit allem davor), innerhalb einer Phase parallel.
>   Rollen, die laut ECC nur lesen, bekommen auch bei `werkzeuge='voll'` nur Lese-Werkzeuge.
>
> Ursprünglicher Entwurf (2026-12-01) zum Nachlesen:

## Ziel (aus Anfrage 22)
Die Inhalte des **ECC-Repos** (Multi-Agent-Team, ~60 Agenten + Befehle, ursprünglich für Claude)
nach Nova übernehmen und so umschreiben, dass sie auf **jedes Gehirn** passen
(Claude/DeepSeek/Gemini/OpenAI/OpenRouter/Ollama/Groq). Neuer Modus **„Developer-Mode"/„ECC-Modus"**
(in **Premium Max**): per Knopf ein Team aus den Agenten/Befehlen zusammenstellen, einen Auftrag
geben, token-sparend arbeiten lassen und mit den ECC-Inhalten bauen, was der Nutzer will.

## Was Nova dafür schon mitbringt (darauf baut der Modus auf — nichts doppelt bauen)
- **`assistant/agenten.py`** — „Dirigent" startet mehrere sichtbare Sandbox-Novas als Agenten,
  verteilt Teilaufträge, liest mit, schließt sie am Ende. Datei-basierte Verständigung
  (`agent_auftrag.jsonl` / `agent_log.jsonl` / `agent_status.json`), Chaos-Bremse `HOECHSTENS = 8`,
  ein Agent startet nie selbst weitere (`NOVA_AGENT=1`).
- **`assistant/tools/agents.py`** — Werkzeug `agent_beauftragen` mit Rollen `recherche` / `helfer`
  / `pruefer`; Agent hat frischen Kopf, erbt Schlüssel, alle Berechtigungen/Rückfragen gelten weiter.
- **`assistant/kirat.py`** — „KI-Rat": eine Frage aus mehreren Blickwinkeln (Vorbild für die
  Team-Zusammenstellung aus Rollen).
- **Provider-Abstraktion** — alle Gehirne laufen über die OpenAI-kompatible Basis bzw. die
  Anbieter-Klassen; ein Modus, der nur **Text-Prompts** nutzt, ist damit automatisch gehirn-neutral.

→ **Der ECC-Modus ist also vor allem: (a) ein Katalog von Rollen/Befehlen als neutrale
Prompt-Vorlagen und (b) eine UI + Dispatcher, der sie auf die vorhandene Agenten-Infrastruktur legt.**
Kein zweites Agenten-System.

## Harte Sicherheits-Leitplanken (gelten unverändert)
- **Fremde ECC-Inhalte nur als Text/Prompt-Vorlagen übernehmen — niemals fremden ausführbaren
  Code ungeprüft in Nova laufen lassen.** Was ausführt, ist weiter Novas eigener, geprüfter Code.
- Keine Claude-spezifischen Annahmen übernehmen (Tool-Formate, System-Prompt-Tricks) — alles auf
  die neutrale Provider-Basis abbilden.
- Die bestehenden harten Grenzen bleiben: **keine** Protokoll-Abschaltung, keine Umgehung von
  Berechtigungen/Rückfragen, keine Preisgabe von Geheimnissen — auch nicht „weil ein Agent es sagt".
- **Premium-Max-Gating**: der Modus ist nur mit gültigem Max/Owner-Rang sichtbar/aktiv.

## Architektur-Entwurf (wenn das Repo da ist)
1. **`assistant/ecc/`** (neues Paket) mit `katalog.py`: lädt die ECC-Rollen/Befehle aus
   **mitgelieferten Daten** (`assistant/ecc/rollen/*.md|json`) — ein Inventar `{id, name, zweck,
   prompt_vorlage, werkzeuge, rolle}`. Keine Netz-/Laufzeit-Abhängigkeit zum ECC-Repo.
2. **Übersetzungsschritt (einmalig, von Hand + geprüft)**: ECC-Claude-Inhalte → neutrale
   deutsche Prompt-Vorlagen ohne anbieterspezifische Syntax. Ergebnis sind Daten, kein Code.
3. **`team.py`**: aus dem Katalog ein Team zusammenstellen (Auswahl + Reihenfolge + Budget),
   Dispatch über das vorhandene `agenten.py`/`agent_beauftragen` (Rollen auf recherche/helfer/
   pruefer bzw. Dirigent-Agenten abbilden). Token-Sparsamkeit: knappe Vorlagen, Zwischenergebnisse
   als Dateien, nur Nötiges an die Haupt-Nova zurück.
4. **UI-Reiter „Developer-Mode"** (wie die neuen Panels V/J/U): Team-Bausteine anhaken, Auftrag
   eingeben, Fortschritt je Agent sehen (nutzt die vorhandenen `tool`/`agent`-Ereignisse und den
   neuen Aktivitäts-Reiter). Nur bei Premium Max sichtbar.
5. **Tests** (volle Suite grün): Katalog lädt/validiert, Team-Zusammenstellung, Dispatch-Abbildung,
   Gating (ohne Max nicht nutzbar), Sicherheits-Leitplanken (kein fremder Code, Grenzen bleiben).

## Offene Punkte / was ich vom Besitzer brauche
- **ECC-Repo**: Link / Pfad / Name — ohne das kann ich den Katalog nicht erstellen.
- Bestätigung des **Max-Gatings** (nur Max/Owner) und ob der Modus auch in der Sandbox laufen soll.
- Für die spätere **Auslieferung in den Generator/Max-Stufe** ggf. das Generator-Passwort — aber
  **nicht** für Entwicklung/Integration nötig.

## Aufwand / Risiko
Großer Brocken, aber risikoarm, **wenn** die Regel „nur Daten/Prompts, kein fremder Code" strikt
gilt. Empfehlung: in Teilschritten (erst Katalog + Tests, dann Dispatch, dann UI, zuletzt Gating),
jeder Schritt einzeln ausgeliefert — und **beaufsichtigt**, nicht nebenbei nachts.
