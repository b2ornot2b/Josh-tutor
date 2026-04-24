"""Mastery-check sessions — batch generate + bulk grade.

Flow:
  1. POST /start generates ALL N questions in one LLM call (~10-15 s once)
     and returns them to the client with answers stripped.
  2. Client cycles through the N questions with zero server roundtrips.
  3. POST /submit sends all N answers at once. Backend grades them in
     parallel (exact match for mcq/truefalse, semantic LLM grade for short),
     updates mastery + SM-2, and returns the final breakdown.

Session state stays in-memory (single household). Questions are kept
server-side so that grading can't be bypassed by editing the client.
"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from backend.app.services import grader, persona, progression, rag, student
from backend.app.utils.json_llm import ask_json

_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "mastery.md"
_MAX_QUESTIONS = 6
_PASS_THRESHOLD = 0.67  # 4/6 correct → mastered
_DIFFICULTY_SCHEDULE = ["easy", "medium", "medium", "medium", "hard", "hard"]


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


_SINGLE_Q_PROMPT = """\
Write ONE check question for this concept. Follow this JSON shape exactly:

{
  "kind": "mcq" | "truefalse" | "short",
  "question": "...",
  "options": ["A","B","C","D"],
  "answer": "exact match of the correct option for mcq/truefalse, or a brief reference phrase for short",
  "difficulty": "easy" | "medium" | "hard",
  "feedback_correct": "1 short sentence",
  "feedback_wrong": "1 short sentence hint (no spoiler)"
}

