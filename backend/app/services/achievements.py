"""Achievements — small milestone computations after a mastery pass.

Not persisted (yet). Returned inline with the mastery submit response so the
frontend can show a celebration. Ideas intentionally modest: we reward real
effort (streaks, breadth, depth) without gamifying into obligation.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from backend.app.db import connection
from backend.app.services import student as student_svc

# Streak milestones worth celebrating.
_STREAK_MILESTONES = {3, 7, 14, 30, 50, 100}
# Total-mastered-concept milestones.
_TOTAL_MILESTONES = {1, 5, 10, 25, 50, 100}


@dataclass(slots=True)
class Achievement:
    kind: str           # 'mastered' | 'streak' | 'first_in_chapter' |
                         # 'chapter_complete' | 'total_milestone'
    title: str          # short banner
    message: str        # one-sentence Rishi-voiced flavour
    emoji: str = "✨"
    value: int | None = None


@dataclass(slots=True)
class AchievementBag:
    primary: Achievement | None = None
    extras: list[Achievement] = field(default_factory=list)

    def as_list(self) -> list[Achievement]:
        return ([self.primary] if self.primary else []) + list(self.extras)


async def compute(
    student_id: int, concept_id: str, *, mastered: bool
) -> AchievementBag:
    """Run after a mastery check completes. Returns a bag of achievements."""
    bag = AchievementBag()
    if not mastered:
        return bag

    # Primary celebration — you mastered this concept.
    concept = await student_svc.get_concept(concept_id)
    concept_title = concept.title if concept else concept_id.split(".")[-1]
    bag.primary = Achievement(
        kind="mastered",
        title="Mastered!",
        message=f"{concept_title} is now green on your progress map.",
        emoji="🌱",
    )

    # Streak milestone (idempotent — mark_active_today was already called on
    # first interaction of the day, so this just reads the current streak).
    streak = await student_svc.get_streak(student_id)
    if streak.current_days in _STREAK_MILESTONES:
        bag.extras.append(
            Achievement(
                kind="streak",
                title=f"{streak.current_days}-day streak",
                message=_streak_flavour(streak.current_days),
                emoji="🔥",
                value=streak.current_days,
            )
        )

    async with connection() as db:
        # First-in-chapter — this concept's chapter had zero mastered before
        # this attempt. We know the row was just written with score >= pass,
        # so "exactly one mastered in this chapter" means this is the first.
        if concept is not None:
            async with db.execute(
                """
                SELECT COUNT(*) AS n
                FROM mastery m
                JOIN concepts c ON c.id = m.concept_id
                WHERE m.student_id = ? AND c.subject = ? AND c.chapter = ?
                      AND m.score >= 0.8
                """,
                (student_id, concept.subject, concept.chapter),
            ) as cur:
                row = await cur.fetchone()
            if row and row["n"] == 1:
                bag.extras.append(
                    Achievement(
                        kind="first_in_chapter",
                        title=f"First in {concept.subject.title()} Ch {concept.chapter}",
                        message=(
                            f"You've broken into "
                            f"{concept.chapter_title or f'Chapter {concept.chapter}'}"
                        ),
                        emoji="🚪",
                    )
                )

            # Chapter complete — all concepts in this chapter now mastered.
            async with db.execute(
                """
                SELECT
                  (SELECT COUNT(*) FROM concepts
                    WHERE subject = ? AND chapter = ?) AS total,
                  (SELECT COUNT(*) FROM mastery m
                    JOIN concepts c ON c.id = m.concept_id
                   WHERE m.student_id = ? AND c.subject = ? AND c.chapter = ?
                         AND m.score >= 0.8) AS done
                """,
                (
                    concept.subject, concept.chapter,
                    student_id, concept.subject, concept.chapter,
                ),
            ) as cur:
                row = await cur.fetchone()
            if row and row["total"] > 1 and row["done"] == row["total"]:
                bag.extras.append(
                    Achievement(
                        kind="chapter_complete",
                        title="Chapter cleared",
                        message=(
                            f"All {row['total']} concepts in "
                            f"{concept.chapter_title or f'Ch {concept.chapter}'} "
                            "are green."
                        ),
                        emoji="🏁",
                    )
                )

        # Total-mastered milestone.
        async with db.execute(
            "SELECT COUNT(*) AS n FROM mastery WHERE student_id = ? AND score >= 0.8",
            (student_id,),
        ) as cur:
            row = await cur.fetchone()
        total = int(row["n"]) if row else 0
        if total in _TOTAL_MILESTONES:
            bag.extras.append(
                Achievement(
                    kind="total_milestone",
                    title=f"{total} concept{'s' if total != 1 else ''} mastered",
                    message=_total_flavour(total),
                    emoji="🌳",
                    value=total,
                )
            )

    return bag


def _streak_flavour(days: int) -> str:
    if days == 3:
        return "Three days in. That's a habit forming."
    if days == 7:
        return "A full week. Rishi is proud of you."
    if days == 14:
        return "Two weeks straight. This is the good kind of stubborn."
    if days == 30:
        return "Thirty days. Something real is happening."
    if days == 50:
        return "Fifty. Rare air."
    if days == 100:
        return "A hundred. You have a practice now."
    return f"{days} days and counting."


def _total_flavour(n: int) -> str:
    if n == 1:
        return "First one. Many more to come."
    if n == 5:
        return "Five concepts down. You're building a library in your head."
    if n == 10:
        return "Double-digits. Nice."
    if n == 25:
        return "Twenty-five. That's a real chunk of a subject."
    if n == 50:
        return "Fifty. Halfway to a full subject."
    if n == 100:
        return "A hundred. Rishi had to take a moment."
    return f"{n} concepts mastered."
