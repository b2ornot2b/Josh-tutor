import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import AppShell from "../components/AppShell.jsx";
import AskPanel from "../components/AskPanel.jsx";
import LessonCard from "../components/LessonCard.jsx";
import { post } from "../services/api.js";

export default function Lesson() {
  const { conceptId } = useParams();
  const [lesson, setLesson] = useState(null);
  const [error, setError] = useState(null);
  const [answersCorrect, setAnswersCorrect] = useState({});

  useEffect(() => {
    let cancelled = false;
    setLesson(null);
    setError(null);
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

  const subject = conceptId?.split(".")[0];
  const chapterMatch = conceptId?.match(/\.ch(\d+)\./);
  const chapter = chapterMatch ? Number(chapterMatch[1]) : null;

  return (
    <AppShell>
      <div className="flex flex-col gap-6">
        <nav className="text-sm text-muted">
          <Link to="/" className="hover:text-ink">← Home</Link>
        </nav>

        <header className="flex flex-col gap-1">
          <h1 className="font-semibold tracking-tight">
            {lesson ? lesson.title : "Loading lesson…"}
          </h1>
          {subject && (
            <p className="text-sm text-muted">
              {subject}
              {chapter ? ` · Chapter ${chapter}` : ""} · {conceptId}
            </p>
          )}
        </header>

        {error && (
          <div className="rounded-default bg-white shadow-card p-5 text-muted">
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
              [...Array(4)].map((_, i) => (
                <div
                  key={i}
                  className="rounded-default bg-white/60 shadow-card p-6 h-28 animate-pulse"
                />
              ))
            ) : null}
            {lesson && Object.values(answersCorrect).filter(Boolean).length > 0 && (
              <div className="text-sm text-muted">
                Answered{" "}
                {Object.values(answersCorrect).filter(Boolean).length} / {Object.keys(answersCorrect).length}{" "}
                correctly so far.
              </div>
            )}
          </section>

          <AskPanel subject={subject} chapter={chapter} concept={conceptId} />
        </div>
      </div>
    </AppShell>
  );
}
