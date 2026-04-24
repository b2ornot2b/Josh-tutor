"""Curiosity thread endpoints."""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.app.services import curiosity, student
from backend.app.utils.auth_optional import current_identity

router = APIRouter(prefix="/curiosity", tags=["curiosity"])


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=800)


class CuriosityOut(BaseModel):
    id: int
    student_id: int
    question: str
    answer: str | None
    related_concept_id: str | None
    created_at: str


def _sid(identity: dict) -> int:
    return identity.get("student_id") or student.DEFAULT_STUDENT_ID


@router.post("/ask", response_model=CuriosityOut)
async def ask(
    req: AskRequest,
    background: BackgroundTasks,
    identity: dict = Depends(current_identity),
) -> CuriosityOut:
    try:
        row = await curiosity.create(_sid(identity), req.question)
    except ValueError as e:
        raise HTTPException(400, str(e))
    # Answer generation runs async — frontend polls GET /{id}.
    background.add_task(curiosity.generate_answer, row.id, _sid(identity))
    return CuriosityOut(**curiosity.as_dict(row))


@router.get("/recent", response_model=list[CuriosityOut])
async def recent(
    limit: int = 30,
    identity: dict = Depends(current_identity),
) -> list[CuriosityOut]:
    rows = await curiosity.list_recent(_sid(identity), limit=limit)
    return [CuriosityOut(**curiosity.as_dict(r)) for r in rows]


@router.get("/{cid}", response_model=CuriosityOut)
async def one(
    cid: int, identity: dict = Depends(current_identity)
) -> CuriosityOut:
    row = await curiosity.get_one(cid, _sid(identity))
    if not row:
        raise HTTPException(404, "not found")
    return CuriosityOut(**curiosity.as_dict(row))


@router.delete("/{cid}", status_code=204)
async def delete_endpoint(
    cid: int, identity: dict = Depends(current_identity)
) -> None:
    ok = await curiosity.delete_one(cid, _sid(identity))
    if not ok:
        raise HTTPException(404, "not found")
    return None
