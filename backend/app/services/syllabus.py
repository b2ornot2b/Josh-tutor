"""Syllabus composer — one call gives the UI everything it needs to render
a subject's full tree (books → chapters → concepts) with mastery state.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from backend.app.services import pdf_parser, progression, student

MASTERY_PASS = 0.8

_SUBJECT_TITLES = {
    "math": "Math",
    "science": "Science",
    "sst": "Social Studies",
    "english": "English",
    "hindi": "Hindi",
    "cs": "Computer Science",
}

# Book display labels when a single subject has multiple texts.
_BOOK_LABELS = {
    "history": "History — Our Pasts III",
    "geography": "Geography — Resources and Development",
    "civics": "Civics — Social and Political Life III",
    "honeydew": "Honeydew",
    "it-so-happened": "It So Happened",
    "vasant": "Vasant — Bhag 3",
    "bharat-ki-khoj": "Bharat Ki Khoj",
    "durva": "Durva — Bhag 3",
    "science": "Science",
    "mathematics": "Mathematics",
}


@dataclass(slots=True)
class ConceptLite:
    id: str
    title: str
    slug: str
    order_index: int
    score: float
    attempts: int
    mastered: bool
    unlocked: bool


@dataclass(slots=True)
class ChapterNode:
    num: int | None
    title: str | None
    book: str
    book_title: str
    concept_count: int
    mastered_count: int
    in_progress_count: int
    pdf_url: str | None = None
    concepts: list[ConceptLite] = field(default_factory=list)

    @property
    def mastery_pct(self) -> float:
        return self.mastered_count / self.concept_count if self.concept_count else 0.0


@dataclass(slots=True)
class BookNode:
    slug: str
    title: str
    chapters: list[ChapterNode] = field(default_factory=list)


@dataclass(slots=True)
class SubjectNode:
    slug: str
    title: str
    books: list[BookNode] = field(default_factory=list)
    chapter_count: int = 0
    pdf_count: int = 0
    concept_count: int = 0
    mastered_count: int = 0
    in_progress_count: int = 0

    @property
    def mastery_pct(self) -> float:
        return self.mastered_count / self.concept_count if self.concept_count else 0.0


async def build_subject(
    subject_slug: str, student_id: int = student.DEFAULT_STUDENT_ID
) -> SubjectNode:
    # PDF shape per subject — source of truth for chapters that exist on disk.
    pdfs = [p for p in pdf_parser.discover_pdfs() if p.subject == subject_slug]

    # Group PDFs by book, then sort by chapter number within the book.
    by_book: dict[str, list] = {}
    for p in pdfs:
        by_book.setdefault(p.book, []).append(p)
    for bk in by_book.values():
        bk.sort(key=lambda p: (p.chapter if p.chapter is not None else 0))

    # All concept statuses for this subject in one pass.
    statuses = await progression.evaluate(student_id, subject=subject_slug)
    status_by_id = {s.concept_id: s for s in statuses}

    # Concept rows don't carry a "book" column today. For single-book subjects
    # every concept is in that book. Multi-book subjects (SST / English / Hindi)
    # currently can't attribute — concepts will appear under the FIRST book
    # matching the chapter number, which is the best we can do until the
    # decomposer is book-aware.
    all_concepts = await student.list_concepts(subject=subject_slug)
    concepts_by_chapter: dict[int | None, list] = {}
    for c in all_concepts:
        concepts_by_chapter.setdefault(c.chapter, []).append(c)
    consumed: set[int] = set()

    subj_node = SubjectNode(
        slug=subject_slug,
        title=_SUBJECT_TITLES.get(subject_slug, subject_slug.title()),
        pdf_count=len(pdfs),
    )

    for book_slug, pdfs_in_book in sorted(by_book.items()):
        book_node = BookNode(
            slug=book_slug,
            title=_BOOK_LABELS.get(book_slug, book_slug.replace("-", " ").title()),
        )
        for pdf in pdfs_in_book:
            # Assign a chapter's concepts to the FIRST book that has that
            # chapter number (so multi-book subjects don't duplicate).
            concepts_here: list = []
            if pdf.chapter is not None and pdf.chapter not in consumed:
                concepts_here = concepts_by_chapter.get(pdf.chapter, [])
                if concepts_here:
                    consumed.add(pdf.chapter)
            concept_lites: list[ConceptLite] = []
            for c in concepts_here:
                st = status_by_id.get(c.id)
                concept_lites.append(
                    ConceptLite(
                        id=c.id,
                        title=c.title,
                        slug=c.slug,
                        order_index=c.order_index,
                        score=st.score if st else 0.0,
                        attempts=st.attempts if st else 0,
                        mastered=bool(st.mastered) if st else False,
                        unlocked=bool(st.unlocked) if st else True,
                    )
                )
            concept_lites.sort(key=lambda c: c.order_index)
            mastered = sum(1 for c in concept_lites if c.mastered)
            in_progress = sum(
                1 for c in concept_lites if not c.mastered and c.attempts > 0
            )
            # Prefer a decomposer-sourced title; else heuristic from the PDF.
            decomposed_title = next(
                (c.chapter_title for c in concepts_here if getattr(c, "chapter_title", None)),
                None,
            )
            pdf_title = pdf_parser.extract_chapter_title(str(pdf.path))
            ch_title = decomposed_title or pdf_title
            pdf_url = (
                f"/api/pdf/file?subject={subject_slug}"
                f"&book={book_slug}"
                + (f"&chapter={pdf.chapter}" if pdf.chapter is not None else "")
            )
            ch_node = ChapterNode(
                num=pdf.chapter,
                title=ch_title,
                book=book_slug,
                book_title=book_node.title,
                concept_count=len(concept_lites),
                mastered_count=mastered,
                in_progress_count=in_progress,
                pdf_url=pdf_url,
                concepts=concept_lites,
            )
            book_node.chapters.append(ch_node)

            subj_node.concept_count += len(concept_lites)
            subj_node.mastered_count += mastered
            subj_node.in_progress_count += in_progress
        subj_node.books.append(book_node)

    subj_node.chapter_count = sum(len(b.chapters) for b in subj_node.books)
    return subj_node


async def build_overview(
    student_id: int = student.DEFAULT_STUDENT_ID,
) -> list[SubjectNode]:
    """Lightweight version: stats per subject, no concept lists."""
    out: list[SubjectNode] = []
    for slug in sorted(_SUBJECT_TITLES):
        full = await build_subject(slug, student_id)
        # Strip concept lists to keep the overview small.
        for book in full.books:
            for ch in book.chapters:
                ch.concepts = []
        out.append(full)
    return out


def as_dict(node) -> dict:
    return asdict(node)
