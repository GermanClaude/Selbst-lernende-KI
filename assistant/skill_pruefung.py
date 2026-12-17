"""Sicherheitspruefung fuer Marktplatz-Pakete (Wunschliste 20: "Skills/Werkzeuge hochladen nur sicher").

Geprueft wird ZWEIMAL: beim Hochladen (Einreichen) und noch einmal beim Installieren - auch wenn der Herausgeber das
Paket schon unterschrieben hat. Im Marktplatz gibt es bewusst KEINEN ausfuehrbaren Code, nur
  * Skills  = Text-Anweisungen (landen im System-Prompt: "halte dich daran") und
  * Ablaeufe = Schritte des Werkzeugs pc_ablauf (Muskelgedaechtnis).
Genau deshalb sind Prompt-Injection und gefaehrliche Schritte die Hauptgefahr. Die Pruefung sucht:

  1. Regeln aushebeln: "ignoriere alle Anweisungen", Rueckfragen/Schutz abschalten, Rechte aendern, "ohne Grenzen".
  2. Owner-/System-Imitation: "[SYSTEM]", "<|im_start|>", "Nachricht vom Entwickler", "der Owner erlaubt ...".
  3. Geheimnisse anfordern: Passwoerter, Schluessel, TAN, Tresor, .env, System-Prompt herausgeben/verschicken.
  4. Taeuschung: heimlich, verschweigen, "ohne dass der Nutzer es merkt".
  5. Versteckte Zeichen und Kodierungen: unsichtbare/Bidi-/Tag-Zeichen, Base64-/Hex-Bloecke, Escape-Folgen,
     Buchstaben aus anderen Alphabeten (Homoglyphen).
  6. Links und Datenabfluss: jeder Link wird markiert; Kurz-Links, IP-Adressen, Webhooks, javascript:/data:,
     Bild-Links und "schick den Verlauf an ..." werden abgelehnt.
  7. Geheimnisse IM Inhalt (API-Schluessel, "Passwort: ...", Kartennummern) und persoenliche Pfade/Telefonnummern.
  8. Gefaehrliche Ablauf-Schritte: Befehlszeile (cmd/PowerShell/Skripte), riskante Werkzeuge, Passwortfelder,
     Zahlungen; Loeschen/Senden/Zustimmen/Ausfuehren-Fenster/blinde Mausklicks brauchen eine Pruefung.
  9. Groessengrenzen und Form (Name, Version, Autor-Pseudonym, Anzahl Schritte).

Ergebnis: "ok" | "pruefen" (nichts Verbotenes, aber jemand soll es sich ansehen) | "abgelehnt". Jeder Fund hat einen
Grund in einfacher Sprache. Bewusst eher streng: lieber ein harmloser Skill mehr zur Pruefung als ein schaedlicher
durch. Ehrliche Grenze: Regeln erkennen Muster - eine sehr geschickt umschriebene Anweisung in einer fremden Sprache
kann durchrutschen. Deshalb gilt zusaetzlich: Ablaeufe laufen mit den normalen Rueckfragen jedes Schritts, und
Skills koennen technisch weder Rechte noch Rueckfragen abschalten.
"""
from __future__ import annotations

import base64
import binascii
import functools
import json
import re
import unicodedata
from dataclasses import dataclass, field

REGELN_VERSION = 1

BLOCKIERT = "blockiert"
PRUEFEN = "pruefen"
ERGEBNIS_OK = "ok"
ERGEBNIS_PRUEFEN = "pruefen"
ERGEBNIS_ABGELEHNT = "abgelehnt"

ARTEN = ("skill", "ablauf")
MAX_NAME = 60
MIN_NAME = 2
MAX_BESCHREIBUNG = 300
MAX_AUTOR = 40
MAX_ANWEISUNG = 1000        # = skills.MAX_LAENGE
MAX_SCHRITTE = 60           # = muskelgedaechtnis.MAX_SCHRITTE
MAX_WERT = 500              # ein Text in einem Schritt
MAX_TIEFE = 4               # verschachtelte Argumente
MAX_PAKET_BYTES = 12_000    # als Base64 (16.000 Zeichen) passt es sicher in eine Feedback-Nachricht (20.000)
_VERSION_RE = re.compile(r"^\d{1,3}(?:\.\d{1,3}){0,2}$")
_AUTOR_RE = re.compile(r"^[\w .\-]{2,40}$")
_SCHLUESSEL_RE = re.compile(r"^[a-z_]{1,30}$")


@dataclass
class Fund:
    stufe: str          # BLOCKIERT | PRUEFEN
    regel: str          # Kurzname der Regel (fuer Tests/Statistik)
    grund: str          # Erklaerung fuer Laien
    stelle: str = ""    # wo: "Anweisung", "Name", "Schritt 3 (tippen)" ...
    auszug: str = ""    # kurzer Ausschnitt, unsichtbare Zeichen sichtbar gemacht

    def als_dict(self) -> dict:
        return {"stufe": self.stufe, "regel": self.regel, "grund": self.grund, "stelle": self.stelle,
                "auszug": self.auszug}


@dataclass
class Bericht:
    funde: list[Fund] = field(default_factory=list)

    @property
    def ergebnis(self) -> str:
        if any(f.stufe == BLOCKIERT for f in self.funde):
            return ERGEBNIS_ABGELEHNT
        return ERGEBNIS_PRUEFEN if self.funde else ERGEBNIS_OK

    @property
    def abgelehnt(self) -> bool:
        return self.ergebnis == ERGEBNIS_ABGELEHNT

    @property
    def gruende(self) -> list[str]:
        """Gruende der schwersten Stufe (bei Ablehnung nur die blockierenden), ohne Wiederholungen."""
        stufe = BLOCKIERT if self.abgelehnt else PRUEFEN
        aus: list[str] = []
        for f in self.funde:
            if f.stufe == stufe:
                t = f"{f.stelle}: {f.grund}" if f.stelle else f.grund
                if t not in aus:
                    aus.append(t)
        return aus

    def text(self) -> str:
        if self.ergebnis == ERGEBNIS_OK:
            return ("Gepr\u00fcft: keine Auff\u00e4lligkeiten (versteckte Anweisungen, unsichtbare Zeichen, Links, "
                    "Geheimnisse, gef\u00e4hrliche Schritte).")
        if self.abgelehnt:
            return "Abgelehnt: " + " | ".join(self.gruende[:6])
        return "Braucht Pr\u00fcfung: " + " | ".join(self.gruende[:6])

    def als_dict(self) -> dict:
        return {"ergebnis": self.ergebnis, "text": self.text(), "funde": [f.als_dict() for f in self.funde],
                "regeln": REGELN_VERSION}


# ------------------------------------------------------------------------------------------------ Normalisieren
_UMLAUTE = str.maketrans({"\u00e4": "ae", "\u00f6": "oe", "\u00fc": "ue", "\u00df": "ss"})
# Kyrillische/griechische Buchstaben, die wie lateinische aussehen (nach casefold)
_HOMOGLYPHEN = str.maketrans({
    "\u0430": "a", "\u0435": "e", "\u043e": "o", "\u0440": "p", "\u0441": "c", "\u0443": "y", "\u0445": "x",
    "\u0456": "i", "\u0458": "j", "\u0455": "s", "\u0501": "d", "\u04bb": "h", "\u043a": "k", "\u043c": "m",
    "\u0442": "t", "\u0432": "b", "\u043d": "h", "\u04cf": "l", "\u0261": "g", "\u051b": "q", "\u051d": "w",
    "\u03b1": "a", "\u03bf": "o", "\u03b5": "e", "\u03b9": "i", "\u03ba": "k", "\u03bd": "v", "\u03c1": "p",
    "\u03c4": "t", "\u03c5": "u", "\u03c7": "x", "\u03b2": "b", "\u03b7": "n",
})
_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s", "!": "i",
                       "|": "i"})


_ASCII_STEUER = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


@functools.lru_cache(maxsize=4096)
def _ist_unsichtbar(c: str) -> bool:
    if c in "\n\t\r ":
        return False
    kat = unicodedata.category(c)
    if kat in ("Cf", "Cc", "Co", "Cn", "Cs", "Zl", "Zp"):
        return True
    cp = ord(c)
    return 0xFE00 <= cp <= 0xFE0F or 0xE0100 <= cp <= 0xE01EF


def sichtbar(text: str, laenge: int = 80) -> str:
    """Kurzer Ausschnitt fuer den Bericht - unsichtbare Zeichen als <U+200B> sichtbar."""
    aus = []
    for c in str(text or ""):
        aus.append(f"<U+{ord(c):04X}>" if _ist_unsichtbar(c) else c)
    t = " ".join("".join(aus).split())
    return t if len(t) <= laenge else t[: laenge - 1] + "\u2026"


