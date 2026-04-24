"""Lesson endpoints — generate + fetch cached lesson cards."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.app.services import lesson as lesson_service
from backend.app.utils.auth_optional import current_identity

router = APIRouter(prefix="/lesson", tags=["lesson"])


class GenerateRequest(BaseModel):
    concept_id: str
    force: bool = False


class Card(BaseModel):
    type: str
    title: str
    body: str | None = None
    math: str | None = None
    svg: str | None = None
    app: str | None = None
    question: str | None = None
    kind: str | None = None
    options: list[str] | None = None
    answer: str | None = None
    feedback_correct: str | None = None
    feedback_wrong: str | None = None


class LessonResponse(BaseModel):
    concept_id: str
    title: str
    cards: list[Card]


@router.post("/generate", response_model=LessonResponse)
async def generate(
    req: GenerateRequest, identity: dict = Depends(current_identity)
) -> LessonResponse:
    try:
        data = await lesson_service.generate_lesson(req.concept_id, force=req.force)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return LessonResponse(**data)
