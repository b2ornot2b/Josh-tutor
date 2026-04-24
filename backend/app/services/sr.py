"""SM-2 spaced repetition.

Classic SuperMemo-2 algorithm adapted for our mastery model. Per-concept state
lives in the `mastery` table: ease (difficulty factor), interval_days (days
until next review), due_at (ISO timestamp when the review is due).

Quality grades (0-5 in the original SM-2) are mapped from our check results:
  - mastery-check pass (score >= 0.8):  q = 5
  - mastery-check marginal (0.6-0.8):    q = 3
  - mastery-check fail   (< 0.6):        q = 1 (reset)

Reference: Wozniak 1990, https://super-memory.com/english/ol/sm2.htm
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

MIN_EASE = 1.3
DEFAULT_EASE = 2.5
PASS_THRESHOLD = 0.8
MARGINAL_THRESHOLD = 0.6


@dataclass(slots=True)
class SRState:
    ease: float
    interval_days: int
    due_at: str | None  # ISO-8601 Z


def quality_from_score(score: float) -> int:
    """Map a 0..1 mastery-check score to an SM-2 quality grade (0..5)."""
    if score >= PASS_THRESHOLD:
        return 5
    if score >= MARGINAL_THRESHOLD:
        return 3
    if score >= 0.4:
        return 2
    return 1


def update(
    *,
    score: float,
    prev_ease: float = DEFAULT_EASE,
    prev_interval: int = 0,
    now: datetime | None = None,
) -> SRState:
    """Return the new SR state after a mastery-check at score."""
    q = quality_from_score(score)
    now = now or datetime.now(UTC)

    # Ease update (Wozniak 1990 §4.5)
    new_ease = prev_ease + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))
    new_ease = max(MIN_EASE, new_ease)

    # Interval progression
    if q < 3:
        new_interval = 0  # schedule immediately; lapse
    elif prev_interval == 0:
        new_interval = 1
    elif prev_interval == 1:
        new_interval = 6
    else:
        new_interval = max(1, round(prev_interval * new_ease))

    due = now + timedelta(days=new_interval)
    return SRState(
        ease=round(new_ease, 3),
        interval_days=new_interval,
        due_at=due.strftime("%Y-%m-%dT%H:%M:%SZ"),
    )


def is_due(due_at: str | None, *, now: datetime | None = None) -> bool:
    if not due_at:
        return False
    try:
        t = datetime.strptime(due_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    except ValueError:
        return False
    return (now or datetime.now(UTC)) >= t