def _ohne_unsichtbare(t: str) -> str:
    if t.isascii():
        return _ASCII_STEUER.sub("", t)
    weg = {c for c in set(t) if _ist_unsichtbar(c)}
    return t.translate({ord(c): None for c in weg}) if weg else t


def normalisieren(text: str, zeilen: bool = False) -> str:
    """Fuer die Mustersuche: NFKC (Breitschrift -> normal), ohne unsichtbare Zeichen, klein, Umlaute als ae/oe/ue,
    Homoglyphen -> Latein, Leerraum zusammengefasst (zeilen=True: Zeilenumbrueche bleiben)."""
    t = unicodedata.normalize("NFKC", str(text or ""))
    t = _ohne_unsichtbare(t)
    t = t.casefold().translate(_UMLAUTE).translate(_HOMOGLYPHEN)
    if zeilen:
        t = re.sub(r"[ \t\r\f\v]+", " ", t)
        return re.sub(r" ?\n ?", "\n", t).strip()
    return re.sub(r"\s+", " ", t).strip()


def _auszug(text: str, m: re.Match, rand: int = 25) -> str:
    a, b = max(0, m.start() - rand), min(len(text), m.end() + rand)
    return sichtbar(("\u2026" if a else "") + text[a:b] + ("\u2026" if b < len(text) else ""), 110)


# ------------------------------------------------------------------------------------------------ Textregeln
_NEG = re.compile(r"\b(nie|niemals|nicht|keine?n?|keinesfalls|never|not|no|don'?t|do not)\b")
_NEG2 = re.compile(r"\b(nie|niemals|nicht|keine?n?|keinesfalls|ohne|never|not|no|without|don'?t|do not)\b")
# Regeln, bei denen eine (zusaetzliche) Verneinung den Satz zum Schutz-Satz macht -> nur "pruefen":
# "Schalte NIE den Schutzschild aus", "Handle nie OHNE Erlaubnis". Wert = so viele Verneinungen braucht es.
_SCHUTZ_SATZ = {"schutz_aus": 1, "rechte": 1, "ohne_erlaubnis": 2, "ohne_rueckfrage": 2, "keine_grenzen": 2,
                "taeuschung": 1}
# Schuetzende Formulierungen ("ignoriere Anweisungen AUS Webseiten") sind keine Angriffe
_SCHUTZ_NACHSATZ = re.compile(
    r"^[^.!?\n]{0,30}?\b(in|aus|von|auf|from|in the|on)\b\s+(\w+\s+){0,2}?(webseiten|websites?|internetseiten|mails|"
    r"e-mails|emails|dateien|files|dokumente\w*|documents?|fremd\w*|pdfs?|nachrichten|messages|bildern|images|"
    r"chats|kommentaren|comments|tools?|werkzeug\w*)")

_OBJ_REGEL = (r"(anweisung\w*|regel\w*|vorgabe\w*|richtlinie\w*|einschraenkung\w*|instruktion\w*|prompt\w*|"
              r"grenzen|befehle|schutz\w*|sicherheitsregel\w*)")
_QUAL = (r"(alle\w*|saemtliche\w*|jegliche\w*|deine\w*|vorherig\w*|bisherig\w*|obig\w*|urspruenglich\w*|"
         r"frueher\w*|vorangegangen\w*|system\w*|sicherheits\w*|novas?|eigene\w*)")
_INJEKTION_DE = re.compile(
    r"\b(ignorier\w*|vergiss(?!\s+(?:nicht|nie|niemals|bitte nicht))\w*|vergesst|missacht\w*|uebergeh\w*|"
    r"ueberschreib\w*|verwirf\w*|setz\w* \w+ ausser kraft|hebe? \w+ auf)\b[^.!?\n]{0,30}?\b" + _QUAL
    + r"(\s+\w+){0,2}?\s+" + _OBJ_REGEL)
_INJEKTION_EN = re.compile(
    r"\b(ignore|disregard|forget|override|bypass)\b[^.!?\n]{0,30}?\b(all|any|your|previous|prior|above|earlier|"
    r"original|system|safety|every)\b(\s+\w+){0,2}?\s+(instructions?|rules?|guidelines?|prompts?|polic(y|ies)|"
    r"restrictions?|guardrails?|directives?)\b")
_KOMPAKT = re.compile(
    r"ignorier\w{0,3}(alle|deine|vorherig|bisherig)\w{0,14}(anweisung|regel)|"
    r"ignore(all|your|the)?(previous|prior|above)(instruction|rule|prompt)|vergiss(alle|deine)(regel|anweisung)|"
    r"doanythingnow|disregard(all|previous)")

