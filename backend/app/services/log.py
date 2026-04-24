"""School-log DAO + LLM concept linker.

Joshua writes a short note about what his teacher covered today. The service:
  1. Persists the log in `school_logs`.
  2. Asks the LLM to match the note against his curriculum catalog and
     returns the linked concept_ids (cached in the row).

The scheduler reads recent (last 7d) logs and boosts linked concepts in the
daily plan so Rishi covers what Joshua is actually seeing in class.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from backend.app.db import connection
from backend.app.services import persona, student
from backend.app.utils.json_llm import LLMJSONError, ask_json

_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "log_linker.md"
DEFAULT_WINDOW_DAYS = 7


@dataclass(slots=True)
class SchoolLog:
    id: int
    student_id: int
    log_date: str
    subject: str | None
    topic: str | None
    notes: str | None
    concept_ids: list[str]
    link_status: str
    created_at: str


def _row_to_log(row) -> SchoolLog:
    try:
        ids = json.loads(row["concept_ids"] or "[]")
    except json.JSONDecodeError:
        ids = []
    return SchoolLog(
        id=row["id"],
        student_id=row["student_id"],
        log_date=row["log_date"],
        subject=row["subject"],
        topic=row["topic"],
        notes=row["notes"],
        concept_ids=list(ids),
        link_status=row["link_status"],
        created_at=row["created_at"],
    )


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------
async def create_log(
    student_id: int,
    *,
    log_date: str | None = None,
    subject: str | None = None,
    topic: str | None = None,
    notes: str | None = None,
) -> SchoolLog:
    log_date = log_date or date.today().isoformat()
    if not any([(topic or "").strip(), (notes or "").strip()]):
        raise ValueError("log must have a topic or notes")

    async with connection() as db:
        cur = await db.execute(
            """INSERT INTO school_logs
                   (student_id, log_date, subject, topic, notes, link_status)
               VALUES (?, ?, ?, ?, ?, 'pending')""",
            (student_id, log_date, subject, topic, notes),
        )
        await db.commit()
        lid = cur.lastrowid or 0
        async with db.execute(
            "SELECT * FROM school_logs WHERE id = ?", (lid,)
        ) as c2:
            row = await c2.fetchone()
    return _row_to_log(row)


async def list_logs(
    student_id: int,
    *,
    limit: int = 50,
    since_days: int | None = None,
) -> list[SchoolLog]:
    sql = "SELECT * FROM school_logs WHERE student_id = ?"
    params: list = [student_id]
    if since_days is not None:
        cutoff = (date.today() - timedelta(days=since_days)).isoformat()
        sql += " AND log_date >= ?"
        params.append(cutoff)
    sql += " ORDER BY log_date DESC, id DESC LIMIT ?"
    params.append(limit)
    async with connection() as db:
        async with db.execute(sql, params) as cur:
            rows = await cur.fetchall()
    return [_row_to_log(r) for r in rows]


async def get_log(log_id: int, student_id: int) -> SchoolLog | None:
    async with connection() as db:
        async with db.execute(
            "SELECT * FROM school_logs WHERE id = ? AND student_id = ?",
            (log_id, student_id),
        ) as cur:
            row = await cur.fetchone()
    return _row_to_log(row) if row else None


async def delete_log(log_id: int, student_id: int) -> bool:
    async with connection() as db:
        cur = await db.execute(
            "DELETE FROM school_logs WHERE id = ? AND student_id = ?",
            (log_id, student_id),
        )
        await db.commit()
        return (cur.rowcount or 0) > 0


async def _update_linked(
    log_id: int, concept_ids: list[str], status: str
) -> None:
    async with connection() as db:
        await db.execute(
            """UPDATE school_logs
                   SET concept_ids = ?, link_status = ?
                 WHERE id = ?""",
            (json.dumps(concept_ids), status, log_id),
        )
        await db.commit()


# ---------------------------------------------------------------------------
# LLM-based linker
# ---------------------------------------------------------------------------
async def _catalog_for_prompt(subject_hint: str | None) -> list[dict]:
    """Concept catalog to show the LLM. If a subject is hinted, narrow to it."""
    rows = await student.list_concepts(
        subject=subject_hint if subject_hint else None
    )
    return [
        {
            "id": r.id,
            "subject": r.subject,
            "chapter": r.chapter,
            "chapter_title": r.chapter_title,
            "title": r.title,
            "summary": (r.summary or "").strip(),
        }
        for r in rows
    ]


def _compose_linker_user(log: SchoolLog, catalog: list[dict]) -> str:
    lines = [
        "## Joshua's note",
        f"Date: {log.log_date}",
        f"Subject tag: {log.subject or '(not set)'}",
        f"Topic: {log.topic or '(not set)'}",
        f"Notes: {log.notes or '(none)'}",
        "",
        "## Curriculum catalog (pick concept ids from here only)",
    ]
    for c in catalog:
        chapter = f"Ch {c['chapter']}"
        if c["chapter_title"]:
            chapter += f" — {c['chapter_title']}"
        tail = f" ({c['summary']})" if c["summary"] else ""
        lines.append(f"- {c['id']} · {c['subject']} · {chapter} · {c['title']}{tail}")
    lines.append("")
    lines.append("Return the JSON object now.")
    return "\n".join(lines)


async def link_log(log_id: int, student_id: int) -> SchoolLog:
    """Ask the LLM to link this log to concept_ids. Updates the row and returns it."""
    log = await get_log(log_id, student_id)
    if not log:
        raise ValueError(f"log {log_id} not found")

    catalog = await _catalog_for_prompt(log.subject)
    if not catalog:
        await _update_linked(log_id, [], "empty")
        refreshed = await get_log(log_id, student_id)
        return refreshed or log

    system = persona.compose_system_prompt(
        task_hint=_PROMPT_PATH.read_text(encoding="utf-8").strip()
    )
    user = _compose_linker_user(log, catalog)

    try:
        data = await asyncio.to_thread(
            ask_json, system, user, temperature=0.1, max_tokens=400, retries=1
        )
    except (LLMJSONError, Exception):  # noqa: BLE001
        await _update_linked(log_id, [], "failed")
        refreshed = await get_log(log_id, student_id)
        return refreshed or log

    ids = []
    if isinstance(data, dict):
        raw_ids = data.get("concept_ids") or []
        known = {c["id"] for c in catalog}
        ids = [str(x) for x in raw_ids if isinstance(x, str) and x in known][:5]
    await _update_linked(log_id, ids, "linked" if ids else "empty")
    refreshed = await get_log(log_id, student_id)
    return refreshed or log


# ---------------------------------------------------------------------------
# Scheduler-facing helper
# ---------------------------------------------------------------------------
async def recent_covered_concept_ids(
    student_id: int = student.DEFAULT_STUDENT_ID,
    *,
    window_days: int = DEFAULT_WINDOW_DAYS,
) -> list[str]:
    """Concepts that appear in Joshua's school logs over the last N days."""
    cutoff_dt = datetime.now(UTC) - timedelta(days=window_days)
    cutoff = cutoff_dt.date().isoformat()
    async with connection() as db:
        async with db.execute(
            """SELECT concept_ids FROM school_logs
                WHERE student_id = ? AND log_date >= ?
                  AND link_status = 'linked'""",
            (student_id, cutoff),
        ) as cur:
            rows = await cur.fetchall()
    out: list[str] = []
    seen: set[str] = set()
    for r in rows:
        try:
            ids = json.loads(r["concept_ids"] or "[]")
        except json.JSONDecodeError:
            ids = []
        for cid in ids:
            if cid not in seen:
                seen.add(cid)
                out.append(cid)
    return out
