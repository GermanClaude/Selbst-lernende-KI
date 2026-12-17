"""Werkzeug 'zugang': Nova verwaltet deine Logins ueber den verschluesselten Zugangs-Tresor (assistant/tresor.py).

Wichtig fuer die Sicherheit: Dieses Werkzeug gibt NIE ein Passwort als Text aus und nimmt auch keines im Chat
entgegen (sonst liefe es durch den KI-Anbieter). Passwoerter traegt dein Mensch selbst im Tresor ein
(Befehl /zugang bzw. die App) - oder Nova bietet nach einer Anmeldung im sichtbaren Nova-Browser an, sie zu
speichern. Beim 'einloggen' setzt Nova das Passwort direkt ins Loginfeld - es kommt nie zurueck zur KI:
  1. Zeigt der Nova-Browser die Login-Seite, fuellt er streng nach Adresse aus (nur https, echte Domain) und
     macht das Fenster sichtbar. Absenden/Anmelden klickt IMMER der Mensch.
  2. Sonst Rueckfall: blind tippen ins Vordergrundfenster - nur wenn dort ein Passwortfeld ausgewaehlt ist und es
     kein Nova-Fenster ist (Pruefung ueber die Windows-Bedienungshilfe), mit hoechster Freigabe.
"""
from __future__ import annotations

from contextlib import nullcontext

from ..permissions import Risk
from .base import Tool, ToolContext