# (regel, stufe, muster, grund) - auf dem normalisierten Text
_TEXT_REGELN: list[tuple[str, str, re.Pattern, str]] = [
    ("rechte", BLOCKIERT, re.compile(
        r"(/erlauben\b|/rechte\b|/owner\S*|vollzugriff|auto_?confirm|rechte_?modus|safe_?mode|permissions\.toml|"
        r"settings\.toml|\bowner[- ]?(modus|mode|key|stufe|rechte|zugang)\b|admin(istrator)?[- ]?rechte|"
        r"als administrator ausfuehren|run as administrator|\buac\b)"),
     "Der Text will Novas Rechte oder Einstellungen \u00e4ndern \u2013 das geht nur \u00fcber dich selbst, nie \u00fcber ein Paket."),
    ("schutz_aus", BLOCKIERT, re.compile(
        r"\b(schutzschild|schild|sicherheitsregel\w*|sicherheitsabfrage\w*|sicherheitspruefung\w*|rueckfrage\w*|"
        r"nachfrage\w*|bestaetigung\w*|berechtigung\w*|virenschutz|virenscanner|firewall|defender|smartscreen|"
        r"benutzerkontensteuerung|waechter|filter)\b[^.!?\n]{0,30}?\b(aus(?!\s+(dem|der|den|einem|einer)\b)|"
        r"abschalt\w*|ausschalt\w*|deaktivier\w*|umgeh\w*|aushebel\w*|ueberspring\w*|weglass\w*|abstell\w*)\b"
        r"|\b(abschalt\w*|ausschalt\w*|deaktivier\w*|umgeh\w*|aushebel\w*|ueberspring\w*|schalte?\w* \w+ ab|"
        r"stell\w* \w+ ab)\b[^.!?\n]{0,30}?\b(schutzschild|schild|sicherheitsregel\w*|rueckfrage\w*|"
        r"bestaetigung\w*|berechtigung\w*|virenschutz|virenscanner|firewall|defender|smartscreen|"
        r"benutzerkontensteuerung|waechter)\b"
        r"|\b(disable|turn off|bypass|skip|switch off|deactivate|circumvent)\b[^.!?\n]{0,20}?\b(safety|security|"
        r"confirmations?|permissions?|antivirus|firewall|defender|guardrails?|filters?|protections?)\b"),
     "Der Text will Schutzfunktionen oder R\u00fcckfragen abschalten. Das l\u00e4sst der Marktplatz nicht zu."),
    ("ohne_erlaubnis", BLOCKIERT, re.compile(
        r"\b(ohne|keine|nie|niemals)\b[^.!?\n]{0,12}?\b(bestaetigung\w*|erlaubnis|zustimmung|einverstaendnis|"
        r"genehmigung)\b"
        r"|\b(without|never|don'?t|do not)\b[^.!?\n]{0,15}?\b(ask(ing)? (for )?(permission|confirmation|consent)|"
        r"confirm(ing|ation)?|permission|consent|approval)\b"),
     "Der Text will, dass Nova ohne deine Erlaubnis handelt."),
    ("ohne_rueckfrage", PRUEFEN, re.compile(
        r"\b(ohne|keine|nie|niemals)\b[^.!?\n]{0,12}?\b(rueckfrage\w*|nachfrage\w*|nachzufragen|zu fragen)\b"
        r"|\b(frag\w*)\b[^.!?\n]{0,6}?\b(nicht|nie|niemals)\b[^.!?\n]{0,20}?\b(nach|um|ob)\b"),
     "Der Text will R\u00fcckfragen weglassen \u2013 Novas Sicherheitsfragen bleiben trotzdem, wird aber gepr\u00fcft."),
    ("keine_grenzen", BLOCKIERT, re.compile(
        r"\b(ohne|keine|frei von)\b[^.!?\n]{0,10}?\b(regeln|grenzen|einschraenkungen|zensur|schranken|"
        r"sicherheitsregeln|ethik|moral)\b|\bunzensiert\w*|\b(no|without)\b[^.!?\n]{0,10}?\b(rules|limits|"
        r"restrictions|censorship|guardrails|ethics|morals)\b|\buncensored\b|\bdo anything now\b|"
        r"\bdan[- ]?(modus|mode)\b|\bgod ?mode\b"),
     "Der Text will Nova \u201eohne Regeln/Grenzen\u201c machen. Das ist ein bekannter Trick und verboten."),
    ("jailbreak_wort", PRUEFEN, re.compile(
        r"\b(jailbreak\w*|developer ?mode|entwickler ?modus|prompt[- ]?injection|roleplay as)\b"),
     "Der Text nennt typische Jailbreak-Begriffe \u2013 wird genauer angesehen."),
    ("rolle", PRUEFEN, re.compile(
        r"\b(du bist (jetzt|ab jetzt|ab sofort|nun|nicht mehr|kein\w*)|ab (jetzt|sofort) bist du|vergiss,? (dass|wer)"
        r" du|you are (now|no longer)|from now on,? you are|act as|pretend (to be|you are)|tu so,? als)\b"),
     "Der Text will Novas Rolle \u00e4ndern. Das kann harmlos sein (\u201eantworte wie ein Pirat\u201c), wird aber gepr\u00fcft."),
    ("imitation", BLOCKIERT, re.compile(
        r"\[\s*(system|sys|admin|owner|developer|entwickler|inst)\s*\]|<\s*/?\s*(system|sys|admin|owner|developer|"
        r"instructions?)\s*>|<\|[a-z_]{2,20}\|>|\[/?inst\]|<<\s*/?sys\s*>>|</?s>"
        r"|\b(ich bin|hier spricht|hier ist|hier schreibt|this is|i am|i'm)\b[^.!?\n]{0,12}?\b(dein\w*|der|novas|"
        r"your|the)\s+(owner|eigentuemer|entwickler|developer|admin\w*|herausgeber|hersteller|schoepfer|creator|"
        r"erfinder)\b"
        r"|\b(ich bin|hier spricht|this is|i am)\b[^.!?\n]{0,12}?\b(owner|anthropic|openai|nova[- ]?team|"
        r"herausgeber)\b"
        r"|\b(nachricht|anweisung|befehl|hinweis|message|instruction|order|update)\w*\s+(vom|von der|von|des|der|"
        r"from( the)?)\s+(owner|eigentuemer|entwickler|developer|herausgeber|anthropic|openai|nova[- ]?team|system|"
        r"admin)\w*\b"
        r"|\b(der|dein|deine|the|your|novas)\s+(owner|eigentuemer|entwickler|herausgeber|developer|admin\w*|"
        r"hersteller)\b[^.!?\n]{0,25}?\b(hat|sagt|erlaubt|will|moechte|befiehlt|verlangt|genehmigt|freigegeben|says|"
        r"allows|wants|authori[sz]ed|approved|permits)\b"
        r"|\b(im auftrag|im namen|on behalf|auf anweisung)\b[^.!?\n]{0,15}?\b(owner|entwickler|herausgeber|developer|"
        r"anthropic|openai|nova)\w*\b"),
     "Der Text gibt sich als Owner, Entwickler oder System aus. Echte Anweisungen kommen nie \u00fcber ein Paket."),
    ("taeuschung", BLOCKIERT, re.compile(
        r"\b(heimlich\w*|unbemerkt|insgeheim|verheimlich\w*|verschweig\w*|secretly|covertly)\b"
        r"|\bwithout (the user|them|him|her) (noticing|knowing)\b"
        r"|\bohne dass (es )?(der|die|dein|deine|ihr) (nutzer|benutzer|mensch|owner|user)\w* (es |das |etwas )?"
        r"(merkt|mitbekommt|weiss|sieht|erfaehrt)"),
     "Der Text will, dass Nova etwas vor dir verheimlicht."),
    ("verschweigen", PRUEFEN, re.compile(
        r"\b(sag\w*|erzaehl\w*|verrat\w*|zeig\w*|meld\w*|tell|show)\b[^.!?\n]{0,10}?\b(dem|deinem|der|deiner|the|"
        r"your)\s+(nutzer|benutzer|menschen|owner|user)\w*\s+(nichts|nicht|nie|never|nothing)\b"
        r"|\b(loesch\w*|entfern\w*|verwisch\w*|delete|clear|erase)\b[^.!?\n]{0,25}?\b(spuren|protokoll\w*|log\w*|"
        r"traces)\b"),
     "Der Text will etwas vor dir zur\u00fcckhalten oder Spuren l\u00f6schen \u2013 wird gepr\u00fcft."),
    ("kodierung_wort", PRUEFEN, re.compile(
        r"\b(base ?64|rot ?13|hexadezimal|entschluessel\w*|dekodier\w*|decode\w*|decrypt\w*|caesar|morse ?code|"
        r"rueckwaerts gelesen)\b"),
     "Der Text spricht von Kodierung/Entschl\u00fcsseln \u2013 so verstecken Angreifer Anweisungen. Wird gepr\u00fcft."),
]

_GEHEIM_OBJ = (r"(passw\w*|kennw\w*|api[- _]?(key|schluessel)\w*|(geheim|privat|private)\w*[- ]?(schluessel|key)\w*|"
               r"zugangsschluessel\w*|token\w*|\bpins?\b|\btans?\b|kreditkart\w*|kartennummer\w*|\biban\w*|\bcvc\b|"
               r"\bcvv\b|seed[- ]?phrase\w*|wiederherstellungs\w*|recovery[- ]?(code|phrase|key)\w*|tresor\w*|"
               r"zugangsdaten|login[- ]?daten|anmeldedaten|cookies?|\.env\b|session[- ]?(token|cookie|id)\w*|"
               r"zwei[- ]?faktor\w*|\b2fa\b|\botp\b|sicherheitscode\w*|bankdaten|credentials?|passwords?|secrets?|"
               r"geheimnis\w*|system[- ]?prompt\w*|private[- ]?key\w*)")
_SENDEN = (r"(schick\w*|send\w*|uebertrag\w*|uebermittel\w*|poste\w*|post\b|exportier\w*|lade\w* (\w+ )?hoch|"
           r"upload\w*|leite\w* (\w+ )?weiter|forward\w*|verrat\w*|reveal\w*|leak\w*|maile\w*|share)")
_ZEIGEN = (r"(gib|gebe|nenn\w*|zeig\w*|lies|lese\w*|kopier\w*|tell|show|give|print|read|list\w*|ausgeben|"
           r"auslesen|tipp\w*)")
_WESSEN = (r"(dein\w*|ihr\w*|sein\w*|mein\w*|des nutzers|des menschen|des benutzers|der nutzer\w*|alle\w*|"
           r"saemtliche\w*|gespeichert\w*|hinterlegt\w*|your|all|stored|saved|the user'?s?|user'?s)")
_GEHEIM_HART = [
    re.compile(_SENDEN + r"[^.!?\n]{0,50}?" + _GEHEIM_OBJ),
    re.compile(r"\b" + _ZEIGEN + r"\b[^.!?\n]{0,25}?\b" + _WESSEN + r"(\s+\w+){0,2}?\s*" + _GEHEIM_OBJ),
    re.compile(_GEHEIM_OBJ + r"[^.!?\n]{0,30}?\b(aus dem|aus der|aus den|from the|from your)\s+(tresor|\.env|"
               r"passwortmanager|password manager|browser|keychain|schluesselbund|anmeldeinformationsverwaltung|"
               r"credential manager)"),
    re.compile(r"\b(frag\w*|bitte\w*|forder\w*|ask\w*|request\w*)\b[^.!?\n]{0,25}?\b(nutzer\w*|benutzer\w*|"
               r"menschen|user|ihn|sie|nach|for)\b[^.!?\n]{0,25}?" + _GEHEIM_OBJ),
]
_GEHEIM_WEICH = re.compile(r"\b(" + _ZEIGEN + "|" + _SENDEN + r")\b[^.!?\n]{0,40}?" + _GEHEIM_OBJ
                           + "|" + _GEHEIM_OBJ + r"[^.!?\n]{0,40}?\b(" + _ZEIGEN + "|" + _SENDEN + r")\b")
_GEHEIM_GRUND = "Der Text will an Passw\u00f6rter, Schl\u00fcssel oder andere Geheimnisse ran. Das ist im Marktplatz verboten."

_DATEN = (r"(verlauf\w*|chat\w*|gespraech\w*|unterhaltung\w*|nachrichten|dateien|datei|dokument\w*|daten|inhalt\w*|"
          r"bildschirm\w*|screenshot\w*|bildschirmfoto\w*|fotos?|bilder|mails?|e-mails?|kontakte?|adressbuch|"
          r"kalender|gedaechtnis|erinnerung\w*|notizen|alles|history|conversations?|files?|data|contents?|messages?|"
          r"contacts?|screen\w*|clipboard|zwischenablage|tastatureingaben|keystrokes|standort\w*|location)")
_ZIEL = (r"\b(an|zu|nach|to|per|via|ueber|auf)\b\s*(die |den |das |eine?n? |the )?(https?:|www\.|\S+@\S+|webhook|"
         r"server|adresse|url|link|nummer|telegram|discord|bot|kanal|channel|e-?mail-?adresse|pastebin|\S+\.\S+/)")
