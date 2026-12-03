"""Kontoloser Modus: Nova komplett ohne Anmeldung bei externen Diensten betreiben.

Als Gehirn braucht Nova normalerweise einen API-Schluessel (Anmeldung beim Anbieter). Es geht aber
auch ganz OHNE Konto und ohne Schluessel:
  * Gehirn:       Ollama - laeuft lokal auf deinem PC, kostenlos, kein Schluessel, kein Konto.
  * Bilder:       AI Horde - kostenlos, ohne Anmeldung (manchmal etwas Wartezeit).
  * Wegwerf-Mail: mail.tm / mail.gw - anmeldefreie Wegwerf-Adressen.

Dieses Modul sagt nur, ob dieser Modus bereit ist und was noch fehlt - mit den genauen Befehlen fuer
die naechsten Schritte. Es installiert NICHTS von selbst: Ollama und die Modelle laedt der Mensch
bewusst (das sind grosse Downloads), und ein Mailserver im Internet ist fuer eingehende Post
technisch zwingend - aber eben ohne Anmeldung.
"""
from __future__ import annotations

from typing import Any

from . import ollama

# Kostenlose Gehirne, die ohne Konto/Schluessel auf dem eigenen PC laufen.
KOSTENLOSE_GEHIRNE = ("ollama", "strata")


def _gehirn(config: Any, http=None) -> dict:
    """Ist ein kontoloses Gehirn (Ollama) einsatzbereit? Mit konkreten naechsten Schritten."""
    st = ollama.status(config, http=http)
    if st.get("laeuft") and st.get("modell_da"):
        return {"dienst": "Ollama (lokal)", "bereit": True,
                "lage": f"laeuft, Modell '{st.get('modell')}' ist da.", "schritte": []}
    schritte: list[str] = []
    if st.get("installiert") is False:
        schritte.append(f"Ollama installieren (einmalig): {st.get('download')}")
        schritte.append("danach starten: /ollama starten")
        schritte.append(f"ein Modell laden: /ollama laden {ollama.STANDARD_MODELL}")
    elif not st.get("laeuft"):
        schritte.append("Ollama starten: /ollama starten")
        schritte.append(f"falls noch kein Modell da ist: /ollama laden {ollama.STANDARD_MODELL}")
    else:  # laeuft, aber das aktive Modell fehlt
        namen = [m.get("name") for m in st.get("modelle") or [] if m.get("name")]
        if namen:
            schritte.append(f"ein vorhandenes Modell waehlen: /modell ollama {namen[0]}")
        else:
            schritte.append(f"ein Modell laden: /ollama laden {ollama.STANDARD_MODELL}")
    lage = st.get("fehler") or ("laeuft, aber kein passendes Modell gewaehlt"
                                if st.get("laeuft") else "noch nicht einsatzbereit")
    return {"dienst": "Ollama (lokal)", "bereit": False, "lage": lage, "schritte": schritte}


def _bilder(config: Any) -> dict:
    """Werden Bilder ohne Konto gemalt (AI Horde)? Cloudflare braucht ein Konto."""
    from .bildgenerator import cloudflare_eingerichtet
    anbieter = str(getattr(getattr(config, "bilder", None), "anbieter", "") or "auto").strip().lower()
    # "auto" nimmt Cloudflare NUR, wenn ein Schluessel da ist - sonst die anmeldefreie AI Horde.
    nutzt_cloudflare = anbieter == "cloudflare" or (anbieter == "auto" and cloudflare_eingerichtet(config))
    if not nutzt_cloudflare:
        return {"dienst": "AI Horde", "bereit": True, "lage": "kostenlos, ohne Anmeldung.", "schritte": []}
    return {"dienst": "Cloudflare", "bereit": False, "lage": "braucht ein (kostenloses) Cloudflare-Konto.",
            "schritte": ["Bildanbieter auf 'horde' stellen (Einstellungen -> Bilder) - dann ohne Konto."]}


def _mail() -> dict:
    """Wegwerf-Mail ist immer anmeldefrei (mail.tm, Ausweich mail.gw)."""
    return {"dienst": "mail.tm / mail.gw", "bereit": True,
            "lage": "Wegwerf-Adressen ohne Anmeldung.", "schritte": []}


def uebersicht(config: Any, http=None) -> dict:
    """Gesamtbild des kontolosen Modus:
    {bereit, aktives_gehirn, aktiv_kostenlos, teile: {gehirn, bilder, mail}, schritte: [...]}.
    `bereit` = alle drei Bausteine laufen ohne Konto. `schritte` sammelt alle offenen To-dos."""
    teile = {"gehirn": _gehirn(config, http=http), "bilder": _bilder(config), "mail": _mail()}
    aktiv = str(getattr(getattr(config, "provider", None), "aktiv", "") or "claude").strip().lower()
    schritte: list[str] = []
    for t in teile.values():
        schritte.extend(t["schritte"])
    return {
        "bereit": all(t["bereit"] for t in teile.values()),
        "aktives_gehirn": aktiv,
        "aktiv_kostenlos": aktiv in KOSTENLOSE_GEHIRNE,
        "teile": teile,
        "schritte": schritte,
    }


def text(config: Any, http=None) -> str:
    """Die Uebersicht als lesbarer Text fuer den Chat/die CLI."""
    u = uebersicht(config, http=http)
    zeilen = ["Kontoloser Modus - Nova ohne Anmeldung bei externen Diensten:"]
    namen = {"gehirn": "Gehirn", "bilder": "Bilder", "mail": "Wegwerf-Mail"}
    for schluessel, titel in namen.items():
        t = u["teile"][schluessel]
        haken = "OK" if t["bereit"] else "offen"
        zeilen.append(f"  [{haken}] {titel}: {t['dienst']} - {t['lage']}")
    if not u["aktiv_kostenlos"]:
        zeilen.append(f"  Hinweis: aktives Gehirn ist '{u['aktives_gehirn']}' (braucht einen Schluessel). "
                      "Fuer kontolos: /modell ollama <modell>.")
    if u["schritte"]:
        zeilen.append("Naechste Schritte:")
        zeilen.extend(f"  - {s}" for s in u["schritte"])
    elif u["bereit"]:
        zeilen.append("Alles bereit: Nova kann ohne jedes Konto laufen (Gehirn lokal, Bilder + Mail anmeldefrei).")
    return "\n".join(zeilen)
