"""School-log endpoints."""

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.app.services import log as log_service
from backend.app.services import student
from backend.app.utils.auth_optional import current_identity

router = APIRouter(prefix="/log", tags=["log"])


class LogCreate(BaseModel):
    log_date: str | None = None
    subject: str | None = None
    topic: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=2000)


class LogOut(BaseModel):
    id: int
    student_id: int
    log_date: str
    subject: str | None
    topic: str | None
    notes: str | None
    concept_ids: list[str]
    link_status: str
    created_at: str


def _sid(identity: dict) -> int:
    return identity.get("student_id") or student.DEFAULT_STUDENT_ID


@router.post("", response_model=LogOut)
async def create(
    req: LogCreate,
    background: BackgroundTasks,
    identity: dict = Depends(current_identity),
) -> LogOut:
    try:
        saved = await log_service.create_log(
            _sid(identity),
            log_date=req.log_date,
            subject=req.subject,
            topic=req.topic,
            notes=req.notes,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    # Linking runs async — the save returns instantly; the frontend
    # polls GET /log/{id} to pick up concept_ids.
    background.add_task(log_service.link_log, saved.id, _sid(identity))
    return LogOut(**asdict(saved))


@router.get("/recent", response_model=list[LogOut])
async def recent(
    limit: int = 30,
    since_days: int | None = None,
    identity: dict = Depends(current_identity),
) -> list[LogOut]:
    rows = await log_service.list_logs(
        _sid(identity), limit=limit, since_days=since_days
    )
    return [LogOut(**asdict(r)) for r in rows]


@router.get("/{log_id}", response_model=LogOut)
async def one(
    log_id: int, identity: dict = Depends(current_identity)
) -> LogOut:
    row = await log_service.get_log(log_id, _sid(identity))
    if not row:
        raise HTTPException(404, "not found")
    return LogOut(**asdict(row))


@router.post("/{log_id}/relink", response_model=LogOut)
async def relink(
    log_id: int, identity: dict = Depends(current_identity)
) -> LogOut:
    try:
        row = await log_service.link_log(log_id, _sid(identity))
    except ValueError as e:
        raise HTTPException(404, str(e))
    return LogOut(**asdict(row))


@router.delete("/{log_id}", status_code=204)
async def delete(
    log_id: int, identity: dict = Depends(current_identity)
) -> None:
    ok = await log_service.delete_log(log_id, _sid(identity))
    if not ok:
        raise HTTPException(404, "not found")
    return None
