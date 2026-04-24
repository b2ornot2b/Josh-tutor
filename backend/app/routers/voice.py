"""Voice endpoints: WebSocket streaming + REST read-aloud.

WebSocket `/api/voice/stream` (bidirectional, binary PCM + text JSON):
  Client → server:
    - binary frame  = raw PCM16LE @ 16 kHz mono (mic input)
    - text frame    = JSON control: {"type":"start"|"end"|"cancel", ...}
  Server → client:
    - text frame    = JSON event
        {"type":"state", "state":"listening|thinking|speaking|idle"}
        {"type":"transcript_partial", "text":"..."}
        {"type":"transcript_final",   "text":"...", "lang":"en"}
        {"type":"citations", "citations":[{"page": 7}, ...]}
        {"type":"tts_start", "sample_rate":24000}
        {"type":"tts_end"}
        {"type":"error", "message":"..."}
    - binary frame  = TTS PCM16LE at the declared sample rate

REST `POST /api/voice/tts` (for the 🔊 read-aloud button):
  body: {"text":"...", "voice":"af_bella", "speed":1.0, "lang":"en-us"}
  response: audio/wav
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from pydantic import BaseModel

from backend.app.services import llm, persona, rag, stt, student, tts, vad
from backend.app.utils.auth_optional import current_identity

log = logging.getLogger("voice")

router = APIRouter(prefix="/voice", tags=["voice"])

SAMPLE_RATE_IN = 16_000  # Whisper / Silero default
MAX_UTTERANCE_SEC = 30
MAX_UTTERANCE_BYTES = SAMPLE_RATE_IN * 2 * MAX_UTTERANCE_SEC


# ---------------------------------------------------------------------------
# REST — read-aloud
# ---------------------------------------------------------------------------
class TTSRequest(BaseModel):
    text: str
    voice: str | None = None
    speed: float = 1.0
    lang: str = "en-us"


@router.post("/tts")
async def tts_endpoint(
    req: TTSRequest, identity: dict = Depends(current_identity)
) -> Response:
    ok, reason = tts.available()
    if not ok:
        raise HTTPException(status_code=503, detail=f"TTS unavailable: {reason}")

    pcm, sr = await asyncio.to_thread(
        tts.synthesize,
        req.text,
        voice=req.voice or tts.DEFAULT_VOICE,
        speed=max(0.5, min(2.0, req.speed)),
        lang=req.lang,
    )
    wav = tts.to_wav(pcm, sr)
    return Response(
        content=wav,
        media_type="audio/wav",
        headers={"Cache-Control": "no-store"},
    )


@router.get("/status")
async def status_endpoint(identity: dict = Depends(current_identity)) -> dict[str, Any]:
    stt_ok, stt_reason = stt.available()
    tts_ok, tts_reason = tts.available()
    vad_ok, vad_reason = vad.available()
    return {
        "stt": {"available": stt_ok, "reason": stt_reason},
        "tts": {"available": tts_ok, "reason": tts_reason},
        "vad": {"available": vad_ok, "reason": vad_reason},
    }


# ---------------------------------------------------------------------------
# WebSocket — bidirectional voice loop
# ---------------------------------------------------------------------------
async def _send_json(ws: WebSocket, payload: dict) -> None:
    await ws.send_text(json.dumps(payload))


async def _stream_tts_back(ws: WebSocket, text: str, voice: str, lang: str) -> None:
    ok, reason = tts.available()
    if not ok:
        await _send_json(ws, {"type": "error", "message": f"TTS unavailable: {reason}"})
        return
    await _send_json(ws, {"type": "state", "state": "speaking"})
    started = False
    async for pcm, sr in tts.synthesize_stream(text, voice=voice, lang=lang):
        if not started:
            await _send_json(ws, {"type": "tts_start", "sample_rate": sr})
            started = True
        await ws.send_bytes(pcm)
    await _send_json(ws, {"type": "tts_end"})


async def _rishi_reply(message: str, subject: str | None, chapter: int | None) -> str:
    s = await student.get_student()
    streak = await student.get_streak()
    student_ctx = persona.StudentContext(
        name=s.name if s else "Joshua",
        streak_days=streak.current_days,
    )
    rag_ctx = None
    citations: list[dict] = []
    if subject:
        passages = rag.retrieve(message, subject=subject, chapter=chapter, k=5)
        if passages:
            rag_ctx = persona.RAGContext(
                subject=subject,
                chapter=chapter,
                passages=[{"page": p.page, "text": p.text} for p in passages],
            )
            citations = [{"page": p.page} for p in passages]
    system_prompt = persona.compose_system_prompt(student=student_ctx, rag=rag_ctx)
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": message},
    ]
    reply = await asyncio.to_thread(
        llm.chat, messages, temperature=0.7, max_tokens=400
    )
    return reply, citations


@router.websocket("/stream")
async def voice_stream(ws: WebSocket) -> None:
    await ws.accept()
    voice = tts.DEFAULT_VOICE
    lang = "en-us"
    subject: str | None = None
    chapter: int | None = None
    concept: str | None = None

    buffer = bytearray()
    await _send_json(ws, {"type": "state", "state": "idle"})

    try:
        while True:
            msg = await ws.receive()
            if msg["type"] == "websocket.disconnect":
                break

            if "bytes" in msg and msg["bytes"] is not None:
                buffer.extend(msg["bytes"])
                if len(buffer) > MAX_UTTERANCE_BYTES:
                    await _send_json(
                        ws,
                        {
                            "type": "error",
                            "message": (
                                f"utterance exceeded {MAX_UTTERANCE_SEC} s — cutting"
                            ),
                        },
                    )
                    buffer = buffer[-MAX_UTTERANCE_BYTES:]
                continue

            if "text" in msg and msg["text"] is not None:
                try:
                    control = json.loads(msg["text"])
                except json.JSONDecodeError:
                    await _send_json(
                        ws, {"type": "error", "message": "invalid JSON control"}
                    )
                    continue

                kind = control.get("type")
                if kind == "configure":
                    voice = control.get("voice") or voice
                    lang = control.get("lang") or lang
                    subject = control.get("subject")
                    chapter = control.get("chapter")
                    concept = control.get("concept")
                    await _send_json(ws, {"type": "state", "state": "idle"})

                elif kind == "start":
                    buffer.clear()
                    await _send_json(ws, {"type": "state", "state": "listening"})

                elif kind == "end":
                    if not buffer:
                        await _send_json(
                            ws, {"type": "error", "message": "no audio captured"}
                        )
                        continue
                    await _send_json(ws, {"type": "state", "state": "thinking"})
                    pcm_bytes = bytes(buffer)
                    buffer.clear()

                    stt_ok, stt_reason = stt.available()
                    if not stt_ok:
                        await _send_json(
                            ws,
                            {
                                "type": "error",
                                "message": f"STT unavailable: {stt_reason}",
                            },
                        )
                        await _send_json(ws, {"type": "state", "state": "idle"})
                        continue
                    try:
                        result = await asyncio.to_thread(
                            stt.transcribe_pcm, pcm_bytes, sample_rate=SAMPLE_RATE_IN
                        )
                    except Exception as e:  # noqa: BLE001
                        await _send_json(
                            ws, {"type": "error", "message": f"STT error: {e}"}
                        )
                        await _send_json(ws, {"type": "state", "state": "idle"})
                        continue
                    transcript = result["text"]
                    await _send_json(
                        ws,
                        {
                            "type": "transcript_final",
                            "text": transcript,
                            "lang": result.get("language"),
                        },
                    )
                    if not transcript:
                        await _send_json(ws, {"type": "state", "state": "idle"})
                        continue

                    reply, citations = await _rishi_reply(transcript, subject, chapter)
                    if citations:
                        await _send_json(
                            ws, {"type": "citations", "citations": citations}
                        )
                    await _send_json(
                        ws, {"type": "assistant_text", "text": reply}
                    )
                    await _stream_tts_back(ws, reply, voice, lang)
                    await _send_json(ws, {"type": "state", "state": "idle"})

                elif kind == "say":
                    # Server-initiated utterance (e.g. read-aloud of a lesson card)
                    text_to_speak = control.get("text") or ""
                    if text_to_speak:
                        await _stream_tts_back(ws, text_to_speak, voice, lang)
                        await _send_json(ws, {"type": "state", "state": "idle"})

                elif kind == "cancel":
                    buffer.clear()
                    await _send_json(ws, {"type": "state", "state": "idle"})

                else:
                    await _send_json(
                        ws,
                        {"type": "error", "message": f"unknown control: {kind}"},
                    )

    except WebSocketDisconnect:
        log.info("voice ws disconnect")
    except Exception as e:  # noqa: BLE001
        log.exception("voice ws error")
        try:
            await _send_json(ws, {"type": "error", "message": str(e)})
        except Exception:  # noqa: BLE001
            pass
