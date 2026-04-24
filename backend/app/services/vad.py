"""Voice activity detection via Silero VAD.

Lazy-loaded so that importing this module is cheap; the ~2 MB ONNX model is
only fetched on first call. Works on 16 kHz mono 16-bit PCM.

In environments without the `silero-vad` package or its model files, the
detector falls back to an energy-threshold detector so the pipeline keeps
working (with lower accuracy).
"""

from __future__ import annotations

import threading
from dataclasses import dataclass

import numpy as np

SAMPLE_RATE = 16_000
WINDOW_MS = 30
WINDOW_SAMPLES = SAMPLE_RATE * WINDOW_MS // 1000  # 480 samples @ 16 kHz

_lock = threading.Lock()
_model = None
_utils = None
_unavailable_reason: str | None = None


def _try_load_silero() -> None:
    """Best-effort load of Silero VAD via the silero-vad pip package."""
    global _model, _utils, _unavailable_reason
    try:
        from silero_vad import get_speech_timestamps, load_silero_vad
    except ImportError as e:
        _unavailable_reason = f"silero-vad not installed ({e}); using energy fallback"
        return
    try:
        _model = load_silero_vad()
        _utils = {"get_speech_timestamps": get_speech_timestamps}
    except Exception as e:  # noqa: BLE001
        _unavailable_reason = f"silero-vad model load failed ({e}); using energy fallback"
        _model = None


def available() -> tuple[bool, str]:
    """Return (silero_available, reason)."""
    if _model is None and _unavailable_reason is None:
        with _lock:
            if _model is None and _unavailable_reason is None:
                _try_load_silero()
    return (_model is not None), (_unavailable_reason or "silero-vad loaded")


@dataclass(slots=True)
class VADResult:
    has_speech: bool
    speech_ratio: float    # 0..1 proportion of window that contained speech
    backend: str           # 'silero' | 'energy'


def detect(pcm_bytes: bytes, *, threshold: float = 0.5) -> VADResult:
    """Run VAD on a single audio buffer.

    pcm_bytes: 16-bit little-endian PCM, mono, 16 kHz.
    threshold: speech-probability threshold for Silero; ignored by fallback.
    """
    if len(pcm_bytes) == 0:
        return VADResult(False, 0.0, "energy")
    samples = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0

    silero_ready, _ = available()
    if silero_ready and _model is not None:
        try:
            import torch

            wav = torch.from_numpy(samples)
            timestamps = _utils["get_speech_timestamps"](
                wav, _model, threshold=threshold, sampling_rate=SAMPLE_RATE
            )
            if timestamps:
                total_speech = sum(t["end"] - t["start"] for t in timestamps)
                ratio = min(1.0, total_speech / max(len(samples), 1))
                return VADResult(True, ratio, "silero")
            return VADResult(False, 0.0, "silero")
        except Exception:  # noqa: BLE001 — fall through to energy backend
            pass

    # Energy fallback — mean absolute amplitude gate.
    energy = float(np.mean(np.abs(samples)))
    has = energy > 0.015  # conservative; 16-bit noise floor is ~0.005-0.010
    return VADResult(has, float(min(1.0, energy * 20)), "energy")
