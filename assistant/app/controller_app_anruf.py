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

# Hop-Schutz: Eine weitergeleitete Anfrage traegt diese Marke (Kopf und - weil der Server dem Controller nur den
# Koerper gibt - auch ein Feld im Koerper). Eine Nova, die so etwas bekommt, leitet NIE weiter, sondern klingelt
# selbst. Sonst liefe "testen" im Kreis, wenn der hinterlegte Link auf diese Nova selbst zeigt.
WEITER_KOPF = "X-Nova-Weiter"
WEITER_FELD = "weitergeleitet"

# Klartext (http) nur im eigenen Rechner bzw. Heimnetz - sonst ginge der Schluessel unverschluesselt durchs Internet.
_HEIMNETZE = ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16",
              "::1/128", "fc00::/7", "fe80::/10")


def _ip(host: str):
    import ipaddress

    h = str(host or "").strip().strip("[]").lower()
    try:
        ip = ipaddress.ip_address(h)
    except ValueError:
        return None
    if ip.version == 6 and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip


def _ist_loopback(host: str) -> bool:
    if str(host or "").strip().lower() in ("localhost", "0.0.0.0"):
        return True
    ip = _ip(host)
    return ip is not None and (ip.is_loopback or ip.is_unspecified)


def _ist_heimnetz(host: str) -> bool:
    """Loopback oder privates Heimnetz (nur IP-Adressen und "localhost" - ein Name kann ueberall hinzeigen)."""
    import ipaddress

    if str(host or "").strip().lower() == "localhost":
        return True
    ip = _ip(host)
    return ip is not None and any(ip in ipaddress.ip_network(n) for n in _HEIMNETZE)


def ziel_aus_link(link: str) -> tuple[str, str] | None:
    """Aus dem Verbindungs-Link der Handy-App (https://host/?t=SCHLUESSEL): (Basis, Schluessel) - sonst None.
    Nur https; http nur zu Loopback/Heimnetz (sonst reiste der Schluessel im Klartext durchs Internet)."""
    from urllib.parse import parse_qs, urlsplit

    teile = urlsplit(str(link or "").strip())
    if teile.scheme not in ("http", "https") or not teile.hostname:
        return None
    if "@" in teile.netloc:                       # keine Zugangsdaten in der Adresse (verschleiert den Host)
        return None
    try:
        teile.port                                # ungueltiger Port -> ValueError
    except ValueError:
        return None
    if teile.scheme == "http" and not _ist_heimnetz(teile.hostname):
        return None
    schluessel = (parse_qs(teile.query).get("t") or [""])[0].strip()
    if len(schluessel) < 16:
        return None
    return f"{teile.scheme}://{teile.netloc}", schluessel


