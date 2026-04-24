import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import AppShell from "../components/AppShell.jsx";
import { del, get, post } from "../services/api.js";

function formatDate(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso.slice(0, 10);
  const today = new Date();
  const isToday = d.toDateString() === today.toDateString();
  const yesterday = new Date();
  yesterday.setDate(today.getDate() - 1);
  const isYesterday = d.toDateString() === yesterday.toDateString();
  if (isToday)
    return `today ${d.getHours().toString().padStart(2, "0")}:${d.getMinutes().toString().padStart(2, "0")}`;
  if (isYesterday) return "yesterday";
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

function Entry({ row, onDelete }) {
  const pending = !row.answer;
  return (
    <article className="rounded-default bg-surface shadow-card p-4 md:p-5 flex flex-col gap-3">
      <header className="flex items-baseline justify-between gap-3">
        <span className="text-xs text-muted">{formatDate(row.created_at)}</span>
        {!pending && (
          <button
            type="button"
            onClick={() => onDelete(row.id)}
            className="text-xs text-muted hover:text-highlight"
          >
            delete
          </button>
        )}
      </header>
      <p className="text-ink font-medium leading-relaxed">{row.question}</p>
      {pending ? (
        <div className="flex items-center gap-2 text-sm text-muted">
          <span className="inline-block w-1.5 h-1.5 rounded-full bg-highlight animate-pulse" />
          Rishi is thinking…
        </div>
      ) : (
        <p className="whitespace-pre-wrap leading-relaxed text-ink/90 border-l-2 border-accent/40 pl-3">
          {row.answer}
        </p>
      )}
      {row.related_concept_id && (
        <Link
          to={`/lesson/${row.related_concept_id}`}
          className="text-xs text-accent hover:underline self-start"
        >
          related: {row.related_concept_id.split(".").slice(-1)[0].replace(/-/g, " ")} →
        </Link>
      )}
    </article>
  );
}

export default function Curiosity() {
  const [entries, setEntries] = useState(null);
  const [question, setQuestion] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const pollRef = useRef(null);

  const refresh = useCallback(async () => {
    try {
      const data = await get("/curiosity/recent?limit=30");
      setEntries(data);
    } catch (e) {
      setError(e.message || "couldn't load");
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  // Poll while any entry is pending.
  useEffect(() => {
    const pending = (entries || []).some((e) => !e.answer);
    if (pending) {
      pollRef.current = window.setInterval(refresh, 3000);
    } else if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [entries, refresh]);

  const ask = async () => {
    const q = question.trim();
    if (!q || submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      await post("/curiosity/ask", { question: q });
      setQuestion("");
      await refresh();
    } catch (e) {
      setError(e.message || "couldn't save");
    } finally {
      setSubmitting(false);
    }
  };

  const onKey = (e) => {
    if ((e.key === "Enter" && (e.metaKey || e.ctrlKey)) || e.key === "Enter" && !e.shiftKey) {
      if (!e.shiftKey) {
        e.preventDefault();
        ask();
      }
    }
  };

  const remove = async (id) => {
    try {
      await del(`/curiosity/${id}`);
      await refresh();
    } catch (e) {
      setError(e.message || "delete failed");
    }
  };

  return (
    <AppShell>
      <div className="flex flex-col gap-6 max-w-3xl">
        <nav className="text-sm text-muted">
          <Link to="/" className="hover:text-ink">← Home</Link>
        </nav>

        <header className="flex flex-col gap-1">
          <h1 className="font-semibold tracking-tight">Ask anything</h1>
          <p className="text-muted">
            Random questions go here. Rishi answers, and your curiosity log
            builds up over time.
          </p>
        </header>

        <article className="rounded-default bg-surface shadow-card p-4 md:p-5 flex flex-col gap-3">
          <textarea
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={onKey}
            placeholder="What are you curious about?"
            rows={3}
            className="rounded-default border border-border-soft bg-surface px-3 py-2 leading-relaxed resize-y"
          />
          <div className="flex items-center justify-between">
            <span className="text-xs text-muted">
              Enter to send · Shift+Enter for a newline
            </span>
            <button
              type="button"
              onClick={ask}
              disabled={submitting || !question.trim()}
              className="min-h-touch rounded-default bg-accent text-white px-5 py-2 disabled:opacity-40"
            >
              {submitting ? "Saving…" : "Ask Rishi"}
            </button>
          </div>
          {error && <p className="text-sm text-highlight">{error}</p>}
        </article>

        <section className="flex flex-col gap-3">
          {entries == null ? (
            <div className="rounded-default bg-surface/60 shadow-card p-6 animate-pulse h-24" />
          ) : entries.length === 0 ? (
            <p className="text-muted">
              No questions yet. Try "why is the sky blue?" or "how do batteries
              work?" to get started.
            </p>
          ) : (
            entries.map((e) => (
              <Entry key={e.id} row={e} onDelete={remove} />
            ))
          )}
        </section>
      </div>
    </AppShell>
  );
}
