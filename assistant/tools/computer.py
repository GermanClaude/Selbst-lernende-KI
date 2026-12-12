"""PC-Steuerung: Maus bewegen/klicken und Tastatur bedienen - wie ein Mensch.

Dies ist die "Jarvis"-Faehigkeit: die KI bedient den Bildschirm direkt. Es nutzt
'pyautogui' (optional). Ohne das Paket meldet das Werkzeug freundlich, dass es
nachinstalliert werden muss - die KI bleibt ansonsten voll funktionsfaehig.

Jede Aktion gilt als DANGEROUS und ist damit im Safe Mode gesperrt bzw. erfordert
Bestaetigung. So behaelt der Mensch die Kontrolle ueber die physische Steuerung.
"""
from __future__ import annotations

from ..bilder import STANDARD_KANTE, BildFehler, vorbereiten
from ..permissions import Risk
from .base import Tool, ToolContext, ToolOutput


def _load_pyautogui():
    try:
        import pyautogui  # type: ignore

        pyautogui.FAILSAFE = True  # Maus in die Ecke = Not-Aus
        return pyautogui, None
    except Exception as exc:  # noqa: BLE001 - z.B. kein Display vorhanden
        return None, (
            "PC-Steuerung nicht verfuegbar. Installiere sie mit: pip install pyautogui pillow\n"
            f"(Details: {exc})"
        )


def _tippe(pyautogui, text: str) -> None:
    """Tippt Text - inkl. Umlaute/Sonderzeichen. pyautogui.typewrite kann nur ASCII (laesst
    ae/oe/ue/ss und Emojis einfach weg); darum unter Windows alles mit Nicht-ASCII ueber die
    Windows-Unicode-Eingabe tippen. Sonst (oder im Notfall) der bisherige Weg."""
    import sys

    if sys.platform == "win32" and not text.isascii():
        try:
            _tippe_unicode_windows(text)
            return
        except Exception:  # noqa: BLE001 - Notfalls der alte Weg (tippt dann wenigstens das ASCII)
            pass
    pyautogui.typewrite(text, interval=0.01)


def _tippe_unicode_windows(text: str) -> None:
    """Jeden Buchstaben als Unicode-Zeichen an das aktive Fenster schicken (SendInput mit
    KEYEVENTF_UNICODE) - unabhaengig vom Tastaturlayout, also mit Umlauten."""
    import ctypes
    import time
    from ctypes import wintypes

    KEYEVENTF_UNICODE = 0x0004
    KEYEVENTF_KEYUP = 0x0002
    INPUT_KEYBOARD = 1

    class _KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]

    class _UNION(ctypes.Union):
        _fields_ = [("ki", _KEYBDINPUT)]

    class _INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _UNION)]

    user32 = ctypes.windll.user32

    def _senden(code: int, flags: int, hoch: bool) -> None:
        wVk = 0 if (flags & KEYEVENTF_UNICODE) else code
        wScan = code if (flags & KEYEVENTF_UNICODE) else 0
        f = flags | (KEYEVENTF_KEYUP if hoch else 0)
        inp = _INPUT(type=INPUT_KEYBOARD, u=_UNION(ki=_KEYBDINPUT(wVk, wScan, f, 0, None)))
        user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))

    def _taste(vk: int) -> None:  # echte Taste (Enter/Tab) statt Unicode-Zeichen
        _senden(vk, 0, False)
        _senden(vk, 0, True)

    VK_RETURN, VK_TAB = 0x0D, 0x09
    for ch in text:
        if ch == "\r":
            continue
        if ch == "\n":
            _taste(VK_RETURN)  # wie bei pyautogui: Zeilenumbruch = Enter
        elif ch == "\t":
            _taste(VK_TAB)
        else:
            for einheit in _utf16_einheiten(ch):
                _senden(einheit, KEYEVENTF_UNICODE, False)
                _senden(einheit, KEYEVENTF_UNICODE, True)
        time.sleep(0.005)


