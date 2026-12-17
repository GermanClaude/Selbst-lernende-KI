"""Werkzeug 'browser': Nova bedient Webseiten selbst ueber ihren eigenen Browser (assistant/nova_browser.py).

Schnell, weil ohne Bildschirmfoto und Maus: Die Seite kommt als kurze Text-Liste (e1, e2 ...), Klicken/Tippen geht
direkt, jede Aktion antwortet mit dem neuen Stand, und mehrere Schritte passen in einen Aufruf (schritte).

Tresor (Wunschliste 2): 'ausfuellen' setzt den passenden Login aus dem Tresor direkt in die Felder (streng nach Adresse,
nur https) und zeigt das Fenster - absenden macht der Mensch. Die KI sieht dabei nie ein Passwort, hoechstens den
Platzhalter {{tresor:passwort}} / {{tresor:benutzer}} (bei 'tippen'), den Nova lokal ersetzt.
"""
from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

from .. import nova_browser as NB
from ..permissions import PermissionError_, Risk
from .base import Tool, ToolContext, ToolOutput

MAX_SCHRITTE = 25
_PLATZHALTER = re.compile(r"\{\{\s*tresor\s*[:.]\s*(passwort|benutzer)\s*\}\}", re.I)
_SEITE_NEU = {"oeffnen", "klicken", "taste", "zurueck", "tab", "lesen", "warten", "tippen", "zeigen"}

_SCHRITT_FELDER = {
    "aktion": {"type": "string", "enum": ["oeffnen", "lesen", "klicken", "tippen", "waehlen", "taste", "scrollen",
                                          "zurueck", "warten", "foto", "tabs", "tab", "zeigen", "ausfuellen",
                                          "schliessen"]},
    "url": {"type": "string", "description": "oeffnen: Adresse (z.B. amazon.de oder https://...)"},
    "ref": {"type": "string", "description": "Kennung aus dem letzten Stand, z.B. e12"},
    "text": {"type": "string", "description": "tippen: Text (ersetzt den Feldinhalt); warten: Text, auf den gewartet wird"},
    "enter": {"type": "boolean", "description": "tippen: danach Enter druecken (z.B. Suche abschicken)"},
    "wert": {"type": "string", "description": "waehlen: Eintrag der Auswahlliste"},
    "taste": {"type": "string", "description": "taste: Enter, Tab, Escape, ArrowDown, ArrowUp, PageDown, Backspace ..."},
    "richtung": {"type": "string", "enum": ["runter", "hoch", "oben", "unten"]},
    "suche": {"type": "string", "description": "lesen: nur Elemente, deren Name/Ziel das enthaelt"},
    "nr": {"type": "integer", "description": "tab: Nummer aus 'tabs'"},
    "dienst": {"type": "string", "description": "ausfuellen: welcher Tresor-Login (nur noetig, wenn mehrere passen)"},
}


def _root(ctx: ToolContext) -> Path:
    return Path(getattr(ctx.extra.get("config"), "project_root", None) or ctx.extra.get("app_root")
                or getattr(ctx.permissions, "app_root", None) or ".")


def _tresor_root(ctx: ToolContext):
    """Nur ein ausdruecklich bekannter Ordner - nie 'irgendein' Arbeitsverzeichnis."""
    return (ctx.extra.get("app_root") or getattr(ctx.extra.get("config"), "project_root", None)
            or getattr(ctx.permissions, "app_root", None) or None)


def _tresor_einstellung(ctx: ToolContext, name: str, standard: bool = True) -> bool:
    """[tresor] auto_ausfuellen / speichern_anbieten aus der Konfiguration (Standard: an)."""
    wert = getattr(getattr(ctx.extra.get("config"), "tresor", None), name, None)
    return standard if wert is None else bool(wert)


