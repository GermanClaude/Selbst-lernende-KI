"""Novas eigene Sprach-Engine - ganz ohne Hilfsprogramm.

Text -> (nova_text) Woerter -> (nova_aussprache) Laute -> Laut-Nummern -> Stimm-Modell (ONNX) -> WAV.

- Das Stimm-Modell ist dieselbe Datei wie beim Piper-Weg (Kerstin/Thorsten, VITS als ONNX, CC0/CC-BY).
- Gerechnet wird mit onnxruntime (MIT) DIREKT in Nova - onnxruntime und numpy stecken ohnehin schon in
  Nova (faster-whisper braucht sie). Kein eigener Prozess, keine zweite Python-Laufzeit.
- Die Aussprache macht nova_aussprache.py mit eigenen deutschen Regeln - kein espeak, also kein GPL.

Die Schnittstelle ist dieselbe wie beim Piper-Motor in nova_stimme.py (wav(text), rate, lebt(), beenden()),
damit NovaSpeaker, Anrufe und alle Modi beide Wege gleich nutzen.
"""
from __future__ import annotations

import io
import json
import os
import threading
import wave
from pathlib import Path

from . import nova_aussprache, nova_text

PAUSE_ZWISCHEN_SAETZEN = 0.12     # Sekunden Stille zwischen zwei Saetzen


def onnx_da() -> bool:
    import importlib.util

    try:
        return (importlib.util.find_spec("onnxruntime") is not None
                and importlib.util.find_spec("numpy") is not None)
    except (ImportError, ValueError):
        return False


class EigenerMotor:
    """Eine geladene Stimme. Thread-sicher (ein Auftrag zur Zeit)."""

    def __init__(self, onnx: Path, konfig: Path, laenge: float = 1.0, sitzung=None):
        info = json.loads(Path(konfig).read_text(encoding="utf-8"))
        self.rate = int((info.get("audio") or {}).get("sample_rate") or 22050)
        self.id_map: dict[str, list[int]] = info.get("phoneme_id_map") or {}
        inferenz = info.get("inference") or {}
        self.scales = [float(inferenz.get("noise_scale", 0.667)),
                       float(laenge) * float(inferenz.get("length_scale", 1.0)),
                       float(inferenz.get("noise_w", 0.8))]
        self._lock = threading.Lock()
        if sitzung is None:
            import onnxruntime as ort

            opts = ort.SessionOptions()
            opts.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 2) // 2))
            opts.log_severity_level = 3
            sitzung = ort.InferenceSession(str(onnx), sess_options=opts, providers=["CPUExecutionProvider"])
        self._sitzung = sitzung
        self._eingaben = {e.name for e in sitzung.get_inputs()}

    # -- Laute -> Nummern -------------------------------------------------------------------------------
    def ids(self, laute: list[str]) -> list[int]:
        """Wie die Stimme trainiert wurde: Anfang '^', nach jedem Laut die Pause '_', Ende '$'."""
        m = self.id_map
        pad = m.get("_", [0])
        ids = list(m.get("^", [1])) + list(pad)
        for laut in laute:
            nummern = m.get(laut)
            if nummern is None:             # unbekannter Laut: zeichenweise versuchen, sonst weglassen
                for zeichen in laut:
                    if zeichen in m:
                        ids += m[zeichen] + pad
                continue
            ids += nummern + pad
        return ids + list(m.get("$", [2]))

    # -- Rechnen ----------------------------------------------------------------------------------------
    def _rechnen(self, ids: list[int]):
        import numpy as np

        eingabe = {"input": np.array([ids], dtype=np.int64),
                   "input_lengths": np.array([len(ids)], dtype=np.int64),
                   "scales": np.array(self.scales, dtype=np.float32)}
        if "sid" in self._eingaben:
            eingabe["sid"] = np.array([0], dtype=np.int64)
        audio = self._sitzung.run(None, eingabe)[0]
        audio = np.clip(np.asarray(audio, dtype=np.float32).reshape(-1), -1.0, 1.0)
        return (audio * 32767.0).astype("<i2").tobytes()

    def pcm(self, text: str) -> bytes:
        """Text -> PCM16 mono (self.rate)."""
        stille = b"\x00\x00" * int(self.rate * PAUSE_ZWISCHEN_SAETZEN)
        teile = []
        with self._lock:
            for satz in nova_aussprache.saetze_in_lauten(nova_text.normalisieren(text)):
                if not satz:
                    continue
                if teile:
                    teile.append(stille)
                teile.append(self._rechnen(self.ids(satz)))
        return b"".join(teile)

    def wav(self, text: str, timeout: float = 60.0) -> bytes:
        puffer = io.BytesIO()
        with wave.open(puffer, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(self.rate)
            w.writeframes(self.pcm(text))
        return puffer.getvalue()

    def lebt(self) -> bool:
        return self._sitzung is not None

    def beenden(self) -> None:
        self._sitzung = None
