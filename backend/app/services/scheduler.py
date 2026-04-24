"""Daily-plan scheduler.

For a student, compute:
  - `new`: the next concept to learn (first unmastered concept whose
    prerequisites are all mastered, following the curriculum order).
  - `reviews`: up to 3 mastered concepts due for spaced repetition today.
  - `weak_spot`: the lowest-score-but-attempted concept (optional).

In Wave 2 the "due today" logic is crude (age-based). Wave 3C replaces it with
true SM-2. Enough to light up the home screen now.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from backend.app.db import connection
from backend.app.services import log as log_service
from backend.app.services.student import DEFAULT_STUDENT_ID

MASTERY_THRESHOLD = 0.8  # score ≥ 0.8 counts as mastered
REVIEW_MIN_DAYS = 2  # don't review something you saw yesterday


@dataclass(slots=True)
class PlanConcept:
    concept_id: str
    subject: str
    subject_title: str
    chapter: int
    chapter_title: str | None
    title: str
    summary: str | None
    reason: str  # 'new' | 'review' | 'weak-spot'


@dataclass(slots=True)
class DailyPlan:
    student_id: int
    today_iso: str
    new: PlanConcept | None
    reviews: list[PlanConcept]
    weak_spot: PlanConcept | None


_SUBJECT_TITLES = {
    "math": "Math",
    "science": "Science",
    "sst": "Social Studies",
    "english": "English",
    "hindi": "Hindi",
    "cs": "Computer Science",
}


async def _all_concepts_with_mastery(student_id: int) -> list[dict]:
    async with connection() as db:
        async with db.execute(
            """
            SELECT c.id, c.subject, c.chapter, c.chapter_title, c.title, c.summary,
                   c.prerequisites, c.order_index,
                   COALESCE(m.score, 0.0)      AS score,
                   COALESCE(m.attempts, 0)     AS attempts,
                   m.updated_at                AS last_seen
            FROM concepts c
            LEFT JOIN mastery m
              ON m.concept_id = c.id AND m.student_id = ?
            ORDER BY c.subject, c.chapter, c.order_index
            """,
            (student_id,),
        ) as cur:
            rows = await cur.fetchall()
    return [dict(r) for r in rows]


def _row_to_plan_concept(row: dict, reason: str) -> PlanConcept:
    return PlanConcept(
        concept_id=row["id"],
        subject=row["subject"],
        subject_title=_SUBJECT_TITLES.get(row["subject"], row["subject"].title()),
        chapter=row["chapter"],
        chapter_title=row["chapter_title"],
        title=row["title"],
        summary=row["summary"],
        reason=reason,
    )


def _pick_new(
    rows: list[dict], *, boosted_ids: set[str] | None = None
) -> dict | None:
    """Pick the next concept to learn.

    Priority:
      1. Concepts Joshua has seen in school recently (boosted_ids) that are
         unlocked and not yet mastered — ordered by the usual curriculum sort.
      2. Otherwise, first curriculum concept with prereqs met.
    """
    mastery_map = {r["id"]: r["score"] for r in rows}

    def _unlocked_and_unmastered(r: dict) -> bool:
        if r["score"] >= MASTERY_THRESHOLD:
            return False
        try:
            prereqs = json.loads(r["prerequisites"] or "[]")
        except json.JSONDecodeError:
            prereqs = []
        return all(mastery_map.get(p, 0) >= MASTERY_THRESHOLD for p in prereqs)

    if boosted_ids:
        for r in rows:
            if r["id"] in boosted_ids and _unlocked_and_unmastered(r):
                return r
    for r in rows:
        if _unlocked_and_unmastered(r):
            return r
    return None


def _pick_reviews(rows: list[dict], *, limit: int = 3) -> list[dict]:
    today = datetime.now(UTC)
    out: list[dict] = []
    for r in rows:
        if r["score"] < MASTERY_THRESHOLD or not r["last_seen"]:
            continue
        try:
            seen_at = datetime.strptime(r["last_seen"], "%Y-%m-%dT%H:%M:%SZ").replace(
                tzinfo=UTC
            )
        except ValueError:
            continue
        if today - seen_at < timedelta(days=REVIEW_MIN_DAYS):
            continue
        out.append(r)
        if len(out) >= limit:
            break
    return out


def _pick_weak_spot(rows: list[dict]) -> dict | None:
    candidates = [r for r in rows if r["attempts"] > 0 and r["score"] < 0.6]
    if not candidates:
        return None
    return min(candidates, key=lambda r: r["score"])


async def build_plan(student_id: int = DEFAULT_STUDENT_ID) -> DailyPlan:
    rows = await _all_concepts_with_mastery(student_id)
    covered = await log_service.recent_covered_concept_ids(student_id)
    new_row = _pick_new(rows, boosted_ids=set(covered))
    review_rows = _pick_reviews(rows)
    weak_row = _pick_weak_spot(rows)

    def _pc(row, reason):
        pc = _row_to_plan_concept(row, reason)
        if row["id"] in set(covered):
            pc.reason = f"{reason}+school"
        return pc

    return DailyPlan(
        student_id=student_id,
        today_iso=date.today().isoformat(),
        new=_pc(new_row, "new") if new_row else None,
        reviews=[_pc(r, "review") for r in review_rows],
        weak_spot=_pc(weak_row, "weak-spot") if weak_row else None,
    )
