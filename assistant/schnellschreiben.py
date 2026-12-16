"""Schnellschreiben: Mails und lange Texte in Sekunden statt Minuten (Owner-Wunsch 14.12.2026: "Schreib eine Mail an
X mit Inhalt Y - egal ob 16 Seiten oder ein Wort - in hoechstens 10 Sekunden fertig und bereit zum Abschicken").

Bisher lief so ein Auftrag durch die volle Werkzeug-Schleife: 100 Werkzeug-Beschreibungen + 59k Zeichen System-Prompt
pro Runde, 2-3 Runden, der Mailtext entstand unsichtbar als Werkzeug-Argument (nicht gestreamt) - und mit
"alles erlauben" wurde die Mail sofort GESENDET statt gezeigt.

Jetzt:
1. erkennen(): reine Textregeln - "schreib/verfass ... (E-)Mail an ..." oder ein langer Text ("16 Seiten",
   "2000 Woerter"). Mails, die erst gelesen werden muessen ("antworte auf die letzte Mail"), gehen den normalen Weg -
   ebenso alles, was nur das Wort Mail enthaelt, aber keinen Schreib-Auftrag ("mach den Mail-Client auf", "schick
   die Mail an Tom weiter", "schick mir eine Mail, wenn ...").
2. EIN schneller Aufruf ohne Werkzeuge und ohne Nachdenken, schlanker Prompt, live gestreamt (man sieht die Mail
   entstehen). Ergebnis: Betreff + Text.
3. Lange Texte: erst eine Gliederung (kurz), dann schreiben ALLE Abschnitte GLEICHZEITIG (bis zu 12 parallel),
   am Ende in Reihenfolge zusammengesetzt. 16 Seiten brauchen so etwa so lange wie ein Abschnitt.
4. Die Mail landet als ENTWURF-Karte im Chat (An/Betreff/Text bearbeitbar) mit "Senden" - gesendet wird nur
   auf Klick. Der Entwurf steht auch im Gespraechsverlauf, damit "mach sie kuerzer" funktioniert.
"""
from __future__ import annotations

import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Callable

from .logging_setup import get_logger

logger = get_logger()

WOERTER_PRO_SEITE = 350
LANG_AB_WOERTERN = 1200          # ab hier: Gliederung + Abschnitte parallel
WOERTER_PRO_ABSCHNITT = 450
MAX_PARALLEL = 12

# Nur "schreib/verfass eine Mail"-Auftraege. Der Schreib-Auftrag muss VORN stehen (hoechstens Fuellwoerter oder
# "Kannst du" davor) - "Mach mir eine Notiz, dass ich Tom eine Mail schreiben muss", "Mach den Mail-Client auf" oder
# "mach eine Zusammenfassung der Mail" sind keine Mail-Entwuerfe und brauchen Werkzeuge (normaler Weg).
_VORSPANN = (r"^\W*(?:(?:hey|hallo|hi|ok(?:ay)?|gut|super|prima|also|so|und|dann|jetzt|nun|bitte|nova)\b\W*)*"
             r"(?:(?:kannst|k(?:oe|\u00f6)nntest|w(?:ue|\u00fc)rdest)\s+du\s+)?(?:(?:bitte|mal|noch|kurz|schnell)\s+)*")
# "Mail" als eigenes Wort - nicht "Mail-Client", "Mail-Programm", "Mail-Adresse" ...
_MAILWORT = r"\b(?:e-?mail|mail)\b(?!-\w)"
# "Schreib/Verfass/Formulier/Entwirf (mir) eine Mail an Tom ..."
_MAIL = re.compile(_VORSPANN + r"(?:schreib|verfass|formulier|entwirf|entwerf)\w*\b[^.?!\n]{0,80}?" + _MAILWORT,
                   re.I)
