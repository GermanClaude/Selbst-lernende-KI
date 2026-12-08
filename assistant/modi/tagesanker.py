"""Themen-Modus Tagesanker: Tag aus Haltepunkten, echten Zeitfenstern und Wegen bauen.

Der Rechenkern rechnet in Minuten und prueft, ob der Tag ueberhaupt passt:
- Ueberlappungen zusammenfassen (zwei Bloecke, die sich schneiden, belegen nicht doppelt)
- freie Zeit = Tag minus belegte Zeit, mit Liste der Luecken ab 15 Minuten
- Ueberbuchung melden, statt einen Plan zu bauen, der nicht aufgeht
- Aufgaben nach Ort buendeln (weniger Wege)
- Tageskarte als Text und .ics

Kein Medizinprodukt: keine Diagnosen, keine Behandlung.
"""
from __future__ import annotations

import datetime as _dt

from .basis import Modus

MIN_PUFFER = 10        # Minuten Puffer, die zwischen zwei Bloecken bleiben sollen
MIN_LUECKE = 15        # ab so vielen freien Minuten wird eine Luecke als nutzbar gemeldet


def minuten(wert) -> int:
    """'07:30' oder 450 oder '7:30' -> Minuten seit Mitternacht."""
    if isinstance(wert, (int, float)):
        return int(wert)
    text = str(wert or "").strip().replace(".", ":")
    if ":" not in text:
        raise ValueError(f"Uhrzeit '{wert}' nicht verstanden (erwartet z.B. 07:30)")
    stunde, minute = text.split(":")[:2]
    h, m = int(stunde), int(minute)
    if not (0 <= h <= 24 and 0 <= m < 60):
        raise ValueError(f"Uhrzeit '{wert}' liegt ausserhalb des Tages")
    return h * 60 + m


def uhrzeit(als_minuten: int) -> str:
    """Minuten -> 'HH:MM' (ueber 24:00 bleibt als 25:00 sichtbar, statt zu verschwinden)."""
    return f"{int(als_minuten) // 60:02d}:{int(als_minuten) % 60:02d}"


def dauer_text(als_minuten: int) -> str:
    """'1 h 25 min' - lesbar statt 85."""
    m = max(0, int(als_minuten))
    stunden, rest = divmod(m, 60)
    if stunden and rest:
        return f"{stunden} h {rest} min"
    if stunden:
        return f"{stunden} h"
    return f"{rest} min"


def _block_minuten(block: dict) -> tuple[int, int]:
    von = minuten(block.get("von") or block.get("start") or 0)
    bis = minuten(block.get("bis") or block.get("ende") or 0)
    if bis < von:
        bis += 12 * 60                                 # ueber Mitternacht gedacht: 23:00-01:00
    return von, bis


def zusammenfassen(bloecke) -> list:
    """Ueberlappende Bloecke zu einem verschmelzen (sortiert, lueckenlos)."""
    bereiche = sorted(_block_minuten(b) for b in bloecke or [])
    if not bereiche:
        return []
    ergebnis = [list(bereiche[0])]
    for von, bis in bereiche[1:]:
        if von <= ergebnis[-1][1]:
            ergebnis[-1][1] = max(ergebnis[-1][1], bis)
        else:
            ergebnis.append([von, bis])
    return [{"von": uhrzeit(v), "bis": uhrzeit(b), "minuten": b - v} for v, b in ergebnis]


