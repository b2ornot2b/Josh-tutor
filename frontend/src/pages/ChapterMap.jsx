import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import AppShell from "../components/AppShell.jsx";
import ConceptNode from "../components/ConceptNode.jsx";
import LoadingCarousel from "../components/LoadingCarousel.jsx";
import { get } from "../services/api.js";

export default function ChapterMap() {
  const { subject, chapter } = useParams();
  const [statuses, setStatuses] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const params = new URLSearchParams();
        if (subject) params.set("subject", subject);
        if (chapter) params.set("chapter", chapter);
        const data = await get(`/concept/status?${params}`);
        if (!cancelled) setStatuses(data);
      } catch (e) {
        if (!cancelled) setError(e.message || "Could not load concepts");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [subject, chapter]);

  const chapterTitle = statuses?.[0]?.chapter_title;
  const pdfUrl =
    subject && chapter
      ? `/api/pdf/file?subject=${subject}&book=${subject}&chapter=${chapter}`
      : null;

  return (
    <AppShell>
      <div className="flex flex-col gap-6 max-w-3xl">
        <nav className="text-sm text-muted">
          <Link to="/" className="hover:text-ink">← Home</Link>
          {subject && (
            <>
              <span className="mx-2">·</span>
              <Link to={`/subject/${subject}`} className="hover:text-ink">
                {subject[0].toUpperCase() + subject.slice(1)}
              </Link>
            </>
          )}
        </nav>

        <header className="flex flex-col gap-2">
          <div className="flex items-baseline justify-between gap-3 flex-wrap">
            <h1 className="font-semibold tracking-tight">
              {subject ? subject[0].toUpperCase() + subject.slice(1) : "All concepts"}
              {chapter && ` · Chapter ${chapter}`}
            </h1>
            {pdfUrl && (
              <a
                href={pdfUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 text-sm text-muted hover:text-ink"
                title="Open the original NCERT PDF in a new tab"
              >
                <span aria-hidden>📄</span>
                view PDF
              </a>
            )}
          </div>
          {chapterTitle && (
            <p className="text-muted">{chapterTitle}</p>
          )}
        </header>

        {error && <p className="text-muted">{error}</p>}

        {!statuses && !error && (
          <LoadingCarousel label="Loading your concept map…" />
        )}

        {statuses && statuses.length === 0 && (
          <div className="rounded-default bg-surface shadow-card p-6">
            <p className="mb-3">
              No concepts decomposed for this chapter yet. Rishi needs to read
              the chapter first.
            </p>
          </div>
        )}

        {statuses && statuses.length > 0 && (
          <ol className="flex flex-col gap-4 pt-2">
            {statuses.map((s, i) => (
              <ConceptNode
                key={s.concept_id}
                status={s}
                isLast={i === statuses.length - 1}
              />
            ))}
          </ol>
        )}
      </div>
    </AppShell>
  );
}