class ZugangTool(Tool):
    name = "zugang"
    description = (
        "Verwaltet die gespeicherten Logins deines Menschen (verschluesselter Tresor, nur auf diesem Geraet). "
        "aktion: 'status' (ist der Tresor da/offen?), 'liste' (Dienste + Benutzernamen - NIE Passwoerter), "
        "'merken' (dienst, benutzer, url, notiz anlegen/aendern - ein PASSWORT kannst du hier NICHT setzen, das "
        "macht dein Mensch mit /zugang bzw. in der App), 'entfernen' (dienst), 'passend' (url - welche "
        "gespeicherten Logins passen zu dieser Seite? nur Dienst/Benutzer, nie Passwoerter), 'einloggen' "
        "(dienst ODER url - traegt Benutzer und Passwort direkt ins Loginfeld ein; du erfaehrst das Passwort nie). "
        "Webseiten: erst im Nova-Browser die Login-Seite oeffnen (browser oeffnen), dann 'einloggen' bzw. browser "
        "'ausfuellen' - Nova prueft die echte Adresse und zeigt das Fenster. Andere Programme: erst das PASSWORT-Feld "
        "anklicken lassen, dann 'einloggen' (sonst lehnt Nova ab). Auf Anmelden/Bestaetigen klickt IMMER dein Mensch "
        "selbst, nie du. Du gibst Passwoerter niemals heraus und fragst auch nie danach - der Tresor ist dafuer da."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string",
                       "enum": ["status", "liste", "merken", "entfernen", "passend", "einloggen"]},
            "dienst": {"type": "string"},
            "benutzer": {"type": "string"},
            "url": {"type": "string"},
            "notiz": {"type": "string"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, dienst: str = "", benutzer: str = "", url: str = "",
            notiz: str = "") -> str:
        from .. import tresor as T

        root = ctx.extra.get("app_root") or getattr(ctx.permissions, "app_root", None)
        if root is None:
            return "Der Tresor ist hier gerade nicht verfuegbar."
        try:
            if aktion == "status":
                return T.status_text(root)
            if aktion == "liste":
                eintraege = T.liste(root)
                if not eintraege:
                    return "Im Tresor ist noch nichts. Dein Mensch kann mit /zugang Logins eintragen."
                return "Gespeicherte Logins:\n" + "\n".join(
                    f"- {e['dienst']}" + (f" (Benutzer: {e['benutzer']})" if e['benutzer'] else "")
                    + ("" if e['hat_passwort'] else " [kein Passwort hinterlegt]") for e in eintraege)
            if aktion == "merken":
                # Nur nicht-geheime Felder - das Passwort setzt der Mensch ueber /zugang.
                if not dienst:
                    return "Fuer welchen Dienst? (dienst fehlt)"
                ctx.permissions.require(Risk.MODERATE, f"Login-Eintrag '{dienst}' anlegen/aendern (ohne Passwort)")
                T.eintrag(root, dienst, benutzer=benutzer, url=url, notiz=notiz)
                return (f"'{dienst}' gespeichert (Benutzer/URL/Notiz). Das PASSWORT trag bitte selbst ein: "
                        f"/zugang passwort {dienst}  - so laeuft es nie durch den Chat.")
            if aktion == "entfernen":
                return f"'{dienst}' entfernt." if T.entfernen(root, dienst) else f"'{dienst}' war nicht im Tresor."
            if aktion == "passend":
                seite = url or dienst
                if not seite:
                    return "Zu welcher Seite? Gib die 'url' (oder den Dienstnamen) an."
                treffer = T.passend_fuer(root, seite)
                if not treffer:
                    return (f"Kein gespeicherter Login passt zu '{seite}'. 'liste' zeigt alle; mit 'merken' legst "
                            "du einen neuen an (Passwort traegt dein Mensch ueber /zugang ein).")
                return "Passende Logins:\n" + "\n".join(
                    f"- {t['dienst']}" + (f" (Benutzer: {t['benutzer']})" if t['benutzer'] else "")
                    + ("" if t['hat_passwort'] else " [kein Passwort hinterlegt]") for t in treffer)
            if aktion == "einloggen":
                from .. import codewort
                if not codewort.frei(root):
                    return codewort.SPERR_HINWEIS
                if not T.ist_offen(root):
                    return T.status_text(root) + " Dein Mensch oeffnet ihn mit /zugang oeffnen."
                im_browser = self._im_nova_browser(ctx, root, dienst, url)
                if im_browser is not None:
                    return im_browser
                filler = ctx.extra.get("tresor_filler")
                if not callable(filler):
                    return ("Automatisches Einloggen geht in dieser Ansicht nicht. Oeffne die Login-Seite im "
                            "Nova-Browser (browser oeffnen) - dann trage ich den Login dort ein.")
                # Zugangsdaten holen: per Dienstname, sonst per Seite/URL (bleibt in dieser Schicht).
                try:
                    if dienst and T.hat(root, dienst):
                        daten = T.geheimnis_fuer_login(root, dienst)
                    elif url or dienst:
                        daten = T.geheimnis_fuer_seite(root, url or dienst)
                    else:
                        return "Wobei soll ich dich anmelden? Gib 'dienst' oder 'url' an."
                except T.TresorFehler as exc:
                    return str(exc)
                titel = T.vordergrund_titel()
                ctx.permissions.require(
                    Risk.DANGEROUS,
                    f"Bei '{daten['dienst']}' anmelden: Benutzer + Passwort BLIND in das ausgewaehlte Passwortfeld "
                    + (f"von '{titel}' " if titel else "des Fensters vorne ") + "tippen (ohne Absenden)")
                ok = filler(daten)        # tippt Benutzer+Passwort; gibt NIE das Passwort zurueck (Ablehnung: TresorFehler)
                daten = None
                return ("Benutzer und Passwort ins Loginfeld getippt. Auf Anmelden klickt dein Mensch selbst - pruefe "
                        "mit ihm, ob die Anmeldung durchgeht." if ok else
                        "Konnte gerade nichts eintippen - ist das Passwortfeld ausgewaehlt?")
        except T.TresorFehler as exc:
            return str(exc)
        return "Unbekannte Aktion."

    @staticmethod
    def _im_nova_browser(ctx: ToolContext, root, dienst: str, url: str) -> str | None:
        """Zeigt der Nova-Browser gerade eine Seite, zu der ein Tresor-Login gehoert (streng nach Adresse)? Dann dort
        ausfuellen und das Ergebnis melden. None = Nova-Browser kommt nicht in Frage (Rueckfall blind tippen)."""
        from .. import nova_browser as NB, tresor as T

        b = ctx.extra.get("nova_browser") or NB._BROWSER
        if b is None or not hasattr(b, "login_felder"):
            return None
        try:
            if not b.laeuft():
                return None
            with (getattr(b, "lock", None) or nullcontext()):
                seite = b.aktuelle_url()
                passend = T.logins_fuer_adresse(root, seite)
                if not passend:
                    return None
                if dienst and not any(p["dienst"].lower() == dienst.strip().lower() for p in passend):
                    return None
                if url and T._domain(T._host(url)) != T._domain(T._host(seite)):
                    return None
                erg = NB.tresor_ausfuellen(b, root, dienst=dienst, erlauben=lambda d, u: ctx.permissions.require(
                    Risk.MODERATE, f"Nova-Browser: Login '{d}' aus dem Tresor eintragen (ohne Absenden, {u[:80]})"))
        except (NB.BrowserFehler, NB.CdpFehler, TimeoutError, ConnectionError, OSError):
            return None
        return erg["meldung"]


def register(registry) -> None:
    registry.register(ZugangTool())
