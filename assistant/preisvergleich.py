"""Einkaeufer-Kern: Preise aus Text ziehen, Shop-Serioesitaet grob einschaetzen, Angebote vergleichen.

Reine, netzfreie Logik (testbar) - der groessere Einkaeufer (eigene Seite, Web-Crawler ueber das ganze
Netz) baut darauf auf. Dieses Modul kauft NICHTS, ruft nichts im Netz ab und gibt keine Garantie:
Die Serioesitaets-Einschaetzung ist nur eine Heuristik (Warnsignale), kein Urteil - eine KI kann irren,
darum "keine Haftung bei Betrug". Die KI liefert den Text (z.B. aus einer Websuche); hier wird nur
ausgewertet und sortiert.
"""
from __future__ import annotations

import re

# Waehrungszeichen/-codes -> ISO-Code. Nur die gaengigsten; unbekannte bleiben als Rohtext stehen.
_ZEICHEN = {"€": "EUR", "$": "USD", "£": "GBP", "¥": "JPY", "₣": "CHF"}
_CODES = {"EUR", "USD", "GBP", "CHF", "JPY", "PLN", "CZK", "SEK", "NOK", "DKK", "CAD", "AUD"}

# Eine Zahl mit optionalen Tausender-/Dezimalzeichen: 1.299,00  1,299.00  19,99  1299  1 299,00.
# Erst die Variante MIT Tausendergruppen (verlangt mindestens eine), sonst faengt "119" von "1199" ab.
_ZAHL = r"\d{1,3}(?:[., \s]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?"
# Zeichen VOR der Zahl (z.B. "$ 19.99" / "EUR 19,99") oder NACH ihr (z.B. "19,99 EUR" / "19,99$").
_CUR_VOR = r"(?P<v>[€$£¥]|EUR|USD|GBP|CHF|JPY|PLN|CZK|SEK|NOK|DKK|CAD|AUD)"
_CUR_NACH = r"(?P<n>[€$£¥]|EUR|USD|GBP|CHF|JPY|PLN|CZK|SEK|NOK|DKK|CAD|AUD)"
_PREIS = re.compile(
    rf"(?:{_CUR_VOR}\s*)?(?P<zahl>{_ZAHL})(?:\s*{_CUR_NACH})?",
    re.IGNORECASE,
)


def _zahl(roh: str) -> float | None:
    """'1.299,00' / '1,299.00' / '19,99' / '1299' -> float. Heuristik: das am weitesten rechts
    stehende ,/. mit 1-2 Folgeziffern ist das Dezimalzeichen, der Rest sind Tausender."""
    s = re.sub(r"[ \s]", "", str(roh or "")).strip()
    if not s or not any(c.isdigit() for c in s):
        return None
    hat_komma, hat_punkt = "," in s, "." in s
    if hat_komma and hat_punkt:
        dez = "," if s.rfind(",") > s.rfind(".") else "."
        tausend = "." if dez == "," else ","
        s = s.replace(tausend, "").replace(dez, ".")
    elif hat_komma:
        # nur Komma: 1-2 Nachkommastellen -> Dezimalkomma, sonst (z.B. ,000) Tausender.
        teile = s.split(",")
        s = s.replace(",", ".") if (len(teile) == 2 and 1 <= len(teile[1]) <= 2) else s.replace(",", "")
    elif hat_punkt:
        teile = s.split(".")
        if len(teile) == 2 and 1 <= len(teile[1]) <= 2:
            pass                      # Dezimalpunkt (19.99)
        else:
            s = s.replace(".", "")    # Tausenderpunkt (1.299 / 1.234.567)
    try:
        wert = float(s)
    except ValueError:
        return None
    return wert if wert >= 0 else None


def _waehrung(treffer: re.Match) -> str:
    roh = (treffer.group("v") or treffer.group("n") or "").strip().upper()
    if not roh:
        return ""
    if roh in _ZEICHEN:
        return _ZEICHEN[roh]
    return roh if roh in _CODES else ""


