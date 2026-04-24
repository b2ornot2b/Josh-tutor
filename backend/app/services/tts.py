"""Text-to-speech via Kokoro.

Kokoro is a small (~82M) open-weights TTS model with natural voice output
across multiple speakers. We use the `kokoro-onnx` runtime for CPU-friendly
inference on the Mac Studio.

Voice catalog (subset — call kokoro_onnx.list_voices() for the full set):
  - af_bella      — female, warm, American (good default)
  - af_sarah      — female, crisp, American
  - am_michael    — male, calm, American
  - bf_alice      — female, British
  - hf_alpha      — female, Hindi (Devanagari + romanised)
  - hm_psi        — male, Hindi
  - af_nicole     — female, hushed/quiet
"""

from __future__ import annotations

import io
import os
import threading
import wave
from collections.abc import AsyncIterator

import numpy as np

DEFAULT_VOICE = os.environ.get("TTS_VOICE", "af_bella")
DEFAULT_SAMPLE_RATE = 24_000


class TtsUnavailable(RuntimeError):
    """TTS cannot run (missing package, model files, etc.)."""


_lock = threading.Lock()
_engine = None
_load_error: str | None = None
_MODEL_PATH_ENV = "KOKORO_MODEL"
_VOICES_PATH_ENV = "KOKORO_VOICES"


def _ensure_loaded() -> None:
    global _engine, _load_error
    if _engine is not None or _load_error is not None:
        return
    with _lock:
        if _engine is not None or _load_error is not None:
            return
        try:
            from kokoro_onnx import Kokoro
        except ImportError as e:
            _load_error = f"kokoro-onnx not installed: {e}"
            return
        model_path = os.environ.get(_MODEL_PATH_ENV, "models/kokoro-v1.0.onnx")
        voices_path = os.environ.get(_VOICES_PATH_ENV, "models/voices-v1.0.bin")
        try:
            _engine = Kokoro(model_path, voices_path)
        except FileNotFoundError as e:
            _load_error = (
                f"Kokoro model/voices file missing: {e}. "
                "Run scripts/download_voice_models.sh first."
            )
        except Exception as e:  # noqa: BLE001
            _load_error = f"Kokoro init failed: {e}"


def available() -> tuple[bool, str]:
    _ensure_loaded()
    if _engine is not None:
        return True, f"kokoro-onnx ({DEFAULT_VOICE})"
    return False, _load_error or "not loaded"


def synthesize(
    text: str,
    *,
    voice: str = DEFAULT_VOICE,
    speed: float = 1.0,
    lang: str = "en-us",
) -> tuple[bytes, int]:
    """One-shot TTS. Returns (pcm16_bytes, sample_rate)."""
    _ensure_loaded()
    if _engine is None:
        raise TtsUnavailable(_load_error or "engine not loaded")
    if not text.strip():
        return b"", DEFAULT_SAMPLE_RATE

    samples, sr = _engine.create(text, voice=voice, speed=speed, lang=lang)
    # Kokoro returns float32 in [-1, 1]. Convert to 16-bit PCM LE.
    pcm = (np.clip(samples, -1.0, 1.0) * 32767.0).astype(np.int16)
    return pcm.tobytes(), int(sr)


async def synthesize_stream(
    text: str,
    *,
    voice: str = DEFAULT_VOICE,
    speed: float = 1.0,
    lang: str = "en-us",
    chunk_chars: int = 140,
) -> AsyncIterator[tuple[bytes, int]]:
    """Yield (pcm_chunk, sample_rate) per sentence-ish segment so the client
    can start playback before the whole string is synthesised."""
    import re

    sentences = re.split(r"(?<=[\.\!\?])\s+|\n+", text.strip())
    buffer = ""
    for s in sentences:
        if not s:
            continue
        buffer = (buffer + " " + s).strip() if buffer else s
        if len(buffer) >= chunk_chars:
            pcm, sr = synthesize(buffer, voice=voice, speed=speed, lang=lang)
            yield pcm, sr
            buffer = ""
    if buffer:
        pcm, sr = synthesize(buffer, voice=voice, speed=speed, lang=lang)
        yield pcm, sr


def to_wav(pcm_bytes: bytes, sample_rate: int) -> bytes:
    """Wrap raw PCM-16 mono in a WAV container for direct browser playback."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(pcm_bytes)
    return buf.getvalue()
