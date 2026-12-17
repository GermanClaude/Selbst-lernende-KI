"""Dechiffrier-Labor (nur Owner, Wunsch 17.12.2026): Code jeder Art entschluesseln, analysieren und dabei zeigen,
was gerade passiert - schnell, ohne fremde Programme.

Owner: "ein Dechiffrierungsprogramm ... was praktisch Code, egal von welcher Art, dechiffrieren kann, diese
analysieren kann, das auch bildlich zeigen kann, was es gerade macht (CIA-maessig) ... auch unbekannter Code oder
Sprachen, egal wie schwer beschaedigt".

Was dieses Modul kann (reines Python, Tests ohne Netz):
  * Analyse: Laenge, Entropie, Zeichenklassen, Dateityp an den ersten Bytes (Magic), Koinzidenzindex, Einschaetzung
    (Kodierung / klassische Chiffre / Kompression / starke Verschluesselung / Hash).
  * Kodierungen (auch verschachtelt, auch beschaedigt): Base64/32/58/85, Hex, Binaer, Oktal, Dezimal-Bytes, Morse,
    URL, HTML-Entities, Escapes, Quoted-Printable, UUencode, JWT, Punycode, UTF-16, Bacon, gzip/zlib/deflate/bz2/xz
    (abgeschnittene Daten: so viel wie moeglich), Brainfuck (begrenzt ausgefuehrt, ohne Zugriff nach aussen).
  * Klassische Chiffren: Caesar/ROT, ROT47, Atbash, Affin, Vigenere (Schluessellaenge per Koinzidenzindex),
    Gartenzaun, einfache Ersetzung (Bergsteigen mit Bigrammen + Woertern), XOR mit 1 Byte und mit wiederholtem
    Schluessel (Hamming-Abstand).
  * Ketten-Suche ("Magie"): Bestensuche ueber alle Verfahren bis Tiefe 5 mit Zeitbudget; jede Stufe wird bewertet
    (Lesbarkeit Deutsch/Englisch, Struktur, Dateityp). Jeder Versuch geht als Ereignis an melde() - so zeigt das
    Fenster live, was passiert.
  * Code: Sprache erkennen, verschleierten Code statisch entpacken (NIE ausfuehren): PowerShell -EncodedCommand,
    JS-Packer eval(function(p,a,c,k,e,d)), String.fromCharCode, atob/unescape, PHP eval(gzinflate(base64...)),
    Python exec(base64/zlib ...); eingebettete Bloecke werden mitentschluesselt; Adressen/IPs/Mails herausgezogen.
Ehrlich: Moderne Verschluesselung (AES, RSA ...) ohne Schluessel ist nicht zu knacken - das sagt die Analyse so.
Hashes (MD5/SHA ...) sind Einbahnstrassen und werden nur erkannt, nicht "geknackt".
"""
from __future__ import annotations

import base64
import binascii
import bz2
import codecs
import hashlib
import heapq
import html
import json
import lzma
import math
import quopri
import random
import re
import string
import threading
import time
import urllib.parse
import zlib
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Callable

MAX_EINGABE = 2_000_000          # Bytes
MAX_AUSGABE = 4_000_000          # Bytes je Zwischenstufe (Schutz vor Zip-Bomben)
BUDGET_S = 4.0
MAX_TIEFE = 5
MAX_KANDIDATEN = 12
VORSCHAU = 160

# ============================================================================================ Sprachstatistik
_EN = dict(zip(string.ascii_lowercase, (8.17, 1.49, 2.78, 4.25, 12.70, 2.23, 2.02, 6.09, 6.97, 0.15, 0.77, 4.03,
                                         2.41, 6.75, 7.51, 1.93, 0.10, 5.99, 6.33, 9.06, 2.76, 0.98, 2.36, 0.15,
                                         1.97, 0.07)))
_DE = dict(zip(string.ascii_lowercase, (6.51, 1.89, 3.06, 5.08, 17.40, 1.66, 3.01, 4.76, 7.55, 0.27, 1.21, 3.44,
                                         2.53, 9.78, 2.51, 0.79, 0.02, 7.00, 7.27, 6.15, 4.35, 0.67, 1.89, 0.03,
                                         0.04, 1.13)))
_BI_EN = ("th 35.6 he 30.7 in 24.3 er 20.5 an 19.9 re 18.5 on 17.6 at 14.9 en 14.5 nd 13.5 ti 13.4 es 13.4 or 12.8 "
          "te 12.0 of 11.7 ed 11.7 is 11.3 it 11.2 al 10.9 ar 10.7 st 10.5 to 10.4 nt 10.4 ng 9.5 se 9.3 ha 9.3 "
          "as 8.7 ou 8.7 io 8.3 le 8.3 ve 8.3 co 7.9 me 7.9 de 7.6 hi 7.6 ri 7.3 ro 7.3 ic 7.0 ne 6.9 ea 6.9 "
          "ra 6.9 ce 6.5 li 6.2 ch 6.0 ll 5.8 be 5.8 ma 5.7 si 5.5 om 5.5 ur 5.4 ca 5.3 el 5.3 ta 5.3 la 5.2 "
          "ns 5.1 di 5.0 fo 5.0 ho 4.9 pe 4.9 ec 4.9 pr 4.8 no 4.7 ct 4.6 us 4.6 ac 4.5 ot 4.4 il 4.3 tr 4.3 "
          "ly 4.2 nc 4.1 et 4.1 ut 4.0 ss 4.0 so 3.9 rs 3.9 un 3.9 lo 3.8 wa 3.8 ge 3.7 ie 3.7 wh 3.6 ee 3.6 "
          "wi 3.6 em 3.5 ad 3.5 ol 3.4 rt 3.4 po 3.4 we 3.3 na 3.3 ul 3.2 ni 3.2 ts 3.2 mo 3.1 ow 3.1 pa 3.0 "
          "im 3.0 mi 3.0 ai 2.9 sh 2.9 ir 2.9 su 2.8 id 2.8 os 2.7 iv 2.7 ia 2.7 am 2.7 fi 2.6 ci 2.6 vi 2.6 "
          "pl 2.5 ig 2.5 tu 2.5 ev 2.5 ld 2.4 ry 2.4 mp 2.4 fe 2.3 bl 2.3 ab 2.3 gh 2.3 ty 2.2 op 2.2 wo 2.2 "
          "sa 2.2 ay 2.1 ex 2.1 ke 2.1 fr 2.1 oo 2.1 av 2.0 ag 2.0 if 2.0 ap 2.0 gr 1.9 od 1.9 bo 1.9 sp 1.9 "
          "rd 1.9 do 1.9 uc 1.8 bu 1.8 ei 1.8 ov 1.8 by 1.8 rm 1.7 ep 1.7 tt 1.7 oc 1.7 fa 1.6 ef 1.6 cu 1.6 "
          "rn 1.6 sc 1.6 gi 1.5 da 1.5 yo 1.5 cr 1.5 cl 1.5 du 1.5 ga 1.4 qu 1.4 ue 1.4 ff 1.4 ba 1.4 ey 1.4 "
          "ls 1.4 va 1.3 um 1.3 pp 1.3 ua 1.3 up 1.3 lu 1.3 go 1.3 ht 1.3 ru 1.2 ug 1.2 ds 1.2 lt 1.2 pi 1.2 "
          "rc 1.2 rr 1.2 eg 1.2 au 1.2 ck 1.2 ew 1.2 mu 1.1 br 1.1 bi 1.1 pt 1.1 ak 1.1 pu 1.1 ui 1.1 rg 1.0 "
          "ib 1.0 tl 1.0 ny 1.0 ki 1.0 rk 1.0 ys 1.0 ob 1.0 mm 1.0 fu 1.0 ph 1.0 og 1.0 ms 0.9 ye 0.9 ud 0.9 "
          "mb 0.9 ip 0.9 ub 0.9 oi 0.9 rl 0.9 gu 0.9 dr 0.9 hr 0.8 cc 0.8 tw 0.8 ft 0.8 wn 0.8 nu 0.8 af 0.7")
