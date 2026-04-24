"""Concept → lesson cards.

For a given concept_id, gather RAG passages for its chapter, ask the LLM to
produce a sequence of 4-7 lesson cards (explain / show / check / connect),
cache the result to disk.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from backend.app.config import settings
from backend.app.services import persona, rag, student
from backend.app.utils.json_llm import ask_json

_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "lesson.md"
_CACHE_DIR = Path(settings.VECTOR_DB_PATH).parent / "lessons"
_SAFE_ID_RE = re.compile(r"[^a-zA-Z0-9._-]")


def _load_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8").strip()


def _cache_path(concept_id: str) -> Path:
    safe = _SAFE_ID_RE.sub("_", concept_id)
    return _CACHE_DIR / f"{safe}.json"


async def _gather_passages(row, k: int = 8) -> list[rag.Passage]:
    queries = [row.title, row.summary or row.title, row.slug.replace("-", " ")]
    seen: dict[str, rag.Passage] = {}
    for q in queries:
        if not q:
            continue
        for p in rag.retrieve(q, subject=row.subject, chapter=row.chapter, k=k):
            key = f"{p.page}|{p.text[:80]}"
            seen.setdefault(key, p)
    return sorted(seen.values(), key=lambda p: p.page)[: k * 2]


def _validate_cards(data: Any) -> dict:
    if not isinstance(data, dict):
        raise ValueError("LLM response was not a JSON object")
    cards = data.get("cards")
    if not isinstance(cards, list) or not cards:
        raise ValueError("LLM response missing 'cards' array")
    allowed_types = {"explain", "show", "check", "connect"}
    clean: list[dict] = []
    for c in cards:
        if not isinstance(c, dict):
            continue
        ct = c.get("type")
        if ct not in allowed_types:
            continue
        card = {"type": ct, "title": (c.get("title") or "").strip()}
        if ct == "check":
            card["kind"] = c.get("kind", "short")
            card["question"] = (c.get("question") or "").strip()
            if "options" in c and isinstance(c["options"], list):
                card["options"] = [str(o) for o in c["options"]]
            card["answer"] = (c.get("answer") or "").strip()
            if c.get("feedback_correct"):
                card["feedback_correct"] = c["feedback_correct"]
            if c.get("feedback_wrong"):
                card["feedback_wrong"] = c["feedback_wrong"]
        else:
            card["body"] = (c.get("body") or "").strip()
            if c.get("math"):
                card["math"] = c["math"]
        clean.append(card)
    if not clean:
        raise ValueError("No valid cards after cleaning")
    data["cards"] = clean
    return data


async def generate_lesson(concept_id: str, *, force: bool = False) -> dict:
    path = _cache_path(concept_id)
    if path.exists() and not force:
        return json.loads(path.read_text(encoding="utf-8"))

    row = await student.get_concept(concept_id)
    if not row:
        raise ValueError(f"Unknown concept: {concept_id}")

    passages = await _gather_passages(row)
    rag_ctx = persona.RAGContext(
        subject=row.subject,
        chapter=row.chapter,
        chapter_title=row.chapter_title,
        passages=[{"page": p.page, "text": p.text} for p in passages],
    )
    system = persona.compose_system_prompt(
        rag=rag_ctx,
        task_hint=_load_prompt(),
    )
    user = (
        f"Generate the lesson for concept `{concept_id}`.\n"
        f"Concept: {row.title}\n"
        f"Summary: {row.summary or '(none)'}\n"
        f"Chapter: {row.chapter}"
        + (f" — {row.chapter_title}" if row.chapter_title else "")
        + f"\nSubject: {row.subject}\n\nReturn JSON only, per the format above."
    )

    raw = ask_json(system, user, temperature=0.5, max_tokens=2500, retries=1)
    data = _validate_cards(raw)
    data["concept_id"] = concept_id
    data["title"] = row.title

    _CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return data
