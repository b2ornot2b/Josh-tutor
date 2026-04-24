"""Wait-time tips endpoint."""

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from backend.app.services import tips as tips_service
from backend.app.utils.auth_optional import current_identity

router = APIRouter(prefix="/tips", tags=["tips"])


class TipOut(BaseModel):
    flavor: str
    title: str
    body: str
    tag: str | None = None
    concept_id: str | None = None


@router.get("", response_model=list[TipOut])
async def list_tips(
    limit: int = 8,
    force: bool = False,
    identity: dict = Depends(current_identity),
) -> list[TipOut]:
    tips = await tips_service.get_tips(limit=limit, force=force)
    return [TipOut(**asdict(t)) for t in tips]
