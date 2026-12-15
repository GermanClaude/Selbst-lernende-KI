"""Gruendlich: ein ANDERES Gehirn prueft Novas Arbeit (Owner-Wunsch 14.12.2026: "dass andere Gehirne die Aufgabe des
aktiven Gehirns ueberpruefen, z.B. bei Programmieraufgaben").

Ablauf (assistant/brain.py: Brain._gegenpruefen):
1. Was wurde getan? Aus dem Verlauf seit der Nachricht: Werkzeug-Aufrufe (Name + wichtigste Angaben) und - bei
   Code - der geschriebene Inhalt (gekuerzt). So prueft der Pruefer die echte Arbeit, nicht nur die Zusammenfassung.
2. Ein anderes gesundes Gehirn (gehirnwahl.ausweich_gehirn) bekommt Auftrag + Arbeit OHNE Werkzeuge und antwortet
   mit "OK" oder einer kurzen Liste konkreter Fehler.
3. Fehler gefunden -> Nova bekommt die Punkte und bessert EINMAL nach (falsche Hinweise darf sie begruendet
   ablehnen). Kein Endlos-Ping-Pong.
Kein anderes Gehirn eingerichtet -> keine Pruefung (ein Gehirn, das sich selbst prueft, findet wenig).
"""
from __future__ import annotations

import json
from dataclasses import dataclass

from .logging_setup import get_logger

logger = get_logger()

MAX_ARBEIT = 14_000      # so viel geschriebener Inhalt geht hoechstens an den Pruefer (Zeichen)
_SCHREIB_WERKZEUGE = ("datei_schreiben", "datei_bearbeiten", "datei_ersetzen", "code_schreiben", "patch_anwenden")
_CODE_ENDUNGEN = (".py", ".js", ".ts", ".tsx", ".jsx", ".html", ".css", ".java", ".cs", ".cpp", ".c", ".h", ".rs",
                  ".go", ".php", ".rb", ".kt", ".swift", ".ps1", ".bat", ".sh", ".sql", ".json", ".toml", ".yml",
                  ".yaml", ".gd", ".lua")

PRUEF_PROMPT = (
    "Du bist ein strenger, fairer Pruefer. Ein anderes KI-Gehirn (Nova) hat gerade einen Auftrag erledigt. "
    "Pruefe, ob der Auftrag VOLLSTAENDIG und KORREKT erledigt ist: echte Fehler (Logik, Syntax, fehlende Teile, "
    "falsche Annahmen, Sicherheitsluecken, Widersprueche zum Auftrag). Keine Stil-Vorlieben, keine Wiederholung "
    "von Bekanntem.\n\n"
    "Antworte GENAU so:\n- Ist alles in Ordnung: nur das Wort OK.\n- Sonst: eine Liste mit hoechstens 6 Punkten, "
    "jeder Punkt konkret (wo, was falsch, wie richtig), auf Deutsch.\n\n"
    "AUFTRAG:\n{auftrag}\n\nWAS NOVA GETAN HAT:\n{schritte}\n\nNOVAS ANTWORT:\n{antwort}\n"
)


@dataclass
class Ergebnis:
    ok: bool
    pruefer: str
    punkte: str
    anzeige: str
    auftrag_an_nova: str = ""


def _feld(obj, name, standard=None):
    return obj.get(name, standard) if isinstance(obj, dict) else getattr(obj, name, standard)


def _letzter_auftrag_index(nachrichten: list, auftrag: str) -> int:
    for i in range(len(nachrichten) - 1, -1, -1):
        m = nachrichten[i]
        if _feld(m, "role") != "user":
            continue
        inhalt = _feld(m, "content", "")
        text = inhalt if isinstance(inhalt, str) else " ".join(
            str(_feld(b, "text", "")) for b in (inhalt or []) if _feld(b, "type") == "text")
        if auftrag.strip()[:200] and auftrag.strip()[:200] in text:
            return i
    return max(0, len(nachrichten) - 1)


def _aufrufe(nachricht) -> list[tuple[str, dict]]:
    """[(werkzeug, argumente)] aus einer Assistenten-Nachricht (OpenAI- oder Claude-Format)."""
    aus = []
    for tc in _feld(nachricht, "tool_calls", None) or []:
        fn = _feld(tc, "function", {}) or {}
        try:
            args = json.loads(_feld(fn, "arguments", "") or "{}")
        except ValueError:
            args = {}
        aus.append((_feld(fn, "name", ""), args if isinstance(args, dict) else {}))
    inhalt = _feld(nachricht, "content", "")
    if isinstance(inhalt, list):
        for b in inhalt:
            if _feld(b, "type") == "tool_use":
                args = _feld(b, "input", {}) or {}
                aus.append((_feld(b, "name", ""), args if isinstance(args, dict) else {}))
    return aus