def preise_finden(text: str, limit: int = 30) -> list[dict]:
    """Alle Geldbetraege aus einem Text ziehen (Betrag + Waehrung + Rohtext). Doppelte (gleicher Betrag
    UND Waehrung) werden zusammengefasst; sortiert vom guenstigsten zum teuersten."""
    gefunden: list[dict] = []
    gesehen: set[tuple[float, str]] = set()
    for m in _PREIS.finditer(str(text or "")):
        if not (m.group("v") or m.group("n")):
            continue                       # ohne Waehrungszeichen ist es nur irgendeine Zahl
        wert = _zahl(m.group("zahl"))
        if wert is None:
            continue
        waehrung = _waehrung(m)
        schluessel = (round(wert, 2), waehrung)
        if schluessel in gesehen:
            continue
        gesehen.add(schluessel)
        gefunden.append({"preis": round(wert, 2), "waehrung": waehrung, "roh": m.group(0).strip()})
        if len(gefunden) >= limit:
            break
    gefunden.sort(key=lambda e: e["preis"])
    return gefunden


# ------------------------------------------------------------------ Shop-Serioesitaet (Heuristik)
# Top-Level-Domains, die bei billig-Shops ueberdurchschnittlich oft fuer Betrug auffallen (Richtwert).
_HEIKLE_TLD = {"top", "xyz", "shop", "online", "store", "club", "live", "icu", "buzz", "sbs", "rest",
               "monster", "click", "work", "fit", "cfd", "gq", "tk", "ml", "ga", "cf"}
_SOLIDE_TLD = {"de", "com", "org", "net", "at", "ch", "co.uk", "fr", "it", "es", "nl", "eu"}


def _domain(url: str) -> str:
    s = str(url or "").strip().lower()
    s = re.sub(r"^[a-z]+://", "", s)        # Schema weg
    s = s.split("/")[0].split("?")[0]       # Pfad/Query weg
    s = s.split("@")[-1]                     # evtl. Benutzer@ weg
    if ":" in s:
        s = s.split(":")[0]                 # Port weg
    return s.strip(".")


def _tld(domain: str) -> str:
    teile = domain.split(".")
    if len(teile) >= 3 and ".".join(teile[-2:]) in ("co.uk", "com.au", "co.jp"):
        return ".".join(teile[-2:])
    return teile[-1] if teile else ""


def shop_vertrauen(url: str) -> dict:
    """Grobe Einschaetzung, ob eine Shop-Adresse serioes wirkt. Nur Warnsignale, KEINE Garantie.
    stufe: 'gut' | 'unklar' | 'vorsicht'; dazu die Gruende (damit ein Mensch selbst urteilt)."""
    domain = _domain(url)
    if not domain or "." not in domain:
        return {"domain": domain, "stufe": "unklar", "gruende": ["Keine erkennbare Web-Adresse."]}
    gruende: list[str] = []
    punkte = 0  # > 0 verdaechtig, < 0 beruhigend
    tld = _tld(domain)
    if domain.startswith("xn--") or "xn--" in domain:
        punkte += 2
        gruende.append("Adresse nutzt Sonderzeichen (Punycode) - oft fuer taeuschend aehnliche Namen.")
    if tld in _HEIKLE_TLD:
        punkte += 2
        gruende.append(f"Endung .{tld} faellt bei Fake-Shops ueberdurchschnittlich oft auf (Richtwert).")
    elif tld in _SOLIDE_TLD:
        punkte -= 1
    kern = domain.split(".")[0]
    if kern.count("-") >= 3:
        punkte += 1
        gruende.append("Sehr viele Bindestriche im Namen - bei Fake-Shops haeufig.")
    if len(kern) >= 25:
        punkte += 1
        gruende.append("Ungewoehnlich langer Domain-Name.")
    if re.search(r"(outlet|sale|cheap|billig|discount|clearance|mega|deal|guenstig)", kern):
        punkte += 1
        gruende.append("Lockname (billig/outlet/sale ...) im Domain-Namen - Vorsicht, nicht automatisch Betrug.")
    marken = ("amazon", "paypal", "apple", "nike", "adidas", "zalando", "lidl", "ebay", "ikea")
    if any(mk in kern and not kern.startswith(mk) and kern != mk for mk in marken):
        punkte += 2
        gruende.append("Bekannter Markenname steckt mitten im Domain-Namen - oft eine Nachmache.")
    stufe = "vorsicht" if punkte >= 2 else ("unklar" if punkte == 1 else "gut")
    if stufe == "gut" and not gruende:
        gruende.append("Keine auffaelligen Warnsignale in der Adresse (keine Garantie - Impressum/Bewertungen pruefen).")
    return {"domain": domain, "stufe": stufe, "gruende": gruende}