def _utf16_einheiten(ch: str) -> list:
    """Die 16-bit-Einheiten eines Zeichens (Zeichen ausserhalb der BMP = zwei Surrogate)."""
    roh = ch.encode("utf-16-le")
    return [roh[i] | (roh[i + 1] << 8) for i in range(0, len(roh), 2)]


class ScreenshotTool(Tool):
    name = "bildschirmfoto"
    description = (
        "Macht ein Foto des Bildschirms, speichert es im Arbeitsordner und zeigt es dir - du "
        "siehst das Bild. Ist es verkleinert, steht im Ergebnis, wie du Bild-Koordinaten fuer "
        "maus_klick umrechnest."
    )
    input_schema = {"type": "object", "properties": {}, "required": []}

    def run(self, ctx: ToolContext) -> str | ToolOutput:
        ctx.permissions.require(Risk.MODERATE, "Bildschirmfoto aufnehmen")
        pyautogui, err = _load_pyautogui()
        if err:
            return err
        return _foto(ctx, pyautogui)


def _foto(ctx: ToolContext, pyautogui) -> str | ToolOutput:
    """Bildschirmfoto aufnehmen, verkleinern und als Bild zurueckgeben (ohne eigene Rueckfrage)."""
    target = ctx.permissions.workspace_root / "bildschirmfoto.png"
    foto = pyautogui.screenshot(str(target))
    text = f"Bildschirmfoto gespeichert: {target}"
    try:
        # Einmal verkleinert - so geht es an das Modell und wird nie mehr veraendert.
        bild = vorbereiten(target.read_bytes(), target.name, max_kante=_max_kante(ctx))
    except (BildFehler, OSError) as exc:
        return f"{text} (Ich konnte es dir nicht zeigen: {exc})"
    return ToolOutput(f"{text}\n{_masstab(pyautogui, foto, bild)}", [bild])


# Nach Klick/Tippen/Tastendruck gleich das neue Bild mitliefern (Owner, 12.12.2026: "Nova braucht laenger als
# ich alleine"): sonst braucht jeder Klick zwei volle Runden zum Gehirn - klicken, dann extra fotografieren.
_WARTEN_VOR_FOTO = 0.6        # Sekunden, bis Menue/Seite auf den Klick reagiert hat
_FOTO_PARAM = {
    "type": "boolean",
    "description": "true = danach gleich ein Bildschirmfoto mitliefern (spart einen extra Schritt).",
}


def _ja(wert) -> bool:
    if isinstance(wert, str):
        return wert.strip().lower() not in ("", "0", "false", "nein", "no", "aus")
    return bool(wert)


def _danach_foto(ctx: ToolContext, text: str, gewuenscht) -> str | ToolOutput:
    """Nach einer erfolgreichen Aktion: kurz warten, dann das neue Bild an den Text haengen.
    Geht das Foto nicht, bleibt es beim Text - die Aktion selbst ist ja schon passiert."""
    if not _ja(gewuenscht):
        return text
    try:
        import time

        pyautogui, err = _load_pyautogui()
        if err:
            return text
        time.sleep(_WARTEN_VOR_FOTO)
        foto = _foto(ctx, pyautogui)
    except Exception:  # noqa: BLE001 - Foto ist nur eine Zugabe
        return text
    if isinstance(foto, ToolOutput):
        return ToolOutput(f"{text}\nDanach: {foto.text}", list(foto.bilder))
    return text


# Claude: ab mehr als 20 Bildern in einer Anfrage darf keine Seite laenger als 2000 Pixel
# sein - Bildschirmfotos sammeln sich bei PC-Aufgaben schnell im Verlauf.
_MAX_KANTE_FOTO = 2000


def _max_kante(ctx: ToolContext) -> int:
    config = ctx.extra.get("config")
    try:
        kante = int(config.bilder.max_kantenlaenge) or STANDARD_KANTE
    except (AttributeError, TypeError, ValueError):
        kante = STANDARD_KANTE
    return max(64, min(kante, _MAX_KANTE_FOTO))


