"""PDF → chunk pipeline.

Walks `backend/data/pdfs/<subject>/<book-slug>/<NN>.pdf` (or flat
`backend/data/pdfs/<subject>/<book-slug>.pdf` for bundled books), extracts per-page
text with PyMuPDF, and emits overlapping chunks with metadata ready for embedding.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import fitz  # PyMuPDF

from backend.app.config import settings

PDF_ROOT = Path(settings.PDF_STORAGE_PATH).resolve()

# Chunking defaults — ~800 chars is ~200 tokens for Gemma; 100-char overlap keeps
# sentence boundaries from dropping mid-chunk.
CHUNK_CHARS = 800
CHUNK_OVERLAP = 100


# ---------------------------------------------------------------------------
# Domain types
# ---------------------------------------------------------------------------
@dataclass(slots=True)
class PdfPath:
    subject: str
    book: str             # e.g. 'science' or 'honeydew'
    chapter: int | None   # chapter number if per-chapter file; None for bundled book
    path: Path

    @property
    def stable_id_prefix(self) -> str:
        base = f"{self.subject}.{self.book}"
        if self.chapter is not None:
            base += f".ch{self.chapter:02d}"
        return base


@dataclass(slots=True)
class Chunk:
    id: str                   # e.g. 'science.science.ch03.p005.c002'
    subject: str
    book: str
    chapter: int | None
    page: int                 # 1-indexed
    index: int                # chunk index within page
    text: str
    meta: dict = field(default_factory=dict)  # ChromaDB-safe scalars only


# ---------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------
_CHAPTER_NUM_RE = re.compile(r"^(\d{1,3})(?:[_-].*)?$")


def discover_pdfs(root: Path | None = None) -> list[PdfPath]:
    """Walk the PDF tree and return every (subject, book, chapter?, path) tuple."""
    root = (root or PDF_ROOT).resolve()
    if not root.exists():
        return []
    out: list[PdfPath] = []
    for subject_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        subject = subject_dir.name
        for book_entry in sorted(subject_dir.iterdir()):
            if book_entry.is_dir():
                # per-chapter: <subject>/<book>/<NN>.pdf
                book = book_entry.name
                for pdf in sorted(book_entry.glob("*.pdf")):
                    chapter = _parse_chapter_number(pdf.stem)
                    out.append(
                        PdfPath(subject=subject, book=book, chapter=chapter, path=pdf)
                    )
            elif book_entry.is_file() and book_entry.suffix.lower() == ".pdf":
                # bundled book: <subject>/<book>.pdf
                out.append(
                    PdfPath(
                        subject=subject,
                        book=book_entry.stem,
                        chapter=None,
                        path=book_entry,
                    )
                )
    return out


def _parse_chapter_number(stem: str) -> int | None:
    m = _CHAPTER_NUM_RE.match(stem)
    return int(m.group(1)) if m else None


# ---------------------------------------------------------------------------
# Extraction + chunking
# ---------------------------------------------------------------------------
def extract_pages(path: Path) -> list[tuple[int, str]]:
    """Return [(page_number_1_indexed, text), ...] for every page."""
    pages: list[tuple[int, str]] = []
    with fitz.open(path) as doc:
        for i, page in enumerate(doc, start=1):
            text = page.get_text("text") or ""
            text = _clean(text)
            if text:
                pages.append((i, text))
    return pages


def _clean(text: str) -> str:
    text = text.replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# ---------------------------------------------------------------------------
# Chapter-title heuristic
# ---------------------------------------------------------------------------
_TITLE_SKIP_PATTERNS = (
    re.compile(r"^chapter\b", re.IGNORECASE),
    re.compile(r"^\d+$"),
    re.compile(r"^[A-Z][A-Z]\d*$"),  # fragment like "CH", "CH01"
)


def _looks_like_title(line: str) -> bool:
    s = line.strip()
    if not s or len(s) < 3 or len(s) > 80:
        return False
    if not any(c.isalpha() for c in s):
        return False
    if any(rx.match(s) for rx in _TITLE_SKIP_PATTERNS):
        return False
    # Mostly-uppercase heuristic — NCERT chapter titles are usually fully caps,
    # sometimes mixed-case but short.
    letters = [c for c in s if c.isalpha()]
    if not letters:
        return False
    upper_ratio = sum(1 for c in letters if c.isupper()) / len(letters)
    return upper_ratio >= 0.7


@lru_cache(maxsize=256)
def extract_chapter_title(path_str: str) -> str | None:
    """Read page 1 of the PDF and guess the chapter title.

    Cached by absolute path string. Return a Title-Cased string or None.
    """
    try:
        with fitz.open(path_str) as doc:
            if not doc.page_count:
                return None
            first = doc[0].get_text("text") or ""
    except Exception:  # noqa: BLE001
        return None
    candidates: list[str] = []
    seen: set[str] = set()
    for raw in first.splitlines():
        line = raw.strip()
        if _looks_like_title(line):
            key = line.lower()
            if key in seen:
                continue
            seen.add(key)
            candidates.append(line)
        if len(candidates) >= 3:
            break
    if not candidates:
        return None
    # Pick the longest candidate — that's typically the full chapter title.
    # (NCERT pages often have header + title; after dedup, the title wins.)
    best = max(candidates, key=len)
    # Some titles wrap across two very-short all-caps lines. If the longest
    # is short and the next candidate doesn't repeat it, join them.
    if len(candidates) > 1 and len(best) < 25:
        other = next(
            (c for c in candidates if c.lower() not in best.lower()
             and best.lower() not in c.lower()),
            None,
        )
        if other:
            joined = f"{best} {other}".strip()
            if len(joined) <= 80:
                best = joined
    return best.title().replace("'S", "'s")


def chunk_page_text(
    text: str, *, chunk_chars: int = CHUNK_CHARS, overlap: int = CHUNK_OVERLAP
) -> list[str]:
    if len(text) <= chunk_chars:
        return [text] if text.strip() else []
    chunks: list[str] = []
    start = 0
    n = len(text)
    while start < n:
        end = min(n, start + chunk_chars)
        if end < n:
            ws = text.rfind(" ", start, end)
            if ws != -1 and ws > start + chunk_chars // 2:
                end = ws
        chunks.append(text[start:end].strip())
        if end >= n:
            break
        start = max(0, end - overlap)
    return [c for c in chunks if c]


def chunks_for(pdf: PdfPath) -> Iterator[Chunk]:
    pages = extract_pages(pdf.path)
    for page_no, page_text in pages:
        for i, piece in enumerate(chunk_page_text(page_text)):
            cid = f"{pdf.stable_id_prefix}.p{page_no:03d}.c{i:03d}"
            yield Chunk(
                id=cid,
                subject=pdf.subject,
                book=pdf.book,
                chapter=pdf.chapter,
                page=page_no,
                index=i,
                text=piece,
                meta={
                    "subject": pdf.subject,
                    "book": pdf.book,
                    "chapter": pdf.chapter if pdf.chapter is not None else -1,
                    "page": page_no,
                    "source": str(pdf.path.relative_to(PDF_ROOT)),
                },
            )


def ingest_stats(root: Path | None = None) -> dict[str, int]:
    pdfs = discover_pdfs(root)
    by_subject: dict[str, int] = {}
    for p in pdfs:
        by_subject[p.subject] = by_subject.get(p.subject, 0) + 1
    return by_subject