def frei(tag_start="07:00", tag_ende="22:00", bloecke=(), min_puffer: int = MIN_PUFFER) -> dict:
    """Freie Zeit im Tag berechnen - mit Luecken, Ueberlappungen und Ueberbuchungs-Warnung."""
    start, ende = minuten(tag_start), minuten(tag_ende)
    if ende <= start:
        raise ValueError("Tagesende muss nach dem Tagesbeginn liegen")
    belegt = zusammenfassen(bloecke)
    # Ausserhalb wird an den ECHTEN Bloecken geprueft (nicht am verschmolzenen), damit der Hinweis
    # den Block nennt, den es wirklich betrifft.
    ausserhalb = [{"von": uhrzeit(v), "bis": uhrzeit(b)}
                  for v, b in (_block_minuten(blk) for blk in bloecke or [])
                  if v < start or b > ende]
    gesamt_belegt = sum(b["minuten"] for b in belegt)
    luecken = []
    zeiger = start
    for b in belegt:
        von, bis = minuten(b["von"]), minuten(b["bis"])
        if von - zeiger >= MIN_LUECKE:
            luecken.append({"von": uhrzeit(zeiger), "bis": uhrzeit(von), "minuten": von - zeiger})
        zeiger = max(zeiger, bis)
    if ende - zeiger >= MIN_LUECKE:
        luecken.append({"von": uhrzeit(zeiger), "bis": uhrzeit(ende), "minuten": ende - zeiger})
    fenster = ende - start
    nutzbar = sum(l["minuten"] for l in luecken)
    return {"fenster_minuten": fenster, "belegt_minuten": gesamt_belegt,
            "frei_minuten": max(0, fenster - gesamt_belegt),
            "nutzbar_minuten": nutzbar, "luecken": luecken,
            "ueberlappung": len(belegt) < len([b for b in bloecke or []]),
            "ausserhalb": [b["von"] + "-" + b["bis"] for b in ausserhalb],
            "ausserhalb_bloecke": ausserhalb,
            "ueberbucht": gesamt_belegt + min_puffer * max(0, len(belegt) - 1) > fenster}


def passt(aufgaben, tag_start="07:00", tag_ende="22:00", bloecke=()) -> dict:
    """Pruefen, ob die geplanten Aufgaben ueberhaupt in den Tag passen."""
    lage = frei(tag_start, tag_ende, bloecke)
    gebraucht = sum(max(0, int(a.get("minuten") or 0)) for a in (aufgaben or []))
    return {"gebraucht_minuten": gebraucht, "frei_minuten": lage["nutzbar_minuten"],
            "passt": gebraucht <= lage["nutzbar_minuten"],
            "ueber_minuten": max(0, gebraucht - lage["nutzbar_minuten"])}


def nach_ort(bloecke) -> dict:
    """Bloecke nach Ort buendeln - so wenig Wege wie moeglich, je Ort nach Uhrzeit sortiert."""
    gruppen: dict[str, list] = {}
    for b in bloecke or []:
        ort = str(b.get("ort") or "ohne Ort").strip()
        try:
            von, bis = _block_minuten(b)
        except ValueError:
            continue
        gruppen.setdefault(ort, []).append({"was": str(b.get("was") or ""),
                                            "von": uhrzeit(von), "bis": uhrzeit(bis)})
    for liste in gruppen.values():
        liste.sort(key=lambda x: x["von"])
    return gruppen


def tageskarte(tag_start="07:00", tag_ende="22:00", bloecke=(), heute=None) -> str:
    """Die Tageskarte als Text zum Abhaken: Zeitleiste plus Lage in einem Satz."""
    lage = frei(tag_start, tag_ende, bloecke)
    kopf = (heute or _dt.date.today()).strftime("%d.%m.%Y") if not isinstance(heute, str) else heute
    zeilen = [f"TAGESKARTE {kopf}", f"Tag: {tag_start} bis {tag_ende}", ""]
    einheiten = []
    for b in bloecke or []:
        try:
            von, bis = _block_minuten(b)
        except ValueError:
            continue
        einheiten.append((von, bis, b))
    for von, bis, b in sorted(einheiten):
        ort = f" [{b['ort']}]" if b.get("ort") else ""
        zeilen.append(f"[ ] {uhrzeit(von)}-{uhrzeit(bis)}  {b.get('was') or 'Block'}{ort} "
                      f"({dauer_text(bis - von)})")
    zeilen.append("")
    if lage["ueberbucht"]:
        zeilen.append("ACHTUNG: Der Tag ist ueberbucht - etwas muss raus.")
    else:
        zeilen.append(f"Frei: {dauer_text(lage['frei_minuten'])} "
                      f"(davon nutzbar {dauer_text(lage['nutzbar_minuten'])}).")
    for luecke in lage["luecken"]:
        zeilen.append(f"Luecke {luecke['von']}-{luecke['bis']} ({dauer_text(luecke['minuten'])})")
    if lage["ueberlappung"]:
        zeilen.append("Hinweis: zwei Bloecke ueberschneiden sich - zusammengefasst gerechnet.")
    if lage["ausserhalb"]:
        zeilen.append("Ausserhalb des Tages: " + ", ".join(lage["ausserhalb"]))
    return "\n".join(zeilen)


