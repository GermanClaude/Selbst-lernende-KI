"""Aussehen der App - Nova passt es an die Wuensche ihres Menschen an.

Bewusst nur Aussehen (Farben, Schrift, Abstaende, Texte, Design-Vorlage, Hintergrundbild,
eigenes CSS) und kein Programm-Code: so kann nichts kaputtgehen und ein Update ueberschreibt
nichts (die Dateien hier stehen in updater._PROTECTED_* - Updates fassen sie nie an).
  config/app-anpassung.json  - einfache Einstellungen (Akzentfarbe, Schriftgroesse, Vorlage ...)
  config/app-anpassung.css   - eigenes CSS (wird nach dem App-CSS geladen)
  config/app-hintergrund.*   - selbst gewaehltes Hintergrundbild
  config/app-avatar.*        - selbst hochgeladenes Avatar-Bild (Avatar-Art "bild")
'Zuruecksetzen' stellt das Original wieder her.
"""
from __future__ import annotations

import base64
import colorsys
import json
import re
from pathlib import Path

JSON_FILE = "app-anpassung.json"
CSS_FILE = "app-anpassung.css"
HINTERGRUND_PREFIX = "app-hintergrund"
AVATAR_PREFIX = "app-avatar"
_MAX_CSS = 30_000
_MAX_HINTERGRUND = 6 * 1024 * 1024  # 6 MB - groesser macht /custom.css zu langsam
_MAX_AVATAR = 4 * 1024 * 1024       # 4 MB - das Avatar-Bild wird ohnehin klein verkleinert

CHOICES = {
    "ecken": ("eckig", "normal", "rund"),
    "dichte": ("kompakt", "normal", "luftig"),
    # Novas Gesicht/Begleiter: leuchtende Sphaere, Sphaere mit Gesicht (Mimik), 2D-Begleitfigur,
    # eigenes hochgeladenes Bild (als Avatar belebt) oder schlichter Buchstabe.
    "avatar": ("sphaere", "gesicht", "figur", "bild", "buchstabe"),
    "bewegung": ("ruhig", "normal", "lebhaft"),   # wie lebendig die Sphaere/der Begleiter sich bewegt
    "gefuehle": ("an", "aus"),                    # Mimik/Emotionen am Avatar-Gesicht (aus = neutrale Miene)
    "stil": ("cockpit", "neon", "einfach", "klassisch", "retro2000", "kali"),   # Gesamt-Stil der App (siehe app.css "STILE")
    "fensterglas": ("aus", "mica", "acryl"),      # echtes Windows-11-Glas fuers App-Fenster (app/fensterglas.py)
    # Aufbau & Chat (Owner 12.12.2026: "weiter machen, dass man alles customisieren kann") - erster Wert bzw.
    # "normal" = Standard. Umgesetzt als CSS in _aufbau_css (kommt nach allem anderen, gewinnt also).
    "seitenleiste": ("links", "rechts"),                   # wo die Seitenleiste steht (breite Fenster)
    "leistenbreite": ("schmal", "normal", "breit"),
    "chatbreite": ("schmal", "normal", "breit", "voll"),   # wie breit der Chat-Verlauf hoechstens wird
    "nachrichten": ("blasen", "schlicht"),                 # schlicht = Novas Antworten ohne Kasten, wie ein Text
    "meine_seite": ("rechts", "links"),                    # wo deine eigenen Nachrichten stehen
    "antwort_gesicht": ("zeigen", "aus"),                  # Novas kleines Gesicht neben jeder Antwort
    "animationen": ("an", "aus"),                          # aus = ruhig, nur Ladeanzeigen bewegen sich noch
}
AUFBAU_KEYS = ("seitenleiste", "leistenbreite", "chatbreite", "nachrichten", "meine_seite", "antwort_gesicht",
               "animationen")
_HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}){1,2}$")

# Jede Grundfarbe der App einzeln (CSS-Variablen aus app.css). Reihenfolge = Reihenfolge auf der Design-Seite.
FARB_VARS = ("bg", "bg-sidebar", "surface", "surface-2", "surface-3", "border", "border-strong",
             "text", "text-2", "text-3")

# Schriftarten - nur solche, die auf dem PC liegen (fremde Schriften aus dem Netz blockt das CSP ohnehin).
SCHRIFTEN = {
    "standard": ("Standard (Segoe UI)", ""),
    "modern": ("Modern", "'Segoe UI Variable Display', 'Segoe UI', system-ui, sans-serif"),
    "technisch": ("Technisch (Bahnschrift)", "Bahnschrift, 'DIN Alternate', 'Arial Narrow', sans-serif"),
    "serif": ("Mit Serifen (Georgia)", "Georgia, Cambria, 'Times New Roman', serif"),
    "mono": ("Schreibmaschine (Monospace)", "ui-monospace, 'Cascadia Code', Consolas, monospace"),
    "handschrift": ("Handschrift", "'Segoe Print', 'Ink Free', 'Comic Sans MS', cursive"),
}

# Calminium = ruhiger Glas-Modus: Flaechen werden durchscheinend und weichgezeichnet, darunter liegt ein
# ruhiger Farbverlauf (oder dein Hintergrundbild). Deckkraft = wie viel von der Flaeche stehen bleibt.
CALMINIUM_STANDARD = {"deckkraft": 0.62, "unschaerfe": 18}

