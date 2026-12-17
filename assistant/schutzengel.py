"""Schutzengel: eine einheitliche Betrugs- und Scam-Pruefung fuer Mails, SMS, Anrufe und Chat-Nachrichten.

Baut auf assistant/scam_warnung.py (Text-Heuristik + Link-Einschaetzung) auf, ohne es zu aendern, und ergaenzt:
- Absender: genannte Marke passt nicht zur Absender-Domain ("PayPal" von paypa1-service.xyz), nachgemachte
  Domains (paypa1, amaz0n, rnicrosoft, Sonderzeichen), Display-Name-Taeuschung (fremde Adresse im Anzeigenamen,
  "Kundenservice"/"Geschaeftsfuehrer" ueber eine private Freemail-Adresse), Firma schreibt von einer Handynummer;
- Druck/Frist/Drohung, Zahlungs-/Gutschein-/Krypto-Aufforderungen, Abfrage von TAN/PIN/Passwort/Kartendaten;
- Anruf-Maschen aus einem Gespraechs-Transkript: Enkeltrick, falscher Polizist, Microsoft-/Technik-Support,
  Bank-Sicherheitsabteilung, Schockanruf, Behoerden-Bandansage; dazu "Hallo Mama, neue Nummer";
- Rufnummern: unterdrueckt, Auslandsvorwahl bei angeblich deutscher Bank/Behoerde, Ping-Anruf-Vorwahlen,
  "110" im Display (die echte Polizei ruft nie mit 110 an).

Der Waechter (bei_neuer_nachricht) prueft jede neu ankommende Nachricht, merkt sich Warnungen in
<root>/data/schutzengel.json - nur Ausschnitt + Gruende, NIE den vollstaendigen Text - und gibt die Warnung zurueck.
Einstellbar: an/aus, an/aus je Art, Empfindlichkeit, ab welcher Stufe gemerkt wird.

NUR warnen: nichts wird geklickt, beantwortet, geloescht oder angerufen. Heuristik, KEINE Garantie.
"""
from __future__ import annotations

import email.utils
import hashlib
import json
import os
import re
import threading
from datetime import datetime
from pathlib import Path

from . import scam_warnung

ARTEN = ("mail", "sms", "anruf", "chat")
STUFEN = ("unbedenklich", "vorsicht", "gefaehrlich")
# Empfindlichkeit -> (ab Punkten "vorsicht", ab Punkten "gefaehrlich")
EMPFINDLICHKEITEN = {"niedrig": (4, 8), "normal": (3, 6), "hoch": (2, 4)}

_ART_ALIAS = {
    "mail": "mail", "email": "mail", "e-mail": "mail", "e_mail": "mail",
    "sms": "sms", "mms": "sms", "textnachricht": "sms",
    "anruf": "anruf", "telefon": "anruf", "call": "anruf", "telefonat": "anruf", "anrufbeantworter": "anruf",
    "chat": "chat", "whatsapp": "chat", "telegram": "chat", "signal": "chat", "dm": "chat", "messenger": "chat",
    "discord": "chat", "nachricht": "chat",
}

_UMLAUT = {"\u00e4": "ae", "\u00f6": "oe", "\u00fc": "ue", "\u00df": "ss"}


def _norm(text) -> str:
    """Kleinschrift + Umlaute als ae/oe/ue/ss, Leerraum zusammengefasst (die Muster stehen in ASCII)."""
    s = str(text or "").lower()
    for k, v in _UMLAUT.items():
        s = s.replace(k, v)
    s = s.replace("\u2019", "'").replace("\u00a0", " ")
    return re.sub(r"[ \t]+", " ", s)


def art_normalisieren(art) -> str:
    return _ART_ALIAS.get(_norm(art).strip(), "chat")


# ================================================================== Marken und ihre echten Domains
# legit: echte Domains (Subdomains zaehlen mit, z.B. mail.paypal.de). regional: Namensteile echter Regional-Domains
# (sparkasse-hannover.de). token: Wort, das in nachgemachten Domains steckt. gross=True: die Marke nur mit
# Grossbuchstaben im Original erkennen (UPS/ING sind sonst normale Woerter).
_MARKEN: list[dict] = [
    {"name": "PayPal", "muster": r"\bpaypal\b", "token": "paypal", "art": "zahlung",
     "legit": ("paypal.com", "paypal.de", "paypal.at", "paypal.ch", "paypalobjects.com")},
    {"name": "Amazon", "muster": r"\bamazon\b", "token": "amazon", "art": "firma",
     "legit": ("amazon.de", "amazon.com", "amazon.at", "amazon.co.uk", "amazon.fr", "amazon.it", "amazon.es",
               "amazon.nl", "media-amazon.com", "ssl-images-amazon.com")},
    {"name": "Apple", "muster": r"\bapple\b|apple-?id\b|\bicloud\b|\bitunes\b", "token": "apple", "art": "firma",
     "legit": ("apple.com",)},
    {"name": "Microsoft", "muster": r"\bmicrosoft\b|\boffice ?365\b|\bmicrosoft ?365\b|\bonedrive\b",
     "token": "microsoft", "art": "firma",
     "legit": ("microsoft.com", "microsoftonline.com", "office.com", "office365.com", "onedrive.com")},
    {"name": "Google", "muster": r"\bgoogle\b|\bgmail\b|\byoutube\b", "token": "google", "art": "firma",
     "legit": ("google.com", "google.de", "youtube.com", "googleusercontent.com", "gstatic.com", "googleapis.com")},
    {"name": "Netflix", "muster": r"\bnetflix\b", "token": "netflix", "art": "firma", "legit": ("netflix.com",)},
    {"name": "Spotify", "muster": r"\bspotify\b", "token": "spotify", "art": "firma", "legit": ("spotify.com",)},
    {"name": "eBay", "muster": r"\bebay\b|\bkleinanzeigen\b", "token": "ebay", "art": "firma",
     "legit": ("ebay.de", "ebay.com", "ebay.at", "ebayimg.com", "kleinanzeigen.de", "ebay-kleinanzeigen.de")},
    {"name": "DHL", "muster": r"\bdhl\b|\bdeutsche post\b", "token": "dhl", "art": "paket",
     "legit": ("dhl.de", "dhl.com", "deutschepost.de", "dpdhl.com")},
    {"name": "Hermes", "muster": r"\bhermes\b", "token": "hermes", "art": "paket",
     "legit": ("myhermes.de", "hermes-europe.de", "hermesworld.com", "hermes.com")},
    {"name": "DPD", "muster": r"\bdpd\b", "token": "dpd", "art": "paket", "legit": ("dpd.de", "dpd.com")},
    {"name": "GLS", "muster": r"\bgls\b", "token": "gls", "art": "paket",
     "legit": ("gls-group.eu", "gls-group.com", "gls-pakete.de", "gls.de")},
    {"name": "UPS", "muster": r"\bUPS\b", "gross": True, "token": "ups", "art": "paket", "legit": ("ups.com",)},
    {"name": "FedEx", "muster": r"\bfedex\b", "token": "fedex", "art": "paket", "legit": ("fedex.com",)},
    {"name": "Sparkasse", "muster": r"\bsparkasse\b|\bpushtan\b", "token": "sparkasse", "art": "bank",
     "regional": ("sparkasse", "haspa", "ksk", "ssk", "spk", "kreissparkasse", "stadtsparkasse"),
     "legit": ("sparkasse.de", "s-finanzgruppe.de", "haspa.de")},
    {"name": "Volksbank", "muster": r"\bvolksbank\b|\braiffeisenbank\b|\bvr-?bank\b", "token": "volksbank",
     "art": "bank", "regional": ("volksbank", "vrbank", "vr-bank", "raiffeisen", "raiba"),
     "legit": ("vr.de", "atruvia.de")},
    {"name": "Commerzbank", "muster": r"\bcommerzbank\b", "token": "commerzbank", "art": "bank",
     "legit": ("commerzbank.de", "commerzbank.com")},
    {"name": "Deutsche Bank", "muster": r"\bdeutsche bank\b", "token": "deutschebank", "art": "bank",
     "legit": ("deutsche-bank.de", "db.com")},
    {"name": "Postbank", "muster": r"\bpostbank\b", "token": "postbank", "art": "bank", "legit": ("postbank.de",)},
    {"name": "ING", "muster": r"\bING\b|ING-DiBa", "gross": True, "token": "ing", "art": "bank",
     "legit": ("ing.de", "ing.com", "ing-diba.de")},
    {"name": "DKB", "muster": r"\bdkb\b", "token": "dkb", "art": "bank", "legit": ("dkb.de",)},
    {"name": "comdirect", "muster": r"\bcomdirect\b", "token": "comdirect", "art": "bank", "legit": ("comdirect.de",)},
    {"name": "N26", "muster": r"\bn26\b", "token": "n26", "art": "bank", "legit": ("n26.com",)},
    {"name": "Consorsbank", "muster": r"\bconsorsbank\b", "token": "consorsbank", "art": "bank",
     "legit": ("consorsbank.de",)},
    {"name": "Targobank", "muster": r"\btargobank\b", "token": "targobank", "art": "bank", "legit": ("targobank.de",)},
    {"name": "Visa", "muster": r"\bvisa\b", "token": "visa", "art": "bank", "legit": ("visa.com", "visa.de")},
    {"name": "Mastercard", "muster": r"\bmastercard\b", "token": "mastercard", "art": "bank",
     "legit": ("mastercard.com", "mastercard.de")},
    {"name": "Klarna", "muster": r"\bklarna\b", "token": "klarna", "art": "zahlung", "legit": ("klarna.com", "klarna.de")},
    {"name": "Telekom", "muster": r"\btelekom\b", "token": "telekom", "art": "firma",
     "legit": ("telekom.de", "telekom.com")},
    {"name": "Vodafone", "muster": r"\bvodafone\b", "token": "vodafone", "art": "firma",
     "legit": ("vodafone.de", "vodafone.com")},
    {"name": "O2", "muster": r"\bo2\b|\btelefonica\b", "token": "o2", "art": "firma",
     "legit": ("o2online.de", "o2.de", "telefonica.de")},
    {"name": "1&1", "muster": r"1&1|\b1und1\b", "token": "1und1", "art": "firma",
     "legit": ("1und1.de", "1and1.com", "ionos.de")},
    {"name": "Zoll", "muster": r"\bzoll\b", "token": "zoll", "art": "behoerde", "legit": ("zoll.de", "zoll-auktion.de")},
    {"name": "Finanzamt", "muster": r"\bfinanzamt\b|\belster\b|\bbzst\b", "token": "finanzamt", "art": "behoerde",
     "legit": ("elster.de", "bzst.de", "bund.de")},
    {"name": "Polizei", "muster": r"\bpolizei\b|\bbundeskriminalamt\b|\bbka\b|\beuropol\b|\binterpol\b",
     "token": "polizei", "art": "behoerde", "regional": ("polizei", "bundespolizei"),
     "legit": ("bka.de", "polizei.de", "europol.europa.eu")},
    {"name": "Rundfunkbeitrag", "muster": r"\brundfunkbeitrag\b|\bbeitragsservice\b|\bgez\b",
     "token": "rundfunkbeitrag", "art": "behoerde", "legit": ("rundfunkbeitrag.de",)},
    {"name": "Adobe", "muster": r"\badobe\b", "token": "adobe", "art": "firma",
     "legit": ("adobe.com", "adobesign.com", "echosign.com")},
    {"name": "Dropbox", "muster": r"\bdropbox\b", "token": "dropbox", "art": "firma",
     "legit": ("dropbox.com", "dropboxmail.com", "dropboxusercontent.com")},
    {"name": "Facebook/Instagram/WhatsApp", "muster": r"\binstagram\b|\bfacebook\b|\bwhatsapp\b", "token": "facebook",
     "art": "firma", "legit": ("instagram.com", "facebook.com", "facebookmail.com", "meta.com", "whatsapp.com")},
    {"name": "Booking.com", "muster": r"\bbooking\.com\b", "token": "booking", "art": "firma",
     "legit": ("booking.com",)},
    {"name": "Deutsche Bahn", "muster": r"\bdeutsche bahn\b", "token": "bahn", "art": "firma",
     "legit": ("bahn.de", "deutschebahn.com")},
    {"name": "ADAC", "muster": r"\badac\b", "token": "adac", "art": "firma", "legit": ("adac.de",)},
]
for _m in _MARKEN:
    _m["_re"] = re.compile(_m["muster"]) if _m.get("gross") else re.compile(_m["muster"], re.IGNORECASE)