def schritte_seit(nachrichten: list, auftrag: str) -> dict:
    """Was seit dem Auftrag getan wurde: {'werkzeuge': [...], 'code': bool, 'text': str (fuer den Pruefer)}."""
    start = _letzter_auftrag_index(nachrichten, auftrag)
    zeilen: list[str] = []
    inhalte: list[str] = []
    code = False
    werkzeuge: list[str] = []
    for m in nachrichten[start + 1:]:
        if _feld(m, "role") != "assistant":
            continue
        for name, args in _aufrufe(m):
            werkzeuge.append(name)
            pfad = str(args.get("pfad") or args.get("path") or args.get("datei") or "")
            kurz = {k: (str(v)[:120]) for k, v in args.items() if k not in ("inhalt", "content", "text", "neu", "code")}
            zeilen.append(f"- {name} {json.dumps(kurz, ensure_ascii=False)[:300]}")
            if name in _SCHREIB_WERKZEUGE or any(k in args for k in ("inhalt", "code")):
                text = str(args.get("inhalt") or args.get("code") or args.get("neu") or args.get("text") or "")
                if pfad.lower().endswith(_CODE_ENDUNGEN) or name == "code_schreiben":
                    code = True
                if text:
                    inhalte.append(f"--- {pfad or name} ---\n{text}")
    arbeit = "\n\n".join(inhalte)
    if len(arbeit) > MAX_ARBEIT:
        arbeit = arbeit[:MAX_ARBEIT] + "\n[... gekuerzt ...]"
    text = "\n".join(zeilen[:60]) or "(keine Werkzeuge benutzt)"
    if arbeit:
        text += "\n\nGESCHRIEBENER INHALT:\n" + arbeit
    return {"werkzeuge": werkzeuge, "code": code, "text": text}


def pruefen(config, registry, tool_ctx, auftrag: str, antwort: str, schritte: dict, *, aktiv: str,
            gesundheit=None, fabrik=None) -> Ergebnis | None:
    """Ein anderes Gehirn prueft. None = keine Pruefung moeglich (kein anderes Gehirn / Fehler)."""
    from .gehirnwahl import ausweich_gehirn
    from .team import gehirn_label

    pruefer = ausweich_gehirn(config, aktiv, "code" if schritte.get("code") else "denken", gesundheit) \
        if gesundheit is not None else None
    if not pruefer:
        return None
    try:
        if fabrik is None:
            from .providers import build_provider as fabrik
        p = fabrik(config, "Du pruefst die Arbeit einer anderen KI.", registry, tool_ctx, provider_name=pruefer)
        roh = p.ask_once(PRUEF_PROMPT.format(auftrag=auftrag[:4000], schritte=schritte.get("text", "")[:20_000],
                                             antwort=antwort[:6000]), max_tokens=1500)
        nutzung = getattr(tool_ctx, "extra", {}).get("nutzung_dazu") if tool_ctx is not None else None
        if nutzung:
            nutzung(getattr(p, "usage", None))
    except Exception as exc:  # noqa: BLE001 - ohne Pruefung geht die Antwort trotzdem raus
        logger.info("Gegenpruefung durch %s ging nicht: %s", pruefer, exc)
        return None
    roh = (roh or "").strip()
    name = gehirn_label(pruefer)
    if not roh:
        return None
    if roh.upper().rstrip(".! ") == "OK" or roh.upper().startswith("OK\n") or roh.upper() == "OK.":
        return Ergebnis(True, name, "", f"\U0001F50D Gegenpr\u00fcfung durch {name}: alles in Ordnung.")
    punkte = roh[:3000]
    return Ergebnis(False, name, punkte, f"\U0001F50D Gegenpr\u00fcfung durch {name}:\n{punkte}",
                    auftrag_an_nova=(f"Gegenpruefung durch {name} (ein anderes Gehirn) hat Folgendes gefunden:\n"
                                     f"{punkte}\n\nPruefe jeden Punkt am echten Stand. Behebe, was stimmt; was nicht "
                                     "stimmt, lehne kurz begruendet ab. Danach eine kurze Zusammenfassung."))
