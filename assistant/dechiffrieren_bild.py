"""Dechiffrier-Labor: unscharfe Bilder und Videos schaerfen und den Text herauslesen (Owner-Wunsch 17.12.2026:
"auch extrem unscharfe Bilder, wo Textstuecke drauf sind, verschaerfen, verbessern und den Text daraus
hervornehmen. Bei Videos auch vor allem.").

Nur numpy + Pillow (beide in Nova), Videos ueber PyAV (kommt mit faster-whisper mit) - keine Zusatzprogramme.
  * Bild: Graustufen -> mehrere Wege parallel: Kontrast strecken, Unscharf-Maskieren, Entfalten nach
    Richardson-Lucy (Unschaerfe-Radius wird geschaetzt: der schaerfste Versuch gewinnt), Wiener-Filter,
    Entrauschen (Median), adaptives Schwarz-Weiss (Sauvola), Vergroessern (Lanczos). Jede Fassung geht an die
    Windows-Texterkennung (scanner_drucker.texterkennung); die lesbarste gewinnt, alle sind sichtbar.
  * Video: bis zu MAX_BILDER Einzelbilder aus dem gewaehlten Abschnitt, gegeneinander ausgerichtet
    (Phasenkorrelation, auf Bruchteile eines Pixels), vergroessert und uebereinandergelegt ("shift and add"):
    Rauschen mittelt sich weg, feine Kanten kommen zurueck - aus vielen schlechten Bildern wird ein besseres.
    Dazu die schaerfsten Einzelbilder.
Ehrlich: Was im Bild gar nicht mehr steckt, kann kein Verfahren zurueckholen - dann sagt Nova das.
"""
from __future__ import annotations

import io
import tempfile
import time
from pathlib import Path
from typing import Callable

MAX_PIXEL = 4_000_000           # groessere Bilder werden verkleinert (Tempo)
MAX_BILDER = 48                 # so viele Videobilder werden hoechstens gestapelt
MIN_TEXTHOEHE = 900             # kleiner als das: vor der Texterkennung vergroessern


class BildFehler(ValueError):
    """Verstaendliche Meldung."""


def _np():
    try:
        import numpy as np
    except ImportError as exc:  # pragma: no cover - numpy ist in Nova dabei
        raise BildFehler("F\u00fcr die Bildsch\u00e4rfung fehlt numpy.") from exc
    return np


# ============================================================================================ Grundbausteine
def laden(daten: bytes):
    """Bytes (PNG/JPEG/...) -> Graustufen float32 0..1."""
    np = _np()
    from PIL import Image, ImageOps

    try:
        bild = Image.open(io.BytesIO(daten))
        bild = ImageOps.exif_transpose(bild)
    except Exception as exc:  # noqa: BLE001
        raise BildFehler(f"Das Bild l\u00e4sst sich nicht \u00f6ffnen ({exc}).") from exc
    bild = bild.convert("L")
    if bild.width * bild.height > MAX_PIXEL:
        f = (MAX_PIXEL / (bild.width * bild.height)) ** 0.5
        bild = bild.resize((max(1, int(bild.width * f)), max(1, int(bild.height * f))), Image.LANCZOS)
    return np.asarray(bild, dtype=np.float32) / 255.0


def als_png(img) -> bytes:
    np = _np()
    from PIL import Image

    b = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8), "L")
    puffer = io.BytesIO()
    b.save(puffer, "PNG", optimize=False)
    return puffer.getvalue()


def vorschaubild(img, breite: int = 420) -> bytes:
    np = _np()
    from PIL import Image

    b = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8), "L")
    if b.width > breite:
        b = b.resize((breite, max(1, int(b.height * breite / b.width))), Image.LANCZOS)
    puffer = io.BytesIO()
    b.save(puffer, "PNG")
    return puffer.getvalue()


def vergroessern(img, faktor: float):
    np = _np()
    from PIL import Image

    h, w = img.shape
    b = Image.fromarray(img.astype(np.float32), "F")
    b = b.resize((max(1, int(w * faktor)), max(1, int(h * faktor))), Image.LANCZOS)
    return np.asarray(b, dtype=np.float32)


def schaerfe(img) -> float:
    """Varianz des Laplace-Filters: hoeher = schaerfer."""
    np = _np()
    lap = (-4 * img[1:-1, 1:-1] + img[:-2, 1:-1] + img[2:, 1:-1] + img[1:-1, :-2] + img[1:-1, 2:])
    return float(np.var(lap)) * 1000.0