# Fertige Design-Vorlagen. Jede setzt ein paar CSS-Variablen der App (die die App-Oberflaeche
# ueberall verwendet) sowie eine passende Akzent- und Sphaeren-Farbe. "schrift" (optional) stellt
# die Schriftart um (z.B. Monospace fuer den Hacker-Look).
THEMES = {
    "hacker": {
        "name": "Hacker (Terminal-Gruen)", "akzent": "#21f368", "sphaere": "#21f368",
        "schrift": "ui-monospace, 'Cascadia Code', 'Consolas', monospace",
        "vars": {"bg": "#000700", "bg-sidebar": "#020a02", "surface": "#030f03", "surface-2": "#051705",
                 "surface-3": "#0a230a", "border": "#124512", "border-strong": "#1c6b1c",
                 "text": "#6bff6b", "text-2": "#39d939", "text-3": "#27a327"},
    },
    "mitternacht": {
        "name": "Mitternacht (Tiefblau)", "akzent": "#4f8cff", "sphaere": "#4f8cff",
        "vars": {"bg": "#070b18", "bg-sidebar": "#0a1020", "surface": "#0d1426", "surface-2": "#121b31",
                 "surface-3": "#1a2642", "border": "#213052", "border-strong": "#2d4070",
                 "text": "#e6ecff", "text-2": "#aeb9d8", "text-3": "#7f8bb0"},
    },
    "dracula": {
        "name": "Dracula (Lila/Pink)", "akzent": "#bd93f9", "sphaere": "#ff79c6",
        "vars": {"bg": "#1a1b26", "bg-sidebar": "#21222e", "surface": "#282a36", "surface-2": "#333547",
                 "surface-3": "#44475a", "border": "#3b3d4f", "border-strong": "#565872",
                 "text": "#f8f8f2", "text-2": "#c9cadf", "text-3": "#9699b5"},
    },
    "retro": {
        "name": "Retro (Bernstein-Terminal)", "akzent": "#ffb000", "sphaere": "#ffb000",
        "schrift": "ui-monospace, 'Cascadia Code', 'Consolas', monospace",
        "vars": {"bg": "#140d00", "bg-sidebar": "#1b1200", "surface": "#201600", "surface-2": "#2c1f00",
                 "surface-3": "#3a2a00", "border": "#4d3900", "border-strong": "#6b5100",
                 "text": "#ffcf6b", "text-2": "#d9a93a", "text-3": "#a37f27"},
    },
    "pastell": {
        "name": "Pastell (hell & sanft)", "akzent": "#e86a9c", "sphaere": "#e86a9c",
        "vars": {"bg": "#fdf5f8", "bg-sidebar": "#fbeef3", "surface": "#ffffff", "surface-2": "#faf0f5",
                 "surface-3": "#f3e2ea", "border": "#f0d9e4", "border-strong": "#e6c2d3",
                 "text": "#3a2630", "text-2": "#6b4f5c", "text-3": "#9c7f8c"},
    },
    "fjord": {
        "name": "Fjord (kuehles Blaugrau)", "akzent": "#88c0d0", "sphaere": "#81a1c1",
        "vars": {"bg": "#242933", "bg-sidebar": "#1f232c", "surface": "#2b303b", "surface-2": "#323845",
                 "surface-3": "#3b4252", "border": "#3b4252", "border-strong": "#4c566a",
                 "text": "#eceff4", "text-2": "#c8ced9", "text-3": "#9aa3b5"},
    },
    "wald": {
        "name": "Wald (ruhiges Dunkelgruen)", "akzent": "#7fbf7a", "sphaere": "#a3c77a",
        "vars": {"bg": "#121a15", "bg-sidebar": "#0e1511", "surface": "#18221c", "surface-2": "#1f2b24",
                 "surface-3": "#28372e", "border": "#26342b", "border-strong": "#37493d",
                 "text": "#e4eee6", "text-2": "#b3c4b8", "text-3": "#8aa092"},
    },
    "papier": {
        "name": "Papier (hell & ruhig)", "akzent": "#3b6ea8", "sphaere": "#3b6ea8",
        "vars": {"bg": "#f4f1ea", "bg-sidebar": "#ece8de", "surface": "#fbfaf6", "surface-2": "#f0ece3",
                 "surface-3": "#e5e0d4", "border": "#e0dacb", "border-strong": "#cec6b3",
                 "text": "#2a2720", "text-2": "#585246", "text-3": "#7d7667"},
    },
    "sonne": {
        "name": "Sonne (warm & hell)", "akzent": "#e8690b", "sphaere": "#e8690b",
        "vars": {"bg": "#fdf8f0", "bg-sidebar": "#faf1e3", "surface": "#ffffff", "surface-2": "#fbf3e7",
                 "surface-3": "#f3e6d2", "border": "#f0e0c8", "border-strong": "#e6ceab",
                 "text": "#2b2016", "text-2": "#5f5242", "text-3": "#8a7a64"},
    },
}


def thema_namen() -> list[str]:
    return list(THEMES)


# -- Hell & Dunkel fuer JEDE Vorlage ---------------------------------------------------
# Jede Vorlage ist von Haus aus hell ODER dunkel. Das Gegenstueck entsteht automatisch im selben Farbton:
# jede Rolle (Hintergrund, Flaechen, Rahmen, Text) bekommt die Helligkeit, die sie im anderen Modus braucht.
_ZIEL_L = {
    "dunkel": {"bg": .08, "bg-sidebar": .06, "surface": .11, "surface-2": .14, "surface-3": .18, "border": .18,
               "border-strong": .26, "text": .92, "text-2": .74, "text-3": .60},
    "hell": {"bg": .97, "bg-sidebar": .94, "surface": .995, "surface-2": .955, "surface-3": .91, "border": .88,
             "border-strong": .79, "text": .14, "text-2": .30, "text-3": .42},
}
_MAX_S = {"dunkel": (.30, .22), "hell": (.55, .50)}   # Saettigung: (Flaechen, Text) - sonst wird es grell


def _hex_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _rgb_hex(r: float, g: float, b: float) -> str:
    return "#" + "".join(f"{max(0, min(255, round(x * 255))):02x}" for x in (r, g, b))


