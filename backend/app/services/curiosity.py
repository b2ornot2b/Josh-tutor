"""Curiosity thread — Joshua's "ask anything" surface.

Questions are saved instantly; Rishi's answer is generated in the background
so the UI can show an immediate "thinking…" state and poll for the answer.
"""

from __future__ import annotations

import asyncio
from dataclasses import asdict, dataclass
from pathlib import Path

from backend.app.db import connection
from backend.app.services import llm, memory, persona, rag
from backend.app.services import student as student_svc

_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "curiosity_answer.md"

# Rough subject-guessing keywords — low-fidelity, only used as a hint for
# which RAG collection to look in. If nothing matches, we skip RAG.
_SUBJECT_HINTS: dict[str, list[str]] = {
    "math": ["math", "algebra", "geometry", "number", "ratio", "equation", "fraction"],
    "science": [
        "science", "physics", "chemistry", "biology", "plant", "animal",
        "force", "pressure", "crop", "cell", "light", "sound", "atom",
    ],
    "sst": [
        "history", "geography", "civics", "india", "mughal", "british",
        "constitution", "climate", "mountain", "river",
    ],
    "english": ["english", "grammar", "poem", "story", "verb", "tense"],
    "hindi": ["hindi", "kavita", "vyakaran"],
    "cs": ["computer", "coding", "program", "algorithm", "code", "python", "internet"],
}


@dataclass(slots=True)
class CuriosityRow:
    id: int
    student_id: int
    question: str
    answer: str | None
    related_concept_id: str | None
    created_at: str


def _row(r) -> CuriosityRow:
    return CuriosityRow(
        id=r["id"],
        student_id=r["student_id"],
        question=r["question"],
        answer=r["answer"],
        related_concept_id=r["related_concept_id"],
        created_at=r["created_at"],
    )


def _guess_subject(question: str) -> str | None:
    q = question.lower()
    scores: dict[str, int] = {}
    for subject, kws in _SUBJECT_HINTS.items():
        scores[subject] = sum(1 for k in kws if k in q)
    best = max(scores.values()) if scores else 0
    if best == 0:
        return None
    for subject, score in scores.items():
        if score == best:
            return subject
    return None


async def create(
    student_id: int, question: str
) -> CuriosityRow:
    q = (question or "").strip()
    if not q:
        raise ValueError("empty question")
    async with connection() as db:
        cur = await db.execute(
            """INSERT INTO curiosity (student_id, question)
               VALUES (?, ?)""",
            (student_id, q),
        )
        await db.commit()
        cid = cur.lastrowid or 0
        async with db.execute(
            "SELECT * FROM curiosity WHERE id = ?", (cid,)
        ) as c2:
            row = await c2.fetchone()
    return _row(row)


async def list_recent(student_id: int, *, limit: int = 30) -> list[CuriosityRow]:
    async with connection() as db:
        async with db.execute(
            """SELECT * FROM curiosity
                WHERE student_id = ?
                ORDER BY created_at DESC LIMIT ?""",
            (student_id, limit),
        ) as cur:
            rows = await cur.fetchall()
    return [_row(r) for r in rows]


async def get_one(cid: int, student_id: int) -> CuriosityRow | None:
    async with connection() as db:
        async with db.execute(
            "SELECT * FROM curiosity WHERE id = ? AND student_id = ?",
            (cid, student_id),
        ) as cur:
            row = await cur.fetchone()
    return _row(row) if row else None


async def delete_one(cid: int, student_id: int) -> bool:
    async with connection() as db:
        cur = await db.execute(
            "DELETE FROM curiosity WHERE id = ? AND student_id = ?",
            (cid, student_id),
        )
        await db.commit()
        return (cur.rowcount or 0) > 0


def _load_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8").strip()


async def generate_answer(cid: int, student_id: int) -> CuriosityRow:
    row = await get_one(cid, student_id)
    if not row:
        raise ValueError(f"curiosity {cid} not found")
    if row.answer:
        return row

    subject = _guess_subject(row.question)
    rag_ctx = None
    if subject:
        passages = rag.retrieve(row.question, subject=subject, k=5)
        if passages:
            rag_ctx = persona.RAGContext(
                subject=subject,
                passages=[{"page": p.page, "text": p.text} for p in passages],
            )

    mem = await memory.build_memory(student_id)
    memory_block = memory.to_prompt_block(mem)

    system = persona.compose_system_prompt(
        memory_block=memory_block,
        rag=rag_ctx,
        task_hint=_load_prompt(),
    )
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": row.question},
    ]
    try:
        answer = await asyncio.to_thread(
            llm.chat, messages, temperature=0.7, max_tokens=800
        )
    except Exception as e:  # noqa: BLE001 — store a human-readable note
        answer = (
            "Rishi couldn't reach the network for this one — try again later. "
            f"({type(e).__name__})"
        )

    async with connection() as db:
        await db.execute(
            "UPDATE curiosity SET answer = ? WHERE id = ?",
            (answer.strip(), cid),
        )
        await db.commit()
    return await get_one(cid, student_id) or row


def as_dict(row: CuriosityRow) -> dict:
    return asdict(row)