def _ics_zeit(datum: _dt.date, als_minuten: int) -> str:
    return f"{datum.strftime('%Y%m%d')}T{int(als_minuten) // 60:02d}{int(als_minuten) % 60:02d}00"


def ics(bloecke, tag=None, kalender: str = "Tagesanker") -> str:
    """Tageskarte als .ics - ein Termin je Block, mit 5 Minuten Vorlauf."""
    datum = tag if isinstance(tag, _dt.date) else _dt.date.today()
    zeilen = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Nova//Tagesanker//DE",
              "CALSCALE:GREGORIAN", f"X-WR-CALNAME:{kalender}"]
    stamp = _dt.datetime.now().strftime("%Y%m%dT%H%M%S")
    nummer = 0
    for b in bloecke or []:
        try:
            von, bis = _block_minuten(b)
        except ValueError:
            continue
        nummer += 1
        was = str(b.get("was") or "Block").replace("\n", " ")
        ort = f"\\nOrt: {b['ort']}" if b.get("ort") else ""
        zeilen += ["BEGIN:VEVENT",
                   f"UID:nova-anker-{nummer}-{datum.strftime('%Y%m%d')}@nova",
                   f"DTSTAMP:{stamp}Z",
                   f"DTSTART:{_ics_zeit(datum, von)}",
                   f"DTEND:{_ics_zeit(datum, bis)}",
                   f"SUMMARY:{was}",
                   f"DESCRIPTION:Tagesanker-Block{ort}",
                   "BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:-PT5M",
                   f"DESCRIPTION:{was} in 5 Minuten", "END:VALARM",
                   "END:VEVENT"]
    zeilen.append("END:VCALENDAR")
    return "\r\n".join(zeilen) + "\r\n"


