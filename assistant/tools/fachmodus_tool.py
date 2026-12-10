"""Werkzeug 'fachmodus': den Rechenkern und den Speicher der tiefen Themen-Modi wirklich benutzen.

Die Fachmodi unter ``assistant/modi/`` (Fristenbuch, Kassenbuch, Rechnungsbuch, Tagesanker, ...) haben
einen exakten Rechenkern in Python und einen eigenen Speicher (``data/modi/<schluessel>.json``). Ihr
Betriebshandbuch verlangt "Python rechnet, du nicht" - ohne dieses Werkzeug konnte das Sprachmodell
den Kern aber gar nicht aufrufen und nichts im Speicher ablegen. Hier geht beides:

  uebersicht  - welche Fachmodi es gibt, welcher aktiv ist, Funktionen (mit Parametern), Listen, Stand
  rechnen     - eine Funktion des Rechenkerns mit Werten aufrufen; gespeicherte Eintraege werden
                automatisch eingesetzt, wenn ein Parameter wie eine Liste des Modus heisst
  anzeigen    - die Eintraege einer Liste zeigen
  eintragen / aendern / entfernen - Eintraege im eigenen Speicher des Modus pflegen
  einstellen  - Einstellungen des Modus (z.B. Budgets im Kassenbuch, Tagesrahmen im Tagesanker)

Sicherheit: aufrufbar sind nur oeffentliche Funktionen, die IM Modul des Modus definiert sind (reine
Rechenfunktionen, ohne Netz und ohne Dateizugriff). Datei-Ausgaben (z.B. .ics) laufen ueber das normale
Werkzeug 'datei_schreiben' - mit dessen Pfadpruefung, Rueckfrage und Journal. Entfernen fragt nach.
Andere als der aktive Modus nur mit freigeschalteten Themen-Modi (Premium), wie in der App.
"""
from __future__ import annotations

import datetime as _dt
import inspect
import json
import time
from decimal import Decimal
from typing import Any

from ..permissions import Risk
from .base import Tool, ToolContext

MAX_AUSGABE = 20_000        # so viel Text gibt ein Aufruf hoechstens zurueck
MAX_EINTRAG = 6_000         # Zeichen je Eintrag (als JSON)
MAX_EINTRAEGE = 5_000       # Eintraege je Liste

# Welche Listen und Einstellungen ein Modus im Speicher fuehrt. Ein Modus kann das selbst ueber die
# Klassenattribute ``listen`` / ``einstellungen`` angeben; sonst gilt diese Tabelle, sonst "posten".
LISTEN = {
    "fristenbuch": ("posten",),
    "kassenbuch": ("posten",),
    "rechnungsbuch": ("posten",),
    "tagesanker": ("bloecke",),
    "belegordnung": ("belege", "abos"),
    "zielrechner": ("ziele",),
}
EINSTELLUNGEN = {
    "kassenbuch": ("budgets",),
    "tagesanker": ("einstellungen",),
}
# Felder, die die Rechenkerne lesen (Hilfe fuer das Sprachmodell beim Eintragen).
FELDER = {
    "fristenbuch": "posten: titel, art (widerspruch/kuendigung/zahlung/eigene), faellig (JJJJ-MM-TT), betrag, "
                   "empfaenger, unterlagen (Liste aus {was, da: ja/nein}), erledigt (true/false)",
    "kassenbuch": "posten: datum (JJJJ-MM-TT), betrag (Ausgabe NEGATIV, Einnahme positiv), kategorie, titel, notiz; "
                  "einstellen budgets: {kategorie: Monatsbudget}",
    "rechnungsbuch": "posten: nummer, datum, faellig, betrag oder brutto, bezahlt (schon gezahlter Betrag), empfaenger",
    "tagesanker": "bloecke: was, von (HH:MM), bis (HH:MM) oder minuten, ort; einstellen einstellungen: "
                  "{tag_start, tag_ende}",
    "belegordnung": "belege: name, datum, betrag; abos: name, betrag, verlaengert_am (JJJJ-MM-TT), frist_tage, "
                    "zahlung_monate",
    "zielrechner": "ziele: name, ziel (Betrag), stand (schon gespart), monate",
}
# Listen-Parameter, die anders heissen als die Liste (rechnungsbuch speichert Rechnungen unter "posten").
LISTEN_ALIAS = {"rechnungen": "posten", "fristen": "posten"}
# Parameter, die EINEN gespeicherten Eintrag erwarten (mit 'id') - und aus welcher Liste er kommt.
EINZEL = {"rechnung": "posten", "frist": "posten", "posten_eintrag": "posten", "abo": "abos", "beleg": "belege",
          "block": "bloecke"}


