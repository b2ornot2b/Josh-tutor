"""Inline check grading — used by lesson-card short-answer checks."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from backend.app.services import grader
from backend.app.utils.auth_optional import current_identity

router = APIRouter(prefix="/check", tags=["check"])


class GradeRequest(BaseModel):
    question: str
    expected: str
    given: str
    kind: str = "short"   # 'short' | 'mcq' | 'truefalse'


class GradeResponse(BaseModel):
    correct: bool
    feedback: str


@router.post("/grade", response_model=GradeResponse)
async def grade(
    req: GradeRequest, identity: dict = Depends(current_identity)
) -> GradeResponse:
    if req.kind == "short":
        correct, fb = await grader.grade_short(req.question, req.expected, req.given)
        return GradeResponse(correct=correct, feedback=fb)
    correct = grader.grade_exact(req.expected, req.given)
    return GradeResponse(
        correct=correct,
        feedback="Right on." if correct else f"Expected: {req.expected}",
    )
