import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import AppShell from "../components/AppShell.jsx";
import { post } from "../services/api.js";

function QuestionCard({ question, onAnswer, disabled }) {
  const [selected, setSelected] = useState(null);
  const [input, setInput] = useState("");

  const canSubmit = question.kind === "short" ? input.trim() : selected != null;

  const submit = () => {
    if (!canSubmit || disabled) return;
    onAnswer(question.kind === "short" ? input.trim() : selected);
    setSelected(null);
    setInput("");
  };

  return (
    <article className="flex flex-col gap-4">
      <p className="text-lg md:text-xl whitespace-pre-wrap leading-relaxed">
        {question.question}
      </p>
      {question.kind !== "short" && question.options && (
        <div className="flex flex-col gap-2">
          {question.options.map((opt) => (
            <button
              key={opt}
              type="button"
              onClick={() => setSelected(opt)}
              disabled={disabled}
              className={[
                "min-h-touch text-left rounded-default border px-4 py-3 transition-colors",
                selected === opt
                  ? "border-accent bg-accent/5"
                  : "border-muted/20 bg-white hover:border-accent/40",
              ].join(" ")}
            >
              {opt}
            </button>
          ))}
        </div>
      )}
      {question.kind === "short" && (
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && submit()}
          placeholder="Type your answer..."
          disabled={disabled}
          className="min-h-touch rounded-default border border-muted/30 bg-white px-4"
        />
      )}
      <button
        type="button"
        onClick={submit}
        disabled={!canSubmit || disabled}
        className="self-start min-h-touch rounded-default bg-accent text-white px-5 py-2 disabled:opacity-50"
      >
        Submit
      </button>
    </article>
  );
}

function FeedbackBanner({ result }) {
  if (!result) return null;
  return (
    <div
      className={[
        "rounded-default px-4 py-3",
        result.correct ? "bg-accent/10" : "bg-highlight/20",
      ].join(" ")}
    >
      <p>
        <strong>{result.correct ? "✓" : "Not quite."}</strong> {result.feedback}
      </p>
      {!result.correct && result.expected && (
        <p className="text-sm text-muted mt-1">
          Expected: <em>{result.expected}</em>
        </p>
      )}
    </div>
  );
}

function ResultPanel({ result, conceptId }) {
  const pct = Math.round(result.score * 100);
  const navigate = useNavigate();
  return (
    <article className="flex flex-col gap-4 rounded-default bg-white shadow-card p-6">
      <h2 className="font-semibold tracking-tight">
        {result.mastered ? "Mastered! 🔥" : "Good try — not quite yet."}
      </h2>
      <p>
        You got {pct}% ({result.questions.filter((q) => q.correct).length} of{" "}
        {result.questions.length}). {result.mastered
          ? "This concept is now green on your progress map."
          : "Rishi will bring you back to this one soon."}
      </p>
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
            {!q.correct && q.correct_answer && (
              <span className="block text-muted mt-0.5">
                You: <em>{q.your_answer}</em> · Expected: <em>{q.correct_answer}</em>
              </span>
            )}
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => navigate("/")}
          className="min-h-touch rounded-default bg-accent text-white px-4 py-2"
        >
          Back home
        </button>
        <Link
          to={`/lesson/${conceptId}`}
          className="min-h-touch rounded-default bg-white border border-accent text-accent px-4 py-2"
        >
          Revisit the lesson
        </Link>
      </div>
    </article>
  );
}

export default function MasteryCheck() {
  const { conceptId } = useParams();
  const [sessionId, setSessionId] = useState(null);
  const [question, setQuestion] = useState(null);
  const [progress, setProgress] = useState({ asked: 1, total: 6 });
  const [lastResult, setLastResult] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const data = await post("/mastery/start", { concept_id: conceptId });
        if (cancelled) return;
        setSessionId(data.session_id);
        setQuestion(data.first_question);
        setProgress({ asked: 1, total: data.total });
      } catch (e) {
        if (!cancelled) setError(e.message || "Could not start the check");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [conceptId]);

  const onAnswer = async (answer) => {
    if (!sessionId) return;
    setSubmitting(true);
    try {
      const data = await post("/mastery/answer", { session_id: sessionId, answer });
      setLastResult({
        correct: data.correct,
        feedback: data.feedback,
        expected: data.expected,
      });
      if (data.finished) {
        setResult(data.result);
        setQuestion(null);
      } else {
        setTimeout(() => {
          setQuestion(data.next_question);
          setProgress({ asked: data.asked, total: data.total });
          setLastResult(null);
        }, 900);
      }
    } catch (e) {
      setError(e.message || "Submit failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AppShell>
      <div className="flex flex-col gap-6 max-w-2xl">
        <nav className="text-sm text-muted">
          <Link to="/" className="hover:text-ink">← Home</Link>
        </nav>

        <header className="flex flex-col gap-1">
          <h1 className="font-semibold tracking-tight">Mastery check</h1>
          <p className="text-sm text-muted">{conceptId}</p>
        </header>

        {error && (
          <p className="rounded-default bg-white shadow-card p-5 text-muted">
            {error}
          </p>
        )}

        {!result && question && (
          <article className="rounded-default bg-white shadow-card p-5 md:p-6 flex flex-col gap-4">
            <div className="text-xs text-muted flex justify-between">
              <span>Question {progress.asked} of {progress.total}</span>
              <span>{question.difficulty ? `· ${question.difficulty}` : ""}</span>
            </div>
            <div className="h-1 w-full rounded-full bg-bg overflow-hidden">
              <div
                className="h-full bg-accent transition-[width]"
                style={{ width: `${(progress.asked / progress.total) * 100}%` }}
              />
            </div>
            <QuestionCard
              key={progress.asked}
              question={question}
              onAnswer={onAnswer}
              disabled={submitting || !!lastResult}
            />
            <FeedbackBanner result={lastResult} />
          </article>
        )}

        {result && <ResultPanel result={result} conceptId={conceptId} />}
      </div>
    </AppShell>
  );
}
