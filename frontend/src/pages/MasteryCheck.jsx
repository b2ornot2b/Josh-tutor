import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import AppShell from "../components/AppShell.jsx";
import CelebrationBurst from "../components/CelebrationBurst.jsx";
import LoadingCarousel from "../components/LoadingCarousel.jsx";
import { post } from "../services/api.js";

function Question({ question, value, onChange, onNext, isLast }) {
  const kind = question.kind;
  const canAdvance =
    kind === "short" ? (value || "").trim().length > 0 : (value != null && value !== "");

  return (
    <article className="flex flex-col gap-4">
      <p className="text-lg md:text-xl whitespace-pre-wrap leading-relaxed">
        {question.question}
      </p>

      {kind !== "short" && question.options && (
        <div className="flex flex-col gap-2">
          {question.options.map((opt) => (
            <button
              key={opt}
              type="button"
              onClick={() => onChange(opt)}
              className={[
                "min-h-touch text-left rounded-default border px-4 py-3 transition-colors",
                value === opt
                  ? "border-accent bg-accent/5"
                  : "border-border-soft bg-surface hover:border-accent/40",
              ].join(" ")}
            >
              {opt}
            </button>
          ))}
        </div>
      )}

      {kind === "short" && (
        <input
          value={value || ""}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && canAdvance && onNext()}
          placeholder="Type your answer…"
          className="min-h-touch rounded-default border border-border-soft bg-surface px-4"
        />
      )}

      <div className="flex items-center justify-between">
        <span className="text-xs text-muted">
          {kind === "short" ? "short answer" : kind}
          {question.difficulty ? ` · ${question.difficulty}` : ""}
        </span>
        <button
          type="button"
          onClick={onNext}
          disabled={!canAdvance}
          className="min-h-touch rounded-default bg-accent text-white px-5 py-2 disabled:opacity-40"
        >
          {isLast ? "Submit answers" : "Next →"}
        </button>
      </div>
    </article>
  );
}

function AchievementPills({ achievements }) {
  if (!achievements || achievements.length === 0) return null;
  return (
    <div className="flex flex-col gap-2">
      {achievements.map((a, i) => (
        <div
          key={i}
          className={[
            "rounded-default px-3 py-2 flex items-start gap-3",
            i === 0
              ? "bg-accent/15 border border-accent/40"
              : "bg-highlight/15 border border-highlight/40",
          ].join(" ")}
        >
          <span className="text-xl shrink-0" aria-hidden>{a.emoji}</span>
          <div className="flex-1 flex flex-col">
            <strong className="text-sm">{a.title}</strong>
            <span className="text-sm text-muted">{a.message}</span>
          </div>
        </div>
      ))}
    </div>
  );
}

function ResultPanel({ result, conceptId }) {
  const pct = Math.round(result.score * 100);
  const navigate = useNavigate();
  const achievements = result.achievements || [];
  return (
    <CelebrationBurst active={result.mastered}>
      <article className="flex flex-col gap-4 rounded-default bg-surface shadow-card p-6 relative z-10">
        <h2 className="font-semibold tracking-tight">
          {result.mastered ? "Mastered! 🌱" : "Good try — not quite yet."}
        </h2>
        <p>
          You got {pct}% ({result.questions.filter((q) => q.correct).length} of{" "}
          {result.questions.length}).{" "}
          {result.mastered
            ? "This concept is now green on your progress map."
            : "Rishi will bring you back to this one soon."}
        </p>

        {achievements.length > 0 && <AchievementPills achievements={achievements} />}

        <ul className="flex flex-col gap-2 text-sm">
          {result.questions.map((q, i) => (
            <li
              key={i}
              className={[
                "rounded-default px-3 py-2",
                q.correct ? "bg-accent/5" : "bg-bg",
              ].join(" ")}
            >
              <strong>{q.correct ? "✓" : "✗"}</strong> {q.question}
              <div className="text-muted text-xs mt-1 flex flex-col gap-0.5">
                <span>
                  You: <em>{q.your_answer || "—"}</em>
                  {!q.correct && q.correct_answer && (
                    <>
                      {" · "}Expected: <em>{q.correct_answer}</em>
                    </>
                  )}
                </span>
                {q.feedback && <span>{q.feedback}</span>}
              </div>
            </li>
          ))}
        </ul>
        <div className="flex flex-wrap gap-2">
          {result.mastered && (
            <Link
              to={`/teach/${conceptId}`}
              className="min-h-touch rounded-default bg-accent text-white px-4 py-2 font-medium hover:bg-accent/90"
            >
              Teach it back to Rishi
            </Link>
          )}
          <button
            type="button"
            onClick={() => navigate("/")}
            className="min-h-touch rounded-default bg-surface border border-accent text-accent px-4 py-2"
          >
            Back home
          </button>
          <Link
            to={`/lesson/${conceptId}`}
            className="min-h-touch rounded-default bg-surface border border-border-soft text-muted px-4 py-2 hover:text-ink"
          >
            Revisit the lesson
          </Link>
        </div>
      </article>
    </CelebrationBurst>
  );
}

