from collections.abc import AsyncIterator, Iterable
from typing import Any

import httpx
from openai import AsyncOpenAI, OpenAI

from backend.app.config import settings

_TIMEOUT = httpx.Timeout(180.0, connect=30.0)

# Models that burn a large share of `max_tokens` on internal reasoning and
# need a bigger budget than a non-thinking model does. Prefix-matched.
_THINKING_PREFIXES = (
    "gemini-3",
    "gemini-4",   # future-proofing
    "o1-",
    "o3-",
    "gpt-5",
)

# Multiplier applied to the caller's max_tokens for thinking models. Gemini 3
# Flash burned ~480 reasoning tokens for a small JSON answer in practice, so
# a 6× inflation keeps structured outputs fully-rendered.
_THINKING_BUDGET_MULT = 6
_THINKING_MIN_TOKENS = 4000


def _is_thinking_model(name: str) -> bool:
    n = (name or "").lower()
    return any(n.startswith(p) for p in _THINKING_PREFIXES)


def _with_reasoning_budget(model: str, kwargs: dict[str, Any]) -> dict[str, Any]:
    if not _is_thinking_model(model):
        return kwargs
    out = dict(kwargs)
    mt = out.get("max_tokens")
    if mt:
        out["max_tokens"] = max(int(mt) * _THINKING_BUDGET_MULT, _THINKING_MIN_TOKENS)
    else:
        out["max_tokens"] = _THINKING_MIN_TOKENS
    return out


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
    m = effective_model(model)
    adj = _with_reasoning_budget(m, kwargs)
    resp = _client().chat.completions.create(
        model=m,
        messages=list(messages),
        stream=False,
        **adj,
    )
    return resp.choices[0].message.content or ""


async def stream_chat(
    messages: Iterable[dict], *, model: str | None = None, **kwargs: Any
) -> AsyncIterator[str]:
    m = effective_model(model)
    adj = _with_reasoning_budget(m, kwargs)
    stream = await _async_client().chat.completions.create(
        model=m,
        messages=list(messages),
        stream=True,
        **adj,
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
