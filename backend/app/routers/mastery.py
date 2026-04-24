"""Mastery-check endpoints."""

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
    first_question: QuestionOut
    total: int


class AnswerRequest(BaseModel):
    session_id: str
    answer: str


class AnswerResponse(BaseModel):
    correct: bool
    expected: str | None = None
    feedback: str
    finished: bool
    asked: int | None = None
    total: int | None = None
    next_question: QuestionOut | None = None
    result: dict | None = None


@router.post("/start", response_model=StartResponse)
async def start(
    req: StartRequest, identity: dict = Depends(current_identity)
) -> StartResponse:
    try:
        session_id, first = await mastery.start_session(req.concept_id)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return StartResponse(
        session_id=session_id,
        first_question=QuestionOut(**first),
        total=mastery._MAX_QUESTIONS,
    )


@router.post("/answer", response_model=AnswerResponse)
async def answer(
    req: AnswerRequest, identity: dict = Depends(current_identity)
) -> AnswerResponse:
    try:
        payload = await mastery.submit_answer(req.session_id, req.answer)
    except ValueError as e:
        raise HTTPException(400, str(e))

    next_q = payload.get("next_question")
    return AnswerResponse(
        correct=payload["correct"],
        expected=payload.get("expected"),
        feedback=payload["feedback"],
        finished=payload["finished"],
        asked=payload.get("asked"),
        total=payload.get("total"),
        next_question=QuestionOut(**next_q) if next_q else None,
        result=payload.get("result"),
    )
