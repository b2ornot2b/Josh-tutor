from collections.abc import AsyncIterator, Iterable
from typing import Any

import httpx
from openai import AsyncOpenAI, OpenAI

from backend.app.config import settings

_TIMEOUT = httpx.Timeout(180.0, connect=30.0)

# Runtime-overridable current model. Set via set_current_model() from the
# /api/models endpoint (which persists the choice in student preferences)
# or from app startup (hydrated from DB). Falls back to settings.LLM_MODEL.
_current_model: str | None = None


def set_current_model(model: str | None) -> None:
    global _current_model
    _current_model = (model or "").strip() or None


def current_model() -> str:
    return _current_model or settings.LLM_MODEL


def effective_model(override: str | None = None) -> str:
    return (override or "").strip() or current_model()


def _client() -> OpenAI:
    return OpenAI(
        base_url=settings.LLM_BASE_URL,
        api_key=settings.LLM_API_KEY,
        timeout=_TIMEOUT,
    )


def _async_client() -> AsyncOpenAI:
    return AsyncOpenAI(
        base_url=settings.LLM_BASE_URL,
        api_key=settings.LLM_API_KEY,
        timeout=_TIMEOUT,
    )


def chat(messages: Iterable[dict], *, model: str | None = None, **kwargs: Any) -> str:
    resp = _client().chat.completions.create(
        model=effective_model(model),
        messages=list(messages),
        stream=False,
        **kwargs,
    )
    return resp.choices[0].message.content or ""


async def stream_chat(
    messages: Iterable[dict], *, model: str | None = None, **kwargs: Any
) -> AsyncIterator[str]:
    stream = await _async_client().chat.completions.create(
        model=effective_model(model),
        messages=list(messages),
        stream=True,
        **kwargs,
    )
    async for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta.content or ""
        if delta:
            yield delta


def list_models() -> list[dict[str, str]]:
    """Fetch the LiteLLM /v1/models catalog. Returns [{id, owned_by}, ...]."""
    client = _client()
    resp = client.models.list()
    out: list[dict[str, str]] = []
    for m in resp.data:
        out.append(
            {
                "id": getattr(m, "id", ""),
                "owned_by": getattr(m, "owned_by", "") or "",
            }
        )
    return out