class BrowserTool(Tool):
    name = "browser"
    description = (
        "Nova-Browser: Webseiten SELBST bedienen - schnell, im Hintergrund, ohne Bildschirmfoto und Maus. Fuer ALLES auf "
        "Webseiten (suchen, Formulare, Anmelden, Shops, Buchungen, Konten, Downloads-Seiten) dieses Werkzeug nehmen, NICHT "
        "bildschirmfoto/maus_klick. Aktionen: 'oeffnen' (url) | 'lesen' (suche optional) | 'klicken' (ref) | 'tippen' (ref, "
        "text, enter) | 'waehlen' (ref, wert) | 'taste' (taste) | 'scrollen' (richtung) | 'zurueck' | 'warten' (text) | "
        "'tabs' / 'tab' (nr) | 'foto' (nur wenn das Aussehen wirklich zaehlt) | 'zeigen' (Fenster sichtbar machen, z.B. "
        "damit dein Mensch sich anmeldet oder zusieht) | 'ausfuellen' (Login-Seite: Benutzer + Passwort aus dem Tresor "
        "direkt in die Felder, dienst optional; das Fenster wird sichtbar, auf Anmelden klickt dein Mensch SELBST - du "
        "nie) | 'schliessen'. Jede Aktion antwortet sofort mit dem neuen Stand "
        "(Elemente mit Kennung e1, e2 ...) - danach NICHT extra 'lesen'. Mehrere Schritte (Felder fuellen + abschicken) "
        "in EINEM Aufruf ueber 'schritte' = viel schneller. Kennungen gelten nur fuer die aktuelle Seite. Eigenes Profil: "
        "Anmeldungen bleiben gespeichert. Passwort-/Kartenfelder bleiben geheim; Kaufen/Bestellen/Senden/Loeschen fragt "
        "vorher nach. Passwoerter kennst du nie: fuer ein einzelnes Feld geht tippen mit text '{{tresor:passwort}}' bzw. "
        "'{{tresor:benutzer}}' - Nova setzt den Wert lokal ein.")
    input_schema = {
        "type": "object",
        "properties": {
            **_SCHRITT_FELDER,
            "schritte": {
                "type": "array",
                "description": "Mehrere Aktionen nacheinander in einem Aufruf (jede wie oben, mit eigener 'aktion'). "
                               "Bricht beim ersten Fehler ab und meldet den Stand.",
                "items": {"type": "object", "properties": dict(_SCHRITT_FELDER), "required": ["aktion"],
                          "additionalProperties": False},
            },
        },
    }

    def spec(self) -> dict[str, Any]:
        s = super().spec()
        s.pop("strict", None)   # viele optionale Angaben - "strict" bleibt den Werkzeugen, die es noetiger haben
        return s

    # ------------------------------------------------------------------------------------------------------------
    def _browser(self, ctx: ToolContext):
        b = ctx.extra.get("nova_browser")
        if b is not None:
            return b
        from ..feedback import testlauf_ohne_netz

        if testlauf_ohne_netz():
            raise NB.BrowserFehler("Im Testlauf startet kein echter Browser.")
        import os

        if os.environ.get("NOVA_CLOUD") == "1":
            raise NB.BrowserFehler("Der Nova-Browser l\u00e4uft nur am PC (nicht in der Cloud-Nova).")
        return NB.browser_fuer(_root(ctx))

    def run(self, ctx: ToolContext, aktion: str = "lesen", schritte: list | None = None, **kw: Any) -> str | ToolOutput:
        try:
            b = self._browser(ctx)
        except NB.BrowserFehler as exc:
            return f"Fehler: {exc}"
        liste = [s for s in (schritte or []) if isinstance(s, dict)][:MAX_SCHRITTE] or [{"aktion": aktion, **kw}]
        protokoll: list[str] = []
        stand: dict | None = None
        bilder = []
        start = time.monotonic()
        troot = _tresor_root(ctx)
        einstellen = getattr(b, "tresor_einstellen", None)
        if callable(einstellen) and troot:
            einstellen(root=troot, fragen=ctx.extra.get("tresor_speichern_fragen"),
                       auto=_tresor_einstellung(ctx, "auto_ausfuellen"),
                       speichern=_tresor_einstellung(ctx, "speichern_anbieten"), hinweis=ctx.extra.get("tresor_hinweis"))
        fehlerfrei = True
        with b.lock:
            for i, schritt in enumerate(liste):
                letzter = i == len(liste) - 1
                try:
                    meldung, stand_neu, bild = self._schritt(ctx, b, dict(schritt), kurz_lesen=letzter)
                except NB.BrowserFehler as exc:
                    protokoll.append(f"{i + 1}. {schritt.get('aktion')}: Fehler - {exc}")
                    stand = self._stand_sicher(b) or stand
                    fehlerfrei = False
                    break
                except (PermissionError, PermissionError_) as exc:
                    protokoll.append(f"{i + 1}. {schritt.get('aktion')}: nicht erlaubt - {exc}")
                    fehlerfrei = False
                    break
                except (TimeoutError, ConnectionError, OSError) as exc:
                    protokoll.append(f"{i + 1}. {schritt.get('aktion')}: Browser-Verbindung weg ({exc}). "
                                     "Beim n\u00e4chsten Aufruf startet er neu.")
                    b.beenden()
                    stand = None
                    fehlerfrei = False
                    break
                dialoge = getattr(getattr(b, "cdp", None), "dialoge", None)
                if dialoge:
                    for d in dialoge:
                        meldung += (f" [Die Seite fragte ({d['art']}): \u201e{d['text']}\u201c - "
                                    + ("best\u00e4tigt]" if d["angenommen"] else "abgelehnt; soll das wirklich passieren, "
                                       "frag deinen Menschen]"))
                    dialoge.clear()
                gesperrt = getattr(getattr(b, "cdp", None), "gesperrt", None)
                if gesperrt:
                    meldung += (" [Die Seite wollte zum eigenen Rechner/Heimnetz (" + ", ".join(gesperrt[:3])
                                + ") - gesperrt]")
                    gesperrt.clear()
                protokoll.append(f"{i + 1}. {meldung}" if len(liste) > 1 else meldung)
                if stand_neu is not None:
                    stand = stand_neu
                if bild is not None:
                    bilder.append(bild)
            aktionen = {str(s.get("aktion") or aktion or "lesen").strip().lower() for s in liste}
            if fehlerfrei and troot and stand and aktionen & _SEITE_NEU and "ausfuellen" not in aktionen:
                hinweis, stand_neu = self._tresor_nachsehen(ctx, b, stand, troot)
                if hinweis:
                    protokoll.append(hinweis)
                    stand = stand_neu or stand
        verarbeiten = getattr(b, "anmeldungen_verarbeiten", None)
        if callable(verarbeiten):
            try:
                verarbeiten()            # Mensch hat sich im sichtbaren Fenster angemeldet -> "Speichern?"
            except Exception:  # noqa: BLE001
                pass
        dauer = time.monotonic() - start
        kopf = "\n".join(protokoll) + f"\n({dauer:.1f} s)"
        text = NB.darstellen(stand, kopf) if stand else kopf
        return ToolOutput(text=text, bilder=bilder) if bilder else text

    @staticmethod
    def _stand_sicher(b) -> dict | None:
        try:
            return b.lesen(kurz=True) if b.laeuft() else None
        except Exception:  # noqa: BLE001
            return None

    # ------------------------------------------------------------------------------------------------------------
    def _schritt(self, ctx: ToolContext, b, s: dict, kurz_lesen: bool):
        aktion = str(s.get("aktion") or "lesen").strip().lower()
        if aktion == "schliessen":
            b.beenden()
            return "Browser geschlossen.", None, None
        if aktion == "zeigen":
            b.starten(sichtbar=True)
            return ("Das Fenster des Nova-Browsers ist jetzt sichtbar - dein Mensch kann zusehen oder sich anmelden. "
                    "Danach geht es hier weiter."), b.lesen(kurz=True), None
        if not b.laeuft():
            gleich_sichtbar = False
            if aktion == "oeffnen":
                try:
                    gleich_sichtbar = self._gleich_sichtbar(ctx, b, NB.adresse_pruefen(str(s.get("url") or "")))
                except NB.BrowserFehler:
                    gleich_sichtbar = False
            b.starten(sichtbar=gleich_sichtbar)
        perm = ctx.permissions

        if aktion == "oeffnen":
            url = NB.adresse_pruefen(str(s.get("url") or ""))
            perm.require(Risk.SAFE, f"Nova-Browser: {url} \u00f6ffnen")
            if self._gleich_sichtbar(ctx, b, url):
                b.starten(sichtbar=True)     # Login-Seite mit Tresor-Login: gleich sichtbar (spart den Neustart danach)
            b.navigieren(url)
            return f"Ge\u00f6ffnet: {url}", b.lesen(kurz=False), None
        if aktion == "ausfuellen":
            troot = _tresor_root(ctx)
            if not troot:
                raise NB.BrowserFehler("Der Tresor ist hier gerade nicht verf\u00fcgbar.")
            erg = NB.tresor_ausfuellen(b, troot, dienst=str(s.get("dienst") or ""),
                                       erlauben=lambda dienst, url: perm.require(
                                           Risk.MODERATE, f"Nova-Browser: Login \u201e{dienst}\u201c aus dem Tresor "
                                                          f"eintragen (ohne Absenden, {url[:80]})"))
            if not erg["ok"]:
                raise NB.BrowserFehler(erg["meldung"])
            return erg["meldung"], b.lesen(kurz=True), None
        if aktion == "lesen":
            return "Gelesen.", b.lesen(str(s.get("suche") or ""), kurz=False), None
        if aktion == "klicken":
            ref = str(s.get("ref") or "")
            z = self._ziel_pruefen(b, b.ziel(ref), ref)
            name = str(z.get("name") or ref)
            url = self._url(b)
            if NB.hat_folgen(name):
                perm.require(Risk.DANGEROUS, f"Nova-Browser: auf \u201e{name}\u201c klicken ({url})")
            else:
                perm.require(Risk.MODERATE, f"Nova-Browser: auf \u201e{name}\u201c klicken")
            self._absenden_sperre(b, None, name, bool(z.get("pwform")), z.get("rolle"))
            if z.get("aus"):
                raise NB.BrowserFehler(f"\u201e{name}\u201c ist gesperrt (ausgegraut) - erst die Pflichtfelder f\u00fcllen.")
            # Nach der Freigabe frisch zielen: Waehrend der Rueckfrage kann sich die Seite veraendert haben - geklickt
            # wird nur, was freigegeben wurde (Review 16.12.2026).
            z = self._ziel_pruefen(b, b.ziel(ref), ref)
            if str(z.get("name") or ref) != name:
                raise NB.BrowserFehler(f"Die Seite hat sich w\u00e4hrend der R\u00fcckfrage ver\u00e4ndert ({ref} ist jetzt "
                                       f"\u201e{z.get('name')}\u201c) - ich klicke lieber nicht. Neuen Stand ansehen.")
            if not z.get("ok"):
                raise NB.BrowserFehler(f"\u201e{name}\u201c ist verdeckt von: {z.get('verdeckt')}. Erst das wegklicken "
                                       "(z.B. Cookie-Hinweis schlie\u00dfen).")
            b.cdp.ereignisse.clear()
            b.maus_klick(float(z["x"]), float(z["y"]))
            b._laden_abwarten(start_frist=0.35)
            neu = b.neue_seite_pruefen()
            return (f"Geklickt: \u201e{name}\u201c" + (" (neuer Tab, dorthin gewechselt)" if neu else "")), \
                b.lesen(kurz=kurz_lesen), None
        if aktion == "tippen":
            ref, text = str(s.get("ref") or ""), str(s.get("text") or "")
            platz = _PLATZHALTER.search(text)
            if platz:
                return self._tresor_platzhalter(ctx, b, s, ref, text, platz, kurz_lesen)
            f = self._ziel_pruefen(b, b.fokus(ref, ersetzen=True), ref)
            name = str(f.get("name") or ref)
            enter_ziel = str(f.get("enter") or "")
            if s.get("enter"):
                self._absenden_sperre(b, None, "Enter", True, "button")
            if f.get("geheim"):
                perm.require(Risk.DANGEROUS, f"Nova-Browser: geheimes Feld \u201e{name}\u201c ausf\u00fcllen ({self._url(b)})")
            elif s.get("enter") and (NB.hat_folgen(enter_ziel) or enter_ziel == "Nachricht senden"):
                # Enter schickt hier etwas ab (Kauf-Formular, Chat-Nachricht, Mail) - das braucht die volle Freigabe
                perm.require(Risk.DANGEROUS, f"Nova-Browser: \u201e{text[:60]}\u201c in \u201e{name}\u201c tippen und mit "
                                             f"Enter abschicken ({enter_ziel}, {self._url(b)})")
            else:
                perm.require(Risk.MODERATE, f"Nova-Browser: \u201e{name}\u201c ausf\u00fcllen")
            if not f.get("ok"):
                z = self._ziel_pruefen(b, b.ziel(ref), ref)
                if z.get("ok"):
                    b.maus_klick(float(z["x"]), float(z["y"]))
                    f = self._ziel_pruefen(b, b.fokus(ref, ersetzen=True), ref)
                if not f.get("ok"):
                    # Nie blind tippen: sonst landet der Text im vorher aktiven Feld (evtl. Passwort oder Chat)
                    raise NB.BrowserFehler(f"\u201e{name}\u201c l\u00e4sst sich nicht anw\u00e4hlen"
                                           + (f" (verdeckt von: {z.get('verdeckt')})" if z.get("verdeckt") else "")
                                           + " - ich tippe lieber nichts.")
            b.text_einfuegen(text)
            zeig = "(geheim)" if f.get("geheim") else f"\u201e{text[:60]}\u201c"
            if s.get("enter"):
                b.cdp.ereignisse.clear()
                b.taste("Enter")
                b._laden_abwarten(start_frist=0.6)
                b.neue_seite_pruefen()
                return f"In \u201e{name}\u201c getippt: {zeig} + Enter", b.lesen(kurz=kurz_lesen), None
            return f"In \u201e{name}\u201c getippt: {zeig}", (b.lesen(kurz=True) if kurz_lesen else None), None
        if aktion == "waehlen":
            ref = str(s.get("ref") or "")
            perm.require(Risk.MODERATE, f"Nova-Browser: Auswahl {ref} setzen")
            import json as _json

            r = b.js(f"N.waehlen({_json.dumps(ref)}, {_json.dumps(b.doc)}, {_json.dumps(str(s.get('wert') or ''))})") or {}
            if r.get("fehler") == "option_fehlt":
                raise NB.BrowserFehler("Diesen Eintrag gibt es nicht. M\u00f6glich: " + " | ".join(r.get("optionen") or []))
            self._ziel_pruefen(b, r, ref)
            time.sleep(0.15)
            return f"Gew\u00e4hlt: \u201e{r.get('gewaehlt')}\u201c", (b.lesen(kurz=True) if kurz_lesen else None), None
        if aktion == "taste":
            t = str(s.get("taste") or "Enter")
            fokus = b.js("N.aktiv()") or {} if t.lower() in ("enter", "space") else {}
            ziel = str(fokus.get("enter") or "")
            if t.lower() == "enter" or (t.lower() == "space" and fokus.get("rolle") == "button"):
                self._absenden_sperre(b, None, ziel or t, True, "button")
            if ziel and (NB.hat_folgen(ziel) or (t.lower() == "enter" and ziel == "Nachricht senden")):
                perm.require(Risk.DANGEROUS, f"Nova-Browser: Taste {t} auf \u201e{ziel}\u201c ({self._url(b)})")
            else:
                perm.require(Risk.MODERATE, f"Nova-Browser: Taste {t}")
            b.cdp.ereignisse.clear()
            b.taste(t)
            b._laden_abwarten(start_frist=0.4 if t.lower() == "enter" else 0.0)
            return f"Taste {t}", (b.lesen(kurz=True) if kurz_lesen else None), None
        if aktion == "scrollen":
            import json as _json

            b.js(f"N.scrollen({_json.dumps(str(s.get('richtung') or 'runter'))})")
            time.sleep(0.15)
            return "Gescrollt.", b.lesen(kurz=True), None
        if aktion == "zurueck":
            b.cdp.ereignisse.clear()
            b.js("(history.back(), true)")
            b._laden_abwarten(start_frist=0.6)
            return "Zur\u00fcck.", b.lesen(kurz=kurz_lesen), None
        if aktion == "warten":
            import json as _json

            ziel = str(s.get("text") or "")
            ende = time.monotonic() + 15
            while ziel and time.monotonic() < ende:
                try:
                    if b.js(f"N.textDa({_json.dumps(ziel)})"):
                        return f"\u201e{ziel}\u201c ist da.", b.lesen(kurz=True), None
                except NB.BrowserFehler:
                    pass   # Seite wechselt gerade
                time.sleep(0.25)
            if not ziel:
                time.sleep(1.0)
                return "Gewartet.", b.lesen(kurz=True), None
            raise NB.BrowserFehler(f"\u201e{ziel}\u201c ist nach 15 s nicht erschienen.")
        if aktion == "foto":
            from ..bilder import BildFehler, vorbereiten

            try:
                bild = vorbereiten(b.foto(), name="nova-browser.jpg")
            except BildFehler as exc:
                raise NB.BrowserFehler(f"Foto ging nicht ({exc}).") from exc
            return "Foto der Seite (siehe Bild).", b.lesen(kurz=True), bild
        if aktion == "tabs":
            seiten = b._seiten()
            zeilen = [f"{i + 1}. {'*' if str(p.get('id')) == b.ziel_id else ' '} {p.get('title') or ''} \u2013 {p.get('url')}"
                      for i, p in enumerate(seiten)]
            return "Tabs:\n" + "\n".join(zeilen), None, None
        if aktion == "tab":
            seiten = b._seiten()
            nr = int(s.get("nr") or 0)
            if not 1 <= nr <= len(seiten):
                raise NB.BrowserFehler(f"Tab {nr} gibt es nicht (1-{len(seiten)}).")
            b._seite_verbinden(seiten[nr - 1])
            return f"Zu Tab {nr} gewechselt.", b.lesen(kurz=False), None
        raise NB.BrowserFehler(f"Unbekannte Aktion '{aktion}'.")

    # -- Tresor ---------------------------------------------------------------------------------------------------
    @classmethod
    def _absenden_sperre(cls, b, url: str | None, name: str, pwform: bool, rolle) -> None:
        """Nach dem Ausfuellen aus dem Tresor klickt Nova auf dieser Seite nie selbst auf Anmelden/Weiter und drueckt
        kein Enter - das bestaetigt der Mensch (Owner-Wunsch: 'drueckt nie selbst auf Anmelden')."""
        if not getattr(b, "tresor_sperre", None):
            return
        if rolle in ("textfeld", "suchfeld", "checkbox", "radio", "auswahl", "label"):
            return
        if url is None:
            url = cls._url(b, 2000)
        if not NB.absenden_gesperrt(b, url):
            return
        if pwform or NB.ist_login_knopf(name):
            raise NB.BrowserFehler(f"Hier habe ich gerade Zugangsdaten aus dem Tresor eingetragen. Auf \u201e{name}\u201c "
                                   "dr\u00fcckt dein Mensch selbst - Anmelden/Best\u00e4tigen mache ich nie. Sag ihm "
                                   "Bescheid, dass er pr\u00fcfen und klicken kann.")

    @staticmethod
    def _gleich_sichtbar(ctx: ToolContext, b, url: str) -> bool:
        """Oeffnet Nova eine Login-Seite, fuer die ein Tresor-Login bereitliegt (Tresor offen, Ausfuellen an)? Dann
        gleich sichtbar starten - unsichtbar -> sichtbar ginge sonst nur per Neustart samt Neuladen."""
        if getattr(b, "sichtbar", False) or not _tresor_einstellung(ctx, "auto_ausfuellen"):
            return False
        troot = _tresor_root(ctx)
        if not troot or not NB.sieht_nach_login_aus(url):
            return False
        try:
            from .. import tresor as T

            return bool(T.logins_fuer_adresse(troot, url))
        except Exception:  # noqa: BLE001
            return False

    def _tresor_nachsehen(self, ctx: ToolContext, b, stand: dict, troot) -> tuple[str, dict | None]:
        """Nach den Schritten: Ist das eine Login-Seite mit passendem Tresor-Login? Dann ausfuellen (Einstellung
        auto_ausfuellen, Standard an) oder darauf hinweisen. Kostet auf normalen Seiten nichts (erst Tresor-Pruefung)."""
        if not hasattr(b, "login_felder") or not isinstance(stand, dict):
            return "", None
        url = str(stand.get("url") or "")
        if not url.lower().startswith("https://"):
            return "", None
        from .. import tresor as T

        perm = ctx.permissions
        try:
            if not T.existiert(troot):
                return "", None
            if not T.ist_offen(troot):
                if any(e.get("geheim") for e in stand.get("elemente") or []) \
                        and getattr(b, "_tresor_hinweis_url", "") != url:
                    b._tresor_hinweis_url = url
                    return ("[Tresor: Das ist eine Anmeldeseite, aber dein Tresor ist zu. Dein Mensch \u00f6ffnet ihn mit "
                            "/zugang oeffnen - dann trage ich den Login ein (aktion 'ausfuellen').]"), None
                return "", None
            if NB.absenden_gesperrt(b, url):
                return "", None
            passend = T.logins_fuer_adresse(troot, url)
            if not passend:
                return "", None
            if not _tresor_einstellung(ctx, "auto_ausfuellen"):
                felder = b.login_felder() or {}
                if felder.get("art") in ("beide", "passwort", "benutzer") and getattr(b, "_tresor_hinweis_url", "") != url:
                    b._tresor_hinweis_url = url
                    namen = ", ".join(p["dienst"] for p in passend[:3])
                    return (f"[Tresor: F\u00fcr diese Anmeldeseite liegt ein Login im Tresor ({namen}). Mit aktion "
                            "'ausfuellen' trage ich ihn ein - auf Anmelden klickt dein Mensch selbst.]"), None
                return "", None
            erg = NB.tresor_ausfuellen(b, troot, nur_leere=True, erlauben=lambda dienst, u: perm.require(
                Risk.MODERATE, f"Nova-Browser: Login \u201e{dienst}\u201c aus dem Tresor eintragen (ohne Absenden, "
                               f"{u[:80]})"))
        except (PermissionError, PermissionError_):
            return "[Tresor: Login nicht eingetragen (nicht erlaubt).]", None
        except (NB.BrowserFehler, NB.CdpFehler, TimeoutError, ConnectionError, OSError):
            return "", None
        if erg.get("ok"):
            return "[" + erg["meldung"] + "]", self._stand_sicher(b)
        if erg.get("grund") in ("registrierung", "formular", "seite_anders", "codewort") \
                and getattr(b, "_tresor_hinweis_url", "") != url:
            b._tresor_hinweis_url = url              # je Seite nur einmal sagen
            return "[Tresor: " + erg["meldung"] + "]", None
        return "", None

    def _tresor_platzhalter(self, ctx: ToolContext, b, s: dict, ref: str, text: str, platz, kurz_lesen: bool):
        """tippen mit {{tresor:passwort}} / {{tresor:benutzer}}: Nova setzt den Wert lokal ein - die KI sieht ihn nie.
        Passwort nur in ein Passwortfeld (dessen Wert die Seite nie verlaesst), nie mit Enter."""
        from .. import codewort, tresor as T

        if text.strip() != platz.group(0).strip():
            raise NB.BrowserFehler("Der Tresor-Platzhalter muss allein im Text stehen (z.B. {{tresor:passwort}}).")
        if s.get("enter"):
            raise NB.BrowserFehler("Mit Tresor-Werten dr\u00fccke ich kein Enter - abschicken macht dein Mensch selbst.")
        art = platz.group(1).lower()
        troot = _tresor_root(ctx)
        if not troot or not T.existiert(troot):
            raise NB.BrowserFehler("Es gibt hier keinen Tresor.")
        if not T.ist_offen(troot):
            raise NB.BrowserFehler("Der Tresor ist zu. Dein Mensch \u00f6ffnet ihn mit /zugang oeffnen.")
        if not codewort.frei(troot):
            raise NB.BrowserFehler(codewort.SPERR_HINWEIS)
        url = b.aktuelle_url() if hasattr(b, "aktuelle_url") else self._url(b, 2000)
        try:
            daten = T.login_fuer_adresse(troot, url, dienst=str(s.get("dienst") or ""))
        except T.TresorFehler as exc:
            raise NB.BrowserFehler(str(exc)) from None
        dienst = daten["dienst"]
        wert = str(daten.get(art) or "")
        daten = None
        if not wert:
            raise NB.BrowserFehler(f"Im Tresor ist f\u00fcr \u201e{dienst}\u201c kein {art} hinterlegt.")
        ctx.permissions.require(Risk.MODERATE, f"Nova-Browser: {art} von \u201e{dienst}\u201c aus dem Tresor in {ref} "
                                               "eintragen (ohne Absenden)")
        r = b.feld_setzen(ref, wert, nur_leer=False, geheim=(art == "passwort")) or {}
        wert = ""
        if r.get("fehler") == "falsches_feld":
            raise NB.BrowserFehler("Das Passwort setze ich nur in ein Passwortfeld (und den Benutzernamen in keines) - so "
                                   "kann es nie lesbar auf der Seite landen.")
        if r.get("fehler") in ("kein_feld", "fokus"):
            raise NB.BrowserFehler(f"{ref} ist kein ausf\u00fcllbares Eingabefeld.")
        self._ziel_pruefen(b, r, ref)
        if not r.get("ok"):
            raise NB.BrowserFehler("Das Feld hat den Wert nicht angenommen.")
        try:
            b.tresor_sperre = (NB._ohne_anker(url), time.monotonic() + NB.TRESOR_SPERRE_S)
        except AttributeError:
            pass
        return (f"In {ref} eingetragen: ({art} aus dem Tresor, \u201e{dienst}\u201c) - absenden macht dein Mensch.",
                (b.lesen(kurz=True) if kurz_lesen else None), None)

    @staticmethod
    def _url(b, n: int = 120) -> str:
        try:
            return str(b.js("location.href") or "")[:n]
        except Exception:  # noqa: BLE001
            return ""

    @staticmethod
    def _ziel_pruefen(b, z: dict, ref: str) -> dict:
        fehler = (z or {}).get("fehler")
        if fehler in ("ref_alt", "ref_weg"):
            raise NB.BrowserFehler(f"Die Kennung {ref} gilt nicht mehr (die Seite hat sich ge\u00e4ndert). Neuen Stand "
                                   "unten nehmen.")
        if fehler == "keine_auswahl":
            raise NB.BrowserFehler(f"{ref} ist keine Auswahlliste - dann 'klicken' nehmen.")
        if fehler:
            raise NB.BrowserFehler(str(fehler))
        return z or {}


def register(registry) -> None:
    registry.register(BrowserTool())
