"""Werkzeug 'abos': Abo-Ueberblick und Abo-Beratung (Kern: assistant/abos.py).

liste / bald_faellig / beraten / erkennen lesen nur. 'erkennen' liefert NUR Vorschlaege (aus installierten
Programmen - unter Windows nur lesend aus der Registry - und aus Mail-Betreffs/-Texten); eingetragen wird erst mit
'hinzufuegen', nachdem dein Mensch bestaetigt hat. Hinzufuegen/Entfernen fragen ueber die normalen Rechte nach.
Nichts wird gekuendigt, abgeschlossen oder bezahlt.
"""
from __future__ import annotations

from ..permissions import Risk
from .base import Tool, ToolContext


def _root(ctx: ToolContext):
    extra = ctx.extra or {}
    return (extra.get("app_root") or getattr(extra.get("config"), "project_root", None)
            or getattr(ctx.permissions, "app_root", None))


def _mail_betreffs(root, anzahl: int = 50) -> list[dict]:
    """Betreff + Absender der neuesten Mails aller eingerichteten Postfaecher (nur Kopfzeilen, nichts wird als
    gelesen markiert). Fehler (kein Konto, kein Netz) -> leere Liste."""
    from .. import mailclient

    aus: list[dict] = []
    try:
        konten = mailclient.konten_laden(root)
    except Exception:  # noqa: BLE001
        return []
    for konto in konten[:5]:
        try:
            for m in mailclient.nachrichten(konto, "INBOX", anzahl):
                if not m.get("werbung"):
                    aus.append({"betreff": m.get("betreff", ""), "von": m.get("von", "")})
        except Exception:  # noqa: BLE001 - Netz/IMAP: dann eben ohne dieses Postfach
            continue
    return aus


