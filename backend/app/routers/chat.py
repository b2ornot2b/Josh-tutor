"""Ask-Rishi chat — RAG-grounded, persona-aware, SSE streaming."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from sse_starlette.sse import EventSourceResponse

from backend.app.models.schemas import ChatRequest
from backend.app.services import llm, memory, persona, rag, student
from backend.app.utils.auth_optional import current_identity

router = APIRouter()


async def _student_context(_identity: dict) -> persona.StudentContext:
    s = await student.get_student()
    streak = await student.get_streak()
    struggles = await student.recent_struggles(s.id if s else student.DEFAULT_STUDENT_ID, limit=3)
    return persona.StudentContext(
        name=s.name if s else "Joshua",
        streak_days=streak.current_days,
        recent_struggles=struggles or None,
    )


def _rag_context(req: ChatRequest) -> persona.RAGContext | None:
    if not req.subject:
        return None
    passages = rag.retrieve(
        req.message,
        subject=req.subject,
        chapter=req.chapter,
        k=5,
    )
    if not passages:
        return persona.RAGContext(subject=req.subject, chapter=req.chapter, passages=[])
    return persona.RAGContext(
        subject=req.subject,
        chapter=req.chapter,
        passages=[{"page": p.page, "text": p.text} for p in passages],
    )


@router.post("/chat")
async def chat(req: ChatRequest, identity: dict = Depends(current_identity)):
    student_ctx = await _student_context(identity)
    rag_ctx = _rag_context(req)
    mem = await memory.build_memory()
    memory_block = memory.to_prompt_block(mem)

    system_prompt = persona.compose_system_prompt(
        student=student_ctx,
        memory_block=memory_block,
        rag=rag_ctx,
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": req.message},
    ]

    async def event_source():
        citations = []
        if rag_ctx and rag_ctx.passages:
            citations = [
                {"page": p["page"]} for p in rag_ctx.passages if p.get("page")
            ]
        if citations:
            yield {
                "event": "citations",
                "data": json.dumps({"citations": citations}),
            }
        async for delta in llm.stream_chat(messages, temperature=0.7, max_tokens=600):
            yield {"event": "message", "data": json.dumps({"delta": delta})}
        yield {"event": "done", "data": json.dumps({"done": True})}

    return EventSourceResponse(event_source())
