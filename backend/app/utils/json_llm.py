"""Helpers for requesting strict JSON from the LLM and parsing the result."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from backend.app.services import llm

log = logging.getLogger("json_llm")

_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)
_OBJECT_RE = re.compile(r"\{.*\}", re.DOTALL)


class LLMJSONError(ValueError):
    """Raised when the LLM response could not be parsed as JSON after all attempts."""


def _extract_json_block(text: str) -> str:
    stripped = _FENCE_RE.sub("", text.strip()).strip()
    if stripped.startswith("{") and stripped.endswith("}"):
        return stripped
    match = _OBJECT_RE.search(stripped)
    if match:
        return match.group(0)
    return stripped


def parse_json(text: str) -> Any:
    block = _extract_json_block(text)
    return json.loads(block)


def ask_json(
    system: str,
    user: str,
    *,
    temperature: float = 0.3,
    max_tokens: int = 2000,
    retries: int = 1,
    model: str | None = None,
) -> Any:
    """Call the LLM and parse the response as JSON.

    On parse failure, retry once with a terser "respond with JSON only" nudge.
    Raises LLMJSONError if all attempts fail.
    """
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]

    last_err: Exception | None = None
    text = ""
    for attempt in range(retries + 1):
        try:
            text = llm.chat(
                messages, temperature=temperature, max_tokens=max_tokens, model=model
            )
            if not text.strip():
                raise json.JSONDecodeError("empty response", "", 0)
            return parse_json(text)
        except json.JSONDecodeError as e:
            last_err = e
            preview = (text or "").strip()
            log.warning(
                "json_llm parse fail (attempt %d, model=%s): %s | preview=%r",
                attempt + 1,
                llm.effective_model(model),
                e,
                preview[:200],
            )
            if attempt < retries:
                messages.append({"role": "assistant", "content": text})
                messages.append(
                    {
                        "role": "user",
                        "content": "That was not valid JSON. Respond again with only a valid JSON object, no prose.",
                    }
                )
    raise LLMJSONError(f"LLM JSON parse failed: {last_err}")
