"""Catalog endpoints — what subjects + chapters have been ingested.

Derived from the PDF tree on disk (authoritative source is
`backend/data/pdfs/`). Cheap; does not hit the vector DB.
"""

from __future__ import annotations

from collections import defaultdict

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from backend.app.services import pdf_parser, rag
from backend.app.utils.auth_optional import current_identity

router = APIRouter(tags=["catalog"])

_SUBJECT_DISPLAY = {
    "math": "Math",
    "science": "Science",
    "sst": "Social Studies",
    "english": "English",
    "hindi": "Hindi",
    "cs": "Computer Science",
}


class ChapterOut(BaseModel):
    num: int | None
    title: str | None = None
    book: str
    pages: int | None = None


class SubjectOut(BaseModel):
    slug: str
    title: str
    chapters: list[ChapterOut]
    chapter_count: int
    indexed_chunks: int


@router.get("/subjects", response_model=list[SubjectOut])
async def list_subjects(identity: dict = Depends(current_identity)) -> list[SubjectOut]:
    pdfs = pdf_parser.discover_pdfs()
    chunk_counts = rag.subject_stats()

    grouped: dict[str, list[pdf_parser.PdfPath]] = defaultdict(list)
    for p in pdfs:
        grouped[p.subject].append(p)

    out: list[SubjectOut] = []
    for slug in sorted(_SUBJECT_DISPLAY) if not grouped else sorted(set(grouped) | set(_SUBJECT_DISPLAY)):
        paths = grouped.get(slug, [])
        chapters = [
            ChapterOut(num=p.chapter, book=p.book, title=None, pages=None)
            for p in paths
        ]
        chapters.sort(key=lambda c: (c.book, c.num if c.num is not None else 0))
        out.append(
            SubjectOut(
                slug=slug,
                title=_SUBJECT_DISPLAY.get(slug, slug.title()),
                chapters=chapters,
                chapter_count=len(chapters),
                indexed_chunks=chunk_counts.get(slug, 0),
            )
        )
    return out


@router.get("/subjects/{slug}/chapters", response_model=list[ChapterOut])
async def list_chapters(
    slug: str, identity: dict = Depends(current_identity)
) -> list[ChapterOut]:
    pdfs = [p for p in pdf_parser.discover_pdfs() if p.subject == slug]
    chapters = [
        ChapterOut(num=p.chapter, book=p.book, title=None, pages=None) for p in pdfs
    ]
    chapters.sort(key=lambda c: (c.book, c.num if c.num is not None else 0))
    return chapters
