from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field


class Student(BaseModel):
    id: int
    name: str
    grade: int = 8
    board: str = "CBSE"
    preferences: dict[str, Any] = Field(default_factory=dict)


class Streak(BaseModel):
    student_id: int
    current_days: int = 0
    longest_days: int = 0
    last_day: str | None = None


class ConceptMastery(BaseModel):
    concept_id: str
    score: float = 0.0
    attempts: int = 0
    last_correct: bool = False
    ease: float = 2.5
    interval_days: int = 0
    due_at: str | None = None
    unlocked: bool = False


class ConceptRow(BaseModel):
    id: str
    subject: str
    chapter: int
    chapter_title: str | None = None
    slug: str
    title: str
    summary: str | None = None
    prerequisites: list[str] = Field(default_factory=list)
    order_index: int = 0


def row_to_student(row) -> Student:
    prefs_raw = row["preferences"] if row["preferences"] else "{}"
    try:
        prefs = json.loads(prefs_raw)
    except json.JSONDecodeError:
        prefs = {}
    return Student(
        id=row["id"],
        name=row["name"],
        grade=row["grade"],
        board=row["board"],
        preferences=prefs,
    )


def row_to_concept(row) -> ConceptRow:
    prereqs_raw = row["prerequisites"] if row["prerequisites"] else "[]"
    try:
        prereqs = json.loads(prereqs_raw)
    except json.JSONDecodeError:
        prereqs = []
    return ConceptRow(
        id=row["id"],
        subject=row["subject"],
        chapter=row["chapter"],
        chapter_title=row["chapter_title"],
        slug=row["slug"],
        title=row["title"],
        summary=row["summary"],
        prerequisites=prereqs,
        order_index=row["order_index"],
    )
