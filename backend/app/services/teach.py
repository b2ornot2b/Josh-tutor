"""Teach-it-back session — Joshua explains, Rishi plays confused student.

Session state is in-memory. Each session carries the full conversation and
a turn counter; at turn 4 (Rishi's 3rd reply), the system prompt instructs
Rishi to shift from curious-student into a warm wrap-up.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from pathlib import Path

from backend.app.services import llm, memory, persona, rag, student

_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "teach_back.md"
MAX_STUDENT_TURNS = 3   # Joshua speaks at most 3 times; next Rishi reply is wrap-up


@dataclass(slots=True)
class TeachSession:
    id: str
    student_id: int
    concept_id: str
    concept_title: str
    subject: str
    chapter: int
    history: list[dict] = field(default_factory=list)
    student_turns: int = 0  # # of times Joshua has spoken
    closed: bool = False

    def stage(self) -> str:
        # "opening" | "probe" | "wrapup"
        if self.student_turns == 0:
            return "opening"
        if self.student_turns >= MAX_STUDENT_TURNS:
            return "wrapup"
        return "probe"


_sessions: dict[str, TeachSession] = {}
_lock = asyncio.Lock()


def _load_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8").strip()


async def _build_system_prompt(session: TeachSession) -> str:
    mem = await memory.build_memory(session.student_id)
    memory_block = memory.to_prompt_block(mem)

    passages = rag.retrieve(
        session.concept_title,
        subject=session.subject,
        chapter=session.chapter,
        k=4,
    )
    rag_ctx = None
    if passages:
        rag_ctx = persona.RAGContext(
            subject=session.subject,
            chapter=session.chapter,
            passages=[{"page": p.page, "text": p.text} for p in passages],
        )

    stage = session.stage()
    stage_note = {
        "opening": "(This is turn 1 — the kick-off message from the server has already gone out. You will not reply yet.)",
        "probe":   "Turn type for your next reply: **probe** — play the curious student. One short follow-up question.",
        "wrapup":  "Turn type for your next reply: **wrapup** — drop the student role and give a 2-3 sentence Rishi-voiced close-out.",
    }[stage]

    return persona.compose_system_prompt(
        memory_block=memory_block,
        rag=rag_ctx,
        task_hint=_load_prompt() + "\n\n## This reply\n" + stage_note +
                  f"\n\nConcept being taught: **{session.concept_title}**.",
    )


def _opening_line(concept_title: str) -> str:
    return (
        f"Okay — teach me about **{concept_title}** as if I don't know anything. "
        "What's the core idea, in your own words?"
    )


async def start_session(
    concept_id: str, student_id: int = student.DEFAULT_STUDENT_ID
) -> tuple[str, str]:
    row = await student.get_concept(concept_id)
    if not row:
        raise ValueError(f"unknown concept_id: {concept_id}")
    session = TeachSession(
        id=uuid.uuid4().hex,
        student_id=student_id,
        concept_id=concept_id,
        concept_title=row.title,
        subject=row.subject,
        chapter=row.chapter,
    )
    opening = _opening_line(row.title)
    session.history.append({"role": "assistant", "content": opening})
    async with _lock:
        _sessions[session.id] = session
    return session.id, opening


async def reply_stream(
    session_id: str, message: str
) -> AsyncIterator[tuple[str, str]]:
    """Stream Rishi's reply. Yields (stage, delta) pairs.

    stage is the session stage for this reply ('probe' | 'wrapup') so the
    frontend can style accordingly.
    """
    async with _lock:
        session = _sessions.get(session_id)
    if session is None:
        raise ValueError("unknown session")
    if session.closed:
        raise ValueError("session already closed")

    session.student_turns += 1
    session.history.append({"role": "user", "content": message})
    stage = session.stage()

    system_prompt = await _build_system_prompt(session)
    messages = [
        {"role": "system", "content": system_prompt},
        *session.history,
    ]

    collected: list[str] = []
    async for delta in llm.stream_chat(
        messages, temperature=0.8, max_tokens=500
    ):
        collected.append(delta)
        yield stage, delta

    session.history.append({"role": "assistant", "content": "".join(collected)})
    if stage == "wrapup":
        session.closed = True


def get_session(session_id: str) -> TeachSession | None:
    return _sessions.get(session_id)
