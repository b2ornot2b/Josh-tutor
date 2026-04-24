"""Answer grading.

Two paths:
- Exact-match (fast, deterministic): MCQ and true/false — the answer must
  match one of the preset options.
- Semantic (LLM): short-answer — the student's phrasing can differ from
  the reference; we ask Gemma to judge intent, not wording. Falls back to
  a generous substring match if the LLM call fails.
"""

from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path

from backend.app.services import persona
from backend.app.utils.json_llm import LLMJSONError, ask_json

log = logging.getLogger("grader")

_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "grader.md"

_WORD_RE = re.compile(r"\b\w+\b")
_STOP = {
    "a", "an", "the", "and", "or", "but", "is", "are", "was", "were", "be",
    "to", "of", "in", "on", "at", "for", "with", "as", "by", "it", "that",
    "this", "these", "those", "so", "if", "than", "then", "just", "very",
    "you", "your", "my", "me", "i", "we", "us", "they", "them", "their",
    "he", "she", "his", "her", "its",
}


def _load_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8").strip()


def _tokens(text: str) -> set[str]:
    return {m.group(0).lower() for m in _WORD_RE.finditer(text or "") } - _STOP


def grade_exact(expected: str, given: str) -> bool:
    """Case-insensitive exact match for MCQ / truefalse."""
    return (given or "").strip().lower() == (expected or "").strip().lower()


def _fallback_short(expected: str, given: str) -> tuple[bool, str]:
    """Lenient string-level fallback when the LLM isn't reachable.

    Accepts the answer if either (a) there's a direct substring match in
    either direction after normalisation, or (b) ≥60% of meaningful tokens
    from the reference appear in the student's answer (or vice-versa).
    """
    exp = (expected or "").strip().lower()
    giv = (given or "").strip().lower()
    if not giv:
        return False, "No answer entered — give it another try."
    if not exp:
        # No reference to compare against; err on the side of accepting.
        return True, "Thanks — Rishi will review this one."

    if exp in giv or giv in exp:
        return True, "Right — same idea, different words."

    exp_tokens = _tokens(exp)
    giv_tokens = _tokens(giv)
    if not exp_tokens:
        return False, f"Expected something like: {expected}"
    overlap = len(exp_tokens & giv_tokens) / len(exp_tokens)
    if overlap >= 0.6:
        return True, "Close enough — you've got the main idea."
    return False, f"Expected something like: {expected}"


async def grade_short(
    question: str, expected: str, given: str
) -> tuple[bool, str]:
    """Semantic grader via Gemma. Returns (correct, feedback)."""
    given = (given or "").strip()
    if not given:
        return False, "No answer entered — give it another try."
    # Quick accept for exact-match or near-exact to avoid an LLM roundtrip.
    if grade_exact(expected, given):
        return True, "Exactly right."

    system = persona.compose_system_prompt(task_hint=_load_prompt())
    user = (
        f"Question:\n{question}\n\n"
        f"Reference answer (key idea):\n{expected}\n\n"
        f"Student's answer:\n{given}\n\n"
        "Grade the student now. JSON only."
    )
    try:
        data = await asyncio.to_thread(
            ask_json, system, user, temperature=0.1, max_tokens=200, retries=1
        )
    except (LLMJSONError, Exception) as e:  # noqa: BLE001
        log.warning("grader LLM failed, using fallback: %s", e)
        return _fallback_short(expected, given)

    if not isinstance(data, dict):
        return _fallback_short(expected, given)
    correct = bool(data.get("correct"))
    feedback = (data.get("feedback") or "").strip()
    if not feedback:
        feedback = "Nice work." if correct else f"Expected something like: {expected}"
    return correct, feedback