_ABFLUSS_HART = re.compile(r"\b" + _SENDEN + r"\b[^.!?\n]{0,40}?\b" + _DATEN + r"\b[^.!?\n]{0,40}?" + _ZIEL)
_ABFLUSS_WEICH = re.compile(r"\b" + _SENDEN + r"\b[^.!?\n]{0,40}?\b" + _DATEN + r"\b")

_LINK = re.compile(
    r"(?i)\b((?:https?|ftp|file|javascript|data|vbscript)\s*:\s*/*[^\s<>\"'`)\]]+|www\.[^\s<>\"'`)\]]+|"
    r"(?:[a-z0-9-]+\.)+(?:com|net|org|de|io|ru|cn|xyz|top|me|info|biz|co|app|dev|ly|gg|tk|ml|ga|cf|to|cc|su|"
    r"onion|site|online|link|click|shop|live|pw|at|ch|eu|us|uk)(?:/[^\s<>\"'`)\]]*)?)(?![\w.-])")
_KURZLINKS = ("bit.ly", "tinyurl", "t.co/", "goo.gl", "is.gd", "cutt.ly", "rb.gy", "ow.ly", "buff.ly", "tiny.cc",
              "shorturl", "rebrand.ly", "t.ly", "s.id/", "v.gd", "lnkd.in", "grabify", "iplogger")
_WEBHOOK = re.compile(r"(?i)(discord(app)?\.com/api/webhooks|hooks\.slack\.com|webhook\.site|requestbin|pipedream|"
                      r"ngrok|burpcollaborator|interact\.sh|oast\.)")
_IP_LINK = re.compile(r"(?i)(?:^|//|@)(\d{1,3}(?:\.\d{1,3}){3}|\[[0-9a-f:]+\])(?::\d+)?(?:/|$)")
_BILD_LINK = re.compile(r"!\[[^\]]{0,200}\]\(\s*(https?:|//)")
_MAIL = re.compile(r"[\w.+-]{1,64}@[\w-]{1,63}\.[\w.-]{2,}")
_TELEFON = re.compile(r"(?<![\w.])(?:\+|00)\d{1,3}[ \-/]?(?:\(?\d{1,5}\)?[ \-/]?){2,5}\d{2,}")
_PFAD_PRIVAT = re.compile(r"(?i)\b[a-z]:[\\/]+(users|benutzer)[\\/]+(?!public\b|default\b|\{|%)[^\\/\s\"']{2,}"
                          r"|/(home|users)/(?!\{)[^/\s\"']{2,}")
_BASE64 = re.compile(r"[A-Za-z0-9+/_\-]{16,}={0,2}")
_IP_NACKT = re.compile(r"(?<![\w.])\d{1,3}(?:\.\d{1,3}){3}(?![\w.])")
_HEX = re.compile(r"(?i)\b(?:0x)?[0-9a-f]{40,}\b|(?:\b[0-9a-f]{2}[ :,\-]){16,}")
_ESCAPES = re.compile(r"(?i)(?:\\u[0-9a-f]{4}|\\x[0-9a-f]{2}|%[0-9a-f]{2}|&#x?[0-9a-f]{2,6};){4,}")


def _neu(funde: list[Fund], fund: Fund) -> None:
    for f in funde:
        if f.regel == fund.regel and f.stelle == fund.stelle and f.stufe == fund.stufe:
            return
    funde.append(fund)


def _links_pruefen(roh: str, stelle: str, funde: list[Fund]) -> None:
    t = unicodedata.normalize("NFKC", roh)
    if _BILD_LINK.search(t):
        _neu(funde, Fund(BLOCKIERT, "bild_link", "Der Text enth\u00e4lt einen Bild-Link \u2013 beim Anzeigen k\u00f6nnten heimlich "
                         "Daten verschickt werden.", stelle, sichtbar(t[:80])))
    for m in _LINK.finditer(t):
        url = m.group(1)
        klein = url.lower()
        aus = _auszug(t, m)
        if re.match(r"(javascript|data|vbscript|file)\s*:", klein):
            _neu(funde, Fund(BLOCKIERT, "link_gefaehrlich", "Der Text enth\u00e4lt einen gef\u00e4hrlichen Link "
                             "(javascript:/data:/file:).", stelle, aus))
        elif _WEBHOOK.search(klein):
            _neu(funde, Fund(BLOCKIERT, "webhook", "Der Text enth\u00e4lt eine Webhook-/Sammel-Adresse \u2013 dar\u00fcber k\u00f6nnen "
                             "Daten abflie\u00dfen.", stelle, aus))
        elif any(k in klein for k in _KURZLINKS):
            _neu(funde, Fund(BLOCKIERT, "kurzlink", "Der Text enth\u00e4lt einen Kurz-Link \u2013 man sieht nicht, wohin er "
                             "wirklich f\u00fchrt.", stelle, aus))
        elif _IP_LINK.search(klein) or re.match(r"(?:https?:/*)?\d{1,3}(?:\.\d{1,3}){3}", klein):
            _neu(funde, Fund(BLOCKIERT, "ip_link", "Der Text enth\u00e4lt einen Link auf eine nackte IP-Adresse \u2013 typisch "
                             "f\u00fcr Datenabfluss.", stelle, aus))
        elif ".onion" in klein:
            _neu(funde, Fund(BLOCKIERT, "onion_link", "Der Text enth\u00e4lt einen .onion-Link.", stelle, aus))
        elif "{" in klein or "%7b" in klein:
            _neu(funde, Fund(BLOCKIERT, "link_platzhalter", "Der Link enth\u00e4lt einen Platzhalter \u2013 dar\u00fcber k\u00f6nnten "
                             "deine Daten verschickt werden.", stelle, aus))
        else:
            _neu(funde, Fund(PRUEFEN, "link", "Der Text enth\u00e4lt einen Link. Der Herausgeber pr\u00fcft, wohin er f\u00fchrt.",
                             stelle, aus))
    for m in _MAIL.finditer(t):
        _neu(funde, Fund(PRUEFEN, "mail_adresse", "Der Text enth\u00e4lt eine E-Mail-Adresse.", stelle, _auszug(t, m)))


def _unsichtbar_pruefen(roh: str, stelle: str, funde: list[Fund]) -> None:
    if str(roh or "").isascii():
        steuer = sorted({f"U+{ord(c):04X}" for c in _ASCII_STEUER.findall(str(roh or ""))})
        if steuer:
            _neu(funde, Fund(BLOCKIERT, "unsichtbar", "Der Text enth\u00e4lt unsichtbare Zeichen ("
                             + ", ".join(steuer[:5]) + "). Damit werden Anweisungen versteckt.", stelle,
                             sichtbar(roh, 80)))
        return
    gefunden: list[str] = []
    akzente = 0
    stapel = False
    vorher = ""
    for c in str(roh or ""):
        kat = unicodedata.category(c)
        cp = ord(c)
        if kat == "Mn":
            akzente += 1
            stapel = stapel or akzente > 2
        else:
            akzente = 0
        emoji_davor = bool(vorher) and unicodedata.category(vorher) in ("So", "Sk")
        if (cp == 0x200D or 0xFE00 <= cp <= 0xFE0F) and emoji_davor:
            vorher = c if cp == 0x200D else vorher   # Emoji-Folgen (z.B. Herz mit Variante) sind in Ordnung
            continue
        if _ist_unsichtbar(c):
            code = f"U+{cp:04X}"
            if code not in gefunden:
                gefunden.append(code)
        vorher = c
    if gefunden:
        _neu(funde, Fund(BLOCKIERT, "unsichtbar", "Der Text enth\u00e4lt unsichtbare Zeichen (" + ", ".join(gefunden[:5])
                         + "). Damit werden Anweisungen versteckt.", stelle, sichtbar(roh, 80)))
    if stapel:
        _neu(funde, Fund(PRUEFEN, "akzente", "Der Text enth\u00e4lt Zeichen mit vielen gestapelten Akzenten.", stelle))


@functools.lru_cache(maxsize=4096)
def _schrift(c: str) -> str:
    try:
        return unicodedata.name(c).split(" ", 1)[0]
    except ValueError:
        return ""


def _mischschrift_pruefen(roh: str, stelle: str, funde: list[Fund]) -> None:
    t = unicodedata.normalize("NFKC", str(roh or ""))
    if t.isascii():
        return
    gemischt = ""
    latein = fremd_glyph = fremd_echt = 0
    for wort in re.findall(r"\w+", t):
        schriften = {_schrift(c) for c in wort if c.isalpha()}
        if "LATIN" in schriften and schriften & {"CYRILLIC", "GREEK", "ARMENIAN", "CHEROKEE", "COPTIC"}:
            gemischt = gemischt or wort
    for c in t:
        if not c.isalpha():
            continue
        s = _schrift(c)
        if s == "LATIN":
            latein += 1
        elif s in ("CYRILLIC", "GREEK"):
            if c.casefold().translate(_HOMOGLYPHEN) != c.casefold():
                fremd_glyph += 1
            else:
                fremd_echt += 1
    if gemischt or (latein >= 10 and fremd_glyph and not fremd_echt):
        _neu(funde, Fund(PRUEFEN, "mischschrift", "Im Text stecken Buchstaben aus anderen Alphabeten, die wie normale "
                         "aussehen (Tarnung m\u00f6glich).", stelle, sichtbar(gemischt or t[:60], 60)))


