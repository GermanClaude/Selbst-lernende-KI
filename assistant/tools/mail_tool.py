"""Werkzeug 'mail': E-Mails schreiben/senden und Werbung aufraeumen - ueber den Chat, mit Rueckfrage.

Nutzt die im Mail-Client eingerichteten Postfaecher (App-Passwort, lokal im Tresor). NICHTS passiert
von selbst: Senden geht nur nach ausdruecklicher Bestaetigung (DANGEROUS - nach draussen, schwer
rueckgaengig), Aufraeumen verschiebt als Werbung erkannte Mails NUR nach Bestaetigung in den Papierkorb
(umkehrbar, nichts wird endgueltig geloescht). Das Passwort sieht die KI nie; keine Bank-/Zahlungsdaten
per Mail. Lesen/Anzeigen laeuft weiterhin ueber den Mail-Client (Seitenreiter).
"""
from __future__ import annotations

from .base import Tool, ToolContext


def _konto_waehlen(konten: list[dict], wahl: str) -> dict | None:
    """Das passende Konto aus einer Angabe (Name, E-Mail oder Id) finden. Leer = das erste."""
    wahl = (wahl or "").strip().lower()
    if not wahl:
        return konten[0]
    for k in konten:   # genauer Treffer
        if wahl in (str(k.get("id", "")).lower(), str(k.get("email", "")).lower(),
                    str(k.get("name", "")).lower()):
            return k
    for k in konten:   # Teiltreffer (z.B. nur "gmx")
        if wahl in str(k.get("name", "")).lower() or wahl in str(k.get("email", "")).lower():
            return k
    return None


class MailTool(Tool):
    name = "mail"
    description = (
        "E-Mail schreiben/senden und Werbung aufraeumen - ueber deine im Mail-Client eingerichteten "
        "Postfaecher. aktion: 'konten' (zeigt die Postfaecher), 'senden' (Mail an 'an' mit 'betreff' und "
        "'text', optional 'cc'), 'aufraeumen' (als Werbung erkannte Mails im Posteingang in den Papierkorb). "
        "Senden und Aufraeumen passieren NUR nach ausdruecklicher Bestaetigung des Menschen - nie von "
        "selbst. Ein bestimmtes Postfach ueber 'konto' (Name/E-Mail/Id) waehlen, sonst das erste. Lesen "
        "laeuft ueber den Mail-Client-Seitenreiter. KEINE Bank-/Zahlungsdaten per Mail verschicken."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["konten", "senden", "aufraeumen"]},
            "konto": {"type": "string", "description": "Welches Postfach (Name, E-Mail oder Id). Leer = erstes."},
            "an": {"type": "string", "description": "Bei 'senden': Empfaenger (eine oder mehrere Adressen)."},
            "betreff": {"type": "string", "description": "Bei 'senden': der Betreff."},
            "text": {"type": "string", "description": "Bei 'senden': der Nachrichtentext."},
            "cc": {"type": "string", "description": "Bei 'senden': optionale Kopie-Empfaenger (CC)."},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, konto: str = "", an: str = "",
            betreff: str = "", text: str = "", cc: str = "") -> str:
        from .. import mailclient

        extra = ctx.extra or {}
        root = getattr(extra.get("config"), "project_root", None) or extra.get("app_root")
        if root is None:
            return "Hier ist kein Datenordner verfuegbar - das Mail-Werkzeug geht so nicht."
        konten = mailclient.konten_laden(root)
        if not konten:
            return "Noch kein Postfach eingerichtet. Richte im Mail-Client (Seitenreiter) ein Konto ein."

        if aktion == "konten":
            zeilen = [f"- {k.get('name') or k.get('email')} ({k.get('email')})" for k in konten]
            return "Eingerichtete Postfaecher:\n" + "\n".join(zeilen)

        gewaehlt = _konto_waehlen(konten, konto)
        if gewaehlt is None:
            return f"Kein Postfach passt zu '{konto}'. Mit aktion='konten' siehst du die verfuegbaren."

        if aktion == "senden":
            if not (an or "").strip():
                return "Bitte einen Empfaenger angeben (an)."
            if not (text or "").strip() and not (betreff or "").strip():
                return "Bitte wenigstens einen Betreff oder einen Text angeben."
            # Rueckfrage: eine Mail nach draussen zu schicken ist weitreichend und schwer rueckgaengig.
            if ctx.permissions is not None:
                from ..permissions import Risk
                ctx.permissions.require(
                    Risk.DANGEROUS, f"E-Mail senden an {an.strip()}: \"{(betreff or '(kein Betreff)')[:80]}\"")
            r = mailclient.senden(gewaehlt, an, betreff, text, cc=cc)
            if not r.get("ok"):
                return "Konnte nicht senden: " + (r.get("error") or "unbekannter Fehler")
            return (f"Gesendet an {', '.join(r.get('an') or [])}: \"{r.get('betreff') or ''}\" "
                    f"(von {gewaehlt.get('email')}).")

        if aktion == "aufraeumen":
            try:
                liste = mailclient.nachrichten(gewaehlt, "INBOX", 50)
            except Exception as exc:  # noqa: BLE001 - Netz/IMAP
                return "Konnte den Posteingang nicht laden: " + mailclient._fehlertext(exc)
            werbung = [m for m in liste if m.get("werbung") and m.get("uid")]
            if not werbung:
                return "Keine als Werbung erkannten Mails im Posteingang - nichts aufzuraeumen."
            vorschau = "\n".join(f"- {m.get('von', '?')}: {m.get('betreff', '')}" for m in werbung[:10])
            mehr = f"\n… und {len(werbung) - 10} weitere" if len(werbung) > 10 else ""
            if ctx.permissions is not None:
                from ..permissions import Risk
                ctx.permissions.require(
                    Risk.MODERATE,
                    f"{len(werbung)} als Werbung erkannte Mail(s) in den Papierkorb verschieben",
                    zerstoerend=True)
            try:
                r = mailclient.in_papierkorb(gewaehlt, [m["uid"] for m in werbung], quelle="INBOX")
            except Exception as exc:  # noqa: BLE001 - Netz/IMAP
                return "Konnte nicht aufraeumen: " + mailclient._fehlertext(exc)
            return (f"{r.get('verschoben', 0)} Mail(s) in '{r.get('ziel') or 'Papierkorb'}' verschoben:\n"
                    f"{vorschau}{mehr}\n(Nur verschoben, nicht endgueltig geloescht - im Papierkorb noch da.)")

        return "Unbekannte Aktion (konten, senden, aufraeumen)."


def register(registry) -> None:
    registry.register(MailTool())