def _ohne_umleitung():
    """urllib-Opener, der KEINE Umleitung folgt: urllib schickt bei 301/302/303/307/308 sonst alle Koepfe (auch
    X-KI-Token) an die neue Adresse - der Schluessel landete bei einem fremden Host. Umleitung = Fehler."""
    import urllib.error
    import urllib.request

    class _KeineUmleitung(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401, ARG002
            raise urllib.error.HTTPError(req.full_url, code, f"Umleitung abgelehnt ({code})", headers, fp)

    return urllib.request.build_opener(_KeineUmleitung)


def weiterleiten(basis: str, schluessel: str, body: dict, timeout: float = 15.0) -> dict:
    """POST /api/app-anruf an die Handy-Nova (Schluessel nur im Kopf, nie in der Adresse oder im Protokoll).
    Folgt keiner Umleitung, schickt den Schluessel nie im Klartext ins Internet und markiert die Anfrage als
    weitergeleitet (die Gegenseite leitet dann nicht noch einmal weiter)."""
    import json
    import urllib.request
    from urllib.parse import urlsplit

    teile = urlsplit(str(basis or ""))
    if teile.scheme not in ("http", "https") or not teile.hostname or (
            teile.scheme == "http" and not _ist_heimnetz(teile.hostname)):
        raise ValueError("unsichere Adresse der Handy-Nova")
    daten = dict(body or {})
    daten[WEITER_FELD] = True
    anfrage = urllib.request.Request(basis.rstrip("/") + "/api/app-anruf", data=json.dumps(daten).encode("utf-8"),
                                     headers={"Content-Type": "application/json", "X-KI-Token": schluessel,
                                              WEITER_KOPF: "1"},
                                     method="POST")
    with _ohne_umleitung().open(anfrage, timeout=timeout) as r:  # noqa: S310 - Adresse hat der Owner hinterlegt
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
        weitergeleitet = bool(body.get(WEITER_FELD))   # kam von einer anderen Nova: nie nochmal weiterleiten
        if aktion == "testen" and not weitergeleitet and self._app_anruf_ziel() is not None:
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
            ziel = ziel_aus_link(str(roh.get("link") or ""))
        except (OSError, ValueError, AttributeError):
            return None
        if ziel is not None and self._app_anruf_ist_eigene_adresse(ziel[0]):
            return None     # zeigt auf diese Nova selbst (frueher gespeichert): hier klingeln, nicht im Kreis senden
        return ziel

    def _app_anruf_ist_eigene_adresse(self, basis: str) -> bool:
        """Zeigt die Adresse auf den Server DIESER Nova (Loopback + eigener Fenster-Port)? Nie ein Fehler."""
        from urllib.parse import urlsplit

        try:
            from .fensterport import gemerkter_port

            teile = urlsplit(str(basis or ""))
            if not _ist_loopback(teile.hostname or ""):
                return False
            port = teile.port or (443 if teile.scheme == "https" else 80)
            eigener = gemerkter_port(self.config.project_root)    # Port des laufenden Fensters (launcher.py)
            return bool(eigener) and port == eigener
        except Exception:  # noqa: BLE001 - im Zweifel nicht blockieren (der Hop-Schutz faengt Schleifen ab)
            return False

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
            return {"ok": False, "error": "Das ist kein Verbindungs-Link der Handy-App (https://\u2026/?t=\u2026). "
                                          "Ohne https geht nur eine Adresse im eigenen Heimnetz."}
        if self._app_anruf_ist_eigene_adresse(ziel[0]):
            return {"ok": False, "error": "Das ist die Adresse dieser Nova selbst \u2013 hier geh\u00f6rt der Link "
                                          "deiner Handy-Nova hin."}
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
            """Rueckfrage im Anruf - ist der Anruf vorbei, wie gewohnt im Chat. Nur ein klares Ja ohne jede
            Verneinung erlaubt ("Sicher nicht" ist nein); Unklares wird einmal nachgefragt, dann gilt nein."""
            kurz = " ".join(str(beschreibung or "").split())[:200]
            antwort = satz.frage(f"Darf ich: {kurz}? Sag ja oder nein.")
            urteil = AA.ja_oder_nein(antwort) if antwort else False
            if antwort and urteil is None:                 # unklar: genau einmal nachfragen
                antwort = satz.frage(f"Ich habe dich nicht sicher verstanden. Darf ich: {kurz}? "
                                     "Sag bitte nur ja oder nein.")
                urteil = AA.ja_oder_nein(antwort) if antwort else False
            if antwort is None:
                if satz.verbunden():                       # nie still im PC-Dialog haengen, solange der Anruf steht
                    return False
                return alt(beschreibung, risk)             # aufgelegt: wie gewohnt im Chat
            ja = urteil is True
            zusatz = " (keine Antwort)" if not antwort else (" (unklar)" if urteil is None else "")
            self._notice(f"{ANRUF_SYMBOL} R\u00fcckfrage im Anruf: {kurz} \u2013 {'ja' if ja else 'nein'}{zusatz}",
                         "afk")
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