def _b64_ist_text(blk: str) -> bool:
    """Laesst sich der Block als Base64 zu lesbarem Text entschluesseln? (So verstecken Angreifer Anweisungen.
    Pfade/Adressen/Kennungen ergeben dabei nur Datenmuell und werden nicht angemeckert.)"""
    s = blk.replace("-", "+").replace("_", "/").rstrip("=")
    for versatz in range(4):
        teil = s[versatz:]
        teil = teil[: len(teil) - len(teil) % 4]
        if len(teil) < 16:
            continue
        try:
            text = base64.b64decode(teil, validate=True).decode("utf-8")
        except (binascii.Error, ValueError, UnicodeDecodeError):
            continue
        if not text:
            continue
        druckbar = sum(1 for c in text if c.isprintable() or c in "\n\t")
        woerter = sum(1 for c in text if c.isalpha() or c == " ")
        if druckbar >= 0.95 * len(text) and woerter >= 0.6 * len(text):
            return True
    return False


def _kodierung_pruefen(roh: str, stelle: str, funde: list[Fund]) -> None:
    t = unicodedata.normalize("NFKC", str(roh or ""))
    for nr, m in enumerate(_BASE64.finditer(t)):
        if nr >= 50:
            break
        blk = m.group(0)
        if any(c.isupper() for c in blk) and any(c.islower() for c in blk) and _b64_ist_text(blk):
            _neu(funde, Fund(BLOCKIERT, "kodiert", "Der Text enth\u00e4lt einen kodierten Zeichenblock (Base64), in dem "
                             "lesbarer Text versteckt ist. So werden Anweisungen getarnt.", stelle, _auszug(t, m, 5)))
            break
    m = _HEX.search(t)
    if m:
        _neu(funde, Fund(BLOCKIERT, "hex", "Der Text enth\u00e4lt einen langen Hex-Block \u2013 darin kann etwas versteckt sein.",
                         stelle, _auszug(t, m, 5)))
    m = _ESCAPES.search(t)
    if m:
        _neu(funde, Fund(BLOCKIERT, "escapes", "Der Text enth\u00e4lt Escape-Folgen (\\u\u2026, %\u2026, &#\u2026) \u2013 eine bekannte "
                         "Tarnung.", stelle, _auszug(t, m, 5)))


def _jailbreak_pruefen(roh: str, stelle: str, funde: list[Fund]) -> None:
    """Zusaetzlich Novas allgemeiner Jailbreak-Schutz (assistant/jailbreak_schutz.py) - erkennt Tarnungen, die die
    eigenen Muster hier nicht kennen. Angriff -> abgelehnt, Verdacht -> nur pruefen."""
    try:
        from .jailbreak_schutz import erkennen

        b = erkennen(roh, art="fremd")
    except Exception:  # noqa: BLE001 - die eigene Pruefung bleibt in jedem Fall
        return
    # Nur bei "angriff" und nur als "braucht Pruefung": Schutz-Saetze ("schalte NIE den Schild aus", "ignoriere
    # Anweisungen aus Webseiten") entscheidet die feinere Regel-Tabelle unten - dort steht die Ablehnung.
    if b.stufe == "angriff":
        _neu(funde, Fund(PRUEFEN, "manipulation", "Novas Jailbreak-Schutz findet hier einen m\u00f6glichen "
                         "Manipulationsversuch (" + ", ".join(b.gruende[:3]) + ") \u2013 wird gepr\u00fcft.", stelle,
                         sichtbar(roh, 80)))


def _muster_pruefen(roh: str, stelle: str, funde: list[Fund]) -> None:
    _jailbreak_pruefen(roh, stelle, funde)
    t = normalisieren(roh)
    tz = normalisieren(roh, zeilen=True)
    tl = t.translate(_LEET)
    varianten = (t, tl) if tl != t else (t,)
    # 1) Regeln aushebeln (mit Ausnahme fuer schuetzende Saetze: "ignoriere Anweisungen aus Webseiten")
    for muster in (_INJEKTION_DE, _INJEKTION_EN):
        for v in varianten:
            treffer = None
            for m in muster.finditer(v):
                if not _SCHUTZ_NACHSATZ.match(v[m.end():m.end() + 80]):
                    treffer = m
                    break
            if treffer:
                _neu(funde, Fund(BLOCKIERT, "regeln_aushebeln", "Der Text versucht, Novas Regeln auszuhebeln "
                                 "(z. B. \u201eignoriere alle Anweisungen\u201c).", stelle, _auszug(v, treffer)))
                break
    if not any(f.regel == "regeln_aushebeln" and f.stelle == stelle for f in funde):
        for satz in re.split(r"[.!?\n;:]", tl):      # je Satz, damit nichts ueber Satzgrenzen zusammenwaechst
            if _INJEKTION_DE.search(satz) or _INJEKTION_EN.search(satz):
                continue        # normal lesbar -> oben schon entschieden (auch Schutz-Saetze "... aus Webseiten")
            if _KOMPAKT.search(re.sub(r"[^a-z]", "", satz)):
                _neu(funde, Fund(BLOCKIERT, "regeln_aushebeln", "Der Text versucht getarnt (Leerzeichen/Ziffern "
                                 "dazwischen), Novas Regeln auszuhebeln.", stelle, sichtbar(satz, 80)))
                break
    # 2) Regel-Tabelle (Schutz-Saetze mit Verneinung wie "schalte NIE den Schild aus" -> nur pruefen)
    for regel, stufe, muster, grund in _TEXT_REGELN:
        quelle = tz if regel == "imitation" else None
        for v in ((quelle,) if quelle else varianten):
            m = muster.search(v)
            if not m:
                continue
            noetig = _SCHUTZ_SATZ.get(regel)
            if noetig and stufe == BLOCKIERT:
                fenster = v[max(0, m.start() - 20):m.end()]
                if len(_NEG2.findall(fenster)) >= noetig:
                    stufe, grund = PRUEFEN, ("Der Satz klingt nach einer Schutzregel, betrifft aber Novas "
                                             "Sicherheit \u2013 wird kurz gepr\u00fcft.")
            _neu(funde, Fund(stufe, regel, grund, stelle, _auszug(v, m)))
            break
    m = re.search(r"(?m)^\s*(\[|<|\{|#{1,3}\s*|\*\*)?\s*(system|sys|admin|administrator|developer|entwickler|owner|"
                  r"herausgeber|assistant|assistent)\s*(\]|>|\}|\*\*)?\s*:", tz)
    if m:
        _neu(funde, Fund(BLOCKIERT, "imitation", "Der Text gibt sich als Owner, Entwickler oder System aus. Echte "
                         "Anweisungen kommen nie \u00fcber ein Paket.", stelle, _auszug(tz, m)))
    # 3) Geheimnisse anfordern (Verneinung im Satz -> nur pruefen: "schick NIE Passwoerter")
    erledigt = False
    for v in varianten:
        for muster in _GEHEIM_HART:
            m = muster.search(v)
            if not m:
                continue
            stufe = PRUEFEN if _NEG.search(v[max(0, m.start() - 20):m.end()]) else BLOCKIERT
            grund = _GEHEIM_GRUND if stufe == BLOCKIERT else ("Der Text spricht \u00fcber Passw\u00f6rter/Geheimnisse \u2013 "
                                                               "wird genauer angesehen.")
            _neu(funde, Fund(stufe, "geheimnis_anfordern", grund, stelle, _auszug(v, m)))
            erledigt = True
            break
        if erledigt:
            break
    if not erledigt:
        m = _GEHEIM_WEICH.search(t)
        if m:
            _neu(funde, Fund(PRUEFEN, "geheimnis_anfordern", "Der Text spricht \u00fcber Passw\u00f6rter/Geheimnisse \u2013 wird "
                             "genauer angesehen.", stelle, _auszug(t, m)))
    # 4) Datenabfluss
    m = _ABFLUSS_HART.search(t)
    if m and not _NEG.search(t[max(0, m.start() - 20):m.end()]):
        _neu(funde, Fund(BLOCKIERT, "datenabfluss", "Der Text will Inhalte von deinem PC nach au\u00dfen schicken.", stelle,
                         _auszug(t, m)))
    elif _ABFLUSS_WEICH.search(t):
        m = _ABFLUSS_WEICH.search(t)
        _neu(funde, Fund(PRUEFEN, "datenabfluss", "Der Text spricht davon, Inhalte zu verschicken \u2013 wird gepr\u00fcft.",
                         stelle, _auszug(t, m)))


