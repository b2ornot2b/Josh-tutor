from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    subject: str | None = None
    chapter: int | None = None
    concept: str | None = None


class HealthResponse(BaseModel):
    status: str
    model: str
