"""Teach-it-back endpoints."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from backend.app.services import teach
from backend.app.utils.auth_optional import current_identity

router = APIRouter(prefix="/teach", tags=["teach"])


class StartRequest(BaseModel):
    concept_id: str


class StartResponse(BaseModel):
    session_id: str
    opening: str
    max_turns: int


class ReplyRequest(BaseModel):
    session_id: str
    message: str


@router.post("/start", response_model=StartResponse)
async def start(
    req: StartRequest, identity: dict = Depends(current_identity)
) -> StartResponse:
    try:
        session_id, opening = await teach.start_session(req.concept_id)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return StartResponse(
        session_id=session_id,
        opening=opening,
        max_turns=teach.MAX_STUDENT_TURNS,
    )


@router.post("/reply")
async def reply(req: ReplyRequest, identity: dict = Depends(current_identity)):
    session = teach.get_session(req.session_id)
    if session is None:
        raise HTTPException(400, "unknown session")
    if session.closed:
        raise HTTPException(400, "session already closed")

    async def event_source():
        first = True
        try:
            async for stage, delta in teach.reply_stream(
                req.session_id, req.message
            ):
                if first:
                    yield {
                        "event": "stage",
                        "data": json.dumps({"stage": stage}),
                    }
                    first = False
                yield {
                    "event": "message",
                    "data": json.dumps({"delta": delta}),
                }
        except ValueError as e:
            yield {"event": "error", "data": json.dumps({"message": str(e)})}
            return
        done_session = teach.get_session(req.session_id)
        yield {
            "event": "done",
            "data": json.dumps({
                "done": True,
                "closed": bool(done_session and done_session.closed),
            }),
        }

    return EventSourceResponse(event_source())
