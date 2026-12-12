"""Designs: pruefen, teilen, aus dem Web holen, als "Meine Designs" sichern.

Ein Design besteht NUR aus Werten (Grundfarben, Akzent, Schrift, Ecken, Dichte, Stil, Calminium ...) -
nie aus eigenem CSS oder Bildern. So kann ein fremdes Design nichts verstecken (etwa Warnungen oder
Rueckfragen), nichts nachladen und nichts ausfuehren. Eigenes CSS bleibt dein eigenes.

Import versteht:
  - Nova-Design (JSON mit "format": "nova-design") und Teilen-Codes "NOVA-DESIGN-1:..."
  - VS-Code-Farbthemen (JSON mit "colors"; Kommentare und Kommas am Ende sind erlaubt)
  - Windows-Terminal-Farbschemata (JSON mit "background"/"foreground", auch ganze "schemes"-Listen)
  - Base16-/Tinted-Schemata (YAML mit base00 ... base0F)
Veroeffentlichen = erst die Pruefung (Lesbarkeit/Kontrast, nur erlaubte Werte, Name ohne Links), erst dann
gibt es den Teilen-Code. "Meine Designs" liegen in config/app-designs.json (ein Update fasst sie nie an).
"""
from __future__ import annotations

import base64
import json
import re
import zlib
from pathlib import Path

from . import aussehen

CODE_PREFIX = "NOVA-DESIGN-1:"
DESIGNS_FILE = "app-designs.json"
MAX_DESIGNS = 50
_MAX_TEXT = 512 * 1024          # Import-Text/Datei aus dem Web
_MAX_DESIGN_JSON = 8000         # ein geprueftes Design ist klein
_MAX_CODE = 6000

# Werte, die ein Design tragen darf (alles andere wird beim Pruefen entfernt)
WERT_KEYS = ("farben", "akzentfarbe", "sphaere_farbe", "schriftart", "schriftgroesse", "ecken", "dichte",
             "stil", "avatar", "bewegung", "calminium", "blase_ich", "blase_nova", "chat_hintergrund",
             "seitenleiste", "leistenbreite", "chatbreite", "nachrichten", "meine_seite", "antwort_gesicht",
             "animationen")
META_KEYS = ("name", "autor", "beschreibung")
_NIE = ("css", "eigenes_css", "hintergrund", "bild", "begruessung", "beispiele", "script", "javascript")

# Grundfarben der App (app.css) - Basis fuer die Kontrast-Pruefung, wenn ein Design nicht alles setzt
_BASIS_HELL = {"bg": "#f7f7f9", "bg-sidebar": "#f0f1f5", "surface": "#ffffff", "surface-2": "#f3f4f7",
               "surface-3": "#e8eaef", "border": "#e2e4ea", "border-strong": "#ccd0d9", "text": "#16181d",
               "text-2": "#4f5562", "text-3": "#6f7581"}
_BASIS_DUNKEL = {"bg": "#111318", "bg-sidebar": "#0c0e12", "surface": "#181b21", "surface-2": "#20242c",
                 "surface-3": "#2a2f39", "border": "#2a2f39", "border-strong": "#3b4150", "text": "#e9ebf0",
                 "text-2": "#b0b6c3", "text-3": "#8d94a2"}
_LINK = re.compile(r"(https?:|www\.|\w+\.(?:com|de|net|org|io|ru|xyz)\b|@|<|>|javascript:)", re.I)


# -- Farben -------------------------------------------------------------------------------
def hex_norm(wert, hinter: str | None = None) -> str | None:
    """'#abc', '#aabbcc', '#aabbccdd' (Alpha wird mit 'hinter' verrechnet) oder 'aabbcc' -> '#aabbcc'."""
    s = str(wert or "").strip().lower()
    if s.startswith("0x"):
        s = s[2:]
    s = s.lstrip("#")
    if not re.fullmatch(r"[0-9a-f]{3,8}", s) or len(s) not in (3, 4, 6, 8):
        return None
    if len(s) in (3, 4):
        s = "".join(c * 2 for c in s)
    rgb = s[:6]
    if len(s) == 8:
        alpha = int(s[6:], 16) / 255
        if hinter and alpha < 1:
            return mischen(hinter, "#" + rgb, alpha)
    return "#" + rgb


