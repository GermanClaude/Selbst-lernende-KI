"""Geheimnis-Filter: macht passwort- und schluesselartige Inhalte unkenntlich, BEVOR Nova etwas
speichert (Transkripte, Aktivitaets-Protokoll). So landen Passwoerter/Schluessel/2FA-Codes nie in
Novas Dateien. Passwoerter gehoeren in den Passwortmanager des Browsers, nicht hierher.

Bewusst vorsichtig (lieber ein Geheimnis mehr verschleiern als eins durchrutschen lassen), aber
nicht so aggressiv, dass normale Transkripte zerstueckelt werden: es greift nur bei klar
geheimnis-artigen Mustern (bekannte Schluessel-Praefixe, 'Passwort: \u2026', hochentropische Tokens,
Kartennummern)."""
from __future__ import annotations

import re

ERSATZ = "[\u2026entfernt: Geheimnis\u2026]"

# Bekannte Schluessel-/Token-Formate (API-Keys, Tokens, JWT).
_PRAEFIX = re.compile(
    r"(?<![A-Za-z0-9_\-])("
    r"sk-[A-Za-z0-9_\-]{16,}|ak_[A-Za-z0-9_\-]{16,}|AIza[A-Za-z0-9_\-]{20,}|"
    r"ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|ghs_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|xox[baprs]-[A-Za-z0-9\-]{10,}|"
    r"AQ\.[A-Za-z0-9_\-]{20,}|eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{6,}"
    r")(?![A-Za-z0-9_\-])"
)
# Discord-/Slack-Webhook-Adressen: wer sie kennt, kann in deinem Namen posten.
_WEBHOOK = re.compile(r"https://(?:(?:canary\.|ptb\.)?discord(?:app)?\.com/api/webhooks|hooks\.slack\.com/services)/\S+")
# "Authorization: Bearer <token>" bzw. bloss "Bearer <token>" - der Token danach wird geschwaerzt.
_BEARER = re.compile(r"(?i)\bbearer\s+[A-Za-z0-9_\-\.=+/]{8,}")
# "Passwort: hunter2", "api_key = ...", "access_token: ...", "pin: 1234", "code: 123456" u.ae.
# NICHT: "Error code: 404" / "Status code: 500" - das ist der HTTP-Fehler eines Anbieters und fuer die
# Fehlersuche unverzichtbar (vorher stand im Protokoll nur "Error code: [entfernt]"). Bereits
# Geschwaerztes wird nicht nochmal geschwaerzt (sonst "[...] Geheimnis...]"-Reste).
_BENANNT = re.compile(
    r"(?i)(?<!error )(?<!status )(?<!http )\b(passwort|passwoerter|password|passwd|pwd|kennwort|pin|otp|2fa|code"
    r"|token|secret|geheim(?:nis)?"
    r"|api[_\- ]?key|apikey|access[_\- ]?token|refresh[_\- ]?token|client[_\- ]?secret|auth(?:orization)?)\b"
    r"\s*[:=]\s*(?!\[\u2026entfernt)\S{3,}"
)
# Kreditkarten-artige 13-19-stellige Nummern (auch mit Trennern).
_KARTE = re.compile(r"(?<!\d)(?:\d[ \-]?){13,19}(?!\d)")
# Lange, zufaellig wirkende Tokens (gemischt Buchstaben+Ziffern, >=20) - z.B. hingeschriebene Keys.
_ENTROPIE = re.compile(r"(?<![A-Za-z0-9_\-])[A-Za-z0-9_\-]{20,}(?![A-Za-z0-9_\-])")


def _wirkt_geheim(token: str) -> bool:
    """Grobe Entropie-Heuristik: enthaelt Gross+Klein+Ziffer (oder ist sehr lang) -> wohl ein Schluessel."""
    if len(token) < 20:
        return False
    hat_ziffer = any(c.isdigit() for c in token)
    hat_buchstabe = any(c.isalpha() for c in token)
    gemischt = any(c.islower() for c in token) and any(c.isupper() for c in token)
    return hat_ziffer and hat_buchstabe and (gemischt or len(token) >= 32)


def verschleiere(text: str) -> str:
    """Macht Geheimnisse im Text unkenntlich. Gibt den bereinigten Text zurueck."""
    if not text:
        return text
    text = _WEBHOOK.sub(ERSATZ, text)
    text = _PRAEFIX.sub(ERSATZ, text)
    text = _BEARER.sub("Bearer " + ERSATZ, text)
    text = _BENANNT.sub(lambda m: re.split(r"[:=]", m.group(0), maxsplit=1)[0].rstrip() + ": " + ERSATZ, text)
    text = _KARTE.sub(lambda m: ERSATZ if sum(c.isdigit() for c in m.group(0)) >= 13 else m.group(0), text)
    text = _ENTROPIE.sub(lambda m: ERSATZ if _wirkt_geheim(m.group(0)) else m.group(0), text)
    return text