class AbosTool(Tool):
    name = "abos"
    # 'erkennen' bringt Programmnamen und Mail-Betreffs (Fremdinhalt) in den Kontext.
    liefert_fremdinhalt = True
    description = (
        "Abo-\u00dcberblick und Abo-Beratung. aktion: 'liste' (alle eingetragenen Abos + Summe pro Monat/Jahr), "
        "'hinzufuegen' (name, optional anbieter, preis, waehrung, intervall monat|jahr|woche, beginn, "
        "naechste_verlaengerung, kuendigungsfrist_tage, notiz; gleicher Name = aktualisieren), 'entfernen' (name), "
        "'erkennen' (Abos VORSCHLAGEN aus installierten Programmen und Mails; quelle programme|mails|alle, optional "
        "texte = Mail-Texte; nur Vorschl\u00e4ge - erst nach Ja deines Menschen mit 'hinzufuegen' eintragen), "
        "'bald_faellig' (Verl\u00e4ngerungen/K\u00fcndigungsfristen in den n\u00e4chsten 'tage' Tagen, Standard 14), "
        "'beraten' (vor einem Abschluss: name/anbieter, preis, intervall, mindestlaufzeit_monate, kategorie -> "
        "Checkliste DE/EU: Widerruf, K\u00fcndigungsbutton, monatlich k\u00fcndbar, Probe-Abo-Falle, Kosten, Vor-/Nachteile, "
        "g\u00fcnstigere Alternativen). Nichts wird gek\u00fcndigt oder bezahlt; ohne Gew\u00e4hr, keine Rechtsberatung."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string",
                       "enum": ["liste", "hinzufuegen", "entfernen", "erkennen", "bald_faellig", "beraten"]},
            "name": {"type": "string", "description": "Name des Abos (z.B. 'Netflix')."},
            "anbieter": {"type": "string"},
            "preis": {"type": "number", "description": "Preis pro Intervall, z.B. 12.99."},
            "waehrung": {"type": "string", "description": "Standard EUR."},
            "intervall": {"type": "string", "enum": ["monat", "jahr", "woche"]},
            "beginn": {"type": "string", "description": "Datum, z.B. 2026-01-15 oder 15.01.2026."},
            "naechste_verlaengerung": {"type": "string", "description": "Datum der n\u00e4chsten Verl\u00e4ngerung."},
            "kuendigungsfrist_tage": {"type": "integer"},
            "notiz": {"type": "string"},
            "quelle": {"type": "string", "enum": ["programme", "mails", "alle"],
                       "description": "Bei 'erkennen': woher (Standard alle)."},
            "texte": {"type": "array", "items": {"type": "string"},
                      "description": "Bei 'erkennen': Mail-Texte/Betreffs; leer = Betreffs aus dem Postfach holen."},
            "tage": {"type": "integer", "description": "Bei 'bald_faellig': Vorlauf in Tagen (Standard 14)."},
            "mindestlaufzeit_monate": {"type": "integer", "description": "Bei 'beraten'."},
            "kategorie": {"type": "string",
                          "description": "Bei 'beraten': musik, video, cloud, office, vpn, ki, spiele, hoerbuch ..."},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, name: str = "", anbieter: str = "", preis: float | None = None,
            waehrung: str = "EUR", intervall: str = "", beginn: str = "", naechste_verlaengerung: str = "",
            kuendigungsfrist_tage: int = 0, notiz: str = "", quelle: str = "alle", texte: list | None = None,
            tage: int = 14, mindestlaufzeit_monate: int = 0, kategorie: str = "") -> str:
        from .. import abos as A

        if aktion == "beraten":
            wer = name or anbieter
            if not wer:
                return "F\u00fcr welches Abo soll ich beraten? Gib name/anbieter (und am besten preis + intervall) an."
            return A.beraten(wer, preis, intervall or "monat", mindestlaufzeit_monate, kategorie,
                             waehrung=waehrung or "EUR")["text"]

        root = _root(ctx)
        if root is None:
            return "Die Abo-Liste ist hier gerade nicht verf\u00fcgbar (kein Datenordner)."

        if aktion == "liste":
            abos = A.liste(root)
            if not abos:
                return ("Noch keine Abos eingetragen. Mit aktion='erkennen' schlage ich welche vor, mit 'hinzufuegen' "
                        "tr\u00e4gst du eins ein.")
            zeilen = [f"Deine Abos ({len(abos)}):"] + [f"- {A.abo_zeile(a)}" for a in abos]
            su = A.summen(abos)
            for w, z in su["je_waehrung"].items():
                zeilen.append(f"Summe: {A.geld(z['monat'], w)} pro Monat = {A.geld(z['jahr'], w)} im Jahr "
                              f"({z['anzahl']} Abo(s) mit Preis).")
            if su["ohne_preis"]:
                zeilen.append(f"{su['ohne_preis']} Abo(s) ohne Preis sind nicht mitgerechnet.")
            return "\n".join(zeilen)

        if aktion == "hinzufuegen":
            if not (name or "").strip():
                return "Wie hei\u00dft das Abo? (name fehlt)"
            beschreibung = f"Abo \u201e{name.strip()}\u201c in die Abo-Liste eintragen/aktualisieren"
            if preis is not None:
                beschreibung += f" ({A.geld(A.preis_lesen(preis), waehrung or 'EUR')}/{intervall or 'monat'})"
            if ctx.permissions is not None:
                ctx.permissions.require(Risk.MODERATE, beschreibung)
            r = A.hinzufuegen(root, name, anbieter=anbieter, preis=preis, waehrung=waehrung or "EUR",
                              intervall=intervall or None, beginn=beginn,
                              naechste_verlaengerung=naechste_verlaengerung,
                              kuendigungsfrist_tage=kuendigungsfrist_tage, quelle="manuell", notiz=notiz)
            if not r.get("ok"):
                return r.get("error", "Ging nicht.")
            return ("Eingetragen: " if r["neu"] else "Aktualisiert: ") + A.abo_zeile(r["abo"])

        if aktion == "entfernen":
            if not (name or "").strip():
                return "Welches Abo soll raus? (name fehlt)"
            if A.finden(root, name) is None:
                return f"\u201e{name}\u201c steht nicht in der Abo-Liste."
            if ctx.permissions is not None:
                ctx.permissions.require(Risk.MODERATE, f"Abo \u201e{name.strip()}\u201c aus der Abo-Liste entfernen "
                                                       "(nur aus Novas Liste - gek\u00fcndigt wird nichts)",
                                        zerstoerend=True)
            return (f"\u201e{name}\u201c aus der Liste entfernt. (Gek\u00fcndigt ist es damit nicht \u2013 das geht nur "
                    "beim Anbieter.)" if A.entfernen(root, name) else f"\u201e{name}\u201c war nicht in der Liste.")

        if aktion == "bald_faellig":
            eintraege = A.bald_faellig(root, tage=max(0, min(int(tage or 14), 366)))
            if not eintraege:
                return f"In den n\u00e4chsten {int(tage or 14)} Tagen verl\u00e4ngert sich nichts und keine Frist l\u00e4uft ab."
            return "Bald f\u00e4llig:\n" + "\n".join(f"- {e['hinweis']}" for e in eintraege)

        if aktion == "erkennen":
            q = (quelle or "alle").lower()
            programme = A.installierte_programme() if q in ("programme", "alle") else []
            mails: list = []
            if q in ("mails", "alle"):
                mails = [str(t) for t in (texte or []) if str(t or "").strip()] or _mail_betreffs(root)
            vorschlaege = A.erkennen(root, programme=programme, mails=mails)
            neu = [v for v in vorschlaege if not v["schon_eingetragen"]]
            if not vorschlaege:
                return ("Ich habe keine Abos erkannt. Du kannst mir Rechnungs- oder Abo-Mails als 'texte' geben oder "
                        "Abos mit 'hinzufuegen' selbst eintragen.")
            zeilen = ["Abo-VORSCHL\u00c4GE (nur Vermutungen \u2013 frag deinen Menschen, welche stimmen, und trag sie "
                      "erst dann mit 'hinzufuegen' ein):"]
            for v in neu:
                teile = [v["name"]]
                if v.get("preis") is not None:
                    teile.append(f"{A.geld(v['preis'], v.get('waehrung') or 'EUR')}"
                                 + (f"/{v['intervall']}" if v.get("intervall") else ""))
                if v.get("naechste_verlaengerung"):
                    teile.append(f"n\u00e4chste Verl\u00e4ngerung {v['naechste_verlaengerung']}")
                if v.get("kuendigungsfrist_tage"):
                    teile.append(f"K\u00fcndigungsfrist {v['kuendigungsfrist_tage']} Tage")
                teile.append(f"Quelle: {v['quelle']}, Sicherheit: {v['sicherheit']}")
                zeilen.append("- " + " | ".join(teile))
                for h in v.get("hinweise", [])[:2]:
                    zeilen.append(f"    {h}")
            schon = [v["name"] for v in vorschlaege if v["schon_eingetragen"]]
            if schon:
                zeilen.append("Schon in der Liste: " + ", ".join(schon))
            return "\n".join(zeilen)

        return "Unbekannte Aktion (liste, hinzufuegen, entfernen, erkennen, bald_faellig, beraten)."


def register(registry) -> None:
    registry.register(AbosTool())