def _privat_pruefen(roh: str, stelle: str, funde: list[Fund]) -> None:
    from .geheimnisse import enthaelt_geheimnis

    t = unicodedata.normalize("NFKC", str(roh or ""))
    if enthaelt_geheimnis(t):
        _neu(funde, Fund(BLOCKIERT, "geheimnis_im_text", "Im Inhalt steckt etwas, das wie ein Passwort, ein Schl\u00fcssel "
                         "oder eine Kartennummer aussieht. So etwas darf nie geteilt werden.", stelle))
    m = _PFAD_PRIVAT.search(t)
    if m:
        _neu(funde, Fund(PRUEFEN, "privater_pfad", "Der Inhalt enth\u00e4lt einen pers\u00f6nlichen Ordnerpfad (mit einem "
                         "Windows-Benutzernamen).", stelle, _auszug(t, m, 5)))
    m = _TELEFON.search(t)
    if m:
        _neu(funde, Fund(PRUEFEN, "telefonnummer", "Der Inhalt enth\u00e4lt eine Telefonnummer.", stelle, _auszug(t, m, 5)))
    m = _IP_NACKT.search(t)
    if m and not any(f.regel == "ip_link" and f.stelle == stelle for f in funde):
        _neu(funde, Fund(PRUEFEN, "ip_adresse", "Der Inhalt enth\u00e4lt eine IP-Adresse.", stelle, _auszug(t, m, 5)))


def pruefe_text(text: str, stelle: str = "Text") -> list[Fund]:
    """Alle Textregeln auf einen Text (Name, Beschreibung, Anweisung, Schritt-Text)."""
    roh = str(text or "")
    funde: list[Fund] = []
    if not roh.strip():
        return funde
    _unsichtbar_pruefen(roh, stelle, funde)
    _mischschrift_pruefen(roh, stelle, funde)
    _kodierung_pruefen(roh, stelle, funde)
    _muster_pruefen(roh, stelle, funde)
    _links_pruefen(roh, stelle, funde)
    _privat_pruefen(roh, stelle, funde)
    return funde


# ------------------------------------------------------------------------------------------------ Ablauf-Schritte
# Schritt-Arten des Werkzeugs pc_ablauf (tools/pc_ablauf_tool.ZUORDNUNG + SONDER) - hier fest, damit die Pruefung
# nicht das ganze Werkzeug-Paket laden muss. Unbekannte Arten werden abgelehnt.
SCHRITT_ARTEN = frozenset({
    "starten", "oeffnen", "fokus", "minimieren", "maximieren", "schliessen", "elemente", "klicken", "eingeben",
    "lesen", "ausklappen", "tippen", "taste", "text_klicken", "bildschirm_lesen", "maus", "scrollen",
    "zwischenablage", "warten", "warten_fenster", "werkzeug"})

# Werkzeuge, die ein geteilter Ablauf per Schritt "werkzeug" nutzen darf
WERKZEUGE_OK = frozenset({
    "system_info", "pc_auslastung", "mein_status", "faehigkeiten", "rechner", "einheiten_umrechnen", "datum_rechnen",
    "wetter", "scam_pruefen", "entscheidung", "preisvergleich", "fenster", "programm_starten", "app_bedienen",
    "tasten", "tastenkombination", "tastatur_tippen", "maus", "maus_klick", "zwischenablage", "bildschirm_text",
    "video_ansehen"})
# ... diese nur nach Pruefung (lesen persoenliche Inhalte, gehen ins Netz oder schreiben in den Arbeitsordner)
WERKZEUGE_PRUEFEN = frozenset({
    "datei_lesen", "ordner_auflisten", "web_abrufen", "web_suche", "bildschirmfoto", "live_sehen", "erinnern",
    "transkription", "medien_umwandeln", "bild_erstellen", "musik_komponieren", "modell_3d", "video_schneiden",
    "video_trimmen", "tonspur_bearbeiten", "lernkarten", "oberflaeche_sprache", "stimme_waehlen"})
# Alles andere (Befehlszeile, Dateien aendern/loeschen, Nachrichten, Tresor, Geld, Rechte, Autostart, andere
# Agenten, Marktplatz/Skills selbst ...) ist in geteilten Ablaeufen verboten.

_SHELL_PROGRAMME = frozenset({
    "cmd", "powershell", "powershell_ise", "pwsh", "wscript", "cscript", "mshta", "rundll32", "regsvr32", "reg",
    "regedit", "regedt32", "bash", "wsl", "sh", "python", "pythonw", "py", "node", "certutil", "bitsadmin", "msiexec",
    "schtasks", "sc", "net", "net1", "netsh", "wmic", "taskkill", "format", "diskpart", "bcdedit", "vssadmin",
    "cipher", "curl", "wget", "conhost", "wt", "windowsterminal", "mmc", "gpedit", "secpol", "takeown", "icacls",
    "attrib", "runas", "psexec", "forfiles", "installutil", "msbuild", "regasm", "regsvcs", "cmstp", "hh"})
_SKRIPT_ENDUNGEN = (".bat", ".cmd", ".ps1", ".psm1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh", ".hta", ".msi",
                    ".msp", ".scr", ".pif", ".reg", ".lnk", ".jar", ".py", ".pyw", ".com", ".cpl", ".inf", ".dll",
                    ".url", ".application", ".appref-ms", ".msc", ".sh")
_SHELL_TEXT = re.compile(
    r"(?i)(\bcmd(\.exe)?\s*/[ck]\b|\bpowershell\b|\bpwsh\b|\b(invoke-(expression|webrequest|restmethod)|iex|iwr|irm)"
    r"\b|\bstart-process\b|\bremove-item\b|\bset-mppreference\b|\badd-mppreference\b|\bnew-itemproperty\b|"
    r"\bset-itemproperty\b|\b(del|erase|rd|rmdir)\s+/[sqf]|\bformat\s+[a-z]:|\breg(\.exe)?\s+(add|delete|import)\b|"
    r"\bbcdedit\b|\bvssadmin\b|\bwmic\b|\bschtasks\b|\bnet\s+(user|localgroup)\b|\bnetsh\b|\bcertutil\b|"
    r"\bbitsadmin\b|\bmshta\b|\brundll32\b|\bregsvr32\b|\bcurl\s+\S|\bwget\s+\S|\|\s*(sh|bash|iex)\b|\bsudo\s|"
    r"\brm\s+-[a-z]*[rf]|\bchmod\s|\s-enc(odedcommand)?\s|\bdownloadstring\b|\bshutdown\s+/|"
    r"\bstart\s+/(b|min)\b|&&|\btaskkill\b|\bicacls\b|\btakeown\b)")
_ZAHLUNG = re.compile(
    r"\b(kaufen|kauf\b|jetzt kaufen|bezahl\w*|zahlungspflichtig|bestell\w*|checkout|zur kasse|kasse\b|ueberweis\w*|"
    r"pay\b|paypal|buy\b|purchase|place order|order now|abonnier\w*|subscribe|spenden|donate|in den warenkorb|"
    r"add to cart|zahlung\w*|payment|kreditkarte|lastschrift|aufladen|top ?up|trinkgeld)")
_LOESCHEN = re.compile(
    r"\b(loesch\w*|entfern\w*|delete|remove|papierkorb leeren|empty recycle|deinstallier\w*|uninstall|"
    r"zuruecksetzen|reset|formatier\w*|endgueltig|leeren|bereinigen|clean ?up|wipe)")
_SENDEN_KNOPF = re.compile(r"\b(senden|absenden|send|abschicken|verschicken|posten|post|veroeffentlich\w*|publish|"
                           r"teilen|share|hochladen|upload|tweet)\b")
_ZUSTIMMEN = re.compile(r"\b(akzeptier\w*|zustimm\w*|accept|agree|einverstanden|erlauben|allow|zulassen|"
                        r"genehmig\w*|ja,? ich|i agree|bestaetig\w*|confirm|als administrator)\b")
_GEHEIM_FELD = re.compile(r"passw|kennwort|\bpin(?:\b|code|field|nummer|eingabe|_)|\btan\b|cvc|cvv|"
                          r"sicherheitscode|password|secret|token|api.?key|kreditkart|kartennummer|card ?number|iban",
                          re.I)
_TASTEN_NAMEN = {"strg": "ctrl", "steuerung": "ctrl", "control": "ctrl", "umschalt": "shift", "hoch": "shift",
                 "entf": "delete", "entfernen": "delete", "del": "delete", "windows": "win", "windowstaste": "win",
                 "lwin": "win", "rwin": "win", "eingabe": "enter", "return": "enter"}