# ------------------------------------------------------------------ Angebote aus einem Text ziehen
# Link im Text (mit Schema/www oder nackte domain.tld) - fuer die Paarung Preis <-> Shop.
_LINK = re.compile(
    r"(?:https?://|www\.)[^\s<>\"')\]]+"
    r"|(?<![\w@./-])[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9-]+)*\.[a-z]{2,}(?:/[^\s<>\"')\]]*)?",
    re.IGNORECASE,
)


def angebote_aus_text(text: str, limit: int = 20) -> list[dict]:
    """Aus einem Text (z.B. Websuche-Treffer) Angebote ziehen: jeden Preis mit dem im Text am naechsten
    stehenden Shop (Domain/URL) paaren. Rueckgabe: [{url, domain, preis, waehrung, roh}], guenstigster
    zuerst. Heuristik - die eigentliche Suche macht die KI (web_suche); hier wird nur ausgewertet."""
    roh = str(text or "")
    links = []  # (position, domain, roh_url)
    gesehen_pos: set[int] = set()
    for m in _LINK.finditer(roh):
        url = m.group(0).rstrip(".,!?;:)")
        dom = _domain(url)
        if dom and "." in dom and m.start() not in gesehen_pos:
            links.append((m.start(), dom, url))
            gesehen_pos.add(m.start())

    angebote: list[dict] = []
    gesehen: set[tuple] = set()
    for m in _PREIS.finditer(roh):
        if not (m.group("v") or m.group("n")):
            continue
        wert = _zahl(m.group("zahl"))
        if wert is None:
            continue
        waehrung = _waehrung(m)
        if links:
            # Der Shop steht in Treffer-Listen VOR seinem Preis -> das zuletzt davor genannte Shop nehmen;
            # steht keiner davor, das erste danach.
            davor = [l for l in links if l[0] <= m.start()]
            _, dom, url = (max(davor, key=lambda l: l[0]) if davor else min(links, key=lambda l: l[0]))
        else:
            dom, url = "", ""
        schluessel = (dom, round(wert, 2), waehrung)
        if schluessel in gesehen:
            continue
        gesehen.add(schluessel)
        angebote.append({"url": url, "domain": dom, "preis": round(wert, 2),
                         "waehrung": waehrung, "roh": m.group(0).strip()})
        if len(angebote) >= limit:
            break
    angebote.sort(key=lambda e: e["preis"])
    return angebote


# ------------------------------------------------------------------ Angebote vergleichen
_RANG = {"gut": 0, "unklar": 1, "vorsicht": 2}


def vergleichen(angebote: list[dict]) -> list[dict]:
    """Angebote ([{name?, url?, preis, waehrung?}, ...]) ordnen: zuerst serioeser wirkende Shops, darin
    der guenstigste Preis zuerst. Jedes Angebot bekommt die Vertrauens-Einschaetzung dazu; das erste
    bekommt 'empfehlung': True. Angebote ohne gueltigen Preis landen hinten."""
    aufbereitet: list[dict] = []
    for a in angebote or []:
        if not isinstance(a, dict):
            continue
        preis = a.get("preis")
        try:
            preis = float(preis) if preis is not None else None
        except (TypeError, ValueError):
            preis = None
        url = str(a.get("url") or "")
        vertrauen = shop_vertrauen(url) if url else {"domain": "", "stufe": "unklar", "gruende": []}
        aufbereitet.append({
            "name": str(a.get("name") or vertrauen.get("domain") or "").strip(),
            "url": url,
            "preis": round(preis, 2) if preis is not None else None,
            "waehrung": str(a.get("waehrung") or "").upper(),
            "vertrauen": vertrauen["stufe"],
            "gruende": vertrauen["gruende"],
        })
    aufbereitet.sort(key=lambda e: (
        e["preis"] is None,
        _RANG.get(e["vertrauen"], 1),
        e["preis"] if e["preis"] is not None else float("inf"),
    ))
    for i, e in enumerate(aufbereitet):
        e["empfehlung"] = (i == 0 and e["preis"] is not None)
    return aufbereitet
