"""Student-state DAO.

Thin async wrappers over the SQLite tables in `backend/app/db/schema.sql`.
In v1 there is one student (Joshua, row id=1), but every function accepts a
student_id so the schema scales when a parent/teacher login lands (Wave 6).
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta

import aiosqlite

from backend.app.db import connection
from backend.app.models.student import (
    ConceptMastery,
    ConceptRow,
    Streak,
    Student,
    row_to_concept,
    row_to_student,
)

DEFAULT_STUDENT_ID = 1


# ---------------------------------------------------------------------------
# Students
# ---------------------------------------------------------------------------
async def get_student(student_id: int = DEFAULT_STUDENT_ID) -> Student | None:
    async with connection() as db:
        async with db.execute(
            "SELECT id, name, grade, board, preferences FROM students WHERE id = ?",
            (student_id,),
        ) as cur:
            row = await cur.fetchone()
    return row_to_student(row) if row else None


async def update_preferences(
    student_id: int, prefs: dict, *, merge: bool = True
) -> None:
    async with connection() as db:
        if merge:
            async with db.execute(
                "SELECT preferences FROM students WHERE id = ?", (student_id,)
            ) as cur:
                row = await cur.fetchone()
            existing = json.loads(row["preferences"] or "{}") if row else {}
            existing.update(prefs)
            payload = json.dumps(existing)
        else:
            payload = json.dumps(prefs)
        await db.execute(
            "UPDATE students SET preferences = ? WHERE id = ?",
            (payload, student_id),
        )
        await db.commit()


# ---------------------------------------------------------------------------
# Concepts
# ---------------------------------------------------------------------------
async def upsert_concepts(rows: list[ConceptRow]) -> int:
    """Insert or replace concepts. Returns count inserted."""
    if not rows:
        return 0
    payload = [
        (
            r.id,
            r.subject,
            r.chapter,
            r.chapter_title,
            r.slug,
            r.title,
            r.summary,
            json.dumps(r.prerequisites),
            r.order_index,
        )
        for r in rows
    ]
    async with connection() as db:
        await db.executemany(
            """
            INSERT INTO concepts
                (id, subject, chapter, chapter_title, slug, title, summary, prerequisites, order_index)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                subject = excluded.subject,
                chapter = excluded.chapter,
                chapter_title = excluded.chapter_title,
                slug = excluded.slug,
                title = excluded.title,
                summary = excluded.summary,
                prerequisites = excluded.prerequisites,
                order_index = excluded.order_index
            """,
            payload,
        )
        await db.commit()
    return len(rows)


async def list_concepts(
    *, subject: str | None = None, chapter: int | None = None
) -> list[ConceptRow]:
    sql = "SELECT * FROM concepts"
    conds: list[str] = []
    params: list = []
    if subject is not None:
        conds.append("subject = ?")
        params.append(subject)
    if chapter is not None:
        conds.append("chapter = ?")
        params.append(chapter)
    if conds:
        sql += " WHERE " + " AND ".join(conds)
    sql += " ORDER BY subject, chapter, order_index"
    async with connection() as db:
        async with db.execute(sql, params) as cur:
            rows = await cur.fetchall()
    return [row_to_concept(r) for r in rows]


async def get_concept(concept_id: str) -> ConceptRow | None:
    async with connection() as db:
        async with db.execute(
            "SELECT * FROM concepts WHERE id = ?", (concept_id,)
        ) as cur:
            row = await cur.fetchone()
    return row_to_concept(row) if row else None


# ---------------------------------------------------------------------------
# Mastery
# ---------------------------------------------------------------------------
async def get_mastery(
    student_id: int, concept_id: str
) -> ConceptMastery | None:
    async with connection() as db:
        async with db.execute(
            """SELECT concept_id, score, attempts, last_correct, ease,
                      interval_days, due_at, unlocked
               FROM mastery WHERE student_id = ? AND concept_id = ?""",
            (student_id, concept_id),
        ) as cur:
            row = await cur.fetchone()
    if not row:
        return None
    return ConceptMastery(
        concept_id=row["concept_id"],
        score=row["score"],
        attempts=row["attempts"],
        last_correct=bool(row["last_correct"]),
        ease=row["ease"],
        interval_days=row["interval_days"],
        due_at=row["due_at"],
        unlocked=bool(row["unlocked"]),
    )


async def record_attempt(
    student_id: int,
    concept_id: str,
    *,
    correct: bool,
    score_delta: float = 0.1,
    unlocked: bool | None = None,
) -> None:
    """Simple attempt recorder. SM-2 updates happen in Wave 3C (services/sr.py)."""
    async with connection() as db:
        await db.execute(
            """
            INSERT INTO mastery (student_id, concept_id, score, attempts, last_correct, unlocked)
            VALUES (?, ?, ?, 1, ?, ?)
            ON CONFLICT(student_id, concept_id) DO UPDATE SET
                attempts     = attempts + 1,
                last_correct = excluded.last_correct,
                score        = MIN(1.0, MAX(0.0, score + ?)),
                unlocked     = COALESCE(?, unlocked),
                updated_at   = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
            """,
            (
                student_id,
                concept_id,
                score_delta if correct else 0.0,
                int(correct),
                int(bool(unlocked)) if unlocked is not None else 0,
                score_delta if correct else -score_delta / 2,
                int(unlocked) if unlocked is not None else None,
            ),
        )
        await db.commit()


async def set_mastery(
    student_id: int,
    concept_id: str,
    *,
    score: float,
    unlocked: bool,
    ease: float | None = None,
    interval_days: int | None = None,
    due_at: str | None = None,
) -> None:
    """Replace (not increment) the mastery row after a mastery-check completion."""
    score = max(0.0, min(1.0, score))
    async with connection() as db:
        await db.execute(
            """
            INSERT INTO mastery (student_id, concept_id, score, attempts, last_correct,
                                 ease, interval_days, due_at, unlocked)
            VALUES (?, ?, ?, 1, ?, COALESCE(?, 2.5), COALESCE(?, 0), ?, ?)
            ON CONFLICT(student_id, concept_id) DO UPDATE SET
                score         = excluded.score,
                attempts      = attempts + 1,
                last_correct  = excluded.last_correct,
                ease          = COALESCE(?, ease),
                interval_days = COALESCE(?, interval_days),
                due_at        = COALESCE(?, due_at),
                unlocked      = excluded.unlocked,
                updated_at    = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
            """,
            (
                student_id,
                concept_id,
                score,
                int(unlocked),
                ease,
                interval_days,
                due_at,
                int(unlocked),
                ease,
                interval_days,
                due_at,
            ),
        )
        await db.commit()


async def recent_struggles(
    student_id: int, *, limit: int = 3
) -> list[str]:
    """Return recent shaky-concept ids: low score + recent attempts."""
    async with connection() as db:
        async with db.execute(
            """SELECT concept_id FROM mastery
               WHERE student_id = ? AND attempts > 0 AND score < 0.6
               ORDER BY updated_at DESC LIMIT ?""",
            (student_id, limit),
        ) as cur:
            rows = await cur.fetchall()
    return [r["concept_id"] for r in rows]


# ---------------------------------------------------------------------------
# Streak
# ---------------------------------------------------------------------------
async def get_streak(student_id: int = DEFAULT_STUDENT_ID) -> Streak:
    async with connection() as db:
        async with db.execute(
            "SELECT * FROM streaks WHERE student_id = ?", (student_id,)
        ) as cur:
            row = await cur.fetchone()
    if not row:
        return Streak(student_id=student_id)
    return Streak(
        student_id=row["student_id"],
        current_days=row["current_days"],
        longest_days=row["longest_days"],
        last_day=row["last_day"],
    )


async def mark_active_today(student_id: int = DEFAULT_STUDENT_ID) -> Streak:
    """Increment the streak if today is one day after last_day; reset if gap > 1."""
    today = date.today().isoformat()
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    async with connection() as db:
        async with db.execute(
            "SELECT current_days, longest_days, last_day FROM streaks WHERE student_id = ?",
            (student_id,),
        ) as cur:
            row = await cur.fetchone()
        current = row["current_days"] if row else 0
        longest = row["longest_days"] if row else 0
        last = row["last_day"] if row else None

        if last == today:
            pass  # already counted today
        elif last == yesterday:
            current += 1
            longest = max(longest, current)
            last = today
        else:
            current = 1
            longest = max(longest, 1)
            last = today

        await db.execute(
            """
            INSERT INTO streaks (student_id, current_days, longest_days, last_day)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(student_id) DO UPDATE SET
                current_days = excluded.current_days,
                longest_days = excluded.longest_days,
                last_day     = excluded.last_day
            """,
            (student_id, current, longest, last),
        )
        await db.commit()
    return Streak(
        student_id=student_id,
        current_days=current,
        longest_days=longest,
        last_day=last,
    )


# ---------------------------------------------------------------------------
# Sessions + Curiosity
# ---------------------------------------------------------------------------
async def start_session(
    student_id: int = DEFAULT_STUDENT_ID, surface: str = "kiosk"
) -> int:
    async with connection() as db:
        cur = await db.execute(
            "INSERT INTO sessions (student_id, surface) VALUES (?, ?)",
            (student_id, surface),
        )
        await db.commit()
        return cur.lastrowid or 0


async def end_session(session_id: int, summary: str | None = None) -> None:
    ended_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    async with connection() as db:
        await db.execute(
            "UPDATE sessions SET ended_at = ?, summary = ? WHERE id = ?",
            (ended_at, summary, session_id),
        )
        await db.commit()


async def log_curiosity(
    student_id: int,
    question: str,
    *,
    answer: str | None = None,
    related_concept_id: str | None = None,
) -> int:
    async with connection() as db:
        cur = await db.execute(
            """INSERT INTO curiosity (student_id, question, answer, related_concept_id)
               VALUES (?, ?, ?, ?)""",
            (student_id, question, answer, related_concept_id),
        )
        await db.commit()
        return cur.lastrowid or 0
