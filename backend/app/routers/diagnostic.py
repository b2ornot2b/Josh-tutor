"""Onboarding diagnostic endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from backend.app.services import diagnostic
from backend.app.utils.auth_optional import current_identity

router = APIRouter(prefix="/diagnostic", tags=["diagnostic"])


class DiagnosticQuestion(BaseModel):
    subject: str
    chapter: int
    kind: str
    question: str
    options: list[str]
    answer: str
    feedback_correct: str | None = None
    feedback_wrong: str | None = None


class StartResponse(BaseModel):
    questions: list[DiagnosticQuestion]


class AnswerRequest(BaseModel):
    question: DiagnosticQuestion
    answer: str


class AnswerResponse(BaseModel):
    correct: bool
    feedback: str
    answer: str


@router.post("/start", response_model=StartResponse)
async def start(identity: dict = Depends(current_identity)) -> StartResponse:
    questions = await diagnostic.generate_questions(n=5)
    return StartResponse(questions=[DiagnosticQuestion(**q) for q in questions])


@router.post("/answer", response_model=AnswerResponse)
async def answer(
    req: AnswerRequest, identity: dict = Depends(current_identity)
) -> AnswerResponse:
    graded = diagnostic.grade_answer(req.question.model_dump(), req.answer)
    return AnswerResponse(**graded)