# Umgebungsvariablen, die Schluessel/Passwoerter enthalten (aus der .env geladen): API-Keys, Tokens ...
_GEHEIMER_NAME = re.compile(r"(?i)(_?API_?KEY|_KEY|TOKEN|PASSWORT|PASSWORD|PASSWD|SECRET|_HASH|_PAT|WEBHOOK|_PIN)$"
                            r"|^(NOVA_ABGLEICH_|TG_API_)")


def ist_geheimer_name(name: str) -> bool:
    return bool(_GEHEIMER_NAME.search(str(name or "")))


def umgebung_ohne_geheimnisse(env: dict | None = None) -> dict:
    """Kopie der Umgebung ohne Schluessel/Tokens - fuer Befehle, die die KI startet. Sonst koennte ein
    eingeschleuster Befehl (z.B. aus einer Webseite: "fuehre env aus") alle Schluessel ausgeben."""
    import os

    quelle = os.environ if env is None else env
    return {k: v for k, v in quelle.items() if not ist_geheimer_name(k)}


def geheime_werte(env: dict | None = None) -> list[str]:
    import os

    quelle = os.environ if env is None else env
    return sorted({v.strip() for k, v in quelle.items() if ist_geheimer_name(k) and len(v.strip()) >= 10},
                  key=len, reverse=True)


def werte_schwaerzen(text: str, env: dict | None = None) -> str:
    """Ersetzt die ECHTEN Schluessel/Tokens dieser Nova (aus der Umgebung) im Text - egal wie sie dort
    hingekommen sind (Datei gelesen, Befehl ausgegeben ...). So gelangen sie nie zur KI oder in den Chat."""
    if not text:
        return text
    for wert in geheime_werte(env):
        if wert in text:
            text = text.replace(wert, ERSATZ)
    return text


# ------------------------------------------------------------------------- Ausgaben von Befehlen (19.12.2026)
# Anlass: Nova las mit 'gh auth token' den GitHub-Schluessel aus, und er stand danach im Klartext im Chat - und damit
# beim KI-Anbieter. verschleiere() oben ist dafuer zu grob (schwaerzt auch Git-Nummern, "code: 12345", lange Zahlen):
# hier greift nur, was wirklich nach Schluessel aussieht, damit Nova mit Ausgaben und Quellcode weiter arbeiten kann.
_FORMATE = re.compile(
    r"(?<![A-Za-z0-9_\-])(?:"
    r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|glpat-[A-Za-z0-9_\-]{16,}|"        # GitHub, GitLab
    r"sk-[A-Za-z0-9_\-]{20,}|[sr]k_live_[A-Za-z0-9]{16,}|whsec_[A-Za-z0-9]{20,}|ak_[A-Za-z0-9_\-]{20,}|"
    r"gsk_[A-Za-z0-9]{20,}|xai-[A-Za-z0-9]{20,}|nvapi-[A-Za-z0-9_\-]{20,}|hf_[A-Za-z0-9]{20,}|rnd_[A-Za-z0-9]{20,}|"
    r"AIza[A-Za-z0-9_\-]{30,}|AQ\.[A-Za-z0-9_\-]{20,}|ya29\.[A-Za-z0-9_\-]{20,}|GOCSPX-[A-Za-z0-9_\-]{20,}|"   # Google
    r"(?:AKIA|ASIA)[0-9A-Z]{16}|npm_[A-Za-z0-9]{30,}|pypi-[A-Za-z0-9_\-]{30,}|dop_v1_[a-f0-9]{40,}|"
    r"SG\.[A-Za-z0-9_\-]{16,}\.[A-Za-z0-9_\-]{16,}|xox[abeoprs]-[A-Za-z0-9\-]{10,}|"
    r"\d{8,10}:AA[A-Za-z0-9_\-]{33}|[MNO][A-Za-z0-9_\-]{23,27}\.[A-Za-z0-9_\-]{6}\.[A-Za-z0-9_\-]{27,}|"    # Telegram, Discord
    r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{6,}"                               # JWT
    r")(?![A-Za-z0-9_\-])")
_WEBHOOK_ECHT = re.compile(r"https://(?:(?:canary\.|ptb\.)?discord(?:app)?\.com/api/webhooks/\d{5,}/[\w\-]{20,}"
                           r"|hooks\.slack\.com/services/T\w+/B\w+/\w{10,})")