# Kurze oder alltaegliche Woerter: in einer Domain nur als eigener Teil (dhl-paket.top), und ohne Nennung der Marke
# nur zusammen mit typischen Lockwoertern - sonst traefe "ing" jedes Ingenieurbuero.
_KURZE_TOKEN = {"dhl", "ups", "dpd", "gls", "ing", "dkb", "n26", "o2", "adac", "zoll", "visa", "bahn", "apple",
                "booking", "hermes"}
_LOCKWORT_DOMAIN = re.compile(r"sicher|secur|verif|support|kunden|service|login|logon|update|konto|account|"
                              r"banking|pushtan|freigabe|check|hilfe|help|portal|alert|paket|sendung|zustell|track|"
                              r"liefer|parcel|delivery|diba|bank|tan\b|zahlung|pay|refund|erstattung|id-")

_FREEMAIL = {
    "gmail.com", "googlemail.com", "gmx.de", "gmx.net", "gmx.at", "gmx.ch", "gmx.com", "web.de", "yahoo.com",
    "yahoo.de", "ymail.com", "outlook.com", "outlook.de", "hotmail.com", "hotmail.de", "live.com", "live.de",
    "msn.com", "aol.com", "aol.de", "icloud.com", "me.com", "mac.com", "t-online.de", "freenet.de", "mail.de",
    "posteo.de", "mailbox.org", "proton.me", "protonmail.com", "yandex.com", "yandex.ru", "mail.ru", "email.de",
    "online.de", "arcor.de", "gmx.org", "zoho.com", "tutanota.com", "tuta.io",
}
# Anzeigenamen, die nach Firma/Amt klingen - ueber eine private Freemail-Adresse verdaechtig.
_FIRMEN_NAME = re.compile(
    r"kundenservice|kundendienst|kundenbetreuung|support|service-?team|sicherheit|security|verwaltung|buchhaltung|"
    r"rechnungsabteilung|abrechnung|helpdesk|it-?abteilung|administrator|\badmin\b|postmaster|zustellung|"
    r"geschaeftsfuehr|\bceo\b|\bchef\b|vorstand|personalabteilung|\bhr\b|\bteam\b|\bbank\b|versand|paketdienst|"
    r"inkasso|anwalt|kanzlei|behoerde|\bamt\b|polizei")
# Woerter in einer angeblich regionalen Bank-/Polizei-Domain, die dort nichts zu suchen haben.
_VERDAECHTIG_IN_DOMAIN = re.compile(r"sicher|secur|verif|support|kunden|service|login|logon|update|konto|account|"
                                    r"online-?banking|pushtan|freigabe|aktiv|check|hilfe|help|portal|alert|info24")

_ERSATZ = str.maketrans({"0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s",
                         "|": "l"})

# Die Nachricht spricht DICH als Kunden an ("Ihr Konto", "Deine Sendung") - erst dann gilt eine Marke im Betreff
# oder SMS-Text als "so stellt sich der Absender vor" (und nicht als blosse Erwaehnung im Newsletter).
_DEIN_KONTO = re.compile(
    r"\b(ihr|ihre|ihren|ihrem|ihres|dein|deine|deinen|deinem|deines|your|sehr geehrte\w*|liebe\w* kund\w*)\b.{0,40}"
    r"(konto|account|sendung|paket|zahlung|rechnung|sicherheit|mitgliedschaft|abo|karte|zugang|bestellung|lieferung|"
    r"kundennummer|apple-?id|profil|daten|verifizierung|bestaetigung|sperr|refund|erstattung|online-?banking|pushtan|"
    r"vertrag|tarif|guthaben|punkte|gewinn|steuer|beitrag)", re.DOTALL)


def _absender_zerlegen(absender: str) -> tuple[str, str]:
    """'Name <adresse>' -> (Name, adresse). Auch wenn im Namen selbst eine Adresse steht - genau dann gibt
    email.utils.parseaddr (seit der strengen Pruefung) leer zurueck, und das ist ein typischer Taeuschungstrick."""
    roh = str(absender or "").strip()
    m = re.match(r"^\s*(.*?)\s*<\s*([^<>\s]+@[^<>\s]+)\s*>\s*$", roh, re.DOTALL)
    if m:
        return m.group(1).strip().strip('"').strip("'").strip(), m.group(2).strip()
    name, adresse = email.utils.parseaddr(roh)
    if not adresse and "@" in roh:
        treffer = re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", roh)
        adresse = treffer[-1] if treffer else ""
    return name, adresse


def _domain_von_adresse(adresse: str) -> str:
    a = str(adresse or "").strip().lower()
    return a.rsplit("@", 1)[-1].strip(" >.") if "@" in a else ""


def _ist_legit(marke: dict, domain: str) -> bool:
    d = str(domain or "").lower().strip(".")
    if not d:
        return False
    for echt in marke.get("legit", ()):
        if d == echt or d.endswith("." + echt):
            return True
    regional = marke.get("regional")
    if regional and d.endswith(".de") and not _VERDAECHTIG_IN_DOMAIN.search(d):
        # z.B. sparkasse-hannover.de, ksk-koeln.de, volksbank-mittelhessen.de, polizei.nrw.de
        return any(re.search(r"(^|[.-])" + re.escape(t) + r"[a-z0-9-]*\.", d) for t in regional)
    return False


def _entstellt(domain: str) -> str:
    """So lesen, wie ein Mensch eine Domain liest: paypa1 -> paypal, amaz0n -> amazon, rnicrosoft -> microsoft."""
    d = str(domain or "").lower().translate(_ERSATZ)
    return d.replace("rn", "m").replace("vv", "w")


def _ahmt_nach(domain: str, marke: dict, genannt: bool = False) -> bool:
    """Steckt die Marke (auch verfremdet) in einer Domain, die NICHT ihr gehoert?
    genannt: die Nachricht nennt diese Marke selbst (dann reicht bei kurzen Namen der Namensteil allein)."""
    d = str(domain or "").lower().strip(".")
    if not d or _ist_legit(marke, d):
        return False
    token = marke["token"]
    for kandidat, tok in ((d, token), (_entstellt(d), _entstellt(token))):
        if token in _KURZE_TOKEN or len(token) <= 3:
            if re.search(r"(^|[.-])" + re.escape(tok) + r"([.-]|$)", kandidat) and (
                    genannt or _LOCKWORT_DOMAIN.search(kandidat)):
                return True
        elif tok in kandidat.replace("-", "").replace(".", ""):
            return True
    return False


def _marken_in(text_roh: str) -> list[dict]:
    return [m for m in _MARKEN if m["_re"].search(text_roh or "")]


def _nicht_ascii(domain: str) -> bool:
    return any(ord(c) > 127 for c in str(domain or "")) or "xn--" in str(domain or "").lower()


# ================================================================== Rufnummern
_UNTERDRUECKT = {"", "unbekannt", "anonym", "anonymous", "unterdrueckt", "unterdrueckte nummer", "private",
                 "privat", "restricted", "unknown", "withheld", "keine rufnummer", "nicht verfuegbar", "no caller id",
                 "rufnummer unterdrueckt", "nummer unterdrueckt"}
