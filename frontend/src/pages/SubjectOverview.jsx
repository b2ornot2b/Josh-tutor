import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import AppShell from "../components/AppShell.jsx";
import KnowledgeGarden from "../components/KnowledgeGarden.jsx";
import LoadingCarousel from "../components/LoadingCarousel.jsx";
import { get, post } from "../services/api.js";

function ChapterCard({ chapter, book, subject }) {
  const pct = chapter.concept_count
    ? Math.round((chapter.mastered_count / chapter.concept_count) * 100)
    : null;
  return (
    <div className="rounded-default bg-surface shadow-card p-4 flex flex-col gap-2 hover:shadow-md transition-shadow">
      <div className="flex items-baseline justify-between gap-2">
        <Link
          to={`/subject/${subject}/ch/${chapter.num}`}
          className="font-medium hover:text-accent flex-1 min-w-0"
        >
          <span className="text-muted">Chapter {chapter.num}</span>
          {chapter.title ? ` · ${chapter.title}` : ""}
        </Link>
        <span className="text-xs text-muted shrink-0">
          {chapter.concept_count
            ? `${chapter.mastered_count}/${chapter.concept_count}`
            : "not yet decomposed"}
        </span>
      </div>
      <div className="h-1.5 w-full rounded-full bg-bg overflow-hidden">
        <div
          className="h-full bg-accent transition-[width]"
          style={{ width: `${pct ?? 0}%` }}
        />
      </div>
      <div className="flex items-center justify-between text-xs text-muted pt-1">
        <Link
          to={`/subject/${subject}/ch/${chapter.num}`}
          className="hover:text-ink"
        >
          {chapter.concept_count ? "open chapter map" : "open chapter"} →
        </Link>
        {chapter.pdf_url && (
          <Link
            to={`/pdf/${subject}/${book}/${chapter.num}`}
            className="inline-flex items-center gap-1 hover:text-ink"
            title="Open the PDF here in the app"
          >
            <span aria-hidden>📄</span>
            view PDF
          </Link>
        )}
      </div>
    </div>
  );
}

export default function SubjectOverview() {
  const { subject } = useParams();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [decomposing, setDecomposing] = useState(null); // chapter number

  const load = async () => {
    try {
      const d = await get(`/syllabus/${subject}`);
      setData(d);
    } catch (e) {
      setError(e.message || "Could not load subject");
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [subject]);

  const decompose = async (chapterNum) => {
    setDecomposing(chapterNum);
    try {
      await post("/concept/decompose", { subject, chapter: chapterNum });
      await load();
    } catch (e) {
      setError(e.message || "decompose failed");
    } finally {
      setDecomposing(null);
    }
  };

  const needsDecomposition = data
    ? data.books.flatMap((b) =>
        b.chapters.filter((ch) => ch.concept_count === 0).map((ch) => ({
          book: b.slug,
          num: ch.num,
        })),
      )
    : [];

  const pct = data?.concept_count
    ? Math.round((data.mastered_count / data.concept_count) * 100)
    : 0;

  return (
    <AppShell>
      <div className="flex flex-col gap-6">
        <nav className="text-sm text-muted">
          <Link to="/" className="hover:text-ink">← Home</Link>
          <span className="mx-2">·</span>
          <Link to="/syllabus" className="hover:text-ink">All subjects</Link>
        </nav>

        <header className="flex flex-col gap-1">
          <h1 className="font-semibold tracking-tight">
            {data ? data.title : subject}
          </h1>
          {data && (
            <p className="text-muted">
              {data.chapter_count} chapter{data.chapter_count === 1 ? "" : "s"} ·{" "}
              {data.concept_count
                ? `${data.mastered_count}/${data.concept_count} concepts mastered (${pct}%)`
                : "concepts not yet decomposed"}
            </p>
          )}
        </header>

        {error && (
          <p className="rounded-default bg-surface shadow-card p-4 text-muted">
            {error}
          </p>
        )}

        {!data && !error && (
          <LoadingCarousel label="Loading syllabus…" />
        )}

        {data && (
          <>
            {/* Knowledge garden */}
            <section className="rounded-default bg-surface shadow-card p-5 md:p-6 flex flex-col gap-4">
              <header className="flex items-baseline justify-between gap-3">
                <h2 className="text-h2 font-semibold tracking-tight">
                  Knowledge garden
                </h2>
                <span className="text-xs text-muted">
                  click any square to jump into that concept
                </span>
              </header>
              <KnowledgeGarden books={data.books} subject={subject} />
            </section>

            {/* Chapter cards */}
            <section className="flex flex-col gap-3">
              <h2 className="text-h2 font-semibold tracking-tight">Chapters</h2>
              {data.books.map((book) => (
                <div key={book.slug} className="flex flex-col gap-3">
                  {data.books.length > 1 && (
                    <h3 className="text-sm uppercase tracking-wide text-muted">
                      {book.title}
                    </h3>
                  )}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {book.chapters.map((ch) => (
                      <ChapterCard
                        key={`${book.slug}-${ch.num}`}
                        chapter={ch}
                        book={book.slug}
                        subject={subject}
                      />
                    ))}
                  </div>
                </div>
              ))}
            </section>

            {/* Decompose prompt */}
            {needsDecomposition.length > 0 && (
              <section className="rounded-default bg-highlight/10 border border-highlight/30 p-4 flex flex-col gap-3">
                <h3 className="font-medium">
                  {needsDecomposition.length} chapter{needsDecomposition.length === 1 ? "" : "s"} not yet decomposed
                </h3>
                <p className="text-sm text-muted">
                  Rishi needs to read a chapter once to split it into concepts.
                  This takes ~15 seconds per chapter.
                </p>
                <div className="flex flex-wrap gap-2">
                  {needsDecomposition.slice(0, 6).map((c) => (
                    <button
                      key={`${c.book}-${c.num}`}
                      type="button"
                      onClick={() => decompose(c.num)}
                      disabled={decomposing === c.num}
                      className="min-h-touch rounded-default bg-accent text-white px-3 py-1.5 text-sm disabled:opacity-50"
                    >
                      {decomposing === c.num ? "Decomposing…" : `Decompose Ch ${c.num}`}
                    </button>
                  ))}
                </div>
              </section>
            )}
          </>
        )}
      </div>
    </AppShell>
  );
}
