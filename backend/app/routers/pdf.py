"""PDF ingestion router.

POST /api/pdf/ingest        — upload a single PDF (multipart file + subject)
POST /api/pdf/ingest-all    — walk backend/data/pdfs and ingest everything
GET  /api/pdf/stats         — per-subject chunk counts (what's in the vector DB)
"""

from __future__ import annotations

import asyncio
import re
import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from pydantic import BaseModel

from backend.app.config import settings
from backend.app.services import pdf_parser, rag
from backend.app.utils.auth_optional import current_identity

router = APIRouter(prefix="/pdf", tags=["pdf"])

PDF_ROOT = Path(settings.PDF_STORAGE_PATH).resolve()
_SLUG_RE = re.compile(r"[^a-z0-9-]+")


def _slugify(s: str) -> str:
    return _SLUG_RE.sub("-", s.strip().lower()).strip("-") or "untitled"


class IngestOneResponse(BaseModel):
    subject: str
    book: str
    chapter: int | None
    pages_extracted: int
    chunks_written: int
    path: str


class IngestAllResponse(BaseModel):
    pdfs_found: int
    chunks_written: int
    by_subject: dict[str, int]


class StatsResponse(BaseModel):
    chunks_by_subject: dict[str, int]
    pdfs_by_subject: dict[str, int]


@router.post("/ingest", response_model=IngestOneResponse)
async def ingest_one(
    file: UploadFile,
    subject: str = Form(...),
    book: str | None = Form(None),
    chapter: int | None = Form(None),
    identity: dict = Depends(current_identity),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "File must be a .pdf")

    subject_slug = _slugify(subject)
    book_slug = _slugify(book or Path(file.filename).stem)
    target_dir = PDF_ROOT / subject_slug / book_slug
    target_dir.mkdir(parents=True, exist_ok=True)
    target_name = f"{chapter:02d}.pdf" if chapter is not None else f"{book_slug}.pdf"
    target = target_dir / target_name

    with target.open("wb") as f:
        shutil.copyfileobj(file.file, f)

    pdf = pdf_parser.PdfPath(
        subject=subject_slug, book=book_slug, chapter=chapter, path=target
    )
    chunks = list(pdf_parser.chunks_for(pdf))
    pages = len({c.page for c in chunks})
    # Run embedding in a thread — sentence-transformers is CPU-bound and blocks the event loop.
    written = await asyncio.to_thread(rag.ingest_chunks, chunks)
    return IngestOneResponse(
        subject=subject_slug,
        book=book_slug,
        chapter=chapter,
        pages_extracted=pages,
        chunks_written=written,
        path=str(target.relative_to(PDF_ROOT.parent.parent)),
    )


@router.post("/ingest-all", response_model=IngestAllResponse)
async def ingest_all(identity: dict = Depends(current_identity)):
    pdfs = pdf_parser.discover_pdfs()
    if not pdfs:
        return IngestAllResponse(pdfs_found=0, chunks_written=0, by_subject={})
    all_chunks = []
    for pdf in pdfs:
        all_chunks.extend(pdf_parser.chunks_for(pdf))
    written = await asyncio.to_thread(rag.ingest_chunks, all_chunks)
    by_subject: dict[str, int] = {}
    for c in all_chunks:
        by_subject[c.subject] = by_subject.get(c.subject, 0) + 1
    return IngestAllResponse(
        pdfs_found=len(pdfs), chunks_written=written, by_subject=by_subject
    )


@router.get("/stats", response_model=StatsResponse)
async def stats(identity: dict = Depends(current_identity)):
    return StatsResponse(
        chunks_by_subject=rag.subject_stats(),
        pdfs_by_subject=pdf_parser.ingest_stats(),
    )
