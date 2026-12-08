"""Sicherheitsbeauftragter-Kern: eine Nachricht (Mail/SMS/DM/Chat) grob auf Betrugs- und
Phishing-Maschen pruefen.

Reine, netzfreie Textlogik (testbar). NUR warnen - aendert nichts, ruft nichts im Netz ab,
klickt nichts an, antwortet niemandem. Es ist eine Heuristik (bekannte Maschen), KEINE Garantie:
eine KI kann irren, und echte Nachrichten koennen Signale treffen. Im Zweifel beim echten
Anbieter ueber einen selbst herausgesuchten Weg nachfragen - nie ueber die Nachricht selbst.

Deutsch UND Englisch. Enthaltene Links werden mit preisvergleich.shop_vertrauen grob
eingeschaetzt; zusaetzlich fallen Kurz-URLs und reine IP-Adressen auf.
"""
from __future__ import annotations

import re

from .preisvergleich import shop_vertrauen

# Die Muster unten stehen in ASCII (ae/oe/ue) - echte Nachrichten nutzen aber Umlaute. Darum wird der
# Text vor dem Pruefen auf Kleinschrift + ASCII gefaltet, damit "Bestaetigen" UND "Bestätigen" treffen.
_UMLAUT = {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"}


def _normalisieren(text: str) -> str:
    s = str(text or "").lower()
    for k, v in _UMLAUT.items():
        s = s.replace(k, v)
    return s

# ------------------------------------------------------------------ Links im Text
# Kurz-URL-Dienste verstecken das echte Ziel - bei Betrug ueberdurchschnittlich oft benutzt.
_KURZ_URL = {"bit.ly", "tinyurl.com", "t.co", "is.gd", "goo.gl", "ow.ly", "buff.ly", "cutt.ly",
             "rb.gy", "t.ly", "shorturl.at", "tiny.cc", "soo.gd", "x.co", "lnkd.in"}
# TLDs, bei denen ein "nacktes" wort.tld wirklich als Web-Adresse zaehlt (sonst faengt man "z.B"/"Mr.Smith").
_LINK_TLD = {"de", "com", "org", "net", "at", "ch", "uk", "fr", "it", "es", "nl", "eu", "io", "co",
             "info", "me", "app", "dev", "shop", "online", "store", "top", "xyz", "club", "live",
             "icu", "buzz", "sbs", "click", "work", "fit", "cfd", "gq", "tk", "ml", "ga", "cf", "ru", "cn"}

_URL = re.compile(
    r"(?:https?://|www\.)[^\s<>\"'\)\]]+"                       # mit Schema oder www.
    r"|(?<![\w@./-])[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9-]+)*\.[a-z]{2,}(?:/[^\s<>\"'\)\]]*)?",
    re.IGNORECASE,
)
_IP_URL = re.compile(r"https?://\d{1,3}(?:\.\d{1,3}){3}", re.IGNORECASE)


def _domain(roh: str) -> str:
    s = str(roh or "").strip().lower()
    s = re.sub(r"^[a-z]+://", "", s)
    s = s.split("/")[0].split("?")[0].split("@")[-1]
    if ":" in s:
        s = s.split(":")[0]
    return s.strip(".")


def links_finden(text: str, limit: int = 15) -> list[dict]:
    """Links aus einem Text ziehen und je Link grob einschaetzen.
    Rueckgabe je Link: {url(roh), domain, stufe (gut/unklar/vorsicht), gruende, kurz_url (bool)}."""
    roh_text = str(text or "")
    gefunden: list[dict] = []
    gesehen: set[str] = set()
    for m in _URL.finditer(roh_text):
        roh = m.group(0).rstrip(".,!?;:")
        domain = _domain(roh)
        if not domain or "." not in domain:
            continue
        hat_schema_oder_pfad = bool(re.match(r"(?i)https?://|www\.", roh)) or "/" in roh
        tld = domain.split(".")[-1]
        if not hat_schema_oder_pfad and tld not in _LINK_TLD:
            continue                         # nacktes "wort.tld" nur bei echter TLD als Link zaehlen
        if domain in gesehen:
            continue
        gesehen.add(domain)
        einschaetzung = shop_vertrauen(domain)
        kurz = domain in _KURZ_URL
        gruende = list(einschaetzung.get("gruende", []))
        stufe = einschaetzung.get("stufe", "unklar")
        if kurz:
            stufe = "vorsicht" if stufe != "vorsicht" else stufe
            gruende = ["Kurz-URL-Dienst (" + domain + ") - das echte Ziel ist versteckt."] + gruende
        gefunden.append({"url": roh, "domain": domain, "stufe": stufe,
                         "gruende": gruende, "kurz_url": kurz})
        if len(gefunden) >= limit:
            break
    return gefunden


# ------------------------------------------------------------------ Betrugs-Signale (Heuristik)
# Je Eintrag: (schluessel, gewicht, muster, erklaerung). Starke Signale (+2) reichen schon zu zweit
# fuer eine Warnung; schwache (+1) erst in Kombination. re.IGNORECASE, DOTALL fuer .{0,n} ueber Zeilen.
_SIGNALE: list[tuple[str, int, str, str]] = [
    ("dringlichkeit", 1,
     r"dringend|sofort|umgehend|innerhalb von \d+\s*(stunden|tagen|minuten)|letzte (mahnung|warnung)"
     r"|konto\b.{0,20}(gesperrt|deaktiviert|eingeschr|geschlossen)|urgent|immediately|right away"
     r"|within \d+\s*(hours|minutes|days)|final (warning|notice|reminder)"
     r"|account\b.{0,20}(suspend|lock|limit|clos|disab)|act now|verify now|expires?\s*(today|soon|in)",
     "Zeitdruck/Drohung ('sofort', 'Konto gesperrt', 'letzte Warnung') - typisches Druckmittel."),
    ("zugangsdaten", 2,
     r"(bestaetig|verifizier|aktualisier|ueberpruef)\w*\b.{0,35}"
     r"(konto|passwort|identitaet|zahlungs|bankdaten|kreditkarte|anmeldedaten)"
     r"|verify\b.{0,35}(account|identity|password|payment|billing|card)"
     r"|confirm your (password|account|identity|details|payment)"
     r"|update your (payment|billing|card|account) (details|information)|anmeldedaten (eingeben|bestaetig\w*)",
     "Fragt nach Konto-/Passwort-/Zahlungsdaten oder 'Verifizierung' - serioese Anbieter tun das so nicht."),
    ("code_otp", 2,
     r"(gib|teil|nenn|send|schick|sag|durchgib|verrat)\w*\b.{0,20}"
     r"(code|tan|otp|einmal(kennwort|code|passwort)|pin|bestaetigungscode|sicherheitscode)\b"
     r"|share\b.{0,15}(the|your)?\s*(code|otp|pin|verification code|security code)"
     r"|(verification|security) code\b.{0,20}(share|provide|enter|give|send)"
     r"|(bestaetigungs|sicherheits|einmal)code\b.{0,15}(weitergeb\w*|nenn\w*|durchgeb\w*)",
     "Will deinen Einmalcode/TAN/PIN - den gibt man NIE weiter, auch nicht an 'Support' oder 'Bank'."),
    ("zahlung_ungewoehnlich", 2,
     r"gutschein(karte|code|guthaben)|google ?play.{0,10}(karte|code|guthaben)|amazon.{0,10}gutschein"
     r"|steam.{0,10}(karte|guthaben|code)|itunes.{0,10}(karte|card)|paysafe|gift ?card"
     r"|bitcoin|\bbtc\b|\busdt\b|\beth\b|krypto|crypto ?wallet|cryptocurrency|wire transfer"
     r"|western union|moneygram|vorkasse\b|anzahlung per (ueberweisung|krypto)",
     "Ungewoehnlicher Zahlweg (Gutscheinkarte, Krypto, Western Union, Vorkasse) - fast immer Betrug."),
    ("gewinn_erbe", 2,
     r"\bgewonnen\b|gewinnbenachrichtigung|\bgewinnspiel\b|lotterie|verlosung|jackpot|preisgeld"
     r"|you (have|'ve)? ?won|congratulations.{0,20}(winner|won|prize)|lottery|inheritance|erbschaft"
     r"|erbe von|next of kin|beneficiary|\bprince\b|claim your (prize|reward|money)"
     r"|bearbeitungsgebuehr|processing fee|freigabegebuehr|zollgebuehr|advance fee|release fee",
     "Gewinn/Erbe/Vorschuss-Masche ('Sie haben gewonnen', 'Erbe', 'Gebuehr vorab zahlen')."),
    ("autoritaet_marke", 1,
     r"(microsoft|apple|amazon|paypal|google|netflix|dhl|ups|fedex|hermes|dpd|gls|zoll|finanzamt"
     r"|bundespolizei|polizei|irs|tax (office|refund|agency)|ihre bank|sparkasse|volksbank|commerzbank"
     r"|postbank|\bdkb\b|\bing\b|comdirect)\b.{0,45}"
     r"(konto|sicherheit|verify|bestaetig|zahlung|paket|sendung|refund|rueckerstattung|gesperrt|verifizier)",
     "Gibt sich als bekannte Firma/Behoerde aus und verlangt etwas (Marke + Konto/Paket/Zahlung)."),
    ("notlage_romance", 1,
     r"(ich liebe dich|i love you).{0,80}(geld|money|help|hilfe|western union)"
     r"|(festsitzen|festsitze|gestrandet|stuck|stranded).{0,45}(geld|money|flug|ticket|hotel)"
     r"|notfall.{0,30}(geld|ueberweis|senden)|need (money|help) (urgently|asap|now)|brauche dringend geld",
     "Gefuehls-/Notlagen-Masche (Liebe, 'im Ausland gestrandet', 'brauche dringend Geld')."),
    ("link_draengen", 1,
     r"klick\w*\s*(hier|den link|auf den link|unten)|click\s+(here|the link|below)"
     r"|folge dem link|open the link|hier (anmelden|verifizieren|bestaetigen)|log ?in (here|unter)"
     r"|jetzt (anmeld\w*|verifizier\w*|bestaetig\w*|freischalt\w*) (unter|hier|ueber)",
     "Draengt, auf einen Link zu klicken ('klicke hier', 'jetzt anmelden unter ...')."),
    ("anhang", 1,
     r"(oeffn|open)\w*\b.{0,15}(anhang|attachment|datei|file|dokument)|siehe anhang|see attachment"
     r"|attached (invoice|document|file|form)|rechnung im anhang|im anhang.{0,15}(oeffn\w*|rechnung)",
     "Draengt, einen Anhang zu oeffnen - Anhaenge aus unerwarteten Nachrichten nie oeffnen."),
    ("unpersoenlich", 1,
     r"sehr geehrter? (kunde|nutzer|kundin|damen und herren)|dear (customer|user|valued|account holder)"
     r"|lieber (kunde|nutzer)|hallo kunde",
     "Unpersoenliche Anrede ('Sehr geehrter Kunde') statt deines Namens - bei Phishing ueblich."),
]
_KOMPILIERT = [(s, g, re.compile(m, re.IGNORECASE | re.DOTALL), e) for (s, g, m, e) in _SIGNALE]

# Gezielte Tipps, wenn ein bestimmtes Signal auftaucht.
_TIPP = {
    "code_otp": "Niemand Serioeses (auch nicht Bank oder Support) fragt nach deinem Einmalcode/TAN.",
    "zahlung_ungewoehnlich": "Bezahlung per Gutscheinkarte/Krypto/Western Union ist praktisch immer Betrug.",
    "zugangsdaten": "Logge dich nur ueber die selbst getippte, bekannte Adresse ein - nie ueber den Link.",
    "gewinn_erbe": "Fuer einen echten Gewinn musst du nie vorab 'Gebuehren' zahlen.",
}


def pruefe(text: str) -> dict:
    """Eine Nachricht grob auf Betrugs-/Phishing-Signale pruefen.

    Rueckgabe: {
      stufe: 'ok' | 'verdaechtig' | 'warnung',
      punkte: int,
      signale: [ {schluessel, erklaerung} ... ],   # was aufgefallen ist
      links:   [ {url, domain, stufe, gruende, kurz_url} ... ],
      tipps:   [str, ...],                          # konkrete Ratschlaege
      rat:     str                                  # kurzer Gesamt-Rat
    }
    NUR eine Einschaetzung, KEINE Garantie.
    """
    roh = str(text or "")
    norm = _normalisieren(roh)
    punkte = 0
    signale: list[dict] = []
    schluessel_gesehen: set[str] = set()
    for schluessel, gewicht, muster, erklaerung in _KOMPILIERT:
        if muster.search(norm):
            punkte += gewicht
            signale.append({"schluessel": schluessel, "erklaerung": erklaerung})
            schluessel_gesehen.add(schluessel)

    links = links_finden(roh)
    for link in links:
        if link["stufe"] == "vorsicht":
            punkte += 2
            signale.append({"schluessel": "link",
                            "erklaerung": f"Auffaelliger Link ({link['domain']}): "
                                          + (link["gruende"][0] if link["gruende"] else "Warnsignale in der Adresse.")})
        elif link["kurz_url"]:
            punkte += 1
    if _IP_URL.search(roh):
        punkte += 2
        signale.append({"schluessel": "ip_link",
                        "erklaerung": "Link zeigt auf eine nackte IP-Adresse statt auf einen Namen - sehr untypisch."})

    stufe = "warnung" if punkte >= 4 else ("verdaechtig" if punkte >= 2 else "ok")

    tipps: list[str] = [_TIPP[s] for s in ("code_otp", "zahlung_ungewoehnlich", "zugangsdaten", "gewinn_erbe")
                        if s in schluessel_gesehen]
    if stufe != "ok":
        tipps.append("Im Zweifel beim echten Anbieter nachfragen - ueber einen selbst gesuchten Weg, "
                     "nie ueber Link/Nummer/Antwort aus der Nachricht.")

    if stufe == "warnung":
        rat = ("Sieht stark nach Betrug/Phishing aus. Nicht klicken, nichts ausfuellen, nicht antworten, "
               "keine Codes/Passwoerter/Zahlungen. Loeschen oder melden.")
    elif stufe == "verdaechtig":
        rat = ("Einige Warnsignale - vorsichtig sein. Links/Anhaenge nicht oeffnen, nichts Vertrauliches "
               "schicken, ohne es ueber einen eigenen Weg geprueft zu haben.")
    else:
        rat = ("Keine typischen Betrugs-Signale gefunden - das ist aber keine Garantie. Bei Geld, "
               "Passwoertern oder Codes trotzdem wachsam bleiben.")

    return {"stufe": stufe, "punkte": punkte, "signale": signale, "links": links,
            "tipps": tipps, "rat": rat}
