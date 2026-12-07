"""Werkzeug 'zugang': Nova verwaltet deine Logins ueber den verschluesselten Zugangs-Tresor (assistant/tresor.py).

Wichtig fuer die Sicherheit: Dieses Werkzeug gibt NIE ein Passwort als Text aus und nimmt auch keines im Chat
entgegen (sonst liefe es durch den KI-Anbieter). Passwoerter traegt dein Mensch selbst im Tresor ein
(Befehl /zugang bzw. die App). Beim 'einloggen' tippt die App das Passwort direkt ins Loginfeld - es kommt nie
zurueck zur KI.
"""
from __future__ import annotations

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
        "(dienst ODER url - meldet dich an, indem die App Benutzer und Passwort direkt ins Loginfeld tippt; du "
        "erfaehrst das Passwort dabei nicht; bei url sucht sie den passenden Login selbst). Nutze 'einloggen' "
        "erst, wenn die Login-Seite offen und das Feld sichtbar ist. Du gibst Passwoerter niemals heraus und "
        "fragst auch nie danach - der Tresor ist dafuer da."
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
                filler = ctx.extra.get("tresor_filler")
                if not callable(filler):
                    return ("Automatisches Einloggen geht in dieser Ansicht nicht. Oeffne die Login-Seite; dein "
                            "Mensch kann das Passwort aus dem Tresor einsetzen (/zugang).")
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
                ctx.permissions.require(Risk.DANGEROUS,
                                        f"Bei '{daten['dienst']}' anmelden (Benutzer und Passwort ins Loginfeld tippen)")
                ok = filler(daten)        # tippt Benutzer+Passwort; gibt NIE das Passwort zurueck
                return (f"Benutzer und Passwort fuer '{daten['dienst']}' ins Loginfeld getippt. Pruefe, ob die "
                        "Anmeldung durchgeht." if ok else
                        "Konnte gerade nichts eintippen - ist ein Eingabefeld ausgewaehlt?")
        except T.TresorFehler as exc:
            return str(exc)
        return "Unbekannte Aktion."


def register(registry) -> None:
    registry.register(ZugangTool())