_BI_DE = ("er 40.9 en 40.0 ch 24.2 de 19.3 ei 18.8 nd 18.7 te 18.5 in 17.6 ie 17.4 ge 14.7 es 14.0 ne 13.8 un 13.4 "
          "st 12.1 re 11.8 he 11.5 an 11.4 be 11.3 se 10.5 ng 9.9 ic 9.5 di 9.4 ri 9.1 it 8.9 au 8.0 le 8.0 "
          "el 7.9 ht 7.5 sc 7.4 we 6.8 ns 6.8 ac 6.5 ra 6.2 ab 6.0 ll 5.9 nt 5.6 ti 5.7 li 5.7 ar 5.6 is 5.4 "
          "et 5.3 ve 5.1 ma 5.0 la 5.0 me 4.9 ss 4.8 em 4.8 al 4.7 ed 4.6 rt 4.5 da 4.4 ue 4.3 ta 4.2 ze 4.2 "
          "ur 4.1 hr 4.0 ck 3.9 ol 3.9 ug 3.8 eh 3.8 tz 3.7 ro 3.7 or 3.6 si 3.6 sa 3.5 fe 3.4 nn 3.4 mi 3.3 "
          "ke 3.3 ag 3.2 so 3.2 rs 3.1 ga 3.0 ig 3.0 na 3.0 ft 2.9 hi 2.9 wi 2.9 to 2.8 ni 2.8 lt 2.8 ha 2.7 "
          "zu 2.7 am 2.6 vo 2.6 ka 2.5 rn 2.5 sp 2.5 ef 2.4 eu 2.3 fr 2.2 kt 2.2 tr 2.2 us 2.2 ru 2.1 gr 2.1 "
          "at 2.1 lu 2.0 mm 2.0 rk 2.0 ob 1.9 fu 1.9 bi 1.9 do 1.8 im 1.8 oe 1.8 pf 1.7 ae 1.7 ak 1.7 gt 1.7 "
          "tt 1.6 ff 1.6 rg 1.6 bl 1.5 ld 1.5 il 1.5 hn 1.5 rz 1.4 zw 1.4 nk 1.4 ah 1.4 ko 1.3 hl 1.3 hm 1.3 "
          "rb 1.3 rm 1.3 os 1.2 ut 1.2 wa 1.2 kl 1.2 nz 1.2 pr 1.2 ul 1.1 om 1.1 hu 1.1 ba 1.1 mo 1.1 gu 1.0 "
          "fa 1.0 ps 1.0 bu 1.0 sk 1.0 ho 1.0 wo 1.0 rd 0.9 ia 0.9 ow 0.9")
_WOERTER = set((
    "the be to of and a in that have i it for not on with he as you do at this but his by from they we say her "
    "she or an will my one all would there their what so up out if about who get which go me when make can like "
    "time no just him know take people into year your good some could them see other than then now look only "
    "come its over think also back after use two how our work first well way even new want because any these "
    "give day most us is are was were has had been said did very here where why yes hello hey please thanks "
    "secret password key flag code message attack dawn meet tomorrow world test data file user admin true false "
    "der die das und ist nicht ich du er sie es wir ihr ein eine einen dem den des zu mit von auf fuer im an am "
    "als auch aus bei bis da dann dass doch durch hat haben hatte habe wird werden wurde war sind sein seine ihre "
    "noch nur oder so schon sehr wie was wer wo warum heute morgen gestern hallo danke bitte ja nein mein dein "
    "unser kann muss soll will geht gut neu alle alles viel mehr man mal jetzt hier dort nach vor ueber unter "
    "geheim passwort schluessel nachricht treffen angriff um uhr nacht tag wenn weil aber denn sich "
    "kein keine ihm ihn mir mich dir dich uns euch diese dieser dieses jeder viele wieder immer gerade bald "
    "f\u00fcr \u00fcber schl\u00fcssel m\u00fcssen k\u00f6nnen w\u00e4re h\u00e4tte gr\u00fc\u00dfe "
    "hilfe kommt komm sos bitte alarm gefahr achtung ende start ziel punkt stadt haus strasse stra\u00dfe weg zeit "
    "jahr woche monat geld konto bank zahlen zahl stelle ort hinter vor neben links rechts oben unten nord sued "
    "ost west osten westen norden sueden mitte geheimnis versteck verstecken finden gefunden suche suchen "
    "schicken senden lesen schreiben sagen sehen gehen kommen machen bleiben warten rufen anrufen hilfe "
    "lieber liebe freund freunde leute menschen mann frau kind kinder vater mutter bruder schwester "
    "find found hide hidden north south east west left right under above behind inside next before after "
    "help come came send read write tell told see saw go went make made stay wait call friend friends "
    "people man woman child money bank account number numbers place city house street road hour minute "
    "night day week month year start end stop go goal target agent mission report signal base enemy safe "
    "danger warning alarm hello world answer question true real fake test sample example "
    "the and that with this from have will your what when where which their there about would these "
    "other into more some time very than them only come over also back after first well even want any "
    "because most give our these day just know take people year good").split())
_CODE_WORTE = re.compile(r"\b(def|import|return|function|var|let|const|class|public|static|void|include|"
                         r"printf|print|echo|if|else|for|while|select|from|where|insert|update|param|"
                         r"Write-Host|Invoke|begin|end|local|then|elif|lambda)\b")


def _bigramme(text: str) -> dict:
    t = text.split()
    return {t[i]: math.log10(float(t[i + 1]) / 1000.0) for i in range(0, len(t), 2)}


_BI = {"en": _bigramme(_BI_EN), "de": _bigramme(_BI_DE)}
_BI_BODEN = {s: min(v.values()) - 1.2 for s, v in _BI.items()}
_UML = str.maketrans({"\u00e4": "ae", "\u00f6": "oe", "\u00fc": "ue", "\u00df": "ss"})


def buchstaben(text: str) -> str:
    """Nur a-z (Umlaute als ae/oe/ue/ss) - fuer Statistik."""
    t = str(text or "").lower().translate(_UML)
    return "".join(c for c in t if "a" <= c <= "z")


def chi2(text: str, sprache: str = "en") -> float:
    b = buchstaben(text)
    n = len(b)
    if n == 0:
        return 1e9
    tab = _EN if sprache == "en" else _DE
    z = Counter(b)
    return sum((z.get(c, 0) - n * p / 100.0) ** 2 / (n * p / 100.0) for c, p in tab.items())


def koinzidenz(text: str) -> float:
    """Koinzidenzindex: Englisch ~0,066, Deutsch ~0,076, zufaellig ~0,038."""
    b = buchstaben(text)
    n = len(b)
    if n < 2:
        return 0.0
    return sum(v * (v - 1) for v in Counter(b).values()) / (n * (n - 1))


def bigramm_wert(b: str, sprache: str = "en") -> float:
    tab, boden = _BI[sprache], _BI_BODEN[sprache]
    if len(b) < 2:
        return boden
    return sum(tab.get(b[i:i + 2], boden) for i in range(len(b) - 1)) / (len(b) - 1)


def entropie(daten: bytes) -> float:
    if not daten:
        return 0.0
    n = len(daten)
    return -sum((c / n) * math.log2(c / n) for c in Counter(daten).values())


def _als_text(daten: bytes) -> str | None:
    """bytes -> Text, wenn es (fast) sauberer Text ist; sonst None."""
    if not daten:
        return ""
    t = None
    if daten[:2] in (b"\xff\xfe", b"\xfe\xff"):
        try:
            t = daten.decode("utf-16")
        except UnicodeDecodeError:
            t = None
    if t is None:
        try:
            t = daten.decode("utf-8")
        except UnicodeDecodeError:
            t = daten.decode("latin-1")
    druckbar = sum(1 for c in t if c.isprintable() or c in "\r\n\t")
    return t if druckbar / max(1, len(t)) >= 0.9 else None


def lesbarkeit(daten: bytes | str) -> tuple[float, str]:
    """0..1: wie sehr sieht das nach echtem Klartext/Inhalt aus? -> (Wert, Begruendung)."""
    if isinstance(daten, (bytes, bytearray)):
        typ = dateityp(bytes(daten))
        if typ and typ["sicher"]:
            if typ["name"] in _CONTAINER:
                return 0.45, f"Datei erkannt: {typ['name']} (wird entpackt)"
            return 0.9, f"Datei erkannt: {typ['name']}"
        t = _als_text(bytes(daten))
        if t is None:
            return 0.05 * (1 - entropie(bytes(daten)) / 8.0), "Bin\u00e4rdaten"
    else:
        t = str(daten)
    t = t.strip()
    if not t:
        return 0.0, "leer"
    if len(t) < 3:
        return 0.05, "zu kurz"
    druckbar = sum(1 for c in t if c.isprintable() or c in "\r\n\t") / len(t)
    if druckbar < 0.85:
        return 0.1 * druckbar, "kaum druckbar"
    try:
        if t[0] in "{[" and len(t) > 2:
            json.loads(t)
            return 0.95, "g\u00fcltiges JSON"
    except ValueError:
        pass
    gruende = []
    woerter = re.findall(r"[a-z\u00e4\u00f6\u00fc\u00df]{2,}", t.lower())
    treffer = sum(1 for w in woerter if w in _WOERTER)
    abdeckung = treffer / max(1, len(woerter))
    b = buchstaben(t)
    nicht_leer = [c for c in t if not c.isspace()]
    buchst_anteil = sum(1 for c in nicht_leer if c.isalpha()) / max(1, len(nicht_leer))
    if len(b) >= 8:
        bi = max(bigramm_wert(b, "en"), bigramm_wert(b, "de"))
        fit = max(0.0, min(1.0, (bi + 3.6) / 1.6))       # ~ -3,6 Muell ... -2,0 sehr gut
    else:
        fit = 0.3
    leer = t.count(" ") / max(1, len(t))
    raum = 1.0 if 0.08 <= leer <= 0.3 else (0.5 if 0.03 <= leer <= 0.4 else 0.0)
    wert = 0.4 * abdeckung + 0.3 * fit + 0.15 * buchst_anteil + 0.15 * raum
    if abdeckung >= 0.3:
        gruende.append(f"{int(abdeckung * 100)} % bekannte W\u00f6rter")
    if re.search(r"\b(flag|ctf|htb|thm)\{[^}]{2,}\}", t, re.I):
        wert += 0.4
        gruende.append("Flagge gefunden")
    if re.search(r"https?://[^\s]{4,}", t):
        wert += 0.15
        gruende.append("Adresse")
    if len(_CODE_WORTE.findall(t)) >= 2:
        wert += 0.25
        gruende.append("Programmcode")
    if re.fullmatch(r"[\w.+-]+@[\w-]+\.[\w.]+", t):
        wert += 0.4
        gruende.append("E-Mail")
    return max(0.0, min(1.0, wert)), ", ".join(gruende) or ("Text" if wert > 0.4 else "unklar")


