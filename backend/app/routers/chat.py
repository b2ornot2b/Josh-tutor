import json

from fastapi import APIRouter, Depends
from sse_starlette.sse import EventSourceResponse

from backend.app.models.schemas import ChatRequest
from backend.app.services import llm
from backend.app.utils.auth_optional import current_identity

router = APIRouter()

_SYSTEM_STUB = (
    "You are Rishi, a warm and curious tutor for Joshua, an 8th-grade CBSE student. "
    "Keep answers short, kind, and age-appropriate. This is a stub; Wave 2 will wire "
    "full persona + RAG context."
)


@router.post("/chat")
async def chat(req: ChatRequest, identity: dict = Depends(current_identity)):
    messages = [
        {"role": "system", "content": _SYSTEM_STUB},
        {"role": "user", "content": req.message},
    ]

    async def event_source():
        async for delta in llm.stream_chat(messages):
            yield {"event": "message", "data": json.dumps({"delta": delta})}
        yield {"event": "done", "data": json.dumps({"done": True})}

    return EventSourceResponse(event_source())