# Vorwahlen, vor denen bei Lock-/Ping-Anrufen ("einmal klingeln, Rueckruf ist teuer") oft gewarnt wird.
PING_VORWAHLEN = ("+216", "+222", "+223", "+224", "+225", "+226", "+231", "+232", "+234", "+242", "+243", "+252",
                  "+257", "+261", "+269", "+373", "+381", "+870", "+881", "+882", "+883")
_SONDER_DE = ("+49900", "+49137", "+49180", "+49190", "+4911")


def nummer_einschaetzen(nummer) -> dict:
    """Eine Rufnummer grob einordnen. Ergebnis: roh, unterdrueckt, e164 (oder None), ausland, vorwahl,
    ping (bekannte Lock-Anruf-Vorwahl), sonder (teure Sonderrufnummer), polizei_110 ("110" im Display)."""
    roh = str(nummer if nummer is not None else "").strip()
    n = _norm(roh).strip()
    erg = {"roh": roh, "unterdrueckt": False, "e164": None, "ausland": False, "vorwahl": "", "ping": False,
           "sonder": False, "polizei_110": False}
    if n in _UNTERDRUECKT:
        erg["unterdrueckt"] = True
        return erg
    ziffern = re.sub(r"[\s\-/().]", "", n)
    if not re.fullmatch(r"\+?\d{2,17}", ziffern):
        return erg
    if ziffern.startswith("00"):
        ziffern = "+" + ziffern[2:]
    elif ziffern.startswith("0"):
        ziffern = "+49" + ziffern[1:]
    elif not ziffern.startswith("+"):
        erg["polizei_110"] = ziffern == "110"          # Kurznummer im Display
        return erg
    erg["e164"] = ziffern
    if ziffern.startswith("+49"):
        national = ziffern[3:]
        erg["polizei_110"] = national.endswith("110") and len(national) <= 8   # z.B. 0221 110 (gefaelscht)
        erg["sonder"] = ziffern.startswith(_SONDER_DE)
    else:
        erg["ausland"] = True
        erg["ping"] = ziffern.startswith(PING_VORWAHLEN)
        erg["vorwahl"] = next((v for v in PING_VORWAHLEN if ziffern.startswith(v)), "") or _landesvorwahl(ziffern)
    return erg


def _landesvorwahl(e164: str) -> str:
    """Grobe Landesvorwahl (+1, +44, +371 ...) fuer die Anzeige."""
    if e164.startswith(("+1", "+7")):
        return e164[:2]
    zwei = e164[:3]
    if zwei in ("+20", "+27", "+30", "+31", "+32", "+33", "+34", "+36", "+39", "+40", "+41", "+43", "+44", "+45",
                "+46", "+47", "+48", "+51", "+52", "+53", "+54", "+55", "+56", "+57", "+58", "+60", "+61", "+62",
                "+63", "+64", "+65", "+66", "+81", "+82", "+84", "+86", "+90", "+91", "+92", "+93", "+94", "+95",
                "+98"):
        return zwei
    return e164[:4]


def _sieht_aus_wie_nummer(text: str) -> bool:
    return bool(re.fullmatch(r"\s*\+?[\d\s\-/().]{5,22}\s*", str(text or "")))


# ================================================================== Text-Muster (auf normalisiertem Text)
def _re(muster: str) -> re.Pattern:
    return re.compile(muster, re.IGNORECASE | re.DOTALL)


# Saetze, die ausdruecklich SCHUETZEN ("Teile diesen Code mit niemandem", "Wir fragen nie nach Ihrem Passwort") -
# die zaehlen nicht als Datenabfrage. Steht im selben Satz eine Aufforderung ("geben Sie ... ein"), gilt das nicht.
_SCHUTZHINWEIS = _re(
    r"(niemals|\bnie\b|niemandem|keinesfalls|auf keinen fall|nicht an dritte)\b.{0,50}"
    r"(weitergeb|weiterzugeb|weiter\b|preisgeb|herausgeb|teil|nenn|mitteil|frag|anrufen|per (e-?)?mail|telefonisch)"
    r"|(teil|gib|geben|nenn|verrat)\w*\b.{0,40}\b(niemandem|niemals|nie)\b"
    r"|never share|do not share|don'?t share|will never ask|werden sie (nie|niemals)\b.{0,40}(frag|auffordern|bitten)")
_AUFFORDERUNG_IM_SATZ = _re(r"\bgeben sie\b.{0,50}\bein\b|ein(zu)?geben|bestaetigen sie|verifizieren sie|"
                            r"klicken sie|aktualisieren sie|nennen sie (mir|uns)")

_DATEN_WAS = (r"(\btan\b|pushtan|\bmtan\b|smstan|chiptan|\bpin\b|passwort|kennwort|zugangsdaten|anmeldedaten|"
              r"login-?daten|online-?banking-?(daten|zugang)|kreditkarten?(daten|nummer)?|kartennummer|kartendaten|"
              r"\bcvc\b|\bcvv\b|pruefziffer|pruefnummer|sicherheitscode|bestaetigungscode|freigabecode|"
              r"verifizierungscode|einmalcode|einmalpasswort|\botp\b|sms-?code|ausweis(daten|nummer|foto)?|"
              r"personalausweis|bankdaten|kontodaten|\biban\b|zahlungsdaten|zahlungsinformationen|zahlungsmethode|"
              r"kontoinformationen|persoenlichen daten|identitaet|password|credentials|card (number|details)|"
              r"billing (details|information)|payment (details|method|information)|account details|login details|"
              r"security code|social security)")
_DATEN_KERN = _DATEN_WAS[1:-1]
_DATEN_TUN_IMP = (r"(bestaetigen|verifizieren|aktualisieren|geben|nennen|teilen|senden|schicken|uebermitteln|"
                  r"hinterlegen|ergaenzen|eingeben|angeben|mitteilen|durchgeben|freigeben|abgleichen)")
_DATEN_ANFRAGE = _re(
    _DATEN_TUN_IMP + r"\s+(sie|du)\b.{0,45}" + _DATEN_WAS
    + r"|\b(muessen|musst|sollten|solltest)\s+(sie|du)\b.{0,45}" + _DATEN_WAS
    + r"|\bbitte\b.{0,45}" + _DATEN_WAS + r".{0,40}\b(ein(zu)?geben|an(zu)?geben|bestaetigen|verifizieren|"
      r"aktualisieren|mit(zu)?teilen|nennen|durch(zu)?geben|hinterlegen|freigeben)"
    + r"|(kannst|koenntest|koennten|kannste)\s+(du|sie)\s+(mir|uns)\b.{0,45}(" + _DATEN_KERN + r"|\bcodes?\b)"
    + r"|(schick|send|nenn|sag|gib|geb|les|teil)\w*\s+((sie|du)\s+)?(mir|uns)\b.{0,40}(" + _DATEN_KERN
    + r"|\bcodes?\b)"
    + r"|" + _DATEN_WAS + r".{0,30}\b(ist |sind |wird |werden )?(erforderlich|notwendig|benoetigt)"
    + r"|(verify|confirm|update|enter|provide)\s+(your|the)\b.{0,30}(password|credentials|card|\bpin\b|billing|"
      r"payment|login|identity|account details)"
    + r"|(share|send|give|tell|read)\s+(me|us)\b.{0,30}(code|otp|\bpin\b|password)"
    + r"|(share|send)\s+(your|the)\s+(code|otp|pin|password)"
    + r"|\b(mir|uns)\s+((die|den|das|deine?n?|ihre?n?)\s+)?(" + _DATEN_KERN + r"|codes?)\b.{0,25}"
      r"(schick|send|geben|nennen|sagen|durchgeben|vorlesen|weiterleiten|zukommen)")

_DRUCK = _re(
    r"innerhalb (von |der naechsten )?\d+\s*(stunden|std\.?|tagen|minuten)|bis spaetestens|noch heute|heute noch|"
    r"umgehend|unverzueglich|\bsofort\b|letzte (mahnung|warnung|erinnerung|aufforderung|chance)|"
    r"frist (laeuft|endet)|\bdringend\b|so schnell wie moeglich|within \d+ (hours|days)|immediately|\burgent\b|"
    r"act now|expires? (today|soon)")
_DROHUNG = _re(
    r"(konto|karte|zugang|account|apple-?id|profil|postfach|online-?banking|mitgliedschaft|sendung|paket)\b.{0,35}"
    r"(gesperrt|sperrung|deaktiviert|eingeschraenkt|geloescht|loeschung|geschlossen|blockiert|suspend|locked|"
    r"zurueckgesendet|vernichtet|eingezogen)"
    r"|(sperrung|loeschung|schliessung)\b.{0,30}(vermeiden|verhindern|droht)"
    r"|(andernfalls|anderenfalls|ansonsten)\b.{0,60}(sperr|loesch|gebuehr|kosten|mahn|inkasso|rechtlich|anwalt|polizei|"
    r"verfall|deaktivier|geschlossen|eingeschraenkt|gekuendigt)"
    r"|rechtliche schritte|pfaendung|haftbefehl|strafanzeige|anzeige gegen sie|gerichtsvollzieher|"
    r"zwangsvollstreckung|ihre festnahme|verhaftet werden|your account (will be|has been) (suspended|locked|closed)")
_GUTSCHEIN_KRYPTO = _re(
    r"(kauf|besorg|hol)\w*\b.{0,50}(gutschein|guthabenkarte|geschenkkarte|paysafe|google[ -]?play|itunes|"
    r"apple ?(gift|karte|guthaben)|steam|amazon.?(karte|gutschein)|gift ?cards?)"
    r"|(gutschein|guthaben|geschenk|paysafe|google[ -]?play|itunes|steam)[\w-]*\b.{0,80}\b(mir|uns|an mich|an uns)\b"
    r".{0,40}(codes?|nummer|\bpin\b|foto|schick|send|durchgeb|nenn|abfotograf)"
    r"|(gutschein|guthaben|geschenk|google[ -]?play|itunes|steam|apple|paysafe)[\w-]*(karte|card)\w*\b.{0,60}"
    r"(kauf|besorg|hol)\w*"
    r"|(zahl|ueberweis|send|schick|einzahl|transferier|invest|pay|transfer)\w*\b.{0,50}"
    r"(bitcoin|\bbtc\b|krypto|crypto|\busdt\b|tether|ethereum|\beth\b|wallet)"
    r"|(bitcoin|\bbtc\b|krypto|crypto|usdt|wallet)-?(adresse|automat|address)"
    r"|western union|moneygram|ria money|paysafecard")
