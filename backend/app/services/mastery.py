"""Adaptive mastery-check sessions.

Flow: client POSTs /start with a concept_id -> we build a session that tracks
asked questions + scores + difficulty. Each /answer grades the reply, decides
the next difficulty (harder on correct, easier on wrong), and either returns
the next question or a final result (score, unlocked, SM-2 update applied).

Session state is kept in-memory. v1 is single-household; sessions are small
(8 questions, ~20 KB each) and expire on restart. Wave 6 can persist if needed.
"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from backend.app.services import persona, progression, rag, student
from backend.app.utils.json_llm import ask_json

_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "mastery.md"
_MAX_QUESTIONS = 6
_PASS_THRESHOLD = 0.67  # 4/6 correct → mastered

_DIFFICULTIES = ["easy", "medium", "hard"]


@dataclass(slots=True)
class _Q:
    question: dict[str, Any]
    answered: bool = False
    correct: bool | None = None
    chosen: str | None = None


@dataclass(slots=True)
class Session:
    id: str
    student_id: int
    concept_id: str
    subject: str
    chapter: int
    chapter_title: str | None
    concept_title: str
    difficulty: str = "medium"
    questions: list[_Q] = field(default_factory=list)
    finished: bool = False

    def score(self) -> float:
        answered = [q for q in self.questions if q.answered]
        if not answered:
            return 0.0
        return sum(1 for q in answered if q.correct) / len(answered)


_sessions: dict[str, Session] = {}
_lock = asyncio.Lock()


def _load_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8").strip()


async def _generate_question(session: Session) -> dict[str, Any]:
    row = await student.get_concept(session.concept_id)
    if not row:
        raise ValueError(f"unknown concept_id: {session.concept_id}")

    passages = rag.retrieve(
        f"{row.title} {row.summary or ''}",
        subject=row.subject,
        chapter=row.chapter,
        k=6,
    )
    prior_qs = "\n".join(f"- {q.question.get('question', '')}" for q in session.questions)

    system = persona.compose_system_prompt(
        rag=persona.RAGContext(
            subject=row.subject,
            chapter=row.chapter,
            chapter_title=row.chapter_title,
            passages=[{"page": p.page, "text": p.text} for p in passages],
        ),
        task_hint=_load_prompt(),
    )
    user = (
        f"Concept: {row.title}\n"
        f"Summary: {row.summary or '(n/a)'}\n"
        f"Difficulty: {session.difficulty}\n\n"
        f"Already asked (do not repeat):\n{prior_qs or '(none yet)'}\n\n"
        "Write one question now. JSON only."
    )

    raw = ask_json(system, user, temperature=0.6, max_tokens=500, retries=1)
    if not isinstance(raw, dict) or "question" not in raw:
        raise ValueError("LLM returned malformed question JSON")
    return raw


def _next_difficulty(current: str, correct: bool) -> str:
    idx = _DIFFICULTIES.index(current) if current in _DIFFICULTIES else 1
    if correct:
        idx = min(len(_DIFFICULTIES) - 1, idx + 1)
    else:
        idx = max(0, idx - 1)
    return _DIFFICULTIES[idx]


async def start_session(
    concept_id: str, student_id: int = student.DEFAULT_STUDENT_ID
) -> tuple[str, dict[str, Any]]:
    row = await student.get_concept(concept_id)
    if not row:
        raise ValueError(f"unknown concept_id: {concept_id}")

    session = Session(
        id=uuid.uuid4().hex,
        student_id=student_id,
        concept_id=concept_id,
        subject=row.subject,
        chapter=row.chapter,
        chapter_title=row.chapter_title,
        concept_title=row.title,
    )
    q = await _generate_question(session)
    session.questions.append(_Q(question=q))
    async with _lock:
        _sessions[session.id] = session
    return session.id, _present(q)


async def submit_answer(
    session_id: str, answer: str
) -> dict[str, Any]:
    async with _lock:
        session = _sessions.get(session_id)
    if session is None:
        raise ValueError("unknown session")
    if session.finished:
        raise ValueError("session already finished")
    if not session.questions or session.questions[-1].answered:
        raise ValueError("no open question")

    current = session.questions[-1]
    q = current.question
    expected = str(q.get("answer", "")).strip().lower()
    given = (answer or "").strip().lower()
    correct = bool(given) and given == expected
    current.answered = True
    current.correct = correct
    current.chosen = answer

    session.difficulty = _next_difficulty(session.difficulty, correct)

    result = {
        "correct": correct,
        "expected": q.get("answer"),
        "feedback": q.get("feedback_correct" if correct else "feedback_wrong")
        or ("Nice work." if correct else "Not quite — keep going."),
    }

    if len(session.questions) >= _MAX_QUESTIONS:
        return {**result, "finished": True, "result": await _finalise(session)}

    next_q = await _generate_question(session)
    session.questions.append(_Q(question=next_q))
    return {
        **result,
        "finished": False,
        "next_question": _present(next_q),
        "asked": len(session.questions),
        "total": _MAX_QUESTIONS,
    }


async def _finalise(session: Session) -> dict[str, Any]:
    score = session.score()
    crossed = await progression.mark_mastery(
        session.student_id, session.concept_id, score
    )
    session.finished = True
    return {
        "score": round(score, 3),
        "mastered": crossed,
        "threshold": _PASS_THRESHOLD,
        "concept_id": session.concept_id,
        "questions": [
            {
                "question": q.question.get("question"),
                "your_answer": q.chosen,
                "correct_answer": q.question.get("answer"),
                "correct": q.correct,
            }
            for q in session.questions
        ],
    }


def _present(q: dict[str, Any]) -> dict[str, Any]:
    """Strip the answer + feedback before sending to the client."""
    public = {
        "kind": q.get("kind", "short"),
        "question": q.get("question", ""),
        "difficulty": q.get("difficulty"),
    }
    if q.get("options"):
        public["options"] = q["options"]
    return public
