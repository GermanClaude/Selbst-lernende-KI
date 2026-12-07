"""Auftrag 8 (P1.4/P2): Aenderungsjournal, Freigaben mit Ablauf, Kontingent/Kostenwarnung und
Wegwerf-E-Mail - als Mixin aus controller.py ausgelagert (Auftrag 12: reine Umstrukturierung,
kein Verhaltenswechsel; die Methoden laufen unveraendert an AppController).
"""
from __future__ import annotations


class Auftrag8Mixin:
    # -- Aenderungsjournal (Auftrag 8, P1.4) -------------------------------------
    def journal_aktion(self, body: dict) -> dict:
        """Protokoll-Reiter: Dateiaenderungen auflisten und einzeln zuruecknehmen.

        {"aktion":"liste"}         -> die letzten Eintraege (neueste zuerst).
        {"aktion":"zurueck","nr":N} -> Eintrag N byte-genau zuruecknehmen.
        Es wird nie etwas hart geloescht: Zuruecknehmen stellt aus der Sicherung wieder her oder
        verschiebt eine neu angelegte Datei in die Sicherung.
        """
        from .. import journal as _journal
        jrnl = _journal.Journal(self.permissions.workspace_root)
        aktion = str((body or {}).get("aktion") or "liste")

        if aktion in ("zurueck", "rueckgaengig", "undo"):
            try:
                nr = int((body or {}).get("nr"))
            except (TypeError, ValueError):
                return {"ok": False, "error": "Welchen Eintrag? Bitte eine Nummer angeben."}
            try:
                res = jrnl.zurueck(nr)
            except _journal.JournalFehler as fehler:
                return {"ok": False, "error": str(fehler)}
            res["eintraege"] = self._journal_liste(jrnl)
            return res

        return {"ok": True, "eintraege": self._journal_liste(jrnl)}

    def _journal_liste(self, jrnl) -> list[dict]:
        """Die letzten 50 Journal-Eintraege fuer die Oberflaeche aufbereiten (neueste zuerst)."""
        eintraege = jrnl.eintraege()[-50:]
        aus: list[dict] = []
        for e in reversed(eintraege):
            from pathlib import Path as _P
            aus.append({
                "nr": e.get("nr"),
                "zeit": e.get("zeit"),
                "aktion": e.get("aktion", ""),
                "grund": e.get("grund", ""),
                "datei": _P(str(e.get("pfad", "?"))).name,
                "pfad": str(e.get("pfad", "")),
                "umkehrbar": bool(e.get("sicherung")) or e.get("groesse_vorher") is None,
            })
        return aus

    # -- Freigaben mit Ablauf (Auftrag 8, P2.1 / P3) -----------------------------
    def _freigaben_status(self) -> dict:
        try:
            from .. import freigaben as F
            return {"aktiv": self._freigaben.aktive(), "namen": sorted(F.BEKANNT.items())}
        except Exception:  # noqa: BLE001
            return {"aktiv": [], "namen": []}

    def freigaben_aktion(self, body: dict) -> dict:
        """Oberflaeche: Freigaben anzeigen/erteilen/widerrufen. Erteilen/Widerrufen ist eine bewusste
        Nutzer-Handlung in der App (nicht ueber ein Werkzeug der KI)."""
        aktion = str((body or {}).get("aktion") or "liste")
        if aktion in ("geben", "erteilen"):
            res = self._freigaben.erteilen(str((body or {}).get("name") or ""),
                                           (body or {}).get("minuten"))
        elif aktion in ("weg", "widerrufen"):
            name = str((body or {}).get("name") or "")
            res = {"ok": True} if name == "alle" and (self._freigaben.alle_widerrufen() or True) \
                else self._freigaben.widerrufen(name)
        else:
            res = {"ok": True}
        res = dict(res)
        res["status"] = self._freigaben_status()
        self._state_changed()
        return res

    # -- Kontingent / Kostenwarnung (Auftrag 8, P2.3 / P3) -----------------------
    def _kontingent_status(self) -> dict:
        try:
            return {"heute_eur": self._kontingent.heute_eur(),
                    "schwelle_eur": float(getattr(self.config.conversation, "kosten_warnung_eur", 0.0) or 0.0),
                    "kostenlos": bool(getattr(self.config, "kostenlos", False))}
        except Exception:  # noqa: BLE001
            return {"heute_eur": 0.0, "schwelle_eur": 0.0, "kostenlos": False}

    def kontingent_aktion(self, body: dict) -> dict:
        """Oberflaeche: Kosten-Warnschwelle (Euro/Tag) setzen. 0 = aus. Nur Warnung, nie ein Stopp."""
        from .. import einstellungen
        if "schwelle" in (body or {}):
            res = einstellungen.schreiben(self.config.project_root, self.config, "conversation",
                                          "kosten_warnung_eur", (body or {}).get("schwelle"))
            if not res.get("ok"):
                return {"ok": False, "error": res.get("error"), "status": self._kontingent_status()}
        self._state_changed()
        return {"ok": True, "status": self._kontingent_status()}

    # -- Wegwerf-E-Mail (Premium-Funktion premium_wegwerf_email) ------------------
    _WEGWERF_GESPERRT = {"ok": False, "error": "Wegwerf-E-Mail ist eine Premium-Funktion. Schalte Premium "
                         "frei (/novaaiupdate <Schluessel>), dann steht sie hier bereit."}

    def _wegwerf_frei(self) -> bool:
        # Auf ausdruecklichen Wunsch des Besitzers NICHT mehr an Premium gebunden - die Wegwerf-Mail
        # soll ueberall funktionieren. (Wieder als Premium-Funktion einschraenken? Dann hier die
        # Pruefung reaktivieren: premium.stufe(root) + "premium_wegwerf_email" in premium.features(root).)
        return True

    def _wegwerf_pfad(self):
        from pathlib import Path
        return Path(self.config.project_root) / "data" / "wegwerfmail.json"

    def _wegwerf_laden(self):
        import json
        try:
            d = json.loads(self._wegwerf_pfad().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return d if isinstance(d, dict) and d.get("token") and d.get("adresse") else None

    def _wegwerf_speichern(self, pf) -> None:
        import json
        import os
        p = self._wegwerf_pfad()
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(p.suffix + ".tmp")
            tmp.write_text(json.dumps(pf, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, p)   # atomar: kein halbes Postfach-File bei Absturz
        except OSError:
            pass

    # Tageslimit fuers NEU-Anlegen (frei 2, Premium 10, Max/Allrounder/Dev/Owner unbegrenzt).
    def _wegwerf_limit_pfad(self):
        from pathlib import Path
        return Path(self.config.project_root) / "data" / "wegwerfmail-limit.json"

    def _wegwerf_limit_laden(self):
        import json
        try:
            d = json.loads(self._wegwerf_limit_pfad().read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else None
        except (OSError, ValueError):
            return None

    def _wegwerf_limit_speichern(self, daten) -> None:
        import json
        import os
        p = self._wegwerf_limit_pfad()
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(p.suffix + ".tmp")
            tmp.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, p)
        except OSError:
            pass

    def wegwerfmail_zustand(self) -> dict:
        """Wegwerf-Mail-Seite: aktuelle Adresse + eingegangene Mails (oder gesperrt, wenn kein Premium)."""
        from .. import wegwerfmail
        if not self._wegwerf_frei():
            return {"ok": True, "frei": False}
        pf = self._wegwerf_laden()
        if not pf:
            return {"ok": True, "frei": True, "adresse": None, "nachrichten": [], **self._wegwerf_limit_info()}
        try:
            msgs = wegwerfmail.nachrichten(pf["token"], server=pf.get("server"))
        except wegwerfmail.WegwerfFehler as exc:
            return {"ok": True, "frei": True, "adresse": pf["adresse"], "nachrichten": [], "hinweis": str(exc),
                    **self._wegwerf_limit_info()}
        from .. import otp
        for m in msgs:                       # Einmalcodes erkennen und ANBIETEN (nie automatisch eintragen)
            t = otp.pruefe(m.get("betreff", ""), m.get("intro", ""))
            if t and t["heikel"]:
                m["otp_gesperrt"] = True     # Passwort/Konto/Zahlung: bewusst nicht anbieten
            elif t:
                m["otp"] = t["code"]
        return {"ok": True, "frei": True, "adresse": pf["adresse"], "nachrichten": msgs, **self._wegwerf_limit_info()}

    def _wegwerf_limit_info(self) -> dict:
        """Tageslimit-Stand fuer die Anzeige: Stufe, Limit (None=unbegrenzt), schon benutzt, Rest."""
        from .. import premium, wegwerfmail
        stufe = premium.stufe(self.config.project_root)
        heute = wegwerfmail.heute()
        limit = wegwerfmail.tageslimit(stufe)
        benutzt = wegwerfmail.zaehler_fuer_tag(self._wegwerf_limit_laden(), heute)
        return {"limit": limit, "benutzt": benutzt,
                "rest": (None if limit is None else max(0, limit - benutzt))}

    def wegwerfmail_neu(self) -> dict:
        """Ein neues Wegwerf-Postfach anlegen (ersetzt das bisherige) - begrenzt pro Tag."""
        from .. import premium, wegwerfmail
        if not self._wegwerf_frei():
            return dict(self._WEGWERF_GESPERRT)
        stufe = premium.stufe(self.config.project_root)
        heute = wegwerfmail.heute()
        daten = self._wegwerf_limit_laden()
        erlaubt, limit, _benutzt = wegwerfmail.darf_anlegen(daten, stufe, heute)
        if not erlaubt:   # freundlich, mit Premium-Hinweis, kein stilles Scheitern
            return {"ok": False, "limit_erreicht": True, "error": wegwerfmail.limit_meldung(stufe, limit),
                    **self._wegwerf_limit_info()}
        try:
            pf = wegwerfmail.erzeuge()
        except wegwerfmail.WegwerfFehler as exc:
            return {"ok": False, "error": str(exc)}
        self._wegwerf_speichern(pf)
        self._wegwerf_limit_speichern(wegwerfmail.nach_anlegen(daten, heute))   # erst nach Erfolg zaehlen
        return {"ok": True, "adresse": pf["adresse"], **self._wegwerf_limit_info()}

    def wegwerfmail_lesen(self, mid) -> dict:
        """Eine eingegangene Mail im Volltext holen."""
        from .. import wegwerfmail
        if not self._wegwerf_frei():
            return dict(self._WEGWERF_GESPERRT)
        pf = self._wegwerf_laden()
        if not pf:
            return {"ok": False, "error": "Noch kein Postfach - leg zuerst eins an."}
        try:
            m = wegwerfmail.nachricht(pf["token"], str(mid), server=pf.get("server"))
        except wegwerfmail.WegwerfFehler as exc:
            return {"ok": False, "error": str(exc)}
        from .. import otp
        t = otp.pruefe(m.get("betreff", ""), m.get("text", ""))
        if t and t["heikel"]:
            m["otp_gesperrt"] = True          # Passwort/Konto/Zahlung: bewusst nicht anbieten
            m["otp_grund"] = t["grund"]
        elif t:
            m["otp"] = t["code"]              # erkannter Einmalcode - nur zum Anbieten/Kopieren
        return {"ok": True, "nachricht": m}

