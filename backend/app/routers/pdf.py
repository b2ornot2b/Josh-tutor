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

from fastapi import APIRouter, Depends, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from backend.app.config import settings
from backend.app.services import pdf_parser, rag
from backend.app.utils.auth_optional import current_identity

router = APIRouter(prefix="/pdf", tags=["pdf"])

PDF_ROOT = Path(settings.PDF_STORAGE_PATH).resolve()
_SLUG_RE = re.compile(r"[^a-z0-9-]+")
# Strict validator for path components — alphanumerics and single hyphens only.
# Rejects "..", "/", leading dots, anything exotic.
_SAFE_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,64}$")


def _slugify(s: str) -> str:
    return _SLUG_RE.sub("-", s.strip().lower()).strip("-") or "untitled"


def _validate_slug(value: str, field: str) -> str:
    v = (value or "").strip().lower()
    if not _SAFE_SLUG_RE.match(v):
        raise HTTPException(400, f"Invalid {field}")
    return v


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


@router.get("/file")
async def serve_pdf(
    subject: str = Query(..., min_length=1),
    book: str = Query(..., min_length=1),
    chapter: int | None = Query(None, ge=1, le=200),
    identity: dict = Depends(current_identity),
) -> FileResponse:
    """Serve the raw NCERT PDF for a given chapter (inline in the browser)."""
    subject_v = _validate_slug(subject, "subject")
    book_v = _validate_slug(book, "book")
    base = PDF_ROOT / subject_v / book_v
    if chapter is not None:
        target = base / f"{chapter:02d}.pdf"
    else:
        target = PDF_ROOT / subject_v / f"{book_v}.pdf"

    # Defence: ensure the resolved path is still under PDF_ROOT (guards
    # against symlinks or any future slug expansion).
    try:
        resolved = target.resolve(strict=True)
    except FileNotFoundError:
        raise HTTPException(404, "PDF not found")
    if PDF_ROOT not in resolved.parents and resolved != PDF_ROOT:
        raise HTTPException(400, "Invalid path")

    filename = f"{subject_v}-{book_v}"
    if chapter is not None:
        filename += f"-ch{chapter:02d}"
    filename += ".pdf"
    return FileResponse(
        path=str(resolved),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{filename}"',
            "Cache-Control": "public, max-age=3600",
        },
    )