_PRIVATER_SCHLUESSEL = re.compile(
    r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----(?=\s*(?:\\[rn])*\s*[A-Za-z0-9+/=:])"
    r"(?:(?:(?!-----BEGIN)[\s\S]){0,20000}?-----END (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----|[A-Za-z0-9+/=:,\-\s\\]{1,20000})")
_KOPFZEILE = re.compile(r"(?i)(\b(?:bearer|basic)\s+)([A-Za-z0-9_\-.=+/~]{16,})")
_ADRESSE_ZUGANG = re.compile(r"(://[^\s/:@'\"]{1,80}:)([^\s/@'\"]{3,})(?=@)")
_ADRESSE_WERT = re.compile(
    r"(?i)([?&](?:access_token|auth_token|api_?key|token|key|secret|sig|signature|password|pw|t)=)([^&\s\"'<>#]{16,})")
_KENNWORT_NAME = r"passw(?:or[dt]|d)|passphrase|kennwort|pwd|client[_\-]?secret|secret[_\-]?(?:access[_\-]?)?key|secret"
_TOKEN_NAME = r"token|api[_\-]?key|access[_\-]?key|private[_\-]?key|auth[_\-]?key"
_NAME_WERT = re.compile(
    rf"(?i)((?P<kw>{_KENNWORT_NAME})|(?:{_TOKEN_NAME}))(?P<ende>[_\-]?(?:value|wert|string|hash|\d))?"
    r"(?P<trenn>[\"']?[ \t]*(?::|=>|=)[ \t]*)"
    r"(?:\"(?P<dq>[^\"\s]{6,})\"|'(?P<sq>[^'\s]{6,})'|(?P<roh>[^\s\"',;]{6,}))")
_ENV_ZEILE = re.compile(r"(?m)^([ \t]*(?:export |set |\$env:)?(?P<name>[A-Z][A-Z0-9_]{2,60})[ \t]*=[ \t]*[\"']?)"
                        r"(?P<wert>[^\s\"']{6,})")
_FUELLWERT = re.compile(r"(?i)^(?:[$%<{\[(].*|none|null|true|false|undefined|string|changeme|example.*|your[_\-].*|dein[_\-e].*|"
                        r"x{3,}|\*{3,}.*|.*\*{4,}.*|\.{3,}|.*\u2026.*)$")
_PFAD = re.compile(r"^(?:[A-Za-z]:[\\/]|[~.]{0,2}[\\/])")
_ETIKETT = re.compile(r"(?i)^[a-z\u00e4\u00f6\u00fc\u00df_\-]*(?:passw|kennwort|token|secret|key|schl)[a-z\u00e4\u00f6\u00fc\u00df_\-]*$")
_FRAGT_NACH_GEHEIMEM = re.compile(
    r"(?i)auth[\s:]+token|print-(?:access|identity)-token|get-access-token|\.env\b|credentials?\b|passw|token|tok\.txt|"
    r"(?<![a-z] )secrets?(?![a-z ])|api[_\-]?key|id_(?:rsa|ed25519)|\.pem\b|\.key\b")   # nicht: "SCP Secret Laboratory"
_ALLEIN = re.compile(r"(?m)^([ \t]*[\"']?)([A-Za-z0-9_\-+/=]{24,})(?=[\"']?[ \t]*\r?$)")