def _root(ctx: ToolContext):
    return getattr(ctx.extra.get("config"), "project_root", None) or ctx.extra.get("app_root")


def _themen_frei(root) -> bool:
    """Wie in der App: Themen-Modi (premium_rollen) freigeschaltet - auch per laufender Simulation."""
    try:
        from .. import premium as PM

        if not PM.stufe(root):
            sim = PM.lizenz(root).get("sim") or {}
            if not (sim.get("stufe") and float(sim.get("bis") or 0) > time.time()):
                return False
        f = PM.features(root)
        return (f is None) or ("premium_rollen" in f)
    except Exception:  # noqa: BLE001
        return False


def _listen(modus) -> tuple:
    eigene = getattr(modus, "listen", None)
    if isinstance(eigene, (tuple, list)) and eigene:
        return tuple(str(x) for x in eigene)
    return LISTEN.get(modus.schluessel, ("posten",))


def _einstellungen(modus) -> tuple:
    eigene = getattr(modus, "einstellungen", None)
    if isinstance(eigene, (tuple, list)):
        return tuple(str(x) for x in eigene)
    return EINSTELLUNGEN.get(modus.schluessel, ())


def funktionen(modus) -> dict:
    """Alle aufrufbaren Rechenfunktionen eines Modus: oeffentlich und im Modul des Modus definiert."""
    modul = inspect.getmodule(type(modus))
    if modul is None:
        return {}
    gefunden = {}
    for name, obj in vars(modul).items():
        if name.startswith("_") or not inspect.isfunction(obj):
            continue
        if getattr(obj, "__module__", "") != modul.__name__:
            continue           # importierte Hilfsfunktionen (z.B. aus basis) nicht freigeben
        gefunden[name] = obj
    return gefunden


def _signatur(f) -> str:
    try:
        teile = []
        for p in inspect.signature(f).parameters.values():
            if p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD):
                continue
            teile.append(p.name if p.default is p.empty else f"{p.name}={p.default!r}")
        return f"({', '.join(teile)})"
    except (TypeError, ValueError):
        return "(...)"


def _klar(wert: Any) -> Any:
    """Ergebnis des Rechenkerns -> JSON-taugliche Werte (Decimal/Datum als Text)."""
    if isinstance(wert, Decimal):
        return str(wert)
    if isinstance(wert, (_dt.date, _dt.datetime, _dt.time)):
        return wert.isoformat()
    if isinstance(wert, dict):
        return {str(k): _klar(v) for k, v in wert.items()}
    if isinstance(wert, (list, tuple, set)):
        return [_klar(v) for v in wert]
    if wert is None or isinstance(wert, (str, int, float, bool)):
        return wert
    return str(wert)


# Stichtag-Parameter: manche Rechenkerne pruefen hier ``isinstance(x, date)`` - aus JSON kommt aber Text.
STICHTAG = ("heute", "tag")


def _als_datum(wert: Any) -> Any:
    """'2026-12-24' oder '24.12.2026' -> date (sonst unveraendert)."""
    if not isinstance(wert, str):
        return wert
    s = wert.strip()
    for muster in ("%Y-%m-%d", "%d.%m.%Y"):
        try:
            return _dt.datetime.strptime(s, muster).date()
        except ValueError:
            continue
    return wert


def _kuerzen(text: str) -> str:
    if len(text) <= MAX_AUSGABE:
        return text
    return text[:MAX_AUSGABE] + f"\n... (gekuerzt, insgesamt {len(text)} Zeichen)"


