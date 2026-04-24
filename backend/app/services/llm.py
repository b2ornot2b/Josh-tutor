from collections.abc import AsyncIterator, Iterable
from typing import Any

import httpx
from openai import AsyncOpenAI, OpenAI

from backend.app.config import settings

_TIMEOUT = httpx.Timeout(180.0, connect=30.0)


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
        model=model or settings.LLM_MODEL,
        messages=list(messages),
        stream=False,
        **kwargs,
    )
    return resp.choices[0].message.content or ""


async def stream_chat(
    messages: Iterable[dict], *, model: str | None = None, **kwargs: Any
) -> AsyncIterator[str]:
    stream = await _async_client().chat.completions.create(
        model=model or settings.LLM_MODEL,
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