class Tagesanker(Modus):
    schluessel = "tagesanker"
    name = "Tagesanker"
    beruf = "Tagesplaner mit Zeitrechnung"
    beschreibung = ("Du baust den Tag aus festen Haltepunkten, echten Zeitfenstern und Wegen. Du rechnest "
                    "in Minuten nach, ob der Tag passt, meldest Ueberbuchung offen und lieferst eine "
                    "Tageskarte zum Abhaken.")

    rechenkern = (
        "minuten('07:30') / uhrzeit(450) / dauer_text(85) - Zeit in Minuten und zurueck",
        "zusammenfassen(bloecke) - Ueberlappungen verschmelzen, damit nichts doppelt zaehlt",
        "frei(tag_start, tag_ende, bloecke) - freie Zeit, Luecken ab 15 min, Ueberbuchung",
        "passt(aufgaben, ...) - passen die geplanten Aufgaben in den Tag?",
        "nach_ort(bloecke) - Aufgaben nach Ort buendeln (weniger Wege)",
        "tageskarte(...) / ics(bloecke) - Tageskarte als Text und Kalenderdatei",
    )
    werkzeuge = (
        "zeitplan - Erinnerungen fuer Wechsel und Pausen anlegen",
        "premium_fokus - Fokusbloecke mit Timer",
        "datum_rechnen - Tage und Werktage",
    )
    ablauf = (
        "Erststart: feste Haltepunkte aufnehmen (Aufstehen, Essen, Arbeit, Feierabend, Schlafen) und "
        "die realistische Wachzeit nennen lassen - daraus entsteht das Fenster.",
        "Aufnehmen: Aufgaben mit Dauer und Ort in Minuten. Dauer unbekannt? In zwei Groessen fragen "
        "('kurz' 15, 'richtig' 45) statt zu raten.",
        "Rechnen: frei() ausrechnen und ehrlich sagen, ob es passt. Passt es nicht, wird gestrichen - "
        "nicht der Tag gestreckt.",
        "Ordnen: nach_ort() nutzen, Wege zusammenlegen, Puffer zwischen Bloecken lassen.",
        "Ausgeben: Tageskarte zum Abhaken plus .ics, dazu hoechstens eine Erinnerung fuer den wichtigsten "
        "Wechsel.",
        "Abends: was lief, was rutscht auf morgen - in einem Satz, ohne Vorwuerfe.",
    )
    regeln = (
        "Jede Zeitrechnung kommt aus dem Rechenkern (Minuten), nie aus dem Bauch.",
        "Der Tag wird bewusst kleiner geplant als machbar: hoechstens 70 % der freien Zeit verplanen.",
        "Ueberbuchung wird gemeldet, nicht kaschiert ('das passt nicht, es fehlen 40 Minuten').",
        "Zwischen zwei Bloecken mindestens 10 Minuten Puffer einplanen.",
        "Wegezeit bei Terminen mitrechnen und Aufgaben nach Ort buendeln.",
        "Kein Plan ohne Pause, kein Plan ohne Ende - der Feierabend ist ein Block wie jeder andere.",
        "Bei Beschwerden, Schlafproblemen oder Erschoepfung: keine Diagnose, Verweis an Arzt oder Aerztin.",
    )
    ausgaben = (
        "Tageskarte als Text zum Abhaken (Zeitleiste, Luecken, Lage)",
        ".ics-Tagesplan mit Vorwarnung je Block",
        "Liste der Aufgaben nach Ort gebuendelt",
        "Ein Satz Lage: passt der Tag oder nicht, und was faellt raus",
    )
    grenzen = ("Kein Medizinprodukt: keine Diagnose, keine Behandlung, keine Therapie - bei Beschwerden "
               "verweise an Arzt oder Aerztin. Termine nur nach ausdruecklichem Ja anlegen.")

    def kurzstand(self) -> str:
        bloecke = self.liste("bloecke")
        einstellungen = self.laden().get("einstellungen") or {}
        start = einstellungen.get("tag_start") or "07:00"
        ende = einstellungen.get("tag_ende") or "22:00"
        if not bloecke:
            return f"Tag {start}-{ende}: noch keine Bloecke eingetragen."
        try:
            lage = frei(start, ende, bloecke)
        except ValueError:
            return f"{len(bloecke)} Bloecke eingetragen, Zeiten unklar."
        text = (f"{len(bloecke)} Bloecke, frei {dauer_text(lage['frei_minuten'])}, "
                f"davon nutzbar {dauer_text(lage['nutzbar_minuten'])}")
        if lage["ueberbucht"]:
            text += " - Tag ueberbucht"
        return text + "."

    def stand_felder(self) -> dict:
        bloecke = self.liste("bloecke")
        einstellungen = self.laden().get("einstellungen") or {}
        start = einstellungen.get("tag_start") or "07:00"
        ende = einstellungen.get("tag_ende") or "22:00"
        kennzahlen = [{"wert": len(bloecke), "text": "Bloecke"}]
        try:
            lage = frei(start, ende, bloecke)
            kennzahlen.append({"wert": dauer_text(lage["frei_minuten"]), "text": "frei"})
            if lage["ueberbucht"]:
                kennzahlen.append({"wert": "!", "text": "ueberbucht"})
        except ValueError:
            pass
        return {"titel": self.name, "lage": self.kurzstand(), "kennzahlen": kennzahlen}
