"""Werkzeug 'steuererklaerung': Einkommensteuer (Deutschland) vorbereiten - Kern: assistant/steuererklaerung.py.

Liest Belege (Ordner, Belegtext, Belegliste der Belegordnung), ordnet sie Kategorien/Anlagen zu, markiert
Unsicheres, merkt eigene Angaben (Arbeitstage, Entfernung, Homeoffice-Tage ...) und schreibt eine Aufstellung
je Anlage (Markdown + CSV) und eine ELSTER-Checkliste in den Arbeitsordner.

NIE: die Erklaerung abgeben oder Daten ins Netz schicken. Ohne Gewaehr, keine Steuerberatung.
"""
from __future__ import annotations

from pathlib import Path

from ..permissions import Risk
from .base import Tool, ToolContext

AKTIONEN = ("belege_einlesen", "belege", "korrigieren", "entfernen", "angaben", "aufstellung", "checkliste")


def _root(ctx: ToolContext):
    extra = ctx.extra or {}
    return (extra.get("app_root") or getattr(extra.get("config"), "project_root", None)
            or getattr(ctx.permissions, "app_root", None))


def _arbeitsordner(ctx: ToolContext) -> Path | None:
    ws = getattr(ctx.permissions, "workspace_root", None)
    return Path(ws) if ws else None


def _ocr_funktion():
    """Windows-Texterkennung fuer Fotos/Scans - nur unter Windows, sonst None (dann 'unlesbar' markiert)."""
    from .. import scanner_drucker as SD

    if not SD.verfuegbar():
        return None
    return lambda pfade: SD.texterkennung(pfade)