def _rgb(h: str) -> tuple[int, int, int]:
    s = h.lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def mischen(a: str, b: str, anteil_b: float) -> str:
    """Farbe a mit Anteil 'anteil_b' (0..1) von Farbe b mischen."""
    t = min(1.0, max(0.0, float(anteil_b)))
    ra, ga, ba = _rgb(a)
    rb, gb, bb = _rgb(b)
    return "#%02x%02x%02x" % (round(ra + (rb - ra) * t), round(ga + (gb - ga) * t), round(ba + (bb - ba) * t))


def helligkeit(h: str) -> float:
    def _f(v: int) -> float:
        x = v / 255
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4

    r, g, b = _rgb(h)
    return 0.2126 * _f(r) + 0.7152 * _f(g) + 0.0722 * _f(b)


def kontrast(a: str, b: str) -> float:
    x, y = helligkeit(a), helligkeit(b)
    return round((max(x, y) + 0.05) / (min(x, y) + 0.05), 2)


def ist_dunkel(h: str) -> bool:
    return helligkeit(h) < 0.2


def palette(bg: str, fg: str, extra: dict | None = None) -> dict:
    """Alle zehn Grundfarben aus Hintergrund + Text ableiten; 'extra' ueberschreibt einzelne."""
    dunkel = ist_dunkel(bg)
    p = {
        "bg": bg,
        "bg-sidebar": mischen(bg, "#000000", 0.22 if dunkel else 0.03),
        "surface": mischen(bg, fg, 0.04) if dunkel else mischen(bg, "#ffffff", 0.7),
        "surface-2": mischen(bg, fg, 0.08),
        "surface-3": mischen(bg, fg, 0.13),
        "border": mischen(bg, fg, 0.14),
        "border-strong": mischen(bg, fg, 0.24),
        "text": fg,
        "text-2": mischen(fg, bg, 0.22),
        "text-3": mischen(fg, bg, 0.4),
    }
    for k, v in (extra or {}).items():
        v = hex_norm(v, bg)
        if k in p and v:
            p[k] = v
    return p


# -- Formate erkennen ---------------------------------------------------------------------
def _jsonc(text: str):
    """JSON mit Kommentaren (// und /* */) und Kommas am Ende - so sind VS-Code-Themes oft geschrieben."""
    aus = []
    i, n = 0, len(text)
    in_str = False
    while i < n:
        c = text[i]
        if in_str:
            aus.append(c)
            if c == "\\" and i + 1 < n:
                aus.append(text[i + 1])
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
            aus.append(c)
            i += 1
            continue
        if text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c == ",":
            j = i + 1
            while j < n and text[j] in " \t\r\n":
                j += 1
            if j < n and text[j] in "}]":
                i += 1
                continue
        aus.append(c)
        i += 1
    return json.loads("".join(aus))


def _name(wert, ersatz: str) -> str:
    s = re.sub(r"[\x00-\x1f<>]", "", str(wert or "")).strip()
    return s[:40] or ersatz


