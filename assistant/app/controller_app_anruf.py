"""App-Anruf im Controller (assistant/app_anruf.py, Vertrag mit der Handy-App: docs/APP-ANRUF.md).

Nova laesst die Nova-Handy-App klingeln - kostenlos, ohne Telefonanbieter. Was der Mensch im Anruf sagt,
beantwortet Novas normales Gehirn: dieselben Werkzeuge, Regeln und Rueckfragen wie im Chat (wie beim
Telefon-Gespraech _gespraech_text). Die Antwort steht wie gewohnt im Chat und geht zusaetzlich Satz fuer Satz
in den Anruf (das Handy liest vor). Rueckfragen ("Darf ich ...?") stellt Nova im Anruf - "ja" oder "nein".
Legt der Mensch auf, laeuft eine angefangene Antwort im Chat zu Ende (Rueckfragen dann wieder im Chat).

Eigene Datei, damit controller.py nur wenige Zeilen dazubekommt (Mixin, Werkzeug-Anbindung, Mithoerer)."""
from __future__ import annotations

import time

from ..logging_setup import get_logger

logger = get_logger()

ANRUF_SYMBOL = "\U0001F4DE"
ZIEL_DATEI = "app_anruf_ziel.json"   # data/: Link der Handy-Nova (Cloud), ueber die die PC-Nova anruft


def ziel_aus_link(link: str) -> tuple[str, str] | None:
    """Aus dem Verbindungs-Link der Handy-App (https://host/?t=SCHLUESSEL): (Basis, Schluessel) - sonst None."""
    from urllib.parse import parse_qs, urlsplit

    teile = urlsplit(str(link or "").strip())
    if teile.scheme not in ("http", "https") or not teile.hostname:
        return None
    schluessel = (parse_qs(teile.query).get("t") or [""])[0].strip()
    if len(schluessel) < 16:
        return None
    return f"{teile.scheme}://{teile.netloc}", schluessel


def weiterleiten(basis: str, schluessel: str, body: dict, timeout: float = 15.0) -> dict:
    """POST /api/app-anruf an die Handy-Nova (Schluessel nur im Kopf, nie in der Adresse oder im Protokoll)."""
    import json
    import urllib.request

    anfrage = urllib.request.Request(basis.rstrip("/") + "/api/app-anruf", data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json", "X-KI-Token": schluessel},
                                     method="POST")
    with urllib.request.urlopen(anfrage, timeout=timeout) as r:  # noqa: S310 - Adresse hat der Owner hinterlegt
        return json.loads(r.read().decode("utf-8") or "{}")


