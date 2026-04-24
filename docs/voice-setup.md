# Voice setup — Josh Tutor

Natural voice interaction (push-to-talk, continuous dialog, read-aloud) runs
entirely on the Mac Studio. Nothing audio-related runs on the Pi beyond the
browser's Web Audio / WebSocket plumbing.

## Pipeline

```
  ┌─────────────── Raspberry Pi (kiosk) ────────────────┐
  │  Mic  ─► Web Audio (PCM16 @ 16kHz)                  │
  │     └─► WebSocket /api/voice/stream ──► Mac Studio  │
  │                                                     │
  │  Speakers  ◄─ AudioContext ◄── PCM back over WS    │
  └─────────────────────────────────────────────────────┘
           │
           ▼
  ┌─────────────── Mac Studio M3 Ultra ─────────────────┐
  │  VAD        Silero VAD (ONNX, ~2 MB)                │
  │    ▼                                                │
  │  STT        faster-whisper distil-large-v3 (int8)   │
  │    ▼                                                │
  │  LLM        omlx Gemma-31B-it-8bit (via openai)     │
  │    ▼                                                │
  │  TTS        Kokoro-82M onnx (af_bella default)      │
  │    ▼                                                │
  │  PCM stream back to Pi                              │
  └─────────────────────────────────────────────────────┘
```

Realistic latency on M3 Ultra:
- VAD: ~10 ms per 30 ms window
- STT (5-sec utterance): 200–500 ms
- LLM (first token): 500–1000 ms
- TTS (first chunk): 100–200 ms
- Total end-of-utterance → start-of-reply: **1.5–2 s**

## One-time setup

```bash
# After scripts/setup.sh has created backend/.venv
bash scripts/download_voice_models.sh
```

That installs `faster-whisper`, `silero-vad`, `kokoro-onnx` into the backend
venv, and downloads the Kokoro model + voices into `./models/`.

## Environment overrides (optional)

| Var | Default | Purpose |
|-----|---------|---------|
| `WHISPER_MODEL` | `distil-large-v3` | e.g. `small`, `medium`, `large-v3` |
| `WHISPER_COMPUTE` | `int8` | `int8`, `int8_float16`, `float16` |
| `KOKORO_MODEL` | `models/kokoro-v1.0.onnx` | path to ONNX file |
| `KOKORO_VOICES` | `models/voices-v1.0.bin` | path to voices blob |
| `TTS_VOICE` | `af_bella` | see voices list below |

## Kokoro voices worth trying

| id | quality |
|----|---------|
| `af_bella` | warm female American (default) |
| `af_sarah` | crisp female American |
| `am_michael` | calm male American |
| `bf_alice` | female British |
| `hf_alpha` | female Hindi |
| `hm_psi` | male Hindi |

Pick in the frontend UI (Settings > Voice) or via an env var before starting.

## Troubleshooting

### `GET /api/voice/status` reports `stt.available = false`
`scripts/download_voice_models.sh` was skipped, or faster-whisper's model
download failed. Check network (HuggingFace) and rerun.

### `POST /api/voice/tts` returns 503 `"Kokoro model/voices file missing"`
The download script didn't complete. Confirm that `models/kokoro-v1.0.onnx`
and `models/voices-v1.0.bin` both exist and are non-empty.

### WebSocket connects but Rishi never replies
Check `/api/voice/status` first. If all three are available, capture browser
console + backend stderr — likely an audio-format mismatch (Pi's browser must
send 16-bit LE PCM at 16 kHz).

### Audio is robotic
The `energy` VAD fallback is being used (Silero model didn't load). Re-run
the download script and restart the backend.

## Sandbox note

In sandboxed development environments where the voice models can't run, the
services fail gracefully:
- `GET /api/voice/status` truthfully reports availability per subsystem
- `POST /api/voice/tts` returns HTTP 503 with the reason
- WebSocket sends a `{type:"error"}` event instead of dying

The rest of the app (chat, lessons, mastery) continues to work without voice.