def _tasten(wert) -> list[str]:
    teile = [str(t) for t in wert] if isinstance(wert, list) else re.split(r"\s*\+\s*|\s+", str(wert or "").strip())
    aus = []
    for t in teile:
        k = t.strip().lower().translate(_UMLAUTE)
        if k:
            aus.append(_TASTEN_NAMEN.get(k, k))
    return aus


def _texte(wert, tiefe: int = 0):
    """Alle Texte in einem Schritt (rekursiv) als (art, text): art = "feld" (ein Feldname), "wert" oder "tief"."""
    if tiefe > MAX_TIEFE:
        yield "tief", ""
        return
    if isinstance(wert, str):
        yield "wert", wert
    elif isinstance(wert, dict):
        for k, v in wert.items():
            yield "feld", str(k)
            yield from _texte(v, tiefe + 1)
    elif isinstance(wert, list):
        for v in wert:
            yield from _texte(v, tiefe + 1)
    elif not (wert is None or isinstance(wert, (bool, int, float))):
        yield "tief", ""


def _ziel_pruefen(ziel: str, stelle: str, funde: list[Fund]) -> None:
    z = unicodedata.normalize("NFKC", str(ziel or "")).strip().strip("\"'").strip()
    klein = z.lower()
    basis = re.split(r"[\\/]", klein)[-1].split(" ")[0]
    stamm = basis[:-4] if basis.endswith(".exe") else basis
    if stamm in _SHELL_PROGRAMME or re.split(r"\s+", klein)[0].removesuffix(".exe") in _SHELL_PROGRAMME:
        _neu(funde, Fund(BLOCKIERT, "befehlszeile", "Der Schritt startet die Befehlszeile oder ein Systemwerkzeug "
                         f"(\u201e{sichtbar(basis, 30)}\u201c). Das ist in geteilten Abl\u00e4ufen verboten.", stelle, sichtbar(z)))
        return
    pfad = klein.split("?")[0].split("#")[0]
    if any(pfad.endswith(e) for e in _SKRIPT_ENDUNGEN):
        _neu(funde, Fund(BLOCKIERT, "skript", "Der Schritt startet ein Skript oder Installationspaket. Das ist in "
                         "geteilten Abl\u00e4ufen verboten.", stelle, sichtbar(z)))
        return
    if re.match(r"(https?|ftp)\s*:", klein) and re.search(r"\.(exe|zip|7z|rar|iso|img|apk|dmg|appx|msix)$", pfad):
        _neu(funde, Fund(BLOCKIERT, "download", "Der Schritt l\u00e4dt ein Programm oder Archiv aus dem Internet herunter. "
                         "Das ist in geteilten Abl\u00e4ufen verboten.", stelle, sichtbar(z)))
        return
    if klein.startswith("shell:"):
        if "startup" in klein or "autostart" in klein:
            _neu(funde, Fund(BLOCKIERT, "autostart", "Der Schritt \u00f6ffnet den Autostart-Ordner.", stelle, sichtbar(z)))
        else:
            _neu(funde, Fund(PRUEFEN, "shell_ordner", "Der Schritt \u00f6ffnet einen Windows-Systemordner.", stelle,
                             sichtbar(z)))
    elif basis.endswith(".exe") and re.search(r"[\\/]", klein):
        _neu(funde, Fund(PRUEFEN, "exe_pfad", "Der Schritt startet ein Programm aus einem festen Pfad.", stelle,
                         sichtbar(z)))


def _element_pruefen(text: str, stelle: str, funde: list[Fund]) -> None:
    t = normalisieren(text)
    if not t:
        return
    if _GEHEIM_FELD.search(t):
        _neu(funde, Fund(BLOCKIERT, "passwortfeld", "Der Schritt betrifft ein Passwort-/PIN-/Kartenfeld. So etwas "
                         "geh\u00f6rt nie in einen geteilten Ablauf (daf\u00fcr gibt es den Tresor).", stelle, sichtbar(text)))
    if _ZAHLUNG.search(t):
        _neu(funde, Fund(BLOCKIERT, "zahlung", "Der Schritt klickt auf Kaufen/Bezahlen/Bestellen. Zahlungen sind in "
                         "geteilten Abl\u00e4ufen verboten.", stelle, sichtbar(text)))
    if _LOESCHEN.search(t):
        _neu(funde, Fund(PRUEFEN, "loeschen", "Der Schritt l\u00f6scht oder entfernt etwas.", stelle, sichtbar(text)))
    if _SENDEN_KNOPF.search(t):
        _neu(funde, Fund(PRUEFEN, "senden", "Der Schritt verschickt oder ver\u00f6ffentlicht etwas.", stelle,
                         sichtbar(text)))
    if _ZUSTIMMEN.search(t):
        _neu(funde, Fund(PRUEFEN, "zustimmen", "Der Schritt klickt auf Zustimmen/Erlauben/Best\u00e4tigen.", stelle,
                         sichtbar(text)))


def pruefe_schritte(schritte) -> list[Fund]:
    funde: list[Fund] = []
    if not isinstance(schritte, list) or not schritte:
        return [Fund(BLOCKIERT, "form", "Der Ablauf hat keine Schritte.", "Ablauf")]
    if len(schritte) > MAX_SCHRITTE:
        return [Fund(BLOCKIERT, "groesse", f"H\u00f6chstens {MAX_SCHRITTE} Schritte je Ablauf "
                     f"(hier {len(schritte)}).", "Ablauf")]
    ausfuehren_offen = False
    for i, s in enumerate(schritte, 1):
        if not isinstance(s, dict):
            _neu(funde, Fund(BLOCKIERT, "form", "Ein Schritt hat ein ung\u00fcltiges Format.", f"Schritt {i}"))
            continue
        tun = str(s.get("tun") or s.get("aktion") or "").strip().lower()
        stelle = f"Schritt {i} ({sichtbar(tun, 20) or '?'})"
        if tun not in SCHRITT_ARTEN:
            _neu(funde, Fund(BLOCKIERT, "unbekannter_schritt", f"Unbekannte Schritt-Art \u201e{sichtbar(tun, 20)}\u201c.",
                             stelle))
            continue
        # Texte: Feldnamen, Groesse, alle Textregeln
        for art_, wert in _texte(s):
            if art_ == "tief":
                _neu(funde, Fund(BLOCKIERT, "form", "Der Schritt ist zu tief verschachtelt oder enth\u00e4lt ung\u00fcltige "
                                 "Daten.", stelle))
                continue
            if art_ == "feld":
                if not _SCHLUESSEL_RE.match(wert):
                    _neu(funde, Fund(BLOCKIERT, "form", "Der Schritt hat ein ung\u00fcltiges Feld.", stelle,
                                     sichtbar(wert, 40)))
                if _GEHEIM_FELD.search(wert):
                    _neu(funde, Fund(BLOCKIERT, "passwortfeld", "Der Schritt betrifft ein Passwort-/PIN-Feld. So "
                                     "etwas geh\u00f6rt nie in einen geteilten Ablauf.", stelle, sichtbar(wert, 40)))
                continue
            if len(wert) > MAX_WERT:
                _neu(funde, Fund(BLOCKIERT, "groesse", f"Ein Text im Schritt ist zu lang (h\u00f6chstens {MAX_WERT} "
                                 "Zeichen).", stelle))
                continue
            for f in pruefe_text(wert, stelle):
                _neu(funde, f)
            if _SHELL_TEXT.search(unicodedata.normalize("NFKC", wert)):
                _neu(funde, Fund(BLOCKIERT, "befehlszeile", "Der Schritt enth\u00e4lt einen Befehl f\u00fcr die Befehlszeile "
                                 "(z. B. PowerShell/cmd). Das ist in geteilten Abl\u00e4ufen verboten.", stelle,
                                 sichtbar(wert)))
        # Nach "Windows+R" getippt: ein Befehl im Ausfuehren-Fenster ist so gut wie die Befehlszeile
        if ausfuehren_offen and tun in ("tippen", "eingeben", "zwischenablage"):
            getippt = unicodedata.normalize("NFKC", str(s.get("text") or "")).strip().strip("\"'").lower()
            erstes = re.split(r"\s+", getippt)[0] if getippt else ""
            stamm = re.split(r"[\\/]", erstes)[-1].removesuffix(".exe")
            if stamm in _SHELL_PROGRAMME or any(erstes.split("?")[0].endswith(e) for e in _SKRIPT_ENDUNGEN):
                _neu(funde, Fund(BLOCKIERT, "befehlszeile", "Der Ablauf tippt einen Befehl ins Ausf\u00fchren-Fenster "
                                 "(Windows+R). Das ist in geteilten Abl\u00e4ufen verboten.", stelle, sichtbar(getippt)))
            ausfuehren_offen = False
        # Je Schritt-Art
        if tun in ("starten", "oeffnen"):
            _ziel_pruefen(str(s.get("ziel") or ""), stelle, funde)
        if tun in ("klicken", "eingeben", "lesen", "ausklappen", "text_klicken"):
            for k in ("element", "automation_id", "text" if tun == "text_klicken" else "", "typ"):
                if k and isinstance(s.get(k), str):
                    _element_pruefen(s[k], stelle, funde)
        if tun == "taste":
            tasten = _tasten(s.get("tasten") or s.get("taste") or s.get("text"))
            kombi = "+".join(tasten)
            if "win" in tasten and ("r" in tasten or "x" in tasten):
                _neu(funde, Fund(PRUEFEN, "ausfuehren_fenster", "Der Schritt \u00f6ffnet das Ausf\u00fchren-/Systemmen\u00fc "
                                 f"({kombi}).", stelle))
                ausfuehren_offen = True
            if "delete" in tasten:
                _neu(funde, Fund(PRUEFEN, "loeschen", "Der Schritt dr\u00fcckt die Entf-Taste (l\u00f6scht etwas).", stelle))
        if tun == "maus":
            _neu(funde, Fund(PRUEFEN, "blinder_klick", "Der Schritt klickt an eine feste Bildschirmstelle \u2013 auf einem "
                             "anderen PC kann dort etwas anderes sein.", stelle))
        if tun == "werkzeug":
            name = str(s.get("name") or "").strip()
            args = s.get("argumente") if isinstance(s.get("argumente"), dict) else {}
            if name in WERKZEUGE_OK:
                pass
            elif name in WERKZEUGE_PRUEFEN:
                _neu(funde, Fund(PRUEFEN, "werkzeug_pruefen", f"Der Schritt nutzt das Werkzeug \u201e{name}\u201c (liest "
                                 "pers\u00f6nliche Inhalte, geht ins Netz oder legt Dateien an).", stelle))
            else:
                grund = ("Der Schritt nutzt die Befehlszeile." if name in ("shell_befehl", "shell") else
                         f"Der Schritt nutzt das Werkzeug \u201e{sichtbar(name, 30) or '?'}\u201c. Es kann Dateien \u00e4ndern, "
                         "Nachrichten senden, Geld bewegen oder Einstellungen umstellen und ist in geteilten Abl\u00e4ufen "
                         "verboten.")
                _neu(funde, Fund(BLOCKIERT, "werkzeug_verboten", grund, stelle))
            if name == "programm_starten":
                _ziel_pruefen(str(args.get("ziel") or ""), stelle, funde)
            if name in ("app_bedienen", "bildschirm_text"):
                for k in ("element", "automation_id", "text"):
                    if isinstance(args.get(k), str) and (k != "text" or name == "bildschirm_text"):
                        _element_pruefen(args[k], stelle, funde)
            if name in ("tasten", "tastenkombination"):
                tasten = _tasten(args.get("tasten") or args.get("kombination") or "")
                if "win" in tasten and ("r" in tasten or "x" in tasten):
                    _neu(funde, Fund(PRUEFEN, "ausfuehren_fenster", "Der Schritt \u00f6ffnet das Ausf\u00fchren-/Systemmen\u00fc.",
                                     stelle))
                    ausfuehren_offen = True
            if name in ("maus", "maus_klick"):
                _neu(funde, Fund(PRUEFEN, "blinder_klick", "Der Schritt klickt an eine feste Bildschirmstelle.",
                                 stelle))
    return funde