_WERTSACHE = r"(bargeld|\bgeld\b|\bgold\b|goldbarren|schmuck|wertsachen|ersparnisse)"
_BARGELD_ABHOLEN = _re(
    _WERTSACHE + r".{0,60}(abhol|uebergeb|bereitleg|bereitstell|vor die tuer|in sicherheit|sicher verwahr|"
    r"mitgeben|aushaendig|abgeholt)"
    r"|(abhol|uebergeb|aushaendig)\w*\b.{0,40}" + _WERTSACHE
    + r"|(bote|kurier|kollege|mitarbeiter|freund|bekannter|notar|fahrer)\w*\b.{0,60}(holt\b.{0,25}\bab\b|abhol|"
      r"kommt\b.{0,25}(vorbei|holen))")
_GELD_BITTE = _re(
    r"(kannst|koenntest|koennten|kannste)\s+(du|sie)\b.{0,50}(ueberweis|bezahl|zahlen|auslegen|leihen|\bgeld\b|"
    r"vorstrecken|rechnung)"
    r"|(ueberweis|bezahl)\w*\b.{0,40}(fuer mich|\bmir\b)"
    r"|brauche\b.{0,30}(dringend |schnell |sofort )?(\bgeld\b|euro|\d[\d.]*\s*(\u20ac|euro|eur))"
    r"|(\bgeld\b|euro)\b.{0,30}(leihen|vorstrecken|auslegen)")
# Vorschuss-Masche: erst eine "Gebuehr" zahlen, dann gibt es angeblich Gewinn, Erbe, Kredit oder Paket.
_VORSCHUSS = _re(
    r"(gewonnen|gewinn|erbe|erbschaft|preisgeld|auszahlung|kredit|darlehen|rueckerstattung|erstattung|paket|"
    r"sendung)\w*\b.{0,200}(bearbeitungsgebuehr|freigabegebuehr|vorabgebuehr|notarkosten|gebuehr\w* vorab|"
    r"vorab\b.{0,30}(zahl|ueberweis|gebuehr)|vorkasse|processing fee|release fee|advance fee)"
    r"|(bearbeitungsgebuehr|freigabegebuehr|vorabgebuehr|notarkosten|processing fee|release fee)\b.{0,120}"
    r"(gewonnen|gewinn|erbe|erbschaft|auszahlung|kredit|darlehen)")
_TEURE_NUMMER = _re(r"(rufen sie|ruf|rueckruf|zurueckrufen|zurueck rufen|anrufen|melden sie sich|waehlen sie)\b.{0,50}"
                    r"(\+?49\s?900|\b0900|\b0137|\b0180|\b0190|\b118\s?\d{2})")
_PAKET = _re(r"\b(paket|sendung|lieferung|zustellung|zustellversuch|zollgebuehr|parcel|delivery|shipment)\w*")

# ------------------------------------------------------------------ Anruf-Maschen
_FAMILIE = _re(
    r"\b(oma|opa|omi|opi|mama|mami|papa|papi|mutti|vati|tante|onkel|enkel\w*|neffe|nichte|"
    r"(dein|deine|ihr|ihre) (sohn|tochter|enkel\w*|neffe|nichte|mann|frau|kind))\b")
_RATEN = _re(r"rate(n sie)?( mal)?,? wer|weisst du,? wer|wissen sie,? wer|erkennst du mich|kennst du mich (nicht )?mehr|"
             r"ich bin'?s\b|ich bins\b|hier ist (dein|deine) (enkel\w*|sohn|tochter|neffe|nichte)")
_GELD = _re(r"\bgeld\b|\beuro\b|\u20ac|\beur\b|bargeld|ueberweis|\bbank\b|abheben|tausend|kaution|notar|wohnung|"
            r"anzahlung|schulden|rechnung")
# Was einen Geld-Wunsch aus der Familie zum Enkeltrick macht: Geheimhaltung, grosse Summe, Notar/Kaution/Wohnung.
_ENKEL_MERKMAL = _re(r"niemandem\b.{0,20}(sagen|erzaehlen)|sag\w*\b.{0,30}\bnichts\b|nicht (der |dem )?(polizei|bank|"
                     r"mama|papa|anderen)\b.{0,15}(sagen|erzaehlen)|geheim|\d{1,3}\.\d{3}\s*(\u20ac|euro|eur)|"
                     r"\d{4,6}\s*(\u20ac|euro|eur)|tausend|notar|kaution|wohnung")
_NEUE_NUMMER = _re(r"(meine )?neue (handy)?nummer|handy\b.{0,20}(kaputt|defekt|ins wasser|verloren|gestohlen|ins klo)|"
                   r"alte nummer\b.{0,30}(geht nicht|loeschen|nicht mehr)|speicher\w*\b.{0,20}(diese|die|meine) "
                   r"(neue )?nummer|das ist meine neue")
_HALLO_ELTERN = _re(r"\b(hallo|hi|hey|huhu|liebe|lieber)\s+(mama|mami|mutti|papa|papi|vati|oma|opa|omi|opi)\b")

_POLIZEI_WORT = (r"(polizei|kriminalpolizei|\bkripo\b|kommissar|polizeibeamt|polizist|staatsanwalt|\bbka\b|\blka\b|"
                 r"bundeskriminalamt|landeskriminalamt|kriminalbeamt|ermittler)")
_POLIZEI = _re(_POLIZEI_WORT)
# Die Polizei stellt sich SELBST vor (und wird nicht nur erwaehnt, z.B. in einer Warnung vor der Masche).
_POLIZEI_SPRICHT = _re(r"(hier ist|hier spricht|spricht|ich bin|mein name ist|wir sind|ich rufe|wir rufen|this is|"
                       r"von der|vom|bei der)\b.{0,40}" + _POLIZEI_WORT
                       + r"|" + _POLIZEI_WORT + r"\w*\b.{0,30}\bhier\b"
                       + r"|\b(kriminal|ober|haupt)?kommissar\w*\s+[a-z]{3,}")
_POLIZEI_MASCHE = _re(
    _WERTSACHE + r"|tresor|schliessfach|in sicherheit bringen|sicher verwahr|kollege\w*\b.{0,40}(vorbei|kommt|abholen)|"
    r"(bankmitarbeiter|ihre bank|die bank)\b.{0,50}(beteiligt|bestochen|korrupt|bande|nicht (mehr )?sicher|unsicher)|"
    r"ihr(en)? name\w*\b.{0,40}(liste|gefunden)|liste\b.{0,40}(ihr|namen|adresse)")
_TECH_WER = _re(r"microsoft|windows|apple|google|techniker|technischer support|tech(nik|nical)?[- ]?support|"
                r"kundendienst|support-?team|it-?abteilung|sicherheitsteam|virenschutz|norton|mcafee|avast|telekom|"
                r"internetanbieter|router")
_FERNWARTUNG = _re(r"anydesk|teamviewer|quick ?support|quick ?assist|remotepc|ultraviewer|supremo|rustdesk|logmein|"
                   r"splashtop|fernwartung|fernzugriff|fernsteuer|remote ?(access|zugriff|desktop)|"
                   r"zugriff auf (ihren|deinen) (computer|rechner|pc|laptop)")
_TECH_PROBLEM = _re(r"(computer|rechner|\bpc\b|laptop|router|ip-?adresse|windows)\b.{0,50}(virus|viren|infiziert|gehackt|"
                    r"trojaner|schadsoftware|angegriffen|kompromittiert|fehlermeldung|meldet fehler|sicherheitsluecke)"
                    r"|(virus|viren|trojaner|hacker)\b.{0,50}(computer|rechner|\bpc\b|laptop)"
                    r"|lizenz\b.{0,30}(abgelaufen|ungueltig|gesperrt)"
                    r"|your (computer|pc)\b.{0,40}(virus|infected|hacked)")
_BANK = _re(r"\bbank\b|sparkasse|volksbank|raiffeisen|commerzbank|deutsche bank|postbank|\bing\b|\bdkb\b|comdirect|"
            r"\bn26\b|consors|targobank|kreditkarte|\bvisa\b|mastercard|paypal|online-?banking|sicherheitsabteilung|"
            r"betrugsabteilung|betrugspraevention|fraud|kartensperr")
_BANK_VORWAND = _re(r"(auffaellig|verdaechtig|unberechtigt|ungewoehnlich|fremd|betruegerisch|unbekannt)\w*\b.{0,35}"
                    r"(abbuchung|buchung|transaktion|ueberweisung|zahlung|aktivitaet|zugriff|anmeldung|login|umsaetze?|"
                    r"geraet)|sicherheitsabteilung|betrugsabteilung|hackerangriff")
_BANK_FORDERUNG = _re(
    r"(stornier|rueckbuch|rueckgaengig|zurueckhol|sperr|blockier|absicher|schuetz|aufhalt)\w*\b.{0,70}"
    r"(\btan\b|pushtan|freigabe|freigeben|\bapp\b|bestaetig|\bcode\b|\bpin\b|zugangsdaten)"
    r"|(\btan\b|pushtan|freigabe|\bcode\b|\bpin\b|zugangsdaten)\b.{0,50}(stornier|rueckbuch|nennen|durchgeben|vorlesen|"
    r"mitteilen|sagen)"
    r"|(sicheres|neues|sicherheits|treuhand)[- ]?konto|\bgeld\b.{0,30}(in sicherheit|umbuchen)"
    r"|(\bapp\b|auftrag|pushtan)\b.{0,25}(freigeben|bestaetigen)|(freigeben|bestaetigen) sie\b.{0,40}(\bapp\b|pushtan|auftrag)"
    r"|(karte|bankkarte|ec-?karte|kreditkarte)\b.{0,40}(abhol|bote|kurier|mitarbeiter)")
