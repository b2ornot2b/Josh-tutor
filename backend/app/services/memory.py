"""Cross-session memory — a compact "student brain" blob.

Every LLM call that composes a system prompt can include this. It carries the
context Rishi needs to feel like a companion rather than a fresh textbook:
what Joshua mastered recently, what he's stuck on, what he's curious about,
what his teacher just covered, and where his streak is.

The blob is rebuilt per request (cheap — a few indexed SQLite queries) so it
always reflects the latest state.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from backend.app.db import connection
from backend.app.services import student as student_svc

WINDOW_DAYS = 14
MASTERED_CAP = 5
STRUGGLE_CAP = 4
CURIOSITY_CAP = 4
SCHOOL_CAP = 4


@dataclass(slots=True)
class MemoryFact:
    kind: str        # 'mastered' | 'struggle' | 'curiosity' | 'school'
    text: str
    concept_id: str | None = None
    when: str | None = None   # ISO-ish, 'today' | '2 days ago' | '2026-04-20'


@dataclass(slots=True)
class StudentMemory:
    student_name: str = "Joshua"
    streak_days: int = 0
    recent_mastered: list[MemoryFact] = field(default_factory=list)
    recent_struggles: list[MemoryFact] = field(default_factory=list)
    recent_curiosities: list[MemoryFact] = field(default_factory=list)
    school_recent: list[MemoryFact] = field(default_factory=list)

    def is_empty(self) -> bool:
        return not (
            self.recent_mastered
            or self.recent_struggles
            or self.recent_curiosities
            or self.school_recent
        )


def _relative_day(iso_ts: str | None) -> str | None:
    if not iso_ts:
        return None
    try:
        # Accept both date-only ("YYYY-MM-DD") and timestamp
        if len(iso_ts) == 10:
            d = datetime.strptime(iso_ts, "%Y-%m-%d").date()
        else:
            d = datetime.strptime(iso_ts, "%Y-%m-%dT%H:%M:%SZ").date()
    except ValueError:
        return None
    delta = (datetime.now(UTC).date() - d).days
    if delta == 0:
        return "today"
    if delta == 1:
        return "yesterday"
    if delta < 7:
        return f"{delta} days ago"
    return iso_ts[:10]


async def build_memory(
    student_id: int = student_svc.DEFAULT_STUDENT_ID,
    *,
    window_days: int = WINDOW_DAYS,
) -> StudentMemory:
    cutoff_date = (datetime.now(UTC).date() - timedelta(days=window_days)).isoformat()
    cutoff_ts = cutoff_date + "T00:00:00Z"

    mem = StudentMemory()
    s = await student_svc.get_student(student_id)
    if s:
        mem.student_name = s.name

    streak = await student_svc.get_streak(student_id)
    mem.streak_days = streak.current_days

    async with connection() as db:
        # Recent mastered — score >= 0.8, updated in the window
        async with db.execute(
            """
            SELECT c.id, c.title, c.subject, c.chapter, m.updated_at
            FROM mastery m
            JOIN concepts c ON c.id = m.concept_id
            WHERE m.student_id = ? AND m.score >= 0.8 AND m.updated_at >= ?
            ORDER BY m.updated_at DESC LIMIT ?
            """,
            (student_id, cutoff_ts, MASTERED_CAP),
        ) as cur:
            for row in await cur.fetchall():
                mem.recent_mastered.append(
                    MemoryFact(
                        kind="mastered",
                        text=f"{row['title']} ({row['subject']} ch {row['chapter']})",
                        concept_id=row["id"],
                        when=_relative_day(row["updated_at"]),
                    )
                )

        # Recent struggles — score < 0.6 but attempted
        async with db.execute(
            """
            SELECT c.id, c.title, c.subject, c.chapter, m.score, m.updated_at
            FROM mastery m
            JOIN concepts c ON c.id = m.concept_id
            WHERE m.student_id = ? AND m.attempts > 0 AND m.score < 0.6
                  AND m.updated_at >= ?
            ORDER BY m.score ASC, m.updated_at DESC LIMIT ?
            """,
            (student_id, cutoff_ts, STRUGGLE_CAP),
        ) as cur:
            for row in await cur.fetchall():
                mem.recent_struggles.append(
                    MemoryFact(
                        kind="struggle",
                        text=f"{row['title']} — {int(row['score']*100)}% so far",
                        concept_id=row["id"],
                        when=_relative_day(row["updated_at"]),
                    )
                )

        # Recent curiosity thread
        async with db.execute(
            """
            SELECT question, answer, related_concept_id, created_at
            FROM curiosity
            WHERE student_id = ? AND created_at >= ?
            ORDER BY created_at DESC LIMIT ?
            """,
            (student_id, cutoff_ts, CURIOSITY_CAP),
        ) as cur:
            for row in await cur.fetchall():
                mem.recent_curiosities.append(
                    MemoryFact(
                        kind="curiosity",
                        text=row["question"][:160],
                        concept_id=row["related_concept_id"],
                        when=_relative_day(row["created_at"]),
                    )
                )

        # School — what the teacher covered recently
        async with db.execute(
            """
            SELECT subject, topic, notes, concept_ids, log_date
            FROM school_logs
            WHERE student_id = ? AND log_date >= ?
            ORDER BY log_date DESC, id DESC LIMIT ?
            """,
            (student_id, cutoff_date, SCHOOL_CAP),
        ) as cur:
            for row in await cur.fetchall():
                # Prefer a linked concept; otherwise a short descriptor
                concept_id = None
                try:
                    ids = json.loads(row["concept_ids"] or "[]")
                    if ids:
                        concept_id = ids[0]
                except json.JSONDecodeError:
                    pass
                descriptor = row["topic"] or (row["notes"] or "")[:140]
                subj = f" ({row['subject']})" if row["subject"] else ""
                mem.school_recent.append(
                    MemoryFact(
                        kind="school",
                        text=f"Teacher covered: {descriptor}{subj}",
                        concept_id=concept_id,
                        when=_relative_day(row["log_date"]),
                    )
                )

    return mem


def to_prompt_block(mem: StudentMemory) -> str:
    """Render the memory into a terse bulleted block the LLM can use."""
    if mem.is_empty() and mem.streak_days <= 0:
        return ""
    lines: list[str] = []
    if mem.streak_days > 0:
        lines.append(f"- Streak: {mem.streak_days} day(s)")
    if mem.recent_mastered:
        lines.append("- Recently mastered:")
        for f in mem.recent_mastered:
            when = f" ({f.when})" if f.when else ""
            lines.append(f"  · {f.text}{when}")
    if mem.recent_struggles:
        lines.append("- Shaky on:")
        for f in mem.recent_struggles:
            when = f" ({f.when})" if f.when else ""
            lines.append(f"  · {f.text}{when}")
    if mem.recent_curiosities:
        lines.append("- Curious about recently:")
        for f in mem.recent_curiosities:
            when = f" ({f.when})" if f.when else ""
            lines.append(f'  · "{f.text}"{when}')
    if mem.school_recent:
        lines.append("- School class covered:")
        for f in mem.school_recent:
            when = f" ({f.when})" if f.when else ""
            lines.append(f"  · {f.text}{when}")
    lines.append("")
    lines.append(
        "Use this context *lightly*. Weave it in when it genuinely helps "
        "(a callback, a connection, an encouragement). Don't list it back."
    )
    return "\n".join(lines)