def _masstab(pyautogui, foto, bild) -> str:
    """Wie Bild-Pixel zu Bildschirm-Pixeln (fuer maus_klick) passen."""
    breite, hoehe = None, None
    try:
        breite, hoehe = (int(v) for v in pyautogui.size())
    except Exception:  # noqa: BLE001 - dann eben die Groesse des Fotos
        try:
            breite, hoehe = (int(v) for v in foto.size)
        except Exception:  # noqa: BLE001
            pass
    if not (breite and hoehe and bild.breite and bild.hoehe):
        return "(Bildgroesse unbekannt - Koordinaten fuer maus_klick bitte vorsichtig schaetzen.)"
    if (breite, hoehe) == (bild.breite, bild.hoehe):
        return f"Bild in Originalgroesse ({breite}x{hoehe}) - die Koordinaten passen direkt fuer maus_klick."
    faktor = breite / bild.breite
    return (f"Bildschirm: {breite}x{hoehe} Pixel, das Bild hier: {bild.breite}x{bild.hoehe}. "
            f"Fuer maus_klick die Bild-Koordinaten mal {faktor:.3f} nehmen.")


def _ki_name(ctx: ToolContext) -> str:
    try:
        return ctx.extra.get("ki_name", lambda: "Nova")()
    except Exception:  # noqa: BLE001
        return "Nova"


_HINTERGRUND_HINWEIS = (
    "Hintergrund-Modus ist an - ich uebernehme die echte Maus/Tastatur NICHT (damit dein Spielen/"
    "Schreiben nicht gestoert wird). Erledige Nachrichten ueber einen Dienst (z.B. Telegram/Discord) "
    "oder ein API-Werkzeug. Braucht die Aufgabe zwingend die Vordergrund-Steuerung, sag es deinem "
    "Menschen und bitte ihn, den Hintergrund-Modus in den Einstellungen abzuschalten."
)


def _hintergrund_aktiv(ctx: ToolContext) -> bool:
    """Ist der Hintergrund-Modus an? Dann keine echte Maus/Tastatur-Uebernahme (Wunsch AR, Stufe 1)."""
    try:
        config = ctx.extra.get("config")
        return bool(getattr(getattr(config, "conversation", None), "hintergrund_modus", False))
    except Exception:  # noqa: BLE001
        return False


class MouseClickTool(Tool):
    name = "maus_klick"
    description = ("Bewegt die Maus zu (x, y) und klickt. Koordinaten in Bildschirmpixeln. Liefert danach "
                   "gleich ein neues Bildschirmfoto mit (foto=false, wenn du keins brauchst) - kein extra "
                   "bildschirmfoto noetig.")
    bild_ist_fremdinhalt = True   # das mitgelieferte Foto ist Bildschirmtext (Schutzschild)
    input_schema = {
        "type": "object",
        "properties": {
            "x": {"type": "integer"},
            "y": {"type": "integer"},
            "taste": {"type": "string", "description": "links | rechts | doppelt"},
            "foto": _FOTO_PARAM,
        },
        "required": ["x", "y"],
    }

    def run(self, ctx: ToolContext, x: int, y: int, taste: str = "links", foto=True) -> str | ToolOutput:
        if _hintergrund_aktiv(ctx):
            return _HINTERGRUND_HINWEIS
        ctx.permissions.require(Risk.DANGEROUS, f"Mausklick bei ({x}, {y}) [{taste}]")
        from .. import windows_steuerung as W

        if W.punkt_im_eigenen_fenster(x, y, _ki_name(ctx)):
            return "Das ist mein eigenes Fenster - dort klicke ich nicht (Einstellungen aendert nur dein Mensch)."
        pyautogui, err = _load_pyautogui()
        if err and W.verfuegbar():   # ohne pyautogui: Windows-Bordmittel
            try:
                W.ausfuehren("maus", {"aktion": "klicken", "x": x, "y": y, "knopf": "rechts" if taste == "rechts" else "",
                                      "doppelt": taste == "doppelt" or None}, ki_name=_ki_name(ctx))
                return f"Geklickt bei ({x}, {y}) [{taste}]."   # ohne pyautogui gibt es kein Foto
            except W.SteuerFehler as exc:
                return f"Ging nicht: {exc}"
        if err:
            return err
        if taste == "doppelt":
            pyautogui.doubleClick(x, y)
        elif taste == "rechts":
            pyautogui.click(x, y, button="right")
        else:
            pyautogui.click(x, y, button="left")
        return _danach_foto(ctx, f"Geklickt bei ({x}, {y}) [{taste}].", foto)


