"""Syllabus endpoints — one call per page."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from backend.app.services import syllabus
from backend.app.utils.auth_optional import current_identity

router = APIRouter(prefix="/syllabus", tags=["syllabus"])


@router.get("", summary="All-subjects overview (no concept lists)")
async def overview(identity: dict = Depends(current_identity)):
    nodes = await syllabus.build_overview()
    return [syllabus.as_dict(n) for n in nodes]


@router.get("/{subject}", summary="Full subject tree with concepts")
async def one(subject: str, identity: dict = Depends(current_identity)):
    node = await syllabus.build_subject(subject)
    if node.pdf_count == 0 and node.concept_count == 0:
        raise HTTPException(404, f"Subject {subject!r} has no content yet")
    return syllabus.as_dict(node)