# ============================================================================================ Dateityp / Analyse
_MAGIE = [
    (b"\x89PNG\r\n\x1a\n", "PNG-Bild"), (b"\xff\xd8\xff", "JPEG-Bild"), (b"GIF87a", "GIF-Bild"), (b"GIF89a", "GIF-Bild"),
    (b"%PDF-", "PDF-Dokument"), (b"PK\x03\x04", "ZIP-Archiv (auch docx/xlsx/apk/jar)"), (b"\x1f\x8b", "gzip"),
    (b"BZh", "bzip2"), (b"\xfd7zXZ\x00", "xz"), (b"7z\xbc\xaf\x27\x1c", "7-Zip-Archiv"), (b"Rar!\x1a\x07", "RAR-Archiv"),
    (b"\x7fELF", "ELF-Programm (Linux)"), (b"MZ", "Windows-Programm (EXE/DLL)"), (b"\xca\xfe\xba\xbe", "Java-Klasse"),
    (b"SQLite format 3\x00", "SQLite-Datenbank"), (b"OggS", "Ogg-Audio"), (b"ID3", "MP3-Audio"),
    (b"RIFF", "RIFF (WAV/AVI/WebP)"), (b"\x1aE\xdf\xa3", "Matroska/WebM"),
    (b"Salted__", "OpenSSL-verschl\u00fcsselt (meist AES, braucht das Passwort)"),
    (b"-----BEGIN PGP MESSAGE", "PGP-verschl\u00fcsselte Nachricht"), (b"-----BEGIN ", "PEM-Block (Schl\u00fcssel/Zertifikat)"),
    (b"\x04\x22\x4d\x18", "LZ4"), (b"\x28\xb5\x2f\xfd", "Zstandard"), (b"wOFF", "Web-Schrift"), (b"\x00asm", "WebAssembly"),
]


def dateityp(daten: bytes) -> dict | None:
    for magie, name in _MAGIE:
        if daten.startswith(magie):
            sicher = len(magie) >= 3 or name == "gzip"
            if name.startswith("Windows") and (len(daten) >= 64 and b"PE\x00\x00" in daten[:1024]):
                sicher = True
            return {"name": name, "sicher": sicher}
    if len(daten) > 8 and daten[4:8] == b"ftyp":
        return {"name": "MP4/MOV-Video", "sicher": True}
    return None


_CONTAINER = {"gzip", "bzip2", "xz", "LZ4", "Zstandard"}
_HASHES = {32: "MD5 (oder NTLM)", 40: "SHA-1", 56: "SHA-224", 64: "SHA-256", 96: "SHA-384", 128: "SHA-512"}


def analysieren(daten: bytes) -> dict:
    """Steckbrief der Eingabe fuer die Anzeige und das Gehirn."""
    t = _als_text(daten)
    info: dict[str, Any] = {"groesse": len(daten), "entropie": round(entropie(daten), 3), "text": t is not None,
                            "dateityp": (dateityp(daten) or {}).get("name", "")}
    if t is not None:
        s = t.strip()
        info["zeichen"] = {
            "buchstaben": sum(c.isalpha() for c in s), "ziffern": sum(c.isdigit() for c in s),
            "leer": sum(c.isspace() for c in s), "sonst": sum(not (c.isalnum() or c.isspace()) for c in s)}
        info["koinzidenz"] = round(koinzidenz(s), 4)
        if re.fullmatch(r"[0-9a-fA-F]+", s) and len(s) in _HASHES:
            info["hash"] = _HASHES[len(s)]
        if re.fullmatch(r"\$2[aby]?\$\d\d\$[./A-Za-z0-9]{53}", s):
            info["hash"] = "bcrypt"
        if re.fullmatch(r"\$(1|5|6)\$[^$]+\$[./A-Za-z0-9]+", s):
            info["hash"] = {"1": "MD5-crypt", "5": "SHA-256-crypt", "6": "SHA-512-crypt"}[s[1]]
    info["einschaetzung"] = einschaetzen(daten, info)
    info["haeufigste"] = [[b, n] for b, n in Counter(daten).most_common(12)]
    verteilung = [0] * 16
    for b, n in Counter(daten).items():
        verteilung[b >> 4] += n
    info["verteilung"] = verteilung
    return info


def einschaetzen(daten: bytes, info: dict) -> str:
    if info.get("hash"):
        return (f"Sieht aus wie ein {info['hash']}-Hash. Hashes sind Einbahnstra\u00dfen: man kann sie nicht "
                "entschl\u00fcsseln, nur vergleichen.")
    if info.get("dateityp"):
        return f"Datei erkannt: {info['dateityp']}."
    e = info["entropie"]
    if not info["text"]:
        if e > 7.5 and len(daten) >= 64:
            return ("Sehr hohe Entropie ohne erkennbaren Aufbau: komprimiert, zuf\u00e4llig oder stark verschl\u00fcsselt "
                    "(z. B. AES). Echte moderne Verschl\u00fcsselung ist ohne Schl\u00fcssel nicht zu knacken.")
        return "Bin\u00e4rdaten \u2013 Nova probiert XOR, Kompression und Dateitypen."
    ic = info.get("koinzidenz", 0)
    z = info.get("zeichen", {})
    if z.get("buchstaben", 0) > 0.7 * max(1, sum(z.values()) - z.get("leer", 0)):
        if ic >= 0.06:
            return ("Buchstaben mit Sprach-Verteilung: Klartext, Verschiebung/Ersetzung (Caesar, einfache Ersetzung) "
                    "oder Umstellung (Gartenzaun).")
        if 0.03 <= ic < 0.055:
            return "Flache Buchstaben-Verteilung: vermutlich mehrfache Verschiebung (Vigen\u00e8re) oder Zufall."
    return "Text \u2013 Nova probiert Kodierungen, Ketten und klassische Chiffren."


# ============================================================================================ Kodierungen
class _Nein(Exception):
    """Verfahren passt nicht."""


def _s(daten: bytes) -> str:
    t = _als_text(daten)
    if t is None:
        raise _Nein()
    return t.strip()


def _b64_reparieren(s: str, url: bool = False) -> tuple[bytes, bool]:
    roh = re.sub(r"\s+", "", s)
    sauber = re.sub(r"[^A-Za-z0-9+/=_-]", "", roh)
    repariert = sauber != roh
    sauber = sauber.rstrip("=")
    if len(sauber) % 4 == 1:
        sauber, repariert = sauber[:-1], True
    sauber += "=" * (-len(sauber) % 4)
    if url or "-" in sauber or "_" in sauber:
        return base64.urlsafe_b64decode(sauber), repariert
    return base64.b64decode(sauber), repariert


def d_base64(daten: bytes) -> tuple[bytes, str]:
    s = _s(daten)
    kern = re.sub(r"\s+", "", s)
    if len(kern) < 8 or not re.fullmatch(r"[A-Za-z0-9+/=_-]+", kern):
        fremd = len(re.findall(r"[^A-Za-z0-9+/=_\-\s]", s))       # beschaedigt? hoechstens 3 % fremde Zeichen
        if len(kern) < 16 or fremd > 0.03 * len(kern) or not re.search(r"[A-Za-z0-9+/]{16}", s):
            raise _Nein()
    if re.fullmatch(r"[0-9a-fA-F]+", kern) or re.fullmatch(r"[01]+", kern) or re.fullmatch(r"[A-Za-z]+", kern):
        raise _Nein()                         # reines Hex/Binaer/Wort ist nicht Base64
    aus, repariert = _b64_reparieren(s)
    return aus, ("repariert" if repariert else "")


def d_base32(daten: bytes) -> tuple[bytes, str]:
    s = re.sub(r"\s+", "", _s(daten)).upper()
    if len(s) < 8 or not re.fullmatch(r"[A-Z2-7]+=*", s) or not re.search(r"[2-7]", s):
        raise _Nein()
    s = s.rstrip("=")
    return base64.b32decode(s + "=" * (-len(s) % 8)), ""