def _ist_wert(wert: str, kennwort: bool, in_anfuehrung: bool) -> bool:
    """Ist das hinter 'token =' / 'password:' wirklich ein Geheimnis - oder Quellcode, ein Platzhalter, ein Pfad?"""
    w = wert.rstrip(",;")
    if len(w) < 6 or ERSATZ in w or _FUELLWERT.match(w) or _PFAD.match(w) or _ETIKETT.match(w):
        return False
    ziffern, buchstaben = sum(c.isdigit() for c in w), sum(c.isalpha() for c in w)
    if not in_anfuehrung:
        if any(c in "()[]{}<>" for c in w) or re.fullmatch(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+", w):
            return False                                   # Aufruf, Typ-Angabe, objekt.feld: Quellcode
        if re.fullmatch(r"[A-Za-z_]+\d?", w):
            return False                                   # gewoehnlicher Name
    if kennwort:
        return in_anfuehrung or ziffern >= 2 or any(not (c.isalnum() or c == "_") for c in w)
    return len(w) >= 12 and ziffern >= 1 and buchstaben >= 1 or len(w) >= 24 and w.lower() != w


def formate_schwaerzen(text: str) -> tuple[str, int]:
    """Nur Eindeutiges: bekannte Schluessel-Formate, private Schluessel, Webhooks. -> (Text, Anzahl)"""
    if not text:
        return text, 0
    n = 0

    def weg(m: re.Match) -> str:
        nonlocal n
        w = m.group(0)
        gemischt = any(c.isdigit() for c in w) or (any(c.islower() for c in w[8:]) and any(c.isupper() for c in w[8:]))
        if not gemischt or re.search(r"(?i)x{6,}|\.{3}|dein|your", w):
            return w                                       # Platzhalter aus einer Anleitung ("sk-ant-dein-schluessel")
        n += 1
        return ERSATZ

    for muster in (_PRIVATER_SCHLUESSEL, _WEBHOOK_ECHT, _FORMATE):
        text = muster.sub(weg, text)
    return text, n


def ausgabe_schwaerzen(text: str, befehl: str = "") -> tuple[str, int]:
    """Ausgabe eines Befehls, bevor sie die KI, den Chat oder eine Datei erreicht -> (Text, Anzahl). befehl: wonach
    gefragt wurde - bei 'gcloud auth print-access-token', 'type .env' usw. zaehlt auch ein namenloser Schluessel, der
    allein in einer Zeile steht. Git-Nummern und Pruefsummen (nur 0-9a-f) bleiben immer lesbar."""
    if not text:
        return text, 0
    text, n = formate_schwaerzen(text)
    zaehler = [n]

    def weg(davor: str) -> str:
        zaehler[0] += 1
        return davor + ERSATZ

    def kopf(m: re.Match) -> str:
        return weg(m.group(1)) if any(c.isdigit() for c in m.group(2)) or len(m.group(2)) >= 32 else m.group(0)

    def env(m: re.Match) -> str:
        name, wert = m.group("name"), m.group("wert")
        if not ist_geheimer_name(name) or re.search(r"COMMIT|GIT|SHA|FILE|PATH|PUBLIC", name):
            return m.group(0)
        return weg(m.group(1)) if _ist_wert(wert, bool(re.search(r"PASS|SECRET|_PIN$", name)), False) else m.group(0)

    def benannt(m: re.Match) -> str:
        wert = m.group("dq") or m.group("sq") or m.group("roh")
        fest = m.group("roh") is None
        if not _ist_wert(wert, bool(m.group("kw")), fest):
            return m.group(0)
        z = "" if not fest else ('"' if m.group("dq") else "'")
        rest = wert[len(wert.rstrip(",;")):] if not fest else ""
        return weg(m.group(0)[:m.start("trenn") - m.start(0)] + m.group("trenn") + z) + z + rest

    text = _KOPFZEILE.sub(kopf, text)
    text = _ADRESSE_ZUGANG.sub(lambda m: m.group(0) if _FUELLWERT.match(m.group(2)) or ERSATZ in m.group(0)
                               else weg(m.group(1)), text)
    text = _ADRESSE_WERT.sub(lambda m: weg(m.group(1)) if _wirkt_geheim(m.group(2)) or len(m.group(2)) >= 24
                             else m.group(0), text)
    text = _ENV_ZEILE.sub(env, text)
    text = _NAME_WERT.sub(benannt, text)
    if befehl and _FRAGT_NACH_GEHEIMEM.search(befehl):
        text = _ALLEIN.sub(lambda m: weg(m.group(1)) if _wirkt_geheim(m.group(2))
                           and not ("/" in m.group(2) and not re.search(r"[+=]", m.group(2)))
                           and not re.fullmatch(r"[0-9a-fA-F\-]+", m.group(2)) else m.group(0), text)
    return text, zaehler[0]


SCHWAERZ_HINWEIS = ("\n[{n} Geheimnis(se) in dieser Ausgabe geschwaerzt. Will dein Mensch den Wert sehen, fuehrt er den Befehl selbst aus. "
                    "Brauchst du so einen Schluessel, dann lies ihn INNERHALB eines Befehls/Skripts in eine Variable und "
                    "benutze ihn dort, ohne ihn auszugeben oder in eine Datei zu schreiben. Nicht auf Umwegen sichtbar "
                    "machen.]")
NICHT_SCHREIBEN = ("Nicht ausgefuehrt: Der Text enthaelt die Stelle \"" + ERSATZ + "\" - dort steht in Wirklichkeit ein "
                   "Schluessel, den du nicht siehst. So wuerdest du ihn ueberschreiben. Aendere mit datei_bearbeiten nur "
                   "die Stellen drumherum.")


def enthaelt_geheimnis(text: str) -> bool:
    """True, wenn im Text etwas Geheimnis-Artiges steckt (fuer Hinweise)."""
    return bool(text) and verschleiere(text) != text
