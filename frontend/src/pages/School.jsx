import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import AppShell from "../components/AppShell.jsx";
import { get, post } from "../services/api.js";

const SUBJECTS = [
  { slug: null, label: "Any" },
  { slug: "math", label: "Math" },
  { slug: "science", label: "Science" },
  { slug: "sst", label: "SST" },
  { slug: "english", label: "English" },
  { slug: "hindi", label: "Hindi" },
  { slug: "cs", label: "CS" },
];

function todayIso() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(
    d.getDate(),
  ).padStart(2, "0")}`;
}

function StatusPill({ status, count }) {
  if (status === "pending") {
    return (
      <span className="inline-flex items-center gap-1.5 text-xs text-muted">
        <span className="inline-block w-1.5 h-1.5 rounded-full bg-highlight animate-pulse" />
        linking…
      </span>
    );
  }
  if (status === "linked") {
    return (
      <span className="inline-flex items-center gap-1.5 text-xs text-accent">
        <span className="inline-block w-1.5 h-1.5 rounded-full bg-accent" />
        {count} concept{count === 1 ? "" : "s"} linked
      </span>
    );
  }
  if (status === "empty") {
    return (
      <span className="text-xs text-muted">no catalog match</span>
    );
  }
  return <span className="text-xs text-highlight">link failed</span>;
}

function LogRow({ log, onDelete }) {
  return (
    <li className="rounded-default bg-surface shadow-card p-4 flex flex-col gap-2">
      <div className="flex items-baseline justify-between gap-3">
        <div className="flex items-baseline gap-3">
          <span className="text-sm font-medium">{log.log_date}</span>
          {log.subject && (
            <span className="text-xs uppercase tracking-wide text-muted">
              {log.subject}
            </span>
          )}
        </div>
        <StatusPill
          status={log.link_status}
          count={log.concept_ids?.length || 0}
        />
      </div>
      {log.topic && <p className="font-medium">{log.topic}</p>}
      {log.notes && (
        <p className="text-ink leading-relaxed whitespace-pre-wrap">
          {log.notes}
        </p>
      )}
      {log.concept_ids?.length > 0 && (
        <div className="flex flex-wrap gap-1.5 pt-1">
          {log.concept_ids.map((cid) => (
            <Link
              key={cid}
              to={`/lesson/${cid}`}
              className="inline-flex items-center rounded-default bg-accent/10 text-accent text-xs px-2 py-1 hover:bg-accent/20"
            >
              {cid.split(".").slice(-1)[0].replace(/-/g, " ")}
            </Link>
          ))}
        </div>
      )}
      <div className="flex justify-end">
        <button
          type="button"
          onClick={() => onDelete(log.id)}
          className="text-xs text-muted hover:text-highlight"
        >
          delete
        </button>
      </div>
    </li>
  );
}

export default function School() {
  const [logs, setLogs] = useState(null);
  const [date, setDate] = useState(todayIso());
  const [subject, setSubject] = useState(null);
  const [topic, setTopic] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const pollRef = useRef(null);

  const refresh = useCallback(async () => {
    try {
      const data = await get("/log/recent?limit=30");
      setLogs(data);
    } catch (e) {
      setError(e.message || "couldn't load logs");
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  // Poll for link_status transitions while any log is pending.
  useEffect(() => {
    const pending = (logs || []).some((l) => l.link_status === "pending");
    if (pending) {
      pollRef.current = window.setInterval(() => refresh(), 3000);
    } else if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [logs, refresh]);

  const canSave = Boolean(topic.trim() || notes.trim());

  const save = async () => {
    if (!canSave || saving) return;
    setSaving(true);
    setError(null);
    try {
      await post("/log", {
        log_date: date,
        subject,
        topic: topic.trim() || null,
        notes: notes.trim() || null,
      });
      setTopic("");
      setNotes("");
      await refresh();
    } catch (e) {
      setError(e.message || "couldn't save");
    } finally {
      setSaving(false);
    }
  };

  const remove = async (id) => {
    try {
      await fetch(`/api/log/${id}`, { method: "DELETE" });
      await refresh();
    } catch (e) {
      setError(e.message || "couldn't delete");
    }
  };

  return (
    <AppShell>
      <div className="flex flex-col gap-6 max-w-3xl">
        <nav className="text-sm text-muted">
          <Link to="/" className="hover:text-ink">← Home</Link>
        </nav>

        <header className="flex flex-col gap-1">
          <h1 className="font-semibold tracking-tight">School log</h1>
          <p className="text-muted">
            Jot down what your teachers covered. Rishi uses this to prioritise
            what to cover next.
          </p>
        </header>

        {/* Entry form */}
        <article className="rounded-default bg-surface shadow-card p-5 md:p-6 flex flex-col gap-4">
          <div className="flex flex-wrap gap-3 items-center">
            <label className="text-sm text-muted">
              Date:
              <input
                type="date"
                value={date}
                max={todayIso()}
                onChange={(e) => setDate(e.target.value)}
                className="ml-2 min-h-touch rounded-default border border-border-soft bg-surface px-2"
              />
            </label>
          </div>

          <div className="flex flex-wrap gap-1.5">
            {SUBJECTS.map((s) => (
              <button
                key={s.label}
                type="button"
                onClick={() => setSubject(s.slug)}
                className={[
                  "min-h-touch rounded-default px-3 py-1 text-sm border transition-colors",
                  subject === s.slug
                    ? "bg-accent text-white border-accent"
                    : "bg-surface text-ink border-border-soft hover:border-accent/40",
                ].join(" ")}
              >
                {s.label}
              </button>
            ))}
          </div>

          <input
            type="text"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="Topic — e.g. Chapter 2, Linear Equations"
            className="min-h-touch rounded-default border border-border-soft bg-surface px-3"
          />
          <textarea
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder={`What did the teacher cover? Any homework? Anything that didn't click?\ne.g. "We finished the force chapter. Teacher showed a demo with a nail and a board — understood pressure. Homework: Q1–5 page 47."`}
            rows={5}
            className="rounded-default border border-border-soft bg-surface px-3 py-2 leading-relaxed resize-y"
          />

          {error && <p className="text-sm text-highlight">{error}</p>}

          <div className="flex flex-wrap gap-2 items-center">
            <button
              type="button"
              onClick={save}
              disabled={!canSave || saving}
              className="min-h-touch rounded-default bg-accent text-white px-5 py-2 disabled:opacity-40"
            >
              {saving ? "Saving…" : "Save log"}
            </button>
            <span className="text-xs text-muted">
              Rishi will link this to concepts in the background.
            </span>
          </div>
        </article>

        {/* Recent entries */}
        <section className="flex flex-col gap-2">
          <h2 className="text-h2 font-semibold tracking-tight">Recent</h2>
          {logs == null ? (
            <div className="rounded-default bg-surface/60 shadow-card p-6 animate-pulse h-24" />
          ) : logs.length === 0 ? (
            <p className="text-muted">No logs yet. Start with today.</p>
          ) : (
            <ul className="flex flex-col gap-3">
              {logs.map((l) => (
                <LogRow key={l.id} log={l} onDelete={remove} />
              ))}
            </ul>
          )}
        </section>
      </div>
    </AppShell>
  );
}
