"""Einstellungen-Panel: eine kuratierte, SICHERE Auswahl der nuetzlichsten Einstellungen zum Ansehen
und Umschalten direkt in der App.

- Schreiben geht ueber config.save_setting (behaelt Kommentare, schreibt nach config/settings.toml).
- Nur Einstellungen aus diesem Schema sind erreichbar (keine beliebigen/internen Felder).
- Gefaehrliche Schalter (Vollzugriff / Safe Mode) sind BEWUSST nicht hier - die haben ihre eigene,
  gewarnte Stelle in der Oberflaeche.
Der Abschnitt (section) ist zugleich der TOML-Abschnitt UND das Config-Attribut (z.B. [voice] <-> config.voice).
"""
from __future__ import annotations

from . import sprachen

# (section, key, label, typ, optionen)
SCHEMA = [
    ("oberflaeche", "sprache", "Sprache der App (Standard: wie Windows; neu laden f\u00fcr volle Wirkung)",
     "choice", sprachen.wahl_optionen_mit_auto),
    ("voice", "sofort_senden", "Gesprochenes sofort senden (nach F2)", "bool", None),
    ("voice", "f2_aufnahme", "Sprechtaste F2 aktiv", "bool", None),
    ("voice", "live_mitschrift", "Live-Mitschrift im Sprachmodus", "bool", None),
    ("voice", "live_genau", "Live-Mitschrift genauer (etwas langsamer)", "bool", None),
    ("voice", "unterbrechen", "Dazwischenreden stoppt Nova", "bool", None),
    # Sprach-Einstellungen mit lesbaren Auswahl-Namen (Wert bleibt der technische Name in settings.toml)
    ("voice", "erkennung", "Spracherkennung", "choice", [
        {"wert": "auto", "label": "Automatisch (Whisper mit Grafikkarte, sonst Google)"},
        {"wert": "whisper", "label": "Whisper (offline, auf deinem PC)"},
        {"wert": "google", "label": "Google (online)"}]),
    ("voice", "whisper_modell", "Genauigkeit der Transkription", "choice", [
        {"wert": "auto", "label": "Automatisch (Beste mit Grafikkarte)"},
        {"wert": "tiny", "label": "Sehr schnell (tiny)"},
        {"wert": "base", "label": "Schnell (base)"},
        {"wert": "small", "label": "Mittel (small)"},
        {"wert": "medium", "label": "Genau (medium)"},
        {"wert": "large-v3-turbo", "label": "Beste (large-v3-turbo, ideal mit Grafikkarte)"},
        {"wert": "large-v3", "label": "Maximal (large-v3, langsam)"}]),
    ("voice", "whisper_geraet", "Transkription rechnet auf", "choice", [
        {"wert": "auto", "label": "Automatisch (Grafikkarte, wenn m\u00f6glich)"},
        {"wert": "cpu", "label": "Nur Prozessor"}]),
    ("voice", "stimme_motor", "Novas eigene Stimme rechnet mit", "choice", [
        {"wert": "eigen", "label": "Novas eigener Engine (empfohlen, ohne Zusatzprogramm)"},
        {"wert": "piper", "label": "Piper-Zusatzprogramm (l\u00e4dt ~77 MB nach)"}]),
    ("voice", "sprache", "Sprache (Code, z.B. de)", "text", None),
    ("conversation", "compact_after_messages", "Verlauf zusammenfassen nach N Nachrichten", "int", None),
    ("conversation", "kraftstufe", "Kraftstufe (nur Denk-Tiefe & Antwortl\u00e4nge, nicht die Werkzeugzahl)", "choice", ["sparflamme", "normal", "volle_kraft", "extrem"]),
    ("conversation", "parallel_arbeiten", "Mehrere Sachen parallel (Neben-Novas im eigenen Fenster \u201eNova-Team\u201c)", "choice", ["fragen", "immer", "aus"]),
    ("conversation", "offline_gehirn", "Ohne Internet mit dem lokalen Gehirn weiterarbeiten (Ollama/Strata)", "choice", ["auto", "aus"]),
    ("conversation", "extrem_beim_coden", "Beim Programmieren extrem tief denken (h\u00f6chste Denkstufe, plant und pr\u00fcft sich selbst \u2013 dauert l\u00e4nger)", "bool", None),
    ("conversation", "folgefehler", "Folgefehler-Kontrolle (nach einer Reparatur auch nach Folgefehlern schauen)", "choice", ["auto", "immer", "fragen", "aus"]),
    ("conversation", "sackgasse", "Sackgassen-Erkennung (stupst an, wenn sich derselbe Aufruf im Kreis dreht)", "bool", None),
    ("memory", "aktiv", "Langzeit-Ged\u00e4chtnis (Nova merkt sich Fakten \u00fcber Gespr\u00e4che hinweg)", "bool", None),
    ("conversation", "auftragsliste", "Auftragsliste (Nova merkt sich Auftr\u00e4ge dauerhaft mit Strichliste)", "bool", None),
    ("conversation", "auftraege_erinnern_alle", "Offene Auftr\u00e4ge ins Ged\u00e4chtnis rufen alle N Nachrichten "
     "(0 = nie; im AFK-Modus immer)", "int", None),
    ("conversation", "zwischenstaende", "Zwischenst\u00e4nde bei gr\u00f6\u00dferen Auftr\u00e4gen", "choice", [
        {"wert": "aus", "label": "Aus"}, {"wert": "chat", "label": "Im Chat"},
        {"wert": "telegram", "label": "Per Telegram"}, {"wert": "beides", "label": "Chat und Telegram"}]),
    ("conversation", "zwischenstand_minuten", "Zwischenstand h\u00f6chstens alle N Minuten", "int", None),
    ("conversation", "werkzeug_grenze", "Werkzeug-Schritte pro Nachricht (0 = unbegrenzt; gilt auch im AFK-Modus)",
     "int", None),
    ("permissions", "ausgaben_schwaerzen", "Schl\u00fcssel und Passw\u00f6rter in Befehls-Ausgaben schw\u00e4rzen, bevor "
     "die KI sie sieht", "bool", None),
    ("permissions", "folgen_warnen", "Vor riskanten System-Eingriffen warnen und vor Neustarts pr\u00fcfen "
     "(Folgenabsch\u00e4tzung, auch bei Rechte \u201ealles\u201c)", "bool", None),
    ("familie", "an", "Familien-Verbindung (Novas von Familie und Freunden per Einladungscode verbinden, auch "
     "\u00fcbers Internet \u2013 Fenster \u201eNova-Netz & Familie\u201c)", "bool", None),
    ("conversation", "automatisch_weiter", "Am Schritt-Limit automatisch weiter (0 = immer fragen)", "int", None),
    ("conversation", "diskret", "Diskret arbeiten (Aufgaben m\u00f6glichst ohne deine Maus/Tastatur; zusehen auf "
     "Wunsch im Live-Fenster)", "bool", None),
    ("conversation", "hintergrund_modus", "Hintergrund-Modus (echte Maus/Tastatur nicht \u00fcbernehmen \u2013 Apps werden still im Hintergrund bedient)", "bool", None),
    ("conversation", "stufe", "Erfahrungsstufe (wie Nova erkl\u00e4rt und wie viel die App zeigt \u2013 nie Rechte)", "choice", ["auto", "anfaenger", "fortgeschritten", "experte"]),
    ("conversation", "erklaer_modus", "Erkl\u00e4r-Modus (erkl\u00e4rt jeden Schritt in einfachen Worten)", "bool", None),
    ("conversation", "still_modus", "Stillarbeits-Modus (ohne Zwischenfragen, R\u00fcckfragen geb\u00fcndelt am Ende)", "bool", None),
    ("conversation", "geld_doppelblick", "Geld-Doppelblick (Betr\u00e4ge/Rechnungen zweimal gegenrechnen)", "bool", None),
    ("conversation", "widerspruch_melden", "Widerspruchs-W\u00e4chter (meldet Widerspr\u00fcche zum Gespeicherten)", "bool", None),
    ("conversation", "selbstpruefung", "Selbstpr\u00fcfung (nur bei gr\u00f6\u00dferen Aufgaben: Ergebnis ein zweites Mal gegen die Aufgabe pr\u00fcfen)", "bool", None),
    ("conversation", "auftrags_mappe", "Auftrags-Mappe (nur bei gro\u00dfen Auftr\u00e4gen: Ordner mit Aufgabe/Stand/Ergebnis)", "bool", None),
    ("conversation", "fallback_kette", "Fallback-Kette bei Limit (Gehirne der Reihe nach, z.B. \u201edeepseek ollama\u201c)", "text", None),
    ("sparsam", "stufe", "Sparmodus (spart Geld, ohne die Arbeit zu verschlechtern)", "choice", [
        {"wert": "aus", "label": "Aus"},
        {"wert": "sanft", "label": "Sanft (knappe Antworten, lange Ausgaben gek\u00fcrzt)"},
        {"wert": "ausgewogen", "label": "Ausgewogen (empfohlen: alte Zwischenschritte verdichten, wenn es spart)"},
        {"wert": "stark", "label": "Stark (fr\u00fcher verdichten, die letzten 4 Schritte bleiben ganz)"}]),
    ("telefon", "aktiv", "Nova-Telefon: eigener SIM-Stick (sucht ihn von selbst)", "bool", None),
    ("telefon", "annehmen", "Telefon: eingehende Anrufe annehmen", "choice", [
        {"wert": "besitzer", "label": "Nur meine Nummern (alle anderen: Anrufbeantworter)"},
        {"wert": "alle", "label": "Alle (Nova spricht mit jedem - nur mit lesenden Werkzeugen)"},
        {"wert": "aus", "label": "Gar nicht annehmen"}]),
    ("telefon", "besitzer_nummern", "Telefon: meine eigenen Nummern (mit Komma getrennt)", "text", None),
    ("telefon", "anrufbeantworter", "Telefon: Anrufbeantworter f\u00fcr fremde Anrufer", "bool", None),
    ("telefon", "fremde", "Telefon: fremde Anrufer (nicht meine Nummern)", "choice", [
        {"wert": "anrufbeantworter", "label": "Anrufbeantworter (Nachricht aufnehmen)"},
        {"wert": "sekretaerin", "label": "Sekret\u00e4rin (fragt nach Name und Anliegen, wimmelt Werbung ab, notiert alles)"},
        {"wert": "ablehnen", "label": "Nicht annehmen"}]),
    ("telefon", "ausland_erlaubt", "Telefon: Nova darf ins Ausland w\u00e4hlen", "bool", None),
    ("telefon", "max_minuten", "Telefon: h\u00f6chstens so viele Minuten pro Anruf", "int", None),
    ("gehirnwahl", "aktiv", "Gehirn-Autopilot: passende Denk-Tiefe und passendes Gehirn je Aufgabe, "
     "Ausweich-Gehirn bei Fehlern", "bool", None),
    ("gehirnwahl", "gruendlich", "Gr\u00fcndlich: ein anderes Gehirn pr\u00fcft Novas Arbeit", "choice", [
        {"wert": "aus", "label": "Aus (schnellste Antworten)"},
        {"wert": "code", "label": "Bei Programmier-Aufgaben"},
        {"wert": "immer", "label": "Bei jeder Aufgabe mit Arbeit (kostet einen Zusatz-Aufruf)"}]),
    ("gehirnwahl", "schlanke_werkzeuge", "Schlanke Werkzeugliste: seltene Werkzeuge nur als Katalog (k\u00fcrzere "
     "Anfragen; wirkt ab dem n\u00e4chsten Start)", "bool", None),
    ("conversation", "kosten_warnung_eur", "Kosten-Warnung ab \u2026 Euro pro Tag (0 = aus) \u2013 nur Warnung, kein Stopp", "float", None),
    ("strata", "profil", "Strata-Leistungs-Profil (schont den PC \u2194 volle Leistung)", "choice", ["aus", "minimal", "auto", "maximal"]),
    ("tagesbrief", "ort", "Tagesbrief: Ort f\u00fcrs Wetter (Stadt, leer = kein Wetter)", "text", None),
    ("tagesbrief", "wetter_an", "Tagesbrief: Wetter anzeigen", "bool", None),
    ("schutz", "an", "Schutzw\u00e4chter: Systemlast beobachten und Novas Arbeit bei \u00dcberlast drosseln", "bool", None),
    ("schutz", "cpu_grenze", "Schutzw\u00e4chter: \u00dcberlast ab Prozessor-Auslastung (%)", "int", None),
    ("schutz", "ram_grenze", "Schutzw\u00e4chter: \u00dcberlast ab Arbeitsspeicher-Belegung (%)", "int", None),
    ("schutz", "ueberlast_sekunden", "Schutzw\u00e4chter: so lange am Anschlag, bis gedrosselt wird (Sekunden)", "int", None),
    ("schutz", "last_abwerfen", "Schutzw\u00e4chter: bei kritischer \u00dcberlast Novas Zusatz-Programme beenden", "bool", None),
    ("schutz", "herunterfahren", "Schutzw\u00e4chter: PC herunterfahren, wenn Schaden droht (mit abbrechbarem Countdown)", "bool", None),
    ("schutz", "schaden_schwelle", "Schutzw\u00e4chter: herunterfahren ab Schadensgefahr (%)", "int", None),
    ("schutz", "temp_grenze", "Schutzw\u00e4chter: kritische Temperatur (\u00b0C, falls der PC sie meldet)", "int", None),
    ("schutz", "countdown", "Schutzw\u00e4chter: Countdown vor dem Herunterfahren (Sekunden)", "int", None),
    ("schutz", "schadware_auto", "Schutzw\u00e4chter: sicher erkannte Schadsoftware selbst stoppen (Quarant\u00e4ne, umkehrbar)", "bool", None),
    ("bildschirm_gedaechtnis", "aktiv", "Bildschirm-Ged\u00e4chtnis (privat): nur den TEXT des Vordergrundfensters lokal merken \u2013 keine Bilder, nie private Fenster/Passwort-Manager", "bool", None),
    ("bildschirm_gedaechtnis", "takt_sekunden", "Bildschirm-Ged\u00e4chtnis: dasselbe Fenster h\u00f6chstens alle \u2026 Sekunden neu lesen", "int", None),
    ("bildschirm_gedaechtnis", "aufbewahrung_tage", "Bildschirm-Ged\u00e4chtnis: so viele Tage aufbewahren", "int", None),
    ("bildschirm_gedaechtnis", "max_mb", "Bildschirm-Ged\u00e4chtnis: h\u00f6chstens so viele MB", "int", None),
    ("bildschirm_gedaechtnis", "ausnahmen", "Bildschirm-Ged\u00e4chtnis: nie aufnehmen (z.B. banking.exe, sparkasse.de \u2013 mit Komma)", "text", None),
    ("preisfinder", "aktiv", "Preisfinder (eigenes Fenster f\u00fcr Preisvergleiche mit Filtern, Produktinfos und pers\u00f6nlicher Empfehlung)", "bool", None),
    ("tresor", "auto_ausfuellen", "Passwort-Tresor: Login-Seiten im Nova-Browser selbst ausf\u00fcllen (auf Anmelden klickst du immer selbst)", "bool", None),
    ("tresor", "speichern_anbieten", "Passwort-Tresor: nach deiner Anmeldung im Nova-Browser anbieten, die Zugangsdaten zu speichern", "bool", None),
    ("spiel_begleiter", "vorlesen", "Spiel-Begleiter: Hilfe-Angebote laut vorlesen", "bool", None),
    ("spiel_begleiter", "abkuehlen_minuten", "Spiel-Begleiter: h\u00f6chstens alle \u2026 Minuten ein Angebot", "int", None),
    ("spiel_begleiter", "max_pro_stunde", "Spiel-Begleiter: h\u00f6chstens so viele Angebote pro Stunde", "int", None),
    ("spiel_begleiter", "fps", "Spiel-Begleiter: Bilder pro Sekunde (10\u201320)", "int", None),
    ("spiel_begleiter", "ausnahmen", "Spiel-Begleiter: nie ansehen (Programme/Titel, mit Komma)", "text", None),
    ("bildschirm_gedaechtnis", "texterkennung", "Bildschirm-Ged\u00e4chtnis: Texterkennung, wenn ein Fenster keinen Text liefert", "bool", None),
]