def _gauss_kern(sigma: float):
    np = _np()
    r = max(1, int(3 * sigma + 0.5))
    x = np.arange(-r, r + 1, dtype=np.float32)
    k = np.exp(-(x * x) / (2 * sigma * sigma))
    return k / k.sum()


def weichzeichnen(img, sigma: float):
    np = _np()
    k = _gauss_kern(sigma)
    r = len(k) // 2
    p = np.pad(img, r, mode="reflect")
    a = np.apply_along_axis(lambda z: np.convolve(z, k, mode="valid"), 1, p)
    return np.apply_along_axis(lambda z: np.convolve(z, k, mode="valid"), 0, a).astype(np.float32)


def kontrast(img, unten: float = 1.0, oben: float = 99.0):
    np = _np()
    lo, hi = np.percentile(img, [unten, oben])
    if hi - lo < 1e-4:
        return img.copy()
    return np.clip((img - lo) / (hi - lo), 0, 1).astype(np.float32)


def unscharf_maskieren(img, sigma: float = 1.5, staerke: float = 1.5):
    np = _np()
    return np.clip(img + staerke * (img - weichzeichnen(img, sigma)), 0, 1).astype(np.float32)


def entrauschen(img):
    """3x3-Median (gegen Koernung/Rauschen, Kanten bleiben)."""
    np = _np()
    p = np.pad(img, 1, mode="edge")
    h, w = img.shape
    stapel = np.stack([p[dy:dy + h, dx:dx + w] for dy in range(3) for dx in range(3)])
    return np.median(stapel, axis=0).astype(np.float32)


def _psf_fft(sigma: float, form):
    np = _np()
    h, w = form
    y = np.fft.fftfreq(h)[:, None]
    x = np.fft.fftfreq(w)[None, :]
    return np.exp(-2 * (np.pi ** 2) * (sigma ** 2) * (x * x + y * y)).astype(np.float32)   # Gauss im Frequenzraum


def richardson_lucy(img, sigma: float, runden: int = 20):
    """Entfalten (Deblurring) mit Gauss-Unschaerfe als Annahme."""
    np = _np()
    H = _psf_fft(sigma, img.shape)
    schaetz = np.full_like(img, 0.5)
    eps = 1e-4
    for _ in range(runden):
        unscharf = np.real(np.fft.ifft2(np.fft.fft2(schaetz) * H))
        verh = img / np.maximum(unscharf, eps)
        schaetz = schaetz * np.real(np.fft.ifft2(np.fft.fft2(verh) * H))   # Gauss ist symmetrisch: H* = H
        schaetz = np.clip(schaetz, 0, 1.5)
    return np.clip(schaetz, 0, 1).astype(np.float32)


def wiener(img, sigma: float, rauschen: float = 0.01):
    np = _np()
    H = _psf_fft(sigma, img.shape)
    G = np.fft.fft2(img)
    F = G * H / (H * H + rauschen)
    return kontrast(np.real(np.fft.ifft2(F)).astype(np.float32), 0.5, 99.5)


def sauvola(img, fenster: int = 25, k: float = 0.2):
    """Adaptives Schwarz-Weiss (auch bei ungleichmaessigem Licht) - ueber Integralbilder, schnell."""
    np = _np()
    r = fenster // 2
    p = np.pad(img.astype(np.float64), r + 1, mode="reflect")
    s = p.cumsum(0).cumsum(1)
    s2 = (p * p).cumsum(0).cumsum(1)
    h, w = img.shape
    y0, y1 = np.arange(h), np.arange(h) + fenster
    x0, x1 = np.arange(w), np.arange(w) + fenster

    def summe(S):
        return S[y1][:, x1] - S[y0][:, x1] - S[y1][:, x0] + S[y0][:, x0]
    n = fenster * fenster
    mittel = summe(s) / n
    var = np.maximum(summe(s2) / n - mittel * mittel, 0)
    schwelle = mittel * (1 + k * (np.sqrt(var) / 0.5 - 1))
    return (img > schwelle).astype(np.float32)


def dunkler_hintergrund(img) -> bool:
    np = _np()
    return float(np.median(img)) < 0.45


