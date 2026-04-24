"""Onboarding diagnostic — 5 mixed-subject warm-up questions.

v1 is intentionally light: one question per available subject (only subjects
with ingested content), delivered as MCQ/true-false items the LLM generates
from a chapter's RAG passages. Client renders them one at a time and POSTs
the answers back for grading + gentle feedback.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from backend.app.services import persona, rag
from backend.app.utils.json_llm import ask_json


_DIAGNOSTIC_PROMPT = """\
Write ONE diagnostic warm-up question for an 8th-grade CBSE student based on
the passages below. Easy-to-medium difficulty. Multiple choice or true/false.
The question must be answerable from the passages. Return JSON only:

{
  "subject": "<subject>",
  "chapter": <int>,
  "kind": "mcq" | "truefalse",
  "question": "...",
  "options": ["A", "B", "C"],
  "answer": "A",
  "feedback_correct": "1 short sentence",
  "feedback_wrong": "1 short sentence hint"
}

Rules:
- Options length: 3–4 for MCQ, exactly 2 for truefalse (["True","False"]).
- `answer` must exactly match one of the options.
- No markdown fences around the JSON.
"""


async def generate_questions(n: int = 5) -> list[dict[str, Any]]:
    """Return up to `n` questions spread across subjects that have content."""
    stats = rag.subject_stats()
    ready = [s for s, count in stats.items() if count > 0]
    if not ready:
        return []

    random.shuffle(ready)
    per_subject = max(1, n // max(len(ready), 1))
    questions: list[dict[str, Any]] = []

    for subject in ready:
        # Pick a random-ish chapter by sampling one passage and reading its meta.
        sample = rag.retrieve("introduction overview chapter", subject=subject, k=5)
        if not sample:
            continue
        chapter = sample[0].chapter
        passages = rag.retrieve(
            "main idea key concept definition", subject=subject, chapter=chapter, k=5
        )
        if not passages:
            continue

        system = persona.compose_system_prompt(
            rag=persona.RAGContext(
                subject=subject,
                chapter=chapter,
                passages=[{"page": p.page, "text": p.text} for p in passages],
            ),
            task_hint=_DIAGNOSTIC_PROMPT,
        )
        user = (
            f"Subject: {subject} · Chapter {chapter}\n"
            "Write one question now. JSON only."
        )
        try:
            q = ask_json(system, user, temperature=0.7, max_tokens=600)
        except Exception:  # noqa: BLE001 — skip a failed subject, don't abort
            continue
        if not isinstance(q, dict) or "question" not in q:
            continue
        q["subject"] = subject
        q["chapter"] = chapter
        questions.append(q)
        if len(questions) >= n:
            break

        if len(questions) >= per_subject * len(ready):
            break

    return questions[:n]


def grade_answer(question: dict[str, Any], answer: str) -> dict[str, Any]:
    correct = (answer or "").strip().lower() == str(question.get("answer", "")).strip().lower()
    return {
        "correct": correct,
        "feedback": question.get("feedback_correct" if correct else "feedback_wrong")
        or ("Nice." if correct else "Almost — check the chapter again."),
        "answer": question.get("answer"),
    }
