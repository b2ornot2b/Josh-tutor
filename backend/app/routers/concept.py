"""Concept endpoints — decompose chapters, list concepts."""

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.app.models.student import ConceptRow
from backend.app.services import concept, progression, student
from backend.app.utils.auth_optional import current_identity

router = APIRouter(prefix="/concept", tags=["concept"])


class StatusOut(BaseModel):
    concept_id: str
    title: str
    subject: str
    chapter: int
    order_index: int
    score: float
    attempts: int
    mastered: bool
    unlocked: bool
    prereqs_missing: list[str]


class DecomposeRequest(BaseModel):
    subject: str
    chapter: int


class DecomposeResponse(BaseModel):
    subject: str
    chapter: int
    chapter_title: str | None
    concepts: list[ConceptRow]


@router.post("/decompose", response_model=DecomposeResponse)
async def decompose(
    req: DecomposeRequest, identity: dict = Depends(current_identity)
) -> DecomposeResponse:
    try:
        rows = await concept.decompose_chapter(req.subject, req.chapter)
    except ValueError as e:
        raise HTTPException(400, str(e))
    title = rows[0].chapter_title if rows else None
    return DecomposeResponse(
        subject=req.subject,
        chapter=req.chapter,
        chapter_title=title,
        concepts=rows,
    )


@router.get("/list", response_model=list[ConceptRow])
async def list_concepts(
    subject: str | None = None,
    chapter: int | None = None,
    identity: dict = Depends(current_identity),
) -> list[ConceptRow]:
    return await student.list_concepts(subject=subject, chapter=chapter)


@router.get("/status", response_model=list[StatusOut])
async def status(
    subject: str | None = None,
    chapter: int | None = None,
    identity: dict = Depends(current_identity),
) -> list[StatusOut]:
    statuses = await progression.evaluate(subject=subject, chapter=chapter)
    return [StatusOut(**asdict(s)) for s in statuses]
