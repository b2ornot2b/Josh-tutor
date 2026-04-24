from fastapi import APIRouter

from backend.app.models.schemas import HealthResponse
from backend.app.services import llm

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    # Report the *active* model, not the env default — the picker's choice wins.
    return HealthResponse(status="ok", model=llm.current_model())