def aus_vscode(data: dict) -> dict:
    farben = data.get("colors") if isinstance(data.get("colors"), dict) else {}
    typ = str(data.get("type") or "").lower()
    bg = hex_norm(farben.get("editor.background")) or ("#ffffff" if typ == "light" else "#1e1e1e")
    fg = hex_norm(farben.get("editor.foreground") or farben.get("foreground"), bg) or (
        "#1f1f1f" if not ist_dunkel(bg) else "#d4d4d4")
    extra = {
        "bg-sidebar": farben.get("sideBar.background") or farben.get("activityBar.background"),
        "surface": farben.get("editorWidget.background") or farben.get("input.background"),
        "surface-2": farben.get("list.hoverBackground"),
        "surface-3": farben.get("list.activeSelectionBackground"),
        "border": farben.get("panel.border") or farben.get("editorGroup.border"),
        "text-2": farben.get("descriptionForeground"),
        "text-3": farben.get("editorLineNumber.foreground"),
    }
    p = palette(bg, fg, {k: v for k, v in extra.items() if v})
    akzent = None
    for k in ("button.background", "focusBorder", "textLink.foreground", "activityBarBadge.background"):
        akzent = hex_norm(farben.get(k), bg)
        if akzent:
            break
    design = {"name": _name(data.get("name"), "VS-Code-Theme"), "farben": p,
              "akzentfarbe": akzent or ("#4f8cff" if ist_dunkel(bg) else "#4f46e5")}
    orb = hex_norm(farben.get("textLink.foreground"), bg)
    if orb:
        design["sphaere_farbe"] = orb
    if data.get("author"):
        design["autor"] = _name(data.get("author"), "")
    return design


def aus_terminal(data: dict) -> dict:
    bg = hex_norm(data.get("background")) or "#0c0c0c"
    fg = hex_norm(data.get("foreground"), bg) or "#cccccc"
    p = palette(bg, fg, {"surface-3": data.get("selectionBackground")} if data.get("selectionBackground") else None)
    akzent = None
    for k in ("blue", "brightBlue", "purple", "cyan"):
        f = hex_norm(data.get(k), bg)
        if f and kontrast(f, bg) >= 2.5:
            akzent = f
            break
    design = {"name": _name(data.get("name"), "Terminal-Schema"), "farben": p,
              "akzentfarbe": akzent or hex_norm(data.get("cursorColor"), bg) or "#3b78ff"}
    orb = hex_norm(data.get("purple") or data.get("brightPurple"), bg)
    if orb:
        design["sphaere_farbe"] = orb
    return design


_BASE16 = re.compile(r"\bbase0([0-9a-fA-F])\b[\"']?\s*[:=]\s*[\"']?#?([0-9a-fA-F]{6})\b")


def aus_base16(text: str) -> dict:
    werte = {m.group(1).upper(): "#" + m.group(2).lower() for m in _BASE16.finditer(text)}
    if len(werte) < 8 or "0" not in werte or "5" not in werte:
        raise ValueError("Kein vollstaendiges Base16-Schema (base00 bis base0F).")
    bg, fg = werte["0"], werte["5"]
    extra = {"surface": werte.get("1"), "surface-2": werte.get("1"), "surface-3": werte.get("2"),
             "border": werte.get("2"), "text-2": werte.get("4"), "text-3": werte.get("3")}
    if not ist_dunkel(bg):   # helle Schemata: Flaechen heller als der Hintergrund lassen
        extra.pop("surface", None)
    name = re.search(r"^\s*(?:scheme|name)\s*:\s*[\"']?([^\"'\n]+)", text, re.M)
    autor = re.search(r"^\s*author\s*:\s*[\"']?([^\"'\n]+)", text, re.M)
    design = {"name": _name(name.group(1) if name else "", "Base16-Schema"),
              "farben": palette(bg, fg, {k: v for k, v in extra.items() if v}),
              "akzentfarbe": werte.get("D") or werte.get("C") or "#4f8cff"}
    if werte.get("E"):
        design["sphaere_farbe"] = werte["E"]
    if autor:
        design["autor"] = _name(autor.group(1), "")
    return design