Rules:
- mcq: 3-4 plausible options; answer matches one verbatim.
- truefalse: options = ["True","False"]; answer is one of them.
- short: omit options; answer is 1-6 words capturing the key idea.
- Ground strictly in the provided passages. Do not invent.
- Return only the JSON object.
"""


# Seeds to diversify parallel generations so we don't get 6 near-duplicates.
_ANGLES = [
    "Test the core definition.",
    "Give a real-world example they should recognise.",
    "Present a counterexample / edge case.",
    "Compare or contrast with a related idea from this chapter.",
    "Ask about why this matters, or a practical use.",
    "Pose a tricky 'what if' scenario.",
]


async def _generate_one(
    system: str,
    row,
    difficulty: str,
    angle: str,
    kind_hint: str,
    prior_titles: list[str],
) -> dict[str, Any] | None:
    prior = "\n".join(f"- {t}" for t in prior_titles) or "(none yet)"
    user = (
        f"Concept: {row.title}\n"
        f"Summary: {row.summary or '(n/a)'}\n"
        f"Chapter: {row.chapter}"
        + (f" — {row.chapter_title}" if row.chapter_title else "")
        + f"\n\nDifficulty: {difficulty}\n"
        + f"Angle: {angle}\n"
        + f"Preferred kind: {kind_hint}\n"
        + f"\nQuestions already written (do not repeat):\n{prior}\n"
        "\nWrite one question now. JSON only."
    )
    try:
        raw = await asyncio.to_thread(
            ask_json, system, user, temperature=0.7, max_tokens=500, retries=1
        )
    except Exception:  # noqa: BLE001 — drop; caller will backfill if needed
        return None
    if not isinstance(raw, dict) or not raw.get("question"):
        return None
    kind = raw.get("kind", "short")
    if kind not in {"mcq", "truefalse", "short"}:
        kind = "short"
    out = {
        "kind": kind,
        "question": str(raw["question"]).strip(),
        "answer": str(raw.get("answer") or "").strip(),
        "difficulty": raw.get("difficulty") or difficulty,
        "feedback_correct": raw.get("feedback_correct"),
        "feedback_wrong": raw.get("feedback_wrong"),
    }
    if kind in {"mcq", "truefalse"} and isinstance(raw.get("options"), list):
        out["options"] = [str(o) for o in raw["options"]]
    if not out["question"] or not out["answer"]:
        return None
    return out


async def _generate_batch(
    concept_id: str, *, n: int = _MAX_QUESTIONS
) -> list[dict[str, Any]]:
    row = await student.get_concept(concept_id)
    if not row:
        raise ValueError(f"unknown concept_id: {concept_id}")

    passages = rag.retrieve(
        f"{row.title} {row.summary or ''}",
        subject=row.subject,
        chapter=row.chapter,
        k=8,
    )
    system = persona.compose_system_prompt(
        rag=persona.RAGContext(
            subject=row.subject,
            chapter=row.chapter,
            chapter_title=row.chapter_title,
            passages=[{"page": p.page, "text": p.text} for p in passages],
        ),
        task_hint=_SINGLE_Q_PROMPT,
    )

    schedule = (_DIFFICULTY_SCHEDULE + ["medium"] * n)[:n]
    # Kind targets: aim for roughly 3 mcq, 1 truefalse, 2 short in a set of 6.
    kind_targets = ["mcq", "mcq", "mcq", "truefalse", "short", "short"]
    kind_targets = (kind_targets + ["mcq"] * n)[:n]

    tasks = [
        _generate_one(
            system,
            row,
            difficulty=schedule[i],
            angle=_ANGLES[i % len(_ANGLES)],
            kind_hint=kind_targets[i],
            prior_titles=[],  # parallel; we dedupe after
        )
        for i in range(n)
    ]
    raw_results = await asyncio.gather(*tasks)

    # Dedupe by normalised question prefix.
    seen: set[str] = set()
    clean: list[dict[str, Any]] = []
    for q in raw_results:
        if not q:
            continue
        key = " ".join(q["question"].lower().split())[:60]
        if key in seen:
            continue
        seen.add(key)
        clean.append(q)

    # Backfill if some slots failed or duplicated.
    while len(clean) < n:
        prior_titles = [c["question"] for c in clean]
        backfill = await _generate_one(
            system,
            row,
            difficulty=schedule[len(clean)],
            angle=_ANGLES[(len(clean) + 2) % len(_ANGLES)],
            kind_hint=kind_targets[len(clean)],
            prior_titles=prior_titles,
        )
        if not backfill:
            break
        key = " ".join(backfill["question"].lower().split())[:60]
        if key in seen:
            break  # avoid infinite loop
        seen.add(key)
        clean.append(backfill)

    if not clean:
        raise ValueError("LLM returned no usable questions")
    return clean[:n]


async def start_session(
    concept_id: str, student_id: int = student.DEFAULT_STUDENT_ID
) -> tuple[str, list[dict[str, Any]]]:
    row = await student.get_concept(concept_id)
    if not row:
        raise ValueError(f"unknown concept_id: {concept_id}")

    questions = await _generate_batch(concept_id, n=_MAX_QUESTIONS)
    session = Session(
        id=uuid.uuid4().hex,
        student_id=student_id,
        concept_id=concept_id,
        subject=row.subject,
        chapter=row.chapter,
        chapter_title=row.chapter_title,
        concept_title=row.title,
        questions=[_Q(question=q) for q in questions],
    )
    async with _lock:
        _sessions[session.id] = session
    return session.id, [_present(q) for q in questions]


async def _grade_one(q: dict[str, Any], answer: str) -> tuple[bool, str]:
    expected = str(q.get("answer", ""))
    kind = q.get("kind", "short")
    if kind == "short":
        return await grader.grade_short(q.get("question", ""), expected, answer or "")
    correct = grader.grade_exact(expected, answer or "")
    fb = q.get("feedback_correct" if correct else "feedback_wrong") or (
        "Nice work." if correct else f"Expected: {expected}"
    )
    return correct, fb


async def submit_bulk(
    session_id: str, answers: list[str]
) -> dict[str, Any]:
    async with _lock:
        session = _sessions.get(session_id)
    if session is None:
        raise ValueError("unknown session")
    if session.finished:
        raise ValueError("session already finished")

    n = len(session.questions)
    if len(answers) != n:
        raise ValueError(f"expected {n} answers, got {len(answers)}")

    # Grade all in parallel; semantic grader is the slow one.
    graded = await asyncio.gather(
        *(_grade_one(session.questions[i].question, answers[i]) for i in range(n))
    )
    for i, (correct, fb) in enumerate(graded):
        q = session.questions[i]
        q.answered = True
        q.correct = correct
        q.chosen = answers[i]
        q.question["_feedback_graded"] = fb  # piggyback for the response

    return await _finalise(session)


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
        "concept_title": session.concept_title,
        "questions": [
            {
                "question": q.question.get("question"),
                "kind": q.question.get("kind"),
                "options": q.question.get("options"),
                "your_answer": q.chosen,
                "correct_answer": q.question.get("answer"),
                "correct": q.correct,
                "feedback": q.question.get("_feedback_graded"),
                "difficulty": q.question.get("difficulty"),
            }
            for q in session.questions
        ],
    }


def _present(q: dict[str, Any]) -> dict[str, Any]:
    """Strip answer + feedback before sending to the client."""
    public = {
        "kind": q.get("kind", "short"),
        "question": q.get("question", ""),
        "difficulty": q.get("difficulty"),
    }
    if q.get("options"):
        public["options"] = q["options"]
    return public
