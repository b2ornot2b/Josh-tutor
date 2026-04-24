import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import AppShell from "../components/AppShell.jsx";
import LoadingCarousel from "../components/LoadingCarousel.jsx";
import { post } from "../services/api.js";

export default function Diagnostic() {
  const [questions, setQuestions] = useState(null);
  const [error, setError] = useState(null);
  const [idx, setIdx] = useState(0);
  const [answers, setAnswers] = useState({});
  const [lastResult, setLastResult] = useState(null);
  const [done, setDone] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const data = await post("/diagnostic/start", {});
        if (!cancelled) setQuestions(data.questions || []);
      } catch (e) {
        if (!cancelled) setError(e.message || "Couldn't start the check-in");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const q = questions ? questions[idx] : null;

  const submit = async (choice) => {
    if (!q) return;
    try {
      const result = await post("/diagnostic/answer", {
        question: q,
        answer: choice,
      });
      setAnswers((a) => ({ ...a, [idx]: { choice, ...result } }));
      setLastResult(result);
    } catch (e) {
      setError(e.message || "Submit failed");
    }
  };

  const next = () => {
    setLastResult(null);
    if (idx + 1 < questions.length) setIdx(idx + 1);
    else setDone(true);
  };

  return (
    <AppShell>
      <div className="flex flex-col gap-6 max-w-2xl">
        <nav className="text-sm text-muted">
          <Link to="/" className="hover:text-ink">← Home</Link>
        </nav>

        <header className="flex flex-col gap-2">
          <h1 className="font-semibold tracking-tight">Quick check-in</h1>
          <p className="text-muted">
            A handful of warm-up questions so Rishi can tailor your plan. Don't
            worry if you're not sure — that's what this is for.
          </p>
        </header>

        {error && (
          <p className="rounded-default bg-surface shadow-card p-5 text-muted">
            {error}
          </p>
        )}

        {!error && !questions && (
          <LoadingCarousel label="Rishi is preparing your check-in…" />
        )}

        {questions && questions.length === 0 && (
          <div className="rounded-default bg-surface shadow-card p-6">
            <p>
              No chapters ingested yet. Once textbook PDFs are in place Rishi
              can run the check-in.
            </p>
            <Link
              to="/"
              className="inline-block mt-3 rounded-default bg-accent text-white px-4 py-2"
            >
              Back home
            </Link>
          </div>
        )}

        {q && !done && (
          <article className="rounded-default bg-surface shadow-card p-5 md:p-6 flex flex-col gap-4">
            <div className="flex items-center justify-between text-xs text-muted">
              <span>
                Question {idx + 1} of {questions.length}
              </span>
              <span>
                {q.subject}
                {q.chapter ? ` · Ch ${q.chapter}` : ""}
              </span>
            </div>
            <p className="text-lg whitespace-pre-wrap">{q.question}</p>
            <div className="flex flex-col gap-2">
              {q.options?.map((opt) => {
                const answered = !!answers[idx];
                const ownChoice = answers[idx]?.choice === opt;
                const isCorrect = answered && opt === answers[idx]?.answer;
                return (
                  <button
                    key={opt}
                    type="button"
                    onClick={() => !answered && submit(opt)}
                    disabled={answered}
                    className={[
                      "min-h-touch text-left rounded-default border px-4 py-2 transition-colors",
                      ownChoice
                        ? "border-accent bg-accent/5"
                        : "border-border-soft bg-surface hover:border-accent/40",
                      isCorrect ? "ring-2 ring-accent" : "",
                    ].join(" ")}
                  >
                    {opt}
                  </button>
                );
              })}
            </div>
            {lastResult && (
              <div className="flex flex-col gap-2">
                <p
                  className={[
                    "rounded-default px-4 py-3",
                    lastResult.correct ? "bg-accent/10" : "bg-highlight/15",
                  ].join(" ")}
                >
                  <strong>{lastResult.correct ? "✓" : "Not quite."}</strong>{" "}
                  {lastResult.feedback}
                </p>
                <button
                  type="button"
                  onClick={next}
                  className="self-end min-h-touch rounded-default bg-accent text-white px-4 py-2"
                >
                  {idx + 1 < questions.length ? "Next" : "Finish"}
                </button>
              </div>
            )}
          </article>
        )}

        {done && (
          <div className="rounded-default bg-surface shadow-card p-6 flex flex-col gap-3">
            <h2 className="font-semibold">Nice work, Joshua.</h2>
            <p>
              You got{" "}
              {Object.values(answers).filter((a) => a.correct).length} of{" "}
              {questions.length} right. Rishi has noted what to focus on.
            </p>
            <button
              type="button"
              onClick={() => navigate("/")}
              className="self-start min-h-touch rounded-default bg-accent text-white px-4 py-2"
            >
              See today's plan
            </button>
          </div>
        )}
      </div>
    </AppShell>
  );
}
