"""Progression logic: prerequisite graph evaluation + unlock rules."""

from __future__ import annotations

from dataclasses import dataclass

from backend.app.models.student import ConceptRow
from backend.app.services import sr, student

MASTERY_PASS = 0.8


@dataclass(slots=True)
class ConceptStatus:
    concept_id: str
    title: str
    subject: str
    chapter: int
    order_index: int
    score: float
    attempts: int
    mastered: bool
    unlocked: bool               # prereqs met
    prereqs_missing: list[str]   # prereq ids not yet mastered


async def _fetch_rows(subject: str | None, chapter: int | None) -> list[ConceptRow]:
    return await student.list_concepts(subject=subject, chapter=chapter)


async def evaluate(
    student_id: int = student.DEFAULT_STUDENT_ID,
    *,
    subject: str | None = None,
    chapter: int | None = None,
) -> list[ConceptStatus]:
    rows = await _fetch_rows(subject, chapter)
    if not rows:
        return []

    score_by_id: dict[str, float] = {}
    attempts_by_id: dict[str, int] = {}
    for row in rows:
        m = await student.get_mastery(student_id, row.id)
        score_by_id[row.id] = m.score if m else 0.0
        attempts_by_id[row.id] = m.attempts if m else 0

    out: list[ConceptStatus] = []
    for row in rows:
        missing = [
            p for p in row.prerequisites if score_by_id.get(p, 0.0) < MASTERY_PASS
        ]
        out.append(
            ConceptStatus(
                concept_id=row.id,
                title=row.title,
                subject=row.subject,
                chapter=row.chapter,
                order_index=row.order_index,
                score=score_by_id[row.id],
                attempts=attempts_by_id[row.id],
                mastered=score_by_id[row.id] >= MASTERY_PASS,
                unlocked=not missing,
                prereqs_missing=missing,
            )
        )
    return out


async def next_concept(
    student_id: int = student.DEFAULT_STUDENT_ID,
    *,
    subject: str | None = None,
) -> ConceptStatus | None:
    """First concept that's unlocked but not yet mastered."""
    statuses = await evaluate(student_id, subject=subject)
    for s in statuses:
        if s.unlocked and not s.mastered:
            return s
    return None


async def mark_mastery(
    student_id: int,
    concept_id: str,
    score: float,
) -> bool:
    """Write score + SM-2 state into mastery; set unlocked when score ≥ threshold."""
    crossed = score >= MASTERY_PASS
    prev = await student.get_mastery(student_id, concept_id)
    sr_state = sr.update(
        score=score,
        prev_ease=prev.ease if prev else sr.DEFAULT_EASE,
        prev_interval=prev.interval_days if prev else 0,
    )
    await student.set_mastery(
        student_id,
        concept_id,
        score=score,
        unlocked=crossed,
        ease=sr_state.ease,
        interval_days=sr_state.interval_days,
        due_at=sr_state.due_at,
    )
    return crossed