def _leuchtdichte(h: str) -> float:
    def kanal(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (kanal(c) for c in _hex_rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def thema_modus(name) -> str:
    """'hell' oder 'dunkel' - wie die Vorlage von Haus aus gedacht ist ('' ohne Vorlage)."""
    th = THEMES.get(str(name or ""))
    if not th:
        return ""
    return "dunkel" if _leuchtdichte(th["vars"]["bg"]) < 0.3 else "hell"


_MIN_KONTRAST = {"text": 7.0, "text-2": 5.5, "text-3": 4.5}   # gegen die Flaeche (WCAG: 4.5 = gut lesbar)


def kontrast(a: str, b: str) -> float:
    la, lb = _leuchtdichte(a), _leuchtdichte(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _umfaerben(grund: str, rolle: str, modus: str, flaeche: str = "") -> str:
    """Farbe einer Rolle im anderen Modus - Farbton und Saettigung kommen vom Hintergrund der Vorlage, damit
    alles zusammenpasst (weisse Flaechen werden nicht grau, heller Text nicht oliv). Text wird so lange
    dunkler (hell) bzw. heller (dunkel), bis er auf der Flaeche gut lesbar ist."""
    h, _l, s = colorsys.rgb_to_hls(*_hex_rgb(grund))
    s = min(s, _MAX_S[modus][1 if rolle.startswith("text") else 0])
    lw = _ZIEL_L[modus][rolle]
    farbe = _rgb_hex(*colorsys.hls_to_rgb(h, lw, s))
    ziel = _MIN_KONTRAST.get(rolle)
    schritt = -0.02 if modus == "hell" else 0.02
    while ziel and flaeche and kontrast(farbe, flaeche) < ziel and 0.02 < lw < 0.98:
        lw += schritt
        farbe = _rgb_hex(*colorsys.hls_to_rgb(h, lw, s))
    return farbe


def thema_paletten(name) -> dict:
    """{'hell': {...}, 'dunkel': {...}}: die Original-Farben der Vorlage plus ihr erzeugtes Gegenstueck."""
    th = THEMES.get(str(name or ""))
    if not th:
        return {}
    eigen = thema_modus(name)
    anders = "hell" if eigen == "dunkel" else "dunkel"
    grund = th["vars"]["bg"]
    flaeche = _umfaerben(grund, "surface", anders)
    gegen = {k: _umfaerben(grund, k, anders, flaeche) for k in th["vars"] if k in _ZIEL_L[anders]}
    return {eigen: dict(th["vars"]), anders: gegen}


def _dir(root: Path) -> Path:
    return Path(root) / "config"


def load(root: Path) -> dict:
    try:
        data = json.loads((_dir(root) / JSON_FILE).read_bytes().decode("utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def css(root: Path) -> str:
    try:
        return (_dir(root) / CSS_FILE).read_text(encoding="utf-8")
    except OSError:
        return ""


def validate(changes: dict) -> dict:
    """Prueft die Werte; wirft ValueError mit verstaendlicher Meldung."""
    clean: dict = {}
    for key, value in changes.items():
        if value is None or value == "":
            clean[key] = None  # = zuruecksetzen
            continue
        if key in ("akzentfarbe", "sphaere_farbe", "blase_ich", "blase_nova", "chat_hintergrund"):
            if not _HEX.match(str(value)):
                raise ValueError(f"{key} bitte als Hex-Farbe, z.B. #22c55e")
            clean[key] = str(value)
        elif key == "schriftgroesse":
            size = int(value)
            if not 80 <= size <= 140:
                raise ValueError("schriftgroesse bitte zwischen 80 und 140 (Prozent)")
            clean[key] = size
        elif key in CHOICES:
            if value not in CHOICES[key]:
                raise ValueError(f"{key}: moeglich sind {', '.join(CHOICES[key])}")
            clean[key] = value
        elif key == "farben":
            if not isinstance(value, dict):
                raise ValueError("farben bitte als Liste Name -> Hex-Farbe, z.B. {'bg': '#101217'}")
            farben = {}
            for name, farbe in value.items():
                if name not in FARB_VARS:
                    raise ValueError(f"Unbekannte Farbe '{name}'. Moeglich: {', '.join(FARB_VARS)}")
                if farbe in (None, ""):
                    continue
                if not _HEX.match(str(farbe)):
                    raise ValueError(f"{name} bitte als Hex-Farbe, z.B. #22c55e")
                farben[name] = str(farbe).lower()
            clean[key] = farben or None
        elif key == "schriftart":
            if value not in SCHRIFTEN:
                raise ValueError(f"schriftart: moeglich sind {', '.join(SCHRIFTEN)}")
            clean[key] = None if value == "standard" else value
        elif key == "calminium":
            clean[key] = calminium_werte(value)
        elif key == "begruessung":
            clean[key] = str(value)[:300]
        elif key == "beispiele":
            items = [str(v)[:120] for v in (value if isinstance(value, list) else [value]) if str(v).strip()]
            clean[key] = items[:6]
        else:
            raise ValueError(f"Unbekannte Einstellung '{key}'")
    return clean


def calminium_werte(value) -> dict | None:
    """Calminium-Einstellung pruefen: aus (False/"aus") -> None, an (True/"an") -> Standard, sonst
    {deckkraft 0.2..0.95, unschaerfe 0..40 px}."""
    if value in (False, "aus", "off", 0):
        return None
    if value in (True, "an", "ein", "on", 1):
        return dict(CALMINIUM_STANDARD)
    if not isinstance(value, dict):
        raise ValueError("calminium: an, aus oder {deckkraft 0.2-0.95, unschaerfe 0-40}")
    try:
        deck = float(value.get("deckkraft", CALMINIUM_STANDARD["deckkraft"]))
        blur = int(round(float(value.get("unschaerfe", CALMINIUM_STANDARD["unschaerfe"]))))
    except (TypeError, ValueError):
        raise ValueError("calminium: deckkraft und unschaerfe bitte als Zahlen") from None
    return {"deckkraft": round(min(0.95, max(0.2, deck)), 2), "unschaerfe": min(40, max(0, blur))}


def farben_mischen(root: Path, aenderungen: dict) -> dict:
    """Einzelne Grundfarben aendern ("" = diese zuruecksetzen) - die uebrigen eigenen Farben bleiben."""
    alt = load(root).get("farben")
    neu = dict(alt) if isinstance(alt, dict) else {}
    for k, v in (aenderungen or {}).items():
        if v in (None, ""):
            neu.pop(k, None)
        else:
            neu[k] = v
    return neu


def save(root: Path, changes: dict) -> dict:
    current = load(root)
    for key, value in validate(changes).items():
        if value is None:
            current.pop(key, None)
        else:
            current[key] = value
    _dir(root).mkdir(parents=True, exist_ok=True)
    (_dir(root) / JSON_FILE).write_text(json.dumps(current, indent=2, ensure_ascii=False), encoding="utf-8")
    return current


def schreiben(root: Path, data: dict) -> None:
    """Die ganzen Einstellungen auf einmal schreiben (fuer Designs, die alles auf einmal ersetzen)."""
    _dir(root).mkdir(parents=True, exist_ok=True)
    (_dir(root) / JSON_FILE).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def clean_css(text: str) -> str:
    """Nur Aussehen: keine nachgeladenen Dateien/Adressen (das CSP blockt sie ohnehin)."""
    text = re.sub(r"@import[^;]*;?", "", text, flags=re.I)
    text = re.sub(r"url\(\s*['\"]?(?!data:)[^)]*\)", "none", text, flags=re.I)
    text = re.sub(r"expression\s*\(", "(", text, flags=re.I)
    return text[:_MAX_CSS]


def set_css(root: Path, text: str, append: bool = False) -> str:
    new = (css(root) + "\n" + text) if append else text
    new = clean_css(new)
    _dir(root).mkdir(parents=True, exist_ok=True)
    (_dir(root) / CSS_FILE).write_text(new, encoding="utf-8")
    return new


def reset(root: Path) -> None:
    for name in (JSON_FILE, CSS_FILE):
        (_dir(root) / name).unlink(missing_ok=True)
    for praefix in (HINTERGRUND_PREFIX, AVATAR_PREFIX):
        for p in _dir(root).glob(praefix + ".*"):
            p.unlink(missing_ok=True)


# -- Design-Vorlagen -----------------------------------------------------------------
_THEMA_AUS = ("", "aus", "original", "standard", "keine", "keins", "none", "normal")


def set_thema(root: Path, name: str) -> dict:
    """Eine Design-Vorlage waehlen (siehe THEMES) oder mit "aus" zuruecksetzen. Setzt passend auch
    die Akzent- und Sphaeren-Farbe (die die App ueber JavaScript anwendet)."""
    name = str(name or "").strip().lower()
    current = load(root)
    if name in _THEMA_AUS:
        for key in ("thema", "akzentfarbe", "sphaere_farbe", "farben"):
            current.pop(key, None)
    elif name in THEMES:
        th = THEMES[name]
        current.pop("farben", None)   # eigene Grundfarben wuerden die Vorlage sonst verdecken
        current["thema"] = name
        current["akzentfarbe"] = th["akzent"]
        current["sphaere_farbe"] = th["sphaere"]
    else:
        raise ValueError(f"Diese Vorlage gibt es nicht. Moeglich: {', '.join(THEMES)} (oder 'aus').")
    _dir(root).mkdir(parents=True, exist_ok=True)
    (_dir(root) / JSON_FILE).write_text(json.dumps(current, indent=2, ensure_ascii=False), encoding="utf-8")
    return current


def _thema_css(name: str) -> str:
    th = THEMES.get(name)
    if not th:
        return ""
    pal = thema_paletten(name)

    def block(farben: dict, schema: str) -> str:
        teile = [f"--{k}:{v}" for k, v in farben.items()]
        # Eingabefelder und Code folgen den Flaechen, sonst blieben sie im Ton des anderen Modus stehen
        teile += [f"--input-bg:{farben['surface']}", f"--code-bg:{farben['surface-2']}",
                  f"--code-head:{farben['surface-3']}", f"--code-inline:{farben['surface-3']}",
                  f"color-scheme:{schema}"]
        return ";".join(teile)

    hell, dunkel = block(pal["hell"], "light"), block(pal["dunkel"], "dark")
    # Hell/Dunkel-Schalter der App: hell = :root / data-theme=light, dunkel = data-theme=dark (bzw. System dunkel)
    css = (f':root,:root[data-theme="light"]{{{hell}}}'
           f'@media (prefers-color-scheme: dark){{:root:not([data-theme="light"]){{{dunkel}}}}}'
           f':root[data-theme="dark"]{{{dunkel}}}')
    schrift = th.get("schrift")
    body = f"body{{font-family:{schrift} !important}}" if schrift else ""
    return css + body


# -- Hintergrundbild -----------------------------------------------------------------
_BILD_MIME = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
              "webp": "image/webp", "gif": "image/gif"}


def hintergrund_vorbereiten(daten: bytes, endung: str, kante: int = 2560,
                            grenze: int = 2 * 1024 * 1024) -> tuple[bytes, str]:
    """Grosse Fotos fuer den Hintergrund verkleinern (laengste Seite <= kante, JPEG), damit /custom.css
    schnell bleibt. Kleine Bilder, GIFs (Animation) und ein fehlendes PIL: unveraendert."""
    endung = str(endung or "").lstrip(".").lower()
    if endung == "gif" or not daten:
        return daten, endung
    try:
        import io

        from PIL import Image

        with Image.open(io.BytesIO(daten)) as bild:
            if len(daten) <= grenze and max(bild.size) <= kante:
                return daten, endung
            bild = bild.convert("RGB")
            bild.thumbnail((kante, kante))
            puffer = io.BytesIO()
            bild.save(puffer, "JPEG", quality=88)
        return puffer.getvalue(), "jpg"
    except Exception:  # noqa: BLE001 - dann eben das Original (set_hintergrund prueft die Groesse)
        return daten, endung


HINTERGRUND_BEREICHE = ("app", "chat")   # app = hinter der ganzen App, chat = nur hinter dem Chat-Verlauf


def set_hintergrund(root: Path, daten: bytes, endung: str, deckkraft: float = 0.35, bereich: str | None = None) -> dict:
    """Ein Hintergrundbild setzen (Bytes + Endung). Wird als config/app-hintergrund.<endung>
    gespeichert und in /custom.css als data:-URL eingebettet (ein Update fasst es nie an).
    bereich: 'app' (ganze App) oder 'chat' (nur hinter dem Chat); None = wie bisher eingestellt."""
    endung = str(endung or "").lstrip(".").lower()
    if endung == "jpe":
        endung = "jpg"
    if endung not in _BILD_MIME:
        raise ValueError("Nur PNG, JPG, WebP oder GIF als Hintergrundbild.")
    if not daten or len(daten) > _MAX_HINTERGRUND:
        raise ValueError(f"Das Bild ist zu gross (hoechstens {_MAX_HINTERGRUND // 1024 // 1024} MB).")
    try:
        deckkraft = min(0.92, max(0.0, float(deckkraft)))
    except (TypeError, ValueError):
        deckkraft = 0.35
    _dir(root).mkdir(parents=True, exist_ok=True)
    for p in _dir(root).glob(HINTERGRUND_PREFIX + ".*"):
        p.unlink(missing_ok=True)
    (_dir(root) / f"{HINTERGRUND_PREFIX}.{endung}").write_bytes(daten)
    current = load(root)
    alt = current.get("hintergrund") if isinstance(current.get("hintergrund"), dict) else {}
    if bereich is None:
        bereich = alt.get("bereich") or "app"
    if bereich not in HINTERGRUND_BEREICHE:
        raise ValueError("Bereich: 'app' (ganze App) oder 'chat' (nur hinter dem Chat).")
    current["hintergrund"] = {"datei": f"{HINTERGRUND_PREFIX}.{endung}", "deckkraft": round(deckkraft, 2)}
    if bereich != "app":
        current["hintergrund"]["bereich"] = bereich
    (_dir(root) / JSON_FILE).write_text(json.dumps(current, indent=2, ensure_ascii=False), encoding="utf-8")
    return current


def clear_hintergrund(root: Path) -> dict:
    for p in _dir(root).glob(HINTERGRUND_PREFIX + ".*"):
        p.unlink(missing_ok=True)
    current = load(root)
    current.pop("hintergrund", None)
    _dir(root).mkdir(parents=True, exist_ok=True)
    (_dir(root) / JSON_FILE).write_text(json.dumps(current, indent=2, ensure_ascii=False), encoding="utf-8")
    return current


def set_deckkraft(root: Path, deckkraft: float) -> dict:
    """Nur den Schleier (Deckkraft) ueber dem vorhandenen Hintergrundbild aendern - Bild bleibt."""
    current = load(root)
    hg = current.get("hintergrund")
    if not isinstance(hg, dict):
        raise ValueError("Kein Hintergrundbild gesetzt.")
    try:
        deckkraft = min(0.92, max(0.0, float(deckkraft)))
    except (TypeError, ValueError):
        deckkraft = 0.35
    hg["deckkraft"] = round(deckkraft, 2)
    _dir(root).mkdir(parents=True, exist_ok=True)
    (_dir(root) / JSON_FILE).write_text(json.dumps(current, indent=2, ensure_ascii=False), encoding="utf-8")
    return current


def set_hintergrund_bereich(root: Path, bereich: str) -> dict:
    """Nur den Bereich des vorhandenen Hintergrundbilds aendern: 'app' oder 'chat'."""
    if bereich not in HINTERGRUND_BEREICHE:
        raise ValueError("Bereich: 'app' (ganze App) oder 'chat' (nur hinter dem Chat).")
    current = load(root)
    hg = current.get("hintergrund")
    if not isinstance(hg, dict):
        raise ValueError("Kein Hintergrundbild gesetzt.")
    if bereich == "app":
        hg.pop("bereich", None)
    else:
        hg["bereich"] = bereich
    _dir(root).mkdir(parents=True, exist_ok=True)
    (_dir(root) / JSON_FILE).write_text(json.dumps(current, indent=2, ensure_ascii=False), encoding="utf-8")
    return current


# -- Avatar-Bild (Avatar-Art "bild"): ein eigenes Bild, das Nova als Begleiter belebt -----
def avatar_vorbereiten(daten: bytes, endung: str, kante: int = 512) -> tuple[bytes, str]:
    """Das Avatar-Bild auf eine handliche Kantenlaenge verkleinern (laengste Seite <= kante). GIFs
    (Animation) und ein fehlendes PIL bleiben unveraendert. PNG/WebP behalten Transparenz."""
    endung = str(endung or "").lstrip(".").lower()
    if endung == "gif" or not daten:
        return daten, endung
    try:
        import io

        from PIL import Image

        with Image.open(io.BytesIO(daten)) as bild:
            if len(daten) <= 512 * 1024 and max(bild.size) <= kante:
                return daten, endung
            hat_alpha = bild.mode in ("RGBA", "LA", "P")
            puffer = io.BytesIO()
            if hat_alpha:
                bild = bild.convert("RGBA")
                bild.thumbnail((kante, kante))
                bild.save(puffer, "PNG")
                return puffer.getvalue(), "png"
            bild = bild.convert("RGB")
            bild.thumbnail((kante, kante))
            bild.save(puffer, "JPEG", quality=90)
        return puffer.getvalue(), "jpg"
    except Exception:  # noqa: BLE001 - dann eben das Original (set_avatar_bild prueft die Groesse)
        return daten, endung


def set_avatar_bild(root: Path, daten: bytes, endung: str) -> dict:
    """Ein Avatar-Bild setzen (Bytes + Endung). Wird update-fest als config/app-avatar.<endung>
    gespeichert und zugleich die Avatar-Art auf 'bild' gestellt."""
    endung = str(endung or "").lstrip(".").lower()
    if endung == "jpe":
        endung = "jpg"
    if endung not in _BILD_MIME:
        raise ValueError("Nur PNG, JPG, WebP oder GIF als Avatar-Bild.")
    if not daten or len(daten) > _MAX_AVATAR:
        raise ValueError(f"Das Bild ist zu gross (hoechstens {_MAX_AVATAR // 1024 // 1024} MB).")
    _dir(root).mkdir(parents=True, exist_ok=True)
    for p in _dir(root).glob(AVATAR_PREFIX + ".*"):
        p.unlink(missing_ok=True)
    (_dir(root) / f"{AVATAR_PREFIX}.{endung}").write_bytes(daten)
    current = load(root)
    current["avatar_bild"] = {"datei": f"{AVATAR_PREFIX}.{endung}"}
    current["avatar"] = "bild"
    (_dir(root) / JSON_FILE).write_text(json.dumps(current, indent=2, ensure_ascii=False), encoding="utf-8")
    return current


def clear_avatar_bild(root: Path) -> dict:
    """Das Avatar-Bild entfernen. War die Avatar-Art 'bild', zurueck auf 'gesicht' (Sphaere mit Mimik)."""
    for p in _dir(root).glob(AVATAR_PREFIX + ".*"):
        p.unlink(missing_ok=True)
    current = load(root)
    current.pop("avatar_bild", None)
    if current.get("avatar") == "bild":
        current["avatar"] = "gesicht"
    _dir(root).mkdir(parents=True, exist_ok=True)
    (_dir(root) / JSON_FILE).write_text(json.dumps(current, indent=2, ensure_ascii=False), encoding="utf-8")
    return current


def avatar_bild_pfad(root: Path) -> Path | None:
    """Pfad zum gespeicherten Avatar-Bild (oder None)."""
    eintrag = load(root).get("avatar_bild")
    if not isinstance(eintrag, dict):
        return None
    pfad = _dir(root) / str(eintrag.get("datei", ""))
    return pfad if pfad.name.startswith(AVATAR_PREFIX + ".") and pfad.is_file() else None


def avatar_bild_vorschau(root: Path, kante: int = 160) -> str:
    """Kleines Vorschaubild des Avatar-Bilds als data:-URL ('' ohne Bild oder ohne PIL)."""
    pfad = avatar_bild_pfad(root)
    if pfad is None:
        return ""
    try:
        import io

        from PIL import Image

        with Image.open(pfad) as bild:
            hat_alpha = bild.mode in ("RGBA", "LA", "P")
            bild = bild.convert("RGBA" if hat_alpha else "RGB")
            bild.thumbnail((kante, kante))
            puffer = io.BytesIO()
            if hat_alpha:
                bild.save(puffer, "PNG")
                return "data:image/png;base64," + base64.b64encode(puffer.getvalue()).decode("ascii")
            bild.save(puffer, "JPEG", quality=82)
        return "data:image/jpeg;base64," + base64.b64encode(puffer.getvalue()).decode("ascii")
    except Exception:  # noqa: BLE001 - nur eine Vorschau
        return ""


def hintergrund_vorschau(root: Path, kante: int = 240) -> str:
    """Kleines Vorschaubild des Hintergrundbilds als data:-URL ('' ohne Bild oder ohne PIL)."""
    hg = load(root).get("hintergrund")
    if not isinstance(hg, dict):
        return ""
    try:
        import io

        from PIL import Image

        with Image.open(_dir(root) / str(hg.get("datei", ""))) as bild:
            bild = bild.convert("RGB")
            bild.thumbnail((kante, kante))
            puffer = io.BytesIO()
            bild.save(puffer, "JPEG", quality=80)
        return "data:image/jpeg;base64," + base64.b64encode(puffer.getvalue()).decode("ascii")
    except Exception:  # noqa: BLE001 - nur eine Vorschau
        return ""


def _hintergrund_css(root: Path) -> str:
    hg = load(root).get("hintergrund")
    if not isinstance(hg, dict):
        return ""
    datei = _dir(root) / str(hg.get("datei", ""))
    try:
        raw = datei.read_bytes()
    except OSError:
        return ""
    mime = _BILD_MIME.get(datei.suffix.lstrip(".").lower(), "image/jpeg")
    try:
        deck = min(0.92, max(0.0, float(hg.get("deckkraft", 0.35))))
    except (TypeError, ValueError):
        deck = 0.35
    b64 = base64.b64encode(raw).decode("ascii")
    if hg.get("bereich") == "chat":
        # Nur hinter dem Chat-Verlauf: Bild bleibt stehen, die Nachrichten scrollen darueber.
        return (f":root{{--nova-bg-schleier:rgba(0,0,0,{deck})}}"
                "#chat-scroll{background-image:linear-gradient(var(--nova-bg-schleier),var(--nova-bg-schleier)),"
                f"url(data:{mime};base64,{b64}) !important;background-size:cover !important;"
                "background-position:center !important;background-attachment:scroll !important;}"
                "#messages{background:transparent !important}")
    # Bild auf den Hintergrund, mit abdunkelndem Schleier, damit der Text lesbar bleibt.
    return (f":root{{--nova-bg-schleier:rgba(0,0,0,{deck})}}"
            "body{background-image:linear-gradient(var(--nova-bg-schleier),var(--nova-bg-schleier)),"
            f"url(data:{mime};base64,{b64}) !important;background-size:cover !important;"
            "background-position:center !important;background-attachment:fixed !important;}"
            "#app,#chat-scroll,#messages{background:transparent !important}")


# -- Nachrichten-Farben (eigene Blase / Nova-Blase / Chat-Hintergrund) ----------------
def _kontrast_text(hex_bg: str) -> str:
    """Schwarz oder Weiss - je nachdem, was auf der gewaehlten Farbe besser lesbar ist."""
    try:
        s = hex_bg.lstrip("#")
        if len(s) == 3:
            s = "".join(c * 2 for c in s)
        r, g, b = (int(s[i:i + 2], 16) for i in (0, 2, 4))
    except (ValueError, IndexError):
        return "#ffffff"

    def _f(v: float) -> float:
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    lum = 0.2126 * _f(r) + 0.7152 * _f(g) + 0.0722 * _f(b)
    # Kontrast zu Weiss: (1.0 + 0.05) / (lum + 0.05). Ab ~2.9 ist weisser Text gut lesbar.
    return "#ffffff" if (1.05 / (lum + 0.05)) >= 2.9 else "#0b0d12"


def _blasen_css(root: Path) -> str:
    """CSS fuer selbst gewaehlte Nachrichten-Farben. Gezielte Regeln mit !important, damit die
    Wahl des Nutzers auch ueber Design-Vorlagen/Stile gewinnt (Befehls-Blasen bleiben unberuehrt)."""
    data = load(root)
    regeln = []
    ich = data.get("blase_ich")
    if isinstance(ich, str) and _HEX.match(ich):
        regeln.append(f".msg.user:not(.cmd) .bubble{{background:{ich} !important;"
                      f"color:{_kontrast_text(ich)} !important}}")
    nova = data.get("blase_nova")
    if isinstance(nova, str) and _HEX.match(nova):
        regeln.append(f".msg.ai .bubble{{background:{nova} !important;"
                      f"color:{_kontrast_text(nova)} !important;border-color:{nova} !important}}")
    chat = data.get("chat_hintergrund")
    if isinstance(chat, str) and _HEX.match(chat):
        regeln.append(f".chat-scroll{{background:{chat} !important}}")
    return "".join(regeln)


# -- Aufbau & Chat ------------------------------------------------------------------------
_LEISTENBREITE = {"schmal": "232px", "breit": "340px"}
_CHATBREITE = {"schmal": "660px", "breit": "1080px", "voll": "none"}


def _aufbau_css(data: dict) -> str:
    """Aufbau der Oberflaeche: Seitenleiste rechts/breiter/schmaler, Chat-Breite, schlichte Antworten, eigene
    Nachrichten links, Gesicht neben Antworten aus, Animationen aus. Nur Werte aus CHOICES - nie freies CSS."""
    def wert(key: str) -> str:
        v = data.get(key)
        return v if isinstance(v, str) and v in CHOICES[key] else ""

    regeln = []
    if wert("seitenleiste") == "rechts":
        # Spiegeln ueber die Leserichtung des Rasters: Spalte 1 (Seitenleiste) steht dann rechts, ein offenes
        # Werkzeug links - ohne die Spalten-Regeln der Stile anzufassen. Kinder lesen wieder normal.
        # Nur breite Fenster; schmal (Handy) und im Stil "einfach" ist die Leiste ohnehin ein Ausklapp-Menue.
        regeln.append('@media (min-width:801px){:root:not([data-stil="einfach"]) .app{direction:rtl}'
                      ".app>*{direction:ltr}"
                      ':root:not([data-stil="einfach"]) .sidebar{border-right:0;border-left:1px solid var(--border)}'
                      ':root:not([data-stil="einfach"]) .werkzeug{border-left:0;border-right:1px solid var(--border)}}')
    if wert("leistenbreite") in _LEISTENBREITE:
        regeln.append(f":root{{--sidebar-w:{_LEISTENBREITE[wert('leistenbreite')]} !important}}")
    if wert("chatbreite") in _CHATBREITE:
        regeln.append(f":root{{--col-w:{_CHATBREITE[wert('chatbreite')]} !important}}")
    if wert("nachrichten") == "schlicht":
        regeln.append(".msg.ai .bubble{background:transparent !important;border-color:transparent !important;"
                      "box-shadow:none !important;padding-left:2px !important;padding-right:2px !important}")
    if wert("meine_seite") == "links":
        regeln.append(".msg.user{justify-content:flex-start !important}"
                      ".msg.user:not(.cmd) .bubble{border-radius:calc(var(--radius)*.5) calc(var(--radius)*1.5) "
                      "calc(var(--radius)*1.5) calc(var(--radius)*1.5) !important}")
    if wert("antwort_gesicht") == "aus":
        regeln.append(".msg.ai .avatar{display:none !important}")
    if wert("animationen") == "aus":
        regeln.append("*,*::before,*::after{animation-duration:.01ms !important;animation-iteration-count:1 "
                      "!important;transition-duration:.01ms !important}"
                      ".spinner{animation:spin 1.5s linear infinite !important}")
    return "".join(regeln)


# -- Eigene Grundfarben, Schriftart, Calminium -----------------------------------------
def _farben_css(data: dict) -> str:
    """Selbst gewaehlte Grundfarben - gleiche Regeln wie eine Vorlage, kommen aber danach (gewinnen)."""
    farben = data.get("farben")
    if not isinstance(farben, dict):
        return ""
    paare = [f"--{k}:{v}" for k, v in farben.items() if k in FARB_VARS and isinstance(v, str) and _HEX.match(v)]
    if not paare:
        return ""
    block = ";".join(paare)
    # --input-bg/--code-bg folgen den Flaechen, sonst blieben Eingabefelder im alten Ton stehen
    if "surface" in farben and _HEX.match(str(farben["surface"])):
        block += f";--input-bg:{farben['surface']}"
    if "surface-2" in farben and _HEX.match(str(farben["surface-2"])):
        block += f";--code-bg:{farben['surface-2']}"
    return (f':root,:root[data-theme="light"],:root[data-theme="dark"]{{{block}}}'
            f'@media (prefers-color-scheme: dark){{:root:not([data-theme="light"]){{{block}}}}}')


def _schrift_css(data: dict) -> str:
    eintrag = SCHRIFTEN.get(str(data.get("schriftart") or ""))
    if not eintrag or not eintrag[1]:
        return ""
    return f":root{{--font:{eintrag[1]}}}body{{font-family:{eintrag[1]} !important}}"


def _calminium_css(data: dict) -> str:
    werte = data.get("calminium")
    if not isinstance(werte, dict):
        return ""
    try:
        werte = calminium_werte(werte) or CALMINIUM_STANDARD
    except ValueError:
        werte = CALMINIUM_STANDARD
    prozent = int(round(werte["deckkraft"] * 100))
    blur = werte["unschaerfe"]
    glas = (f"background-color:color-mix(in srgb,var(--surface) {prozent}%,transparent) !important;"
            f"backdrop-filter:blur({blur}px) saturate(1.35);-webkit-backdrop-filter:blur({blur}px) saturate(1.35)")
    leiste = (f"background-color:color-mix(in srgb,var(--bg-sidebar) {prozent}%,transparent) !important;"
              f"backdrop-filter:blur({blur}px) saturate(1.35);-webkit-backdrop-filter:blur({blur}px) saturate(1.35)")
    teile = [
        ":root{--calminium:1}",
        # Ruhiger Verlauf aus Akzent- und Sphaerenfarbe - steht still (keine Animation, schont den PC)
        "body{background-color:var(--bg) !important;background-image:"
        "radial-gradient(70vmax 70vmax at 12% 8%,color-mix(in srgb,var(--accent) 34%,transparent),transparent 62%),"
        "radial-gradient(60vmax 60vmax at 88% 92%,color-mix(in srgb,var(--grad-b) 28%,transparent),transparent 60%),"
        "radial-gradient(45vmax 45vmax at 78% 18%,color-mix(in srgb,var(--orb-a) 20%,transparent),transparent 58%)"
        " !important;background-attachment:fixed !important}",
        "#app,.app,.main,.chat-scroll,#messages,.composer-wrap{background:transparent !important}",
        f".sidebar{{{leiste}}}",
        f".topbar,.werkzeug,.composer{{{glas}}}",
        # Blasen nur durchscheinend, ohne Weichzeichner - bei vielen Nachrichten waere das zu teuer
        f".msg.ai .bubble{{background-color:color-mix(in srgb,var(--surface) {min(100, prozent + 12)}%,transparent) !important}}",
        ".topbar{border-bottom:1px solid color-mix(in srgb,var(--border) 60%,transparent)}",
        "@media (prefers-reduced-transparency: reduce){.sidebar,.topbar,.werkzeug,.composer"
        "{backdrop-filter:none !important;-webkit-backdrop-filter:none !important}}",
    ]
    return "".join(teile)


def generated_css(root: Path) -> str:
    """Von Nova erzeugtes CSS (Vorlage, eigene Farben, Schrift, Calminium, Hintergrundbild, Nachrichten-
    Farben, Aufbau - in dieser Reihenfolge, das Spaetere gewinnt). Kommt VOR dem eigenen CSS des Nutzers, damit
    sein handgeschriebenes CSS gewinnt."""
    data = load(root)
    thema = str(data.get("thema") or "")
    teile = (_thema_css(thema), _farben_css(data), _schrift_css(data), _calminium_css(data),
             _hintergrund_css(root), _blasen_css(root), _aufbau_css(data))
    return "\n".join(t for t in teile if t)


def describe(root: Path) -> str:
    data = load(root)
    custom = css(root)
    parts = []
    if data.get("thema") in THEMES:
        parts.append(f"Design-Vorlage: {THEMES[data['thema']]['name']}")
    if isinstance(data.get("hintergrund"), dict):
        hg = data["hintergrund"]
        parts.append("Hintergrundbild: gesetzt (" + ("nur hinter dem Chat" if hg.get("bereich") == "chat"
                                                     else "ganze App") + f", Schleier {hg.get('deckkraft')})")
    if isinstance(data.get("calminium"), dict):
        c = data["calminium"]
        parts.append(f"Calminium (Glas-Modus): an - Deckkraft {c.get('deckkraft')}, Unschaerfe {c.get('unschaerfe')} px")
    if isinstance(data.get("farben"), dict):
        parts.append("eigene Grundfarben: " + ", ".join(f"{k} {v}" for k, v in data["farben"].items()))
    parts += [f"{k} = {v}" for k, v in data.items() if k not in ("thema", "hintergrund", "calminium", "farben")]
    if not parts:
        parts.append("(keine Einstellungen - Original-Aussehen)")
    parts.append(f"eigenes CSS: {len(custom)} Zeichen" if custom else "eigenes CSS: keins")
    parts.append("Dein Design bleibt bei Updates erhalten - ein Update aendert es nie.")
    return "Aktuelles Aussehen der App:\n- " + "\n- ".join(parts)
