import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";

import AppShell from "../components/AppShell.jsx";
import AskPanel from "../components/AskPanel.jsx";
import LessonCard from "../components/LessonCard.jsx";
import LoadingCarousel from "../components/LoadingCarousel.jsx";
import { get, post } from "../services/api.js";

export default function Lesson() {
  const { conceptId } = useParams();
  const [lesson, setLesson] = useState(null);
  const [error, setError] = useState(null);
  const [siblings, setSiblings] = useState(null); // [{concept_id, title, order_index, unlocked, mastered}, ...]
  const [answersCorrect, setAnswersCorrect] = useState({});

  const subject = conceptId?.split(".")[0];
  const chapterMatch = conceptId?.match(/\.ch(\d+)\./);
  const chapter = chapterMatch ? Number(chapterMatch[1]) : null;

  // Generate lesson cards
  useEffect(() => {
    let cancelled = false;
    setLesson(null);
    setError(null);
    setAnswersCorrect({});
    (async () => {
      try {
        const data = await post("/lesson/generate", { concept_id: conceptId });
        if (!cancelled) setLesson(data);
      } catch (e) {
        if (!cancelled) setError(e.message || "Could not generate lesson");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [conceptId]);

  // Fetch sibling concepts in parallel for prev/next nav
  useEffect(() => {
    if (!subject || chapter == null) return undefined;
    let cancelled = false;
    (async () => {
      try {
        const rows = await get(
          `/concept/status?subject=${subject}&chapter=${chapter}`,
        );
        if (!cancelled) setSiblings(rows);
      } catch {
        if (!cancelled) setSiblings([]);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [subject, chapter]);

  const { currentIdx, prev, next } = useMemo(() => {
    if (!siblings?.length)
      return { currentIdx: -1, prev: null, next: null };
    const sorted = siblings
      .slice()
      .sort((a, b) => a.order_index - b.order_index);
    const idx = sorted.findIndex((s) => s.concept_id === conceptId);
    return {
      currentIdx: idx,
      prev: idx > 0 ? sorted[idx - 1] : null,
      next: idx >= 0 && idx < sorted.length - 1 ? sorted[idx + 1] : null,
    };
  }, [siblings, conceptId]);

  const total = siblings?.length ?? 0;

  return (
    <AppShell>
      <div className="flex flex-col gap-6">
        <nav className="text-sm text-muted">
          <Link to="/" className="hover:text-ink">
            ← Home
          </Link>
          {subject && chapter != null && (
            <>
              <span className="mx-2">·</span>
              <Link
                to={`/subject/${subject}/ch/${chapter}`}
                className="hover:text-ink"
              >
                Chapter {chapter} map
              </Link>
            </>
          )}
        </nav>

        {/* Top progress strip */}
        {total > 0 && currentIdx >= 0 && (
          <div className="rounded-default bg-surface shadow-card px-4 py-3 flex items-center gap-3 flex-wrap">
            <span className="text-xs uppercase tracking-wide text-muted">
              Concept {currentIdx + 1} of {total}
            </span>
            <div className="flex-1 min-w-[8rem] h-1 rounded-full bg-bg overflow-hidden">
              <div
                className="h-full bg-accent transition-[width]"
                style={{ width: `${((currentIdx + 1) / total) * 100}%` }}
              />
            </div>
            <div className="flex items-center gap-2 text-sm">
              {prev ? (
                <Link
                  to={`/lesson/${prev.concept_id}`}
                  title={prev.title}
                  className="min-h-touch px-2 text-muted hover:text-ink"
                >
                  ← prev
                </Link>
              ) : (
                <span className="min-h-touch px-2 text-muted/40">← prev</span>
              )}
              {next ? (
                <Link
                  to={`/lesson/${next.concept_id}`}
                  title={next.title}
                  className="min-h-touch px-2 text-accent hover:underline"
                >
                  next: {next.title} →
                </Link>
              ) : (
                <Link
                  to={`/subject/${subject}/ch/${chapter}`}
                  className="min-h-touch px-2 text-accent hover:underline"
                >
                  chapter map →
                </Link>
              )}
            </div>
          </div>
        )}

        <header className="flex flex-col gap-1">
          <h1 className="font-semibold tracking-tight">
            {lesson ? lesson.title : "Loading lesson…"}
          </h1>
          {subject && (
            <p className="text-sm text-muted">
              {subject[0].toUpperCase() + subject.slice(1)}
              {chapter ? ` · Chapter ${chapter}` : ""}
            </p>
          )}
        </header>

        {error && (
          <div className="rounded-default bg-surface shadow-card p-5 text-muted">
            Couldn't generate this lesson yet: <em>{error}</em>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-[1fr_22rem] gap-6">
          <section className="flex flex-col gap-4">
            {lesson ? (
              lesson.cards.map((card, i) => (
                <LessonCard
                  key={i}
                  card={card}
                  onAnswered={(ok) =>
                    setAnswersCorrect((s) => ({ ...s, [i]: ok }))
                  }
                />
              ))
            ) : !error ? (
              <LoadingCarousel
                label="Rishi is building today's lesson…"
                minHeight="min-h-[20rem]"
              />
            ) : null}

            {lesson && (
              <FinishCard
                conceptId={conceptId}
                lessonTitle={lesson.title}
                next={next}
                nextIsLast={!next}
                subject={subject}
                chapter={chapter}
                answersCorrect={answersCorrect}
                cardCount={lesson.cards.length}
              />
            )}
          </section>

          <AskPanel subject={subject} chapter={chapter} concept={conceptId} />
        </div>
      </div>
    </AppShell>
  );
}

function FinishCard({
  conceptId,
  lessonTitle,
  next,
  nextIsLast,
  subject,
  chapter,
  answersCorrect,
  cardCount,
}) {
  const attempted = Object.keys(answersCorrect).length;
  const correct = Object.values(answersCorrect).filter(Boolean).length;

  return (
    <article className="rounded-default bg-accent/5 shadow-card p-5 md:p-6 flex flex-col gap-4 border border-accent/20">
      <div className="flex flex-col gap-1">
        <h3 className="font-semibold">That's the lesson on {lessonTitle}.</h3>
        <p className="text-sm text-muted">
          {attempted > 0
            ? `You answered ${correct} of ${attempted} check${attempted === 1 ? "" : "s"} correctly.`
            : `When you're ready, the mastery check will unlock the next concept.`}
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <Link
          to={`/mastery/${conceptId}`}
          className="min-h-touch inline-flex items-center rounded-default bg-accent text-white px-4 py-2 font-medium hover:bg-accent/90"
        >
          Take the mastery check
        </Link>

        {next ? (
          next.unlocked ? (
            <Link
              to={`/lesson/${next.concept_id}`}
              className="min-h-touch inline-flex items-center rounded-default bg-surface border border-accent/40 text-accent px-4 py-2 hover:bg-accent/5"
            >
              Next concept: {next.title} →
            </Link>
          ) : (
            <span
              title={`Locked — pass the mastery check on "${lessonTitle}" first`}
              className="min-h-touch inline-flex items-center rounded-default bg-surface border border-border-soft text-muted px-4 py-2 cursor-not-allowed"
            >
              🔒 Next concept: {next.title}
            </span>
          )
        ) : nextIsLast ? (
          <Link
            to={`/subject/${subject}/ch/${chapter}`}
            className="min-h-touch inline-flex items-center rounded-default bg-surface border border-accent/40 text-accent px-4 py-2 hover:bg-accent/5"
          >
            Back to chapter map →
          </Link>
        ) : null}
      </div>

      <div className="text-xs text-muted">
        {cardCount} card{cardCount === 1 ? "" : "s"} · {conceptId}
      </div>
    </article>
  );
}