# "Kannst du Tom eine Mail schreiben?", "Bitte eine Bewerbungs-Mail schreiben fuer ..." - hoechstens drei Woerter
# vor der Mail, das Schreib-Verb danach (und nicht "... schreiben muss").
_MAIL_UMGEKEHRT = re.compile(
    _VORSPANN + r"(?:[\w'-]+\s+){0,3}?(?:\w+-)?" + _MAILWORT
    + r"[^.?!\n]{0,60}?\b(?:schreib|verfass|formulier|aufsetz|entwerf)\w*\b"
    r"(?!\s+(?:muss|musst|m(?:ue|\u00fc)ssen|soll|sollst|sollte|will|wollte|kann|darf|werde|wird))", re.I)
# "Schick/Sende Tom eine Mail, dass ..." - nur eine NEUE Mail ("eine Mail"), nicht "die Mail" (weiterleiten,
# abschicken) und nicht "schick mir eine Mail, wenn ..." (Benachrichtigung = Werkzeug/Zeitplan).
_MAIL_SENDEN = re.compile(_VORSPANN + r"(?:schick|send)\w*\b(?!\s+(?:mir|uns)\b)[^.?!\n]{0,40}?"
                          r"\b(?:eine|ne)\s+(?:[\w-]+\s+){0,2}?(?:\w+-)?" + _MAILWORT, re.I)
_SENDEN_NICHT = re.compile(r"\b(weiter\w*|wenn|sobald|falls|nachdem|bevor|jeden|jede|t(?:ae|\u00e4)glich|immer)\b",
                           re.I)
# "Schreib mir eine Mail, wenn der Download fertig ist" = Benachrichtigung, kein Entwurf.
_AN_MICH_WENN = re.compile(r"^[^.?!\n]*?\b(?:schreib|schick|send)\w*\s+(?:mir|uns)\b[^.?!\n]*\b(?:wenn|sobald|falls)\b",
                           re.I)
# Diese Auftraege brauchen erst das Postfach (lesen) -> normaler Weg mit Werkzeugen.
_POSTFACH = re.compile(r"\b(antwort\w*\s+auf|beantworte|letzte[nm]?\s+mail|die\s+mail\s+von|weiterleit|"
                       r"lies|zeig|posteingang|ungelesen|anhang|entwurf)\b"
                       r"|\b(schick|send)\w*\b.*\bab\s*[.!?]*$", re.I)   # "schick die Mail ab" = den Entwurf senden
_TEXT = re.compile(r"\b(schreib|verfass|formulier)\w*\b[^.?!\n]{0,80}?\b(text|aufsatz|artikel|bericht|essay|"
                   r"geschichte|hausarbeit|referat|kapitel|rede|blog\w*|beitrag|dokumentation|konzept)\b", re.I)
_ADRESSE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_EMPFAENGER = re.compile(r"\ban\s+(?:meine[nmrs]?\s+|den\s+|die\s+|das\s+|herrn?\s+|frau\s+)?"
                         r"([A-Z\u00c4\u00d6\u00dc][\w\u00e4\u00f6\u00fc\u00df-]+(?:\s+[A-Z\u00c4\u00d6\u00dc][\w\u00e4\u00f6\u00fc\u00df-]+)?)")
_SEITEN = re.compile(r"(\d{1,3})\s*(seiten|pages)\b", re.I)
_WOERTER = re.compile(r"(\d{2,5})\s*(w\u00f6rter|woerter|worte|words)\b", re.I)


@dataclass
class Auftrag:
    art: str            # "mail" | "text"
    text: str
    an: str = ""        # E-Mail-Adresse(n), wenn im Auftrag genannt
    an_name: str = ""   # sonst der Name ("an Tom")
    woerter: int = 150


def _laenge(text: str, standard: int) -> int:
    m = _WOERTER.search(text)
    if m:
        return max(20, min(20_000, int(m.group(1))))
    m = _SEITEN.search(text)
    if m:
        return max(1, min(60, int(m.group(1)))) * WOERTER_PRO_SEITE
    if re.search(r"\b(ausf(?:\u00fc|ue)hrlich|detailliert)\w*|\blange?[nrs]?\b", text, re.I):
        return max(standard, 600)
    if re.search(r"\b(kurz|knapp)\w*|\bein(en)?\s+satz|\bzwei\s+s(?:\u00e4|ae)tze", text, re.I):
        return min(standard, 80)
    return standard


