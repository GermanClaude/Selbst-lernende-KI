"""Berater-Kern: bei einer Entscheidung zwischen mehreren Optionen helfen (gewichtete Nutzwertanalyse).

Reine, netzfreie Logik (testbar). Vergleicht Optionen anhand gewichteter Kriterien und rechnet eine
Punktzahl 0-100 aus. Je Kriterium werden die Werte fair normiert (Spanne min..max): bei 'niedrig_besser'
(z.B. Preis) zaehlt wenig als gut, sonst viel. Das Ergebnis schlaegt die beste Option vor - mit kurzer
Begruendung. NUR eine Rechenhilfe: Kriterien und Gewichte gibst du vor, die Entscheidung triffst du selbst.
"""
from __future__ import annotations


def _zahl(x) -> float | None:
    """Rob- akzeptiert Zahl oder Zahl-als-Text ('1.299,00' / '1,299.00' / '19,99')."""
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x or "").strip()
    if not s:
        return None
    s = s.replace(" ", "")
    hat_komma, hat_punkt = "," in s, "." in s
    if hat_komma and hat_punkt:
        dez = "," if s.rfind(",") > s.rfind(".") else "."
        s = s.replace("." if dez == "," else ",", "").replace(dez, ".")
    elif hat_komma:
        teile = s.split(",")
        s = s.replace(",", ".") if (len(teile) == 2 and 1 <= len(teile[1]) <= 2) else s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def _werte(option: dict) -> dict:
    """Die Werte einer Option als {kriterium: zahl} - akzeptiert ein dict ODER eine Liste
    aus {kriterium, wert} (letzteres ist strict-Schema-freundlich fuers Werkzeug)."""
    roh = option.get("werte")
    aus: dict[str, float] = {}
    if isinstance(roh, dict):
        for k, v in roh.items():
            z = _zahl(v)
            if z is not None:
                aus[str(k)] = z
    elif isinstance(roh, list):
        for e in roh:
            if isinstance(e, dict):
                name = str(e.get("kriterium") or e.get("name") or "").strip()
                z = _zahl(e.get("wert"))
                if name and z is not None:
                    aus[name] = z
    return aus


def _kriterien(kriterien, optionen_werte: list[dict]) -> list[dict]:
    """Kriterien aufbereiten; fehlen sie, aus den Werten ableiten (alle gleich, hoch = besser)."""
    aus: list[dict] = []
    if kriterien:
        for k in kriterien:
            if not isinstance(k, dict):
                continue
            name = str(k.get("name", "")).strip()
            if not name:
                continue
            g = _zahl(k.get("gewicht"))
            aus.append({"name": name, "gewicht": max(0.0, g if g is not None else 1.0),
                        "niedrig_besser": bool(k.get("niedrig_besser"))})
    else:
        gesehen: list[str] = []
        for werte in optionen_werte:
            for key in werte:
                if key not in gesehen:
                    gesehen.append(key)
        aus = [{"name": n, "gewicht": 1.0, "niedrig_besser": False} for n in gesehen]
    return aus


def entscheiden(optionen, kriterien=None) -> dict:
    """Optionen gewichtet vergleichen.

    optionen: [{name, werte: {kriterium: zahl} ODER [{kriterium, wert}]}, ...]
    kriterien (optional): [{name, gewicht?=1, niedrig_besser?=false}, ...] - ohne Angabe aus den Werten.
    Rueckgabe: {ergebnis: [{name, punkte(0-100), beitraege, empfehlung}], empfehlung, begruendung}.
    """
    opts = []
    for o in (optionen or []):
        if isinstance(o, dict) and str(o.get("name", "")).strip():
            opts.append({"name": str(o["name"]).strip(), "werte": _werte(o)})
    if not opts:
        return {"ergebnis": [], "empfehlung": None, "begruendung": "Keine Optionen angegeben."}
    if len(opts) == 1:
        return {"ergebnis": [{"name": opts[0]["name"], "punkte": 100.0, "beitraege": {}, "empfehlung": True}],
                "empfehlung": opts[0]["name"],
                "begruendung": f"Nur eine Option ({opts[0]['name']}) - da gibt es nichts zu vergleichen."}

    krit = _kriterien(kriterien, [o["werte"] for o in opts])
    if not krit:
        return {"ergebnis": [{"name": o["name"], "punkte": 0.0, "beitraege": {}, "empfehlung": (i == 0)}
                             for i, o in enumerate(opts)],
                "empfehlung": None,
                "begruendung": "Keine Kriterien zum Vergleichen - gib Kriterien (mit Gewicht) an."}

    gesamt_gewicht = sum(k["gewicht"] for k in krit) or 1.0
    norm: dict[tuple[str, str], float] = {}
    fehlend = False
    for k in krit:
        vorhanden = {o["name"]: o["werte"][k["name"]] for o in opts if k["name"] in o["werte"]}
        lo = min(vorhanden.values()) if vorhanden else 0.0
        hi = max(vorhanden.values()) if vorhanden else 0.0
        for o in opts:
            if o["name"] in vorhanden:
                n = 0.5 if hi == lo else (vorhanden[o["name"]] - lo) / (hi - lo)
                if k["niedrig_besser"]:
                    n = 1.0 - n
            else:
                n = 0.5           # fehlender Wert -> neutral (und wird in der Begruendung erwaehnt)
                fehlend = True
            norm[(o["name"], k["name"])] = n

    ergebnis = []
    for o in opts:
        beitraege = {k["name"]: round(norm[(o["name"], k["name"])] * k["gewicht"], 4) for k in krit}
        punkte = round(sum(beitraege.values()) / gesamt_gewicht * 100, 1)
        ergebnis.append({"name": o["name"], "punkte": punkte, "beitraege": beitraege})
    ergebnis.sort(key=lambda e: -e["punkte"])
    for i, e in enumerate(ergebnis):
        e["empfehlung"] = (i == 0)

    sieger = ergebnis[0]["name"]
    staerken = sorted(krit, key=lambda k: -(norm[(sieger, k["name"])] * k["gewicht"]))
    top = [k["name"] for k in staerken[:2] if norm[(sieger, k["name"])] > 0.5]
    gleichstand = len(ergebnis) > 1 and abs(ergebnis[0]["punkte"] - ergebnis[1]["punkte"]) < 0.1
    if gleichstand:
        begruendung = f"Sehr knapp - {ergebnis[0]['name']} und {ergebnis[1]['name']} liegen fast gleichauf."
    else:
        begruendung = f"{sieger} liegt vorn" + (f" - vor allem bei: {', '.join(top)}." if top else ".")
    if fehlend:
        begruendung += " (Einige Werte fehlten und wurden neutral gewertet.)"
    return {"ergebnis": ergebnis, "empfehlung": sieger, "begruendung": begruendung}