_SCHOCK = _re(r"\bunfall\b|verunglueckt|schwer verletzt|krankenhaus|intensivstation|ueberfahren|totgefahren|"
              r"angefahren|(jemanden|kind|frau|mann|person|fussgaenger\w*)\b.{0,25}(getoetet|ueberfahren|angefahren)|"
              r"festgenommen|verhaftet|untersuchungshaft|\bin haft\b|gefaengnis|operation\b.{0,30}(teuer|bezahl|kosten)")
_SCHOCK_GELD = _re(r"kaution|bargeld|\d{1,3}\.\d{3}|\d{4,6}\s*(\u20ac|euro|eur)|tausend|\bgold\b|schmuck|wertsachen|"
                   r"abhol|ueberweis|sofort\b.{0,30}(zahlen|bezahl|geld)")
_BANDANSAGE = _re(
    r"(europol|interpol|bundeskriminalamt|\bbka\b|bundespolizei|polizei|ministerium|staatsanwaltschaft|"
    r"\bzoll\b|finanzamt|bundesamt|bundeszentralamt)\b.{0,160}"
    r"(druecken sie|taste \d|identitaet\b.{0,40}(missbraucht|gestohlen|verwendet)|haftbefehl|"
    r"(ermittlungs)?verfahren gegen sie|ihre personalien)")
_TASTE_DRUECKEN = _re(r"druecken sie (die|jetzt)?\s*(taste )?(\d|eins|zwei|neun)\b|press (\d|one|nine)\b")


# ================================================================== Sammeln + Gewichten
_SCHWACH_AB = 2   # Gewicht 1 zaehlt nur, wenn es mindestens ein Signal mit Gewicht >= 2 gibt (reiner Verstaerker)


class _Sammler:
    """Je Kategorie nur EIN Grund (der staerkste) - nichts wird doppelt gezaehlt."""

    def __init__(self) -> None:
        self.kat: dict[str, tuple[int, str]] = {}

    def add(self, schluessel: str, gewicht: int, text: str) -> None:
        alt = self.kat.get(schluessel)
        if alt is None or gewicht > alt[0]:
            self.kat[schluessel] = (int(gewicht), text)

    def weg(self, schluessel: str) -> None:
        self.kat.pop(schluessel, None)

    def hat(self, schluessel: str) -> bool:
        return schluessel in self.kat

    def _stark(self) -> bool:
        return any(g >= _SCHWACH_AB for g, _ in self.kat.values())

    def punkte(self) -> int:
        stark = self._stark()
        return sum(g for g, _ in self.kat.values() if stark or g >= _SCHWACH_AB)

    def signale(self) -> list[dict]:
        stark = self._stark()
        aus = [{"schluessel": k, "gewicht": g, "text": t, "zaehlt": bool(stark or g >= _SCHWACH_AB)}
               for k, (g, t) in self.kat.items()]
        aus.sort(key=lambda s: -s["gewicht"])
        return aus


# scam_warnung-Signal -> (eigene Kategorie, Gewicht, Text). Bewusst etwas schwaecher als die eigenen, genaueren Muster.
_BASIS = {
    "dringlichkeit": ("druck", 1, "Macht Zeitdruck (\u201esofort\u201c, \u201eletzte Warnung\u201c) \u2013 ein typisches Druckmittel."),
    "zugangsdaten": ("daten", 2, "Will, dass du Konto-, Passwort- oder Zahlungsdaten \u201ebest\u00e4tigst\u201c."),
    "code_otp": ("daten", 2, "Es geht darum, einen Code, eine TAN oder PIN weiterzugeben."),
    "zahlung_ungewoehnlich": ("zahlung", 2, "Erw\u00e4hnt einen ungew\u00f6hnlichen Zahlweg (Gutscheinkarte, Krypto, "
                                            "Western Union)."),
    "gewinn_erbe": ("gewinn", 2, "Gewinn-, Erbschafts- oder Geb\u00fchren-Masche (\u201eerst zahlen, dann bekommen\u201c)."),
    "autoritaet_marke": ("marke", 1, "Gibt sich als bekannte Firma oder Beh\u00f6rde aus und will etwas von dir."),
    "notlage_romance": ("notlage", 2, "Gef\u00fchls- oder Notlagen-Masche (Liebe, \u201eim Ausland gestrandet\u201c, "
                                      "\u201ebrauche dringend Geld\u201c)."),
    "link_draengen": ("link_draengen", 1, "Dr\u00e4ngt dich, auf einen Link zu klicken."),
    "anhang": ("anhang", 1, "Dr\u00e4ngt dich, einen Anhang zu \u00f6ffnen."),
    "unpersoenlich": ("unpersoenlich", 1, "Unpers\u00f6nliche Anrede (\u201eSehr geehrter Kunde\u201c) statt deines Namens."),
}

_ART_WORT = {"mail": "diese E-Mail", "sms": "diese SMS", "anruf": "dieser Anruf", "chat": "diese Nachricht"}
_ART_DATIV = {"mail": "dieser E-Mail", "sms": "dieser SMS", "anruf": "diesem Anruf", "chat": "dieser Nachricht"}

_SCHON_PASSIERT = ("Falls du schon geklickt, Daten eingegeben oder bezahlt hast: Passwort sofort \u00fcber den echten Weg "
                   "\u00e4ndern, Bank anrufen (Sperr-Notruf 116 116) und Anzeige bei der Polizei erstatten.")


def _saetze_ohne_schutzhinweis(text: str) -> str:
    teile = re.split(r"(?<=[.!?\n])\s+", str(text or ""))
    behalten = []
    for t in teile:
        n = _norm(t)
        if _SCHUTZHINWEIS.search(n) and not _AUFFORDERUNG_IM_SATZ.search(n):
            continue
        behalten.append(t)
    return " ".join(behalten)


