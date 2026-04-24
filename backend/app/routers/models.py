"""LLM model catalog + per-student selection.

GET /api/models            — list available LiteLLM models + the current pick
POST /api/models/select    — set the current model (persists in student prefs)
"""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.app.services import llm, student
from backend.app.utils.auth_optional import current_identity

router = APIRouter(prefix="/models", tags=["models"])

# Friendly labels + coarse capability tags for the UI chip.
_META: dict[str, dict[str, str]] = {
    "gemini-2.5-flash": {
        "label": "Gemini 2.5 Flash",
        "tag": "fast · cloud",
    },
    "gemini-2.5-flash-lite": {
        "label": "Gemini 2.5 Flash-Lite",
        "tag": "fastest · cloud",
    },
    "gemini-2.5-pro": {
        "label": "Gemini 2.5 Pro",
        "tag": "smart · cloud",
    },
    "gemma-31b": {
        "label": "Gemma 31B (local)",
        "tag": "on-device",
    },
    "qwen3-27b": {
        "label": "Qwen 3.5 27B (local)",
        "tag": "on-device",
    },
}


def _decorate(model_id: str) -> dict[str, str]:
    meta = _META.get(model_id, {})
    return {
        "id": model_id,
        "label": meta.get("label") or model_id,
        "tag": meta.get("tag") or "",
    }


class ModelListResponse(BaseModel):
    current: str
    available: list[dict]


class SelectRequest(BaseModel):
    model: str


class SelectResponse(BaseModel):
    current: str


@router.get("", response_model=ModelListResponse)
async def list_available(
    identity: dict = Depends(current_identity),
) -> ModelListResponse:
    try:
        raw = await asyncio.to_thread(llm.list_models)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(503, f"Could not reach model catalog: {e}")
    ids = sorted({m["id"] for m in raw})
    available = [_decorate(m_id) for m_id in ids]
    return ModelListResponse(current=llm.current_model(), available=available)


@router.post("/select", response_model=SelectResponse)
async def select(
    req: SelectRequest, identity: dict = Depends(current_identity)
) -> SelectResponse:
    try:
        catalog = await asyncio.to_thread(llm.list_models)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(503, f"Could not reach model catalog: {e}")
    valid = {m["id"] for m in catalog}
    if req.model not in valid:
        raise HTTPException(400, f"Unknown model: {req.model!r}")

    llm.set_current_model(req.model)
    sid = identity.get("student_id") or student.DEFAULT_STUDENT_ID
    await student.update_preferences(sid, {"llm_model": req.model})
    return SelectResponse(current=llm.current_model())


async def hydrate_from_preferences(
    student_id: int = student.DEFAULT_STUDENT_ID,
) -> None:
    """Called from app startup: apply the student's saved model choice."""
    try:
        s = await student.get_student(student_id)
        if not s:
            return
        saved = (s.preferences or {}).get("llm_model")
        if saved:
            llm.set_current_model(saved)
    except Exception:  # noqa: BLE001 — startup must not crash on this
        pass