def _json_objekt(text: str, was: str) -> dict:
    s = str(text or "").strip()
    if not s:
        return {}
    try:
        daten = json.loads(s)
    except ValueError as exc:
        raise ValueError(f"'{was}' ist kein gueltiges JSON-Objekt: {exc}") from None
    if not isinstance(daten, dict):
        raise ValueError(f"'{was}' muss ein JSON-Objekt sein, z.B. {{\"betrag\": \"-12,50\"}}")
    return daten


class FachmodusTool(Tool):
    name = "fachmodus"
    description = (
        "Den Rechenkern und den eigenen Speicher der tiefen Themen-Modi (Fristenbuch, Kassenbuch, Rechnungsbuch, "
        "Tagesanker, Belegordnung, Zielrechner ...) benutzen - so rechnet Python exakt statt du im Kopf. "
        "aktion: 'uebersicht' (Funktionen mit Parametern, Listen, Felder, Stand - zuerst aufrufen, wenn du "
        "unsicher bist), 'rechnen' (funktion + werte als JSON-Objekt; Parameter, die wie eine Liste des Modus "
        "heissen, z.B. posten/belege/abos, werden aus dem Speicher eingesetzt; mit 'id' wird ein gespeicherter "
        "Eintrag als erster fehlender Parameter eingesetzt; mit 'speichern_als' landet eine Text-Ausgabe wie "
        ".ics/CSV als Datei), 'anzeigen' (Eintraege einer Liste), 'eintragen' (eintrag als JSON-Objekt), "
        "'aendern' (id + geaenderte Felder als JSON), 'entfernen' (id, fragt nach), 'einstellen' "
        "(schluessel z.B. budgets/einstellungen + eintrag als JSON). Ohne 'modus' gilt der aktive Themen-Modus."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string",
                       "enum": ["uebersicht", "rechnen", "anzeigen", "eintragen", "aendern", "entfernen",
                                "einstellen"]},
            "modus": {"type": "string", "description": "Schluessel des Modus, z.B. 'kassenbuch'. Leer = aktiver Modus."},
            "funktion": {"type": "string", "description": "Name der Rechenfunktion (bei 'rechnen')."},
            "werte": {"type": "string",
                      "description": "Parameter als JSON-Objekt, z.B. {\"ziel\": 3000, \"stand\": 500, \"monate\": 12}."},
            "liste": {"type": "string", "description": "Welche Liste (z.B. posten, belege, abos). Leer = die erste."},
            "eintrag": {"type": "string", "description": "Eintrag/Felder als JSON-Objekt (eintragen/aendern/einstellen)."},
            "id": {"type": "integer", "description": "Nummer eines gespeicherten Eintrags."},
            "schluessel": {"type": "string", "description": "Bei 'einstellen': welche Einstellung, z.B. budgets."},
            "speichern_als": {"type": "string",
                              "description": "Bei 'rechnen': Text-Ergebnis zusaetzlich als Datei speichern (z.B. fristen.ics)."},
        },
        "required": ["aktion"],
    }

    # ------------------------------------------------------------------ Modus finden

    def _modus(self, ctx: ToolContext, modus: str):
        from .. import modi as MODI
        from .. import rollen as R

        root = _root(ctx)
        if not root:
            raise ValueError("Kein Projektordner bekannt - Fachmodi sind hier nicht verfuegbar.")
        aktiv = R.aktive(root)
        wunsch = str(modus or "").strip().lower() or aktiv
        if not wunsch:
            tiefe = ", ".join(MODI.schluessel())
            raise ValueError("Gerade ist kein Themen-Modus aktiv. Nenne 'modus' (mit Rechenkern: "
                             f"{tiefe}) oder schalte im Reiter 'Themen-Modi' einen ein.")
        if not MODI.hat_tiefe(wunsch):
            raise ValueError(f"'{wunsch}' hat (noch) keinen Rechenkern. Mit Rechenkern: {', '.join(MODI.schluessel())}")
        if wunsch != aktiv and not _themen_frei(root):
            raise ValueError("Themen-Modi sind eine Premium-Funktion - ohne Freischaltung geht nur der gerade "
                             "aktive Modus.")
        return MODI.bauen(root, wunsch), aktiv

    @staticmethod
    def _liste_waehlen(m, liste: str) -> str:
        listen = _listen(m)
        name = str(liste or "").strip() or listen[0]
        name = name if name in listen else LISTEN_ALIAS.get(name, EINZEL.get(name, name))
        if name not in listen:
            raise ValueError(f"Unbekannte Liste '{liste}'. Dieser Modus fuehrt: {', '.join(listen)}")
        return name

    # ------------------------------------------------------------------ Ausfuehren

    def run(self, ctx: ToolContext, aktion: str, modus: str = "", funktion: str = "", werte: str = "",
            liste: str = "", eintrag: str = "", id: int | None = None, schluessel: str = "",
            speichern_als: str = "") -> str:
        aktion = str(aktion or "").strip().lower()
        try:
            m, aktiv = self._modus(ctx, modus)
            if aktion == "uebersicht":
                return self._uebersicht(m, aktiv)
            if aktion == "rechnen":
                return self._rechnen(ctx, m, funktion, werte, id, liste, speichern_als)
            if aktion == "anzeigen":
                return self._anzeigen(m, liste)
            if aktion == "eintragen":
                return self._eintragen(m, liste, eintrag)
            if aktion == "aendern":
                return self._aendern(m, liste, id, eintrag)
            if aktion == "entfernen":
                return self._entfernen(ctx, m, liste, id)
            if aktion == "einstellen":
                return self._einstellen(m, schluessel, eintrag)
            return ("Unbekannte aktion. Moeglich: uebersicht, rechnen, anzeigen, eintragen, aendern, entfernen, "
                    "einstellen.")
        except ValueError as exc:
            return f"Nicht ausgefuehrt: {exc}"

    def _uebersicht(self, m, aktiv: str) -> str:
        from .. import modi as MODI

        zeilen = [f"Fachmodus: {m.name} ({m.schluessel}) - {m.beruf}"
                  + ("  [aktiv]" if m.schluessel == aktiv else ""),
                  f"Mit Rechenkern: {', '.join(MODI.schluessel())}", "", "Rechenfunktionen (aktion 'rechnen'):"]
        zeilen += [f"- {n}{_signatur(f)}" for n, f in sorted(funktionen(m).items())]
        zeilen.append("")
        zeilen.append("Listen im Speicher: " + ", ".join(f"{n} ({len(m.liste(n))})" for n in _listen(m)))
        einst = _einstellungen(m)
        if einst:
            daten = m.laden()
            zeilen.append("Einstellungen: " + ", ".join(
                f"{k} = {json.dumps(daten.get(k) or {}, ensure_ascii=False)}" for k in einst))
        if m.schluessel in FELDER:
            zeilen.append(f"Felder: {FELDER[m.schluessel]}")
        zeilen += ["", f"Stand: {m.kurzstand()}"]
        return _kuerzen("\n".join(zeilen))

    def _rechnen(self, ctx: ToolContext, m, funktion: str, werte: str, id_: int | None, liste: str,
                 speichern_als: str) -> str:
        alle = funktionen(m)
        name = str(funktion or "").strip()
        f = alle.get(name)
        if f is None:
            raise ValueError(f"Funktion '{name}' gibt es in {m.name} nicht. Moeglich: {', '.join(sorted(alle))}")
        argumente = _json_objekt(werte, "werte")
        params = inspect.signature(f).parameters
        unbekannt = [k for k in argumente if k not in params]
        if unbekannt:
            raise ValueError(f"{name}{_signatur(f)} kennt {', '.join(unbekannt)} nicht.")
        for k in STICHTAG:
            if k in argumente:
                argumente[k] = _als_datum(argumente[k])
        daten = m.laden()
        listen = _listen(m)
        eingesetzt = []
        # Ein gespeicherter Eintrag (id): erwartet die Funktion einen ganzen Eintrag (z.B. 'rechnung', 'abo'),
        # wird er dort eingesetzt; sonst fuellen seine Felder die gleichnamigen Parameter (z.B. ziel/stand/monate).
        if id_ is not None:
            frei = [p.name for p in params.values() if p.name not in argumente]
            pflicht = next((p.name for p in params.values() if p.name not in argumente and p.default is p.empty), "")
            if liste:
                liste_name = self._liste_waehlen(m, liste)
            else:
                liste_name = EINZEL.get(pflicht) if EINZEL.get(pflicht) in listen else listen[0]
            treffer = next((e for e in m.liste(liste_name) if e.get("id") == int(id_)), None)
            if treffer is None:
                raise ValueError(f"Eintrag Nr. {id_} gibt es in der Liste '{liste_name}' nicht.")
            felder = [k for k in frei if k in treffer]
            if pflicht and (pflicht in EINZEL or not felder):
                argumente[pflicht] = treffer
                eingesetzt.append(f"{pflicht} = Eintrag Nr. {id_} aus '{liste_name}'")
            elif felder:
                for k in felder:
                    argumente[k] = treffer[k]
                eingesetzt.append(f"{', '.join(felder)} aus Eintrag Nr. {id_}")
            else:
                raise ValueError(f"{name}{_signatur(f)} hat keinen freien Parameter fuer Eintrag Nr. {id_}.")
        # Parameter, die wie eine Liste oder Einstellung des Modus heissen, kommen aus dem Speicher.
        for p in params.values():
            if p.name in argumente:
                continue
            quelle = p.name if p.name in listen else LISTEN_ALIAS.get(p.name)
            if quelle in listen:
                argumente[p.name] = m.liste(quelle)
                eingesetzt.append(f"{p.name} = {len(argumente[p.name])} gespeicherte Eintraege")
                continue
            if p.name in _einstellungen(m):
                argumente[p.name] = daten.get(p.name) or {}
                eingesetzt.append(f"{p.name} aus den Einstellungen")
                continue
            for k in _einstellungen(m):
                gesetzt = daten.get(k)
                if isinstance(gesetzt, dict) and p.name in gesetzt:
                    argumente[p.name] = gesetzt[p.name]
                    eingesetzt.append(f"{p.name} = {gesetzt[p.name]} (Einstellung)")
                    break
        try:
            ergebnis = f(**argumente)
        except TypeError as exc:
            raise ValueError(f"{name}{_signatur(f)}: {exc}") from None
        except (ArithmeticError, LookupError, AttributeError) as exc:
            raise ValueError(f"{name} konnte nicht rechnen: {exc}") from None
        if isinstance(ergebnis, str):
            text = ergebnis
        else:
            text = json.dumps(_klar(ergebnis), ensure_ascii=False, indent=1)
        kopf = f"{m.name} - {name}" + (f" (eingesetzt: {'; '.join(eingesetzt)})" if eingesetzt else "")
        antwort = f"{kopf}\n{text}"
        if speichern_als:
            antwort += "\n\n" + self._datei(ctx, speichern_als, text)
        return _kuerzen(antwort)

    @staticmethod
    def _datei(ctx: ToolContext, pfad: str, inhalt: str) -> str:
        """Ausgabe ueber das normale Datei-Werkzeug speichern (Pfadpruefung, Rueckfrage, Journal)."""
        registry = ctx.extra.get("registry")
        schreiber = registry.get("datei_schreiben") if registry is not None else None
        if schreiber is None:
            return "Datei nicht gespeichert: das Werkzeug 'datei_schreiben' ist hier nicht verfuegbar."
        try:
            return str(schreiber.run(ctx, pfad=pfad, inhalt=inhalt))
        except Exception as exc:  # noqa: BLE001 - abgelehnt/gesperrt: als Text melden
            return f"Datei nicht gespeichert: {exc}"

    def _anzeigen(self, m, liste: str) -> str:
        name = self._liste_waehlen(m, liste)
        eintraege = m.liste(name)
        if not eintraege:
            return f"{m.name}: die Liste '{name}' ist leer."
        zeilen = [f"{m.name} - {name} ({len(eintraege)} Eintraege):"]
        zeilen += [json.dumps(e, ensure_ascii=False) for e in eintraege[-200:]]
        if len(eintraege) > 200:
            zeilen.insert(1, f"(nur die letzten 200 von {len(eintraege)})")
        return _kuerzen("\n".join(zeilen))

    @staticmethod
    def _sauber(felder: dict) -> dict:
        felder = {str(k)[:60]: v for k, v in felder.items() if str(k) not in ("id", "angelegt")}
        if not felder:
            raise ValueError("leerer Eintrag - gib die Felder als JSON-Objekt in 'eintrag'.")
        if len(json.dumps(felder, ensure_ascii=False)) > MAX_EINTRAG:
            raise ValueError(f"Eintrag zu gross (hoechstens {MAX_EINTRAG} Zeichen).")
        return felder

    def _eintragen(self, m, liste: str, eintrag: str) -> str:
        name = self._liste_waehlen(m, liste)
        felder = self._sauber(_json_objekt(eintrag, "eintrag"))
        if len(m.liste(name)) >= MAX_EINTRAEGE:
            raise ValueError(f"Die Liste '{name}' ist voll ({MAX_EINTRAEGE} Eintraege) - erst Altes entfernen.")
        neu = m.eintragen(felder, name)
        return f"Eingetragen in {m.name}/{name} als Nr. {neu['id']}.\nStand: {m.kurzstand()}"

    def _aendern(self, m, liste: str, id_: int | None, eintrag: str) -> str:
        if id_ is None:
            raise ValueError("Welche Nummer? 'id' fehlt.")
        name = self._liste_waehlen(m, liste)
        felder = self._sauber(_json_objekt(eintrag, "eintrag"))
        daten = m.laden()
        eintraege = daten.get(name) if isinstance(daten.get(name), list) else []
        for e in eintraege:
            if isinstance(e, dict) and e.get("id") == int(id_):
                e.update(felder)
                e["geaendert"] = time.strftime("%Y-%m-%d %H:%M")
                if len(json.dumps(e, ensure_ascii=False)) > MAX_EINTRAG:
                    raise ValueError(f"Eintrag waere zu gross (hoechstens {MAX_EINTRAG} Zeichen).")
                m.sichern(daten)
                return f"Geaendert: {m.name}/{name} Nr. {id_} ({', '.join(felder)}).\nStand: {m.kurzstand()}"
        raise ValueError(f"Eintrag Nr. {id_} gibt es in der Liste '{name}' nicht.")

    def _entfernen(self, ctx: ToolContext, m, liste: str, id_: int | None) -> str:
        if id_ is None:
            raise ValueError("Welche Nummer? 'id' fehlt.")
        name = self._liste_waehlen(m, liste)
        treffer = next((e for e in m.liste(name) if e.get("id") == int(id_)), None)
        if treffer is None:
            raise ValueError(f"Eintrag Nr. {id_} gibt es in der Liste '{name}' nicht.")
        kurz = json.dumps(treffer, ensure_ascii=False)[:200]
        decision = ctx.permissions.check(Risk.MODERATE, f"{m.name}: Eintrag Nr. {id_} entfernen - {kurz}")
        if not decision.allowed:
            return f"Nicht entfernt: {decision.reason}"
        m.entfernen(int(id_), name)
        return f"Entfernt: {m.name}/{name} Nr. {id_}.\nStand: {m.kurzstand()}"

    def _einstellen(self, m, schluessel: str, eintrag: str) -> str:
        erlaubt = _einstellungen(m)
        k = str(schluessel or "").strip() or (erlaubt[0] if len(erlaubt) == 1 else "")
        if k not in erlaubt:
            raise ValueError(f"{m.name} hat die Einstellungen: {', '.join(erlaubt) or 'keine'}.")
        felder = _json_objekt(eintrag, "eintrag")
        if len(json.dumps(felder, ensure_ascii=False)) > MAX_EINTRAG:
            raise ValueError(f"Einstellung zu gross (hoechstens {MAX_EINTRAG} Zeichen).")
        daten = m.laden()
        alt = daten.get(k) if isinstance(daten.get(k), dict) else {}
        alt.update({str(a)[:60]: b for a, b in felder.items()})
        daten[k] = {a: b for a, b in alt.items() if b is not None and b != ""}
        m.sichern(daten)
        return (f"{m.name}: {k} = {json.dumps(daten[k], ensure_ascii=False)}\n"
                f"(leerer Wert oder null entfernt einen Punkt)\nStand: {m.kurzstand()}")


def register(registry) -> None:
    registry.register(FachmodusTool())