def code_erzeugen(design: dict) -> str:
    roh = json.dumps(design, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return CODE_PREFIX + base64.urlsafe_b64encode(zlib.compress(roh, 9)).decode("ascii").rstrip("=")


def aus_code(code: str) -> dict:
    roh = re.sub(r"\s+", "", str(code or ""))
    if not roh.startswith(CODE_PREFIX):
        raise ValueError("Das ist kein Nova-Design-Code.")
    teil = roh[len(CODE_PREFIX):]
    if len(teil) > _MAX_CODE:
        raise ValueError("Der Code ist zu lang fuer ein Design.")
    try:
        gepackt = base64.urlsafe_b64decode(teil + "=" * (-len(teil) % 4))
        d = zlib.decompressobj()
        daten = d.decompress(gepackt, _MAX_DESIGN_JSON * 2)
        if d.unconsumed_tail:
            raise ValueError("zu gross")
        design = json.loads(daten.decode("utf-8"))
    except (ValueError, zlib.error, UnicodeDecodeError):
        raise ValueError("Der Code ist beschaedigt oder unvollstaendig - bitte ganz kopieren.") from None
    if not isinstance(design, dict):
        raise ValueError("Der Code enthaelt kein Design.")
    return design


def umwandeln(text: str) -> tuple[dict, str]:
    """Erkennt das Format und macht daraus ein (noch ungeprueftes) Nova-Design. -> (design, art)"""
    text = str(text or "").lstrip("﻿").strip()
    if not text:
        raise ValueError("Leer - fuege einen Design-Code, ein Theme (JSON) oder ein Base16-Schema ein.")
    if len(text) > _MAX_TEXT:
        raise ValueError("Das ist zu gross fuer ein Theme.")
    if re.sub(r"\s+", "", text).startswith(CODE_PREFIX):
        return aus_code(text), "Nova-Design-Code"
    if text[:1] == "<":
        raise ValueError("Das ist eine Webseite, kein Theme. Nimm den Link zur Theme-Datei selbst "
                         "(bei GitHub: Datei oeffnen und auf 'Raw' klicken).")
    data = None
    if text[:1] in "{[":
        try:
            data = _jsonc(text)
        except ValueError:
            data = None
    if isinstance(data, list):   # Liste von Terminal-Schemata
        data = next((x for x in data if isinstance(x, dict)), None)
    if isinstance(data, dict):
        if isinstance(data.get("schemes"), list) and data["schemes"]:
            data = next((x for x in data["schemes"] if isinstance(x, dict)), data)
        if data.get("format") == "nova-design" or "farben" in data:
            return {k: v for k, v in data.items() if k != "format"}, "Nova-Design"
        if isinstance(data.get("colors"), dict):
            return aus_vscode(data), "VS-Code-Theme"
        if "background" in data and "foreground" in data:
            return aus_terminal(data), "Windows-Terminal-Schema"
        if any(str(k).lower().startswith("base0") for k in data) or isinstance(data.get("palette"), dict):
            return aus_base16(json.dumps(data.get("palette", data))), "Base16-Schema"
        raise ValueError("Dieses JSON kenne ich nicht als Theme (erwartet: VS-Code-Theme mit 'colors', "
                         "Terminal-Schema mit 'background'/'foreground' oder ein Nova-Design).")
    if _BASE16.search(text):
        return aus_base16(text), "Base16-Schema"
    raise ValueError("Format nicht erkannt. Moeglich: Nova-Design-Code, VS-Code-Theme (JSON), "
                     "Windows-Terminal-Schema (JSON) oder Base16 (YAML).")


# -- Pruefung -------------------------------------------------------------------------------
def _text_ok(wert, feld: str, max_len: int, fehler: list) -> str:
    s = re.sub(r"[\x00-\x1f]", " ", str(wert or "")).strip()[:max_len]
    if s and _LINK.search(s):
        fehler.append(f"{feld} darf keine Links, Adressen oder HTML enthalten.")
        return ""
    return s


def pruefen(design, veroeffentlichen: bool = False) -> dict:
    """Prueft ein Design. -> {ok, fehler, hinweise, design (bereinigt), kontrast}.
    Lokal anwenden: nur unlesbare Designs (Kontrast < 3) werden abgelehnt. Veroeffentlichen: strenger
    (Name noetig, Text-Kontrast mind. 4.5 = gut lesbar)."""
    fehler: list[str] = []
    hinweise: list[str] = []
    if not isinstance(design, dict):
        return {"ok": False, "fehler": ["Kein Design."], "hinweise": [], "design": {}, "kontrast": {}}
    try:
        groesse = len(json.dumps(design, ensure_ascii=False))
    except (TypeError, ValueError):
        groesse = _MAX_DESIGN_JSON + 1
    if groesse > _MAX_DESIGN_JSON:
        return {"ok": False, "fehler": ["Das Design ist ungewoehnlich gross - so etwas uebernehme ich nicht."],
                "hinweise": [], "design": {}, "kontrast": {}}
    sauber: dict = {}
    for k in design:
        if k in _NIE:
            hinweise.append("Eigenes CSS, Bilder und Texte werden bei Designs nie uebernommen - nur Farben "
                            "und Einstellungen.")
        elif k not in WERT_KEYS and k not in META_KEYS and k not in ("thema", "format", "version"):
            hinweise.append(f"Unbekannter Eintrag '{str(k)[:30]}' wird ignoriert.")
    werte = {k: design[k] for k in WERT_KEYS if k in design and design[k] not in (None, "")}
    if isinstance(werte.get("farben"), dict):   # unbekannte Farbnamen still verwerfen, Alpha verrechnen
        f = werte["farben"]
        bg = hex_norm(f.get("bg")) if f.get("bg") else None
        werte["farben"] = {n: hex_norm(v, bg) or v for n, v in f.items() if n in aussehen.FARB_VARS}
    for k, v in werte.items():
        try:
            sauber.update({k2: v2 for k2, v2 in aussehen.validate({k: v}).items() if v2 is not None})
        except (ValueError, TypeError) as exc:
            fehler.append(str(exc))
    thema = str(design.get("thema") or "").strip().lower()
    if thema:
        if thema in aussehen.THEMES:
            sauber["thema"] = thema
        else:
            hinweise.append(f"Die Vorlage '{thema[:20]}' gibt es hier nicht - sie wird ignoriert.")
    for k, max_len in (("name", 40), ("autor", 40), ("beschreibung", 200)):
        s = _text_ok(design.get(k), k.capitalize(), max_len, fehler)
        if s:
            sauber[k] = s
    if veroeffentlichen and len(sauber.get("name", "")) < 2:
        fehler.append("Gib dem Design einen Namen (mind. 2 Zeichen), bevor du es teilst.")
    if not fehler and not any(k in sauber for k in WERT_KEYS + ("thema",)):
        fehler.append("Das Design enthaelt keine Farben oder Einstellungen.")

    # Lesbarkeit: die Farben so zusammensetzen, wie die App sie zeigen wuerde
    basis = dict(aussehen.THEMES[sauber["thema"]]["vars"]) if "thema" in sauber else None
    eigene = sauber.get("farben") or {}
    kontrast_werte: dict = {}
    if basis is None and "bg" not in eigene:
        if eigene:
            hinweise.append("Ohne eigene Hintergrundfarbe richtet sich das Design nach Hell/Dunkel der App.")
    else:
        basis = basis or dict(_BASIS_DUNKEL if ist_dunkel(eigene["bg"]) else _BASIS_HELL)
        p = {**basis, **eigene}
        kontrast_werte = {"text": kontrast(p["text"], p["bg"]), "text_flaeche": kontrast(p["text"], p["surface"]),
                          "text2": kontrast(p["text-2"], p["surface"])}
        mindest = 4.5 if veroeffentlichen else 3.0
        for key, wo in (("text", "dem Hintergrund"), ("text_flaeche", "den Flaechen")):
            wert = kontrast_werte[key]
            if wert < mindest:
                fehler.append(f"Text auf {wo} ist kaum lesbar (Kontrast {wert:.1f}, noetig mind. {mindest:.1f}).")
            elif wert < 4.5:
                hinweise.append(f"Text auf {wo} ist eher schwach lesbar (Kontrast {wert:.1f}; gut ab 4.5).")
        if kontrast_werte["text2"] < 3:
            hinweise.append(f"Graue Nebentexte sind schwach lesbar (Kontrast {kontrast_werte['text2']:.1f}).")
        akz = sauber.get("akzentfarbe")
        if akz:
            kontrast_werte["akzent"] = kontrast(akz, p["bg"])
            if kontrast_werte["akzent"] < 2:
                hinweise.append("Die Akzentfarbe hebt sich kaum vom Hintergrund ab.")
    return {"ok": not fehler, "fehler": list(dict.fromkeys(fehler)), "hinweise": list(dict.fromkeys(hinweise)),
            "design": sauber, "kontrast": kontrast_werte}


# -- Aktuelles Design, Anwenden, Meine Designs -------------------------------------------------
def aktuelles_design(root: Path) -> dict:
    data = aussehen.load(root)
    d = {k: data[k] for k in WERT_KEYS if k in data}
    if data.get("thema") in aussehen.THEMES:
        d["thema"] = data["thema"]
    return d


FARB_GRUPPE = ("farben", "thema", "akzentfarbe", "sphaere_farbe", "blase_ich", "blase_nova", "chat_hintergrund")


def anwenden(root: Path, design: dict, komplett: bool = False) -> dict:
    """Uebernimmt ein Design. Die Farben werden immer als Ganzes getauscht; Schrift, Form, Stil und
    Calminium nur, wenn das Design sie mitbringt (ein reines Farbthema laesst deinen Glas-Modus an).
    komplett=True (eigene gesicherte Designs): alles wie damals gesichert. Hintergrundbild, eigenes CSS,
    Begruessung und Beispiele bleiben immer. Wirft ValueError, wenn die Pruefung scheitert."""
    erg = pruefen(design)
    if not erg["ok"]:
        raise ValueError(" ".join(erg["fehler"]))
    sauber = erg["design"]
    data = aussehen.load(root)
    for k in WERT_KEYS + ("thema",):
        if komplett or k in FARB_GRUPPE or k in sauber:
            data.pop(k, None)
    for k in WERT_KEYS + ("thema",):
        if k in sauber:
            data[k] = sauber[k]
    if "thema" in sauber:   # Vorlage ohne eigene Akzentfarbe: die der Vorlage nehmen
        th = aussehen.THEMES[sauber["thema"]]
        data.setdefault("akzentfarbe", th["akzent"])
        data.setdefault("sphaere_farbe", th["sphaere"])
    aussehen.schreiben(root, data)
    return erg


def _designs_pfad(root: Path) -> Path:
    return Path(root) / "config" / DESIGNS_FILE


def meine_designs(root: Path) -> list[dict]:
    try:
        liste = json.loads(_designs_pfad(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [d for d in liste if isinstance(d, dict) and d.get("name")][:MAX_DESIGNS] if isinstance(liste, list) else []


def design_sichern(root: Path, name: str, design: dict | None = None) -> dict:
    """Sichert ein Design (Standard: das aktuelle) unter 'name' in Meine Designs (gleicher Name = ersetzen)."""
    d = dict(design if design is not None else aktuelles_design(root))
    d["name"] = name
    erg = pruefen(d, veroeffentlichen=True)
    nur_kontrast = [f for f in erg["fehler"] if "Kontrast" in f]
    if not erg["ok"] and len(nur_kontrast) != len(erg["fehler"]):   # eigene Designs duerfen schwach sein
        raise ValueError(" ".join(f for f in erg["fehler"] if f not in nur_kontrast))
    sauber = pruefen(d)["design"]
    if "name" not in sauber:
        raise ValueError("Gib dem Design einen Namen.")
    liste = [x for x in meine_designs(root) if x.get("name", "").lower() != sauber["name"].lower()]
    liste.insert(0, sauber)
    if len(liste) > MAX_DESIGNS:
        raise ValueError(f"Hoechstens {MAX_DESIGNS} eigene Designs - loesche zuerst eins.")
    pfad = _designs_pfad(root)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(liste, ensure_ascii=False, indent=1), encoding="utf-8")
    return sauber


def design_loeschen(root: Path, name: str) -> bool:
    liste = meine_designs(root)
    rest = [x for x in liste if x.get("name", "").lower() != str(name or "").lower()]
    if len(rest) == len(liste):
        return False
    _designs_pfad(root).write_text(json.dumps(rest, ensure_ascii=False, indent=1), encoding="utf-8")
    return True


def teilen(root: Path, name: str, autor: str = "", beschreibung: str = "", ordner: Path | None = None) -> dict:
    """Veroeffentlichen: aktuelles Design pruefen (streng) -> Teilen-Code + Datei *.nova-design.json."""
    d = aktuelles_design(root)
    d.update({"name": name, "autor": autor, "beschreibung": beschreibung})
    erg = pruefen(d, veroeffentlichen=True)
    if not erg["ok"]:
        return {"ok": False, "pruefung": erg}
    paket = {"format": "nova-design", "version": 1, **erg["design"]}
    code = code_erzeugen(erg["design"])
    datei = None
    if ordner is not None:
        slug = re.sub(r"[^a-z0-9]+", "-", erg["design"]["name"].lower()).strip("-")[:40] or "design"
        Path(ordner).mkdir(parents=True, exist_ok=True)
        datei = Path(ordner) / f"{slug}.nova-design.json"
        datei.write_text(json.dumps(paket, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"ok": True, "code": code, "datei": str(datei) if datei else None, "pruefung": erg}


# -- Aus dem Web -------------------------------------------------------------------------------
def web_adresse(url: str) -> str:
    """Prueft die Adresse und macht GitHub-Ansichten zu Rohdatei-Links. Wirft ValueError."""
    u = str(url or "").strip()
    if len(u) > 500 or not re.match(r"^https://[^\s/]+/\S*$", u):
        raise ValueError("Bitte eine vollstaendige https://-Adresse zur Theme-Datei.")
    m = re.match(r"^https://github\.com/([^/]+)/([^/]+)/blob/(.+)$", u)
    if m:
        u = f"https://raw.githubusercontent.com/{m.group(1)}/{m.group(2)}/{m.group(3)}"
    from .tools.web import _netz_problem

    problem = _netz_problem(u)
    if problem:
        raise ValueError(problem)
    return u


def web_holen(url: str) -> str:
    """Holt eine Theme-Datei (nur https, nur oeffentliche Ziele, auch nach Weiterleitungen; max. 512 KB)."""
    import urllib.request

    from .tools.web import _netz_problem

    class _Pruefend(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
            if not str(newurl).startswith("https://") or _netz_problem(newurl):
                raise ValueError("Die Adresse leitet an ein nicht erlaubtes Ziel weiter.")
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    oeffner = urllib.request.build_opener(_Pruefend)
    anfrage = urllib.request.Request(url, headers={"User-Agent": "Nova-Design-Import/1",
                                                   "Accept": "application/json,text/plain,*/*"})
    try:
        with oeffner.open(anfrage, timeout=12) as antwort:
            daten = antwort.read(_MAX_TEXT + 1)
    except ValueError:
        raise
    except Exception as exc:  # noqa: BLE001 - Netzfehler verstaendlich melden
        raise ValueError(f"Konnte die Datei nicht laden ({type(exc).__name__}).") from None
    if len(daten) > _MAX_TEXT:
        raise ValueError("Die Datei ist zu gross fuer ein Theme (hoechstens 512 KB).")
    return daten.decode("utf-8-sig", errors="replace")


def aus_dem_web(url: str, holen=None) -> tuple[dict, str, str]:
    """-> (design, art, adresse). 'holen' (url -> Text) ist fuer Tests austauschbar."""
    adresse = web_adresse(url)
    text = (holen or web_holen)(adresse)
    design, art = umwandeln(text)
    if not design.get("name") or design.get("name") in ("VS-Code-Theme", "Terminal-Schema", "Base16-Schema"):
        stamm = re.sub(r"\.(json|ya?ml|jsonc|itermcolors)$", "", adresse.rsplit("/", 1)[-1], flags=re.I)
        design["name"] = _name(re.sub(r"[-_]+", " ", stamm), design.get("name") or "Theme")
    return design, art, adresse
