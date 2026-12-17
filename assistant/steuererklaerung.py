"""Steuererklaerung vorbereiten (Deutschland, Einkommensteuer, Stand 2026) - OHNE GEWAEHR, keine Steuerberatung.

Was es tut:
- Belege einlesen: ein Ordner (PDF, TXT, Bilder), ein einzelner Belegtext oder die Belegliste des
  Themen-Modus "Belegordnung". Gelesen wird mit den vorhandenen Lesern (rechnung_lesen, pdf_text). Bilder
  und Scan-PDFs nur, wenn der Aufrufer eine Texterkennung mitgibt (scanner_drucker.texterkennung) oder eine
  gleichnamige .txt daneben liegt (die legt das Scannen selbst an).
- Jeden Beleg einer Kategorie zuordnen (Stichworte). Unsicheres wird MARKIERT statt geraten - mit Grund.
- Eigene Angaben (Arbeitstage, Entfernung, Homeoffice-Tage ...) je Steuerjahr merken.
- Aufstellung je Anlage mit Summen + Beleg-Liste (Markdown und CSV) und eine ELSTER-Checkliste (welche
  Anlage, welche Angaben - bewusst OHNE Zeilennummern, die aendern sich jedes Jahr).

Was es NIE tut: die Erklaerung abgeben, etwas ins Netz schicken. Alle Pauschalen stehen unten als
Konstanten mit Jahr und dem Hinweis "vor Abgabe pruefen". Reine Logik + Dateien im Datenordner - leicht testbar.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import os
import re
from datetime import date
from pathlib import Path

from . import rechnung_lesen as R

PRUEFEN = "vor Abgabe pr\u00fcfen"
OHNE_GEWAEHR = ("Ohne Gew\u00e4hr, keine Steuerberatung: Nova bereitet nur vor und gibt nichts ab. Zahlen und "
                "Pauschalen " + PRUEFEN + " - abgeben tust du selbst (ELSTER).")

# ---------------------------------------------------------------------------------------------- Pauschalen
# Werte je Steuerjahr (Stand Dezember 2026, ohne Gewaehr - vor Abgabe pruefen).
#  - 2026: Entfernungspauschale 0,38 EUR ab dem ersten Kilometer und Gewerkschaftsbeitraege zusaetzlich zum
#    Arbeitnehmer-Pauschbetrag (Steueraenderungsgesetz 2025).
#  - ab 2025: Kinderbetreuung 80 Prozent, hoechstens 4.800 EUR je Kind (vorher 2/3, hoechstens 4.000 EUR).
#  - ab 2023: Homeoffice 6 EUR/Tag fuer hoechstens 210 Tage, Arbeitnehmer-Pauschbetrag 1.230 EUR.
_BASIS = {
    "arbeitnehmer_pauschbetrag": 1230.0,
    "entfernung_satz_bis_20": 0.30,
    "entfernung_satz_ab_21": 0.38,
    "entfernung_max_ohne_auto": 4500.0,
    "homeoffice_tag": 6.0,
    "homeoffice_max_tage": 210,
    "arbeitszimmer_jahrespauschale": 1260.0,
    "kontofuehrung": 16.0,
    "gwg_brutto": 952.0,                      # 800 EUR netto: bis dahin sofort absetzbar
    "telefon_pauschal_monat": 20.0,           # 20 Prozent der Rechnung, hoechstens 20 EUR im Monat
    "kinderbetreuung_anteil": 2.0 / 3.0,
    "kinderbetreuung_max_je_kind": 4000.0,
    "schulgeld_anteil": 0.30,
    "schulgeld_max_je_kind": 5000.0,
    "erstausbildung_max": 6000.0,
    "spende_vereinfacht": 300.0,              # bis dahin reicht der Kontoauszug
    "parteispende_ermaessigung_max": 825.0,   # zusammen veranlagt: 1.650 EUR
    "sonstige_vorsorge_max_arbeitnehmer": 1900.0,
    "hn_satz": 0.20,
    "hn_minijob_max": 510.0,
    "hn_dienstleistung_max": 4000.0,
    "hn_handwerker_max": 1200.0,
    "gewerkschaft_zusaetzlich": False,
}
PAUSCHALEN: dict[int, dict] = {
    2023: {**_BASIS, "abgabefrist": "02.09.2024"},
    2024: {**_BASIS, "abgabefrist": "31.07.2025"},
    2025: {**_BASIS, "kinderbetreuung_anteil": 0.80, "kinderbetreuung_max_je_kind": 4800.0,
           "abgabefrist": "31.07.2026"},
    2026: {**_BASIS, "kinderbetreuung_anteil": 0.80, "kinderbetreuung_max_je_kind": 4800.0,
           "entfernung_satz_bis_20": 0.38, "entfernung_satz_ab_21": 0.38, "gewerkschaft_zusaetzlich": True,
           "abgabefrist": "31.07.2027"},
}

# Zumutbare Belastung (Paragraf 33 Abs. 3 EStG), stufenweise: Grenzen und Prozentsaetze je Stufe.
ZUMUTBAR_GRENZEN = (15340.0, 51130.0)
ZUMUTBAR_SAETZE = {
    "ledig": (5.0, 6.0, 7.0),
    "verheiratet": (4.0, 5.0, 6.0),
    "kinder_1_2": (2.0, 3.0, 4.0),
    "kinder_3": (1.0, 1.0, 2.0),
}

MAX_DATEIEN = 500
MAX_DATEI_BYTES = 40 * 1024 * 1024
MAX_TEXT = 200_000
MAX_EINTRAEGE = 20_000        # so viele Ordner-Eintraege schauen wir hoechstens an (Schutz vor "C:\")
BILD_ENDUNGEN = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff", ".webp")
TEXT_ENDUNGEN = (".txt",)
# Eigene Ausgaben nie als Beleg einlesen (falls der Ordner der Arbeitsordner ist).
EIGENE_AUSGABEN = re.compile(r"^(aufstellung|belege|elster_checkliste)_\d{4}\.", re.IGNORECASE)


class SteuerFehler(ValueError):
    pass


def pauschalen(jahr: int) -> tuple[dict, str]:
    """Die Werte fuer ein Steuerjahr + Hinweis, falls fuer das Jahr keine eigenen hinterlegt sind."""
    if jahr in PAUSCHALEN:
        return PAUSCHALEN[jahr], ""
    naechstes = min(PAUSCHALEN, key=lambda j: abs(j - jahr))
    return PAUSCHALEN[naechstes], (f"F\u00fcr {jahr} sind keine eigenen Werte hinterlegt - ich rechne mit denen "
                                   f"von {naechstes} ({PRUEFEN}).")


def _heute() -> date:
    return date.today()


def standard_jahr(heute: date | None = None) -> int:
    """Bis Ende Juli bereitet man meist das Vorjahr vor (Abgabefrist), danach sammelt man fuers laufende Jahr."""
    h = heute or _heute()
    return h.year - 1 if h.month <= 7 else h.year


# ---------------------------------------------------------------------------------------------- Kategorien
# stark = 2 Punkte, schwach = 1 Punkt, unsicher = 2 Punkte + Markierung mit Grund. Stichworte sind klein und
# ohne Umlaute (ae/oe/ue/ss). Ab 6 Zeichen zaehlt das Wort auch mitten in Zusammensetzungen
# ("Privathaftpflicht"), kuerzere nur am Wortanfang; "$" am Ende = nur als ganzes Wort.
KATEGORIEN: dict[str, dict] = {
    "wk_arbeitsmittel": {
        "titel": "Arbeitsmittel", "anlage": "Anlage N", "gruppe": "Werbungskosten",
        "stark": ("laptop", "notebook", "computer", "monitor", "bildschirm", "tastatur", "maus$", "drucker",
                  "toner", "druckerpatrone", "patrone", "schreibtisch", "buerostuhl", "bueromaterial",
                  "buerobedarf", "fachbuch", "fachliteratur", "fachzeitschrift", "software", "lizenz", "headset",
                  "webcam", "aktentasche", "arbeitskleidung", "berufskleidung", "schutzkleidung",
                  "sicherheitsschuh", "arbeitsschuh", "dockingstation", "festplatte", "ssd$", "scanner"),
        "schwach": ("mediamarkt", "media markt", "saturn", "cyberport", "notebooksbilliger", "alternate",
                    "mindfactory", "conrad", "staples", "mcpaper", "thalia", "usb$"),
        "unsicher": {"werkzeug": "Werkzeug: nur absetzbar, wenn du es beruflich nutzt.",
                     "smartphone": "Handy: nur der berufliche Anteil z\u00e4hlt (beruflich_prozent setzen).",
                     "handy": "Handy: nur der berufliche Anteil z\u00e4hlt (beruflich_prozent setzen).",
                     "iphone": "Handy: nur der berufliche Anteil z\u00e4hlt (beruflich_prozent setzen).",
                     "tablet": "Tablet: nur der berufliche Anteil z\u00e4hlt (beruflich_prozent setzen).",
                     "ipad": "Tablet: nur der berufliche Anteil z\u00e4hlt (beruflich_prozent setzen)."},
        "hinweis": ("Bis 952 \u20ac brutto (800 \u20ac netto) sofort absetzbar, teurer: \u00fcber die "
                    "Nutzungsdauer verteilen (Computer/Software: 1 Jahr). Privat mitgenutzt: nur der berufliche "
                    "Anteil."),
    },
    "wk_fahrtkosten": {
        "titel": "Fahrtkosten", "anlage": "Anlage N", "gruppe": "Werbungskosten",
        "stark": ("deutsche bahn", "db fernverkehr", "db regio", "bahncard", "fahrkarte", "fahrschein",
                  "deutschlandticket", "deutschland-ticket", "monatskarte", "jahreskarte", "jobticket",
                  "zeitkarte", "oepnv", "verkehrsverbund", "nahverkehr", "flixbus", "flixtrain", "dienstreise",
                  "reisekosten", "bvg$", "mvv$", "hvv$", "rmv$", "vrr$", "vbb$", "kvb$"),
        "schwach": ("ticket", "bahn"),
        "unsicher": {"tankstelle": "Tanken f\u00fcr den Arbeitsweg ist mit der Entfernungspauschale abgegolten "
                                   "- nur bei Dienstreisen extra.",
                     "aral$": "Tanken f\u00fcr den Arbeitsweg ist mit der Entfernungspauschale abgegolten.",
                     "shell$": "Tanken f\u00fcr den Arbeitsweg ist mit der Entfernungspauschale abgegolten.",
                     "esso$": "Tanken f\u00fcr den Arbeitsweg ist mit der Entfernungspauschale abgegolten.",
                     "totalenergies": "Tanken f\u00fcr den Arbeitsweg ist mit der Entfernungspauschale "
                                      "abgegolten.",
                     "super e10": "Tanken f\u00fcr den Arbeitsweg ist mit der Entfernungspauschale abgegolten.",
                     "super e5": "Tanken f\u00fcr den Arbeitsweg ist mit der Entfernungspauschale abgegolten.",
                     "diesel$": "Tanken f\u00fcr den Arbeitsweg ist mit der Entfernungspauschale abgegolten.",
                     "hotel": "Hotel: nur bei einer Dienstreise absetzbar.",
                     "uebernachtung": "\u00dcbernachtung: nur bei einer Dienstreise absetzbar.",
                     "taxi$": "Taxi: Arbeitsweg l\u00e4uft \u00fcber die Pauschale, Dienstreise extra.",
                     "parkhaus": "Parken: nur bei Dienstreisen absetzbar.",
                     "parkgebuehr": "Parken: nur bei Dienstreisen absetzbar."},
        "hinweis": ("Arbeitsweg: es z\u00e4hlt die Entfernungspauschale ODER - wenn h\u00f6her - die echten "
                    "Bus-/Bahn-Kosten. Dienstreisen (Fahrt, Hotel) kommen extra dazu."),
    },
    "wk_fortbildung": {
        "titel": "Fortbildung", "anlage": "Anlage N", "gruppe": "Werbungskosten",
        "stark": ("fortbildung", "weiterbildung", "seminar", "lehrgang", "schulung", "webinar", "workshop",
                  "zertifikat", "zertifizierung", "pruefungsgebuehr", "kursgebuehr", "teilnahmegebuehr",
                  "kongress", "tagung", "konferenz", "meisterkurs", "meisterschule", "fernkurs", "ihk$",
                  "volkshochschule", "vhs$", "udemy", "coursera", "kursbeitrag", "kursanmeldung"),
        "schwach": ("akademie",),
        "unsicher": {"studiengebuehr": "Studium: Erststudium = Sonderausgaben (h\u00f6chstens 6.000 \u20ac), "
                                       "Zweit-/Masterstudium = Werbungskosten.",
                     "semesterbeitrag": "Studium: Erststudium = Sonderausgaben (h\u00f6chstens 6.000 \u20ac), "
                                        "Zweit-/Masterstudium = Werbungskosten.",
                     "fernstudium": "Studium: Erststudium = Sonderausgaben, Zweitstudium = Werbungskosten.",
                     "sprachkurs": "Sprachkurs: nur absetzbar, wenn er beruflich n\u00f6tig ist."},
        "hinweis": "Beruflich veranlasste Fortbildung ist voll absetzbar - auch Fahrt und \u00dcbernachtung dazu.",
    },
    "wk_kontofuehrung": {
        "titel": "Kontof\u00fchrung", "anlage": "Anlage N", "gruppe": "Werbungskosten",
        "stark": ("kontofuehrung", "kontogebuehr", "kontoentgelt", "kontomodell"),
        "schwach": (), "unsicher": {},
        "hinweis": "Ohne Nachweis setzt das Finanzamt pauschal 16 \u20ac im Jahr an - die Belege brauchst du "
                   "daf\u00fcr nicht.",
    },
    "wk_sonstige": {
        "titel": "Weitere Werbungskosten", "anlage": "Anlage N", "gruppe": "Werbungskosten",
        "stark": ("bewerbung", "bewerbungsfoto", "bewerbungsmappe", "gewerkschaft", "verdi$", "ver.di", "ig metall",
                  "ig bce", "berufsverband", "berufshaftpflicht", "fachverband", "gew$", "komba$", "dbb$"),
        "schwach": (),
        "unsicher": {"telefon": "Telefon/Internet: ohne Einzelnachweis 20 Prozent der Rechnung, h\u00f6chstens "
                                "20 \u20ac im Monat (beruflich_prozent setzen).",
                     "internet": "Telefon/Internet: ohne Einzelnachweis 20 Prozent der Rechnung, h\u00f6chstens "
                                 "20 \u20ac im Monat (beruflich_prozent setzen).",
                     "mobilfunk": "Telefon/Internet: nur der berufliche Anteil (beruflich_prozent setzen).",
                     "telekom": "Telefon/Internet: nur der berufliche Anteil (beruflich_prozent setzen).",
                     "vodafone": "Telefon/Internet: nur der berufliche Anteil (beruflich_prozent setzen).",
                     "o2$": "Telefon/Internet: nur der berufliche Anteil (beruflich_prozent setzen).",
                     "arbeitszimmer": "Arbeitszimmer: nur wenn es der Mittelpunkt deiner ganzen Arbeit ist "
                                      "(Jahrespauschale 1.260 \u20ac) - sonst Homeoffice-Pauschale."},
        "hinweis": "Bewerbungen, Gewerkschafts-/Berufsverbandsbeitr\u00e4ge, beruflicher Anteil an Telefon/"
                   "Internet.",
    },
    "sa_kinderbetreuung": {
        "titel": "Kinderbetreuung", "anlage": "Anlage Kind", "gruppe": "Sonderausgaben",
        "stark": ("kita$", "kindertagesstaette", "kindergarten", "kinderkrippe", "krippe$", "tagesmutter",
                  "tagesvater", "kindertagespflege", "hort$", "hortgebuehr", "hortbeitrag", "ganztagsbetreuung",
                  "nachmittagsbetreuung",
                  "betreuungsgebuehr", "elternbeitrag", "ogs$"),
        "schwach": (),
        "unsicher": {"babysitter": "Babysitter: nur mit Rechnung und \u00dcberweisung, nicht bar.",
                     "au-pair": "Au-pair: nur der Betreuungsanteil z\u00e4hlt."},
        "hinweis": "Kinder unter 14: 80 Prozent der Kosten, h\u00f6chstens 4.800 \u20ac je Kind (ab 2025). Essen "
                   "z\u00e4hlt nicht mit, Zahlung per \u00dcberweisung.",
    },
    "sa_schulgeld": {
        "titel": "Schulgeld", "anlage": "Anlage Kind", "gruppe": "Sonderausgaben",
        "stark": ("schulgeld", "privatschule", "waldorfschule", "montessori"),
        "schwach": (), "unsicher": {},
        "hinweis": "30 Prozent des Schulgelds, h\u00f6chstens 5.000 \u20ac je Kind (ohne Essen/Unterkunft).",
    },
    "sa_kirchensteuer": {
        "titel": "Kirchensteuer", "anlage": "Anlage Sonderausgaben", "gruppe": "Sonderausgaben",
        "stark": ("kirchensteuer", "kirchgeld"),
        "schwach": (), "unsicher": {},
        "hinweis": "Nur selbst gezahlte Kirchensteuer (die vom Lohn kommt \u00fcber die Lohnsteuerbescheinigung).",
    },
    "sa_ausbildung": {
        "titel": "Erstausbildung / Erststudium", "anlage": "Anlage Sonderausgaben", "gruppe": "Sonderausgaben",
        "stark": ("erstausbildung", "erststudium"),
        "schwach": (), "unsicher": {},
        "hinweis": "Erstausbildung/Erststudium: Sonderausgaben bis h\u00f6chstens 6.000 \u20ac im Jahr.",
    },
    "spenden": {
        "titel": "Spenden", "anlage": "Anlage Sonderausgaben", "gruppe": "Sonderausgaben",
        "stark": ("spende", "spendenquittung", "spendenbescheinigung", "zuwendungsbestaetigung",
                  "zuwendung", "gemeinnuetzig", "unicef", "caritas", "diakonie", "rotes kreuz", "drk$",
                  "misereor", "brot fuer die welt", "aerzte ohne grenzen", "greenpeace", "wwf$", "sos-kinderdorf",
                  "malteser", "johanniter", "nabu$", "welthungerhilfe", "amnesty"),
        "schwach": (),
        "unsicher": {"mitgliedsbeitrag": "Mitgliedsbeitrag: bei Sport-/Freizeitvereinen NICHT absetzbar, bei "
                                         "anderen gemeinn\u00fctzigen Vereinen schon."},
        "hinweis": "Bis 300 \u20ac je Spende reicht der Kontoauszug, dar\u00fcber die Zuwendungsbest\u00e4tigung. "
                   "Parteispenden laufen gesondert (Steuererm\u00e4\u00dfigung).",
    },
    "vers_vorsorge": {
        "titel": "Versicherungen", "anlage": "Anlage Vorsorgeaufwand", "gruppe": "Vorsorgeaufwand",
        "stark": ("haftpflicht", "unfallversicherung", "berufsunfaehigkeit", "bu-versicherung", "risikoleben",
                  "krankenzusatz", "zahnzusatz", "pflegezusatz", "krankenversicherung", "pflegeversicherung",
                  "arbeitslosenversicherung", "sterbegeld"),
        "schwach": ("versicherung", "beitragsrechnung", "versicherungsschein"),
        "unsicher": {"kfz-versicherung": "Kfz-Versicherung: nur der Haftpflicht-Anteil z\u00e4hlt, Kasko nicht.",
                     "autoversicherung": "Kfz-Versicherung: nur der Haftpflicht-Anteil z\u00e4hlt, Kasko nicht."},
        "hinweis": "Kranken-/Pflegeversicherung (Basis) kommt meist automatisch. Weitere Versicherungen "
                   "(Haftpflicht, Unfall, BU ...) wirken nur bis zum H\u00f6chstbetrag (Arbeitnehmer 1.900 \u20ac), "
                   "der oft schon durch die Krankenversicherung voll ist.",
    },
    "vers_altersvorsorge": {
        "titel": "Altersvorsorge", "anlage": "Anlage Vorsorgeaufwand", "gruppe": "Vorsorgeaufwand",
        "stark": ("ruerup", "basisrente", "riester"),
        "schwach": (),
        "unsicher": {"rentenversicherung": "Rentenversicherung: freiwillige Beitr\u00e4ge z\u00e4hlen, private "
                                           "Renten-/Kapitalversicherungen meist nicht."},
        "hinweis": "R\u00fcrup/Basisrente: Anlage Vorsorgeaufwand. Riester: Anlage AV (mit Anbieter-"
                   "Bescheinigung).",
    },
    "agb_krankheit": {
        "titel": "Krankheitskosten", "anlage": "Anlage Au\u00dfergew\u00f6hnliche Belastungen",
        "gruppe": "Au\u00dfergew\u00f6hnliche Belastungen",
        "stark": ("rezept", "zuzahlung", "arzt$", "aerztin", "arztpraxis", "zahnarzt", "kieferorthopaed",
                  "zahnersatz", "kontaktlinse", "hoergeraet", "hoerakustik", "physiotherapie",
                  "krankengymnastik", "ergotherapie", "logopaedie", "krankenhaus", "klinik", "psychotherapie",
                  "eigenanteil", "sanitaetshaus", "orthopaed"),
        "schwach": (),
        "unsicher": {"apotheke": "Apotheke: absetzbar nur mit \u00e4rztlicher Verordnung (Rezept/Zuzahlung).",
                     "brille": "Brille: nur mit Verordnung (Augenarzt oder Sehtest beim Optiker).",
                     "optiker": "Brille: nur mit Verordnung (Augenarzt oder Sehtest beim Optiker).",
                     "fielmann": "Brille: nur mit Verordnung (Augenarzt oder Sehtest beim Optiker).",
                     "heilpraktiker": "Heilpraktiker: nur mit \u00e4rztlicher Verordnung.",
                     "massage": "Massage: nur mit \u00e4rztlicher Verordnung.",
                     "kur$": "Kur: nur mit vorheriger amts\u00e4rztlicher Bescheinigung."},
        "hinweis": "Krankheitskosten wirken erst \u00fcber der zumutbaren Belastung (h\u00e4ngt von Einkommen, "
                   "Familienstand und Kindern ab).",
    },
    "agb_sonstige": {
        "titel": "Weitere au\u00dfergew\u00f6hnliche Belastungen",
        "anlage": "Anlage Au\u00dfergew\u00f6hnliche Belastungen", "gruppe": "Au\u00dfergew\u00f6hnliche Belastungen",
        "stark": ("treppenlift", "rollstuhl", "behindertengerecht", "barrierefrei"),
        "schwach": (),
        "unsicher": {"bestattung": "Beerdigung: nur soweit der Nachlass sie nicht deckt.",
                     "beerdigung": "Beerdigung: nur soweit der Nachlass sie nicht deckt.",
                     "bestatter": "Beerdigung: nur soweit der Nachlass sie nicht deckt.",
                     "pflegeheim": "Pflegeheim: Pflegekosten ja, Unterkunft/Verpflegung abz\u00fcglich "
                                   "Haushaltsersparnis.",
                     "heimkosten": "Heimkosten: Pflegekosten ja, Unterkunft/Verpflegung abz\u00fcglich "
                                   "Haushaltsersparnis."},
        "hinweis": "Wirken erst \u00fcber der zumutbaren Belastung.",
    },
    "hn_dienstleistung": {
        "titel": "Haushaltsnahe Dienstleistungen", "anlage": "Anlage Haushaltsnahe Aufwendungen",
        "gruppe": "Haushaltsnahe Aufwendungen (\u00a735a)",
        "stark": ("haushaltshilfe", "putzhilfe", "reinigungskraft", "gebaeudereinigung", "fensterreinigung",
                  "fensterputz", "treppenhausreinigung", "gartenpflege", "rasenmaehen", "heckenschnitt",
                  "winterdienst", "schneeraeumung", "hausmeister", "pflegedienst", "haeusliche pflege",
                  "hundesitter", "tierbetreuung", "minijob-zentrale", "haushaltsscheck"),
        "schwach": ("reinigung",),
        "unsicher": {"umzug": "Umzug: privat = haushaltsnah (\u00a735a), beruflich = Werbungskosten.",
                     "nebenkostenabrechnung": "Nebenkosten: der \u00a735a-Anteil steht in der Abrechnung/"
                                              "Bescheinigung des Vermieters - lohnanteil setzen.",
                     "betriebskostenabrechnung": "Nebenkosten: der \u00a735a-Anteil steht in der Abrechnung - "
                                                 "lohnanteil setzen.",
                     "hausgeldabrechnung": "Hausgeld: der \u00a735a-Anteil steht in der Abrechnung - lohnanteil "
                                           "setzen."},
        "hinweis": "20 Prozent der Arbeitskosten gehen direkt von der Steuer ab (h\u00f6chstens 4.000 \u20ac). "
                   "Nur Arbeit/Anfahrt, kein Material; Rechnung + \u00dcberweisung (nicht bar).",
    },
    "hn_handwerker": {
        "titel": "Handwerkerleistungen", "anlage": "Anlage Haushaltsnahe Aufwendungen",
        "gruppe": "Haushaltsnahe Aufwendungen (\u00a735a)",
        "stark": ("handwerker", "malerarbeiten", "maler", "lackierer", "elektriker",
                  "elektroinstallation", "sanitaer", "klempner", "installateur", "heizungsbau", "heizungswartung",
                  "dachdecker", "fliesenleger", "tischler", "schreiner", "schornsteinfeger", "kaminkehrer",
                  "rohrreinigung", "schluesseldienst", "glaserei", "zimmerei", "bodenleger", "parkettleger",
                  "rollladen", "pflasterarbeiten", "gartenbau"),
        "schwach": ("wartung", "reparatur", "montage", "meisterbetrieb"),
        "unsicher": {},
        "hinweis": "20 Prozent der Arbeitskosten gehen direkt von der Steuer ab (h\u00f6chstens 1.200 \u20ac). "
                   "Nur Arbeit/Anfahrt/Maschinen inkl. MwSt, kein Material; Rechnung + \u00dcberweisung.",
    },
    "privat": {
        "titel": "Privat / nicht absetzbar", "anlage": "", "gruppe": "Nicht angesetzt",
        "stark": ("hausrat", "vollkasko", "teilkasko", "glasversicherung", "reiseruecktritt",
                  "handyversicherung", "kapitallebensversicherung", "netflix", "spotify", "disney+",
                  "lieferando", "zalando", "fitnessstudio", "mcfit", "kino$", "restaurant"),
        "schwach": (),
        "unsicher": {"rechtsschutz": "Rechtsschutz: nur der Berufs-Rechtsschutz-Anteil sind Werbungskosten.",
                     "tierarzt": "Tierarzt: privat (nicht absetzbar).",
                     "tierklinik": "Tierarzt: privat (nicht absetzbar).",
                     "rewe$": "Supermarkt: meist privat - falls Arbeitsmittel dabei, Kategorie setzen.",
                     "edeka$": "Supermarkt: meist privat - falls Arbeitsmittel dabei, Kategorie setzen.",
                     "aldi$": "Supermarkt: meist privat - falls Arbeitsmittel dabei, Kategorie setzen.",
                     "lidl$": "Supermarkt: meist privat - falls Arbeitsmittel dabei, Kategorie setzen.",
                     "penny$": "Supermarkt: meist privat - falls Arbeitsmittel dabei, Kategorie setzen.",
                     "kaufland": "Supermarkt: meist privat - falls Arbeitsmittel dabei, Kategorie setzen.",
                     "rossmann": "Drogerie: meist privat.",
                     "dm-drogerie": "Drogerie: meist privat.",
                     "lebensmittel": "Lebensmittel: privat."},
        "hinweis": "Private Ausgaben senken die Steuer nicht.",
    },
    "unklar": {
        "titel": "Unklar - bitte zuordnen", "anlage": "", "gruppe": "Nicht angesetzt",
        "stark": (), "schwach": (), "unsicher": {},
        "hinweis": "Nova konnte den Beleg keiner Kategorie sicher zuordnen - mit 'korrigieren' festlegen.",
    },
}

# Unterarten, die anders gerechnet werden.
_UNTERARTEN = {
    "wk_fahrtkosten": (
        ("tank", ("tankstelle", "aral$", "shell$", "esso$", "totalenergies", "super e10", "super e5", "diesel$",
                  "benzin", "liter$")),
        ("reise", ("dienstreise", "reisekosten", "hotel", "uebernachtung", "taxi$", "parkhaus", "parkgebuehr")),
    ),
    "wk_sonstige": (("gewerkschaft", ("gewerkschaft", "verdi$", "ver.di", "ig metall", "ig bce", "gew$", "komba$",
                                      "dbb$", "dgb$")),),
    "spenden": (("partei", ("partei", "cdu$", "csu$", "spd$", "fdp$", "gruene$", "buendnis 90", "die linke",
                            "afd$", "bsw$", "freie waehler")),),
    "hn_dienstleistung": (("minijob", ("minijob-zentrale", "haushaltsscheck")),),
    "vers_altersvorsorge": (("riester", ("riester",)),),
}

_BAR = re.compile(r"(?<![a-z])bar(?![a-z])|barzahlung|rueckgeld|wechselgeld|(?<![a-z])gegeben(?![a-z])")
# Fusszeilen-Pflichtangaben, die sonst eine falsche Kategorie anziehen ("Betriebshaftpflicht: XY Versicherung").
_RAUSCHEN = re.compile(r"betriebshaftpflicht\w*|berufshaftpflichtversicherung(?: des| der)?\s*:?|"
                       r"versicherer\s*:|versichert bei")


def _norm(text: str) -> str:
    t = (text or "").lower()
    for a, b in (("\u00e4", "ae"), ("\u00f6", "oe"), ("\u00fc", "ue"), ("\u00df", "ss")):
        t = t.replace(a, b)
    return t


def _muster(stichwort: str) -> re.Pattern:
    voll = stichwort.endswith("$")
    kern = re.escape(stichwort.rstrip("$"))
    if voll:
        return re.compile(r"(?<![a-z0-9])" + kern + r"(?![a-z0-9])")
    if len(stichwort) >= 6:
        return re.compile(kern)
    return re.compile(r"(?<![a-z0-9])" + kern)


_MUSTER_CACHE: dict[str, re.Pattern] = {}


def _trifft(text_norm: str, stichwort: str) -> bool:
    m = _MUSTER_CACHE.get(stichwort)
    if m is None:
        m = _MUSTER_CACHE[stichwort] = _muster(stichwort)
    return bool(m.search(text_norm))


def kategorisieren(text: str, beschreibung: str = "") -> dict:
    """Ordnet einen Belegtext einer Kategorie zu. Unsicheres wird markiert (unsicher + gruende), nie geraten.

    Rueckgabe: {kategorie, unterart, unsicher, gruende, stichworte, punkte}."""
    t = _RAUSCHEN.sub(" ", _norm((beschreibung or "") + "\n" + (text or "")))
    punkte: dict[str, int] = {}
    treffer: dict[str, list[str]] = {}
    gruende_je: dict[str, list[str]] = {}
    for schl, k in KATEGORIEN.items():
        p = 0
        for w in k.get("stark", ()):
            if _trifft(t, w):
                p += 2
                treffer.setdefault(schl, []).append(w.rstrip("$"))
        for w in k.get("schwach", ()):
            if _trifft(t, w):
                p += 1
                treffer.setdefault(schl, []).append(w.rstrip("$"))
        for w, grund in (k.get("unsicher") or {}).items():
            if _trifft(t, w):
                p += 2
                treffer.setdefault(schl, []).append(w.rstrip("$"))
                if grund not in gruende_je.setdefault(schl, []):
                    gruende_je[schl].append(grund)
        if p:
            punkte[schl] = p
    if not punkte:
        return {"kategorie": "unklar", "unterart": "", "unsicher": True, "punkte": 0, "stichworte": [],
                "gruende": ["Kein bekanntes Stichwort gefunden - bitte Kategorie festlegen."]}
    reihenfolge = list(KATEGORIEN)
    rang = sorted(punkte.items(), key=lambda kv: (-kv[1], reihenfolge.index(kv[0])))
    beste, p_beste = rang[0]
    gruende = list(gruende_je.get(beste, []))
    if len(rang) > 1 and rang[1][1] == p_beste:
        zweite = rang[1][0]
        gruende.append(f"Passt zu \u201e{KATEGORIEN[beste]['titel']}\u201c oder \u201e"
                       f"{KATEGORIEN[zweite]['titel']}\u201c - bitte pr\u00fcfen.")
    elif p_beste < 2:
        gruende.append("Nur ein schwacher Hinweis (z.B. der H\u00e4ndler) - bitte pr\u00fcfen.")
    unterart = ""
    for name, woerter in _UNTERARTEN.get(beste, ()):
        if any(_trifft(t, w) for w in woerter):
            unterart = name
            break
    if beste == "wk_fahrtkosten" and not unterart:
        unterart = "oepnv"
    return {"kategorie": beste, "unterart": unterart, "unsicher": bool(gruende), "gruende": gruende,
            "stichworte": treffer.get(beste, [])[:8], "punkte": p_beste}


# ---------------------------------------------------------------------------------------------- Felder lesen
def _datum_iso(roh: str) -> str:
    teile = R._datum_teile(roh or "")
    if not teile:
        return ""
    return f"{teile[0]:04d}-{teile[1]:02d}-{teile[2]:02d}"


def _datum_finden(text: str, gelesen: dict) -> str:
    """Belegdatum: zuerst das beschriftete Rechnungsdatum, sonst das erste plausible Datum im Text."""
    iso = _datum_iso(gelesen.get("rechnungsdatum") or "")
    if iso:
        return iso
    obergrenze = _heute().year + 1
    for m in re.finditer(R._DATUM, text or ""):
        iso = _datum_iso(m.group(0))
        if iso and 2000 <= int(iso[:4]) <= obergrenze:
            return iso
    return ""


# Geldbetraege: wie in rechnung_lesen, aber nie aus einem Datum ("01.03.2026") oder ueber Leerzeichen
# hinweg ("2026 120,00" ist nicht 26.120,00) zusammengesetzt.
_GELD = r"(\d{1,3}(?:\.\d{3})+,\d{2}|\d{1,3}(?:,\d{3})+\.\d{2}|\d+,\d{2}|\d+\.\d{2})"
_ZAHL = re.compile(r"(?<![\d.,])" + _GELD + r"(?![.,]?\d)")
_MIT_WAEHRUNG = re.compile(r"(?:(" + R._CUR + r")\s*(?<![\d.,])" + _GELD + r"(?![.,]?\d))|"
                           r"(?:(?<![\d.,])" + _GELD + r"(?![.,]?\d)\s*(" + R._CUR + r"))", re.IGNORECASE)
_SUMMENWORT = re.compile(R._TOTAL, re.IGNORECASE)
_SUMME_OHNE_WAEHRUNG = re.compile(
    r"(?:summe|gesamt|total|zu zahlen|zahlbetrag|endbetrag|rechnungsbetrag|(?<![a-z])betrag)[^\d\n]{0,20}"
    r"(?<![\d.,])" + _GELD + r"(?![.,]?\d)", re.IGNORECASE)


def _beschriftet(text: str, start: int) -> bool:
    """Steht ein Summen-Wort vor dem Betrag in derselben Zeile - oder allein in der Zeile davor ("Gesamt:" /
    "320,00 EUR")? Nur die eigene Zeile, damit "Gegeben 50,00" unter "Summe 23,45" nicht als Summe zaehlt."""
    zeilenanfang = text.rfind("\n", 0, start) + 1
    if _SUMMENWORT.search(text[zeilenanfang:start]):
        return True
    if text[zeilenanfang:start].strip():
        return False
    davor_anfang = text.rfind("\n", 0, max(0, zeilenanfang - 1)) + 1
    davor = text[davor_anfang:max(0, zeilenanfang - 1)]
    return bool(_SUMMENWORT.search(davor)) and not _ZAHL.search(davor)


def _betrag_finden(text: str) -> tuple[float | None, str, str]:
    """(betrag, waehrung, herkunft). Bevorzugt Betraege hinter Summen-Woertern, sonst den groessten mit
    Waehrung; Kassenbons schreiben die Summe oft ohne Waehrung ("SUMME 12,34")."""
    text = text or ""
    alle, beschriftet = [], []
    for m in _MIT_WAEHRUNG.finditer(text):
        cur, zahl = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
        wert = R._zahl(zahl)
        if wert is None:
            continue
        eintrag = (wert, R._waehrung(cur))
        alle.append(eintrag)
        if _beschriftet(text, m.start()):
            beschriftet.append(eintrag)
    kandidaten = beschriftet or alle
    if kandidaten:
        wert, cur = max(kandidaten, key=lambda e: e[0])
        return wert, cur or "EUR", "rechnung"
    werte = [R._zahl(m.group(1)) for m in _SUMME_OHNE_WAEHRUNG.finditer(text)]
    werte = [w for w in werte if w is not None]
    if werte:
        return max(werte), "EUR", "summenzeile"
    return None, "", ""


_LOHN_KLAR = re.compile(r"lohnanteil|lohnkosten|arbeitskosten|35a|arbeitsleistung|lohn- und fahrtkosten")
_LOHN_TEIL = re.compile(r"arbeitslohn|(?<![a-z])lohn(?![a-z])|arbeitszeit|monteur|montage|anfahrt|fahrtkosten|"
                        r"maschinenkosten|stundenlohn|(?<![a-z])std\.|stunden")


def lohnanteil_finden(text: str) -> tuple[float | None, bool]:
    """Den Arbeitskosten-Anteil einer Handwerker-/Dienstleister-Rechnung suchen: (betrag, sicher).

    Steht ausdruecklich "Lohnanteil/Arbeitskosten/35a" da, gilt diese Zeile (sicher). Sonst werden einzelne
    Lohn-/Anfahrt-Zeilen addiert (unsicher - bitte pruefen). Je Zeile zaehlt die letzte Zahl (der Zeilenbetrag)."""
    klar: list[float] = []
    teile: list[float] = []
    for zeile in (text or "").splitlines():
        n = _norm(zeile)
        zahlen = [R._zahl(z) for z in _ZAHL.findall(zeile)]
        zahlen = [z for z in zahlen if z is not None]
        if not zahlen:
            continue
        if _LOHN_KLAR.search(n):
            klar.append(zahlen[-1])
        elif _LOHN_TEIL.search(n):
            teile.append(zahlen[-1])
    if klar:
        return round(max(klar), 2), True
    if teile:
        return round(math.fsum(teile), 2), False
    return None, False


def _beschreibung_aus(text: str, ersatz: str = "") -> str:
    for zeile in (text or "").splitlines():
        z = " ".join(zeile.split())
        if sum(ch.isalpha() for ch in z) >= 3:
            return z[:60]
    return (ersatz or "Beleg")[:60]


def beleg_aus_text(text: str, *, beschreibung: str = "", datei: str = "", quelle: str = "text",
                   betrag: float | None = None, datum: str = "") -> dict:
    """Einen Beleg aus seinem Text bauen (noch nicht gespeichert): Felder lesen + Kategorie + Markierungen."""
    text = (text or "")[:MAX_TEXT]
    gelesen = R.lesen(text) if text.strip() else {}
    b, waehrung, herkunft = (float(betrag), "EUR", "angabe") if betrag is not None else _betrag_finden(text)
    datum_iso = _datum_iso(datum) if datum else _datum_finden(text, gelesen)
    besch = (beschreibung or "").strip()[:60] or _beschreibung_aus(text, Path(datei).stem if datei else "")
    kat = kategorisieren(text, besch)
    gruende = list(kat["gruende"])
    if not text.strip() and quelle != "belegliste":
        gruende.append("Kein Text lesbar (Scan/Foto?) - Text erkennen oder Angaben mit 'korrigieren' setzen.")
    if b is None:
        gruende.append("Betrag nicht gefunden - bitte mit 'korrigieren' eintragen.")
    elif waehrung and waehrung != "EUR":
        gruende.append(f"Betrag in {waehrung} - bitte in Euro umrechnen und eintragen.")
    if herkunft == "summenzeile":
        gruende.append("Betrag aus der Summenzeile (ohne W\u00e4hrung) gelesen - kurz pr\u00fcfen.")
    if not datum_iso:
        gruende.append("Datum nicht gefunden - geh\u00f6rt der Beleg ins Steuerjahr?")
    lohn = None
    if kat["kategorie"] in ("hn_dienstleistung", "hn_handwerker") and kat["unterart"] != "minijob":
        lohn, sicher = lohnanteil_finden(text)
        if lohn is None:
            gruende.append("Lohnanteil (Arbeitskosten) nicht gefunden - nur er z\u00e4hlt; bitte mit "
                           "'korrigieren' eintragen.")
        elif not sicher:
            gruende.append("Lohnanteil aus einzelnen Lohn-/Anfahrtzeilen zusammengez\u00e4hlt - bitte pr\u00fcfen "
                           "(inkl. MwSt).")
        if _BAR.search(_norm(text)):
            gruende.append("Sieht nach Barzahlung aus - f\u00fcr \u00a735a z\u00e4hlt nur \u00dcberweisung/Karte.")
    if kat["kategorie"] == "wk_arbeitsmittel" and b is not None:
        grenze = PAUSCHALEN[max(PAUSCHALEN)]["gwg_brutto"]
        computer = any(_trifft(_norm(text + " " + besch), w) for w in
                       ("laptop", "notebook", "computer", "monitor", "software", "drucker", "tastatur"))
        if b > grenze and not computer:
            gruende.append("\u00dcber 952 \u20ac brutto: \u00fcber die Nutzungsdauer verteilen (AfA) - nicht "
                           "alles in einem Jahr.")
    return {
        "datum": datum_iso, "beschreibung": besch, "betrag": None if b is None else round(b, 2),
        "waehrung": waehrung or "EUR", "kategorie": kat["kategorie"], "unterart": kat["unterart"],
        "lohnanteil": lohn, "beruflich_prozent": 100.0, "unsicher": bool(gruende), "gruende": gruende,
        "stichworte": kat["stichworte"], "datei": str(datei or ""), "quelle": quelle, "manuell": False,
        "notiz": "",
    }


# ---------------------------------------------------------------------------------------------- Speicher
def daten_pfad(root) -> Path:
    return Path(root) / "data" / "steuererklaerung" / "daten.json"


def laden(root) -> dict:
    try:
        d = json.loads(daten_pfad(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    if not isinstance(d, dict):
        d = {}
    d.setdefault("belege", [])
    d.setdefault("angaben", {})
    d.setdefault("naechste_id", 1)
    if not isinstance(d["belege"], list):
        d["belege"] = []
    if not isinstance(d["angaben"], dict):
        d["angaben"] = {}
    return d


def sichern(root, daten: dict) -> None:
    pfad = daten_pfad(root)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    tmp = pfad.with_suffix(".tmp")
    tmp.write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, pfad)


def _kennung(beleg: dict, roh: bytes | None = None) -> str:
    if roh is not None:
        return hashlib.sha1(roh).hexdigest()
    schluessel = "|".join(str(beleg.get(k) or "") for k in ("quelle", "beschreibung", "datum", "betrag", "datei"))
    return hashlib.sha1(schluessel.encode("utf-8")).hexdigest()


def _gleicher_inhalt(a: dict, b: dict) -> bool:
    """Gleicher Beleg in anderer Datei (Foto UND Scan)? Gleiches Datum, gleicher Betrag, gleicher Haendler."""
    return (a.get("betrag") is not None and a.get("betrag") == b.get("betrag") and bool(a.get("datum"))
            and a.get("datum") == b.get("datum")
            and _norm(str(a.get("beschreibung") or "")).strip() == _norm(str(b.get("beschreibung") or "")).strip())


def _in_daten(daten: dict, beleg: dict, kennung: str) -> tuple[dict, bool]:
    for b in daten["belege"]:
        if isinstance(b, dict) and b.get("kennung") == kennung:
            return b, False
    neu = dict(beleg)
    # Vielleicht doppelt (z.B. als Foto UND als Scan)? Markieren statt raten - zwei gleiche Fahrkarten am selben
    # Tag kann es auch wirklich geben.
    for b in daten["belege"]:
        if isinstance(b, dict) and _gleicher_inhalt(b, neu):
            neu["gruende"] = list(neu.get("gruende") or []) + [
                f"Vielleicht doppelt: gleiches Datum, gleicher Betrag und H\u00e4ndler wie Beleg #{b.get('id')} - "
                "falls ja, einen mit 'entfernen' l\u00f6schen."]
            neu["unsicher"] = True
            neu["doppelt_von"] = b.get("id")
            break
    neu["id"] = int(daten.get("naechste_id") or 1)
    neu["kennung"] = kennung
    daten["naechste_id"] = neu["id"] + 1
    daten["belege"].append(neu)
    return neu, True


def beleg_hinzufuegen(root, beleg: dict, kennung: str | None = None) -> tuple[dict, bool]:
    """Speichert einen Beleg (gleiche Kennung = schon da, dann nichts doppelt). -> (beleg, neu)."""
    daten = laden(root)
    gespeichert, neu = _in_daten(daten, beleg, kennung or _kennung(beleg))
    if neu:
        sichern(root, daten)
    return gespeichert, neu


def belege(root, jahr: int | None = None) -> list[dict]:
    alle = [b for b in laden(root)["belege"] if isinstance(b, dict)]
    if jahr is None:
        return alle
    return [b for b in alle if not b.get("datum") or str(b.get("datum", ""))[:4] == str(jahr)]


def beleg(root, kennung: int) -> dict | None:
    for b in laden(root)["belege"]:
        if isinstance(b, dict) and b.get("id") == int(kennung):
            return b
    return None


def korrigieren(root, kennung: int, *, kategorie: str | None = None, betrag: float | None = None,
                lohnanteil: float | None = None, beruflich_prozent: float | None = None, datum: str | None = None,
                beschreibung: str | None = None, notiz: str | None = None) -> dict:
    """Ein Mensch legt etwas fest -> der Beleg gilt danach als geprueft (unsicher = False)."""
    daten = laden(root)
    for b in daten["belege"]:
        if not (isinstance(b, dict) and b.get("id") == int(kennung)):
            continue
        if kategorie is not None:
            if kategorie not in KATEGORIEN:
                raise SteuerFehler(f"Unbekannte Kategorie '{kategorie}'. M\u00f6glich: " + ", ".join(KATEGORIEN))
            b["kategorie"] = kategorie
            if kategorie == "wk_fahrtkosten" and not b.get("unterart"):
                b["unterart"] = "oepnv"
            elif kategorie != "wk_fahrtkosten" and b.get("unterart") in ("oepnv", "tank", "reise"):
                b["unterart"] = ""
        if betrag is not None:
            if float(betrag) < 0:
                raise SteuerFehler("Betrag darf nicht negativ sein.")
            b["betrag"] = round(float(betrag), 2)
            b["waehrung"] = "EUR"
        if lohnanteil is not None:
            if float(lohnanteil) < 0:
                raise SteuerFehler("Lohnanteil darf nicht negativ sein.")
            b["lohnanteil"] = round(float(lohnanteil), 2)
        if beruflich_prozent is not None:
            p = float(beruflich_prozent)
            if not 0 <= p <= 100:
                raise SteuerFehler("beruflich_prozent muss zwischen 0 und 100 liegen.")
            b["beruflich_prozent"] = p
        if datum is not None:
            iso = _datum_iso(datum)
            if datum and not iso:
                raise SteuerFehler(f"Datum '{datum}' nicht verstanden (z.B. 14.03.2026).")
            b["datum"] = iso
        if beschreibung is not None:
            b["beschreibung"] = str(beschreibung)[:60]
        if notiz is not None:
            b["notiz"] = str(notiz)[:200]
        b["manuell"] = True
        b["unsicher"] = False
        b["gruende"] = []
        sichern(root, daten)
        return b
    raise SteuerFehler(f"Beleg #{kennung} gibt es nicht ('belege' zeigt alle).")


def entfernen(root, kennung: int) -> bool:
    daten = laden(root)
    rest = [b for b in daten["belege"] if not (isinstance(b, dict) and b.get("id") == int(kennung))]
    if len(rest) == len(daten["belege"]):
        return False
    daten["belege"] = rest
    sichern(root, daten)
    return True


# ---------------------------------------------------------------------------------------------- Angaben
ANGABEN_FELDER = {
    "arbeitstage": int, "entfernung_km": float, "homeoffice_tage": int, "mit_auto": bool,
    "kontofuehrung_pauschale": bool, "kinder": int, "familienstand": str, "gesamtbetrag_einkuenfte": float,
    "arbeitnehmer": bool,
}
_ANGABEN_STANDARD = {"mit_auto": True, "kontofuehrung_pauschale": True, "arbeitnehmer": True,
                     "familienstand": "ledig", "kinder": 0}


def angaben(root, jahr: int) -> dict:
    roh = laden(root)["angaben"].get(str(jahr))
    return {**_ANGABEN_STANDARD, **(roh if isinstance(roh, dict) else {})}


def angaben_setzen(root, jahr: int, **werte) -> dict:
    daten = laden(root)
    aktuell = daten["angaben"].get(str(jahr))
    aktuell = dict(aktuell) if isinstance(aktuell, dict) else {}
    for name, wert in werte.items():
        if wert is None or name not in ANGABEN_FELDER:
            continue
        typ = ANGABEN_FELDER[name]
        try:
            wert = typ(wert)
        except (TypeError, ValueError) as exc:
            raise SteuerFehler(f"{name}: '{wert}' passt nicht.") from exc
        if typ in (int, float) and wert < 0:
            raise SteuerFehler(f"{name} darf nicht negativ sein.")
        if name in ("arbeitstage", "homeoffice_tage") and wert > 366:
            raise SteuerFehler(f"{name}: h\u00f6chstens 366 Tage.")
        if name == "entfernung_km" and wert > 1000:
            raise SteuerFehler("entfernung_km: mehr als 1.000 km einfach? Bitte pr\u00fcfen.")
        if name == "familienstand":
            wert = "verheiratet" if wert.strip().lower().startswith(("verh", "zusammen", "ehe")) else "ledig"
        aktuell[name] = wert
    daten["angaben"][str(jahr)] = aktuell
    sichern(root, daten)
    return {**_ANGABEN_STANDARD, **aktuell}


# ---------------------------------------------------------------------------------------------- Einlesen
def _lesbare_dateien(ordner: Path, max_dateien: int) -> tuple[list[Path], int]:
    """Alle Beleg-Dateien im Ordner (mit Unterordnern). Eine .txt neben gleichnamigem Bild/PDF ist dessen
    erkannter Text (vom Scannen) - sie zaehlt nicht als eigener Beleg."""
    alle: list[Path] = []
    gesehen = 0
    for wurzel, ordnernamen, dateinamen in os.walk(ordner):
        ordnernamen[:] = sorted(d for d in ordnernamen if not d.startswith("."))
        for name in sorted(dateinamen):
            alle.append(Path(wurzel) / name)
        gesehen += len(dateinamen) + len(ordnernamen)
        if gesehen > MAX_EINTRAEGE:
            break
    endungen = BILD_ENDUNGEN + TEXT_ENDUNGEN + (".pdf",)
    stamm_mit_bild = {(p.parent, p.stem.lower()) for p in alle if p.suffix.lower() in BILD_ENDUNGEN + (".pdf",)}
    aus = []
    uebersprungen = 0
    for p in alle:
        endung = p.suffix.lower()
        if endung not in endungen or p.name.startswith(".") or EIGENE_AUSGABEN.match(p.name):
            uebersprungen += 1
            continue
        if endung in TEXT_ENDUNGEN and (p.parent, p.stem.lower()) in stamm_mit_bild:
            continue
        aus.append(p)
    if len(aus) > max_dateien:
        uebersprungen += len(aus) - max_dateien
        aus = aus[:max_dateien]
    return aus, uebersprungen


def _beilage_text(p: Path) -> str:
    for kandidat in (p.with_suffix(".txt"), p.with_suffix(".TXT")):
        try:
            if kandidat.is_file():
                return kandidat.read_text(encoding="utf-8", errors="replace")[:MAX_TEXT]
        except OSError:
            continue
    return ""


def belege_einlesen(root, ordner=None, *, ocr=None, aus_belegliste: bool = False,
                    max_dateien: int = MAX_DATEIEN) -> dict:
    """Belege aus einem Ordner (und/oder der Belegliste der Belegordnung) einlesen und speichern.

    ocr: optional callable(list[Path]) -> dict[str(pfad), text] fuer Bilder und Scan-PDFs ohne Text.
    Rueckgabe: {neu: [belege], schon_da, unlesbar: [namen], uebersprungen, fehler: [texte]}."""
    from . import pdf_text

    bericht = {"neu": [], "schon_da": 0, "unlesbar": [], "uebersprungen": 0, "fehler": []}
    daten = laden(root)            # einmal laden, am Ende einmal speichern (500 Belege < 1 s)
    if ordner is not None:
        ordner = Path(ordner)
        if not ordner.is_dir():
            raise SteuerFehler(f"Den Ordner gibt es nicht: {ordner}")
        dateien, bericht["uebersprungen"] = _lesbare_dateien(ordner, max_dateien)
        texte: dict[Path, str] = {}
        roh_je: dict[Path, bytes] = {}
        fuer_ocr: list[Path] = []
        for p in dateien:
            try:
                if p.stat().st_size > MAX_DATEI_BYTES:
                    bericht["fehler"].append(f"{p.name}: zu gro\u00df (\u00fcber 40 MB)")
                    continue
                roh = p.read_bytes()
            except OSError as exc:
                bericht["fehler"].append(f"{p.name}: {exc}")
                continue
            roh_je[p] = roh
            endung = p.suffix.lower()
            text = ""
            if endung in TEXT_ENDUNGEN:
                text = roh.decode("utf-8", errors="replace")[:MAX_TEXT]
            elif endung == ".pdf":
                try:
                    text = pdf_text.text_aus_pdf(roh)
                except pdf_text.PdfFehler as exc:
                    bericht["fehler"].append(f"{p.name}: {exc}")
                    roh_je.pop(p, None)
                    continue
                text = text or _beilage_text(p)
            else:
                text = _beilage_text(p)
            if not text.strip() and endung not in TEXT_ENDUNGEN:
                fuer_ocr.append(p)
            texte[p] = text
        if fuer_ocr and callable(ocr):
            try:
                erkannt = ocr(fuer_ocr) or {}
            except Exception as exc:  # noqa: BLE001 - Texterkennung kaputt: dann eben als unlesbar markieren
                bericht["fehler"].append(f"Texterkennung ging nicht: {exc}")
                erkannt = {}
            for p in fuer_ocr:
                texte[p] = str(erkannt.get(str(p)) or "")
        for p in dateien:
            if p not in roh_je:
                continue
            text = texte.get(p, "")
            if not text.strip():
                bericht["unlesbar"].append(p.name)
            b = beleg_aus_text(text, datei=str(p), quelle="ordner",
                               beschreibung="" if text.strip() else p.stem)
            gespeichert, neu = _in_daten(daten, b, _kennung(b, roh_je[p]))
            if neu:
                bericht["neu"].append(gespeichert)
            else:
                bericht["schon_da"] += 1
    if aus_belegliste:
        from .modi.belegordnung import Belegordnung

        for e in Belegordnung(root).liste("belege"):
            name = str(e.get("name") or e.get("beschreibung") or "").strip()
            try:
                betrag = float(str(e.get("betrag")).replace(",", ".")) if e.get("betrag") not in (None, "") else None
            except ValueError:
                betrag = None
            b = beleg_aus_text(name, beschreibung=name, quelle="belegliste", betrag=betrag,
                               datum=str(e.get("datum") or ""))
            roh = f"belegliste|{e.get('id')}|{name}|{e.get('datum')}|{e.get('betrag')}".encode("utf-8")
            gespeichert, neu = _in_daten(daten, b, _kennung(b, roh))
            if neu:
                bericht["neu"].append(gespeichert)
            else:
                bericht["schon_da"] += 1
    if bericht["neu"]:
        sichern(root, daten)
    return bericht


# ---------------------------------------------------------------------------------------------- Rechnen
def _r(x: float) -> float:
    return round(x + 1e-9, 2)


def geld(wert) -> str:
    if wert is None:
        return "?"
    ganz, rest = f"{float(wert):,.2f}".split(".")
    return f"{ganz.replace(',', '.')},{rest} \u20ac"


def _zahl_de(wert: float) -> str:
    """Zahl fuer Erklaerungen: 0.38 -> '0,38', 20.0 -> '20'."""
    s = f"{wert:.2f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


def entfernungspauschale(jahr: int, arbeitstage: int, entfernung_km: float, mit_auto: bool = True) -> tuple[float, str]:
    """(betrag, rechenweg). Volle Kilometer der einfachen Strecke; Hoechstbetrag gilt nicht beim eigenen Auto."""
    p, _ = pauschalen(jahr)
    tage = max(0, int(arbeitstage or 0))
    km = max(0, int(entfernung_km or 0))
    if not tage or not km:
        return 0.0, ""
    bis20, ab21 = min(km, 20), max(0, km - 20)
    satz1, satz2 = p["entfernung_satz_bis_20"], p["entfernung_satz_ab_21"]
    betrag = tage * (bis20 * satz1 + ab21 * satz2)
    if satz1 == satz2:
        weg = f"{tage} Tage \u00d7 {km} km \u00d7 {_zahl_de(satz1)} \u20ac"
    else:
        weg = (f"{tage} Tage \u00d7 ({bis20} km \u00d7 {_zahl_de(satz1)} \u20ac"
               + (f" + {ab21} km \u00d7 {_zahl_de(satz2)} \u20ac)" if ab21 else ")"))
    if not mit_auto and betrag > p["entfernung_max_ohne_auto"]:
        betrag = p["entfernung_max_ohne_auto"]
        weg += f", gedeckelt auf {geld(betrag)} (ohne eigenes Auto)"
    return _r(betrag), weg


def homeoffice_pauschale(jahr: int, tage: int) -> tuple[float, str]:
    p, _ = pauschalen(jahr)
    t = max(0, int(tage or 0))
    if not t:
        return 0.0, ""
    gezaehlt = min(t, int(p["homeoffice_max_tage"]))
    weg = f"{gezaehlt} Tage \u00d7 {_zahl_de(p['homeoffice_tag'])} \u20ac"
    if gezaehlt < t:
        weg += f" (h\u00f6chstens {p['homeoffice_max_tage']} Tage)"
    return _r(gezaehlt * p["homeoffice_tag"]), weg


def zumutbare_belastung(gesamtbetrag: float, familienstand: str = "ledig", kinder: int = 0) -> float:
    """Zumutbare Belastung nach Paragraf 33 Abs. 3 EStG (stufenweise gerechnet)."""
    g = max(0.0, float(gesamtbetrag or 0))
    k = max(0, int(kinder or 0))
    if k >= 3:
        saetze = ZUMUTBAR_SAETZE["kinder_3"]
    elif k >= 1:
        saetze = ZUMUTBAR_SAETZE["kinder_1_2"]
    elif str(familienstand or "").startswith("verh"):
        saetze = ZUMUTBAR_SAETZE["verheiratet"]
    else:
        saetze = ZUMUTBAR_SAETZE["ledig"]
    g1, g2 = ZUMUTBAR_GRENZEN
    stufen = (min(g, g1), max(0.0, min(g, g2) - g1), max(0.0, g - g2))
    return _r(math.fsum(s * satz / 100.0 for s, satz in zip(stufen, saetze)))


def _angesetzt(b: dict) -> float:
    """Betrag mal beruflicher Anteil (nur Werbungskosten kennen einen privaten Anteil)."""
    betrag = float(b.get("betrag") or 0)
    if str(b.get("kategorie", "")).startswith("wk_"):
        betrag *= float(b.get("beruflich_prozent", 100) or 0) / 100.0
    return _r(betrag)


def _summe(belege_liste, wert=_angesetzt) -> float:
    return _r(math.fsum(wert(b) for b in belege_liste))


def aufstellung(root, jahr: int) -> dict:
    """Die komplette Aufstellung fuer ein Steuerjahr (rein gerechnet, nichts geschrieben)."""
    p, jahr_hinweis = pauschalen(jahr)
    a = angaben(root, jahr)
    alle = [b for b in laden(root)["belege"] if isinstance(b, dict)]
    im_jahr = [b for b in alle if str(b.get("datum") or "")[:4] == str(jahr)]
    ohne_datum = [b for b in alle if not b.get("datum")]
    anderes_jahr = [b for b in alle if b.get("datum") and str(b.get("datum"))[:4] != str(jahr)]
    gueltig = im_jahr + ohne_datum

    def nach(kat: str, unterart: str | None = None, ohne_unterart: tuple = ()) -> list[dict]:
        return [b for b in gueltig if b.get("kategorie") == kat and b.get("betrag") is not None
                and str(b.get("waehrung") or "EUR") == "EUR"
                and (unterart is None or b.get("unterart") == unterart)
                and b.get("unterart") not in ohne_unterart]

    def ids(liste) -> list[int]:
        return [int(b["id"]) for b in liste if "id" in b]

    anlagen: list[dict] = []
    hinweise_allg: list[str] = [OHNE_GEWAEHR]
    if jahr_hinweis:
        hinweise_allg.append(jahr_hinweis)

    # -- Anlage N ---------------------------------------------------------------------------------------
    posten: list[dict] = []
    hinweise: list[str] = []
    ep, ep_weg = entfernungspauschale(jahr, a.get("arbeitstage", 0), a.get("entfernung_km", 0),
                                      bool(a.get("mit_auto", True)))
    oepnv = nach("wk_fahrtkosten", "oepnv")
    oepnv_summe = _summe(oepnv)
    if ep or oepnv_summe:
        if oepnv_summe > ep:
            posten.append({"titel": "Bus/Bahn zur Arbeit (echte Kosten, h\u00f6her als die Pauschale)",
                           "betrag": oepnv_summe, "weg": f"Tickets {geld(oepnv_summe)} statt Pauschale {geld(ep)}",
                           "belege": ids(oepnv)})
        else:
            posten.append({"titel": "Entfernungspauschale", "betrag": ep, "weg": ep_weg, "belege": []})
            if oepnv_summe:
                hinweise.append(f"Bus-/Bahn-Tickets ({geld(oepnv_summe)}) sind niedriger als die Pauschale - "
                                "die Pauschale z\u00e4hlt.")
    elif not a.get("arbeitstage") or not a.get("entfernung_km"):
        hinweise.append("Entfernungspauschale fehlt: Arbeitstage und Entfernung mit 'angaben' eintragen.")
    reise = nach("wk_fahrtkosten", "reise")
    if reise:
        posten.append({"titel": "Reisekosten (Dienstreisen)", "betrag": _summe(reise), "weg": "",
                       "belege": ids(reise)})
    tank = nach("wk_fahrtkosten", "tank")
    if tank:
        hinweise.append(f"{len(tank)} Tankbeleg(e) ({geld(_summe(tank))}) nicht angesetzt - der Arbeitsweg ist "
                        "mit der Pauschale abgegolten. Dienstreise? Dann Unterart mit 'korrigieren' kl\u00e4ren.")
    ho, ho_weg = homeoffice_pauschale(jahr, a.get("homeoffice_tage", 0))
    if ho:
        posten.append({"titel": "Homeoffice-Pauschale", "betrag": ho, "weg": ho_weg, "belege": []})
        hinweise.append("Ein Tag z\u00e4hlt entweder f\u00fcr die Fahrt oder f\u00fcrs Homeoffice (Ausnahmen "
                        "m\u00f6glich) - " + PRUEFEN + ".")
    for kat in ("wk_arbeitsmittel", "wk_fortbildung"):
        liste = nach(kat)
        if liste:
            posten.append({"titel": KATEGORIEN[kat]["titel"], "betrag": _summe(liste), "weg": "",
                           "belege": ids(liste)})
    konto = nach("wk_kontofuehrung")
    konto_pauschal = bool(a.get("kontofuehrung_pauschale", True))
    if konto_pauschal:
        posten.append({"titel": "Kontof\u00fchrung (Pauschale)", "betrag": p["kontofuehrung"],
                       "weg": "ohne Nachweis", "belege": []})
        if konto:
            hinweise.append(f"{len(konto)} Kontof\u00fchrungs-Beleg(e) nicht extra angesetzt - die Pauschale "
                            f"({geld(p['kontofuehrung'])}) gilt ohne Nachweis.")
    elif konto:
        posten.append({"titel": "Kontof\u00fchrung (beruflicher Anteil laut Belegen)", "betrag": _summe(konto),
                       "weg": "", "belege": ids(konto)})
    gewerkschaft = nach("wk_sonstige", "gewerkschaft")
    sonstige = nach("wk_sonstige", ohne_unterart=("gewerkschaft",))
    if sonstige:
        posten.append({"titel": KATEGORIEN["wk_sonstige"]["titel"], "betrag": _summe(sonstige), "weg": "",
                       "belege": ids(sonstige)})
    gew_summe = _summe(gewerkschaft)
    if gewerkschaft:
        posten.append({"titel": "Gewerkschafts-/Berufsverbandsbeitr\u00e4ge", "betrag": gew_summe,
                       "weg": "zus\u00e4tzlich zum Pauschbetrag" if p["gewerkschaft_zusaetzlich"] else "",
                       "belege": ids(gewerkschaft)})
    summe_n = _r(math.fsum(x["betrag"] for x in posten))
    if a.get("arbeitnehmer", True):
        pausch = p["arbeitnehmer_pauschbetrag"]
        gegen_pauschbetrag = summe_n - (gew_summe if p["gewerkschaft_zusaetzlich"] else 0.0)
        wirkt = _r(max(gegen_pauschbetrag, pausch) + (gew_summe if p["gewerkschaft_zusaetzlich"] else 0.0))
        if gegen_pauschbetrag <= pausch:
            hinweise.append(f"Deine Werbungskosten ({geld(gegen_pauschbetrag)}) liegen nicht \u00fcber dem "
                            f"Arbeitnehmer-Pauschbetrag ({geld(pausch)}), den das Finanzamt ohnehin ansetzt.")
        else:
            hinweise.append(f"Du liegst {geld(_r(gegen_pauschbetrag - pausch))} \u00fcber dem Arbeitnehmer-"
                            f"Pauschbetrag ({geld(pausch)}) - das Eintragen lohnt sich.")
        anlagen.append({"anlage": "Anlage N", "titel": "Werbungskosten (Arbeitnehmer)", "posten": posten,
                        "summe": summe_n, "wirkt": wirkt, "hinweise": hinweise})
    else:
        hinweise_allg.append("Werbungskosten (Anlage N) sind nur f\u00fcr Arbeitnehmer gerechnet. Einnahmen-"
                             "\u00dcberschuss-Rechnung (Anlage E\u00dcR) deckt Nova hier nicht ab.")

    # -- Anlage Sonderausgaben ---------------------------------------------------------------------------
    posten, hinweise = [], []
    spenden = nach("spenden", ohne_unterart=("partei",))
    if spenden:
        posten.append({"titel": "Spenden (gemeinn\u00fctzig)", "betrag": _summe(spenden), "weg": "",
                       "belege": ids(spenden)})
        gross = [b for b in spenden if float(b.get("betrag") or 0) > p["spende_vereinfacht"]]
        if gross:
            hinweise.append(f"{len(gross)} Spende(n) \u00fcber 300 \u20ac: Zuwendungsbest\u00e4tigung "
                            "aufbewahren.")
    partei = nach("spenden", "partei")
    if partei:
        ps = _summe(partei)
        posten.append({"titel": "Parteispenden", "betrag": ps,
                       "weg": f"Steuererm\u00e4\u00dfigung 50 Prozent, h\u00f6chstens "
                              f"{geld(p['parteispende_ermaessigung_max'])} (zusammen veranlagt doppelt)",
                       "belege": ids(partei)})
    kirche = nach("sa_kirchensteuer")
    if kirche:
        posten.append({"titel": "Kirchensteuer (selbst gezahlt)", "betrag": _summe(kirche), "weg": "",
                       "belege": ids(kirche)})
    ausbildung = nach("sa_ausbildung")
    if ausbildung:
        s = _summe(ausbildung)
        posten.append({"titel": "Erstausbildung / Erststudium", "betrag": min(s, p["erstausbildung_max"]),
                       "weg": f"h\u00f6chstens {geld(p['erstausbildung_max'])}" if s > p["erstausbildung_max"]
                       else "", "belege": ids(ausbildung)})
    if posten:
        anlagen.append({"anlage": "Anlage Sonderausgaben", "titel": "Sonderausgaben", "posten": posten,
                        "summe": _r(math.fsum(x["betrag"] for x in posten)), "hinweise": hinweise})

    # -- Anlage Kind -------------------------------------------------------------------------------------
    posten, hinweise = [], []
    kinder = int(a.get("kinder") or 0)
    betreuung = nach("sa_kinderbetreuung")
    if betreuung:
        s = _summe(betreuung)
        ansatz = s * p["kinderbetreuung_anteil"]
        weg = f"{_zahl_de(round(p['kinderbetreuung_anteil'] * 100, 1))} Prozent von {geld(s)}"
        if kinder:
            deckel = kinder * p["kinderbetreuung_max_je_kind"]
            if ansatz > deckel:
                ansatz = deckel
                weg += f", gedeckelt ({kinder} Kind(er) \u00d7 {geld(p['kinderbetreuung_max_je_kind'])})"
        else:
            hinweise.append("Anzahl Kinder fehlt ('angaben' kinder) - je Kind h\u00f6chstens "
                            f"{geld(p['kinderbetreuung_max_je_kind'])}.")
        posten.append({"titel": "Kinderbetreuung", "betrag": _r(ansatz), "weg": weg, "belege": ids(betreuung)})
        hinweise.append("In ELSTER tr\u00e4gst du die vollen Kosten je Kind ein - den Anteil rechnet das "
                        "Finanzamt selbst.")
    schulgeld = nach("sa_schulgeld")
    if schulgeld:
        s = _summe(schulgeld)
        ansatz = s * p["schulgeld_anteil"]
        if kinder:
            ansatz = min(ansatz, kinder * p["schulgeld_max_je_kind"])
        posten.append({"titel": "Schulgeld", "betrag": _r(ansatz), "weg": f"30 Prozent von {geld(s)}",
                       "belege": ids(schulgeld)})
    if posten:
        anlagen.append({"anlage": "Anlage Kind", "titel": "Kinder", "posten": posten,
                        "summe": _r(math.fsum(x["betrag"] for x in posten)), "hinweise": hinweise})

    # -- Anlage Vorsorgeaufwand / AV ---------------------------------------------------------------------
    posten, hinweise = [], []
    vers = nach("vers_vorsorge")
    if vers:
        posten.append({"titel": "Weitere Versicherungen (Haftpflicht, Unfall, BU ...)", "betrag": _summe(vers),
                       "weg": "", "belege": ids(vers)})
        hinweise.append(f"Wirkt nur bis zum H\u00f6chstbetrag ({geld(p['sonstige_vorsorge_max_arbeitnehmer'])} "
                        "f\u00fcr Arbeitnehmer) zusammen mit Kranken-/Pflegeversicherung - oft schon voll.")
    alter = nach("vers_altersvorsorge", ohne_unterart=("riester",))
    if alter:
        posten.append({"titel": "Basisrente / R\u00fcrup", "betrag": _summe(alter), "weg": "", "belege": ids(alter)})
    riester = nach("vers_altersvorsorge", "riester")
    if riester:
        posten.append({"titel": "Riester (Anlage AV)", "betrag": _summe(riester),
                       "weg": "Anbieter-Bescheinigung n\u00f6tig", "belege": ids(riester)})
    if posten:
        anlagen.append({"anlage": "Anlage Vorsorgeaufwand", "titel": "Versicherungen und Vorsorge",
                        "posten": posten, "summe": _r(math.fsum(x["betrag"] for x in posten)),
                        "hinweise": hinweise})

    # -- Anlage Aussergewoehnliche Belastungen -----------------------------------------------------------
    posten, hinweise = [], []
    krank = nach("agb_krankheit")
    if krank:
        posten.append({"titel": "Krankheitskosten", "betrag": _summe(krank), "weg": "", "belege": ids(krank)})
    agb_sonst = nach("agb_sonstige")
    if agb_sonst:
        posten.append({"titel": KATEGORIEN["agb_sonstige"]["titel"], "betrag": _summe(agb_sonst), "weg": "",
                       "belege": ids(agb_sonst)})
    if posten:
        s = _r(math.fsum(x["betrag"] for x in posten))
        block = {"anlage": "Anlage Au\u00dfergew\u00f6hnliche Belastungen", "titel": "Au\u00dfergew\u00f6hnliche "
                 "Belastungen", "posten": posten, "summe": s, "hinweise": hinweise}
        if a.get("gesamtbetrag_einkuenfte"):
            zb = zumutbare_belastung(a["gesamtbetrag_einkuenfte"], a.get("familienstand", "ledig"), kinder)
            block["zumutbar"] = zb
            block["wirkt"] = _r(max(0.0, s - zb))
            hinweise.append(f"Zumutbare Belastung etwa {geld(zb)} (bei Eink\u00fcnften von "
                            f"{geld(a['gesamtbetrag_einkuenfte'])}) - nur der Teil dar\u00fcber wirkt: "
                            f"{geld(block['wirkt'])}.")
        else:
            hinweise.append("Es wirkt nur der Teil \u00fcber der zumutbaren Belastung. Mit 'angaben' "
                            "gesamtbetrag_einkuenfte rechne ich sie dir aus.")
        anlagen.append(block)

    # -- Anlage Haushaltsnahe Aufwendungen (Paragraf 35a) ------------------------------------------------
    posten, hinweise = [], []
    ermaessigung = 0.0

    def lohn(b: dict) -> float:
        return _r(float(b.get("lohnanteil") or 0))

    for kat, unter, titel, deckel_name in (
            ("hn_dienstleistung", "minijob", "Minijob im Haushalt", "hn_minijob_max"),
            ("hn_dienstleistung", None, "Haushaltsnahe Dienstleistungen", "hn_dienstleistung_max"),
            ("hn_handwerker", None, "Handwerkerleistungen", "hn_handwerker_max")):
        if unter == "minijob":
            liste = nach(kat, "minijob")
            basis = _summe(liste, lambda b: float(b.get("betrag") or 0))
        else:
            liste = nach(kat, ohne_unterart=("minijob",))
            basis = _summe(liste, lohn)
        if not liste:
            continue
        e = min(basis * p["hn_satz"], p[deckel_name])
        ermaessigung += e
        ohne_lohn = [b for b in liste if unter != "minijob" and b.get("lohnanteil") is None]
        weg = f"20 Prozent von {geld(basis)} " + ("Kosten" if unter == "minijob" else "Arbeitskosten")
        weg += f" = {geld(_r(e))} weniger Steuer (h\u00f6chstens {geld(p[deckel_name])})"
        posten.append({"titel": titel, "betrag": basis, "weg": weg, "belege": ids(liste),
                       "ermaessigung": _r(e)})
        if ohne_lohn:
            hinweise.append(f"{len(ohne_lohn)} Beleg(e) bei \u201e{titel}\u201c ohne Lohnanteil - z\u00e4hlen erst, "
                            "wenn du ihn mit 'korrigieren' eintr\u00e4gst.")
    if posten:
        anlagen.append({"anlage": "Anlage Haushaltsnahe Aufwendungen", "titel": "Haushaltsnahe Aufwendungen "
                        "(\u00a735a)", "posten": posten, "summe": _r(math.fsum(x["betrag"] for x in posten)),
                        "ermaessigung": _r(ermaessigung), "hinweise": hinweise})

    nicht = [b for b in gueltig if b.get("kategorie") in ("privat", "unklar") or b.get("betrag") is None
             or str(b.get("waehrung") or "EUR") != "EUR" or b.get("unterart") == "tank"
             or (b.get("kategorie") == "wk_kontofuehrung" and konto_pauschal)
             or (str(b.get("kategorie")).startswith("wk_") and not a.get("arbeitnehmer", True))]
    unsicher = [b for b in gueltig if b.get("unsicher")]
    return {
        "jahr": jahr, "angaben": a, "anlagen": anlagen, "pauschalen": p, "hinweise": hinweise_allg,
        "belege": sorted(gueltig, key=lambda b: (str(b.get("datum") or "9999"), int(b.get("id") or 0))),
        "nicht_angesetzt": nicht, "nicht_ids": {b.get("id") for b in nicht}, "unsicher": unsicher,
        "anderes_jahr": len(anderes_jahr), "ohne_datum": len(ohne_datum),
    }


# ---------------------------------------------------------------------------------------------- Ausgabe
def _md(text, laenge: int = 80) -> str:
    """Zelleninhalt fuer Markdown-Tabellen (Text aus Belegen ist Fremdtext)."""
    return " ".join(str(text or "").split()).replace("|", "/")[:laenge]


def _km(wert) -> str:
    return "-" if wert in (None, "") else _zahl_de(float(wert))


def _datum_de(iso: str) -> str:
    if not iso or len(iso) < 10:
        return "?"
    return f"{iso[8:10]}.{iso[5:7]}.{iso[:4]}"


def kategorie_titel(kat: str) -> str:
    return KATEGORIEN.get(kat, {}).get("titel", kat or "?")


def aufstellung_markdown(a: dict) -> str:
    z = [f"# Steuer-Aufstellung {a['jahr']} (Einkommensteuer)", "",
         f"> {OHNE_GEWAEHR}", ""]
    for h in a["hinweise"][1:]:
        z += [f"> {h}", ""]
    ang = a["angaben"]
    z += ["## Deine Angaben", "",
          f"- Arbeitstage mit Fahrt: {ang.get('arbeitstage', '-')}, Entfernung: {_km(ang.get('entfernung_km'))} km"
          f" (einfach), eigenes Auto: {'ja' if ang.get('mit_auto', True) else 'nein'}",
          f"- Homeoffice-Tage: {ang.get('homeoffice_tage', '-')}",
          f"- Familienstand: {ang.get('familienstand', 'ledig')}, Kinder: {ang.get('kinder', 0)}", ""]
    if not a["anlagen"]:
        z += ["Noch nichts anzusetzen - lies Belege ein und trag deine Angaben ein.", ""]
    for block in a["anlagen"]:
        z += [f"## {block['anlage']} \u2013 {block['titel']}", "", "| Posten | Betrag | Rechenweg | Belege |",
              "|---|---:|---|---|"]
        for x in block["posten"]:
            belege_txt = ", ".join(f"#{i}" for i in x.get("belege", [])) or "-"
            z.append(f"| {_md(x['titel'])} | {geld(x['betrag'])} | {_md(x.get('weg'), 200) or '-'} | {belege_txt} |")
        z += ["", f"**Summe: {geld(block['summe'])}**"]
        if "wirkt" in block:
            z.append(f"**Davon wirkt (Richtwert): {geld(block['wirkt'])}**")
        if block.get("ermaessigung") is not None and block["anlage"].startswith("Anlage Haushaltsnahe"):
            z.append(f"**Steuererm\u00e4\u00dfigung (direkt von der Steuer, Richtwert): "
                     f"{geld(block['ermaessigung'])}**")
        for h in block.get("hinweise", []):
            z.append(f"- {h}")
        z.append("")
    z += ["## Belege", "", "| Nr | Datum | Beleg | Kategorie | Betrag | Angesetzt | Status |",
          "|---:|---|---|---|---:|---:|---|"]
    for b in a["belege"]:
        if b.get("unsicher"):
            status = "unsicher: " + _md("; ".join(b.get("gruende") or []), 200)
        else:
            status = "gepr\u00fcft" if b.get("manuell") else "ok"
        ansatz = _angesetzt(b) if b.get("betrag") is not None else None
        if str(b.get("kategorie")).startswith("hn_") and b.get("unterart") != "minijob":
            ansatz = b.get("lohnanteil")
        if b.get("id") in a["nicht_ids"]:
            ansatz = 0.0
        z.append(f"| {b.get('id')} | {_datum_de(b.get('datum', ''))} | {_md(b.get('beschreibung'))} | "
                 f"{_md(kategorie_titel(b.get('kategorie')))} | {geld(b.get('betrag'))} | {geld(ansatz)} | "
                 f"{status} |")
    if a["anderes_jahr"]:
        z += ["", f"({a['anderes_jahr']} Beleg(e) aus anderen Jahren sind hier nicht dabei.)"]
    return "\n".join(z) + "\n"


def _csv_feld(wert) -> str:
    """Gegen Formel-Einschleusung in Tabellenprogrammen (=, +, -, @ am Anfang)."""
    s = str(wert if wert is not None else "")
    s = " ".join(s.split())
    if s[:1] in ("=", "+", "-", "@", "\t", "\r"):
        s = "'" + s
    return s


def _betrag_csv(wert) -> str:
    return "" if wert is None else f"{float(wert):.2f}".replace(".", ",")


def belege_csv(a: dict) -> str:
    """Beleg-Liste als CSV fuer Excel (Semikolon, Komma als Dezimalzeichen)."""
    puffer = io.StringIO()
    w = csv.writer(puffer, delimiter=";", lineterminator="\r\n")
    w.writerow(["Nr", "Datum", "Beleg", "Kategorie", "Anlage", "Betrag EUR", "Lohnanteil EUR",
                "beruflich %", "Status", "Hinweis", "Datei"])
    for b in a["belege"]:
        k = KATEGORIEN.get(b.get("kategorie"), {})
        status = "unsicher" if b.get("unsicher") else ("geprueft" if b.get("manuell") else "ok")
        if b.get("id") in a["nicht_ids"]:
            status += " / nicht angesetzt"
        w.writerow([b.get("id"), _datum_de(b.get("datum", "")), _csv_feld(b.get("beschreibung")),
                    _csv_feld(k.get("titel", b.get("kategorie"))), _csv_feld(k.get("anlage", "")),
                    _betrag_csv(b.get("betrag")), _betrag_csv(b.get("lohnanteil")),
                    f"{float(b.get('beruflich_prozent', 100) or 0):g}", status,
                    _csv_feld("; ".join(b.get("gruende") or [])), _csv_feld(Path(str(b.get("datei") or "")).name)])
    return puffer.getvalue()


_ELSTER_HILFE = {
    "Anlage N": ["Lohn, Lohnsteuer und Sozialversicherung kommen aus der Lohnsteuerbescheinigung - am "
                 "einfachsten per Belegabruf (vorausgef\u00fcllte Steuererkl\u00e4rung) \u00fcbernehmen.",
                 "Erste T\u00e4tigkeitsst\u00e4tte: Adresse, Arbeitstage, einfache Entfernung in km, Verkehrsmittel.",
                 "Homeoffice: Anzahl der Tage (Tagespauschale).",
                 "Arbeitsmittel, Fortbildung, Kontof\u00fchrung, weitere Werbungskosten: je Posten Bezeichnung "
                 "und Betrag."],
    "Anlage Sonderausgaben": ["Spenden: an steuerbeg\u00fcnstigte Empf\u00e4nger (Summe), Parteispenden gesondert.",
                              "Selbst gezahlte Kirchensteuer, Erstausbildung."],
    "Anlage Kind": ["Je Kind eine eigene Anlage: Kinderbetreuungskosten (volle Kosten, Art der Betreuung, "
                    "Zeitraum), Schulgeld."],
    "Anlage Vorsorgeaufwand": ["Kranken-/Pflegeversicherung kommt meist per Belegabruf.",
                               "Weitere Versicherungen (Haftpflicht, Unfall, BU, Risikoleben) und Basisrente "
                               "(R\u00fcrup) mit Jahresbeitrag."],
    "Anlage Au\u00dfergew\u00f6hnliche Belastungen": ["Krankheitskosten (Summe, abz\u00fcglich Erstattungen der "
                                                    "Krankenkasse/Versicherung).",
                                                    "Weitere Kosten (z.B. Pflege, Beerdigung) mit Erstattungen."],
    "Anlage Haushaltsnahe Aufwendungen": ["Je Art (Minijob, Dienstleistung, Handwerker): Bezeichnung und die "
                                          "Arbeitskosten (Lohnanteil inkl. MwSt) - nicht den ganzen Rechnungs"
                                          "betrag.",
                                          "Nebenkosten-/Hausgeldabrechnung: den \u00a735a-Anteil aus der "
                                          "Bescheinigung."],
}


def checkliste_markdown(a: dict) -> str:
    """ELSTER-Checkliste: welche Anlage, welche Angaben - ohne Zeilennummern (die aendern sich jedes Jahr)."""
    jahr = a["jahr"]
    p = a["pauschalen"]
    z = [f"# ELSTER-Checkliste {jahr} (Einkommensteuer)", "", f"> {OHNE_GEWAEHR}", "",
         "Nova gibt nichts ab und schickt nichts ins Netz. Du \u00f6ffnest ELSTER selbst, meldest dich an und "
         "tr\u00e4gst die Werte ein.", "",
         "## Vorbereitung", "",
         f"- [ ] In \u201eMein ELSTER\u201c die Einkommensteuererkl\u00e4rung {jahr} anlegen.",
         "- [ ] Belegabruf (vorausgef\u00fcllte Steuererkl\u00e4rung) nutzen - Lohnsteuerbescheinigung, "
         "Kranken-/Pflegeversicherung und Renten kommen dann automatisch.",
         "- [ ] Hauptvordruck: pers\u00f6nliche Angaben, Religion, Bankverbindung f\u00fcr die Erstattung.",
         ""]
    for block in a["anlagen"]:
        z += [f"## {block['anlage']}", ""]
        for x in block["posten"]:
            z.append(f"- [ ] {_md(x['titel'])}: {geld(x['betrag'])}" + (f" ({_md(x['weg'], 200)})" if x.get("weg") else ""))
        for h in _ELSTER_HILFE.get(block["anlage"], []):
            z.append(f"  - {h}")
        z.append("")
    if a["unsicher"]:
        z += ["## Vorher kl\u00e4ren (unsicher markiert)", ""]
        for b in a["unsicher"][:60]:
            z.append(f"- [ ] Beleg #{b.get('id')} ({_md(b.get('beschreibung'))}, {geld(b.get('betrag'))}): "
                     + _md("; ".join(b.get("gruende") or []), 400))
        if len(a["unsicher"]) > 60:
            z.append(f"- ... und {len(a['unsicher']) - 60} weitere (siehe CSV).")
        z.append("")
    frist = p.get("abgabefrist") or f"31.07.{jahr + 1}"
    z += ["## Zum Schluss", "",
          "- [ ] Belege NICHT mitschicken - aufbewahren und nur auf Nachfrage des Finanzamts einreichen.",
          f"- [ ] Abgabefrist ohne Steuerberater (wenn du abgeben musst): {frist} - {PRUEFEN}. "
          "Freiwillig geht es bis zu 4 Jahre r\u00fcckwirkend.",
          "- [ ] Vor dem Absenden die Vorschau/Berechnung in ELSTER ansehen.", ""]
    return "\n".join(z)


def dateien_schreiben(a: dict, ordner: Path) -> dict:
    """Aufstellung (Markdown), Beleg-Liste (CSV mit BOM fuer Excel) und ELSTER-Checkliste schreiben."""
    ordner = Path(ordner)
    ordner.mkdir(parents=True, exist_ok=True)
    jahr = a["jahr"]
    pfade = {"aufstellung": ordner / f"Aufstellung_{jahr}.md", "csv": ordner / f"Belege_{jahr}.csv",
             "checkliste": ordner / f"ELSTER_Checkliste_{jahr}.md"}
    pfade["aufstellung"].write_text(aufstellung_markdown(a), encoding="utf-8")
    pfade["csv"].write_text(belege_csv(a), encoding="utf-8-sig", newline="")
    pfade["checkliste"].write_text(checkliste_markdown(a), encoding="utf-8")
    return pfade


def kurzbericht(a: dict) -> str:
    """Kurze Zusammenfassung fuer den Chat."""
    z = [f"Steuer-Aufstellung {a['jahr']} (Richtwerte, ohne Gew\u00e4hr):"]
    if not a["anlagen"]:
        z.append("- Noch nichts anzusetzen.")
    for block in a["anlagen"]:
        zeile = f"- {block['anlage']}: {geld(block['summe'])}"
        if "wirkt" in block and block["wirkt"] != block["summe"]:
            zeile += f" (wirkt: {geld(block['wirkt'])})"
        if block["anlage"].startswith("Anlage Haushaltsnahe"):
            zeile = f"- {block['anlage']}: {geld(block['ermaessigung'])} weniger Steuer (Arbeitskosten " \
                    f"{geld(block['summe'])})"
        z.append(zeile)
    z.append(f"Belege im Jahr: {len(a['belege'])}, davon unsicher: {len(a['unsicher'])}, nicht angesetzt: "
             f"{len(a['nicht_angesetzt'])}.")
    if a["anderes_jahr"]:
        z.append(f"({a['anderes_jahr']} Beleg(e) aus anderen Jahren nicht mitgez\u00e4hlt.)")
    for block in a["anlagen"]:
        for h in block.get("hinweise", [])[:2]:
            z.append(f"  Hinweis {block['anlage']}: {h}")
    z.append(OHNE_GEWAEHR)
    return "\n".join(z)


def beleg_zeile(b: dict) -> str:
    teile = [f"#{b.get('id')}", _datum_de(b.get("datum", "")), str(b.get("beschreibung") or "")[:40],
             geld(b.get("betrag")), "->", kategorie_titel(b.get("kategorie"))]
    anlage = KATEGORIEN.get(b.get("kategorie"), {}).get("anlage")
    if anlage:
        teile.append(f"({anlage})")
    if b.get("lohnanteil") is not None:
        teile.append(f"Lohnanteil {geld(b['lohnanteil'])}")
    if float(b.get("beruflich_prozent", 100) or 0) != 100:
        teile.append(f"beruflich {float(b['beruflich_prozent']):g} %")
    zeile = " ".join(teile)
    if b.get("unsicher"):
        zeile += " [UNSICHER: " + "; ".join(b.get("gruende") or [])[:220] + "]"
    elif b.get("manuell"):
        zeile += " [gepr\u00fcft]"
    return zeile