# ============================================================================================ Bild-Weg
def unschaerfe_schaetzen(img, kandidaten=(0.8, 1.2, 1.7, 2.4, 3.2, 4.5)) -> float:
    """Welcher Unschaerfe-Radius passt? Probe-Entfaltung auf einem Ausschnitt; der schaerfste ohne Ueberschwingen."""
    np = _np()
    h, w = img.shape
    ys, xs = max(0, h // 2 - 128), max(0, w // 2 - 128)
    stueck = img[ys:ys + 256, xs:xs + 256]
    besten, wert = kandidaten[0], -1.0
    for s in kandidaten:
        e = richardson_lucy(stueck, s, runden=8)
        ueber = float(np.mean((e < 0.02) | (e > 0.98)))         # zu viel Ueberschwingen = falscher Radius
        w_ = schaerfe(e) * (1.0 - min(0.9, ueber * 3))
        if w_ > wert:
            besten, wert = s, w_
    return besten


def varianten(img, melde: Callable[[dict], None] | None = None, abbruch=None) -> list[tuple[str, str, object]]:
    """Mehrere geschaerfte Fassungen. -> [(id, name, bild)]"""
    np = _np()

    def sag(text, **kw):
        if melde is not None:
            try:
                melde({"art": "bild", "text": text, **kw})
            except Exception:  # noqa: BLE001
                pass

    if dunkler_hintergrund(img):
        img = 1.0 - img
        sag("Heller Text auf dunklem Grund \u2013 umgedreht")
    h, w = img.shape
    faktor = 1.0
    if max(h, w) < MIN_TEXTHOEHE:
        faktor = min(4.0, MIN_TEXTHOEHE / max(h, w))
        img = vergroessern(img, faktor)
        sag(f"Vergr\u00f6\u00dfert \u00d7{faktor:.1f} (Lanczos) auf {img.shape[1]}\u00d7{img.shape[0]}")
    aus = [("original", "Original (vergr\u00f6\u00dfert)", img)]
    k = kontrast(img)
    aus.append(("kontrast", "Kontrast gestreckt", k))
    sag("Kontrast gestreckt", schaerfe=round(schaerfe(k), 2))
    if abbruch is not None and abbruch.is_set():
        return aus
    sigma = unschaerfe_schaetzen(k)
    sag(f"Unsch\u00e4rfe gesch\u00e4tzt: Radius {sigma}")
    rl = richardson_lucy(k, sigma, runden=25)
    aus.append(("entfaltet", f"Entfaltet (Richardson-Lucy, Radius {sigma})", rl))
    sag("Entfaltet (Richardson-Lucy)", schaerfe=round(schaerfe(rl), 2))
    if abbruch is not None and abbruch.is_set():
        return aus
    wi = wiener(k, sigma, 0.01)
    aus.append(("wiener", "Wiener-Filter", wi))
    # Stark verrauscht: erst glaetten, dann entfalten (sonst verstaerkt das Entfalten nur das Rauschen)
    glatt = kontrast(weichzeichnen(k, 1.2 * max(1.0, faktor / 2)), 2, 98)
    sigma2 = unschaerfe_schaetzen(glatt, (1.5, 2.2, 3.0, 4.0, 5.5))
    rl2 = kontrast(richardson_lucy(glatt, sigma2, runden=30), 1, 99)
    aus.append(("rauscharm", f"Entrauscht + entfaltet (Radius {sigma2})", rl2))
    sag("Entrauscht + entfaltet", schaerfe=round(schaerfe(rl2), 2))
    us = unscharf_maskieren(entrauschen(k), 1.5, 1.8)
    aus.append(("scharf", "Entrauscht + unscharf maskiert", us))
    bester = max(aus[1:], key=lambda v: schaerfe(v[2]))
    sw = sauvola(bester[2], fenster=max(15, int(25 * faktor) | 1))
    aus.append(("sw", f"Schwarz-Wei\u00df (aus \u201e{bester[1]}\u201c)", sw))
    sag("Adaptives Schwarz-Wei\u00df (Sauvola)")
    return aus


def texterkennung(bilder: list[tuple[str, str, object]], ocr=None) -> dict[str, str]:
    """Jede Fassung durch die Windows-Texterkennung. ocr(pfade)->{pfad: text} ist fuer Tests ersetzbar."""
    if ocr is None:
        from .scanner_drucker import texterkennung as ocr
    with tempfile.TemporaryDirectory(prefix="nova-labor-") as tmp:
        pfade = {}
        for vid, _name, img in bilder:
            p = Path(tmp) / f"{vid}.png"
            p.write_bytes(als_png(img))
            pfade[vid] = p
        try:
            texte = ocr(list(pfade.values()))
        except Exception as exc:  # noqa: BLE001
            raise BildFehler(f"Texterkennung ging nicht: {exc}"[:300]) from exc
        return {vid: str(texte.get(str(p)) or "").strip() for vid, p in pfade.items()}


def bester_text(texte: dict[str, str]) -> tuple[str, str]:
    """Die lesbarste Fassung (bekannte Woerter, Laenge) -> (id, text)."""
    from .dechiffrieren import lesbarkeit

    def wert(item):
        _vid, t = item
        if not t:
            return -1
        return lesbarkeit(t)[0] * 2 + min(1.0, len(t) / 200)
    if not texte:
        return "", ""
    vid, t = max(texte.items(), key=wert)
    return vid, t


def bild_lesen(daten: bytes, *, melde=None, abbruch=None, ocr=None) -> dict:
    """Ganzer Bild-Weg: laden -> Fassungen -> Texterkennung -> beste. Liefert auch Vorschaubilder."""
    start = time.monotonic()
    img = laden(daten)
    if melde:
        melde({"art": "bild", "text": f"Bild geladen: {img.shape[1]}\u00d7{img.shape[0]}, Sch\u00e4rfe "
                                      f"{schaerfe(img):.2f}", "schaerfe": round(schaerfe(img), 2)})
    fassungen = varianten(img, melde=melde, abbruch=abbruch)
    texte = texterkennung(fassungen, ocr=ocr)
    vid, text = bester_text(texte)
    return {"fassungen": [{"id": v, "name": n, "schaerfe": round(schaerfe(b), 2), "text": texte.get(v, "")}
                          for v, n, b in fassungen],
            "bilder": {v: vorschaubild(b) for v, _n, b in fassungen},
            "voll": {v: als_png(b) for v, _n, b in fassungen if v == vid},
            "beste": vid, "text": text, "dauer": round(time.monotonic() - start, 2),
            "hinweis": "" if text else ("Kein Text erkannt \u2013 die Information steckt vermutlich nicht mehr im "
                                        "Bild (zu wenige Pixel). Ein Video oder ein sch\u00e4rferes Foto hilft.")}


# ============================================================================================ Video
def video_bilder(pfad: str | Path, *, start_s: float = 0.0, ende_s: float | None = None,
                 max_bilder: int = MAX_BILDER, bereich: tuple[int, int, int, int] | None = None):
    """Einzelbilder (Graustufen float) aus einem Videoabschnitt; bereich=(x, y, b, h) schneidet zu."""
    np = _np()
    try:
        import av
    except ImportError as exc:
        raise BildFehler("F\u00fcr Videos fehlt PyAV (kommt mit der Offline-Spracherkennung).") from exc
    try:
        cont = av.open(str(pfad))
    except Exception as exc:  # noqa: BLE001
        raise BildFehler(f"Das Video l\u00e4sst sich nicht \u00f6ffnen ({exc}).") from exc
    try:
        strom = cont.streams.video[0]
        strom.thread_type = "AUTO"
        if start_s > 0:
            cont.seek(int(start_s / float(strom.time_base)), stream=strom, any_frame=False, backward=True)
        alle = []
        for frame in cont.decode(strom):
            t = float(frame.pts * strom.time_base) if frame.pts is not None else 0.0
            if t < start_s:
                continue
            if ende_s is not None and t > ende_s:
                break
            g = frame.to_ndarray(format="gray").astype(np.float32) / 255.0
            if bereich:
                x, y, b, h = bereich
                g = g[max(0, y):y + h, max(0, x):x + b]
            alle.append((t, g))
            if len(alle) >= max_bilder * 6 or (ende_s is None and len(alle) >= max_bilder):
                break
    finally:
        cont.close()
    if not alle:
        raise BildFehler("In diesem Abschnitt sind keine Bilder.")
    if len(alle) > max_bilder:
        schritt = len(alle) / max_bilder
        alle = [alle[int(i * schritt)] for i in range(max_bilder)]
    return alle


def verschiebung(a, b) -> tuple[float, float]:
    """Wie weit ist b gegenueber a verschoben? (Phasenkorrelation, auf ~0,1 Pixel genau)."""
    np = _np()
    Fa, Fb = np.fft.fft2(a), np.fft.fft2(b)
    R = Fa * np.conj(Fb)
    R /= np.maximum(np.abs(R), 1e-9)
    r = np.real(np.fft.ifft2(R))
    py, px = np.unravel_index(int(np.argmax(r)), r.shape)
    h, w = r.shape

    def fein(z, i, n):
        l, m, rr = z[(i - 1) % n], z[i], z[(i + 1) % n]
        d = (l - rr) / (2 * (l - 2 * m + rr)) if (l - 2 * m + rr) != 0 else 0.0
        return float(max(-0.5, min(0.5, d)))
    dy = py + fein(r[:, px], py, h)
    dx = px + fein(r[py, :], px, w)
    if dy > h / 2:
        dy -= h
    if dx > w / 2:
        dx -= w
    return float(dy), float(dx)


def _verschieben(img, dy: float, dx: float):
    np = _np()
    h, w = img.shape
    ky = np.fft.fftfreq(h)[:, None]
    kx = np.fft.fftfreq(w)[None, :]
    return np.real(np.fft.ifft2(np.fft.fft2(img) * np.exp(-2j * np.pi * (ky * dy + kx * dx)))).astype(np.float32)


def stapeln(bilder: list, faktor: int = 2, melde=None):
    """Ausrichten + vergroessern + uebereinanderlegen (shift and add). -> (Bild, [Verschiebungen])."""
    np = _np()
    ref = max(bilder, key=schaerfe)
    groesse = vergroessern(ref, faktor).shape
    summe = np.zeros(groesse, dtype=np.float32)
    versch = []
    for i, b in enumerate(bilder):
        if b.shape != ref.shape:
            continue
        dy, dx = verschiebung(ref, b)
        versch.append((round(dy, 2), round(dx, 2)))
        gross = vergroessern(b, faktor)
        summe += _verschieben(gross, dy * faktor, dx * faktor)
        if melde and i % 6 == 0:
            try:
                melde({"art": "video", "text": f"Bild {i + 1}/{len(bilder)} ausgerichtet ({dx:+.2f}, {dy:+.2f} px)"})
            except Exception:  # noqa: BLE001
                pass
    n = max(1, len(versch))
    return kontrast(summe / n, 0.5, 99.5), versch


def video_lesen(pfad: str | Path, *, start_s: float = 0.0, ende_s: float | None = None, bereich=None,
                melde=None, abbruch=None, ocr=None) -> dict:
    start = time.monotonic()
    bilder = video_bilder(pfad, start_s=start_s, ende_s=ende_s, bereich=bereich)
    if melde:
        melde({"art": "video", "text": f"{len(bilder)} Einzelbilder geladen ({bilder[0][1].shape[1]}\u00d7"
                                       f"{bilder[0][1].shape[0]})"})
    graue = [g for _t, g in bilder]
    gestapelt, versch = stapeln(graue, 2, melde=melde)
    if melde:
        melde({"art": "video", "text": f"{len(versch)} Bilder \u00fcbereinandergelegt \u2013 Sch\u00e4rfe "
                                       f"{schaerfe(graue[0]):.2f} \u2192 {schaerfe(gestapelt):.2f}"})
    scharfe = sorted(graue, key=schaerfe, reverse=True)[:2]
    fassungen = [("stapel", "Gestapelt (\u00d72, ausgerichtet)", gestapelt)]
    fassungen += [(f"einzel{i + 1}", f"Sch\u00e4rfstes Einzelbild {i + 1}", vergroessern(b, 2))
                  for i, b in enumerate(scharfe)]
    weitere = varianten(gestapelt, melde=melde, abbruch=abbruch)
    fassungen += [(f"stapel_{v}", f"Gestapelt: {n}", b) for v, n, b in weitere[1:]]
    texte = texterkennung(fassungen, ocr=ocr)
    vid, text = bester_text(texte)
    return {"fassungen": [{"id": v, "name": n, "schaerfe": round(schaerfe(b), 2), "text": texte.get(v, "")}
                          for v, n, b in fassungen],
            "bilder": {v: vorschaubild(b) for v, _n, b in fassungen},
            "voll": {v: als_png(b) for v, _n, b in fassungen if v == vid},
            "beste": vid, "text": text, "einzelbilder": len(graue), "verschiebungen": versch[:60],
            "dauer": round(time.monotonic() - start, 2),
            "hinweis": "" if text else "Kein Text erkannt \u2013 einen kleineren Bereich um den Text w\u00e4hlen hilft."}