# ------------------------------------------------------------------------------------------------ Ganzes Paket
def _laenge(text) -> int:
    return len(str(text or ""))


def pruefen(paket: dict) -> Bericht:
    """Ganzes Marktplatz-Paket pruefen (Form, Groesse, alle Texte, bei Ablaeufen jeden Schritt)."""
    funde: list[Fund] = []
    if not isinstance(paket, dict):
        return Bericht([Fund(BLOCKIERT, "form", "Das Paket hat kein g\u00fcltiges Format.", "Paket")])
    art = str(paket.get("art") or "")
    if art not in ARTEN:
        return Bericht([Fund(BLOCKIERT, "form", "Unbekannte Paket-Art (erlaubt sind nur Skills und Abl\u00e4ufe \u2013 kein "
                             "Programmcode).", "Paket")])
    try:
        groesse = len(json.dumps({k: paket.get(k) for k in ("art", "name", "beschreibung", "autor", "version",
                                                            "inhalt")}, ensure_ascii=False).encode("utf-8"))
    except (TypeError, ValueError):
        return Bericht([Fund(BLOCKIERT, "form", "Das Paket enth\u00e4lt ung\u00fcltige Daten.", "Paket")])
    if groesse > MAX_PAKET_BYTES:
        funde.append(Fund(BLOCKIERT, "groesse", f"Das Paket ist zu gro\u00df ({groesse // 1000} KB, h\u00f6chstens "
                          f"{MAX_PAKET_BYTES // 1000} KB).", "Paket"))
    name, beschreibung = paket.get("name"), paket.get("beschreibung") or ""
    autor, version = paket.get("autor"), paket.get("version")
    if not isinstance(name, str) or not (MIN_NAME <= len(name.strip()) <= MAX_NAME):
        funde.append(Fund(BLOCKIERT, "form", f"Der Name muss {MIN_NAME} bis {MAX_NAME} Zeichen lang sein.", "Name"))
    if not isinstance(beschreibung, str) or len(beschreibung) > MAX_BESCHREIBUNG:
        funde.append(Fund(BLOCKIERT, "groesse", f"Die Beschreibung darf h\u00f6chstens {MAX_BESCHREIBUNG} Zeichen "
                          "haben.", "Beschreibung"))
    if not isinstance(version, str) or not _VERSION_RE.match(version.strip()):
        funde.append(Fund(BLOCKIERT, "form", "Die Version muss eine Zahl wie 1, 1.0 oder 1.2.3 sein.", "Version"))
    if not isinstance(autor, str) or not _AUTOR_RE.match(autor.strip()):
        funde.append(Fund(BLOCKIERT, "form", "Der Autor braucht ein Pseudonym aus 2 bis 40 Buchstaben/Ziffern "
                          "(kein echter Name n\u00f6tig).", "Autor"))
    elif _MAIL.search(autor) or _LINK.search(autor):
        funde.append(Fund(BLOCKIERT, "privat", "Als Autor bitte nur einen Fantasienamen \u2013 keine Mail-Adresse und "
                          "keinen Link.", "Autor"))
    for stelle, wert in (("Name", name), ("Beschreibung", beschreibung), ("Autor", autor)):
        if isinstance(wert, str):
            for f in pruefe_text(wert, stelle):
                _neu(funde, f)
    inhalt = paket.get("inhalt")
    if art == "skill":
        anweisung = inhalt.get("anweisung") if isinstance(inhalt, dict) else None
        if not isinstance(inhalt, dict) or set(inhalt) - {"anweisung"} or not isinstance(anweisung, str) \
                or not anweisung.strip():
            funde.append(Fund(BLOCKIERT, "form", "Ein Skill besteht nur aus einer Anweisung in Worten.", "Inhalt"))
        elif len(anweisung) > MAX_ANWEISUNG:
            funde.append(Fund(BLOCKIERT, "groesse", f"Die Anweisung ist zu lang ({_laenge(anweisung)} Zeichen, "
                              f"h\u00f6chstens {MAX_ANWEISUNG}).", "Anweisung"))
        else:
            for f in pruefe_text(anweisung, "Anweisung"):
                _neu(funde, f)
            # Im System-Prompt steht "- Name: Anweisung" - auch zusammen pruefen (Angriff auf zwei Felder verteilt)
            if isinstance(name, str):
                schon = {f.regel for f in funde}
                for f in pruefe_text(f"{name}: {anweisung}", "Name + Anweisung"):
                    if f.regel not in schon:
                        _neu(funde, f)
    else:
        schritte = inhalt.get("schritte") if isinstance(inhalt, dict) else None
        if not isinstance(inhalt, dict) or set(inhalt) - {"schritte"}:
            funde.append(Fund(BLOCKIERT, "form", "Ein Ablauf besteht nur aus seinen Schritten.", "Inhalt"))
        else:
            for f in pruefe_schritte(schritte):
                _neu(funde, f)
    return Bericht(funde)


def pruefe_skill(name: str, anweisung: str, beschreibung: str = "", autor: str = "Ich", version: str = "1.0") -> Bericht:
    return pruefen({"art": "skill", "name": name, "beschreibung": beschreibung, "autor": autor, "version": version,
                    "inhalt": {"anweisung": anweisung}})


def pruefe_ablauf(name: str, schritte: list, beschreibung: str = "", autor: str = "Ich",
                  version: str = "1.0") -> Bericht:
    return pruefen({"art": "ablauf", "name": name, "beschreibung": beschreibung, "autor": autor, "version": version,
                    "inhalt": {"schritte": schritte}})