# ================================================================== Kern: pruefen
def pruefen(art, absender="", betreff="", text="", links=None, nummer=None, *, empfindlichkeit: str = "normal") -> dict:
    """Eine Nachricht (Mail/SMS/Anruf-Transkript/Chat) auf Betrug pruefen. Reine Textlogik, kein Netz.

    art: mail | sms | anruf | chat. absender: bei Mails "Name <adresse>", bei SMS Absender-Kennung oder Nummer.
    links: zusaetzliche Link-Ziele (z.B. die echten href-Adressen einer HTML-Mail). nummer: Rufnummer (Anruf/SMS).
    Rueckgabe: {art, stufe (unbedenklich|vorsicht|gefaehrlich), punkte, gruende [str], signale [...],
    entwarnungen [str], was_tun [str], warntext, kurz, marke, links [...], nummer {...}}. KEINE Garantie."""
    art = art_normalisieren(art)
    absender = str(absender or "").strip()[:500]
    betreff = str(betreff or "").strip()[:1000]
    text = str(text or "")[:20000]
    links = [str(x).strip() for x in (links or []) if str(x or "").strip()][:30]
    if empfindlichkeit not in EMPFINDLICHKEITEN:
        empfindlichkeit = "normal"

    s = _Sammler()
    entwarnungen: list[str] = []
    voll = "\n".join(x for x in (betreff, text) if x)
    bereinigt = _saetze_ohne_schutzhinweis(voll)
    norm = _norm(bereinigt)
    norm_voll = _norm(voll)

    # ---- 1) Grundlage: scam_warnung (nur die Text-Signale; Links prueft der Schutzengel unten selbst)
    for sig in scam_warnung.pruefe(bereinigt)["signale"]:
        eintrag = _BASIS.get(sig.get("schluessel"))
        if eintrag:
            s.add(*eintrag)

    # ---- 2) Absender und Marke
    anzeige, adresse = "", ""
    if art == "mail" and absender:
        anzeige, adresse = _absender_zerlegen(absender)
    domain = _domain_von_adresse(adresse)
    lokal = adresse.split("@")[0].lower() if "@" in adresse else ""
    absender_nummer = absender if (art in ("sms", "chat", "anruf") and _sieht_aus_wie_nummer(absender)) else ""

    # Welche Marke behauptet die Nachricht zu sein? Mail: Anzeigename + Adresse, Betreff nur bei "Ihr Konto ...".
    # SMS/Chat: Absender-Kennung, Text nur bei "Ihr Paket/Konto ...". Anruf: was der Anrufer sagt.
    teile = []
    if art == "mail":
        teile += [anzeige, re.sub(r"[._-]+", " ", lokal)]
        if _DEIN_KONTO.search(_norm(betreff)):
            teile.append(betreff)
    elif art == "anruf":
        teile += [absender if not absender_nummer else "", text[:1500]]
    else:
        teile.append(absender if not absender_nummer else "")
        if _DEIN_KONTO.search(norm_voll):
            teile.append(voll[:600])
    marken = _marken_in(" \n ".join(t for t in teile if t))
    marke = marken[0] if marken else None
    marke_echt = False

    if art == "mail" and domain:
        if _nicht_ascii(domain):
            s.add("lookalike", 3, f"Die Absender-Adresse enth\u00e4lt Sonderzeichen ({domain}), die wie normale Buchstaben "
                                  "aussehen \u2013 ein Trick f\u00fcr nachgemachte Adressen.")
        m = re.search(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)", anzeige or "")
        if m and m.group(1).lower() != domain and not domain.endswith("." + m.group(1).lower()):
            s.add("display_adresse", 3, f"Der Anzeigename zeigt die Adresse \u201e{m.group(0)[:80]}\u201c, die Mail kommt aber "
                                        f"in Wahrheit von \u201e{adresse[:80]}\u201c.")
        for mk in marken:
            if _ist_legit(mk, domain):
                marke, marke_echt = mk, True
                break
        if marke is not None and not marke_echt:
            if domain in _FREEMAIL:
                s.add("marke_domain", 3, f"Gibt sich als {marke['name']} aus, schreibt aber von einer privaten "
                                         f"Freemail-Adresse ({domain}).")
            elif _ahmt_nach(domain, marke, genannt=True):
                s.add("lookalike", 3, f"Die Absender-Domain \u201e{domain}\u201c ahmt {marke['name']} nach, geh\u00f6rt aber "
                                      "nicht dazu.")
            else:
                s.add("marke_domain", 3, f"Nennt sich {marke['name']}, die Absender-Domain \u201e{domain}\u201c geh\u00f6rt "
                                         f"aber nicht zu {marke['name']}.")
        elif marke is None:
            nachahmung = next((mk for mk in _MARKEN if _ahmt_nach(domain, mk)), None)
            if nachahmung is not None:
                s.add("lookalike", 3, f"Die Absender-Domain \u201e{domain}\u201c sieht aus wie {nachahmung['name']}, "
                                      "geh\u00f6rt aber nicht dazu.")
        ruf = scam_warnung.shop_vertrauen(domain) if not _nicht_ascii(domain) else {"stufe": "gut"}
        if ruf.get("stufe") == "vorsicht" and not s.hat("lookalike"):
            s.add("absender_domain", 2, f"Die Absender-Domain \u201e{domain}\u201c wirkt ungew\u00f6hnlich (z. B. eine "
                                        "Endung, die bei Betrug oft vorkommt).")
        if domain in _FREEMAIL and _FIRMEN_NAME.search(_norm(anzeige)) and not s.hat("marke_domain"):
            s.add("freemail_firma", 2, f"Der Name \u201e{anzeige[:60]}\u201c klingt nach Firma oder Amt, die Mail kommt aber von "
                                       f"einer privaten Freemail-Adresse ({domain}).")
        if marke_echt:
            s.weg("marke")
            entwarnungen.append(f"Die Absender-Adresse geh\u00f6rt zu {marke['name']} ({domain}). Absender lassen sich "
                                "aber f\u00e4lschen \u2013 bei Geld oder Daten trotzdem \u00fcber die App oder die selbst "
                                "getippte Webseite pr\u00fcfen.")

    if marke is not None and absender_nummer:
        info = nummer_einschaetzen(absender_nummer)
        if info["e164"] and (info["ausland"] or re.match(r"\+491[5-7]", info["e164"])):
            herkunft = "ausl\u00e4ndischen" if info["ausland"] else "privaten"
            s.add("marke_handynummer", 2, f"Gibt sich als {marke['name']} aus, kommt aber von einer {herkunft} "
                                          f"Handynummer ({absender_nummer.strip()}).")

    # ---- 3) Links (aus dem Text + extra uebergebene)
    link_text = voll + ("\n" + "\n".join(links) if links else "")
    gefundene = scam_warnung.links_finden(link_text, limit=20)
    for lk in gefundene:
        dom = lk["domain"]
        nachahmung = next((mk for mk in _MARKEN if _ahmt_nach(dom, mk, genannt=mk is marke)), None)
        if _nicht_ascii(dom):
            s.add("link_lookalike", 3, f"Ein Link f\u00fchrt zu einer Adresse mit Sonderzeichen ({dom}) \u2013 "
                                       "typisch f\u00fcr nachgemachte Webseiten.")
        elif nachahmung is not None:
            s.add("link_lookalike", 3, f"Ein Link f\u00fchrt zu \u201e{dom}\u201c \u2013 das sieht aus wie "
                                       f"{nachahmung['name']}, geh\u00f6rt aber nicht dazu.")
        elif marke is not None and not marke_echt and not _ist_legit(marke, dom) and art != "anruf":
            s.add("link_marke", 2, f"Nennt {marke['name']}, der Link f\u00fchrt aber zu \u201e{dom}\u201c.")
        if lk.get("kurz_url"):
            s.add("link", 2, f"Kurz-Link ({dom}) \u2013 das echte Ziel ist versteckt.")
        elif lk.get("stufe") == "vorsicht":
            s.add("link", 2, f"Auff\u00e4lliger Link zu \u201e{dom}\u201c (ungew\u00f6hnliche Adresse).")
    if scam_warnung._IP_URL.search(link_text):
        s.add("link", 3, "Ein Link zeigt auf eine nackte IP-Adresse statt auf einen Namen \u2013 sehr untypisch.")

    # ---- 4) Eigene Text-Muster
    if _DATEN_ANFRAGE.search(norm):
        s.add("daten", 3, "Fragt nach TAN, PIN, Passwort, Codes oder Kartendaten \u2013 das tut keine echte Bank, "
                          "Beh\u00f6rde oder Firma.")
    if _DROHUNG.search(norm_voll):
        s.add("druck", 2, "Droht mit Sperrung, L\u00f6schung oder rechtlichen Folgen, um dich unter Druck zu setzen.")
    elif _DRUCK.search(norm_voll):
        s.add("druck", 1, "Macht Zeitdruck (\u201esofort\u201c, \u201einnerhalb von 24 Stunden\u201c, \u201edringend\u201c).")
    if _GUTSCHEIN_KRYPTO.search(norm_voll):
        s.add("zahlung", 3, "Verlangt Bezahlung per Gutscheinkarte, Krypto oder Bargeld-Transfer \u2013 das ist "
                            "praktisch immer Betrug.")
    if _BARGELD_ABHOLEN.search(norm_voll) and re.search(_WERTSACHE, norm_voll):
        s.add("zahlung", 3 if art == "anruf" else 2, "Jemand soll Bargeld oder Wertsachen abholen \u2013 das macht keine echte Polizei, Bank "
                            "oder Familie so.")
    if _TEURE_NUMMER.search(norm_voll):
        s.add("teure_nummer", 2, "Will, dass du eine teure Sonderrufnummer (0900, 0137, 0180 \u2026) anrufst.")
    if art in ("sms", "chat") and gefundene and _PAKET.search(norm_voll):
        s.add("paket_sms", 2, "Paket-Nachricht mit Link \u2013 eine der h\u00e4ufigsten Betrugs-SMS (Fake-Zustellung, "
                              "Schadsoftware, Geb\u00fchren-Abzocke).")
    if _VORSCHUSS.search(norm_voll):
        s.add("gewinn", 4, "Vorschuss-Masche: Erst eine \u201eGeb\u00fchr\u201c zahlen, dann gebe es Gewinn, Erbe, Kredit "
                           "oder Geld zur\u00fcck \u2013 das Geld ist danach weg.")
    if _GELD_BITTE.search(norm_voll):
        # Allein harmlos (Freunde fragen das) - zaehlt nur zusammen mit anderen Warnzeichen.
        s.add("geld_bitte", 1, "Bittet dich, Geld zu \u00fcberweisen oder eine Rechnung zu bezahlen.")

    # ---- 5) Maschen (vor allem Anruf-Transkripte, wirken aber auch als Text)
    familie = bool(_FAMILIE.search(norm_voll))
    raten = bool(_RATEN.search(norm_voll))
    neue_nummer = bool(_NEUE_NUMMER.search(norm_voll))
    if art in ("sms", "chat") and _HALLO_ELTERN.search(norm_voll) and neue_nummer:
        s.add("neue_nummer", 4, "\u201eHallo Mama/Papa, das ist meine neue Nummer\u201c \u2013 so beginnt der Enkeltrick "
                                "per SMS oder WhatsApp.")
    abholen = bool(_BARGELD_ABHOLEN.search(norm_voll) and re.search(_WERTSACHE, norm_voll))
    schock = bool(_SCHOCK.search(norm_voll) and _SCHOCK_GELD.search(norm_voll)
                  and (familie or re.search(r"\barzt\b|anwalt", norm_voll)))
    if schock:
        s.add("schockanruf", 6, "Schockanruf: Ein Angeh\u00f6riger habe einen Unfall gehabt oder sei verhaftet \u2013 "
                                "jetzt solle schnell Geld oder Kaution flie\u00dfen.")
    elif (familie or raten) and _GELD.search(norm_voll) and (raten or _ENKEL_MERKMAL.search(norm_voll) or abholen
                                                             or neue_nummer):
        s.add("enkeltrick", 6, "Typischer Enkeltrick: Jemand gibt sich als Familienmitglied aus, braucht dringend "
                               "(viel) Geld und dr\u00e4ngt zu Eile oder Geheimhaltung.")
    if _POLIZEI_SPRICHT.search(norm_voll) and _POLIZEI_MASCHE.search(norm_voll):
        s.add("falscher_polizist", 6, "Masche \u201efalscher Polizist\u201c: Angebliche Polizei will dein Geld oder deine "
                                      "Wertsachen \u201ein Sicherheit bringen\u201c.")
    fernwartung = bool(_FERNWARTUNG.search(norm_voll))
    tech_wer, tech_problem = bool(_TECH_WER.search(norm_voll)), bool(_TECH_PROBLEM.search(norm_voll))
    if (art == "anruf" and (fernwartung or (tech_wer and tech_problem))) or (fernwartung and tech_wer and tech_problem):
        s.add("tech_support", 6, "Masche \u201eTechnik-Support\u201c: Angeblicher Microsoft- oder Technik-Support meldet "
                                 "ein Problem und will per Fernwartung (AnyDesk, TeamViewer \u2026) auf deinen PC.")
    bank_kontext = bool(_BANK.search(norm_voll)) or bool(marke is not None and marke["art"] == "bank")
    if bank_kontext and _BANK_FORDERUNG.search(norm_voll) and not marke_echt:
        s.add("bank_sicherheit", 6 if art == "anruf" else 4,
              "Masche \u201eBank-Sicherheitsabteilung\u201c: Angeblich verd\u00e4chtige Buchungen \u2013 du sollst etwas "
              "freigeben, eine TAN nennen oder Geld \u201ein Sicherheit\u201c bringen.")
    elif bank_kontext and _BANK_VORWAND.search(norm_voll) and art == "anruf":
        s.add("bank_vorwand", 2, "Ein Anrufer spricht von verd\u00e4chtigen Buchungen auf deinem Konto \u2013 so beginnt "
                                 "die Masche \u201efalscher Bankmitarbeiter\u201c.")
    if _BANDANSAGE.search(norm_voll):
        s.add("bandansage", 6, "Beh\u00f6rden-Bandansage (Europol, BKA, Polizei \u2026) mit \u201eDr\u00fccken Sie die 1\u201c "
                               "oder Drohung \u2013 echte Beh\u00f6rden rufen so nie an.")
    elif art == "anruf" and _TASTE_DRUECKEN.search(norm_voll):
        s.add("bandansage", 2, "Bandansage, die dich eine Taste dr\u00fccken l\u00e4sst \u2013 oft der Einstieg in eine "
                               "Abzocke.")

    # ---- 6) Rufnummer
    nr_info = None
    nr_quelle = nummer if nummer is not None else (absender_nummer or None)
    if nr_quelle is not None and art in ("anruf", "sms", "chat"):
        nr_info = nummer_einschaetzen(nr_quelle)
        behoerde_oder_bank = bank_kontext or bool(_POLIZEI.search(norm_voll)) or bool(
            marke is not None and marke["art"] in ("bank", "behoerde"))
        if nr_info["unterdrueckt"] and art == "anruf":
            s.add("unterdrueckt", 1, "Die Rufnummer ist unterdr\u00fcckt.")
        if nr_info["polizei_110"]:
            s.add("nummer_110", 4, "Im Display steht \u201e110\u201c \u2013 die echte Polizei ruft NIE mit der 110 an. Die "
                                   "Nummer ist gef\u00e4lscht.")
        if nr_info["ausland"] and behoerde_oder_bank:
            s.add("ausland_bank", 3, f"Angeblich deutsche Bank, Polizei oder Beh\u00f6rde \u2013 aber die Nummer hat eine "
                                     f"Auslandsvorwahl ({nr_info['vorwahl']}).")
        elif nr_info["ping"]:
            s.add("ping_anruf", 3, f"Die Vorwahl {nr_info['vorwahl']} ist f\u00fcr Lock-Anrufe bekannt: kurz klingeln "
                                   "lassen, damit du teuer zur\u00fcckrufst.")
        elif nr_info["ausland"] and art == "anruf":
            s.add("ausland", 1, f"Anruf mit Auslandsvorwahl ({nr_info['vorwahl']}).")
        if nr_info["sonder"]:
            s.add("sonder", 1, "Sonderrufnummer (0900/0137/0180) \u2013 ein R\u00fcckruf kann teuer werden.")

    # ---- 7) Punkte und Stufe
    punkte = s.punkte()
    if marke_echt:
        punkte = max(0, punkte - 2)
    grenze_vorsicht, grenze_gefahr = EMPFINDLICHKEITEN[empfindlichkeit]
    stufe = "gefaehrlich" if punkte >= grenze_gefahr else ("vorsicht" if punkte >= grenze_vorsicht else "unbedenklich")
    signale = s.signale()
    gruende = [sg["text"] for sg in signale if sg["zaehlt"]] if stufe != "unbedenklich" else []
    ergebnis = {
        "art": art, "stufe": stufe, "punkte": punkte, "empfindlichkeit": empfindlichkeit, "gruende": gruende,
        "signale": signale, "entwarnungen": entwarnungen,
        "was_tun": _was_tun(art, stufe, {sg["schluessel"] for sg in signale if sg["zaehlt"]}),
        "marke": marke["name"] if marke else None, "marke_echt": marke_echt,
        "links": [{"domain": lk["domain"], "stufe": lk["stufe"], "kurz_url": lk["kurz_url"]} for lk in gefundene],
        "nummer": nr_info,
    }
    ergebnis["warntext"] = warntext(ergebnis)
    ergebnis["kurz"] = kurzmeldung(ergebnis)
    return ergebnis