def _ist_mail_auftrag(t: str) -> bool:
    """Will der Mensch eine NEUE Mail geschrieben haben (nicht: Mail-Programm oeffnen, weiterleiten, zusammenfassen,
    sich spaeter benachrichtigen lassen)? Im Zweifel nein - dann der normale Weg mit Werkzeugen."""
    if _POSTFACH.search(t):
        return False
    if _AN_MICH_WENN.search(t) and not (_ADRESSE.search(t) or _EMPFAENGER.search(t)):
        return False                                     # an mich + Bedingung, kein anderer Empfaenger
    if _MAIL.search(t) or _MAIL_UMGEKEHRT.search(t):
        return True
    return bool(_MAIL_SENDEN.search(t)) and not _SENDEN_NICHT.search(t)


def erkennen(text: str) -> Auftrag | None:
    """Ist das ein reiner Schreib-Auftrag, den der schnelle Weg erledigen kann?"""
    t = str(text or "").strip()
    if not t or len(t) > 6000:
        return None
    if _ist_mail_auftrag(t):
        adressen = _ADRESSE.findall(t)
        name = ""
        if not adressen:
            m = _EMPFAENGER.search(t)
            name = m.group(1) if m else ""
        return Auftrag("mail", t, an=", ".join(dict.fromkeys(adressen)), an_name=name, woerter=_laenge(t, 150))
    if _TEXT.search(t):
        woerter = _laenge(t, 0)
        if woerter >= LANG_AB_WOERTERN:
            return Auftrag("text", t, woerter=woerter)
    return None


# ================================================================================ Prompts
def _wer(config) -> str:
    about = getattr(config, "about", {}) or {}
    name = str(about.get("name") or about.get("vorname") or "").strip()
    return name


MAIL_SYSTEM = ("Du schreibst E-Mails im Namen deines Menschen{wer}. Schreib die Mail sofort fertig - auf Deutsch, "
               "ausser der Auftrag verlangt eine andere Sprache. Passender Ton (freundlich-locker unter Bekannten, "
               "hoeflich-foermlich bei Firmen/Behoerden), korrekte Anrede und Gruss{gruss}. Keine Platzhalter wie "
               "[Name], ausser eine Angabe fehlt wirklich. Ungefaehr {woerter} Woerter.\n\n"
               "Antworte GENAU in diesem Format und mit nichts sonst:\nBetreff: <Betreff>\n\n<Text der Mail>")
TEXT_GLIEDERUNG = ("Plane einen Text mit etwa {woerter} Woertern zu diesem Auftrag. Gib NUR JSON zurueck: "
                   '{{"titel": "...", "abschnitte": [{{"ueberschrift": "...", "inhalt": "2-3 Saetze, was hinein '
                   'gehoert"}}]}} mit genau {n} Abschnitten in sinnvoller Reihenfolge.\n\nAUFTRAG:\n{auftrag}')
TEXT_ABSCHNITT = ("Du schreibst EINEN Abschnitt eines laengeren Textes. Gesamtauftrag: {auftrag}\n\nTitel: {titel}\n"
                  "Gliederung (nur zur Orientierung - schreibe NUR deinen Abschnitt):\n{gliederung}\n\n"
                  "DEIN Abschnitt ({nr} von {n}): \"{ueberschrift}\" - {inhalt}\n\n"
                  "Schreib etwa {woerter} Woerter Fliesstext auf Deutsch, ohne die Ueberschrift zu wiederholen, ohne "
                  "Einleitung wie 'In diesem Abschnitt' und ohne Schlussformel (ausser im letzten Abschnitt).")


def mail_zerlegen(roh: str) -> tuple[str, str]:
    """'Betreff: ...\\n\\nText' -> (betreff, text). Ohne Betreff-Zeile: erste Zeile wird nicht geraten."""
    roh = (roh or "").strip()
    m = re.match(r"^\s*(?:\*\*)?betreff(?:\*\*)?\s*:\s*(.+?)\s*(?:\n|$)", roh, re.I)
    if m:
        return m.group(1).strip().strip("*").strip(), roh[m.end():].strip()
    return "", roh


