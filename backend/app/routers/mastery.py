"""Mastery-check endpoints — batch generate + bulk grade."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.app.services import mastery
from backend.app.utils.auth_optional import current_identity

router = APIRouter(prefix="/mastery", tags=["mastery"])


class StartRequest(BaseModel):
    concept_id: str


class QuestionOut(BaseModel):
    kind: str
    question: str
    options: list[str] | None = None
    difficulty: str | None = None


class StartResponse(BaseModel):
    session_id: str
    questions: list[QuestionOut]
    total: int


class SubmitRequest(BaseModel):
    session_id: str
    answers: list[str]


class GradedQuestion(BaseModel):
    question: str
    kind: str | None = None
    options: list[str] | None = None
    your_answer: str | None = None
    correct_answer: str | None = None
    correct: bool
    feedback: str | None = None
    difficulty: str | None = None


class AchievementOut(BaseModel):
    kind: str
    title: str
    message: str
    emoji: str = "✨"
    value: int | None = None


class SubmitResponse(BaseModel):
    score: float
    mastered: bool
    threshold: float
    concept_id: str
    concept_title: str | None = None
    achievements: list[AchievementOut] = []
    questions: list[GradedQuestion]


@router.post("/start", response_model=StartResponse)
async def start(
    req: StartRequest, identity: dict = Depends(current_identity)
) -> StartResponse:
    try:
        session_id, qs = await mastery.start_session(req.concept_id)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return StartResponse(
        session_id=session_id,
        questions=[QuestionOut(**q) for q in qs],
        total=len(qs),
    )


@router.post("/submit", response_model=SubmitResponse)
async def submit(
    req: SubmitRequest, identity: dict = Depends(current_identity)
) -> SubmitResponse:
    try:
        data = await mastery.submit_bulk(req.session_id, req.answers)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return SubmitResponse(**data)
