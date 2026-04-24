"""Weekly recap — a 2-4 sentence Rishi-voiced summary of the last ~7 days.

Cached per student per day in-memory. First request of the day triggers an
LLM call; subsequent requests hit the cache.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from backend.app.services import memory, persona, student
from backend.app.utils.json_llm import LLMJSONError, ask_json

_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "recap.md"


@dataclass(slots=True)
class Recap:
    text: str
    title_hint: str
    generated_on: str            # ISO date
    has_content: bool = True


# key: (student_id, YYYY-MM-DD) -> Recap
_cache: dict[tuple[int, str], Recap] = {}
_lock = asyncio.Lock()


def _load_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8").strip()


async def get_recap(
    student_id: int = student.DEFAULT_STUDENT_ID, *, force: bool = False
) -> Recap:
    today = date.today().isoformat()
    key = (student_id, today)

    if not force:
        async with _lock:
            hit = _cache.get(key)
        if hit is not None:
            return hit

    mem = await memory.build_memory(student_id)
    mem_block = memory.to_prompt_block(mem)
    if mem.is_empty() and mem.streak_days <= 0:
        recap = Recap(
            text="",
            title_hint="",
            generated_on=today,
            has_content=False,
        )
        async with _lock:
            _cache[key] = recap
        return recap

    system = persona.compose_system_prompt(
        memory_block=mem_block,
        task_hint=_load_prompt(),
    )
    user = (
        f"Write a weekly recap for {mem.student_name}. "
        "Use the memory above. JSON only, per the format."
    )
    try:
        data = await asyncio.to_thread(
            ask_json, system, user, temperature=0.7, max_tokens=500, retries=1
        )
    except (LLMJSONError, Exception):  # noqa: BLE001
        # Degrade gracefully — return a factual non-LLM fallback.
        text = _fallback_text(mem)
        recap = Recap(
            text=text,
            title_hint="Your week, briefly",
            generated_on=today,
            has_content=bool(text),
        )
        async with _lock:
            _cache[key] = recap
        return recap

    text = ""
    title_hint = "Your week, briefly"
    if isinstance(data, dict):
        text = str(data.get("text") or "").strip()
        title_hint = str(data.get("title_hint") or title_hint).strip()[:40]
    recap = Recap(
        text=text,
        title_hint=title_hint,
        generated_on=today,
        has_content=bool(text),
    )
    async with _lock:
        _cache[key] = recap
    return recap


def _fallback_text(mem: memory.StudentMemory) -> str:
    bits: list[str] = []
    if mem.recent_mastered:
        names = ", ".join(f.text.split(" (")[0] for f in mem.recent_mastered[:3])
        bits.append(f"You mastered {names}")
    if mem.recent_struggles:
        shaky = mem.recent_struggles[0].text.split(" —")[0]
        bits.append(f"still circling back on {shaky}")
    if mem.streak_days >= 3:
        bits.append(f"on a {mem.streak_days}-day streak")
    if not bits:
        return ""
    return "This week: " + "; ".join(bits) + "."


def reset_cache() -> None:
    _cache.clear()
