import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import AppShell from "../components/AppShell.jsx";
import LoadingCarousel from "../components/LoadingCarousel.jsx";
import { get } from "../services/api.js";

function MiniGardenStrip({ subject }) {
  // Show one row of dots — total concept count up to 60 (placeholder dots if
  // there are fewer decomposed).
  const concepts = subject.books
    ? subject.books.flatMap((b) => b.chapters.flatMap((ch) => ch.concepts || []))
    : [];
  const placeholders = Math.max(0, 12 - concepts.length);
  const cls = (c) =>
    c.mastered
      ? "bg-accent"
      : c.attempts > 0
        ? "bg-highlight"
        : c.unlocked
          ? "bg-surface border border-accent"
          : "bg-muted/20";
  return (
    <div className="flex flex-wrap gap-1">
      {concepts.slice(0, 60).map((c) => (
        <span
          key={c.id}
          title={c.title}
          className={["w-3 h-3 rounded-[3px]", cls(c)].join(" ")}
        />
      ))}
      {Array.from({ length: placeholders }).map((_, i) => (
        <span
          key={`ph-${i}`}
          className="w-3 h-3 rounded-[3px] border border-dashed border-muted/30"
        />
      ))}
    </div>
  );
}

function SubjectCard({ subject }) {
  const pct = subject.concept_count
    ? Math.round((subject.mastered_count / subject.concept_count) * 100)
    : 0;
  const ready = subject.pdf_count > 0;
  return (
    <Link
      to={`/subject/${subject.slug}`}
      className={[
        "rounded-default bg-surface shadow-card p-5 flex flex-col gap-3 hover:shadow-md transition-shadow",
        !ready ? "opacity-60" : "",
      ].join(" ")}
    >
      <div className="flex items-baseline justify-between gap-3">
        <h3 className="text-h2 font-semibold tracking-tight">
          {subject.title}
        </h3>
        <span className="text-xs text-muted">
          {subject.chapter_count
            ? `${subject.chapter_count} chapter${subject.chapter_count === 1 ? "" : "s"}`
            : "not ingested"}
        </span>
      </div>

      {ready && subject.concept_count > 0 && (
        <>
          <div className="text-xs text-muted">
            {subject.mastered_count}/{subject.concept_count} concepts mastered ·{" "}
            {pct}%
          </div>
          <div className="h-1.5 w-full rounded-full bg-bg overflow-hidden">
            <div
              className="h-full bg-accent transition-[width]"
              style={{ width: `${pct}%` }}
            />
          </div>
        </>
      )}
      {ready && subject.concept_count === 0 && (
        <p className="text-xs text-muted">
          PDFs are in; concepts aren't decomposed yet
        </p>
      )}
      {ready && <MiniGardenStrip subject={subject} />}
    </Link>
  );
}

export default function Syllabus() {
  const [subjects, setSubjects] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const data = await get("/syllabus");
        if (!cancelled) setSubjects(data);
      } catch (e) {
        if (!cancelled) setError(e.message || "Could not load syllabus");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const totalConcepts = (subjects || []).reduce(
    (sum, s) => sum + (s.concept_count || 0),
    0,
  );
  const mastered = (subjects || []).reduce(
    (sum, s) => sum + (s.mastered_count || 0),
    0,
  );
  const pct = totalConcepts ? Math.round((mastered / totalConcepts) * 100) : 0;

  return (
    <AppShell>
      <div className="flex flex-col gap-6">
        <nav className="text-sm text-muted">
          <Link to="/" className="hover:text-ink">← Home</Link>
        </nav>

        <header className="flex flex-col gap-1">
          <h1 className="font-semibold tracking-tight">Your syllabus</h1>
          {subjects && (
            <p className="text-muted">
              Across all subjects: {mastered}/{totalConcepts} concepts mastered
              {totalConcepts ? ` (${pct}%)` : ""}. Click any subject to drill in.
            </p>
          )}
        </header>

        {error && (
          <p className="rounded-default bg-surface shadow-card p-4 text-muted">
            {error}
          </p>
        )}

        {!subjects && !error && (
          <LoadingCarousel label="Loading syllabus…" />
        )}

        {subjects && (
          <section className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {subjects.map((s) => (
              <SubjectCard key={s.slug} subject={s} />
            ))}
          </section>
        )}
      </div>
    </AppShell>
  );
}