def _was_tun(art: str, stufe: str, schluessel: set[str]) -> list[str]:
    if stufe == "unbedenklich":
        return ["Bei Geld, Passw\u00f6rtern oder Codes trotzdem wachsam bleiben."]
    tipps: list[str] = []
    if art == "anruf":
        tipps.append("Auflegen ist v\u00f6llig in Ordnung \u2013 du musst niemandem etwas erkl\u00e4ren.")
    else:
        tipps.append("Nicht auf Links klicken, keine Anh\u00e4nge \u00f6ffnen, nicht antworten.")
    tipps.append("Nie \u00fcber die Nachricht selbst zur\u00fcckrufen oder klicken: Frag beim echten Anbieter \u00fcber einen "
                 "selbst gesuchten Weg nach (offizielle App, eigenes Lesezeichen, Nummer von deiner Karte oder "
                 "deinem Vertrag).")
    if schluessel & {"daten", "bank_sicherheit", "bank_vorwand"}:
        tipps.append("Gib keine TAN, PIN, Passw\u00f6rter oder Codes weiter und gib in deiner Banking-App nichts frei, "
                     "was du nicht selbst ausgel\u00f6st hast.")
    if schluessel & {"zahlung", "geld_bitte", "gewinn", "notlage"}:
        tipps.append("Bezahle nichts \u2013 schon gar nicht mit Gutscheinkarten, Krypto, Western Union oder als "
                     "Bargeld an einen Boten.")
    if schluessel & {"enkeltrick", "neue_nummer", "schockanruf"}:
        tipps.append("Ruf das Familienmitglied unter der alten, bekannten Nummer an. Tipp: ein Familien-Codewort "
                     "vereinbaren.")
    if schluessel & {"falscher_polizist", "nummer_110", "bandansage"}:
        tipps.append("Die echte Polizei ruft nie mit der 110 an und holt nie Geld oder Wertsachen ab. Im Zweifel "
                     "selbst die 110 w\u00e4hlen.")
    if "tech_support" in schluessel:
        tipps.append("Keine Fernwartung (AnyDesk, TeamViewer & Co.) zulassen. Ist es schon passiert: Internet "
                     "trennen, PC pr\u00fcfen lassen, Passw\u00f6rter von einem anderen Ger\u00e4t \u00e4ndern.")
    if schluessel & {"bank_sicherheit", "bank_vorwand", "ausland_bank"}:
        tipps.append("Leg auf und ruf deine Bank selbst unter der Nummer auf deiner Karte an.")
    if schluessel & {"ping_anruf", "teure_nummer", "sonder"}:
        tipps.append("Nicht zur\u00fcckrufen \u2013 R\u00fcckrufe zu solchen Nummern k\u00f6nnen teuer werden.")
    if art == "anruf":
        tipps.append("Die angezeigte Rufnummer kann gef\u00e4lscht sein.")
    tipps.append(_SCHON_PASSIERT)
    if art == "mail" and stufe == "gefaehrlich":
        tipps.append("Du kannst die Mail bei der Verbraucherzentrale (Phishing-Radar) melden und dann l\u00f6schen.")
    return list(dict.fromkeys(tipps))


def warntext(e: dict) -> str:
    """Freundlicher deutscher Warntext mit 'Warum' und 'Was jetzt tun'."""
    art = e.get("art")
    wort = _ART_WORT.get(art, "diese Nachricht")
    dativ = _ART_DATIV.get(art, "dieser Nachricht")
    stufe = e.get("stufe")
    if stufe == "gefaehrlich":
        kopf = f"Achtung, Schutzengel: {wort[0].upper() + wort[1:]} sieht stark nach Betrug aus."
    elif stufe == "vorsicht":
        kopf = f"Vorsicht, Schutzengel: Bei {dativ} fallen Warnzeichen auf."
    else:
        kopf = (f"Schutzengel: Bei {dativ} habe ich keine typischen Betrugszeichen gefunden \u2013 das ist aber "
                "keine Garantie.")
    zeilen = [kopf]
    if e.get("gruende"):
        zeilen.append("Warum:")
        zeilen += [f"- {g}" for g in e["gruende"][:6]]
    if e.get("entwarnungen") and stufe != "gefaehrlich":
        zeilen += [f"(Gut: {x})" for x in e["entwarnungen"][:2]]
    if e.get("was_tun"):
        zeilen.append("Was jetzt tun:" if stufe != "unbedenklich" else "Tipp:")
        zeilen += [f"- {t}" for t in e["was_tun"]]
    zeilen.append("(Einsch\u00e4tzung ohne Gew\u00e4hr.)")
    return "\n".join(zeilen)


def kurzmeldung(e: dict) -> str:
    """Eine Zeile fuer eine Mitteilung in der App (z.B. controller._notice). Leer bei 'unbedenklich'."""
    if e.get("stufe") not in ("vorsicht", "gefaehrlich"):
        return ""
    wort = {"mail": "E-Mail", "sms": "SMS", "anruf": "Anruf", "chat": "Nachricht"}.get(e.get("art"), "Nachricht")
    grund = (e.get("gruende") or [""])[0]
    if e.get("stufe") == "gefaehrlich":
        kopf = f"Schutzengel: {wort} sieht stark nach Betrug aus"
    else:
        kopf = f"Schutzengel: Vorsicht bei {'diesem' if wort == 'Anruf' else 'dieser'} {wort}"
    return f"{kopf} \u2013 {grund}" if grund else kopf + "."


# ================================================================== Waechter (Speicher + Einstellungen)
_DATEI = "schutzengel.json"
MAX_WARNUNGEN = 200
AUSSCHNITT_ZEICHEN = 120
_SPERRE = threading.RLock()

STANDARD_EINSTELLUNGEN = {
    "aktiv": True,
    "arten": {a: True for a in ARTEN},
    "empfindlichkeit": "normal",
    "ab_stufe": "vorsicht",          # ab welcher Stufe eine Warnung gemerkt und zurueckgegeben wird
}


