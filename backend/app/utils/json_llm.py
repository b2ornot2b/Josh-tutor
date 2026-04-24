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

# Common LLM JSON malformations we can safely repair:
#   - Trailing commas before } or ]         →  drop the comma
#   - Smart quotes around strings           →  replace with "
#   - Unfinished trailing array/object      →  close the bracket
_TRAILING_COMMA_RE = re.compile(r",(\s*[}\]])")
_SMART_QUOTES = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'"})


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


def _repair(text: str) -> str:
    """Apply light repairs to common LLM JSON mistakes.

    Order matters:
      1. Normalise smart quotes (models sometimes slip these in)
      2. Strip trailing commas before } or ]
      3. Balance open brackets by appending closers in LIFO order
    """
    t = text.translate(_SMART_QUOTES)
    t = _TRAILING_COMMA_RE.sub(r"\1", t)

    # Simple bracket balancer that respects strings. Walks the whole text so
    # it doesn't get fooled by a `"}"` inside a value.
    stack: list[str] = []
    in_string = False
    escape = False
    for ch in t:
        if escape:
            escape = False
            continue
        if ch == "\\":
            escape = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch in "{[":
            stack.append(ch)
        elif ch in "}]":
            if stack and ((stack[-1] == "{" and ch == "}") or (stack[-1] == "[" and ch == "]")):
                stack.pop()
    # Close a dangling string first (rare), then unclosed brackets.
    if in_string:
        t += '"'
    while stack:
        t += "}" if stack.pop() == "{" else "]"
    return t


def parse_json(text: str) -> Any:
    block = _extract_json_block(text)
    try:
        return json.loads(block)
    except json.JSONDecodeError:
        # Try to repair common LLM malformations before giving up.
        repaired = _repair(block)
        if repaired != block:
            return json.loads(repaired)
        raise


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