_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def d_base58(daten: bytes) -> tuple[bytes, str]:
    s = _s(daten)
    if (len(s) < 6 or not all(c in _B58 for c in s) or s.isalpha() or s.isdigit()
            or re.fullmatch(r"[0-9a-fA-F]+", s)):
        raise _Nein()
    n = 0
    for c in s:
        n = n * 58 + _B58.index(c)
    aus = n.to_bytes((n.bit_length() + 7) // 8, "big") if n else b""
    return b"\x00" * (len(s) - len(s.lstrip("1"))) + aus, ""


def d_base85(daten: bytes) -> tuple[bytes, str]:
    s = _s(daten)
    if s.startswith("<~") and s.endswith("~>"):
        return base64.a85decode(s, adobe=True), "Ascii85"
    kern = re.sub(r"\s+", "", s)
    if len(kern) < 10 or not re.fullmatch(r"[!-u]+", kern) or re.fullmatch(r"[A-Za-z0-9+/=]+", kern):
        raise _Nein()
    try:
        return base64.a85decode(kern), "Ascii85"
    except ValueError:
        return base64.b85decode(kern), "Base85"


def d_hex(daten: bytes) -> tuple[bytes, str]:
    s = _s(daten)
    kern = re.sub(r"(0x|\\x|%|[\s:,;\-])", "", s, flags=re.I)
    if len(kern) < 4 or not re.fullmatch(r"[0-9a-fA-F]+", kern):
        raise _Nein()
    notiz = ""
    if len(kern) % 2:
        kern, notiz = kern[:-1], "besch\u00e4digt: letzte Ziffer fehlte"
    return binascii.unhexlify(kern), notiz


def d_binaer(daten: bytes) -> tuple[bytes, str]:
    s = _s(daten)
    kern = re.sub(r"\s+", "", s)
    if len(kern) < 8 or not re.fullmatch(r"[01]+", kern):
        raise _Nein()
    gruppen = s.split()
    breite = 7 if gruppen and all(len(g) == 7 for g in gruppen) else 8
    rest = len(kern) % breite
    notiz = f"besch\u00e4digt: {rest} Bit \u00fcbrig" if rest else ""
    kern = kern[: len(kern) - rest]
    return bytes(int(kern[i:i + breite], 2) for i in range(0, len(kern), breite)), notiz


def d_oktal(daten: bytes) -> tuple[bytes, str]:
    s = _s(daten)
    teile = [t for t in re.split(r"[\s,\\]+", s) if t]
    if len(teile) < 3 or not all(re.fullmatch(r"[0-7]{2,3}", t) for t in teile):
        raise _Nein()
    werte = [int(t, 8) for t in teile]
    if max(werte) > 255:
        raise _Nein()
    return bytes(werte), ""


def d_dezimal(daten: bytes) -> tuple[bytes, str]:
    s = _s(daten)
    teile = [t for t in re.split(r"[\s,;]+", s) if t]
    if len(teile) < 3 or not all(t.isdigit() for t in teile):
        raise _Nein()
    werte = [int(t) for t in teile]
    if max(werte) > 255:
        if max(werte) <= 0x10FFFF:
            return "".join(chr(w) for w in werte).encode("utf-8"), "Unicode-Zeichennummern"
        raise _Nein()
    return bytes(werte), ""


_MORSE = {".-": "A", "-...": "B", "-.-.": "C", "-..": "D", ".": "E", "..-.": "F", "--.": "G", "....": "H", "..": "I",
          ".---": "J", "-.-": "K", ".-..": "L", "--": "M", "-.": "N", "---": "O", ".--.": "P", "--.-": "Q", ".-.": "R",
          "...": "S", "-": "T", "..-": "U", "...-": "V", ".--": "W", "-..-": "X", "-.--": "Y", "--..": "Z",
          "-----": "0", ".----": "1", "..---": "2", "...--": "3", "....-": "4", ".....": "5", "-....": "6",
          "--...": "7", "---..": "8", "----.": "9", ".-.-.-": ".", "--..--": ",", "..--..": "?", "-.-.--": "!",
          "-..-.": "/", ".--.-.": "@", "---...": ":", "-...-": "=", ".-.-.": "+", "-....-": "-", ".-..-.": '"',
          ".----.": "'", "-.--.": "(", "-.--.-": ")", ".-...": "&", "..--.-": "_", ".--.-": "\u00c4",
          "---.": "\u00d6", "..--": "\u00dc", "...--..": "\u00df"}


def d_morse(daten: bytes) -> tuple[bytes, str]:
    s = _s(daten).replace("_", "-").replace("\u2022", ".").replace("\u2013", "-").replace("\u2014", "-")
    if len(s) < 3 or not re.fullmatch(r"[.\-/|\s]+", s) or s.count(".") + s.count("-") < 3:
        raise _Nein()
    woerter = re.split(r"\s*[/|]\s*|\s{3,}", s.strip())
    aus, unbekannt = [], 0
    for w in woerter:
        zeichen = []
        for z in w.split():
            if z in _MORSE:
                zeichen.append(_MORSE[z])
            else:
                zeichen.append("?")
                unbekannt += 1
        aus.append("".join(zeichen))
    return " ".join(aus).encode("utf-8"), (f"{unbekannt} unbekannte Zeichen" if unbekannt else "")


def d_url(daten: bytes) -> tuple[bytes, str]:
    s = _s(daten)
    if not re.search(r"%[0-9A-Fa-f]{2}", s):
        raise _Nein()
    return urllib.parse.unquote_to_bytes(s.replace("+", " ")), ""


def d_html(daten: bytes) -> tuple[bytes, str]:
    s = _s(daten)
    if not re.search(r"&(#\d+|#x[0-9a-fA-F]+|[a-zA-Z]{2,8});", s):
        raise _Nein()
    return html.unescape(s).encode("utf-8"), ""


def d_escapes(daten: bytes) -> tuple[bytes, str]:
    s = _s(daten)
    if not re.search(r"\\(u[0-9a-fA-F]{4}|x[0-9a-fA-F]{2}|[0-7]{3}|U[0-9a-fA-F]{8})", s):
        raise _Nein()
    if re.search(r"\\x[0-9a-fA-F]{2}", s) and not re.search(r"\\u[0-9a-fA-F]{4}", s):
        roh = re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), s)
        return roh.encode("latin-1", "replace"), ""
    return codecs.decode(s.encode("latin-1", "backslashreplace"), "unicode_escape").encode("utf-8", "replace"), ""


def d_quoted_printable(daten: bytes) -> tuple[bytes, str]:
    s = _s(daten)
    if len(re.findall(r"=[0-9A-F]{2}", s)) < 2:
        raise _Nein()
    return quopri.decodestring(s.encode("latin-1", "replace")), ""


def d_uu(daten: bytes) -> tuple[bytes, str]:
    s = _s(daten)
    m = re.search(r"begin [0-7]{3} \S+\r?\n(.*?)\r?\n`?\r?\nend", s, re.S)
    if not m:
        raise _Nein()
    return b"".join(binascii.a2b_uu(z) for z in m.group(1).splitlines() if z), ""


def d_jwt(daten: bytes) -> tuple[bytes, str]:
    s = _s(daten)
    m = re.fullmatch(r"([A-Za-z0-9_-]{8,})\.([A-Za-z0-9_-]{8,})\.([A-Za-z0-9_-]*)", s)
    if not m:
        raise _Nein()
    kopf, _r = _b64_reparieren(m.group(1), url=True)
    inhalt, _r = _b64_reparieren(m.group(2), url=True)
    try:
        aus = {"kopf": json.loads(kopf), "inhalt": json.loads(inhalt), "signatur_vorhanden": bool(m.group(3))}
    except ValueError:
        raise _Nein() from None
    return json.dumps(aus, ensure_ascii=False, indent=1).encode("utf-8"), "JWT (Signatur nicht gepr\u00fcft)"


def d_punycode(daten: bytes) -> tuple[bytes, str]:
    s = _s(daten)
    if "xn--" not in s.lower():
        raise _Nein()
    return ".".join(t.encode("ascii").decode("idna") if t.lower().startswith("xn--") else t
                    for t in s.split(".")).encode("utf-8"), ""