def _json(roh: str) -> dict:
    m = re.search(r"\{.*\}", roh or "", re.S)
    try:
        return json.loads(m.group(0)) if m else {}
    except ValueError:
        return {}


# ================================================================================ Schreiben
def mail_schreiben(provider, config, auftrag: Auftrag, on_text: Callable[[str], None] | None = None) -> dict:
    """Ein schneller Aufruf -> {'betreff', 'text', 'an', 'an_name'} (live gestreamt)."""
    wer = _wer(config)
    system = MAIL_SYSTEM.format(wer=f" ({wer})" if wer else "", woerter=auftrag.woerter,
                                gruss=f" mit dem Namen {wer}" if wer else "")
    if auftrag.woerter >= LANG_AB_WOERTERN:
        t = lang_schreiben(provider, config, Auftrag("text", auftrag.text, woerter=auftrag.woerter), on_text)
        return {"betreff": t["titel"], "text": t["text"], "an": auftrag.an, "an_name": auftrag.an_name}
    roh = provider.schnell_schreiben(system, auftrag.text, on_text=on_text,
                                     max_tokens=max(600, int(auftrag.woerter * 2.2) + 200))
    betreff, text = mail_zerlegen(roh)
    return {"betreff": betreff, "text": text, "an": auftrag.an, "an_name": auftrag.an_name}


def lang_schreiben(provider, config, auftrag: Auftrag, on_text: Callable[[str], None] | None = None,
                   parallel: int = MAX_PARALLEL) -> dict:
    """Langer Text: Gliederung, dann alle Abschnitte gleichzeitig. -> {'titel', 'text', 'abschnitte'}."""
    n = max(2, min(40, round(auftrag.woerter / WOERTER_PRO_ABSCHNITT)))
    plan = _json(provider.ask_once(TEXT_GLIEDERUNG.format(woerter=auftrag.woerter, n=n, auftrag=auftrag.text),
                                   max_tokens=2500))
    abschnitte = [a for a in (plan.get("abschnitte") or []) if isinstance(a, dict)][:40]
    if not abschnitte:
        abschnitte = [{"ueberschrift": f"Teil {i + 1}", "inhalt": ""} for i in range(n)]
    titel = str(plan.get("titel") or "").strip()
    gliederung = "\n".join(f"{i + 1}. {a.get('ueberschrift', '')}" for i, a in enumerate(abschnitte))
    je = max(120, auftrag.woerter // len(abschnitte))
    if on_text:
        on_text(f"**{titel or 'Text'}** \u2013 {len(abschnitte)} Abschnitte werden gleichzeitig geschrieben \u2026\n\n")
    fertig = [0]
    sperre = threading.Lock()

    def eins(i: int) -> str:
        a = abschnitte[i]
        prompt = TEXT_ABSCHNITT.format(auftrag=auftrag.text, titel=titel, gliederung=gliederung, nr=i + 1,
                                       n=len(abschnitte), ueberschrift=a.get("ueberschrift", ""),
                                       inhalt=a.get("inhalt", ""), woerter=je)
        try:
            t = provider.ask_once(prompt, max_tokens=int(je * 2.2) + 300)
        except Exception as exc:  # noqa: BLE001 - ein Abschnitt darf den Rest nicht verhindern
            logger.info("Abschnitt %d ging nicht: %s", i + 1, exc)
            t = ""
        with sperre:
            fertig[0] += 1
        return t

    with ThreadPoolExecutor(max_workers=max(1, min(parallel, len(abschnitte)))) as pool:
        texte = list(pool.map(eins, range(len(abschnitte))))
    teile = []
    for a, t in zip(abschnitte, texte):
        kopf = str(a.get("ueberschrift", "")).strip()
        teile.append((f"## {kopf}\n\n" if kopf else "") + (t or "(Dieser Abschnitt konnte nicht geschrieben werden.)"))
    text = "\n\n".join(teile)
    if on_text:
        on_text(text)
    return {"titel": titel, "text": text, "abschnitte": len(abschnitte)}
