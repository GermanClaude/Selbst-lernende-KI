"""Marktplatz-Katalog bauen und unterschreiben (NUR fuer den Herausgeber, lokal).

Liest die Paket-Quelle (packaging/marktplatz/pakete.json: Skills + Ablaeufe), prueft jedes Paket mit denselben
Regeln wie jede Nova (skill_pruefung) und baut daraus mit assistant.marktplatz.katalog_bauen die signierte Datei
marktplatz.json. Der private Schluessel wird nur gelesen und nie ausgegeben.

  py -3 packaging/marktplatz_herausgeben.py --pruefen
  py -3 packaging/marktplatz_herausgeben.py --schluessel %USERPROFILE%/.nova-premium/privat.pem --ziel out/marktplatz.json
      [--alt alte/marktplatz.json] [--auch-pruefen] [--sperren <paket-id oder hash> ...]

Danach: marktplatz.json als Asset an das Release "marktplatz" im Kanal GermanClaude/Selbst-lernende-KI hochladen
(das Release MUSS eine Vorabversion sein, sonst haelt der Updater es fuer die neueste Nova-Version):
  gh release create marktplatz --prerelease --repo GermanClaude/Selbst-lernende-KI marktplatz.json   (erstes Mal)
  gh release upload marktplatz marktplatz.json --clobber --repo GermanClaude/Selbst-lernende-KI       (spaeter)
Einreichungen von Nutzern (Feedback-Mails mit der Marke [[NOVA-MARKTPLATZ-EINREICHUNG]]) als Textdatei mit
--einreichungen <datei> dazugeben.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
if str(WURZEL) not in sys.path:
    sys.path.insert(0, str(WURZEL))

from assistant import marktplatz as MP  # noqa: E402
from assistant import skill_pruefung as SP  # noqa: E402

QUELLE = Path(__file__).resolve().parent / "marktplatz" / "pakete.json"


def pakete_aus_quelle(pfad: Path) -> list[dict]:
    roh = json.loads(Path(pfad).read_text(encoding="utf-8"))
    autor = str(roh.get("autor") or "Nova-Team")
    version = str(roh.get("version") or "1.0")
    aus = []
    for s in roh.get("skills") or []:
        aus.append(MP.paket_roh("skill", s["name"], {"anweisung": s["anweisung"]}, s.get("autor") or autor,
                                str(s.get("version") or version), s.get("beschreibung") or ""))
    for a in roh.get("ablaeufe") or []:
        aus.append(MP.paket_roh("ablauf", a["name"], {"schritte": a["schritte"]}, a.get("autor") or autor,
                                str(a.get("version") or version), a.get("beschreibung") or ""))
    return aus


def pruefbericht(pakete: list[dict]) -> int:
    """Jedes Paket pruefen und ausgeben. -> Anzahl Pakete, die nicht 'ok' sind."""
    nicht_ok = 0
    for p in pakete:
        b = SP.pruefen(p)
        zeichen = {"ok": "OK  ", "pruefen": "PRUEF", "abgelehnt": "NEIN"}.get(b.ergebnis, "?")
        print(f"[{zeichen}] {p['art']:6} {p['name']}  ({p['id']})")
        if b.ergebnis != SP.ERGEBNIS_OK:
            nicht_ok += 1
            for f in b.funde:
                print(f"        - {f.stufe}: {f.grund} [{f.stelle}] {f.auszug}")
    return nicht_ok


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Nova-Marktplatz-Katalog bauen (Herausgeber)")
    ap.add_argument("--pakete", default=str(QUELLE), help="Paket-Quelle (JSON mit skills/ablaeufe)")
    ap.add_argument("--einreichungen", help="Textdatei mit Einreichungen (Feedback-Mails)")
    ap.add_argument("--pruefen", action="store_true", help="nur pruefen, nichts bauen")
    ap.add_argument("--schluessel", help="privater Schluessel (PEM) - wird nur gelesen")
    ap.add_argument("--ziel", help="Ausgabedatei marktplatz.json")
    ap.add_argument("--alt", help="bisherige marktplatz.json (Pakete bleiben, neue Versionen ersetzen alte)")
    ap.add_argument("--auch-pruefen", action="store_true", help="auch Pakete mit 'braucht Pruefung' aufnehmen")
    ap.add_argument("--sperren", nargs="*", default=[], help="Paket-Kennungen oder Hashes zurueckziehen")
    a = ap.parse_args(argv)

    pakete = pakete_aus_quelle(Path(a.pakete))
    nicht_ok = pruefbericht(pakete)
    print(f"{len(pakete)} Paket(e), davon {nicht_ok} nicht 'ok'.")
    if a.pruefen:
        return 0 if nicht_ok == 0 else 1
    if not a.schluessel or not a.ziel:
        print("Zum Bauen braucht es --schluessel und --ziel.", file=sys.stderr)
        return 2
    eingaben: list = list(pakete)
    if a.einreichungen:
        eingaben.append(Path(a.einreichungen).read_text(encoding="utf-8"))
    alt = json.loads(Path(a.alt).read_text(encoding="utf-8")) if a.alt else None
    try:
        erg = MP.katalog_bauen(eingaben, a.schluessel, ziel=a.ziel, alter_katalog=alt, auch_pruefen=a.auch_pruefen,
                               gesperrt=a.sperren)
    except MP.MarktplatzFehler as exc:
        print(f"Abbruch: {exc}", file=sys.stderr)
        return 1
    for e in erg["aufgenommen"]:
        print(f"aufgenommen: {e['name']} {e['version']}")
    for e in erg["verworfen"]:
        print(f"verworfen:   {e['name']} - {e['grund']}")
    print(f"Katalog mit {erg['anzahl']} Paket(en) geschrieben: {a.ziel}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