class TypeTextTool(Tool):
    name = "tastatur_tippen"
    description = ("Tippt den angegebenen Text an der aktuellen Eingabestelle. Mit foto=true kommt danach gleich "
                   "ein Bildschirmfoto mit.")
    bild_ist_fremdinhalt = True
    input_schema = {
        "type": "object",
        "properties": {"text": {"type": "string"}, "foto": _FOTO_PARAM},
        "required": ["text"],
    }

    def run(self, ctx: ToolContext, text: str, foto=False) -> str | ToolOutput:
        if _hintergrund_aktiv(ctx):
            return _HINTERGRUND_HINWEIS
        ctx.permissions.require(Risk.DANGEROUS, f"Text tippen: {text[:60]}")
        from .. import windows_steuerung as W

        if W.eigenes_fenster_vorne(_ki_name(ctx)):
            return "Vorne ist mein eigenes Fenster - dort tippe ich nicht hinein. Erst das richtige Fenster nach vorne holen."
        pyautogui, err = _load_pyautogui()
        if err and W.verfuegbar():
            try:
                W.ausfuehren("tasten", {"aktion": "tippen", "text": text}, ki_name=_ki_name(ctx))
                return f"Getippt ({len(text)} Zeichen)."
            except W.SteuerFehler as exc:
                return f"Ging nicht: {exc}"
        if err:
            return err
        _tippe(pyautogui, text)
        return _danach_foto(ctx, f"Getippt ({len(text)} Zeichen).", foto)


class HotkeyTool(Tool):
    name = "tastenkombination"
    description = ("Drueckt eine Tastenkombination, z.B. ['ctrl','s'] zum Speichern oder ['alt','tab']. Mit "
                   "foto=true kommt danach gleich ein Bildschirmfoto mit.")
    bild_ist_fremdinhalt = True
    input_schema = {
        "type": "object",
        "properties": {
            "tasten": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Liste von Tastennamen, gleichzeitig gedrueckt",
            },
            "foto": _FOTO_PARAM,
        },
        "required": ["tasten"],
    }

    def run(self, ctx: ToolContext, tasten: list[str], foto=False) -> str | ToolOutput:
        if _hintergrund_aktiv(ctx):
            return _HINTERGRUND_HINWEIS
        combo = "+".join(tasten)
        ctx.permissions.require(Risk.DANGEROUS, f"Tastenkombination: {combo}")
        from .. import windows_steuerung as W

        if W.eigenes_fenster_vorne(_ki_name(ctx)):
            return "Vorne ist mein eigenes Fenster - dort druecke ich keine Tasten. Erst das richtige Fenster nach vorne holen."
        pyautogui, err = _load_pyautogui()
        if err and W.verfuegbar():
            try:
                W.ausfuehren("tasten", {"aktion": "kombi", "tasten": list(tasten)}, ki_name=_ki_name(ctx))
                return f"Gedrueckt: {combo}"
            except W.SteuerFehler as exc:
                return f"Ging nicht: {exc}"
        if err:
            return err
        pyautogui.hotkey(*tasten)
        return _danach_foto(ctx, f"Gedrueckt: {combo}", foto)


def register(registry) -> None:
    for tool in (ScreenshotTool(), MouseClickTool(), TypeTextTool(), HotkeyTool()):
        registry.register(tool)