class SteuererklaerungTool(Tool):
    name = "steuererklaerung"
    # Belegtexte (PDFs, Fotos, Kassenbons) sind fremder Text.
    liefert_fremdinhalt = True
    description = (
        "Einkommensteuererkl\u00e4rung (Deutschland) vorbereiten - ohne Gew\u00e4hr, keine Steuerberatung; Nova gibt NIE "
        "selbst ab und schickt nichts ins Netz. aktion: 'belege_einlesen' (ordner mit PDF/TXT/Fotos - Fotos per "
        "Windows-Texterkennung; ODER text = ein Belegtext mit optional name; ODER aus_belegliste=true; ohne "
        "Angabe die Ordner 'Belege' und 'Scans' im Arbeitsordner), 'belege' (Liste mit Nummer, Kategorie, "
        "unsicher-Markierung; jahr), 'korrigieren' (id + kategorie/betrag/lohnanteil/beruflich_prozent/datum/"
        "notiz - danach gilt der Beleg als gepr\u00fcft), 'entfernen' (id), 'angaben' (jahr + arbeitstage, "
        "entfernung_km, homeoffice_tage, mit_auto, kontofuehrung_pauschale, kinder, familienstand, "
        "gesamtbetrag_einkuenfte, arbeitnehmer; ohne Werte = anzeigen), 'aufstellung' (jahr: Summen je Anlage + "
        "Markdown, CSV und ELSTER-Checkliste in den Arbeitsordner), 'checkliste' (jahr: welche ELSTER-Anlage, "
        "welche Angaben). Unsicheres wird markiert statt geraten - frag deinen Menschen und setze es mit "
        "'korrigieren'. Kategorien: wk_arbeitsmittel, wk_fahrtkosten, wk_fortbildung, wk_kontofuehrung, "
        "wk_sonstige, sa_kinderbetreuung, sa_schulgeld, sa_kirchensteuer, sa_ausbildung, spenden, vers_vorsorge, "
        "vers_altersvorsorge, agb_krankheit, agb_sonstige, hn_dienstleistung, hn_handwerker, privat, unklar."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": list(AKTIONEN)},
            "jahr": {"type": "integer", "description": "Steuerjahr, z.B. 2026 (Standard: das, das gerade dran ist)."},
            "ordner": {"type": "string", "description": "Bei 'belege_einlesen': Ordner mit Belegen."},
            "text": {"type": "string", "description": "Bei 'belege_einlesen': Text EINES Belegs (z.B. per 'sehen')."},
            "name": {"type": "string", "description": "Kurzname/H\u00e4ndler f\u00fcr den Belegtext."},
            "aus_belegliste": {"type": "boolean", "description": "Auch die Belegliste der Belegordnung einlesen."},
            "id": {"type": "integer", "description": "Belegnummer (bei korrigieren/entfernen)."},
            "kategorie": {"type": "string", "description": "Bei 'korrigieren': Kategorie-Schl\u00fcssel."},
            "betrag": {"type": "number", "description": "Bei 'korrigieren': Betrag in Euro (brutto)."},
            "lohnanteil": {"type": "number", "description": "Bei 'korrigieren': Arbeitskosten (\u00a735a) in Euro."},
            "beruflich_prozent": {"type": "number", "description": "Bei 'korrigieren': beruflicher Anteil 0-100."},
            "datum": {"type": "string", "description": "Bei 'korrigieren': Belegdatum, z.B. 14.03.2026."},
            "notiz": {"type": "string"},
            "arbeitstage": {"type": "integer", "description": "Tage mit Fahrt zur Arbeit im Jahr."},
            "entfernung_km": {"type": "number", "description": "Einfache Entfernung Wohnung - Arbeit in km."},
            "homeoffice_tage": {"type": "integer", "description": "Tage ganz/\u00fcberwiegend im Homeoffice."},
            "mit_auto": {"type": "boolean", "description": "Arbeitsweg mit eigenem Auto (kein 4.500-\u20ac-Deckel)."},
            "kontofuehrung_pauschale": {"type": "boolean", "description": "16-\u20ac-Pauschale ansetzen (Standard ja)."},
            "kinder": {"type": "integer", "description": "Anzahl Kinder (f\u00fcr Deckel und zumutbare Belastung)."},
            "familienstand": {"type": "string", "enum": ["ledig", "verheiratet"]},
            "gesamtbetrag_einkuenfte": {"type": "number",
                                        "description": "Ungef\u00e4hre Eink\u00fcnfte (f\u00fcr die zumutbare Belastung)."},
            "arbeitnehmer": {"type": "boolean", "description": "Arbeitnehmer mit Lohn (Standard ja)."},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, jahr: int = 0, ordner: str = "", text: str = "", name: str = "",
            aus_belegliste: bool = False, id: int = 0, kategorie: str = "", betrag: float | None = None,
            lohnanteil: float | None = None, beruflich_prozent: float | None = None, datum: str = "",
            notiz: str = "", arbeitstage: int | None = None, entfernung_km: float | None = None,
            homeoffice_tage: int | None = None, mit_auto: bool | None = None,
            kontofuehrung_pauschale: bool | None = None, kinder: int | None = None, familienstand: str = "",
            gesamtbetrag_einkuenfte: float | None = None, arbeitnehmer: bool | None = None) -> str:
        from .. import steuererklaerung as S

        root = _root(ctx)
        if root is None:
            return "Die Steuer-Vorbereitung ist hier gerade nicht verf\u00fcgbar (kein Datenordner)."
        jahr = int(jahr or 0) or S.standard_jahr()
        if not 2000 <= jahr <= S._heute().year + 1:
            return f"Steuerjahr {jahr}? Bitte ein Jahr zwischen 2000 und {S._heute().year + 1}."
        try:
            if aktion == "belege_einlesen":
                return self._einlesen(ctx, root, ordner, text, name, aus_belegliste)
            if aktion == "belege":
                liste = S.belege(root, jahr)
                if not liste:
                    return (f"F\u00fcr {jahr} sind noch keine Belege da. Mit 'belege_einlesen' lese ich einen Ordner, "
                            "einen Belegtext oder die Belegliste ein.")
                unsicher = sum(1 for b in liste if b.get("unsicher"))
                zeilen = [f"Belege {jahr} ({len(liste)}, davon {unsicher} unsicher):"]
                zeilen += [S.beleg_zeile(b) for b in liste[:120]]
                if len(liste) > 120:
                    zeilen.append(f"... und {len(liste) - 120} weitere (siehe CSV nach 'aufstellung').")
                return "\n".join(zeilen)
            if aktion == "korrigieren":
                if not id:
                    return "Welcher Beleg? (id fehlt - 'belege' zeigt die Nummern)"
                b = S.korrigieren(root, id, kategorie=kategorie or None, betrag=betrag, lohnanteil=lohnanteil,
                                  beruflich_prozent=beruflich_prozent, datum=datum or None, notiz=notiz or None)
                return "Gespeichert: " + S.beleg_zeile(b)
            if aktion == "entfernen":
                if not id:
                    return "Welcher Beleg? (id fehlt)"
                if ctx.permissions is not None:
                    ctx.permissions.require(Risk.MODERATE, f"Beleg #{id} aus der Steuer-Liste nehmen")
                return f"Beleg #{id} entfernt." if S.entfernen(root, id) else f"Beleg #{id} gibt es nicht."
            if aktion == "angaben":
                werte = {"arbeitstage": arbeitstage, "entfernung_km": entfernung_km, "homeoffice_tage": homeoffice_tage,
                         "mit_auto": mit_auto, "kontofuehrung_pauschale": kontofuehrung_pauschale, "kinder": kinder,
                         "familienstand": familienstand or None, "gesamtbetrag_einkuenfte": gesamtbetrag_einkuenfte,
                         "arbeitnehmer": arbeitnehmer}
                if any(v is not None for v in werte.values()):
                    a = S.angaben_setzen(root, jahr, **werte)
                    kopf = f"Angaben {jahr} gespeichert:"
                else:
                    a = S.angaben(root, jahr)
                    kopf = f"Angaben {jahr}:"
                return self._angaben_text(S, kopf, jahr, a)
            if aktion in ("aufstellung", "checkliste"):
                a = S.aufstellung(root, jahr)
                ws = _arbeitsordner(ctx)
                pfade = self._schreiben(ctx, S, a, ws) if ws is not None else None
                if aktion == "checkliste":
                    md = S.checkliste_markdown(a)
                    ort = f"\n\n(Gespeichert: {pfade['checkliste']})" if pfade else ""
                    return md + ort
                bericht = S.kurzbericht(a)
                if pfade:
                    bericht += ("\n\nIm Arbeitsordner:\n" + f"- Aufstellung: {pfade['aufstellung']}\n"
                                f"- Beleg-Liste (Excel/CSV): {pfade['csv']}\n- ELSTER-Checkliste: {pfade['checkliste']}")
                if a["unsicher"]:
                    bericht += (f"\n\n{len(a['unsicher'])} Beleg(e) sind unsicher - 'belege' zeigt sie, mit 'korrigieren' "
                                "legst du sie fest.")
                return bericht
        except S.SteuerFehler as exc:
            return str(exc)
        return "Unbekannte Aktion (" + ", ".join(AKTIONEN) + ")."

    # ------------------------------------------------------------------------------------------------
    @staticmethod
    def _angaben_text(S, kopf: str, jahr: int, a: dict) -> str:
        ep, ep_weg = S.entfernungspauschale(jahr, a.get("arbeitstage", 0), a.get("entfernung_km", 0),
                                            bool(a.get("mit_auto", True)))
        ho, ho_weg = S.homeoffice_pauschale(jahr, a.get("homeoffice_tage", 0))
        zeilen = [kopf,
                  f"- Arbeitstage: {a.get('arbeitstage', '-')}, Entfernung: {S._km(a.get('entfernung_km'))} km, eigenes "
                  f"Auto: {'ja' if a.get('mit_auto', True) else 'nein'}",
                  f"- Homeoffice-Tage: {a.get('homeoffice_tage', '-')}",
                  f"- Kinder: {a.get('kinder', 0)}, Familienstand: {a.get('familienstand', 'ledig')}, Arbeitnehmer: "
                  f"{'ja' if a.get('arbeitnehmer', True) else 'nein'}, Kontof\u00fchrungspauschale: "
                  f"{'ja' if a.get('kontofuehrung_pauschale', True) else 'nein'}"]
        if a.get("gesamtbetrag_einkuenfte"):
            zeilen.append(f"- Eink\u00fcnfte (ungef\u00e4hr): {S.geld(a['gesamtbetrag_einkuenfte'])}")
        if ep:
            zeilen.append(f"Entfernungspauschale: {S.geld(ep)} ({ep_weg})")
        if ho:
            zeilen.append(f"Homeoffice-Pauschale: {S.geld(ho)} ({ho_weg})")
        _p, hinweis = S.pauschalen(jahr)
        if hinweis:
            zeilen.append(hinweis)
        zeilen.append("Richtwerte, " + S.PRUEFEN + ".")
        return "\n".join(zeilen)

    @staticmethod
    def _schreiben(ctx: ToolContext, S, a: dict, ws: Path) -> dict | None:
        ziel = ws / f"Steuererklaerung_{a['jahr']}"
        if ctx.permissions is not None:
            ziel = ctx.permissions.resolve_path(str(ziel))
            for datei in (f"Aufstellung_{a['jahr']}.md", f"Belege_{a['jahr']}.csv",
                          f"ELSTER_Checkliste_{a['jahr']}.md"):
                entscheidung = ctx.permissions.check_path_write(ziel / datei)
                if not entscheidung.allowed:
                    raise S.SteuerFehler(f"Nicht geschrieben: {entscheidung.reason}")
            ctx.permissions.require(Risk.MODERATE, f"Steuer-Aufstellung {a['jahr']} in den Arbeitsordner schreiben "
                                                   f"(Aufstellung, Beleg-CSV, ELSTER-Checkliste): {ziel}")
        return S.dateien_schreiben(a, ziel)

    @staticmethod
    def _einlesen(ctx: ToolContext, root, ordner: str, text: str, name: str, aus_belegliste: bool) -> str:
        from .. import steuererklaerung as S

        if (text or "").strip():
            b = S.beleg_aus_text(text, beschreibung=name, quelle="text")
            gespeichert, neu = S.beleg_hinzufuegen(root, b)
            return ("Beleg eingetragen: " if neu else "Diesen Beleg gab es schon: ") + S.beleg_zeile(gespeichert)
        ordner_liste: list[Path] = []
        if ordner:
            p = ctx.permissions.resolve_path(ordner, must_exist=True) if ctx.permissions is not None else Path(ordner)
            ordner_liste.append(p)
        elif not aus_belegliste:
            ws = _arbeitsordner(ctx)
            for kandidat in ("Belege", "Scans"):
                if ws is not None and (ws / kandidat).is_dir():
                    ordner_liste.append(ws / kandidat)
            if not ordner_liste:
                return ("Wo liegen die Belege? Gib 'ordner' an - oder leg sie in den Ordner 'Belege' im Arbeitsordner "
                        "(gescannte landen in 'Scans'). Einen einzelnen Belegtext kannst du als 'text' geben.")
        gesamt = {"neu": [], "schon_da": 0, "unlesbar": [], "uebersprungen": 0, "fehler": []}
        ocr = _ocr_funktion()
        letzter = ordner_liste[-1] if ordner_liste else None
        for o in ordner_liste or [None]:
            if o is not None and ctx.permissions is not None:
                ctx.permissions.require(Risk.SAFE, f"Belege lesen: {o}")
            if o is not None and not o.is_dir():
                return f"Das ist kein Ordner: {o}"
            # Die Belegliste nur einmal (beim letzten Ordner) mitnehmen.
            r = S.belege_einlesen(root, o, ocr=ocr, aus_belegliste=aus_belegliste and o is letzter)
            for k in ("neu", "unlesbar", "fehler"):
                gesamt[k] += r[k]
            gesamt["schon_da"] += r["schon_da"]
            gesamt["uebersprungen"] += r["uebersprungen"]
        neu = gesamt["neu"]
        unsicher = sum(1 for b in neu if b.get("unsicher"))
        zeilen = [f"{len(neu)} neue(r) Beleg(e) eingelesen, davon {unsicher} unsicher markiert."]
        if gesamt["schon_da"]:
            zeilen.append(f"{gesamt['schon_da']} waren schon da (nichts doppelt).")
        if gesamt["unlesbar"]:
            zeilen.append(f"Ohne lesbaren Text: {', '.join(gesamt['unlesbar'][:10])}"
                          + (" ..." if len(gesamt["unlesbar"]) > 10 else "")
                          + (" - Windows-Texterkennung gibt es nur unter Windows." if ocr is None else ""))
        if gesamt["uebersprungen"]:
            zeilen.append(f"{gesamt['uebersprungen']} andere Datei(en) \u00fcbersprungen.")
        for f in gesamt["fehler"][:5]:
            zeilen.append(f"Problem: {f}")
        zeilen += [S.beleg_zeile(b) for b in neu[:40]]
        if len(neu) > 40:
            zeilen.append(f"... und {len(neu) - 40} weitere ('belege' zeigt alle).")
        zeilen.append("N\u00e4chster Schritt: unsichere Belege mit deinem Menschen kl\u00e4ren ('korrigieren'), "
                      "Angaben eintragen ('angaben'), dann 'aufstellung'.")
        return "\n".join(zeilen)


def register(registry) -> None:
    registry.register(SteuererklaerungTool())
