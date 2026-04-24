"""Rishi persona composition.

Single source of truth for system prompts. Every LLM call in Josh Tutor should compose
its system prompt via `compose_system_prompt` rather than hand-rolling one.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
RISHI_MD = PROMPTS_DIR / "rishi.md"


@lru_cache(maxsize=1)
def persona_body() -> str:
    """The canonical Rishi persona text, loaded once and cached."""
    return RISHI_MD.read_text(encoding="utf-8").strip()


@dataclass(slots=True)
class RAGContext:
    subject: str | None = None
    chapter: int | None = None
    chapter_title: str | None = None
    passages: list[dict] | None = None  # [{"page": int, "text": str}, ...]

    def to_prompt_block(self) -> str:
        if not self.passages:
            return ""
        header_bits: list[str] = []
        if self.subject:
            header_bits.append(f"Subject: {self.subject.title()}")
        if self.chapter is not None:
            bit = f"Chapter {self.chapter}"
            if self.chapter_title:
                bit += f" — {self.chapter_title}"
            header_bits.append(bit)
        header = " · ".join(header_bits) if header_bits else "Textbook context"
        lines = [f"## {header}", ""]
        for p in self.passages:
            page = p.get("page")
            text = p.get("text", "").strip()
            if not text:
                continue
            lines.append(f"(p. {page})" if page is not None else "(passage)")
            lines.append(text)
            lines.append("")
        return "\n".join(lines).rstrip()


@dataclass(slots=True)
class StudentContext:
    name: str = "Joshua"
    streak_days: int = 0
    recent_struggles: list[str] | None = None  # concept slugs

    def to_prompt_block(self) -> str:
        parts = [f"The student you are helping is named **{self.name}**."]
        if self.streak_days > 0:
            parts.append(
                f"{self.name} is on a {self.streak_days}-day streak — acknowledge warmly."
            )
        if self.recent_struggles:
            struggles = ", ".join(self.recent_struggles[:3])
            parts.append(
                f"Recently shaky on: {struggles}. Gently connect when natural, don't dwell."
            )
        return "\n".join(parts)


def compose_system_prompt(
    *,
    rag: RAGContext | None = None,
    student: StudentContext | None = None,
    memory_block: str | None = None,
    task_hint: str | None = None,
) -> str:
    """Compose the system prompt for an LLM call.

    Order: persona → student context → memory → RAG context → per-task hint.

    `memory_block` is a rendered string from services.memory.to_prompt_block —
    kept here as a plain string to avoid a circular import.
    """
    sections: list[str] = [persona_body()]

    if student is not None:
        student_block = student.to_prompt_block()
        if student_block:
            sections.append("---\n\n# Student\n\n" + student_block)

    if memory_block:
        sections.append(
            "---\n\n# What you remember about this student (use lightly)\n\n"
            + memory_block.strip()
        )

    if rag is not None:
        rag_block = rag.to_prompt_block()
        if rag_block:
            sections.append("---\n\n# Textbook context (ground your answer in this)\n\n" + rag_block)

    if task_hint:
        sections.append("---\n\n# For this reply\n\n" + task_hint.strip())

    return "\n\n".join(sections)
