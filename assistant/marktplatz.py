"""Marktplatz (Wunschliste 20 + alte Roadmap C/AK/CI): Skills und PC-Ablaeufe anderer Nova-Nutzer finden, sicher
installieren und eigene einreichen.

Was es im Marktplatz gibt - und was bewusst NICHT:
* Nur zwei Paket-Arten: "skill" (eine Anweisung in Worten, config/skills.json) und "ablauf" (Schritte des Werkzeugs
  pc_ablauf, Muskelgedaechtnis data/ablaeufe.json). KEIN Programmcode, keine Plugins - fremder Code laeuft nie.
* Ein Paket ist JSON: {format, id, art, name, beschreibung, autor (Pseudonym), version, inhalt, hash}.
  hash = SHA-256 ueber die kanonische Form von format/art/name/beschreibung/autor/version/inhalt.

Woher der Katalog kommt:
* Der Herausgeber (Owner) baut aus gepruefen Einreichungen einen Katalog und unterschreibt ihn mit seinem privaten
  Schluessel (katalog_bauen - Bibliotheksfunktion nur fuer ihn, KEIN Werkzeug). Die Datei "marktplatz.json" liegt
  als Release-Asset im oeffentlichen Kanal GermanClaude/Selbst-lernende-KI, Release-Tag "marktplatz" (als
  VORABVERSION anlegen, sonst haelt der Updater sie fuer die neueste Nova-Version). Rueckfall: gleiches Asset am
  neuesten Release.
* Nova prueft die Unterschrift mit dem oeffentlichen Schluessel (premium.signatur_ok) bei JEDEM Laden - auch aus
  dem Zwischenspeicher. Ohne gueltige Unterschrift zeigt und installiert sie NICHTS. Ein aelterer Katalog als der
  schon bekannte wird ignoriert (kein Zurueckspielen alter Staende).
* Jedes Paket wird zusaetzlich lokal mit skill_pruefung geprueft: "abgelehnt" fliegt raus, auch wenn es unterschrieben
  ist. Vom Herausgeber zurueckgezogene Pakete (Katalog-Liste "gesperrt") werden als installierte Skills sofort
  ausgeschaltet.

Installieren = erneute Pruefung + Eintrag in skills.json bzw. ins Muskelgedaechtnis. Ablaeufe (und Pakete mit
"braucht Pruefung") nur nach einem ausdruecklichen "Ja" - mit dem Hinweis, dass jeder Schritt beim Abspielen die
normalen Rueckfragen hat. Ausloeser-Saetze werden NIE mit installiert (ein fremder Ablauf laeuft nie ohne Gehirn-Runde).
Einreichen: eigenen Skill/Ablauf als Paket bauen -> Pruefung (bei "abgelehnt" nicht einreichbar, Grund wird genannt)
-> nur nach ausdruecklicher Bestaetigung ueber den vorhandenen Feedback-Weg (feedback.abschicken, Art "idee") an den
Herausgeber -> Status "eingereicht, wird geprueft". Der Herausgeber erkennt die Einreichung an der Marke
[[NOVA-MARKTPLATZ-EINREICHUNG]] in der Nachricht.

Ablage: data/marktplatz/katalog.json (Zwischenspeicher - wird bei jedem Laden neu geprueft), installiert.json,
einreichungen.json. data/ fasst der Updater nie an.

Die Praemien-Idee fuer Marktplatz-Uploads ist bewusst NICHT gebaut (Owner 16.12.2026: "vorerst nur eine Idee").
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import threading
import time
import unicodedata
from pathlib import Path
from typing import Any, Callable

from . import skill_pruefung as SP
from .logging_setup import get_logger

logger = get_logger()

FORMAT = 1
ARTEN = SP.ARTEN
KANAL_REPO = "GermanClaude/Selbst-lernende-KI"
RELEASE_TAG = "marktplatz"
ASSET_NAME = "marktplatz.json"
_API = "https://api.github.com/repos/" + KANAL_REPO
DOWNLOAD_PRAEFIX = "https://github.com/" + KANAL_REPO + "/releases/download/"
HUELLE_ART = "nova-marktplatz"
KATALOG_ART = "nova-marktplatz-katalog"
MARKE = "[[NOVA-MARKTPLATZ-EINREICHUNG]]"
HASH_FELDER = ("format", "art", "name", "beschreibung", "autor", "version", "inhalt")
MAX_KATALOG_BYTES = 2_000_000
MAX_PAKETE = 500
MAX_GESPERRT = 2000
MAX_EINREICHUNGEN = 100
MAX_FEEDBACK_TEXT = 19_500        # feedback.MAX_TEXT ist 20.000
ABRUF_ABSTAND_S = 6 * 3600
FEHLER_WARTEN_S = 3600
ABRUF_TIMEOUT = 8

STATUS_EINGEREICHT = "eingereicht, wird gepr\u00fcft"
STATUS_AUSGANG = "eingereicht \u2013 wird gesendet, sobald Verbindung da ist"
STATUS_VEROEFFENTLICHT = "ver\u00f6ffentlicht"
ART_NAME = {"skill": "Skill", "ablauf": "Ablauf"}

_LOCK = threading.RLock()
_GEPRUEFT: dict = {}     # (Signatur-Fingerabdruck, Schluessel) -> gepruefter Katalog (spart Arbeit bei jedem Aufruf)


class MarktplatzFehler(ValueError):
    """Verstaendlicher Grund fuer den Menschen."""


# ------------------------------------------------------------------------------------------------ kleine Helfer
def _ordner(root) -> Path:
    return Path(root) / "data" / "marktplatz"


def _lesen(pfad: Path, standard: dict) -> dict:
    try:
        daten = json.loads(Path(pfad).read_text(encoding="utf-8"))
        return daten if isinstance(daten, dict) else dict(standard)
    except (OSError, ValueError):
        return dict(standard)


def _schreiben(pfad: Path, daten: dict) -> None:
    pfad = Path(pfad)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    tmp = pfad.with_suffix(pfad.suffix + ".tmp")
    tmp.write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(pfad)


def _jetzt(jetzt: float | None) -> float:
    return float(time.time() if jetzt is None else jetzt)


def _iso(t: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t))


def _b64e(daten: bytes) -> str:
    return base64.urlsafe_b64encode(daten).decode("ascii").rstrip("=")


def _b64d(text: str) -> bytes:
    text = str(text or "").strip()
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def kanonisch(obj: Any) -> bytes:
    """Feste Byte-Form fuer Hash und Unterschrift (sortierte Schluessel, keine Leerzeichen, UTF-8)."""
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def paket_hash(paket: dict) -> str:
    return hashlib.sha256(kanonisch({k: paket.get(k) for k in HASH_FELDER})).hexdigest()


def _slug(text: str, n: int = 30) -> str:
    t = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode("ascii").lower()
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    return t[:n].strip("-") or "x"


def paket_id(art: str, name: str, autor: str) -> str:
    return f"{art}-{_slug(name)}-{_slug(autor, 20)}"


def _version_zahlen(v: str) -> tuple[int, ...]:
    try:
        return tuple(int(x) for x in str(v or "0").split("."))
    except ValueError:
        return (0,)


def _kurz(text: Any, n: int) -> str:
    t = " ".join(str(text or "").split())
    return t if len(t) <= n else t[: n - 1] + "\u2026"


# ------------------------------------------------------------------------------------------------ Pakete
def paket_roh(art: str, name: str, inhalt: dict, autor: str, version: str = "1.0", beschreibung: str = "") -> dict:
    """Paket aus Einzelteilen bauen (mit id und hash). Prueft NICHT - dafuer skill_pruefung.pruefen."""
    p = {"format": FORMAT, "art": str(art or "").strip().lower(), "name": " ".join(str(name or "").split()),
         "beschreibung": " ".join(str(beschreibung or "").split()), "autor": " ".join(str(autor or "").split()),
         "version": str(version or "1.0").strip(), "inhalt": inhalt}
    p["id"] = paket_id(p["art"], p["name"], p["autor"])
    p["hash"] = paket_hash(p)
    return p


def _zahl(wert, lo: float, hi: float, ganz: bool = False):
    try:
        z = float(wert)
    except (TypeError, ValueError):
        return None
    if z != z or not lo <= z <= hi:
        return None
    return int(z) if ganz else round(z, 2)


def paket_saeubern(roh: Any, extras: bool = True) -> dict:
    """Paket aus Katalog/Einreichung: nur bekannte Felder, Prueffsumme muss stimmen. Wirft MarktplatzFehler.
    extras=True: Katalog-Zusaetze (Bewertung, Downloads ...) uebernehmen - bei Einreichungen NICHT."""
    if not isinstance(roh, dict):
        raise MarktplatzFehler("Ein Paket hat kein g\u00fcltiges Format.")
    if roh.get("format") != FORMAT:
        raise MarktplatzFehler("Ein Paket hat ein unbekanntes Format (bitte Nova aktualisieren).")
    p = {k: roh.get(k) for k in HASH_FELDER}
    if p["art"] not in ARTEN:
        raise MarktplatzFehler("Ein Paket hat eine unbekannte Art (erlaubt: Skill, Ablauf).")
    if not all(isinstance(p[k], str) for k in ("name", "beschreibung", "autor", "version")) \
            or not isinstance(p["inhalt"], dict):
        raise MarktplatzFehler("Ein Paket ist unvollst\u00e4ndig.")
    erwartet = paket_hash(p)
    if str(roh.get("hash") or "") != erwartet:
        raise MarktplatzFehler(f"Die Pr\u00fcfsumme von \u201e{_kurz(p['name'], 40)}\u201c stimmt nicht \u2013 das Paket wurde ver\u00e4ndert.")
    p["hash"] = erwartet
    p["id"] = paket_id(p["art"], p["name"], p["autor"])
    if roh.get("id") not in (None, "", p["id"]):
        raise MarktplatzFehler(f"Die Kennung von \u201e{_kurz(p['name'], 40)}\u201c passt nicht zum Inhalt.")
    if extras:
        for k, lo, hi, ganz in (("bewertung", 0, 5, False), ("bewertungen", 0, 1e9, True),
                                ("downloads", 0, 1e12, True)):
            z = _zahl(roh.get(k), lo, hi, ganz)
            if z is not None:
                p[k] = z
        if isinstance(roh.get("veroeffentlicht"), str):
            p["veroeffentlicht"] = roh["veroeffentlicht"][:25]
        if isinstance(roh.get("einreicher"), str) and re.fullmatch(r"[0-9a-f]{8,32}", roh["einreicher"]):
            p["einreicher"] = roh["einreicher"]
    return p


def oeffentlich(p: dict) -> dict:
    """Was Oberflaeche/Werkzeug von einem Paket sehen (ohne interne Felder)."""
    aus = {k: p.get(k) for k in ("id", "art", "name", "beschreibung", "autor", "version", "inhalt", "hash",
                                 "bewertung", "bewertungen", "downloads", "veroeffentlicht", "pruefung")
           if p.get(k) is not None}
    aus["art_name"] = ART_NAME.get(p.get("art"), "?")
    if p.get("art") == "ablauf":
        aus["schritte"] = len((p.get("inhalt") or {}).get("schritte") or [])
    return aus


# ------------------------------------------------------------------------------------------------ Katalog pruefen
def katalog_aus_huelle(huelle: Any, n: int | None = None) -> dict:
    """Signierte Katalog-Datei -> gepruefter Katalog {erstellt, pakete, gesperrt, verworfen}. Wirft MarktplatzFehler.
    Ohne gueltige Unterschrift des Herausgebers gibt es NICHTS."""
    from . import premium

    if not isinstance(huelle, dict) or huelle.get("art") != HUELLE_ART:
        raise MarktplatzFehler("Die Katalog-Datei hat ein unbekanntes Format.")
    try:
        daten, sig = _b64d(huelle["katalog"]), _b64d(huelle["sig"])
    except (KeyError, TypeError, ValueError) as exc:
        raise MarktplatzFehler("Die Katalog-Datei ist besch\u00e4digt.") from exc
    if len(daten) > MAX_KATALOG_BYTES:
        raise MarktplatzFehler("Die Katalog-Datei ist zu gro\u00df.")
    if not premium.signatur_ok(daten, sig, n=n):
        raise MarktplatzFehler("Die Unterschrift des Marktplatz-Katalogs ist ung\u00fcltig \u2013 aus Sicherheitsgr\u00fcnden zeige "
                               "und installiere ich nichts daraus.")
    schluessel = (hashlib.sha256(sig + daten[:64]).hexdigest(), n or 0)
    with _LOCK:
        if schluessel in _GEPRUEFT:
            return _GEPRUEFT[schluessel]
    try:
        roh = json.loads(daten.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise MarktplatzFehler("Der Katalog ist besch\u00e4digt.") from exc
    if not isinstance(roh, dict) or roh.get("art") != KATALOG_ART or roh.get("format") != FORMAT:
        raise MarktplatzFehler("Der Katalog hat ein unbekanntes Format (bitte Nova aktualisieren).")
    pakete, verworfen, ids = [], [], set()
    for e in (roh.get("pakete") or [])[:MAX_PAKETE] if isinstance(roh.get("pakete"), list) else []:
        try:
            p = paket_saeubern(e)
        except MarktplatzFehler as exc:
            verworfen.append({"name": _kurz((e or {}).get("name") if isinstance(e, dict) else "?", 60),
                              "grund": str(exc)})
            continue
        if p["id"] in ids:
            continue
        bericht = SP.pruefen(p)          # mit den Regeln DIESER Nova-Version - Unterschrift allein reicht nicht
        if bericht.abgelehnt:
            verworfen.append({"name": _kurz(p["name"], 60), "grund": bericht.text()})
            continue
        p["pruefung"] = bericht.als_dict()
        ids.add(p["id"])
        pakete.append(p)
    gesperrt = [h for h in (roh.get("gesperrt") or [])[:MAX_GESPERRT]
                if isinstance(h, str) and re.fullmatch(r"[0-9a-f]{64}", h)] if isinstance(roh.get("gesperrt"),
                                                                                          list) else []
    katalog = {"erstellt": str(roh.get("erstellt") or "")[:25], "pakete": pakete, "gesperrt": gesperrt,
               "verworfen": verworfen}
    if verworfen:
        logger.info("Marktplatz: %d Paket(e) im Katalog verworfen", len(verworfen))
    with _LOCK:
        if len(_GEPRUEFT) > 8:
            _GEPRUEFT.clear()
        _GEPRUEFT[schluessel] = katalog
    return katalog


# ------------------------------------------------------------------------------------------------ Katalog holen
def _standard_fetch(url: str, timeout: float = ABRUF_TIMEOUT) -> bytes:
    from .feedback import testlauf_ohne_netz

    if testlauf_ohne_netz():
        raise OSError("Testlauf: kein Netz")
    from .updater import _http_get   # gleicher Abruf wie beim Updater

    return _http_get(url, timeout=timeout)


def _asset_url(release: Any) -> str | None:
    if not isinstance(release, dict):
        return None
    for a in release.get("assets") or []:
        if not isinstance(a, dict) or str(a.get("name") or "") != ASSET_NAME:
            continue
        url = str(a.get("browser_download_url") or "")
        try:
            groesse = int(a.get("size") or 0)
        except (TypeError, ValueError):
            groesse = 0
        if url.startswith(DOWNLOAD_PRAEFIX) and ".." not in url and groesse <= MAX_KATALOG_BYTES:
            return url
    return None


def katalog_herunterladen(fetch: Callable[..., bytes] | None = None) -> dict:
    """Release 'marktplatz' (sonst das neueste) im Kanal -> Asset marktplatz.json -> Huelle (noch ungeprueft!)."""
    fetch = fetch or _standard_fetch
    netzfehler = None
    for api in (f"{_API}/releases/tags/{RELEASE_TAG}", f"{_API}/releases/latest"):
        try:
            release = json.loads(fetch(api, timeout=ABRUF_TIMEOUT))
        except Exception as exc:  # noqa: BLE001 - offline, 404, Ratenlimit ...
            netzfehler = exc
            continue
        url = _asset_url(release)
        if not url:
            continue
        roh = fetch(url, timeout=15)
        if len(roh) > MAX_KATALOG_BYTES:
            raise MarktplatzFehler("Die Katalog-Datei ist zu gro\u00df.")
        try:
            return json.loads(roh.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise MarktplatzFehler("Die Katalog-Datei ist besch\u00e4digt.") from exc
    if netzfehler is not None and not _ist_404(netzfehler):
        raise OSError("keine Verbindung")
    raise MarktplatzFehler("Es gibt noch keinen ver\u00f6ffentlichten Marktplatz-Katalog.")


def _ist_404(exc: Exception) -> bool:
    antwort = getattr(exc, "response", None)
    status = getattr(antwort, "status_code", None) or getattr(exc, "code", None) or getattr(exc, "status", None)
    return status == 404


def katalog_holen(root, *, fetch: Callable[..., bytes] | None = None, jetzt: float | None = None,
                  erzwingen: bool = False, netz: bool = True, n: int | None = None) -> dict:
    """Katalog aus dem Zwischenspeicher (immer neu geprueft) und - wenn faellig - frisch aus dem Netz.
    -> {"gueltig", "katalog" (oder None), "fehler", "geholt"}. Hoechstens alle 6 h, nach Fehlern erst nach 1 h."""
    jetzt = _jetzt(jetzt)
    with _LOCK:
        pfad = _ordner(root) / "katalog.json"
        cache = _lesen(pfad, {})
        katalog, fehler = None, ""
        if isinstance(cache.get("huelle"), dict):
            try:
                katalog = katalog_aus_huelle(cache["huelle"], n=n)
            except MarktplatzFehler:
                fehler = "Der gespeicherte Katalog ist ung\u00fcltig und wird nicht benutzt."
        geholt = float(cache.get("geholt") or 0)
        fehler_zeit = float(cache.get("fehler_zeit") or 0)
        faellig = erzwingen or katalog is None or not (geholt > 0 and 0 <= jetzt - geholt < ABRUF_ABSTAND_S)
        if faellig and not erzwingen and fehler_zeit > 0 and 0 <= jetzt - fehler_zeit < FEHLER_WARTEN_S:
            faellig = False
            fehler = fehler or str(cache.get("fehler") or "")
        if netz and faellig:
            try:
                huelle = katalog_herunterladen(fetch)
                neu = katalog_aus_huelle(huelle, n=n)
                if katalog is not None and neu["erstellt"] < katalog["erstellt"]:
                    fehler = "Ein \u00e4lterer Katalog als der bekannte wurde ignoriert."
                    cache.update({"geholt": jetzt, "fehler": "", "fehler_zeit": 0})
                else:
                    katalog, fehler = neu, ""
                    cache = {"huelle": huelle, "geholt": jetzt, "fehler": "", "fehler_zeit": 0}
            except MarktplatzFehler as exc:
                fehler = str(exc)
                cache.update({"fehler": fehler, "fehler_zeit": jetzt})
            except Exception:  # noqa: BLE001 - offline/Timeout (Text kann URLs enthalten -> nicht loggen)
                fehler = "Keine Verbindung zum Marktplatz \u2013 ich versuche es sp\u00e4ter noch einmal."
                cache.update({"fehler": fehler, "fehler_zeit": jetzt})
            try:
                _schreiben(pfad, cache)
            except OSError:
                pass
        if katalog is not None:
            _nach_katalog(root, katalog)
        return {"gueltig": katalog is not None, "katalog": katalog, "fehler": fehler,
                "geholt": float(cache.get("geholt") or 0)}


def _nach_katalog(root, katalog: dict) -> None:
    """Zurueckgezogene Pakete: installierte Skills sofort ausschalten. Eigene Einreichungen: veroeffentlicht?"""
    gesperrt = set(katalog.get("gesperrt") or [])
    hashes = {p["hash"] for p in katalog.get("pakete") or []}
    pfad = _ordner(root) / "installiert.json"
    inst = _installiert_laden(root)
    geaendert = False
    for e in inst["pakete"].values():
        if e.get("hash") in gesperrt and not e.get("zurueckgezogen"):
            e["zurueckgezogen"] = True
            geaendert = True
            if e.get("art") == "skill":
                from . import skills as sk

                sk.umschalten(root, str(e.get("lokaler_name") or ""), False)
    if geaendert:
        _schreiben(pfad, inst)
    ein = _einreichungen_laden(root)
    if any(e.get("hash") in hashes and e.get("status") != STATUS_VEROEFFENTLICHT for e in ein["einreichungen"]):
        for e in ein["einreichungen"]:
            if e.get("hash") in hashes:
                e["status"] = STATUS_VEROEFFENTLICHT
        _schreiben(_ordner(root) / "einreichungen.json", ein)


def suchen(katalog: dict | None, suche: str = "", art: str = "") -> list[dict]:
    """Pakete, deren Name/Beschreibung/Autor die Suchwoerter enthalten (alle Woerter muessen passen)."""
    if not katalog:
        return []
    woerter = SP.normalisieren(suche).split()
    art = str(art or "").strip().lower()
    aus = []
    for p in katalog.get("pakete") or []:
        if art in ARTEN and p["art"] != art:
            continue
        heu = SP.normalisieren(" ".join((p["name"], p.get("beschreibung") or "", p["autor"])))
        if all(w in heu for w in woerter):
            aus.append(p)
    return sorted(aus, key=lambda p: (-(p.get("downloads") or 0), -(p.get("bewertung") or 0), p["name"].lower()))


def paket_finden(katalog: dict | None, kennung: str) -> dict | None:
    if not katalog:
        return None
    k = str(kennung or "").strip()
    for p in katalog.get("pakete") or []:
        if p["id"] == k:
            return p
    treffer = [p for p in katalog.get("pakete") or [] if p["name"].lower() == k.lower()]
    return treffer[0] if len(treffer) == 1 else None


# ------------------------------------------------------------------------------------------------ Installieren
def _installiert_laden(root) -> dict:
    daten = _lesen(_ordner(root) / "installiert.json", {"pakete": {}})
    if not isinstance(daten.get("pakete"), dict):
        daten["pakete"] = {}
    return daten


def _ablauf_schluessel(name: str) -> str:
    return " ".join(str(name or "").lower().split())


def _vorhanden(root, art: str, name: str) -> bool:
    if art == "skill":
        from . import skills as sk

        return any(s.name.lower() == name.lower() for s in sk.laden(root))
    from . import muskelgedaechtnis as M

    return _ablauf_schluessel(name) in M.laden(root)["ablaeufe"]


def _freier_name(root, p: dict) -> str:
    basis = p["name"][:SP.MAX_NAME]
    kandidaten = [basis, f"{basis[:44]} (Marktplatz)"] + [f"{basis[:40]} (Marktplatz {i})" for i in range(2, 10)]
    for k in kandidaten:
        if not _vorhanden(root, p["art"], k):
            return k
    raise MarktplatzFehler(f"Den Namen \u201e{_kurz(p['name'], 40)}\u201c gibt es schon mehrfach \u2013 benenne erst etwas um.")


def installier_frage(p: dict, bericht: SP.Bericht) -> str:
    """Die Rueckfrage an den Menschen (Text kommt aus diesem Modul, Paket-Texte sind gekuerzt und schon geprueft)."""
    kopf = (f"Marktplatz: {ART_NAME[p['art']]} \u201e{_kurz(p['name'], 60)}\u201c (Version {p['version']}, von "
            f"{_kurz(p['autor'], 40)}) installieren?")
    if p["art"] == "skill":
        teile = [kopf, "Er gilt ab dem n\u00e4chsten Gespr\u00e4ch f\u00fcr alle Gehirne:",
                 "\u201e" + _kurz(p["inhalt"]["anweisung"], 400) + "\u201c"]
    else:
        schritte = p["inhalt"]["schritte"]
        liste = ", ".join(_kurz(str(s.get("tun") or "?") + (" " + str(s.get("ziel") or s.get("fenster") or
                                                                     s.get("name") or "")).rstrip(), 40)
                          for s in schritte[:12] if isinstance(s, dict))
        teile = [kopf, f"{len(schritte)} Schritte: {liste}" + (" \u2026" if len(schritte) > 12 else ""),
                 "Wichtig: Beim Abspielen fragt Nova bei JEDEM Schritt wie gewohnt nach (Rechte und Schutzschild). "
                 "Der Ablauf bekommt keine Sonderrechte und keinen Ausl\u00f6ser-Satz \u2013 er l\u00e4uft nur, wenn du ihn startest."]
    teile.append("Pr\u00fcfung: " + bericht.text())
    return "\n".join(teile)


def installieren(root, kennung: str, *, ja: bool = False, katalog: dict | None = None,
                 jetzt: float | None = None) -> dict:
    """Paket aus dem GEPRUEFTEN Katalog installieren. Ablaeufe und Pakete mit "braucht Pruefung" nur mit ja=True
    (sonst {"braucht_ja": True, "frage": ...}). -> {"ok", "meldung"|"fehler", ...}"""
    from . import muskelgedaechtnis as M
    from . import skills as sk

    if katalog is None:
        katalog = katalog_holen(root)["katalog"]
    if katalog is None:
        return {"ok": False, "fehler": "Der Marktplatz-Katalog fehlt oder ist nicht g\u00fcltig unterschrieben \u2013 deshalb "
                                       "installiere ich nichts."}
    p = paket_finden(katalog, kennung)
    if p is None:
        return {"ok": False, "fehler": f"Im Katalog gibt es kein Paket \u201e{_kurz(kennung, 60)}\u201c."}
    if p["hash"] in set(katalog.get("gesperrt") or []):
        return {"ok": False, "fehler": "Dieses Paket wurde vom Herausgeber zur\u00fcckgezogen."}
    bericht = SP.pruefen(p)
    if bericht.abgelehnt:
        return {"ok": False, "fehler": "Nicht installiert \u2013 " + bericht.text(), "pruefung": bericht.als_dict()}
    if (p["art"] == "ablauf" or bericht.ergebnis == SP.ERGEBNIS_PRUEFEN) and ja is not True:
        return {"ok": False, "braucht_ja": True, "frage": installier_frage(p, bericht), "pruefung": bericht.als_dict()}
    with _LOCK:
        inst = _installiert_laden(root)
        alt = inst["pakete"].get(p["id"])
        if alt and _vorhanden(root, p["art"], str(alt.get("lokaler_name") or "")):
            lokal = str(alt["lokaler_name"])
        else:
            lokal = _freier_name(root, p)
        if p["art"] == "skill":
            ok, meldung = sk.hinzufuegen(root, lokal, p["inhalt"]["anweisung"])
            if not ok:
                return {"ok": False, "fehler": meldung}
        else:
            try:
                M.merken(root, lokal, p["inhalt"]["schritte"], p.get("beschreibung") or "", ausloeser=None)
            except M.AblaufFehler as exc:
                return {"ok": False, "fehler": f"Nicht installiert: {exc}"}
        inst["pakete"][p["id"]] = {"id": p["id"], "art": p["art"], "name": p["name"], "lokaler_name": lokal,
                                   "version": p["version"], "hash": p["hash"], "autor": p["autor"],
                                   "installiert": _iso(_jetzt(jetzt)), "zurueckgezogen": False}
        _schreiben(_ordner(root) / "installiert.json", inst)
    if p["art"] == "skill":
        meldung = (f"Skill \u201e{lokal}\u201c installiert \u2013 er gilt ab dem n\u00e4chsten Gespr\u00e4ch (/neu). Ausschalten oder l\u00f6schen "
                   "kannst du ihn jederzeit.")
    else:
        meldung = (f"Ablauf \u201e{lokal}\u201c installiert. Starten: pc_ablauf aktion \u201eabspielen\u201c oder /ablauf \u2013 jeder Schritt "
                   "hat die normalen R\u00fcckfragen.")
    if alt:
        meldung = meldung.replace(" installiert", f" auf Version {p['version']} aktualisiert", 1)
    return {"ok": True, "meldung": meldung, "lokaler_name": lokal, "pruefung": bericht.als_dict()}


def deinstallieren(root, kennung: str) -> dict:
    """Nur was aus dem Marktplatz kam (genauer Name, nie eine Teil-Uebereinstimmung)."""
    from . import muskelgedaechtnis as M
    from . import skills as sk

    with _LOCK:
        inst = _installiert_laden(root)
        k = str(kennung or "").strip()
        eintrag = inst["pakete"].get(k) or next(
            (e for e in inst["pakete"].values() if str(e.get("lokaler_name") or "").lower() == k.lower()
             or str(e.get("name") or "").lower() == k.lower()), None)
        if eintrag is None:
            return {"ok": False, "fehler": "Dieses Paket ist nicht aus dem Marktplatz installiert."}
        lokal = str(eintrag.get("lokaler_name") or "")
        if eintrag.get("art") == "skill":
            sk.entfernen(root, lokal)
        elif _vorhanden(root, "ablauf", lokal):
            M.loeschen(root, lokal)
        inst["pakete"].pop(eintrag["id"], None)
        _schreiben(_ordner(root) / "installiert.json", inst)
    return {"ok": True, "meldung": f"\u201e{lokal}\u201c entfernt."}


def installierte(root) -> list[dict]:
    aus = []
    for e in _installiert_laden(root)["pakete"].values():
        d = {k: e.get(k) for k in ("id", "art", "name", "lokaler_name", "version", "autor", "installiert",
                                   "zurueckgezogen")}
        d["art_name"] = ART_NAME.get(e.get("art"), "?")
        try:
            d["noch_da"] = _vorhanden(root, str(e.get("art")), str(e.get("lokaler_name") or ""))
        except Exception:  # noqa: BLE001
            d["noch_da"] = False
        aus.append(d)
    return sorted(aus, key=lambda d: str(d.get("installiert") or ""), reverse=True)


def _aus_marktplatz(root, art: str, name: str) -> bool:
    return any(e.get("art") == art and str(e.get("lokaler_name") or "").lower() == str(name).lower()
               for e in _installiert_laden(root)["pakete"].values())


# ------------------------------------------------------------------------------------------------ Einreichen
def paket_bauen(root, art: str, name: str, autor: str, version: str = "1.0", beschreibung: str = "") -> dict:
    """Eigenen Skill (skills.json) bzw. eigenen Ablauf (Muskelgedaechtnis) als Paket - ohne Ausloeser-Saetze."""
    art = str(art or "").strip().lower()
    if art not in ARTEN:
        raise MarktplatzFehler("Einreichen kann man nur Skills und Abl\u00e4ufe (kein Programmcode).")
    if art == "skill":
        from . import skills as sk

        s = next((s for s in sk.laden(root) if s.name.lower() == str(name or "").strip().lower()), None)
        if s is None:
            raise MarktplatzFehler(f"Ich finde keinen eigenen Skill \u201e{_kurz(name, 60)}\u201c.")
        name, inhalt = s.name, {"anweisung": s.anweisung}
    else:
        from . import muskelgedaechtnis as M

        a = M.laden(root)["ablaeufe"].get(_ablauf_schluessel(name))
        if a is None:
            raise MarktplatzFehler(f"Ich finde keinen eigenen Ablauf \u201e{_kurz(name, 60)}\u201c.")
        name, inhalt = a["name"], {"schritte": [dict(s) for s in a.get("schritte") or []]}
        beschreibung = beschreibung or a.get("beschreibung") or ""
    if _aus_marktplatz(root, art, name):
        raise MarktplatzFehler(f"\u201e{_kurz(name, 60)}\u201c stammt selbst aus dem Marktplatz \u2013 einreichen kann man nur "
                               "Eigenes.")
    return paket_roh(art, name, inhalt, autor, version or "1.0", beschreibung)


def _einreichungen_laden(root) -> dict:
    daten = _lesen(_ordner(root) / "einreichungen.json", {"einreichungen": []})
    if not isinstance(daten.get("einreichungen"), list):
        daten["einreichungen"] = []
    return daten


def einreichungen(root) -> list[dict]:
    return [dict(e) for e in reversed(_einreichungen_laden(root)["einreichungen"]) if isinstance(e, dict)]


def _einreicher(root, pid: str) -> str:
    """Pseudonymes Kennzeichen JE PAKET (nicht ueber Pakete verknuepfbar): nur wer eingereicht hat, kann spaeter
    neue Versionen desselben Pakets einreichen."""
    from .feedback import kennung

    return hashlib.sha256(f"{kennung(root)}:{pid}".encode()).hexdigest()[:24]


def einreichung_text(p: dict, bericht: SP.Bericht, einreicher: str = "") -> str:
    """Text fuer die Feedback-Nachricht: Marke + Paket (Base64) + lesbare Zusammenfassung fuer den Herausgeber."""
    from . import __version__

    umschlag = {"paket": {k: p[k] for k in HASH_FELDER + ("id", "hash")}, "einreicher": einreicher,
                "pruefung": bericht.ergebnis, "nova": __version__}
    kopf = MARKE + _b64e(kanonisch(umschlag))
    if p["art"] == "skill":
        inhalt = p["inhalt"]["anweisung"]
    else:
        inhalt = json.dumps(p["inhalt"]["schritte"], ensure_ascii=False, indent=1)
    lesbar = (f"\n\nMarktplatz-Einreichung: {ART_NAME[p['art']]} \u201e{p['name']}\u201c Version {p['version']} von "
              f"\u201e{p['autor']}\u201c\nBeschreibung: {p.get('beschreibung') or '-'}\nPr\u00fcfung in Nova: {bericht.text()}\n\n"
              f"Inhalt:\n{inhalt}")
    rest = MAX_FEEDBACK_TEXT - len(kopf)
    return kopf + (lesbar if len(lesbar) <= rest else lesbar[: max(0, rest - 1)] + "\u2026")


def einreich_frage(p: dict, bericht: SP.Bericht) -> str:
    return (f"Eigenen {ART_NAME[p['art']]} \u201e{_kurz(p['name'], 60)}\u201c als \u201e{_kurz(p['autor'], 40)}\u201c (Version "
            f"{p['version']}) beim Nova-Herausgeber einreichen?\nDabei wird der Inhalt an den Herausgeber geschickt "
            "(\u00fcber den Feedback-Weg, nur mit deinem Pseudonym). Nach seiner Pr\u00fcfung kann ihn jeder Nova-Nutzer "
            f"sehen und installieren.\nPr\u00fcfung: {bericht.text()}")


def einreichen(config, art: str, name: str, autor: str, version: str = "1.0", beschreibung: str = "", *,
               ja: bool = False, post: Callable | None = None, fetch: Callable | None = None,
               jetzt: float | None = None) -> dict:
    """Bauen -> pruefen -> (nur mit ja=True) ueber feedback.abschicken an den Herausgeber -> Status merken."""
    from . import feedback

    root = Path(getattr(config, "project_root", None) or ".")
    try:
        p = paket_bauen(root, art, name, autor, version, beschreibung)
    except MarktplatzFehler as exc:
        return {"ok": False, "fehler": str(exc)}
    bericht = SP.pruefen(p)
    vorschau = oeffentlich(p)
    if bericht.abgelehnt:
        return {"ok": False, "fehler": "Nicht einreichbar \u2013 " + bericht.text(), "pruefung": bericht.als_dict(),
                "paket": vorschau}
    with _LOCK:
        if any(e.get("hash") == p["hash"] for e in _einreichungen_laden(root)["einreichungen"]):
            return {"ok": True, "status": STATUS_EINGEREICHT, "meldung": "Genau diese Fassung hast du schon "
                    "eingereicht. F\u00fcr eine neue Fassung erh\u00f6he die Version."}
    if ja is not True:
        return {"ok": False, "braucht_ja": True, "frage": einreich_frage(p, bericht), "pruefung": bericht.als_dict(),
                "paket": vorschau}
    text = einreichung_text(p, bericht, _einreicher(root, p["id"]))
    ergebnis = feedback.abschicken(config, kind="idee", text=text, trigger="menue", post=post, fetch=fetch)
    if not ergebnis.ok:
        return {"ok": False, "fehler": ergebnis.meldung}
    status = STATUS_EINGEREICHT if ergebnis.status == "gesendet" else STATUS_AUSGANG
    with _LOCK:
        daten = _einreichungen_laden(root)
        daten["einreichungen"].append({"id": p["id"], "art": p["art"], "name": p["name"], "version": p["version"],
                                       "autor": p["autor"], "hash": p["hash"], "status": status,
                                       "pruefung": bericht.ergebnis, "zeit": _iso(_jetzt(jetzt))})
        daten["einreichungen"] = daten["einreichungen"][-MAX_EINREICHUNGEN:]
        _schreiben(_ordner(root) / "einreichungen.json", daten)
    logger.info("Marktplatz: Einreichung %s (%s)", "gesendet" if status == STATUS_EINGEREICHT else "im Ausgang",
                p["art"])
    return {"ok": True, "status": status, "meldung": f"\u201e{p['name']}\u201c ist {status}. Der Herausgeber pr\u00fcft jede "
            "Einreichung, bevor sie im Marktplatz erscheint.", "pruefung": bericht.als_dict(), "paket": vorschau}


def einreichung_vergessen(root, kennung: str) -> bool:
    with _LOCK:
        daten = _einreichungen_laden(root)
        vorher = len(daten["einreichungen"])
        daten["einreichungen"] = [e for e in daten["einreichungen"] if e.get("hash") != kennung
                                  and e.get("id") != kennung]
        if len(daten["einreichungen"]) == vorher:
            return False
        _schreiben(_ordner(root) / "einreichungen.json", daten)
    return True


# ------------------------------------------------------------------------------------------------ Herausgeber
def einreichungen_aus_text(text: str) -> list[dict]:
    """Alle Einreichungen (Umschlaege) aus einem Text - z.B. dem Inhalt der Feedback-Mails."""
    aus = []
    for m in re.finditer(re.escape(MARKE) + r"([A-Za-z0-9_\-]+)", str(text or "")):
        try:
            u = json.loads(_b64d(m.group(1)).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            continue
        if isinstance(u, dict) and isinstance(u.get("paket"), dict):
            aus.append(u)
    return aus


def _schluessel_laden(pfad) -> tuple[int, int]:
    """(n, d) aus einer PEM-Datei (PKCS#1 oder PKCS#8). Inhalt wird nie ausgegeben oder geloggt."""
    from .owner_generator import _der

    try:
        pem = Path(pfad).read_text(encoding="utf-8")
    except OSError:
        raise MarktplatzFehler("Den privaten Schl\u00fcssel finde ich unter dem angegebenen Pfad nicht.") from None
    try:
        daten = base64.b64decode(re.sub(r"-----[^-]+-----|\s", "", pem))
        _, seq, _ = _der(daten, 0)
        _, _, pos = _der(seq, 0)
        if seq[pos] == 0x30:                       # PKCS#8: AlgorithmIdentifier, dann OCTET STRING mit PKCS#1
            _, _, pos = _der(seq, pos)
            _, innen, _ = _der(seq, pos)
            _, seq, _ = _der(innen, 0)
            _, _, pos = _der(seq, 0)
        zahlen = []
        for _ in range(3):
            _, wert, pos = _der(seq, pos)
            zahlen.append(int.from_bytes(wert, "big"))
        n, d = zahlen[0], zahlen[2]
    except Exception:  # noqa: BLE001 - bewusst ohne Einzelheiten (nichts vom Schluessel in Meldungen)
        raise MarktplatzFehler("Der private Schl\u00fcssel lie\u00df sich nicht lesen (erwartet: PEM, PKCS#1 oder "
                               "PKCS#8).") from None
    if n < (1 << 1000) or not 0 < d < n:
        raise MarktplatzFehler("Der private Schl\u00fcssel lie\u00df sich nicht lesen.")
    return n, d


def katalog_bauen(einreichungen_: list, schluessel_pfad, *, ziel=None, alter_katalog: dict | None = None,
                  auch_pruefen: bool = False, gesperrt: list | tuple = (), statistik: dict | None = None,
                  jetzt: float | None = None) -> dict:
    """NUR FUER DEN HERAUSGEBER (lokal, kein Werkzeug): aus gepruefen Einreichungen einen neuen Katalog bauen und mit
    dem privaten Schluessel unterschreiben.

    einreichungen_: Texte (z.B. Feedback-Mails mit der Marke), Umschlaege {"paket": ...} oder Pakete.
    schluessel_pfad: Pfad zur privaten PEM-Datei (wird nur gelesen, nie ausgegeben).
    alter_katalog: bisherige Huelle (marktplatz.json) - Pakete bleiben, neue Versionen ersetzen alte.
    auch_pruefen: True = auch Pakete mit "braucht Pruefung" aufnehmen (der Herausgeber hat sie angesehen).
      "abgelehnt" wird NIE aufgenommen.
    gesperrt: Paket-Kennungen oder Hashes zum Zurueckziehen (Novas schalten installierte Skills dann aus).
    statistik: {paket_id: {"bewertung": 4.5, "bewertungen": 12, "downloads": 300}} (optional).
    ziel: Datei, in die die Huelle geschrieben wird (z.B. ".../marktplatz.json").
    -> {"huelle", "aufgenommen", "verworfen", "anzahl"}"""
    from . import premium
    from .owner_generator import _signieren

    jetzt = _jetzt(jetzt)
    n, d = _schluessel_laden(schluessel_pfad)
    if n != premium.OEFFENTLICH_N:
        raise MarktplatzFehler("Dieser Schl\u00fcssel passt nicht zum \u00f6ffentlichen Schl\u00fcssel in Nova \u2013 alle Novas w\u00fcrden "
                               "den Katalog ablehnen.")
    pakete: dict[str, dict] = {}
    alte_sperren: list[str] = []
    erstellt_alt = ""
    if alter_katalog:
        alt = katalog_aus_huelle(alter_katalog, n=n)
        erstellt_alt = alt["erstellt"]
        for p in alt["pakete"]:
            pakete[p["id"]] = {k: v for k, v in p.items() if k != "pruefung"}
        alte_sperren = list(alt["gesperrt"])
    aufgenommen: list[dict] = []
    verworfen: list[dict] = []
    for e in einreichungen_ or []:
        if isinstance(e, str):
            umschlaege = einreichungen_aus_text(e)
        elif isinstance(e, dict) and isinstance(e.get("paket"), dict):
            umschlaege = [e]
        elif isinstance(e, dict):
            umschlaege = [{"paket": e}]
        else:
            continue
        for u in umschlaege:
            roh = u["paket"]
            name = _kurz(roh.get("name") if isinstance(roh, dict) else "?", 60)
            try:
                p = paket_saeubern(roh, extras=False)        # Einreicher koennen keine Bewertungen setzen
            except MarktplatzFehler as exc:
                verworfen.append({"name": name, "grund": str(exc)})
                continue
            bericht = SP.pruefen(p)
            if bericht.abgelehnt or (bericht.ergebnis == SP.ERGEBNIS_PRUEFEN and not auch_pruefen):
                verworfen.append({"name": name, "id": p["id"], "grund": bericht.text()})
                continue
            token = str(u.get("einreicher") or "")
            token = token if re.fullmatch(r"[0-9a-f]{8,32}", token) else ""
            alt = pakete.get(p["id"])
            if alt and alt.get("einreicher") and token != alt.get("einreicher"):
                verworfen.append({"name": name, "id": p["id"], "grund": "Name und Autor geh\u00f6ren schon zu einem Paket "
                                  "von jemand anderem."})
                continue
            if alt and alt["hash"] != p["hash"] and _version_zahlen(p["version"]) <= _version_zahlen(alt["version"]):
                verworfen.append({"name": name, "id": p["id"], "grund": f"Die Version muss h\u00f6her sein als "
                                  f"{alt['version']}."})
                continue
            if alt and alt["hash"] == p["hash"]:
                continue
            for k in ("bewertung", "bewertungen", "downloads"):
                if alt and alt.get(k) is not None:
                    p[k] = alt[k]
            if token:
                p["einreicher"] = token
            p["veroeffentlicht"] = _iso(jetzt)[:10]
            pakete[p["id"]] = p
            aufgenommen.append({"name": p["name"], "id": p["id"], "version": p["version"], "pruefung": bericht.text()})
    for pid, st in (statistik or {}).items():
        if pid in pakete and isinstance(st, dict):
            for k, lo, hi, ganz in (("bewertung", 0, 5, False), ("bewertungen", 0, 1e9, True),
                                    ("downloads", 0, 1e12, True)):
                z = _zahl(st.get(k), lo, hi, ganz)
                if z is not None:
                    pakete[pid][k] = z
    sperren = set(alte_sperren)
    for g in gesperrt or ():
        g = str(g or "").strip()
        if g in pakete:
            sperren.add(pakete.pop(g)["hash"])
        elif re.fullmatch(r"[0-9a-f]{64}", g):
            sperren.add(g)
            for pid in [pid for pid, p in pakete.items() if p["hash"] == g]:
                pakete.pop(pid)
    erstellt = _iso(jetzt)
    if erstellt <= erstellt_alt:
        raise MarktplatzFehler("Der neue Katalog muss neuer sein als der alte (Uhrzeit pr\u00fcfen).")
    katalog = {"art": KATALOG_ART, "format": FORMAT, "erstellt": erstellt,
               "pakete": sorted(pakete.values(), key=lambda p: (p["art"], p["name"].lower())),
               "gesperrt": sorted(sperren)[:MAX_GESPERRT]}
    daten = kanonisch(katalog)
    if len(daten) > MAX_KATALOG_BYTES:
        raise MarktplatzFehler("Der Katalog wird zu gro\u00df.")
    huelle = {"art": HUELLE_ART, "format": FORMAT, "katalog": _b64e(daten), "sig": _b64e(_signieren(daten, n, d))}
    katalog_aus_huelle(huelle, n=n)        # Selbstkontrolle: genau so prueft jede Nova
    if ziel:
        _schreiben(Path(ziel), huelle)
    return {"huelle": huelle, "aufgenommen": aufgenommen, "verworfen": verworfen, "anzahl": len(pakete)}


# ------------------------------------------------------------------------------------------------ Server-API
def _eigene(root) -> dict:
    from . import muskelgedaechtnis as M
    from . import skills as sk

    inst = _installiert_laden(root)["pakete"].values()
    fremd = {(e.get("art"), str(e.get("lokaler_name") or "").lower()) for e in inst}
    skills_ = [{"name": s.name, "an": s.an, "anweisung": s.anweisung} for s in sk.laden(root)
               if ("skill", s.name.lower()) not in fremd]
    ablaeufe = [{"name": a["name"], "schritte": len(a.get("schritte") or []), "beschreibung": a.get("beschreibung")
                 or ""} for a in M.liste(root) if ("ablauf", str(a["name"]).lower()) not in fremd]
    return {"skills": skills_, "ablaeufe": ablaeufe}


def zustand(config, *, fetch: Callable | None = None, netz: bool = True, n: int | None = None) -> dict:
    """GET /api/marktplatz: Katalog (nur gepruefte Pakete), Installiertes, eigene Einreichungen, eigene Skills/
    Ablaeufe zum Einreichen."""
    root = Path(getattr(config, "project_root", None) or ".")
    stand = katalog_holen(root, fetch=fetch, netz=netz, n=n)
    kat = stand["katalog"]
    inst = _installiert_laden(root)["pakete"]
    pakete = []
    for p in suchen(kat):
        e = inst.get(p["id"])
        d = oeffentlich(p)
        d["installiert"] = bool(e)
        d["update"] = bool(e) and e.get("hash") != p["hash"]
        d["lokaler_name"] = (e or {}).get("lokaler_name") or ""
        pakete.append(d)
    return {"ok": True,
            "katalog": {"gueltig": stand["gueltig"], "erstellt": (kat or {}).get("erstellt") or "",
                        "geholt": _iso(stand["geholt"]) if stand["geholt"] else "", "fehler": stand["fehler"],
                        "anzahl": len(pakete), "verworfen": len((kat or {}).get("verworfen") or [])},
            "pakete": pakete, "installiert": installierte(root), "einreichungen": einreichungen(root),
            "eigene": _eigene(root),
            "grenzen": {"name": SP.MAX_NAME, "beschreibung": SP.MAX_BESCHREIBUNG, "autor": SP.MAX_AUTOR,
                        "anweisung": SP.MAX_ANWEISUNG, "schritte": SP.MAX_SCHRITTE}}


def aktion(config, body: dict, *, fetch: Callable | None = None, post: Callable | None = None,
           n: int | None = None) -> dict:
    """POST /api/marktplatz: auffrischen | installieren (id, ja) | entfernen (id) | pruefen (art, name, autor,
    version, beschreibung) | einreichen (dasselbe + ja) | einreichung_vergessen (hash). Alles per Klick des
    Menschen - die Oberflaeche zeigt vor 'ja' die Rueckfrage."""
    root = Path(getattr(config, "project_root", None) or ".")
    body = body if isinstance(body, dict) else {}
    akt = str(body.get("aktion") or "")
    ja = body.get("ja") is True
    try:
        if akt == "auffrischen":
            stand = katalog_holen(root, fetch=fetch, erzwingen=True, n=n)
            z = zustand(config, netz=False, n=n)
            z["katalog"]["fehler"] = stand["fehler"]
            z["ok"] = stand["gueltig"]
            if not stand["gueltig"]:
                z["fehler"] = stand["fehler"] or "Kein g\u00fcltiger Katalog."
            return z
        if akt == "installieren":
            kat = katalog_holen(root, fetch=fetch, n=n)["katalog"]
            return installieren(root, str(body.get("id") or ""), ja=ja, katalog=kat)
        if akt == "entfernen":
            return deinstallieren(root, str(body.get("id") or ""))
        if akt == "pruefen":
            p = paket_bauen(root, str(body.get("art") or ""), str(body.get("name") or ""),
                            str(body.get("autor") or ""), str(body.get("version") or "1.0"),
                            str(body.get("beschreibung") or ""))
            bericht = SP.pruefen(p)
            return {"ok": True, "pruefung": bericht.als_dict(), "paket": oeffentlich(p),
                    "einreichbar": not bericht.abgelehnt}
        if akt == "einreichen":
            return einreichen(config, str(body.get("art") or ""), str(body.get("name") or ""),
                              str(body.get("autor") or ""), str(body.get("version") or "1.0"),
                              str(body.get("beschreibung") or ""), ja=ja, post=post, fetch=fetch)
        if akt == "einreichung_vergessen":
            return {"ok": einreichung_vergessen(root, str(body.get("hash") or body.get("id") or ""))}
    except MarktplatzFehler as exc:
        return {"ok": False, "fehler": str(exc)}
    return {"ok": False, "fehler": "Unbekannte Aktion."}
