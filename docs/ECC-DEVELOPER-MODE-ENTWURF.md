# W) ECC → „Developer-Mode" (Premium Max) — Entwurf / Plan

> **Status: NUR ENTWURF. Nichts gebaut, kein Code geschrieben.** Dieser Plan wartet auf zwei
> Dinge vom Besitzer: (1) **wo das ECC-Repo liegt** (Link / Pfad / Name) und (2) die Freigabe,
> es anzugehen. Erstellt in der autonomen Nacht 2026-12-01, damit W startklar ist, sobald du da bist.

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
