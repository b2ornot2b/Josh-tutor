"""Speech-to-text via faster-whisper.

faster-whisper is a CTranslate2 port that runs on CPU (int8) or GPU. On
Apple Silicon (Mac Studio M3 Ultra) it hits near-realtime with large-v3.

Lazy model load. If faster-whisper isn't installed or model download fails,
transcribe() raises SttUnavailable with a clear reason — the voice router
surfaces this as HTTP 503.
"""

from __future__ import annotations

import io
import os
import threading
import wave

import numpy as np

DEFAULT_MODEL = os.environ.get("WHISPER_MODEL", "distil-large-v3")
DEFAULT_COMPUTE_TYPE = os.environ.get("WHISPER_COMPUTE", "int8")
SAMPLE_RATE = 16_000


class SttUnavailable(RuntimeError):
    """STT cannot run (missing package, model, or runtime error)."""


_lock = threading.Lock()
_model = None
_load_error: str | None = None


def _ensure_loaded() -> None:
    global _model, _load_error
    if _model is not None or _load_error is not None:
        return
    with _lock:
        if _model is not None or _load_error is not None:
            return
        try:
            from faster_whisper import WhisperModel

            _model = WhisperModel(DEFAULT_MODEL, compute_type=DEFAULT_COMPUTE_TYPE)
        except ImportError as e:
            _load_error = f"faster-whisper not installed: {e}"
        except Exception as e:  # noqa: BLE001
            _load_error = f"faster-whisper model load failed: {e}"


def available() -> tuple[bool, str]:
    _ensure_loaded()
    if _model is not None:
        return True, f"faster-whisper {DEFAULT_MODEL} ({DEFAULT_COMPUTE_TYPE})"
    return False, _load_error or "not loaded"


def transcribe_pcm(
    pcm_bytes: bytes,
    *,
    sample_rate: int = SAMPLE_RATE,
    language: str | None = None,
) -> dict:
    """Transcribe a raw PCM buffer. 16-bit LE, mono.

    Returns: {"text": "...", "language": "...", "duration_sec": float, "segments": [...]}
    """
    _ensure_loaded()
    if _model is None:
        raise SttUnavailable(_load_error or "model not loaded")

    samples = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0
    duration = len(samples) / sample_rate if sample_rate else 0.0

    segments_iter, info = _model.transcribe(
        samples,
        language=language,
        beam_size=1,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 300},
    )

    segments: list[dict] = []
    pieces: list[str] = []
    for seg in segments_iter:
        segments.append(
            {
                "start": float(seg.start),
                "end": float(seg.end),
                "text": seg.text.strip(),
            }
        )
        pieces.append(seg.text)

    return {
        "text": " ".join(p.strip() for p in pieces).strip(),
        "language": getattr(info, "language", None),
        "duration_sec": duration,
        "segments": segments,
    }


def transcribe_wav(wav_bytes: bytes, **kwargs) -> dict:
    """Transcribe a WAV container (16-bit LE mono)."""
    with wave.open(io.BytesIO(wav_bytes), "rb") as w:
        if w.getsampwidth() != 2 or w.getnchannels() != 1:
            raise ValueError("WAV must be 16-bit mono")
        rate = w.getframerate()
        frames = w.readframes(w.getnframes())
    return transcribe_pcm(frames, sample_rate=rate, **kwargs)