def _wert(config, section: str, key: str):
    if section == "sparsam" and key == "stufe":   # [sparsam] heisst im Programm config.economy
        from . import sparmodus
        return sparmodus.stufe_von(config)
    try:
        return getattr(getattr(config, section), key)
    except AttributeError:
        return None


def _erlaubte_werte(optionen) -> list[str]:
    """Die gueltigen Werte einer choice-Einstellung. optionen darf eine Liste aus einfachen Strings
    ODER aus {"wert", "label"}-Objekten sein (z.B. der Sprach-Picker mit nativen Namen)."""
    return [o["wert"] if isinstance(o, dict) else o for o in (_optionen(optionen) or [])]


def _optionen(optionen):
    """Optionen duerfen auch eine Funktion sein (erst beim Lesen ausgewertet, z.B. "Automatisch (Deutsch)")."""
    return optionen() if callable(optionen) else optionen


def lesen(config) -> list[dict]:
    """Aktuelle Werte aller Panel-Einstellungen (fuer die Anzeige)."""
    return [{"section": s, "key": k, "label": label, "typ": typ, "optionen": _optionen(optionen),
             "wert": _wert(config, s, k)}
            for (s, k, label, typ, optionen) in SCHEMA]


def schreiben(root, config, section: str, key: str, wert) -> dict:
    """Eine Einstellung sicher setzen - NUR aus dem Schema. Gibt {ok, wert} oder {ok:False, error}."""
    from .config import save_setting, toml_string

    # Kraftstufe: freundlich auf eine bekannte Stufe abbilden (Aliasse wie "voll" erlaubt). Sie steuert
    # NUR Denk-Tiefe/Antwortlaenge - kein Budget mehr, die Werkzeugzahl bleibt unbegrenzt.
    if section == "conversation" and key == "kraftstufe":
        from . import kraftstufe as kstufe
        stufe = kstufe.normalisiere_stufe(wert)
        try:
            save_setting(root, "conversation", "kraftstufe", toml_string(stufe))
            config.conversation.kraftstufe = stufe
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": f"Konnte nicht speichern: {exc}"}
        return {"ok": True, "wert": stufe, "label": kstufe.label(stufe)}

    # Sparmodus: Stufe + "aktiv" passend mitsetzen ([sparsam] heisst im Programm config.economy).
    if section == "sparsam" and key == "stufe":
        return sparmodus_setzen(root, config, wert)

    # Erfahrungsstufe: Aliasse wie "mittel" oder "Profi" freundlich abbilden.
    if section == "conversation" and key == "stufe":
        from . import erfahrung as _erf
        stufe = _erf.normalisiere(wert)
        try:
            save_setting(root, "conversation", "stufe", toml_string(stufe))
            config.conversation.stufe = stufe
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": f"Konnte nicht speichern: {exc}"}
        return {"ok": True, "wert": stufe, "label": _erf.label(stufe)}

    # Folgefehler-Kontrolle: freundlich auf eine bekannte Einstellung abbilden (Aliasse erlaubt).
    if section == "conversation" and key == "folgefehler":
        from . import folgefehler as _folge
        modus = _folge.normalisiere(wert)
        try:
            save_setting(root, "conversation", "folgefehler", toml_string(modus))
            config.conversation.folgefehler = modus
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": f"Konnte nicht speichern: {exc}"}
        return {"ok": True, "wert": modus, "label": _folge.label(modus)}

    passend = next((s for s in SCHEMA if s[0] == section and s[1] == key), None)
    if passend is None:
        return {"ok": False, "error": "Unbekannte Einstellung."}
    typ, optionen = passend[3], passend[4]
    if typ == "bool":
        neu = wert if isinstance(wert, bool) else str(wert).strip().lower() in ("1", "true", "wahr", "an", "ja", "on")
        toml = "true" if neu else "false"
    elif typ == "int":
        try:
            neu = max(0, min(1_000_000, int(wert)))
        except (TypeError, ValueError):
            return {"ok": False, "error": "Bitte eine ganze Zahl."}
        toml = str(neu)
    elif typ == "float":
        try:
            neu = max(0.0, round(float(str(wert).replace(",", ".")), 4))
        except (TypeError, ValueError):
            return {"ok": False, "error": "Bitte eine Zahl (z.B. 5 oder 2.50)."}
        toml = repr(neu)
    elif typ == "choice":
        neu = str(wert).strip()
        erlaubt = _erlaubte_werte(optionen)
        if erlaubt and neu not in erlaubt:
            return {"ok": False, "error": f"Erlaubt: {', '.join(erlaubt)}."}
        toml = toml_string(neu)
    else:  # text
        neu = str(wert).strip()[:200]
        toml = toml_string(neu)
    try:
        save_setting(root, section, key, toml)
        setattr(getattr(config, section), key, neu)   # sofort wirksam, ohne Neustart
        if section == "conversation" and key == "werkzeug_grenze":
            from .config import werkzeug_grenze_anwenden
            neu = werkzeug_grenze_anwenden(config)       # Chat + AFK sofort
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"Konnte nicht speichern: {exc}"}
    return {"ok": True, "wert": neu}


def sparmodus_setzen(root, config, wert) -> dict:
    """Sparmodus-Stufe setzen (aus | sanft | ausgewogen | stark, Aliasse wie "mittel" oder "0".."3")."""
    from . import sparmodus
    from .config import save_setting, toml_string

    stufe = sparmodus.normalisieren(wert)
    if not stufe:
        return {"ok": False, "error": "Erlaubt: " + ", ".join(sparmodus.STUFEN) + "."}
    try:
        if stufe != "aus":
            save_setting(root, "sparsam", "stufe", toml_string(stufe))
            config.economy.stufe = stufe
        save_setting(root, "sparsam", "aktiv", "false" if stufe == "aus" else "true")
        config.economy.aktiv = stufe != "aus"
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"Konnte nicht speichern: {exc}"}
    return {"ok": True, "wert": stufe, "label": sparmodus.LABEL[stufe]}
