"""Chapter → concepts decomposition.

For a given (subject, chapter), retrieve a representative sample of passages
from the RAG store, ask the LLM to split them into 4-10 atomic concepts, and
upsert the result into the `concepts` table.
"""

from __future__ import annotations

import re
from pathlib import Path

from backend.app.models.student import ConceptRow
from backend.app.services import rag, student
from backend.app.utils.json_llm import ask_json

_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "concept.md"
_SLUG_RE = re.compile(r"[^a-z0-9-]+")


def _load_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8").strip()


def _chapter_sample(subject: str, chapter: int, *, max_passages: int = 30) -> list[rag.Passage]:
    """Grab a representative sample of chunks for the chapter.

    We can't retrieve "all chunks" via Chroma's query API without a query vector,
    so we use a handful of generic curriculum-prompt queries to pull a varied sample.
    """
    seed_queries = [
        "introduction overview main idea",
        "example worked problem",
        "definition explanation key term",
        "application real-world use",
        "summary key points chapter end",
    ]
    seen: dict[str, rag.Passage] = {}
    per_query = max(3, max_passages // len(seed_queries))
    for q in seed_queries:
        for p in rag.retrieve(q, subject=subject, chapter=chapter, k=per_query):
            key = f"{p.book}|{p.page}|{p.text[:80]}"
            seen.setdefault(key, p)
            if len(seen) >= max_passages:
                break
        if len(seen) >= max_passages:
            break
    return sorted(seen.values(), key=lambda p: p.page)


def _slugify(s: str) -> str:
    return _SLUG_RE.sub("-", s.strip().lower()).strip("-") or "concept"


async def decompose_chapter(subject: str, chapter: int) -> list[ConceptRow]:
    passages = _chapter_sample(subject, chapter)
    if not passages:
        raise ValueError(
            f"No ingested chunks for subject={subject!r} chapter={chapter}. "
            "Run /api/pdf/ingest-all first."
        )

    system = _load_prompt()
    user_lines = [
        f"Subject: {subject}",
        f"Chapter: {chapter}",
        "",
        "## Passages from the chapter",
        "",
    ]
    for p in passages:
        user_lines.append(f"(p. {p.page})")
        user_lines.append(p.text.strip())
        user_lines.append("")
    user = "\n".join(user_lines)

    data = ask_json(system, user, temperature=0.3, max_tokens=2500)
    concepts = data.get("concepts", []) if isinstance(data, dict) else []
    if not concepts:
        raise ValueError("LLM returned no concepts")

    # Chapter title: pick the first common heading on page 1, or fall back to a generic.
    chapter_title = _guess_chapter_title(passages)

    rows: list[ConceptRow] = []
    for idx, c in enumerate(concepts):
        slug = _slugify(c.get("slug") or c.get("title") or f"concept-{idx + 1}")
        cid = f"{subject}.ch{chapter:02d}.{slug}"
        prereqs = [
            f"{subject}.ch{chapter:02d}.{_slugify(p)}"
            for p in (c.get("prerequisites") or [])
        ]
        rows.append(
            ConceptRow(
                id=cid,
                subject=subject,
                chapter=chapter,
                chapter_title=chapter_title,
                slug=slug,
                title=c.get("title") or slug.replace("-", " ").title(),
                summary=c.get("summary"),
                prerequisites=prereqs,
                order_index=idx,
            )
        )
    await student.upsert_concepts(rows)
    return rows


def _guess_chapter_title(passages: list[rag.Passage]) -> str | None:
    """Heuristic — first line of the earliest page, if it's UPPERCASE and short."""
    if not passages:
        return None
    first = min(passages, key=lambda p: p.page)
    for line in first.text.splitlines():
        line = line.strip()
        if 3 <= len(line) <= 60 and line == line.upper() and any(c.isalpha() for c in line):
            return line.title()
    return None