def d_utf16(daten: bytes) -> tuple[bytes, str]:
    if len(daten) < 4 or daten[1::2].count(0) < 0.7 * (len(daten) // 2):
        raise _Nein()
    return daten.decode("utf-16-le", "replace").encode("utf-8"), "UTF-16 (z. B. PowerShell)"


def d_bacon(daten: bytes) -> tuple[bytes, str]:
    s = re.sub(r"\s+", "", _s(daten)).upper()
    if len(s) < 10 or len(s) % 5 or not re.fullmatch(r"[AB]+", s):
        raise _Nein()
    aus = []
    for i in range(0, len(s), 5):
        n = int(s[i:i + 5].replace("A", "0").replace("B", "1"), 2)
        aus.append(chr(ord("A") + n) if n < 26 else "?")
    return "".join(aus).encode(), ""


def _entpacken(objekt, daten: bytes) -> tuple[bytes, str]:
    try:
        aus = objekt.decompress(daten, MAX_AUSGABE)
    except Exception as exc:  # noqa: BLE001
        raise _Nein() from exc
    if not aus:
        raise _Nein()
    fertig = getattr(objekt, "eof", True)
    return aus, ("" if fertig else "besch\u00e4digt/abgeschnitten: so viel wie m\u00f6glich entpackt")


def d_gzip(daten: bytes) -> tuple[bytes, str]:
    if not daten.startswith(b"\x1f\x8b"):
        raise _Nein()
    return _entpacken(zlib.decompressobj(16 + zlib.MAX_WBITS), daten)


def d_zlib(daten: bytes) -> tuple[bytes, str]:
    if len(daten) < 3 or daten[0] != 0x78 or daten[1] not in (0x01, 0x5E, 0x9C, 0xDA):
        raise _Nein()
    return _entpacken(zlib.decompressobj(), daten)


def d_deflate(daten: bytes) -> tuple[bytes, str]:
    if len(daten) < 8 or entropie(daten) < 5.0:
        raise _Nein()
    aus, notiz = _entpacken(zlib.decompressobj(-zlib.MAX_WBITS), daten)
    if len(aus) < 4:
        raise _Nein()
    return aus, notiz


def d_bz2(daten: bytes) -> tuple[bytes, str]:
    if not daten.startswith(b"BZh"):
        raise _Nein()
    return _entpacken(bz2.BZ2Decompressor(), daten)


def d_xz(daten: bytes) -> tuple[bytes, str]:
    if not (daten.startswith(b"\xfd7zXZ\x00") or daten[:3] == b"\x5d\x00\x00"):
        raise _Nein()
    return _entpacken(lzma.LZMADecompressor(), daten)


def brainfuck(code: str, eingabe: bytes = b"", max_schritte: int = 3_000_000) -> bytes:
    """Brainfuck sicher ausfuehren: nur das Band, keine Ein-/Ausgabe nach aussen, Schrittgrenze."""
    prog = [c for c in code if c in "+-<>[].,"]
    sprung, stapel = {}, []
    for i, c in enumerate(prog):
        if c == "[":
            stapel.append(i)
        elif c == "]":
            if not stapel:
                raise _Nein()
            j = stapel.pop()
            sprung[i], sprung[j] = j, i
    if stapel:
        raise _Nein()
    band, zeiger, pc, aus, ein, schritte = bytearray(30000), 0, 0, bytearray(), 0, 0
    while pc < len(prog):
        schritte += 1
        if schritte > max_schritte:
            break
        c = prog[pc]
        if c == "+":
            band[zeiger] = (band[zeiger] + 1) & 255
        elif c == "-":
            band[zeiger] = (band[zeiger] - 1) & 255
        elif c == ">":
            zeiger = (zeiger + 1) % 30000
        elif c == "<":
            zeiger = (zeiger - 1) % 30000
        elif c == ".":
            aus.append(band[zeiger])
            if len(aus) > 100_000:
                break
        elif c == ",":
            band[zeiger] = eingabe[ein] if ein < len(eingabe) else 0
            ein += 1
        elif c == "[" and band[zeiger] == 0:
            pc = sprung[pc]
        elif c == "]" and band[zeiger] != 0:
            pc = sprung[pc]
        pc += 1
    return bytes(aus)


def d_brainfuck(daten: bytes) -> tuple[bytes, str]:
    kern = re.sub(r"\s+", "", _s(daten))
    if len(kern) < 10 or not re.fullmatch(r"[+\-<>\[\].,]+", kern) or "." not in kern:
        raise _Nein()
    aus = brainfuck(kern)
    if not aus:
        raise _Nein()
    return aus, "Brainfuck ausgef\u00fchrt (sicher, begrenzt)"


# ============================================================================================ Klassische Chiffren
def _verschieben(t: str, n: int) -> str:
    aus = []
    for c in t:
        if "a" <= c <= "z":
            aus.append(chr((ord(c) - 97 + n) % 26 + 97))
        elif "A" <= c <= "Z":
            aus.append(chr((ord(c) - 65 + n) % 26 + 65))
        else:
            aus.append(c)
    return "".join(aus)


def _buchst_text(daten: bytes, mindest: float = 0.6, laenge: int = 8) -> str:
    t = _s(daten)
    nl = [c for c in t if not c.isspace()]
    if len(buchstaben(t)) < laenge or sum(c.isalpha() for c in nl) < mindest * max(1, len(nl)):
        raise _Nein()
    return t


def _sprach_wert(t: str) -> float:
    b = buchstaben(t)
    return max(bigramm_wert(b, "en"), bigramm_wert(b, "de")) + 2.0 * lesbarkeit(t)[0]


def c_caesar(daten: bytes) -> tuple[bytes, str]:
    t = _buchst_text(daten)
    bester = max(range(1, 26), key=lambda n: _sprach_wert(_verschieben(t, -n)))
    return _verschieben(t, -bester).encode(), f"Verschiebung um {bester} (ROT{bester})"


def c_rot47(daten: bytes) -> tuple[bytes, str]:
    t = _s(daten)
    if len(t) < 6 or sum(33 <= ord(c) <= 126 for c in t) < 0.8 * len(t):
        raise _Nein()
    return "".join(chr(33 + (ord(c) + 14) % 94) if 33 <= ord(c) <= 126 else c for c in t).encode(), ""


def c_atbash(daten: bytes) -> tuple[bytes, str]:
    t = _buchst_text(daten)
    return "".join(chr(219 - ord(c)) if "a" <= c <= "z" else chr(155 - ord(c)) if "A" <= c <= "Z" else c
                   for c in t).encode(), ""


def c_umgedreht(daten: bytes) -> tuple[bytes, str]:
    t = _s(daten)
    if len(t) < 6:
        raise _Nein()
    return t[::-1].encode("utf-8"), ""


def _affin(t: str, a: int, b: int) -> str:
    inv = pow(a, -1, 26)
    return "".join(chr((inv * (ord(c) - 97 - b)) % 26 + 97) if "a" <= c <= "z"
                   else chr((inv * (ord(c) - 65 - b)) % 26 + 65) if "A" <= c <= "Z" else c for c in t)


def c_affin(daten: bytes) -> tuple[bytes, str]:
    t = _buchst_text(daten, laenge=12)
    beste = max(((a, b) for a in (3, 5, 7, 9, 11, 15, 17, 19, 21, 23, 25) for b in range(26)),
                key=lambda ab: _sprach_wert(_affin(t, *ab)))
    return _affin(t, *beste).encode(), f"Affin a={beste[0]}, b={beste[1]}"


def _beste_verschiebung(spalte: str) -> int:
    return min(range(26), key=lambda n: min(chi2(_verschieben(spalte, -n), "en"),
                                            chi2(_verschieben(spalte, -n), "de")))


def vigenere_entschluesseln(t: str, schluessel: str) -> str:
    k = [ord(c) - 97 for c in buchstaben(schluessel)]
    if not k:
        return t
    aus, i = [], 0
    for c in t:
        if c.isascii() and c.isalpha():
            aus.append(_verschieben(c, -k[i % len(k)]))
            i += 1
        else:
            aus.append(c)
    return "".join(aus)


def _vig_feinschliff(t: str, schluessel: str) -> str:
    """Jede Schluesselstelle einzeln: die Verschiebung mit dem besten Gesamtbild (Bigramme) nehmen."""
    k = list(schluessel)
    besser = True
    runden = 0
    while besser and runden < 3:
        besser, runden = False, runden + 1
        for i in range(len(k)):
            alt = k[i]

            def bewertung(z, i=i):
                k[i] = z
                b = buchstaben(vigenere_entschluesseln(t, "".join(k)))
                return max(bigramm_wert(b, "en"), bigramm_wert(b, "de"))
            bestes = max(string.ascii_lowercase, key=bewertung)
            k[i] = bestes
            besser = besser or bestes != alt
    return "".join(k)


def c_vigenere(daten: bytes) -> tuple[bytes, str]:
    t = _buchst_text(daten, laenge=30)
    b = "".join(c.lower() for c in t if c.isascii() and c.isalpha())
    kandidaten = []
    for laenge in range(2, min(20, len(b) // 6) + 1):
        ic = sum(koinzidenz(b[i::laenge]) for i in range(laenge)) / laenge
        kandidaten.append((ic, laenge))
    kandidaten.sort(reverse=True)
    bestes, wert = None, -1e9
    gesehen = set()
    for _ic, laenge in kandidaten[:4]:
        schluessel = "".join(chr(97 + _beste_verschiebung(b[i::laenge])) for i in range(laenge))
        for p in range(1, laenge):                 # Wiederholung im Schluessel (abab) -> kuerzeste Periode
            if laenge % p == 0 and schluessel[:p] * (laenge // p) == schluessel:
                schluessel = schluessel[:p]
                break
        if schluessel in gesehen:
            continue
        gesehen.add(schluessel)
        schluessel = _vig_feinschliff(t, schluessel)
        for p in range(1, len(schluessel)):        # nach dem Feinschliff nochmal: NOVANOVA -> NOVA
            if len(schluessel) % p == 0 and schluessel[:p] * (len(schluessel) // p) == schluessel:
                schluessel = schluessel[:p]
                break
        klar = vigenere_entschluesseln(t, schluessel)
        w = _sprach_wert(klar)
        if w > wert:
            bestes, wert = (klar, schluessel), w
    if bestes is None:
        raise _Nein()
    return bestes[0].encode(), f"Vigen\u00e8re, Schl\u00fcssel \u201e{bestes[1].upper()}\u201c"


def gartenzaun(t: str, schienen: int) -> str:
    n = len(t)
    muster = list(range(schienen)) + list(range(schienen - 2, 0, -1))
    reihen = [muster[i % len(muster)] for i in range(n)]
    zaehl = Counter(reihen)
    teile, pos = {}, 0
    for r in range(schienen):
        teile[r] = list(t[pos:pos + zaehl[r]])
        pos += zaehl[r]
    return "".join(teile[r].pop(0) for r in reihen)


def c_gartenzaun(daten: bytes) -> tuple[bytes, str]:
    t = _s(daten)
    if len(t) < 10:
        raise _Nein()
    bestes = max(((gartenzaun(t, r), r) for r in range(2, min(10, len(t) // 2))), key=lambda x: lesbarkeit(x[0])[0])
    return bestes[0].encode("utf-8"), f"Gartenzaun mit {bestes[1]} Schienen"


def c_ersetzung(daten: bytes, budget_s: float = 1.2, seed: int = 7) -> tuple[bytes, str]:
    """Einfache Ersetzung per Bergsteigen (Bigramme + Woerter) - braucht ~60+ Buchstaben."""
    t = _buchst_text(daten, laenge=60)
    if not 0.055 <= koinzidenz(t) <= 0.09:
        raise _Nein()
    b = buchstaben(t)
    rnd = random.Random(seed)
    bester_text, bester_wert, bester_schl = t, -1e9, ""
    ende = time.monotonic() + budget_s
    for sprache in ("en", "de"):
        tab = _EN if sprache == "en" else _DE
        reihe_klar = sorted(tab, key=tab.get, reverse=True)
        reihe_geheim = [c for c, _n in Counter(b).most_common()] + [c for c in string.ascii_lowercase if c not in b]
        schl = dict(zip(reihe_geheim, reihe_klar))

        def wert(s, _spr=sprache):
            return bigramm_wert("".join(s.get(c, c) for c in b), _spr)

        aktuell = wert(schl)
        runden = 0
        while time.monotonic() < ende and runden < 6:
            runden += 1
            verbessert = True
            while verbessert and time.monotonic() < ende:
                verbessert = False
                buch = list(string.ascii_lowercase)
                rnd.shuffle(buch)
                for i in range(26):
                    for j in range(i + 1, 26):
                        x, y = buch[i], buch[j]
                        schl[x], schl[y] = schl[y], schl[x]
                        w = wert(schl)
                        if w > aktuell:
                            aktuell, verbessert = w, True
                        else:
                            schl[x], schl[y] = schl[y], schl[x]
            klar = "".join((schl.get(c.lower(), c.lower()).upper() if c.isupper() else schl.get(c, c))
                           if c.isascii() and c.isalpha() else c for c in t)
            gesamt = aktuell + 2.0 * lesbarkeit(klar)[0]
            if gesamt > bester_wert:
                bester_text, bester_wert = klar, gesamt
                bester_schl = "".join(schl.get(c, "?") for c in string.ascii_lowercase)
            for _ in range(3):                      # neu wuerfeln fuer die naechste Runde
                x, y = rnd.sample(string.ascii_lowercase, 2)
                schl[x], schl[y] = schl[y], schl[x]
            aktuell = wert(schl)
        if time.monotonic() >= ende:
            break
    bester_text, bester_schl = _ersetzung_woerter(t, bester_schl, ende + 0.8)
    return bester_text.encode(), f"Einfache Ersetzung (abc\u2026 \u2192 {bester_schl[:26]})"


def _ersetzung_anwenden(t: str, schl: dict) -> str:
    return "".join((schl.get(c.lower(), c.lower()).upper() if c.isupper() else schl.get(c, c))
                   if c.isascii() and c.isalpha() else c for c in t)


def _ersetzung_woerter(t: str, alphabet: str, ende: float) -> tuple[str, str]:
    """Feinschliff: Tausche behalten, die mehr bekannte Woerter ergeben (Bigramme als Gleichstand-Entscheider)."""
    if len(alphabet) != 26:
        return _ersetzung_anwenden(t, {}), alphabet
    schl = {string.ascii_lowercase[i]: alphabet[i] for i in range(26)}

    def wert():
        klar = _ersetzung_anwenden(t, schl)
        woerter = re.findall(r"[a-z]{2,}", klar.lower())
        treffer = sum(len(w) for w in woerter if w in _WOERTER)
        return treffer / max(1, sum(len(w) for w in woerter)) + 0.05 * max(
            bigramm_wert(buchstaben(klar), "en"), bigramm_wert(buchstaben(klar), "de"))
    aktuell = wert()
    besser = True
    while besser and time.monotonic() < ende:
        besser = False
        for i in range(26):
            for j in range(i + 1, 26):
                x, y = string.ascii_lowercase[i], string.ascii_lowercase[j]
                schl[x], schl[y] = schl[y], schl[x]
                w = wert()
                if w > aktuell + 1e-9:
                    aktuell, besser = w, True
                else:
                    schl[x], schl[y] = schl[y], schl[x]
            if time.monotonic() >= ende:
                break
    return _ersetzung_anwenden(t, schl), "".join(schl[c] for c in string.ascii_lowercase)


def _xor(daten: bytes, schluessel: bytes) -> bytes:
    return bytes(b ^ schluessel[i % len(schluessel)] for i, b in enumerate(daten))


def _text_wert_bytes(d: bytes) -> float:
    druckbar = sum(32 <= b < 127 or b in (9, 10, 13) for b in d) / max(1, len(d))
    if druckbar < 0.9:
        return druckbar - 1
    buchst = sum(65 <= b <= 90 or 97 <= b <= 122 or b == 32 for b in d) / max(1, len(d))
    return druckbar + buchst + max(bigramm_wert(buchstaben(d.decode("latin-1")), "en"),
                                   bigramm_wert(buchstaben(d.decode("latin-1")), "de")) / 4


def c_xor1(daten: bytes) -> tuple[bytes, str]:
    if len(daten) < 6 or (_als_text(daten) is not None and lesbarkeit(daten)[0] >= 0.35):
        raise _Nein()
    bester = max(range(1, 256), key=lambda k: _text_wert_bytes(_xor(daten, bytes([k]))))
    aus = _xor(daten, bytes([bester]))
    if sum(32 <= b < 127 or b in (9, 10, 13) for b in aus) < 0.9 * len(aus):
        raise _Nein()
    return aus, f"XOR mit 0x{bester:02x}"


def _hamming(a: bytes, b: bytes) -> int:
    return sum(bin(x ^ y).count("1") for x, y in zip(a, b))


def c_xor_schluessel(daten: bytes) -> tuple[bytes, str]:
    if len(daten) < 32 or (_als_text(daten) is not None and lesbarkeit(daten)[0] >= 0.35):
        raise _Nein()
    laengen = []
    for k in range(2, min(40, len(daten) // 4) + 1):
        bloecke = [daten[i * k:(i + 1) * k] for i in range(min(6, len(daten) // k))]
        if len(bloecke) < 2:
            continue
        paare = [(bloecke[i], bloecke[j]) for i in range(len(bloecke)) for j in range(i + 1, len(bloecke))]
        laengen.append((sum(_hamming(a, b) for a, b in paare) / (len(paare) * k), k))
    laengen.sort()
    bestes, wert = None, -1e9
    for _a, k in laengen[:4]:
        schluessel = bytes(max(range(256), key=lambda x, s=daten[i::k]: _text_wert_bytes(_xor(s, bytes([x]))))
                           for i in range(k))
        for p in range(1, k):                      # Wiederholung im Schluessel -> kuerzeste Periode
            if k % p == 0 and schluessel == schluessel[:p] * (k // p):
                schluessel = schluessel[:p]
                break
        aus = _xor(daten, schluessel)
        w = _text_wert_bytes(aus)
        if w > wert:
            bestes, wert = (aus, schluessel), w
    if bestes is None or wert < 0.5:
        raise _Nein()
    s = bestes[1]
    zeig = s.decode("latin-1") if all(32 <= x < 127 for x in s) else s.hex()
    return bestes[0], f"XOR mit Schl\u00fcssel \u201e{zeig}\u201c ({len(s)} Bytes)"


# ============================================================================================ Verfahren-Liste
@dataclass(frozen=True)
class Verfahren:
    id: str
    name: str
    fn: Callable[[bytes], tuple[bytes, str]]
    art: str = "kodierung"           # kodierung | kompression | chiffre | code
    teuer: bool = False


VERFAHREN: list[Verfahren] = [
    Verfahren("gzip", "gzip entpacken", d_gzip, "kompression"),
    Verfahren("zlib", "zlib entpacken", d_zlib, "kompression"),
    Verfahren("bz2", "bzip2 entpacken", d_bz2, "kompression"),
    Verfahren("xz", "xz/LZMA entpacken", d_xz, "kompression"),
    Verfahren("jwt", "JWT lesen", d_jwt),
    Verfahren("base64", "Base64", d_base64),
    Verfahren("hex", "Hex", d_hex),
    Verfahren("binaer", "Bin\u00e4r", d_binaer),
    Verfahren("base32", "Base32", d_base32),
    Verfahren("base58", "Base58", d_base58),
    Verfahren("base85", "Base85/Ascii85", d_base85),
    Verfahren("oktal", "Oktal", d_oktal),
    Verfahren("dezimal", "Dezimal-Bytes", d_dezimal),
    Verfahren("morse", "Morse", d_morse),
    Verfahren("url", "URL-Kodierung", d_url),
    Verfahren("html", "HTML-Entities", d_html),
    Verfahren("escapes", "Escape-Sequenzen", d_escapes),
    Verfahren("qp", "Quoted-Printable", d_quoted_printable),
    Verfahren("uu", "UUencode", d_uu),
    Verfahren("punycode", "Punycode", d_punycode),
    Verfahren("utf16", "UTF-16", d_utf16),
    Verfahren("bacon", "Bacon-Chiffre", d_bacon, "chiffre"),
    Verfahren("brainfuck", "Brainfuck", d_brainfuck, "code"),
    Verfahren("deflate", "Deflate (roh)", d_deflate, "kompression"),
    Verfahren("caesar", "Caesar/ROT", c_caesar, "chiffre"),
    Verfahren("atbash", "Atbash", c_atbash, "chiffre"),
    Verfahren("rot47", "ROT47", c_rot47, "chiffre"),
    Verfahren("umgedreht", "R\u00fcckw\u00e4rts", c_umgedreht, "chiffre"),
    Verfahren("vigenere", "Vigen\u00e8re", c_vigenere, "chiffre", True),
    Verfahren("affin", "Affin", c_affin, "chiffre", True),
    Verfahren("gartenzaun", "Gartenzaun", c_gartenzaun, "chiffre", True),
    Verfahren("xor1", "XOR (1 Byte)", c_xor1, "chiffre", True),
    Verfahren("xor", "XOR (Schl\u00fcssel)", c_xor_schluessel, "chiffre", True),
    Verfahren("ersetzung", "Einfache Ersetzung", c_ersetzung, "chiffre", True),
]
NACH_ID = {v.id: v for v in VERFAHREN}
# Geschaetzte Loesungen (Bergsteigen/Statistik) verlieren bei Gleichstand gegen exakte (z. B. ROT13 als Caesar).
_UNSCHAERFE = {"ersetzung": 0.06, "vigenere": 0.02, "affin": 0.02, "gartenzaun": 0.02, "xor": 0.01}


# ============================================================================================ Ketten-Suche
@dataclass
class Kandidat:
    daten: bytes
    kette: list = field(default_factory=list)      # [{"id", "name", "notiz"}]
    wert: float = 0.0
    grund: str = ""

    def anzeige(self) -> dict:
        t = _als_text(self.daten)
        typ = dateityp(self.daten)
        return {"kette": self.kette, "wert": round(self.wert, 3), "grund": self.grund,
                "text": (t[:20000] if t is not None else ""), "groesse": len(self.daten),
                "binaer": t is None, "hex": self.daten[:256].hex(" ") if t is None else "",
                "dateityp": (typ or {}).get("name", "")}


def vorschau(daten: bytes) -> str:
    t = _als_text(daten)
    if t is None:
        return daten[:24].hex(" ") + (" \u2026" if len(daten) > 24 else "")
    t = re.sub(r"\s+", " ", t)
    return t[:VORSCHAU] + ("\u2026" if len(t) > VORSCHAU else "")


def entschluesseln(eingabe: bytes | str, *, budget_s: float = BUDGET_S, max_tiefe: int = MAX_TIEFE,
                   melde: Callable[[dict], None] | None = None, abbruch: threading.Event | None = None,
                   uhr: Callable[[], float] = time.monotonic, nur: list[str] | None = None,
                   nachlauf_s: float = 0.35) -> dict:
    """Bestensuche ueber alle Verfahren (auch verschachtelt). -> {analyse, kandidaten[], versuche, dauer}.

    Reihenfolge: erst die billigen Verfahren (Kodierungen, Kompression, einfache Verschiebungen) fuer alle
    vielversprechenden Stufen, die teuren (Vigenere, Ersetzung, XOR-Suche ...) danach. Je Kette hoechstens
    eine klassische Chiffre (verschachtelte Chiffren erzeugen sonst "lesbaren" Unsinn). Steht ein klarer
    Treffer (>= 0,8) da, wird noch nachlauf_s weitergesucht und dann aufgehoert."""
    daten = eingabe.encode("utf-8") if isinstance(eingabe, str) else bytes(eingabe)
    daten = daten[:MAX_EINGABE]
    start = uhr()

    def sag(e: dict) -> None:
        if melde is not None:
            try:
                melde({"t": round(uhr() - start, 3), **e})
            except Exception:  # noqa: BLE001 - Anzeige darf nie die Suche stoppen
                pass

    analyse = analysieren(daten)
    sag({"art": "analyse", "analyse": analyse})
    w0, g0 = lesbarkeit(daten)
    wurzel = Kandidat(daten, [], w0, g0)
    ergebnisse = [wurzel]
    gesehen = {hashlib.sha1(daten).digest()}
    schlange: list = []
    zaehler = [0]
    verfahren = [v for v in VERFAHREN if not nur or v.id in nur]
    billig = [v for v in verfahren if not v.teuer]
    teuer = [v for v in verfahren if v.teuer]

    def einreihen(k: Kandidat, tiefe: int) -> None:
        zaehler[0] += 1
        heapq.heappush(schlange, (-(k.wert + 1.0), tiefe, zaehler[0], 0, k))   # billige Runde zuerst
        zaehler[0] += 1
        heapq.heappush(schlange, (-(k.wert - 0.2), tiefe, zaehler[0], 1, k))   # teure Runde spaeter

    einreihen(wurzel, 0)
    versuche = 0
    treffer_seit = None
    while schlange:
        if abbruch is not None and abbruch.is_set():
            sag({"art": "info", "text": "abgebrochen"})
            break
        if uhr() - start > budget_s:
            sag({"art": "info", "text": f"Zeitbudget {budget_s:.0f} s erreicht"})
            break
        if treffer_seit is not None and uhr() - treffer_seit > nachlauf_s:
            break
        _neg, tiefe, _z, runde, knoten = heapq.heappop(schlange)
        if tiefe >= max_tiefe or knoten.wert >= 0.97:
            continue
        chiffren = sum(1 for k in knoten.kette if NACH_ID.get(k["id"]) and NACH_ID[k["id"]].art == "chiffre")
        liste = billig if runde == 0 else teuer
        if runde == 1 and (tiefe > 2 or knoten.wert >= 0.75):
            continue
        for v in liste:
            if (abbruch is not None and abbruch.is_set()) or uhr() - start > budget_s:
                break
            if v.art == "chiffre" and chiffren >= 1:
                continue
            if knoten.kette and knoten.kette[-1]["id"] == v.id:
                continue
            versuche += 1
            try:
                aus, notiz = v.fn(knoten.daten)
            except _Nein:
                continue
            except Exception as exc:  # noqa: BLE001 - kaputte Daten: Verfahren passt eben nicht
                sag({"art": "versuch", "verfahren": v.name, "ok": False, "tiefe": tiefe + 1, "fehler": str(exc)[:80]})
                continue
            if not aus or aus == knoten.daten or len(aus) > MAX_AUSGABE:
                continue
            h = hashlib.sha1(aus).digest()
            if h in gesehen:
                continue
            gesehen.add(h)
            wert, grund = lesbarkeit(aus)
            if v.art == "chiffre" and wert < knoten.wert + 0.1:
                wert -= 0.15                         # Chiffre ohne klaren Gewinn: eher Zufall
            wert -= _UNSCHAERFE.get(v.id, 0.0)       # geschaetzte Loesungen verlieren gegen exakte
            kette = knoten.kette + [{"id": v.id, "name": v.name, "notiz": notiz}]
            kind = Kandidat(aus, kette, max(0.0, wert - 0.02 * (len(kette) - 1)), grund)
            ergebnisse.append(kind)
            sag({"art": "versuch", "verfahren": v.name, "ok": True, "tiefe": tiefe + 1, "wert": round(kind.wert, 3),
                 "grund": grund, "vorschau": vorschau(aus), "notiz": notiz, "kette": [k["name"] for k in kette],
                 "groesse": len(aus)})
            if kind.wert >= 0.75:
                sag({"art": "treffer", "verfahren": v.name, "wert": round(kind.wert, 3), "vorschau": vorschau(aus),
                     "kette": [k["name"] for k in kette]})
            if kind.wert >= 0.8 and treffer_seit is None:
                treffer_seit = uhr()
            einreihen(kind, tiefe + 1)
    ergebnisse.sort(key=lambda k: k.wert, reverse=True)
    beste = [k for k in ergebnisse if k.kette][:MAX_KANDIDATEN]
    if w0 >= 0.6 and (not beste or beste[0].wert < w0):
        beste.insert(0, wurzel)
    dauer = round(uhr() - start, 3)
    sag({"art": "fertig", "dauer": dauer, "versuche": versuche,
         "bestes": (beste[0].anzeige()["kette"] if beste else [])})
    return {"analyse": analyse, "kandidaten": [k.anzeige() for k in beste], "versuche": versuche, "dauer": dauer}


def mit_schluessel(eingabe: bytes | str, verfahren: str, schluessel: str = "") -> dict:
    """Ein Verfahren mit bekanntem/vermutetem Schluessel (vom Menschen oder vom Gehirn)."""
    daten = eingabe.encode("utf-8") if isinstance(eingabe, str) else bytes(eingabe)
    v = str(verfahren or "").strip().lower().replace("\u00e8", "e")
    k = str(schluessel or "")
    text = daten.decode("utf-8", "replace")
    if v == "vigenere":
        aus = vigenere_entschluesseln(text, k).encode()
    elif v == "xor":
        kb = bytes.fromhex(k[2:]) if k.lower().startswith("0x") else k.encode("utf-8")
        if not kb:
            raise ValueError("Schl\u00fcssel fehlt")
        aus = _xor(daten, kb)
    elif v in ("caesar", "rot"):
        aus = _verschieben(text, -int(k or 13)).encode()
    elif v in ("gartenzaun", "railfence"):
        aus = gartenzaun(text, max(2, int(k or 3))).encode()
    elif v in ("affin", "affine"):
        a, b = (int(x) for x in re.findall(r"\d+", k)[:2])
        aus = _affin(text, a, b).encode()
    elif v in ("ersetzung", "substitution"):
        tab = buchstaben(k)
        if len(tab) != 26 or len(set(tab)) != 26:
            raise ValueError("Ersetzung braucht 26 verschiedene Buchstaben (Geheim-Alphabet)")
        umk = {tab[i]: string.ascii_lowercase[i] for i in range(26)}
        aus = "".join(umk.get(c, c) if c.islower() else umk.get(c.lower(), c.lower()).upper() if c.isalpha() else c
                      for c in text).encode()
    elif v in NACH_ID:
        aus, _n = NACH_ID[v].fn(daten)
    else:
        raise ValueError(f"Unbekanntes Verfahren: {verfahren}")
    wert, grund = lesbarkeit(aus)
    return Kandidat(aus, [{"id": v, "name": f"{v} ({k})" if k else v, "notiz": ""}], wert, grund).anzeige()


# ============================================================================================ Code-Analyse
_SPRACHEN_CODE = [
    ("PowerShell", r"(\$[A-Za-z_]\w*\s*=|Write-(Host|Output)|Invoke-|Get-\w+|-EncodedCommand|\bparam\s*\()"),
    ("Python", r"(^\s*def \w+\(|^\s*import \w+|^\s*from \w+ import|print\(|self\.)"),
    ("JavaScript", r"(\bfunction\s*\w*\s*\(|=>|\bconst |\blet |document\.|console\.log|\bvar )"),
    ("PHP", r"(<\?php|\$_(GET|POST|SERVER)|\becho\b.*;)"),
    ("C/C++", r"(#include\s*<|int\s+main\s*\(|printf\s*\(|std::)"),
    ("Java/C#", r"(public\s+(static\s+)?(void|class)|System\.(out|Console))"),
    ("Bash", r"(^#!/bin/(ba)?sh|\becho \$|\bfi\b|\$\(\w+)"),
    ("SQL", r"\b(SELECT\s.+\sFROM|INSERT\s+INTO|UPDATE\s+\w+\s+SET|CREATE\s+TABLE)\b"),
    ("HTML/XML", r"<(html|div|script|xml|svg|body)\b"),
    ("Lua", r"(\blocal\s+\w+\s*=|\bend\b.*\bfunction\b)"),
    ("Assembler", r"^\s*(mov|push|pop|jmp|call|xor|lea|ret)\s+\w+"),
    ("Brainfuck", r"^[+\-<>\[\].,\s]{20,}$"),
]


def code_sprache(text: str) -> list[str]:
    treffer = []
    for name, muster in _SPRACHEN_CODE:
        n = len(re.findall(muster, text, re.M | re.I))
        if n:
            treffer.append((n, name))
    return [n for _z, n in sorted(treffer, reverse=True)[:3]]


def _js_packer(code: str) -> str | None:
    """Dean-Edwards-Packer eval(function(p,a,c,k,e,d)...) statisch entpacken."""
    m = re.search(r"}\('(.*)',\s*(\d+),\s*(\d+),\s*'(.*?)'\.split\('\|'\)", code, re.S)
    if not m:
        return None
    p, a, c, k = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4).split("|")
    zeichen = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"

    def basis(n: int) -> str:
        if n < a:
            return zeichen[n] if a <= 62 else str(n)
        return basis(n // a) + zeichen[n % a]

    tab = {basis(i): (k[i] if i < len(k) and k[i] else basis(i)) for i in range(c)}
    return re.sub(r"\b\w+\b", lambda w: tab.get(w.group(0), w.group(0)), p.replace("\\'", "'"))


def code_entpacken(text: str) -> list[dict]:
    """Verschleierungen statisch aufloesen (nie ausfuehren). -> [{art, aus}]."""
    funde = []
    m = re.search(r"-e(nc(odedcommand)?)?\s+([A-Za-z0-9+/=]{16,})", text, re.I)
    if m:
        try:
            roh = base64.b64decode(m.group(3) + "=" * (-len(m.group(3)) % 4))
            funde.append({"art": "PowerShell -EncodedCommand", "aus": roh.decode("utf-16-le")})
        except (ValueError, UnicodeDecodeError):
            pass
    packer = _js_packer(text)
    if packer:
        funde.append({"art": "JavaScript-Packer (eval(function(p,a,c,k,e,d)))", "aus": packer})
    for m in re.finditer(r"String\.fromCharCode\(([\d\s,]+)\)", text):
        try:
            funde.append({"art": "String.fromCharCode",
                          "aus": "".join(chr(int(x)) for x in m.group(1).split(",") if x.strip())})
        except ValueError:
            pass
    for m in re.finditer(r"(atob|base64_decode|b64decode|FromBase64String)\(\s*['\"]([A-Za-z0-9+/=_-]{8,})['\"]",
                         text):
        try:
            roh, _r = _b64_reparieren(m.group(2))
        except ValueError:
            continue
        if m.group(1) == "FromBase64String" and roh[1:2] == b"\x00":
            roh = roh.decode("utf-16-le", "replace").encode()
        aus = roh
        for muster, wbits in ((r"gzinflate\s*\(\s*base64_decode", -zlib.MAX_WBITS),
                              (r"zlib\.decompress\s*\(\s*base64\.b64decode", zlib.MAX_WBITS),
                              (r"gzdecode\s*\(\s*base64_decode", 16 + zlib.MAX_WBITS)):
            if re.search(muster, text):
                try:
                    aus = zlib.decompress(roh, wbits)
                except zlib.error:
                    pass
        funde.append({"art": f"{m.group(1)}(\u2026)", "aus": aus.decode("utf-8", "replace")})
    for m in re.finditer(r"unescape\(\s*['\"]((?:%[0-9a-fA-F]{2}|%u[0-9a-fA-F]{4}|[^'\"])+)['\"]", text):
        funde.append({"art": "unescape(\u2026)", "aus": re.sub(r"%u([0-9a-fA-F]{4})", lambda x: chr(int(x.group(1), 16)),
                                                       urllib.parse.unquote(m.group(1)))})
    return funde


_SPUREN = {
    "Adressen": r"https?://[^\s'\"<>]{4,}",
    "IP-Adressen": r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b",
    "E-Mails": r"[\w.+-]+@[\w-]+\.[\w.-]{2,}",
    "Domains": r"\b(?:[a-z0-9-]+\.)+(?:com|net|org|de|ru|cn|io|xyz|top|info|biz|online|site|app)\b",
    "Bitcoin": r"\b(?:bc1|[13])[a-zA-HJ-NP-Z0-9]{25,39}\b",
}


def spuren(text: str) -> dict:
    """Interessante Spuren im Text (wie ein Analyst): Adressen, IPs, Mails, Domains, Bitcoin-Adressen."""
    aus = {}
    for name, muster in _SPUREN.items():
        werte = sorted(set(re.findall(muster, text, re.I)))[:30]
        if werte:
            aus[name] = werte
    return aus


def code_analysieren(text: str, *, budget_s: float = 3.0, melde=None, abbruch=None) -> dict:
    """Code: Sprache, Verschleierung entpacken, eingebettete Bloecke entschluesseln, Spuren."""
    start = time.monotonic()
    sprachen = code_sprache(text)
    entpackt = code_entpacken(text)
    if melde is not None:
        try:
            melde({"art": "code", "sprachen": sprachen, "entpackt": [f["art"] for f in entpackt]})
        except Exception:  # noqa: BLE001
            pass
    bloecke = []
    for m in re.finditer(r"['\"]([A-Za-z0-9+/=_-]{24,}|(?:[0-9a-fA-F]{2}){12,})['\"]", text):
        if len(bloecke) >= 6 or (abbruch is not None and abbruch.is_set()):
            break
        rest = budget_s - (time.monotonic() - start)
        if rest < 0.3:
            break
        r = entschluesseln(m.group(1), budget_s=min(1.0, rest), max_tiefe=4, melde=melde, abbruch=abbruch)
        if r["kandidaten"] and r["kandidaten"][0]["wert"] >= 0.5:
            bloecke.append({"block": m.group(1)[:80], "bestes": r["kandidaten"][0]})
    alles = "\n".join([text] + [f["aus"] for f in entpackt] + [b["bestes"]["text"] for b in bloecke])
    return {"sprachen": sprachen, "entpackt": entpackt, "bloecke": bloecke, "spuren": spuren(alles),
            "dauer": round(time.monotonic() - start, 3)}


def sieht_nach_code_aus(text: str) -> bool:
    return (bool(code_sprache(text)) and len(text) > 30 and text.count("\n") >= 1) or bool(code_entpacken(text))