class AppAnrufMixin:
    """Braucht vom Controller: config, permissions, brain, busy, _lock, primary, _answer, _notice, _release."""

    _APP_ANRUF_WARTEN_S = 90.0      # so lange wartet eine Aeusserung, wenn Nova gerade etwas anderes macht
    _APP_ANRUF_BESCHAEFTIGT_S = 4.0  # danach sagt Nova im Anruf, dass sie noch beschaeftigt ist

    @staticmethod
    def _app_anruf_hinweis(anlass: str) -> str:
        """Einmal-Hinweis fuer das Gehirn (wie _TELEFON_HINWEIS): kurz und gesprochen antworten."""
        return ("[ANRUF ueber die Nova-App: Das hat dein Mensch gerade im Anruf gesagt (Spracherkennung am Handy, "
                "kann Hoerfehler haben). Anlass des Anrufs: " + (anlass or "-") + ". Erledige es mit deinen "
                "Werkzeugen wie sonst auch. Antworte kurz in gesprochener Sprache: ein bis drei kurze Saetze, das "
                "Wichtigste zuerst, kein Markdown, keine Listen, keine Links, keine Emojis - das Handy liest jeden "
                "Satz sofort vor. Rueckfragen vor heiklen Aktionen stellt das System automatisch im Anruf.]\n")

    # -- Anbindung -------------------------------------------------------------------------------
    def _app_anruf_dienst(self):
        """Der (eine) Anruf-Dienst dieser Nova - an die Haupt-Spur gebunden (Neben-Spuren nur, wenn sonst
        niemand antwortet). Tests tauschen app_anruf.DIENST aus."""
        from .. import app_anruf as AA

        d = AA.DIENST
        besitzer = d.besitzer
        frei = besitzer is None or getattr(besitzer, "_closing", False)
        if besitzer is not self and (getattr(self, "primary", True) or frei):
            d.einrichten(besitzer=self, antworten=self._app_anruf_antworten, on_verpasst=self._app_anruf_verpasst,
                         on_ende=self._app_anruf_ende, begruessung=self._app_anruf_begruessung)
        return d

    # -- Schnittstelle (server.py) ---------------------------------------------------------------
    def app_anruf_aktion(self, body: dict) -> dict:
        """POST /api/app-anruf: annehmen | ablehnen | sagen | auflegen | testen."""
        from .. import app_anruf as AA

        body = body if isinstance(body, dict) else {}
        aktion = str(body.get("aktion") or "").strip().lower()
        aid = str(body.get("aid") or "").strip()[:64]
        d = self._app_anruf_dienst()
        if aktion == "annehmen":
            return d.annehmen(aid)
        if aktion == "ablehnen":
            return d.ablehnen(aid)
        if aktion == "sagen":
            return d.sagen(aid, str(body.get("text") or ""))
        if aktion == "auflegen":
            return d.auflegen(aid)
        if aktion == "klingeln":       # von einer anderen eigenen Nova (PC -> Handy-Nova), mit Schluessel
            r = d.klingeln(str(body.get("grund") or "pc")[:40], str(body.get("text") or "")[:300])
            return {"ok": True, "aid": r.get("aid")} if r.get("ok") else r
        if aktion == "ziel":           # Link der Handy-Nova hinterlegen ("" = entfernen)
            return self._app_anruf_ziel_setzen(str(body.get("link") or ""))
        if aktion == "ziel_zeigen":
            z = self._app_anruf_ziel()
            return {"ok": True, "gesetzt": bool(z), "host": (z[0].split("://", 1)[-1] if z else "")}
        if aktion == "testen" and self._app_anruf_ziel() is not None:
            return self._app_anruf_weiter({"aktion": "testen"})
        if aktion == "testen":
            r = d.klingeln(AA.TEST_GRUND, AA.TEST_TEXT, verzoegerung=AA.TEST_VERZOEGERUNG_S)
            if r.get("ok"):
                r["text"] = ("In 3 Sekunden klingelt dein Handy (Nova-App)." if self._app_anruf_handy_da() else
                             "In 3 Sekunden klingelt es \u2013 aber die Nova-App hat sich gerade nicht gemeldet. "
                             "Ist sie auf dem Handy mit Nova verbunden?")
            return r
        return {"ok": False, "error": "Unbekannte Aktion."}

    def app_anruf_abrufen(self, warte=0.0, aid: str = "", z=None, ab=0) -> dict:
        """GET /api/app-anruf (ohne aid: klingelt es?) und /api/app-anruf/antwort (mit aid: Saetze zu z)."""
        d = self._app_anruf_dienst()
        if aid:
            return d.antwort(str(aid)[:64], z, ab, warte)
        return {"ok": True, "anruf": d.warte_auf_klingeln(warte, kanal="anruf")}

    def _app_anruf_handy_da(self) -> bool:
        from .. import app_anruf as AA
        from ..handy_app import KANAL

        return AA.DIENST.handy_erreichbar() or KANAL.verbunden()

    # -- Weiterleitung PC -> Handy-Nova (die App fragt meist bei der Cloud-Nova nach, nicht beim PC) -----------
    def _app_anruf_ziel_pfad(self):
        from pathlib import Path

        return Path(self.config.project_root) / "data" / ZIEL_DATEI

    def _app_anruf_ziel(self) -> tuple[str, str] | None:
        import json
        import os

        if os.environ.get("NOVA_CLOUD") == "1":
            return None     # die Cloud-Nova ist selbst das Ziel
        try:
            roh = json.loads(self._app_anruf_ziel_pfad().read_text(encoding="utf-8"))
            return ziel_aus_link(str(roh.get("link") or ""))
        except (OSError, ValueError, AttributeError):
            return None

    def _app_anruf_ziel_setzen(self, link: str) -> dict:
        import json

        pfad = self._app_anruf_ziel_pfad()
        if not link.strip():
            try:
                pfad.unlink()
            except OSError:
                pass
            return {"ok": True, "gesetzt": False, "host": ""}
        ziel = ziel_aus_link(link)
        if ziel is None:
            return {"ok": False, "error": "Das ist kein Verbindungs-Link der Handy-App (https://\u2026/?t=\u2026)."}
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_text(json.dumps({"link": link.strip()}), encoding="utf-8")
        return {"ok": True, "gesetzt": True, "host": ziel[0].split("://", 1)[-1]}

    def _app_anruf_weiter(self, body: dict) -> dict:
        ziel = self._app_anruf_ziel()
        if ziel is None:
            return {"ok": False, "error": "Kein Link zur Handy-Nova hinterlegt."}
        try:
            r = weiterleiten(ziel[0], ziel[1], body)
        except Exception as exc:  # noqa: BLE001 - Netz/Server: verstaendlich melden
            return {"ok": False, "error": f"Die Handy-Nova ({ziel[0].split('://', 1)[-1]}) ist nicht erreichbar "
                                          f"({type(exc).__name__})."}
        if not isinstance(r, dict) or not r.get("ok"):
            return {"ok": False, "error": (r or {}).get("error") if isinstance(r, dict) else "Unerwartete Antwort."}
        if body.get("aktion") == "testen":
            r["text"] = "In 3 Sekunden klingelt dein Handy (\u00fcber deine Handy-Nova)."
        return r

    # -- Werkzeug 'anrufen' (Weg "app") ----------------------------------------------------------
    def _app_anruf_klingeln(self, anliegen: str, grund: str = "") -> str:
        """Laesst die Nova-App klingeln und kehrt SOFORT zurueck (das Gespraech laeuft danach von selbst)."""
        from .. import app_anruf as AA

        if self._app_anruf_ziel() is not None:
            r = self._app_anruf_weiter({"aktion": "klingeln", "grund": "pc", "text": anliegen})
            if r.get("ok"):
                return ("Es klingelt auf deinem Handy (Nova-App, ueber deine Handy-Nova in der Cloud). Das Gespraech "
                        "fuehrt die Handy-Nova mit dem Anlass, den du mitgegeben hast. Beende diese Antwort jetzt mit "
                        "einem kurzen Satz.")
            logger.info("App-Anruf: Weiterleitung ging nicht (%s) - klingle hier", r.get("error"))

        r = self._app_anruf_dienst().klingeln(grund or AA.GRUND_NOVA, anliegen)
        if not r.get("ok"):
            return f"Anruf ging nicht: {r.get('error') or 'unbekannter Fehler'}"
        text = ("Es klingelt auf deinem Handy (Anruf ueber die Nova-App, kostenlos). Nimmt er ab, sprecht ihr direkt "
                "miteinander - was er sagt, bekommst du als neue Nachricht und beantwortest es kurz. Geht er nicht "
                "ran, steht der Anlass nach 45 Sekunden im Chat. Beende diese Antwort jetzt mit einem kurzen Satz.")
        if not self._app_anruf_handy_da():
            text += (" Achtung: Die Nova-App hat sich zuletzt nicht gemeldet (Handy aus, kein Netz oder App nicht "
                     "verbunden) - vermutlich klingelt es nicht.")
        return text

    # -- Rueckrufe des Dienstes ------------------------------------------------------------------
    def _app_anruf_begruessung(self, grund: str, text: str) -> list[str]:
        from .. import app_anruf as AA

        name = str(getattr(getattr(self.config, "ki", None), "name", "") or "Nova")
        return AA.standard_begruessung(grund, text, name)

    def _app_anruf_verpasst(self, grund: str, text: str) -> None:
        anlass = text or grund
        hinweis = "" if self._app_anruf_handy_da() else (
            " Die Nova-App war nicht erreichbar (Handy aus, kein Netz oder App nicht verbunden).")
        self._notice(f"{ANRUF_SYMBOL} Verpasster Anruf \u2013 {anlass}{hinweis}", "info")

    def _app_anruf_ende(self, info: dict) -> None:
        from .. import app_anruf as AA

        status = (info or {}).get("status")
        if status == AA.ABGELEHNT:
            self._notice(f"{ANRUF_SYMBOL} Anruf abgelehnt \u2013 Anlass: "
                         f"{info.get('text') or info.get('grund') or '-'}", "info")
        elif status == AA.BEENDET:
            self._notice(f"{ANRUF_SYMBOL} Anruf beendet.", "afk")

    def _app_anruf_liegen_lassen(self, text: str) -> None:
        """Eine Aeusserung, die Nova nicht mehr beantworten konnte: in den Chat, mit Knopf zum Ausfuehren."""
        self._notice(f"{ANRUF_SYMBOL} Im Anruf gesagt, noch nicht erledigt: {text}", "info",
                     knopf={"label": "Jetzt ausf\u00fchren", "nachricht": text})

    # -- Antworten: durch Novas normales Gehirn --------------------------------------------------
    def _app_anruf_frei_warten(self, text: str, satz) -> bool:
        """Wie _gespraech_text: seriell mit der App (busy-Sperre). False = nicht drangekommen."""
        start = time.monotonic()
        gemeldet = False
        while True:
            with self._lock:
                if not self.busy:
                    self.busy = True
                    self._live_turn = None
                    self._drop_turn = False
                    self.brain.provider.cancel_event.clear()
                    return True
            if not satz.verbunden():                       # aufgelegt, bevor Nova frei war
                self._app_anruf_liegen_lassen(text)
                return False
            gewartet = time.monotonic() - start
            if gewartet > self._APP_ANRUF_WARTEN_S:
                satz("Ich bin noch mit etwas anderem besch\u00e4ftigt. Ich habe es dir in die App geschrieben.")
                self._app_anruf_liegen_lassen(text)
                return False
            if not gemeldet and gewartet > self._APP_ANRUF_BESCHAEFTIGT_S:
                satz("Ich bin gerade noch mit etwas anderem besch\u00e4ftigt, gleich.")
                gemeldet = True
            time.sleep(0.25)

    def _app_anruf_antworten(self, text: str, z: int, satz) -> None:
        """antworten(text, z, satz) fuer den Dienst - laeuft im Arbeits-Faden des Anrufs."""
        from .. import app_anruf as AA
        from ..anruf_gespraech import JA

        if not satz.verbunden():                           # aufgelegt, bevor Nova anfangen konnte
            self._app_anruf_liegen_lassen(text)
            return
        if not self._app_anruf_frei_warten(text, satz):
            return
        teiler = AA.SatzTeiler()

        def mithoeren(art: str, stueck: str = "") -> None:
            """Vom Controller (_live_hook): Antwort-Text und Werkzeug-Beginn -> fertige Saetze in den Anruf."""
            try:
                if art == "text":
                    saetze = teiler.feed(stueck)
                elif art == "tool":
                    saetze = teiler.werkzeug()
                else:
                    return
                for s in saetze:
                    satz(s)
            except Exception:  # noqa: BLE001 - der Anruf darf die Antwort im Chat nie stoeren
                logger.debug("App-Anruf: Satz nicht weitergegeben", exc_info=True)

        alt = self.permissions.confirm_fn

        def bestaetigen(beschreibung, risk=None) -> bool:
            """Rueckfrage im Anruf - ist der Anruf vorbei, wie gewohnt im Chat."""
            kurz = " ".join(str(beschreibung or "").split())[:200]
            antwort = satz.frage(f"Darf ich: {kurz}? Sag ja oder nein.")
            if antwort is None:
                return alt(beschreibung, risk)
            ja = bool(JA.search(antwort))
            self._notice(f"{ANRUF_SYMBOL} R\u00fcckfrage im Anruf: {kurz} \u2013 "
                         f"{'ja' if ja else 'nein'}{'' if antwort else ' (keine Antwort)'}", "afk")
            return ja

        self.permissions.confirm_fn = bestaetigen
        self._app_anruf_hoerer = mithoeren
        try:
            self._answer(f"{ANRUF_SYMBOL} {text}", model_text=self._app_anruf_hinweis(satz.anlass) + text,
                         as_notice=True, notice_level="afk")
        except Exception:  # noqa: BLE001
            logger.exception("App-Anruf: Antwort")
            satz(AA.FEHLER_SATZ)
        finally:
            self._app_anruf_hoerer = None
            try:
                for s in teiler.flush():
                    satz(s)
            except Exception:  # noqa: BLE001
                logger.debug("App-Anruf: letzter Satz", exc_info=True)
            self.permissions.confirm_fn = alt
            self._release()        # wie nach jeder Antwort: Wartendes aus dem Chat kommt jetzt dran
