"""Concept endpoints — decompose chapters, list concepts."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.app.models.student import ConceptRow
from backend.app.services import concept, student
from backend.app.utils.auth_optional import current_identity

router = APIRouter(prefix="/concept", tags=["concept"])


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