def _pfad(root) -> Path:
    return Path(root) / "data" / _DATEI


def _laden(root) -> dict:
    try:
        daten = json.loads(_pfad(root).read_text(encoding="utf-8"))
        return daten if isinstance(daten, dict) else {}
    except (OSError, ValueError):
        return {}


def _speichern(root, daten: dict) -> None:
    p = _pfad(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def _einstellungen_aus(daten: dict) -> dict:
    roh = daten.get("einstellungen") if isinstance(daten.get("einstellungen"), dict) else {}
    arten_roh = roh.get("arten") if isinstance(roh.get("arten"), dict) else {}
    return {"aktiv": bool(roh.get("aktiv", True)),
            "arten": {a: bool(arten_roh.get(a, True)) for a in ARTEN},
            "empfindlichkeit": roh.get("empfindlichkeit") if roh.get("empfindlichkeit") in EMPFINDLICHKEITEN
            else "normal",
            "ab_stufe": roh.get("ab_stufe") if roh.get("ab_stufe") in STUFEN[1:] else "vorsicht"}


def einstellungen(root) -> dict:
    with _SPERRE:
        return _einstellungen_aus(_laden(root))


def einstellungen_setzen(root, *, aktiv=None, arten: dict | None = None, empfindlichkeit=None, ab_stufe=None) -> dict:
    """Schutzengel einstellen (fuer App/Befehl - bewusst NICHT ueber das KI-Werkzeug, damit eine eingeschleuste
    Nachricht ihn nicht abschalten kann). arten: {"sms": False, ...}. Gibt die neuen Einstellungen zurueck."""
    if empfindlichkeit is not None and empfindlichkeit not in EMPFINDLICHKEITEN:
        raise ValueError("Empfindlichkeit: niedrig, normal oder hoch.")
    if ab_stufe is not None and ab_stufe not in STUFEN[1:]:
        raise ValueError("ab_stufe: vorsicht oder gefaehrlich.")
    with _SPERRE:
        daten = _laden(root)
        e = _einstellungen_aus(daten)
        if aktiv is not None:
            e["aktiv"] = bool(aktiv)
        for art, an in (arten or {}).items():
            a = _ART_ALIAS.get(_norm(art).strip())
            if a in ARTEN:
                e["arten"][a] = bool(an)
        if empfindlichkeit is not None:
            e["empfindlichkeit"] = empfindlichkeit
        if ab_stufe is not None:
            e["ab_stufe"] = ab_stufe
        daten["einstellungen"] = e
        _speichern(root, daten)
        return e


def _ausschnitt(betreff: str, text: str) -> str:
    """Kurzer Ausschnitt ohne lange Ziffernfolgen (Codes, Kontonummern) - nie der ganze Text."""
    roh = re.sub(r"\s+", " ", str(text or "").strip() or str(betreff or "")).strip()
    roh = re.sub(r"\d{4,}", lambda m: "*" * min(len(m.group(0)), 8), roh)
    return roh[:AUSSCHNITT_ZEICHEN] + ("\u2026" if len(roh) > AUSSCHNITT_ZEICHEN else "")


def _fingerabdruck(art, absender, betreff, text, nummer) -> str:
    roh = "\x1f".join(str(x or "") for x in (art, absender, betreff, text, nummer))
    return hashlib.sha256(roh.encode("utf-8", "replace")).hexdigest()[:20]


def _verarbeiten(daten: dict, art, absender, betreff, text, links, nummer, nur_neue: bool,
                 jetzt: datetime) -> dict | None:
    einst = _einstellungen_aus(daten)
    art = art_normalisieren(art)
    if not einst["aktiv"] or not einst["arten"].get(art, True):
        return None
    zaehler = daten.get("zaehler") if isinstance(daten.get("zaehler"), dict) else {}
    zaehler["geprueft"] = int(zaehler.get("geprueft", 0)) + 1
    je_art = zaehler.get("je_art") if isinstance(zaehler.get("je_art"), dict) else {}
    je_art[art] = int(je_art.get(art, 0)) + 1
    zaehler["je_art"] = je_art
    daten["zaehler"] = zaehler

    e = pruefen(art, absender, betreff, text, links, nummer, empfindlichkeit=einst["empfindlichkeit"])
    if STUFEN.index(e["stufe"]) < STUFEN.index(einst["ab_stufe"]):
        return None
    fp = _fingerabdruck(art, absender, betreff, text, nummer)
    warnungen = daten.get("warnungen") if isinstance(daten.get("warnungen"), list) else []
    schon = any(isinstance(w, dict) and w.get("fp") == fp for w in warnungen)
    e["neu"] = not schon
    if schon:
        return None if nur_neue else e
    zaehler["gewarnt"] = int(zaehler.get("gewarnt", 0)) + 1
    warnungen.append({
        "zeit": jetzt.isoformat(timespec="seconds"), "art": art, "stufe": e["stufe"], "punkte": e["punkte"],
        "absender": str(absender or "")[:80], "betreff": str(betreff or "")[:80],
        "nummer": str(nummer)[:30] if nummer is not None else "", "ausschnitt": _ausschnitt(betreff, text),
        "gruende": e["gruende"][:6], "marke": e.get("marke"), "fp": fp,
    })
    daten["warnungen"] = warnungen[-MAX_WARNUNGEN:]
    return e


def bei_neuer_nachricht(root, art, absender="", betreff="", text="", links=None, nummer=None, *,
                        nur_neue: bool = False, jetzt: datetime | None = None) -> dict | None:
    """Waechter: eine NEU angekommene Nachricht pruefen. Gibt das Pruef-Ergebnis (mit 'warntext', 'kurz', 'neu')
    zurueck, wenn gewarnt werden soll - sonst None (unbedenklich, Art abgeschaltet oder Schutzengel aus).
    Gemerkt wird nur ein Ausschnitt (max. 120 Zeichen, lange Ziffern maskiert) + die Gruende.
    nur_neue=True: dieselbe Nachricht (gleicher Fingerabdruck) meldet nur beim ersten Mal (fuer Mitteilungen).
    Wirft nie wegen der Datei - ein Fehler beim Speichern haelt keinen Posteingang auf."""
    with _SPERRE:
        daten = _laden(root)
        e = _verarbeiten(daten, art, absender, betreff, text, links, nummer, nur_neue, jetzt or datetime.now())
        try:
            _speichern(root, daten)
        except OSError:
            pass
        return e


def bei_neuen_nachrichten(root, nachrichten: list[dict], *, nur_neue: bool = True,
                          jetzt: datetime | None = None) -> list[dict]:
    """Mehrere Nachrichten auf einmal (z.B. eine frisch geladene Mail-Liste) - nur EIN Schreibzugriff.
    Je Eintrag: {art, absender, betreff, text, links, nummer, id}. Rueckgabe: die Warnungen, je mit 'id'."""
    aus: list[dict] = []
    with _SPERRE:
        daten = _laden(root)
        for n in nachrichten or []:
            if not isinstance(n, dict):
                continue
            e = _verarbeiten(daten, n.get("art", "mail"), n.get("absender", ""), n.get("betreff", ""),
                             n.get("text", ""), n.get("links"), n.get("nummer"), nur_neue, jetzt or datetime.now())
            if e is not None:
                e["id"] = n.get("id")
                aus.append(e)
        try:
            _speichern(root, daten)
        except OSError:
            pass
    return aus


def verlauf(root, anzahl: int = 20, art: str | None = None) -> list[dict]:
    """Gemerkte Warnungen, neueste zuerst (ohne den internen Fingerabdruck)."""
    with _SPERRE:
        warnungen = _laden(root).get("warnungen") or []
    if art:
        a = art_normalisieren(art)
        warnungen = [w for w in warnungen if isinstance(w, dict) and w.get("art") == a]
    aus = [{k: v for k, v in w.items() if k != "fp"} for w in warnungen if isinstance(w, dict)]
    aus.reverse()
    return aus[:max(1, min(int(anzahl or 20), MAX_WARNUNGEN))]


def verlauf_leeren(root) -> int:
    with _SPERRE:
        daten = _laden(root)
        n = len(daten.get("warnungen") or [])
        daten["warnungen"] = []
        _speichern(root, daten)
        return n


def status(root) -> dict:
    with _SPERRE:
        daten = _laden(root)
    z = daten.get("zaehler") if isinstance(daten.get("zaehler"), dict) else {}
    w = [x for x in (daten.get("warnungen") or []) if isinstance(x, dict)]
    return {"einstellungen": _einstellungen_aus(daten), "geprueft": int(z.get("geprueft", 0)),
            "gewarnt": int(z.get("gewarnt", 0)), "je_art": dict(z.get("je_art") or {}),
            "gespeichert": len(w), "letzte": ({k: v for k, v in w[-1].items() if k != "fp"} if w else None)}


def status_text(root) -> str:
    st = status(root)
    e = st["einstellungen"]
    namen = {"mail": "E-Mails", "sms": "SMS", "anruf": "Anrufe", "chat": "Chats"}
    arten = ", ".join(f"{namen[a]} {'an' if e['arten'][a] else 'aus'}" for a in ARTEN)
    zeilen = [f"Schutzengel ist {'AN' if e['aktiv'] else 'AUS'} ({arten}).",
              f"Empfindlichkeit: {e['empfindlichkeit']}; gemerkt wird ab Stufe \u201e{e['ab_stufe']}\u201c.",
              f"Gepr\u00fcft: {st['geprueft']} Nachricht(en), davon {st['gewarnt']} mit Warnung."]
    if st["letzte"]:
        lz = st["letzte"]
        zeilen.append(f"Letzte Warnung: {lz.get('zeit', '')} \u2013 {lz.get('art', '')} ({lz.get('stufe', '')})"
                      + (f" von {lz['absender']}" if lz.get("absender") else ""))
    return "\n".join(zeilen)