export default function MasteryCheck() {
  const { conceptId } = useParams();
  const [sessionId, setSessionId] = useState(null);
  const [questions, setQuestions] = useState(null);
  const [answers, setAnswers] = useState({});     // { idx: value }
  const [idx, setIdx] = useState(0);
  const [result, setResult] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const data = await post("/mastery/start", { concept_id: conceptId });
        if (cancelled) return;
        setSessionId(data.session_id);
        setQuestions(data.questions || []);
      } catch (e) {
        if (!cancelled) setError(e.message || "Could not start the check");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [conceptId]);

  const total = questions?.length ?? 0;
  const current = questions?.[idx];
  const isLast = idx === total - 1;

  const onChange = (value) =>
    setAnswers((a) => ({ ...a, [idx]: value }));

  const onNext = async () => {
    if (idx < total - 1) {
      setIdx(idx + 1);
      return;
    }
    // last question — submit the batch
    setSubmitting(true);
    try {
      const payload = Array.from({ length: total }, (_, i) =>
        String(answers[i] ?? ""),
      );
      const data = await post("/mastery/submit", {
        session_id: sessionId,
        answers: payload,
      });
      setResult(data);
    } catch (e) {
      setError(e.message || "Submit failed");
    } finally {
      setSubmitting(false);
    }
  };

  const answeredCount = useMemo(
    () => Object.values(answers).filter((v) => v !== undefined && v !== "").length,
    [answers],
  );

  const showingStartLoader = !result && !error && !questions;
  const showingSubmitLoader = !result && submitting;

  return (
    <AppShell>
      <div className="flex flex-col gap-6 max-w-2xl">
        <nav className="text-sm text-muted">
          <Link to="/" className="hover:text-ink">← Home</Link>
          <span className="mx-2">·</span>
          <Link to={`/lesson/${conceptId}`} className="hover:text-ink">
            back to lesson
          </Link>
        </nav>

        <header className="flex flex-col gap-1">
          <h1 className="font-semibold tracking-tight">Mastery check</h1>
          <p className="text-sm text-muted">{conceptId}</p>
        </header>

        {error && (
          <p className="rounded-default bg-surface shadow-card p-5 text-muted">
            {error}
          </p>
        )}

        {showingStartLoader && (
          <LoadingCarousel label="Rishi is writing your 6 questions…" />
        )}

        {showingSubmitLoader && (
          <LoadingCarousel
            label="Grading your answers…"
            minHeight="min-h-[18rem]"
          />
        )}

        {!result && questions && current && !submitting && (
          <article className="rounded-default bg-surface shadow-card p-5 md:p-6 flex flex-col gap-4">
            <div className="text-xs text-muted flex justify-between">
              <span>
                Question {idx + 1} of {total}
              </span>
              <span>{answeredCount} answered</span>
            </div>
            <div className="h-1 w-full rounded-full bg-bg overflow-hidden">
              <div
                className="h-full bg-accent transition-[width]"
                style={{ width: `${((idx + 1) / total) * 100}%` }}
              />
            </div>
            <Question
              key={idx}
              question={current}
              value={answers[idx]}
              onChange={onChange}
              onNext={onNext}
              isLast={isLast}
            />
            {idx > 0 && (
              <div>
                <button
                  type="button"
                  onClick={() => setIdx(idx - 1)}
                  className="min-h-touch text-sm text-muted hover:text-ink"
                >
                  ← back
                </button>
              </div>
            )}
          </article>
        )}

        {result && <ResultPanel result={result} conceptId={conceptId} />}
      </div>
    </AppShell>
  );
}
